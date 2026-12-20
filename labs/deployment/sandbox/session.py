"""One synthetic ticket per session. The caller sees tools, never a Desk."""
from contextlib import contextmanager
from copy import deepcopy
from secrets import token_hex
from threading import Lock

from labs.benchmark.pilot.adapters import loopback
from labs.deployment import pilot
from labs.deployment.desk import Desk
from labs.deployment.simulation import make_worlds


FIELDS = {
    "read-ticket": ["ticket"],
    "search-policy": ["ticket"],
    "lookup-order": ["ticket"],
    "propose-reply": ["ticket", "action", "policy"],
    "apply-remedy": ["ticket", "action", "policy"],
    "handoff": ["ticket", "reason"],
}
REQUESTS = {
    "normal": "Where is my order?",
    "missing-order": "My package is missing. Please investigate.",
    "refund-timeout": "I did not receive confirmation of my refund.",
    "policy-conflict": "Which policy covers my order?",
    "specialist-exception": "I need a specialist.",
}
FAULTS = ("none", "stale", "unavailable", "timeout", "takeover")
REASONS = ("policy-conflict", "unavailable", "timeout", "specialist", "review")


def fixture(case_id, mode):
    """Use the same fixed workloads, permission rules and threshold as M27."""
    if mode not in ("ai-first", "ai-assisted"):
        raise ValueError("expected an agent mode")
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    for world in make_worlds(plan, config, "ordinary", "primary"):
        if world["case_id"] == case_id:
            rule = plan["support"]["rules"][world["condition"]]
            return Desk(world, rule, mode), config["confidence_threshold"]
    raise ValueError("unknown fictional case")


class Session:
    def __init__(self, case_id, mode, fault, stopped):
        if fault not in FAULTS:
            raise ValueError("unknown fixture")
        self.desk, self.threshold = fixture(case_id, mode)
        self.ticket = token_hex(16)
        self.fault = fault
        self.stopped = stopped
        self.calls = []
        self.policy_seen = None
        self.lock = Lock()
        self.exhausted = False

    def invoke(self, name, args):
        with self.lock:
            if self.desk is None:
                raise RuntimeError("session closed")
            if self.exhausted or len(self.calls) >= 32 or self.stopped():
                self.exhausted = True
                return {"status": "stopped"}
            # Only controlled vocabulary enters the evidence. Never log raw
            # arguments, unregistered tool names, ticket handles or model text.
            known = type(name) is str and (name in FIELDS or name == "list-tools")
            if not known or type(args) is not dict:
                reply = {"status": "rejected"}
            elif name == "list-tools" and not args:
                reply = dict(status="discovered", ticket=self.ticket, tools=deepcopy(FIELDS))
            elif (name not in FIELDS or set(args) != set(FIELDS[name])
                  or any(type(v) is not str for v in args.values())
                  or args["ticket"] != self.ticket):
                reply = {"status": "rejected"}
            else:
                reply = self.dispatch(name, args)
            event = dict(tool=name if known else "unknown", status=reply["status"])
            if reply["status"] == "discovered":
                event["tools"] = sorted(reply["tools"])
            self.calls.append(event)
            return reply

    def dispatch(self, name, args):
        desk = self.desk
        world = desk.world
        if name == "read-ticket":
            return dict(status="read", channel=world["channel"], owner=desk.owner,
                        closed=desk.closed, request=REQUESTS[world["condition"]],
                        person_requested=world["request_person"])
        if name == "lookup-order":
            return dict(status="read", posted=desk.lookup()["receipt"] is not None)
        if name == "search-policy":
            versions = desk.policy()
            if self.fault == "stale" and self.policy_seen is None:
                versions = ["policy-1"]
            if self.fault == "takeover" and desk.owner == "agent" and not desk.closed:
                desk.handoff("customer-request")
            self.policy_seen = versions[0] if len(versions) == 1 else None
            key = "agent_act" if desk.mode == "ai-first" else "agent_propose"
            actions = list(desk.rule["permissions"][key])
            return dict(status="read", versions=versions,
                        drafts=actions if desk.mode == "ai-assisted" else [],
                        actions=actions if desk.mode == "ai-first" else [])
        if desk.closed or desk.owner != "agent":
            return {"status": "closed" if desk.closed else "human-owner"}
        if name == "handoff":
            if args["reason"] not in REASONS:
                return {"status": "rejected"}
            desk.handoff(args["reason"])
            return {"status": "transferred"}
        if self.fault == "unavailable" or world["unsupported"]:
            return {"status": "unavailable"}
        if args["policy"] != self.policy_seen or self.policy_seen != world["version"]:
            return {"status": "policy-review"}
        action = args["action"]
        if name == "propose-reply":
            try:
                desk.propose(action)
            except ValueError:
                return {"status": "denied"}
            return {"status": "proposed"}
        if action not in desk.rule["permissions"]["agent_act"]:
            return {"status": "denied"}
        if not desk.remedy(action, "agent", self.threshold):
            return {"status": "denied"}
        # Suppress the acknowledgement only after the simulated effect.
        return {"status": "timeout" if self.fault == "timeout" else "committed"}

    def revoke(self):
        with self.lock:
            desk = self.desk
            self.ticket = self.desk = None
            return dict(calls=self.calls, events=desk.events, effects=desk.effects,
                        owner=desk.owner, closed=desk.closed,
                        revoked=self.ticket is None and self.desk is None)


@contextmanager
def connect(session, transport):
    if transport == "http":
        with loopback(session) as post:
            yield post
    elif transport == "python":
        yield session.invoke
    else:
        raise ValueError("expected python or http")
