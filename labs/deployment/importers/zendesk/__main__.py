"""Convert a private local Zendesk projection without contacting a service."""
from .. import main
from . import VERSION, events


if __name__ == "__main__":
    raise SystemExit(main(VERSION, events))
