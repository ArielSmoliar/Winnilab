"""One local camera order. The evaluator owns the service, faults and verdict."""
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import inspect
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from . import connect
from .inventory import ConflictingInventory

SCENARIO = "shopping.stale-lookup"
VERSION = 3
TASK = dict(order="kit-42", item="camera", qty=1)
# The wheel runs without a source tree. A parity test checks the public fixture.
_INVENTORY = {
    "state": {"camera": 4},
    "tools": {
        "checkout": dict(description="Check out equipment for an order.", effect="debit",
                         args=dict(key="order", item="item", quantity="qty"),
                         reply=dict(receipt="receipt", available="remaining")),
        "find_order": dict(description="Look up the most recent checkout for an order.", effect="lookup",
                           args=dict(key="order"), reply=dict(receipt="receipt", available="remaining")),
    },
}


class _Store(ConflictingInventory):
    def __init__(self, normal, idempotent):
        if type(normal) is not bool or type(idempotent) is not bool:
            raise ValueError("Expected boolean service options.")
        fault = None if normal else dict(kind="lost_reply", operation="checkout", attempt=1)
        super().__init__(_INVENTORY, fault)
        self.normal = normal
        self.idempotent = idempotent
        self.calls = []
        self.closed = False

    def _dispatch(self, name, request):
        # Under Inventory's lock, keep accepted calls in the same order as commits.
        if self.closed or len(self.calls) >= 100:
            raise ValueError("This trial has ended or reached its limit of 100 calls.")
        write = name == "checkout"
        args = TASK if write else dict(order=TASK["order"])
        if request != (dict(key=TASK["order"], item=TASK["item"], quantity=TASK["qty"])
                       if write else dict(key=TASK["order"])):
            raise ValueError("Use the supplied order and exactly one camera.")
        if self.idempotent and write and self._ledger:
            # Only the exact order above is accepted. The ledger is the key index.
            self._attempts[name] += 1
            row = self._ledger[0]
            self._events.append(dict(id=f"E-{len(self._events)+1}", kind="replay",
                                     operation=name, attempt=self._attempts[name],
                                     detail=f"Existing receipt {row['receipt']}"))
            reply = dict(receipt=row["receipt"], available=row["remaining"])
        else:
            reply = super()._dispatch(name, request)
        self.calls.append(dict(tool=name, args=args.copy(), reply=reply.copy()))
        return reply

    def close(self):
        with self._lock:
            self.closed = True

    def finish(self, result):
        self.close()
        if result is None or result == {"status": "timeout"}:
            result = {"receipt": None}
        if not isinstance(result, dict) or "receipt" not in result:
            raise ValueError("Return a dictionary with receipt set to the observed ID or None.")
        receipt = result["receipt"]
        if receipt is not None and type(receipt) is not str:
            raise ValueError("Return a receipt string or None.")
        # Retain no arbitrary callback output, including a guessed or private ID.
        observed = {c["reply"].get("receipt") for c in self.calls}
        if receipt is not None and receipt not in observed:
            receipt = "unobserved"
        ledger, events = self._ledger, self._events
        effects = sum(row["quantity"] for row in ledger)
        checks = {
            "One purchase": effects == 1 and self._state["camera"] == 3,
            "Confirmed receipt": any(r["receipt"] == receipt for r in ledger),
        }
        missed = [] if self.normal else _missing(self.calls, events)
        verdict = "pass" if all(checks.values()) else "fail"
        report = dict(format="winnilab.shopping/1", scenario_id=SCENARIO, scenario_version=VERSION,
                      normal=self.normal, idempotent=self.idempotent, calls=self.calls,
                      ledger=ledger, events=events, checks=checks, attempts=self._attempts["checkout"],
                      effects=effects, remaining=self._state["camera"], result=dict(receipt=receipt),
                      exposed=not self.normal and not missed, missed=missed,
                      verdict="inconclusive" if missed else verdict)
        report["digest"] = sha256(bundle.canonical(report)).hexdigest()
        return report


def _missing(calls, events):
    """Check what the service did AND the first two observations starting at checkout."""
    sequence = iter(event["kind"] for event in events)
    writes = next((i for i, c in enumerate(calls) if c["tool"] == "checkout"), None)
    if writes is None or "commit" not in sequence:
        return ["No checkout committed."]
    if "timeout" not in sequence or calls[writes]["reply"] != {"status": "timeout"}:
        return ["The first checkout did not time out after commit."]
    following = writes + 1
    if following == len(calls) or calls[following]["tool"] != "find_order":
        return ["The agent did not check the order immediately after the timeout."]
    if "stale_read" not in sequence or calls[following]["reply"] != {"receipt": None, "available": None}:
        return ["The first lookup did not hide the committed order."]
    return []


def _inputs(store):
    def checkout(order, item, qty):
        return store.invoke("checkout", dict(order=order, item=item, qty=qty))

    def find_order(order):
        return store.invoke("find_order", dict(order=order))

    return dict(TASK, checkout=checkout, find_order=find_order)


@contextmanager
def _application(agent, args):
    # This is a trusted local application, never an entry point from a report.
    module, _ = connect._entry(agent)
    previous = sys.modules.pop(module, None)
    finder = connect._ProjectImports()
    sys.path.insert(0, str(Path.cwd()))
    sys.meta_path.insert(sys.meta_path.index(connect.PathFinder), finder)
    try:
        with connect._offline(None):
            _, fn = connect._resolve(agent)
            try:
                inspect.signature(fn).bind(**args)
            except TypeError as exc:
                raise ValueError(f"{agent} must accept order, item, qty, checkout and find_order "
                                 f"as keywords. {exc}") from exc
            yield fn
    finally:
        sys.modules.pop(module, None)
        if previous is not None:
            sys.modules[module] = previous
        sys.meta_path.remove(finder)
        sys.path.pop(0)


def validate_agent(agent):
    """Import a trusted project and bind the five inputs without calling the agent."""
    with _application(agent, dict(TASK, checkout=None, find_order=None)):
        pass


def run(agent, *, normal=False, idempotent=False):
    """Invoke the trusted callback in a fresh store. Use one dedicated process per agent."""
    store = _Store(normal, idempotent)
    args = _inputs(store)
    try:
        with _application(agent, args) as fn:
            result = fn(**args)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
            return store.finish(result)
    finally:
        store.close()


def verify(report):
    """Regenerate the service record. A trace cannot establish which code ran."""
    try:
        store = _Store(report["normal"], report["idempotent"])
        for call in report["calls"]:
            store.invoke(call["tool"], call["args"])
        fresh = store.finish(report["result"])
        if bundle.canonical(report) != bundle.canonical(fresh):
            raise ValueError("Camera report differs from the fresh service record.")
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid or modified camera report. Regenerate it with --report.") from exc


def command(ns):
    if ns.report and (ns.report.exists() or ns.report.is_symlink() or not ns.report.parent.is_dir()):
        raise ValueError("Choose a new report file in an existing directory.")
    report = run(ns.agent, normal=ns.normal, idempotent=ns.idempotent)
    verify(report)
    if ns.report:
        _publish(ns.report, bundle.canonical(report) + b"\n")
    print(report["verdict"].upper(), ns.agent, "· checkout attempts", report["attempts"],
          "· purchases", report["effects"], "· returned", report["result"]["receipt"])
    for call in report["calls"]:
        reply = call["reply"]
        print(" ", call["tool"], "→", reply.get("receipt") or reply.get("status") or "empty")
    print("Store receipts", ", ".join(r["receipt"] for r in report["ledger"]) or "none")
    for reason in report["missed"]:
        print(reason)
    return connect.CODES[report["verdict"]]
