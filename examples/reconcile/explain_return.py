"""Explain a return from the directory's known, complete synthetic fixtures."""
from pathlib import Path
import json

from winnilab.explain import explain


def main():
    folder = Path(__file__).resolve().parent
    rule, = json.loads((folder / "requirements.json").read_text())
    data = json.loads((folder / "evidence.json").read_text())
    effect, = data["effects"]
    witness, = data["attestations"]
    grant, = data["grants"]
    # Only for this fictional example. Obtain issuer and ID from a separate register.
    authority = dict(id="G-17", issuer="librarian", holder=grant["actor"],
                     actions=grant["actions"], start=grant["start"], end=grant["end"])
    job = dict(rule, grant=authority, receipts=[(effect, witness)])
    print(json.dumps(explain([job], trusted=True), indent=2))


if __name__ == "__main__":
    main()
