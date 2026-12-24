"""Check the two homepage paths against the simulations they introduce."""


def check_paths(page, visit, fits):
    for width in (320, 390, 850, 1366):
        page.set_viewport_size({"width": width, "height": 800})
        visit("index.html")
        fits()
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
        page.locator('header a[href="index.html#checkout"]').press("Enter")
        page.wait_for_url("**/index.html#checkout")
        assert abs(page.locator("#checkout").bounding_box()["y"]) < 1

        visit("index.html")
        assert page.locator("#agent-view li span").all_text_contents() == ["No match", "timeout", "No match"]
        page.locator('[aria-controls="store-view"]').press("Enter")
        assert page.locator("#agent-view").is_hidden()
        assert page.locator("#store-view li span").all_text_contents() == ["No orders", "Receipt R-1", "Receipt R-1"]
        page.locator(".technical .launch").press("Enter")
        page.wait_for_url("**/index.html#checkout")
        assert abs(page.locator("#checkout").bounding_box()["y"]) < 1
        assert page.inner_text("#store-total") == "Purchase unconfirmed"
        assert page.locator('.dev-tools a[href="benchmark.html"]').is_visible()
        assert page.locator('.dev-tools a[href="demos/m21.html"]').is_visible()
        fits()
