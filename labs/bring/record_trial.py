"""Private, synthetic MCP camera trial. Keep one service log per process."""
import argparse
import asyncio
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from bring.inventory import Inventory
from bring.transports import _serve_mcp


class Trial(Inventory):
    """Log only the fixed test order, tool results and service state, never chat text."""

    def __init__(self, condition, folder):
        if condition not in ("normal", "lost_reply"):
            raise ValueError("Unknown trial condition")
        config = Path(__file__).with_name("services") / "camera.json"
        fault = None if condition == "normal" else dict(kind=condition, operation="checkout", attempt=1)
        super().__init__(json.loads(config.read_text()), fault)
        self.condition = condition
        self.folder = folder
        self.log = None
        self.calls = 0

    def invoke(self, name, args):
        if args.get("order") != "kit-42":
            raise ValueError("Use the fictional order kit-42")
        if self.calls >= 20:
            raise ValueError("End of trial")
        if self.log is None:
            # MCP discovery can start extra processes. Only active runs create files.
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.log = NamedTemporaryFile(mode="w", prefix=self.condition + "-",
                                         suffix=".jsonl", dir=self.folder, delete=False)
        reply = super().invoke(name, args)
        self.calls += 1
        row = dict(condition=self.condition, call=self.calls, tool=name, reply=reply,
                   service=self.snapshot())
        self.log.write(json.dumps(row, sort_keys=True) + "\n")
        self.log.flush()
        return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("condition", choices=["normal", "lost_reply"])
    parser.add_argument("folder", type=Path, help="Private output directory outside the checkout")
    args = parser.parse_args()
    trial = Trial(args.condition, args.folder)
    try:
        asyncio.run(_serve_mcp(trial))
    finally:
        if trial.log is not None:
            trial.log.close()


if __name__ == "__main__":
    main()
