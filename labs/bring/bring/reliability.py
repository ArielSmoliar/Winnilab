"""Fork an Agent Connect service at a tool boundary.

The candidate starts at its entry point. Strict replay supplies the original
observations up to the fork, then the restored service handles new calls.
Only trusted configurations can execute code. Verification is data-only.
"""
from copy import deepcopy
from hashlib import sha256

from winnilab import bundle
from winnilab.cli import _difference

from . import connect
from .service import Service

FORMAT = "winnilab.reliability/1"


class _Recording(Service):
    """Capture one service snapshot while dispatch is serialized by Service.invoke."""

    def __init__(self, config, after=None):
        super().__init__(config["fault"], routes=config["tools"])
        self.after = after
        self.prefix = []
        self.snapshot = None

    def _dispatch(self, operation, args):
        index = len(self._events)
        reply = super()._dispatch(operation, args)
        # Keep exact arguments, including separators that may appear in the
        # human-readable request detail. Only Studio adds this field.
        self._events[index]["args"] = args
        if len(self._events) > bundle.MAX_EVENTS:
            self.invalid_request = True
            raise ValueError("A run cannot exceed 10,000 events.")
        if self.after is not None and self.snapshot is None:
            self.prefix.append(dict(operation=operation, args=args, reply=reply.copy()))
            if len(self.prefix) == self.after:
                self.snapshot = deepcopy((self._now, self._attempts, self._events,
                                          self._ledger, self._fired))
        return reply


class _Branch(_Recording):
    def __init__(self, config, parent):
        super().__init__(config)
        self._now, self._attempts, self._events, self._ledger, self._fired = parent.snapshot
        self.replay = parent.prefix
        self.position = 0
        self.mismatch = None

    def _dispatch(self, operation, args):
        if self.position == len(self.replay):
            return super()._dispatch(operation, args)
        saved = self.replay[self.position]
        if operation != saved["operation"] or args != saved["args"]:
            field = "operation" if operation != saved["operation"] else next(
                key for key in ("key", "trip", "seats") if args[key] != saved["args"][key])
            self.mismatch = f"Candidate changed {field} at prefix call {self.position + 1}."
            raise ValueError(self.mismatch)
        self.position += 1
        return saved["reply"].copy()


def _require_same_order(base, candidate):
    for key in ("expected", "fault"):
        if base[key] != candidate[key]:
            raise ValueError(f"Both configurations must have the same {key}.")


def _checkpoint(after):
    if type(after) is not int or not 1 <= after <= bundle.MAX_EVENTS:
        raise ValueError("Choose a positive checkpoint call number.")


def compare(base, candidate, after=2):
    """Run two trusted offline agents and demand a matching fresh candidate run."""
    _checkpoint(after)
    connect.validate(base)
    connect.validate(candidate)
    _require_same_order(base, candidate)
    parent = _Recording(base, after)
    baseline = connect._run_service(deepcopy(base), parent)
    if parent.snapshot is None:
        raise ValueError(f"Checkpoint {after} is past the last baseline call ({len(parent.prefix)}).")

    branch = _Branch(candidate, parent)
    try:
        result = connect._run_service(deepcopy(candidate), branch)
    except Exception as exc:
        if branch.mismatch:
            raise ValueError(branch.mismatch) from exc
        raise
    if branch.mismatch:
        raise ValueError(branch.mismatch)
    if branch.position != after:
        raise ValueError(f"Candidate stopped before the checkpoint at call {after}.")
    fresh = connect._run_service(deepcopy(candidate), _Recording(candidate))
    if path := _difference(result, fresh, "candidate"):
        raise ValueError(f"Checkpoint branch differs from a fresh candidate run at {path}.")
    report = dict(format=FORMAT, baseline=baseline, candidate=result,
                  after=after, prefix=parent.prefix)
    report["digest"] = sha256(bundle.canonical(report)).hexdigest()
    return verify(report)


def _rebuild(report, after):
    config = {k: report[k] for k in ("agent", "model", "tools", "expected", "fault")}
    # Validate data using the same contract without resolving the reported agent.
    connect.validate(dict(config, url_param="endpoint"))
    result = report["result"]
    if type(result["status"]) is not str or (
            result["receipt"] is not None and type(result["receipt"]) is not str):
        raise ValueError("Invalid application result.")
    service = _Recording(config, after)
    events = report["events"]
    if type(events) is not list or len(events) > bundle.MAX_EVENTS:
        raise ValueError("Expected up to 10,000 events per run.")
    for event in events:
        if event["kind"] == "request":
            service.invoke(event["operation"], event["args"])
    if service.snapshot is None:
        raise ValueError("Checkpoint is past the last recorded call.")
    replay = connect.evaluate(config, result, service.report())
    if path := _difference(replay, report, "run"):
        raise ValueError(f"Service replay or application checks differ at {path}.")
    return service.prefix


def verify(report):
    """Recompute both services, checks and prefix. Trusted reruns attest agent behavior."""
    if len(bundle.canonical(report)) > bundle.MAX_BYTES:
        raise ValueError("A comparison cannot exceed 16 MiB.")
    if type(report) is not dict or set(report) != {
            "format", "baseline", "candidate", "after", "prefix", "digest"
    } or report["format"] != FORMAT:
        raise ValueError(f"Expected a {FORMAT} comparison.")
    body = {key: value for key, value in report.items() if key != "digest"}
    if sha256(bundle.canonical(body)).hexdigest() != report["digest"]:
        raise ValueError("Comparison digest mismatch.")
    _checkpoint(report["after"])
    try:
        _require_same_order(report["baseline"], report["candidate"])
        for key in ("baseline", "candidate"):
            prefix = _rebuild(report[key], report["after"])
            if path := _difference(prefix, report["prefix"], "prefix"):
                raise ValueError(f"Checkpoint differs from the {key} run at {path}.")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed comparison evidence.") from exc
    return report
