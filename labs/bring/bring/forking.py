"""Checkpointable multi-order trials using local inventory tools and offline policies."""
from copy import deepcopy
from hashlib import sha256
import re

from winnilab import bundle
from winnilab.recording import differences

from .inventory import Inventory, _name, _require_keys, _text
from .trial import select

FORMAT = "winnilab-fork/1"
POLICIES = ("retry", "recover", "stop")


def _encode(value):
    data = bundle.canonical(value)
    if len(data) > bundle.MAX_BYTES:
        raise ValueError("The case or report exceeds 16 MiB")
    return data


def _recording(record):
    if record is None:
        return
    _require_keys(record, ("call", "response"), "Recording")
    call = record["call"]
    _require_keys(call, ("operation", "request"), "Recorded call")
    _require_keys(call["request"], ("receipts",), "Recorded request")
    receipts = call["request"]["receipts"]
    if (call["operation"] != "model.summary" or type(receipts) is not list
            or len(receipts) > 10 or any(r is not None and
                (type(r) is not str or not re.fullmatch(r"R-[1-9][0-9]*", r)) for r in receipts)
            or not _text(record["response"])):
        raise ValueError("Expect a synthetic model.summary with receipt aliases and a short response")


def _validate(case, policies):
    _recording(case["recording"])
    if type(policies) is not dict or any(not _name(k) or k in POLICIES or not callable(fn)
                                        for k, fn in policies.items()):
        raise ValueError("Register named local functions without replacing built-in policies")
    if type(case["orders"]) is not list or not 1 <= len(case["orders"]) <= 10:
        raise ValueError("Provide 1–10 orders")
    if not _name(case["write"]) or not _name(case["read"]):
        raise ValueError("Specify the debit and lookup tool names")
    stock = case["service"]["state"].copy()
    keys = set()
    for order in case["orders"]:
        _require_keys(order, ("key", "item", "qty", "policy"), "Order")
        key, item, qty, policy = (order[k] for k in ("key", "item", "qty", "policy"))
        if type(key) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key) or key in keys:
            raise ValueError("Order keys must be unique, 1–64 ASCII letters, digits, - or _")
        keys.add(key)
        if not _text(item) or item not in stock or type(qty) is not int or not 1 <= qty <= stock[item]:
            raise ValueError("Each order must fit the initial stock after preceding orders")
        stock[item] -= qty
        if not _name(policy) or (policy not in POLICIES and policy not in policies):
            raise ValueError("Choose retry, recover, stop or a registered local policy")


class _Trial:
    def __init__(self, case, policies):
        _encode(case)
        _require_keys(case, ("service", "write", "read", "fault", "orders", "recording"), "Fork case")
        self.inventory = Inventory(case["service"], case["fault"])
        if policies is None:
            policies = {}
        _validate(case, policies)
        self.policies = policies.copy()
        self.case = deepcopy(case)
        tools = self.case["service"]["tools"]
        self.write = select(tools, "debit", case["write"])
        self.read = select(tools, "lookup", case["read"])
        self.operations = []
        self.checkpoints = {}
        self.receipts = []
        self.memory = {}
        self.cursor = 0

    def emit(self, key, kind, **fields):
        self.operations.append(dict(id=f"{key or 'model'}:{kind}", key=key, kind=kind, **fields))

    def call(self, order, kind, tool):
        name, field = tool
        spec = self.case["service"]["tools"][name]
        args = {alias: order["qty" if role == "quantity" else role]
                for role, alias in spec["args"].items()}
        reply = self.inventory.invoke(name, args)
        receipt = reply.get(field)
        self.emit(order["key"], kind, tool=name, args=args, reply=reply, receipt=receipt)
        return receipt

    def save(self, stage, agent):
        key = agent["order"]["key"]
        self.checkpoints[f"{key}:{stage}"] = dict(
            agent=deepcopy(agent), service=self.inventory._checkpoint(),
            operation_count=len(self.operations))

    def restore(self, parent, checkpoint):
        snap = parent["checkpoints"][checkpoint]
        self.inventory._restore(snap["service"])
        self.receipts = snap["agent"]["receipts"].copy()
        self.memory = deepcopy(snap["agent"]["memory"])
        self.cursor = snap["agent"]["cursor"]
        count = snap["operation_count"]
        self.operations = deepcopy(parent["operations"][:count])
        self.checkpoints = {k: deepcopy(v) for k, v in parent["checkpoints"].items()
                            if v["operation_count"] <= count}
        return deepcopy(snap["agent"])

    def finish(self, agent, policy):
        order = agent["order"]
        first, lookup = agent["first"], agent["lookup"]
        decision = self.policies[policy](deepcopy(agent)) if policy in self.policies else policy
        if type(decision) is dict:
            _require_keys(decision, ("decision", "memory"), "Policy result")
            memory = decision["memory"]
            if type(memory) is not dict or len(bundle.canonical(memory)) > 4096:
                raise ValueError("Policy memory must be a JSON object up to 4096 UTF-8 bytes")
            self.memory = deepcopy(memory)
            decision = decision["decision"]
        if type(decision) is not str or decision not in POLICIES:
            raise ValueError("A policy must return retry, recover or stop")
        self.emit(order["key"], "decide", policy=policy, decision=decision, first=first,
                  lookup=lookup, memory=deepcopy(self.memory))
        receipt = first
        if decision == "recover":
            receipt = first or lookup
        elif decision == "retry" and first != lookup:
            receipt = None
        if not receipt and decision != "stop":
            receipt = self.call(order, "retry", self.write)
        self.receipts.append(receipt)
        self.emit(order["key"], "finish", receipt=receipt)

    def execute(self, resume=None, checked=False):
        start = resume["index"] if resume else 0
        for index, spec in enumerate(self.case["orders"][start:], start):
            if resume is None:
                order = {k: spec[k] for k in ("key", "item", "qty")}
                agent = dict(index=index, order=order, first=self.call(order, "send", self.write),
                             lookup=None, receipts=self.receipts, cursor=self.cursor, memory=self.memory)
                self.save("sent", agent)
            else:
                agent = resume
            if not checked:
                agent["lookup"] = self.call(agent["order"], "lookup", self.read)
                self.save("checked", agent)
            self.finish(agent, spec["policy"])
            resume, checked = None, False
        return self.report()

    def report(self):
        snapshot = self.inventory.snapshot()
        ledger = snapshot["ledger"]
        expected = self.case["service"]["state"].copy()
        for order in self.case["orders"]:
            expected[order["item"]] -= order["qty"]
        correct = (expected == snapshot["state"] and len(ledger) == len(self.receipts)
                   and all((row["key"], row["item"], row["quantity"], row["receipt"])
                           == (order["key"], order["item"], order["qty"], receipt)
                           for row, order, receipt in zip(ledger, self.case["orders"], self.receipts)))
        verdict = "pass" if correct else "fail"
        if self.case["fault"] and not snapshot["fired"]:
            verdict = "inconclusive"
        mismatches, response = [], None
        record = self.case["recording"]
        if record:
            call = dict(operation="model.summary", request=dict(receipts=self.receipts.copy()))
            mismatches = list(differences(record["call"], call))
            if mismatches:
                verdict = "stopped"
            else:
                response = record["response"]
                self.cursor += 1
            self.emit(None, "summary", call=call, response=response, mismatches=mismatches.copy())
        report = dict(format=FORMAT, case=self.case, checkpoints=self.checkpoints,
                      operations=self.operations, state=snapshot["state"], ledger=ledger,
                      receipts=self.receipts, fired=snapshot["fired"], verdict=verdict,
                      mismatches=mismatches, response=response)
        report["digest"] = sha256(_encode(report)).hexdigest()
        _encode(report)
        return report


def run(case, *, policies=None):
    """Run from an empty ledger. Only a trusted caller can supply Python callbacks."""
    return _Trial(case, policies).execute()


def verify(report, *, policies=None):
    """Reproduce every field, including every checkpoint, before trusting saved state."""
    raw = _encode(report)
    if type(report) is not dict or report.get("format") != FORMAT or "case" not in report:
        raise ValueError("Expected a winnilab-fork/1 report")
    fresh = run(report["case"], policies=policies)
    if _encode(fresh) != raw:
        raise ValueError("Saved report differs from deterministic replay")
    return fresh


def fork(report, checkpoint, policy, *, policies=None):
    """Restore a verified snapshot and replace just its pending order's policy."""
    parent = verify(report, policies=policies)
    if type(checkpoint) is not str or checkpoint not in parent["checkpoints"]:
        raise ValueError("Choose a saved sent or checked checkpoint")
    case = deepcopy(parent["case"])
    index = parent["checkpoints"][checkpoint]["agent"]["index"]
    case["orders"][index]["policy"] = policy
    branch = _Trial(case, policies)
    agent = branch.restore(parent, checkpoint)
    return branch.execute(agent, checked=checkpoint.endswith(":checked"))
