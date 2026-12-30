import json
import os
import random
import sqlite3
import urllib.request
from contextlib import contextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from risk import backtest, fifo_pnl, returns, var_es

DB = os.getenv("TRADES_DB", "trades.db")
app = FastAPI(title="Commodity Trade Tracker")


class Trade(BaseModel):
    commodity_id: int
    side: Literal["BUY", "SELL"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)


@contextmanager
def database():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


with database() as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS commodities (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            market_price REAL NOT NULL,
            position_limit REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY,
            commodity_id INTEGER NOT NULL REFERENCES commodities(id),
            side TEXT NOT NULL,
            quantity REAL NOT NULL,
            price REAL NOT NULL
        );
        INSERT OR IGNORE INTO commodities
        VALUES (1, 'Gold', 7000, 100), (2, 'Crude', 6500, 500), (3, 'Wheat', 2500, 1000);
    """)


def check_commodity(db, commodity_id):
    row = db.execute("SELECT 1 FROM commodities WHERE id = ?", (commodity_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Commodity not found")


@app.post("/trades", status_code=201)
def add_trade(t: Trade):
    with database() as db:
        check_commodity(db, t.commodity_id)
        cur = db.execute(
            "INSERT INTO trades (commodity_id, side, quantity, price) VALUES (?, ?, ?, ?)",
            (t.commodity_id, t.side, t.quantity, t.price),
        )
        return {"id": cur.lastrowid}


@app.get("/trades")
def list_trades():
    with database() as db:
        rows = db.execute("""
            SELECT t.id, c.name AS commodity, t.side, t.quantity, t.price
            FROM trades t JOIN commodities c ON c.id = t.commodity_id
            ORDER BY t.id
        """).fetchall()
        return [dict(r) for r in rows]


@app.put("/trades/{trade_id}")
def edit_trade(trade_id: int, t: Trade):
    with database() as db:
        check_commodity(db, t.commodity_id)
        cur = db.execute(
            "UPDATE trades SET commodity_id=?, side=?, quantity=?, price=? WHERE id=?",
            (t.commodity_id, t.side, t.quantity, t.price, trade_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "Trade not found")
        return {"updated": trade_id}


@app.delete("/trades/{trade_id}")
def delete_trade(trade_id: int):
    with database() as db:
        cur = db.execute("DELETE FROM trades WHERE id=?", (trade_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Trade not found")
        return {"deleted": trade_id}


class Settings(BaseModel):
    market_price: float = Field(gt=0)
    position_limit: float = Field(gt=0)


@app.put("/commodities/{commodity_id}")
def update_commodity(commodity_id: int, s: Settings):
    with database() as db:
        check_commodity(db, commodity_id)
        db.execute(
            "UPDATE commodities SET market_price=?, position_limit=? WHERE id=?",
            (s.market_price, s.position_limit, commodity_id),
        )
        return {"updated": commodity_id}


@app.get("/positions")
def positions():
    with database() as db:
        rows = db.execute("""
            SELECT c.id, c.name, c.market_price, c.position_limit,
              COALESCE(SUM(CASE t.side WHEN 'BUY' THEN t.quantity ELSE -t.quantity END), 0)
                AS net_quantity,
              COALESCE(SUM(CASE t.side WHEN 'BUY' THEN (c.market_price - t.price) * t.quantity
                                       ELSE (t.price - c.market_price) * t.quantity END), 0)
                AS profit_loss
            FROM commodities c LEFT JOIN trades t ON t.commodity_id = c.id
            GROUP BY c.id ORDER BY c.id
        """).fetchall()
        return [
            {**dict(r), "over_limit": abs(r["net_quantity"]) > r["position_limit"]}
            for r in rows
        ]


@app.get("/")
def home():
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))


def seed_prices():
    """SIMULATED random-walk history so the demo works offline. Replace with real data."""
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS prices "
                   "(id INTEGER PRIMARY KEY, commodity_id INTEGER, price REAL)")
        if db.execute("SELECT 1 FROM prices").fetchone():
            return
        rng = random.Random(42)
        for cid, price, vol in ((1, 7000, 0.01), (2, 6500, 0.02), (3, 2500, 0.015)):
            for _ in range(500):
                price *= 1 + rng.gauss(0, vol)
                db.execute("INSERT INTO prices (commodity_id, price) VALUES (?, ?)", (cid, price))


seed_prices()


@app.get("/risk")
def risk_report():
    report = []
    with database() as db:
        for c in db.execute("SELECT * FROM commodities ORDER BY id").fetchall():
            trades = db.execute("SELECT side, quantity, price FROM trades "
                                "WHERE commodity_id=? ORDER BY id", (c["id"],)).fetchall()
            history = [r["price"] for r in db.execute(
                "SELECT price FROM prices WHERE commodity_id=? ORDER BY id", (c["id"],))]
            realized, unrealized = fifo_pnl([tuple(t) for t in trades], c["market_price"])
            net = sum(t["quantity"] if t["side"] == "BUY" else -t["quantity"] for t in trades)
            rets = returns(history)
            value = net * c["market_price"]
            var, es = var_es([value * r for r in rets[-250:]])
            report.append({
                "name": c["name"], "realized": realized, "unrealized": unrealized,
                "var95": var, "es95": es,
                "backtest": backtest(rets, -1 if net < 0 else 1),
            })
    return report


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@app.post("/ask")
def ask_assistant(q: Question):
    url = os.getenv("AI_URL", "http://127.0.0.1:8001") + "/ask"
    body = {"question": q.question, "portfolio": json.dumps(positions())}
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return json.load(response)
    except OSError:
        raise HTTPException(503, "AI service is not running")
