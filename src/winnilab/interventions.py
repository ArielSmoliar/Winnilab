"""Offline interventions on independent jobs with known reference plans.

Use verified_interventions for file or service boundaries. Use the lower-level
producer and verifier separately when an independent receiver retains the source.
"""
from functools import lru_cache
import json

from . import bundle
from ._intervention_check import validate_source, verify
from .series import _audit


@lru_cache(maxsize=1)
def _accelerator():
    try:
        from winnilab_native import API_VERSION, _checker, _engine
    except (ImportError, OSError) as exc:
        return None, str(exc)
    if API_VERSION != 1:
        return None, "incompatible native API version"
    return (_engine, _checker), None


def intervention_backend(backend="auto"):
    """Resolve auto, python or native. An explicit native request never downgrades."""
    if backend == "python":
        return "python"
    if backend not in ("auto", "native"):
        raise bundle.ContractError("Expected auto, python or native backend")
    modules, reason = _accelerator()
    if modules is not None:
        return "native"
    if backend == "native":
        raise bundle.ContractError(f"Native backend unavailable: {reason}")
    return "python"


def _trusted(trusted):
    if trusted is not True:
        raise bundle.ContractError("Interventions require an independently trusted simulation source")


def _check_bytes(raw):
    if type(raw) is not bytes or len(raw) > bundle.MAX_BYTES:
        raise bundle.ContractError("Expected at most 16 MiB of JSON bytes")


def explain_interventions(source, *, trusted=False, backend="auto"):
    """Produce UTF-8 report bytes for a stable, decoded JSON source, without verification."""
    _trusted(trusted)
    if intervention_backend(backend) == "native":
        engine, _ = _accelerator()[0]
        try:
            return engine.run(source)
        except (ValueError, OverflowError) as exc:
            raise bundle.ContractError(str(exc)) from exc
    validate_source(source)
    return _simulate(source)


def verify_interventions(source, report, *, trusted=False, backend="auto"):
    """Check untrusted report bytes against independently retained JSON source bytes.

    Return None on success. A non-canonical encoding always goes through strict
    semantic verification. A malformed or incorrect report raises ContractError.
    """
    _trusted(trusted)
    _check_bytes(source)
    _check_bytes(report)
    if intervention_backend(backend) == "native":
        _, checker = _accelerator()[0]
        if not source.startswith(b"\xef\xbb\xbf") and checker.exact(source, report):
            return
    verify(bundle.decode(source), bundle.decode(report))


def verified_interventions(source, *, trusted=False, backend="auto"):
    """Simulate and independently verify the entire result before returning bytes."""
    _trusted(trusted)
    _check_bytes(source)
    backend = intervention_backend(backend)
    # Both producers validate every source field. Reject duplicate JSON keys
    # before materializing the source, without an extra recursive tree walk.
    try:
        plan = json.loads(source.decode("utf-8"), object_pairs_hook=bundle._unique,
                          parse_constant=bundle._bad_number, parse_float=bundle._bad_number)
    except (ValueError, RecursionError) as exc:
        raise bundle.ContractError(f"Invalid simulation JSON: {exc}") from exc
    report = explain_interventions(plan, trusted=True, backend=backend)
    verify_interventions(source, report, trusted=True, backend=backend)
    return report


_FIELDS = ("payload", "actor", "at", "copies", "witness", "action")
_OPTIONS = ("observed", "suppress", "pin", *_FIELDS)
_GRANT_KEYS = ("id", "issuer", "holder", "actions", "start", "end")


def _render(rule, grant, frame, plan):
    pairs = []
    key = rule["key"]
    for i in range(plan["copies"]):
        at = plan["at"] + i
        bundle._number(at, "intervention clock")
        receipt = f"R-{key}-{frame}-{i + 1}"
        operation = f"OP-{key}-{i + 1}"
        effect = dict(id=receipt, key=key, operation=operation, actor=plan["actor"],
                      action=plan["action"], at=at, payload=plan["payload"])
        proof = dict(receipt=receipt, operation=operation, actor=plan["witness"],
                     role=rule["role"], status="confirmed")
        pairs.append((effect, proof))
    return _audit(rule, grant, pairs, ())


def _simulate(src):
    """Portable producer. Reuse is local to one independent obligation and frame."""
    branches = {p: [] for p in _OPTIONS}
    changes = []
    for b, rows in enumerate(src["frames"]):
        outcomes = {p: [] for p in _OPTIONS}
        for job, row, initial in zip(src["jobs"], rows, src["frames"][0], strict=True):
            before, ref = row["proposal"], row["reference"]
            g = job["grant"]
            if g is not None:
                g = {k: g[k] for k in _GRANT_KEYS}
            grant = None if g is None else dict(g, actor=g["holder"])
            rule = dict(job, by=row["by"], expect=ref["payload"], grant=g)
            if b == 0:
                for k in sorted(_FIELDS):
                    if before[k] != ref[k]:
                        changes.append(dict(key=job["key"], field=k, before=before[k], after=ref[k]))
            observed = _render(rule, grant, b, before)
            outcomes["observed"].append(observed)
            outcomes["pin"].append(_render(rule, grant, b, initial["reference"]))
            outcomes["suppress"].append(_render(rule, grant, b, dict(before, copies=0)))
            for k in _FIELDS:
                choice = observed
                if before[k] != ref[k] or (k == "payload" and list(before[k]) != list(ref[k])):
                    choice = _render(rule, grant, b, {**before, k: ref[k]})
                outcomes[k].append(choice)
        for name, results in outcomes.items():
            verdict = "pass"
            if any(fail for fail, _, _ in results):
                verdict = "fail"
            elif any(gap for _, gap, _ in results):
                verdict = "inconclusive"
            branches[name].append(dict(verdict=verdict, jobs=[r[2] for r in results]))
    fixes = [k for k in _FIELDS if all(s["verdict"] == "pass" for s in branches[k])]
    if len(fixes) > 1:
        raise bundle.ContractError("Ambiguous intervention")
    report = dict(case=src["case"], changes=changes, repair=fixes[0] if fixes else None, branches=branches)
    # Stop before materializing an oversized expansion of repeated evidence.
    buf = bytearray()
    for fragment in json.JSONEncoder(ensure_ascii=False, separators=(",", ":")).iterencode(report):
        buf.extend(fragment.encode("utf-8"))
        if len(buf) > bundle.MAX_BYTES:
            raise bundle.ContractError("Report too large")
    return bytes(buf)
