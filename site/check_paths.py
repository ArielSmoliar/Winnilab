"""Check the two homepage paths against the simulations they introduce."""


def check_paths(page, visit, fits):
    for width in (320, 390, 850, 1366):
        page.set_viewport_size({"width": width, "height": 800})
        visit("index.html")
        fits()
        page.locator('.pitch a[href="#enterprises"]').press("Enter")
        page.wait_for_url("**/index.html#enterprises")
        assert page.locator("#paths").is_visible()
        assert page.get_by_role("heading", level=1).count() == 1
        assert page.locator("#peak b").all_text_contents() == ["52", "54", "74"]
        page.locator('[aria-controls="ordinary"]').press("Space")
        assert page.locator("#peak").is_hidden()
        expected = page.locator("#ordinary b").all_text_contents()
        assert expected == ["89"] * 3
        page.locator(".business .launch").press("Enter")
        page.wait_for_url("**/support.html#ordinary-1-1-80")
        assert page.locator("#bars b").all_text_contents() == expected
        if page.locator("#w-toggle").is_visible():
            page.locator("#w-toggle").click()
        page.locator('header a[href="index.html#developers"]').press("Enter")
        page.wait_for_url("**/index.html#developers")
        page.wait_for_function("""() => {
            const top = document.querySelector("#developers").getBoundingClientRect().top;
            return top >= 0 && top < 100;
        }""")
        assert page.locator("#agent-view li span").all_text_contents() == ["No match", "timeout", "No match"]
        page.locator('[aria-controls="store-view"]').press("Enter")
        assert page.locator("#agent-view").is_hidden()
        assert page.locator("#store-view li span").all_text_contents() == ["No orders", "Receipt R-1", "Receipt R-1"]
        page.locator(".technical .launch").press("Enter")
        page.wait_for_url("**/index.html#checkout")
        page.locator("dialog#checkout[open]").wait_for()
        assert "Checkout timed out" in page.inner_text("#outcome")
        assert page.locator('#checkout a[href="benchmark.html"]').is_visible()
        assert page.locator('#checkout a[href="demos/m21.html"]').is_visible()
        fits()
        page.keyboard.press("Escape")
