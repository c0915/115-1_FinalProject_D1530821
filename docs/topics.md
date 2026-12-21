# MQTT Topic 規劃

Broker：`mqtt.clearsky.idv.tw:1883`（TCP）

| Topic | 方向 | Payload 範例 | QoS | Retain | 說明 |
|---|---|---|---:|---|---|
| `D1530821/aita/esp32/watertank/dht11` | ESP32 → Node-RED | `{"temp":26,"hum":60}` | 0 | 否 | DHT11 溫濕度，每 5 秒發布 |
| `D1530821/aita/esp32/watertank/distance` | ESP32 → Node-RED | `{"distance":102.5,"water_height":97.5,"water_level":50.0,"status":"NORMAL"}` | 0 | 否 | HC-SR04 距離與水位，每 5 秒發布 |
| `D1530821-nodered/aita/esp32/cmd` | Node-RED → ESP32 | `alarm_on` / `alarm_off` / `buzzer_on` / `buzzer_off` | 1 | 否 | 雙向控制：Dashboard 按鈕開關警報與蜂鳴器 |
| `D1530821/aita/esp32/status` | ESP32 → Node-RED | `online` / `offline` | 1 | 是 | 上線發布 online；異常斷線由 LWT（遺囑訊息）發布 offline |

## 設計理由

- **QoS**：感測資料每 5 秒重發，遺失一筆會被下一筆補上，用 QoS 0；控制指令遺失會造成警報狀態不一致，用 QoS 1 保證送達。
- **Retain**：資料 Topic 不 retain，避免新連線的 Dashboard 顯示過期水位；狀態 Topic retain，讓 Dashboard 一連上就知道裝置是否在線。
- **cmd Topic 命名**：課程 Broker 的存取控制只允許用戶端發佈到 `<ClientID>/aita/esp32/#`。ESP32 的 ClientID 是 `D1530821`，Node-RED 的 ClientID 設為 `D1530821-nodered`（避免與 ESP32 同名互相踢線），所以控制 Topic 為 `D1530821-nodered/aita/esp32/cmd`，ESP32 訂閱此 Topic 接收指令。
- **失效處理**：Wi-Fi 或 Broker 斷線時 ESP32 自動重連、重新訂閱並重發 online；DHT11 失敗回傳 None，水位量測照常；HC-SR04 無回波時略過該輪，不發布錯誤距離。
