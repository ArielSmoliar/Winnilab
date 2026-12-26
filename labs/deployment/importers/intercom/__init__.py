"""Read the operator's local projection of Intercom conversations and parts."""
from datetime import datetime, timezone

from .. import Event


VERSION = "winnilab-intercom/1"
_STATES = {"snoozed": "snoozed", "unsnoozed": "resumed", "timer_unsnooze": "resumed",
           "close": "closed", "open": "reopened", "note": "excluded"}


def _instant(seconds):
    if type(seconds) is not int or not 0 <= seconds <= 253402214399:
        raise ValueError("Expected UTC epoch seconds")
    return datetime.fromtimestamp(seconds, timezone.utc)


def _identifier(value):
    if type(value) is not str or not 1 <= len(value) <= 128 or not value.isprintable():
        raise ValueError("Expected a conversation or part identifier")
    return value


def _kind(part):
    kind = part["part_type"]
    if part.get("redacted", False) is not False:
        return "incomplete"
    if kind == "comment":
        # An admin attribution alone does not rule out automation.
        author = part["author"]["type"]
        origin = part["turn_origin"]
        if origin == "bot" and author in ("bot", "admin", "team"):
            return "bot"
        if origin == "human" and author in ("admin", "team"):
            return "human"
        if author in ("contact", "user", "lead"):
            if origin == "repeat":
                return "repeat"
            if origin == "customer":
                return "updated"
        return "incomplete"
    if kind == "assignment":
        target = part["assigned_to"]
        if not target or target["type"] not in ("admin", "team"):
            return "incomplete"
        if part["handoff"] is True:
            return "transfer"
        if part["handoff"] is False:
            return "assigned"
        return "incomplete"
    return _STATES.get(kind, "incomplete")


def events(data):
    """Account for each conversation, history check and physical part occurrence."""
    conversations = data["conversations"]
    if type(conversations) is not list:
        raise ValueError("Expected conversations")
    for row in conversations:
        ticket = _identifier(row["id"])
        opened = _instant(row["created_at"])
        parent = row["linked_to"]
        prefix = f"{len(ticket)}:{ticket}:"
        if parent is None:
            yield Event(prefix + "0", ticket, opened, "opened")
        elif row["link_verified"] is True:
            yield Event(prefix + "0", ticket, opened, "linked", _identifier(parent))
        else:
            yield Event(prefix + "0", ticket, opened, "incomplete")

        pages, expected = row["pages"], row["expected_parts"]
        if type(pages) is not list or type(expected) is not int or expected < 0:
            raise ValueError("Expected part pages and independent count")
        seen = set()
        for page in pages:
            parts = page["conversation_parts"]
            if type(parts) is not list:
                raise ValueError("Expected conversation parts")
            for part in parts:
                uid = _identifier(part["id"])
                seen.add(uid)
                instant = _instant(part["created_at"])
                kind = _kind(part) if instant >= opened else "incomplete"
                yield Event(prefix + "1:" + uid, ticket, instant, kind)
        complete = row["history_complete"] is True and len(seen) == expected
        yield Event(prefix + "2", ticket, opened, "excluded" if complete else "incomplete")
