"""Build the portable workspace from Python runs and verify all saved comparisons."""
import argparse
from copy import deepcopy
from pathlib import Path
from bring import workspace
from bring.ide_cli import catalog, page
from winnilab import bundle

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "docs/demos/m16.html"
TRIAL = DEMO.with_name("m16.json")


def examples():
    bank = dict(catalog=catalog(), parents=[], reports={}, forks=[])
    for name, preset in bank["catalog"]["presets"].items():
        for agent in bank["catalog"]["policies"]:
            for fault in ("lost_reply", "stale_read", "normal"):
                case = deepcopy(preset)
                case["orders"][0]["policy"] = agent
                case["fault"] = None if fault == "normal" else dict(
                    kind=fault, attempt=1, operation=case["write" if fault == "lost_reply" else "read"])
                parent = workspace.run(case)
                bank["parents"].append(parent)
                for at in parent["checkpoints"]:
                    for policy in bank["catalog"]["policies"]:
                        pair = workspace.fork(parent, at, policy)
                        workspace.verify(pair)
                        branch = pair["branch"]
                        bank["reports"][branch["digest"]] = branch
                        bank["forks"].append(dict(checkpoint=at, policy=policy, comparison=pair["comparison"]))
    return bank


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    bank = examples()
    trial = workspace.fork(bank["parents"][0], "kit-42:checked", "recover")
    assert trial["parent"]["verdict"] == "fail" and trial["branch"]["verdict"] == "pass"
    assert len(bank["parents"]) == 18 and len(bank["forks"]) == 216
    for path, content in [(DEMO, page(bank)), (TRIAL, bundle.canonical(trial))]:
        if args.write:
            path.write_bytes(content)
        if path.read_bytes() != content:
            raise SystemExit(f"{path} differs from computed evidence")
    print("18 parent runs, 216 verified forks and a replayable regression")
