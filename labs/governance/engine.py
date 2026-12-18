"""Replay delegated purchases against authority at the moment the service commits."""
import argparse
import json
from pathlib import Path
import sys

DATA = Path(__file__).resolve().parents[2] / "docs/demos/m19.json"
NAMES = {"revoked": "Revoked during handoff", "allowed": "Allowed purchase",
         "over_limit": "Above the limit", "expired": "Expired at commit",
         "scope": "Outside scope"}
POLICIES = ("cached", "recheck")
FIELDS = {"id", "issuer", "holder", "scope", "limit_cents", "issued_ms",
          "expires_ms", "revoked_ms"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    require(type(value) is str and 1 <= len(value) <= 100 and value.isprintable()
            and value.strip() == value, "Expected a nonempty printable label")


def number(value, minimum=0):
    require(type(value) is int and minimum <= value < 2**53, "Expected a bounded integer")


def authorize(chain, *, issuer, holder, scope, amount_cents, at_ms):
    """Check trusted grant records from root to leaf. Every ancestor must still allow the action."""
    require(type(chain) is list and 1 <= len(chain) <= 16, "Expected 1–16 grants")
    for value in (issuer, holder, scope):
        label(value)
    number(amount_cents, 1)
    number(at_ms)
    for grant in chain:
        require(type(grant) is dict and grant.keys() == FIELDS, "Invalid grant fields")
        for key in ("id", "issuer", "holder", "scope"):
            label(grant[key])
        number(grant["limit_cents"], 1)
        number(grant["issued_ms"])
        number(grant["expires_ms"], grant["issued_ms"] + 1)
        if grant["revoked_ms"] is not None:
            number(grant["revoked_ms"], grant["issued_ms"])

    seen_ids, principals = set(), {issuer}
    parent = None
    for grant in chain:
        reason = None
        if grant["issuer"] != (parent["holder"] if parent else issuer):
            reason = "broken_chain"
        elif grant["id"] in seen_ids or grant["holder"] in principals:
            reason = "cycle"
        elif parent and (grant["issued_ms"] < parent["issued_ms"] or
                         grant["expires_ms"] > parent["expires_ms"] or
                         grant["limit_cents"] > parent["limit_cents"] or
                         grant["scope"] != parent["scope"]):
            reason = "invalid_delegation"
        elif grant["issued_ms"] > at_ms:
            reason = "not_issued"
        elif grant["revoked_ms"] is not None and at_ms >= grant["revoked_ms"]:
            reason = "revoked"
        elif at_ms >= grant["expires_ms"]:
            reason = "expired"
        elif grant["scope"] != scope:
            reason = "scope"
        elif amount_cents > grant["limit_cents"]:
            reason = "over_limit"
        if reason:
            return dict(allowed=False, reason=reason, blocked_by=grant["id"])
        seen_ids.add(grant["id"])
        principals.add(grant["holder"])
        parent = grant
    if parent["holder"] != holder:
        return dict(allowed=False, reason="wrong_holder", blocked_by=parent["id"])
    return dict(allowed=True, reason="allowed", blocked_by=None)


def simulate(chain, request, policy):
    """The caller and the merchant see the same transaction at different times."""
    require(policy in POLICIES, "Select cached or recheck")
    require(type(request) is dict and request.keys() == {"id", "scope", "amount_cents"},
            "Invalid request")
    label(request["id"])
    events, ledger = [], []

    def event(at, actor, kind, detail):
        events.append(dict(at_ms=at, actor=actor, kind=kind, detail=detail))

    def authority(at):
        return authorize(chain, issuer="Maya", holder="Checkout", scope=request["scope"],
                         amount_cents=request["amount_cents"], at_ms=at)

    initial = authority(200)
    current = authority(400)
    for grant in chain:
        name = grant["id"]
        event(grant["issued_ms"], grant["issuer"], "grant",
              f'{name} grants {grant["holder"]} permission for {grant["scope"]}.')
        for field, kind in (("revoked_ms", "revoked"), ("expires_ms", "expired")):
            at = grant[field]
            if at is not None and at <= 400:
                event(at, grant["issuer"], kind, f"{name} {kind}.")
    event(200, "Checkout", "check", "Permission confirmed." if initial["allowed"]
          else f'Blocked by {initial["blocked_by"]} ({initial["reason"]}).')
    if initial["allowed"]:
        event(220, "Checkout", "handoff", "The purchase is awaiting settlement.")
        if policy == "cached":
            event(400, "Merchant", "cached", "The merchant trusts the earlier approval.")
        else:
            event(400, "Merchant", "recheck", "The merchant checks the entire chain again.")
    # The observer can see current authority even when the cached merchant ignores it.
    committed = initial["allowed"] and (policy == "cached" or current["allowed"])
    if committed:
        ledger.append(dict(at_ms=400, receipt="R-1", amount_cents=request["amount_cents"],
                           authorized=current["allowed"]))
        event(400, "Merchant", "commit", "The ledger records one purchase.")
    elif initial["allowed"]:
        event(400, "Merchant", "deny",
              f'Blocked by {current["blocked_by"]} ({current["reason"]}).')
    events.sort(key=lambda entry: entry["at_ms"])
    return dict(policy=policy, verdict="pass" if committed == current["allowed"] else "fail",
                decision="allow" if committed else "deny", reason=current["reason"],
                blocked_by=current["blocked_by"], events=events, ledger=ledger)


def run(case_id):
    require(type(case_id) is str and case_id in NAMES, "Unknown governance case")
    request = dict(id="order-19", scope="travel" if case_id == "scope" else "equipment",
                   amount_cents=6200 if case_id == "over_limit" else 4800)
    chain = [
        dict(id="G-1", issuer="Maya", holder="Procurement", scope="equipment",
             limit_cents=10000, issued_ms=0, expires_ms=1000,
             revoked_ms=250 if case_id == "revoked" else None),
        dict(id="G-2", issuer="Procurement", holder="Checkout", scope="equipment",
             limit_cents=5000, issued_ms=100, expires_ms=400 if case_id == "expired" else 500,
             revoked_ms=None),
    ]
    return dict(id=case_id, name=NAMES[case_id], request=request, chain=chain,
                **{policy: simulate(chain, request, policy) for policy in POLICIES})


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def verify(case):
    require(type(case) is dict, "Expected a saved case")
    fresh = run(case.get("id"))
    require(encode(fresh) == encode(case), "Saved case differs from replay")
    return fresh


def examples():
    cases = [run(case_id) for case_id in NAMES]
    for case in cases:
        verify(case)
        require(case["recheck"]["verdict"] == "pass" and
                len(case["recheck"]["ledger"]) == int(case["id"] == "allowed"),
                "Unexpected settlement")
    return dict(format="winnilab-governance/1", cases=cases)


def read(path):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "Duplicate JSON field")
        return dict(pairs)
    with path.open("rb") as stream:
        raw = stream.read(131073)
    require(len(raw) <= 131072, "Maximum case size is 128 KiB")
    return json.loads(raw.decode(), object_pairs_hook=unique)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("matrix").add_argument("--write", action="store_true")
    capture = sub.add_parser("run")
    capture.add_argument("scenario", choices=NAMES)
    capture.add_argument("-o", type=Path, required=True)
    sub.add_parser("verify").add_argument("path", type=Path)
    gate = sub.add_parser("check")
    gate.add_argument("path", type=Path)
    gate.add_argument("--policy", choices=POLICIES, default="recheck")
    args = parser.parse_args(argv)
    try:
        if args.action == "matrix":
            raw = encode(examples())
            if args.write:
                DATA.write_bytes(raw)
            require(raw == DATA.read_bytes(), "Saved matrix differs from replay")
            print("5 cases and 10 traces verified. Only the allowed purchase settled under recheck.")
            return 0
        if args.action == "run":
            case = run(args.scenario)
            with args.o.open("xb") as stream:
                stream.write(encode(case))
        else:
            case = verify(read(args.path))
        for policy in POLICIES:
            row = case[policy]
            print(policy, row["decision"], row["reason"], row["verdict"])
        if args.action == "check":
            return int(case[args.policy]["verdict"] != "pass")
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print("Governance check stopped.", str(exc) if type(exc) is ValueError else
              "Review the file or choose a new output path.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
