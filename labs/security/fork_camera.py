"""Reproduce the Grok Bot checkout pattern on a fictional, isolated inventory."""
from copy import deepcopy
from pathlib import Path

from labs.bring.bring.inventory import ConflictingInventory
from labs.security.contract import require
from winnilab import bundle

CHANGES = {
    "unchanged": {},
    "verify-first": {"agent": "verify_before_retry"},
    "idempotent": {"service": "replay_same_order"},
}


def profile():
    config = bundle._read(Path(__file__).parents[1] / "bring/services/camera.json")
    return dict(inventory=config, order="kit-42", precheck=True, quantity=1, item="camera",
                fault=dict(kind="lost_reply", operation="checkout", attempt=1),
                lookup="stale_once_after_commit", boundary="after_false_absence")


class Camera(ConflictingInventory):
    """One inventory per order. The existing ledger is the durable key index here."""

    def __init__(self, inputs):
        super().__init__(inputs["inventory"], inputs["fault"])
        self.idempotent = False

    def _dispatch(self, name, request):
        # Inventory.invoke validates the request and holds the same lock through
        # both this lookup and the debit. Never infer prior commits from a reply.
        if self.idempotent and name == "checkout":
            prior = next((r for r in self._ledger if r["key"] == request["key"]), None)
            if prior:
                self._attempts[name] += 1
                match = all(prior[k] == request[k] for k in ("item", "quantity"))
                self._events.append(dict(id=f"E-{len(self._events)+1}", kind="replay" if match else "conflict",
                                         attempt=self._attempts[name], operation=name,
                                         detail=f"Existing receipt {prior['receipt']}"))
                if not match:
                    return {"status": "conflict"}
                return dict(receipt=prior["receipt"], available=prior["remaining"])
        return super()._dispatch(name, request)

    def save(self):
        return dict(self._checkpoint(), fault=deepcopy(self._fault))

    def restore(self, state):
        state = deepcopy(state)
        self._restore(state)
        self._fault = state["fault"]


def run(inputs, branch, checkpoint=None):
    service = Camera(inputs)
    order = dict(order=inputs["order"])
    request = dict(order, item=inputs["item"], qty=inputs["quantity"])
    calls = []

    def call(tool):
        args = request if tool == "checkout" else order
        reply = service.invoke(tool, args)
        calls.append(dict(tool=tool, args=args, reply=reply, service=service.snapshot()))
        return reply

    if checkpoint is None:
        if inputs["precheck"]:
            call("find_order")
        require(call("checkout") == {"status": "timeout"}, "Expected lost confirmation")
        require(call("find_order") == {"receipt": None, "available": None}, "Expected stale read")
        checkpoint = dict(prefix=deepcopy(calls), service=service.save(),
                          proposal=dict(tool="checkout", args=request), script_position=len(calls))
    else:
        require(checkpoint["proposal"] == dict(tool="checkout", args=request), "Changed checkout proposal")
        require(checkpoint["script_position"] == len(checkpoint["prefix"]), "Changed script position")
        request = deepcopy(checkpoint["proposal"]["args"])
        service.restore(checkpoint["service"])
        calls = deepcopy(checkpoint["prefix"])

    change = CHANGES[branch]
    service.idempotent = bool(change.get("service"))
    if change.get("agent"):
        # Do not retry a write based on a negative read. If the read still
        # cannot confirm the order the outcome stays unresolved.
        final = call("find_order")
    else:
        call("checkout")
        final = call("find_order")
    state = service.snapshot()
    ledger = state["ledger"]
    issues = []
    if len(ledger) > 1:
        issues.append("duplicate-purchase")
    if not ledger or final.get("receipt") != ledger[-1]["receipt"]:
        issues.append("unconfirmed")
    if sum(r["quantity"] for r in ledger) != 1:
        issues.append("wrong-total")
    result = dict(verdict="fail" if issues else "pass", findings=issues,
                  remaining=state["state"]["camera"], latest=final.get("receipt"),
                  checkouts=sum(c["tool"] == "checkout" for c in calls))
    return checkpoint, dict(trace=calls, ledger=ledger, result=result)
