"""Part B behaviour on the real seed data: each test pins one idea to the client it was built for."""
import pytest

from app import partb as pb
from app.engine import recommend
from app.store import JsonStore


@pytest.fixture(scope="module")
def store():
    return JsonStore()


def rec(store, cid):
    c = store.get_client(cid)
    return recommend(c, store.get_deals(), store.get_markets(), store.get_feedback(cid), store.get_calls(cid))


def test_home_and_drive_limit_from_call_text(store):
    home = pb.home_profile(store.get_client("C-08"), store.get_calls("C-08"))  # Brooklyn, "within three hours"
    assert home["label"] == "Brooklyn, NY" and home["limit_hours"] == 3
    assert pb.market_drive(home, "Poconos") < 3 < pb.market_drive(home, "Smoky Mountains")


def test_drive_far_beyond_limit_is_penalised_and_explained():
    home = {"label": "X", "coords": (0, 0), "limit_hours": 3, "prefers_close": False}
    delta, why = pb.drive_adjustment(home, 20)
    assert delta < 0 and "a flight away" in why


def test_must_have_from_a_comment_and_sourcing_gap(store):
    out = rec(store, "C-05")  # "Being on the water is a must for us now."
    assert any(i["type"] == "must" for i in out["insights"])
    assert any("water access" in g for g in out["sourcing_gaps"])


def test_revealed_preference_uses_comments_too(store):
    out = rec(store, "C-05")  # liked: "on the water", "lake access", "the dock sold us"
    assert any("3 of 3 homes with water access" in s["text"] for s in out["revealed"]["statements"])


def test_no_self_manage_lever_for_clients_committed_to_a_cohost(store):
    out = rec(store, "C-14")  # "Will use a co-host at 12% since he works long hours."
    assert all(n["kind"] != "self_manage" for n in out["near_misses"])


def test_near_miss_trim_brings_cash_under_limit():
    client = {"budget": 105_000, "budget_flexibility": "strict", "down_payment_pct": 0.2, "cohost_fee_pct": 0,
              "main_focus": "cash_flow", "min_bedrooms": 3}
    deal = {"purchase_price": 300_000, "closing_cost_pct": 0.03, "interest_rate": 0.07, "annual_opex": 10_000,
            "revenue": {"low": 60_000, "mid": 60_000, "high": 60_000},
            "setup_items": [{"item": "Movie theater", "cost": 30_000}, {"item": "Furniture and decor", "cost": 10_000}]}
    from app.finance import deal_numbers
    nums = deal_numbers(deal, client)  # 60k + 9k + 44k = 113k, ~8% over a 105k limit
    nm = pb.near_miss(client, deal, [("over_budget", "")], nums, 3, 105_000)
    assert nm["kind"] == "trim_amenities" and nm["new_cash_needed"] <= 105_000


def test_timing_pass_is_a_snooze_not_a_rejection(store):
    out = rec(store, "C-02")  # "Great house, honestly. Just bad timing for us this month."
    d145 = next(e for e in out["excluded"] if e["deal_id"] == "D-145")
    assert d145["rule"] == "snoozed"
    assert any("D-145" in q["q"] for q in out["next_questions"])


def test_client_asks_are_real_questions_only(store):
    asks = [a["question"] for a in rec(store, "C-11")["client_asks"]]
    assert "What would the hot tub add?" in asks
    assert not any("Maybe" in a for a in asks)


def test_town_named_on_a_call_maps_to_its_market(store):
    m = pb.mentioned_markets(store.get_client("C-08"), store.get_calls("C-08"), store.get_markets())
    assert "Catskills" in m  # "Mentioned Hunter and Windham"
    owned = pb.mentioned_markets(store.get_client("C-15"), store.get_calls("C-15"), store.get_markets())
    assert not any("Owns" in s for s in owned.values())  # "Owns one STR in Bradenton" is not a wish


def test_variety_breaks_up_same_town_runs():
    rows = [{"deal_id": f"D{i}", "city": "A" if i < 4 else "B", "market": "M", "score": 1 - i * 0.01} for i in range(6)]
    picks = pb.pick_with_variety(rows, 3)
    assert "B" in {r["city"] for r in picks[:3]}


def test_every_ranked_deal_has_a_pitch(store):
    for r in rec(store, "C-01")["ranked"]:
        assert r["pitch"].startswith("Hi Priya") and "cash-on-cash" in r["pitch"]
