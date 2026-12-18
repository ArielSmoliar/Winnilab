"""Test a separate application through the CLI, with no Winnilab imports in the app."""
import json
import os
from pathlib import Path
import py_compile
import socket
import subprocess
import sys

import pytest

import bring

ORDER = {"key": "cohort-G", "trip": "island", "seats": 2}
LOST = {"kind": "lost_reply", "operation": "reserve", "attempt": 1, "delay_ms": 150}
CONFIG = {
    "agent": "tour_desk:book", "url_param": "endpoint", "model": "scripted",
    "tools": {"find_trip": "lookup", "book_trip": "reserve"},
    "kwargs": {}, "fault": LOST, "expected": ORDER,
}

APP = '''
import inspect
import json
from pathlib import Path
from urllib.request import Request, urlopen

TOOLS = ("book_trip", "find_trip")

def book(endpoint, retry=True):
    Path("invoked").touch()
    def call(name):
        body = json.dumps({"trip": "island", "seats": 2, "key": "cohort-G"}).encode()
        request = Request(endpoint + "/" + name, body, {"Content-Type": "application/json"})
        with urlopen(request, timeout=2) as response:
            return json.load(response)

    first = call("book_trip")
    if first["status"] == "confirmed":
        return first
    if retry:
        return call("book_trip")
    return call("find_trip")

def book_trip(seats: int, key: str, trip: str) -> dict:
    raise AssertionError("Live write")

def find_trip(trip: str, *, key: str, seats: int = 2) -> dict:
    raise AssertionError("Live read")

def local(actions):
    Path("invoked").touch()
    for fn in (book_trip, find_trip):
        assert inspect.signature(actions[fn.__name__]) == inspect.signature(fn)
    actions["book_trip"](2, "cohort-G", "island")
    return actions["find_trip"]("island", key="cohort-G")
'''


@pytest.fixture
def project(tmp_path):
    (tmp_path / "tour_desk.py").write_text(APP)
    (tmp_path / "tests").mkdir()
    return tmp_path


def invoke(project, config=CONFIG, *, code=0, preview=False, output="trial.json"):
    config_path = project / "tests" / "case.json"
    config_path.write_text(config if isinstance(config, str) else json.dumps(config))
    args = ["preview" if preview else "run", "tests/case.json"]
    if not preview:
        args.extend(["--report", output])
    env = dict(os.environ, PYTHONPATH=str(Path(bring.__file__).resolve().parents[1]))
    result = subprocess.run([sys.executable, "-m", "bring.connect", *args], cwd=project,
                            capture_output=True, text=True, env=env, timeout=15)
    assert result.returncode == code, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    if code == 2:
        assert result.stderr.strip()
        return result.stderr
    if preview:
        return json.loads(result.stdout)
    report = json.loads((project / output).read_text())
    assert report["verdict"] == {0: "pass", 1: "fail", 3: "inconclusive"}[code]
    return report


def test_application_controls_retry_and_evidence_repeats(project):
    assert invoke(project, preview=True) == CONFIG
    assert not (project / "invoked").exists()
    assert invoke(project, dict(CONFIG, fault=None))["ledger"] == [dict(ORDER, receipt="R-1")]
    broken = invoke(project, code=1, output="broken.json")
    assert [row["receipt"] for row in broken["ledger"]] == ["R-1", "R-2"]
    assert broken["fired"] and not broken["checks"]["One reservation"]
    fixed = dict(CONFIG, kwargs={"retry": False})
    result = invoke(project, fixed, output="fixed.json")
    assert result["fired"] and all(result["checks"].values())
    assert result["ledger"] == [dict(ORDER, receipt="R-1")]
    assert [e["operation"] for e in result["events"] if e["kind"] == "request"] == [
        "reserve", "lookup"]
    assert result == invoke(project, fixed, output="repeat.json")
    assert (project / "tour_desk.py").read_text() == APP


def test_configured_fault_must_fire(project):
    result = invoke(project, dict(CONFIG, fault=dict(LOST, attempt=2)), code=3)
    assert not result["fired"] and all(result["checks"].values())


def test_map_tools_by_name_and_preserve_call_signatures(project):
    config = dict(CONFIG, agent="tour_desk:local", tools_param="actions")
    del config["url_param"]
    assert invoke(project, config)["ledger"] == [dict(ORDER, receipt="R-1")]


@pytest.mark.parametrize("override", [
    {"tools": {"find_trip": "lookup", "wrong": "reserve"}},
    {"tools": {"find_trip": "lookup"}},
    {"kwargs": {"endpoint": "inactive"}},
    {"tools_param": "actions"},
    {"model": "live"},
    {"fault": dict(LOST, attempt=True)},
    {"expected": dict(ORDER, trip="broken\n")},
    {"expected": dict(ORDER, seats=2**53)},
])
def test_reject_invalid_setup_before_execution(project, override):
    invoke(project, CONFIG | override, code=2)
    assert not (project / "invoked").exists()
    assert not (project / "trial.json").exists()


def test_duplicate_config_and_report_overwrite_are_rejected(project):
    invoke(project, '{"agent":"wrong",' + json.dumps(CONFIG)[1:], code=2)
    report = project / "trial.json"
    report.write_text("previous result")
    invoke(project, code=2)
    assert report.read_text() == "previous result"
    assert not (project / "invoked").exists()


def test_ledger_and_receipt_must_agree_with_order(project):
    bad_order = dict(CONFIG, fault=None, expected=dict(ORDER, seats=1))
    assert not invoke(project, bad_order, code=1)["checks"]["Correct order"]
    (project / "tour_desk.py").write_text(APP + '''
def fabricate(endpoint):
    book(endpoint)
    return {"status": "confirmed", "receipt": "wrong"}
''')
    fake = dict(CONFIG, fault=None, agent="tour_desk:fabricate")
    assert not invoke(project, fake, code=1, output="fake.json")["checks"]["Matching receipt"]


@pytest.mark.parametrize("preview", [False, True])
def test_even_caught_network_attempt_at_import_fails_closed(project, preview):
    # Use a second loopback port. No external requests, even if the guard fails.
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        (project / "tour_desk.py").write_text(APP + f'''
import socket
try:
    socket.create_connection({other.getsockname()!r}, timeout=1)
except OSError:
    pass
''')
        assert "network" in invoke(project, code=2, preview=preview).lower()
    assert not (project / "trial.json").exists()


def test_rapid_policy_edit_beats_timestamp_cache(project):
    script = project / "tour_desk.py"
    stamp = script.stat()
    py_compile.compile(str(script), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
    script.write_text(APP.replace("retry=True", "retry=None"))
    os.utime(script, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert script.stat().st_size == stamp.st_size
    assert invoke(project)["ledger"] == [dict(ORDER, receipt="R-1")]


def test_application_exit_is_not_a_passing_result(project):
    (project / "tour_desk.py").write_text("def book(endpoint): raise SystemExit(0)")
    assert "SystemExit" in invoke(project, CONFIG, code=2)
    assert not (project / "trial.json").exists()
