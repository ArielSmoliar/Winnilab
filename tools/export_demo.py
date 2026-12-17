"""Build a single offline page for the reviewed, synthetic milestone example."""
from pathlib import Path
import sys

from winnilab import bundle, viewer


def render(run, branches=None):
    assets = Path(viewer.__file__).parent
    page = viewer.embed_logo((assets / "index.html").read_text(encoding="utf-8"))
    snapshot = viewer.snapshot(run)
    if branches:
        snapshot["branches"] = branches
    data = bundle.canonical(snapshot).decode().replace("<", r"\u003c")
    css = (assets / "viewer.css").read_text(encoding="utf-8")
    js = (assets / "viewer.js").read_text(encoding="utf-8")
    for tag, replacement in [
        ('<link rel="stylesheet" href="/viewer.css">', f"<style>{css}</style>"),
        ('<script src="/viewer.js"></script>',
         f"<script>window.SNAPSHOT={data};</script><script>{js}</script>"),
    ]:
        if page.count(tag) != 1:
            raise ValueError(f"Viewer template changed: {tag}")
        page = page.replace(tag, replacement)
    return page.encode()


if __name__ == "__main__":
    directory = Path("docs/demos")
    source = bundle.load_bundle(directory / "booking.json", execute=True)
    target = directory / "m1.html"
    content = render(source)
    if sys.argv[1:] == ["--write"]:
        target.write_bytes(content)
    if target.read_bytes() != content:
        sys.exit("Stale demo. Run PYTHONPATH=src python3 tools/export_demo.py --write")
    print(f"{target} matches the packaged viewer and synthetic booking run.")
