export interface StubEvent {
  id: string;
  name: string;
  timezone?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
  [k: string]: unknown;
}

export interface Org {
  id: string;
  name: string;
  contact_name?: string | null;
  contact_phone?: string | null;
  note?: string | null;
}

export interface Cooperation {
  id: string;
  event_id: string;
  org_id: string;
  org?: Org | null;
  org_name?: string | null;
  owner?: string | null;
  topic?: string | null;
  stage: string;
  next_step?: string | null;
  next_step_date?: string | null;
  evidence_link?: string | null;
  amount_cents?: number | null;
  currency?: string | null;
  created_at?: string;
  items?: CooperationItem[];
  benefits?: Benefit[];
}

export interface CooperationItem {
  id: string;
  cooperation_id: string;
  title: string;
  kind?: string | null;
  note?: string | null;
}

export interface Benefit {
  id: string;
  cooperation_id: string;
  event_id: string;
  direction: 'receivable' | 'payable' | string;
  benefit_type: string;
  provider?: string | null;
  receiver?: string | null;
  quantity: number;
  unit?: string | null;
  due_date?: string | null;
  executor?: string | null;
  status: string;
  cancel_reason?: string | null;
  delivered_quantity?: number;
  display_text?: string;
  fulfilled?: boolean;
  deliveries?: Delivery[];
  org_name?: string | null;
  topic?: string | null;
}

export interface Delivery {
  id: string;
  benefit_id: string;
  quantity: number;
  voucher_type: string;
  voucher_url?: string | null;
  voucher_ref?: string | null;
  submitted_by?: string | null;
  review_status: string;
  reviewer?: string | null;
  review_diff?: string | null;
  created_at?: string;
}

export interface AssetVersion {
  id: string;
  name?: string;
  title?: string;
  version?: string;
  approved?: boolean;
  [k: string]: unknown;
}

export interface PublishReceipt {
  id: string;
  name?: string;
  title?: string;
  channel?: string;
  url?: string;
  [k: string]: unknown;
}

export interface FollowupItem {
  id?: string;
  type?: string;
  kind?: string;
  title?: string;
  topic?: string;
  benefit_type?: string;
  org_name?: string;
  org?: Org | null;
  cooperation_id?: string;
  benefit_id?: string;
  date?: string;
  due_date?: string;
  next_step_date?: string;
  next_step?: string;
  stage?: string;
  status?: string;
  direction?: string;
  display_text?: string;
  days_overdue?: number;
  [k: string]: unknown;
}

export interface CooperationSummary {
  cooperation_progress?: Record<string, number>;
  receivable?: { count: number; items?: unknown[] };
  payable?: { count: number; items?: unknown[] };
  pending_benefit_count?: number;
  overdue_count?: number;
  overdue_items?: unknown[];
  [k: string]: unknown;
}

export interface AnnualAgreement {
  id: string;
  org_id: string;
  org?: Org | null;
  org_name?: string | null;
  title: string;
  total_quantity: number;
  unit?: string | null;
  amount_cents?: number | null;
  currency?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  allocated_quantity?: number;
  remaining?: number;
  remaining_quantity?: number;
  allocations?: Allocation[];
  installments?: Installment[];
}

export interface Allocation {
  id: string;
  agreement_id: string;
  event_id: string;
  quantity: number;
  status: string;
  note?: string | null;
  created_at?: string;
}

export interface Installment {
  id: string;
  agreement_id: string;
  seq: number;
  agreed_amount_cents?: number | null;
  received_amount_cents?: number | null;
  currency?: string | null;
  agreed_date?: string | null;
  received_date?: string | null;
  voucher_url?: string | null;
}

export interface Expense {
  id: string;
  event_id: string;
  category: string;
  budget_amount_cents?: number | null;
  actual_amount_cents?: number | null;
  currency?: string | null;
  voucher_url?: string | null;
  note?: string | null;
}

export const STAGES = ['推进中', '已沟通', '已确认', '已终止'];
export const ITEM_KINDS = ['Workshop', '圆桌嘉宾', '分享', '展位', '其他'];
export const BENEFIT_TYPES = ['嘉宾席位', 'Workshop', '展位', 'Logo露出', '传播', '资源引荐'];
export const VOUCHER_TYPES: { value: string; label: string }[] = [
  { value: 'link', label: '链接' },
  { value: 'image', label: '图片' },
  { value: 'asset_version', label: '素材版本' },
  { value: 'publish_receipt', label: '发布回执' },
];
