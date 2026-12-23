from datetime import date, timedelta, datetime, timezone
from fastapi import APIRouter, Depends, Request, Body
from sqlalchemy import select
from ..database import get_db
from .. import models, schemas, stubs
from ..stubs import amount_authorized
from ..serializers import (err, not_found, benefit_out, coop_out, expense_out,
                           audit_out, allocation_out, cancellation_out, iso, clean, evidence_link)

router = APIRouter(tags=["misc"])


# ---------- 桩端点 ----------
@router.get("/stubs/events")
def stub_events(db=Depends(get_db)):
    cancelled = {c.event_id for c in db.scalars(select(models.EventCancellation).where(
        models.EventCancellation.deleted_at.is_(None))).all()}
    return [{**e, "status": "已取消" if e["id"] in cancelled else e["status"]}
            for e in stubs.EVENTS]


@router.post("/stubs/events/{event_id}/cancel")
def stub_cancel_event(event_id: str, db=Depends(get_db)):
    """收到 EVT-01 取消事件：事件本身与待商务确认状态落库（重启不丢），幂等。"""
    if event_id not in {e["id"] for e in stubs.EVENTS}:
        raise not_found("活动")
    cancellation = db.scalar(select(models.EventCancellation).where(
        models.EventCancellation.event_id == event_id,
        models.EventCancellation.status == "待商务确认",
        models.EventCancellation.deleted_at.is_(None)))
    if cancellation is None:
        cancellation = models.EventCancellation(
            event_id=event_id, status="待商务确认", source="evt01-stub")
        db.add(cancellation); db.flush()
    affected = db.scalars(select(models.AgreementAllocation).where(
        models.AgreementAllocation.event_id == event_id,
        models.AgreementAllocation.status == "active",
        models.AgreementAllocation.deleted_at.is_(None))).all()
    for a in affected:
        a.pending_business_confirmation = True
        a.cancellation_id = cancellation.id
    db.commit(); db.refresh(cancellation)
    return {"event_id": event_id, "status": "已取消",
            "cancellation_id": cancellation.id,
            "cancellation_status": cancellation.status,
            "affected_allocations": [allocation_out(a) for a in affected],
            "pending_allocations": [allocation_out(a) for a in affected],
            "note": "取消事件与待确认状态已落库；受影响分配待商务确认后经 reclaim/transfer 处理"}


@router.get("/event-cancellations")
def list_event_cancellations(status: str | None = None, db=Depends(get_db)):
    """查收到的活动取消事件及待商务确认分配（重启后仍在此）。"""
    stmt = select(models.EventCancellation).where(
        models.EventCancellation.deleted_at.is_(None))
    if status:
        stmt = stmt.where(models.EventCancellation.status == status)
    rows = db.scalars(stmt.order_by(models.EventCancellation.received_at)).all()
    return [cancellation_out(db, c) for c in rows]


@router.get("/stubs/asset-versions")
def stub_asset_versions():
    return stubs.ASSET_VERSIONS


@router.get("/stubs/publish-receipts")
def stub_publish_receipts():
    return stubs.PUBLISH_RECEIPTS


# ---------- 到期跟进与汇总 ----------
@router.get("/events/{event_id}/due-followups")
def due_followups(event_id: str, within_days: int = 7, db=Depends(get_db)):
    today = date.today()
    horizon = today + timedelta(days=within_days)
    overdue, upcoming = [], []

    coops = db.scalars(select(models.Cooperation).where(
        models.Cooperation.event_id == event_id,
        models.Cooperation.deleted_at.is_(None),
        models.Cooperation.next_step_date.is_not(None))).all()
    for c in coops:
        if c.stage == "已终止":
            continue
        item = {"type": "cooperation", "id": c.id, "title": c.topic, "stage": c.stage,
                "next_step": c.next_step, "date": iso(c.next_step_date),
                "due_date": iso(c.next_step_date)}
        if c.next_step_date < today:
            overdue.append({**item, "days_overdue": (today - c.next_step_date).days})
        elif c.next_step_date <= horizon:
            upcoming.append({**item, "days_until": (c.next_step_date - today).days})

    benefits = db.scalars(select(models.Benefit).where(
        models.Benefit.event_id == event_id,
        models.Benefit.deleted_at.is_(None),
        models.Benefit.due_date.is_not(None))).all()
    for b in benefits:
        if b.status in ("已验收", "已取消"):
            continue
        item = {"type": "benefit", "id": b.id, "title": b.benefit_type,
                "direction": b.direction, "status": b.status,
                "date": iso(b.due_date), "due_date": iso(b.due_date),
                "benefit": benefit_out(db, b)}
        if b.due_date < today:
            overdue.append({**item, "days_overdue": (today - b.due_date).days})
        elif b.due_date <= horizon:
            upcoming.append({**item, "days_until": (b.due_date - today).days})

    overdue.sort(key=lambda x: x["date"])
    upcoming.sort(key=lambda x: x["date"])
    return {"event_id": event_id, "within_days": within_days,
            "overdue": overdue, "upcoming": upcoming}


@router.get("/events/{event_id}/cooperation-summary")
def cooperation_summary(event_id: str, db=Depends(get_db)):
    today = date.today()
    coops = db.scalars(select(models.Cooperation).where(
        models.Cooperation.event_id == event_id,
        models.Cooperation.deleted_at.is_(None))).all()
    progress = {}
    for c in coops:
        progress[c.stage] = progress.get(c.stage, 0) + 1
    benefits = db.scalars(select(models.Benefit).where(
        models.Benefit.event_id == event_id,
        models.Benefit.deleted_at.is_(None))).all()
    pending = [b for b in benefits if b.status not in ("已验收", "已取消")]
    receivable = [b for b in pending if b.direction == "receivable"]
    payable = [b for b in pending if b.direction == "payable"]
    overdue = [b for b in pending if b.due_date and b.due_date < today]
    return {
        "event_id": event_id,
        "cooperation_progress": progress,
        "receivable": {"count": len(receivable),
                       "items": [benefit_out(db, b) for b in receivable]},
        "payable": {"count": len(payable),
                    "items": [benefit_out(db, b) for b in payable]},
        "pending_benefit_count": len(pending),
        "overdue_count": len(overdue),
        "overdue_items": [benefit_out(db, b) for b in overdue],
    }


# ---------- 费用台账 ----------
@router.get("/expenses")
def list_expenses(request: Request, event_id: str | None = None, db=Depends(get_db)):
    stmt = select(models.Expense).where(models.Expense.deleted_at.is_(None))
    if event_id:
        stmt = stmt.where(models.Expense.event_id == event_id)
    auth = amount_authorized(request)
    return [expense_out(e, auth)
            for e in db.scalars(stmt.order_by(models.Expense.created_at)).all()]


@router.post("/expenses", status_code=201)
def create_expense(body: schemas.ExpenseIn, request: Request, db=Depends(get_db)):
    e = models.Expense(**body.model_dump())
    db.add(e); db.commit(); db.refresh(e)
    return expense_out(e, amount_authorized(request))


@router.get("/events/{event_id}/expense-summary")
def expense_summary(event_id: str, request: Request, db=Depends(get_db)):
    rows = db.scalars(select(models.Expense).where(
        models.Expense.event_id == event_id,
        models.Expense.deleted_at.is_(None))).all()
    auth = amount_authorized(request)
    by_currency = {}
    for e in rows:
        cur = e.currency or "CNY"
        bucket = by_currency.setdefault(cur, {"currency": cur, "count": 0,
                                              "budget_amount_cents": 0,
                                              "actual_amount_cents": 0})
        bucket["count"] += 1
        bucket["budget_amount_cents"] += e.budget_amount_cents or 0
        bucket["actual_amount_cents"] += e.actual_amount_cents or 0
    items = list(by_currency.values())
    if not auth:
        for it in items:
            it["budget_amount_cents"] = None
            it["actual_amount_cents"] = None
    return {"event_id": event_id, "by_currency": items, "items": items}


# ---------- 审计日志 ----------
@router.get("/audit-logs")
def list_audit_logs(entity: str | None = None, entity_id: str | None = None,
                    db=Depends(get_db)):
    stmt = select(models.AuditLog).where(models.AuditLog.deleted_at.is_(None))
    if entity:
        stmt = stmt.where(models.AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(models.AuditLog.entity_id == entity_id)
    return [audit_out(a) for a in
            db.scalars(stmt.order_by(models.AuditLog.created_at)).all()]


# ---------- EVT-10 批量导入写入 ----------
@router.post("/import/cooperations", status_code=201)
def import_cooperations(request: Request, payload=Body(...), db=Depends(get_db)):
    from pydantic import ValidationError
    items = payload.get("items", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise err("import_items_invalid", "导入数据须为 {\"items\": [...]} 或数组")
    event_ids = {e["id"] for e in stubs.EVENTS}
    created = []
    try:
        for idx, raw in enumerate(items, start=1):
            if not isinstance(raw, dict):
                raise err("import_row_invalid", f"第 {idx} 行导入数据不合法：须为对象",
                          row=idx)
            try:
                row = schemas.ImportCooperationIn.model_validate(raw)
            except ValidationError as exc:
                first = exc.errors()[0]
                field = ".".join(str(x) for x in first["loc"]) or "字段"
                raise err("import_row_invalid",
                          f"第 {idx} 行字段 {field} 不合法"
                          "（金额 amount_cents 须为整数分，日期须为 YYYY-MM-DD）",
                          row=idx)
            event_id = clean(row.event_id)
            if not event_id:
                raise err("import_row_invalid", f"第 {idx} 行缺少活动 event_id", row=idx)
            if event_id not in event_ids:
                raise err("event_not_found", f"第 {idx} 行活动不存在：{event_id}", row=idx)
            org_id = clean(row.org_id)
            org_name = clean(row.org_name)
            if org_id:
                org = db.get(models.Org, org_id)
                if not org or org.deleted_at:
                    raise err("org_not_found", f"第 {idx} 行机构不存在：{org_id}", row=idx)
            elif org_name:
                org = db.scalar(select(models.Org).where(
                    models.Org.name == org_name, models.Org.deleted_at.is_(None)))
                if not org:
                    org = models.Org(name=org_name,
                                     contact_name=clean(row.contact_name))
                    db.add(org); db.flush()
                org_id = org.id
            else:
                raise err("import_row_invalid",
                          f"第 {idx} 行缺少机构 org_id 或 org_name", row=idx)
            stage = clean(row.stage) or "推进中"
            try:
                link = evidence_link(row.evidence_link, required=(stage == "已确认"))
            except Exception as exc:
                detail = getattr(exc, "detail", {}) or {}
                raise err(detail.get("code", "evidence_link_required"),
                          f"第 {idx} 行{detail.get('message', '依据链接不合法')}",
                          row=idx)
            c = models.Cooperation(
                event_id=event_id, org_id=org_id, owner=clean(row.owner),
                topic=clean(row.topic), stage=stage, next_step=clean(row.next_step),
                next_step_date=row.next_step_date, evidence_link=link,
                amount_cents=row.amount_cents,
                currency=clean(row.currency) or "CNY",
                created_by=clean(row.created_by) or "evt10-import")
            db.add(c); db.flush()
            created.append(c)
    except Exception:
        db.rollback()  # 整批原子：任一行不合法，整批不落库
        raise
    db.commit()
    auth = amount_authorized(request)
    return {"created_count": len(created),
            "items": [coop_out(c, auth) for c in created]}
