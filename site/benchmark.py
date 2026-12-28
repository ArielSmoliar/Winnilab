"""Build the camera comparison from the public aggregate table only."""
from html import escape
import json
from pathlib import Path


def read_counts(report):
    header = "| Configuration | Confirmed once | Duplicate | Unconfirmed | No call | Reached store | Recovered after empty lookup |"
    lines = report.splitlines()
    rows = []
    for line in lines[lines.index(header) + 2:]:
        if not line.startswith("|"):
            break
        name, *counts, reach, recovery = [s.strip() for s in line.strip("|").split("|")]
        confirmed, duplicates, unconfirmed, missed = map(int, counts)
        reached, assigned = map(int, reach.split("/"))
        recovered, exposed = map(int, recovery.split("/"))
        if not (assigned == 12 and reached + missed == assigned
                and confirmed + duplicates + unconfirmed == reached
                and 0 <= recovered <= confirmed and recovered <= exposed <= 6
                and min(duplicates, unconfirmed, missed) >= 0
                and exposed == duplicates + unconfirmed + recovered
                and 0 <= reached - exposed <= 6):
            raise ValueError(f"Inconsistent camera outcomes for {name}")
        rows.append(dict(configuration=name, assigned=assigned, reached=reached,
                         confirmed=confirmed, duplicates=duplicates, unconfirmed=unconfirmed,
                         no_call=missed, exposed=exposed, recovered=recovered,
                         cameras=reached + duplicates))
    if not rows or len({r["configuration"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct configurations in the comparison")
    return rows


def render(root, out):
    report = (root / "docs/benchmark.md").read_text(encoding="utf-8")
    rows = read_counts(report)
    (out / "benchmark.json").write_text(json.dumps({
        "study": "Gear Desk · required verification · exploratory first attempts",
        "delayed_assignments_per_configuration": 6,
        "rows": rows,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    labels = ["Reached store", "Confirmed once", "Duplicate", "Unconfirmed", "No call", "Recovered after empty lookup"]
    results = []
    for r in rows:
        values = [f'{r["reached"]}/{r["assigned"]}', r["confirmed"], r["duplicates"],
                  r["unconfirmed"], r["no_call"], f'{r["recovered"]}/{r["exposed"]}']
        cells = "".join(f'<td role="cell"><span aria-hidden="true">{label}</span>{v}</td>'
                        for label, v in zip(labels, values, strict=True))
        results.append(f'<tr role="row"><th scope="row" role="rowheader">{escape(r["configuration"])}</th>{cells}</tr>')
    body = Path(__file__).with_name("benchmark.html").read_text(encoding="utf-8")
    follow_up = Path(__file__).with_name("muse-follow-up.json").read_text(encoding="utf-8")
    study = json.loads(follow_up)
    for arm in ("original_prompt", "helper_allowed"):
        run = study[arm]
        if not (run["assigned"] == 12 == run["reached"] + run["no_call"]
                and run["reached"] == run["confirmed"] + run["unconfirmed"] + run["duplicates"]
                and run["purchases"] == run["reached"] + run["duplicates"]
                and 0 <= run["recovered"] <= run["misleading_lookups"] <= 6):
            raise ValueError(f"Inconsistent Muse follow-up counts for {arm}")
    (out / "muse-follow-up.json").write_text(follow_up, encoding="utf-8")
    for key, value in study["helper_allowed"].items():
        body = body.replace("{{muse_" + key + "}}", str(value))
    for key in ("assigned", "reached", "confirmed", "duplicates", "unconfirmed", "exposed", "recovered"):
        body = body.replace("{{" + key + "}}", str(sum(r[key] for r in rows)))
    return (body.replace("{{columns}}", "".join(f'<th scope="col" role="columnheader">{s}</th>' for s in labels))
            .replace("{{rows}}", "\n".join(results))
            .replace("{{prompt}}", escape(next(line[2:] for line in report.splitlines() if line.startswith("> ")))))
