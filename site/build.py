"""Build a self-contained tutorial site from reviewable Winnilab examples."""
from base64 import b64encode
from contextlib import chdir
import json
import shutil
import struct
from html import escape
from pathlib import Path

import benchmark
import camera_guide
import connect_any
import real_agent
from hosted import style_site
from seo import publish_metadata
from lessons import LESSONS
from quickstart import walkthrough
import support
from labs.security import debugger, forks
from labs.bring.bring import shopping
from labs.benchmark import evaluators, profiles
from labs.benchmark.comparisons import public as comparisons
from labs.benchmark.replay import case as replay, timing, viewer
from labs.deployment import report as support_report

HERE = Path(__file__).resolve().parent
PLAYGROUND = HERE / "playground"
HEADER = (PLAYGROUND / "header.html").read_text(encoding="utf-8")
ROOT = HERE.parent
OUT = ROOT / "dist/site"
GIT = "https://github.com/ArielSmoliar/Winnilab"
URL = "https://arielsmoliar.github.io/Winnilab/"
FEEDBACK_API = "https://winnilab-feedback.ariel-smoliar.chatgpt.site/api/feedback"
ISSUE = GIT + "/issues/new?template=field-test.yml"
SUMMARY = "Simulate AI deployments with Winnilab. Compare support staffing, service and costs, or replay agent failures and test fixes before release."
LOGO = '<img src="winni.png" width="48" height="48" alt="">'
GROUPS = ("Investigation", "Experiment", "Debugger", "Debugger", "Debugger",
          "Google ADK", "Experiment Studio", "Living Worlds", "Regression", "Evidence Lab", "Agent lab", "Regression Studio", "Agent Connect", "Service Lab", "Test Runner", "Living Worlds 2.0", "Incident Lab", "Fork Lab", "Team Lab", "Adoption pilot", "Workspace",
          "Poppy Lab", "Delegation Lab", "Enterprise Lab", "Reliability Studio", "Validation Lab", "Agent Security Lab")


def write(name, content):
    (OUT / name).write_text(content, encoding="utf-8")


def assets():
    demos = OUT / "demos"
    demos.mkdir(parents=True, exist_ok=True)
    write(".nojekyll", "")
    for asset in ("compare-agents.css", "compare-agents-model.js", "compare-agents.js", "test-winner.js"):
        shutil.copy(PLAYGROUND / asset, OUT)
    comparison = (PLAYGROUND / "compare-agents.html").read_text(encoding="utf-8")
    runner = b64encode((PLAYGROUND / "compare_agents.py").read_bytes()).decode("ascii")
    comparison = comparison.replace("{{header}}", HEADER).replace("{{runner}}", runner)
    for guide, name, description in (
        ("compare-agents", "Compare my agents",
         "Give two agents identical requests, replay their decisions and compare service outcomes, cost and review time. Practice first or run two Python agents locally."),
        ("test-winner", "Test the winning setup on new cases",
         "Keep your chosen agents fixed. Test them on unfamiliar requests, inspect the service records and try a way to prevent duplicates."),
    ):
        write(guide + ".html", comparison.replace("{{guide}}", guide)
              .replace("{{name}}", name).replace("{{description}}", description))
    for asset in ("design.css", "home.css", "home.js", "navigation.js",
                  "guide.css", "guide.js", "shopper.js", "llm.css", "llm.js",
                  "trials.js", "trials.css", "camera-model.js", "deploy.js", "deploy.css", "launch.png",
                  "monitor.js", "monitor.css", "monitor.png", "agent-options.js",
                  "pr-review.js", "review-model.js", "pr-review.css", "review-lab.png",
                  "connect-any.js", "connect-any.css",
                  "real-agent.js", "real-agent.css",
                  "optimize.js", "optimize-model.js", "optimize.css",
                  "production.js", "production-model.js", "production.css",
                  "economics.js", "economics-model.js", "economics.css",
                  "simulation.js", "simulation-model.js", "simulation.css",
                  "trace.js", "trace-model.js", "trace.css", "trace.png",
                  "swarm.js", "swarm-model.js", "swarm.css", "swarm.png",
                  "workflow.js", "workflow-model.js", "workflow-language.js", "workflow.css", "workflow.png",
                  "model-shop.png", "shop.png", "items.png", "dm-sans.woff2", "dm-sans-license.txt"):
        shutil.copy(PLAYGROUND / asset, OUT)
    shutil.copy(ROOT / "docs/images/winni-hills.png", OUT)
    shutil.copy(ROOT / "docs/demos/insurance.html", OUT)
    shutil.copy(ROOT / "docs/images/insurance.png", OUT)
    for name in ("site.css", "support.css", "support.js", "benchmark.css", "site.js",
                 "play.css", "play.js", "first.css", "first.js", "paths.css", "paths.js", "test.html"):
        shutil.copy(HERE / name, OUT)
    shutil.copy(ROOT / "src/winnilab/viewer/winni.png", OUT / "winni.png")
    shutil.copy(ROOT / "docs/images/winni.png", OUT / "winni-large.png")
    for name in ("winnilab", "studio", "worlds", "replay", "m7-regression", "m8-evidence", "m9-agents", "m10-studio", "m11-connect", "m12-services", "m121-runner", "m122-living", "m13-incident", "m14-forks", "m141-team",
                 "m15-pilot", "m16-workspace", "m18-interop", "m19-governance", "m20-enterprise", "m21-reliability", "m22-validation", "m24-checkout"):
        shutil.copy(ROOT / f"docs/images/{name}.png", OUT)
    for name in ("release.json", "handoff.json", "m1.html", "m2.html", "m3.html",
                 "m4.html", "m5.html", "m6.html", "m6-matrix.html", "m6-study.html",
                 "m7.html", "m8.html", "m9.html", "m9.json", "m10.html", "m10.json",
                 "m11.html", "m11.json", "m12.html", "m12.json", "m121.html", "m121.json",
                 "m122.html", "m122.json", "m122-regression.json",
                 "m13.html", "m13-incident.json", "m13-handoff.json", "m14.html", "m14.json",
                 "m141.html", "m141.json", "m15.html", "m16.html", "m16.json",
                 "m18.html", "m18.json", "m19.html", "m19.json", "m20.html", "m20.json", "m21.html", "m21.json", "m22.html", "m22.json"):
        shutil.copy(ROOT / "docs/demos" / name, demos)
    shutil.copy(ROOT / "labs/enterprise/month.json", demos / "m20-month.json")
    shutil.copy(ROOT / "labs/regression/team.json", demos / "m141-case.json")
    for name in ("camera", "library", "recorded"):
        shutil.copy(ROOT / f"labs/bring/fork_cases/{name}.json", demos / f"m14-{name}.json")
    shutil.copy(ROOT / "examples/booking/incident.txt", demos)
    for record in ("trace.json", "ledger.json"):
        shutil.copy(ROOT / "labs/evidence/examples/incident" / record, demos / f"m13-{record}")
    for record in ("caller.json", "ledger.json"):
        shutil.copy(ROOT / "labs/evidence/examples" / record, demos)


def page(name, title, body, desc=SUMMARY, preview="winnilab"):
    extras = '<link rel="stylesheet" href="play.css">' if name == "play" else ""
    skip = ('<a href="#try" class="skip">Skip to exercise</a>' if name == "play"
            else '<a href="#main" class="skip">Skip to content</a>')
    if name == "study":
        skip = '<a href="#choices" class="skip">Skip to the camera choices</a>'
    if name == "benchmark":
        extras = '<link rel="stylesheet" href="benchmark.css">'
    if name == "profiles-v1":
        extras = '<link rel="stylesheet" href="profiles.css">'
    if name == "support":
        extras = '<link rel="stylesheet" href="support.css"><script defer src="support.js"></script>'
    coverage = feature = '<a href="demos/m6-matrix.html">Test coverage</a>'
    if name in ("study", "benchmark"):
        feature = '<a href="support.html">Support simulator</a>'
    extra_link = coverage if feature != coverage else ""
    home_path = "" if name == "study" else "index.html"
    if name == "study":
        extras = '<link rel="stylesheet" href="first.css">'
    if name == "study" or name.startswith("demos/"):
        header = f"""<header><div class="wrap top">
<a class="brand" href="index.html">{LOGO}Winnilab</a>
<nav aria-label="Main"><a href="{home_path}#tutorials">Tutorials</a>
{feature}
<a href="{home_path}#contribute">Contribute</a></nav>
<a class="git" href="{GIT}">GitHub ↗</a></div></header>"""
    else:
        header = HEADER
        extras += ('<link rel="stylesheet" href="design.css">'
                   '<script defer src="navigation.js"></script>')
    write(name + ".html", f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Winnilab</title>
<meta name="description" content="{escape(desc)}">
<meta property="og:title" content="{escape(title)} · Winnilab">
<meta property="og:image" content="{URL}{preview}.png">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:url" content="{URL}{name}.html">
<link rel="icon" type="image/png" href="winni.png">
<link rel="stylesheet" href="site.css">{extras}<script defer src="site.js"></script>
</head><body>{skip}
{header}
<main id="main" class="wrap">{body}</main>
<footer><div class="wrap"><span>Winnilab · <a href="{GIT}/blob/main/LICENSE">Apache 2.0</a></span>
<a href="benchmark.html">Agent results</a>{extra_link}
<a href="{GIT}/blob/main/ROADMAP.md">Roadmap</a>
<a href="{GIT}/blob/main/CONTRIBUTING.md">Contribution guide ↗</a></div></footer>
</body></html>""")


def comparison():
    rows = []
    for index, (file, policy, key, rooms, receipt) in enumerate([
        ("release", "Worker keys", None, 2, "HH-832"),
        ("handoff", "Shared key", "trip-482", 1, "HH-831"),
    ]):
        events = json.loads((OUT / f"demos/{file}.json").read_text())["events"]
        sends = [e["output"]["key"] for e in events if "price_cents" in e["output"]
                 and "key" in e["output"] and "id" not in e["output"]]
        if (events[5]["output"]["key"] != key or len(sends) != 2
                or events[-1]["output"]["rooms_held"] != rooms
                or events[-2]["output"]["id"] != receipt):
            raise ValueError("Recheck the booking example against the updated records")
        rows.append(f"""<section class="result" id="run{index}" {'' if not index else 'hidden'}>
<h3>{policy}</h3><div><span>Hotel calls <b>{len(sends)}</b></span>
<span>Receipt <b>{receipt}</b></span>
<span>Rooms held <b class="count">{rooms}</b></span></div></section>""")
    svg = (HERE / "banner.svg").read_text().split("    <image href=")[0]
    svg = svg.replace('width="1440" height="372" viewBox="0 0 1440 372"',
                      'viewBox="692 0 712 372"') + "</g></svg>"
    return f"""<section class="compare" aria-label="Compare saved booking runs">
<div class="toolbar"><span>Booking key</span><div role="group" aria-label="Booking key policy">
<button aria-pressed="true" aria-controls="run0">Worker keys</button>
<button aria-pressed="false" aria-controls="run1">Shared key</button></div></div>
{svg}<div aria-live="polite">{''.join(rows)}</div></section>"""


def screenshot_size(name):
    # Reserve the correct space even for images below the fold.
    with (OUT / f"{name}.png").open("rb") as stream:
        width, height = struct.unpack(">II", stream.read(24)[16:])
    return f'width="{width}" height="{height}"'


def paths(runs, case):
    charts = []
    for load in ("peak", "ordinary"):
        setup = f"{load}-1-1-80"
        columns = []
        for label, row in zip(("People only", "AI drafts", "AI first"), runs[setup], strict=True):
            count = row["total"]["resolved"]
            full, rest = divmod(count, 10)
            columns.append(f'<div><span class="dots" aria-hidden="true" '
                           f'style="--full:{full * 10}%;--rest:{rest * 10}%"></span>'
                           f'<b>{count}</b> {label}</div>')
        hidden = "" if load == "peak" else " hidden"
        charts.append(f'<div class="resolutions" id="{load}" data-setup="{setup}"{hidden}>'
                      f'{"".join(columns)}</div>')

    # Stop at the decision point, before either retry policy runs.
    agent, store = [], []
    for call in case["parent"]["trace"][:3]:
        reply, ledger = call["reply"], call["service"]["ledger"]
        tool = f'<code>{escape(call["tool"])}</code>'
        result = reply.get("status") or reply["receipt"] or "No match"
        receipt = f'Receipt {ledger[-1]["receipt"]}' if ledger else "No orders"
        agent.append(f'<li>{tool}<span>{escape(result)}</span></li>')
        store.append(f'<li>{tool}<span>{escape(receipt)}</span></li>')
    views = (f'<ol id="agent-view" aria-label="Agent replies">{"".join(agent)}</ol>'
             f'<ol id="store-view" aria-label="Store records" hidden>{"".join(store)}</ol>')
    return ((HERE / "paths.html").read_text(encoding="utf-8")
            .replace("{{support-preview}}", "".join(charts))
            .replace("{{checkout-preview}}", views))


def first_test():
    case = forks.regression("camera")
    forks.verify(case)
    # The embedded text doubles as an offline download for file:// browsers.
    data = json.dumps(case, indent=2, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c") + "\n"
    write("demos/first-camera.json", data)  # Existing shared links.
    write("demos/camera-replay.json", data)
    write("camera-replay.json", data)
    intro = ("Send the Winnilab owner a private note. No sign-in required." if FEEDBACK_API else
             "Save notes without signing in. Direct guest delivery is not available yet.")
    privacy = ("Your note and the choice shown above go to the private feedback inbox." if FEEDBACK_API else
               "If someone invited you to test, return the saved file to them privately.")
    return (camera_guide.render((HERE / "first.html").read_text(encoding="utf-8"))
            .replace("{{feedback-api}}", escape(FEEDBACK_API))
            .replace("{{feedback-intro}}", intro)
            .replace("{{feedback-privacy}}", privacy)
            .replace("{{first-runs}}", data))


def home(runs):
    """Build the directory and offline replay from the same sources as the study."""
    links = "\n".join(
        f'<a href="{slug}.html"><span>{i:02}</span><strong>{escape(title)}</strong>'
        f'<span>{escape(GROUPS[i-1])}</span><span>{time}</span></a>'
        for i, (slug, title, time, *_) in enumerate(LESSONS, 1)
    )
    case = json.loads((OUT / "camera-replay.json").read_text(encoding="utf-8"))
    results = {key: {"ledger": branch["ledger"], "result": branch["result"]}
               for key, branch in case["branches"].items()}
    template = (PLAYGROUND / "home.html").read_text(encoding="utf-8")
    write("index.html", camera_guide.render(template)
          .replace("{{header}}", HEADER.replace('href="index.html#', 'href="#'))
          .replace("{{paths}}", paths(runs, case))
          .replace("{{lessons}}", links)
          .replace("{{count}}", str(len(LESSONS)))
          .replace("{{results}}", json.dumps(results).replace("<", r"\u003c")))


def guide():
    template = (PLAYGROUND / "guide.html").read_text(encoding="utf-8")
    python = (PLAYGROUND / "shopper.py").read_text(encoding="utf-8")
    write("build.html", template.replace("{{header}}", HEADER).replace("{{python}}", python))

    lesson = (PLAYGROUND / "llm.html").read_text(encoding="utf-8")
    worker = (PLAYGROUND / "model-worker.js").read_text(encoding="utf-8")
    extension = (PLAYGROUND / "llm_extension.py").read_text(encoding="utf-8")
    # Rebuild both branches of the checkout from Winnilab's camera connector.
    with chdir(ROOT):
        reports = [shopping.run("examples.shopper:verify", normal=True),
                   shopping.run("examples.shopper:verify"), shopping.run("examples.shopper:retry")]
    for report in reports:
        shopping.verify(report)
    if [r["verdict"] for r in reports] != ["pass", "pass", "fail"]:
        raise ValueError("The camera lesson needs a normal run, a repair and a duplicate.")
    evidence = json.dumps(reports, separators=(",", ":")).replace("<", r"\u003c")
    write("llm.html", lesson.replace("{{header}}", HEADER).replace("{{reports}}", evidence)
          .replace("{{worker}}", worker).replace("{{python}}", python)
          .replace("{{extension}}", extension))

    # Use the same prompt, model, reply validator and checkout in every export.
    app = (PLAYGROUND / "agent.html").read_text(encoding="utf-8")
    for key, path in (("model", "camera-model.js"), ("shopper", "shopper.js"),
                      ("options", "agent-options.js"), ("app", "agent.js"), ("worker", "model-worker.js")):
        app = app.replace("{{" + key + "}}", (PLAYGROUND / path).read_text(encoding="utf-8"))
    app = (app.replace("{{logo}}", b64encode((OUT / "winni.png").read_bytes()).decode("ascii"))
           .replace("{{license}}", (ROOT / "LICENSE").read_text(encoding="utf-8")))
    sample = {"name": "Scout", "budget": 150, "release": "DEMO"}
    write("shopper.html", app.replace("__PUBLIC_CONFIG__", json.dumps(sample)))
    launch = (PLAYGROUND / "deploy.html").read_text(encoding="utf-8")
    write("deploy.html", launch.replace("{{header}}", HEADER).replace("{{reports}}", evidence)
          .replace("{{file}}", json.dumps(app).replace("<", r"\u003c")))

    monitor = (PLAYGROUND / "monitor.html").read_text(encoding="utf-8")
    write("monitor.html", monitor.replace("{{header}}", HEADER)
          .replace("{{file}}", json.dumps(app).replace("<", r"\u003c")))
    lab = (PLAYGROUND / "pr-review.html").read_text(encoding="utf-8")
    write("pr-review.html", lab.replace("{{header}}", HEADER))
    workflow = (PLAYGROUND / "workflow.html").read_text(encoding="utf-8")
    write("workflow.html", workflow.replace("{{header}}", HEADER))
    swarm = (PLAYGROUND / "swarm.html").read_text(encoding="utf-8")
    write("swarm.html", swarm.replace("{{header}}", HEADER))
    connect = (PLAYGROUND / "connect-any.html").read_text(encoding="utf-8")
    write("connect-any.html", connect.replace("{{header}}", HEADER)
          .replace("{{examples}}", connect_any.build(OUT)))
    test_agent = (PLAYGROUND / "real-agent.html").read_text(encoding="utf-8")
    write("real-agent.html", test_agent.replace("{{header}}", HEADER)
          .replace("{{examples}}", real_agent.build(OUT)))
    desk = ROOT / "labs/deployment"
    rates = json.loads((desk / "economics/prices.json").read_text(encoding="utf-8"))["cents"]
    handling = json.loads((desk / "examples/operations.json").read_text(encoding="utf-8"))["handling_minutes"]
    optimize = (PLAYGROUND / "optimize.html").read_text(encoding="utf-8")
    write("optimize.html", optimize.replace("{{header}}", HEADER))
    production = (PLAYGROUND / "production.html").read_text(encoding="utf-8")
    write("production.html", production.replace("{{header}}", HEADER))
    economics = (PLAYGROUND / "economics.html").read_text(encoding="utf-8")
    write("economics.html", economics.replace("{{header}}", HEADER)
          .replace("{{price}}", str(rates["model_call"] / 100))
          .replace("{{wage}}", str(rates["supervision_hour"] / 100))
          .replace("{{review}}", str(handling["review"][1])))
    example = ROOT / "labs/evidence/examples/incident"
    sample = {key: json.loads((example / f"{key}.json").read_text(encoding="utf-8"))
              for key in ("trace", "ledger")}
    simulation = (PLAYGROUND / "simulation.html").read_text(encoding="utf-8")
    write("simulation.html", simulation.replace("{{header}}", HEADER)
          .replace("{{example}}", json.dumps(sample).replace("<", r"\u003c")))
    trace = (PLAYGROUND / "trace.html").read_text(encoding="utf-8")
    recorder = b64encode((PLAYGROUND / "record_trace.py").read_bytes()).decode()
    write("trace.html", trace.replace("{{header}}", HEADER).replace("{{recorder}}", recorder))


def study():
    links = "".join(f"""<a class="row" href="{slug}.html"><span class="num">{n:02}</span>
<strong>{title}</strong><span class="topic">{GROUPS[n-1]}</span><span>{time}</span>
<span aria-hidden="true">→</span></a>""" for n, (slug, title, time, *_) in enumerate(LESSONS, 1))
    page("study", "Camera field study", f"""
{first_test()}
<section class="hero"><div>
<div class="eyebrow">AI agent simulation &amp; replay</div>
<h2>One receipt.<br><em id="room-count">Two rooms.</em></h2>
<p>Why did an AI agent book twice? Rewind 21 simulated days, find the missing booking key and test a fix in your browser.</p>
<div class="actions"><a class="primary" href="investigate.html">Start the investigation →</a>
<a href="play.html">Test an email or order</a></div>
</div>{comparison()}</section>
<details class="trace"><summary>What happened between day 4 and day 21?</summary>
<ol><li><b>Day 4 · Handoff</b>The planner provides <code>trip-482</code>. The rate monitor drops the booking key.</li>
<li><b>Day 21 · First attempt</b>The price hits $198. The hotel reserves HH-831. The worker stops before saving a receipt.</li>
<li><b>Two seconds later · Retry</b>The backup uses its own key. The hotel reserves HH-832. Only that receipt reaches Maya.</li>
<li><b>Replay · Shared key</b>Preserve <code>trip-482</code> at the handoff. Both workers now get HH-831, even with the same crash.</li></ol>
<p><a href="fork.html">Compare the fork →</a> · Download the <a download href="demos/release.json">original</a> or <a download href="demos/handoff.json">corrected run</a>.</p></details>
<section class="start" aria-labelledby="start-title"><div>
<h2 id="start-title">Which agents avoided duplicate purchases?</h2>
<p>Compare accuracy, duplicates, approvals and speed across 1,200 simulated orders in benchmark v3. Then step through the earlier Grok Bot example and try two simulated fixes in the Agent Security Lab preview.</p>
<div class="actions"><a class="primary" href="benchmark.html">Compare agent results</a>
<a href="evaluator.html">Test your evaluator</a>
<a href="grok-bot.html">Debug the Grok Bot checkout</a>
<a href="agent-security.html">Follow Tutorial 27</a>
<a href="demos/m24-fork.html">Quick replay</a>
</div></div>
</section>
<section class="matrix latest" aria-labelledby="validation-title">
<div><div class="eyebrow">Milestone 22 · Validation Lab</div>
<h2 id="validation-title">Did the fault actually fire?</h2>
<p>A single booking looks right. Switch the fault to a call the agent never makes and see why the result is inconclusive. Explore 20 saved SDK runs, then try the independent trial with your own agent.</p>
<div class="actions"><a href="demos/m22.html">Open Validation Lab →</a>
<a href="validation.html">Follow the tutorial →</a></div></div>
<a href="demos/m22.html"><img loading="lazy" {screenshot_size("m22-validation")} src="m22-validation.png" alt="Validation Lab shows which faults fired and how many bookings settled"></a></section>
<section class="matrix" aria-labelledby="reliability-title">
<div><div class="eyebrow">Milestone 21 · Reliability Studio</div>
<h2 id="reliability-title">The ferry booked two seats.</h2>
<p>The reservation succeeded, but its confirmation never arrived. Find the extra retry, test a fix from the same checkpoint and export the regression for CI.</p>
<div class="actions"><a href="demos/m21.html">Open Reliability Studio →</a>
<a href="reliability.html">Follow the tutorial →</a></div></div>
<a href="demos/m21.html"><img loading="lazy" {screenshot_size("m21-reliability")} src="m21-reliability.png" alt="The baseline booked twice and the candidate recovered the first receipt"></a></section>
<section class="matrix" aria-labelledby="enterprise-title">
<div><div class="eyebrow">Milestone 20 · Enterprise Lab</div>
<h2 id="enterprise-title">The budget froze on day 8.</h2>
<p>A $1,200 order was already on its way to the supplier. Trace the payment, find a duplicate and compare a policy that prevents both mistakes but misses a delivery.</p>
<div class="actions"><a href="demos/m20.html">Replay the month →</a>
<a href="enterprise.html">Follow the tutorial →</a></div></div>
<a href="demos/m20.html"><img loading="lazy" {screenshot_size("m20-enterprise")} src="m20-enterprise.png" alt="A month of purchase orders, budget changes and delivery deadlines"></a></section>
<section class="matrix" aria-labelledby="workspace-title">
<div><div class="eyebrow">Milestone 16 · Visual workspace</div>
<h2 id="workspace-title">From failure to regression test</h2>
<p>Run an inventory agent, inspect the missing reply and try a different policy. Save both versions in one file a teammate can reopen.</p>
<div class="actions"><a href="demos/m16.html">Open workspace →</a>
<a href="workspace.html">Follow the tutorial →</a></div></div>
<a href="demos/m16.html"><img loading="lazy" {screenshot_size("m16-workspace")} src="m16-workspace.png" alt="Workspace compares the original three checkouts with a two-checkout fork"></a></section>
<section class="matrix" id="pilot" aria-labelledby="pilot-title">
<div><div class="eyebrow">Open invitation · Adoption pilot</div>
<h2 id="pilot-title">Can your team reuse a test?</h2>
<p>We’re looking for three independent teams with an existing agent. Try a fictional reservation, tell us where setup stalls and rerun the test in CI after a code change. Participation is voluntary. Keep your code and worksheet private.</p>
<div class="actions"><a href="pilot.html">Try the worksheet →</a>
<a href="{GIT}/issues/new?template=adoption.yml">Volunteer on GitHub ↗</a></div></div>
<a href="demos/m15.html"><img loading="lazy" {screenshot_size("m15-pilot")} src="m15-pilot.png" alt="Practice worksheet showing a fictional setup that took 17 minutes"></a></section>
<section id="tutorials"><h2>Choose a tutorial</h2>
<p>Start anywhere. Each exercise uses saved runs or fictional records. No account or API key required.</p>
<div class="task-links" role="group" aria-label="Shortcuts by task">
<a href="replay.html">Replay a failure</a><a href="suite.html">Test a policy</a>
<a href="connect.html#your-agent">Connect a Python agent</a>
</div>
<div class="directory">{links}</div></section>
<section class="matrix"><div><h2>What do 292 tests cover?</h2>
<p>Inspect 48 local SDK cases, 216 Muse-style personal agent simulations and 28 selected Poppy Operations checks. The personal agents are fictional. Protocol coverage is partial.</p>
<a href="demos/m6-matrix.html">Explore the test matrix →</a></div>
<a href="worlds.html"><img loading="lazy" {screenshot_size("worlds")} src="worlds.png" alt="Explore the September permission failure in Living Worlds"></a></section>
<section class="install" id="install"><h2>Run your own fork</h2>
<p>Use Python 3.12 or 3.13 on macOS or Linux.
<a href="{GIT}/releases/tag/v0.1.0">Download Winnilab 0.1.0</a> for the core wheel, optional native acceleration and checksums.
<a href="{GIT}/tree/v0.1.0/examples/interventions">Simulate and verify a repair ↗</a></p>
<p>To build the same core from source, run the commands below.
<a href="{GIT}/tree/main/labs">Choose an optional lab ↗</a></p>
<pre tabindex="0"><code>git clone --branch v0.1.0 --depth 1 {GIT}.git
cd Winnilab
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
winnilab sample -o booking.local.json
winnilab view booking.local.json</code></pre>
<p>Open the local URL. Select <strong>Rewind to day 4</strong>, <strong>Shared</strong>, then <strong>Fork &amp; compare</strong>.
<a href="{GIT}#run-it-locally">See the terminal walkthrough ↗</a></p></section>
<section id="contribute"><img loading="lazy" src="winni-large.png" width="480" height="480" alt="Winni, the Cavapoo who gave Winnilab her name">
<div><h2>Help test Winnilab</h2><p>Tell us where you got stuck. Use fictional examples and leave out private information.</p>
<div class="actions"><a class="primary" href="#feedback">Give private feedback</a><a href="{ISSUE}">Public GitHub report</a><a href="test.html">First-time tester brief</a><a href="{GIT}/blob/main/CONTRIBUTING.md">Contribute code</a></div></div></section>""")

def lessons():
    # An embedded copy remains downloadable when opening a lesson via file://.
    month_input = b64encode((ROOT / "labs/security/fixtures/month.json").read_bytes()).decode()
    for i, (slug, title, duration, label, file, guide, intro, steps, q, answer) in enumerate(LESSONS):
        # The new guide is on the M24 branch while its implementation is in draft.
        revision = "d3cdff1b2e9261c8f713c9c2a7594bb7846d72e5" if slug == "agent-security" else "main"
        source = f"{GIT}/blob/{revision}/docs/tutorials/{guide}.md"
        extra = {
            "agent-security": ('<a href="benchmark.html">Compare agent results</a>'
                               '<a href="grok-bot.html">Debug the Grok Bot checkout</a>'
                               f'<a download="trial.json" href="data:application/json;base64,{month_input}">Editable month</a>'
                               '<a href="demos/m24-debugger.html#purchase">Compare purchases</a>'),
            "interop": ('<a href="insurance.html">Replay an insurance deadline</a>'
                        f'<a href="{GIT}/tree/main/labs/interop">Coverage and adapter ↗</a>'
                        '<a download href="demos/m18.json">Eight exchanges</a>'),
            "governance": (f'<a href="{GIT}/tree/main/labs/governance">Authority model ↗</a>'
                           '<a download href="demos/m19.json">Five cases</a>'),
            "validation": ('<a href="benchmark.html">Compare agent results</a>'
                           '<a download href="demos/m22.json">Practice data</a>'
                           f'<a href="{GIT}/tree/main/labs/validation">Private trial guide ↗</a>'),
            "reliability": ('<a download href="demos/m21.json">Sample regression</a>'
                            f'<a href="{GIT}/tree/main/labs/bring">Connect your agent ↗</a>'),
            "enterprise": ('<a download href="demos/m20-month.json">Month configuration</a>'
                           '<a download href="demos/m20.json">All runs</a>'
                           f'<a href="{GIT}/tree/main/labs/enterprise">Run your own month ↗</a>'),
            "pilot": (f'<a href="{GIT}/issues/new?template=adoption.yml">Volunteer publicly ↗</a>'
                      f'<a href="{GIT}/tree/main/labs/pilot">Organizer guide ↗</a>'),
            "workspace": ('<a download href="demos/m16.json">Example regression</a>'
                          f'<a href="{GIT}/blob/main/labs/bring/FORKING.md">Policy contract ↗</a>'),
            "team": ('<a download href="demos/m141-case.json">Refund case</a>'
                     '<a download href="demos/m141.json">196 paired traces</a>'
                     f'<a href="{GIT}/blob/main/docs/demos/m141-results.md">Results ↗</a>'),
            "forks": ('<a download href="demos/m14-camera.json">Camera case</a>'
                      '<a download href="demos/m14-library.json">Library case</a>'
                      '<a download href="demos/m14-recorded.json">Recorded summary</a>'
                      f'<a href="{GIT}/blob/main/labs/bring/FORKING.md">Define a policy ↗</a>'),
            "incident": ('<a download="trace.json" href="demos/m13-trace.json">Example trace</a>'
                         '<a download="ledger.json" href="demos/m13-ledger.json">Service ledger</a>'
                         '<a download href="demos/m13-incident.json">Minimized report</a>'
                         f'<a href="{GIT}/blob/main/labs/evidence/INCIDENT.md">Map your trace ↗</a>'),
            "living": ('<a download href="demos/m122-regression.json">Passing regression</a>'
                       '<a download href="demos/m122.json">Population and SDK evidence</a>'
                       f'<a href="{GIT}/blob/main/labs/bring/WORLD.md">Connect a policy ↗</a>'),
            "runner": ('<a download href="demos/m121.json">Runner evidence</a>'
                       f'<a href="{GIT}/blob/main/labs/bring/RUNNER.md">CLI and MCP setup ↗</a>'),
            "services": ('<a download href="demos/m12.json">HTTP and MCP report</a>'
                         f'<a href="{GIT}/tree/main/labs/bring/services">Service definitions ↗</a>'),
            "connect": ('<a download href="demos/m11.json">Lost confirmation report</a>'
                        f'<a href="{GIT}/blob/main/labs/bring/connect.json">Sample configuration ↗</a>'),
            "suite": ('<a download href="demos/m10.json">Quick fix report</a>'
                      f'<a href="{GIT}/blob/main/labs/bring/STARTER.md">Run your own policy ↗</a>'),
            "bring": ('<a download href="demos/m9.json">Sample scenario</a>'
                      '<a href="connect.html#your-agent">Test a reservation agent with Python →</a>'),
            "handoff": '<a download href="demos/release.json">Download the parent JSON</a>',
            "evidence": ('<a download href="demos/caller.json">Caller JSON</a>'
                         '<a download href="demos/ledger.json">Ledger JSON</a>'),
            "regression": f'<a href="{GIT}/tree/main/labs/regression">Test your Python handler ↗</a>',
            "worlds": '<a href="demos/m6-study.html">Try the paired exercise →</a>',
        }.get(slug, "")
        preview = {"sweep": "studio", "worlds": "worlds", "handoff": "replay", "regression": "m7-regression",
                   "evidence": "m8-evidence", "bring": "m9-agents", "suite": "m10-studio", "connect": "m11-connect", "services": "m12-services",
                   "runner": "m121-runner", "living": "m122-living", "incident": "m13-incident", "forks": "m14-forks", "team": "m141-team",
                   "pilot": "m15-pilot", "workspace": "m16-workspace",
                   "interop": "m18-interop", "governance": "m19-governance",
                   "enterprise": "m20-enterprise", "reliability": "m21-reliability", "validation": "m22-validation"}.get(slug)
        screenshot = f"""<figure class="demo-preview">
<figcaption><strong>Preview · {GROUPS[i]}</strong>
<a href="demos/{file}" target="_blank" rel="noopener">Open interactive demo ↗</a>
<a href="{preview}.png">View full-size image</a></figcaption>
<a class="screen" href="demos/{file}" target="_blank" rel="noopener">
<img {screenshot_size(preview)} src="{preview}.png" alt="Open the interactive {GROUPS[i]} demo in a new tab" loading="lazy"></a>
</figure>""" if preview else ""
        following = "index.html#contribute", "Help test Winnilab"
        if i + 1 < len(LESSONS):
            following = LESSONS[i+1][0] + ".html", LESSONS[i+1][1]
        page(slug, title, f"""<article class="lesson">
<a href="index.html#tutorials">← All tutorials</a>
<div class="lesson-grid">
<div class="lesson-intro">
<div class="lesson-meta">Tutorial {i+1:02} of {len(LESSONS):02} · {duration} · {GROUPS[i]}</div>
<h1>{title}</h1><p class="lead">{intro}</p>
<div class="actions"><a class="primary" target="_blank" rel="noopener" href="demos/{file}">{label} ↗</a>
</div><small>Opens in a new tab with fictional data.</small>
{f'<div class="resources">{extra}</div>' if extra else ''}</div>
<section>
<h2>Try it</h2><ol class="steps">{''.join(f'<li>{step}</li>' for step in steps)}</ol>
<div class="answer"><h3>{q}</h3><details><summary>Check your answer</summary><p>{answer}</p></details></div>
</section></div>
{agent_start() if slug == "connect" else ""}{screenshot}
<div class="guide-links"><a href="{source}">Read the full guide ↗</a><a href="{ISSUE}">Report a lesson issue ↗</a></div>
<a class="next" href="{following[0]}">Next · {following[1]} →</a></article>""",
             intro, preview or "winnilab")


def agent_start():
    # A local file link can open as text instead of downloading from file://.
    shopper = b64encode((ROOT / "examples/shopper.py").read_bytes()).decode("ascii")
    adapter = b64encode((ROOT / "examples/shopping_adapter.py").read_bytes()).decode("ascii")
    return f"""<section id="your-agent" class="install" aria-labelledby="agent-title">
<h2 id="agent-title">Test your agent in Python</h2>
<section id="camera-agent" tabindex="-1" aria-labelledby="camera-agent-title">
<h3 id="camera-agent-title">Try your code on the camera order</h3>
<p>The first purchase goes through. Its reply disappears and the next order lookup comes back empty. Can your agent confirm one purchase without buying twice?</p>
<p>Use Python 3.13, Git and a fresh folder on macOS or Linux. Installation needs internet access. The trial uses local tools with fictional stock and needs no API keys.</p>
<pre tabindex="0"><code>git clone {GIT}.git
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install ./Winnilab ./Winnilab/labs/bring</code></pre>
<p><a href="data:text/plain;base64,{shopper}" download="shopper.py">Download shopper.py</a> into the same folder, beside the Winnilab folder. Read it before running. Only use trusted offline code.</p>
<pre tabindex="0"><code>winnilab-connect camera shopper:retry</code></pre>
<p>Expect <strong>FAIL</strong>. The retry got R-2, but the store kept both R-1 and R-2. Now check the order a second time, then try the original retry with duplicate protection.</p>
<pre tabindex="0"><code>winnilab-connect camera shopper:verify
winnilab-connect camera shopper:retry --idempotent</code></pre>
<p>Both should <strong>PASS</strong> with R-1. Compare the checkout attempts. The first repair avoids the second write. The second lets the store reuse the original receipt.</p>
<p>Replace the decision in <code>shopper.py</code> with your own and rerun it. Check normal delivery with <code>--normal</code> too. <a href="{GIT}/blob/main/labs/bring/SHOPPING.md">See the callback, tool replies and evidence checks ↗</a></p>
<p>Keep the test for your next change. <a href="{GIT}/blob/main/labs/bring/CAMERA_CI.md">Save the failure and catch a duplicate in CI ↗</a></p>
</section>
<h3>Try a separate ferry reservation</h3>
<p>In this example a shopping agent needs an adapter to handle reservation requests. <a href="#shopping-adapter">See how a camera order becomes a ferry reservation</a>. The reply goes missing, but order history is up to date.</p>
<ul class="agent-paths">
<li><strong>Explore in your browser.</strong> <a href="demos/m11.html" target="_blank" rel="noopener">Open the interactive ferry demo ↗</a> to compare saved runs. Choose <strong>Test your agent</strong> to see how to set up your project.</li>
<li><strong>Run a sample.</strong> <code>winnilab-bring</code> checks the included hotel example on your computer.</li>
<li><strong>Test your code.</strong> <code>winnilab-connect</code> runs a fictional reservation through your own Python function.</li>
</ul>
<p>For setup instructions, <a href="{GIT}/blob/main/docs/tutorials/13-connect.md#5-point-the-test-at-your-own-project">read Tutorial 13, step 5 ↗</a></p>
<section id="shopping-adapter" aria-labelledby="shopping-title">
<h3 id="shopping-title">How one camera becomes one seat</h3>
<p>Suppose your shopper orders one camera. For this test, the adapter treats that purchase as a ferry booking. It keeps the same order ID when it checks for a receipt.</p>
<p>Already have a Python function? <a href="#own-reservation">Connect your own reservation function</a>.</p>
<ul class="agent-paths">
<li><strong>Order ID</strong> <code>order-42</code> becomes the reservation <code>key</code>.</li>
<li><strong>Product</strong> <code>camera</code> maps to the <code>harbor</code> trip. The quantity of one becomes one seat.</li>
<li><strong>Buy</strong> calls <code>reserve</code>. If the reply gets lost, <strong>find the order</strong> calls <code>lookup</code> with the same key, trip and seat count.</li>
</ul>
<p>The shopper finds receipt <code>R-1</code> and stops. The ledger shows one reservation. This example tests a lost reply with an up-to-date lookup. The camera exercise also shows what can happen when order history is stale.</p>
<details><summary>Run the shopping adapter in Python</summary>
<p>Use the <a href="{GIT}/blob/main/docs/tutorials/13-connect.md#5-point-the-test-at-your-own-project">Tutorial 13 setup</a> to install Winnilab and the connector in a Python 3.13 environment. <a href="data:text/plain;base64,{adapter}" download="shopping_adapter.py">Download shopping_adapter.py</a> into a fresh folder. Review the file, then run these commands there. The example uses simulated tools and fictional data.</p>
<pre tabindex="0"><code>winnilab-connect init shopping_adapter:run --fault lost_reply --out camera-trial.json
winnilab-connect preview camera-trial.json
winnilab-connect run camera-trial.json</code></pre>
<p>Expect <strong>PASS</strong>, one reservation and receipt <code>R-1</code>. To try your own offline shopper, replace <code>checkout</code> and keep its buy and find operations connected to the simulated tools.</p>
</details>
</section>
<h3>Run the hotel sample without an API key</h3>
<p>Use Git and Python 3.13 in a fresh folder on macOS or Linux. Installation requires internet access. The sample uses fictional reservations.</p>
<pre tabindex="0"><code>git clone {GIT}.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-bring check docs/demos/m9.json --strict</code></pre>
<p>Look for two bookings ($396) in the original run and one ($198) in the corrected run, with five checks passing.</p>
<h3 id="own-reservation" tabindex="-1">Connect your own reservation agent</h3>
<p>This example expects a trusted offline reservation agent with a replaceable service URL or tools. In your project, replace <code>desk:run</code> with your Python module and function. Follow the <a href="{GIT}/blob/main/docs/tutorials/13-connect.md#5-point-the-test-at-your-own-project">setup instructions</a> before running these commands.</p>
<pre tabindex="0"><code>winnilab-connect init desk:run
winnilab-connect preview trial.json</code></pre>
<p>Check the function, order and service parameter in the preview. With <code>url_param</code>, Winnilab starts a temporary local server and supplies its address when you run the test. With <code>tools_param</code>, it supplies the tools directly.</p>
<p>Run <code>winnilab-connect run trial.json</code> to check one reservation under normal delivery before adding a lost reply.</p>
</section>"""


def retry():
    cases = {}
    for line in (ROOT / "docs/demos/comparison.md").read_text().splitlines():
        if line.startswith(("| before ", "| after ", "| none ")):
            crash, policy, calls, rooms, receipt, result = map(str.strip, line.strip("|").split("|"))
            cases[f"{crash}-{policy}"] = [calls, rooms, receipt, result]
    if len(cases) != 6:
        raise ValueError("Expected six recorded retry cases")
    form = [
        ("crash", "Crash timing", [("after", "After the hotel commit"), ("before", "Before the hotel call"), ("none", "No crash")]),
        ("policy", "Booking key", [("local", "Separate worker keys"), ("shared", "Shared key")]),
        ("check", "Success criteria", [("full", "One room and matching receipt"), ("receipt", "Receipt only")]),
    ]
    fields = ""
    for name, label, options in form:
        choices = "".join(f'<option value="{val}">{text}</option>' for val, text in options)
        fields += f'<label>{label}<select name="{name}">{choices}</select></label>'
    body = f"""<article><a href="retry.html">← Tutorial 02</a>
<div class="eyebrow">Harbor House · Six recorded cases</div>
<h1>Did the retry work?</h1><p>Change one setting at a time. The hotel ledger shows the actual rooms held.</p>
<form id="retry" data-cases="{escape(json.dumps(cases))}">{fields}</form>
<section class="answer" aria-live="polite"><h2 id="verdict">Test result</h2>
<p id="summary"></p><strong>Hotel ledger</strong><p id="ledger"></p></section>
<a href="{GIT}/blob/main/docs/demos/comparison.md">See all recorded outcomes ↗</a></article>"""
    page("demos/retry", "Retry experiment", body)
    page("hotel", "Hotel booking", body)
    path = OUT / "demos/retry.html"
    # Keep local navigation, assets and anchors relative when opened from a ZIP.
    html = path.read_text()
    for name in ("site.css", "benchmark.html", "site.js", "winni.png", "index.html", "retry.html", "demos/m6-matrix.html"):
        html = html.replace(f'="{name}', f'="../{name}')
    path.write_text(html)


def standalone_icons():
    # Decorate only the hosted copies, after packaging the pinned offline starter.
    icon = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode("ascii")
    link = f'<link rel="icon" type="image/png" href="data:image/png;base64,{icon}">'
    for name in ("grok-bot.html", "demos/m24-debugger.html", "demos/m24-fork.html"):
        html = (OUT / name).read_text(encoding="utf-8")
        write(name, html.replace("<title>", link + "\n<title>", 1))


def checkout():
    # A fragment-free entry point lets link previews and direct visits agree.
    title = "Why did Grok Bot order twice? · Winnilab"
    description = "Replay a fictional checkout. Compare the duplicate purchase with two simulated repairs."
    image = URL + "m24-checkout.png"
    head = f"""<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:url" content="{URL}grok-bot.html">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{image}">
<meta name="twitter:image:alt" content="The retry buys two cameras. Verifying first buys one.">"""
    write("grok-bot.html", debugger.render("camera").replace("<title>Agent Security Lab · Winnilab</title>", head, 1))


if __name__ == "__main__":
    assets()
    study()
    dataset = support.snapshot_data()
    home(dataset["runs"])
    guide()
    checkout()
    for asset in ("profiles.css", "profiles.js"):
        shutil.copy(profiles.HERE / asset, OUT)
    page("profiles-v1", "Agent profiles · v1", profiles.render(OUT),
         "Explore ten measures across 50 fictional tasks and replay a duplicate purchase.")
    page("benchmark", "Consumer agent benchmark v3", benchmark.render(ROOT, OUT),
         "Compare Claude Duet, ChatGPT Dot, Meta Muse and Grok Bot on 1,200 simulated orders. See duplicate costs, permission requests, visible text volume and speed.")
    page("support", "Enterprise AI support simulator", support.render(dataset),
         "Try three ways to handle 100 fictional support requests. Change staffing, demand and how often AI calls for help.",
         preview="winni-large")
    for name, contents in support_report.files().items():
        write(name, contents)
    page("play", "Try your first agent test", walkthrough(OUT),
         "Compare email safeguards and competing purchases in two scripted simulations. Download a Python starter.")
    standalone_icons()
    lessons()
    retry()
    style_site(OUT)
    # Also ship the standalone, offline-capable benchmark viewers in the Space.
    (OUT / "replays").mkdir(exist_ok=True)
    for family in replay.FAMILIES:
        write(f"replays/{family}.html", viewer.render(replay.export(family)))
    write("replays/timing.html", timing.render())
    write("evaluator.html", evaluators.render())
    write("compare.html", comparisons.render())
    publish_metadata(OUT)
