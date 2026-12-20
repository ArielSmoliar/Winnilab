"""Diagnose the local connector, save a camera failure or test the current callback."""
import argparse
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from importlib.util import find_spec
import os
from pathlib import Path
import shlex
import sys


INSTALL = "python -m pip install ./Winnilab ./Winnilab/labs/bring"
PREPARE = ("winnilab-connect camera shopper:retry --report retry.json\n"
           "winnilab-camera export retry.json --out camera-case.json")
EXTRAS = {"adk": "google.adk", "openai": "agents", "anthropic": "anthropic", "mcp": "mcp"}


class SetupError(ValueError):
    pass


def environment(extra=None):
    if sys.version_info[:2] != (3, 13):
        raise SetupError("Use the tested Python 3.13 connector environment. Run\n"
                         "python3.13 -m venv .venv\n. .venv/bin/activate\n" + INSTALL)
    if not find_spec("bring") or not find_spec("winnilab") or not find_spec("bring.shopping"):
        raise SetupError("Missing connector or core package. From beside the checkout run\n" + INSTALL)
    if extra:
        try:
            found = find_spec(EXTRAS[extra])
        except ModuleNotFoundError:
            found = None
        if not found:
            raise SetupError(f"Missing {extra} extra. Run\n"
                             f"python -m pip install './Winnilab/labs/bring[{extra}]'")


def regression(shopping):
    """Only this public example can be exported. Never serialize arbitrary agent data."""
    return dict(format="winnilab.camera-regression/1", scenario_id=shopping.SCENARIO,
                scenario_version=shopping.VERSION, task=shopping.TASK.copy(), initial_stock=4,
                checkpoint=dict(after_call=2, committed=["R-1"], remaining=3,
                                replies=[{"status": "timeout"}, {"receipt": None, "available": None}]),
                failure=dict(action="checkout", receipts=["R-1", "R-2"], remaining=2),
                expected=dict(purchases=1, receipt="R-1", remaining=3))


def read(path):
    from winnilab import bundle
    try:
        with path.open("rb") as stream:
            return bundle.decode(stream.read(bundle.MAX_BYTES + 1))
    except (ValueError, OSError) as exc:
        raise SetupError(f"Missing or invalid {path.name}. Check the project folder or use "
                         "fresh filenames to recreate the fixture. Run\n" + PREPARE) from exc


def checkout_sequence(report):
    # Ignore read-only discovery before the checkout that starts the experiment.
    calls = report["calls"]
    start = next((i for i, call in enumerate(calls) if call["tool"] == "checkout"), len(calls))
    return calls[start:]


@contextmanager
def trusted_code():
    # Callbacks can print private text or raise SystemExit(0). Neither is a verdict.
    try:
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            yield
    except (SystemExit, Exception) as exc:
        raise SetupError("Check the trusted callback and its offline dependencies. "
                         "Use a module:function accepting order, item, qty, checkout and "
                         "find_order as keywords. Try winnilab-camera doctor shopper:verify") from exc


def export(path, dest, shopping):
    from winnilab import bundle
    from winnilab.cli import _publish
    report = read(path)
    shopping.verify(report)
    record = regression(shopping)
    if (report["normal"] or report["idempotent"] or not report["exposed"]
            or [c["tool"] for c in checkout_sequence(report)[:3]] != ["checkout", "find_order", "checkout"]
            or report["result"]["receipt"] != "R-2"
            or [r["receipt"] for r in report["ledger"]] != record["failure"]["receipts"]
            or report["remaining"] != record["failure"]["remaining"]):
        raise SetupError("Expected the unprotected duplicate with two receipts. Run\n" + PREPARE)
    _publish(dest, bundle.canonical(record) + b"\n")
    print("Saved the camera regression. Run")
    print(shlex.join(["winnilab-camera", "check", "shopper:verify", "--case", str(dest)]))


def validate(agent, shopping):
    from bring.connect import _entry
    try:
        module, _ = _entry(agent)
    except ValueError as exc:
        raise SetupError("Use module:function. Try winnilab-camera doctor shopper:verify") from exc
    location = Path(*module.split("."))
    if not location.with_suffix(".py").is_file() and not (location / "__init__.py").is_file():
        raise SetupError(f"Cannot find {module} in this project. Run from the folder containing "
                         "the code. For the sample, from beside the checkout run\n"
                         "cp -n Winnilab/examples/shopper.py .\nwinnilab-camera doctor shopper:verify")
    print("Importing trusted local code to check its signature. The doctor does not call the agent.",
          flush=True)
    with trusted_code():
        shopping.validate_agent(agent)


def check(agent, record, shopping):
    results = []
    for normal in (False, True):
        with trusted_code():
            report = shopping.run(agent, normal=normal)
        shopping.verify(report)
        exp = record["expected"]
        matched = (report["effects"] == exp["purchases"] and report["remaining"] == exp["remaining"]
                   and [r["receipt"] for r in report["ledger"]] == [exp["receipt"]]
                   and report["result"]["receipt"] == exp["receipt"])
        outcome = "pass" if matched else "fail"
        if not normal:
            prefix = [c["reply"] for c in checkout_sequence(report)[:record["checkpoint"]["after_call"]]]
            if not report["exposed"] or prefix != record["checkpoint"]["replies"]:
                outcome = "inconclusive"
        results.append(outcome)
        print(outcome.upper(), "normal" if normal else "lost reply and stale lookup",
              "· purchases", report["effects"], "· returned", report["result"]["receipt"])
    if "inconclusive" in results:
        print("The checkpoint was missed. Check for a checkout followed immediately by a lookup.")
        return 3
    if "fail" in results:
        print("Expected one purchase and confirmation R-1. Inspect both receipts before retrying.")
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("doctor", "check"):
        command = commands.add_parser(name, help="Inspect trusted local code" if name == "doctor"
                                      else "Rerun trusted code on the fault and normal control")
        command.add_argument("agent", metavar="module:function")
        command.add_argument("--extra", choices=EXTRAS)
        command.add_argument("--case", type=Path, required=name == "check")
    save = commands.add_parser("export", help="Verify a duplicate report and save a minimal fixture")
    save.add_argument("report", type=Path)
    save.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        environment(getattr(args, "extra", None))
        from bring import shopping
        from winnilab import bundle
        if args.action == "export":
            export(args.report, args.out, shopping)
            return 0
        if args.case:
            record = read(args.case)
            if bundle.canonical(record) != bundle.canonical(regression(shopping)):
                raise SetupError("Changed or incompatible camera case. Restore the reviewed fixture "
                                 "or regenerate it with fresh paths. Run\n" + PREPARE)
        validate(args.agent, shopping)
        if args.action == "doctor":
            print("READY · checkout and find_order can be injected. No order submitted.")
            return 0
        return check(args.agent, record, shopping)
    except (ValueError, OSError, ImportError) as exc:
        print("SETUP", exc, file=sys.stderr)
    except Exception as exc:
        print("SETUP", type(exc).__name__, "in trusted code. Check the callback locally.",
              file=sys.stderr)
    retry = sys.argv[1:] if argv is None else argv
    print("Retry with", shlex.join(["winnilab-camera", *map(str, retry)]), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
