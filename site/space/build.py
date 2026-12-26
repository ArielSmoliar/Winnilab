"""Stage a fresh site build for Hugging Face without changing the Pages output."""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = ROOT / "dist/site"
SPACE = ROOT / "dist/space"


def stage():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    if html.count("</head>") != 1 or 'id="checkout"' not in html:
        raise ValueError("Expected the Winnilab homepage with its camera replay")
    # Fail on an old output directory so retired files cannot be published again.
    shutil.copytree(SITE, SPACE, ignore=shutil.ignore_patterns(".nojekyll"))
    shutil.copyfile(HERE / "README.md", SPACE / "README.md")
    shutil.copyfile(ROOT / "LICENSE", SPACE / "LICENSE")
    with (SPACE / "home.css").open("a", encoding="utf-8") as css:
        css.write("\n" + (HERE / "compact.css").read_text(encoding="utf-8"))
    entry = """
<script>
// Space entry point. Respect deep links and return trips from other lessons.
if (!location.hash && !location.search && !document.referrer.startsWith(location.origin + '/')) {
  document.addEventListener('DOMContentLoaded', () => document.querySelector('#checkout').showModal());
}
</script>"""
    (SPACE / "index.html").write_text(html.replace("</head>", entry + "</head>"), encoding="utf-8")


if __name__ == "__main__":
    stage()
