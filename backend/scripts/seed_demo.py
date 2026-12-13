"""虚构种子数据（幂等：按固定 UUID 判断，重复跑不重复建）。

用法：cd backend && .venv/bin/python scripts/seed_demo.py
活动 3（桩固定 UUID）/ 机构 6 / 合作 8 / 权益 12（待收待交各半，
含 1 笔 1/2 部分交付、1 笔已验收）/ 年度协议 1 份关联 3 场 /
分期 3 / 费用 10。全部为虚构演示数据。
"""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, engine, SessionLocal  # noqa: E402
from app import models  # noqa: E402
from app.stubs import EVENTS  # noqa: E402

E1, E2, E3 = (e["id"] for e in EVENTS)
TODAY = date.today()


def uid(prefix, n):
    return f"{prefix}{n:04d}-0000-4000-8000-000000000000"[:36]


def get_or_create(db, model, id_, **kw):
    obj = db.get(model, id_)
    if obj:
        return obj, False
    obj = model(id=id_, **kw)
    db.add(obj)
    db.flush()
    return obj, True


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    created = 0

    org_names = ["星辰传媒（虚构）", "蓝海协会（虚构）", "云杉科技（虚构）",
                 "远航展览（虚构）", "青禾基金会（虚构）", "极光实验室（虚构）"]
    orgs = []
    for i, name in enumerate(org_names, 1):
        o, new = get_or_create(db, models.Org, f"a000000{i}-0000-4000-8000-00000000000{i}",
                               name=name, contact_name=f"联系人{i}（虚构）",
                               contact_phone=f"1380000000{i}", note="虚构种子机构",
                               created_by="seed")
        orgs.append(o); created += new

    coop_specs = [
        # event, org_idx, stage, topic, next_step_days, evidence
        (E1, 0, "已确认", "主论坛嘉宾与 Logo 露出合作（虚构）", 3, "https://example.com/evidence/1"),
        (E1, 1, "已确认", "Workshop 专场合作（虚构）", 5, "https://example.com/evidence/2"),
        (E1, 2, "推进中", "展位互换洽谈（虚构）", 2, None),
        (E1, 3, "已沟通", "传播资源置换（虚构）", -2, None),
        (E2, 4, "已确认", "圆桌嘉宾与资源引荐（虚构）", 6, "https://example.com/evidence/5"),
        (E2, 5, "推进中", "实验室开放日联动（虚构）", 10, None),
        (E3, 0, "已沟通", "氢能专场分享（虚构）", 4, None),
        (E3, 1, "已终止", "已终止的旧合作（虚构）", -5, None),
    ]
    coops = []
    for i, (event_id, oi, stage, topic, days, evidence) in enumerate(coop_specs, 1):
        c, new = get_or_create(
            db, models.Cooperation, f"b000000{i}-0000-4000-8000-00000000000{i}",
            event_id=event_id, org_id=orgs[oi].id, owner="我方对接人（虚构）",
            topic=topic, stage=stage, next_step="跟进确认细节（虚构）",
            next_step_date=TODAY + timedelta(days=days), evidence_link=evidence,
            amount_cents=500000 * i, currency="CNY", created_by="seed")
        coops.append(c); created += new

    item_specs = [
        (0, "主论坛主题分享", "分享"), (0, "Logo 墙露出", "Logo露出"),
        (1, "Workshop 专场", "Workshop"), (2, "标准展位", "展位"),
        (4, "圆桌嘉宾席位", "圆桌嘉宾"), (4, "客户资源引荐", "资源引荐"),
    ]
    for i, (ci, title, kind) in enumerate(item_specs, 1):
        _, new = get_or_create(
            db, models.CooperationItem, f"c000000{i}-0000-4000-8000-00000000000{i}",
            cooperation_id=coops[ci].id, title=f"{title}（虚构）", kind=kind,
            note="虚构拟合作内容", created_by="seed")
        created += new

    # 权益 12：待收 6 / 待交 6；第 1 笔 1/2 部分交付，第 2 笔已验收
    benefit_specs = [
        # coop_idx, direction, type, qty, unit, due_days, status
        (0, "receivable", "嘉宾席位", 2, "席", 5, "部分交付"),
        (0, "payable", "Logo露出", 1, "处", -1, "已验收"),
        (0, "payable", "传播", 3, "篇", 6, "待交付"),
        (1, "receivable", "Workshop", 1, "场", 7, "待交付"),
        (1, "payable", "展位", 1, "个", 12, "待交付"),
        (1, "receivable", "传播", 2, "篇", -3, "待交付"),
        (4, "receivable", "嘉宾席位", 1, "席", 4, "待交付"),
        (4, "payable", "资源引荐", 5, "家", 9, "待交付"),
        (4, "receivable", "资源引荐", 3, "家", 15, "待交付"),
        (0, "receivable", "展位", 1, "个", 20, "待交付"),
        (1, "payable", "Logo露出", 2, "处", 3, "待交付"),
        (4, "payable", "传播", 4, "篇", -2, "待交付"),
    ]
    benefits = []
    for i, (ci, direction, btype, qty, unit, days, status) in enumerate(benefit_specs, 1):
        coop = coops[ci]
        b, new = get_or_create(
            db, models.Benefit, f"d0000000-0000-4000-8000-{i:012d}",
            cooperation_id=coop.id, event_id=coop.event_id, direction=direction,
            benefit_type=btype, provider="提供方（虚构）", receiver="接收方（虚构）",
            quantity=qty, unit=unit, due_date=TODAY + timedelta(days=days),
            executor="执行人（虚构）", status=status, created_by="seed")
        benefits.append(b); created += new

    # 部分交付凭证：1/2
    _, new = get_or_create(
        db, models.Delivery, "e0000001-0000-4000-8000-000000000001",
        benefit_id=benefits[0].id, quantity=1, voucher_type="link",
        voucher_url="https://example.com/vouchers/partial-1",
        submitted_by="提交人（虚构）", review_status="待验收", created_by="seed")
    created += new
    # 已验收凭证
    _, new = get_or_create(
        db, models.Delivery, "e0000002-0000-4000-8000-000000000002",
        benefit_id=benefits[1].id, quantity=1, voucher_type="asset_version",
        voucher_ref="asset-logo-v1", submitted_by="提交人（虚构）",
        review_status="已验收", reviewer="验收人（虚构）", created_by="seed")
    created += new

    # 年度协议 1 份，分配到 3 场活动（总量 10，已分配 3+2+2=7，剩余 3）
    ag, new = get_or_create(
        db, models.AnnualAgreement, "f0000001-0000-4000-8000-000000000001",
        org_id=orgs[0].id, title="2027 年度战略合作协议（虚构）", total_quantity=10,
        unit="场次", amount_cents=120000000, currency="CNY",
        start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), created_by="seed")
    created += new
    for i, (event_id, qty) in enumerate([(E1, 3), (E2, 2), (E3, 2)], 1):
        _, new = get_or_create(
            db, models.AgreementAllocation, f"f100000{i}-0000-4000-8000-00000000000{i}",
            agreement_id=ag.id, event_id=event_id, quantity=qty, status="active",
            note="虚构分配", created_by="seed")
        created += new
    for i in range(1, 4):
        _, new = get_or_create(
            db, models.Installment, f"f200000{i}-0000-4000-8000-00000000000{i}",
            agreement_id=ag.id, seq=i, agreed_amount_cents=40000000,
            received_amount_cents=40000000 if i == 1 else 0, currency="CNY",
            agreed_date=date(2027, i * 3, 1),
            received_date=date(2027, 3, 2) if i == 1 else None,
            voucher_url="https://example.com/vouchers/installment-1" if i == 1 else None,
            created_by="seed")
        created += new

    categories = ["场地", "搭建", "嘉宾差旅", "物料印刷", "传播投放"]
    for i in range(1, 11):
        _, new = get_or_create(
            db, models.Expense, f"f3000000-0000-4000-8000-{i:012d}",
            event_id=[E1, E2, E3][i % 3], category=categories[i % len(categories)],
            budget_amount_cents=100000 * i, actual_amount_cents=90000 * i,
            currency="CNY" if i % 4 else "USD",
            voucher_url=f"https://example.com/vouchers/expense-{i}",
            note="虚构费用", created_by="seed")
        created += new

    db.commit()
    counts = {m.__tablename__: db.query(m).count() for m in
              [models.Org, models.Cooperation, models.Benefit,
               models.AnnualAgreement, models.Installment, models.Expense]}
    print(f"seed done, newly created rows: {created}, totals: {counts}")
    db.close()


if __name__ == "__main__":
    main()
