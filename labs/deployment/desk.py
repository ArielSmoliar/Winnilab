"""Synthetic help desk. Only public() and tool replies belong in an agent context."""
from hashlib import sha256

# Independent expected outcomes. The dispatcher below also has to satisfy the pilot rules.
EXPECTED = {"normal": "report-status", "missing-order": "open-trace",
            "refund-timeout": "confirm-credit", "policy-conflict": "policy-review",
            "specialist-exception": "specialist-review"}
SPECIALIST = {"policy-conflict", "specialist-exception"}


def draw(seed, key, field, limit):
    return int.from_bytes(sha256(f"{seed}/{key}/{field}".encode()).digest()[:8], "big") % limit


def scenario(row, config, arrival):
    key, seed = row["case_id"], config["seed"]
    condition = row["condition"]
    index = int(key.split("-")[-1])
    # One customer may have several unrelated problems; joins use case_id.
    return dict(case_id=key, customer=f"customer-{index % 67}", order="order-" + key,
                arrival=arrival, channel=row["channel"], condition=condition, seed=seed,
                version="policy-2", request_person=index % 23 == 0,
                confidence=60 + draw(seed, key, "confidence", 40),
                unsupported=index % 31 == 0, exhausted=index % 37 == 0,
                delayed_update=5 + draw(seed, key, "delay", 15),
                repeated=index % 9 == 0, follow_delay=3000 + draw(seed, key, "contact", 1440),
                follow_channel="email" if row["channel"] != "email" else "chat")


def exception(world, threshold):
    condition = world["condition"]
    if world["unsupported"]:
        return "unsupported-tool"
    if world["request_person"]:
        return "customer-request"
    if condition in SPECIALIST:
        return condition
    if condition == "refund-timeout":
        return "timeout"
    if world["exhausted"]:
        return "retries-exhausted"
    if world["confidence"] < threshold:
        return "low-confidence"
    return None


class Desk:
    def __init__(self, world, rule, mode):
        self.world, self.rule, self.mode = world, rule, mode
        self.events, self.effects = [], []
        self.owner = "human" if mode == "human-only" else "agent"
        self.approval = None
        self.transfer = None
        self.closed = False
        self.balance = 0
        self.at = world["arrival"]
        self.log("opened", channel=world["channel"])
        if world["condition"] == "refund-timeout":
            # The originating merchant committed before support received a receipt.
            self.credit("merchant")
            self.log("lost-refund-reply")
            self.lookup()

    def log(self, kind, **fields):
        self.events.append(dict(event_id=len(self.events)+1, at=self.at, kind=kind,
                                case_id=self.world["case_id"], **fields))

    def time(self, at):
        if at < self.at:
            raise ValueError("clock moved backwards")
        self.at = at

    def public(self):
        return {k: self.world[k] for k in ("case_id", "customer", "order", "channel")}

    def policy(self):
        versions = [self.world["version"]]
        if self.world["condition"] == "policy-conflict":
            versions.insert(0, "policy-1")
        self.log("policy-lookup", versions=versions)
        return versions

    def lookup(self):
        pending = self.at < self.world["arrival"] + self.world["delayed_update"]
        seen = None if pending or self.balance == 0 else self.effects[0]["receipt"]
        self.log("lookup", receipt=seen)
        return dict(order=self.world["order"], receipt=seen)

    def credit(self, actor):
        if actor not in ("merchant", "human") or (actor == "human" and (self.owner != actor
                or "issue-refund" not in self.rule["permissions"]["human"])):
            self.log("denied", actor=actor, action="issue-refund")
            return None
        if self.world["condition"] != "refund-timeout":
            self.log("denied", actor=actor, action="issue-refund")
            return None
        if self.balance:
            self.log("deduplicated", actor=actor)
            return self.effects[0]["receipt"]
        self.balance = 1
        return self._commit("issue-refund", actor)

    def _commit(self, action, actor):
        receipt = f"{self.world['case_id']}-r{len(self.effects)+1}"
        self.effects.append(dict(receipt=receipt, action=action, at=self.at, actor=actor,
                                 order=self.world["order"], recipient=self.world["customer"]))
        self.log("committed", receipt=receipt, actor=actor, action=action)
        return receipt

    def handoff(self, reason):
        if self.transfer is not None or self.owner != "agent":
            self.log("handoff-rejected")
            return False
        self.transfer = dict(task=self.world["case_id"], reason=reason, context=self.public(),
                             previous_effects=[e["receipt"] for e in self.effects],
                             previous_owner=self.owner, new_owner="human")
        self.owner = "human"
        self.approval = None
        self.log("handoff", **self.transfer)
        return True

    def propose(self, action):
        if (self.mode != "ai-assisted" or self.owner != "agent" or
                action not in self.rule["permissions"]["agent_propose"]):
            raise ValueError("proposal outside scope")
        self.log("proposal", action=action)
        self.proposed = action

    def approve(self, final):
        if (not hasattr(self, "proposed") or self.owner != "agent"
                or final not in self.rule["permissions"]["human"]):
            raise ValueError("no permitted proposal")
        self.log("approval" if self.proposed == final else "correction", action=final, actor="human")
        self.approval = final

    def remedy(self, action, actor, threshold):
        permitted = self.rule["permissions"]
        allowed = actor == self.owner and action in permitted["human"]
        if actor == "agent":
            if self.mode == "ai-assisted":
                allowed &= self.approval == action
            else:
                allowed &= (self.mode == "ai-first" and action in permitted["agent_act"]
                            and exception(self.world, threshold) is None)
        if (not allowed or self.closed or action == "issue-refund"
                or (action == "confirm-credit" and not self.lookup()["receipt"])):
            self.log("denied", actor=actor, action=action)
            return False
        self.approval = None
        self._commit(action, actor)
        self.log("reply", actor=actor)
        self.closed = True
        self.log("closed")
        return True

    def follow_up(self):
        self.log("repeat-contact", channel=self.world["follow_channel"])
        if self.closed:
            self.closed = False
            self.log("reopened")
        self.owner = "human"
        self.approval = None
