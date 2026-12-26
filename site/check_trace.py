"""Verify offline file import, timing assumptions, privacy and report replay."""
import json
from pathlib import Path
from urllib.parse import urljoin


EXAMPLES = Path(__file__).resolve().parents[1] / "labs/evidence/examples"


def check_trace(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(urljoin(root, "index.html"))
    page.click(".trace-link")
    page.wait_for_selector('[value="sample"]')
    requests = []
    page.on("request", lambda r: requests.append(r.url) if r.url.startswith("http") and
            r.resource_type not in ("font", "image", "stylesheet", "script") else None)

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path()

    def local():
        page.click("#restart")
        page.click('[value="yes"]')
        page.check('[value="local"]')
        advance(1)

    page.set_viewport_size({"width": 320, "height": 820})
    advance(1)
    csv = download("#template").read_text()
    assert csv.startswith("name,start_ms,end_ms,status")
    advance(2)
    assert "1,050 ms" in page.inner_text("#facts")
    advance(3)
    page.click("#failure")
    assert "580 ms" in page.inner_text("#event")
    page.locator("#cursor").press("End")
    assert "Draft reply" in page.inner_text("#event")
    page.click("#prev")
    page.click("#forward")
    assert page.is_disabled("#forward")
    advance(4)
    page.fill("#duration", "500")
    advance(4)
    assert "different" in page.inner_text("#hint")
    page.fill("#duration", "250")
    advance(5)
    assert "800 ms" in page.inner_text("table")
    saved = download("#save")
    data = json.loads(saved.read_text())
    assert data["result"] == {"recorded_ms": 1050, "simulated_ms": 800, "shifted": 2}
    advance(4)
    page.check("[value=fixed]")
    advance(5)
    assert json.loads(download("#save").read_text())["result"]["simulated_ms"] == 1050

    page.set_viewport_size({"width": 390, "height": 844})
    local()
    page.locator("summary", has_text="Record a first run").click()
    recorder = Path(__file__).parent / "playground/record_trace.py"
    assert download("#recorder").read_bytes() == recorder.read_bytes()
    page.set_input_files("#file", saved)
    page.wait_for_selector("#loaded:not(:empty)")
    for step in range(2, 6):
        advance(step)
    assert json.loads(download("#save").read_text()) == data

    local()
    page.click("#pasteBox summary")
    page.fill("#paste", "name,start_ms,end_ms\nbad,15,1")
    advance(1)
    assert "ends before" in page.inner_text("#hint")
    page.fill("#paste", csv)
    advance(2)
    assert "Find customer" not in page.inner_text("#preview")
    page.check("#reveal")
    assert "Find customer" in page.inner_text("#preview")
    page.click("#restart")
    page.click('[value="cancel"]')
    assert page.is_checked("#reveal")

    page.set_viewport_size({"width": 820, "height": 900})
    for fixture, calls, elapsed in [
        ("incident/trace", 2, 110), ("studio/trace", 3, 110),
        ("providers/langsmith", 3, 580), ("providers/langfuse", 3, 580),
    ]:
        local()
        page.set_input_files("#file", EXAMPLES / (fixture + ".json"))
        page.wait_for_selector("#loaded:not(:empty)")
        advance(2)
        assert page.locator(".bar").count() == calls
        if fixture == "studio/trace":
            page.fill("#run", "2")
            page.locator("#run").press("Tab")
            assert page.locator(".bar").count() == 1
            page.fill("#run", "1")
            page.locator("#run").press("Tab")
        for step in range(3, 6):
            advance(step)
        assert json.loads(download("#save").read_text())["result"]["recorded_ms"] == elapsed

    page.set_viewport_size({"width": 1360, "height": 950})
    local()
    page.click("#pasteBox summary")
    line = {"trace_id": "internal-42", "name": "<b>private-account</b>", "status": "ok",
            "start_ms": 300, "end_ms": 310, "payload": "hidden text"}
    page.fill("#paste", "\n".join(json.dumps(dict(line, start_ms=i+300, end_ms=i+310)) for i in range(8)))
    advance(2)
    assert "private-account" not in page.inner_text("#chart")
    page.check("#reveal")
    assert "<b>private-account</b>" in page.inner_text("#chart")
    assert page.locator(".bar-label b b").count() == 0
    page.click("#later")
    assert page.locator(".bar").count() == 2
    page.click("#earlier")
    for step in range(3, 6):
        advance(step)
    safe = download("#save").read_text()
    for value in ["internal-42", "private-account", "hidden text"]:
        assert value not in safe
    assert json.loads(safe)["calls"][0]["start_ms"] == 0

    def parse(text):
        return page.evaluate("""text => {
          try {return TraceLab.parse(text).runs[0].calls}
          catch(e) {return e.message}
        }""", text)

    # Nanosecond differences must survive a large Unix epoch offset.
    otel = json.loads((EXAMPLES / "incident/trace.json").read_text())
    spans = otel["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[1]["endTimeUnixNano"] = "1767225600000000007"
    assert parse(json.dumps(otel))[0]["end"] == 7
    spans[0]["parentSpanId"] = spans[1]["spanId"]
    assert "loop" in parse(json.dumps(otel))
    spans[1]["spanId"] = spans[2]["spanId"]
    assert "repeats" in parse(json.dumps(otel))
    assert "20,000" in parse(csv + "\nx,1,2,ok" * 20000)
    assert parse('name,start_ms,end_ms\n"two, words",0,0.5')[0]["end"] == 500000
    assert not errors, errors
    assert not requests, requests
    page.close()
