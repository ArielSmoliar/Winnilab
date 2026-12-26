"""Read an operator-provided projection of Zendesk Support v2 tickets and audits."""
from collections import defaultdict
from datetime import datetime
import re

from .. import Event
from ...calibration import require

VERSION = "winnilab-zendesk/1"
STATUSES = ("new", "open", "pending", "hold", "solved", "closed")


def _id(value):
    require(type(value) is int and value > 0)
    return str(value)


def _at(value):
    require(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value))
    return datetime.fromisoformat(value)


def _kind(event):
    typ = event["type"]
    require(type(typ) is str and typ)
    if typ == "Comment":
        return "updated"
    if typ not in ("Change", "Create"):
        return "excluded"

    field = event["field_name"]
    require(type(field) is str and field)
    if field not in ("status", "group_id"):
        return "excluded"
    current = event["value"]
    prior = event["previous_value"] if typ == "Change" else None
    if field == "group_id":
        for group in (prior, current):
            require(group is None or (type(group) is str and re.fullmatch(r"[1-9][0-9]*", group)))
        if current and prior != current:
            return "transfer" if prior else "assigned"
        return "updated"
    require(current in STATUSES and (prior is None or prior in STATUSES))
    if prior == "solved" and current not in ("solved", "closed"):
        return "reopened"
    if current in ("pending", "solved", "closed"):
        return current
    return "updated"


def events(data):
    # Zendesk exposes followup_ids on the closed parent. Resolve the inverse
    # before emitting any ticket, regardless of export order or retried pages.
    tickets, pages = data["tickets"], data["pages"]
    require(type(tickets) is list and type(pages) is list)
    parents = defaultdict(set)
    links = {}
    for row in tickets:
        ticket = _id(row["id"])
        require(type(row["followup_ids"]) is list)
        children = {_id(child) for child in row["followup_ids"]}
        require(links.setdefault(ticket, children) == children)
        for child in children:
            parents[child].add(ticket)

    for row in tickets:
        ticket, at = _id(row["id"]), _at(row["created_at"])
        incoming = parents[ticket]
        uid = "ticket-" + ticket
        if len(incoming) == 1:
            yield Event(uid, ticket, at, "linked", next(iter(incoming)))
        elif incoming:
            yield Event(uid, ticket, at, "incomplete")
        else:
            yield Event(uid, ticket, at, "opened")
        # A referenced child missing from the snapshot cannot be evidence
        # of a repeat or of complete follow-up.
        for child in sorted(links[ticket]):
            if child not in links:
                yield Event(uid + "-missing-" + child, ticket, at, "incomplete")

    for page in pages:
        require(type(page["audits"]) is list)
        for audit in page["audits"]:
            ticket = _id(audit["ticket_id"])
            at = _at(audit["created_at"])
            audit_id = _id(audit["id"])
            require(type(audit["events"]) is list and audit["events"])
            for event in audit["events"]:
                uid = "audit-" + audit_id + "-" + _id(event["id"])
                yield Event(uid, ticket, at, _kind(event))
