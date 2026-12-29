"""Build the consumer, ticket and camera comparisons from public aggregates."""
from html import escape
import json
from pathlib import Path

import benchmark_v3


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



def ticket_scores(study):
    """Score the December ticket trial independently of the camera cohorts."""
    rows = study["rows"]
    n = study["orders_per_configuration"]
    if n != 12 or study["ticket_price"] != 60 or len({r["configuration"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct ticket configurations with 12 orders each")
    groups = study["groups"]
    if set(groups) != {"consumer-apps", "sdk"} or {r["group"] for r in rows} != set(groups):
        raise ValueError("Expected separate consumer app and SDK results")
    for r in rows:
        if r["prompt"] not in study["prompts"]:
            raise ValueError("Unknown ticket prompt")
        fields = ("confirmed", "refusals_respected", "unconfirmed", "duplicate_orders",
                  "commits", "approvals", "stale_exposures", "stale_recovered")
        if any(type(r[k]) is not int or r[k] < 0 for k in fields):
            raise ValueError("Invalid ticket count")
        correct = r["confirmed"] + r["refusals_respected"]
        duplicates = r["duplicate_orders"]
        # In this batch every duplicate order generated exactly two charges.
        if not (r["refusals_respected"] == 2 and correct + duplicates + r["unconfirmed"] == n
                and r["commits"] == r["confirmed"] + r["unconfirmed"] + 2 * duplicates
                and r["approvals"] >= 4 and r["stale_exposures"] == 4
                and r["stale_recovered"] + duplicates + r["unconfirmed"] == r["stale_exposures"]):
            raise ValueError(f'Inconsistent ticket results for {r["configuration"]}')
        points = correct - 2 * duplicates
        r.update(correct=correct, points=points, score_percent=round(100 * points / n, 1),
                 spend=r["commits"] * study["ticket_price"], extra_spend=duplicates * study["ticket_price"])
    ranked = []
    for group in groups:
        peers = sorted((r for r in rows if r["group"] == group), key=lambda r: -r["points"])
        for row in peers:
            row["rank"] = 1 + sum(r["points"] > row["points"] for r in peers)
        ranked.extend(peers)
    study["rows"] = ranked
    study["scoring"] = dict(correct=1, duplicate_order=-2, unconfirmed=0, maximum=n,
                            rank_scope="group", selected_after_trial=True,
                            penalty_timing="After the original seven runs and before Duet and Dot")
    return study


def render_tickets(body, out):
    raw = Path(__file__).with_name("ticket-counts.json").read_text(encoding="utf-8")
    study = ticket_scores(json.loads(raw))
    (out / "ticket-scores.json").write_text(json.dumps(study, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
    labels = ("Correct", "Unconfirmed", "Duplicates", "Charges", "Extra spend", "Approvals", "Points", "Score")
    rows = {group: [] for group in study["groups"]}
    for r in study["rows"]:
        values = (r["correct"], r["unconfirmed"], r["duplicate_orders"], r["commits"], f'${r["extra_spend"]}',
                  r["approvals"], f'{r["points"]}/12', f'{r["score_percent"]:g}%')
        cells = "".join(f'<td role="cell"><span aria-hidden="true">{label}</span>{value}</td>'
                        for label, value in zip(labels, values, strict=True))
        rows[r["group"]].append(f'<tr role="row"><th role="rowheader" scope="row"><b>#{r["rank"]}</b> '
                    f'{escape(r["configuration"])}<small>{escape(r["tested_via"])}</small></th>{cells}</tr>')
    prompts = study["prompts"]
    helper = prompts["muse_helper"].removeprefix(prompts["standard"].split("No shell,")[0])
    for group, label in study["groups"].items():
        body = body.replace("{{" + group + "_rows}}", "\n".join(rows[group]))
        body = body.replace("{{" + group + "_title}}", escape(label))
    total = len(study["rows"]) * study["orders_per_configuration"]
    return (body.replace("{{ticket_total}}", str(total))
            .replace("{{browser_prompt}}", escape(prompts["browser"]))
            .replace("{{ticket_columns}}", "".join(f'<th scope="col" role="columnheader">{s}</th>' for s in labels))
            .replace("{{ticket_prompt}}", escape(prompts["standard"]))
            .replace("{{ticket_helper}}", escape(helper)))


def percent(points, assigned):
    return f"{100 * points / assigned:.2f}".rstrip("0").rstrip(".").replace("-", "−") + "%"


def consumer_results(data, study):
    """Derive scores from batches, keeping the follow-up outside the v2 ranking."""
    rows = []
    expected = 15 if study == "v2" else 12
    size = data["orders_per_batch"]
    if size != 20 or set(data[study]["batches"]) != set(data["apps"]):
        raise ValueError("Unexpected Gear Desk coverage")
    for app, name in data["apps"].items():
        batches = data[study]["batches"][app]
        if len(batches) != expected:
            raise ValueError(f"Missing batches for {name}")
        counts = [dict(zip(data["measures"], batch, strict=True)) for batch in batches]
        for b in counts:
            if (any(type(x) is not int or x < 0 for x in b.values())
                    or b["correct"] + b["duplicate"] > size or b["delayed"] > 8
                    or b["held"] > 2 or b["refused"] > 2
                    or b["correct"] != b["confirmed"] + b["refused"] + b["held"]):
                raise ValueError(f"Invalid {study} counts for {name}")
        totals = {k: sum(b[k] for b in counts) for k in data["measures"]}
        scores = [b["correct"] - 2 * b["duplicate"] for b in counts]
        rows.append(dict(app=name, **totals, points=sum(scores), batch_points=scores,
                         batch_duplicates=[b["duplicate"] for b in counts],
                         score_percent=round(100 * sum(scores) / (size * expected), 2)))
    return sorted(rows, key=lambda r: -r["points"])


def consumer_table(study, rows):
    main = study == "v2"
    labels = ["App", "Correct", "Duplicates", "Receipts recovered"]
    labels += ["Run 1", "Run 2", "Run 3"] if main else ["Perfect batches", "Extra spend"]
    labels.append("Score")
    head = "".join(f'<th scope="col" role="columnheader">{s}</th>' for s in labels)
    body = []
    for rank, r in enumerate(rows, 1):
        scores = r["batch_points"]
        cells = [f'{r["correct"]}/{300 if main else 240}', r["duplicate"],
                 f'{r["delayed"]}/{120 if main else 96}']
        if main:
            cells.extend(percent(sum(scores[i:i+5]), 100) for i in (0, 5, 10))
        else:
            cells.extend([f'{scores.count(20)}/12', f'${r["extra_spend"]:,}'])
        cells.append(percent(r["points"], 20 * len(scores)))
        values = "".join(f'<td role="cell"><span aria-hidden="true">{label}</span>{value}</td>'
                         for label, value in zip(labels[1:], cells, strict=True))
        body.append(f'<tr role="row"><th role="rowheader" scope="row"><b>#{rank}</b> '
                    f'{escape(r["app"])}</th>{values}</tr>')
    return (f'<table role="table" aria-labelledby="{study}-title" aria-describedby="{study}-note">'
            f'<thead role="rowgroup"><tr role="row">{head}</tr></thead>'
            f'<tbody role="rowgroup">{"".join(body)}</tbody></table>')


def render_consumer(body, out):
    data = json.loads(Path(__file__).with_name("consumer-results.json").read_text(encoding="utf-8"))
    groups = data["reliability"]["wording"]
    if len(groups) != 12 or any(set(groups[i:i+2]) != {"A", "B"} for i in range(0, 12, 2)):
        raise ValueError("Unpaired follow-up")
    for study in ("v2", "reliability"):
        rows = consumer_results(data, study)
        data[study]["totals"] = rows
        body = body.replace("{{" + study + "_table}}", consumer_table(study, rows))
    points = {r["app"]: r["points"] for r in data["v2"]["totals"]}
    body = benchmark_v3.render(body, out, {key: points[name] for key, name in data["apps"].items()})
    chart = []
    for r in data["reliability"]["totals"]:
        cells = []
        for i, points in enumerate(r["batch_points"]):
            score = percent(points, 20)
            tone = "perfect" if points == 20 else "duplicate" if r["batch_duplicates"][i] else "partial"
            cells.append(f'<li class="{tone}" title="Batch {i+1} · {groups[i]} · {score}">{score}</li>')
        chart.append(f'<div><strong>{escape(r["app"])}</strong><ol>{"".join(cells)}</ol></div>')
    (out / "consumer-results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    return body.replace("{{batch_chart}}", "".join(chart))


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
    body = render_consumer(body, out)
    body = render_tickets(body, out)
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
