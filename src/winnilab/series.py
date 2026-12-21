"""Batch explanations for complete, trusted, in-process simulation traces.

The simulator owns the input objects for the duration of a call. Never use
the fast path for third-party snapshots. Use explain() for external joins.
"""
from json import JSONEncoder
from typing import NamedTuple

from . import bundle
from .reconcile import _assess, _same_payload


class Snapshot(NamedTuple):
    verdict: str
    encoded: bytes


_encode = JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode
_rule = frozenset("key actor action by expect witness role grant".split())
_grant = frozenset("id issuer holder actions start end".split())
_effect = frozenset("id key operation at actor action payload".split())
_proof = frozenset("receipt operation actor role status".split())


def _check_rule(job):
    if type(job) is not dict or job.keys() != _rule:
        raise bundle.ContractError("Invalid job fields")
    for field in ("key", "actor", "action", "witness", "role"):
        bundle._string(job[field], field)
    bundle._number(job["by"], "deadline")
    if type(job["expect"]) is not dict:
        raise bundle.ContractError("Expected a payload object")
    bundle._validate_json(job["expect"], 2)
    grant = job["grant"]
    if grant is not None:
        if type(grant) is not dict or grant.keys() != _grant:
            raise bundle.ContractError("Invalid grant fields")
        for field in ("id", "issuer", "holder"):
            bundle._string(grant[field], field)
        if type(grant["actions"]) is not list:
            raise bundle.ContractError("Invalid actions")
        for action in grant["actions"]:
            bundle._string(action, "action")
        bundle._number(grant["start"], "start")
        bundle._number(grant["end"], "end", grant["start"] + 1)
        return dict(actor=grant["holder"], start=grant["start"], end=grant["end"],
                    actions=grant["actions"])
    return None


def _audit(job, grant, pairs, reused):
    done = failed = gap = False
    receipts = []
    for effect, proof in pairs:
        errors, gaps, fulfilled, authorized = _assess(
            job, effect, grant, proof, len(pairs) > 1, effect["operation"] in reused)
        failed |= bool(errors)
        gap |= bool(gaps)
        done |= fulfilled
        receipts.append(dict(effect=effect, proof=proof, issues=sorted(errors + gaps),
                             authorized=authorized))
    row = dict(key=job["key"], grant=job["grant"], by=job["by"], fulfilled=done, receipts=receipts)
    return failed or not done, gap, row


def _validate_variant(requirements, variant):
    ids, operations, reused = set(), set(), set()
    for job, pairs in zip(requirements, variant):
        if not isinstance(pairs, (list, tuple)):
            raise bundle.ContractError("Expected receipt pairs")
        for pair in pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise bundle.ContractError("Expected (effect, proof)")
            effect, proof = pair
            if type(effect) is not dict or effect.keys() != _effect or effect["key"] != job["key"]:
                raise bundle.ContractError("Invalid joined effect")
            for field in ("id", "operation", "actor", "action"):
                bundle._string(effect[field], field)
            bundle._number(effect["at"], "at")
            if type(effect["payload"]) is not dict:
                raise bundle.ContractError("Invalid payload")
            bundle._validate_json(effect["payload"], 3)
            if proof is not None:
                if (type(proof) is not dict or proof.keys() != _proof or proof["receipt"] != effect["id"]
                        or proof["status"] not in ("confirmed", "denied")):
                    raise bundle.ContractError("Invalid joined proof")
                for field in ("operation", "actor", "role"):
                    bundle._string(proof[field], field)
            if effect["id"] in ids:
                raise bundle.ContractError("Duplicate receipt")
            ids.add(effect["id"])
            op = effect["operation"]
            if op in operations:
                reused.add(op)
            operations.add(op)
            if len(ids) > bundle.MAX_EVENTS:
                raise bundle.ContractError("Too many effects")
    return reused


def _matches(candidate, checked):
    # Equal containers can still contain True in place of 1. The only non-string
    # effect fields are its timestamp and payload. All proof fields are strings.
    if candidate != checked:
        return False
    for new, old in zip(candidate, checked):
        for (effect, _), (prior, _) in zip(new, old):
            if (type(effect["at"]) is not int
                    or not _same_payload(effect["payload"], prior["payload"])):
                return False
    return True


def explain_series(requirements, variants, *, trusted=False):
    """Return immutable JSON snapshots for multiple runs against the same plan.

    Each variant is a sequence of receipt lists aligned with requirements.
    Each receipt is an (effect, attestation or None) pair. Inputs must be
    materialized, stable records. Reuse is confined to this invocation.
    """
    if trusted is not True:
        raise bundle.ContractError("Only use a trusted simulation")
    if (not isinstance(requirements, (list, tuple)) or not isinstance(variants, (list, tuple))
            or not 0 < len(requirements) <= bundle.MAX_EVENTS or len(variants) > bundle.MAX_EVENTS):
        raise bundle.ContractError("Invalid series size")
    grants = [_check_rule(job) for job in requirements]
    if len({r["key"] for r in requirements}) != len(requirements):
        raise bundle.ContractError("Duplicate job")
    out = []
    seen = []
    total = 0
    for variant in variants:
        if not isinstance(variant, (list, tuple)) or len(variant) != len(requirements):
            raise bundle.ContractError("Each job needs one receipt list")
        reused_snapshot = next((snap for old, snap in seen if _matches(variant, old)), None)
        if reused_snapshot is not None:
            out.append(reused_snapshot)
            continue
        reused = _validate_variant(requirements, variant)
        records = [_audit(job, grant, pairs, reused)
                   for job, grant, pairs in zip(requirements, grants, variant)]
        status = ("fail" if any(r[0] for r in records) else
                  "inconclusive" if any(r[1] for r in records) else "pass")
        encoded = _encode(dict(verdict=status, jobs=[r[2] for r in records])).encode()
        total += len(encoded)
        if total > bundle.MAX_BYTES:
            raise bundle.ContractError("Series too large")
        snap = Snapshot(status, encoded)
        if len(seen) < 8:
            seen.append((variant, snap))
        out.append(snap)
    return out
