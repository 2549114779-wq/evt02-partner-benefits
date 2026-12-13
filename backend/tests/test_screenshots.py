"""验收标准 (9)：六页截图齐全——screenshots/ 下六张图存在且每张 >10KB
（合作列表/合作详情/权益与交付验收/到期跟进/年度协议与分期/费用台账）。
截图由前端完成后补齐，本测试先行就位。"""
import os

SCREENSHOTS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "screenshots")
EXPECTED_MIN_COUNT = 6
MIN_SIZE = 10 * 1024


def test_six_screenshots_exist_and_nonempty():
    assert os.path.isdir(SCREENSHOTS_DIR), "screenshots/ 目录不存在"
    images = [f for f in os.listdir(SCREENSHOTS_DIR)
              if f.lower().endswith((".png", ".jpg", ".jpeg"))]
    assert len(images) >= EXPECTED_MIN_COUNT, f"截图不足六张：{images}"
    for name in images:
        size = os.path.getsize(os.path.join(SCREENSHOTS_DIR, name))
        assert size > MIN_SIZE, f"{name} 仅 {size} 字节，未超过 10KB"
