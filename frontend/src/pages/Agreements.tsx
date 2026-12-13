import { useEffect, useState } from 'react';
import { api, asList, errMsg } from '../api';
import {
  Badge, Empty, ErrorBox, Loading, Modal, Money, fmtDate, useEvent, useFetch, yuanToCents,
} from '../components';
import type { Allocation, AnnualAgreement, Installment, Org } from '../types';

export default function Agreements() {
  const { events, eventId, eventName } = useEvent();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [actionError, setActionError] = useState('');
  const [okMsg, setOkMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  const listQ = useFetch(
    () => api.get<unknown>('/annual-agreements').then((d) => asList<AnnualAgreement>(d)),
    [],
  );
  const orgsQ = useFetch(
    () => api.get<unknown>('/orgs').then((d) => asList<Org>(d)).catch(() => [] as Org[]),
    [],
  );

  // 默认选中第一份协议
  useEffect(() => {
    if (!selectedId && listQ.data?.length) setSelectedId(listQ.data[0].id);
  }, [listQ.data, selectedId]);

  const detailQ = useFetch(
    () => (selectedId
      ? api.get<AnnualAgreement>(`/annual-agreements/${selectedId}`)
      : Promise.resolve(null)),
    [selectedId],
  );
  const a = detailQ.data;
  const orgName = (x?: AnnualAgreement | null) =>
    x?.org?.name ?? x?.org_name ??
    orgsQ.data?.find((o) => o.id === x?.org_id)?.name ?? '—';

  async function run(fn: () => Promise<unknown>, ok: string): Promise<boolean> {
    setBusy(true); setActionError(''); setOkMsg('');
    try {
      await fn();
      setOkMsg(ok);
      listQ.reload(); detailQ.reload();
      return true;
    } catch (e) { setActionError(errMsg(e)); return false; } finally { setBusy(false); }
  }

  // 新建协议
  const [cf, setCf] = useState({
    org_id: '', title: '', total_quantity: '', unit: '', amount_yuan: '',
    currency: 'CNY', start_date: '', end_date: '',
  });
  const setC = (k: keyof typeof cf) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setCf({ ...cf, [k]: e.target.value });

  // 新增分配
  const [alloc, setAlloc] = useState({ event_id: '', quantity: '', note: '' });
  // 收回 / 转移弹窗
  const [allocAction, setAllocAction] = useState<{ alloc: Allocation; action: 'reclaim' | 'transfer' } | null>(null);
  const [confirmedBy, setConfirmedBy] = useState('');
  const [toEventId, setToEventId] = useState('');

  // 新增分期
  const [inst, setInst] = useState({
    seq: '', agreed_yuan: '', received_yuan: '', currency: 'CNY',
    agreed_date: '', received_date: '', voucher_url: '',
  });
  const setI = (k: keyof typeof inst) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setInst({ ...inst, [k]: e.target.value });

  const allocations = a?.allocations ?? [];
  const installments = a?.installments ?? [];
  const allocated = a?.allocated_quantity ??
    allocations.filter((x) => x.status === 'active').reduce((sum, x) => sum + x.quantity, 0);
  const remaining = a?.remaining ?? a?.remaining_quantity ??
    (a ? a.total_quantity - allocated : 0);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>年度协议与分期</h1>
          <div className="sub">年度总量分配到各场活动；活动取消时经商务确认收回或转移</div>
        </div>
        <button className="btn" onClick={() => setShowCreate(!showCreate)}>
          {showCreate ? '收起表单' : '＋ 新建年度协议'}
        </button>
      </div>

      {actionError && <ErrorBox msg={actionError} />}
      {okMsg && <div className="ok-box">{okMsg}</div>}

      {showCreate && (
        <form className="card" onSubmit={async (e) => {
          e.preventDefault();
          const ok = await run(async () => {
            const created = await api.post<AnnualAgreement>('/annual-agreements', {
              org_id: cf.org_id,
              title: cf.title,
              total_quantity: Number(cf.total_quantity) || 0,
              unit: cf.unit || null,
              amount_cents: yuanToCents(cf.amount_yuan),
              currency: cf.currency,
              start_date: cf.start_date || null,
              end_date: cf.end_date || null,
            });
            setSelectedId(created.id);
          }, '年度协议已创建');
          if (ok) setShowCreate(false);
        }}>
          <h2>新建年度协议</h2>
          <div className="form-grid">
            <div className="field"><label>机构 *</label>
              <select required value={cf.org_id} onChange={setC('org_id')}>
                <option value="">请选择机构</option>
                {(orgsQ.data ?? []).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select></div>
            <div className="field wide"><label>协议名称 *</label>
              <input required value={cf.title} onChange={setC('title')} placeholder="如：2027 年度战略合作协议" /></div>
            <div className="field"><label>约定总量 *</label>
              <input required type="number" min="1" step="1" value={cf.total_quantity} onChange={setC('total_quantity')} /></div>
            <div className="field"><label>单位</label>
              <input value={cf.unit} onChange={setC('unit')} placeholder="如：个席位 / 场" /></div>
            <div className="field"><label>协议金额（元）</label>
              <input type="number" min="0" step="0.01" value={cf.amount_yuan} onChange={setC('amount_yuan')} /></div>
            <div className="field"><label>币种</label>
              <select value={cf.currency} onChange={setC('currency')}>
                <option value="CNY">CNY 人民币</option>
                <option value="USD">USD 美元</option>
                <option value="EUR">EUR 欧元</option>
              </select></div>
            <div className="field"><label>开始日期</label>
              <input type="date" value={cf.start_date} onChange={setC('start_date')} /></div>
            <div className="field"><label>结束日期</label>
              <input type="date" value={cf.end_date} onChange={setC('end_date')} /></div>
          </div>
          <div className="btn-row" style={{ marginTop: 14 }}>
            <button className="btn" type="submit" disabled={busy}>创建协议</button>
          </div>
        </form>
      )}

      <div className="split">
        <div>
          {listQ.loading ? <Loading /> : listQ.error ? (
            <ErrorBox msg={listQ.error} onRetry={listQ.reload} />
          ) : !listQ.data?.length ? (
            <div className="card"><Empty text="暂无年度协议" /></div>
          ) : listQ.data.map((x) => (
            <div key={x.id}
              className={`list-item ${x.id === selectedId ? 'active' : ''}`}
              onClick={() => setSelectedId(x.id)}>
              <strong>{x.title}</strong>
              <div className="muted small" style={{ marginTop: 4 }}>
                {orgName(x)} · 约定 {x.total_quantity}{x.unit ? ` ${x.unit}` : ''}
                {' · '}{fmtDate(x.start_date)} ~ {fmtDate(x.end_date)}
              </div>
              <div className="small" style={{ marginTop: 4 }}>
                <Money cents={x.amount_cents} currency={x.currency} />
              </div>
            </div>
          ))}
        </div>

        <div>
          {!selectedId ? (
            <div className="card"><Empty text="请选择左侧协议查看分配与分期" /></div>
          ) : detailQ.loading ? <Loading /> : detailQ.error ? (
            <ErrorBox msg={detailQ.error} onRetry={detailQ.reload} />
          ) : a ? (
            <>
              <div className="card">
                <h2>{a.title}</h2>
                <div className="muted small">
                  {orgName(a)} · {fmtDate(a.start_date)} ~ {fmtDate(a.end_date)}
                  {' · '}协议金额 <Money cents={a.amount_cents} currency={a.currency} />
                </div>
                <div className="three-nums">
                  <div><div className="num">{a.total_quantity}</div><div className="lbl">约定总量{a.unit ? `（${a.unit}）` : ''}</div></div>
                  <div><div className="num">{allocated}</div><div className="lbl">已分配</div></div>
                  <div><div className="num" style={{ color: remaining > 0 ? '#0f766e' : '#b91c1c' }}>{remaining}</div><div className="lbl">剩余可分配</div></div>
                </div>
                <div className="progress">
                  <div style={{ width: `${a.total_quantity > 0 ? Math.min(100, (allocated / a.total_quantity) * 100) : 0}%` }} />
                </div>
              </div>

              <div className="card">
                <h2>分配明细</h2>
                {allocations.length ? (
                  <table>
                    <thead><tr><th>活动</th><th>分配数量</th><th>状态</th><th>备注</th><th>操作</th></tr></thead>
                    <tbody>
                      {allocations.map((x) => (
                        <tr key={x.id}>
                          <td>{eventName(x.event_id)}</td>
                          <td>{x.quantity}{a.unit ? ` ${a.unit}` : ''}</td>
                          <td><Badge value={x.status} /></td>
                          <td>{x.note || '—'}</td>
                          <td>
                            {x.status === 'active' && (
                              <div className="btn-row">
                                <button className="btn btn-sm btn-ghost" disabled={busy}
                                  onClick={() => { setAllocAction({ alloc: x, action: 'reclaim' }); setConfirmedBy(''); }}>
                                  收回
                                </button>
                                <button className="btn btn-sm btn-ghost" disabled={busy}
                                  onClick={() => { setAllocAction({ alloc: x, action: 'transfer' }); setConfirmedBy(''); setToEventId(''); }}>
                                  转移
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : <Empty text="尚未分配到任何活动" />}

                <form style={{ marginTop: 16 }} onSubmit={async (e) => {
                  e.preventDefault();
                  const ok = await run(
                    () => api.post(`/annual-agreements/${a.id}/allocations`, {
                      event_id: alloc.event_id || eventId,
                      quantity: Number(alloc.quantity) || 0,
                      note: alloc.note || null,
                    }),
                    '分配已添加',
                  );
                  if (ok) setAlloc({ event_id: '', quantity: '', note: '' });
                }}>
                  <h3>新增分配（剩余 {remaining}{a.unit ? ` ${a.unit}` : ''}）</h3>
                  <div className="form-grid">
                    <div className="field"><label>目标活动 *</label>
                      <select required value={alloc.event_id || eventId}
                        onChange={(e) => setAlloc({ ...alloc, event_id: e.target.value })}>
                        <option value="">请选择活动</option>
                        {events.map((ev) => <option key={ev.id} value={ev.id}>{ev.name}</option>)}
                      </select></div>
                    <div className="field"><label>分配数量 *</label>
                      <input required type="number" min="1" step="1" value={alloc.quantity}
                        onChange={(e) => setAlloc({ ...alloc, quantity: e.target.value })} /></div>
                    <div className="field"><label>备注</label>
                      <input value={alloc.note} onChange={(e) => setAlloc({ ...alloc, note: e.target.value })} /></div>
                  </div>
                  <div className="btn-row" style={{ marginTop: 12 }}>
                    <button className="btn btn-sm" type="submit" disabled={busy}>添加分配</button>
                    <span className="muted small">超过剩余量会被后端拒绝</span>
                  </div>
                </form>
              </div>

              <div className="card">
                <h2>分期收款</h2>
                {installments.length ? (
                  <table>
                    <thead><tr><th>期次</th><th>约定金额</th><th>已收金额</th><th>约定日期</th><th>收款日期</th><th>凭证</th></tr></thead>
                    <tbody>
                      {[...installments].sort((x, y) => x.seq - y.seq).map((x: Installment) => (
                        <tr key={x.id}>
                          <td>第 {x.seq} 期</td>
                          <td><Money cents={x.agreed_amount_cents} currency={x.currency} /></td>
                          <td><Money cents={x.received_amount_cents} currency={x.currency} /></td>
                          <td>{fmtDate(x.agreed_date)}</td>
                          <td>{fmtDate(x.received_date)}</td>
                          <td>{x.voucher_url
                            ? <a href={x.voucher_url} target="_blank" rel="noreferrer">查看凭证</a>
                            : <span className="muted">—</span>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : <Empty text="暂无分期收款记录" />}

                <form style={{ marginTop: 16 }} onSubmit={async (e) => {
                  e.preventDefault();
                  const ok = await run(
                    () => api.post(`/annual-agreements/${a.id}/installments`, {
                      seq: inst.seq === '' ? installments.length + 1 : Number(inst.seq),
                      agreed_amount_cents: yuanToCents(inst.agreed_yuan),
                      received_amount_cents: yuanToCents(inst.received_yuan),
                      currency: inst.currency,
                      agreed_date: inst.agreed_date || null,
                      received_date: inst.received_date || null,
                      voucher_url: inst.voucher_url || null,
                    }),
                    '分期已添加',
                  );
                  if (ok) setInst({ seq: '', agreed_yuan: '', received_yuan: '', currency: 'CNY', agreed_date: '', received_date: '', voucher_url: '' });
                }}>
                  <h3>新增分期</h3>
                  <div className="form-grid">
                    <div className="field"><label>期次（空=自动下一期）</label>
                      <input type="number" min="1" step="1" value={inst.seq} onChange={setI('seq')}
                        placeholder={String(installments.length + 1)} /></div>
                    <div className="field"><label>约定金额（元）</label>
                      <input type="number" min="0" step="0.01" value={inst.agreed_yuan} onChange={setI('agreed_yuan')} /></div>
                    <div className="field"><label>已收金额（元）</label>
                      <input type="number" min="0" step="0.01" value={inst.received_yuan} onChange={setI('received_yuan')} /></div>
                    <div className="field"><label>币种</label>
                      <select value={inst.currency} onChange={setI('currency')}>
                        <option value="CNY">CNY 人民币</option>
                        <option value="USD">USD 美元</option>
                        <option value="EUR">EUR 欧元</option>
                      </select></div>
                    <div className="field"><label>约定日期</label>
                      <input type="date" value={inst.agreed_date} onChange={setI('agreed_date')} /></div>
                    <div className="field"><label>收款日期</label>
                      <input type="date" value={inst.received_date} onChange={setI('received_date')} /></div>
                    <div className="field wide"><label>凭证链接</label>
                      <input value={inst.voucher_url} onChange={setI('voucher_url')} placeholder="回单/发票链接" /></div>
                  </div>
                  <div className="btn-row" style={{ marginTop: 12 }}>
                    <button className="btn btn-sm" type="submit" disabled={busy}>添加分期</button>
                  </div>
                </form>
              </div>
            </>
          ) : null}
        </div>
      </div>

      {allocAction && (
        <Modal
          title={allocAction.action === 'reclaim' ? '收回分配' : '转移分配'}
          onClose={() => setAllocAction(null)}
        >
          <p className="muted">
            {eventName(allocAction.alloc.event_id)} · {allocAction.alloc.quantity}
            {a?.unit ? ` ${a.unit}` : ''}
            {allocAction.action === 'reclaim'
              ? '，收回后数量回到剩余池。'
              : '，转移到另一场活动。'}
            此操作需商务确认。
          </p>
          {allocAction.action === 'transfer' && (
            <div className="field">
              <label>转移到活动 *</label>
              <select value={toEventId} onChange={(e) => setToEventId(e.target.value)}>
                <option value="">请选择活动</option>
                {events.filter((ev) => ev.id !== allocAction.alloc.event_id)
                  .map((ev) => <option key={ev.id} value={ev.id}>{ev.name}</option>)}
              </select>
            </div>
          )}
          <div className="field">
            <label>商务确认人 *</label>
            <input value={confirmedBy} onChange={(e) => setConfirmedBy(e.target.value)} autoFocus />
          </div>
          {actionError && <ErrorBox msg={actionError} />}
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => setAllocAction(null)}>取消</button>
            <button className="btn" disabled={busy || !confirmedBy.trim() ||
              (allocAction.action === 'transfer' && !toEventId)}
              onClick={async () => {
                const ok = await run(
                  () => allocAction.action === 'reclaim'
                    ? api.post(`/allocations/${allocAction.alloc.id}/reclaim`, { confirmed_by: confirmedBy.trim() })
                    : api.post(`/allocations/${allocAction.alloc.id}/transfer`, {
                        to_event_id: toEventId, confirmed_by: confirmedBy.trim(),
                      }),
                  allocAction.action === 'reclaim' ? '分配已收回' : '分配已转移',
                );
                if (ok) setAllocAction(null);
              }}>
              确认{allocAction.action === 'reclaim' ? '收回' : '转移'}
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
