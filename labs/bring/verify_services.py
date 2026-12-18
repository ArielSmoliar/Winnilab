"""Exercise two independent services over real local HTTP and MCP. Compare the offline demo."""
import argparse
import asyncio
import base64
import json
from pathlib import Path

from bring.trial import trial

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "docs/demos"
ASSETS = HERE / "service_demo"
ORDERS = {
    "camera": dict(key="kit-42", item="camera", qty=1),
    "library": dict(key="reader-7", item="atlas", qty=2),
}


async def evidence():
    data = {}
    for name, order in ORDERS.items():
        config = json.loads((HERE / f"services/{name}.json").read_text())
        trials = {}
        for fault in ("normal", "lost_reply", "stale_read"):
            for policy in ("retry", "recover"):
                report = await trial(config, **order, fault=fault, policy=policy)
                duplicate = policy == "retry" and fault != "normal"
                assert report["match"] is True, report
                assert report["verdict"] == ("fail" if duplicate else "pass")
                for run in report["runs"].values():
                    assert run["fired"] is (fault != "normal")
                    assert len(run["ledger"]) == (2 if duplicate else 1)
                    assert run["receipt"] == ("R-2" if duplicate else "R-1")
                    assert run["state"][order["item"]] == config["state"][order["item"]] - (
                        order["qty"] * len(run["ledger"]))
                    assert sum(e["kind"] == fault for e in run["events"]) == int(fault != "normal")
                trials[f"{fault}/{policy}"] = report
                print(name, fault, policy, report["verdict"], "· HTTP and MCP match", flush=True)
        data[name] = dict(config=config, trials=trials)
    return data


def build(data):
    logo = (ROOT / "src/winnilab/viewer/winni.png").read_bytes()
    html = (ASSETS / "index.html").read_text()
    return (html.replace("@LOGO@", "data:image/png;base64," + base64.b64encode(logo).decode())
            .replace("@STYLE@", (ASSETS / "style.css").read_text())
            .replace("@JS@", (ASSETS / "app.js").read_text())
            .replace("@DATA@", json.dumps(data, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate both reviewed artifacts")
    args = parser.parse_args()
    data = asyncio.run(evidence())
    example = data["camera"]["trials"]["lost_reply/retry"]
    for name, content in [("m12.json", json.dumps(example, sort_keys=True, indent=2) + "\n"),
                          ("m12.html", build(data))]:
        path = DEMO / name
        if args.write:
            path.write_text(content, encoding="utf-8")
        elif path.read_bytes() != content.encode():
            raise SystemExit(f"{name} differs from local results. Review before using --write.")
    print("Verified 24 service runs · 12 matching HTTP/MCP pairs")
