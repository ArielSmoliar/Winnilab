"""Attach original witness statements and grant provenance to reconciliation results."""
from copy import deepcopy

from . import bundle
from .reconcile import reconcile


def explain(jobs, *, trusted=False):
    """Explain a complete set of obligations with pre-joined (effect, proof) pairs.

    Each job is a reconciliation requirement with two additional fields. Its grant
    is either None or a named grant with an issuer and holder. Its receipts are
    pairs of an observed effect and its attestation (or None for a missing proof).
    Use reconcile() instead for partial or unjoined streams. A caller must vouch
    for the provenance and completeness of the records, including issuer names.
    """
    if trusted is not True:
        return {"verdict": "inconclusive", "jobs": []}
    rules, groups = [], []
    data = dict(coverage=dict(effects="complete", events="complete"),
                effects=[], grants=[], attestations=[])
    for job in jobs:
        if len(rules) >= bundle.MAX_EVENTS:
            raise bundle.ContractError("Too many jobs")
        bundle._fields(job, "job", "key actor action by expect witness role grant receipts")
        rules.append({k: v for k, v in job.items() if k not in ("grant", "receipts")})
        grant = job["grant"]
        if grant is not None:
            bundle._fields(grant, "grant", "id issuer holder actions start end")
            for field in ("id", "issuer"):
                bundle._string(grant[field], field)
            data["grants"].append(dict(key=job["key"], actor=grant["holder"],
                                       actions=grant["actions"], start=grant["start"], end=grant["end"]))
        group = dict(key=job["key"], grant=grant, by=job["by"], receipts=[])
        groups.append(group)
        if not isinstance(job["receipts"], (tuple, list)):
            raise bundle.ContractError("Expected receipt pairs")
        for pair in job["receipts"]:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise bundle.ContractError("Expected (effect, proof)")
            effect, proof = pair
            if type(effect) is not dict or effect.get("key") != job["key"]:
                raise bundle.ContractError("Effect belongs to a different job")
            if len(data["effects"]) >= bundle.MAX_EVENTS:
                raise bundle.ContractError("Too many effects")
            data["effects"].append(effect)
            if proof is not None:
                if type(proof) is not dict or proof.get("receipt") != effect.get("id"):
                    raise bundle.ContractError("Proof belongs to a different receipt")
                data["attestations"].append(proof)
            group["receipts"].append(dict(effect=effect, proof=proof))

    result = reconcile(rules, data, trusted=True)
    by_id = {item["receipt"]: item for item in result["effects"]}
    for group, work in zip(groups, result["obligations"], strict=True):
        group["fulfilled"] = work["status"] == "fulfilled"
        for receipt in group["receipts"]:
            item = by_id[receipt["effect"]["id"]]
            receipt["issues"] = sorted(item["violations"] + item["gaps"])
            receipt["authorized"] = (None if group["grant"] is None
                                     else "outside-grant" not in item["violations"])
    # Keep evidence stable if the caller subsequently modifies a simulated branch.
    return deepcopy(dict(verdict=result["verdict"], jobs=groups))
