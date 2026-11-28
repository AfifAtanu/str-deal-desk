"""Part B: turn free text (client notes, call summaries, feedback comments)
into structured, explainable signals. Deliberately rule-based: it is free,
deterministic, testable, and every signal can be traced to the sentence that
produced it. An LLM extractor would slot in behind the same `Signals` shape.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SETTINGS = ("lake_mountain", "beach_coastal", "urban_hybrid")

SETTING_KEYWORDS = {
    "lake_mountain": r"\b(lake|lakes|mountain|mountains|cabin|cabins|ski|skiing|smokies|gatlinburg|poconos)\b",
    "beach_coastal": r"\b(beach|coastal|gulf|panhandle|on the water|waterfront)\b",
    "urban_hybrid": r"\b(city|urban|downtown)\b",
}
SETTING_VETO = {
    "lake_mountain": r"not interested in (the )?(mountain|cabin)",
    "beach_coastal": r"not interested in (the )?beach",
}

# Wanted traits -> regex over deal highlights/notes. Keys are the tags we match on.
TRAIT_DEAL_PATTERNS = {
    "views": r"views",
    "seclusion": r"privacy|wooded|secluded|quiet street",
    # strict: being ON the water, not "short walk to lake access" or "fifteen minutes to the beach"
    "waterfront": r"lakefront|private dock|on the water|beachfront|oceanfront|waterfront",
    "ski": r"ski",
    "cabin": r"log-cabin|cabin",
    "unique": r"mini golf|pickleball|movie theater|game room|sauna",
}
TRAIT_TEXT_PATTERNS = {
    "views": r"\bviews?\b",
    "seclusion": r"seclu|privacy|private",
    "waterfront": r"on the water|waterfront|\bdock\b|lake access|lakefront",
    "ski": r"\bski|skiing\b",
    "cabin": r"cabin",
}

MUST_RX = r"\bmust\b|above all|really wants|non-negotiable|deal.?breaker"
PARTY_MARKET_WORDS = r"party|parties|bachelor|spring-break|event groups|sports and event"
PARTY_CLIENT_WORDS = r"\bparty\b|\bparties\b|party travel"

# Down-vote comment -> lesson learned about this client.
COMMENT_LESSONS = [
    (r"too close to the neighbors|backyard feels too small", "wants_space", "wants more lot / room from neighbors"),
    (r"price feels high", "price_sensitive", "finds price high for the size"),
    (r"location isn.t great|too far from anything", "bad_market", "disliked the location"),
    (r"returns are too thin", "wants_returns", "wants a stronger low-case return"),
    (r"too much renovation|fix a 1970s kitchen|more cash than we want", "less_work_or_cash", "wants less renovation / less cash in"),
    (r"cabin feel", "wants_cabin", "wants a real cabin feel"),
    (r"party town|parties", "party_averse", "does not want party-travel markets"),
]
UP_LESSONS = [
    (r"views", "views"),
    (r"\bdock\b|water|lake access", "waterfront"),
    (r"vibe we want|close to what we pictured", None),
]

CAP_RE = re.compile(r"under (?:about )?\$?(\d{2,3})k", re.I)


@dataclass
class Signals:
    setting_weight: dict = field(default_factory=dict)       # setting -> 0..1
    setting_notes: list = field(default_factory=list)
    must_traits: dict = field(default_factory=dict)          # trait -> source sentence
    cohost_committed: bool = False
    vetoed_settings: dict = field(default_factory=dict)      # setting -> source ("call 2026-09-02")
    wanted_traits: set = field(default_factory=set)
    avoid_party: bool = False
    renovation_override: str | None = None
    soft_cash_cap: float | None = None
    deadline_note: str | None = None
    lessons: dict = field(default_factory=dict)              # code -> list[str] (from comments)
    evidence: list = field(default_factory=list)             # human-readable trail for the rep


def _latest(calls):
    return sorted(calls, key=lambda c: c["call_date"])


def extract(client: dict, calls: list[dict], feedback: list[dict]) -> Signals:
    s = Signals()
    rank_w = {1: 1.0, 2: 0.6, 3: 0.3}
    for st in SETTINGS:
        s.setting_weight[st] = rank_w.get((client.get("setting_rank") or {}).get(st), 0.3)

    texts = [("notes", client.get("notes") or "")] + [
        (f"call {c['call_date']}", c["summary"]) for c in _latest(calls)
    ]
    n = len(texts)
    for i, (src, text) in enumerate(texts):
        low = text.lower()
        recency = 0.15 + 0.15 * (i / max(n - 1, 1))  # later mentions weigh a bit more
        vetoed_here = {st for st, rx in SETTING_VETO.items() if re.search(rx, low)}
        for st, rx in SETTING_KEYWORDS.items():
            if st not in vetoed_here and re.search(rx, low):
                s.setting_weight[st] = min(1.0, s.setting_weight[st] + recency)
                s.setting_notes.append(f"{src}: mentions {st.replace('_', '/')} ('{_snip(text, rx)}')")
        for st, rx in SETTING_VETO.items():
            if re.search(rx, low):
                s.setting_weight[st] = 0.0
                s.vetoed_settings[st] = src
                s.evidence.append(f"{src}: rules out {st.replace('_', '/')}")
        for trait, rx in TRAIT_TEXT_PATTERNS.items():
            if re.search(rx, low):
                s.wanted_traits.add(trait)
        if re.search(PARTY_CLIENT_WORDS, low):
            s.avoid_party = True
            s.evidence.append(f"{src}: worried about party/group travel")
        if re.search(r"does not want to manage renovations|light work only|minimal amenities", low):
            s.renovation_override = "light"
            s.evidence.append(f"{src}: wants little or no renovation")
        m = CAP_RE.search(text)
        if m:
            s.soft_cash_cap = float(m.group(1)) * 1000
            s.evidence.append(f"{src}: total cash 'under about ${m.group(1)}K'")
        if re.search(r"1031|identif", low):
            m2 = re.search(r"(?:by|closes) (?:December|Dec) (\d+)", text, re.I)
            s.deadline_note = f"1031 exchange deadline{(' Dec ' + m2.group(1)) if m2 else ''}: prioritize speed"

    # "Must"-strength statements, from notes, calls and comments.
    must_sources = texts + [(f"comment on {f['deal_id']}", f.get("comment") or "") for f in feedback]
    for src, text in must_sources:
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if re.search(MUST_RX, sentence, re.I):
                for trait, rx in TRAIT_TEXT_PATTERNS.items():
                    if re.search(rx, sentence, re.I):
                        s.must_traits[trait] = f"{src}: \"{sentence.strip()}\""
                        s.wanted_traits.add(trait)
    s.cohost_committed = any(re.search(r"co-host|property manager", t, re.I) for _, t in texts)

    for t in client.get("wow_factors") or []:
        s.wanted_traits.add(t)

    # Feedback comments: latest reaction per deal only (people change their minds).
    for fb in _final_reactions(feedback).values():
        c = (fb.get("comment") or "").lower()
        if not c:
            continue
        if fb["reaction"] == "down":
            for rx, code, label in COMMENT_LESSONS:
                if re.search(rx, c):
                    s.lessons.setdefault(code, []).append(fb["deal_id"])
                    if code == "party_averse":
                        s.avoid_party = True
        else:
            for rx, trait in UP_LESSONS:
                if trait and re.search(rx, c):
                    s.wanted_traits.add(trait)
    return s


def _snip(text, rx):
    m = re.search(rx, text, re.I)
    return m.group(0) if m else ""


def _final_reactions(feedback: list[dict]) -> dict:
    """Latest reaction per deal (by date, then insertion order)."""
    out = {}
    for fb in sorted(feedback, key=lambda f: (str(f.get("created_at")), f.get("id") or 0)):
        out[fb["deal_id"]] = fb
    return out


final_reactions = _final_reactions


def market_is_party(market: dict | None) -> bool:
    return bool(market and re.search(PARTY_MARKET_WORDS, (market.get("typical_traveler") or "").lower()))
