"""Assemble the standalone inspector using only sanitized report fields."""
from base64 import b64encode
from json import dumps, loads
from pathlib import Path

from evidence_lab.incident import ISSUES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEMO = ROOT / "docs/demos/m13.html"
REPORTS = DEMO.with_suffix(".json")


def build():
    logo = (ROOT / "src/winnilab/viewer/winni.png").read_bytes()
    sample = loads((DEMO.parent / "m13-handoff.json").read_text(encoding="utf-8"))
    fixes = loads((DEMO.parent / "m13-fixes.json").read_text(encoding="utf-8"))
    payload = dumps({"fixes": fixes, "handoff": sample, "cases": loads(REPORTS.read_text(encoding="utf-8")), "issues": list(ISSUES)},
                    sort_keys=True, separators=(",", ":")).replace("<", r"\u003c")
    return ((HERE / "index.html").read_text(encoding="utf-8")
            .replace("@ICON@", "data:image/png;base64," + b64encode(logo).decode())
            .replace("@STYLE@", (HERE / "style.css").read_text(encoding="utf-8"))
            .replace("@JS@", (HERE / "app.js").read_text(encoding="utf-8"))
            .replace("@DATA@", payload))
