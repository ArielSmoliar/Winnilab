"""Exercise both profile entry points, the released aggregate and every score."""
import json


def check_profiles(page, visit, fits, root):
    page.set_viewport_size({"width": 320, "height": 780})
    visit("benchmark.html")
    page.get_by_role("link", name="Compare scripted policies across 50 tasks").press("Enter")
    page.wait_for_url("**/profiles-v1.html")
    if page.url.startswith("file:"):
        evidence = root.parent / "profile-evidence"
        page.screenshot(path=evidence / "mobile.png", full_page=True)
        page.set_viewport_size({"width": 1360, "height": 900})
        page.screenshot(path=evidence / "desktop.png", full_page=True)
        page.set_viewport_size({"width": 320, "height": 780})
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    fits()
    for name in ("Prompt policy", "Task family", "Condition", "Configuration"):
        assert page.get_by_role("combobox", name=name, exact=True).count() == 1
    assert page.get_by_role("status").inner_text().endswith("10/50 confirmed")
    page.get_by_label("Prompt policy").press("v")
    assert page.input_value("#prompt") == "required"
    assert page.locator("#family option").count() == 4
    page.get_by_label("Task family").press("s")
    assert page.input_value("#family") == "shopping"
    page.get_by_label("Condition").press("s")
    assert page.input_value("#condition") == "stale-lookup"
    page.get_by_label("Configuration").press("r")
    assert page.get_by_role("status").inner_text().endswith("1/1 confirmed")
    page.get_by_label("Task completion evidence").press("Space")
    assert page.locator('[data-measure="confirmed"] details').get_attribute("open") is not None
    fits()
    with page.expect_download() as saved:
        page.locator('[download="profiles-v1.json"]').press("Enter")
    raw = saved.value.path().read_bytes()
    assert raw == (root / "profiles-v1.json").read_bytes()
    data = json.loads(raw)
    assert json.loads(page.text_content("#profile-data")) == data
    revision, simulator = data["versions"]["shopping.stale-lookup"]
    assert f"Scenario revisions {revision} · Simulator {simulator[:10]}" in page.inner_text("#version")
    page.set_viewport_size({"width": 1360, "height": 900})
    page.evaluate("document.documentElement.style.fontSize = '100%'")
    # Compare the actual rendered ratios for every selector combination.
    views = page.evaluate("""rows => {
      const choose = (id, value) => {
        const control = document.getElementById(id);
        control.value = value || '';
        control.dispatchEvent(new Event('change'));
      };
      return rows.map(row => {
        for (const field of ['prompt','family','condition']) choose(field, row[field]);
        choose('arm', row.configuration);
        return Object.fromEntries(Array.from(document.querySelectorAll('[data-measure]'),
          item => [item.dataset.measure, item.querySelector('.count').textContent]));
      });
    }""", data["rows"])
    for row, view in zip(data["rows"], views, strict=True):
        assert len(view) == 10
        for name, label in view.items():
            total, eligible = row["metrics"][name][:2]
            if name == "calls":
                assert abs(float(label) - total / eligible) <= .0051
            else:
                assert label == (f"{total}/{eligible}" if eligible else "—")
    page.locator('a[href="demos/m24-debugger.html#camera"]').press("Enter")
    page.wait_for_url("**/demos/m24-debugger.html#camera")
    results = page.inner_text("#results")
    assert "2 bought" in results and "1 bought" in results and "Verify first" in results
    visit("profiles-v1.html")
    page.locator('main a[href="index.html#python"]').press("Enter")
    page.wait_for_url("**/index.html#python")
    page.locator("#python details summary").press("Enter")
    assert "PASS (R-1)" in page.inner_text("#camera-output")
