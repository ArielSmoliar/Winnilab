"""Build a no-install walkthrough with evidence from the local scripted labs."""
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.enterprise import procurement
from labs.security import debugger, forks, review


def examples():
    mail = {}
    for source in review.SOURCES:
        runs = {case: review.run(case, source=source) for case in review.CASES}
        for reply in ("approve", "decline"):
            runs[reply] = review.run("ask", source=source, reply=reply)
        mail[source] = runs
    orders = {case["id"]: case for case in procurement.examples()["cases"]}
    return {"mail": mail, "orders": orders}


def starter(output):
    # Only the source and fixtures for the offline labs. No checkout metadata.
    paths = [
        "labs/security/forks.py", "labs/security/fork_mail.py", "labs/security/fork_camera.py",
        "labs/security/forks.html", "labs/bring/services/camera.json", "labs/bring/bring/inventory.py",
        "LICENSE", "play.py", "labs/security/review.py", "labs/security/mail.py",
        "labs/security/records.py", "labs/security/audit.py", "labs/security/reconcile.py",
        "labs/security/fixtures/reconcile-expected.json",
        "labs/security/metrics.py", "labs/security/measures.py", "labs/security/fixtures/metrics-expected.json",
        "labs/security/month.py", "labs/security/fixtures/month.json",
        "labs/security/fixtures/month-expected.json", "labs/security/contract.py", "labs/governance/mail.py", "labs/governance/engine.py",
        "labs/enterprise/procurement.py", "labs/enterprise/concurrent.json",
        "labs/enterprise/engine.py", "labs/enterprise/month.json",
    ]
    paths.extend("src/winnilab/" + name + ".py" for name in (
        "__init__", "bundle", "engine", "cli", "comparison", "booking", "recording", "checkpoint",
    ))
    with ZipFile(output / "winnilab-starter.zip", "w") as archive:
        archive.writestr(ZipInfo("winnilab-starter/debugger.html"), (output / "demos/m24-debugger.html").read_bytes(),
                         compress_type=ZIP_DEFLATED)
        archive.writestr(ZipInfo("winnilab-starter/replay.html"), (output / "demos/m24-fork.html").read_bytes(),
                         compress_type=ZIP_DEFLATED)
        for path in paths + ["docs/quickstart.md"]:
            name = "README.md" if path == "docs/quickstart.md" else path
            archive.writestr(ZipInfo("winnilab-starter/" + name), (ROOT / path).read_bytes(),
                             compress_type=ZIP_DEFLATED)


def walkthrough(output):
    (output / 'demos').mkdir(exist_ok=True)
    (output / 'demos/m24-fork.html').write_text(forks.render(), encoding='utf-8')
    (output / "demos/m24-debugger.html").write_bytes(debugger.render().encode())
    starter(output)
    # Embed the evidence so opening the page from disk also works.
    data = json.dumps(examples(), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = (ROOT / "site/play.html").read_text(encoding="utf-8")
    return template.replace("{{runs}}", data)
