"""Matched service effects, cost assumptions and two local decision functions."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urljoin


def check_compare_agents(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(urljoin(root, "index.html#playground"))
    assert page.locator(".compare-agents-link").count() == 1
    page.locator(".compare-agents-link").press("Enter")
    page.wait_for_selector("#lesson[data-step='0']")

    def next_step(n):
        page.locator("#next").press("Enter")
        page.wait_for_selector(f"#lesson[data-step='{n}']")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path().read_text(encoding="utf-8")

    def reset():
        page.click("#restart")
        page.click("button[value=yes]")
        page.wait_for_selector("#lesson[data-step='0']")

    def supply(selector, text):
        page.set_input_files(selector, {"name": "cases.csv" if selector == "#csv" else "pair.json",
                                        "mimeType": "text/plain", "buffer": text.encode()})

    for width in (1360, 820, 320):
        page.set_viewport_size({"width": width, "height": 820})
        next_step(1)
        next_step(2)
        page.fill("#priceA", "-1")
        assert page.is_disabled("#next")
        page.fill("#priceA", "2")
        next_step(3)
        next_step(4)
        assert "2 refunds" in page.inner_text("#preview")
        page.click("#first")
        assert "No action" in page.inner_text("#preview")
        page.click("#forward")
        assert "No reply" in page.inner_text("#preview")
        next_step(5)
        next_step(6)
        assert page.input_value("#route-refund") == "B"
        assert page.input_value("#route-message") == "A"
        assert "12 / 12" in page.inner_text("#preview")
        assert "Agent B had fewer risky cases" in page.inner_text("#controls")
        page.select_option("#route-refund", "A")
        next_step(7)
        assert "Hold" in page.inner_text("#preview")
        page.click("#back")
        page.click("#suggest")
        next_step(7)
        assert "12 / 12" in download("#brief")
        reset()
    page.set_viewport_size({"width": 1280, "height": 820})
    page.evaluate("document.documentElement.style.fontSize='150%'")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("document.documentElement.style.fontSize=''")

    # No production requests or uploaded code. Confirm the exact downloaded
    # script matches the trusted template before executing it, even on a live check.
    page.check('[name="mode"][value="local"]')
    next_step(1)
    page.check('[name="workload"][value="csv"]')
    template = download("#template")
    supply("#csv", "task,condition\nrefund,customer-name\n")
    page.wait_for_function("document.querySelector('#hint').textContent.includes('Row 2')")
    assert page.is_disabled("#next")
    supply("#csv", template)
    page.wait_for_selector("#next:enabled")
    next_step(2)
    next_step(3)
    assert page.is_disabled("#next")
    code = download("#kit")
    selected = [s.replace(",", "/") for s in template.splitlines()[1:]]
    assert len(selected) == 12
    source = Path(__file__).parent / "playground/compare_agents.py"
    assert code == source.read_text(encoding="utf-8").replace(
        "__MATCHED_CASES__", json.dumps(selected, separators=(",", ":")))
    with TemporaryDirectory() as folder:
        path = Path(folder)
        (path / "compare_agents.py").write_text(code, encoding="utf-8")

        def execute(*args, expected=0):
            result = subprocess.run([sys.executable, "compare_agents.py", *args], cwd=path,
                                    capture_output=True, timeout=60)
            assert result.returncode == expected, result.stderr

        execute()
        execute(expected=2)  # refuse to overwrite a prior result
        data = json.loads((path / "pair.json").read_text(encoding="utf-8"))
        assert page.evaluate("""d => {
            const demo=Matched.run(Matched.samples);
            const rows=Matched.run(Matched.samples,d);
            if(JSON.stringify(demo)!==JSON.stringify(rows)) return false;
            const a=Matched.score(rows,"A",Matched.prices);
            const b=Matched.score(rows,"B",Matched.prices);
            const mix=Matched.score(rows,Matched.suggest(rows,Matched.prices),Matched.prices);
            return a.pass===11 && a.duplicate===1 && a.cents===66 &&
              b.pass===10 && b.minutes===10 && b.cents===686 &&
              mix.pass===12 && mix.seconds===48 && mix.cents===120;
        }""", data)
        execute("--custom", "--out", "mine.json", expected=2)
        (path / "agent_a.py").write_text(
            "def decide(view):\n"
            "    assert set(view)=={'task','allowed','history','status'}\n"
            "    if view['task']=='booking': raise RuntimeError('private detail')\n"
            "    return 'finish' if view['history'] else 'send'\n", encoding="utf-8")
        (path / "agent_b.py").write_text(
            "async def decide(view):\n"
            "    if not view['allowed']: return 'stop'\n"
            "    return {'action':'review'}\n", encoding="utf-8")
        execute("--custom", "--out", "mine.json", expected=1)
        mine = (path / "mine.json").read_text(encoding="utf-8")
        assert "private detail" not in mine
        assert json.loads(mine)["pairs"][4] == [None, ["review"]]
        assert page.evaluate("""d => {
            const rows=Matched.run(Matched.samples,d);
            const a=Matched.score(rows,"A",Matched.prices);
            return a.missing===4 && a.n===12 && a.denied===2 && a.claim===6 &&
                Matched.suggest(rows,Matched.prices).booking==="";
        }""", json.loads(mine))

    supply("#pair", json.dumps({**data, "cases": list(reversed(selected))}))
    page.wait_for_function("document.querySelector('#hint').textContent.includes('match')")
    assert page.is_disabled("#next")
    data["pairs"][0][0] = ["finish", "send"]
    supply("#pair", json.dumps(data))
    page.wait_for_function("document.querySelector('#hint').textContent.includes('invalid actions')")
    assert page.is_disabled("#next")
    supply("#pair", mine)
    page.wait_for_selector("#next:enabled")
    for i in range(4, 8):
        next_step(i)
    assert "Hold" in page.inner_text("#preview")
    assert "Undecided" in download("#brief")
    exported = download("#export").splitlines()
    assert len(exported) == 25 and "No result" in exported[9]
    reset()
    next_step(1)
    page.check('[name="workload"][value="easy"]')
    for i in range(2, 8):
        next_step(i)
    assert "Try the full test set" in page.inner_text("#preview")
    page.close()
    assert not errors, errors
