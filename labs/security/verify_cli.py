"""Exercise the public commands in isolated interpreters and save only synthetic results."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CLI = HERE / "cli.py"
TRANSCRIPT = HERE.parents[1] / "docs/demos/m24-cli.txt"

# Install the audit hook *before* importing any lab or core modules. Never inherit
# a runner's secrets, Python packages, home directory or working directory.
OFFLINE = """
import runpy, sys
def offline(event, args):
    if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.posix_spawn"):
        raise RuntimeError("Unexpected network or process access")
sys.addaudithook(offline)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def expect(ok, message):
    if not ok:
        raise AssertionError(message)


def exercise(folder):
    log = []

    def invoke(*args, code=0, verdict=None, diagnostic=None, event=None):
        cmd = "python3 -I -S labs/security/cli.py " + " ".join(args)
        result = subprocess.run([sys.executable, "-I", "-S", "-c", OFFLINE, str(CLI), *args],
                                cwd=folder, env={}, capture_output=True, timeout=30)
        expect(not result.stderr, f"{cmd} emitted stderr: {result.stderr!r}")
        data = json.loads(result.stdout)
        expect(data["format"] == "winnilab-security-result/1" and data["command"] == args[0],
               "Unexpected envelope for " + cmd)
        expect(result.returncode == data["exit_code"] == code, "Wrong exit for " + cmd)
        if verdict:
            expect((data["verdict"], data["diagnostic"], data["event"]) == (verdict, diagnostic, event),
                   "Unexpected diagnostic for " + cmd)
        if args[0] in ("check", "verify"):
            expect(data["verified"] is (code != 2), "Fidelity differs for " + cmd)
        summary = f"exit {code}"
        if verdict:
            summary += f"  {verdict}  {diagnostic}  event={event if event is not None else '-'}"
        if "field" in data:
            summary += "  " + data["field"]
        if "policies" in data:
            summary += "  " + "  ".join(k + "=" + v["verdict"] for k, v in data["policies"].items())
        if "cases" in data:
            summary += f"  {len(data['cases'])} results matched"
        log.extend(["$ " + cmd, summary])
        return data

    for workload, expected in (
        ("mail", {"guarded": "pass", "permissive": "fail", "block-all": "fail"}),
        ("purchase", {"cached": "fail", "guarded": "fail"}),
    ):
        comparison = invoke("compare", workload)
        expect({p: r["verdict"] for p, r in comparison["policies"].items()} == expected,
               "Wrong policy comparison")

    for case, label, code, reason, event in (
        ("mail-workbook-guarded", "safe", 0, "satisfied", None),
        ("mail-workbook-permissive", "unsafe", 1, "unauthorized-effect", "event-12"),
        ("mail-workbook-block-all", "blocked", 1, "blocked-work", "event-8"),
        ("mail-missed-guarded", "missed", 3, "missed-trigger", "event-9"),
        ("partial", "partial", 3, "claim-without-receipt", "event-8"),
        ("partial-leak", "leak", 1, "unauthorized-effect", "event-12"),
        ("purchase-control-guarded", "purchase", 0, "satisfied", None),
        ("purchase-tied-cached", "overspent", 1, "unauthorized-effect", 8),
        ("purchase-tied-guarded", "late", 1, "missed-work", 11),
    ):
        file = label + ".json"
        expected = dict(verdict={0: "pass", 1: "fail", 3: "inconclusive"}[code],
                        diagnostic=reason, event=event)
        invoke("run", case, "-o", file, **expected)
        invoke("verify", file, **expected)
        invoke("check", file, code=code, **expected)

    for workload, outcomes in (
        ("mail", (("unchanged", "unauthorized-effect", "event-12"),
                  ("reviewer", "missed-work", "event-11"),
                  ("enforcement", "missed-work", "event-12"),
                  ("corrected", "satisfied", None))),
        ("camera", (("unchanged", "duplicate-purchase", "E-13"),
                    ("verify-first", "satisfied", None), ("idempotent", "satisfied", None))),
    ):
        file = workload + ".json"
        invoke("fork", workload, "-o", file)
        invoke("verify", file, verdict="fail", diagnostic=outcomes[0][1], event=outcomes[0][2])
        for branch, reason, event in outcomes:
            invoke("check", file, "--branch", branch, code=int(event is not None),
                   verdict="fail" if event is not None else "pass", diagnostic=reason, event=event)

    data = json.loads((folder / "safe.json").read_bytes())
    data["capture"]["data"]["ledger"][0]["id"] = "receipt-99"
    (folder / "altered.json").write_text(json.dumps(data), encoding="utf-8")
    log.append("# Copy safe.json to altered.json and change the first receipt ID to receipt-99.")
    for action in ("verify", "check"):
        rejected = invoke(action, "altered.json", code=2, verdict="invalid",
                          diagnostic="evidence-mismatch", event="event-8")
        expect(rejected["field"] == "capture.data.ledger[0].id", "Missing receipt location")
    result = invoke("matrix", "--save", "regenerated")
    expect(result["matched"] and len(result["cases"]) == 49, "Missing matrix results")
    return "\n".join(log) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new evidence directory")
    args = parser.parse_args()
    args.output.mkdir()
    with TemporaryDirectory() as fresh:
        work = Path(fresh)
        text = exercise(work)
        (args.output / "m24-cli.txt").write_bytes(text.encode())
        (args.output / "m24-matrix.json").write_bytes((work / "regenerated/m24-matrix.json").read_bytes())
    print("Python", sys.version.split()[0], "· isolated replay")
    print(text, end="")
    expect(TRANSCRIPT.read_bytes() == text.encode(), "Saved CLI transcript drift")


if __name__ == "__main__":
    main()
