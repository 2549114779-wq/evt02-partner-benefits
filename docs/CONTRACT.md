# EVT-02 合作资源与权益 — 实现契约（协调者定版 2026-12-13）

交付目录：~/workspace/clawhunt-evt02/
- backend/ FastAPI + SQLAlchemy 2 + Alembic；DATABASE_URL 环境变量，默认 sqlite:///./evt02.db，可切 postgresql+psycopg://
- frontend/ React + TypeScript + Vite，简体中文桌面管理页
- tests/ 在 backend/tests/，9 个文件按提案命名
- scripts/seed_demo.py（backend/scripts/）
- docker-compose.yml（PG16+backend+frontend）、README.md、screenshots/

## 通用约定
- 所有业务表：id UUID(str)、created_at、created_by、updated_at、deleted_at（软删除，查询默认过滤 deleted_at IS NULL）
- 单场活动数据带 event_id（UUID str，引用 EVT-01 桩活动）
- 时间存 UTC（ISO8601 带 Z 输出）；金额整数「分」+ currency 字段
- 配置只从环境变量读：DATABASE_URL、AMOUNT_AUTHZ_GRANTED（桩开关，默认 true）、VOUCHER_DIR
- 错误响应：HTTP 422 + {"detail":{"code":"...","message":"中文..."}}，业务拒绝统一 422
- 金额授权检查点：请求头 X-Amount-Authorized: true/false 可覆盖桩开关（测试用）；无授权时所有金额字段返回 null（合作/分期/台账/协议金额），非金额字段正常

## 实体与表
- org：name, contact_name, contact_phone, note；name 查重（POST 同名返回已有并带 merged=true？简化：同名 422 code=org_duplicate，另提供 GET /orgs?q= 搜索复用）
- cooperation：event_id, org_id, owner（我方对接人）, topic（洽谈内容）, stage（推进中/已沟通/已确认/已终止）, next_step, next_step_date, evidence_link（依据链接）, amount_cents（可空）, currency
- cooperation_item（拟合作内容）：cooperation_id, title, kind（Workshop/圆桌嘉宾/分享/展位/其他）, note
- benefit（权益/履约项）：cooperation_id, event_id, direction（receivable=我方待收 / payable=我方待交）, benefit_type（嘉宾席位/Workshop/展位/Logo露出/传播/资源引荐）, provider, receiver, quantity(int), unit, due_date（期限/约定日期）, executor（执行人）, status（待交付/部分交付/待验收/已验收/已取消）, cancel_reason
  - 派生：delivered_quantity（已验收+待验收？口径：已提交交付数量合计，含待验收；退回的不计）、display_text 如「1／2，部分交付」、fulfilled(bool，仅已验收且 delivered>=quantity)
- delivery（分次交付）：benefit_id, quantity, voucher_type（link/image/asset_version/publish_receipt）, voucher_url, voucher_ref（素材版本id/回执id）, submitted_by, review_status（待验收/已验收/已退回）, reviewer, review_diff（退回差异）
- audit_log：entity, entity_id, action, actor, detail, created_at（验收/退回/取消/阶段变更写日志）
- annual_agreement：org_id, title, total_quantity, unit, amount_cents, currency, start_date, end_date
- agreement_allocation：agreement_id, event_id, quantity, status（active/reclaimed/transferred）, note
  - 派生：allocated_quantity=active分配合计，remaining=total-allocated
- installment（分期收款）：agreement_id, seq, agreed_amount_cents, received_amount_cents, currency, agreed_date, received_date, voucher_url
- expense（费用台账）：event_id, category, budget_amount_cents, actual_amount_cents, currency, voucher_url, note

## 桩（backend/app/stubs.py，README 写对接点）
- EVT-01：GET /stubs/events 返回虚构活动列表（3 场，含 id/name/timezone/status）；POST /stubs/events/{id}/cancel 模拟取消事件 → 标记该活动分配待处理（返回受影响 allocation 列表），商务确认走 agreement 接口 reclaim/transfer
- EVT-06：GET /stubs/asset-versions 返回素材版本（含 approved 布尔）；交付选用未审核版本 → 422 code=asset_not_approved
- EVT-07：GET /stubs/publish-receipts 返回发布回执列表
- EVT-09：amount_authorized(request) 检查点；X-Amount-Authorized 头优先，否则环境变量
- EVT-10：POST /import/cooperations 批量写入接口（本单提供写入，管线归 EVT-10）
- 对外查询：GET /cooperations?event_id=、GET /benefits?event_id=&direction= 供 EVT-03/04/07

## API 端点
- GET/POST /orgs，GET /orgs/{id}
- GET/POST /cooperations（filter: event_id, stage, org_id），GET /cooperations/{id}（含 items、benefits）
- POST /cooperations/{id}/items 拟合作内容
- PATCH /cooperations/{id}/stage {stage, evidence_link?}：改已确认无 evidence_link（请求或已有）→422 code=evidence_link_required；阶段变更不生成 benefit；已终止不可再改（422）
- POST /cooperations/{id}/benefits {direction,benefit_type,provider,receiver,quantity,unit,due_date,executor}：合作未已确认→422 code=cooperation_not_confirmed；direction/quantity/due_date 缺失→422（pydantic 校验或业务码 benefit_incomplete；为测四种情形，字段设 Optional 后业务校验给明确 code：direction_required/quantity_required/due_date_required）
- GET /benefits（filter event_id,direction,status），GET /benefits/{id}（含 deliveries、display_text）
- POST /benefits/{id}/deliveries {quantity,voucher_type,voucher_url?,voucher_ref?,submitted_by}：校验凭证来源；交付后 benefit 状态：delivered<quantity→部分交付，>=quantity→待验收；已取消/已验收不可交付 422
- POST /deliveries/{id}/accept {reviewer}：验收；benefit 全部交付已验收且数量达标→已验收 fulfilled=true；写 audit
- POST /deliveries/{id}/reject {reviewer,diff}：diff 必填否则422 code=review_diff_required；原凭证保留可查；benefit 状态回退重算；写 audit
- POST /benefits/{id}/cancel {reason}：reason 必填422；status=已取消
- GET /events/{event_id}/due-followups?within_days=7：合作 next_step_date + benefit due_date，含 overdue 与 upcoming 两组（已终止/已验收/已取消排除）
- GET /events/{event_id}/cooperation-summary：{cooperation_progress:{stage计数}, receivable:{count,items}, payable:{count,items}, pending_benefit_count, overdue_count, overdue_items}
- GET/POST /annual-agreements，GET /annual-agreements/{id}（含 allocations、installments、三数）
- POST /annual-agreements/{id}/allocations {event_id,quantity}：超剩余→422 code=allocation_exceeds_remaining
- POST /allocations/{id}/reclaim {confirmed_by}、POST /allocations/{id}/transfer {to_event_id,confirmed_by}：商务确认必填
- POST /annual-agreements/{id}/installments，GET 同
- GET/POST /expenses?event_id=，GET /events/{event_id}/expense-summary（按币种汇总预算/实际）
- GET /audit-logs?entity=&entity_id=

## 种子数据（scripts/seed_demo.py，虚构）
活动3场（桩固定UUID）、机构6家、合作8条（各阶段）、拟合作内容若干、权益12笔（待收待交各半，含1笔1/2部分交付、1笔已验收）、年度协议1份关联3场活动、分期3期、费用10条。幂等：重复跑不重复建（按固定UUID/名称判断）。

## 测试（backend/tests/，pytest + TestClient，临时SQLite）
test_cooperation_stage.py(1) / test_benefit_guard.py(2) / test_delivery_acceptance.py(3) / test_voucher_sources.py(4) / test_due_and_summary.py(5) / test_annual_agreement.py(6) / test_installments_expenses.py(7) / test_amount_authz.py(8) / test_screenshots.py(9，校验 screenshots/ 六图存在且>10KB)
每文件 docstring 写明对应验收标准原文。

## 前端页面（6 页截图）
1. 合作列表 /cooperations 2. 合作详情 /cooperations/:id 3. 权益与交付验收 /benefits 4. 到期跟进 /followups 5. 年度协议与分期 /agreements 6. 费用台账 /expenses
- Vite dev 5173，API base 环境变量 VITE_API_BASE 默认 http://localhost:8000；顶部导航+活动选择器（桩活动）
- 数据全走后端 API（种子数据），无硬编码假数据（活动列表走 /stubs/events）
- 样式：简洁管理后台，中文，状态徽标颜色区分；display_text 原样展示「1／2，部分交付」
