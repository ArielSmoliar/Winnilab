"""Exercise the public support simulator with no external calls or clipboard writes."""
import csv
import json
from itertools import product


def check_support(page, visit, fits):
    page.set_viewport_size({"width": 375, "height": 667})
    visit("index.html")
    page.locator('nav a[href="support.html"]').press("Enter")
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
    assert page.url.endswith("#outage-2-2-95/refund-timeout")
    assert page.locator("#group").input_value() == "refund-timeout"
    assert "15 requests" in page.inner_text("#description")
    assert page.locator("#details tr").nth(1).locator("td").all_text_contents() == ["0"] * 3
    page.locator(".breakdown summary").press("Enter")
    assert page.locator("#checks h3").count() == 1
    fits()
    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: null, configurable: true})")
    page.click("#copy")
    assert page.locator("#fallback input").input_value() == page.url
    with page.expect_download() as download:
        page.click("#download")
    with download.value.path().open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 18 and all(None not in row for row in rows)
    assert [int(row["Resolved"]) for row in rows if row["Request type"] == "All"] == [
        row["total"]["resolved"] for row in runs["outage-2-2-95"]]
    page.locator("#settings button").press("Enter")
    page.wait_for_url("**/support.html#peak-1-1-80")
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
