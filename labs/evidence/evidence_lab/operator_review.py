"""Check an authorized operator's local incident review. No upload or external attestation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from winnilab.bundle import canonical
from . import feedback, studio_replay
from .incident import read

# Canonical, alias-only Studio operation digests. Reordering or renaming IDs
# without changing the normalized history cannot upgrade a bundled example.
REHEARSALS = {
    "d7be3ef82d0b891ce83631fa3c7764d46c263da65154e3519979e8beb66975c0",
    "779fe06d8a55525523517f919784a0739058538a7386e4d2ffb82d31925fed4b",
    "08a16ad29b027e40e340ee81e6bf32e55284dae00fcd53956474b4194a583b17",
}
LIMITS = ("timing", "scope", "authority", "unlinked-records", "other")
EFFORT = "setup_seconds diagnosis_seconds verification_seconds help_seconds adapter_lines production_lines"


def require(condition):
    if not condition:
        raise ValueError("Inconsistent or incomplete operator evidence")


def fields(obj, names):
    require(type(obj) is dict and obj.keys() == set(names.split()))


def fingerprint(value):
    return sha256(canonical(value)).hexdigest()


def check_jobs(jobs, digest):
    require(type(jobs) is list and len(jobs) == 2)
    for job in jobs:
        fields(job, "revision job regression_sha256")
        require(type(job["revision"]) is str and re.fullmatch("[a-f0-9]{40}", job["revision"]))
        require(type(job["job"]) is str and re.fullmatch("job-[1-9][0-9]{0,19}", job["job"]))
        require(job["regression_sha256"] == digest)
    require(jobs[0]["revision"] != jobs[1]["revision"] and jobs[0]["job"] != jobs[1]["job"])


def review(folder, approval=None, **options):
    """All private files stay local. Human checks are assertions, never inferred from digests."""
    folder = Path(folder)
    record = read(folder / "review.local.json")
    fields(record, "format kind terms operator effort jobs limits")
    require(record["format"] == "winnilab-operator-review/1")
    require(record["kind"] in ("rehearsal", "external"))
    terms = record["terms"]
    fields(terms, "scope minimization reviewers retention")
    require(all(flag is True for flag in terms.values()))
    trace, ledger = folder / "trace.json", folder / "ledger.json"
    evidence = studio_replay.verify(read(folder / "regression.json"), read(trace),
                                    read(ledger), **options)
    require(evidence["fidelity"] == "verified" and evidence["fault_activated"] is True)
    require(evidence["observed"]["completeness"] == "complete"
            and evidence["observed"]["verdict"] == "duplicate"
            and evidence["first_dispute"] and evidence["first_change"])
    if record["kind"] == "external":
        require(evidence["source_sha256"] not in REHEARSALS)
    expected = dict(effects=evidence["baseline"]["ledger"],
                    dispute=evidence["first_dispute"]["event"],
                    checkpoint=evidence["checkpoint"]["id"])
    require(canonical(expected) == canonical(record["operator"]))
    digest = fingerprint(evidence)
    check_jobs(record["jobs"], digest)
    for filename in ("result.json", "evidence.json"):
        require(not (folder / "repair" / filename).samefile(folder / "later" / filename))
    for name, branch, code in (("baseline", "baseline", 1), ("repair", "repair", 0),
                               ("later", "repair", 0)):
        row = feedback.checked_result(folder / name, trace, ledger, branch=branch, **options)
        require(row["evidence_sha256"] == digest and row["exit_code"] == code)
    effort = record["effort"]
    fields(effort, EFFORT)
    require(all(type(n) is int and 0 <= n <= 2**31 - 1 for n in effort.values()))
    elapsed = sum(effort[k] for k in ("setup_seconds", "diagnosis_seconds", "verification_seconds"))
    require(elapsed > 0 and effort["help_seconds"] <= elapsed)
    limits = record["limits"]
    require(type(limits) is list and all(k in LIMITS for k in limits)
            and len(set(limits)) == len(limits))
    summary = dict(kind=record["kind"], effort=effort, total_seconds=elapsed,
                   limits=limits, original_effects=len(expected["effects"]),
                   simulated_effects=len(evidence["repair"]["ledger"]),
                   baseline="fail", repair="pass", later="pass")
    token = fingerprint([record, digest, summary])
    if approval is None:
        return dict(status="private preview", review_digest=token, summary=summary)
    require(record["kind"] == "external")
    require(canonical(approval) == canonical(dict(review_digest=token, operator_confirmed=True,
            later_ci_inspected=True, limitations_reviewed=True, approved_exact_summary=True)))
    return dict(status="operator attestation recorded", summary=summary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--provider", choices=("langsmith", "langfuse"))
    profile.add_argument("--m13", action="store_true")
    parser.add_argument("--operation", default="operation-1")
    parser.add_argument("--after")
    parser.add_argument("--approval", type=Path)
    args = parser.parse_args(argv)
    try:
        approval = read(args.approval) if args.approval is not None else None
        output = review(args.folder, approval, provider=args.provider, m13=args.m13,
                        operation=args.operation, after=args.after)
    except (ValueError, OSError, RecursionError):
        print("Review stopped. Check private terms, service evidence, jobs and approval.",
              file=sys.stderr)
        return 2
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
