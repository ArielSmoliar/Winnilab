"""Build an offline inspector from the verified CLI / MCP evidence."""
import argparse
from base64 import b64encode
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEMO = ROOT / "docs/demos"


def render():
    icon = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    runs = json.loads((DEMO / "m121.json").read_text())
    data = json.dumps(runs, separators=(",", ":")).replace("<", r"\u003c")
    return ((HERE / "index.html").read_text()
            .replace("@ICON@", "data:image/png;base64," + icon)
            .replace("@RUNS@", data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    file = DEMO / "m121.html"
    if parser.parse_args().write:
        file.write_text(render())
    elif file.read_text() != render():
        raise SystemExit("Run runner_demo/build.py --write to refresh m121.html")
