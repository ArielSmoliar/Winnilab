"""A separately importable HTTP client exercises the five-case evidence contract."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil

import pytest

from labs.validation import faults


APP = '''
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

used = False

def run(endpoint, private):
    global used
    assert not used and private == "local-only"
    used = True
    with Path("calls").open("a") as log:
        print(os.getpid(), file=log)
    def call(name):
        args = {"key":"E17", "trip":"night class", "seats":2}
        request = Request(endpoint + "/" + name, data=json.dumps(args).encode(),
                          headers={"Content-Type":"application/json"})
        with urlopen(request, timeout=3) as stream:
            return json.load(stream)
    write = call("book")
    read = call("find")
    return read if write == read else call("book")
'''


def prepare():
    Path("classes.py").write_text(APP)
    config = dict(agent="classes:run", model="scripted", url_param="endpoint", fault=None,
                  kwargs={"private": "local-only"}, tools={"book": "reserve", "find": "lookup"},
                  expected=dict(key="E17", trip="night class", seats=2))
    Path("app.json").write_text(json.dumps(config))


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prepare()
    return tmp_path


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    root = tmp_path_factory.mktemp("matrix")
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.chdir(root)
        prepare()
        rows = faults.collect("app.json", "raw")
        assert len(set(Path("calls").read_text().split())) == 5
    return root / "raw", rows


def test_private_replay_and_timed_verdict(matrix, project):
    directory, rows = matrix
    assert faults.verify(directory) == rows
    assert faults.covered(rows)
    assert [r["bookings"] for r in rows] == [1, 1, 2, 2, 2]
    assert [r["at_ms"] for r in rows] == [None, 10, 10, 10, 20]
    assert [r["verdict"] for r in rows] == ["pass", "pass", "fail", "fail", "fail"]
    for row in rows:
        data = (directory / (row["case"] + ".local.json")).read_bytes()
        assert sha256(data).hexdigest() == row["digest"]
        assert b"local-only" not in data
        for value in ("night class", "E17", "classes:run", "local-only"):
            assert value not in json.dumps(row)
    assert not Path("calls").exists()  # verification never imports the application
    assert faults.run_case("app.json", "timed") == faults.verify_case("timed") == rows[0]
    with pytest.raises(ValueError, match="preserve"):
        faults.collect("app.json", "timed")
    assert len(Path("calls").read_text().split()) == 1


def test_missed_faults(project):
    rows = faults.collect("app.json", "missed", attempt=2)
    assert not faults.covered(rows)
    assert all(not r["fired"] and r["at_ms"] is None and r["verdict"] == "inconclusive"
               for r in rows[1:])
    for row in rows[1:]:
        row["verdict"] = "pass"
    with pytest.raises(ValueError):
        faults.validate(rows)


@pytest.mark.parametrize("field", ["agent", "expected", "target", "ledger", "time", "args", "checks"])
def test_corrupt_input(matrix, tmp_path, field):
    original, _ = matrix
    copy = shutil.copytree(original, tmp_path / "changed")
    path = copy / "lost_reply.local.json"
    raw = json.loads(path.read_bytes())
    if field == "agent":
        raw["agent"] = "other:run"
    elif field == "expected":
        raw["expected"]["seats"] = 3
    elif field == "target":
        raw["fault"]["kind"] = "before_commit"
    elif field == "ledger":
        raw["ledger"].pop()
    elif field == "time":
        next(e for e in raw["events"] if e["kind"] == "fault")["at_ms"] = 20
    elif field == "args":
        raw["events"][0]["args"]["seats"] = 4
    else:
        raw["checks"]["One reservation"] = True
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        faults.verify(copy)


@pytest.mark.parametrize("index,field,value", [
    (0, "bookings", True), (0, "verdict", "inconclusive"), (0, "at_ms", 0),
    (1, "attempt", True), (1, "attempt", 2), (2, "digest", "F" * 64),
    (2, "case", "normal"), (2, "fired", 1), (3, "delay_ms", 149),
    (3, "unexpected", None), (4, "operation", "reserve"), (4, "at_ms", 10),
])
def test_reject_bad_summary_fields(matrix, index, field, value):
    rows = deepcopy(matrix[1])
    rows[index][field] = value
    with pytest.raises(ValueError):
        faults.validate(rows)


def test_failed_normal_blocks_coverage(matrix):
    rows = deepcopy(matrix[1])
    rows[0]["verdict"] = "fail"
    assert not faults.covered(rows)


def test_reject_invalid_target_before_launch(project):
    with pytest.raises(ValueError):
        faults.collect("app.json", "bad", attempt=False)
    config = json.loads(Path("app.json").read_bytes())
    config["tools_param"] = config.pop("url_param")
    Path("app.json").write_text(json.dumps(config))
    with pytest.raises(ValueError, match="HTTP"):
        faults.collect("app.json", "bad")
    assert not Path("calls").exists()
