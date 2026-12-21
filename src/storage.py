"""CSV 與 JSON 資料儲存模組。"""
import csv, json
from pathlib import Path
from datetime import datetime
DATA=Path("data")
def save_reading(reading):
    """將一筆 dict 資料附加至 CSV，並覆寫最新 JSON。"""
    DATA.mkdir(exist_ok=True)
    row={"timestamp":datetime.now().isoformat(timespec="seconds"),**reading}
    csv_path=DATA/"water_tank_log.csv"
    try:
        with csv_path.open("a",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(row.keys()))
            if f.tell()==0: writer.writeheader()
            writer.writerow(row)
        with (DATA/"latest_reading.json").open("w",encoding="utf-8") as f:
            json.dump(row,f,ensure_ascii=False,indent=2)
    except OSError as e:
        print("資料儲存失敗：",e)
def load_recent(limit=20):
    """讀取最近 limit 筆紀錄，回傳 list。"""
    path=DATA/"water_tank_log.csv"
    if not path.exists(): return []
    try:
        with path.open("r",newline="",encoding="utf-8") as f:
            return list(csv.DictReader(f))[-limit:]
    except (OSError,csv.Error) as e:
        print("歷史資料讀取失敗：",e); return []
