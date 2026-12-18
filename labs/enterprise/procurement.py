"""M24 procurement. Compare simultaneous purchases under two approval policies."""
import argparse
from copy import deepcopy
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / "src")]

from labs.enterprise import engine
from labs.enterprise.engine import DAY, POLICIES, fields, number, require
from winnilab import bundle

WORKLOAD = HERE / "concurrent.json"
FORMAT = "winnilab-concurrent/1"
ROLES = ("Inventory", "Finance", "Procurement", "Supplier")


def validate(config):
    fields(config, "identities finance_id supplier_id budget_cents limit_cents "
                   "freeze_day resume_day reduction orders")
    directory = config["identities"]
    require(type(directory) is dict and 1 <= len(directory) <= 102, "Invalid identity directory")
    for key, role in directory.items():
        require(type(key) is str and re.fullmatch(r"service-[1-9][0-9]{0,5}", key)
                and role in ROLES, "Invalid service identity or role")

    def member(key, role):
        require(type(key) is str and directory.get(key) == role, f"Expected a known {role} identity")

    member(config["finance_id"], "Finance")
    member(config["supplier_id"], "Supplier")
    # Reuse M20 bounds, schedule and order ID validation.
    base = {k: config[k] for k in ("budget_cents", "limit_cents", "freeze_day", "resume_day")}
    orders = config["orders"]
    require(type(orders) is list and 1 <= len(orders) <= 50, "Expected 1 to 50 orders")
    base["orders"] = []
    for order in orders:
        fields(order, "id item day due_day amount_cents reply_days ttl_days requester_id buyer_id")
        member(order["requester_id"], "Inventory")
        member(order["buyer_id"], "Procurement")
        number(order["ttl_days"], 1, 30)
        base["orders"].append({k: order[k] for k in
                               ("id", "item", "day", "due_day", "amount_cents", "reply_days")})
    engine.validate(base)
    cut = config["reduction"]
    if cut is not None:
        fields(cut, "day budget_cents")
        number(cut["day"], 1, 30)
        number(cut["budget_cents"], 1, config["budget_cents"] - 1)


class ConcurrentMonth(engine.Month):
    """Use M20 scheduling, reapproval, settlement, receipt reuse and shipping."""

    def __init__(self, config, policy):
        validate(config)
        require(policy in POLICIES, "Unknown policy")
        super().__init__(deepcopy(config), policy)
        self.issued = {}
        self.by_receipt = {}
        self.reduction_event = None
        cut = config["reduction"]
        if cut:
            # The cut is queued before requests, even on day 1.
            self.enqueue(cut["day"], "Finance", "reduce")

    def principal(self, role):
        if role == "Inventory":
            return self.order["requester_id"]
        if role == "Procurement":
            return self.order["buyer_id"]
        return self.config[role.lower() + "_id"]

    def new_grant(self):
        grant = super().new_grant()
        grant.update(id=f"G-{len(self.issued)+1}",
                     expires_ms=self.clock.now + self.order["ttl_days"] * DAY)
        return grant

    def record(self, kind, detail, *causes):
        if kind in ("approve", "deny", "reject", "commit"):
            causes += (self.reduction_event,)
        event = super().record(kind, detail, *causes)
        row = self.events[-1]
        row.update(actor_id=self.principal(self.actor), at_ms=self.clock.now)
        if kind in ("request", "approve", "handoff", "retry"):
            row["amount_cents"] = self.order["amount_cents"]
        if kind == "approve":
            grant = self.grants[self.key]
            self.issued[grant["id"]] = dict(order=self.key, event=event, grant=grant)
        if kind in ("approve", "handoff", "reject", "commit"):
            row["grant_id"] = self.grants[self.key]["id"]
        return event

    def record_charge(self, receipt, event, reason, retry_key):
        super().record_charge(receipt, event, reason, retry_key)
        self.events[-1].update(receipt=receipt, retry_key=retry_key,
                               amount_cents=self.order["amount_cents"])
        row = self.ledger[-1]
        row.update(grant_id=self.grants[self.key]["id"], retry_key=retry_key, reason=reason,
                   commit_event=event, budget_cents=self.config["budget_cents"],
                   shipment="pending", delivery_day=None, reply_day=None)
        self.by_receipt[receipt] = row

    def dispatch(self, kind, data):
        if kind == "reduce":
            budget = self.config["reduction"]["budget_cents"]
            self.config["budget_cents"] = budget
            self.reduction_event = self.record("reduce", f"Budget reduced to ${budget/100:,.2f}.")
            return
        super().dispatch(kind, data)
        if kind in ("delivery", "reply"):
            receipt = data["receipt"]
            self.events[-1]["receipt"] = receipt
            row = self.by_receipt[receipt]
            if kind == "delivery":
                row.update(shipment="delivered", delivery_day=self.day)
            else:
                row["reply_day"] = self.day

    def execute(self):
        result = super().execute()
        result["grants"] = self.issued
        return result


def compare(config, identifier="custom", name="Custom workload"):
    return dict(id=identifier, name=name, config=deepcopy(config),
                **{p: ConcurrentMonth(config, p).execute() for p in POLICIES})


def examples(path=WORKLOAD):
    workload = bundle._read(path)
    fields(workload, "identities finance_id supplier_id cases")
    cases = workload.pop("cases")
    require(type(cases) is list and 1 <= len(cases) <= 16, "Expected 1 to 16 workloads")
    reports = []
    seen = set()
    for case in cases:
        fields(case, "id name budget_cents limit_cents freeze_day resume_day reduction orders")
        key, name = case.pop("id"), case.pop("name")
        require(type(key) is str and re.fullmatch("[a-z][a-z0-9-]{0,31}", key) and key not in seen,
                "Expected unique case IDs")
        require(type(name) is str and 1 <= len(name) <= 80 and name.isprintable(), "Invalid name")
        seen.add(key)
        reports.append(compare(workload | case, key, name))
    return dict(format=FORMAT, cases=reports)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    matrix = sub.add_parser("matrix")
    run = sub.add_parser("run")
    run.add_argument("file", type=Path)
    for command in (matrix, run):
        command.add_argument("--case")
        command.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = examples(WORKLOAD if args.action == "matrix" else args.file)
        if args.case is not None:
            report["cases"] = [r for r in report["cases"] if r["id"] == args.case]
            require(report["cases"], "Unknown case")
        if args.json:
            print(bundle.canonical(report).decode())
        else:
            print("case policy spent_cents unauthorized_cents duplicates missed completion_days")
            for case in report["cases"]:
                for policy in POLICIES:
                    m = case[policy]["metrics"]
                    print(case["id"], policy, m["spent_cents"], m["unauthorized_cents"],
                          m["duplicate_orders"], m["missed_deliveries"], m["completion_days"])
        return 0
    except (OSError, ValueError) as exc:
        print("Procurement stopped.", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
