"""關鍵函式的自動化測試（assert 對拍驗證）。

執行方式：uv run test_analysis.py
全部通過時印出「全部測試通過」。
"""
from analysis import (
    build_reading,
    calculate_average,
    classify_level,
    level_statistics,
    recursive_sum,
)


def test_classify_level():
    """門檻分類：20% 以下 LOW、80% 以上 HIGH、之間 NORMAL。"""
    assert classify_level(10) == "LOW"
    assert classify_level(20) == "NORMAL"
    assert classify_level(50) == "NORMAL"
    assert classify_level(80) == "NORMAL"
    assert classify_level(90) == "HIGH"


def test_recursive_sum():
    """遞迴加總：空清單為終止條件回傳 0。"""
    assert recursive_sum([]) == 0
    assert recursive_sum([10]) == 10
    assert recursive_sum([10, 20, 30]) == 60


def test_calculate_average():
    """平均值：無資料回傳 None，有資料回傳平均。"""
    assert calculate_average([]) is None
    assert calculate_average([40, 60]) == 50


def test_build_reading():
    """水位換算：距離 200cm 為空（0%）、距離 5cm 為滿（100%）。"""
    empty = build_reading(25, 60, 200)
    assert empty["water_level_percent"] == 0
    assert empty["status"] == "LOW"

    full = build_reading(25, 60, 5)
    assert full["water_level_percent"] == 100
    assert full["status"] == "HIGH"

    half = build_reading(25, 60, 102.5)
    assert half["water_level_percent"] == 50
    assert half["status"] == "NORMAL"


def test_level_statistics():
    """統計：筆數、平均、最大值、最小值正確。"""
    stats = level_statistics([10, 50, 90])
    assert stats == {"count": 3, "average": 50.0, "max": 90, "min": 10}
    assert level_statistics([]) is None


if __name__ == "__main__":
    test_classify_level()
    test_recursive_sum()
    test_calculate_average()
    test_build_reading()
    test_level_statistics()
    print("全部測試通過")
