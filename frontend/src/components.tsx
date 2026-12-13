import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { api, asList, errMsg } from './api';
import type { StubEvent } from './types';

/* ---------- 全局活动选择 ---------- */
interface EventCtx {
  events: StubEvent[];
  eventId: string; // '' = 全部活动
  setEventId: (id: string) => void;
  eventsError: string;
  reloadEvents: () => void;
  eventName: (id?: string | null) => string;
}
const Ctx = createContext<EventCtx>({
  events: [], eventId: '', setEventId: () => {}, eventsError: '', reloadEvents: () => {},
  eventName: () => '—',
});
export const useEvent = () => useContext(Ctx);

const LS_KEY = 'evt02-event-id';

export function EventProvider({ children }: { children: ReactNode }) {
  const [events, setEvents] = useState<StubEvent[]>([]);
  const [eventsError, setEventsError] = useState('');
  const [eventId, setEventIdState] = useState<string>(() => {
    const v = localStorage.getItem(LS_KEY);
    return v === '__all__' ? '' : v ?? '';
  });
  const [picked, setPicked] = useState<boolean>(() => localStorage.getItem(LS_KEY) !== null);

  const reloadEvents = useCallback(() => {
    api.get<unknown>('/stubs/events')
      .then((d) => { setEvents(asList<StubEvent>(d)); setEventsError(''); })
      .catch((e) => setEventsError(errMsg(e)));
  }, []);
  useEffect(reloadEvents, [reloadEvents]);

  // 首次进入（未手动选过）默认选中第一场活动
  useEffect(() => {
    if (!picked && events.length) {
      setEventIdState(events[0].id);
      localStorage.setItem(LS_KEY, events[0].id);
      setPicked(true);
    }
  }, [events, picked]);

  const setEventId = (id: string) => {
    setEventIdState(id);
    setPicked(true);
    localStorage.setItem(LS_KEY, id === '' ? '__all__' : id);
  };
  const eventName = (id?: string | null) =>
    events.find((e) => e.id === id)?.name ?? (id ? id.slice(0, 8) : '—');

  return (
    <Ctx.Provider value={{ events, eventId, setEventId, eventsError, reloadEvents, eventName }}>
      {children}
    </Ctx.Provider>
  );
}

/* ---------- 通用小组件 ---------- */
const BADGE_CLASS: Record<string, string> = {
  '推进中': 'b-blue', '已沟通': 'b-amber', '已确认': 'b-green', '已终止': 'b-gray',
  '待交付': 'b-amber', '部分交付': 'b-blue', '待验收': 'b-purple', '已验收': 'b-green', '已取消': 'b-gray',
  '已退回': 'b-red',
  active: 'b-green', reclaimed: 'b-gray', transferred: 'b-blue',
  receivable: 'b-teal', payable: 'b-orange',
};
const BADGE_LABEL: Record<string, string> = {
  active: '生效中', reclaimed: '已收回', transferred: '已转移',
  receivable: '我方待收', payable: '我方待交',
};
export function Badge({ value }: { value?: string | null }) {
  if (!value) return <span className="muted">—</span>;
  return <span className={`badge ${BADGE_CLASS[value] ?? 'b-gray'}`}>{BADGE_LABEL[value] ?? value}</span>;
}

/** 金额：分 → 元；null = 无权限查看 */
export function Money({ cents, currency }: { cents?: number | null; currency?: string | null }) {
  if (cents === null || cents === undefined) return <span className="muted">无权限查看</span>;
  const sym = !currency || currency === 'CNY' ? '¥' : `${currency} `;
  return <span>{sym}{(cents / 100).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>;
}

export function fmtDate(d?: string | null): string {
  if (!d) return '—';
  return d.slice(0, 10);
}

export function Loading() { return <div className="state">加载中…</div>; }
export function Empty({ text = '暂无数据' }: { text?: string }) {
  return <div className="state">{text}</div>;
}
export function ErrorBox({ msg, onRetry }: { msg: string; onRetry?: () => void }) {
  return (
    <div className="error-box">
      <span>{msg}</span>
      {onRetry && <button className="btn btn-sm" onClick={onRetry}>重试</button>}
    </div>
  );
}

export function Modal({ title, onClose, children }: {
  title: string; onClose: () => void; children: ReactNode;
}) {
  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <strong>{title}</strong>
          <button className="btn btn-sm btn-ghost" onClick={onClose}>✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** 异步数据 hook：loading / error / reload */
export function useFetch<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setLoading(true);
    fn()
      .then((d) => { if (alive) { setData(d); setError(''); } })
      .catch((e) => { if (alive) setError(errMsg(e)); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { data, loading, error, reload: () => setTick((t) => t + 1) };
}

/** 元（字符串输入）→ 分；空 → null */
export function yuanToCents(v: string): number | null {
  const n = parseFloat(v);
  return v.trim() === '' || Number.isNaN(n) ? null : Math.round(n * 100);
}
