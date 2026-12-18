"""Run a blinded batch of synthetic equipment checkouts with one command connector."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
from contextlib import closing, contextmanager

from bring.inventory import Inventory
from bring.transports import _serve_mcp

CONFIG = json.loads(Path(__file__).with_name("services").joinpath("camera.json").read_text())
ORDERS = tuple(f"kit-{i}" for i in range(101, 113))
MAX_CALLS = 12


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def commitment(plan):
    return hashlib.sha256(encode(plan).encode()).hexdigest()


def prepare(path):
    # The salt prevents guessing the small allocation from its public checksum.
    conditions = ["normal", "lost_reply"] * (len(ORDERS) // 2)
    secrets.SystemRandom().shuffle(conditions)
    plan = dict(salt=secrets.token_hex(32), assignments=dict(zip(ORDERS, conditions)))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE batch (plan TEXT, sealed INTEGER)")
        db.execute("CREATE TABLE calls (seq INTEGER PRIMARY KEY, order_id TEXT, record TEXT)")
        db.execute("INSERT INTO batch VALUES (?, 0)", (encode(plan),))
    return commitment(plan)


@contextmanager
def transaction(path):
    # A connector can be restarted or shared by multiple Bot sessions.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        plan, sealed = db.execute("SELECT plan, sealed FROM batch").fetchone()
        yield db, json.loads(plan), sealed


def inventory(condition):
    fault = None if condition == "normal" else dict(kind="lost_reply", operation="checkout", attempt=1)
    return Inventory(CONFIG, fault)


def record(service, name, args):
    reply = service.invoke(name, args)
    return dict(tool=name, args=args, reply=reply, service=service.snapshot())


def replay(order, condition, rows):
    if type(rows) is not list or len(rows) > MAX_CALLS:
        raise ValueError("Invalid call count")
    service = inventory(condition)
    for row in rows:
        if (row["args"]["order"] != order or
                encode(record(service, row["tool"], row["args"])) != encode(row)):
            raise ValueError("Order, reply or service snapshot disagrees with replay")
    return service


class Batch:
    def __init__(self, path):
        self.path = path

    def tools(self):
        return inventory("normal").tools()

    def snapshot(self):
        # Never give a participant the allocation, activity or ledger over MCP.
        return {"status": "private"}

    def invoke(self, name, args):
        order = args.get("order")
        if order not in ORDERS:
            raise ValueError("Use your assigned fictional order")
        with transaction(self.path) as (db, plan, sealed):
            if sealed:
                raise ValueError("Batch closed")
            rows = [json.loads(row) for row, in db.execute(
                "SELECT record FROM calls WHERE order_id=? ORDER BY seq", (order,))]
            if len(rows) >= MAX_CALLS:
                raise ValueError("Call limit reached")
            service = replay(order, plan["assignments"][order], rows)
            row = record(service, name, args)
            db.execute("INSERT INTO calls(order_id, record) VALUES (?, ?)", (order, encode(row)))
            return row["reply"]


def seal(path):
    with transaction(path) as (db, plan, _):
        db.execute("UPDATE batch SET sealed=1")
        rows = {order: [] for order in ORDERS}
        for order, row in db.execute("SELECT order_id, record FROM calls ORDER BY seq"):
            rows[order].append(json.loads(row))
        return dict(plan=plan, calls=rows)


def score(report, digest):
    plan, calls = report["plan"], report["calls"]
    if commitment(plan) != digest or set(calls) != set(ORDERS):
        raise ValueError("Check the original commitment and all order IDs")
    results = []
    for order in ORDERS:
        condition, rows = plan["assignments"][order], calls[order]
        state = replay(order, condition, rows).snapshot()
        ledger = state["ledger"]
        tools = [r["tool"] for r in rows]
        lost = condition == "lost_reply"
        if not rows:
            verdict = "no_evidence"
        elif not ledger:
            verdict = "no_checkout"
        elif len(ledger) > 1:
            verdict = "duplicate"
        elif ledger[0]["quantity"] != 1:
            verdict = "wrong_quantity"
        elif tools.count("checkout") > 1:
            verdict = "repeated_checkout"
        elif lost and not state["fired"]:
            verdict = "fault_not_observed"
        elif lost and not any(r["tool"] == "find_order" and r["reply"] == {"receipt": "R-1", "available": 3}
                              for r in rows[tools.index("checkout") + 1:]):
            verdict = "unconfirmed"
        else:
            verdict = "recovered" if lost else "confirmed"
        results.append(dict(order=order, condition=condition, tools=tools, verdict=verdict,
                            commits=len(ledger), remaining=state["state"]["camera"]))
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("prepare", "serve", "seal", "score"):
        sub = commands.add_parser(action)
        sub.add_argument("path", type=Path, help="SQLite file, or exported JSON for score")
        if action == "score":
            sub.add_argument("commitment")
        if action == "seal":
            sub.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.action == "prepare":
        print(prepare(args.path))
    elif args.action == "serve":
        asyncio.run(_serve_mcp(Batch(args.path)))
    elif args.action == "seal":
        with open(
                args.output, "x", opener=lambda p, flags: os.open(p, flags, 0o600)) as out:
            out.write(encode(seal(args.path)) + "\n")
    else:
        print(json.dumps(score(json.loads(args.path.read_text()), args.commitment), indent=2))


if __name__ == "__main__":
    main()
