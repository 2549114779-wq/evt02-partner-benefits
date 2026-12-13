import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, asList, errMsg, qs } from '../api';
import {
  Badge, Empty, ErrorBox, Loading, Money, fmtDate, useEvent, useFetch, yuanToCents,
} from '../components';
import { STAGES } from '../types';
import type { Cooperation, Org } from '../types';

export default function Cooperations() {
  const { eventId, events, eventName } = useEvent();
  const navigate = useNavigate();
  const [stage, setStage] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const orgsQ = useFetch(
    () => api.get<unknown>('/orgs').then((d) => asList<Org>(d)),
    [],
  );
  const listQ = useFetch(
    () => api.get<unknown>(`/cooperations${qs({ event_id: eventId, stage })}`)
      .then((d) => asList<Cooperation>(d)),
    [eventId, stage],
  );

  const orgName = (c: Cooperation) =>
    c.org?.name ?? c.org_name ??
    orgsQ.data?.find((o) => o.id === c.org_id)?.name ?? '—';
  const orgContact = (c: Cooperation) =>
    c.org?.contact_name ??
    orgsQ.data?.find((o) => o.id === c.org_id)?.contact_name ?? '';

  // 新建表单状态
  const [orgMode, setOrgMode] = useState<'existing' | 'new'>('existing');
  const [f, setF] = useState({
    org_id: '', new_org_name: '', contact_name: '', contact_phone: '',
    event_id: '', owner: '', topic: '', stage: '推进中',
    next_step: '', next_step_date: '', evidence_link: '', amount_yuan: '', currency: 'CNY',
  });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setFormError('');
    setSubmitting(true);
    try {
      let orgId = f.org_id;
      if (orgMode === 'new') {
        if (!f.new_org_name.trim()) throw new Error('请填写新机构名称');
        const org = await api.post<Org>('/orgs', {
          name: f.new_org_name.trim(),
          contact_name: f.contact_name || null,
          contact_phone: f.contact_phone || null,
        });
        orgId = org.id;
        orgsQ.reload();
      }
      if (!orgId) throw new Error('请选择机构');
      const evId = f.event_id || eventId;
      if (!evId) throw new Error('请选择所属活动（顶部活动选择器或表单内选择）');
      const created = await api.post<Cooperation>('/cooperations', {
        event_id: evId,
        org_id: orgId,
        owner: f.owner || null,
        topic: f.topic || null,
        stage: f.stage,
        next_step: f.next_step || null,
        next_step_date: f.next_step_date || null,
        evidence_link: f.evidence_link || null,
        amount_cents: yuanToCents(f.amount_yuan),
        currency: f.currency,
      });
      setShowForm(false);
      navigate(`/cooperations/${created.id}`);
    } catch (err) {
      setFormError(errMsg(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>合作列表</h1>
          <div className="sub">{eventId ? `当前活动：${eventName(eventId)}` : '全部活动'} · 共 {listQ.data?.length ?? 0} 条合作</div>
        </div>
        <button className="btn" onClick={() => setShowForm(!showForm)}>
          {showForm ? '收起表单' : '＋ 新建合作'}
        </button>
      </div>

      {showForm && (
        <form className="card" onSubmit={submit}>
          <h2>新建合作</h2>
          {formError && <ErrorBox msg={formError} />}
          <div className="tabs">
            <button type="button" className={orgMode === 'existing' ? 'active' : ''} onClick={() => setOrgMode('existing')}>选择已有机构</button>
            <button type="button" className={orgMode === 'new' ? 'active' : ''} onClick={() => setOrgMode('new')}>新建机构</button>
          </div>
          <div className="form-grid">
            {orgMode === 'existing' ? (
              <div className="field">
                <label>机构 *</label>
                <select value={f.org_id} onChange={set('org_id')} required>
                  <option value="">请选择机构</option>
                  {(orgsQ.data ?? []).map((o) => (
                    <option key={o.id} value={o.id}>{o.name}{o.contact_name ? `（${o.contact_name}）` : ''}</option>
                  ))}
                </select>
              </div>
            ) : (
              <>
                <div className="field"><label>机构名称 *</label><input value={f.new_org_name} onChange={set('new_org_name')} placeholder="如：某某科技有限公司" /></div>
                <div className="field"><label>机构对接人</label><input value={f.contact_name} onChange={set('contact_name')} /></div>
                <div className="field"><label>联系电话</label><input value={f.contact_phone} onChange={set('contact_phone')} /></div>
              </>
            )}
            <div className="field">
              <label>所属活动{eventId ? '（默认当前活动）' : ' *'}</label>
              <select value={f.event_id || eventId} onChange={set('event_id')}>
                <option value="">请选择活动</option>
                {events.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
              </select>
            </div>
            <div className="field"><label>我方对接人</label><input value={f.owner} onChange={set('owner')} /></div>
            <div className="field wide"><label>洽谈内容</label><input value={f.topic} onChange={set('topic')} placeholder="如：嘉宾席位 + Logo 露出互换" /></div>
            <div className="field">
              <label>阶段</label>
              <select value={f.stage} onChange={set('stage')}>
                {STAGES.filter((s) => s !== '已终止').map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            {f.stage === '已确认' && (
              <div className="field wide"><label>确认依据链接 *</label><input value={f.evidence_link} onChange={set('evidence_link')} placeholder="合同/邮件/聊天记录链接" /></div>
            )}
            <div className="field"><label>下一步</label><input value={f.next_step} onChange={set('next_step')} /></div>
            <div className="field"><label>下一步日期</label><input type="date" value={f.next_step_date} onChange={set('next_step_date')} /></div>
            <div className="field"><label>金额（元，可空）</label><input type="number" min="0" step="0.01" value={f.amount_yuan} onChange={set('amount_yuan')} /></div>
            <div className="field">
              <label>币种</label>
              <select value={f.currency} onChange={set('currency')}>
                <option value="CNY">CNY 人民币</option>
                <option value="USD">USD 美元</option>
                <option value="EUR">EUR 欧元</option>
              </select>
            </div>
          </div>
          <div className="btn-row" style={{ marginTop: 16 }}>
            <button className="btn" type="submit" disabled={submitting}>{submitting ? '提交中…' : '创建合作'}</button>
            <button className="btn btn-ghost" type="button" onClick={() => setShowForm(false)}>取消</button>
          </div>
        </form>
      )}

      <div className="tabs">
        <button className={stage === '' ? 'active' : ''} onClick={() => setStage('')}>全部阶段</button>
        {STAGES.map((s) => (
          <button key={s} className={stage === s ? 'active' : ''} onClick={() => setStage(s)}>{s}</button>
        ))}
      </div>

      <div className="card" style={{ padding: 6 }}>
        {listQ.loading ? <Loading /> : listQ.error ? (
          <div style={{ padding: 12 }}><ErrorBox msg={listQ.error} onRetry={listQ.reload} /></div>
        ) : !listQ.data?.length ? <Empty text="该活动下暂无合作记录，点击右上角「新建合作」添加" /> : (
          <table>
            <thead>
              <tr><th>机构</th><th>我方对接人</th><th>洽谈内容</th><th>阶段</th><th>下一步</th><th>日期</th><th>金额</th></tr>
            </thead>
            <tbody>
              {listQ.data.map((c) => (
                <tr key={c.id} className="clickable" onClick={() => navigate(`/cooperations/${c.id}`)}>
                  <td>
                    <strong>{orgName(c)}</strong>
                    {orgContact(c) && <div className="muted small">对接人：{orgContact(c)}</div>}
                    {!eventId && <div className="muted small">{eventName(c.event_id)}</div>}
                  </td>
                  <td>{c.owner || '—'}</td>
                  <td>{c.topic || '—'}</td>
                  <td><Badge value={c.stage} /></td>
                  <td>{c.next_step || '—'}</td>
                  <td>{fmtDate(c.next_step_date)}</td>
                  <td><Money cents={c.amount_cents} currency={c.currency} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
