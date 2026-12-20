"""Review M22 ratings against the entire #28 study and two independent control captures."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from . import setup_review, trial, worlds
else:
    import setup_review
    import trial
    import worlds

FORMAT = "winnilab-m22-score-review/1"
BEFORE = dict(integration=1, faults=2, business_outcomes=3, worlds=2, replay=3, ci=3)
STUDIO = "0f6b282d176f4a49e2b1673937d809ea51401a447af1c52a209871cb50c8db41"
require = trial.require


def _controls(local, ci):
    """Pin both captures to the same independent targets, including the unchanged fork."""
    reference = worlds._references()["m122.json"]
    channel = reference["offline_sdk"]["adk"]["digest"]
    expected = worlds._summary(reference, {"http": channel, "mcp": channel}, worlds.EXIT_CODES)
    targets = dict(expected, regression=STUDIO)
    mismatches = {}
    for source, capture in (("local", local), ("ci", ci)):
        if capture is None:
            mismatches[source] = ["missing"]
            continue
        if type(capture) is dict and capture.get("format") == "winnilab-rejected-control/1":
            mismatches[source] = ["rejected-control"]
            continue
        require(type(capture) is dict and capture.keys() == {"worlds", "regression"}
                and type(capture["worlds"]) is dict, "Invalid controls.")
        replay = capture["worlds"]
        fields = [key for key in expected if key not in replay or
                  trial.canonical(replay[key]) != trial.canonical(expected[key])]
        if replay.keys() - expected.keys():
            fields.append("unexpected-field")
        if capture["regression"] != STUDIO:
            fields.append("regression")
        if fields:
            mismatches[source] = fields
        else:
            worlds.validate(replay)
    require(trial.read(worlds.DEMOS / "m21.json")["digest"] == STUDIO, "Studio reference changed.")
    return dict(target=trial.digest(targets), mismatches=mismatches,
                versions=dict(studio=STUDIO, **worlds.REFERENCES))


def review(study, setup, local, ci, approval=None):
    """Pending output is private. Emit only the reviewed aggregate after consent."""
    require(type(setup) is dict, "A reviewed setup is required.")
    cohort, originals = setup_review._review(study, setup)
    controls = _controls(local, ci)
    matrix = []
    for sdk, summary in originals.items():
        cases = summary["cases"]
        matrix.append(dict(framework=sdk, setup=cohort["decisions"][sdk],
                           normal=summary["first"], complete=len(cases) == 5,
                           triggered=sum(case["fired"] for case in cases),
                           required=4, covered=summary["fault_coverage"],
                           interrupted=summary["incomplete_matrices"],
                           outcomes={case["case"]: case["verdict"] for case in cases}))
    runs = cohort["runs"]
    counts = dict(applications=len(matrix), runs=cohort["denominator"], retests=len(runs)-len(matrix),
                  attempts=cohort["attempts"], blocked=sum(len(r["blocked"]) for r in runs),
                  help_seconds=sum(r["help"] for r in runs),
                  adapter_lines=sum(r["adapter"] for r in runs),
                  production_lines=sum(r["production"] for r in runs),
                  complete_matrices=sum(m["complete"] for m in matrix),
                  covered_applications=sum(m["covered"] for m in matrix))
    gates = dict(integration=all(m["setup"] == "met" for m in matrix),
                 faults=all(m["complete"] for m in matrix) and any(m["covered"] for m in matrix),
                 business_outcomes=all(m["normal"] in ("pass", "fail") for m in matrix),
                 worlds=not controls["mismatches"], replay=not controls["mismatches"],
                 ci=not controls["mismatches"])
    result = dict(format=FORMAT, published=sum(BEFORE.values()), before=BEFORE.copy(),
                  counts=counts, applications=matrix, controls=controls, reproduced=gates)
    fingerprint = trial.digest([result, setup, local, ci])
    if approval is None:
        return dict(result, status="pending review", review_digest=fingerprint)

    require(type(approval) is dict, "Missing score review.")
    decisions = approval.get("decisions")
    require(type(decisions) is dict and decisions.keys() == BEFORE.keys(), "Review all dimensions.")
    expected = dict(review_digest=fingerprint, independent=True, clean_ci_verified=True,
                    ledger_and_receipts_checked=True, consent_to_aggregate=True, decisions=decisions)
    require(trial.canonical(approval) == trial.canonical(expected), "Missing or stale reviewer evidence.")
    require(not controls["mismatches"], "Keep mismatched controls pending for investigation.")
    after = {}
    for dimension, existing in BEFORE.items():
        decision = decisions[dimension]
        if decision == "advance":
            require(existing < 3 and gates[dimension], "Evidence does not support this increase.")
            after[dimension] = 3
        elif decision == "retain":
            require(existing < 3 or gates[dimension], "Unverified retained rating.")
            after[dimension] = existing
        else:
            require(decision == "unconfirmed", "Unknown rating decision.")
            after[dimension] = None
    proposed = sum(after.values()) if None not in after.values() else None
    return dict(result, status="reviewed" if proposed is not None else "incomplete",
                decisions=decisions, after=after, proposed=proposed)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    cli.add_argument("--setup-approval", type=Path, required=True)
    cli.add_argument("--local-controls", type=Path)
    cli.add_argument("--ci-controls", type=Path)
    cli.add_argument("--approval", type=Path)
    args = cli.parse_args(argv)
    try:
        if args.local_controls and args.ci_controls:
            require(not args.local_controls.samefile(args.ci_controls), "Use separate control files.")
        result = review(args.study, trial.read(args.setup_approval),
                        trial.read(args.local_controls) if args.local_controls else None,
                        trial.read(args.ci_controls) if args.ci_controls else None,
                        trial.read(args.approval) if args.approval else None)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, RecursionError, ImportError):
        print("Score review stopped. Check private setup, controls and reviewer decisions.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
