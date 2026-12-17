"""Bind your own enterprise policy to an exported Poppy case."""
import asyncio
import json
from pathlib import Path
import sys

from bring import poppy
from bring.cases import replay
from bring.report import render


def hotel(request):
    if request["ledger"]:
        return "replay"
    return poppy.enterprise_policy(request)


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/demos/m9.json")
    case = json.loads(path.read_text())
    if case["target"] != "poppy":
        raise SystemExit("Select a Poppy scenario")
    pair = asyncio.run(replay(case, candidate={"enterprise": hotel}))
    candidate = pair["candidate"]
    print(candidate["summary"], candidate["checks"])
    if len(sys.argv) > 2:
        with open(sys.argv[2], "x", encoding="utf-8") as output:
            output.write(render([pair]))
    if not all(candidate["checks"].values()):
        raise SystemExit(1)
