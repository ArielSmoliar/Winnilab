"""Package Team Lab with the saved sweep and Winni so it works offline."""
from base64 import b64encode
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEMO = ROOT / "docs/demos/m141.html"
DATA = DEMO.with_suffix(".json")


def build(data):
    logo = (ROOT / "src/winnilab/viewer/winni.png").read_bytes()
    # Embed user-editable text as data. Prevent </script> ending the JSON tag.
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return ((HERE / "index.html").read_text(encoding="utf-8")
            .replace("@ICON@", "data:image/png;base64," + b64encode(logo).decode())
            .replace("@STYLE@", (HERE / "style.css").read_text(encoding="utf-8"))
            .replace("@JS@", (HERE / "app.js").read_text(encoding="utf-8"))
            .replace("@DATA@", payload.replace("<", r"\u003c")))
