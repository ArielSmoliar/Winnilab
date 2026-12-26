"""Exercise the beginner journey and run the personalized file with no packages."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def check_guide(page, visit, fits):
    for width in (320, 390, 820, 1360):
        page.set_viewport_size({"width": width, "height": 850})
        visit("index.html")
        page.locator(".pitch a[href='#developers']").click()
        page.locator("#developers a[href='build.html']").click()
        page.wait_for_url("**/build.html")
        next_step = page.locator("#next")

        def step(n):
            page.get_by_text(f"Step {n} of 7", exact=True).wait_for()
            fits()

        def choose(value):
            page.locator(f'input[value="{value}"]').check()

        step(1)
        page.fill("#agent-name", 'Scout "B" <3')
        next_step.click()
        step(2)
        choose("200")
        assert "$200" in page.inner_text("#preview")
        next_step.click()
        step(3)
        next_step.click()
        assert "Also select" in page.inner_text("#hint")
        for tool in ("price", "buy", "lookup", "review"):
            choose(tool)
        next_step.click()
        assert "Remove" in page.inner_text("#hint")
        page.locator('input[value="review"]').uncheck()
        next_step.click()
        step(4)
        next_step.click()
        assert "1 camera · R-1" in page.inner_text("#preview")
        next_step.click()
        step(5)
        choose("guess")
        assert "without proof" in page.inner_text("#preview")
        choose("retry")
        assert "R-1 + R-2" in page.inner_text("#preview")
        next_step.click()
        step(6)
        next_step.click()
        assert "2 of 4 tests passed" in page.inner_text("#preview")
        next_step.click()
        step(5)
        choose("verify")
        next_step.click()
        next_step.click()
        assert "4 of 4 tests passed" in page.inner_text("#preview")
        next_step.click()
        step(7)
        page.reload()
        step(7)
        page.fill("#price", "201")
        assert "No order" in page.inner_text("#preview")
        page.fill("#price", "200")
        page.select_option("#delivery", "unknown")
        assert "Ask a person" in page.inner_text("#preview")
        with page.expect_download() as saved:
            page.click("#download")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "my_agent.py"
            saved.value.save_as(path)
            assert path.read_text(encoding="utf-8") == page.text_content("#source")
            # Run only the checked-in program with the expected substitutions.
            template = Path(__file__).parent / "playground/shopper.py"
            expected = template.read_text(encoding="utf-8").replace("BUDGET = 150", "BUDGET = 200")
            assert path.read_text(encoding="utf-8") == expected.replace('NAME = "Scout"', r'NAME = "Scout \"B\" <3"')
            output = subprocess.check_output([sys.executable, "-I", "-S", path], text=True, timeout=10)
            assert "Scout \"B\" <3 has a spending limit of $200" in output
            assert output.count("PASS") == 4
        page.click('#finish a[href="llm.html"]')
        assert 'Scout "B" <3 · $200' in page.inner_text("#profile")
        assert "From your first lesson" in page.inner_text("#origin")
        visit("build.html")
        page.locator("#finish summary").last.click()
        for field in page.locator("#plan textarea").all():
            field.fill("One test for " + field.get_attribute("name"))
        with page.expect_download() as plan:
            page.locator("#plan button").click()
        assert plan.value.suggested_filename == "my-agent-plan.txt"
        assert "One test for First test" in plan.value.path().read_text(encoding="utf-8")
        page.locator("#restart").click()
        page.locator('#reset button[value="cancel"]').click()
        step(7)
        page.locator("#restart").click()
        page.locator('#reset button[value="restart"]').click()
        step(1)
        assert page.input_value("#agent-name") == "Scout"
