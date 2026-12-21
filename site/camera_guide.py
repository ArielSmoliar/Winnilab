"""One quickstart for the GitHub README, camera archive and rendered commands."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "dist/site"
BASE = "https://arielsmoliar.github.io/Winnilab/"
START, END = "<!-- camera:start -->", "<!-- camera:end -->"
COMMANDS = ("camera.py", "camera.py camera-replay.json", "camera.py --stock 1")
OUTPUT = """Buy again: FAIL (R-1, R-2)
Check the order again: PASS (R-1)
Retry with duplicate protection: PASS (R-1)"""
COMPLETE = "Camera test complete. All three outcomes matched."
VERIFIED = "Browser case verified. All three outcomes matched."


def markdown():
    return f"""{START}
**[Run in Python]({BASE}#python)** · **[Test my agent]({BASE}connect.html#camera-agent)**

The demo needs Python 3.12 or 3.13 and no packages, account or API key. Testing your own callback needs Python 3.13 and the extra connector install. Both use a fictional store.

[Download the camera ZIP]({BASE}winnilab-camera.zip), extract the whole folder and open a terminal beside `camera.py`. Keep `src/` and `labs/` in place. If `ls` (Windows `dir`) doesn't show `camera.py`, open the inner `winnilab-camera` folder first.

Check `python3 --version`. On macOS or Linux use `python3`, `python3.13` or `python3.12`. On Windows replace `python3` with `py -3.13` or `py -3.12` throughout.

```sh
python3 {COMMANDS[0]}
```

```text
{OUTPUT}
```

The expected FAIL and two PASS results mean the demo succeeded (exit 0). Look for **{COMPLETE}**

Next, [save the case]({BASE}demos/camera-replay.json) as `camera-replay.json` beside the script and run `python3 {COMMANDS[1]}`. Expect **{VERIFIED}** To experiment separately, run `python3 {COMMANDS[2]}`.
{END}"""


def render(html):
    for name, command in zip(("first", "verify", "stock"), COMMANDS):
        html = html.replace("{{" + name + "-command}}", command)
    return (html.replace("{{camera-results}}", OUTPUT)
            .replace("{{camera-complete}}", COMPLETE).replace("{{case-verified}}", VERIFIED))


def sync(write=False):
    for path in (ROOT / "README.md", ROOT / "docs/camera-start.md"):
        original = path.read_text(encoding="utf-8")
        before, block = original.split(START)
        _, after = block.split(END)
        updated = before + markdown() + after
        if write:
            path.write_text(updated, encoding="utf-8")
        elif updated != original:
            raise ValueError(f"{path.name} changed. Run python site/camera_guide.py --write")


def check():
    sync()
    page = (SITE / "index.html").read_text(encoding="utf-8")
    for value in (OUTPUT, COMPLETE, VERIFIED, *("python3 " + c for c in COMMANDS)):
        if value not in page:
            raise ValueError("Camera page is missing " + value)
    with tempfile.TemporaryDirectory() as directory:
        with zipfile.ZipFile(SITE / "winnilab-camera.zip") as package:
            package.extractall(directory)
        root = Path(directory) / "winnilab-camera"
        if markdown() not in (root / "README.md").read_text(encoding="utf-8"):
            raise ValueError("Camera ZIP instructions differ from the README")
        case = SITE / "demos/camera-replay.json"
        (root / case.name).write_bytes(case.read_bytes())
        for command, expected in zip(COMMANDS, (COMPLETE, VERIFIED, "ran out")):
            text = subprocess.check_output([sys.executable, "-I", "-S", *command.split()],
                                           cwd=root, text=True)
            if expected not in text or ("--stock" not in command and OUTPUT not in text):
                raise ValueError(command + " produced unexpected results")
            print(text.strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update both Markdown guides")
    args = parser.parse_args()
    if args.write:
        sync(write=True)
    else:
        check()
