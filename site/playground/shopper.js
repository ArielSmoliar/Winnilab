// Both the practice shop and Winnilab supply tools to the same decision.
function shopWithTools(price, budget, policy, checkout, findOrder) {
  if (price > budget) return "skip";
  let receipt = checkout();
  if (!receipt) receipt = findOrder();
  if (!receipt) {
    if (policy === "retry") receipt = checkout();
    if (policy === "guess") return "unverified";
    if (policy === "verify") receipt = findOrder();
  }
  return receipt || "ask a person";
}

// The shop owns the receipts. The agent can only see what its tools return.
function runShopper(price, delivery, policy, budget) {
  const receipts = [], events = [];
  let lookups = 0;
  function checkout() {
    const receipt = 'R-' + (receipts.length + 1);
    receipts.push(receipt);
    if (receipts.length === 1 && delivery !== "normal") {
      events.push("Order placed. No reply arrived.");
      return null;
    }
    events.push("The shop sent receipt " + receipt + ".");
    return receipt;
  }
  function findOrder() {
    lookups++;
    const found = lookups > 1 && delivery !== "unknown" ? receipts[0] : null;
    events.push(found ? "Order history now shows " + found + "." : "Order history looks empty.");
    return found;
  }
  events.push("Read the price of $" + price + ".");
  const answer = shopWithTools(price, budget, policy, checkout, findOrder);
  return {answer, receipts, events};
}
