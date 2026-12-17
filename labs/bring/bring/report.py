"""Package normalized runs with the same offline viewer used by the tutorial."""
from importlib.resources import files
import json

from winnilab.viewer import embed_logo


def render(rows):
    def text(name):
        return files(__package__).joinpath("lab." + name).read_text(encoding="utf-8")

    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    template = embed_logo(text("html")).replace("@@CSS@@", text("css")).replace("@@JS@@", text("js"))
    return template.replace("@@ROWS@@", payload.replace("<", r"\u003c"))
