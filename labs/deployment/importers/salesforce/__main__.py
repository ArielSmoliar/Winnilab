"""Convert a local Service Cloud projection into a private replay."""
from .. import main
from . import VERSION, events

if __name__ == "__main__":
    raise SystemExit(main(VERSION, events))
