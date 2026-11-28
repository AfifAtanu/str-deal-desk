"""Recommendation engine: hard rules -> ranking -> explanations -> Part B extras."""
from __future__ import annotations

import re
from statistics import median

from . import partb as pb
from . import signals as sg
from .finance import deal_numbers
from .normalize import build_town_index, effective_bedrooms, market_for_deal, resolve_markets

FLEX_OVER = 1.10          # flexible clients may exceed budget by up to 10%
MIN_COC_LOW = 0.03        # "pencils" threshold
NON_RENO_ITEMS = {"Furniture and decor", "Design and project management"}
RENO_ALLOWANCE = {"light": 30_000, "medium": 75_000, "heavy": float("inf")}
TOP_PICKS = 5             # the point of the tool: send fewer deals, so flag a short list
CAUTION_NOTES = r"septic|sloped|dated|hedged|dropped|open to offers"


def pct(x):
    return f"{x * 100:.1f}%"


def money(x):
    return f"${x:,.0f}"


def reno_spend(deal):
    return sum(i["cost"] for i in deal.get("setup_items") or [] if i["item"] not in NON_RENO_ITEMS)


def budget_limit(client):
    return client["budget"] * (FLEX_OVER if client.get("budget_flexibility") == "flexible" else 1.0)


# ---------------------------------------------------------------- hard rules
def check_rules(client, market, nums, beds, avoid_set, party_avoid, vetoed=None):
    """Returns list of (rule_code, human detail). Empty list == passes."""
    broke = []
    flex = client.get("budget_flexibility") == "flexible"
    limit = budget_limit(client)
    if nums["cash_needed"] > limit:
        broke.append(("over_budget",
                      f"Cash needed {money(nums['cash_needed'])} exceeds "
                      f"{'flexible ' if flex else ''}budget limit {money(limit)}"))
    if market and market["name"] in avoid_set:
        broke.append(("avoided_market", f"{market['name']} is on the client's avoid list"))
    elif market and party_avoid and sg.market_is_party(market):
        broke.append(("avoided_market",
                      f"{market['name']} draws party/group travel ('{market['typical_traveler']}'); "
                      "client said to avoid that"))
    elif market and vetoed and market["setting"] in vetoed:
        broke.append(("avoided_market",
                      f"Client ruled out {market['setting'].replace('_', '/')} markets ({vetoed[market['setting']]})"))
    if beds is not None and beds < client["min_bedrooms"]:
        broke.append(("min_bedrooms", f"{beds} bedrooms, client needs {client['min_bedrooms']}"))
    low_cf, low_coc = nums["cash_flow"]["low"], nums["coc"]["low"]
    if client["main_focus"] == "lifestyle":
        if low_cf < 0:
            broke.append(("doesnt_pencil", f"Low-case cash flow is {money(low_cf)} (lifestyle clients need >= $0)"))
    elif low_coc < MIN_COC_LOW:
        broke.append(("doesnt_pencil", f"Low-case CoC {pct(low_coc)} is under the {pct(MIN_COC_LOW)} minimum"))
    return broke


# ---------------------------------------------------------------- scoring
def focus_metric(client, deal, nums, market):
    f = client["main_focus"]
    cash = nums["cash_needed"]
    if f == "cash_flow":
        return 0.7 * nums["coc"]["mid"] + 0.3 * nums["coc"]["low"]
    if f == "tax_savings":
        return (deal.get("est_year1_tax_savings") or 0) / cash + 0.25 * nums["coc"]["low"]
    if f == "appreciation":
        appr = (market or {}).get("annual_appreciation", 0.04)
        land = (market or {}).get("land_value_pct", 0.2)
        return deal["purchase_price"] * appr / cash + 0.1 * (1 - land) + 0.3 * nums["coc"]["low"]
    return nums["cash_flow"]["low"] / cash  # lifestyle: just prove it carries itself


def _minmax(vals):
    lo, hi = min(vals), max(vals)
    return [0.5 if hi == lo else (v - lo) / (hi - lo) for v in vals]


def deal_traits(deal):
    text = " ".join(deal.get("highlights") or []).lower()
    return {t for t, rx in sg.TRAIT_DEAL_PATTERNS.items() if re.search(rx, text)}


def build_context(client, deals, markets, feedback, calls):
    idx = build_town_index(markets)
    prefs, pref_unmapped, pref_all = resolve_markets(client.get("market_preferences"), markets)
    avoid, avoid_unmapped, _ = resolve_markets(client.get("avoid_markets"), markets)
    sig = sg.extract(client, calls, feedback)
    reactions = sg.final_reactions(feedback)
    deal_by_id = {d["id"]: d for d in deals}
    undecided = pref_all or not prefs
    text_traits = lambda t: {k for k, rx in sg.TRAIT_TEXT_PATTERNS.items() if re.search(rx, t, re.I)}
    revealed = pb.revealed_preferences(client, reactions, deal_by_id, lambda d: market_for_deal(d, idx),
                                       deal_traits, prefs, undecided, text_traits, sig.wanted_traits)
    sig.wanted_traits |= revealed["traits"]
    mentioned = pb.mentioned_markets(client, calls, markets)
    return {
        "idx": idx, "prefs": prefs, "pref_unmapped": pref_unmapped, "undecided": undecided,
        "avoid": avoid, "avoid_unmapped": avoid_unmapped, "sig": sig, "reactions": reactions,
        "deal_by_id": deal_by_id, "home": pb.home_profile(client, calls), "revealed": revealed,
        "mentioned": {k: v for k, v in mentioned.items() if k not in prefs and k not in avoid},
    }


def recommend(client, deals, markets, feedback, calls, limit=None):
    ctx = build_context(client, deals, markets, feedback, calls)
    sig = ctx["sig"]
    reno_level = sig.renovation_override or client.get("renovation_appetite") or "medium"
    rows, excluded, snoozed = [], [], []

    for d in deals:
        market = market_for_deal(d, ctx["idx"])
        beds, bed_flag = effective_bedrooms(d)
        nums = deal_numbers(d, client)
        broke = check_rules(client, market, nums, beds, ctx["avoid"], sig.avoid_party, sig.vetoed_settings)
        near = pb.near_miss(client, d, broke, nums, beds, budget_limit(client), sig.cohost_committed) if broke else None
        react = ctx["reactions"].get(d["id"])
        if react and react["reaction"] == "down":
            comment = react.get("comment")
            if pb.is_snooze(comment):
                broke.append(("snoozed", f"Passed for timing on {react['created_at']} (\"{comment}\"), not because of the house"))
                snoozed.append({"deal_id": d["id"], "comment": comment})
            else:
                note = f"Client gave a thumbs down on {react['created_at']}"
                if comment:
                    note += f": \"{comment}\""
                broke.append(("client_passed", note))
            near = None
        base = {
            "deal_id": d["id"], "address": d.get("address"), "city": d["city"], "state": d["state"],
            "market": market["name"] if market else None, "setting": market["setting"] if market else None,
            "purchase_price": d["purchase_price"], "bedrooms": beds, "numbers": nums,
        }
        if broke:
            # Feedback-based rules describe the latest state, so show them first.
            broke.sort(key=lambda b: b[0] not in ("client_passed", "snoozed"))
            excluded.append({**base, "rule": broke[0][0], "detail": broke[0][1],
                             "all_rules": [{"rule": c, "detail": t} for c, t in broke],
                             "near_miss": near})
        else:
            rows.append({**base, "_deal": d, "_market": market, "_bed_flag": bed_flag, "_react": react})

    if rows:
        fm = _minmax([focus_metric(client, r["_deal"], r["numbers"], r["_market"]) for r in rows])
        lot_med = median([r["_deal"].get("lot_acres") or 0 for r in rows])
        ppb = median([r["purchase_price"] / max(r["bedrooms"] or 1, 1) for r in rows])
        up_towns = {ctx["deal_by_id"][fb["deal_id"]]["city"] for fb in ctx["reactions"].values()
                    if fb["reaction"] == "up" and fb["deal_id"] in ctx["deal_by_id"]}
        for r, focus in zip(rows, fm):
            r["_focus"] = focus
            _score_row(client, r, ctx, reno_level, lot_med, ppb, up_towns)

    # One property may be underwritten twice (e.g. light vs full renovation plan):
    # show the best-fitting plan, list the other as an alternate.
    rows.sort(key=lambda r: -r["score"])
    seen, kept = {}, []
    for r in rows:
        addr = r["_deal"].get("address")
        if addr in seen:
            winner = seen[addr]
            winner.setdefault("alternate_plans", []).append(
                {"deal_id": r["deal_id"], "cash_needed": r["numbers"]["cash_needed"], "coc": r["numbers"]["coc"]})
            excluded.append({**_strip(r), "rule": "duplicate_property",
                             "detail": f"Same house as {winner['deal_id']} (different upgrade plan); "
                                       f"{winner['deal_id']} fits this client better",
                             "all_rules": [], "near_miss": None})
        else:
            seen[addr] = r
            kept.append(r)

    kept = pb.pick_with_variety(kept, TOP_PICKS)
    for i, r in enumerate(kept, 1):
        r["rank"] = i
        r["top_pick"] = i <= TOP_PICKS
        if not r["top_pick"]:
            r.pop("_variety", None)
        r["explanation"] = _explain(client, r, ctx)
        r["pitch"] = pb.pitch(client, r, r["_deal"], r["_market"], r["_hit"], r.get("drive_hours"), ctx["home"])
    ranked = [_strip(r, keep=True) for r in kept]
    if limit:
        ranked = ranked[:limit]

    ins = insights(client, ctx)
    suggestions = suggest_markets(client, deals, ctx)
    # Near misses worth a rep's time: not a second plan of a house we already show,
    # and ordered so the ones in places the client would actually buy come first.
    ranked_addr = {r["address"] for r in ranked}
    for e in excluded:
        nm = e.get("near_miss")
        if nm:
            m = e["market"]
            nm["fits_client"] = bool(m and (ctx["undecided"] or m in ctx["prefs"] or m in ctx["mentioned"]
                                            or m in ctx["revealed"]["markets"]))
            nm["setting_weight"] = sig.setting_weight.get(e["setting"], 0.3)
    near = sorted((e for e in excluded if e.get("near_miss") and e["address"] not in ranked_addr),
                  key=lambda e: (not e["near_miss"]["fits_client"], pb.NEAR_MISS_ORDER[e["near_miss"]["kind"]],
                                 -e["near_miss"]["setting_weight"]))[:4]
    near_flat = [{**e, **e["near_miss"]} for e in near]
    home = ctx["home"]
    return {
        "ranked": ranked,
        "top_pick_count": min(TOP_PICKS, len(ranked)),
        "excluded": excluded,
        "near_misses": [{"deal_id": e["deal_id"], "city": e["city"], "state": e["state"], "rule": e["rule"],
                         **e["near_miss"]} for e in near],
        "market_suggestions": suggestions,
        "insights": ins,
        "revealed": {k: (sorted(v) if isinstance(v, set) else v) for k, v in ctx["revealed"].items()},
        "home": None if not home else {"label": home["label"], "limit_hours": home["limit_hours"],
                                       "prefers_close": home["prefers_close"], "sources": home["sources"]},
        "next_questions": pb.next_questions(client, ctx, ins, suggestions["suggestions"], near_flat,
                                            ctx["revealed"], home, snoozed),
        "client_asks": pb.client_asks(feedback),
        "sourcing_gaps": pb.sourcing_gaps(client, ctx, ranked, excluded,
                                          lambda did: deal_traits(ctx["deal_by_id"][did])),
    }


def _strip(r, keep=False):
    out = {k: v for k, v in r.items() if not k.startswith("_")}
    if keep:
        out["data_flags"] = [r["_bed_flag"]] if r.get("_bed_flag") else []
        out["matched_traits"] = r.get("_hit", [])
    return out


def _score_row(client, r, ctx, reno_level, lot_med, ppb, up_towns):
    sig, d, m = ctx["sig"], r["_deal"], r["_market"]
    traits = deal_traits(d)
    if m is None:
        market_fit = 0.4
    elif ctx["undecided"]:
        market_fit = 0.5
    elif m["name"] in ctx["prefs"]:
        market_fit = 1.0
    elif m["name"] in ctx["revealed"]["markets"]:
        market_fit = 0.8  # not on their list, but they've liked a deal there
    elif m["name"] in ctx["mentioned"]:
        market_fit = 0.85  # named a town there on a call
    else:
        market_fit = 0.25
    setting_fit = sig.setting_weight.get(m["setting"], 0.3) if m else 0.3
    wanted = sig.wanted_traits
    hit = sorted(wanted & traits)
    wow_fit = len(hit) / len(wanted) if wanted else 0.5
    spend = reno_spend(d)
    allow = RENO_ALLOWANCE.get(reno_level, 75_000)
    reno_fit = 1.0 if spend <= allow else max(0.0, 1 - (spend - allow) / max(allow, 1))
    turn_fit = (1.0 if d.get("turnkey") else 0.2) if client.get("wants_turnkey") else 0.5
    fit = 0.3 * market_fit + 0.3 * setting_fit + 0.2 * wow_fit + 0.1 * reno_fit + 0.1 * turn_fit

    adjust, why = 0.0, []
    L = sig.lessons
    if "wants_space" in L and (d.get("lot_acres") or 0) < lot_med:
        adjust -= 0.08
        why.append("smaller lot than the alternatives (they flagged space/neighbors before)")
    if "price_sensitive" in L and r["purchase_price"] / max(r["bedrooms"] or 1, 1) > ppb:
        adjust -= 0.08
        why.append("above-median price per bedroom (they flagged price vs size)")
    if "bad_market" in L and any(ctx["deal_by_id"][x]["city"] == d["city"] for x in L["bad_market"]
                                 if x in ctx["deal_by_id"]):
        adjust -= 0.15
        why.append("same town as a deal they disliked for location")
    if "wants_returns" in L and r["numbers"]["coc"]["low"] < 0.05:
        adjust -= 0.08
        why.append("thin low-case return (they flagged returns)")
    if "less_work_or_cash" in L and spend > 60_000:
        adjust -= 0.06
        why.append("heavy upgrade spend (they asked for less work/cash)")
    if "wants_cabin" in L and "cabin" in traits:
        adjust += 0.06
        why.append("real cabin character (they asked for a cabin feel)")
    if sig.soft_cash_cap and r["numbers"]["cash_needed"] > sig.soft_cash_cap:
        adjust -= 0.12
        why.append(f"above the ~{money(sig.soft_cash_cap)} total cash the client mentioned on a call")
    if d["city"] in up_towns:
        adjust += 0.05
        why.append("same town as a deal they liked")
    if r["_react"] and r["_react"]["reaction"] == "up":
        adjust += 0.10
        why.append("they already liked this one")
    for trait, src in sig.must_traits.items():
        if trait not in traits:
            adjust -= 0.2
            why.append(f"no {pb.TRAIT_LABEL[trait]}, which the client called a must")
    hours = pb.market_drive(ctx["home"], m["name"]) if m else None
    r["drive_hours"] = hours
    delta, reason = pb.drive_adjustment(ctx["home"], hours)
    if reason:
        adjust += delta
        why.append(reason)

    focus_w = 0.25 if client["main_focus"] == "lifestyle" else 0.6
    r["score"] = round(focus_w * r["_focus"] + (1 - focus_w) * fit + adjust, 4)
    r["score_breakdown"] = {
        "focus": round(r["_focus"], 3), "fit": round(fit, 3), "adjustments": round(adjust, 3),
        "fit_parts": {"market": round(market_fit, 2), "setting": round(setting_fit, 2),
                      "wow": round(wow_fit, 2), "renovation": round(reno_fit, 2), "turnkey": round(turn_fit, 2)},
    }
    r["_hit"], r["_why_adjust"] = hit, why


def _explain(client, r, ctx):
    d, m, n = r["_deal"], r["_market"], r["numbers"]
    f = client["main_focus"]
    out = []
    if f == "cash_flow":
        out.append(f"Cash-flow focus: {pct(n['coc']['mid'])} CoC at mid revenue "
                   f"({pct(n['coc']['low'])} low, {pct(n['coc']['high'])} high) on {money(n['cash_needed'])} cash.")
    elif f == "tax_savings":
        t = d.get("est_year1_tax_savings") or 0
        out.append(f"Tax focus: ~{money(t)} estimated year-1 tax savings, {t / n['cash_needed']:.0%} of the "
                   f"{money(n['cash_needed'])} cash put in; low-case CoC {pct(n['coc']['low'])}.")
    elif f == "appreciation":
        a = (m or {}).get("annual_appreciation")
        out.append(f"Appreciation focus: {pct(a) if a else 'n/a'} expected yearly growth on a "
                   f"{money(r['purchase_price'])} property; low-case CoC {pct(n['coc']['low'])}.")
    else:
        out.append(f"Lifestyle focus: carries itself even in the low case ({money(n['cash_flow']['low'])}/yr).")
    if m:
        if m["name"] in ctx["prefs"]:
            out.append(f"In {m['name']}, a market the client asked for.")
        elif ctx["undecided"]:
            out.append(f"{m['name']} ({m['setting'].replace('_', '/')}) fits the client's trip style while they decide where to buy.")
        elif m["name"] in ctx["revealed"]["markets"]:
            out.append(f"{m['name']} isn't on their list, but they've liked a deal there.")
        elif m["name"] in ctx["mentioned"]:
            out.append(f"{m['name']}: they brought it up themselves (\"{ctx['mentioned'][m['name']]}\").")
        else:
            out.append(f"{m['name']} is outside the client's named markets, but strong on the numbers.")
    else:
        out.append(f"{d['city']} is not in any known market; location fit unverified.")
    if r["_hit"]:
        out.append("Matches what they want: " + ", ".join(r["_hit"]) + ".")
    gap = budget_limit(client) - n["cash_needed"]
    out.append(f"Cash needed is {money(abs(gap))} {'under' if gap >= 0 else 'over'} their budget limit.")
    for w in r["_why_adjust"]:
        out.append("Adjusted for: " + w + ".")
    if r.get("_variety"):
        out.append(r["_variety"])
    if r.get("alternate_plans"):
        a = r["alternate_plans"][0]
        out.append(f"Same house also underwritten as {a['deal_id']} ({money(a['cash_needed'])} cash).")
    r["cautions"] = ([d["analyst_notes"]] if d.get("analyst_notes")
                     and re.search(CAUTION_NOTES, d["analyst_notes"], re.I) else [])
    if r.get("_bed_flag"):
        r["cautions"].append(r["_bed_flag"])
    return out


# ---------------------------------------------------------------- market suggestions
def suggest_markets(client, deals, ctx, top=3):
    """Which markets should we steer this client toward? Most useful when they
    haven't decided, but returned for everyone."""
    sig, home = ctx["sig"], ctx["home"]
    by_market = {}
    for d in deals:
        m = market_for_deal(d, ctx["idx"])
        if not m or m["name"] in ctx["avoid"]:
            continue
        beds, _ = effective_bedrooms(d)
        nums = deal_numbers(d, client)
        if check_rules(client, m, nums, beds, ctx["avoid"], sig.avoid_party, sig.vetoed_settings):
            continue
        react = ctx["reactions"].get(d["id"])
        if react and react["reaction"] == "down":
            continue  # already turned down (or snoozed): not a reason to recommend the market
        by_market.setdefault(m["name"], {"m": m, "deals": []})["deals"].append((d, nums))
    if not by_market:
        return {"undecided": ctx["undecided"], "suggestions": []}
    ups = {}
    for fb in ctx["reactions"].values():
        dd = ctx["deal_by_id"].get(fb["deal_id"])
        if dd and fb["reaction"] == "up":
            mm = market_for_deal(dd, ctx["idx"])
            if mm:
                ups[mm["name"]] = ups.get(mm["name"], 0) + 1
    best = {n: max(focus_metric(client, d, nu, v["m"]) for d, nu in v["deals"]) for n, v in by_market.items()}
    norm = dict(zip(best, _minmax(list(best.values()))))
    scored = []
    for name, v in by_market.items():
        m = v["m"]
        hours = pb.market_drive(home, name)
        drive_delta, drive_reason = pb.drive_adjustment(home, hours)
        score = (0.4 * sig.setting_weight.get(m["setting"], 0.3) + 0.35 * norm[name]
                 + 0.15 * min(len(v["deals"]) / 3, 1.0) + 0.10 * min(ups.get(name, 0), 2) / 2 + drive_delta)
        reasons = [f"{len(v['deals'])} deal(s) pass every hard rule here."]
        rank = (client.get("setting_rank") or {}).get(m["setting"])
        if rank:
            reasons.append(f"{m['setting'].replace('_', '/')} is the client's #{rank} trip style.")
        if m["name"] in ctx["prefs"]:
            reasons.append("Already one of the client's named markets.")
        if drive_reason:
            reasons.append(drive_reason[0].upper() + drive_reason[1:] + ".")
        reasons.append(f"Typical guests: {m['typical_traveler']}; ~{pct(m['annual_appreciation'])} yearly appreciation.")
        if ups.get(name):
            reasons.append("Client has already liked a deal here.")
        scored.append({"market": name, "state": m["state"], "setting": m["setting"], "score": round(score, 3),
                       "passing_deals": len(v["deals"]), "drive_hours": hours, "reasons": reasons})
    scored.sort(key=lambda x: -x["score"])
    return {"undecided": ctx["undecided"], "suggestions": scored[:top]}


def insights(client, ctx):
    """Things a rep should know that the structured fields don't say."""
    sig, out = ctx["sig"], []
    br = client.get("budget_range") or ""
    bounds = [float(x) * 1000 for x in re.findall(r"(\d+)K", br)]
    b = client["budget"]
    if bounds:
        ok = (b >= bounds[0] if br.startswith(">") else b <= bounds[0] if br.startswith("<")
              else min(bounds) <= b <= max(bounds))
        if not ok:
            out.append({"type": "data_conflict",
                        "text": f"Stated range is {br} but the stored budget is {money(b)}. Using the stored "
                                "budget (it matches what they said on the call); confirm with the client."})
    if ctx["pref_unmapped"]:
        out.append({"type": "unmapped_market",
                    "text": "Preferred market(s) we have no data for: " + ", ".join(ctx["pref_unmapped"]) + "."})
    if ctx["avoid_unmapped"]:
        out.append({"type": "unmapped_avoid",
                    "text": "Avoid-list entries matching no known market (nothing to filter): "
                            + ", ".join(ctx["avoid_unmapped"]) + "."})
    if sig.soft_cash_cap:
        out.append({"type": "soft_cap", "text": f"Said on a call to keep total cash under ~{money(sig.soft_cash_cap)}; "
                                                "deals above it are ranked lower."})
    if sig.avoid_party:
        out.append({"type": "implied_avoid",
                    "text": "Notes say to avoid party/group-travel markets; those markets are filtered out."})
    for st, src in sig.vetoed_settings.items():
        out.append({"type": "implied_avoid", "text": f"Ruled out {st.replace('_', '/')} markets ({src}); filtered out."})
    if sig.renovation_override:
        out.append({"type": "call_signal", "text": "Said they want little or no renovation; heavy upgrade plans rank lower."})
    if sig.deadline_note:
        out.append({"type": "deadline", "text": sig.deadline_note})
    if ctx["home"]:
        h = ctx["home"]
        lim = f", wants to stay within ~{h['limit_hours']:g}h" if h["limit_hours"] else ""
        out.append({"type": "home", "text": f"Lives near {h['label']}{lim}. Drive times are estimates."})
    for trait, src in sig.must_traits.items():
        out.append({"type": "must", "text": f"Must-have: {pb.TRAIT_LABEL[trait]} ({src})."})
    for name, sentence in ctx["mentioned"].items():
        out.append({"type": "call_signal", "text": f"Mentioned {name} themselves: \"{sentence}\""})
    if sig.cohost_committed:
        out.append({"type": "call_signal", "text": "Committed to using a co-host, so no self-manage suggestions."})
    if ctx["undecided"]:
        out.append({"type": "undecided", "text": "No market chosen yet. See the suggested markets."})
    return out
