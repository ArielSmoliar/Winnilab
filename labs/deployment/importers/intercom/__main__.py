"""Import a local Intercom export."""
from .. import main
from . import VERSION, events


if __name__ == "__main__":
    raise SystemExit(main(VERSION, events))
