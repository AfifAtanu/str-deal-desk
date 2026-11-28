import pytest
from fastapi.testclient import TestClient

from app import main
from app.engine import recommend
from app.finance import annual_debt_service, cash_needed, deal_numbers
from app.normalize import build_town_index, effective_bedrooms, market_for_deal, resolve_markets
from app.store import JsonStore

DEAL = {
    "id": "T-1", "city": "Tobyhanna", "state": "PA", "purchase_price": 400_000, "bedrooms": 4,
    "interest_rate": 0.07, "closing_cost_pct": 0.03, "annual_opex": 40_000,
    "setup_items": [{"item": "Hot tub", "cost": 20_000}, {"item": "Furniture and decor", "cost": 30_000}],
    "revenue": {"low": 100_000, "mid": 120_000, "high": 140_000}, "highlights": [], "analyst_notes": "",
    "address": "1 Test Rd",
}
CLIENT = {"id": "C-T", "name": "T", "budget": 150_000, "budget_flexibility": "strict", "down_payment_pct": 0.2,
          "cohost_fee_pct": 0.1, "main_focus": "cash_flow", "market_preferences": ["Poconos"], "avoid_markets": [],
          "setting_rank": {"lake_mountain": 1, "beach_coastal": 2, "urban_hybrid": 3},
          "renovation_appetite": "medium", "wow_factors": [], "wants_turnkey": False, "min_bedrooms": 4,
          "notes": "", "budget_range": ""}


@pytest.fixture(scope="module")
def store():
    return JsonStore()


# ------------------------------------------------------------ deal math
def test_cash_needed_includes_10pct_setup_buffer():
    # 400k*0.2 + 400k*0.03 + 50k*1.10 = 80k + 12k + 55k
    assert cash_needed(DEAL, 0.2) == pytest.approx(147_000)


def test_debt_service_matches_standard_amortisation():
    # $320,000 at 7% over 30 years: $2,128.97 a month
    assert annual_debt_service(320_000, 0.07) / 12 == pytest.approx(2128.97, abs=0.01)
    assert annual_debt_service(0, 0.07) == 0
    assert annual_debt_service(360_000, 0) == pytest.approx(12_000)  # zero-rate edge case


def test_cash_flow_and_coc_use_client_financing():
    n = deal_numbers(DEAL, CLIENT)
    debt = annual_debt_service(320_000, 0.07)
    assert n["debt_service"] == pytest.approx(debt, abs=0.01)
    assert n["cash_flow"]["mid"] == pytest.approx(120_000 - 40_000 - 12_000 - debt, abs=0.01)
    assert n["coc"]["mid"] == pytest.approx(n["cash_flow"]["mid"] / 147_000, abs=1e-4)
    other = {**CLIENT, "down_payment_pct": 0.1, "cohost_fee_pct": 0.0}
    assert deal_numbers(DEAL, other)["cash_needed"] != n["cash_needed"]


# ------------------------------------------------------------ hard rules
def _run(client, deal=DEAL):
    s = JsonStore()
    return recommend(client, [deal], s.get_markets(), [], [])


def test_passes_when_all_rules_ok():
    assert [r["deal_id"] for r in _run(CLIENT)["ranked"]] == ["T-1"]


def test_over_budget_strict_vs_flexible():
    strict = {**CLIENT, "budget": 140_000}  # needs 147k
    assert _run(strict)["excluded"][0]["rule"] == "over_budget"
    flex = {**strict, "budget_flexibility": "flexible"}  # limit 154k
    assert _run(flex)["ranked"]
    too_far = {**flex, "budget": 130_000}  # limit 143k < 147k
    assert _run(too_far)["excluded"][0]["rule"] == "over_budget"


def test_avoided_market():
    c = {**CLIENT, "avoid_markets": ["Poconos"]}
    assert _run(c)["excluded"][0]["rule"] == "avoided_market"


def test_min_bedrooms():
    c = {**CLIENT, "min_bedrooms": 5}
    assert _run(c)["excluded"][0]["rule"] == "min_bedrooms"


def test_does_not_pencil_threshold_and_lifestyle_exception():
    weak = {**DEAL, "revenue": {"low": 77_000, "mid": 100_000, "high": 120_000}}  # ~2% CoC, cash flow > 0
    n = deal_numbers(weak, CLIENT)
    assert n["cash_flow"]["low"] >= 0 and n["coc"]["low"] < 0.03
    assert _run(CLIENT, weak)["excluded"][0]["rule"] == "doesnt_pencil"
    life = {**CLIENT, "main_focus": "lifestyle"}
    assert _run(life, weak)["ranked"]  # lifestyle only needs low cash flow >= 0
    losing = {**DEAL, "revenue": {"low": 60_000, "mid": 100_000, "high": 120_000}}
    assert _run(life, losing)["excluded"][0]["rule"] == "doesnt_pencil"


def test_never_ranks_a_rule_breaker_for_any_client(store):
    for c in store.get_clients():
        out = recommend(c, store.get_deals(), store.get_markets(), store.get_feedback(c["id"]),
                        store.get_calls(c["id"]))
        limit = c["budget"] * (1.1 if c["budget_flexibility"] == "flexible" else 1.0)
        for r in out["ranked"]:
            assert r["numbers"]["cash_needed"] <= limit + 0.01
            assert r["bedrooms"] is None or r["bedrooms"] >= c["min_bedrooms"]
            if c["main_focus"] != "lifestyle":
                assert r["numbers"]["coc"]["low"] >= 0.03


# ------------------------------------------------------------ ranking by focus
def test_focus_changes_ranking():
    a = {**DEAL, "id": "A", "address": "a", "est_year1_tax_savings": 10_000,
         "revenue": {"low": 120_000, "mid": 140_000, "high": 160_000}}  # strong cash flow
    b = {**DEAL, "id": "B", "address": "b", "est_year1_tax_savings": 90_000,
         "revenue": {"low": 100_000, "mid": 105_000, "high": 110_000}}  # strong tax savings
    s = JsonStore()
    cf = recommend({**CLIENT, "main_focus": "cash_flow"}, [a, b], s.get_markets(), [], [])
    tax = recommend({**CLIENT, "main_focus": "tax_savings"}, [a, b], s.get_markets(), [], [])
    assert cf["ranked"][0]["deal_id"] == "A"
    assert tax["ranked"][0]["deal_id"] == "B"
    assert all(r["explanation"] for r in cf["ranked"])


# ------------------------------------------------------------ feedback changes results
def test_thumbs_down_removes_deal_and_later_up_restores_it(store):
    c = store.get_client("C-12")
    deals, mk = store.get_deals(), store.get_markets()
    first = recommend(c, deals, mk, [], [])["ranked"][0]["deal_id"]
    down = [{"id": 1, "client_id": "C-12", "deal_id": first, "reaction": "down", "comment": "Pass",
             "created_at": "2026-11-20"}]
    after = recommend(c, deals, mk, down, [])
    assert first not in [r["deal_id"] for r in after["ranked"]]
    assert any(e["deal_id"] == first and e["rule"] == "client_passed" for e in after["excluded"])
    changed = down + [{**down[0], "id": 2, "reaction": "up", "created_at": "2026-11-21"}]
    assert first in [r["deal_id"] for r in recommend(c, deals, mk, changed, [])["ranked"]]


def test_comment_lesson_changes_scores(store):
    c = store.get_client("C-12")
    deals, mk = store.get_deals(), store.get_markets()
    base = {r["deal_id"]: r["score"] for r in recommend(c, deals, mk, [], [])["ranked"]}
    victim = list(base)[-1]
    fb = [{"id": 1, "client_id": "C-12", "deal_id": victim, "reaction": "down",
           "comment": "Returns are too thin at the low end.", "created_at": "2026-11-20"}]
    after = {r["deal_id"]: r["score"] for r in recommend(c, deals, mk, fb, [])["ranked"]}
    assert any(after[k] < base[k] for k in after if k in base)


# ------------------------------------------------------------ data cleaning
def test_town_spellings_resolve_to_a_market(store):
    idx = build_town_index(store.get_markets())
    for city, state in [("St. Augustine", "FL"), ("Saint Augustine", "FL"), ("Mc Gaheysville", "VA"),
                        ("Lake Harmony", "PA")]:
        assert market_for_deal({"city": city, "state": state}, idx) is not None


def test_market_aliases(store):
    names, unmapped, all_ = resolve_markets(["Smokies", "Florida", "Charlotte", "Texas Hill Country", "All"],
                                            store.get_markets())
    assert "Smoky Mountains" in names and "Bradenton" in names
    assert unmapped == ["Charlotte", "Texas Hill Country"] and all_


def test_missing_bedrooms_repaired_conservatively(store):
    d135 = next(d for d in store.get_deals() if d["id"] == "D-135")
    beds, flag = effective_bedrooms(d135)
    assert beds == 4 and flag  # "5 after office conversion" means 4 today


def test_duplicate_property_shown_once(store):
    c = store.get_client("C-08")
    out = recommend(c, store.get_deals(), store.get_markets(), [], [])
    ranked_ids = {r["deal_id"] for r in out["ranked"]}
    assert not {"D-116", "D-126"} <= ranked_ids  # same house, two plans: only the better fit


# ------------------------------------------------------------ Part B
def test_call_veto_excludes_rejected_setting(store):
    c = store.get_client("C-03")  # "Not interested in mountain cabins"
    out = recommend(c, store.get_deals(), store.get_markets(), [], store.get_calls("C-03"))
    assert all(r["setting"] != "lake_mountain" for r in out["ranked"])
    assert any(i["type"] == "data_conflict" for i in out["insights"])


def test_party_averse_client_gets_no_party_markets(store):
    c = store.get_client("C-09")
    out = recommend(c, store.get_deals(), store.get_markets(), [], store.get_calls("C-09"))
    assert not {r["market"] for r in out["ranked"]} & {"Scottsdale", "Columbus", "Panama City Beach"}


def test_undecided_client_gets_market_suggestions(store):
    c = store.get_client("C-12")
    out = recommend(c, store.get_deals(), store.get_markets(), [], store.get_calls("C-12"))
    assert out["market_suggestions"]["undecided"]
    top = out["market_suggestions"]["suggestions"]
    assert top and top[0]["reasons"]


# ------------------------------------------------------------ API
@pytest.fixture()
def api():
    main._store = JsonStore()
    return TestClient(main.app)


def test_api_flow(api):
    assert len(api.get("/clients").json()) == 15
    assert api.get("/clients/C-01").json()["client"]["name"] == "Priya S."
    rec = api.get("/clients/C-12/recommendations").json()
    assert rec["ranked"] and "excluded" in rec
    first = rec["ranked"][0]["deal_id"]
    r = api.post("/feedback", json={"client_id": "C-12", "deal_id": first, "reaction": "down", "comment": "nope"})
    assert r.status_code == 201
    again = api.get("/clients/C-12/recommendations").json()
    assert first not in [x["deal_id"] for x in again["ranked"]]


def test_api_validation(api):
    assert api.get("/clients/NOPE").status_code == 404
    assert api.post("/feedback", json={"client_id": "C-01", "deal_id": "D-999", "reaction": "up"}).status_code == 404
    assert api.post("/feedback", json={"client_id": "C-01", "deal_id": "D-101", "reaction": "meh"}).status_code == 422
