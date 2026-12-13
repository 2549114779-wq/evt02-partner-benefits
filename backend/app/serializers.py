from datetime import datetime, timezone, date
from fastapi import HTTPException
from sqlalchemy import select
from . import models


def err(code, message):
    return HTTPException(status_code=422, detail={"code": code, "message": message})


def not_found(what="记录"):
    return HTTPException(status_code=404, detail={"code": "not_found", "message": f"{what}不存在"})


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


def benefit_out(db, b):
    delivered = delivered_qty(db, b.id)
    fulfilled = b.status == "已验收" and delivered >= b.quantity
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
    accepted = accepted_qty(db, b.id)
    if accepted >= b.quantity and delivered >= b.quantity:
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
            "quantity": a.quantity, "status": a.status, "note": a.note}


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
