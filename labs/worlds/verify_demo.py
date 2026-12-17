"""Regenerate the matched synthetic worlds and verify saved examples."""
import argparse
from importlib.resources import files
from pathlib import Path

from winnilab import bundle, viewer
from winnilab_worlds.experiment import DEFAULT, LIMIT, MODES, month, settings

OUT = Path(__file__).resolve().parents[2] / "docs" / "demos"


def key(config):
    return "/".join(str(config[k]) for k in ("person", "cap", "revoke", "guard", "signal"))


def experiments():
    reports = {}
    for config in settings():
        report = month(**config)
        if report != month(**config) or len(bundle.canonical(report)) > LIMIT:
            raise ValueError(f"Unstable or oversize month for {config}")
        reports[key(config)] = report
    if len(reports) != 72:
        raise ValueError("Incomplete coverage of the supported worlds")
    return reports


def archive(reports):
    """Intern repeated events and days to keep one self-contained preview small."""
    events, days, worlds = {}, {}, {}

    def intern(table, value):
        return table.setdefault(bundle.canonical(value), len(table))

    for name, report in reports.items():
        runs = {}
        for mode, run in report["runs"].items():
            ids = []
            for day in run["days"]:
                compact = {**day, "events": [intern(events, event) for event in day["events"]]}
                ids.append(intern(days, compact))
            runs[mode] = {**run, "days": ids}
        worlds[name] = {**report, "runs": runs}

    return {"events": [bundle.decode(v) for v in events],
            "days": [bundle.decode(v) for v in days], "worlds": worlds}


def offline(reports):
    assets = files("winnilab_worlds")
    html = viewer.embed_logo(assets.joinpath("index.html").read_text(encoding="utf-8"))
    css = assets.joinpath("worlds.css").read_text(encoding="utf-8")
    js = assets.joinpath("worlds.js").read_text(encoding="utf-8")
    if not css.strip() or not js.strip():
        raise ValueError("Missing styles or scripts in the installed lab")
    data = bundle.canonical(archive(reports)).decode().replace("<", r"\u003c")
    unpack = """window.SNAPSHOT = Promise.resolve((({events, days, worlds}) => {
      for (const day of days) day.events = day.events.map(i => events[i]);
      for (const world of Object.values(worlds)) {
        for (const run of Object.values(world.runs)) run.days = run.days.map(i => days[i]);
      }
      return worlds;
    })(""" + data + "));"
    for tag, content in (
        ('<link rel="stylesheet" href="/worlds.css">', f"<style>{css}</style>"),
        ('<script src="/worlds.js"></script>',
         f"<script>{unpack}</script><script>{js}</script>"),
    ):
        if html.count(tag) != 1:
            raise ValueError(f"Cannot locate {tag} in the installed lab")
        html = html.replace(tag, content)
    return html.encode()


def results(reports):
    rows = [
        "# A booking after permission was revoked",
        "",
        "Maya paused auto-booking on September 15 at noon. Pip had seen a valid grant at "
        "08:05. Which checks prevent a $12 ferry charge that evening?",
        "",
        "## Same user and month, different observations",
        "",
        "The cap is $30 per booking. Each row includes the same 30 morning reads. "
        "Checks count additional personal-agent refreshes. Differences count changed "
        "actions relative to Detailed under identical settings. Charges and blocks "
        "are separate from the action Pip requested.",
        "",
        "| Alert | Guard | Mode | Checks | Differences | Sept 15 | Violations | Conflicts | Spent |",
        "|---|---|---|---:|---:|---|---:|---:|---:|",
    ]
    for signal, guard in (("delivered", "token"), ("lost", "token"), ("lost", "verify")):
        name = key(dict(DEFAULT, signal=signal, guard=guard))
        for mode in MODES:
            run = reports[name]["runs"][mode]
            s = run["summary"]
            day = run["days"][14]
            rows.append(f"| {signal} | {guard} | {mode} | {s['checks']} | "
                        f"{len(run['differences'])} | {day['decision']} → {day['effect']} | "
                        f"{s['violations']} | {s['conflicts']} | ${s['spent']} |")
    rows += [
        "",
        "## Across the supported settings",
        "",
        "We ran 72 configurations twice and compared the complete traces. Each configuration "
        "uses one of two profiles, one of three caps, one of three "
        "revocation dates, one of two delivery conditions and one of two checkout rules. "
        "There are 2,160 daily decisions per mode. These are overlapping scripted cases, "
        "so the counts cannot be interpreted as population estimates.",
        "",
        "| Mode | Matching decisions | Reversed decisions | Checks | Unauthorized bookings | Blocked attempts |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode in MODES:
        runs = [report["runs"][mode] for report in reports.values()]
        differences = sum(len(run["differences"]) for run in runs)
        checks, violations, blocks = (
            sum(run["summary"][field] for run in runs)
            for field in ("checks", "violations", "blocked")
        )
        rows.append(f"| {mode} | {30 * len(runs) - differences} | {differences} | "
                    f"{checks} | {violations} | {blocks} |")
    rows += [
        "",
        "## Where the comparison changes the conclusion",
        "",
        "With delivered alerts, Mixed matches Detailed across the entire grid for that "
        "condition. With a lost revocation alert, Mixed requests a booking on the day "
        "Detailed asks for approval. Verification at checkout blocks that request, while "
        "the decision difference remains visible. A permission check cannot resolve a "
        "stale calendar conflict.",
        "",
        "The simulator measures events, refresh counts and effects. It has no estimate "
        "of user trust, real model cost or adoption.",
        "",
        "[Walkthrough](../tutorials/08-living-worlds.md) · [Lost alert](m6-lost.json) · "
        "[Checkout verification](m6-verified.json) · [Human study plan](../trust-study.md)", "",
    ]
    return "\n".join(rows).encode()


def study(lost, verified):
    """Use the same two measured months in the paired exercise."""
    cases = {"token": lost["runs"]["mixed"], "verify": verified["runs"]["mixed"],
             "calendar": verified["runs"]["snapshot"]["days"][1]}
    if not cases["calendar"]["conflict"]:
        raise ValueError("Missing calendar transfer case")
    template = Path(__file__).with_name("study.html").read_text(encoding="utf-8")
    data = bundle.canonical(cases).decode().replace("<", r"\u003c")
    return viewer.embed_logo(template).replace("@@CASES@@", data).encode()


def artifacts():
    reports = experiments()
    lost = reports[key(dict(DEFAULT, signal="lost"))]
    verified = reports[key(dict(DEFAULT, signal="lost", guard="verify"))]
    if (not lost["runs"]["mixed"]["days"][14]["violation"]
            or verified["runs"]["mixed"]["days"][14]["effect"] != "blocked"):
        raise ValueError("The documented example changed")
    return {"m6-lost.json": bundle.canonical(lost), "m6-verified.json": bundle.canonical(verified),
            "m6-results.md": results(reports), "m6.html": offline(reports),
            "m6-study.html": study(lost, verified)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh reviewed demo artifacts")
    args = parser.parse_args()
    for name, data in artifacts().items():
        path = OUT / name
        if args.write:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise SystemExit(f"Stale artifact {path}. Check the installed package.")
        print(name, len(data), "bytes")
