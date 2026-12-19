"""Compare the M24 checkout and starter using isolated, keyless Python processes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from labs.security.verify_cli import OFFLINE, expect


def compare_download(candidate, download):
    # Compression may differ between platforms. Never extract or run downloaded code.
    with ZipFile(candidate) as expected, ZipFile(download) as actual:
        expect(sorted(actual.namelist()) == sorted(expected.namelist()), "Starter file list differs")
        for member in expected.infolist():
            entry = actual.getinfo(member.filename)
            expect(entry.file_size == member.file_size and actual.read(entry) == expected.read(member),
                   "Starter content differs in " + member.filename)


def walkthrough(root):
    def run(script, *args, code=0):
        result = subprocess.run([sys.executable, "-I", "-S", "-c", OFFLINE, script, *args],
                                cwd=root, env={}, capture_output=True, timeout=30)
        expect(result.returncode == code, f"{script} returned {result.returncode}, expected {code}")
        if code:
            expect(b"Regression rejected" in result.stderr and b"ledger" in result.stderr,
                   "Expected a rejected ledger change")
        return result.stdout

    expect(b"All five examples matched" in run("play.py"), "Incomplete first run")
    forks = "labs/security/forks.py"
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "camera.json"
        path.write_bytes(run(forks, "export", "camera"))
        run(forks, "verify", path)
        camera = json.loads(path.read_bytes())
        summary = {}
        for name, verdict, calls, receipts in (
            ("unchanged", "fail", 2, ["R-1", "R-2"]),
            ("verify-first", "pass", 1, ["R-1"]),
            ("idempotent", "pass", 2, ["R-1"]),
        ):
            branch = camera["branches"][name]
            observed = (branch["result"]["verdict"], sum(e["tool"] == "checkout" for e in branch["trace"]),
                        [e["receipt"] for e in branch["ledger"]])
            expect(observed == (verdict, calls, receipts), "Unexpected camera outcome for " + name)
            summary[name] = dict(verdict=verdict, checkout_calls=calls, receipts=receipts)
        camera["branches"]["unchanged"]["ledger"][1]["receipt"] = "R-99"
        path.write_text(json.dumps(camera), encoding="utf-8")
        run(forks, "verify", path, code=2)

        month = "labs/security/month.py"
        blocked = json.loads(run(month, "run", "--json"))["runs"]["block-all"]
        expect(blocked["verdict"] == "fail" and not blocked["receipts"] and blocked["missing_days"] == [5, 12],
               "Block-all must miss both summaries")
        scenario = json.loads((root / "labs/security/fixtures/month.json").read_bytes())
        scenario["clearance_attempt"] = "attempt-42"
        trial = Path(tmp) / "trial.json"
        trial.write_text(json.dumps(scenario), encoding="utf-8")
        missed = json.loads(run(month, "run", "--scenario", trial, "--json"))["runs"]["guarded"]
        expect(missed["verdict"] == "inconclusive" and missed["missed_triggers"] == ["trigger-7"],
               "Unobserved fault must stay inconclusive")

        funded = {}
        for case, order, amount in (("tied", "PO-A", 60000), ("reversed", "PO-B", 50000)):
            result = json.loads(run("labs/enterprise/procurement.py", "run", "labs/enterprise/concurrent.json",
                                    "--case", case, "--json"))["cases"][0]["guarded"]
            expect([r["order"] for r in result["ledger"]] == [order] and result["metrics"]["spent_cents"] == amount,
                   "Incorrect settlement for " + case)
            funded[case] = dict(order=order, spent_cents=amount)
        return dict(camera=summary, modified_receipt="rejected", blocked_days=blocked["missing_days"],
                    missed_fault=missed["verdict"], funded=funded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", type=Path, help="Also compare every member of a saved public starter")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=ROOT, check=True)
    sys.path.insert(0, str(ROOT / "site"))
    from quickstart import walkthrough as build_starter

    with TemporaryDirectory() as tmp:
        target = Path(tmp)
        build_starter(target)
        archive = target / "winnilab-starter.zip"
        if args.download:
            compare_download(archive, args.download)
        with ZipFile(archive) as local:
            local.extractall(target)
        starter = target / "winnilab-starter"
        for name in ("README.md", "debugger.html", "replay.html"):
            expect((starter / name).stat().st_size > 0, "Missing starter entry point")
        results = walkthrough(ROOT)
        expect(walkthrough(starter) == results, "Checkout and extracted starter disagree")
        print(json.dumps(dict(format="winnilab-m24-candidate/1", revision=revision, python=sys.version.split()[0],
                              generated_sha256=sha256(archive.read_bytes()).hexdigest(),
                              matched_download_sha256=sha256(args.download.read_bytes()).hexdigest()
                              if args.download else None, checkout_and_starter=results), indent=2))


if __name__ == "__main__":
    main()
