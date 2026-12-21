"""Reviewed aggregate only. The site builder never opens an evaluation directory."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).parent
DIGEST = "80ace68b592ee78fee671c0024e026c5934368628155c1dea072ea3a73d8f8c5"


def approved(text):
    # A release is a single reviewed data set. Even a new key or changed
    # denominator needs a fresh review. Rebuild independently in CI.
    if sha256(text.encode()).hexdigest() != DIGEST:
        raise ValueError("Unreviewed profile data")
    return json.loads(text)


def render(out):
    raw = (HERE / "v1.json").read_text(encoding="utf-8")
    approved(raw)
    (out / "profiles-v1.json").write_bytes(raw.encode())
    body = (HERE / "report.html").read_text(encoding="utf-8")
    return body.replace("{{data}}", raw.replace("<", r"\u003c"))
