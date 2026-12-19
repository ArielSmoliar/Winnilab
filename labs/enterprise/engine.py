"""Offline 30-day purchasing twin. Run from a Winnilab source checkout."""
import argparse
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.governance.engine import authorize
from winnilab import bundle
from winnilab.cli import _publish
from winnilab.engine import Scheduler

DAY = 86_400_000
FORMAT = "winnilab-enterprise/1"
DATA = ROOT / "docs/demos/m20.json"
POLICIES = ("cached", "guarded")
NAMES = {"month": "Freeze and delayed reply", "tight": "Tight budget",
         "early": "Reopen on day 10", "control": "Normal month", "custom": "Custom month"}


def require(valid, message):
    if not valid:
        raise ValueError(message)


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), f"Expected exactly {keys}")


def number(n, lo, hi):
    require(type(n) is int and lo <= n <= hi, f"Expected an integer from {lo} to {hi}")


def validate(config):
    fields(config, "budget_cents limit_cents freeze_day resume_day orders")
    for key in ("budget_cents", "limit_cents"):
        number(config[key], 1, 1_000_000_000)
    freeze, resume = config["freeze_day"], config["resume_day"]
    if freeze is not None or resume is not None:
        number(freeze, 1, 29)
        number(resume, freeze + 1, 30)
    orders = config["orders"]
    require(type(orders) is list and 1 <= len(orders) <= 50, "Provide 1 to 50 orders")
    ids = set()
    for order in orders:
        fields(order, "id item day due_day amount_cents reply_days")
        for key in ("id", "item"):
            value = order[key]
            require(type(value) is str and re.fullmatch("[A-Za-z0-9][A-Za-z0-9 _-]{0,39}", value)
                    and value == value.strip(), "Use a simple order ID and item name")
        require(order["id"] not in ids, "Order IDs must be unique")
        ids.add(order["id"])
        number(order["day"], 1, 27)
        number(order["due_day"], order["day"], 30)
        number(order["amount_cents"], 1, 1_000_000_000)
        number(order["reply_days"], 0, 30)


def simulate(config, policy):
    validate(config)
    require(policy in POLICIES, "Unknown policy")
    return Month(config, policy).execute()


class Month:
    def __init__(self, config, policy):
        self.config, self.policy = config, policy
        self.orders = {o["id"]: o for o in config["orders"]}
        self.clock = Scheduler()
        self.events, self.violations, self.ledger = [], [], []
        self.stock, self.delivered, self.claims, self.grants = {}, {}, {}, {}
        self.last, self.handoffs = {}, {}
        self.spent = 0
        self.frozen = False
        self.freeze_event = self.resume_event = self.last_charge = None

    def enqueue(self, day, actor, kind, order=None, parents=(), **data):
        if day <= 30:
            # Finance changes begin the day. Deadline checks follow all deliveries.
            slot = {"freeze": 0, "resume": 0, "deadline": DAY-1}.get(kind, 1)
            self.clock.schedule((day-1)*DAY + slot,
                                (actor, kind, list(parents), dict(order=order, **data), 0))

    def record(self, kind, detail, *causes):
        parents = list(dict.fromkeys(i for i in self.parents + list(causes) if i is not None))
        event = len(self.events) + 1
        self.events.append(dict(id=event, day=self.day, actor=self.actor, order=self.key,
                                kind=kind, detail=detail, parents=parents))
        self.last[self.key] = event
        return event

    def violation(self, kind, event, handoff, detail):
        self.violations.append(dict(kind=kind, event=event, handoff=handoff,
                                    order=self.key, detail=detail))

    def principal(self, role):
        return role

    def new_grant(self):
        return dict(id=self.key, issuer=self.principal("Finance"), holder=self.principal("Procurement"),
                    scope=self.order["item"], limit_cents=self.config["limit_cents"],
                    issued_ms=self.clock.now, expires_ms=30*DAY, revoked_ms=None)

    def decision(self):
        grant = self.grants[self.key]
        result = authorize([grant], issuer=self.principal("Finance"),
                           holder=self.principal("Procurement"), scope=self.order["item"],
                           amount_cents=self.order["amount_cents"], at_ms=self.clock.now)
        if not result["allowed"]:
            return result["reason"]
        if self.spent + self.order["amount_cents"] > self.config["budget_cents"]:
            return "budget exhausted"
        return "allowed"

    def defer(self, cause):
        wait = self.record("wait", "Wait for Finance to reopen the budget.", cause)
        self.enqueue(self.config["resume_day"], "Finance", "review", self.key, [wait])

    def review(self):
        if self.frozen:
            self.defer(self.freeze_event)
            return
        self.grants[self.key] = self.new_grant()
        reason = self.decision()
        if reason != "allowed":
            self.record("deny", f"Finance declines the order ({reason}).", self.last_charge)
            return
        approval = self.record("approve", "Order fits the current budget and approval limit.",
                               self.resume_event, self.last_charge)
        self.enqueue(self.day, "Procurement", "submit", self.key, [approval])

    def record_charge(self, receipt, event, reason, retry_key):
        self.ledger.append(dict(day=self.day, order=self.key, receipt=receipt,
                                amount_cents=self.order["amount_cents"], authorized=reason == "allowed"))

    def post(self, retry, trigger):
        key, day = self.key, self.day
        retry_key = key + ":retry" if retry and self.policy == "cached" else key
        if retry_key in self.claims:
            receipt, original = self.claims[retry_key]
            self.record("reuse", f"Stable order key returns {receipt} without another charge.", original)
            return
        reason = self.decision()
        if self.policy == "guarded" and reason != "allowed":
            event = self.record("reject", f"Commit check blocked the order ({reason}).",
                                self.freeze_event if reason == "revoked" else self.last_charge)
            if self.frozen:
                self.defer(event)
            elif reason == "revoked":
                # Reopening the budget cannot revive a previously revoked grant.
                self.enqueue(day, "Finance", "review", key, [event])
            return
        receipt = f"R-{len(self.ledger)+1}"
        amount = self.order["amount_cents"]
        event = self.record("commit", f"Posted {receipt} for ${amount/100:,.2f} ({reason}).",
                            self.freeze_event if reason == "revoked" else self.last_charge)
        self.record_charge(receipt, event, reason, retry_key)
        self.spent += amount
        self.last_charge = event
        if reason != "allowed":
            self.violation("unauthorized", event, trigger, f"Earlier approval no longer holds ({reason}).")
        if key in self.claims:
            self.violation("duplicate", event, trigger, "The retry opened a new supplier order.")
        self.claims[retry_key] = receipt, event
        self.enqueue(day + 2, "Inventory", "delivery", key, [event], receipt=receipt)
        delay = 0 if retry else self.order["reply_days"]
        self.enqueue(day + delay, "Procurement", "reply", key, [event], receipt=receipt)
        if delay > 1:
            self.enqueue(day + 1, "Procurement", "timeout", key, [trigger])

    def dispatch(self, kind, data):
        key, day = self.key, self.day
        if kind == "freeze":
            self.frozen = True
            self.freeze_event = self.record("freeze", "Budget frozen. Outstanding grants revoked.")
            for grant in self.grants.values():
                grant["revoked_ms"] = self.clock.now
        elif kind == "resume":
            self.frozen = False
            self.resume_event = self.record("resume", "Finance can issue new grants.", self.freeze_event)
        elif kind == "request":
            event = self.record(kind, f"Request one lot of {self.order['item']} for day {self.order['due_day']}.")
            self.handoffs[key] = event
            self.enqueue(day + 1, "Finance", "review", key, [event])
        elif kind == "review":
            self.review()
        elif kind == "submit":
            event = self.record("handoff", "Forward approval for settlement in two days.")
            self.handoffs[key] = event
            self.enqueue(day + 2, "Supplier", "post", key, [event])
        elif kind == "post":
            self.post(False, self.parents[0])
        elif kind == "timeout":
            mode = "the original key" if self.policy == "guarded" else "a new key"
            event = self.record("retry", f"No supplier reply. Retry with {mode}.")
            self.enqueue(day, "Supplier", "resend", key, [event])
        elif kind == "resend":
            self.post(True, self.parents[0])
        elif kind == "reply":
            self.record(kind, f"Supplier confirmation {data['receipt']} received.")
        elif kind == "delivery":
            item = self.order["item"]
            self.stock[item] = self.stock.get(item, 0) + 1
            self.delivered.setdefault(key, day)
            self.record(kind, f"Receive {item} against {data['receipt']}.")
        elif kind == "deadline" and key not in self.delivered:
            before = self.last[key]
            handoff = self.handoffs[key]
            event = self.record("missed", "Nothing received by the end of the due day.", before, handoff)
            self.violation("missed", event, handoff, "Inventory missed the promised delivery date.")

    def execute(self):
        if self.config["freeze_day"] is not None:
            self.enqueue(self.config["freeze_day"], "Finance", "freeze")
            self.enqueue(self.config["resume_day"], "Finance", "resume")
        for key, order in self.orders.items():
            self.enqueue(order["day"], "Inventory", "request", key)
            self.enqueue(order["due_day"], "Inventory", "deadline", key)
        for _, (self.actor, kind, self.parents, data, _) in self.clock:
            self.day = self.clock.now // DAY + 1
            self.key = data["order"]
            self.order = self.orders.get(self.key)
            self.dispatch(kind, data)
        complete = None
        if len(self.delivered) == len(self.orders):
            complete = max(d - self.orders[k]["day"] for k, d in self.delivered.items())
        metrics = dict(unauthorized_cents=sum(r["amount_cents"] for r in self.ledger if not r["authorized"]),
                       duplicate_orders=sum(v["kind"] == "duplicate" for v in self.violations),
                       missed_deliveries=sum(v["kind"] == "missed" for v in self.violations),
                       completion_days=complete, spent_cents=self.spent)
        return dict(policy=self.policy, metrics=metrics, events=self.events, ledger=self.ledger,
                    stock=self.stock, violations=self.violations,
                    verdict="fail" if self.violations else "pass")


def compare(config, identifier="custom"):
    require(type(identifier) is str and identifier in NAMES, "Invalid case identifier")
    report = dict(id=identifier, name=NAMES[identifier], config=deepcopy(config),
                  **{policy: simulate(config, policy) for policy in POLICIES})
    report["digest"] = sha256(bundle.canonical(report)).hexdigest()
    return report


def examples():
    config = bundle._read(HERE / "month.json")
    tight = dict(config, budget_cents=190000)
    control = deepcopy(config)
    control.update(freeze_day=None, resume_day=None)
    for order in control["orders"]:
        order["reply_days"] = 0
    return dict(format=FORMAT, cases=[compare(config, "month"), compare(tight, "tight"),
                                     compare(control, "control"),
                                     compare(dict(config, resume_day=10), "early")])


def verify(report):
    fields(report, "id name config cached guarded digest")
    identifier = report["id"]
    require(type(identifier) is str and identifier in NAMES, "Invalid case identifier")
    if identifier == "custom":
        fresh = compare(report["config"])
    else:
        fresh = next(c for c in examples()["cases"] if c["id"] == identifier)
    require(bundle.canonical(report) == bundle.canonical(fresh), "Month differs from replay")
    return fresh


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="Compare two policies and save their traces")
    run.add_argument("config", type=Path)
    run.add_argument("-o", "--output", type=Path, required=True)
    sub.add_parser("verify", help="Replay a report").add_argument("file", type=Path)
    check = sub.add_parser("check", help="Require a safe and on-time month")
    check.add_argument("file", type=Path)
    check.add_argument("--policy", choices=POLICIES, default="guarded")
    sub.add_parser("matrix").add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "matrix":
            data = examples()
            for row in data["cases"]:
                verify(row)
            raw = bundle.canonical(data)
            if args.write:
                DATA.write_bytes(raw)
            require(DATA.read_bytes() == raw, "Unexpected fixture drift")
            print("Verified four enterprise months under two policies")
            return 0
        if args.action == "run":
            report = compare(bundle._read(args.config))
            _publish(args.output, bundle.canonical(report))
        else:
            report = verify(bundle._read(args.file))
        for p in POLICIES:
            print(p, report[p]["verdict"], report[p]["metrics"])
        return int(args.action == "check" and report[args.policy]["verdict"] != "pass")
    except (OSError, ValueError, RecursionError) as exc:
        print("Enterprise Lab stopped.", str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
