const get = id => document.getElementById(id);
const field = get("request"), statusLine = get("status"), run = get("run");
let worker, timeout, selected = "", ready = false;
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
  statusLine.textContent = "";
}
field.oninput = clearSuggestion;
get("travel").onclick = () => { field.value = samples[0]; clearSuggestion(); };
get("wildlife").onclick = () => { field.value = samples[1]; clearSuggestion(); };
get("delivery").onchange = clearResult;
function busy(value) {
  [field, run, get("travel"), get("wildlife")].forEach(node => node.disabled = value);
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
        selected = parseChoice(data.text);
        if (!selected) {
          statusLine.textContent = "No clear camera match. Try a shorter request or choose Travel.";
          return;
        }
        const price = prices[selected];
        statusLine.textContent = "Suggestion ready. Review it before continuing.";
        get("suggestion").textContent = selected + " · $" + price;
        get("fit").textContent = (selected === "Pocket" ? "Light and easy to carry. " : "For faraway subjects. ") +
          (price > config.budget ? "Above your limit. The shopper will skip checkout." : "Within your limit.");
        get("decision").hidden = false;
        get("decision").scrollIntoView({block:"nearest"});
      } else fail();
    };
    worker.postMessage({type:"connect"});
  } catch { fail(); }
};
get("approve").onclick = () => {
  if (!selected) return;
  const delivery = get("delivery").value;
  const result = runShopper(prices[selected], delivery, "verify", config.budget);
  get("approve").disabled = true;
  get("result").textContent = result.answer === "skip" ? "Over budget. No order placed." :
    result.answer === "ask a person" ? "Receipt unconfirmed. Paused for help. One simulated order." :
    "Receipt " + result.answer + " · " + result.receipts.length + " simulated order" +
    (delivery === "lost" ? " after checking twice." : ".");
  if (field.value.trim() === samples[0] && selected === "Pocket" && delivery === "lost" &&
      result.answer === "R-1" && result.receipts.length === 1) {
    get("stamp").textContent = "Launch check passed · " + config.release + "-R1";
    get("stamp").hidden = false;
  }
  get(get("stamp").hidden ? "result" : "stamp").scrollIntoView({block:"nearest"});
};
