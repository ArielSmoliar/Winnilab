"""Carry explicit policy memory across a fork with local Python or an offline SDK."""
import argparse
from copy import deepcopy
from pathlib import Path

from bring.fork_cli import compare, read
from bring.forking import fork, run


def reconcile(view):
    """Allow one recovered confirmation in this two-order batch."""
    memory = view["memory"]
    limit = memory.get("remaining_recoveries", 1)
    missing = view["first"] is None and view["lookup"] is not None
    if missing and limit == 0:
        return "stop"
    return {"decision": "recover",
            "memory": {"previous": view["order"]["key"],
                       "remaining_recoveries": limit - int(missing)}}


def demonstrate(sdk=None):
    choose = reconcile
    if sdk:
        from bring.living_sdk import connect
        choose = connect(sdk, reconcile)
    registry = {"limited": choose}
    case = read(Path(__file__).parent / "fork_cases/camera.json")
    case["fault"]["attempt"] = 2
    case["orders"][0]["policy"] = "limited"
    case["orders"][1]["policy"] = "retry"
    parent = run(case, policies=registry)
    point = "kit-43:checked"
    saved = parent["checkpoints"][point]
    assert saved["agent"]["memory"] == {"previous": "kit-42", "remaining_recoveries": 1}
    assert saved["service"]["state"] == {"camera": 2}
    assert parent["verdict"] == "fail"
    child = fork(parent, point, "limited", policies=registry)
    expected = deepcopy(case)
    expected["orders"][1]["policy"] = "limited"
    assert child == run(expected, policies=registry)
    assert child["verdict"] == "pass"
    assert child["operations"][-2]["memory"]["remaining_recoveries"] == 0
    result = compare(parent, child, policies=registry)
    assert [r["id"] for r in result["alignment"] if r["status"] == "parent_only"] == ["kit-43:retry"]
    print(f"{sdk or 'python'} · {point} · parent {parent['verdict']} · branch {child['verdict']}"
          f" · {child['state']['camera']} cameras left · {child['digest']}")
    return child


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", choices=["adk", "openai"], help="Exercise local SDK tool dispatch")
    demonstrate(parser.parse_args().sdk)
