export const API_BASE: string =
  (import.meta.env.VITE_API_BASE as string | undefined) || 'http://localhost:8000';

export class ApiError extends Error {
  code?: string;
  status: number;
  constructor(status: number, message: string, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function parseError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const d = detail as { code?: string; message?: string };
    if (d.message) return new ApiError(status, d.message, d.code);
  }
  if (typeof detail === 'string') return new ApiError(status, detail);
  if (Array.isArray(detail) && detail.length) {
    const msgs = detail
      .map((e) => {
        const it = e as { loc?: unknown[]; msg?: string };
        const field = Array.isArray(it.loc) ? it.loc.filter((x) => x !== 'body').join('.') : '';
        return field ? `${field}：${it.msg ?? '校验失败'}` : it.msg ?? '校验失败';
      })
      .join('；');
    return new ApiError(status, msgs);
  }
  return new ApiError(status, `请求失败（HTTP ${status}）`);
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(0, `无法连接后端（${API_BASE}），请确认后端已启动`);
  }
  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try { body = JSON.parse(text); } catch { body = text; }
  }
  if (!res.ok) throw parseError(res.status, body);
  return body as T;
}

export function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : '';
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, data?: unknown) =>
    request<T>(path, { method: 'POST', body: data === undefined ? undefined : JSON.stringify(data) }),
  patch: <T>(path: string, data?: unknown) =>
    request<T>(path, { method: 'PATCH', body: data === undefined ? undefined : JSON.stringify(data) }),
};

/** 后端列表可能是裸数组，也可能是 {items:[...]}，统一成数组 */
export function asList<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === 'object') {
    const o = data as Record<string, unknown>;
    for (const k of ['items', 'data', 'results', 'list']) {
      if (Array.isArray(o[k])) return o[k] as T[];
    }
  }
  return [];
}

export function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
