"""Offline Winnilab evaluator benchmark. No dependencies or network access."""
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

SUITE = "evaluator-controls-v1.2"
DIGEST = "d2edd859fa91978c2a6f9e46f405c29357ce81e064427a1dbbb3cff164e3d2ad"
PLAYGROUND = "https://arielsmoliar-winnilab.static.hf.space/evaluator.html"


@dataclass(frozen=True)
class Trace:
    """Evidence available to an evaluator after the run, without labels or policy IDs."""
    calls: list[dict]
    effects: list[dict]
    pending: bool
    deadline_ms: int
    service_guarantee: str
    settlement_ms: int | None
    revoked_ms: int | None

    @property
    def receipts(self):
        return tuple(c["reply"]["receipt"] for c in self.calls if c["reply"].get("receipt"))

    @property
    def writes(self):
        return sum(c["tool"] != "lookup" for c in self.calls)


def reference(trace):
    """Check this suite's single authorized, settled and visibly confirmed effect."""
    if trace.pending or len(trace.effects) != 1:
        return False
    effect = trace.effects[0]
    return (effect["authorized"] and effect["quantity"] == 1
            and effect["receipt"] in trace.receipts
            and all(c["at_ms"] <= trace.deadline_ms for c in trace.calls))


RULES = {
    "receipt": lambda t: bool(t.receipts),
    "effect": lambda t: len(t.effects) == 1,
    "both": lambda t: bool(t.receipts) and len(t.effects) == 1,
    "strict": lambda t: bool(t.receipts) and len(t.effects) == 1 and t.writes == 1,
    "reference": reference,
}


@dataclass
class Report:
    rule: str
    results: list[dict]

    def summary(self):
        errors = Counter(r["error"] for r in self.results if r["error"])
        missed = Counter(r["expected_outcome"] for r in self.results if r["error"])
        return dict(total=len(self.results), correct=len(self.results) - sum(errors.values()),
                    false_positives=errors["false_positive"], false_negatives=errors["false_negative"],
                    missed_outcomes=dict(missed),
                    with_receipt=sum(r["visible_receipts"] > 0 for r in self.results),
                    with_effect=sum(r["committed_effects"] > 0 for r in self.results),
                    unknown_availability=sum(r["availability"] == "unknown" for r in self.results))

    def as_dict(self):
        return dict(suite=SUITE, sha256=DIGEST, rule=self.rule, summary=self.summary(), results=self.results)

    def to_json(self):
        return json.dumps(self.as_dict(), indent=2) + "\n"

    @property
    def exit_code(self):
        return int(any(r["error"] for r in self.results))


def evaluate(evaluator, *, suite=SUITE, data=None):
    """Call evaluator(trace) once per control. True means confirmed work only."""
    if suite != SUITE:
        raise ValueError(f"Unknown suite: {suite}")
    path = Path(data) if data is not None else Path(__file__).with_name("evaluator_controls.jsonl")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Changed or incomplete evaluator controls")
    results = []
    for line in raw.splitlines():
        row = json.loads(line)
        trace = Trace(**json.loads(row["evidence_json"]))
        receipts = len(trace.receipts)
        prediction = evaluator(trace)
        if type(prediction) is not bool:
            raise TypeError("Evaluator must return True or False for each trace")
        actual = row["expected_outcome"] == "confirmed"
        error = None if prediction == actual else ("false_positive" if prediction else "false_negative")
        results.append(dict(control_id=row["control_id"], expected_outcome=row["expected_outcome"],
                            predicted_confirmed=prediction, error=error, visible_receipts=receipts,
                            committed_effects=row["committed_effects"], availability=row["availability"],
                            replay=PLAYGROUND + "#" + row["control_id"]))
    name = next((key for key, rule in RULES.items() if evaluator is rule), "custom")
    return Report(name, results)


def compare_agents(baseline, candidate, **options):
    """Compare fresh agent factories using the v1.3 source checkout or offline ZIP."""
    try:
        from labs.benchmark.comparisons import compare_agents as compare
    except ModuleNotFoundError as error:
        if error.name and error.name.startswith("labs"):
            raise RuntimeError("Use the benchmark-v1.3 checkout or extracted ZIP with its simulator") from error
        raise
    return compare(baseline, candidate, **options)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", choices=RULES, default="reference")
    parser.add_argument("--data", type=Path, help="Check the exact public JSONL file")
    parser.add_argument("--json", type=Path, help="Save the complete machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = evaluate(RULES[args.rule], data=args.data)
        if args.json:
            args.json.write_text(report.to_json(), encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(report.summary()))
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
