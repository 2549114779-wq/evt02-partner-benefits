import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, asList, errMsg, qs } from '../api';
import {
  Badge, Empty, ErrorBox, Loading, Modal, fmtDate, useEvent, useFetch,
} from '../components';
import { VOUCHER_TYPES } from '../types';
import type { AssetVersion, Benefit, Delivery, PublishReceipt } from '../types';

const voucherLabel = (v: string) => VOUCHER_TYPES.find((t) => t.value === v)?.label ?? v;

export default function Benefits() {
  const { eventId, eventName } = useEvent();
  const [direction, setDirection] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const [actionError, setActionError] = useState('');
  const [okMsg, setOkMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const listQ = useFetch(
    () => api.get<unknown>(`/benefits${qs({ event_id: eventId, direction })}`)
      .then((d) => asList<Benefit>(d)),
    [eventId, direction],
  );
  const assetsQ = useFetch(
    () => api.get<unknown>('/stubs/asset-versions').then((d) => asList<AssetVersion>(d)).catch(() => []),
    [],
  );
  const receiptsQ = useFetch(
    () => api.get<unknown>('/stubs/publish-receipts').then((d) => asList<PublishReceipt>(d)).catch(() => []),
    [],
  );

  // 展开详情（含交付记录）
  const detailQ = useFetch(
    () => (expanded ? api.get<Benefit>(`/benefits/${expanded}`) : Promise.resolve(null)),
    [expanded],
  );

  // 分次交付表单
  const [df, setDf] = useState({
    quantity: '1', voucher_type: 'link', voucher_url: '', voucher_ref: '', submitted_by: '',
  });
  const setD = (k: keyof typeof df) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setDf({ ...df, [k]: e.target.value });

  async function run(fn: () => Promise<unknown>, ok: string): Promise<boolean> {
    setBusy(true); setActionError(''); setOkMsg('');
    try {
      await fn();
      setOkMsg(ok);
      listQ.reload(); detailQ.reload();
      return true;
    } catch (e) { setActionError(errMsg(e)); return false; } finally { setBusy(false); }
  }

  async function submitDelivery(benefitId: string) {
    const useRef = df.voucher_type === 'asset_version' || df.voucher_type === 'publish_receipt';
    await run(
      () => api.post(`/benefits/${benefitId}/deliveries`, {
        quantity: Number(df.quantity) || 0,
        voucher_type: df.voucher_type,
        voucher_url: useRef ? null : df.voucher_url || null,
        voucher_ref: useRef ? df.voucher_ref || null : null,
        submitted_by: df.submitted_by || null,
      }),
      '交付已提交，等待验收',
    );
  }

  // 验收 / 退回 / 取消弹窗
  const [review, setReview] = useState<{ delivery: Delivery; action: 'accept' | 'reject' } | null>(null);
  const [reviewer, setReviewer] = useState('');
  const [diff, setDiff] = useState('');
  const [cancelTarget, setCancelTarget] = useState<Benefit | null>(null);
  const [cancelReason, setCancelReason] = useState('');

  const benefits = listQ.data ?? [];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>权益与交付验收</h1>
          <div className="sub">{eventId ? `当前活动：${eventName(eventId)}` : '全部活动'} · 共 {benefits.length} 笔权益</div>
        </div>
      </div>

      {actionError && <ErrorBox msg={actionError} />}
      {okMsg && <div className="ok-box">{okMsg}</div>}

      <div className="tabs">
        <button className={direction === '' ? 'active' : ''} onClick={() => setDirection('')}>全部</button>
        <button className={direction === 'receivable' ? 'active' : ''} onClick={() => setDirection('receivable')}>我方待收</button>
        <button className={direction === 'payable' ? 'active' : ''} onClick={() => setDirection('payable')}>我方待交</button>
      </div>

      {listQ.loading ? <Loading /> : listQ.error ? (
        <ErrorBox msg={listQ.error} onRetry={listQ.reload} />
      ) : !benefits.length ? <Empty text="暂无权益记录（合作确认后在合作详情页生成）" /> : (
        benefits.map((b) => {
          const delivered = b.delivered_quantity ?? 0;
          const pct = b.quantity > 0 ? Math.min(100, (delivered / b.quantity) * 100) : 0;
          const isOpen = expanded === b.id;
          const detail = isOpen ? detailQ.data : null;
          const canDeliver = b.status !== '已取消' && b.status !== '已验收';
          return (
            <div className="benefit-row" key={b.id}>
              <div className="benefit-head">
                <Badge value={b.direction} />
                <strong>{b.benefit_type}</strong>
                <span className="display-text">{b.display_text ?? `${delivered}／${b.quantity}`}</span>
                {b.unit && <span className="muted">{b.unit}</span>}
                <Badge value={b.status} />
                {b.fulfilled && <span className="badge b-green">已兑现</span>}
                <span style={{ flex: 1 }} />
                <button className="btn btn-sm btn-ghost"
                  onClick={() => setExpanded(isOpen ? null : b.id)}>
                  {isOpen ? '收起交付记录' : '交付记录 / 操作'}
                </button>
                {canDeliver && (
                  <button className="btn btn-sm btn-danger" disabled={busy}
                    onClick={() => { setCancelTarget(b); setCancelReason(''); }}>
                    取消权益
                  </button>
                )}
              </div>
              <div className="muted small" style={{ marginTop: 6 }}>
                {b.provider || '—'} → {b.receiver || '—'}
                {' · '}期限 {fmtDate(b.due_date)}
                {' · '}执行人 {b.executor || '—'}
                {!eventId && <> · {eventName(b.event_id)}</>}
                {' · '}<Link to={`/cooperations/${b.cooperation_id}`}>查看合作</Link>
                {b.status === '已取消' && b.cancel_reason && <> · 取消原因：{b.cancel_reason}</>}
              </div>
              <div className="progress"><div style={{ width: `${pct}%` }} /></div>

              {isOpen && (
                <div className="expand-box">
                  {detailQ.loading ? <Loading /> : detailQ.error ? (
                    <ErrorBox msg={detailQ.error} onRetry={detailQ.reload} />
                  ) : (
                    <>
                      <h3 style={{ marginTop: 0 }}>交付记录</h3>
                      {detail?.deliveries?.length ? (
                        <table>
                          <thead>
                            <tr><th>数量</th><th>凭证</th><th>提交人</th><th>验收状态</th><th>验收人 / 差异</th><th>操作</th></tr>
                          </thead>
                          <tbody>
                            {detail.deliveries.map((d) => (
                              <tr key={d.id}>
                                <td>{d.quantity}{b.unit ? ` ${b.unit}` : ''}</td>
                                <td>
                                  {voucherLabel(d.voucher_type)}
                                  {d.voucher_url && <>：<a href={d.voucher_url} target="_blank" rel="noreferrer">{d.voucher_url}</a></>}
                                  {d.voucher_ref && <span className="muted">（{d.voucher_ref}）</span>}
                                </td>
                                <td>{d.submitted_by || '—'}</td>
                                <td><Badge value={d.review_status} /></td>
                                <td>
                                  {d.reviewer || '—'}
                                  {d.review_diff && <div className="small" style={{ color: '#b91c1c' }}>差异：{d.review_diff}</div>}
                                </td>
                                <td>
                                  {d.review_status === '待验收' && (
                                    <div className="btn-row">
                                      <button className="btn btn-sm btn-green" disabled={busy}
                                        onClick={() => { setReview({ delivery: d, action: 'accept' }); setReviewer(''); }}>
                                        验收通过
                                      </button>
                                      <button className="btn btn-sm btn-danger" disabled={busy}
                                        onClick={() => { setReview({ delivery: d, action: 'reject' }); setReviewer(''); setDiff(''); }}>
                                        退回
                                      </button>
                                    </div>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      ) : <Empty text="尚无交付记录" />}

                      {canDeliver && (
                        <form
                          style={{ marginTop: 16 }}
                          onSubmit={(e) => { e.preventDefault(); submitDelivery(b.id); }}
                        >
                          <h3>分次交付</h3>
                          <div className="form-grid">
                            <div className="field"><label>本次交付数量 *</label>
                              <input type="number" min="1" step="1" required value={df.quantity} onChange={setD('quantity')} /></div>
                            <div className="field"><label>凭证类型 *</label>
                              <select value={df.voucher_type} onChange={(e) => setDf({ ...df, voucher_type: e.target.value, voucher_ref: '' })}>
                                {VOUCHER_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                              </select></div>
                            {df.voucher_type === 'asset_version' ? (
                              <div className="field wide"><label>选择素材版本（EVT-06）*</label>
                                <select value={df.voucher_ref} onChange={setD('voucher_ref')} required>
                                  <option value="">请选择素材版本</option>
                                  {(assetsQ.data ?? []).map((a) => (
                                    <option key={a.id} value={a.id}>
                                      {a.name ?? a.title ?? a.id}{a.version ? ` ${a.version}` : ''}{a.approved ? '（已审核）' : '（未审核）'}
                                    </option>
                                  ))}
                                </select>
                                <span className="muted small">选用未审核版本会被后端拒绝</span>
                              </div>
                            ) : df.voucher_type === 'publish_receipt' ? (
                              <div className="field wide"><label>选择发布回执（EVT-07）*</label>
                                <select value={df.voucher_ref} onChange={setD('voucher_ref')} required>
                                  <option value="">请选择发布回执</option>
                                  {(receiptsQ.data ?? []).map((r) => (
                                    <option key={r.id} value={r.id}>
                                      {r.name ?? r.title ?? r.id}{r.channel ? `（${r.channel}）` : ''}
                                    </option>
                                  ))}
                                </select>
                              </div>
                            ) : (
                              <div className="field wide"><label>{df.voucher_type === 'image' ? '图片链接' : '凭证链接'} *</label>
                                <input value={df.voucher_url} onChange={setD('voucher_url')} placeholder="https://…" required /></div>
                            )}
                            <div className="field"><label>提交人</label>
                              <input value={df.submitted_by} onChange={setD('submitted_by')} /></div>
                          </div>
                          <div className="btn-row" style={{ marginTop: 12 }}>
                            <button className="btn btn-sm" type="submit" disabled={busy}>提交交付</button>
                          </div>
                        </form>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          );
        })
      )}

      {review && (
        <Modal
          title={review.action === 'accept' ? '验收通过' : '退回交付'}
          onClose={() => setReview(null)}
        >
          <div className="field">
            <label>验收人 *</label>
            <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} autoFocus />
          </div>
          {review.action === 'reject' && (
            <div className="field">
              <label>差异说明 *（退回必填，原凭证保留可查）</label>
              <textarea rows={3} value={diff} onChange={(e) => setDiff(e.target.value)}
                placeholder="如：Logo 位置与约定不符 / 数量少 1 个" />
            </div>
          )}
          {actionError && <ErrorBox msg={actionError} />}
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => setReview(null)}>取消</button>
            <button
              className={`btn ${review.action === 'reject' ? 'btn-danger' : 'btn-green'}`}
              disabled={busy || !reviewer.trim() || (review.action === 'reject' && !diff.trim())}
              onClick={async () => {
                const { delivery, action } = review;
                const ok = await run(
                  () => action === 'accept'
                    ? api.post(`/deliveries/${delivery.id}/accept`, { reviewer: reviewer.trim() })
                    : api.post(`/deliveries/${delivery.id}/reject`, { reviewer: reviewer.trim(), diff: diff.trim() }),
                  action === 'accept' ? '验收通过' : '已退回，等待重新交付',
                );
                if (ok) setReview(null);
              }}
            >
              {review.action === 'accept' ? '确认验收' : '确认退回'}
            </button>
          </div>
        </Modal>
      )}

      {cancelTarget && (
        <Modal title="取消权益" onClose={() => setCancelTarget(null)}>
          <p className="muted">
            取消「{cancelTarget.benefit_type}」（{cancelTarget.display_text ?? ''}）后不可再交付。
          </p>
          <div className="field">
            <label>取消原因 *</label>
            <textarea rows={3} value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} autoFocus />
          </div>
          {actionError && <ErrorBox msg={actionError} />}
          <div className="btn-row">
            <button className="btn btn-ghost" onClick={() => setCancelTarget(null)}>返回</button>
            <button className="btn btn-danger" disabled={busy || !cancelReason.trim()}
              onClick={async () => {
                const ok = await run(
                  () => api.post(`/benefits/${cancelTarget.id}/cancel`, { reason: cancelReason.trim() }),
                  '权益已取消',
                );
                if (ok) setCancelTarget(null);
              }}>
              确认取消权益
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
