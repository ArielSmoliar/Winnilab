"""Local stdio entry point for the existing Winnilab runner."""
import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    from bring.runner import main as runner_main

    return runner_main(["mcp"])
