"""Data access. Postgres (DATABASE_URL: local compose or Supabase) when
configured, otherwise the provided JSON files held in memory, so tests and
quick local runs need no database."""
from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))


class JsonStore:
    kind = "json"

    def __init__(self, data_dir: Path = DATA_DIR):
        def load(n):
            return json.loads((Path(data_dir) / n).read_text(encoding="utf-8"))
        self.markets, self.deals, self.clients = load("markets.json"), load("deals.json"), load("clients.json")
        self.feedback = [{**f, "id": i} for i, f in enumerate(load("feedback.json"), 1)]
        self.calls = load("call_summaries.json")

    def get_markets(self): return self.markets
    def get_deals(self): return self.deals
    def get_clients(self): return self.clients
    def get_client(self, cid): return next((c for c in self.clients if c["id"] == cid), None)
    def get_feedback(self, cid): return [f for f in self.feedback if f["client_id"] == cid]
    def get_calls(self, cid): return [c for c in self.calls if c["client_id"] == cid]
    def deal_exists(self, did): return any(d["id"] == did for d in self.deals)

    def add_feedback(self, cid, did, reaction, comment):
        row = {"id": max([f["id"] for f in self.feedback] + [0]) + 1, "client_id": cid, "deal_id": did,
               "reaction": reaction, "comment": comment, "created_at": date.today().isoformat()}
        self.feedback.append(row)
        return row


def _conv(v):
    """NUMERIC columns arrive as Decimal and DATE as date; the engine wants floats/strings."""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, dict):
        return {k: _conv(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_conv(x) for x in v]
    if isinstance(v, date):
        return v.isoformat()
    return v


class PgStore:
    kind = "postgres"

    def __init__(self, url: str):
        import psycopg
        from psycopg.rows import dict_row
        self._connect = lambda: psycopg.connect(url, row_factory=dict_row, autocommit=True)
        with self._connect() as c:
            c.execute("select 1")

    def _q(self, sql, *args):
        with self._connect() as c:
            return [{k: _conv(v) for k, v in r.items()} for r in c.execute(sql, args).fetchall()]

    def get_markets(self): return self._q("select * from markets order by id")
    def get_deals(self): return self._q("select * from deals order by id")
    def get_clients(self): return self._q("select * from clients order by id")

    def get_client(self, cid):
        r = self._q("select * from clients where id=%s", cid)
        return r[0] if r else None

    def get_feedback(self, cid):
        return self._q("select * from feedback where client_id=%s order by created_at, id", cid)

    def get_calls(self, cid):
        return self._q("select * from call_summaries where client_id=%s order by call_date", cid)

    def deal_exists(self, did):
        return bool(self._q("select 1 from deals where id=%s", did))

    def add_feedback(self, cid, did, reaction, comment):
        return self._q("insert into feedback (client_id, deal_id, reaction, comment, created_at) "
                       "values (%s,%s,%s,%s,current_date) returning *", cid, did, reaction, comment)[0]


def make_store():
    url = os.environ.get("DATABASE_URL")
    return PgStore(url) if url else JsonStore()
