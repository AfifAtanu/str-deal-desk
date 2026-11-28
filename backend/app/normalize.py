"""Cleaning for the deliberately messy data: town spellings, market aliases,
missing bedrooms, near-duplicate deals."""
from __future__ import annotations

import re

# Towns that appear in deals but in no market's town list. Resolved by hand
# (Lake Harmony, PA is a Poconos town). Documented as an assumption in the README.
TOWN_ALIASES = {"lake harmony": "Poconos"}

# What clients type vs. the market names in markets.json.
MARKET_ALIASES = {
    "smokies": ["Smoky Mountains"],
    "smoky": ["Smoky Mountains"],
    "shenandoah": ["Shenandoah Valley"],
    "upstate ny": ["Catskills", "Finger Lakes"],
    "new york": ["Catskills", "Finger Lakes"],
    "clearwater": ["Clearwater Area"],
    "florida": ["Clearwater Area", "Bradenton", "Panama City Beach", "Saint Augustine"],
    "texas": ["San Antonio"],
    "texas hill country": [],  # no such market in the data; shown to the rep as unmapped
}


def town_key(s: str | None) -> str:
    s = (s or "").lower().replace(".", "")
    s = re.sub(r"\bst\b", "saint", s)
    return re.sub(r"[^a-z]", "", s)  # "Mc Gaheysville" == "McGaheysville"


def build_town_index(markets: list[dict]) -> dict[str, dict]:
    by_name = {m["name"].lower(): m for m in markets}
    idx: dict[str, dict] = {}
    for m in markets:
        for t in m["towns"]:
            idx[town_key(t)] = m
    for alias, mname in TOWN_ALIASES.items():
        idx[town_key(alias)] = by_name[mname.lower()]
    return idx


def market_for_deal(deal: dict, idx: dict[str, dict]) -> dict | None:
    m = idx.get(town_key(deal.get("city")))
    if m and deal.get("state") and m["state"] != deal["state"]:
        return None
    return m


def resolve_markets(names: list[str], markets: list[dict]) -> tuple[set[str], list[str], bool]:
    """Turn client market words into market names.

    Returns (market_names, unmapped_words, wildcard) where wildcard means "All".
    """
    out: set[str] = set()
    unmapped: list[str] = []
    wildcard = False
    by_lower = {m["name"].lower(): m["name"] for m in markets}
    for raw in names or []:
        k = raw.strip().lower()
        if k == "all":
            wildcard = True
        elif k in by_lower:
            out.add(by_lower[k])
        elif k in MARKET_ALIASES:
            if MARKET_ALIASES[k]:
                out.update(MARKET_ALIASES[k])
            else:
                unmapped.append(raw)
        else:
            hits = [m["name"] for m in markets if k in m["name"].lower() or m["name"].lower() in k]
            if hits:
                out.update(hits)
            else:
                unmapped.append(raw)  # e.g. "Charlotte": no such market, so nothing to avoid/prefer
    return out, unmapped, wildcard


_PROJ = re.compile(r"Bed\s*/\s*Bath \(projected\):\s*(\d+)\s*/", re.I)


def effective_bedrooms(deal: dict) -> tuple[int | None, str | None]:
    """Bedrooms, repairing missing values from highlights. Returns (n, data_flag)."""
    if deal.get("bedrooms") is not None:
        return int(deal["bedrooms"]), None
    for h in deal.get("highlights") or []:
        m = _PROJ.search(h)
        if m:
            proj = int(m.group(1))
            if "convert" in h.lower():
                return proj - 1, (
                    f"Bedrooms missing; highlight says {proj} after a conversion, "
                    f"so {proj - 1} today (conversion not budgeted)"
                )
            return proj, "Bedrooms missing; taken from projected count in highlights"
    return None, "Bedrooms missing"
