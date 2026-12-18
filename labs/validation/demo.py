"""Rebuild the public practice exercise from local SDK runs with fictional data."""
import argparse
from base64 import b64encode
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import faults
import trial
import worlds

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "docs/demos/m22.html"
DATA = OUT.with_suffix(".json")


def rehearsal():
    controls = trial.controls()
    agents = {}
    with TemporaryDirectory() as tmp:
        for sdk in ("adk", "openai"):
            config = trial.read(ROOT / "labs/bring/connect.json")
            config["agent"] = f"agents11.{sdk}_app:run"
            settings = Path(tmp) / f"{sdk}.json"
            trial.write(settings, config)
            runs = {}
            for attempt, key in enumerate(("first", "second"), 1):
                target = Path(tmp) / sdk / key
                # Exercise the same CLI that runs from an outside project's root.
                for args in (["start", target, "--framework", sdk],
                             ["record", target, "--config", settings],
                             ["matrix", target, settings, "--attempt", str(attempt)]):
                    subprocess.run([sys.executable, HERE / "trial.py", *args], check=True,
                                   cwd=ROOT / "labs/bring", stdout=subprocess.DEVNULL)
                report = trial.report([target], controls)
                if report["status"] != "practice" or report["reproduced"]["faults"] != (attempt == 1):
                    raise ValueError(f"Unexpected {sdk} {key} rehearsal.")
                runs[key] = faults.verify(target / "matrix")
            agents[sdk] = runs
    return dict(practice=True, agents=agents, worlds=controls["worlds"])


def render(data):
    if data["practice"] is not True or set(data["agents"]) != {"adk", "openai"}:
        raise ValueError("Expected both practice SDKs.")
    worlds.validate(data["worlds"])
    for runs in data["agents"].values():
        for key in ("first", "second"):
            rows = faults.validate(runs[key])
            expected = (1, 1, 2, 2, 2) if key == "first" else (1, 1, 1, 1, 1)
            if tuple(r["bookings"] for r in rows) != expected or any(
                    row["fired"] != (key == "first") for row in rows[1:]):
                raise ValueError("The SDK rehearsal no longer matches its expected outcomes.")
    source = HERE / "ui"
    page = (source / "index.html").read_text(encoding="utf-8")
    logo = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    return (page.replace("/winni.png", "data:image/png;base64," + logo)
            .replace("{{CSS}}", (source / "style.css").read_text(encoding="utf-8"))
            .replace("{{JS}}", (source / "demo.js").read_text(encoding="utf-8"))
            .replace("{{DATA}}", trial.canonical(data).decode().replace("<", r"\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--recompute", action="store_true")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    data = rehearsal() if args.recompute else trial.read(DATA)
    if args.recompute:
        if args.write:
            DATA.write_bytes(trial.canonical(data) + b"\n")
        elif trial.canonical(trial.read(DATA)) != trial.canonical(data):
            raise SystemExit("Published practice results differ from this run.")
    page = render(data).encode()
    if args.write:
        OUT.write_bytes(page)
    elif OUT.read_bytes() != page:
        raise SystemExit("Regenerate the exercise after reviewing the changes.")
    if args.browser:
        from browser import check
        check(OUT, data)
    print("Verified 2 SDKs × 2 fault targets × 5 cases and the Living Worlds evidence.")
