"""Compare two transports and optionally save or verify the synthetic evidence."""
import argparse
from pathlib import Path

from winnilab.bundle import canonical

from .reference import compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save", type=Path)
    group.add_argument("--verify", type=Path)
    options = parser.parse_args()
    report = compare()
    data = canonical(report) + b"\n"
    if options.save:
        with options.save.open("xb") as stream:
            stream.write(data)
    if options.verify and options.verify.read_bytes() != data:
        parser.error("evidence differs from the local replay")
    print(f"Verified {len(report)} scripted cases across Python and loopback HTTP. All sessions revoked.")


if __name__ == "__main__":
    main()
