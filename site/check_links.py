"""Check local static links and resource paths in the generated tutorial site."""
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET
from urllib.parse import unquote, urlsplit

from seo import ALIASES, BASE

ROOT = Path(__file__).resolve().parents[1] / "dist/site"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonicals = []
        self.share_urls = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "link" and fields.get("rel") == "canonical":
            self.canonicals.append(fields.get("href"))
        if tag == "meta" and fields.get("property") == "og:url":
            self.share_urls.append(fields.get("content"))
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
    preferred = set()
    for path, page in pages.items():
        key = path.relative_to(root).with_suffix("").as_posix()
        expected = BASE + ("" if key == "index" else ALIASES.get(key, key))
        if page.canonicals != [expected] or page.share_urls != [expected]:
            failures.append(f"{key} must have one canonical and og:url pointing to {expected}")
        preferred.add(expected)
        for link in page.links:
            ref = urlsplit(link)
            if ref.netloc == "arielsmoliar.github.io" and ref.path.startswith("/Winnilab/"):
                target = root / unquote(ref.path[len("/Winnilab/"):])
            elif ref.netloc == urlsplit(BASE).netloc:
                target = root / unquote(ref.path.lstrip("/"))
                if target != root and not target.suffix:
                    target = target.with_suffix(".html")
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
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locations = ET.parse(root / "sitemap.xml").findall("sm:url/sm:loc", ns)
    if sorted(loc.text for loc in locations) != sorted(preferred):
        failures.append("Sitemap must list each preferred page exactly once")
    if f"Sitemap: {BASE}sitemap.xml" not in (root / "robots.txt").read_text().splitlines():
        failures.append("Missing official sitemap in robots.txt")
    if failures:
        raise ValueError("Broken site references\n" + "\n".join(failures))
    print(f"Checked {count} internal references in {len(pages)} HTML pages")


if __name__ == "__main__":
    check(ROOT)
