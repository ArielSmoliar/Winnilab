"""Connect my_agent.py from Build your first agent to Winnilab's pretend shop."""
from my_agent import shop


def run(*, order, item, qty, checkout, find_order):
    def buy():
        return checkout(order, item, qty).get("receipt")

    def find():
        return find_order(order)["receipt"]

    answer = shop(lambda: 120, buy, find)
    return {"receipt": answer if answer not in ("skip", "ask a person") else None}
