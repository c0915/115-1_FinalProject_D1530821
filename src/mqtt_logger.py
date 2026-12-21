"""電腦端 MQTT 紀錄器：訂閱 ESP32 的感測資料並存成 CSV/JSON。

執行方式：uv run mqtt_logger.py
Broker 帳密請用環境變數提供，不要寫死在程式裡：
    MQTT_USER、MQTT_PASS（PowerShell: $env:MQTT_USER="..."）
"""
import json
import os

import paho.mqtt.client as mqtt

from storage import save_reading

BROKER = "mqtt.clearsky.idv.tw"
PORT = 1883
TOPIC_DHT11 = "D1530821/aita/esp32/watertank/dht11"
TOPIC_DISTANCE = "D1530821/aita/esp32/watertank/distance"


latest_dht = {"temperature": None, "humidity": None}


def on_connect(client, userdata, flags, reason_code, properties):
    """連上 Broker 後訂閱溫濕度與水位兩個 Topic。"""
    print("已連上 Broker，訂閱:", TOPIC_DHT11, "與", TOPIC_DISTANCE)
    client.subscribe(TOPIC_DHT11, qos=0)
    client.subscribe(TOPIC_DISTANCE, qos=0)


def on_message(client, userdata, msg):
    """溫濕度先暫存；收到水位資料時合併成一筆紀錄存檔。

    格式錯誤只印出不崩潰。
    """
    try:
        data = json.loads(msg.payload.decode())
        if msg.topic == TOPIC_DHT11:
            latest_dht["temperature"] = data["temp"]
            latest_dht["humidity"] = data["hum"]
            return
        reading = {
            "temperature": latest_dht["temperature"],
            "humidity": latest_dht["humidity"],
            "distance_cm": data["distance"],
            "water_height_cm": data["water_height"],
            "water_level_percent": data["water_level"],
            "status": data["status"],
        }
    except (ValueError, KeyError) as e:
        print("資料格式錯誤，略過:", e)
        return
    save_reading(reading)
    print("已紀錄:", reading)


def main():
    """建立 MQTT Client 並持續接收資料（Ctrl+C 結束）。"""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(os.environ.get("MQTT_USER"), os.environ.get("MQTT_PASS"))
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT)
    print("開始紀錄水塔資料，Ctrl+C 結束")
    client.loop_forever()


if __name__ == "__main__":
    main()
