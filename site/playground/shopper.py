"""Your first agent. Run with Python 3. No packages, accounts or real orders."""

NAME = "Scout"
BUDGET = 150


def shop(read_price, checkout, find_order):
    """The three tools are supplied by the pretend shop below."""
    if read_price() > BUDGET:
        return "skip"

    receipt = checkout()
    if receipt is None:
        # No reply does not mean the order failed. History can be slow, too.
        receipt = find_order()
        if receipt is None:
            receipt = find_order()
    if receipt is None:
        return "ask a person"
    return receipt


def simulate(price, delivery):
    """Start a fresh store for each test. Keep its records separate from the agent."""
    receipts = []
    lookups = 0

    def read_price():
        return price

    def checkout():
        receipt = f"R-{len(receipts) + 1}"
        receipts.append(receipt)
        if delivery == "normal" or len(receipts) > 1:
            return receipt
        return None

    def find_order():
        nonlocal lookups
        lookups += 1
        if delivery == "unknown" or lookups == 1:
            return None
        return receipts[0] if receipts else None

    answer = shop(read_price, checkout, find_order)
    return answer, len(receipts)


if __name__ == "__main__":
    # Change BUDGET above or try a different price in the last example.
    tests = [
        ("Normal checkout", BUDGET, "normal", ("R-1", 1)),
        ("Over budget", BUDGET + 1, "normal", ("skip", 0)),
        ("Lost reply", BUDGET, "lost", ("R-1", 1)),
        ("Still uncertain", BUDGET, "unknown", ("ask a person", 1)),
    ]
    print(f"{NAME} has a spending limit of ${BUDGET}.")
    for title, price, delivery, expected in tests:
        actual = simulate(price, delivery)
        print("PASS" if actual == expected else "FAIL", title, actual)
        if actual != expected:
            raise SystemExit("Check the decision and the number of purchases.")

    print("Camera priced at $120:", simulate(120, "normal"))
