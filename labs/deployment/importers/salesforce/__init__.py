"""Read a single operator-projected Service Cloud organization offline."""
from datetime import datetime
import re

from .. import Event

VERSION = "winnilab-salesforce/1"
OWNER_FIELDS = ("Owner", "OwnerId", "ownerAssignment", "ownerAccepted", "ownerEscalated")
STATUSES = ("New", "Working", "Waiting", "Closed")


def _alias(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("Invalid source alias")
    return value


def _time(value):
    if type(value) is not str or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
            r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:0[0-9]|1[0-4]):?[0-5][0-9])", value):
        raise ValueError("Missing or invalid event time")
    if value.endswith(("-0000", "-00:00")):
        raise ValueError("Unknown offset")
    return datetime.fromisoformat(value)


def _change(row, specialists):
    field = row["Field"]
    if not row["accessible"]:
        return "incomplete"
    if field in OWNER_FIELDS:
        # Salesforce can report both a display name and an ID for one change.
        if row["DataType"] == "Text":
            return "excluded"
        if row["DataType"] != "EntityId":
            return "incomplete"
        old, new = row["OldValue"], row["NewValue"]
        if old is None or new is None:
            return "incomplete"
        if _alias(old) == _alias(new):
            return "excluded"
        return "transfer" if old not in specialists and new in specialists else "assigned"
    if field == "Status":
        old, new = row["OldValue"], row["NewValue"]
        if old not in STATUSES or new not in STATUSES:
            return "incomplete"
        if old == new:
            return "excluded"
        if old == "Closed":
            return "reopened"
        if new == "Closed":
            return "closed"
        return "pending" if new == "Waiting" else "updated"
    # An updated parent leaves the problem boundary uncertain.
    return "incomplete" if field in ("Parent", "ParentId") else "excluded"


def events(data):
    """Yield one event per Case, CaseHistory or CaseMilestone record."""
    org = _alias(data["organization"])
    for key in ("specialist_queues", "cases", "history", "milestones"):
        if type(data[key]) is not list:
            raise ValueError("Expected source collection")
    specialists = {_alias(v) for v in data["specialist_queues"]}
    for row in data["cases"]:
        ticket, at = _alias(row["Id"]), _time(row["CreatedDate"])
        parent = row["ParentId"]
        if parent is None:
            kind = "opened"
        elif row["parent_organization"] == org and row["same_problem"] is True:
            kind, parent = "linked", _alias(parent)
        else:
            kind, parent = "incomplete", None
        yield Event("case-" + ticket, ticket, at, kind, parent)
    # A display-name companion is safe to drop only when the ID change
    # is present. Count an unpaired marker as a gap, even out of order.
    owner_changes = {(_alias(row["CaseId"]), _time(row["CreatedDate"]), row["Field"])
                     for row in data["history"] if row["Field"] in OWNER_FIELDS
                     and row["accessible"] is True and row["DataType"] == "EntityId"}
    for row in data["history"]:
        if type(row["accessible"]) is not bool:
            raise ValueError("Expected history visibility")
        ticket, at = _alias(row["CaseId"]), _time(row["CreatedDate"])
        kind = _change(row, specialists)
        if (row["Field"] in OWNER_FIELDS and row.get("DataType") == "Text"
                and (ticket, at, row["Field"]) not in owner_changes):
            kind = "incomplete"
        yield Event("history-" + _alias(row["Id"]), ticket, at, kind)
    for row in data["milestones"]:
        completed = row["CompletionDate"]
        if type(row["IsCompleted"]) is not bool:
            raise ValueError("Expected milestone status")
        if row["IsCompleted"] != (completed is not None):
            kind = "incomplete"
        else:
            kind = "milestone" if completed is not None else "excluded"
        at = _time(row["CreatedDate"] if completed is None else completed)
        yield Event("milestone-" + _alias(row["Id"]), _alias(row["CaseId"]), at, kind)
