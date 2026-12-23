# EVT-02 合作资源与权益

合作推进、权益（待收/待交）分次交付与验收、到期跟进、年度协议分配与分期、费用台账。
后端 FastAPI + SQLAlchemy 2 + Alembic；前端 React + TypeScript + Vite（简体中文桌面管理页）。
种子数据全部为虚构演示数据。

## 运行方式一：本地 venv + SQLite（最快）

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head                 # 先迁移建表（记录 Alembic 版本）
.venv/bin/python scripts/seed_demo.py          # 再灌虚构种子，幂等可重复跑
.venv/bin/uvicorn app.main:app --port 8000     # 最后启动，API: http://localhost:8000/docs
```

前端：

```bash
cd frontend && npm install && npm run dev      # http://localhost:5173
# 生产构建：npm run build && npm run preview
# 换后端地址：VITE_API_BASE=http://localhost:8000 npm run dev
```

## 运行方式二：Docker Compose（PostgreSQL 16）

```bash
docker compose up --build
# frontend http://localhost:5173 / backend http://localhost:8000 / postgres localhost:5432
```

后端容器启动时自动执行 `alembic upgrade head` 并灌入虚构种子。

## 配置（只从环境变量读）

| 变量 | 默认 | 说明 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./evt02.db` | 可切 `postgresql+psycopg://user:pass@host:5432/db` |
| `AMOUNT_AUTHZ_GRANTED` | `true` | 金额授权桩开关（EVT-09），见下 |
| `VOUCHER_DIR` | — | 凭证文件目录（预留） |
| `VITE_API_BASE` | `http://localhost:8000` | 前端 API 地址 |

数据库迁移：`cd backend && .venv/bin/alembic upgrade head`（`alembic/env.py` 读 `DATABASE_URL`）。

## 验证命令

```bash
cd backend
.venv/bin/python -m pytest -v tests/ --ignore=tests/test_screenshots.py   # 后端测试
.venv/bin/python -m pytest -v tests/test_screenshots.py                   # 六页截图齐全后跑
curl http://localhost:8000/health
curl http://localhost:8000/stubs/events
```

测试库隔离：pytest 默认使用独立临时 SQLite，**不会**使用运行环境的 `DATABASE_URL`，
因此不会触碰业务数据（fixture 会重建全部业务表）。要在 PostgreSQL 上跑测试，
请显式设置专用测试库，例如
`TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/evt02_test .venv/bin/python -m pytest -v tests/`
——切勿把 `TEST_DATABASE_URL` 指向业务库。

## 种子数据

`backend/scripts/seed_demo.py`：活动 3 场（桩固定 UUID）、机构 6 家、合作 8 条（各阶段）、
拟合作内容 6 条、权益 12 笔（待收/待交各半，含 1 笔「1／2，部分交付」、1 笔已验收）、
年度协议 1 份分配到 3 场活动、分期 3 期、费用 10 条。按固定 UUID 判断，重复跑不重复建。

## curl 示例

```bash
# 活动汇总（阶段计数 / 待收待交 / 逾期）
curl http://localhost:8000/events/11111111-1111-4111-8111-111111111111/cooperation-summary

# 到期跟进（逾期 + 7 天内）
curl "http://localhost:8000/events/11111111-1111-4111-8111-111111111111/due-followups?within_days=7"

# 待收权益筛选
curl "http://localhost:8000/benefits?direction=receivable"

# 改已确认无依据链接 -> 422 evidence_link_required
curl -X PATCH http://localhost:8000/cooperations/<id>/stage \
  -H 'Content-Type: application/json' -d '{"stage":"已确认"}'

# 无金额授权时金额字段为 null
curl http://localhost:8000/expenses -H 'X-Amount-Authorized: false'
```

## 金额授权开关（EVT-09 检查点）

- 环境变量 `AMOUNT_AUTHZ_GRANTED`（默认 `true`）为桩开关；
- 请求头 `X-Amount-Authorized: true/false` 可覆盖（联调/测试用）；
- 无授权时合作、年度协议、分期、费用台账的所有金额字段返回 `null`，非金额字段正常；
- 金额一律整数「分」+ `currency` 字段存储。
- 替换方式：真实 EVT-09 权限服务接入时，改 `backend/app/stubs.py` 的 `amount_authorized(request)`
  为调用权限服务/校验令牌，路由层无需改动。

## 与其他 EVT 的对接点（桩在 backend/app/stubs.py）

| 对接 | 本单提供的桩/接口 | 替换方式 |
|---|---|---|
| EVT-01 活动 | `GET /stubs/events`（3 场虚构活动，固定 UUID）；`POST /stubs/events/{id}/cancel` 模拟收到活动取消事件：事件与待商务确认状态落库（`event_cancellations` 表 + 分配 `pending_business_confirmation`），`GET /event-cancellations?status=待商务确认` 可查，服务重启不丢；商务确认后走 `/allocations/{id}/reclaim` 或 `/transfer`，全部处理完取消事件置「已处理」 | 活动列表改调 EVT-01 API；取消改为订阅 EVT-01 事件后调用同一落库处理逻辑 |
| EVT-06 素材 | `GET /stubs/asset-versions`（含 `approved` 布尔）；交付选用未审核版本返回 422 `asset_not_approved` | 改调 EVT-06 素材版本查询，校验逻辑不变 |
| EVT-07 发布 | `GET /stubs/publish-receipts`；交付凭证 `voucher_type=publish_receipt` 按回执 id 校验 | 改调 EVT-07 回执查询 |
| EVT-09 权限 | 金额授权检查点，见上节 | 改 `amount_authorized()` 实现 |
| EVT-10 导入 | `POST /import/cooperations` 批量写入（`{"items":[...]}`，支持 `org_name` 自动建机构）；导入管线归 EVT-10 | EVT-10 管线直接调用该接口 |
| EVT-03/04/07 查询 | `GET /cooperations?event_id=`、`GET /benefits?event_id=&direction=` 对外查询 | 已是正式接口，无需替换 |

## 业务规则速记

- 合作改「已确认」必须有依据链接，否则 422；阶段变更不自动生成权益；已终止不可再改。
- 权益只能由已确认合作生成，且方向/数量/期限必填（缺失分别返回明确 code）。
- 分次交付：`display_text` 如「1／2，部分交付」；交付后状态自动重算；退回必填差异说明且原凭证保留可查。
- 年度协议三数守恒：总量 = 已分配 + 剩余；超额分配 422；回收/转移必须商务确认。
- 所有业务表软删除（`deleted_at`）、UUID 主键、时间 UTC 输出。

## 前端

React + TypeScript + Vite，简体中文桌面管理页，数据全部走后端 API（无硬编码业务数据）。
顶部导航 6 页签 + 活动选择器（活动列表来自 `GET /stubs/events`，选择记在 localStorage）。

| 页面 | 路由 | 内容 |
|---|---|---|
| 合作列表 | `/cooperations` | 阶段筛选、合作表格、新建合作（选已有机构或新建机构） |
| 合作详情 | `/cooperations/:id` | 阶段流转（已确认需依据链接）、拟合作内容、生成权益 |
| 权益与交付验收 | `/benefits` | 待收/待交筛选、`display_text`（如「1／2，部分交付」）、分次交付（凭证可选 EVT-06 素材版本/EVT-07 回执）、验收/退回填差异/取消填原因 |
| 到期跟进 | `/followups` | 汇总卡片（待收/待交/待兑现/逾期）+ 逾期组/即将到期组 |
| 年度协议与分期 | `/agreements` | 约定/已分配/剩余三数、分配明细、收回/转移、分期收款 |
| 费用台账 | `/expenses` | 按活动费用列表、按币种汇总、新增费用 |

金额由「分」格式化为元显示；无金额授权（字段为 `null`）时显示「无权限查看」。
后端 422 错误的中文 `detail.message` 直接展示在页面上。

关键页面截图在 `screenshots/`（6 张，验收标准 9）：合作列表、合作详情、
权益与交付验收、到期跟进、年度协议与分期、费用台账。
复现截图（后端 8000 + 前端 5173 已启动时）：

```bash
cd backend && .venv/bin/pip install playwright && .venv/bin/playwright install chromium
.venv/bin/python scripts/screenshot.py
```

## PostgreSQL 16 验证（返工 round 1 实跑）

2026-12-23 在 PostgreSQL 16.2 上实跑：空库 `alembic upgrade head`
（含 `b7c9d1e2f304` 取消事件落库迁移）后，全部后端契约测试通过
（含新增的「取消事件与待商务确认状态重启后仍在」用例）。
完整命令与输出见 `evidence/pg16-verification-20261223.log`。

复现（docker compose 起 PostgreSQL 16 后）：

```bash
cd backend
DATABASE_URL=postgresql+psycopg://evt02:evt02@localhost:5432/evt02 .venv/bin/alembic upgrade head
TEST_DATABASE_URL=postgresql+psycopg://evt02:evt02@localhost:5432/evt02_test .venv/bin/python -m pytest -v tests/ --ignore=tests/test_screenshots.py
```

> 测试会 drop/create 业务表，`TEST_DATABASE_URL` 必须指向专用测试库，勿指向业务库。
