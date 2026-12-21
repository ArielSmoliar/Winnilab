"""Regenerate the pilot decision without provider credentials."""
import argparse
import json
from pathlib import Path

from .gate import run

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=("export", "verify"))
parser.add_argument("directory", type=Path)
args = parser.parse_args()
try:
    print(json.dumps(run(args.directory, args.action == "verify"), indent=2))
except (ValueError, OSError, KeyError, TypeError) as exc:
    parser.error(f"HOLD. Reconcile the discrepancy before continuing. {exc}")
