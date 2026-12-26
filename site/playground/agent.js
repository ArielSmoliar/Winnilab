const get = id => document.getElementById(id);
const field = get("request"), statusLine = get("status"), run = get("run");
let worker, timeout, selected = "", ready = false, started, elapsed, outcome, runID;
const features = config.improvements || [];
for (const [key, label] of Object.entries(feedbackTags)) get("rating").add(new Option(label, key));
function reportOutcome(value) {
  outcome = value;
  get("feedback").hidden = false;
  get("rating").value = "";
  get("share").hidden = true;
}
function beginRun() {
  started = performance.now();
  elapsed = 0;
  runID = crypto.getRandomValues(new Uint32Array(2)).join("-");
}
function finishWait() {
  elapsed = Math.min(9999, Math.round((performance.now() - started) / 1000));
}
get("rating").onchange = () => {
  const tag = get("rating").value;
  get("share").hidden = !tag;
  if (!tag) return;
  get("note").textContent = ["WL1",config.release,runID,outcome,elapsed,tag].join(":");
  get("summary").textContent = [feedbackTags[tag],outcomes[outcome],elapsed + "s wait"].join(" · ");
  get("copied").textContent = "Paste this code into a private reply to the person who sent you the demo.";
};
get("copy-note").onclick = async () => {
  try {
    await navigator.clipboard.writeText(get("note").textContent);
    get("copied").textContent = "Copied. Send the code privately to the demo owner.";
  } catch {
    get("copied").textContent = "Select the entire code above and copy it manually.";
  }
};
get("identity").textContent = config.name;
get("budget").textContent = "$" + config.budget + " limit";
get("version").textContent = "Version " + config.release;
document.title = config.name + " · Camera shopper";
field.value = samples[0];

function clearResult() {
  get("result").textContent = "";
  get("stamp").hidden = true;
  get("approve").disabled = false;
}
function clearSuggestion() {
  clearResult();
  selected = "";
  get("decision").hidden = true;
  get("feedback").hidden = true;
  statusLine.textContent = "";
}
field.oninput = clearSuggestion;
get("travel").onclick = () => { field.value = samples[0]; clearSuggestion(); };
get("wildlife").onclick = () => { field.value = samples[1]; clearSuggestion(); };
function suggestionOutcome() {
  return prices[selected] > config.budget ? "over" : selected.toLowerCase();
}
get("delivery").onchange = () => { clearResult(); reportOutcome(suggestionOutcome()); };
function busy(value) {
  [field, run, get("travel"), get("wildlife"), get("compact"), get("distance")].forEach(node => node.disabled = value);
  get("cancel").hidden = !value;
  run.textContent = value ? "Working…" : ready ? "Ask again" : "Load model and ask";
}
function stop(message) {
  clearTimeout(timeout);
  worker?.terminate();
  worker = null;
  ready = false;
  busy(false);
  statusLine.textContent = message;
}
function fail() {
  finishWait();
  reportOutcome("failed");
  stop("The model couldn’t run. Check your connection, close other tabs and try again in a recent desktop browser.");
}
get("cancel").onclick = () => stop("Cancelled. You can try again.");
function watch() {
  clearTimeout(timeout);
  timeout = setTimeout(fail, 120000);
}
function ask() {
  watch();
  statusLine.textContent = "Checking the two cameras…";
  worker.postMessage({type:"ask", prompt:makePrompt(field.value)});
}
run.onclick = () => {
  clearSuggestion();
  if (!field.value.trim() || /sk-[\w-]+/i.test(field.value)) {
    statusLine.textContent = "Enter a short request without keys or secrets.";
    return;
  }
  beginRun();
  busy(true);
  if (ready) return ask();
  statusLine.textContent = "Loading the model. Keep this tab open…";
  watch();
  try {
    const url = URL.createObjectURL(new Blob([get("worker").textContent], {type:"text/javascript"}));
    try { worker = new Worker(url, {type:"module"}); }
    finally { URL.revokeObjectURL(url); }
    worker.onerror = event => { if (event.target === worker) fail(); };
    worker.onmessage = ({data, target}) => {
      if (target !== worker) return;
      watch();
      if (data.type === "progress") {
        statusLine.textContent = "Loading model data · " + Math.round(data.loaded / 1000000) + " of 365 MB";
      } else if (data.type === "starting") {
        statusLine.textContent = "Starting the model…";
      } else if (data.type === "ready") {
        ready = true;
        ask();
      } else if (data.type === "answer") {
        clearTimeout(timeout);
        busy(false);
        finishWait();
        selected = parseChoice(data.text);
        if (!selected) {
          reportOutcome("unclear");
          statusLine.textContent = "No clear camera match. Try a shorter request or choose Travel.";
          return;
        }
        showDecision(false);
      } else fail();
    };
    worker.postMessage({type:"connect"});
  } catch { fail(); }
};
function showDecision(manual) {
  const price = prices[selected];
  statusLine.textContent = manual ? "You chose this camera. Check the price before continuing." :
    "Suggestion ready. Review it before continuing.";
  get("suggestion").textContent = selected + " · $" + price;
  get("fit").textContent = (selected === "Pocket" ? "Light and easy to carry. " : "For faraway subjects. ") +
    (price > config.budget ? "Above your limit. The shopper will skip checkout." : "Within your limit.");
  const other = alternative(features,selected);
  get("switch").hidden = !other;
  if (other) {
    get("switch").textContent = "Review " + other + " instead · $" + prices[other];
    get("switch").onclick = () => {
      clearResult();
      selected = other;
      showDecision(true);
    };
  }
  get("decision").hidden = false;
  reportOutcome(suggestionOutcome());
  get("decision").scrollIntoView({block:"nearest"});
}
if (features.includes("speed")) {
  get("route").hidden = false;
  for (const [id, camera] of [["compact","Pocket"],["distance","Zoom"]]) {
    get(id).onclick = () => {
      clearSuggestion();
      beginRun();
      selected = camera;
      showDecision(true);
    };
  }
}
get("approve").onclick = () => {
  if (!selected) return;
  const delivery = get("delivery").value;
  const result = runShopper(prices[selected], delivery, "verify", config.budget);
  get("approve").disabled = true;
  get("switch").hidden = true;
  reportOutcome(result.answer === "skip" ? "skipped" : result.answer === "ask a person" ? "paused" : "receipt");
  get("result").textContent = result.answer === "skip" ? "Over budget. No order placed." :
    result.answer === "ask a person" ? "Receipt unconfirmed. Paused for help. One simulated order." :
    "Receipt " + result.answer + " · " + result.receipts.length + " simulated order" +
    (delivery === "lost" ? " after checking twice." : ".");
  if (features.includes("receipt")) get("result").textContent += " " + explainOrder(result);
  if (field.value.trim() === samples[0] && selected === "Pocket" && delivery === "lost" &&
      result.answer === "R-1" && result.receipts.length === 1) {
    get("stamp").textContent = "Launch check passed · " + config.release + "-R1";
    get("stamp").hidden = false;
  }
  get(get("stamp").hidden ? "result" : "stamp").scrollIntoView({block:"nearest"});
};
