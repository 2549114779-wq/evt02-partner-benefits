import { useState } from 'react';
import { api, asList, errMsg, qs } from '../api';
import {
  Empty, ErrorBox, Loading, Money, useEvent, useFetch, yuanToCents,
} from '../components';
import type { Expense } from '../types';

interface CurrencySummary {
  currency: string;
  budget_amount_cents?: number | null;
  actual_amount_cents?: number | null;
  budget_total_cents?: number | null;
  actual_total_cents?: number | null;
  count?: number;
}

function normalizeSummary(data: unknown): CurrencySummary[] {
  if (!data || typeof data !== 'object') return [];
  const o = data as Record<string, unknown>;
  for (const k of ['by_currency', 'summary', 'items', 'currencies']) {
    if (Array.isArray(o[k])) return o[k] as CurrencySummary[];
    if (o[k] && typeof o[k] === 'object') {
      return Object.entries(o[k] as Record<string, Record<string, unknown>>)
        .map(([currency, v]) => ({ currency, ...v } as CurrencySummary));
    }
  }
  if (Array.isArray(data)) return data as CurrencySummary[];
  return [];
}

export default function Expenses() {
  const { eventId, events, eventName } = useEvent();
  const effectiveEventId = eventId || events[0]?.id || '';
  const [actionError, setActionError] = useState('');
  const [okMsg, setOkMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const [showForm, setShowForm] = useState(false);

  const listQ = useFetch(
    () => api.get<unknown>(`/expenses${qs({ event_id: effectiveEventId })}`)
      .then((d) => asList<Expense>(d)),
    [effectiveEventId],
  );
  const summaryQ = useFetch(
    () => (effectiveEventId
      ? api.get<unknown>(`/events/${effectiveEventId}/expense-summary`)
          .then(normalizeSummary).catch(() => [] as CurrencySummary[])
      : Promise.resolve([] as CurrencySummary[])),
    [effectiveEventId],
  );

  const [f, setF] = useState({
    category: '', budget_yuan: '', actual_yuan: '', currency: 'CNY', voucher_url: '', note: '',
  });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setActionError(''); setOkMsg(''); setBusy(true);
    try {
      if (!effectiveEventId) throw new Error('请先在顶部选择活动');
      await api.post('/expenses', {
        event_id: effectiveEventId,
        category: f.category,
        budget_amount_cents: yuanToCents(f.budget_yuan),
        actual_amount_cents: yuanToCents(f.actual_yuan),
        currency: f.currency,
        voucher_url: f.voucher_url || null,
        note: f.note || null,
      });
      setF({ category: '', budget_yuan: '', actual_yuan: '', currency: 'CNY', voucher_url: '', note: '' });
      setShowForm(false);
      setOkMsg('费用已记入台账');
      listQ.reload(); summaryQ.reload();
    } catch (err) { setActionError(errMsg(err)); } finally { setBusy(false); }
  }

  const expenses = listQ.data ?? [];
  const summary = summaryQ.data ?? [];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>费用台账</h1>
          <div className="sub">
            {effectiveEventId ? `活动：${eventName(effectiveEventId)}` : '请先在顶部选择活动'}
            {!eventId && effectiveEventId && '（未选活动，默认第一场）'} · 共 {expenses.length} 条
          </div>
        </div>
        <button className="btn" onClick={() => setShowForm(!showForm)}>
          {showForm ? '收起表单' : '＋ 新增费用'}
        </button>
      </div>

      {actionError && <ErrorBox msg={actionError} />}
      {okMsg && <div className="ok-box">{okMsg}</div>}

      {summary.length > 0 && (
        <div className="stat-row">
          {summary.map((s) => (
            <div className="stat" key={s.currency}>
              <div className="lbl">{s.currency} 预算合计</div>
              <div className="num" style={{ fontSize: 20 }}>
                <Money cents={s.budget_amount_cents ?? s.budget_total_cents} currency={s.currency} />
              </div>
              <div className="lbl">
                实际合计 <Money cents={s.actual_amount_cents ?? s.actual_total_cents} currency={s.currency} />
                {s.count !== undefined && ` · ${s.count} 条`}
              </div>
            </div>
          ))}
        </div>
      )}

      {showForm && (
        <form className="card" onSubmit={submit}>
          <h2>新增费用（记入{effectiveEventId ? `「${eventName(effectiveEventId)}」` : '当前活动'}）</h2>
          <div className="form-grid">
            <div className="field"><label>费用类别 *</label>
              <input required value={f.category} onChange={set('category')} placeholder="如：嘉宾差旅 / 物料制作 / 场地" /></div>
            <div className="field"><label>预算金额（元）</label>
              <input type="number" min="0" step="0.01" value={f.budget_yuan} onChange={set('budget_yuan')} /></div>
            <div className="field"><label>实际金额（元）</label>
              <input type="number" min="0" step="0.01" value={f.actual_yuan} onChange={set('actual_yuan')} /></div>
            <div className="field"><label>币种</label>
              <select value={f.currency} onChange={set('currency')}>
                <option value="CNY">CNY 人民币</option>
                <option value="USD">USD 美元</option>
                <option value="EUR">EUR 欧元</option>
              </select></div>
            <div className="field wide"><label>凭证链接</label>
              <input value={f.voucher_url} onChange={set('voucher_url')} placeholder="发票/付款凭证链接" /></div>
            <div className="field"><label>备注</label>
              <input value={f.note} onChange={set('note')} /></div>
          </div>
          <div className="btn-row" style={{ marginTop: 14 }}>
            <button className="btn" type="submit" disabled={busy}>{busy ? '提交中…' : '记入台账'}</button>
            <button className="btn btn-ghost" type="button" onClick={() => setShowForm(false)}>取消</button>
          </div>
        </form>
      )}

      <div className="card" style={{ padding: 6 }}>
        {listQ.loading ? <Loading /> : listQ.error ? (
          <div style={{ padding: 12 }}><ErrorBox msg={listQ.error} onRetry={listQ.reload} /></div>
        ) : !expenses.length ? <Empty text="该活动暂无费用记录" /> : (
          <table>
            <thead>
              <tr><th>类别</th><th>预算</th><th>实际</th><th>币种</th><th>凭证</th><th>备注</th></tr>
            </thead>
            <tbody>
              {expenses.map((x) => (
                <tr key={x.id}>
                  <td><strong>{x.category}</strong></td>
                  <td><Money cents={x.budget_amount_cents} currency={x.currency} /></td>
                  <td><Money cents={x.actual_amount_cents} currency={x.currency} /></td>
                  <td>{x.currency || 'CNY'}</td>
                  <td>
                    {x.voucher_url
                      ? <a href={x.voucher_url} target="_blank" rel="noreferrer">查看凭证</a>
                      : <span className="muted">—</span>}
                  </td>
                  <td>{x.note || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
