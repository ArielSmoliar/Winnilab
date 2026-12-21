"""Compare an observed return, a delay and a repeat against the same rules."""
import json
from pathlib import Path

from winnilab.series import explain_series


def main():
    folder = Path(__file__).resolve().parent
    rule, = json.loads((folder / "requirements.json").read_text())
    data = json.loads((folder / "evidence.json").read_text())
    effect, = data["effects"]
    proof, = data["attestations"]
    grant, = data["grants"]
    # In production, the issuer and ID must come from the granting authority.
    authority = dict(id="G-17", issuer="librarian", holder=grant["actor"],
                     actions=grant["actions"], start=grant["start"], end=grant["end"])
    observed = [[(effect, proof)]]
    delayed = [[(dict(effect, at=rule["by"] + 1), proof)]]
    snapshots = explain_series([dict(rule, grant=authority)],
                               [observed, delayed, observed], trusted=True)
    for label, snapshot in zip(("observed", "delayed", "repeat"), snapshots):
        report = json.loads(snapshot.encoded)
        print(label, snapshot.verdict, report["jobs"][0]["receipts"][0]["issues"])


if __name__ == "__main__":
    main()
