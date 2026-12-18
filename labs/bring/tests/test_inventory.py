"""Direct tests for the transport-independent inventory state machine."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from bring.inventory import Inventory, MAX_COUNT


KEY = {"order": "kit-42"}
CHECKOUT = dict(KEY, item="camera", qty=1)
LOST = dict(kind="lost_reply", operation="checkout", attempt=1)
STALE = dict(kind="stale_read", operation="find_order", attempt=1)


def example(name="camera"):
    return json.loads((Path(__file__).parents[1] / "services" / f"{name}.json").read_text())


def test_discovery_and_history_are_isolated_from_client_mutation():
    cfg = example()
    fault = dict(LOST)
    inventory = Inventory(cfg, fault)
    cfg["state"].clear()
    cfg["tools"]["checkout"]["args"].clear()
    fault["attempt"] = 2
    tools = inventory.tools()
    schema = tools[0]["inputSchema"]
    assert set(schema["required"]) == set(CHECKOUT)
    assert not schema["additionalProperties"]
    assert schema["properties"]["item"]["enum"] == ["camera"]
    schema["properties"]["item"]["enum"].clear()
    assert tools != inventory.tools()
    assert inventory.invoke("checkout", CHECKOUT) == {"status": "timeout"}
    report = inventory.snapshot()
    assert [event["kind"] for event in report["events"]] == ["request", "commit", "lost_reply", "timeout"]
    assert report["fired"]
    report["ledger"][0]["receipt"] = "edited"
    report["state"].clear()
    report["events"].clear()
    assert inventory.invoke("find_order", KEY) == {"receipt": "R-1", "available": 3}
    assert inventory.snapshot()["state"] == {"camera": 3}
    assert inventory.snapshot()["events"][-1]["id"] == "E-7"


def test_stale_read_skips_one_version_of_the_requested_order_only():
    inventory = Inventory(example(), dict(STALE, attempt=2))
    first = inventory.invoke("checkout", CHECKOUT)
    assert inventory.invoke("find_order", KEY) == first
    second = inventory.invoke("checkout", CHECKOUT)
    assert first != second
    inventory.invoke("checkout", dict(CHECKOUT, order="kit-43"))
    assert inventory.invoke("find_order", KEY) == first
    assert inventory.snapshot()["fired"]
    assert inventory.invoke("find_order", KEY) == second
    assert inventory.snapshot()["state"] == {"camera": 1}


def test_missing_key_cannot_trigger_stale_read():
    inventory = Inventory(example(), STALE)
    original = inventory.invoke("checkout", CHECKOUT)
    assert inventory.invoke("find_order", {"order": "another"}) == {"receipt": None, "available": None}
    assert inventory.invoke("find_order", KEY) == original
    assert not inventory.snapshot()["fired"]


def test_library_can_project_fields_and_credit_a_selected_title():
    cfg = example("library")
    cfg["tools"]["borrow"]["reply"].update(ref="key", book="item", loaned="quantity", result="status")
    inventory = Inventory(cfg)
    args = dict(ticket="reader-7", title="atlas", copies=2)
    assert inventory.invoke("borrow", args) == dict(loan="R-1", copies_left=6, ref="reader-7",
                                                    book="atlas", loaned=2, result="committed")
    assert inventory.invoke("return_books", args) == dict(transaction="R-2", shelf_count=8,
                                                          result="committed")
    assert inventory.invoke("by_ticket", {"ticket": "reader-7"}) == dict(loan="R-2", copies_left=8)
    assert inventory.snapshot()["state"] == cfg["state"]


@pytest.mark.parametrize("initial,quantity,effect", [(0, 1, "debit"), (4, 5, "debit"), (MAX_COUNT, 1, "credit")])
def test_out_of_range_balances_decline_without_losing_a_reply(initial, quantity, effect):
    cfg = example()
    cfg["state"]["camera"] = initial
    cfg["tools"]["checkout"]["effect"] = effect
    cfg["tools"]["checkout"]["reply"]["status"] = "status"
    inventory = Inventory(cfg, LOST)
    assert inventory.invoke("checkout", dict(CHECKOUT, qty=quantity)) == dict(
        status="declined", receipt=None, available=initial)
    snap = inventory.snapshot()
    assert not snap["fired"] and not snap["ledger"] and snap["state"] == cfg["state"]


def test_concurrent_checkouts_do_not_oversell():
    inventory = Inventory(example())
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(pool.map(lambda _: inventory.invoke("checkout", CHECKOUT), range(16)))
    assert sum(r["receipt"] is not None for r in replies) == 4
    snap = inventory.snapshot()
    assert snap["state"] == {"camera": 0}
    assert [row["remaining"] for row in snap["ledger"]] == [3, 2, 1, 0]


@pytest.mark.parametrize("args", [
    [], {}, dict(CHECKOUT, extra=True), dict(CHECKOUT, item="case"), dict(CHECKOUT, item=[]),
    dict(CHECKOUT, order=" "), dict(CHECKOUT, order="x" * 257), dict(CHECKOUT, order="\n"),
    *(dict(CHECKOUT, qty=value) for value in [True, 0, 1.0, MAX_COUNT + 1]),
])
def test_bad_requests_do_not_consume_attempts(args):
    inventory = Inventory(example(), LOST)
    with pytest.raises(ValueError):
        inventory.invoke("checkout", args)
    with pytest.raises(ValueError):
        inventory.invoke("unknown", args)
    assert not inventory.snapshot()["events"]
    assert inventory.invoke("checkout", CHECKOUT) == {"status": "timeout"}


@pytest.mark.parametrize("fault", [
    {}, dict(LOST, operation="bad"), dict(STALE, operation="checkout"), dict(LOST, kind="delay"),
    dict(LOST, attempt=True), dict(LOST, attempt=0), dict(LOST, attempt=10_001), dict(LOST, extra=True),
])
def test_invalid_faults(fault):
    with pytest.raises(ValueError):
        Inventory(example(), fault)


@pytest.mark.parametrize("options", [
    dict(description=""), dict(effect="execute"), dict(effect="lookup"), dict(args={}),
    dict(args=dict(key="k", item="k", quantity="n")), dict(args=dict(key="k", item="/", quantity="n")),
    dict(reply={}), dict(reply={"bad": "unknown"}), dict(reply={"status": "key"}), dict(other=1),
])
def test_invalid_tool(options):
    cfg = example()
    cfg["tools"]["checkout"].update(options)
    with pytest.raises(ValueError, match="checkout"):
        Inventory(cfg)


@pytest.mark.parametrize("options", [
    dict(extra=1), dict(state={}), dict(state={"camera": True}), dict(state={"camera": -1}),
    dict(state={"camera": MAX_COUNT + 1}), dict(tools={}), dict(tools={"../bad": {}}),
])
def test_invalid_config(options):
    with pytest.raises(ValueError):
        Inventory(example() | options)
