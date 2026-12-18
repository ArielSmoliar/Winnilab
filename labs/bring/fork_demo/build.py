"""Build a portable fork viewer for a trusted local scenario or the public examples."""
import argparse
from base64 import b64encode
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEMO = ROOT / "docs/demos/m14.html"
DATA = DEMO.with_suffix(".json")


def build(data):
    logo = (ROOT / "src/winnilab/viewer/winni.png").read_bytes()
    # Data is inserted last. A tool description must never close the script
    # element or cause a second substitution in the template.
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", r"\u003c")
    return ((HERE / "index.html").read_text(encoding="utf-8")
            .replace("@ICON@", "data:image/png;base64," + b64encode(logo).decode())
            .replace("@STYLE@", (HERE / "style.css").read_text(encoding="utf-8"))
            .replace("@JS@", (HERE / "app.js").read_text(encoding="utf-8"))
            .replace("@DATA@", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, help="Scenario JSON to simulate locally")
    parser.add_argument("-o", "--output", type=Path, required=True, help="New HTML file")
    args = parser.parse_args()
    try:
        if args.case:
            from bring.fork_cli import exhibit, read
            data = {"examples": [exhibit(read(args.case), "Local scenario")]}
        else:
            data = json.loads(DATA.read_text(encoding="utf-8"))
        html = build(data)
        with args.output.open("xb") as stream:
            stream.write(html.encode())
    except ImportError:
        parser.error("Install Winnilab and ./labs/bring before building your own case")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
