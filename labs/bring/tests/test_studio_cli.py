"""Operate Reliability Studio in a separate project with its own HTTP application."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import bring
from winnilab import bundle

ORDER = {"key": "class-7", "trip": "Evening pottery", "seats": 3}
FAULT = {"kind": "lost_reply", "operation": "reserve", "attempt": 1}

# Neither application variant imports Winnilab. Each uses the project's existing
# HTTP routes and controls its own recovery decision after reconciliation.
APP = '''
import json
from pathlib import Path
from urllib.request import Request, urlopen

def enroll(endpoint, *, reconcile, cohort, subject, places, note):
    Path("executed").touch()
    def post(route):
        body = json.dumps(dict(key=cohort, trip=subject, seats=places)).encode()
        req = Request(endpoint + "/" + route, body, {"Content-Type": "application/json"})
        with urlopen(req, timeout=3) as response:
            return json.load(response)

    enrollment = post("enroll")
    found = post("find_class")
    if enrollment["status"] == "confirmed":
        return enrollment
    if reconcile and found["status"] == "confirmed":
        return found
    return post("enroll")
'''


def configure(project, *, order=ORDER, fault=FAULT, fix=True):
    for name, reconcile in (("baseline", False), ("candidate", fix)):
        config = {
            "agent": "classes:enroll", "url_param": "endpoint", "model": "scripted",
            "tools": {"enroll": "reserve", "find_class": "lookup"},
            "expected": order, "fault": fault,
            "kwargs": {"reconcile": reconcile, "cohort": order["key"], "subject": order["trip"],
                       "places": order["seats"], "note": "test-only-argument"},
        }
        (project / f"{name}.json").write_text(json.dumps(config))


@pytest.fixture
def project(tmp_path):
    (tmp_path / "classes.py").write_text(APP)
    configure(tmp_path)
    return tmp_path


def cli(project, action, *options, code=0):
    # Keep the subprocess in the user's project, including when testing source trees.
    imports = [str(Path(mod.__file__).resolve().parents[1]) for mod in (bring, bundle)]
    proc = subprocess.run(
        [sys.executable, "-m", "bring.studio", action, "baseline.json", "candidate.json", *options],
        cwd=project, timeout=20, capture_output=True, text=True,
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(imports)),
    )
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr, proc.stderr
    if code == 2:
        assert proc.stderr.strip()


def run(project, *options, code=0):
    cli(project, "run", "-o", "regression.json", *options, code=code)
    if not code:
        return json.loads((project / "regression.json").read_bytes())


def check(project, code=0):
    cli(project, "check", "--against", "regression.json", code=code)


def test_external_app_fork_and_ci_reexecution(project):
    report = run(project, "--after", "2", "--html", "studio.html")
    assert report["after"] == 2
    assert report["prefix"] == [
        {"operation": "reserve", "args": ORDER, "reply": {"status": "timeout"}},
        {"operation": "lookup", "args": ORDER, "reply": {"status": "confirmed", "receipt": "R-1"}},
    ]
    assert report["baseline"]["verdict"] == "fail"
    assert report["baseline"]["ledger"] == [dict(ORDER, receipt=r) for r in ("R-1", "R-2")]
    assert report["candidate"]["verdict"] == "pass"
    assert report["candidate"]["ledger"] == [dict(ORDER, receipt="R-1")]
    html = (project / "studio.html").read_text(encoding="utf-8")
    assert report["digest"] in html
    assert "test-only-argument" not in html + json.dumps(report)
    (project / "executed").unlink()
    check(project)
    assert (project / "executed").exists()
    assert (project / "classes.py").read_text() == APP
    # A later change that reintroduces duplicate bookings must invalidate this evidence.
    (project / "classes.py").write_text(APP.replace("if reconcile and", "if False and"))
    check(project, code=2)


@pytest.mark.parametrize("fault,fix,verdict,code", [
    (FAULT, False, "fail", 1),
    (dict(FAULT, attempt=3), True, "inconclusive", 3),
    (None, True, "pass", 0),
])
def test_ci_distinguishes_verified_outcomes(project, fault, fix, verdict, code):
    configure(project, fault=fault, fix=fix)
    report = run(project, "--after", "1")
    assert report["after"] == len(report["prefix"]) == 1
    assert report["candidate"]["verdict"] == verdict
    check(project, code=code)


def test_reject_order_mismatch_before_import(project):
    path = project / "candidate.json"
    candidate = json.loads(path.read_bytes())
    candidate["expected"]["key"] = "other-order"
    path.write_text(json.dumps(candidate))
    run(project, code=2)
    assert not (project / "executed").exists()
    assert not (project / "regression.json").exists()


def test_report_is_evidence_never_a_module_source(project):
    report = run(project)
    target = project / "regression.json"
    report["candidate"]["checks"]["Matching receipt"] = False
    target.write_text(json.dumps(report))
    check(project, code=2)

    # Even a self-consistent rehashed report cannot select what runs locally.
    (project / "foreign.py").write_text('from pathlib import Path\nPath("imported").touch()\n' + APP)
    report["candidate"]["checks"]["Matching receipt"] = True
    for name in ("candidate", "baseline"):
        report[name]["agent"] = "foreign:enroll"
    del report["digest"]
    report["digest"] = sha256(bundle.canonical(report)).hexdigest()
    target.write_text(json.dumps(report))
    check(project, code=2)
    assert not (project / "imported").exists()


def test_standalone_report_embeds_custom_labels_as_data(project):
    marker = "</script><b id=unsafe>Evening</b>"
    configure(project, order=dict(ORDER, trip=marker))
    assert run(project, "--html", "studio.html")["baseline"]["expected"]["trip"] == marker
    assert marker not in (project / "studio.html").read_text(encoding="utf-8")


def test_do_not_run_or_overwrite_existing_review(project):
    target = project / "studio.html"
    target.write_text("reviewed")
    run(project, "--html", "studio.html", code=2)
    assert target.read_text() == "reviewed"
    assert not (project / "executed").exists()
    assert not (project / "regression.json").exists()


def test_agent_exit_cannot_become_green_ci(project):
    run(project)
    (project / "classes.py").write_text("raise SystemExit(0)")
    check(project, code=2)
