import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, errMsg } from '../api';
import {
  Badge, Empty, ErrorBox, Loading, Modal, Money, fmtDate, useEvent, useFetch,
} from '../components';
import { BENEFIT_TYPES, ITEM_KINDS } from '../types';
import type { Benefit, Cooperation, CooperationItem, Org } from '../types';

const NEXT_STAGE: Record<string, string> = { '推进中': '已沟通', '已沟通': '已确认' };

export default function CooperationDetail() {
  const { id } = useParams<{ id: string }>();
  const { eventName } = useEvent();
  const [actionError, setActionError] = useState('');
  const [okMsg, setOkMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const detailQ = useFetch(() => api.get<Cooperation>(`/cooperations/${id}`), [id]);
  const c = detailQ.data;

  const orgQ = useFetch(
    () => (c?.org_id && !c.org ? api.get<Org>(`/orgs/${c.org_id}`).catch(() => null) : Promise.resolve(null)),
    [c?.org_id],
  );
  const org = c?.org ?? orgQ.data;

  // 阶段流转弹窗：target 阶段
  const [stageModal, setStageModal] = useState<string | null>(null);
  const [evidence, setEvidence] = useState('');

  async function changeStage(target: string, evidenceLink?: string) {
    setBusy(true); setActionError(''); setOkMsg('');
    try {
      await api.patch(`/cooperations/${id}/stage`, {
        stage: target,
        ...(evidenceLink ? { evidence_link: evidenceLink } : {}),
      });
      setStageModal(null); setEvidence('');
      setOkMsg(`阶段已变更为「${target}」`);
      detailQ.reload();
    } catch (e) {
      setActionError(errMsg(e));
    } finally { setBusy(false); }
  }

  // 拟合作内容表单
  const [item, setItem] = useState({ title: '', kind: 'Workshop', note: '' });
  async function addItem(e: React.FormEvent) {
    e.preventDefault(); setActionError(''); setOkMsg(''); setBusy(true);
    try {
      await api.post<CooperationItem>(`/cooperations/${id}/items`, {
        title: item.title, kind: item.kind, note: item.note || null,
      });
      setItem({ title: '', kind: 'Workshop', note: '' });
      setOkMsg('拟合作内容已添加');
      detailQ.reload();
    } catch (err) { setActionError(errMsg(err)); } finally { setBusy(false); }
  }

  // 生成权益表单
  const [bf, setBf] = useState({
    direction: 'receivable', benefit_type: '嘉宾席位', provider: '', receiver: '',
    quantity: '', unit: '', due_date: '', executor: '',
  });
  const setB = (k: keyof typeof bf) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setBf({ ...bf, [k]: e.target.value });
  async function addBenefit(e: React.FormEvent) {
    e.preventDefault(); setActionError(''); setOkMsg(''); setBusy(true);
    try {
      await api.post<Benefit>(`/cooperations/${id}/benefits`, {
        direction: bf.direction,
        benefit_type: bf.benefit_type,
        provider: bf.provider || null,
        receiver: bf.receiver || null,
        quantity: bf.quantity === '' ? null : Number(bf.quantity),
        unit: bf.unit || null,
        due_date: bf.due_date || null,
        executor: bf.executor || null,
      });
      setBf({ ...bf, quantity: '', due_date: '' });
      setOkMsg('权益已生成，可到「权益与交付验收」页跟进交付');
      detailQ.reload();
    } catch (err) { setActionError(errMsg(err)); } finally { setBusy(false); }
  }

  if (detailQ.loading) return <Loading />;
  if (detailQ.error) return <ErrorBox msg={detailQ.error} onRetry={detailQ.reload} />;
  if (!c) return <Empty text="合作不存在" />;

  const next = NEXT_STAGE[c.stage];
  const terminated = c.stage === '已终止';

  return (
    <>
      <div className="page-head">
        <div>
          <h1>{org?.name ?? c.org_name ?? '合作详情'}</h1>
          <div className="sub">
            <Link to="/cooperations">← 返回合作列表</Link> · {eventName(c.event_id)}
          </div>
        </div>
        <div className="btn-row">
          <Badge value={c.stage} />
          {next && !terminated && (
            <button className="btn" disabled={busy}
              onClick={() => (next === '已确认' ? setStageModal('已确认') : changeStage(next))}>
              推进到「{next}」
            </button>
          )}
          {!terminated && (
            <button className="btn btn-danger" disabled={busy} onClick={() => setStageModal('已终止')}>
              终止合作
            </button>
          )}
        </div>
      </div>

      {actionError && <ErrorBox msg={actionError} />}
      {okMsg && <div className="ok-box">{okMsg}</div>}

      <div className="card">
        <h2>基本信息</h2>
        <div className="info-grid">
          <div><div className="k">机构</div><div className="v">{org?.name ?? c.org_name ?? '—'}</div></div>
          <div><div className="k">机构对接人</div><div className="v">{org?.contact_name || '—'}{org?.contact_phone ? `（${org.contact_phone}）` : ''}</div></div>
          <div><div className="k">我方对接人</div><div className="v">{c.owner || '—'}</div></div>
          <div><div className="k">所属活动</div><div className="v">{eventName(c.event_id)}</div></div>
          <div><div className="k">洽谈内容</div><div className="v">{c.topic || '—'}</div></div>
          <div><div className="k">下一步</div><div className="v">{c.next_step || '—'}</div></div>
          <div><div className="k">下一步日期</div><div className="v">{fmtDate(c.next_step_date)}</div></div>
          <div><div className="k">金额</div><div className="v"><Money cents={c.amount_cents} currency={c.currency} /></div></div>
          <div>
            <div className="k">确认依据链接</div>
            <div className="v">
              {c.evidence_link
                ? <a href={c.evidence_link} target="_blank" rel="noreferrer">{c.evidence_link}</a>
                : '—'}
            </div>
          </div>
        </div>
        {c.stage === '已确认' && (
          <p className="muted small" style={{ marginBottom: 0 }}>
            合作已确认，可在下方生成权益（待收 / 待交），生成后到「权益与交付验收」页分次交付与验收。
          </p>
        )}
        {c.stage !== '已确认' && !terminated && (
          <p className="muted small" style={{ marginBottom: 0 }}>
            提示：权益只能在合作「已确认」后生成；未确认时提交会被后端拒绝并在此提示原因。
          </p>
        )}
      </div>

      <div className="card">
        <h2>拟合作内容</h2>
        {c.items?.length ? (
          <table>
            <thead><tr><th>内容</th><th>类型</th><th>备注</th></tr></thead>
            <tbody>
              {c.items.map((it) => (
                <tr key={it.id}><td>{it.title}</td><td>{it.kind || '—'}</td><td>{it.note || '—'}</td></tr>
              ))}
            </tbody>
          </table>
        ) : <Empty text="暂无拟合作内容" />}
        {!terminated && (
          <form onSubmit={addItem} style={{ marginTop: 14 }}>
            <div className="form-grid">
              <div className="field wide"><label>内容标题 *</label>
                <input required value={item.title} onChange={(e) => setItem({ ...item, title: e.target.value })} placeholder="如：主论坛圆桌嘉宾 1 位" /></div>
              <div className="field"><label>类型</label>
                <select value={item.kind} onChange={(e) => setItem({ ...item, kind: e.target.value })}>
                  {ITEM_KINDS.map((k) => <option key={k} value={k}>{k}</option>)}
                </select></div>
              <div className="field"><label>备注</label>
                <input value={item.note} onChange={(e) => setItem({ ...item, note: e.target.value })} /></div>
            </div>
            <div className="btn-row" style={{ marginTop: 12 }}>
              <button className="btn btn-sm" type="submit" disabled={busy}>添加拟合作内容</button>
            </div>
          </form>
        )}
      </div>

      <div className="card">
        <h2>权益（履约项）</h2>
        {c.benefits?.length ? (
          <table>
            <thead><tr><th>方向</th><th>类型</th><th>提供方 → 接收方</th><th>进度</th><th>状态</th><th>期限</th><th>执行人</th></tr></thead>
            <tbody>
              {c.benefits.map((b) => (
                <tr key={b.id}>
                  <td><Badge value={b.direction} /></td>
                  <td>{b.benefit_type}</td>
                  <td>{b.provider || '—'} → {b.receiver || '—'}</td>
                  <td><strong>{b.display_text ?? `${b.delivered_quantity ?? 0}／${b.quantity}`}</strong>{b.unit ? <span className="muted"> {b.unit}</span> : null}</td>
                  <td><Badge value={b.status} /></td>
                  <td>{fmtDate(b.due_date)}</td>
                  <td>{b.executor || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <Empty text="暂无权益，合作确认后在下方生成" />}

        {!terminated && (
          <form onSubmit={addBenefit} style={{ marginTop: 16 }}>
            <h3>生成权益</h3>
            <div className="form-grid">
              <div className="field"><label>方向 *</label>
                <select value={bf.direction} onChange={setB('direction')}>
                  <option value="receivable">我方待收（对方交付给我方）</option>
                  <option value="payable">我方待交（我方交付给对方）</option>
                </select></div>
              <div className="field"><label>权益类型 *</label>
                <select value={bf.benefit_type} onChange={setB('benefit_type')}>
                  {BENEFIT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select></div>
              <div className="field"><label>提供方</label><input value={bf.provider} onChange={setB('provider')} /></div>
              <div className="field"><label>接收方</label><input value={bf.receiver} onChange={setB('receiver')} /></div>
              <div className="field"><label>数量 *</label><input type="number" min="1" step="1" value={bf.quantity} onChange={setB('quantity')} placeholder="如 2" /></div>
              <div className="field"><label>单位</label><input value={bf.unit} onChange={setB('unit')} placeholder="如：个 / 场 / 次" /></div>
              <div className="field"><label>期限（约定日期）*</label><input type="date" value={bf.due_date} onChange={setB('due_date')} /></div>
              <div className="field"><label>执行人</label><input value={bf.executor} onChange={setB('executor')} /></div>
            </div>
            <div className="btn-row" style={{ marginTop: 12 }}>
              <button className="btn" type="submit" disabled={busy}>生成权益</button>
              <Link to="/benefits">去权益与交付验收 →</Link>
            </div>
          </form>
        )}
      </div>

      {stageModal === '已确认' && (
        <Modal title="确认合作" onClose={() => setStageModal(null)}>
          <p className="muted">将合作推进为「已确认」需要提供确认依据链接（合同 / 邮件 / 聊天记录等）。</p>
          <div className="field">
            <label>依据链接 *</label>
            <input value={evidence} onChange={(e) => setEvidence(e.target.value)}
              placeholder="https://…" autoFocus />
          </div>
          {actionError && <ErrorBox msg={actionError} />}
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => setStageModal(null)}>取消</button>
            <button className="btn" disabled={busy || !evidence.trim()}
              onClick={() => changeStage('已确认', evidence.trim())}>
              确认并保存依据
            </button>
          </div>
        </Modal>
      )}
      {stageModal === '已终止' && (
        <Modal title="终止合作" onClose={() => setStageModal(null)}>
          <p>确定要终止这条合作吗？终止后不可再变更阶段。</p>
          {actionError && <ErrorBox msg={actionError} />}
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => setStageModal(null)}>取消</button>
            <button className="btn btn-danger" disabled={busy} onClick={() => changeStage('已终止')}>
              确认终止
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
