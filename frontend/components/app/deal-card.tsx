"use client";

import { useState } from "react";
import {
  BedDouble,
  Car,
  Check,
  ChevronDown,
  Copy,
  Info,
  MessageSquareQuote,
  Minus,
  Plus,
  Shuffle,
  ThumbsDown,
  ThumbsUp,
  TriangleAlert,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { type RankedDeal, money, moneyK } from "@/lib/api";
import { CocRange, MarketChip, MatchRing } from "./bits";

const QUICK = {
  up: ["Love this one", "Great views", "This is the vibe", "Numbers look solid"],
  down: ["Price feels high for the size", "Too close to the neighbors", "Location isn't great", "Returns are too thin at the low end", "Too much renovation for us", "Bad timing for us right now"],
};

const TRAIT = { views: "Views", seclusion: "Privacy", waterfront: "On the water", ski: "Ski access", cabin: "Cabin feel", unique: "Standout amenity" } as Record<string, string>;

function lineKind(line: string) {
  if (line.startsWith("Adjusted for:")) {
    const neg = /smaller|above|disliked|thin|heavy|no |past|flight|wanted within/i.test(line);
    return { kind: neg ? "minus" : "plus", text: line.replace("Adjusted for: ", "") };
  }
  if (line.startsWith("Moved up for variety")) return { kind: "variety", text: line };
  return { kind: "check", text: line };
}

export function DealCard({
  deal,
  onFeedback,
  compact = false,
  liked = false,
}: {
  deal: RankedDeal;
  onFeedback: (id: string, r: "up" | "down", c: string) => Promise<void>;
  compact?: boolean;
  liked?: boolean;
}) {
  const [open, setOpen] = useState(!compact);
  const [mode, setMode] = useState<"up" | "down" | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const n = deal.numbers;
  const variety = deal.explanation.some((l) => l.startsWith("Moved up for variety"));

  async function send(r: "up" | "down") {
    setBusy(true);
    try {
      await onFeedback(deal.deal_id, r, comment);
      setComment("");
      setMode(null);
    } finally {
      setBusy(false);
    }
  }

  async function copyPitch() {
    await navigator.clipboard.writeText(deal.pitch);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  return (
    <article className="rise group overflow-hidden rounded-2xl border bg-card shadow-sm transition hover:shadow-md">
      <div className="flex gap-4 p-5">
        <div className="flex flex-col items-center gap-2">
          <div className="grid size-8 place-items-center rounded-full bg-foreground text-sm font-semibold text-background">{deal.rank}</div>
          <MatchRing score={deal.score} />
        </div>

        <div className="min-w-0 flex-1 space-y-3">
          <header className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-base leading-snug font-semibold">
                {deal.address}
                <span className="font-normal text-muted-foreground">
                  {" "}
                  · {deal.city}, {deal.state}
                </span>
              </h3>
              <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
                <MarketChip market={deal.market} setting={deal.setting} />
                <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-muted-foreground">
                  <BedDouble className="size-3" /> {deal.bedrooms ?? "?"} bd
                </span>
                <span className="rounded-full bg-muted px-2 py-0.5 text-muted-foreground">{moneyK(deal.purchase_price)} price</span>
                {deal.drive_hours != null && deal.drive_hours <= 8 && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-muted-foreground">
                    <Car className="size-3" /> ~{deal.drive_hours}h
                  </span>
                )}
                {deal.matched_traits.map((t) => (
                  <span key={t} className="rounded-full bg-primary/10 px-2 py-0.5 font-medium text-primary">
                    {TRAIT[t] ?? t}
                  </span>
                ))}
                {liked && <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-medium text-emerald-800">Client liked</span>}
                {variety && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2 py-0.5 font-medium text-indigo-800">
                    <Shuffle className="size-3" /> Variety pick
                  </span>
                )}
              </div>
            </div>
            <span className="font-mono text-[11px] text-muted-foreground">{deal.deal_id}</span>
          </header>

          <div className="grid items-end gap-4 sm:grid-cols-[auto_auto_1fr]">
            <div>
              <div className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">Cash needed</div>
              <div className="text-xl font-semibold tabular-nums">{money(n.cash_needed)}</div>
            </div>
            <div>
              <div className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">Cash flow / yr</div>
              <div className={cn("text-xl font-semibold tabular-nums", n.cash_flow.mid < 0 && "text-rose-600")}>{moneyK(n.cash_flow.mid)}</div>
            </div>
            <div className="min-w-48">
              <div className="mb-1.5 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">Cash-on-cash</div>
              <CocRange {...n.coc} />
            </div>
          </div>

          {open && (
            <ul className="space-y-1.5 text-sm">
              {deal.explanation.map((line, i) => {
                const { kind, text } = lineKind(line);
                const Icon = kind === "minus" ? Minus : kind === "plus" ? Plus : kind === "variety" ? Shuffle : Check;
                return (
                  <li key={i} className="flex gap-2">
                    <Icon
                      className={cn(
                        "mt-0.5 size-4 shrink-0 rounded-full p-0.5",
                        kind === "minus" && "bg-rose-100 text-rose-600",
                        kind === "plus" && "bg-emerald-100 text-emerald-700",
                        kind === "variety" && "bg-indigo-100 text-indigo-700",
                        kind === "check" && "bg-primary/10 text-primary",
                      )}
                    />
                    <span className={cn(kind !== "check" && "text-muted-foreground")}>{text}</span>
                  </li>
                );
              })}
            </ul>
          )}

          {open && [...deal.cautions, ...deal.data_flags].length > 0 && (
            <div className="space-y-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 ring-1 ring-amber-200 ring-inset">
              {[...new Set([...deal.cautions, ...deal.data_flags])].map((c, i) => (
                <div key={i} className="flex gap-1.5">
                  <TriangleAlert className="mt-0.5 size-3.5 shrink-0" /> {c}
                </div>
              ))}
            </div>
          )}

          {open && (
            <div className="rounded-lg border border-dashed bg-muted/30 p-3 text-sm">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted-foreground">
                  <MessageSquareQuote className="size-3.5" /> Ready-to-send note
                </span>
                <button onClick={copyPitch} className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                  {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
              <p className="text-muted-foreground">{deal.pitch}</p>
            </div>
          )}
        </div>
      </div>

      <footer className="border-t bg-muted/30 px-5 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-medium text-muted-foreground">Client reaction</span>
          <Button size="sm" variant={mode === "up" ? "default" : "outline"} onClick={() => setMode(mode === "up" ? null : "up")}>
            <ThumbsUp className="size-4" /> Liked it
          </Button>
          <Button
            size="sm"
            variant="outline"
            className={cn(mode === "down" && "border-rose-300 bg-rose-50 text-rose-700")}
            onClick={() => setMode(mode === "down" ? null : "down")}
          >
            <ThumbsDown className="size-4" /> Passed
          </Button>
          {compact && (
            <button onClick={() => setOpen(!open)} className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground">
              <Info className="size-3.5" /> {open ? "Less" : "Why this deal"}
              <ChevronDown className={cn("size-3.5 transition", open && "rotate-180")} />
            </button>
          )}
        </div>

        {mode && (
          <div className="rise mt-3 space-y-2">
            <div className="flex flex-wrap gap-1.5">
              {QUICK[mode].map((q) => (
                <button
                  key={q}
                  onClick={() => setComment(q)}
                  className={cn(
                    "rounded-full border px-2.5 py-1 text-xs transition hover:bg-background",
                    comment === q ? "border-primary bg-primary/10 text-primary" : "bg-background/60",
                  )}
                >
                  {q}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !busy && send(mode)}
                placeholder="What did the client say? (optional, but it teaches the ranking)"
                className="h-9 flex-1 rounded-lg border bg-background px-3 text-sm focus:ring-2 focus:ring-ring/40 focus:outline-none"
                autoFocus
              />
              <Button size="sm" className="h-9" disabled={busy} onClick={() => send(mode)}>
                {busy ? "Saving..." : mode === "up" ? "Save like" : "Save pass"}
              </Button>
            </div>
          </div>
        )}
      </footer>
    </article>
  );
}
