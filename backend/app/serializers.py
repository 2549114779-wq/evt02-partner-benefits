from datetime import datetime, timezone, date
from urllib.parse import urlparse
from fastapi import HTTPException
from sqlalchemy import select, update
from . import models


def err(code, message, **extra):
    return HTTPException(status_code=422,
                         detail={"code": code, "message": message, **extra})


def not_found(what="记录"):
    return HTTPException(status_code=404, detail={"code": "not_found", "message": f"{what}不存在"})


# ---------- 输入校验（统一 strip 后非空，空格不能充当必填项） ----------
def clean(value):
    """字符串去首尾空白；空串/纯空格/None 一律返回 None。"""
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _valid_url(value):
    if any(ch.isspace() for ch in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def clean_link(value, required_code, required_msg, invalid_code, invalid_msg):
    """链接类字段：strip 后为空按必填拒绝，非空须为 http/https URL。返回清洗后的链接。"""
    value = clean(value)
    if value is None:
        raise err(required_code, required_msg)
    if not _valid_url(value):
        raise err(invalid_code, invalid_msg)
    return value


def optional_link(value, invalid_code, invalid_msg):
    """可选链接：空/纯空格视为未提供（None），提供时须为 http/https URL。"""
    value = clean(value)
    if value is not None and not _valid_url(value):
        raise err(invalid_code, invalid_msg)
    return value


def evidence_link(value, required=True):
    if required:
        return clean_link(value, "evidence_link_required", "阶段为已确认时必须提供依据链接",
                          "evidence_link_invalid", "依据链接格式不正确（须为 http/https 链接）")
    return optional_link(value, "evidence_link_invalid",
                         "依据链接格式不正确（须为 http/https 链接）")


def confirmed_by(value):
    value = clean(value)
    if value is None:
        raise err("business_confirmation_required",
                  "回收/转移分配必须经商务确认（confirmed_by 必填）")
    return value


# ---------- 行锁（并发下先锁后算，防超额/重复操作） ----------
def lock_row(db, model, row_id, what="记录"):
    """锁定一行并返回最新状态。

    PostgreSQL 用 SELECT ... FOR UPDATE；SQLite 不支持 FOR UPDATE，
    改用无副作用 UPDATE 先取得写锁（配合 busy_timeout 串行化写事务），
    锁后再读，保证看到的是对方提交后的最新数据。
    """
    if db.bind.dialect.name == "sqlite":
        result = db.execute(
            update(model)
            .where(model.id == row_id, model.deleted_at.is_(None))
            .values(updated_at=model.updated_at))
        if result.rowcount == 0:
            raise not_found(what)
        db.expire_all()
        return db.get(model, row_id)
    row = db.scalar(select(model).where(
        model.id == row_id, model.deleted_at.is_(None)).with_for_update())
    if row is None:
        raise not_found(what)
    return row


def iso(dt):
    if dt is None:
        return None
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return dt.isoformat()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def base(o):
    return {"id": o.id, "created_at": iso(o.created_at), "created_by": o.created_by,
            "updated_at": iso(o.updated_at), "deleted_at": iso(o.deleted_at)}


def org_out(o):
    return {**base(o), "name": o.name, "contact_name": o.contact_name,
            "contact_phone": o.contact_phone, "note": o.note}


def coop_out(c, authorized=True, org_name=None):
    return {**base(c), "event_id": c.event_id, "org_id": c.org_id, "org_name": org_name,
            "owner": c.owner, "topic": c.topic, "stage": c.stage,
            "next_step": c.next_step, "next_step_date": iso(c.next_step_date),
            "evidence_link": c.evidence_link,
            "amount_cents": c.amount_cents if authorized else None,
            "currency": c.currency}


def item_out(i):
    return {**base(i), "cooperation_id": i.cooperation_id, "title": i.title,
            "kind": i.kind, "note": i.note}


def deliveries_of(db, benefit_id):
    return db.scalars(select(models.Delivery).where(
        models.Delivery.benefit_id == benefit_id,
        models.Delivery.deleted_at.is_(None)).order_by(models.Delivery.created_at)).all()


def delivered_qty(db, benefit_id):
    """已提交交付数量合计（含待验收、已验收；已退回不计）。"""
    return sum(d.quantity for d in deliveries_of(db, benefit_id)
               if d.review_status in ("待验收", "已验收"))


def accepted_qty(db, benefit_id):
    return sum(d.quantity for d in deliveries_of(db, benefit_id)
               if d.review_status == "已验收")


def pending_qty(db, benefit_id):
    return sum(d.quantity for d in deliveries_of(db, benefit_id)
               if d.review_status == "待验收")


def is_fulfilled(db, b):
    """兑现条件：已验收数量达标，且不存在仍待验收的有效交付（防提前兑现）。"""
    return accepted_qty(db, b.id) >= b.quantity and pending_qty(db, b.id) == 0


def benefit_out(db, b):
    delivered = delivered_qty(db, b.id)
    fulfilled = b.status == "已验收" and is_fulfilled(db, b)
    if b.status == "已取消":
        display = f"{delivered}／{b.quantity}，已取消"
    elif fulfilled:
        display = f"{delivered}／{b.quantity}，已验收"
    elif delivered == 0:
        display = f"0／{b.quantity}，待交付"
    elif delivered < b.quantity:
        display = f"{delivered}／{b.quantity}，部分交付"
    else:
        display = f"{delivered}／{b.quantity}，待验收"
    return {**base(b), "cooperation_id": b.cooperation_id, "event_id": b.event_id,
            "direction": b.direction, "benefit_type": b.benefit_type,
            "provider": b.provider, "receiver": b.receiver,
            "quantity": b.quantity, "unit": b.unit, "due_date": iso(b.due_date),
            "executor": b.executor, "status": b.status, "cancel_reason": b.cancel_reason,
            "delivered_quantity": delivered, "display_text": display, "fulfilled": fulfilled}


def delivery_out(d):
    return {**base(d), "benefit_id": d.benefit_id, "quantity": d.quantity,
            "voucher_type": d.voucher_type, "voucher_url": d.voucher_url,
            "voucher_ref": d.voucher_ref, "submitted_by": d.submitted_by,
            "review_status": d.review_status, "reviewer": d.reviewer,
            "review_diff": d.review_diff}


def audit_out(a):
    return {**base(a), "entity": a.entity, "entity_id": a.entity_id, "action": a.action,
            "actor": a.actor, "detail": a.detail}


def write_audit(db, entity, entity_id, action, actor=None, detail=None):
    db.add(models.AuditLog(entity=entity, entity_id=entity_id, action=action,
                           actor=actor, detail=detail))


def recompute_benefit_status(db, b):
    if b.status == "已取消":
        return
    delivered = delivered_qty(db, b.id)
    if is_fulfilled(db, b):
        b.status = "已验收"
    elif delivered >= b.quantity:
        b.status = "待验收"
    elif delivered > 0:
        b.status = "部分交付"
    else:
        b.status = "待交付"


def allocations_of(db, agreement_id):
    return db.scalars(select(models.AgreementAllocation).where(
        models.AgreementAllocation.agreement_id == agreement_id,
        models.AgreementAllocation.deleted_at.is_(None))
        .order_by(models.AgreementAllocation.created_at)).all()


def allocation_out(a):
    return {**base(a), "agreement_id": a.agreement_id, "event_id": a.event_id,
            "quantity": a.quantity, "status": a.status, "note": a.note,
            "pending_business_confirmation": bool(a.pending_business_confirmation),
            "cancellation_id": a.cancellation_id}


def agreement_out(db, ag, authorized=True):
    allocs = allocations_of(db, ag.id)
    allocated = sum(a.quantity for a in allocs if a.status == "active")
    return {**base(ag), "org_id": ag.org_id, "title": ag.title,
            "total_quantity": ag.total_quantity, "unit": ag.unit,
            "amount_cents": ag.amount_cents if authorized else None,
            "currency": ag.currency, "start_date": iso(ag.start_date),
            "end_date": iso(ag.end_date),
            "allocated_quantity": allocated,
            "remaining_quantity": ag.total_quantity - allocated}


def installment_out(i, authorized=True):
    return {**base(i), "agreement_id": i.agreement_id, "seq": i.seq,
            "agreed_amount_cents": i.agreed_amount_cents if authorized else None,
            "received_amount_cents": i.received_amount_cents if authorized else None,
            "currency": i.currency, "agreed_date": iso(i.agreed_date),
            "received_date": iso(i.received_date), "voucher_url": i.voucher_url}


def expense_out(e, authorized=True):
    return {**base(e), "event_id": e.event_id, "category": e.category,
            "budget_amount_cents": e.budget_amount_cents if authorized else None,
            "actual_amount_cents": e.actual_amount_cents if authorized else None,
            "currency": e.currency, "voucher_url": e.voucher_url, "note": e.note}


def cancellation_out(db, c):
    affected = db.scalars(select(models.AgreementAllocation).where(
        models.AgreementAllocation.cancellation_id == c.id,
        models.AgreementAllocation.deleted_at.is_(None))).all()
    return {**base(c), "event_id": c.event_id, "status": c.status,
            "source": c.source, "reason": c.reason,
            "received_at": iso(c.received_at), "resolved_at": iso(c.resolved_at),
            "affected_allocations": [allocation_out(a) for a in affected],
            "pending_allocations": [allocation_out(a) for a in affected
                                    if a.pending_business_confirmation]}
