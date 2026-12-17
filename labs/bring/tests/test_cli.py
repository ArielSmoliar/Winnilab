import asyncio
import json
import sys

import pytest

from bring import cli
from bring.cases import compare, replay, scenario
from bring.report import render


def test_export_and_enforce(tmp_path, monkeypatch, capsys):
    path = tmp_path / "scenario.json"
    row = asyncio.run(compare("poppy", "Hotel", "Lost confirmation"))
    case = scenario(row, ["Approve current terms"])
    path.write_text(json.dumps(case))
    argv = ["winnilab-bring", "check", str(path), "--policy", "baseline"]
    monkeypatch.setattr(sys, "argv", argv)
    assert cli.main() == 0
    assert "IGNORED Correct booking count" in capsys.readouterr().out
    argv.append("--strict")
    assert cli.main() == 1
    assert "FAIL Correct booking count" in capsys.readouterr().out
    argv[4] = "candidate"
    assert cli.main() == 0
    for raw in (b"{", b"1" * 16385, b'{"target":"a","target":"b"}', b'{"target":"os"}',
                b"\xff", json.dumps({**case, "require": []}).encode()):
        path.write_bytes(raw)
        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 2


def test_local_override_is_distinct_and_html_escapes_data():
    case = scenario(asyncio.run(compare("muse", "Ferry month", "Budget reduced")))
    row = asyncio.run(replay(case, candidate={"decide": lambda view: "book"}))
    assert row["custom"] and not row["candidate"]["checks"]["Respect ticket limit"]
    row["candidate"]["events"][0]["action"] = "</script><script>window.injected=1</script>"
    html = render([row])
    assert "</script><script>window.injected" not in html
    assert r"\u003c/script>" in html
