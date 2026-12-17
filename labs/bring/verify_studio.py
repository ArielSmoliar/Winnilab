"""Execute every strategy and rebuild the portable M10 demo with networking blocked."""
import argparse
import asyncio
from base64 import b64encode
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"

from winnilab.viewer import embed_logo
from bring.regression import FORMAT, verify
from bring.starter import files
from bring.suite import STRATEGIES, TARGETS, run_suite

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos"


def kit(target):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, content in sorted(files(target).items()):
            entry = ZipInfo(name, (2024, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content.encode())
    return b64encode(stream.getvalue()).decode("ascii")


async def collect():
    data = {}
    expected = {"poppy": (7, [6, 5, 0]), "muse": (4, [3, 2, 0])}
    for target in TARGETS:
        data[target] = {"kit": kit(target)}
        size, failures = expected.get(target, (8, [3, 2, 0]))
        keys = None
        for strategy, count in zip(STRATEGIES, failures, strict=True):
            rows = await run_suite(target, strategy)
            cases = [(r["service"], r["fault"]) for r in rows]
            if keys is None:
                keys = cases
            if (len(set(cases)) != size or cases != keys or len(rows) != size
                    or not all(r["checks"] and r["events"] for r in rows)
                    or sum(not all(r["checks"].values()) for r in rows) != count):
                raise ValueError((target, strategy, "unexpected suite results"))
            data[target][strategy] = rows
        print(target, size, "cases · failures", *failures)
    return data


def render(data):
    def asset(suffix):
        return (HERE / "studio" / ("index." + suffix)).read_text(encoding="utf-8")

    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    template = embed_logo(asset("html")).replace("@@CSS@@", asset("css")).replace("@@JS@@", asset("js"))
    return template.replace("@@DATA@@", payload.replace("<", r"\u003c"))


def offline(*args, **kwargs):
    raise RuntimeError("Unexpected network access in offline suite")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with ExitStack() as stack:
        for method in ("socket.socket.connect", "socket.socket.connect_ex", "socket.getaddrinfo"):
            stack.enter_context(patch(method, offline))
        data = asyncio.run(collect())
        row = data["poppy"]
        report = dict(format=FORMAT, target="poppy", strategy="patch",
                      baseline=row["baseline"], trial=row["patch"])
        asyncio.run(verify(report))
    for name, text in (("m10.html", render(data)),
                       ("m10.json", json.dumps(report, indent=2, ensure_ascii=False) + "\n")):
        path = OUT / name
        if args.write:
            path.write_bytes(text.encode())
        elif path.read_bytes() != text.encode():
            raise SystemExit(f"Stale demo {name}")
    print("Verified 35 cases × 3 policies and the Poppy handoff")


if __name__ == "__main__":
    main()
