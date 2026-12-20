"""Resource accounting for one frozen prompt group, with integer USD microdollars."""
from collections import Counter, defaultdict
from math import ceil

VERSION = "winnilab-efficiency/1"
METRICS = ("wall_us", "simulated_ms", "service_calls", "model_turns", "tokens", "cost_usd_micros")
GROUPS = ("family", "configuration", "condition")
IDENTITY = ("assignment_id", "attempt_id")


def unique(rows, key):
    ids = [row[key] for row in rows]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("missing or repeated " + key)
    return dict(zip(ids, rows))


def check(row):
    required = {*IDENTITY, *METRICS, "currency", "pricing_revision", "basis", "original_attempt_id"}
    if set(row) != required or row["currency"] != "USD":
        raise ValueError("expected USD usage record")
    for metric in METRICS:
        value = row[metric]
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("invalid " + metric)
    revision = row["pricing_revision"]
    if row["cost_usd_micros"] is None:
        if row["basis"] != "unknown":
            raise ValueError("missing price")
    elif (row["basis"] not in ("estimated", "measured") or not isinstance(revision, str)
          or not revision.strip()):
        raise ValueError("missing price provenance")


def distribution(rows, key):
    values = sorted(r[key] for r in rows if r[key] is not None)
    n = len(values)
    return dict(observed=n, missing=len(rows) - n, known_sum=sum(values) if n else None,
                total=sum(values) if n == len(rows) else None,
                p50=values[(n - 1) // 2] if n else None,
                p95=values[ceil(.95 * n) - 1] if n else None)


def summary(pairs):
    observed = [r for _, r in pairs]
    measures = {name: distribution(observed, name) for name in METRICS}
    cost = measures["cost_usd_micros"]
    confirmed = sum(a["outcome"] == "confirmed" for a, _ in pairs)
    unknown = sum(a["outcome"] is None for a, _ in pairs)
    total = cost["total"]
    return dict(assigned=len(pairs), confirmed=confirmed, unknown_outcomes=unknown,
                measures=measures, cost_coverage=dict(known=cost["observed"], of=len(pairs)),
                basis=dict(Counter(row["basis"] for row in observed)),
                per_assignment_usd_micros=total / len(pairs) if total is not None and pairs else None,
                per_confirmed_usd_micros=total / confirmed if total is not None and confirmed and not unknown else None)


def report(assignments, attempts):
    """Keep absent usage in the denominator. A retry can never replace a primary."""
    roster = unique(assignments, "assignment_id")
    primary_ids = unique(assignments, "attempt_id")
    for a in assignments:
        if any(not isinstance(a[k], str) or not a[k].strip() for k in GROUPS):
            raise ValueError("missing grouping key")
        if a["outcome"] is not None and (not isinstance(a["outcome"], str) or not a["outcome"]):
            raise ValueError("missing outcome")
    unique(attempts, "attempt_id")
    primary, retries = {}, {}
    for row in attempts:
        check(row)
        key = row["assignment_id"]
        a = roster.get(key)
        if not a:
            raise ValueError("unknown assignment")
        if row["original_attempt_id"] is None:
            if row["attempt_id"] != a["attempt_id"]:
                raise ValueError("wrong primary")
            primary[key] = row
        elif (row["original_attempt_id"] != a["attempt_id"] or key in retries
              or a.get("retry_eligible") is not True or row["attempt_id"] in primary_ids
              or a["outcome"] not in ("provider-timeout", "provider-error")):
            raise ValueError("ineligible diagnostic")
        else:
            retries[key] = row
    if not retries.keys() <= primary.keys():
        raise ValueError("diagnostic without primary")
    groups = {field: defaultdict(list) for field in GROUPS}
    pairs = []
    for key, a in roster.items():
        if key in primary:
            row = primary[key]
        else:
            row = dict.fromkeys(METRICS)
            row.update(basis="unknown", currency="USD", pricing_revision=None, original_attempt_id=None,
                       assignment_id=key, attempt_id=a["attempt_id"])
        pairs.append((a, row))
        for field in GROUPS:
            groups[field][a[field]].append((a, row))
    return dict(format=VERSION, currency="USD", primary=summary(pairs),
                by={field: {k: summary(v) for k, v in cohorts.items()} for field, cohorts in groups.items()},
                diagnostic_count=len(retries),
                diagnostics={name: distribution(retries.values(), name) for name in METRICS},
                all_spend_usd_micros=distribution([r for _, r in pairs] + list(retries.values()),
                                                 "cost_usd_micros")["total"],
                attempts=[r for _, r in pairs] + list(retries.values()))
