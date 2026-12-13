import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, asList } from '../api';
import {
  Badge, Empty, ErrorBox, Loading, fmtDate, useEvent, useFetch,
} from '../components';
import type { CooperationSummary, FollowupItem } from '../types';

function itemDate(it: FollowupItem): string | undefined {
  return it.date ?? it.due_date ?? it.next_step_date;
}
function itemTitle(it: FollowupItem): string {
  return it.title ?? it.topic ?? it.benefit_type ?? it.next_step ?? '跟进事项';
}
function itemKind(it: FollowupItem): string {
  const k = it.type ?? it.kind ?? '';
  if (k.includes('benefit') || it.benefit_id) return '权益到期';
  if (k.includes('cooperation') || it.cooperation_id) return '合作跟进';
  return k || '跟进事项';
}

function FollowupTable({ items, overdue }: { items: FollowupItem[]; overdue?: boolean }) {
  if (!items.length) return <Empty text={overdue ? '没有逾期事项，很好' : '该时间范围内没有即将到期事项'} />;
  return (
    <table>
      <thead><tr><th>类型</th><th>事项</th><th>机构</th><th>状态</th><th>日期</th><th /></tr></thead>
      <tbody>
        {items.map((it, i) => (
          <tr key={it.id ?? i}>
            <td><span className={`badge ${itemKind(it) === '权益到期' ? 'b-purple' : 'b-blue'}`}>{itemKind(it)}</span></td>
            <td>
              {itemTitle(it)}
              {it.display_text && <span className="muted"> · {it.display_text}</span>}
              {it.next_step && it.topic && <div className="muted small">下一步：{it.next_step}</div>}
            </td>
            <td>{it.org_name ?? it.org?.name ?? '—'}</td>
            <td>
              {it.stage && <Badge value={it.stage} />}
              {it.status && <Badge value={it.status} />}
              {it.direction && <> <Badge value={it.direction} /></>}
            </td>
            <td style={overdue ? { color: '#b91c1c', fontWeight: 700 } : undefined}>
              {fmtDate(itemDate(it))}
              {overdue && it.days_overdue !== undefined && (
                <div className="small">逾期 {it.days_overdue} 天</div>
              )}
            </td>
            <td>
              {it.cooperation_id
                ? <Link to={`/cooperations/${it.cooperation_id}`}>查看合作</Link>
                : it.benefit_id
                  ? <Link to="/benefits">查看权益</Link>
                  : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Followups() {
  const { eventId, events, eventName } = useEvent();
  const [withinDays, setWithinDays] = useState(7);
  // 跟进接口按活动查；未选活动时默认第一场
  const effectiveEventId = eventId || events[0]?.id || '';

  const summaryQ = useFetch(
    () => (effectiveEventId
      ? api.get<CooperationSummary>(`/events/${effectiveEventId}/cooperation-summary`)
      : Promise.resolve(null)),
    [effectiveEventId],
  );
  const followQ = useFetch(
    () => (effectiveEventId
      ? api.get<{ overdue?: unknown; upcoming?: unknown }>(
          `/events/${effectiveEventId}/due-followups?within_days=${withinDays}`)
      : Promise.resolve(null)),
    [effectiveEventId, withinDays],
  );

  const s = summaryQ.data;
  const overdue = asList<FollowupItem>(followQ.data?.overdue);
  const upcoming = asList<FollowupItem>(followQ.data?.upcoming);
  const progress = s?.cooperation_progress ?? {};

  return (
    <>
      <div className="page-head">
        <div>
          <h1>到期跟进</h1>
          <div className="sub">
            {effectiveEventId ? `活动：${eventName(effectiveEventId)}` : '请先在顶部选择活动'}
            {!eventId && effectiveEventId && '（未选活动，默认第一场）'}
          </div>
        </div>
        <div className="field" style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <label>即将到期范围</label>
          <select value={withinDays} onChange={(e) => setWithinDays(Number(e.target.value))}>
            <option value={7}>未来 7 天</option>
            <option value={14}>未来 14 天</option>
            <option value={30}>未来 30 天</option>
          </select>
        </div>
      </div>

      {!effectiveEventId ? (
        <div className="card"><Empty text="暂无活动数据，请确认后端已启动并在顶部选择活动" /></div>
      ) : (
        <>
          {summaryQ.error && <ErrorBox msg={summaryQ.error} onRetry={summaryQ.reload} />}
          <div className="stat-row">
            <div className="stat teal">
              <div className="num">{summaryQ.loading ? '…' : s?.receivable?.count ?? 0}</div>
              <div className="lbl">我方待收（笔）</div>
            </div>
            <div className="stat orange">
              <div className="num">{summaryQ.loading ? '…' : s?.payable?.count ?? 0}</div>
              <div className="lbl">我方待交（笔）</div>
            </div>
            <div className="stat">
              <div className="num">{summaryQ.loading ? '…' : s?.pending_benefit_count ?? 0}</div>
              <div className="lbl">待兑现权益（笔）</div>
            </div>
            <div className="stat warn">
              <div className="num">{summaryQ.loading ? '…' : s?.overdue_count ?? overdue.length}</div>
              <div className="lbl">逾期事项（个）</div>
            </div>
          </div>

          {Object.keys(progress).length > 0 && (
            <div className="card" style={{ padding: '12px 18px' }}>
              <span className="muted small" style={{ marginRight: 10 }}>合作阶段分布：</span>
              {Object.entries(progress).map(([stage, n]) => (
                <span key={stage} style={{ marginRight: 14 }}>
                  <Badge value={stage} /> <strong>{n}</strong>
                </span>
              ))}
            </div>
          )}

          <div className="card">
            <h2 style={{ color: '#b91c1c' }}>逾期（{overdue.length}）</h2>
            {followQ.loading ? <Loading /> : followQ.error
              ? <ErrorBox msg={followQ.error} onRetry={followQ.reload} />
              : <FollowupTable items={overdue} overdue />}
          </div>
          <div className="card">
            <h2>即将到期 · 未来 {withinDays} 天（{upcoming.length}）</h2>
            {followQ.loading ? <Loading /> : followQ.error
              ? <ErrorBox msg={followQ.error} onRetry={followQ.reload} />
              : <FollowupTable items={upcoming} />}
          </div>
        </>
      )}
    </>
  );
}
