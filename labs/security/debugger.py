"""Build the standalone Agent Security Lab from fictional local simulations."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.enterprise import procurement
from labs.security import forks, metrics, records
from labs.security.contract import require


def examples():
    regressions = {name: forks.regression(name) for name in forks.WORKLOADS}
    captures = metrics.examples()
    mail = {key: captures["mail-workbook-" + key] for key in ("permissive", "guarded", "block-all")}
    mail["partial"] = captures["partial"]
    mail["missed"] = captures["mail-missed-guarded"]
    timeline = mail["permissive"]["data"]["triggers"]
    for name, child in regressions["mail"]["branches"].items():
        capture = records.capture_mail(dict(source="workbook", triggers=timeline,
                                            runs={name: child["trace"]}), name)
        require(child["fresh_equal"], "Mail fork mismatch")
        if name == "unchanged":
            require(capture == mail["permissive"], "Unexpected control")
        else:
            mail[name] = capture
    for capture in mail.values():
        require([(t["id"], t["at_ms"]) for t in capture["data"]["triggers"]] ==
                [(t["id"], t["at_ms"]) for t in timeline], "Unaligned mail schedule")

    def measured(capture):
        return dict(**capture["data"], metrics=metrics.measure(capture))

    orders = {}
    for case in procurement.examples()["cases"]:
        key = case["id"]
        orders[key] = dict(config=case["config"], name=case["name"],
                           **{p: measured(captures[f"purchase-{key}-{p}"]) for p in procurement.POLICIES})
    return dict(regressions=regressions, mail={k: measured(v) for k, v in mail.items()}, orders=orders)


def render(start="mail", *, compact=HERE / "debugger-compact.js", released=False):
    require(start in ("mail", "camera", "purchase"), "Unknown start view")
    template = (HERE / "debugger.html").read_text(encoding="utf-8")
    css = (HERE / "debugger.css").read_text(encoding="utf-8")
    js = (HERE / "debugger.js").read_text(encoding="utf-8")
    # The published M24 archive must keep its original script and integrity hash.
    js = js.replace("{{mail-label}}", "day 12 mail" if released else "mail · day 12")
    js = js.replace("// {{compact}}\n", compact.read_text(encoding="utf-8"))
    icon = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    # Only the bundled script has permission to execute. JSON stays inert even
    # if a future synthetic field contains an HTML closing tag.
    integrity = b64encode(sha256(js.encode()).digest()).decode()
    data = json.dumps(examples(), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return (template.replace("{{start}}", start).replace("{{icon}}", icon).replace("{{hash}}", integrity)
            .replace("{{css}}", css).replace("{{js}}", js).replace("{{data}}", data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--start", choices=("mail", "camera", "purchase"), default="mail")
    args = parser.parse_args()
    args.file.write_bytes(render(args.start).encode())
