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


def generate(project, *args, code=0):
    env = dict(os.environ, PYTHONPATH=str(Path(bring.__file__).resolve().parents[1]))
    proc = subprocess.run([sys.executable, "-m", "bring.connect", "init", *args],
                          cwd=project, capture_output=True, text=True, env=env, timeout=15)
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr
    assert not (project / "invoked").exists()
    return proc.stderr if code else proc.stdout


def test_downloadable_shopping_adapter(project):
    source = Path(__file__).resolve().parents[3] / "examples/shopping_adapter.py"
    (project / source.name).write_bytes(source.read_bytes())
    generate(project, "shopping_adapter:run", "--fault", "lost_reply", "--out", "camera-trial.json")
    case = json.loads((project / "camera-trial.json").read_text())
    assert invoke(project, case, preview=True) == case
    result = invoke(project, case)
    assert result["fired"] and all(result["checks"].values())
    assert result["ledger"] == [dict(key="order-42", trip="harbor", seats=1, receipt="R-1")]
    assert [event["operation"] for event in result["events"] if event["kind"] == "request"] == [
        "reserve", "lookup"]


PILOT = '''
async def run(service_base_url, *, key, trip, seats, mode="standard"):
    Path("invoked").touch()
    assert mode == "standard"
    data = json.dumps(dict(key=key, trip=trip, seats=seats)).encode()
    req = Request(service_base_url + "/reserve", data, {"Content-Type":"application/json"})
    with urlopen(req, timeout=2) as response:
        return json.load(response)
'''


def test_generated_order_supplies_only_required_named_arguments(project):
    (project / "desk.py").write_text(APP.split("TOOLS =")[0] + PILOT)
    args = ["desk:run", "--key", ORDER["key"], "--trip", ORDER["trip"], "--seats", "2",
            "--out", "new/tests/order.json"]
    generate(project, *args)
    path = project / "new/tests/order.json"
    config = json.loads(path.read_text())
    assert config["url_param"] == "service_base_url"
    assert config["expected"] == ORDER and config["kwargs"] == {} and config["fault"] is None
    assert "already exists" in generate(project, *args, code=2)
    assert json.loads(path.read_text()) == config
    del config["kwargs"]
    assert invoke(project, config, preview=True) == config
    assert not (project / "invoked").exists()
    assert invoke(project, config, output="normal.json")["ledger"] == [dict(ORDER, receipt="R-1")]
    wrong = invoke(project, dict(config, kwargs={"seats": 3}), code=1, output="wrong.json")
    assert wrong["ledger"][0]["seats"] == 3 and not wrong["checks"]["Correct order"]


def test_preserve_defaults_and_catch_all_kwargs(project):
    (project / "tour_desk.py").write_text(APP + """
def custom(endpoint, key="default", **kwargs):
    assert key == "default" and kwargs == {}
    return book(endpoint)
""")
    invoke(project, dict(CONFIG, agent="tour_desk:custom", fault=None))


def test_signature_hints_recovery_and_aliases(project):
    (project / "tour_desk.py").write_text(APP + """
def choose(endpoint, *, policy, cabin, seats):
    assert policy == "single" and cabin == "C" and seats == 2
    return book(endpoint)
""")
    args = ["tour_desk:choose", "--reserve", "book_trip", "--lookup", "find_trip", "--seats", "2",
            "--trip", "island", "--key", "cohort-G"]
    error = generate(project, *args, code=2)
    assert all(k in error for k in ("policy", "cabin", "--kwargs", "tour_desk:choose"))
    assert not (project / "trial.json").exists()
    generate(project, *args, "--kwargs", '{"policy":"single","cabin":"C"}')
    case = json.loads((project / "trial.json").read_text())
    error = invoke(project, dict(case, url_param="not_endpoint"), preview=True, code=2)
    assert "not_endpoint" in error and "endpoint" in error and "url_param" in error
    invoke(project, case, output="result.json")


def test_in_process_generation_and_ambiguous_injection(project):
    (project / "tour_desk.py").write_text(APP + """
def mixed(url, tools=None): pass
def positional(url, /): pass
""")
    error = generate(project, "tour_desk:mixed", code=2)
    assert "--url-param" in error and "--tools-param" in error
    generate(project, "tour_desk:positional", "--url-param", "url",
             "--reserve", "book_trip", "--lookup", "find_trip", code=2)
    generate(project, "tour_desk:local", "--reserve", "book_trip", "--lookup", "find_trip",
             "--key", "cohort-G", "--trip", "island", "--seats", "2")
    case = json.loads((project / "trial.json").read_text())
    assert case["tools_param"] == "actions"
    invoke(project, case, output="out.json")


@pytest.mark.parametrize("kind", ["lost_reply", "stale_read", "before_commit", "delayed_reply"])
def test_init_fault_parameters(project, kind):
    args = ["tour_desk:book", "--reserve", "book_trip", "--lookup", "find_trip", "--fault", kind]
    if kind == "delayed_reply":
        assert "--delay-ms" in generate(project, *args, code=2)
        args += ["--delay-ms", "101"]
    generate(project, *args)
    config = json.loads((project / "trial.json").read_text())
    assert config["fault"]["operation"] == ("lookup" if kind == "stale_read" else "reserve")
    assert ("delay_ms" in config["fault"]) == (kind == "delayed_reply")
    assert invoke(project, config, preview=True) == config


def test_init_guards_import(project):
    (project / "danger.py").write_text("""
import socket
socket.getaddrinfo("example.invalid", 443)
def call(url): pass
""")
    assert "network" in generate(project, "danger:call", code=2).lower()
    assert not (project / "trial.json").exists()
