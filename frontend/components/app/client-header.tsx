"use client";

import { CalendarDays, Phone } from "lucide-react";
import { type ClientDetail, type Recommendations, money, pct } from "@/lib/api";
import { FocusChip, FOCUS_STYLE, initials, SETTING } from "./bits";
import { cn } from "@/lib/utils";

export function ClientHeader({ detail, recs }: { detail: ClientDetail; recs: Recommendations }) {
  const c = detail.client;
  const limit = c.budget * (c.budget_flexibility === "flexible" ? 1.1 : 1);
  const lastCall = detail.calls[detail.calls.length - 1];
  const settings = Object.entries(c.setting_rank ?? {}).sort((a, b) => a[1] - b[1]);

  const stats = [
    { label: "Max cash in", value: money(limit), sub: c.budget_flexibility === "flexible" ? `${money(c.budget)} + 10% flex` : "strict budget" },
    { label: "Down payment", value: pct(c.down_payment_pct), sub: c.cohost_fee_pct ? `co-host ${pct(c.cohost_fee_pct)}` : "self-managed" },
    { label: "Bedrooms", value: `${c.min_bedrooms}+`, sub: `${c.renovation_appetite} renovation` },
    {
      label: "Deals",
      value: `${recs.top_pick_count} to send`,
      sub: `${recs.ranked.length} eligible · ${recs.excluded.length} filtered`,
    },
  ];

  return (
    <section className="rise overflow-hidden rounded-2xl border bg-card shadow-sm">
      <div className="relative bg-gradient-to-br from-primary/12 via-secondary to-transparent px-6 pt-6 pb-5">
        <div className="bg-dots pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative flex flex-wrap items-start gap-4">
          <div className={cn("grid size-14 place-items-center rounded-2xl text-lg font-semibold text-white shadow-md", FOCUS_STYLE[c.main_focus].avatar)}>
            {initials(c.name)}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight">{c.name}</h1>
              <FocusChip focus={c.main_focus} />
              <span className="text-xs text-muted-foreground">{c.id}</span>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              Wants{" "}
              <b className="font-medium text-foreground">
                {c.market_preferences.length ? c.market_preferences.join(", ") : "no market yet"}
              </b>
              {c.avoid_markets.length > 0 && (
                <>
                  {" "}
                  · avoids <b className="font-medium text-foreground">{c.avoid_markets.join(", ")}</b>
                </>
              )}
              {c.wow_factors.length > 0 && (
                <>
                  {" "}
                  · loves <b className="font-medium text-foreground">{c.wow_factors.join(", ")}</b>
                </>
              )}
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {settings.map(([k, rank]) => {
                const s = SETTING[k as keyof typeof SETTING];
                if (!s) return null;
                return (
                  <span key={k} className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] ring-1 ring-inset", s.tone, rank > 1 && "opacity-60")}>
                    <s.Icon className="size-3" /> #{rank} {s.label}
                  </span>
                );
              })}
              <span className="inline-flex items-center gap-1 rounded-full bg-background/70 px-2 py-0.5 text-[11px] text-muted-foreground ring-1 ring-border ring-inset">
                <CalendarDays className="size-3" /> onboarded {c.onboarded_at}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 divide-x divide-y border-t md:grid-cols-4 md:divide-y-0">
        {stats.map((s) => (
          <div key={s.label} className="px-5 py-3.5">
            <div className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{s.label}</div>
            <div className="mt-0.5 text-lg font-semibold tabular-nums">{s.value}</div>
            <div className="text-xs text-muted-foreground">{s.sub}</div>
          </div>
        ))}
      </div>

      {(c.notes || lastCall) && (
        <div className="grid gap-3 border-t bg-muted/40 px-6 py-4 text-sm md:grid-cols-2">
          {c.notes && (
            <p>
              <span className="mr-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">Notes</span>
              {c.notes}
            </p>
          )}
          {lastCall && (
            <p>
              <span className="mr-1.5 inline-flex items-center gap-1 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                <Phone className="size-3" /> Last call {lastCall.call_date}
              </span>
              {lastCall.summary}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
