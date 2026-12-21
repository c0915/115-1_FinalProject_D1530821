# 智慧水塔 ESP32 MicroPython 程式
# 功能：量測溫濕度與水位，依門檻控制 RGB LED 與蜂鳴器，
#       透過 MQTT 發布感測資料，並訂閱控制指令（雙向控制）。
import json
import time

import dht
import network
from machine import Pin, PWM, time_pulse_us
from umqtt.simple import MQTTClient

import wifi_config

# ------------------------------------------------------------------
# MQTT Topic 規劃
#   資料 Topic：溫濕度與水位分開兩個 Topic，各自發布一份 JSON，
#               Node-RED 可分別訂閱、分別顯示。
#   控制 Topic：Node-RED 傳送 alarm_on/off、buzzer_on/off。
#   狀態 Topic：上線時發布 retained "online"，斷線時由 LWT 發布 "offline"，
#               Dashboard 因此能顯示裝置離線（加分項目）。
# ------------------------------------------------------------------
CLIENT_ID = wifi_config.STUDENT_ID.encode()
TOPIC_DHT11 = (wifi_config.STUDENT_ID + "/aita/esp32/watertank/dht11").encode()
TOPIC_DISTANCE = (wifi_config.STUDENT_ID + "/aita/esp32/watertank/distance").encode()
TOPIC_CMD = (wifi_config.STUDENT_ID + "-nodered/aita/esp32/cmd").encode()  # Broker 只允許發佈到 <ClientID>/aita/esp32/#，Node-RED 的 ClientID 為 D1530821-nodered
TOPIC_STATUS = (wifi_config.STUDENT_ID + "/aita/esp32/status").encode()

# ------------------------------------------------------------------
# GPIO 設定（依實際接線；改接線時只改這裡的數字）
# ------------------------------------------------------------------
sensor = dht.DHT11(Pin(4))          # DHT11 DATA -> GPIO4
trig = Pin(5, Pin.OUT)              # HC-SR04 TRIG -> GPIO5
echo = Pin(18, Pin.IN)              # HC-SR04 ECHO -> GPIO18（必須先分壓到 3.3V）
red = Pin(21, Pin.OUT)              # RGB LED 紅色（串 220Ω）
green = Pin(22, Pin.OUT)            # RGB LED 綠色（串 220Ω）
blue = Pin(23, Pin.OUT)             # RGB LED 藍色（串 220Ω）
buzzer = PWM(Pin(17))
buzzer.freq(1000)
buzzer.duty(1023)           # 有源蜂鳴器 I/O -> GPIO17（VCC 接 3.3V 軌）

# 蜂鳴器用 PWM 驅動：freq 1000Hz。模組為低電平觸發，duty 512 發聲、duty 1023（拉高）靜音。

# ------------------------------------------------------------------
# 水位校正與門檻
#   EMPTY_DISTANCE：空水塔時感測器到塔底的實測距離（必須實際量測）。
#   FULL_DISTANCE ：滿水位時感測器到水面的安全距離。
# ------------------------------------------------------------------
EMPTY_DISTANCE = 200.0
FULL_DISTANCE = 5.0
LOW_LIMIT = 20.0        # 低於 20%：紅燈 + 蜂鳴器警告
HIGH_LIMIT = 80.0       # 高於 80%：紅燈 + 蜂鳴器警告（接近溢出）
INTERVAL = 5            # 量測與發布間隔（秒）

alarm_enabled = True
buzzer_enabled = True
client = None


def set_buzzer(on):
    """用 PWM 開關蜂鳴器：模組低電平觸發，on 時 duty 512 發聲，off 時 duty 1023 拉高靜音。"""
    buzzer.duty(512 if on else 1023)


def set_led(r, g, b):
    """一次設定 RGB 三色（共陰極：1 = 亮）。"""
    red.value(r)
    green.value(g)
    blue.value(b)


def connect_wifi():
    """連接 Wi-Fi；逾時就丟出 OSError，讓主程式稍後重試。"""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(wifi_config.WIFI_SSID, wifi_config.WIFI_PASS)
        for _ in range(20):
            if wlan.isconnected():
                break
            time.sleep(1)
    if not wlan.isconnected():
        raise OSError("Wi-Fi 連線逾時")
    print("Wi-Fi IP:", wlan.ifconfig()[0])


def read_dht():
    """讀取溫濕度；失敗時回傳 (None, None)，不影響水位量測。"""
    try:
        sensor.measure()
        return sensor.temperature(), sensor.humidity()
    except Exception as e:
        print("DHT11 讀取錯誤:", e)
        return None, None


def read_distance_once():
    """觸發一次 HC-SR04，依 Echo 高電位時間換算距離（cm）。"""
    trig.off()
    time.sleep_us(2)
    trig.on()
    time.sleep_us(10)
    trig.off()
    duration = time_pulse_us(echo, 1, 30000)
    if duration <= 0:
        raise OSError("HC-SR04 無回波或逾時")
    return duration * 0.0343 / 2


def read_distance():
    """連續量測三次取中位數，降低水面波動造成的跳動。

    三次都失敗才丟出 OSError；個別失敗直接略過。
    """
    readings = []
    for _ in range(3):
        try:
            readings.append(read_distance_once())
        except OSError:
            pass
        time.sleep_ms(60)
    if not readings:
        raise OSError("HC-SR04 連續三次量測失敗")
    readings.sort()
    return readings[len(readings) // 2]


def calculate_level(distance):
    """以空水塔距離與滿水位安全距離，計算水位高度與百分比。"""
    usable = EMPTY_DISTANCE - FULL_DISTANCE
    if usable <= 0:
        raise ValueError("水位校正參數錯誤：空水塔距離必須大於滿水位距離")
    height = min(max(EMPTY_DISTANCE - distance, 0), usable)
    percent = height / usable * 100
    return round(height, 2), round(percent, 2)


def classify_level(level):
    """依門檻把水位百分比分類為 LOW / NORMAL / HIGH。"""
    if level < LOW_LIMIT:
        return "LOW"
    if level > HIGH_LIMIT:
        return "HIGH"
    return "NORMAL"


def update_outputs(status):
    """依狀態控制燈號與蜂鳴器。

    LOW（水位過低）與 HIGH（接近溢出）都是危險狀態：紅燈；NORMAL：綠燈。
    異常狀態且警報開啟時，蜂鳴器同時警告。
    """
    if not alarm_enabled:
        set_led(0, 0, 0)
        set_buzzer(False)
        return
    if status == "LOW":
        set_led(1, 0, 0)
        set_buzzer(buzzer_enabled)
    elif status == "HIGH":
        set_led(1, 0, 0)
        set_buzzer(buzzer_enabled)
    else:
        set_led(0, 1, 0)
        set_buzzer(False)


def on_command(topic, message):
    """處理 Node-RED 傳來的 alarm_on/off、buzzer_on/off 指令。"""
    global alarm_enabled, buzzer_enabled
    cmd = message.decode().strip()
    print("收到控制指令:", cmd)
    if cmd == "alarm_on":
        alarm_enabled = True
    elif cmd == "alarm_off":
        alarm_enabled = False
        set_buzzer(False)
    elif cmd == "buzzer_on":
        buzzer_enabled = True
    elif cmd == "buzzer_off":
        buzzer_enabled = False
        set_buzzer(False)


def connect_mqtt():
    """連接 Broker、設定 LWT、發布上線狀態並訂閱控制 Topic。

    控制指令用 QoS 1，避免指令遺失；感測資料每 5 秒重發，用 QoS 0 即可。
    """
    c = MQTTClient(
        CLIENT_ID,
        wifi_config.MQTT_BROKER,
        port=wifi_config.MQTT_PORT,
        user=wifi_config.MQTT_USER,
        password=wifi_config.MQTT_PASS,
        keepalive=60,
    )
    c.set_last_will(TOPIC_STATUS, b"offline", retain=True, qos=1)
    c.set_callback(on_command)
    c.connect()
    c.publish(TOPIC_STATUS, b"online", retain=True, qos=1)
    c.subscribe(TOPIC_CMD, qos=1)
    print("MQTT 已連線，訂閱:", TOPIC_CMD)
    return c


def publish_data(t, h, distance, height, level, status):
    """溫濕度與水位分開兩個 Topic 發布，各自一份 JSON。

    DHT11 Topic 只放 temp/hum；距離 Topic 放 distance/water_height/
    water_level/status，Node-RED 分別訂閱、分別顯示。
    """
    dht_payload = {"temp": t, "hum": h}
    dist_payload = {
        "distance": round(distance, 2),
        "water_height": height,
        "water_level": level,
        "status": status,
    }
    client.publish(TOPIC_DHT11, json.dumps(dht_payload))
    client.publish(TOPIC_DISTANCE, json.dumps(dist_payload))
    merged = dict(dht_payload)
    merged.update(dist_payload)
    return merged


def wait_interval(seconds):
    """等待間隔期間持續檢查控制指令，讓指令不用等滿 5 秒才生效。"""
    end = time.ticks_add(time.ticks_ms(), seconds * 1000)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        client.check_msg()
        time.sleep_ms(100)


def reconnect():
    """網路或 MQTT 出錯時重新連線；感測器錯誤不走這條路。"""
    global client
    try:
        client.disconnect()
    except Exception:
        pass
    connect_wifi()
    client = connect_mqtt()


def main():
    """主流程：連線 → 量測 → 判斷 → 控制 → 發布，錯誤時分流處理。"""
    global client
    set_buzzer(False)
    connect_wifi()
    client = connect_mqtt()
    while True:
        try:
            t, h = read_dht()
            try:
                distance = read_distance()
            except OSError as e:
                # 感測器錯誤只略過這一輪，不重連 MQTT，也不發布錯誤距離。
                print("超音波量測失敗，略過本輪:", e)
                wait_interval(INTERVAL)
                continue
            height, level = calculate_level(distance)
            status = classify_level(level)
            update_outputs(status)
            data = publish_data(t, h, distance, height, level, status)
            print("Temperature:", t, "C")
            print("Humidity:", h, "%")
            print("Distance:", round(distance, 2), "cm")
            print("Water Height:", height, "cm")
            print("Water Level:", level, "%")
            print("Status:", status)
            print("Published:", json.dumps(data))
            print("------------------------------")
            wait_interval(INTERVAL)
        except OSError as e:
            print("連線錯誤，嘗試重連:", e)
            time.sleep(3)
            try:
                reconnect()
            except Exception as reconnect_error:
                print("重新連線失敗:", reconnect_error)
                time.sleep(3)
        except Exception as e:
            print("其他錯誤:", e)
            time.sleep(1)


if __name__ == "__main__":
    main()
