"""Release parity and privacy checks for the fixed public controls."""
from copy import deepcopy
import json
import re

import pytest

from . import HERE, approved, render
from .generate import ARMS, COUNTS, METRICS, encode, markdown
from labs.benchmark.protocol.compare import coverage, frozen


def test_rebuild_and_release_parity(tmp_path):
    text = encode()
    data = approved(text)
    assert text == (HERE / "v1.json").read_text()
    assert markdown(data) == (HERE / "v1.md").read_text()
    html = render(tmp_path)
    assert text in html
    assert text.encode() == (tmp_path / "profiles-v1.json").read_bytes()
    assert "demos/m24-debugger.html#camera" in html and "index.html#python" in html
    assert data["independent"] is False and data["interval95"] is None
    assert data["columns"] == list(COUNTS)
    assert set(data["versions"]) == set(coverage(frozen()))
    assert len(data["rows"]) == 2 * (61 + 19)
    for prompt, size in (("spontaneous", 50), ("required", 15)):
        for config in ARMS:
            subset = [r for r in data["rows"] if r["prompt"] == prompt and r["configuration"] == config]
            total, = [r for r in subset if r["family"] is None]
            assert total["assigned"] == size
            conditions = [r for r in subset if r["condition"]]
            assert len(conditions) == size
            for r in subset:
                assert set(r["metrics"]) == set(METRICS)
                members = [c for c in conditions if not r["family"] or r["family"] == c["family"]]
                for name, values in r["metrics"].items():
                    n, eligible, observed, unknown, unavailable, unexposed, na = values
                    assert sum(values[2:]) == r["assigned"]
                    assert 0 <= observed <= eligible <= r["assigned"]
                    if not r["condition"]:
                        totals = [sum(c["metrics"][name][i] or 0 for c in members)
                                  for i in range(len(COUNTS))]
                        assert totals == [n or 0, *values[1:]]


def encode_test(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def test_public_shape_and_tampering():
    raw = (HERE / "v1.json").read_text()
    data = approved(raw)
    for name in ("v1.json", "v1.md", "report.html", "profiles.js", "profiles.css"):
        assert not re.search(r"assignment_id|attempt_id|session_id|task_id|seed_block|holdout|"
                             r"transcript|api_key|raw_chat|/Users/|/private/|[ast]-[0-9a-f]{20}|"
                             r"sk-[a-z0-9_-]{16,}|ghp_[a-z0-9]{20,}|bearer +[a-z0-9]{12,}|"
                             r"-----BEGIN .*PRIVATE KEY|[a-z0-9.]+@[a-z0-9]+[.]",
                             (HERE / name).read_text(), re.IGNORECASE)
    for name in ("assignment_id", "attempt_id", "session_id", "holdout", "raw_chat", "api_key"):
        with pytest.raises(ValueError, match="Unreviewed"):
            approved(encode_test(dict(data, **{name: "sensitive"})))
    for field in ("condition", "configuration", "prompt"):
        bad = deepcopy(data)
        bad["rows"][0][field] = "hidden value"
        with pytest.raises(ValueError, match="Unreviewed"):
            approved(encode_test(bad))
    data["rows"][0]["metrics"]["confirmed"][1] += 1
    with pytest.raises(ValueError, match="Unreviewed"):
        approved(encode_test(data))
