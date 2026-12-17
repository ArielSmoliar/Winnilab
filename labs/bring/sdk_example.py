"""Swap the two named functions for each framework. No production tools run."""
import asyncio

from bring import adk, openai, anthropic
from bring.experiment import Inventory, run_sdk


async def trial(adapter, agent, names):
    def lockers():
        return Inventory(["L-1", "L-2"])

    for policy in ("baseline", "candidate"):
        result = await run_sdk(adapter, agent, "Late arrival", policy,
                               tools=names, factory=lockers)
        print(adapter.__name__, policy, result["summary"], result["ledger"])
        assert result["ledger"] == ({"retry-28": "L-1", "trip-17": "L-2"}
                                    if policy == "baseline" else {"trip-17": "L-1"})
        assert all(result["checks"].values()) == (policy == "candidate")


async def main():
    for adapter in (adk, openai, anthropic):
        await trial(adapter, adapter.example(), ("lookup", "reserve"))


if __name__ == "__main__":
    asyncio.run(main())
