"""水塔計算與分析函式。"""
def classify_level(level, low=20, high=80):
    """依水位百分比判斷 LOW、NORMAL、HIGH。"""
    if level < low: return "LOW"
    if level > high: return "HIGH"
    return "NORMAL"

def recursive_sum(values):
    """遞迴加總歷史水位；空清單是終止條件。"""
    if not values: return 0
    return values[0] + recursive_sum(values[1:])

def calculate_average(values):
    """計算平均值；沒有資料時回傳 None。"""
    if not values: return None
    return recursive_sum(values) / len(values)

def build_reading(temp, hum, distance, empty_cm=200, full_cm=5):
    """將感測原始值整理為一筆 dict，並計算高度與百分比。"""
    usable = empty_cm - full_cm
    if usable <= 0: raise ValueError("空水塔距離必須大於滿水位距離")
    height = min(max(empty_cm-distance, 0), usable)
    level = height / usable * 100
    return {"temperature":temp,"humidity":hum,"distance_cm":round(distance,2),
            "water_height_cm":round(height,2),"water_level_percent":round(level,2),
            "status":classify_level(level)}


def level_statistics(levels):
    """計算歷史水位的筆數、平均、最大值與最小值；無資料時回傳 None。"""
    if not levels:
        return None
    return {
        "count": len(levels),
        "average": round(calculate_average(levels), 2),
        "max": max(levels),
        "min": min(levels),
    }
