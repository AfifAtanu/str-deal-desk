"use client";

import { Ban, BedDouble, Copy, Hourglass, Phone, ThumbsDown, ThumbsUp, TrendingDown, Wallet, Hammer } from "lucide-react";
import { cn } from "@/lib/utils";
import { type ClientDetail, type ExcludedDeal, money } from "@/lib/api";
import { MarketChip } from "./bits";

export const RULES: Record<string, { label: string; Icon: React.ElementType; tone: string; blurb: string }> = {
  over_budget: { label: "Over budget", Icon: Wallet, tone: "text-orange-700 bg-orange-50", blurb: "Cash needed is above their limit" },
  doesnt_pencil: { label: "Doesn't pencil", Icon: TrendingDown, tone: "text-rose-700 bg-rose-50", blurb: "Low-case return under the minimum" },
  min_bedrooms: { label: "Too few bedrooms", Icon: BedDouble, tone: "text-slate-700 bg-slate-100", blurb: "Below their bedroom minimum" },
  avoided_market: { label: "Avoided market", Icon: Ban, tone: "text-red-700 bg-red-50", blurb: "A place they said no to" },
  client_passed: { label: "Client passed", Icon: ThumbsDown, tone: "text-zinc-700 bg-zinc-100", blurb: "Thumbs down on this house" },
  snoozed: { label: "Snoozed", Icon: Hourglass, tone: "text-indigo-700 bg-indigo-50", blurb: "Passed for timing, not the house" },
  duplicate_property: { label: "Duplicate house", Icon: Copy, tone: "text-teal-700 bg-teal-50", blurb: "Another plan of a house already shown" },
};

export function ExcludedList({ items }: { items: ExcludedDeal[] }) {
  const groups = Object.entries(
    items.reduce<Record<string, ExcludedDeal[]>>((acc, e) => {
      (acc[e.rule] ||= []).push(e);
      return acc;
    }, {}),
  ).sort((a, b) => b[1].length - a[1].length);

  if (!items.length) return <Empty text="Nothing was filtered out." />;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {groups.map(([rule, list]) => {
          const r = RULES[rule];
          return (
            <a key={rule} href={`#rule-${rule}`} className={cn("inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium", r?.tone)}>
              {r && <r.Icon className="size-3.5" />} {r?.label ?? rule} <b>{list.length}</b>
            </a>
          );
        })}
      </div>
      {groups.map(([rule, list]) => {
        const r = RULES[rule];
        return (
          <section key={rule} id={`rule-${rule}`} className="overflow-hidden rounded-2xl border bg-card shadow-sm">
            <header className="flex items-center gap-2 border-b bg-muted/40 px-4 py-2.5">
              <span className={cn("grid size-7 place-items-center rounded-lg", r?.tone)}>{r && <r.Icon className="size-4" />}</span>
              <div>
                <div className="text-sm font-semibold">
                  {r?.label ?? rule} <span className="font-normal text-muted-foreground">({list.length})</span>
                </div>
                <div className="text-xs text-muted-foreground">{r?.blurb}</div>
              </div>
            </header>
            <ul className="divide-y">
              {list.map((e) => (
                <li key={e.deal_id} className="grid gap-1 px-4 py-2.5 text-sm md:grid-cols-[5rem_1fr_7rem]">
                  <span className="font-mono text-xs text-muted-foreground">{e.deal_id}</span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">
                        {e.city}, {e.state}
                      </span>
                      <MarketChip market={e.market} setting={e.setting} />
                      {e.near_miss && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                          <Hammer className="size-3" /> Near miss
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-muted-foreground">{e.detail}</div>
                    {e.all_rules.length > 1 && (
                      <div className="text-[11px] text-muted-foreground/80">
                        Also: {e.all_rules.slice(1).map((x) => RULES[x.rule]?.label ?? x.rule).join(", ")}
                      </div>
                    )}
                    {e.near_miss && <div className="mt-1 text-xs text-amber-800">{e.near_miss.lever}</div>}
                  </div>
                  <span className="text-right text-xs text-muted-foreground tabular-nums md:text-sm">{money(e.numbers.cash_needed)} cash</span>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

export function Timeline({ detail }: { detail: ClientDetail }) {
  const events = [
    ...detail.calls.map((c) => ({ date: c.call_date, kind: "call" as const, text: c.summary, deal: null as string | null, id: `c${c.call_date}` })),
    ...detail.feedback.map((f) => ({ date: f.created_at, kind: f.reaction, text: f.comment ?? "", deal: f.deal_id, id: `f${f.id}` })),
  ].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));

  if (!events.length) return <Empty text="No calls or reactions yet." />;
  return (
    <ol className="relative ml-3 space-y-4 border-l pl-6">
      {events.map((e) => {
        const Icon = e.kind === "call" ? Phone : e.kind === "up" ? ThumbsUp : ThumbsDown;
        return (
          <li key={e.id} className="relative">
            <span
              className={cn(
                "absolute top-0.5 -left-[35px] grid size-6 place-items-center rounded-full ring-4 ring-background",
                e.kind === "call" && "bg-primary text-primary-foreground",
                e.kind === "up" && "bg-emerald-500 text-white",
                e.kind === "down" && "bg-rose-500 text-white",
              )}
            >
              <Icon className="size-3" />
            </span>
            <div className="text-xs text-muted-foreground">
              {e.date} · {e.kind === "call" ? "Call summary" : e.kind === "up" ? "Liked" : "Passed"}
              {e.deal && <span className="ml-1 font-mono">{e.deal}</span>}
            </div>
            <p className={cn("text-sm", !e.text && "text-muted-foreground italic")}>{e.text || "No comment"}</p>
          </li>
        );
      })}
    </ol>
  );
}

export function Empty({ text }: { text: string }) {
  return <div className="rounded-2xl border border-dashed p-10 text-center text-sm text-muted-foreground">{text}</div>;
}
