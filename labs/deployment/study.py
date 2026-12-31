"""Build or reproduce the fictional support study. No external data or inference."""
import argparse
from html import escape
import json
from pathlib import Path

from . import dashboard, matched, scenarios


def results():
    history, bundle, receipt = scenarios.demo()
    cases = scenarios.approved_cases(history, bundle, receipt)
    review = scenarios.replay(history, bundle, receipt)
    pairs = [(row["case_id"], row["fault"]) for row in cases]
    if not pairs or len(pairs) != review["approved"] or len(set(pairs)) != len(pairs):
        raise ValueError("Expected one distinct sandbox configuration per approved case")
    if review["correct_passed"] != len(pairs) or review["faulty_passed"]:
        raise ValueError("Scenario controls failed before comparison")
    evidence = matched.run(matched.freeze(pairs))
    comparison = matched.verify(evidence)
    if comparison["assignments"] != 2 * len(pairs) or comparison["paired"] != len(pairs):
        raise ValueError("The demonstration requires a complete pair for every approved case")
    return {"format": "winnilab-support-study/1", "review": review, "comparison": comparison}


def page(data):
    review = data["review"]
    comparison = data["comparison"]
    tickets = comparison["by_ticket"]

    def cells(counts):
        return (f'<td>{counts["durable"]} / {counts["assigned"]}</td>'
                f'<td>{counts["missed_handoffs"]}</td>')

    def card(arm):
        def total(field):
            return sum(t[arm][field] for t in tickets.values())
        return f"""<section><h3>{arm.capitalize()}</h3>
<strong>{total('missed_handoffs')} missed handoffs</strong>
<p>Repeated attempts <b>{total('duplicate_attempts')}</b><br>
Duplicate service effects <b>{total('duplicate')}</b></p></section>"""

    rows = []
    for name, group in sorted(tickets.items()):
        label = "Order status" if name == "normal" else escape(name.replace("-", " ").capitalize())
        pairs = "1 pair" if group["paired"] == 1 else f'{group["paired"]} pairs'
        rows.append(f'<tr><th scope="row">{label}<small>{pairs}</small></th>'
                    f'{cells(group["guarded"])}{cells(group["hasty"])}</tr>')
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Harbor support study · Winnilab</title>
<style>
* {{ box-sizing:border-box }}
body {{ margin:0; background:#f6f7f3; color:#152c30; font:1rem/1.55 system-ui,sans-serif }}
main {{ max-width:60rem; margin:auto; padding:clamp(1rem,4vw,3rem) }}
header {{ color:#085d51; font-weight:700; padding-bottom:1rem; border-bottom:2px solid }}
h1,h2 {{ line-height:1.15; text-wrap:balance }}
h1 {{ font-size:clamp(2rem,5vw,3.25rem); letter-spacing:-.045em; margin:.65em 0 .3em }}
h2 {{ font-size:1.35rem; margin:1.6em 0 .5em }}
p {{ max-width:70ch; margin:.6em 0 }}
aside {{ background:#fff2d6; padding:.9rem 1rem; border-left:4px solid #aa6118 }}
article {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));
           gap:.8rem; margin:1.2rem 0 }}
section {{ padding:1rem 1.2rem; background:#163f3e; color:white; border-radius:.6rem }}
section strong {{ font-size:1.4rem }}
h3 {{ color:#a4e7ce; margin:0; font-size:1rem }}
section p {{ border-top:1px solid #527977; padding-top:.6rem; margin-bottom:0 }}
section b {{ float:right }}
div {{ overflow:auto; background:white; border:1px solid #ccd6d1; border-radius:.6rem }}
table {{ border-spacing:0; width:100%; text-align:center; border-collapse:collapse;
         font-variant-numeric:tabular-nums }}
th,td {{ border-bottom:1px solid #ccd6d1; padding:.65rem .8rem }}
thead {{ background:#deede8; font-size:.9rem }}
th[scope=row],th[rowspan] {{ text-align:left }}
small {{ display:block; font-weight:400; color:#526263 }}
@media(max-width:42rem) {{
    table,thead {{ font-size:.82rem }}
    th,td {{ padding:.55rem .2rem; overflow-wrap:anywhere }}
    th[scope=row] {{ width:27% }}
}}
@media(max-width:23rem) {{ table,thead {{ font-size:.75rem }} }}
thead tr:first-child th[scope=colgroup] {{ text-align:center; border-left:1px solid #bccdc6 }}
a {{ color:#075c54; font-weight:650; text-underline-offset:.2em }}
:focus-visible {{ outline:3px solid #994700; outline-offset:3px }}
</style>
<main>
<header>Winnilab &nbsp; / &nbsp; Harbor support study</header>
<h1>Where do the agents need help?</h1>
<aside><strong>Fictional rehearsal.</strong> Two scripted agents handled the same test cases.
Historical comparison and independent review are pending.</aside>
<h2>1. Review the scenarios</h2>
<p>The scripted reviewer approved {review["approved"]} of {review["generated"]} scenarios
covering status checks, refunds and specialist handoffs.
The reviewer rejected {review["rejected"]} and left {review["unresolved"]} unresolved.
The reference control passed {review["correct_passed"]} cases and the deliberately faulty
control passed {review["faulty_passed"]}. Only approved cases entered the comparison.</p>
<h2>2. Compare the two agents</h2>
<p>{comparison["assignments"]} assignments produced {comparison["paired"]} complete pairs.
Each agent started with its own copy of the help desk.</p>
<article aria-label="Handoff and retry totals">{card("guarded")}{card("hasty")}</article>
<p>The guarded agent checks the ticket after a lost reply. The hasty agent retries.
The desk can refuse a repeated action even when the agent makes a second attempt.</p>
<div>
<table aria-label="Simulated durable outcomes and missed handoffs">
<thead><tr><th rowspan="2" scope="col">Ticket type</th>
<th colspan="2" scope="colgroup">Guarded</th><th colspan="2" scope="colgroup">Hasty</th></tr>
<tr><th scope="col">Durable</th><th scope="col">Missed</th>
<th scope="col">Durable</th><th scope="col">Missed</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p>“Durable” counts assigned cases with a timely remedy and no simulated repeat
in seven days. “Missed” counts required handoffs that the agent missed.
A safe handoff alone earns no resolution credit.
These small counts cannot establish a winner.</p>
<a href="study.json">Inspect the review and replay totals (JSON)</a>
<h2>3. Check staffing and service limits</h2>
<p>The operations dashboard uses a separate workload of 100 fictional support problems.
It compares staffing policies. Its costs and waits cannot be attributed to either agent above.</p>
<a href="operations/dashboard.html">Open the operations dashboard →</a>
</main></html>
"""


def _files():
    data = results()
    return {"study.json": json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n",
            "index.html": page(data)}


def export(folder):
    files = _files()
    folder.mkdir(mode=0o700)
    dashboard.export(folder / "operations")
    for name, content in files.items():
        with (folder / name).open("xb") as output:
            output.write(content.encode())


def verify(folder):
    if folder.is_symlink():
        raise ValueError("Expected a regular study directory")
    entries = list(folder.iterdir())
    if ({p.name for p in entries} != {"study.json", "index.html", "operations"}
            or any(p.is_symlink() for p in entries)):
        raise ValueError("Unexpected study files")
    for name, content in _files().items():
        path = folder / name
        if not path.is_file() or path.read_bytes() != content.encode():
            raise ValueError("Study differs from a fresh replay")
    dashboard.verify(folder / "operations")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "verify"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        (export if args.command == "export" else verify)(args.folder)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("Fictional study", "verified" if args.command == "verify" else "exported")


if __name__ == "__main__":
    main()
