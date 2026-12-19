"""Apply shared presentation to the website copies after packaging the offline labs."""
from pathlib import Path

HERE = Path(__file__).parent
# Each marker must occur exactly once, before the lab script. Keep standalone
# pages self-contained and fail the build if an upstream template changes.
HEADINGS = {
    "m4.html": ('<small id="framework">', 'Agent and environment'),
    "m8.html": ('<section class="evidence" aria-label="Observed evidence">', 'Observed evidence'),
    "m24-debugger.html": ('<div class="pair" id="ledger">', 'Service ledger'),
    "grok-bot.html": ('<div class="pair" id="ledger">', 'Service ledger'),
}
LAYOUT = {
    "m4.html": """@media(max-width:575px) {
      .switch {flex-wrap:wrap}
      .switch button {flex:1 1 auto;white-space:normal}
    }""",
    "m5.html": """@media(max-width:590px) {
      #builder .numbers {grid-column:1/-1}
      #peers {grid-template-columns:repeat(auto-fit,minmax(min(100%,5rem),1fr))}
      .peer {white-space:normal;overflow-wrap:anywhere}
    }""",
    "m10.html": """@media(max-width:380px) {
      .segments {flex-wrap:wrap}
      .segments button {flex:1 1 26%}
    }""",
    "m122.html": """@media(max-width:820px), (pointer:coarse) {
      #events button {height:auto;min-height:54px !important;white-space:normal}
    }""",
    "m141.html": """@media(max-width:820px), (pointer:coarse) {
      .axis {height:auto;min-height:48px}
    }""",
    "m20.html": """@media(max-width:820px), (pointer:coarse) {
      #calendar {overflow-x:auto}
      #calendar .band {grid-template-columns:80px;grid-auto-flow:column;grid-auto-columns:minmax(44px,1fr)}
      #calendar .labels {position:sticky;left:0;background:white;z-index:1}
    }""",
    "m121.html": """li span:first-child {color:var(--muted-ink)}
    footer a {text-decoration:underline;text-underline-offset:.2em}""",
}


def replace_once(html, marker, replacement):
    if html.count(marker) != 1 or marker not in html.partition("<script")[0]:
        raise ValueError(f"Expected one lab template marker {marker!r}")
    return html.replace(marker, replacement)


def style_site(out):
    states = (HERE / "states.css").read_text(encoding="utf-8")
    with (out / "site.css").open("a", encoding="utf-8") as css:
        css.write(states)
    shared = states + (HERE / "lab.css").read_text(encoding="utf-8")
    for path in [out / "grok-bot.html", *sorted((out / "demos").glob("*.html"))]:
        name = path.name
        if name == "retry.html":  # Uses site.css directly.
            continue
        html = path.read_text(encoding="utf-8")
        if name in HEADINGS:
            marker, title = HEADINGS[name]
            html = replace_once(html, marker, f'<h2 class="lab-heading">{title}</h2>' + marker)
        if name in ("grok-bot.html", "m24-debugger.html"):
            html = replace_once(html, "#notice{background:white;padding:12px;border-left:4px solid var(--blue)}",
                                "#notice{background:var(--selected-bg);color:var(--selected-ink);padding:12px}")
        if name == "grok-bot.html":
            html = replace_once(html, "<footer>", '<footer><a href="benchmark.html" style="color:inherit">'
                                'Compare the later live trials across seven configurations →</a><br>')
        if name == "m15.html":
            html = replace_once(html, "<th></th>", '<th scope="col">Action</th>')
        if name == "m16.html":
            html = replace_once(html, '<div id="inspector">',
                                '<div id="inspector" role="region" aria-label="Fork and inspect events">')
        css = shared + LAYOUT.get(name, "")
        html = replace_once(html, "</style>", f"\n{css}\n</style>")
        path.write_text(html, encoding="utf-8")
