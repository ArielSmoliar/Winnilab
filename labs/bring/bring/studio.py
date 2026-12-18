"""Run Agent Connect comparisons, inspect a fork and enforce a regression in CI."""
import argparse
import json
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish
from winnilab.viewer import embed_logo

from . import connect, reliability


def render(reports, token="", agent=""):
    assets = Path(__file__).with_name("reliability")
    page = (assets / "index.html").read_text(encoding="utf-8")
    page = embed_logo(page.replace("{{LOGO}}", "/winni.png"))
    page = page.replace("{{CSS}}", (assets / "studio.css").read_text(encoding="utf-8"))
    page = page.replace("{{JS}}", (assets / "studio.js").read_text(encoding="utf-8"))
    data = json.dumps(reports, separators=(",", ":"), sort_keys=True).replace("<", r"\u003c")
    return page.replace("{{AGENT}}", agent).replace("{{TOKEN}}", token).replace("{{DATA}}", data)


def load_config(path):
    with path.open("rb") as stream:
        raw = stream.read(bundle.MAX_BYTES + 1)
    if len(raw) > bundle.MAX_BYTES:
        raise ValueError("Configuration exceeds 16 MiB.")
    return connect.validate(json.loads(raw.decode("utf-8"), object_pairs_hook=connect._object))


def _compare(base, candidate, after):
    # Make trusted modules in the current project discoverable, as in Agent Connect.
    sys.path.insert(0, str(Path.cwd()))
    finder = connect._ProjectImports()
    sys.meta_path.insert(sys.meta_path.index(connect.PathFinder), finder)
    try:
        return reliability.compare(base, candidate, after)
    finally:
        sys.meta_path.remove(finder)
        sys.path.pop(0)


def _summary(pair):
    for key in ("baseline", "candidate"):
        run = pair[key]
        print(key.capitalize(), run["verdict"].upper(), run["agent"],
              "· reservations", len(run["ledger"]), "· receipt", run["result"]["receipt"])
        for name, passed in run["checks"].items():
            if not passed:
                print("  Failed:", name)
        if run["verdict"] == "inconclusive":
            print("  Requested fault did not fire.")
    print("Fork after call", pair["after"], "matched fresh candidate ·", pair["digest"])


def _check(base, candidate, path):
    saved = reliability.verify(bundle._read(path))
    # The reviewed evidence selects only a validated fault and checkpoint.
    # Never import an entry point or take application parameters from a report.
    for role, config in (("baseline", base), ("candidate", candidate)):
        for field in ("agent", "expected", "tools"):
            if config[field] != saved[role][field]:
                raise ValueError(f"{role} {field} differs from trusted configuration.")
    fault = saved["baseline"]["fault"]
    pair = _compare(dict(base, fault=fault), dict(candidate, fault=fault), saved["after"])
    _summary(pair)
    if pair["digest"] != saved["digest"]:
        raise ValueError("Regression drift. Review the changed evidence before replacing the fixture.")
    if any(pair[k]["verdict"] == "inconclusive" for k in ("baseline", "candidate")):
        return connect.CODES["inconclusive"]
    return connect.CODES[pair["candidate"]["verdict"]]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Compare two trusted configurations and write a new report.")
    run.add_argument("-o", "--out", type=Path, required=True)
    run.add_argument("--after", type=int, default=2, help="Number of completed calls to replay (default 2).")
    run.add_argument("--html", type=Path, help="Also save a standalone debugger for this pair.")
    check = commands.add_parser("check", help="Re-execute trusted agents with the saved fault and checkpoint.")
    check.add_argument("--against", type=Path, required=True)
    serve = commands.add_parser("serve", help="Start a loopback debugger with selectable first-attempt faults.")
    serve.add_argument("--port", type=int, default=0)
    inspect = commands.add_parser("inspect", help="Verify saved service evidence and open it offline without agent code.")
    inspect.add_argument("report", type=Path)
    inspect.add_argument("--html", type=Path, required=True)
    for command in (run, check, serve):
        command.add_argument("baseline", type=Path, help="Trusted Agent Connect configuration")
        command.add_argument("candidate", type=Path, help="Trusted Agent Connect configuration for the fix")
    ns = parser.parse_args(argv)
    try:
        if ns.command == "inspect":
            pair = reliability.verify(bundle._read(ns.report))
            _publish(ns.html, render([pair]).encode())
            print("Reconstructed both ledgers. Use check to rerun trusted agents.")
            return 0
        base, candidate = load_config(ns.baseline), load_config(ns.candidate)
        if ns.command == "serve":
            from .studio_server import serve
            return serve(base, candidate, ns.port)
        if ns.command == "check":
            return _check(base, candidate, ns.against)
        outputs = [ns.out] + ([ns.html] if ns.html else [])
        if (len(set(p.resolve() for p in outputs)) != len(outputs)
                or any(p.exists() or p.is_symlink() or not p.parent.is_dir() for p in outputs)):
            raise ValueError("Choose distinct new output files in existing directories.")
        pair = _compare(base, candidate, ns.after)
        html = render([pair]) if ns.html else None
        _publish(ns.out, bundle.canonical(pair))
        if html:
            _publish(ns.html, html.encode())
        _summary(pair)
        return 0
    except (Exception, SystemExit) as exc:
        print(f"Studio error ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
