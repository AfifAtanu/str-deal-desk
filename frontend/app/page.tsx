"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, Filter, History, ListChecks, Send, X } from "lucide-react";

import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Sidebar } from "@/components/app/sidebar";
import { ClientHeader } from "@/components/app/client-header";
import { DealCard } from "@/components/app/deal-card";
import { MarketSuggestions, RepBrief } from "@/components/app/rep-brief";
import { Empty, ExcludedList, Timeline } from "@/components/app/lists";
import {
  type ClientDetail,
  type ClientSummary,
  type Recommendations,
  getClient,
  getClients,
  getRecs,
  postFeedback,
} from "@/lib/api";

type Toast = { title: string; lines: string[] };

export default function Page() {
  const [clients, setClients] = useState<ClientSummary[]>([]);
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<ClientDetail | null>(null);
  const [recs, setRecs] = useState<Recommendations | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState("send");
  const [toast, setToast] = useState<Toast | null>(null);

  const current = useRef("");
  const load = useCallback(async (id: string) => {
    current.current = id;
    const [d, r] = await Promise.all([getClient(id), getRecs(id)]);
    if (current.current !== id) return r; // a newer client was picked meanwhile
    setDetail(d);
    setRecs(r);
    setError(null);
    return r;
  }, []);

  // Data is fetched from event handlers (first load, client click, feedback), not effects.
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const c = await getClients();
        if (!alive) return;
        setClients(c);
        if (c[0]) {
          setSelected(c[0].id);
          await load(c[0].id);
        }
      } catch (e) {
        if (alive) setError(String(e));
      }
    })();
    return () => {
      alive = false;
    };
  }, [load]);

  function selectClient(id: string) {
    if (id === selected) return;
    setDetail(null);
    setRecs(null);
    setTab("send");
    setSelected(id);
    load(id).catch((e) => setError(String(e)));
  }

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 6500);
    return () => clearTimeout(t);
  }, [toast]);

  const liked = useMemo(() => {
    const last = new Map<string, string>();
    for (const f of [...(detail?.feedback ?? [])].sort((a, b) => (a.created_at < b.created_at ? -1 : 1))) last.set(f.deal_id, f.reaction);
    return new Set([...last].filter(([, r]) => r === "up").map(([d]) => d));
  }, [detail]);

  async function sendFeedback(dealId: string, reaction: "up" | "down", comment: string) {
    const before = recs?.ranked.filter((r) => r.top_pick).map((r) => r.deal_id) ?? [];
    await postFeedback({ client_id: selected, deal_id: dealId, reaction, comment: comment || undefined });
    const after = await load(selected);
    const now = after.ranked.filter((r) => r.top_pick).map((r) => r.deal_id);
    const left = before.filter((d) => !now.includes(d));
    const joined = now.filter((d) => !before.includes(d));
    const lines = [
      ...left.map((d) => `${d} left the send list`),
      ...joined.map((d) => `${d} joined the send list`),
    ];
    if (!lines.length) lines.push(before.join() === now.join() ? "Send list unchanged; scores updated." : "Send list re-ordered.");
    setToast({ title: `${reaction === "up" ? "Like" : "Pass"} saved for ${dealId}. Ranking updated.`, lines });
    getClients().then(setClients);
  }

  function jumpTo(dealId: string) {
    const inRanked = recs?.ranked.find((r) => r.deal_id === dealId);
    setTab(inRanked ? (inRanked.top_pick ? "send" : "more") : "filtered");
    setTimeout(() => document.getElementById(`deal-${dealId}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 80);
  }

  const send = recs?.ranked.filter((r) => r.top_pick) ?? [];
  const more = recs?.ranked.filter((r) => !r.top_pick) ?? [];

  return (
    <div className="flex min-h-screen">
      <Sidebar clients={clients} selected={selected} onSelect={selectClient} />

      <main className="min-w-0 flex-1">
        <div className="mx-auto max-w-[1400px] space-y-6 p-6 lg:p-8">
          {error && (
            <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              Couldn&apos;t reach the API. Is the backend running on port 8000? <span className="opacity-70">({error})</span>
            </div>
          )}

          {!detail || !recs ? (
            !error && <LoadingState />
          ) : (
            <>
              <ClientHeader detail={detail} recs={recs} />

              <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
                <div className="min-w-0 space-y-6">
                  <MarketSuggestions recs={recs} />

                  <Tabs value={tab} onValueChange={(v) => setTab(String(v))}>
                    <TabsList variant="line" className="h-auto w-full justify-start gap-4 border-b pb-0">
                      <Tab value="send" icon={Send} label="Send list" count={send.length} />
                      <Tab value="more" icon={ListChecks} label="Other eligible" count={more.length} />
                      <Tab value="filtered" icon={Filter} label="Filtered out" count={recs.excluded.length} />
                      <Tab value="history" icon={History} label="Timeline" count={detail.feedback.length + detail.calls.length} />
                    </TabsList>

                    <TabsContent value="send" className="space-y-4 pt-4">
                      <p className="text-sm text-muted-foreground">
                        The {send.length} best fits right now, picked so the client sees fewer, more different options. Log their
                        reaction on each one and the list re-ranks.
                      </p>
                      {send.length === 0 && <Empty text="No deal passes every rule for this client. Check Near misses and What to source next." />}
                      {send.map((d) => (
                        <div id={`deal-${d.deal_id}`} key={d.deal_id}>
                          <DealCard deal={d} onFeedback={sendFeedback} liked={liked.has(d.deal_id)} />
                        </div>
                      ))}
                    </TabsContent>

                    <TabsContent value="more" className="space-y-3 pt-4">
                      {more.length === 0 && <Empty text="Every eligible deal is already on the send list." />}
                      {more.map((d) => (
                        <div id={`deal-${d.deal_id}`} key={d.deal_id}>
                          <DealCard deal={d} onFeedback={sendFeedback} compact liked={liked.has(d.deal_id)} />
                        </div>
                      ))}
                    </TabsContent>

                    <TabsContent value="filtered" className="pt-4">
                      <ExcludedList items={recs.excluded} />
                    </TabsContent>

                    <TabsContent value="history" className="pt-4">
                      <Timeline detail={detail} />
                    </TabsContent>
                  </Tabs>
                </div>

                <aside className="xl:sticky xl:top-6 xl:h-fit">
                  <RepBrief recs={recs} onJump={jumpTo} />
                </aside>
              </div>
            </>
          )}
        </div>
      </main>

      {toast && (
        <div className="rise fixed right-6 bottom-6 z-50 w-80 rounded-2xl border bg-card p-4 shadow-xl">
          <div className="flex items-start gap-2">
            <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" />
            <div className="flex-1">
              <div className="text-sm font-semibold">{toast.title}</div>
              <ul className="mt-1 space-y-0.5 text-xs text-muted-foreground">
                {toast.lines.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
            <button onClick={() => setToast(null)} className="text-muted-foreground hover:text-foreground">
              <X className="size-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function Tab({ value, icon: Icon, label, count }: { value: string; icon: React.ElementType; label: string; count: number }) {
  return (
    <TabsTrigger value={value} className="flex-none px-1 pb-2.5 text-sm">
      <Icon className="size-4" /> {label}
      <span className="rounded-full bg-muted px-1.5 text-[11px] text-muted-foreground tabular-nums">{count}</span>
    </TabsTrigger>
  );
}

function LoadingState() {
  return (
    <div className="space-y-6">
      <Skeleton className="h-52 w-full rounded-2xl" />
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <div className="space-y-4">
          <Skeleton className="h-40 rounded-2xl" />
          <Skeleton className="h-56 rounded-2xl" />
          <Skeleton className="h-56 rounded-2xl" />
        </div>
        <Skeleton className="h-96 rounded-2xl" />
      </div>
    </div>
  );
}
