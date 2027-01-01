"""Exercise the public support simulator with no external calls or clipboard writes."""
import csv
import json
from itertools import product
from pathlib import Path

from seo import BASE


def open_shared_setup(browser, link):
    # Open the exact copied URL in a clean context, serving only local site files.
    site = Path(__file__).resolve().parents[1] / "dist/site"
    other = browser.new_page(offline=True, service_workers="block")
    other.route(BASE + "support", lambda route: route.fulfill(path=site / "support.html", content_type="text/html"))
    for name in ("site.css", "support.css", "support.js", "site.js", "design.css", "navigation.js", "dm-sans.woff2", "winni.png"):
        other.route(BASE + name,
                    lambda route: route.fulfill(path=site / route.request.url.rsplit("/", 1)[1]))
    other.goto(link)
    assert other.url == link
    assert other.locator("#group").input_value() == "refund-timeout"
    assert other.locator("#bars b").all_text_contents() == ["82"] * 3
    other.close()


def check_support(page, visit, fits):
    page.set_viewport_size({"width": 375, "height": 667})
    visit("index.html")
    page.locator('footer a[href="support.html"]').press("Enter")
    page.wait_for_url("**/support.html#peak-1-1-80")
    assert page.locator("#quick").bounding_box()["y"] < 560
    runs = json.loads(page.text_content("#support-data"))["runs"]
    assert len(runs) == 54

    def resolved():
        return page.locator("#bars b").all_text_contents()

    assert resolved() == ["52", "54", "74"]
    page.locator('[value="peak"]').press("ArrowLeft")
    assert resolved() == ["89"] * 3
    assert page.locator("#details tr").last.locator("td").all_text_contents() == [
        "31h 10m", "26h 28m", "22h 5m"]
    page.locator('[value="outage"]').check()
    assert resolved() == ["81", "81", "85"]
    page.locator('[name="general"]').select_option("2")
    page.locator('[name="specialist"]').select_option("2")
    page.locator('[name="threshold"]').select_option("95")
    page.locator("#group").select_option("refund-timeout")
    page.reload()
    setup = "#outage-2-2-95/refund-timeout"
    assert page.url.endswith(setup)
    assert page.locator("#group").input_value() == "refund-timeout"
    visit("support.html?preview=private" + setup + "/ignored")
    before = page.url
    assert before.endswith("?preview=private" + setup) and resolved() == ["82"] * 3
    page.keyboard.press("Tab")
    assert page.locator(":focus").inner_text() == "Skip to content"
    page.keyboard.press("Enter")
    assert page.locator("#main:focus").count() == 1
    assert page.url == before and resolved() == ["82"] * 3
    assert page.locator("#group").input_value() == "refund-timeout"
    assert "15 requests" in page.inner_text("#description")
    assert page.locator("#details tr").nth(1).locator("td").all_text_contents() == ["0"] * 3
    page.locator(".breakdown summary").press("Enter")
    assert page.locator("#checks h3").count() == 1
    fits()
    page.evaluate("""Object.defineProperty(navigator, "clipboard", {configurable: true,
                   value: {writeText: async text => {window.copied = text}}})""")
    page.click("#copy")
    copied = page.evaluate("window.copied")
    assert copied == BASE + "support" + setup
    open_shared_setup(page.context.browser, copied)
    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: null})")
    page.click("#copy")
    assert page.locator("#fallback input").input_value() == copied
    with page.expect_download() as download:
        page.click("#download")
    with download.value.path().open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 18 and all(None not in row for row in rows)
    assert all((row["Load"], row["Generalists"], row["Specialists"], row["AI threshold"])
               == ("outage", "2", "2", "95") for row in rows)
    assert [int(row["Resolved"]) for row in rows if row["Request type"] == "All"] == [
        row["total"]["resolved"] for row in runs["outage-2-2-95"]]
    page.locator("#settings button").press("Enter")
    page.wait_for_url("**/support.html?preview=private#peak-1-1-80")
    assert resolved() == ["52", "54", "74"]
    assert page.locator("#checks h3").count() == 5
    assert "undefined" not in page.inner_text("#checks")

    # Change the actual controls for every combination, checking all three teams.
    for fields in product(("ordinary", "peak", "outage"), "123", "12", ("60", "80", "95")):
        key = "-".join(fields)
        values = page.evaluate("""values => {
          const form = document.querySelector("#settings");
          ["load","general","specialist","threshold"].forEach((name, i) => {
            form.elements[name].value = values[i];
          });
          form.dispatchEvent(new Event("change"));
          return [...document.querySelectorAll("#bars b")].map(n => Number(n.textContent));
        }""", fields)
        assert page.url.endswith("#" + key)
        assert values == [r["total"]["resolved"] for r in runs[key]]
        assert page.locator("#quick b").all_text_contents() == resolved()
    for width in (320, 820, 1280):
        page.set_viewport_size({"width": width, "height": 820})
        fits()
    visit("support.html#unknown/invalid")
    page.wait_for_url("**/support.html#peak-1-1-80")
    assert resolved() == ["52", "54", "74"]
    page.set_viewport_size({"width": 375, "height": 667})

    page.locator('a[href="support-report.html"]').press("Enter")
    page.wait_for_url("**/support-report.html")
    assert page.inner_text("#comparison").count("35/40") == 3
    page.get_by_label("Ticket type").select_option("all")
    page.get_by_label("Workload").select_option("peak")
    assert page.locator(".number").all_text_contents() == ["52/100", "54/100", "74/100"]
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    fits()
