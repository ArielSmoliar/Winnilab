"""M22 private trial recorder. The clock starts before the Winnilab install."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from . import faults, worlds
else:
    import faults
    import worlds

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FRAMEWORKS = ("adk", "openai", "anthropic", "other")
LIMIT = 2 * 1024 * 1024
SETUP_SECONDS = 900


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def read(path):
    def unique(pairs):
        require(len(pairs) == len(dict(pairs)), "Duplicate field.")
        return dict(pairs)

    with path.open("rb") as f:
        body = f.read(LIMIT + 1)
    require(len(body) <= LIMIT, "Oversized trial record.")
    return json.loads(body.decode(), object_pairs_hook=unique)


def write(path, data):
    with path.open("xb") as f:
        f.write(canonical(data) + b"\n")


def start(folder, framework, external=False):
    folder.mkdir(mode=0o700, parents=True)
    write(folder / "start.local.json", dict(framework=framework, practice=not external,
                                           started_ns=time.time_ns(), version=1))


def number(n):
    require(type(n) is int and 0 <= n <= 10**19, "Invalid time or count.")
    return n


def header(folder):
    record = read(folder / "start.local.json")
    require(type(record) is dict and set(record) == {"framework", "practice", "started_ns", "version"}
            and record["framework"] in FRAMEWORKS and type(record["practice"]) is bool
            and number(record["version"]) == 1 and 0 < number(record["started_ns"]) <= time.time_ns(),
            "Invalid trial start.")
    return record


def history(folder):
    meta = header(folder)
    attempts = []
    previous = 0
    for i, directory in enumerate(sorted(folder.glob("try-*")), 1):
        require(directory.name == f"try-{i:04}" and i <= 9999, "Missing or reordered attempt.")
        require(not attempts or attempts[-1]["result"] == "blocked", "Trial already reached a verdict.")
        record = read(directory / "attempt.local.json")
        require(type(record) is dict and set(record) == {
            "elapsed", "adapter", "production", "help", "result", "config", "digest"
        }, "Unexpected attempt fields.")
        elapsed = number(record["elapsed"])
        require(previous <= elapsed and number(record["help"]) <= elapsed - previous,
                "Check elapsed and incremental assistance times.")
        number(record["adapter"])
        number(record["production"])
        if record["result"] == "blocked":
            require(record["digest"] is None and record["config"] is None, "Invalid blocked attempt.")
        else:
            row = faults.verify_case(directory)
            if not meta["practice"]:
                from winnilab import bundle
                agent = bundle._read(directory / "normal.local.json")["agent"]
                require(not agent.startswith("agents11."), "Bundled SDK examples are practice only.")
            require(row["verdict"] == record["result"] and row["digest"] == record["digest"]
                    and row["bookings"] > 0, "First result needs a matching committed service record.")
            require(type(record["config"]) is str and len(record["config"]) == 64, "Missing config hash.")
        attempts.append(record)
        previous = elapsed
    return meta, attempts


def elapsed(meta):
    return (time.time_ns() - meta["started_ns"] + 999_999_999) // 1_000_000_000


def record(folder, config, help_seconds=0, adapter=0, production=0):
    meta, attempts = history(folder)
    require(not attempts or attempts[-1]["result"] == "blocked", "First result is already recorded.")
    previous = attempts[-1]["elapsed"] if attempts else 0

    require(number(help_seconds) <= elapsed(meta) - previous, "Assistance exceeds time since last attempt.")
    item = dict(help=help_seconds, adapter=number(adapter), production=number(production),
                result="blocked", digest=None, config=None)
    directory = folder / f"try-{len(attempts) + 1:04}"
    directory.mkdir(mode=0o700)
    try:
        if config is not None:
            settings = read(config)
            require(type(settings) is dict, "Expected an Agent Connect configuration.")
            if not meta["practice"]:
                require(not str(settings.get("agent", "")).startswith("agents11."),
                        "Bundled SDK examples are practice only.")
            fingerprint = digest(settings)
            row = faults.run_case(config, directory)
            require(row["bookings"] > 0, "No committed reservation. Kept as blocked.")
            item.update(result=row["verdict"], digest=row["digest"], config=fingerprint)
    finally:
        item["elapsed"] = elapsed(meta)
        write(directory / "attempt.local.json", item)
    return item


def matrix(folder, config, attempt):
    meta, attempts = history(folder)
    require(attempts and attempts[-1]["config"] == digest(read(config)),
            "Use the same reviewed configuration that produced the first verdict.")
    require(not (folder / "matrix").exists(), "Preserve the existing matrix.")
    pending = folder / f"partial-{time.time_ns()}"
    pending.mkdir(mode=0o700)
    marker = pending / "first-fault.local.json"

    def observe(row):
        if row["case"] == "normal":
            require(row["digest"] == attempts[-1]["digest"], "Normal result changed since setup.")
        elif row["fired"] and not marker.exists():
            write(marker, dict(seconds=elapsed(meta), digest=row["digest"]))

    rows = faults.collect(config, pending, attempt, observe)
    pending.rename(folder / "matrix")
    return rows


def first_fault_seconds(folder, meta, attempts):
    observations = []
    for path in [*folder.glob("partial-*/first-fault.local.json"), folder / "matrix/first-fault.local.json"]:
        if not path.exists():
            continue
        marker = read(path)
        require(attempts and attempts[-1]["digest"] and type(marker) is dict
                and marker.keys() == {"seconds", "digest"}
                and attempts[-1]["elapsed"] <= number(marker["seconds"]) <= elapsed(meta),
                "Invalid first fault timing.")
        first = faults.first_trigger(path.parent, attempts[-1]["digest"])
        require(first and first["digest"] == marker["digest"], "First fault evidence differs.")
        observations.append(marker["seconds"])
    return min(observations, default=None)


def controls():
    result = worlds.collect()
    worlds.validate(result)
    # Check the two-call checkpoint and immutable regression from an independent process.
    subprocess.run([sys.executable, "-m", "bring.studio", "check", "connect.json", "candidate.json",
                    "--against", ROOT / "docs/demos/m21.json"], cwd=ROOT / "labs/bring",
                   check=True, stdout=subprocess.DEVNULL, timeout=120)
    return dict(worlds=result, regression=read(ROOT / "docs/demos/m21.json")["digest"])


def summarize(folder):
    meta, attempts = history(folder)
    completed = bool(attempts and attempts[-1]["result"] in ("pass", "fail"))
    seconds = attempts[-1]["elapsed"] if completed else None
    rows = None
    if (folder / "matrix").exists():
        rows = faults.verify(folder / "matrix")
        require(completed and attempts[-1]["digest"] == rows[0]["digest"], "Different normal evidence.")
    totals = {key: sum(a[key] for a in attempts) for key in ("help", "production", "adapter")}
    summary = dict(framework=meta["framework"], seconds=seconds,
                   elapsed=attempts[-1]["elapsed"] if attempts else 0,
                   incomplete_matrices=len(list(folder.glob("partial-*"))),
                   attempts=len(attempts), blocked=sum(a["result"] == "blocked" for a in attempts),
                   first=attempts[-1]["result"] if attempts else "pending",
                   setup=completed and seconds <= SETUP_SECONDS and not totals["adapter"] and not totals["production"],
                   fault_coverage=bool(rows and faults.covered(rows)),
                   cases=[{k: v for k, v in row.items() if k != "digest"} for row in rows or []],
                   **totals)
    first_fault = first_fault_seconds(folder, meta, attempts)
    if first_fault is not None:  # Keep existing M22 review digests valid for untimed matrices.
        summary["first_fault_seconds"] = first_fault
    return meta, attempts, rows, summary


def report(folders, checks=None, approval=None):
    """Reproduce selected trials. Only score_review.py can propose dimension ratings."""
    trials = [summarize(folder) for folder in folders]
    require(1 <= len(trials) <= 2 and len(set(t[0]["framework"] for t in trials)) == len(trials),
            "Use one trial per framework for the same participant.")
    trials.sort(key=lambda t: t[0]["framework"])
    if len(trials) == 2:
        require(trials[0][0]["framework"] == "adk", "Pair ADK with a different framework.")
        require(trials[0][0]["started_ns"] != trials[1][0]["started_ns"], "Duplicate timer.")
        if all(t[1] and t[1][-1]["digest"] for t in trials):
            require(trials[0][1][-1]["digest"] != trials[1][1][-1]["digest"],
                    "The same agent evidence cannot represent two integrations.")
    if checks is not None:
        require(type(checks) is dict and set(checks) == {"regression", "worlds"} and
                checks["regression"] == read(ROOT / "docs/demos/m21.json")["digest"],
                "Missing or stale checkpoint regression.")
        worlds.validate(checks["worlds"])
    practice = any(t[0]["practice"] for t in trials)
    fingerprint = digest([trials, checks])
    summary = [t[-1] for t in trials]
    gates = dict(integration=len(trials) == 2 and all(t["setup"] for t in summary),
                 faults=any(t["fault_coverage"] for t in summary), worlds=checks is not None)
    result = dict(practice=practice, published=14, trials=summary, reproduced=gates)
    if checks is not None:
        result["controls"] = {k: checks["worlds"][k] for k in ("worlds", "executions", "days", "totals", "ci")}
    if approval is None:
        return dict(result, review_digest=fingerprint, status="practice" if practice else "pending review")
    require(not practice, "Practice runs cannot be submitted for scoring.")
    expected = dict(review_digest=fingerprint, independent=True, consent=True, existing_apps=True,
                    timing_and_diffs=True, evidence_checked=True)
    require(canonical(approval) == canonical(expected), "Consent, eligibility or evidence review missing or stale.")
    # Legacy evidence approvals do not attest six dimension decisions or the
    # full #28 denominator. Keep old files verifiable without issuing a score.
    return dict(result, status="evidence reviewed", proposed=None,
                next_step="Run score_review.py with the full study and separate CI controls.")



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="cmd", required=True)
    begin = cmds.add_parser("start", help="Start before installation in a fresh private directory.")
    begin.add_argument("--framework", choices=FRAMEWORKS, required=True)
    begin.add_argument("--external", action="store_true", help="Independent engineer with a pre-existing agent.")
    run = cmds.add_parser("record", help="Time the first normal HTTP result or record a blocked step.")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--config", type=Path)
    source.add_argument("--blocked", action="store_true")
    for field in ("help-seconds", "adapter", "production"):
        run.add_argument("--" + field, type=int, default=0)
    sweep = cmds.add_parser("matrix", help="Reproduce faults in a new process per case.")
    sweep.add_argument("folder", type=Path)
    sweep.add_argument("config", type=Path)
    sweep.add_argument("--attempt", type=int, default=1)
    for cmd in (begin, run):
        cmd.add_argument("folder", type=Path)
    control = cmds.add_parser("controls", help="Rebuild Living Worlds and check the Studio regression.")
    control.add_argument("out", type=Path)
    audit = cmds.add_parser("report", help="Replay the private raw files and summarize for review.")
    audit.add_argument("folders", type=Path, nargs="+")
    audit.add_argument("--controls", type=Path)
    audit.add_argument("--approval", type=Path)
    ns = parser.parse_args(argv)
    try:
        if ns.cmd == "start":
            start(ns.folder, ns.framework, ns.external)
            print("Timer started. Keep this folder private.")
        elif ns.cmd == "record":
            item = record(ns.folder, ns.config, ns.help_seconds, ns.adapter, ns.production)
            print(item["result"], item["elapsed"], "seconds since start")
        elif ns.cmd == "matrix":
            for row in matrix(ns.folder, ns.config, ns.attempt):
                print(row["case"], row["verdict"], row["bookings"], "reservations",
                      f'fired at {row["at_ms"]} ms' if row["fired"] else "no trigger")
        elif ns.cmd == "controls":
            require(not ns.out.exists(), "Use a fresh control file.")
            try:
                capture = controls()
            except worlds.ControlMismatch as exc:
                write(ns.out, exc.record)
                print("Control mismatch. Kept both digests for private review.", file=sys.stderr)
                return 2
            write(ns.out, capture)
            print("Verified Living Worlds, forks and CI controls.")
        else:
            print(json.dumps(report(ns.folders, read(ns.controls) if ns.controls else None,
                                    read(ns.approval) if ns.approval else None), indent=2))
        return 0
    except (OSError, ValueError, ImportError, RecursionError, subprocess.SubprocessError):
        print("Trial stopped. Check the private trial records, configuration and controls.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
