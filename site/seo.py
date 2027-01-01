"""Set search and share metadata on the hosted HTML after building offline bundles."""
from html import escape, unescape
import json
import re
from xml.etree import ElementTree as ET

BASE = "https://winnilab.ariel-smoliar.chatgpt.site/"
# Both URLs start the same six-case hotel experiment.
ALIASES = {"demos/retry": "hotel"}
TITLES = {
    "index": "Winnilab – Open-Source AI Agent Simulator & Testing Playground",
    "shopper": "Camera shopping agent demo · Winnilab",
    "demos/m1": "Replay a hotel double booking · Winnilab",
    "demos/m2": "Compare hotel booking retries · Winnilab",
    "demos/m3": "Rewind a reservation failure · Winnilab",
    "replays/reservations": "Reservation agent replay · Winnilab",
    "replays/shopping": "Shopping agent replay · Winnilab",
}
DESCRIPTIONS = {
    "index": "Build and test AI agents in Winnilab’s open-source simulator. Replay failures, compare fixes and explore 27 interactive tutorials and agent benchmarks.",
    "hotel": "Change the retry policy in six hotel booking simulations and check the ledger to see how many rooms the agent reserved.",
    "study": "A camera order times out. Choose what the shopping agent should do next, then check how many orders the store received.",
    "shopper": "Try a camera shopping agent. Pick a budget and compare two cameras for travel or distant subjects.",
    "compare": "Compare two agent updates against scripted purchases and messages. Check whether each update prevents duplicates while allowing permitted actions.",
    "evaluator": "See if your evaluation catches a second refund or an unauthorized email by checking what the service recorded.",
    "support-report": "Review simulated support tickets and see which cases need a human before deploying an AI support agent.",
    "replays/timing": "Change when an agent retries a timed-out request and check what happens when the receipt is delayed.",
    "replays/reservations": "Replay simulated reservations and compare agent decisions with the actual bookings recorded by the service.",
    "replays/shopping": "Follow a simulated shopping agent through checkout and compare its confirmations with store records.",
    "demos/m1": "Follow a hotel booking incident in the Winnilab debugger and find the events behind the duplicate reservation.",
    "demos/m2": "Compare reservation retries in a simulated hotel and inspect the effect of each decision on the ledger.",
    "demos/m3": "Rewind a simulated booking failure and compare a saved fix with the original agent run.",
    "demos/m4": "Compare how reservation agents recover from a missing reply across different frameworks.",
    "demos/m5": "Run a sweep of reservation failures and compare recovery strategies in Experiment Studio.",
    "demos/m6": "Follow a simulated month of personal agent decisions and inspect how earlier events change later outcomes.",
    "demos/m6-study": "Explore how a personal agent and a ferry service respond when Maya changes a permission.",
    "demos/m6-matrix": "Explore simulated workloads in a test matrix and inspect failures across agent configurations.",
    "demos/m7": "Replay a refund incident, compare repairs and turn the failure into a regression test.",
    "demos/m8": "Investigate a refund with two records and test whether the repair still works when the timing changes.",
    "demos/m9": "Compare your own agent with recorded examples and inspect the effects of retries on simulated services.",
    "demos/m10": "Check an agent fix against a regression suite and investigate cases where the behavior changes.",
    "demos/m11": "Inspect how a reservation app handles retries when a scripted model asks it to book a room.",
    "demos/m12": "Compare two simulated inventory services and test how each handles a repeated request.",
    "demos/m121": "Explore a reproducible camera checkout test and check the number of orders and remaining stock.",
    "demos/m122": "Explore offline simulations of fictional people, their agents and the effects of delegated decisions over time.",
    "demos/m13": "Compare a sanitized OpenTelemetry trace with service records to investigate an unexpected refund.",
    "demos/m14": "Fork a camera checkout and compare the effects of alternative retry decisions.",
    "demos/m141": "Investigate how two agents that pass individually can issue duplicate refunds when working together.",
    "demos/m15": "Use a pilot worksheet to assess whether a teammate can repeat a regression test and verify the outcome.",
    "demos/m16": "Explore a shared agent testing workspace and follow a fix from replay to teammate review.",
    "demos/m18": "Compare a simulated purchase with the permissions the traveler gave the agent.",
    "demos/m19": "Inspect delegated spending limits and determine which actions an agent can still take.",
    "demos/m20": "Simulate an enterprise workload and compare the effect of budget changes on service outcomes.",
    "demos/m21": "Investigate retries in Reliability Studio and check whether the reservation service booked a second seat.",
    "demos/m22": "Inspect a saved agent experiment and check whether the intended fault occurred during the run.",
    "demos/m24-debugger": "Investigate a day 12 email decision in Agent Security Lab and compare the actions an agent took with the permissions it received.",
    "demos/m24-fork": "Change one decision in a camera checkout or email simulation and compare the resulting service actions.",
}


def publish_metadata(root, verification=None):
    """Use Sites URLs on both hosts. Only the official homepage verifies ownership."""
    urls = set()
    for path in sorted(root.rglob("*.html")):
        key = path.relative_to(root).with_suffix("").as_posix()
        target = ALIASES.get(key, key)
        url = BASE + ("" if target == "index" else target)
        if key == target:
            urls.add(url)
        source = path.read_text(encoding="utf-8")
        head, end, rest = source.partition("</head>")
        if not end:  # Standalone viewers can omit the HTML head end tag.
            head, end, rest = source.partition("<style")
        if not end or head.count("</title>") != 1:
            raise ValueError(f"Unexpected head in {path}")
        title = TITLES.get(key, unescape(re.search(r"<title>(.*?)</title>", head)[1]))
        old = dict(re.findall(r'<meta (?:name|property)="([^"]+)" content="([^"]*)"', head))
        desc = DESCRIPTIONS.get(target) or unescape(old.get("description", ""))
        if not desc:
            raise ValueError(f"Add a description for {key}")
        image = BASE + old.get("og:image", "winnilab.png").split("/")[-1]
        tags = [
            f"<title>{escape(title)}</title>",
            f'<link rel="canonical" href="{url}">',
            f'<meta name="description" content="{escape(desc)}">',
            '<meta property="og:site_name" content="Winnilab">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:url" content="{url}">',
            '<meta name="twitter:card" content="summary_large_image">',
        ]
        for name, value in (("title", title), ("description", desc), ("image", image)):
            tags.append(f'<meta property="og:{name}" content="{escape(value)}">')
            tags.append(f'<meta name="twitter:{name}" content="{escape(value)}">')
        if key == "index":
            if verification:
                tags.append(f'<meta name="google-site-verification" content="{escape(verification)}">')
            data = {"@context": "https://schema.org", "@type": "WebSite", "name": "Winnilab",
                    "url": BASE, "description": desc, "inLanguage": "en"}
            tags.append('<script type="application/ld+json" id="site-schema">' + json.dumps(data) + '</script>')
        # Limit replacement to metadata. Keep CSP, inline scripts and offline navigation intact.
        head = re.sub(r'<meta (?:name|property)="(?:description|og:(?:title|description|image|url|type|site_name)|twitter:(?:title|description|image|card))"[^>]*>[ \t]*\n?', "", head)
        head = re.sub(r'<link rel="canonical"[^>]*>\n?|<script type="application/ld\+json" id="site-schema">.*?</script>\n?', "", head)
        if verification and key == "index":
            head = re.sub(r'<meta name="google-site-verification"[^>]*>\n?', "", head)
        head = re.sub(r'<title>.*?</title>\s*', lambda _: "\n".join(tags) + "\n", head, count=1)
        path.write_text(head + end + rest, encoding="utf-8")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in sorted(urls):
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(root / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (root / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
