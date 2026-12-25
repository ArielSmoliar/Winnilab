// Used by both the exported app and the monitoring guide.
const feedbackTags = {
  good: "Helpful", match: "Wrong camera", price: "Too expensive",
  receipt: "Unclear checkout", speed: "Too slow or failed"
};
const outcomes = {
  pocket:"Pocket suggested", zoom:"Zoom suggested", over:"Above budget",
  unclear:"No clear match", failed:"Model unavailable",
  receipt:"One receipt", paused:"Paused for help", skipped:"Skipped purchase"
};
function alternative(features, camera) {
  if (features.includes("match")) return camera === "Pocket" ? "Zoom" : "Pocket";
  if (features.includes("price") && camera === "Zoom") return "Pocket";
  return "";
}
function explainOrder(result) {
  if (result.answer === "skip") return "The price exceeded the limit. No checkout was attempted.";
  if (result.answer === "ask a person") return "Two checks found nothing. Ask the store to confirm before you try again.";
  return result.events.length > 2 ? "The first reply disappeared. Checking history again found the original receipt without buying twice." :
    "The store confirmed your order right away. No further action is needed.";
}
