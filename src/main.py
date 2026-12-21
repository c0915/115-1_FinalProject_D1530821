"""電腦端 CLI 測試工具：示範 input、print、函式、遞迴及檔案紀錄。"""
import argparse
from analysis import build_reading, calculate_average, level_statistics
from storage import save_reading, load_recent

def input_values():
    """讀取並驗證使用者輸入。"""
    while True:
        try:
            t=float(input("溫度 °C：")); h=float(input("濕度 %：")); d=float(input("感測器到水面距離 cm："))
            if not 0 <= h <= 100 or d < 0: raise ValueError("濕度需 0~100，距離不可小於 0")
            return t,h,d
        except ValueError as e: print("輸入錯誤：",e)

def run_test():
    """執行一次模擬量測、顯示結果並存檔。"""
    t,h,d=input_values(); reading=build_reading(t,h,d)
    print("\n=== 智慧水塔測試結果 ===")
    for key,value in reading.items(): print(f"{key}: {value}")
    save_reading(reading); print("CSV 與 JSON 已更新。")

def show_history():
    """顯示最近紀錄的平均水位。"""
    rows=load_recent()
    levels=[float(row["water_level_percent"]) for row in rows]
    avg=calculate_average(levels)
    print("尚無紀錄。" if avg is None else f"最近 {len(levels)} 筆平均水位：{avg:.2f}%")

def show_stats():
    """顯示歷史水位的平均、最大值與最小值（長期紀錄統計）。"""
    rows = load_recent(limit=1000)
    levels = [float(row["water_level_percent"]) for row in rows]
    stats = level_statistics(levels)
    if stats is None:
        print("尚無紀錄。")
        return
    print(f"共 {stats['count']} 筆紀錄")
    print(f"平均水位：{stats['average']:.2f}%")
    print(f"最高水位：{stats['max']:.2f}%")
    print(f"最低水位：{stats['min']:.2f}%")

def main():
    """命令列入口。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true", help="顯示最近紀錄平均水位")
    parser.add_argument("--stats", action="store_true", help="顯示歷史水位統計")
    args = parser.parse_args()
    if args.stats:
        show_stats()
    elif args.history:
        show_history()
    else:
        run_test()

if __name__=="__main__": main()
