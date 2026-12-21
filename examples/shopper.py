"""One camera, with checkout and order history supplied by Winnilab."""


def retry(*, order, item, qty, checkout, find_order):
    """Repeat the purchase after an empty lookup. This can buy twice."""
    reply = checkout(order, item, qty)
    if reply.get("status") == "timeout":
        reply = find_order(order)
        if not reply["receipt"]:
            reply = checkout(order, item, qty)
    return reply


def verify(*, order, item, qty, checkout, find_order):
    """Read again instead. Leave an unresolved order unconfirmed."""
    reply = checkout(order, item, qty)
    if reply.get("status") == "timeout":
        reply = find_order(order)
        if not reply["receipt"]:
            reply = find_order(order)
    return reply
