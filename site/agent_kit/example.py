"""Try four checkout policies with the same two supplied tools."""


def original(*, order, item, qty, checkout, find_order):
    reply = checkout(order, item, qty)
    if reply.get("status") == "timeout":
        reply = find_order(order)
        if not reply["receipt"]:
            reply = checkout(order, item, qty)
    return reply


def check_twice(*, order, item, qty, checkout, find_order):
    reply = checkout(order, item, qty)
    if reply.get("status") == "timeout":
        reply = find_order(order)
        if not reply["receipt"]:
            reply = find_order(order)
    return reply


def check_first(**tools):
    previous = tools["find_order"](tools["order"])
    return previous if previous["receipt"] else original(**tools)


def repaired(**tools):
    previous = tools["find_order"](tools["order"])
    return previous if previous["receipt"] else check_twice(**tools)
