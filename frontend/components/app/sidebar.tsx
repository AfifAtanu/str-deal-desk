"use client";

import { useMemo, useState } from "react";
import { House, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import { type ClientSummary, FOCUS_LABEL, type Focus, moneyK } from "@/lib/api";
import { FOCUS_STYLE, initials } from "./bits";

const FLAG_STYLE = {
  urgent: "bg-rose-500/20 text-rose-200 ring-rose-400/30",
  action: "bg-amber-400/20 text-amber-100 ring-amber-300/30",
  warn: "bg-orange-400/15 text-orange-100 ring-orange-300/25",
  info: "bg-sky-400/15 text-sky-100 ring-sky-300/25",
} as const;

export function Sidebar({
  clients,
  selected,
  onSelect,
}: {
  clients: ClientSummary[];
  selected: string;
  onSelect: (id: string) => void;
}) {
  const [q, setQ] = useState("");
  const [focus, setFocus] = useState<Focus | "all">("all");
  const list = useMemo(
    () =>
      clients.filter(
        (c) =>
          (focus === "all" || c.main_focus === focus) &&
          `${c.name} ${c.id} ${c.market_preferences.join(" ")}`.toLowerCase().includes(q.toLowerCase()),
      ),
    [clients, q, focus],
  );
  const needsAttention = clients.filter((c) => c.flags.some((f) => f.kind === "urgent" || f.kind === "action")).length;

  return (
    <aside className="sticky top-0 flex h-screen w-72 shrink-0 flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex items-center gap-2.5 px-5 pt-5 pb-4">
        <div className="grid size-9 place-items-center rounded-xl bg-sidebar-primary text-sidebar-primary-foreground shadow-lg shadow-black/20">
          <House className="size-5" />
        </div>
        <div>
          <div className="text-[15px] leading-tight font-semibold">STR Search</div>
          <div className="text-xs text-sidebar-foreground/60">Deal Desk for reps</div>
        </div>
      </div>

      <div className="px-4">
        <label className="flex items-center gap-2 rounded-lg bg-sidebar-accent px-3 py-2 text-sm ring-1 ring-sidebar-border focus-within:ring-sidebar-ring">
          <Search className="size-4 text-sidebar-foreground/50" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search clients or markets"
            className="w-full bg-transparent placeholder:text-sidebar-foreground/40 focus:outline-none"
          />
        </label>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {(["all", "cash_flow", "tax_savings", "appreciation", "lifestyle"] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFocus(f)}
              className={cn(
                "rounded-full px-2.5 py-1 text-[11px] font-medium transition",
                focus === f
                  ? "bg-sidebar-primary text-sidebar-primary-foreground"
                  : "bg-sidebar-accent text-sidebar-foreground/70 hover:text-sidebar-foreground",
              )}
            >
              {f === "all" ? "All" : FOCUS_LABEL[f]}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between px-5 text-[11px] tracking-wide text-sidebar-foreground/50 uppercase">
        <span>{list.length} clients</span>
        {needsAttention > 0 && <span className="text-amber-200/80">{needsAttention} need attention</span>}
      </div>

      <nav className="mt-2 flex-1 space-y-1 overflow-y-auto px-3 pb-4">
        {list.map((c) => {
          const active = c.id === selected;
          return (
            <button
              key={c.id}
              onClick={() => onSelect(c.id)}
              className={cn(
                "group w-full rounded-xl px-3 py-2.5 text-left transition",
                active ? "bg-sidebar-accent ring-1 ring-sidebar-primary/40" : "hover:bg-sidebar-accent/60",
              )}
            >
              <div className="flex items-center gap-3">
                <div
                  className={cn(
                    "grid size-9 shrink-0 place-items-center rounded-full text-xs font-semibold text-white",
                    FOCUS_STYLE[c.main_focus].avatar,
                  )}
                >
                  {initials(c.name)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="truncate text-sm font-medium">{c.name}</span>
                    <span className="text-[10px] text-sidebar-foreground/40">{c.id}</span>
                  </div>
                  <div className="text-xs text-sidebar-foreground/60">
                    {FOCUS_LABEL[c.main_focus]} · {moneyK(c.budget)} ·{" "}
                    <span className={c.send === 0 ? "text-orange-200" : ""}>{c.send} to send</span>
                  </div>
                </div>
              </div>
              {c.flags.length > 0 && (
                <div className="mt-2 ml-12 flex flex-wrap gap-1">
                  {c.flags.map((f) => (
                    <span key={f.label} className={cn("rounded-md px-1.5 py-0.5 text-[10px] font-medium ring-1 ring-inset", FLAG_STYLE[f.kind])}>
                      {f.label}
                    </span>
                  ))}
                </div>
              )}
            </button>
          );
        })}
        {list.length === 0 && <p className="px-3 py-6 text-center text-sm text-sidebar-foreground/50">No clients match.</p>}
      </nav>
    </aside>
  );
}
