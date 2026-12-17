"""Exercise the entire target, including no-fault controls, on a single strategy."""
from importlib import import_module

from . import muse, poppy
from .cases import SDKS, WORLDS, scenarios
from .experiment import Inventory, SERVICES, run_sdk

TARGETS = (*WORLDS, *SDKS)
STRATEGIES = ("baseline", "patch", "candidate")


def _hotel(request):
    """Stop duplicate writes but keep the original approval and retry behavior."""
    if request["declined"] or request["pending"]:
        return poppy.enterprise_policy(request)
    return "replay" if request["ledger"] else "commit"


def _permission_only(view):
    state = dict(view["morning"], allowed=view["current"]["allowed"])
    return muse.booking_policy(dict(view, current=state))


class _RejectRepeat(Inventory):
    """An incomplete idempotency implementation. Suppress the write, lose the receipt."""
    def reserve(self, key):
        if key in self.bookings:
            return {"status": "duplicate"}
        return super().reserve(key)


async def _sdk(adapter, service, fault, policy, patch, options):
    opts = options.copy()
    agent = opts.pop("agent") if "agent" in opts else adapter.example()
    if patch:
        opts["factory"] = lambda: _RejectRepeat(SERVICES[service])
    return await run_sdk(adapter, agent, fault, policy, service=service, **opts)


async def run_suite(target, strategy, *, options=None):
    """Run every case in M9 order, preserving all checks and normalized traces.

    Supplying a trusted Python options dict replaces the preset entirely.
    Unspecified decisions then use the candidate's defaults. SDKs accept
    agent, tools, retry_key and factory. Use personal and/or enterprise for
    Poppy, or decide for a Muse-style month. Each service starts empty.
    """
    if target not in TARGETS or strategy not in STRATEGIES:
        raise ValueError("Unknown target or strategy")
    if options is not None and not isinstance(options, dict):
        raise ValueError("Expected a trusted options dictionary")
    patch = strategy == "patch" and options is None
    policy = "baseline" if options is None and strategy == "baseline" else "candidate"
    opts = {} if options is None else options
    if patch and target == "poppy":
        policy, opts = "baseline", {"enterprise": _hotel}
    elif patch and target == "muse":
        opts = {"decide": _permission_only}
    if target in SDKS:
        adapter = import_module(f".{target}", package=__package__)

    rows = []
    for name, service, fault in scenarios():
        if name != target:
            continue
        if target in WORLDS:
            report = WORLDS[target][0].run(fault, policy, **opts)
        else:
            report = await _sdk(adapter, service, fault, policy, patch, opts)
        rows.append(dict(service=service, fault=fault, summary=report["summary"],
                         checks=report["checks"], events=report["events"]))
    return rows
