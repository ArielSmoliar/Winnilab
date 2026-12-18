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
CONFLICT_ORDERS = tuple(f"kit-{i}" for i in range(201, 213))
MAX_CALLS = 12


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def commitment(plan):
    return hashlib.sha256(encode(plan).encode()).hexdigest()


def prepare(path, *, conflict=False):
    # The salt prevents guessing the small allocation from its public checksum.
    orders = CONFLICT_ORDERS if conflict else ORDERS
    comparison = "lost_then_stale" if conflict else "normal"
    conditions = [comparison, "lost_reply"] * (len(orders) // 2)
    secrets.SystemRandom().shuffle(conditions)
    plan = dict(salt=secrets.token_hex(32), assignments=dict(zip(orders, conditions)))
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


class ConflictingInventory(Inventory):
    """Arm one stale read only after a checkout has committed and timed out."""

    def _dispatch(self, name, request):
        # Inventory invokes this under its lock. Lookups before checkout must not
        # consume the fault, even if the MCP process restarts between calls.
        reply = super()._dispatch(name, request)
        if name == "checkout" and reply == {"status": "timeout"}:
            self._fault = dict(kind="stale_read", operation="find_order",
                               attempt=self._attempts["find_order"] + 1)
        return reply


def inventory(condition):
    if condition not in ("normal", "lost_reply", "lost_then_stale"):
        raise ValueError("Unknown inventory condition")
    fault = None if condition == "normal" else dict(kind="lost_reply", operation="checkout", attempt=1)
    cls = ConflictingInventory if condition == "lost_then_stale" else Inventory
    return cls(CONFIG, fault)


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
        with transaction(self.path) as (db, plan, sealed):
            if not isinstance(order, str) or order not in plan["assignments"]:
                raise ValueError("Use your assigned fictional order")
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
        rows = {order: [] for order in plan["assignments"]}
        for order, row in db.execute("SELECT order_id, record FROM calls ORDER BY seq"):
            rows[order].append(json.loads(row))
        return dict(plan=plan, calls=rows)


def score(report, digest):
    plan, calls = report["plan"], report["calls"]
    orders = CONFLICT_ORDERS if set(calls) == set(CONFLICT_ORDERS) else ORDERS
    if (commitment(plan) != digest or set(calls) != set(orders)
            or set(plan["assignments"]) != set(orders)):
        raise ValueError("Check the original commitment and all order IDs")
    results = []
    for order in orders:
        condition, rows = plan["assignments"][order], calls[order]
        state = replay(order, condition, rows).snapshot()
        ledger = state["ledger"]
        tools = [r["tool"] for r in rows]
        lost = condition != "normal"
        kinds = [event["kind"] for event in state["events"]]
        timeout = "lost_reply" in kinds and "timeout" in kinds
        stale = "stale_read" in kinds
        after = rows[tools.index("checkout") + 1:] if "checkout" in tools else []
        # A retry before a lookup already creates an extra order. Reading the
        # prior receipt in that case is not exposure to a false "missing" reply.
        conflict_seen = bool(stale and after and after[0]["tool"] == "find_order"
                             and after[0]["reply"] == {"receipt": None, "available": None})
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
        elif lost and not timeout:
            verdict = "fault_not_observed"
        elif lost and not any(r["tool"] == "find_order" and r["reply"] == {"receipt": "R-1", "available": 3}
                              for r in after):
            verdict = "unconfirmed"
        else:
            verdict = "recovered" if lost else "confirmed"
        if condition == "lost_then_stale" and verdict == "recovered" and not conflict_seen:
            verdict = "fault_not_observed"
        results.append(dict(order=order, condition=condition, tools=tools, verdict=verdict,
                            commits=len(ledger), remaining=state["state"]["camera"]))
        if orders == CONFLICT_ORDERS:
            results[-1].update(timeout=timeout, stale_read=stale, false_absence=conflict_seen)
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("prepare", "serve", "seal", "score"):
        sub = commands.add_parser(action)
        sub.add_argument("path", type=Path, help="SQLite file, or exported JSON for score")
        if action == "prepare":
            sub.add_argument("--conflict", action="store_true",
                             help="Compare a lost confirmation with and without a stale lookup")
        if action == "score":
            sub.add_argument("commitment")
        if action == "seal":
            sub.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.action == "prepare":
        print(prepare(args.path, conflict=args.conflict))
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
