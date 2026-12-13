"""六个关键页面截图（验收标准 9）。前提：后端 :8000 已种子、前端 :5173 已启动。"""
import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get("FRONTEND_BASE", "http://127.0.0.1:5173")
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "screenshots")
DETAIL_ID = "b0000001-0000-4000-8000-000000000001"  # 种子：已确认合作（星辰传媒）

PAGES = [
    ("01-合作列表.png", "/cooperations"),
    ("02-合作详情.png", f"/cooperations/{DETAIL_ID}"),
    ("03-权益与交付验收.png", "/benefits"),
    ("04-到期跟进.png", "/followups"),
    ("05-年度协议与分期.png", "/agreements"),
    ("06-费用台账.png", "/expenses"),
]

def main():
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        launch_kw = {}
        if os.environ.get("CHROME_PATH"):
            launch_kw["executable_path"] = os.environ["CHROME_PATH"]
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        for name, path in PAGES:
            page.goto(BASE + path, wait_until="networkidle")
            page.wait_for_timeout(800)
            page.screenshot(path=os.path.join(OUT, name), full_page=True)
            print("saved", name)
        browser.close()

if __name__ == "__main__":
    main()
