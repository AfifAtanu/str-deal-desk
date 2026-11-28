from __future__ import annotations

import os
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .engine import recommend
from .store import make_store

app = FastAPI(title="STR Search: client deal recommendations")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"], allow_headers=["*"],
)

_store = None


def get_store():
    global _store
    if _store is None:
        _store = make_store()
    return _store


class FeedbackIn(BaseModel):
    client_id: str
    deal_id: str
    reaction: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=1000)


def _summary(c, store):
    fb = store.get_feedback(c["id"])
    return {
        "id": c["id"], "name": c["name"], "budget": c["budget"],
        "budget_flexibility": c["budget_flexibility"], "main_focus": c["main_focus"],
        "market_preferences": c.get("market_preferences") or [], "min_bedrooms": c["min_bedrooms"],
        "feedback_count": len(fb),
        "summary": f"{c['name']}: {c['main_focus'].replace('_', ' ')} buyer, ${c['budget']:,.0f} "
                   f"({c['budget_flexibility']}), {c['min_bedrooms']}+ bedrooms.",
    }


@app.get("/health")
def health(store=Depends(get_store)):
    return {"status": "ok", "store": store.kind}


def _status(c, store, deals, markets):
    """Small at-a-glance flags for the client list (what needs the rep's attention)."""
    r = recommend(c, deals, markets, store.get_feedback(c["id"]), store.get_calls(c["id"]))
    types = {i["type"] for i in r["insights"]}
    flags = []
    if "deadline" in types:
        flags.append({"kind": "urgent", "label": "Deadline"})
    if r["client_asks"]:
        flags.append({"kind": "action", "label": f"{len(r['client_asks'])} question{'s' * (len(r['client_asks']) > 1)}"})
    if "data_conflict" in types:
        flags.append({"kind": "warn", "label": "Check budget"})
    if r["market_suggestions"]["undecided"]:
        flags.append({"kind": "info", "label": "Undecided"})
    if not r["ranked"]:
        flags.append({"kind": "warn", "label": "No fits"})
    return {"eligible": len(r["ranked"]), "send": r["top_pick_count"], "flags": flags}


@app.get("/clients")
def list_clients(store=Depends(get_store)):
    deals, markets = store.get_deals(), store.get_markets()
    return [{**_summary(c, store), **_status(c, store, deals, markets)} for c in store.get_clients()]


@app.get("/clients/{client_id}")
def get_client(client_id: str, store=Depends(get_store)):
    c = store.get_client(client_id)
    if not c:
        raise HTTPException(404, "Client not found")
    return {"client": c, "summary": _summary(c, store), "feedback": store.get_feedback(client_id),
            "calls": store.get_calls(client_id)}


@app.get("/clients/{client_id}/recommendations")
def get_recommendations(client_id: str, limit: int | None = None, store=Depends(get_store)):
    c = store.get_client(client_id)
    if not c:
        raise HTTPException(404, "Client not found")
    return {"client_id": client_id,
            **recommend(c, store.get_deals(), store.get_markets(), store.get_feedback(client_id),
                        store.get_calls(client_id), limit)}


@app.post("/feedback", status_code=201)
def post_feedback(body: FeedbackIn, store=Depends(get_store)):
    if not store.get_client(body.client_id):
        raise HTTPException(404, "Client not found")
    if not store.deal_exists(body.deal_id):
        raise HTTPException(404, "Deal not found")
    comment = (body.comment or "").strip() or None
    return store.add_feedback(body.client_id, body.deal_id, body.reaction, comment)
