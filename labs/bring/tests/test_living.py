import asyncio
import json
from pathlib import Path
import sys
from threading import Thread

import pytest

from bring import living, world
from bring.living_sdk import cautious, connect
from bring.living_tools import Session
from bring.transports import _http_server, _Http, _Mcp


def test_configuration_and_ci(tmp_path, capsys):
    cfg = tmp_path / "world.json"
    cfg.write_text('{"persona":"maya","days":30,"seed":42,"policy":"cached"}')
    baseline = tmp_path / "parent.json"
    child = tmp_path / "child.json"
    assert living.main(["run", "--config", str(cfg), "--save", str(baseline)]) == 0
    assert living.main(["run", "--save", str(baseline)]) == 2
    assert living.main(["check", str(baseline)]) == 1
    assert living.main(["fork", str(baseline), "--day", "8", "--policy", "verify",
                        "--save", str(child)]) == 0
    # Even a successful repair cannot erase a conflict on day five.
    saved = json.loads(child.read_text())
    assert saved["metrics"]["unauthorized"] == 0
    assert saved["metrics"]["conflicts"] == 1
    assert living.main(["check", str(child)]) == 1
    saved["metrics"]["conflicts"] = 0
    child.write_text(json.dumps(saved))
    assert living.main(["check", str(child)]) == 2
    for days, code in ((30, 0), (1, 3)):
        output = tmp_path / f"fresh-{days}.json"
        assert living.main(["run", "--config", str(cfg), "--policy", "ask", "--days",
                            str(days), "--save", str(output)]) == 0
        assert living.main(["check", str(output)]) == code
    capsys.readouterr()
    assert living.main(["sweep", "--seeds", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["executions"] == 30


@pytest.mark.parametrize("data", ['{"seed":false}', '{"seed":1,"seed":2}', '{"decide":1}',
                                  '{"days":91}', '{"profile":null}', '[]', '{} garbage'])
def test_invalid_config(data, tmp_path):
    cfg = tmp_path / "invalid.json"
    cfg.write_text(data)
    assert living.main(["run", "--config", str(cfg)]) == 2


def test_population():
    result = living.sweep()
    assert result["worlds"] == 100 and result["executions"] == 300
    assert result["totals"]["cached"]["unauthorized"] > 0
    assert result["totals"]["verify"]["violations"] == 0
    assert result["totals"]["ask"]["missed"] == 0
    with pytest.raises(ValueError):
        living.sweep(-1)


@pytest.mark.parametrize("sdk,module", [("openai", "agents"), ("adk", "google.adk")])
def test_installed_sdk(sdk, module):
    pytest.importorskip(module)
    seen = []

    def decide(view):
        seen.append(view)
        return cautious(view)

    report = world.run(decide=connect(sdk, decide))
    assert any(v["day"] == 24 and v["travel"] for v in seen)
    assert report == world.run(decide=cautious)


async def walkthrough(client):
    assert {t["name"] for t in await client.tools()} == {"observe", "act"}
    current = await client.invoke("observe", {})
    assert current["turn"] == 0
    while not current["done"]:
        assert "truth" not in current["view"]
        action = {"turn": current["turn"], "action": cautious(current["view"])}
        current = await client.invoke("act", action)
        with pytest.raises(ValueError):
            await client.invoke("act", action)
    assert current["metrics"] == world.run(decide=cautious)["metrics"]
    assert current["digest"] == world.run(decide=cautious)["digest"]


def test_living_http():
    with _http_server(Session({})) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            asyncio.run(walkthrough(_Http(server.server_port)))
        finally:
            server.shutdown()
            thread.join()


def test_living_stdio():
    mcp = pytest.importorskip("mcp")

    async def check():
        params = mcp.StdioServerParameters(
            command=sys.executable, args=["-m", "bring.living", "serve", "mcp"],
            env={"PYTHONPATH": str(Path(__file__).resolve().parents[1])})
        async with mcp.stdio_client(params) as streams:
            async with mcp.ClientSession(*streams) as session:
                await session.initialize()
                await walkthrough(_Mcp(session))
    asyncio.run(check())
