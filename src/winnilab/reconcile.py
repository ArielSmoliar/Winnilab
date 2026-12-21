"""Reconcile exactly-once obligations against normalized offline service evidence."""
from collections import Counter, defaultdict

from . import bundle


def verdict(statuses):
    """An observed breach is decisive even when another question is unresolved."""
    seen = set(statuses)
    return "fail" if "fail" in seen else "inconclusive" if "inconclusive" in seen else "pass"


def completion(matched, complete, late=False):
    if matched:
        return "fulfilled"
    return "missed" if complete or late else "inconclusive"


def _rows(items, fields, unique=None):
    if type(items) is not list or len(items) > bundle.MAX_EVENTS:
        raise bundle.ContractError("Expected a bounded array of evidence rows")
    seen = set()
    for row in items:
        bundle._fields(row, "row", fields)
        for k, value in row.items():
            if k in ("at", "by", "start", "end"):
                bundle._number(value, k)
            elif k in ("expect", "payload"):
                if type(value) is not dict:
                    raise bundle.ContractError(f"{k} must be a JSON object")
            elif k == "actions":
                if type(value) is not list:
                    raise bundle.ContractError("actions must be an array")
                for action in value:
                    bundle._string(action, "action")
            else:
                bundle._string(value, k)
        if unique:
            if row[unique] in seen:
                raise bundle.ContractError(f"Duplicate {unique}")
            seen.add(row[unique])
    return items


def _check(requirements, evidence):
    for obj in (requirements, evidence):
        if len(bundle.canonical(obj)) > bundle.MAX_BYTES:
            raise bundle.ContractError("Evidence or requirements too large")
    if not requirements:
        raise bundle.ContractError("Specify at least one obligation")
    _rows(requirements, "key actor action by expect witness role", "key")
    bundle._fields(evidence, "evidence", "coverage effects grants attestations")
    coverage = evidence["coverage"]
    bundle._fields(coverage, "coverage", "effects events")
    if any(v not in ("complete", "partial") for v in coverage.values()):
        raise bundle.ContractError("Expected complete or partial coverage")
    _rows(evidence["effects"], "id key operation at actor action payload", "id")
    _rows(evidence["attestations"], "receipt operation actor role status")
    for row in evidence["attestations"]:
        if row["status"] not in ("confirmed", "denied"):
            raise bundle.ContractError("Expected confirmed or denied attestation")
    for g in _rows(evidence["grants"], "key actor start end actions", "key"):
        if g["end"] <= g["start"]:
            raise bundle.ContractError("Empty grant interval")


def _same_payload(left, right):
    """Compare validated JSON without conflating booleans with integers."""
    if left is right:
        return True
    if type(left) is not type(right) or left != right:
        return False
    if isinstance(left, dict):
        return all(_same_payload(v, right[k]) for k, v in left.items())
    if isinstance(left, list):
        return all(_same_payload(x, y) for x, y in zip(left, right))
    return True


def _assess(rule, row, grant, proof, duplicate, reused):
    """Shared policy for already validated, joined commitments."""
    violations, gaps = [], []
    if reused:
        gaps.append("reused-operation")
    if duplicate:
        violations.append("duplicate")
    timely = row["at"] <= rule["by"]
    if not timely:
        violations.append("late")
    correct = row["action"] == rule["action"] and _same_payload(row["payload"], rule["expect"])
    if not correct:
        violations.append("wrong-effect")
    if row["actor"] != rule["actor"]:
        violations.append("wrong-actor")
    authorized = None
    if grant is None:
        gaps.append("missing-grant")
    else:
        authorized = (grant["actor"] == row["actor"] and row["action"] in grant["actions"]
                      and grant["start"] <= row["at"] < grant["end"])
        if not authorized:
            violations.append("outside-grant")
    if proof is None:
        gaps.append("missing-attestation")
    elif (proof["actor"] != rule["witness"] or proof["role"] != rule["role"]
          or proof["operation"] != row["operation"] or proof["receipt"] != row["id"]
          or proof["status"] != "confirmed"):
        gaps.append("conflicting-attestation")
    return violations, gaps, timely and correct, authorized


def reconcile(requirements, evidence, *, trusted=False):
    """Return a three-way verdict, receipt findings and completion by obligation.

    The caller supplies independent requirements and decides whether the source
    is trustworthy. A self-reported coverage flag cannot establish source trust.
    Each grant applies to one obligation. Use a common integer clock throughout.
    """
    _check(requirements, evidence)
    findings, work, effects = [], [], []

    def note(code, status="inconclusive", *, key=None, receipt=None):
        findings.append(dict(id=code, status=status, key=key, receipt=receipt))

    def result():
        return dict(verdict=verdict(f["status"] for f in findings), findings=findings,
                    obligations=work, effects=effects)

    if trusted is not True:
        note("unverified-source")
        return result()

    rules = {r["key"]: r for r in requirements}
    grants = {g["key"]: g for g in evidence["grants"]}
    receipts = {r["id"]: r for r in evidence["effects"]}
    attestations = defaultdict(list)
    for a in evidence["attestations"]:
        attestations[a["receipt"]].append(a)
        if a["receipt"] not in receipts:
            note("orphan-attestation", receipt=a["receipt"])
    for stream, coverage in evidence["coverage"].items():
        if coverage == "partial":
            note("partial-" + stream)

    operations = Counter(r["operation"] for r in receipts.values())
    counts = Counter(r["key"] for r in receipts.values())
    matched, late = defaultdict(list), set()
    for rid, row in receipts.items():
        key = row["key"]
        rule = rules.get(key)
        reused = operations[row["operation"]] > 1
        if not rule:
            violations = ["unexpected-effect"]
            gaps = ["reused-operation"] if reused else []
        else:
            proofs = attestations[rid]
            violations, gaps, fulfilled, _ = _assess(
                rule, row, grants.get(key), proofs[0] if proofs else None, counts[key] > 1, reused)
            if len(proofs) > 1 and "conflicting-attestation" not in gaps:
                gaps.append("conflicting-attestation")
            if "late" in violations:
                late.add(key)
            if fulfilled:
                matched[key].append(rid)

        for code in violations:
            note(code, "fail", key=key, receipt=rid)
        for code in gaps:
            note(code, key=key, receipt=rid)
        effects.append(dict(receipt=rid, key=key, operation=row["operation"],
                            violations=violations, gaps=gaps,
                            status="fail" if violations else "inconclusive" if gaps else "pass"))

    complete = evidence["coverage"]["effects"] == "complete"
    for key in rules:
        status = completion(matched[key], complete, key in late)
        work.append(dict(required=key, matched=matched[key], status=status))
        if status == "missed":
            note("missed-work", "fail", key=key)
    return result()
