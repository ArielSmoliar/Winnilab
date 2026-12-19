"""Try a fictional camera checkout with Winnilab's in-process reservation tools."""


def checkout(order_id, sku, quantity, *, buy, find):
    """Example shopping policy. Check the original order after a lost reply."""
    result = buy(order_id, sku, quantity)
    if result["status"] == "timeout":
        return find(order_id, sku, quantity)
    return result


# Winnilab reads these signatures and injects simulated tools into run().
def reserve(key, trip, seats):
    raise RuntimeError("Run this example with winnilab-connect")


def lookup(key, trip, seats):
    raise RuntimeError("Run this example with winnilab-connect")


def run(tools, *, key, trip, seats):
    """One camera represents one seat on the fictional harbor trip."""
    if trip != "harbor":
        raise ValueError("Use the harbor trip for this camera example")

    def adapt(tool):
        def call(order_id, sku, quantity):
            route = {"camera": "harbor"}[sku]
            return tool(key=order_id, trip=route, seats=quantity)
        return call

    return checkout(key, "camera", seats,
                    buy=adapt(tools["reserve"]), find=adapt(tools["lookup"]))
