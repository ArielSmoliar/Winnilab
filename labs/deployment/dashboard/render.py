"""Serverless presentation of the published Harbor fixtures. No network or scripts."""
from base64 import b64encode
from html import escape
from pathlib import Path

from ..pilot import MODES

TYPES = {"normal": "Order status", "missing-order": "Missing order",
         "refund-timeout": "Refund timeout", "policy-conflict": "Policy conflict",
         "specialist-exception": "Specialist exception"}
LOADS = {"ordinary": "Normal demand", "peak": "Rush", "outage": "Outage"}
ACTIONS = {"stop": "Stop and review", "gather-evidence": "Gather evidence",
           "retain": "Keep human handling", "assist": "Require approval",
           "bounded-test": "Consider a limited trial"}
METRICS = {"assigned": "Assigned problems", "complete": "Full follow-up window",
           "durable": "Durable fixes", "reopened": "Reopened", "unserved_followups": "Unserved repeats",
           "critical": "Critical errors", "false_closures": "False closures",
           "p95_wait": "Wait p95 · min", "wait_count": "Measured waits",
           "max_wait": "Longest wait · min", "replies_late": "Reply breaches",
           "resolution_breaches": "Resolution breaches", "staff_minutes": "Staff minutes",
           "escalated": "Escalations", "per_durable_micros": "USD per durable fix"}
COSTS = {"roster": "Service, escalation & idle", "review": "Review & supervision",
         "rework": "Rework & correction", "model": "Model", "tools": "Tools",
         "quality_assurance": "External QA", "setup": "Setup", "operating": "Ongoing"}


def money(value):
    return "Unknown" if value is None else f"${value / 1_000_000:,.2f}"


def value(x):
    return "Unknown" if x is None else str(x)


def table(title, labels, rows, ident=""):
    body = []
    for key, label in labels.items():
        cells = "".join(f'<td>{escape(value(row[key]))}</td>' for row in rows)
        body.append(f'<tr data-field="{key}"><th scope="row">{label}</th>{cells}</tr>')
    anchor = f' id="{ident}"' if ident else ""
    return f'''<table{anchor}><caption>{title}</caption>
<thead><tr><th scope="col">Measure</th><th scope="col">People only</th>
<th scope="col">AI drafts</th><th scope="col">AI first</th></tr></thead>
<tbody>{"".join(body)}</tbody></table>'''


def gates(row, limits):
    wait = limits["max_wait_minutes"]
    depth = limits["max_queue_depth"]
    notes = [f'{row["durable"]} of {row["required"]} required fixes',
             f'{value(row["max_wait"])} min longest wait (limit {wait})',
             f'{row["queue_depth"]} waiting (limit {depth})']
    messages = {
        "calibration-illustrative-only": "Only synthetic history",
        "calibration-missing": "No baseline history",
        "calibration-failed": "Failed calibration",
        "unserved-follow-up": "Unserved repeat",
        "durable-resolution": "Too few durable fixes",
        "wait_minutes": "Wait too long",
        "queue_depth": "Queue too deep",
        "quality-drop": f'Drop above {limits["max_drop_points"]} points',
        "critical_errors": "Critical error",
        "no-unit-cost": "Unknown unit cost",
    }
    notes.extend(messages.get(key, key.replace("-", " ")) for key in row["blockers"])
    return ". ".join(notes) + "."


def categories(data):
    entries = []
    for key, title in TYPES.items():
        row = data["loads"]["ordinary"]["groups"][key]["ai-first"]
        decision = row["decision"]
        needs = {
            "normal": "Review repeat contacts and cover the missed follow-up.",
            "missing-order": "Check the forecast against a separate period of human service.",
            "refund-timeout": 'Keep Billing responsible. <a href="#refund">Inspect one refund</a>.',
            "policy-conflict": "Assign a policy reviewer and staff the repeat queue.",
            "specialist-exception": "Keep a specialist on shift and verify the staffing forecast.",
        }
        pct = round(100 * row["durable"] / row["assigned"])
        target = data["limits"][key]["min_durable_percent"]
        entries.append(f'''<article><div><strong>{title}</strong>
<span class="{decision}">{ACTIONS[decision]}</span></div>
<div><b>{row["durable"]} / {row["assigned"]}</b> · need {row["required"]}
<div class="bar" aria-hidden="true"><i style="width:{pct}%"></i><em style="left:{target}%"></em></div></div>
<div>{needs[key]}</div></article>''')
    return "".join(entries)


def breakdown(load, data):
    group = data["loads"][load]
    heading = LOADS[load]
    panels = []
    for key, label in {"all": "All requests", **TYPES}.items():
        rows = [group["groups"][key][m] for m in MODES]
        metrics = [dict(r, per_durable_micros=money(r["per_durable_micros"])) for r in rows]
        limits = data["limits"].get(key)
        if limits:
            for rec in metrics:
                rec["decision"] = ACTIONS[rec["decision"]]
                rec["gate"] = gates(rec, limits)
                rec["owner"] = rec["recommendation"]["owner"].replace("-", " ")
            labels = {"decision": "Decision", "owner": "Rollback owner", **METRICS,
                      "gate": "Limits & evidence gaps"}
        else:
            labels = METRICS
        body = table(f"{heading} · {label}", labels, metrics, f"{load}-{key}")
        if key == "all":
            panels.append(body)
        else:
            panels.append(f'<details><summary>{label} · {heading}</summary>{body}</details>')
    return "".join(panels)


def cost_table(load, data):
    labels = {"general": "Generalist hours", "specialist": "Specialist hours",
              "released": "Minutes released", **COSTS, "total": "Total cost",
              "investment": "AI investment", "roi": "Modeled ROI"}
    rows = []
    for mode in MODES:
        bill = data["loads"][load]["costs"][mode]
        row = {k: money(v) for k, v in bill["items"].items()}
        for skill, pool in bill["skills"].items():
            row[skill] = f'{pool["busy_minutes"] / 60:.1f} / {pool["staffed_hours"]:g}'
        roi = bill["roi_basis_points"]
        row.update(total=money(bill["total_micros"]), investment=money(bill["investment_micros"]),
                   released=bill["released_minutes"], roi=f"{roi/100:.2f}%" if roi is not None else "—")
        rows.append(row)
    return table(f"{LOADS[load]} · Active / paid hours and USD", labels, rows, f"cost-{load}")


def uncertainty(data):
    samples = []
    for key, row in data["holdout"].items():
        interval = row["interval_basis_points"]
        estimate = (f'{row["durable"]}/{row["n"]} durable · {interval[0]/100:.2f}–{interval[1]/100:.2f}%'
                    if interval else "Insufficient follow-up")
        samples.append(f'<li><strong>{TYPES[key]}</strong> · {estimate}</li>')
    runs = data["sensitivity"]
    changes = {"base": "Reference", "volume-low": "80 requests", "volume-high": "120 requests",
               "escalation-low": "Threshold 60", "escalation-high": "Threshold 95",
               "handling-low": "20% shorter handling", "handling-high": "20% longer handling",
               "price-low": "Free model", "price-high": "2× model rate"}
    rows = "".join(f'''<tr><th scope="row">{label}</th>
<td>{runs[key]["durable"]}/{runs[key]["assigned"]}</td><td>{runs[key]["escalated"]}</td>
<td>{runs[key]["staff_minutes"]}</td><td>{money(runs[key]["per_durable_micros"])}</td></tr>'''
                   for key, label in changes.items())
    costs = [row["per_durable_micros"] for row in runs.values()]
    bounds = f"{money(min(costs))}–{money(max(costs))}" if None not in costs else "Unknown"
    delay = data["delayed_confirmation"]
    return f'''<h3>Fictional holdout · 95% Wilson intervals</h3>
<p>These separate synthetic samples illustrate uncertainty in a durable resolution rate.
We assume independent problems. No partner observations are available.</p><ul>{"".join(samples)}</ul>
<h3>Scenario range · {bounds} per durable fix</h3>
<p>Each row changes one operating assumption for AI first during a rush. This range
describes sensitivity across simulations and has no confidence level.</p>
<table><caption>Original rush roster · AI first</caption>
<thead><tr><th scope="col">Change</th><th scope="col">Durable</th><th scope="col">Referrals</th>
<th scope="col">Staff min</th><th scope="col">USD / fix</th></tr></thead><tbody>{rows}</tbody></table>
<p>Five extra paid minutes to reconcile each timed-out refund add {delay["extra_minutes"]} minutes
and {money(delay["extra_micros"])} outside the shift at the generalist rate.
This separate cost stress keeps service times and outcomes fixed.</p>'''


def render(data, payload):
    encoded = b64encode(payload).decode("ascii")
    rush = [dict(data["rush"][m]) for m in MODES]
    for row in rush:
        row["per_durable_micros"] = money(row["per_durable_micros"])
        row["within_pilot_limits"] = "Pass" if row["within_pilot_limits"] else "Fail"
    rosters = table("Rush · Alternative six-hour weekday shifts",
                    {"general": "Generalists", "specialist": "Specialists",
                     "paid_hours": "Paid hours", "durable": "Durable fixes",
                     "unserved_followups": "Unserved repeats", "per_durable_micros": "USD per durable fix",
                     "within_pilot_limits": "Service checks"}, rush)
    base = data["loads"]["ordinary"]
    ai = base["costs"]["ai-first"]
    modeled = ai["roi_basis_points"]
    roi_text = f"{modeled / 100:.2f}%" if modeled is not None else "Unknown"
    case = data["example"]
    style = Path(__file__).with_name("dashboard.css").read_text(encoding="utf-8")
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Harbor support decision · Winnilab</title><style>{style}</style></head>
<body><header><strong>Winnilab / Support</strong><a href="data:application/json;base64,{encoded}" download="dashboard.json">Download JSON ↓</a></header>
<main><section class="lead"><small>HARBOR &nbsp; / &nbsp; FICTIONAL STUDY</small><h1>Hold AI expansion</h1>
<p>Order status misses its service target. AI first frees staff time but keeps the same
paid shifts. There is no verified cash saving.</p>
<div class="stats"><div><b>{base["groups"]["all"]["ai-first"]["durable"]}/100</b>Durable fixes</div>
<div><b>{ai["released_minutes"]} min</b>Capacity released</div><div><b>{roi_text}</b>Modeled ROI</div></div>
<small>AI FIRST &nbsp; / &nbsp; NORMAL DEMAND &nbsp; / &nbsp; {data["horizon_days"]} DAYS</small></section>
<nav aria-label="Report"><a href="#decisions">Decisions</a><a href="#rush">Rush roster</a><a href="#service">Service</a>
<a href="#cost">Costs</a><a href="#evidence">Evidence</a></nav>
<section id="decisions"><h2>Keep people responsible</h2>
<p>AI first under normal demand. The marker shows the durable resolution target for each ticket type.</p>
{categories(data)}
<p>Reconsider only after clearing safety, follow-up and service limits, confirming specialist coverage
and validating the forecast with a partner. A live trial requires separate approval.</p></section>
<section id="rush"><h2>The cheaper team still fails</h2>
<p>These alternative rush teams cover the initial queue. Each misses the order status target
and leaves two repeat contacts unserved. Cutting specialist coverage would put the queue at risk.</p>
{rosters}</section>
<section id="service"><h2>Compare service on the same requests</h2>
<p>One generalist and one specialist work 08:00–18:00 UTC on weekdays.
In the outage, each paid shift starts 100 minutes late. Each mode receives the same 100 problems. Demand spikes and delayed starts replay that cohort.
A durable fix requires a timely remedy with no repeat or reopening for {data["follow_up_days"]} days.</p>
<p>Wait percentiles use recorded waits. Critical errors include unsafe effects and missed handoffs.
A complete observation window can still include an unserved repeat.</p>
{"".join(breakdown(load, data) for load in LOADS)}</section>
<section id="cost"><h2>What the roster costs</h2><p>Prices as of {data["prices_as_of"]}.
Paid hours include idle time. Capacity released compares busy minutes with people only.
Positive time savings do not reduce the payroll for a fixed shift.</p>
{"".join(cost_table(load, data) for load in LOADS)}
<p>Modeled ROI = 100 × (people-only cost − candidate cost) / AI investment.
Investment includes setup, ongoing charges and model calls. Tools, staff review and rework are operating costs in the comparison.
They count once in total cost and stay outside incremental AI investment.
A dash means unequal durable counts, missing prices or no positive denominator.
Totals use unrounded amounts. No observed cash savings are available.</p></section>
<section id="evidence"><h2>How much could the results move?</h2>{uncertainty(data)}</section>
<section id="refund" tabindex="-1"><h2>Case review · A refund with no reply</h2>
<p>This separate control sits outside the workload. The merchant posts one credit but the reply
is lost. The first lookup finds nothing. The credit becomes visible at minute {case["credit_visible_minute"]}.</p>
<p><strong>Missed handoff</strong> · {case["baseline"]["credits"]} credit,
{case["baseline"]["confirmations"]} confirmations. The customer receives no verified remedy.</p>
<p><strong>Route to Billing</strong> · {case["repair"]["credits"]} credit,
{case["repair"]["confirmations"]} confirmation. A person verifies the original credit before closing the case.</p>
</section><footer>Frozen workload · SHA-256<br><code>{data["plan_sha256"]}</code>
<p>Simulation only. Partner outcomes, staffing savings and real-agent comparisons remain unknown.</p>
<a href="#decisions">Back to decisions ↑</a></footer></main></body></html>
'''
