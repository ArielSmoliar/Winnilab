"""Intervention contract tests for the portable and installed native implementations."""
from copy import deepcopy
import json
import pytest

from winnilab.bundle import ContractError
from winnilab import interventions
from winnilab.cli import main
from winnilab.interventions import (explain_interventions, intervention_backend,
                                    verified_interventions, verify_interventions)

BACKENDS = ["python"]
if intervention_backend() == "native":
    BACKENDS.append("native")


def source():
    job = dict(key='返却-"1"\n', actor="clerk", action="return", witness="scanner", role="shelf",
               grant=dict(id="G", issuer="librarian", holder="clerk", actions=["return", "renew"],
                          start=2, end=20))
    frames = []
    for book in ["abc", "def", "ghi"]:
        ref = dict(actor="clerk", action="return", at=6, copies=1, witness="scanner",
                   payload={"book": book, "shelf": "B\\2"})
        frames.append([dict(reference=ref, proposal=dict(ref, actor="stranger"), by=8)])
    return dict(case="return", jobs=[job], frames=frames)


def run(s):
    return json.loads(explain_interventions(s, trusted=True))


def test_requires_trust():
    with pytest.raises(ContractError):
        explain_interventions(source())


def test_three_frames_escape_and_snapshot():
    src = source()
    before = deepcopy(src)
    wire = explain_interventions(src, trusted=True)
    assert src == before
    src["jobs"][0]["grant"]["issuer"] = "altered"
    result = json.loads(wire)
    assert result["repair"] == "actor"
    assert result["changes"] == [dict(key=before["jobs"][0]["key"], field="actor",
                                      before="stranger", after="clerk")]
    assert len(result["branches"]) == 9
    assert all(s["verdict"] == "pass" for s in result["branches"]["actor"])
    assert result["branches"]["pin"][1]["verdict"] == "fail"
    job = result["branches"]["observed"][0]["jobs"][0]
    assert job["grant"]["issuer"] == "librarian"
    receipt, = job["receipts"]
    assert receipt["issues"] == ["outside-grant", "wrong-actor"]
    assert receipt["proof"]["receipt"] == 'R-返却-"1"\n-0-1'
    assert run(src)["branches"]["observed"][0]["jobs"][0]["grant"]["issuer"] == "altered"


def test_absent_grant_is_unknown():
    s = source()
    s["jobs"][0]["grant"] = None
    result = run(s)
    assert result["repair"] is None
    for frame in result["branches"]["actor"]:
        assert frame["verdict"] == "inconclusive"
        assert frame["jobs"][0]["receipts"][0]["authorized"] is None


def test_multiple_copies_and_expiry():
    s = source()
    s["jobs"][0]["grant"]["end"] = 7
    for rows in s["frames"]:
        rows[0]["proposal"] = dict(rows[0]["reference"], copies=2)
    report = run(s)
    assert report["repair"] == "copies"
    a, b = report["branches"]["observed"][0]["jobs"][0]["receipts"]
    assert a["issues"] == ["duplicate"] and a["authorized"]
    assert b["issues"] == ["duplicate", "outside-grant"] and not b["authorized"]


@pytest.mark.parametrize("modify", [
    lambda s: s.update(frames=[]),
    lambda s: s.update(jobs=[None]),
    lambda s: s["jobs"].append(s["jobs"][0]),
    lambda s: s["frames"][1].clear(),
    lambda s: s["jobs"][0]["grant"].update(end=2),
    lambda s: s["frames"][1][0].update(by=False),
    lambda s: s["frames"][1][0]["proposal"].update(copies=-1),
    lambda s: s["frames"][1][0]["reference"].update(at=2**90),
    lambda s: s["frames"][1][0]["proposal"].update(payload={"book": 1}),
    lambda s: s["frames"][1][0]["proposal"].update(payload=[]),
    lambda s: s["frames"][1][0]["proposal"].pop("action"),
    lambda s: [r[0].update(proposal=r[0]["reference"]) for r in s["frames"]],
])
def test_invalid_or_ambiguous_source(modify):
    s = source()
    modify(s)
    with pytest.raises(ContractError):
        run(s)


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode()


def simple():
    obj = source()
    obj["jobs"][0]["key"] = "book"
    return obj


@pytest.mark.parametrize("backend", BACKENDS)
def test_portable_and_native_are_compatible(backend):
    for data in (source(), simple()):
        raw = encode(data)
        result = verified_interventions(raw, trusted=True, backend=backend)
        assert result == explain_interventions(data, trusted=True, backend="python")
        verify_interventions(raw, result, trusted=True, backend="python")
        alternate = json.dumps(json.loads(result), sort_keys=True, indent=1).encode()
        verify_interventions(raw, alternate, trusted=True, backend=backend)
        if backend == "native" and data == simple():
            _, checker = interventions._accelerator()[0]
            assert checker.exact(raw, result)
            assert not checker.exact(raw, alternate)


@pytest.mark.parametrize("backend", BACKENDS)
def test_mutated_reports_and_different_sources(backend):
    raw = encode(simple())
    good = verified_interventions(raw, trusted=True, backend=backend)
    invalid = [b"", b"null", b"[]", good[:-2], good+b"x", b'{"case":null,'+good[1:],
               good.replace(b'"fulfilled":true', b'"fulfilled":1', 1),
               good.replace(b'"authorized":false', b'"authorized":true', 1),
               good.replace(b'"issuer":"librarian"', b'"issuer":"forged"', 1),
               good.replace(b'"status":"confirmed"', b'"status":"denied"', 1),
               good.replace(b'"repair":"actor"', b'"repair":"pin"', 1)]
    for bad in invalid:
        assert bad != good
        with pytest.raises(ContractError):
            verify_interventions(raw, bad, trusted=True, backend=backend)
    altered = simple()
    altered["frames"][-1][0]["by"] = 9
    for bad in (b"null", b'{"case":null,'+raw[1:], b"\xef\xbb\xbf"+raw, encode(altered)):
        with pytest.raises(ContractError):
            verify_interventions(bad, good, trusted=True, backend=backend)
    with pytest.raises(ContractError):
        verify_interventions(raw, good, backend=backend)
    with pytest.raises(ContractError):
        verified_interventions(raw, backend=backend)


@pytest.mark.parametrize("backend", BACKENDS)
def test_invalid_inputs_and_exact_limits(backend, monkeypatch):
    raw = encode(simple())
    for bad in (b"null", b"[]", b"{}", b"\xff", b'{"case":null,'+raw[1:],
                raw.replace(b'"at": 6', b'"at": 6.0'), raw.replace(b'"by": 8', b'"by": false'),
                raw.replace(b'"book"', b'"  "'), raw.replace(b'"abc"',b'"\\ud800"')):
        assert bad != raw
        with pytest.raises(ContractError):
            verified_interventions(bad, trusted=True, backend=backend)
    monkeypatch.setattr(interventions.bundle, "MAX_BYTES", len(raw))
    with pytest.raises(ContractError):
        verified_interventions(raw, trusted=True, backend=backend)
    with pytest.raises(ContractError):
        verify_interventions(raw, raw+b" ", trusted=True, backend=backend)


def test_native_unavailable(monkeypatch):
    monkeypatch.setattr(interventions, "_accelerator", lambda: (None, "missing library"))
    assert intervention_backend() == "python"
    assert json.loads(verified_interventions(encode(simple()), trusted=True))["repair"] == "actor"
    with pytest.raises(ContractError, match="missing library"):
        intervention_backend("native")
    with pytest.raises(ContractError):
        intervention_backend("unsupported")


def test_failing_producer_cannot_publish(tmp_path, monkeypatch):
    src, out = tmp_path / "source", tmp_path / "out"
    src.write_bytes(encode(simple()))
    args = ["interventions", str(src), "--trusted-source", "-o", str(out)]
    monkeypatch.setattr(interventions, "explain_interventions", lambda *a, **kw: b'{"broken": true}')
    assert main(args) == 2
    assert not out.exists()


def test_cli_no_overwrite_and_verification(tmp_path):
    src, out = tmp_path / "source", tmp_path / "out"
    src.write_bytes(encode(simple()))
    args = ["interventions", str(src), "-o", str(out)]
    with pytest.raises(SystemExit):
        main(args)
    assert not out.exists()
    assert main([*args, "--trusted-source"]) == 0
    check = ["verify-interventions", str(src), str(out), "--trusted-source", "--backend", "python"]
    assert main(check) == 0
    out.write_bytes(b"existing")
    assert main([*args, "--trusted-source"]) == 2
    assert out.read_bytes() == b"existing"
    assert main(check) == 2


@pytest.mark.parametrize("backend", BACKENDS)
def test_variable_frames_and_mixed_faults(backend):
    src = simple()
    other = deepcopy(src["jobs"][0])
    other.update(key="second", grant=None)
    src["jobs"].append(other)
    for frame in src["frames"]:
        row = deepcopy(frame[0])
        row["proposal"].update(at=9, copies=2, witness="untrusted")
        row["reference"]["payload"] = dict(reversed(list(row["reference"]["payload"].items())))
        frame.append(row)
    src["frames"] *= 10
    report = verified_interventions(encode(src), trusted=True, backend=backend)
    assert json.loads(report)["repair"] is None
    assert report == explain_interventions(src, trusted=True, backend="python")
    verify_interventions(encode(src), report, trusted=True, backend="python")
