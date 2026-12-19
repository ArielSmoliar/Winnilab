"""Check local static links and resource paths in the generated tutorial site."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1] / "dist/site"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.ids.add(fields["id"])
        if tag == "meta" and (fields.get("name") or fields.get("property")) in ("og:image", "twitter:image"):
            self.links.append(fields["content"])
        for attr in ("href", "src"):
            if fields.get(attr):
                self.links.append(fields[attr])


def check(root):
    pages = {}
    for path in root.rglob("*.html"):
        page = Links()
        page.feed(path.read_text(encoding="utf-8"))
        pages[path] = page
    if root / "index.html" not in pages:
        raise ValueError("Build the site first")
    failures = []
    count = 0
    for path, page in pages.items():
        for link in page.links:
            ref = urlsplit(link)
            if ref.netloc == "arielsmoliar.github.io" and ref.path.startswith("/Winnilab/"):
                target = root / unquote(ref.path[len("/Winnilab/"):])
            elif ref.scheme or ref.netloc:
                continue
            else:
                target = (path.parent / unquote(ref.path)).resolve() if ref.path else path
            if target.is_dir():
                target = target / "index.html"
            count += 1
            if not target.is_relative_to(root) or not target.is_file() or (
                    ref.fragment and target in pages and unquote(ref.fragment) not in pages[target].ids):
                failures.append(f"{path.relative_to(root)} → {link}")
    if failures:
        raise ValueError("Broken site references\n" + "\n".join(failures))
    print(f"Checked {count} internal references in {len(pages)} HTML pages")


if __name__ == "__main__":
    check(ROOT)
