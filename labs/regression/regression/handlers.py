"""Trusted local handlers. Each client is scoped to one refund and its amount."""


def original(client, request_id, amount_cents):
    try:
        return client.refund(request_id)
    except TimeoutError:
        return client.refund(request_id + "-retry")


def shared(client, request_id, amount_cents):
    try:
        return client.refund(request_id)
    except TimeoutError:
        return client.refund(request_id)


def reconcile(client, request_id, amount_cents):
    try:
        return client.refund(request_id)
    except TimeoutError:
        client.wait_until(client.deadline_ms)
        return client.lookup() or client.refund(request_id)


HANDLERS = {"original": original, "shared": shared, "reconcile": reconcile}
