"""桩模块：EVT-01 活动 / EVT-06 素材版本 / EVT-07 发布回执 / EVT-09 金额授权。

对接真实系统时替换本文件实现（或改为调用对方 API），路由层只依赖
EVENTS / ASSET_VERSIONS / PUBLISH_RECEIPTS / amount_authorized 四个入口。
"""
import os

# EVT-01 活动桩（虚构，固定 UUID，种子与前端活动选择器共用）
EVENTS = [
    {"id": "11111111-1111-4111-8111-111111111111", "name": "2027 亚洲光伏储能博览会（虚构）",
     "timezone": "Asia/Shanghai", "status": "筹备中", "start_date": "2027-03-18", "end_date": "2027-03-20"},
    {"id": "22222222-2222-4222-8222-222222222222", "name": "2027 欧洲新能源展（虚构）",
     "timezone": "Europe/Berlin", "status": "筹备中", "start_date": "2027-05-06", "end_date": "2027-05-08"},
    {"id": "33333333-3333-4333-8333-333333333333", "name": "2027 北美氢能峰会（虚构）",
     "timezone": "America/Chicago", "status": "筹备中", "start_date": "2027-09-14", "end_date": "2027-09-16"},
]

# EVT-06 素材版本桩：approved=False 的版本不可作交付凭证
ASSET_VERSIONS = [
    {"id": "asset-v1", "name": "主视觉海报 v1（虚构）", "approved": True, "version": "v1"},
    {"id": "asset-v2", "name": "主视觉海报 v2（虚构）", "approved": True, "version": "v2"},
    {"id": "asset-v3-draft", "name": "主视觉海报 v3 草稿（虚构）", "approved": False, "version": "v3-draft"},
    {"id": "asset-logo-v1", "name": "合作伙伴 Logo 墙 v1（虚构）", "approved": True, "version": "v1"},
]

# EVT-07 发布回执桩
PUBLISH_RECEIPTS = [
    {"id": "receipt-001", "channel": "微信公众号（虚构）", "title": "合作官宣推文（虚构）",
     "published_at": "2026-12-10T02:00:00Z", "url": "https://example.com/receipts/001"},
    {"id": "receipt-002", "channel": "官网新闻（虚构）", "title": "嘉宾阵容发布（虚构）",
     "published_at": "2026-12-11T02:00:00Z", "url": "https://example.com/receipts/002"},
]

# 活动取消事件不再存进程内存：见 models.EventCancellation（落库，
# POST /stubs/events/{id}/cancel 写入，重启后仍可查待商务确认事项）。


def amount_authorized(request) -> bool:
    """EVT-09 金额授权检查点。

    请求头 X-Amount-Authorized: true/false 优先（测试/联调用），
    否则读环境变量 AMOUNT_AUTHZ_GRANTED（默认 true）。
    无授权时路由层把所有金额字段置 null。
    """
    header = request.headers.get("x-amount-authorized")
    if header is not None:
        return header.strip().lower() in ("true", "1", "yes")
    return os.environ.get("AMOUNT_AUTHZ_GRANTED", "true").strip().lower() in ("true", "1", "yes")
