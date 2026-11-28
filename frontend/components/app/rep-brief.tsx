"use client";

import { useState } from "react";
import {
  AlarmClock,
  Brain,
  ChevronDown,
  CircleHelp,
  Compass,
  Ear,
  Hammer,
  MessageCircleQuestion,
  PackageSearch,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { Recommendations } from "@/lib/api";
import { SETTING, SectionTitle } from "./bits";

const INSIGHT_ICON: Record<string, React.ElementType> = {
  deadline: AlarmClock,
  data_conflict: CircleHelp,
  must: Sparkles,
  implied_avoid: Ear,
  soft_cap: Ear,
  home: Compass,
  call_signal: Ear,
  undecided: Compass,
  unmapped_market: CircleHelp,
  unmapped_avoid: CircleHelp,
};

function Panel({ children, className }: { children: React.ReactNode; className?: string }) {
  return <section className={cn("rise rounded-2xl border bg-card p-4 shadow-sm", className)}>{children}</section>;
}

export function RepBrief({ recs, onJump }: { recs: Recommendations; onJump: (dealId: string) => void }) {
  const [openQ, setOpenQ] = useState<number | null>(0);
  const urgent = recs.insights.filter((i) => i.type === "deadline");

  return (
    <div className="space-y-4">
      {urgent.map((u) => (
        <div key={u.text} className="rise flex items-start gap-2 rounded-2xl bg-rose-600 p-4 text-sm text-white shadow-sm">
          <AlarmClock className="mt-0.5 size-4 shrink-0" />
          <span className="font-medium">{u.text}</span>
        </div>
      ))}

      {recs.next_questions.length > 0 && (
        <Panel className="border-primary/30 bg-gradient-to-b from-primary/8 to-card">
          <SectionTitle icon={MessageCircleQuestion} hint="to stop guessing">
            Ask on the next call
          </SectionTitle>
          <ol className="space-y-1.5">
            {recs.next_questions.map((q, i) => (
              <li key={i} className="rounded-lg bg-background/80 ring-1 ring-border">
                <button onClick={() => setOpenQ(openQ === i ? null : i)} className="flex w-full items-start gap-2 p-2.5 text-left text-sm">
                  <span className="grid size-5 shrink-0 place-items-center rounded-full bg-primary text-[11px] font-semibold text-primary-foreground">
                    {i + 1}
                  </span>
                  <span className="flex-1 font-medium">{q.q}</span>
                  <ChevronDown className={cn("mt-0.5 size-4 shrink-0 text-muted-foreground transition", openQ === i && "rotate-180")} />
                </button>
                {openQ === i && <p className="px-9 pb-2.5 text-xs text-muted-foreground">Why: {q.why}</p>}
              </li>
            ))}
          </ol>
        </Panel>
      )}

      {recs.client_asks.length > 0 && (
        <Panel>
          <SectionTitle icon={CircleHelp} hint="the client asked, we owe an answer">
            Open client questions
          </SectionTitle>
          <ul className="space-y-2 text-sm">
            {recs.client_asks.map((a, i) => (
              <li key={i} className="flex items-start gap-2 rounded-lg bg-amber-50 p-2.5 ring-1 ring-amber-200 ring-inset">
                <span className="flex-1">&ldquo;{a.question}&rdquo;</span>
                <button onClick={() => onJump(a.deal_id)} className="font-mono text-[11px] text-amber-800 underline-offset-2 hover:underline">
                  {a.deal_id}
                </button>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {recs.revealed.statements.length > 0 && (
        <Panel>
          <SectionTitle icon={Brain} hint={`${recs.revealed.likes} likes · ${recs.revealed.dislikes} passes`}>
            What their reactions say
          </SectionTitle>
          <ul className="space-y-2 text-sm">
            {recs.revealed.statements.map((s, i) => (
              <li key={i} className="flex gap-2">
                <span
                  className={cn(
                    "mt-1 h-fit shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase",
                    s.kind === "new" && "bg-indigo-100 text-indigo-700",
                    s.kind === "confirms" && "bg-emerald-100 text-emerald-700",
                    s.kind === "avoid" && "bg-rose-100 text-rose-700",
                  )}
                >
                  {s.kind === "new" ? "New" : s.kind === "confirms" ? "Confirmed" : "Avoid?"}
                </span>
                <span>{s.text}</span>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {recs.sourcing_gaps.length > 0 && (
        <Panel>
          <SectionTitle icon={PackageSearch} hint="for the analysts">
            What to source next
          </SectionTitle>
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
            {recs.sourcing_gaps.map((g, i) => (
              <li key={i}>{g}</li>
            ))}
          </ul>
        </Panel>
      )}

      {recs.insights.filter((i) => i.type !== "deadline").length > 0 && (
        <Panel>
          <SectionTitle icon={Ear}>Heard in notes &amp; calls</SectionTitle>
          <ul className="space-y-2 text-sm">
            {recs.insights
              .filter((i) => i.type !== "deadline")
              .map((ins, k) => {
                const Icon = INSIGHT_ICON[ins.type] ?? Ear;
                return (
                  <li key={k} className="flex gap-2">
                    <Icon className={cn("mt-0.5 size-4 shrink-0", ins.type === "data_conflict" ? "text-orange-500" : "text-muted-foreground")} />
                    <span className={cn(ins.type === "data_conflict" && "font-medium")}>{ins.text}</span>
                  </li>
                );
              })}
          </ul>
        </Panel>
      )}

      {recs.near_misses.length > 0 && (
        <Panel>
          <SectionTitle icon={Hammer} hint="one change from a yes">
            Near misses
          </SectionTitle>
          <ul className="space-y-2.5 text-sm">
            {recs.near_misses.map((n) => (
              <li key={n.deal_id}>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-muted-foreground">{n.deal_id}</span>
                  <span className="font-medium">
                    {n.city}, {n.state}
                  </span>
                  <span className="ml-auto text-xs text-rose-600">{n.gap}</span>
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">{n.lever}</p>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}

export function MarketSuggestions({ recs }: { recs: Recommendations }) {
  const s = recs.market_suggestions;
  if (!s.suggestions.length) return null;
  return (
    <section className="rise">
      <SectionTitle icon={Compass} hint={s.undecided ? "they haven't picked a market yet" : "where the fits are"}>
        {s.undecided ? "Where should they buy?" : "Best-fit markets"}
      </SectionTitle>
      <div className="grid gap-3 md:grid-cols-3">
        {s.suggestions.map((m, i) => {
          const st = SETTING[m.setting as keyof typeof SETTING];
          const Icon = st?.Icon ?? Compass;
          return (
            <div key={m.market} className={cn("relative overflow-hidden rounded-2xl border bg-card p-4 shadow-sm", i === 0 && "ring-2 ring-primary/40")}>
              <Icon className="absolute -right-3 -bottom-3 size-20 text-muted/70" />
              <div className="relative">
                <div className="flex items-center justify-between">
                  <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset", st?.tone)}>
                    <Icon className="size-3" /> {st?.label}
                  </span>
                  {i === 0 && <span className="text-[11px] font-semibold text-primary">Top pick</span>}
                </div>
                <div className="mt-2 text-base font-semibold">
                  {m.market}, {m.state}
                </div>
                <div className="text-xs text-muted-foreground">
                  {m.passing_deals} deal{m.passing_deals !== 1 && "s"} fit
                  {m.drive_hours != null && (m.drive_hours <= 8 ? ` · ~${m.drive_hours}h drive` : " · a flight away")}
                </div>
                <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
                  {m.reasons.slice(1, 4).map((r, k) => (
                    <li key={k}>• {r}</li>
                  ))}
                </ul>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
