from datetime import date
from typing import Optional, List, Any
from pydantic import BaseModel, StrictInt


class OrgIn(BaseModel):
    name: str
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    note: Optional[str] = None
    created_by: Optional[str] = None


class CooperationIn(BaseModel):
    event_id: str
    org_id: str
    owner: Optional[str] = None
    topic: Optional[str] = None
    stage: str = "推进中"
    next_step: Optional[str] = None
    next_step_date: Optional[date] = None
    evidence_link: Optional[str] = None
    amount_cents: Optional[StrictInt] = None
    currency: Optional[str] = "CNY"
    created_by: Optional[str] = None


class CooperationItemIn(BaseModel):
    title: str
    kind: Optional[str] = None
    note: Optional[str] = None
    created_by: Optional[str] = None


class StageIn(BaseModel):
    stage: str
    evidence_link: Optional[str] = None
    actor: Optional[str] = None


class BenefitIn(BaseModel):
    # direction/quantity/due_date 设 Optional，缺失时业务校验给明确 code
    direction: Optional[str] = None
    benefit_type: Optional[str] = None
    provider: Optional[str] = None
    receiver: Optional[str] = None
    quantity: Optional[StrictInt] = None
    unit: Optional[str] = None
    due_date: Optional[date] = None
    executor: Optional[str] = None
    created_by: Optional[str] = None


class DeliveryIn(BaseModel):
    quantity: StrictInt = 1
    voucher_type: str
    voucher_url: Optional[str] = None
    voucher_ref: Optional[str] = None
    submitted_by: Optional[str] = None


class AcceptIn(BaseModel):
    reviewer: Optional[str] = None


class RejectIn(BaseModel):
    reviewer: Optional[str] = None
    diff: Optional[str] = None


class CancelBenefitIn(BaseModel):
    reason: Optional[str] = None
    actor: Optional[str] = None


class AgreementIn(BaseModel):
    org_id: str
    title: str
    total_quantity: StrictInt
    unit: Optional[str] = None
    amount_cents: Optional[StrictInt] = None
    currency: Optional[str] = "CNY"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    created_by: Optional[str] = None


class AllocationIn(BaseModel):
    event_id: str
    quantity: StrictInt
    note: Optional[str] = None
    created_by: Optional[str] = None


class ReclaimIn(BaseModel):
    confirmed_by: Optional[str] = None


class TransferIn(BaseModel):
    to_event_id: Optional[str] = None
    confirmed_by: Optional[str] = None


class InstallmentIn(BaseModel):
    seq: int
    agreed_amount_cents: Optional[StrictInt] = None
    received_amount_cents: Optional[StrictInt] = None
    currency: Optional[str] = "CNY"
    agreed_date: Optional[date] = None
    received_date: Optional[date] = None
    voucher_url: Optional[str] = None
    created_by: Optional[str] = None


class ExpenseIn(BaseModel):
    event_id: str
    category: str
    budget_amount_cents: Optional[StrictInt] = None
    actual_amount_cents: Optional[StrictInt] = None
    currency: Optional[str] = "CNY"
    voucher_url: Optional[str] = None
    note: Optional[str] = None
    created_by: Optional[str] = None


class ImportCooperationIn(BaseModel):
    """EVT-10 导入单行：金额严格整数分，拒绝小数/字符串金额。"""
    event_id: Optional[str] = None
    org_id: Optional[str] = None
    org_name: Optional[str] = None
    contact_name: Optional[str] = None
    owner: Optional[str] = None
    topic: Optional[str] = None
    stage: str = "推进中"
    next_step: Optional[str] = None
    next_step_date: Optional[date] = None
    evidence_link: Optional[str] = None
    amount_cents: Optional[StrictInt] = None
    currency: Optional[str] = "CNY"
    created_by: Optional[str] = None


class ImportIn(BaseModel):
    items: List[dict[str, Any]] = []
