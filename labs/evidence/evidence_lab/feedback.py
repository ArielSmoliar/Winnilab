"""Offline CI evidence for one Studio replay. No raw provider fields leave the verifier."""
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

from winnilab import bundle
from winnilab.cli import _publish

from .incident import read
from . import studio_replay

FORMAT = "winnilab-studio-result/1"
VERDICTS = ("pass", "fail", "invalid", "inconclusive")
BRANCHES = ("baseline", "repair")


def _hash(data):
    return sha256(bundle.canonical(data)).hexdigest()


def _reason(replay, branch, code):
    if code == 2:
        return "invalid-or-changed-evidence"
    if replay["fidelity"] != "verified":
        return "unresolved-service-evidence"
    if not replay["fault_activated"]:
        return "required-fault-missed"
    if code == 3:
        return "unconfirmed-outcome"
    if code == 1:
        return "duplicate-effect" if len(replay[branch]["ledger"]) > 1 else "receipt-mismatch"
    return "one-confirmed-effect"


def evaluate(report, trace, ledger=None, *, branch="repair", **options):
    """Always rebuild from the trusted source pair, including on a repeat import."""
    if branch not in BRANCHES:
        raise ValueError("Unknown regression branch")
    try:
        replay = studio_replay.verify(read(report), read(trace),
                                      read(ledger) if ledger is not None else None, **options)
    except ValueError:
        # A malformed report can include arbitrary text, paths, XML and secrets.
        replay = None
    code = studio_replay.status(replay, branch) if replay else 2
    op = replay["observed"] if replay else None
    dispute = replay["first_dispute"] if replay else None
    reason = _reason(replay, branch, code)
    evidence = replay or dict(format="winnilab-studio-rejection/1", reason=reason)
    row = dict(format=FORMAT, branch=branch,
               scenario=f'late-commit-{op["unit"]}' if op else "unknown",
               source_ref="op-" + _hash(op) if op else None,
               fault_activated=replay["fault_activated"] if replay else None,
               replay_fidelity=replay["fidelity"] if replay else "invalid",
               verdict=VERDICTS[code], reason=reason, exit_code=code,
               first_disputed_event=dispute["event"] if dispute else None,
               local_evidence="evidence.json", evidence_sha256=_hash(evidence))
    return row, evidence


def junit(row):
    """A business failure, invalid input and missing evidence have distinct JUnit states."""
    verdict = row["verdict"]
    suite = ET.Element("testsuite", name="winnilab.studio", tests="1",
                       failures=str(int(verdict == "fail")), errors=str(int(verdict == "invalid")),
                       skipped=str(int(verdict == "inconclusive")))
    props = ET.SubElement(suite, "properties")
    for name, value in row.items():
        text = value if isinstance(value, str) else bundle.canonical(value).decode()
        ET.SubElement(props, "property", name=name, value=text)
    case = ET.SubElement(suite, "testcase", classname=row["scenario"], name=row["branch"])
    if verdict != "pass":
        tag = {"fail": "failure", "invalid": "error", "inconclusive": "skipped"}[verdict]
        ET.SubElement(case, tag, message=row["reason"]).text = row["reason"]
    return ET.tostring(suite, encoding="utf-8", xml_declaration=True)


def export(directory, report, trace, ledger=None, **options):
    """Create a private directory. Publish the completion marker result.json last."""
    row, evidence = evaluate(report, trace, ledger, **options)
    folder = Path(directory)
    folder.mkdir(mode=0o700)
    _publish(folder / "evidence.json", bundle.canonical(evidence))
    _publish(folder / "junit.xml", junit(row))
    _publish(folder / "result.json", bundle.canonical(row))
    return row


def checked_result(directory, trace, ledger=None, **options):
    """Select the scenario and branch outside the saved directory before delivery."""
    folder = Path(directory)
    row, _ = evaluate(folder / "evidence.json", trace, ledger, **options)
    if row["exit_code"] == 2 or bundle.canonical(read(folder / "result.json")) != bundle.canonical(row):
        raise ValueError("Invalid or stale result. Re-export from the reviewed sources")
    return row
