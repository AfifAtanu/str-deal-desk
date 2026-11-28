"use client";

import { Building2, Mountain, Waves, MapPin } from "lucide-react";
import { cn } from "@/lib/utils";
import { FOCUS_LABEL, type Focus, pct } from "@/lib/api";

export const FOCUS_STYLE: Record<Focus, { chip: string; avatar: string }> = {
  cash_flow: { chip: "bg-emerald-100 text-emerald-800 ring-emerald-200", avatar: "bg-emerald-500" },
  tax_savings: { chip: "bg-violet-100 text-violet-800 ring-violet-200", avatar: "bg-violet-500" },
  appreciation: { chip: "bg-amber-100 text-amber-800 ring-amber-200", avatar: "bg-amber-500" },
  lifestyle: { chip: "bg-sky-100 text-sky-800 ring-sky-200", avatar: "bg-sky-500" },
};

export function FocusChip({ focus, className }: { focus: Focus; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        FOCUS_STYLE[focus].chip,
        className,
      )}
    >
      {FOCUS_LABEL[focus]}
    </span>
  );
}

export function initials(name: string) {
  return name
    .replace(/\b(and|&)\b/gi, "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

export const SETTING = {
  lake_mountain: { label: "Lake & mountain", Icon: Mountain, tone: "text-emerald-700 bg-emerald-50 ring-emerald-200" },
  beach_coastal: { label: "Beach & coastal", Icon: Waves, tone: "text-sky-700 bg-sky-50 ring-sky-200" },
  urban_hybrid: { label: "Urban", Icon: Building2, tone: "text-orange-700 bg-orange-50 ring-orange-200" },
} as const;

export function MarketChip({ market, setting }: { market: string | null; setting: string | null }) {
  const s = setting ? SETTING[setting as keyof typeof SETTING] : null;
  const Icon = s?.Icon ?? MapPin;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        s?.tone ?? "bg-muted text-muted-foreground ring-border",
      )}
    >
      <Icon className="size-3" />
      {market ?? "Unknown market"}
    </span>
  );
}

/** Low / mid / high cash-on-cash on one 0–40% track. */
export function CocRange({ low, mid, high }: { low: number; mid: number; high: number }) {
  const max = 0.4;
  const pos = (v: number) => `${Math.max(0, Math.min(1, v / max)) * 100}%`;
  return (
    <div className="w-full">
      <div className="relative h-2 rounded-full bg-muted">
        <div className="absolute inset-y-0 left-0 w-[7.5%] rounded-l-full bg-rose-200/70" title="Below 3%: doesn't pencil" />
        <div
          className="absolute inset-y-0 rounded-full bg-gradient-to-r from-primary/40 to-primary"
          style={{ left: pos(low), width: `calc(${pos(high)} - ${pos(low)})` }}
        />
        <div
          className="absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-primary shadow"
          style={{ left: pos(mid) }}
        />
      </div>
      <div className="mt-1.5 flex justify-between text-[11px] text-muted-foreground tabular-nums">
        <span>
          Low <b className="font-semibold text-foreground">{pct(low)}</b>
        </span>
        <span>
          Mid <b className="font-semibold text-foreground">{pct(mid)}</b>
        </span>
        <span>
          High <b className="font-semibold text-foreground">{pct(high)}</b>
        </span>
      </div>
    </div>
  );
}

export function MatchRing({ score }: { score: number }) {
  const v = Math.round(Math.max(0, Math.min(1, score)) * 100);
  const r = 16;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative grid size-11 shrink-0 place-items-center" title="Match score: focus + fit + what we learned">
      <svg viewBox="0 0 40 40" className="size-11 -rotate-90">
        <circle cx="20" cy="20" r={r} className="fill-none stroke-muted" strokeWidth="4" />
        <circle
          cx="20"
          cy="20"
          r={r}
          className="fill-none stroke-primary transition-all"
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={`${(v / 100) * c} ${c}`}
        />
      </svg>
      <span className="absolute text-xs font-semibold tabular-nums">{v}</span>
    </div>
  );
}

export function SectionTitle({ icon: Icon, children, hint }: { icon: React.ElementType; children: React.ReactNode; hint?: string }) {
  return (
    <div className="mb-2 flex items-center gap-2">
      <Icon className="size-4 text-primary" />
      <h3 className="text-sm font-semibold">{children}</h3>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}
