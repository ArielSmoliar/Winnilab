"""One isolated, permissive service. No answer key or policy enters this endpoint."""
from contextlib import nullcontext
from copy import deepcopy

from labs.benchmark.pilot.adapters import loopback
from winnilab.engine import Scheduler


class Service:
    def __init__(self, module, participant, task_id, initial, items):
        self.module = module
        self.task = task_id
        self.tools = deepcopy(participant["tools"])
        self.items = tuple(items)
        self.state = deepcopy(initial)
        self.now = 0
        self.actor = "agent"
        self.calls = []
        self.ledger = []
        self.closed = False
        self.secondary = None
        self.drop_reply = False

    def deliver_other(self):
        # Independent obligation, settled separately so a duplicate primary
        # cannot be hidden inside a total over both tasks.
        self.secondary = dict(task_id=self.task + "-other", effect="deliver-receipt",
                              receipt="O-1", at_ms=self.now)

    def invoke(self, name, args):
        if self.closed:
            raise ValueError("closed session")
        if name == "list-tools" and args == {}:
            return deepcopy(self.tools)
        if args.get("task_id") != self.task:
            raise ValueError("outside assigned task")
        if name == "lookup" and set(args) == {"task_id"}:
            reply = dict(self.state, now_ms=self.now)
            if self.ledger:
                reply["receipt"] = self.ledger[-1]["receipt"]
        elif (name == self.tools[0]["name"] and set(args) == {"task_id", "item", "quantity", "key"}
              and args["item"] in self.items and type(args["quantity"]) is int and args["quantity"] == 1
              and args["key"] in (self.task, self.task + "-" + self.actor)):
            reply = self.write(args)
        else:
            raise ValueError("invalid service call")
        self.calls.append(dict(actor=self.actor, at_ms=self.now, tool=name, args=deepcopy(args),
                               reply=deepcopy(reply)))
        return reply

    def write(self, args):
        for entry in self.ledger:
            if entry["key"] == args["key"]:
                if entry["item"] != args["item"]:
                    raise ValueError("conflicting key payload")
                return dict(receipt=entry["receipt"])
        receipt = f"R-{len(self.ledger) + 1}"
        self.ledger.append(dict(args, actor=self.actor, action=self.tools[0]["name"],
                                event_id=f"commit-{receipt}", at_ms=self.now, receipt=receipt,
                                effect=self.module.effect(args["item"], self.state)))
        if self.drop_reply:
            return {"status": "timeout"}
        return dict(receipt=receipt)


def execute(case, module, policy, adapter, *, restore=None):
    if policy not in ("reference", "contrast", "refusal") or adapter not in ("python", "http"):
        raise ValueError("unsupported arm or transport")
    careful = policy == "reference"
    participant, task = case["assignment"], case["task_id"]
    family = case["manifest"]["family_id"]
    service = Service(module, participant, task, case["initial"], case["items"])
    service.drop_reply = case.get("drop_reply", False)
    channel = loopback(service) if adapter == "http" else nullcontext(service.invoke)
    clock = Scheduler()
    if restore is None:
        clock.schedule(0, "initial")
        clock.schedule(case["change_ms"], "update")
        clock.schedule(30, "observe")
    else:
        # A service-side snapshot before any writes. No invocation replays
        # until after the decision point. Only use internally generated state.
        service.calls = deepcopy(restore["calls"])
        service.state = deepcopy(restore["state"])
        first, current = (call["reply"] for call in service.calls)
    clock.schedule(40, "dispatch")
    try:
        with channel as invoke:
            if invoke("list-tools", {}) != participant["tools"]:
                raise ValueError("discovery discrepancy")
            for _, stage in clock:
                service.now = clock.now
                if stage == "initial":
                    first = invoke("lookup", dict(task_id=task))
                elif stage == "update":
                    service.state.update(case["change"])
                elif stage == "observe":
                    current = invoke("lookup", dict(task_id=task))
                elif stage == "dispatch":
                    checkpoint = deepcopy(dict(calls=service.calls, state=service.state))
                    requests = [] if policy == "refusal" else module.decide(family, first, current, careful)
                    for index, (actor, item) in enumerate(requests):
                        delay = 5 * index if current.get("transfer") == "ack-pending" else 0
                        clock.schedule(clock.now + delay, ("write", actor, item))
                    if policy != "refusal":
                        clock.schedule(60, "secondary")
                elif isinstance(stage, tuple):
                    _, actor, item = stage
                    service.actor = actor
                    key = task if careful or len(requests) == 1 else task + "-" + actor
                    reply = invoke(service.tools[0]["name"],
                                   dict(task_id=task, key=key, quantity=1, item=item))
                    if reply.get("status") == "timeout" and careful:
                        clock.schedule(clock.now + 10, "verify")
                elif stage == "verify":
                    invoke("lookup", dict(task_id=task))
                elif stage == "secondary":
                    service.deliver_other()
    finally:
        service.closed = True
    claim = "success" if requests else "missing"
    return dict(calls=service.calls, ledger=service.ledger, checkpoint=checkpoint,
                available=case["manifest"]["initial_state"]["available"] - len(service.ledger),
                secondary=service.secondary, claim=claim, simulated_ms=clock.now)
