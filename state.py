"""Persistent simulation state and the idempotent economic ledger (SQLite).

The ledger is the single source of truth for economic effects. Every effect is
committed with a stable transaction ID in ONE SQLite transaction: the duplicate
check, the ledger row and the state mutation succeed or fail together.
"""
import json
import os
import sqlite3
import time
from contextlib import contextmanager

DB = os.environ.get("RIPPLE_DB", "ripple.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sims(sim TEXT PRIMARY KEY, policy TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS citizens(
  sim TEXT, id TEXT, name TEXT, employer TEXT, hourly_wage REAL, weekly_hours REAL,
  weekly_income REAL, fixed REAL, trips INTEGER, discretionary_trips INTEGER,
  cafe_spend REAL, savings_contrib REAL, savings_balance REAL, options TEXT,
  cohort INTEGER, needs_assistance INTEGER DEFAULT 0, baseline TEXT,
  PRIMARY KEY(sim, id));
CREATE TABLE IF NOT EXISTS businesses(
  sim TEXT, id TEXT, name TEXT, revenue REAL, labor REAL, other_costs REAL,
  price_change_pct REAL DEFAULT 0, baseline TEXT, PRIMARY KEY(sim, id));
CREATE TABLE IF NOT EXISTS ledger(
  txn_id TEXT PRIMARY KEY, sim TEXT, period INTEGER, actor TEXT, kind TEXT,
  status TEXT, decision TEXT, effects TEXT, pid INTEGER, created_at REAL);
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, sim TEXT, period INTEGER, actor TEXT,
  activity TEXT, pid INTEGER, outcome TEXT, at REAL);
CREATE TABLE IF NOT EXISTS memories(
  id INTEGER PRIMARY KEY AUTOINCREMENT, sim TEXT, citizen TEXT, period INTEGER,
  text TEXT, source_txn TEXT, UNIQUE(sim, citizen, source_txn));
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, sim TEXT, period INTEGER, at REAL,
  kind TEXT, actor TEXT, text TEXT, txn_id TEXT, UNIQUE(sim, txn_id, kind));
"""


@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    try:
        c.executescript(SCHEMA)
        yield c
    finally:
        c.close()


def rows(sql, args=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, args)]


def one(sql, args=()):
    r = rows(sql, args)
    return r[0] if r else None


# ── Seeding (idempotent) ────────────────────────────────────────────────────
def seed(sim, citizens, business, policy):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT OR IGNORE INTO sims VALUES (?,?,?)",
                  (sim, json.dumps(policy), time.time()))
        for p in citizens:
            income = p.get("weekly_income") or p["hourly_wage"] * p["weekly_hours"]
            c.execute("INSERT OR IGNORE INTO citizens VALUES "
                      "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?)",
                      (sim, p["id"], p["name"], p["employer"], p.get("hourly_wage", 0),
                       p.get("weekly_hours", 0), income, p["fixed_weekly_expenses"],
                       p["weekly_muni_trips"], p["discretionary_trips"],
                       p["weekly_cafe_spend"], p["weekly_savings"], p["savings_balance"],
                       json.dumps(p["transport_options"]), p["cohort_size"], json.dumps(p)))
        b = business
        c.execute("INSERT OR IGNORE INTO businesses VALUES (?,?,?,?,?,?,0,?)",
                  (sim, b["id"], b["name"], b["weekly_revenue"], b["weekly_labor_cost"],
                   b["weekly_other_costs"], json.dumps(b)))
        c.execute("COMMIT")


# ── Attempts and timeline ───────────────────────────────────────────────────
def record_attempt(sim, period, actor, activity, outcome):
    with db() as c:
        c.execute("INSERT INTO attempts(sim,period,actor,activity,pid,outcome,at) "
                  "VALUES (?,?,?,?,?,?,?)",
                  (sim, period, actor, activity, os.getpid(), outcome, time.time()))


def event(c, sim, period, kind, actor, text, txn_id):
    c.execute("INSERT OR IGNORE INTO events(sim,period,at,kind,actor,text,txn_id) "
              "VALUES (?,?,?,?,?,?,?)", (sim, period, time.time(), kind, actor, text, txn_id))


def remember(c, sim, citizen, period, text, txn_id):
    c.execute("INSERT OR IGNORE INTO memories(sim,citizen,period,text,source_txn) "
              "VALUES (?,?,?,?,?)", (sim, citizen, period, text, txn_id))


# ── Idempotent commit ───────────────────────────────────────────────────────
def existing_txn(txn_id):
    r = one("SELECT * FROM ledger WHERE txn_id=?", (txn_id,))
    if r:
        r["decision"] = json.loads(r["decision"]); r["effects"] = json.loads(r["effects"])
    return r


def commit_txn(txn_id, sim, period, actor, kind, status, decision, apply_fn):
    """Atomically: refuse if txn_id exists; else insert the ledger row and apply
    apply_fn(cursor) -> effects dict. Returns (ledger_row, duplicate: bool)."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        hit = c.execute("SELECT 1 FROM ledger WHERE txn_id=?", (txn_id,)).fetchone()
        if hit:
            c.execute("ROLLBACK")
            return existing_txn(txn_id), True
        effects = apply_fn(c) if status == "applied" else {}
        c.execute("INSERT INTO ledger VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (txn_id, sim, period, actor, kind, status, json.dumps(decision),
                   json.dumps(effects), os.getpid(), time.time()))
        c.execute("COMMIT")
    return existing_txn(txn_id), False


def citizen(sim, cid):
    r = one("SELECT * FROM citizens WHERE sim=? AND id=?", (sim, cid))
    if r:
        r["options"] = json.loads(r["options"])
    return r


def business(sim, bid="fogline"):
    return one("SELECT * FROM businesses WHERE sim=? AND id=?", (sim, bid))


def policy(sim):
    r = one("SELECT policy FROM sims WHERE sim=?", (sim,))
    return json.loads(r["policy"]) if r else None


def memories(sim, cid):
    return [r["text"] for r in rows(
        "SELECT text FROM memories WHERE sim=? AND citizen=? ORDER BY id", (sim, cid))]
