export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Cases = { low: number; mid: number; high: number };
export type Numbers = { cash_needed: number; debt_service: number; cash_flow: Cases; coc: Cases };
export type Flag = { kind: "urgent" | "action" | "warn" | "info"; label: string };

export type ClientSummary = {
  id: string;
  name: string;
  budget: number;
  budget_flexibility: string;
  main_focus: Focus;
  market_preferences: string[];
  min_bedrooms: number;
  feedback_count: number;
  summary: string;
  eligible: number;
  send: number;
  flags: Flag[];
};

export type Focus = "cash_flow" | "tax_savings" | "appreciation" | "lifestyle";

export type Feedback = {
  id: number;
  deal_id: string;
  reaction: "up" | "down";
  comment: string | null;
  created_at: string;
};

export type Client = {
  id: string;
  name: string;
  budget_range: string;
  budget: number;
  budget_flexibility: string;
  down_payment_pct: number;
  cohost_fee_pct: number;
  main_focus: Focus;
  market_preferences: string[];
  avoid_markets: string[];
  setting_rank: Record<string, number>;
  renovation_appetite: string;
  wow_factors: string[];
  wants_turnkey: boolean;
  min_bedrooms: number;
  notes: string;
  onboarded_at: string;
};

export type ClientDetail = {
  client: Client;
  summary: ClientSummary;
  feedback: Feedback[];
  calls: { call_date: string; summary: string }[];
};

export type RankedDeal = {
  rank: number;
  top_pick: boolean;
  deal_id: string;
  address: string;
  city: string;
  state: string;
  market: string | null;
  setting: string | null;
  purchase_price: number;
  bedrooms: number | null;
  numbers: Numbers;
  score: number;
  explanation: string[];
  cautions: string[];
  data_flags: string[];
  matched_traits: string[];
  drive_hours: number | null;
  pitch: string;
  alternate_plans?: { deal_id: string; cash_needed: number }[];
};

export type NearMiss = {
  gap: string;
  lever: string;
  kind: "trim_amenities" | "convert" | "self_manage" | "stretch" | "risk";
  new_cash_needed?: number;
  fits_client?: boolean;
};

export type ExcludedDeal = {
  deal_id: string;
  address: string;
  city: string;
  state: string;
  market: string | null;
  setting: string | null;
  purchase_price: number;
  numbers: Numbers;
  rule: string;
  detail: string;
  all_rules: { rule: string; detail: string }[];
  near_miss: NearMiss | null;
};

export type MarketSuggestion = {
  market: string;
  state: string;
  setting: string;
  score: number;
  passing_deals: number;
  drive_hours: number | null;
  reasons: string[];
};

export type Recommendations = {
  ranked: RankedDeal[];
  excluded: ExcludedDeal[];
  top_pick_count: number;
  near_misses: ({ deal_id: string; city: string; state: string; rule: string } & NearMiss)[];
  market_suggestions: { undecided: boolean; suggestions: MarketSuggestion[] };
  insights: { type: string; text: string }[];
  revealed: {
    likes: number;
    dislikes: number;
    statements: { kind: "confirms" | "new" | "avoid"; text: string; evidence: string[] }[];
  };
  home: { label: string; limit_hours: number | null; prefers_close: boolean; sources: string[] } | null;
  next_questions: { q: string; why: string }[];
  client_asks: { deal_id: string; date: string; question: string; reaction: string }[];
  sourcing_gaps: string[];
};

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}

export const getClients = () => fetch(`${API}/clients`, { cache: "no-store" }).then(j<ClientSummary[]>);
export const getClient = (id: string) => fetch(`${API}/clients/${id}`, { cache: "no-store" }).then(j<ClientDetail>);
export const getRecs = (id: string) =>
  fetch(`${API}/clients/${id}/recommendations`, { cache: "no-store" }).then(j<Recommendations>);
export const postFeedback = (body: { client_id: string; deal_id: string; reaction: "up" | "down"; comment?: string }) =>
  fetch(`${API}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(j<Feedback>);

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const moneyK = (n: number) => (Math.abs(n) >= 1000 ? `$${Math.round(n / 1000).toLocaleString("en-US")}K` : money(n));
export const pct = (n: number) => `${(n * 100).toFixed(1)}%`;

export const FOCUS_LABEL: Record<Focus, string> = {
  cash_flow: "Cash flow",
  tax_savings: "Tax savings",
  appreciation: "Appreciation",
  lifestyle: "Lifestyle",
};
