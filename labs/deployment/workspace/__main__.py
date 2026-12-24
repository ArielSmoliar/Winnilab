"""Two fictional queues. No files, service accounts or external calls."""
from hashlib import sha256
import json

from . import Denied, Study


def _blocked(study, *args):
    try:
        study.request(*args)
    except Denied:
        return
    raise RuntimeError("unexpected permission in fictional drill")


def drill():
    members = {"actor-1": "admin", "actor-2": "operator",
               "actor-3": "reviewer", "actor-4": "viewer"}
    admin, operator, reviewer, viewer = members
    summary = {"assigned": 10, "unknown": 0, "status": "within-margins"}
    checks = {"zero_writes": True, "rollback": True, "reconciled": True}
    expires = "2099-01-01"

    def fixture(workspace, evaluate):
        data = workspace.encode()
        revision = sha256(data).hexdigest()
        study = Study(workspace, revision, expires_at=expires, members=members,
                      clock=lambda: 1800000000, evaluate=evaluate,
                      freeze=lambda blob: (blob.decode(), sha256(blob).hexdigest(), expires))
        sessions = study.provision()
        study.request(sessions[operator], workspace, "import", data)
        return study, sessions

    def interrupted(data):
        b.request(sb[admin], "lab-b", "revoke", operator)
        return b"withheld", summary

    a, sa = fixture("lab-a", lambda data: (b"fictional report", summary))
    b, sb = fixture("lab-b", interrupted)
    a.request(sa[operator], "lab-a", "run")
    _blocked(a, sa[operator], "lab-a", "review", checks)
    _blocked(a, sa[viewer], "lab-a", "evidence")
    a.request(sa[reviewer], "lab-a", "evidence")
    a.request(sa[reviewer], "lab-a", "review", checks)
    link = a.request(sa[operator], "lab-a", "export", viewer)
    _blocked(b, sb[viewer], "lab-b", "view", link)
    aggregate = a.request(sa[viewer], "lab-a", "view", link)
    _blocked(a, sa[viewer], "lab-a", "view", link)
    _blocked(b, sb[operator], "lab-b", "run")
    _blocked(b, sb[operator], "lab-b", "evidence")
    b.request(sb[admin], "lab-b", "stop")
    b.request(sb[admin], "lab-b", "delete")
    return {"format": "fictional-workspace-drill/1", "aggregate": aggregate,
            "lab-a": a.request(sa[admin], "lab-a", "audit"),
            "lab-b": b.request(sb[admin], "lab-b", "audit")}


if __name__ == "__main__":
    print(json.dumps(drill(), indent=2, sort_keys=True))
