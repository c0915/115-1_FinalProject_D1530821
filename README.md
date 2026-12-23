# 智慧水塔監測系統

以 ESP32 量測水塔水位與溫濕度，透過 MQTT 傳到 Node-RED Dashboard 即時顯示與警示，並可遠端開關警報的監測系統。

## 解決的情境（使用者故事）

身為需要確認水塔水位的人，我希望能在手機或電腦 Dashboard 即時查看水面距離、水位高度、水位百分比與警示狀態，因為我想及早發現水位過低造成供水不足、或水位過高造成溢水，減少人工巡查與疏忽。

人工定時查看水塔無法持續監看、兩次巡查之間可能發生異常；本系統每 5 秒量測一次，以百分比與 LOW / NORMAL / HIGH 狀態呈現，並在異常時以燈號與蜂鳴器即時警告。

## 硬體清單（Bill of Materials）

| 元件 | 數量 | 用途與注意事項 |
|---|---:|---|
| ESP32-D 開發板（ESP32-WROOM-32D） | 1 | 主控制器與 Wi-Fi，USB 5V 供電 |
| DHT11 溫濕度感測器 | 1 | 量測溫度與濕度，3.3V 供電 |
| HC-SR04 超音波測距模組 | 1 | 量測感測器到水面距離，5V 供電；非防水，須固定於水面上方 |
| RGB LED（4 腳，共陰極） | 1 | 水位燈號，每色串 220Ω 限流電阻 |
| 蜂鳴器模組（PWM 驅動） | 1 | 異常水位聲音警告 |
| 麵包板、杜邦線 | 若干 | 固定線路，所有 GND 共地 |
| 電阻 220Ω ×4 | 4| LED 限流與 ECHO限流 |

## 接線表

| 元件 | 元件腳位 | ESP32 腳位 | 電壓 | 備註 |
|---|---|---|---|---|
| DHT11 | DATA | GPIO4 | 3.3V | 模組已含上拉電阻 |
| HC-SR04 | TRIG | GPIO5 | 5V 供電 | 觸發脈衝 10µs |
| HC-SR04 | ECHO | GPIO18 | 串 220Ω |
| RGB LED | R / G / B | GPIO21 / 22 / 23 | 3.3V | 每色串 220Ω；共同腳接 GND |
| 蜂鳴器 | I/O | GPIO17 | 3.3V | PWM 驅動（1000Hz，低電平觸發：duty 512 發聲、1023 靜音） |


資料流：DHT11 / HC-SR04 量測 → ESP32 計算水位與判斷門檻 → 控制 RGB LED 與蜂鳴器 → 合併 JSON 以 MQTT Publish → Node-RED 解析 → Dashboard 顯示；Dashboard 按鈕以 cmd Topic 回送控制指令，ESP32 訂閱後執行。

## MQTT Topic 規劃表

| Topic | 方向 | Payload 範例 | QoS | Retain | 說明 |
|---|---|---|---:|---|---|
| `D1530821/aita/esp32/dht11` | ESP32 → Node-RED | `{"temp":26,"hum":60"}` | 0 | 否 | 每 5 秒發布一筆完整量測 |
| `D1530821/aita/esp32/distance` | ESP32 → Node-RED | `{"distance":102.5,"water_height":97.5,"water_level":50.0,"status":"NORMAL"}` | 0 | 否 | 每 5 秒發布一筆完整量測 |
| `D1530821-nodered/aita/esp32/cmd` | Node-RED → ESP32 | `alarm_off` | 1 | 否 | 控制指令不可遺失，故 QoS 1；Broker 只允許發佈到 `<ClientID>/aita/esp32/#`，Node-RED 的 ClientID 為 `D1530821-nodered` |
| `D1530821/aita/esp32/status` | ESP32 → Node-RED | `online` / `offline` | 1 | 是 | 上線發布 online；斷線由 LWT 發布 offline，Dashboard 顯示離線 |

選擇理由：感測資料每 5 秒重複更新，偶爾遺失一筆會被下一筆補上，用 QoS 0 減少負擔；控制指令遺失會造成警報狀態不一致，用 QoS 1 保證送達。資料 Topic 不 retain，避免新連線看到舊水位；狀態 Topic retain，讓 Dashboard 一連上就知道裝置在不在線。失效處理：Wi-Fi 或 Broker 斷線時 ESP32 自動重連並重新訂閱；DHT11 讀取失敗回傳 None 不中斷水位量測；HC-SR04 無回波時略過該輪、不發布錯誤距離。

## 安裝與執行步驟

### 電腦端 Python（uv）

```bash
cd src
uv sync
uv run test_analysis.py   # 先跑自動化測試，確認計算函式正確
uv run main.py            # CLI 測試：手動輸入溫濕度與距離，結果存入 data/
uv run main.py --stats    # 顯示歷史水位平均、最高、最低
```

即時紀錄 ESP32 資料（需先設定 Broker 帳密環境變數）：

```bash
uv run mqtt_logger.py
```

### ESP32（MicroPython）

1. 將 `esp32/wifi_config.example.py` 複製為 `wifi_config.py`，填入 Wi-Fi 與 MQTT 帳密（真實設定檔已列入 .gitignore，不可上傳）。
2. 將 `esp32/main.py` 與 `wifi_config.py` 上傳到 ESP32，並安裝 `umqtt.simple`。
3. 依接線表接線，ECHO 務必先分壓；把 `EMPTY_DISTANCE` 改成空水塔時感測器到塔底的實測距離。
4. 執行後序列埠每 5 秒印出溫濕度、距離、水位與狀態。

### Node-RED

1. 匯入 `node-red/flow.json`（需已安裝 node-red-dashboard）。
2. 確認 MQTT Broker 節點的帳密與 ESP32 一致後 Deploy。
3. 開啟 Dashboard（/ui）：可看到五個 Gauge、水位趨勢 Chart、狀態文字與警報控制按鈕。

## 已知問題與未來工作

- HC-SR04 非防水且量測受安裝角度、水面波動與盲區（約 2cm）影響；程式以三次量測取中位數降低跳動，正式安裝仍需固定並校正。
- `EMPTY_DISTANCE=200cm` 必須以實際量測值校正，否則百分比不準。
- 本系統為教學原型，不直接控制真實水泵；未來可加入防水型超音波感測器、資料庫長期紀錄與趨勢分析、以及具安全互鎖的水泵控制。
- DHT11 精度有限（濕度 ±5%），僅供環境參考。

## 參考資料與 AI 使用聲明

參考資料：課程《115-1 基礎程式設計（一）期末專題》規範；MicroPython 官方文件（machine、dht、umqtt）；Node-RED 與 node-red-dashboard 文件；MQTT 協定說明；HC-SR04 與 DHT11 元件資料表。

AI 使用聲明：本專題使用 AI 工具協助整理需求、程式初稿、註解、除錯方向與文件排版。本人依實際 ESP32 腳位、感測器與 Node-RED 環境修改程式，並自行接線、燒錄、測試 MQTT 與 Dashboard；所有繳交程式皆能逐行說明其運作。
