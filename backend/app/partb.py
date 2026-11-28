"""Part B, second layer: things a good acquisitions rep does in their head.

1. Where does the client live, and how far will they drive?  (drive-time fit)
2. What do their reactions say, versus what they told us?   (revealed preferences)
3. Which "no" deals are one small change away from a "yes"?  (near misses + the lever)
4. What should the rep ask next to stop guessing?            (next questions)
5. What did the client ask us that nobody answered?          (open client asks)
6. A short list that teaches us something: avoid five copies of the same house (variety)
7. A ready-to-send, client-facing one-paragraph pitch per deal.

Everything is deterministic and explainable: each output cites the sentence,
reaction or number it came from.
"""
from __future__ import annotations

import math
import re
from datetime import date

from .finance import deal_numbers, setup_total

# ------------------------------------------------------------------ geography
# Approximate centre of each market (lat, lon). Good enough for "about 2 hours" talk.
MARKET_COORDS = {
    "Poconos": (41.05, -75.30), "Smoky Mountains": (35.79, -83.55), "Blue Ridge": (34.86, -84.32),
    "Shenandoah Valley": (38.66, -78.46), "Catskills": (42.28, -74.20), "Finger Lakes": (42.38, -77.10),
    "Broken Bow": (34.03, -94.74), "Clearwater Area": (27.93, -82.80), "Bradenton": (27.50, -82.57),
    "Panama City Beach": (30.18, -85.80), "Saint Augustine": (29.90, -81.31), "Scottsdale": (33.49, -111.93),
    "San Antonio": (29.42, -98.49), "Columbus": (39.96, -83.00),
}
# Home places we can recognise in notes/calls -> (label, coords)
HOME_PATTERNS = [
    (r"brooklyn", "Brooklyn, NY", (40.65, -73.95)),
    (r"northern nj|north jersey|lives in nj|\bnj\b|new jersey", "Northern NJ", (40.90, -74.30)),
    (r"houston", "Houston, TX", (29.76, -95.37)),
    (r"\bnyc\b|manhattan", "New York City", (40.75, -73.99)),
    (r"philadelphia|philly", "Philadelphia, PA", (39.95, -75.16)),
    (r"atlanta", "Atlanta, GA", (33.75, -84.39)),
    (r"dallas", "Dallas, TX", (32.78, -96.80)),
    (r"\bdc\b|washington", "Washington, DC", (38.90, -77.04)),
]
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
ROAD_FACTOR, AVG_MPH = 1.2, 60   # straight line -> road miles, highway-ish average
MAX_DRIVE_TALK = 8.0               # beyond this nobody "drives to" their rental


def drive_label(hours):
    if hours is None:
        return None
    return f"~{hours:g}h drive" if hours <= MAX_DRIVE_TALK else "a flight away"


def drive_hours(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    miles = 3959 * 2 * math.asin(math.sqrt(h))
    return round(miles * ROAD_FACTOR / AVG_MPH, 1)


def home_profile(client, calls):
    """Where the client lives and any drive-time limit they stated."""
    texts = [("notes", client.get("notes") or "")] + [
        (f"call {c['call_date']}", c["summary"]) for c in sorted(calls, key=lambda c: c["call_date"])]
    home, limit, prefers_close, sources = None, None, False, []
    for src, text in texts:
        low = text.lower()
        if home is None:
            for rx, label, coords in HOME_PATTERNS:
                if re.search(rx, low):
                    home = {"label": label, "coords": coords}
                    sources.append(f"{src}: home near {label}")
                    break
        m = re.search(r"within (\w+) hours?", low)
        if m and (m.group(1) in WORD_NUM or m.group(1).isdigit()):
            limit = float(WORD_NUM.get(m.group(1)) or m.group(1))
            sources.append(f"{src}: wants it within {m.group(1)} hours")
        elif limit is None and re.search(r"within a drive|drive-to|drive to", low):
            limit = 4.0
            sources.append(f"{src}: wants a drive-to place (assumed <= 4h)")
        if re.search(r"closer markets|close to home|nearby", low):
            prefers_close = True
    if not home:
        return None
    return {**home, "limit_hours": limit, "prefers_close": prefers_close, "sources": sources}


def market_drive(home, market_name):
    if not home or market_name not in MARKET_COORDS:
        return None
    return drive_hours(home["coords"], MARKET_COORDS[market_name])


def drive_adjustment(home, hours):
    """(score delta, reason) for a deal's drive time from home."""
    if home is None or hours is None:
        return 0.0, None
    where, label = home["label"], drive_label(hours)
    if home["limit_hours"]:
        if hours <= home["limit_hours"]:
            return 0.04, f"{label} from {where}, inside their {home['limit_hours']:g}h limit"
        if hours <= home["limit_hours"] * 1.5:
            return -0.05, f"{label} from {where}, a bit past their {home['limit_hours']:g}h limit"
        return -0.12, f"{label} from {where}; they wanted within {home['limit_hours']:g}h"
    if home["prefers_close"]:
        bonus = round(0.08 * (1 - min(hours, 12) / 12), 3)
        return bonus, f"{label} from {where} (they prefer closer markets)"
    return 0.0, None


# ------------------------------------------------------------------ markets named in conversation
PLACE_ALIASES = {
    "smokies": ["Smoky Mountains"], "panhandle": ["Panama City Beach"], "north georgia": ["Blue Ridge"],
    "gulf coast": ["Clearwater Area", "Bradenton", "Panama City Beach"],
}


def mentioned_markets(client, calls, markets):
    """Markets the client named in notes or calls, by market or town name ("Mentioned
    Hunter and Windham" -> Catskills). Skips sentences about what they already own."""
    texts = [client.get("notes") or ""] + [c["summary"] for c in calls]
    names = {}
    for m in markets:
        for n in [m["name"], *m["towns"]]:
            names[n.lower()] = [m["name"]]
    names.update(PLACE_ALIASES)
    out = {}
    for text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if re.search(r"\bowns?\b|already (?:has|have)", sentence, re.I):
                continue
            for word, mnames in names.items():
                if re.search(r"\b" + re.escape(word) + r"\b", sentence, re.I):
                    for mn in mnames:
                        out.setdefault(mn, sentence.strip())
    return out


# ------------------------------------------------------------------ revealed preferences
TRAIT_LABEL = {"views": "views", "seclusion": "privacy/seclusion", "waterfront": "water access",
               "ski": "ski access", "cabin": "cabin character", "unique": "a standout amenity"}


def revealed_preferences(client, reactions, deal_by_id, market_of, traits_of, prefs, undecided,
                         text_traits=None, stated_traits=()):
    """Compare what the client said with what they reacted to. A reaction 'has' a
    trait if the deal's highlights show it or the client's own comment names it
    ("The dock sold us")."""
    text_traits = text_traits or (lambda s: set())
    ups = [f for f in reactions.values() if f["reaction"] == "up" and f["deal_id"] in deal_by_id]
    downs = [f for f in reactions.values() if f["reaction"] == "down" and f["deal_id"] in deal_by_id
             and not is_snooze(f.get("comment"))]
    likes = [deal_by_id[f["deal_id"]] for f in ups]
    dislikes = [deal_by_id[f["deal_id"]] for f in downs]
    out = {"likes": len(likes), "dislikes": len(dislikes), "statements": [], "traits": set(), "markets": set()}
    if not likes and not dislikes:
        return out

    def has(f, trait):
        return trait in traits_of(deal_by_id[f["deal_id"]]) or trait in text_traits(f.get("comment") or "")

    stated = set(client.get("wow_factors") or []) | set(stated_traits)
    for trait, label in TRAIT_LABEL.items():
        lk = [f["deal_id"] for f in ups if has(f, trait)]
        dk = [f["deal_id"] for f in downs if trait in traits_of(deal_by_id[f["deal_id"]])]
        like_share = len(lk) / len(ups) if ups else 0
        dis_share = len(dk) / len(downs) if downs else 0
        if len(lk) >= 2 and like_share >= 0.6 and like_share - dis_share >= 0.3:
            out["traits"].add(trait)
            known = trait in stated
            out["statements"].append({
                "kind": "confirms" if known else "new",
                "text": f"Liked {len(lk)} of {len(ups)} homes with {label}"
                        + (", matching what they told us." if known else ", which they never mentioned. Weighting it up."),
                "evidence": lk,
                "q": None if known else f"You keep liking homes with {label}. Should we look for that first?"})
        elif len(dk) >= 3 and not lk and ups and dis_share >= 0.6 and trait not in stated:
            out["statements"].append({"kind": "avoid",
                                      "text": f"Turned down {len(dk)} homes with {label} and liked none. "
                                              "May be a coincidence; worth a question.",
                                      "evidence": dk,
                                      "q": f"Is {label} something you'd rather not pay for?"})

    off_list = {}
    for d in likes:
        m = market_of(d)
        if m and not undecided and m["name"] not in prefs:
            off_list.setdefault(m["name"], []).append(d["id"])
    for name, ids in sorted(off_list.items(), key=lambda kv: -len(kv[1])):
        out["markets"].add(name)
        out["statements"].append({"kind": "new",
                                  "text": f"Liked {len(ids)} deal(s) in {name}, which is not on their stated list.",
                                  "evidence": ids,
                                  "q": f"You liked a home in {name}. Should we add it to your markets?"})

    if len(likes) >= 2:
        limit = client["budget"] * (1.1 if client.get("budget_flexibility") == "flexible" else 1.0)
        avg = sum(deal_numbers(d, client)["cash_needed"] for d in likes) / len(likes)
        if avg < 0.8 * limit:
            out["statements"].append({"kind": "new",
                                      "text": f"Liked homes average ${avg:,.0f} cash, well under their ${limit:,.0f} limit. "
                                              "Keeping cash-in low may matter more than they said.",
                                      "evidence": [d["id"] for d in likes],
                                      "q": f"The homes you liked need about ${avg:,.0f}. Is that a more comfortable number "
                                           f"than ${limit:,.0f}?"})
    return out


# ------------------------------------------------------------------ near misses
ESSENTIAL_ITEMS = {"Furniture and decor", "Design and project management", "Interior paint"}


NEAR_MISS_ORDER = {"trim_amenities": 0, "convert": 1, "self_manage": 2, "stretch": 3, "risk": 4}


def near_miss(client, deal, rules, nums, beds, limit, cohost_committed=False):
    """For a deal excluded by exactly one 'numbers' rule, find the smallest lever that fixes it.
    Never suggests self-managing to a client who told us they will use a co-host."""
    if len(rules) != 1:
        return None
    rule = rules[0][0]
    if rule == "over_budget":
        over = nums["cash_needed"] - limit
        if over > 0.10 * limit:
            return None
        optional = sorted((i for i in deal.get("setup_items") or [] if i["item"] not in ESSENTIAL_ITEMS),
                          key=lambda i: -i["cost"])
        cut, saved = [], 0.0
        for item in optional:
            if saved * 1.10 >= over:
                break
            cut.append(item)
            saved += item["cost"]
        if cut and saved * 1.10 >= over:
            new_cash = nums["cash_needed"] - saved * 1.10
            return {"gap": f"${over:,.0f} over the limit ({over / limit:.0%})",
                    "lever": f"Skip {', '.join(i['item'].lower() for i in cut)} (saves ${saved * 1.1:,.0f} with buffer) "
                             f"to bring cash to ${new_cash:,.0f}. Revenue assumed those amenities, so ask the analyst to re-run it.",
                    "kind": "trim_amenities", "new_cash_needed": round(new_cash, 2)}
        return {"gap": f"${over:,.0f} over the limit ({over / limit:.0%})",
                "lever": f"Only works if they can stretch about ${over:,.0f}. Worth one question, not a send.",
                "kind": "stretch"}
    if rule == "doesnt_pencil":
        low, mid = nums["coc"]["low"], nums["coc"]["mid"]
        if client["main_focus"] == "lifestyle" or low < 0.015:
            return None
        cohost = client.get("cohost_fee_pct") or 0
        if cohost and not cohost_committed:
            self_managed = deal_numbers(deal, {**client, "cohost_fee_pct": 0})["coc"]["low"]
            if self_managed >= 0.03:
                return {"gap": f"low-case CoC {low:.1%}, needs 3.0%",
                        "lever": f"Self-managing (no {cohost:.0%} co-host fee) lifts low-case CoC to {self_managed:.1%}.",
                        "kind": "self_manage"}
        if mid >= 0.06:
            return {"gap": f"low-case CoC {low:.1%}, needs 3.0%",
                    "lever": f"Only the conservative case misses; mid-case CoC is {mid:.1%}. Show only if they accept more risk.",
                    "kind": "risk"}
        return None
    if rule == "min_bedrooms" and beds is not None and client["min_bedrooms"] - beds == 1:
        conv = next((h for h in deal.get("highlights") or [] if re.search(r"convert", h, re.I)), None)
        if conv:
            return {"gap": f"{beds} bedrooms, needs {client['min_bedrooms']}",
                    "lever": f"\"{conv}\": a conversion would reach {client['min_bedrooms']} bedrooms (cost not budgeted).",
                    "kind": "convert"}
    return None


# ------------------------------------------------------------------ snoozes and client asks
SNOOZE_RX = r"timing|not right now|next quarter|this month|maybe later"


def is_snooze(comment):
    return bool(comment and re.search(SNOOZE_RX, comment, re.I))


def client_asks(feedback):
    """Questions clients wrote in comments: these are follow-ups the rep owes them."""
    out = []
    for f in feedback:
        c = f.get("comment") or ""
        for s in re.split(r"(?<=[.!?])\s+", c):
            s = s.strip()
            # a real request: a question word + "?" ("What would the hot tub add?"), not "Maybe? Not sure."
            if s.endswith("?") and re.match(r"(what|how|can|could|would|when|where|is|are|do|does|any|which)\b", s, re.I) \
                    and not re.search(r"same house as before", s, re.I):
                out.append({"deal_id": f["deal_id"], "date": f.get("created_at"), "question": s,
                            "reaction": f.get("reaction")})
    return out


# ------------------------------------------------------------------ next questions for the rep
def next_questions(client, ctx, insights, suggestions, near, revealed, home, snoozed, today=None):
    today = today or date.today()
    qs = []
    if any(i["type"] == "data_conflict" for i in insights):
        qs.append({"q": f"Is ${client['budget']:,.0f} the total cash you can put in, including furnishing and upgrades?",
                   "why": "Their stated range and stored budget disagree. Budget drives the biggest filter."})
    m = re.search(r"Dec (\d+)", ctx["sig"].deadline_note or "")
    if m:
        days = (date(today.year, 12, int(m.group(1))) - today).days
        when = f"closes in {days} days" if days >= 0 else "may already have passed"
        qs.append({"q": f"Can you tour or video-walk the top picks this week? Identification {when}.",
                   "why": "1031 exchange deadline: speed matters more than finding a perfect fit."})
    for st in [s for s in revealed["statements"] if s.get("q")][:2]:
        qs.append({"q": st["q"], "why": st["text"]})
    if ctx["undecided"] and len(suggestions) >= 2:
        a = suggestions[0]
        # If they've already leaned toward a trip style, ask *within* it; otherwise ask across styles.
        if ctx["sig"].setting_weight.get(a["setting"], 0) >= 0.9:
            b = next((s for s in suggestions[1:] if s["setting"] == a["setting"]), suggestions[1])
        else:
            b = next((s for s in suggestions[1:] if s["setting"] != a["setting"]), suggestions[1])
        if a["setting"] != b["setting"]:
            q = (f"Picture a long weekend: {a['setting'].replace('_', ' / ').replace('lake / mountain', 'lake or mountains')} "
                 f"like {a['market']}, or {b['setting'].replace('_', ' / ').replace('beach / coastal', 'the beach')} like {b['market']}?")
        else:
            q = f"Between {a['market']} and {b['market']}, which would you actually go to on a free weekend?"
        qs.append({"q": q, "why": "No market chosen yet. One answer removes a big share of the deals."})
    if home and home["limit_hours"]:
        far = []
        for word in client.get("market_preferences") or []:
            mk = [m for m in ctx["prefs"] if word.lower() in m.lower() or m in _resolve_word(word)]
            if mk and all((market_drive(home, m) or 0) > home["limit_hours"] * 1.5 for m in mk):
                far.append(word)
        if far:
            qs.append({"q": f"You listed {', '.join(far)}, but that's a flight from {home['label']}. "
                            f"Should we only look within ~{home['limit_hours']:g}h of home?",
                       "why": "Their market list and their drive-to wish point in different directions."})
        else:
            qs.append({"q": f"Is ~{home['limit_hours']:g}h from {home['label']} a hard limit, or would a great house a "
                            "bit further work?",
                       "why": "Drive times are estimates from distance, and this limit removes many markets."})
    for trait, src in ctx["sig"].must_traits.items():
        qs.append({"q": f"Is {TRAIT_LABEL[trait]} truly a must, even if it costs some return?",
                   "why": f"Homes without it are ranked much lower. Source: {src}"})
        break
    for n in near:
        if n["kind"] in ("trim_amenities", "stretch") and n.get("fits_client"):
            qs.append({"q": f"Would you consider {n['deal_id']} in {n['city']} at about "
                            f"${n.get('new_cash_needed') or n['numbers']['cash_needed']:,.0f} cash?",
                       "why": f"Near miss: {n['gap']}. {n['lever']}"})
            break
    for s in snoozed:
        qs.append({"q": f"You passed on {s['deal_id']} for timing. Want us to re-check it next quarter?",
                   "why": "They liked the house; the 'no' was about timing."})
    return qs[:5]


RULE_WORDS = {"over_budget": "are over budget", "doesnt_pencil": "miss the return minimum",
              "min_bedrooms": "have too few bedrooms", "avoided_market": "are in a filtered-out market",
              "client_passed": "were already turned down", "snoozed": "were passed on for timing",
              "duplicate_property": "are duplicate plans"}


def sourcing_gaps(client, ctx, ranked, excluded, traits_of_id):
    """Tell acquisitions what to go find: wanted markets/traits with nothing eligible."""
    from collections import Counter
    gaps = []
    who = first_name(client["name"])
    in_ranked = {r["market"] for r in ranked}
    for m in sorted(ctx["prefs"]):
        if m in in_ranked:
            continue
        blockers = Counter(e["rule"] for e in excluded if e["market"] == m)
        if blockers:
            rule, n = blockers.most_common(1)[0]
            gaps.append(f"Nothing in {m} fits {who} right now: {n} deal(s) there {RULE_WORDS.get(rule, rule)}.")
        else:
            gaps.append(f"No deals in {m} at all. Ask analysts to source some for {who}.")
    for trait in ctx["sig"].must_traits:
        if not any(trait in traits_of_id(r["deal_id"]) for r in ranked):
            gaps.append(f"{who} called {TRAIT_LABEL[trait]} a must, but no eligible deal has it. "
                        "Worth sourcing before sending more.")
    return gaps


def _resolve_word(word):
    from .normalize import MARKET_ALIASES
    return MARKET_ALIASES.get(word.strip().lower(), [])


# ------------------------------------------------------------------ variety and pitch
def pick_with_variety(rows, k):
    """Greedy re-rank of the short list: each repeat town/market costs a little.
    Five near-identical cabins teach us less than five different good options."""
    pool, picks = list(rows), []
    while pool and len(picks) < k:
        def adj(r):
            same_town = sum(p["city"] == r["city"] for p in picks)
            same_mkt = sum(p["market"] == r["market"] for p in picks)
            return r["score"] - 0.05 * same_town - 0.02 * same_mkt
        best = max(pool, key=adj)
        if best is not pool[0]:
            best["_variety"] = f"Moved up for variety: a different town from the picks above (jumped {pool[0]['deal_id']})."
        picks.append(best)
        pool.remove(best)
    return picks + pool


def first_name(name):
    parts = name.split()
    if parts and re.fullmatch(r"[A-Z]\.", parts[-1]):
        parts = parts[:-1]
    return " ".join(parts)


PITCH_TRAIT = {"views": "the views you asked about", "seclusion": "the privacy you wanted",
               "waterfront": "water access", "ski": "quick access to the slopes",
               "cabin": "real cabin character", "unique": "a standout amenity guests remember"}


def pitch(client, row, deal, market, traits_hit, hours, home):
    n = row["numbers"]
    beds = row["bedrooms"]
    where = f"{deal['city']}, {deal['state']}" + (f" ({market['name']})" if market and market["name"] != deal["city"] else "")
    focus = client["main_focus"]
    if focus == "tax_savings":
        hook = f", with an estimated ${deal.get('est_year1_tax_savings') or 0:,.0f} in first-year tax savings"
    elif focus == "appreciation":
        hook = f", in a market growing about {market['annual_appreciation']:.1%} a year" if market else ""
    elif focus == "lifestyle":
        hook = ", and it covers its own costs even in a slow year"
    else:
        hook = ""
    lo, hi = n["coc"]["low"], n["coc"]["high"]
    rng = f"{lo:.0%}" if round(lo, 2) == round(hi, 2) else f"{lo:.0%} to {hi:.0%}"
    s = (f"Hi {first_name(client['name'])}, this {beds}-bedroom home in {where} needs about "
         f"${n['cash_needed']:,.0f} all-in and projects {rng} cash-on-cash{hook}.")
    if traits_hit:
        s += " It has " + " and ".join(PITCH_TRAIT[t] for t in traits_hit[:2]) + "."
    if hours is not None and home and hours <= 6:
        s += f" It's roughly {hours:g} hours from {home['label']}."
    return s + " Want me to set up a walkthrough?"
