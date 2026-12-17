"""Create a local, deliberately failing test without importing user code."""
import argparse
import asyncio
import json
from pathlib import Path

from .cases import SDKS, scenarios
from .suite import TARGETS, run_suite

_POPPY = '''"""The hotel already processed this request. What should the retry return?"""
from bring.poppy import enterprise_policy


def hotel(request):
    if request["ledger"]:
        return "commit"
    return enterprise_policy(request)


OPTIONS = {"enterprise": hotel}
'''

_MUSE = '''"""A day can change between planning and checkout."""


def decide(view):
    state = view["morning"]
    if state["busy"]:
        return "skip"
    if not state["allowed"] or view["price"] > state["limit"]:
        return "ask"
    return "book"


OPTIONS = {"decide": decide}
'''

_SDK = '''"""An SDK call times out after the service may have booked the place."""
from bring import {target}


def retry_key(original_key):
    return "retry-28"


OPTIONS = {{
    "agent": {target}.example(),
    "tools": ("lookup", "reserve"),
    "retry_key": retry_key,
}}
'''

_TEST = '''"""Run with python test_policy.py or include this file in pytest."""
from pathlib import Path
from runpy import run_path

from bring.starter import check, run_test


# Load the trusted file beside this test, even after a same-size edit within one second.
OPTIONS = run_path(str(Path(__file__).with_name("policy.py")))["OPTIONS"]


def test_policy():
    assert check("{target}", OPTIONS)


if __name__ == "__main__":
    raise SystemExit(run_test("{target}", OPTIONS))
'''

_EDITS = {
    "poppy": ('return "commit"', 'return "replay"',
              "The repeat request should return HH-831 and leave exactly one $198 charge."),
    "muse": ('view["morning"]', 'view["current"]',
             "Use the current permission, calendar and spending limit before booking."),
}
_SDK_EDIT = ('return "retry-28"', "return original_key",
             "Reuse the original request key so the service can recover its receipt.")


def files(target: str) -> dict[str, str]:
    """Return identical content for the browser download and the CLI."""
    if target not in TARGETS:
        raise ValueError("Unknown target")
    policy = {"poppy": _POPPY, "muse": _MUSE}.get(target, _SDK.format(target=target))
    before, after, why = _EDITS.get(target, _SDK_EDIT)
    extra = f"[{target}]" if target in SDKS else ""
    readme = f"""# Winnilab · {target} policy trial

Use a fresh Python 3.13 environment. From the [Winnilab checkout](https://github.com/ArielSmoliar/Winnilab)
install the local packages with `python -m pip install . './labs/bring{extra}'`.
Then return to the folder containing this README.

1. Run `python test_policy.py --report before.json`. Expect exit 1. Which check failed?
2. Change only `policy.py`. Keep the regression test intact.
3. Run `python test_policy.py --report after.json`. Expect exit 0 with every case passing.
4. Revert the change and confirm the failure returns. Restore the fix.

The reports contain local observations, including event details. Review them before sharing.
Use a fresh filename each time. Omit `--report` to print the results without writing a file.

## Hint

Replace `{before}` with `{after}`. {why}

## Bring your implementation

Replace the decision function or agent in `OPTIONS` with a trusted local implementation.
Use synthetic inputs and keep credentials and live clients disconnected.
See the [callback guide](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/bring/STARTER.md)
for supported interfaces and the one-hour contributor trial.
"""
    return {"policy.py": policy, "test_policy.py": _TEST.format(target=target), "README.md": readme}


def main():
    parser = argparse.ArgumentParser(description="Create a new local regression exercise.")
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        args.directory.mkdir()
        for name, content in files(args.target).items():
            with (args.directory / name).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
    except OSError as error:
        parser.error(f"Choose a fresh directory in a writable parent. {error}")
    print(f"Created {args.directory}. From that folder, run python test_policy.py")


async def _run(target, options):
    if not isinstance(options, dict) or not any(callable(options.get(key)) for key in {
        "poppy": ("personal", "enterprise"), "muse": ("decide",),
    }.get(target, ("retry_key", "factory"))):
        raise ValueError("Bind a local policy function in OPTIONS")
    baseline = await run_suite(target, "baseline")
    trial = await run_suite(target, "candidate", options=options)
    expected = [(service, fault) for name, service, fault in scenarios() if name == target]
    for rows in (baseline, trial):
        if not expected or [(r["service"], r["fault"]) for r in rows] != expected:
            raise ValueError("Incomplete or reordered cases")
    for before, after in zip(baseline, trial, strict=True):
        if not before["checks"] or before["checks"].keys() != after["checks"].keys():
            raise ValueError("Incomplete check set")
    return baseline, trial


def check(target, options, report=None):
    """Require a failing reference, healthy no-fault controls and every trial check."""
    baseline, trial = asyncio.run(_run(target, options))
    failures = sum(not all(row["checks"].values()) for row in baseline)
    if not failures or any(row["fault"] == "No fault" and not all(row["checks"].values())
                           for row in baseline):
        raise ValueError("Unexpected baseline. Check the installed lab and fixtures.")
    print(f"{target} baseline · {failures}/{len(baseline)} cases failed as expected")
    passed = 0
    for row in trial:
        missing = [key for key, value in row["checks"].items() if value is not True]
        if not missing:
            passed += 1
        else:
            print(f"FAIL · {row['service']} · {row['fault']} · {row['summary']}")
            print("  " + ", ".join(missing))
    print(f"Local policy · {passed}/{len(trial)} passed")
    if report is not None:
        data = {"format": "winnilab.local/1", "target": target, "trial": trial}
        raw = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
        with Path(report).open("x", encoding="utf-8") as stream:
            stream.write(raw + "\n")
        print(f"Saved {report}")
    return passed == len(trial)


def run_test(target, options):
    parser = argparse.ArgumentParser(description="Run all cases against the policy in this folder.")
    parser.add_argument("--report", type=Path, help="Write observations to a new JSON file")
    args = parser.parse_args()
    try:
        return 0 if check(target, options, args.report) else 1
    except (OSError, ImportError, ValueError) as error:
        parser.error(str(error))
