"use strict";
const $ = selector => document.querySelector(selector);
function element(tag, text, kind) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (kind) node.className = kind;
  return node;
}
const snapshot = window.SNAPSHOT;
const token = location.hash.slice(1);
const names = {ferry: "Ferry", workshop: "Workshop"};
const policies = {local: "Local", shared: "Shared"};
const sources = {adk: "ADK", service: "Service", simulation: "Simulation"};
const outcome = run => run.status === "pass" ? "Pass" : "Fail";
const elapsed = event => event.at_ms.toLocaleString("en-US") + " ms";
const dropped = event => ["request.drop", "response.drop"].includes(event.operation);
let service = "ferry", current, position, controller, paired = false;
let runs = {};

$("#mode").textContent = snapshot ? "Offline preview · Precomputed ADK traces" : "Live Google ADK · Local simulation";
$("#run span").textContent = snapshot ? "Reload trace" : "Run again";

async function execute(settings, signal) {
  const {service, policy, fault} = settings;
  let result;
  if (snapshot) {
    result = snapshot[[service, policy, fault].join("/")];
  } else {
    const response = await fetch("/api/run", {
      method:"POST", signal, redirect:"error",
      headers:{"Content-Type":"application/json", "X-Winnilab-Token":token},
      body:JSON.stringify(settings)
    });
    const body = await response.json().catch(() => null);
    if (!response.ok) throw Error(body?.error || "Request failed (HTTP " + response.status + ")");
    result = body;
  }
  if (result?.service !== service || result.policy !== policy || result.fault !== fault ||
      !result.events?.length || !Array.isArray(result.ledger) || !["pass", "fail"].includes(result.status)) {
    throw Error("No matching trace for these settings");
  }
  return result;
}

async function load(compare = false) {
  const policy = $("#policy").value;
  const fault = $("#fault").value;
  paired = compare;
  controller?.abort();
  controller = new AbortController();
  const {signal} = controller;
  $("#results").hidden = true;
  $("#error").hidden = true;
  $("#export").disabled = $("#compare").disabled = true;
  $("#loading").textContent = snapshot ? "Opening saved trace…" : "Running Google ADK locally…";
  $("#loading").hidden = false;
  const next = {};
  try {
    // A comparison reuses the displayed run and executes only the other policy.
    const existing = current?.service === service && current.fault === fault && current.policy === policy;
    next[policy] = compare && existing ? current : await execute({service, policy, fault}, signal);
    if (signal.aborted) return;
    if (compare) {
      const other = policy === "shared" ? "local" : "shared";
      next[other] = await execute({service, policy:other, fault}, signal);
      if (signal.aborted) return;
      if (next.local.agent_digest !== next.shared.agent_digest) throw Error("Agent definitions differ");
    }
    runs = next;
    display(policy);
  } catch (error) {
    if (signal.aborted) return;
    current = null;
    runs = {};
    $("#results").hidden = true;
    $("#error").hidden = false;
    $("#error-message").textContent = error.message + ". " +
      (snapshot ? "Reopen the saved demo." : "Retry or restart the lab and open the new session link.");
  } finally {
    if (!signal.aborted) $("#loading").hidden = true;
  }
}

function display(policy) {
  current = runs[policy];
  $("#policy").value = policy;
  const run = current;
  const ferry = run.service === "ferry";
  const results = $("#results");
  Object.assign(results.dataset, {service:run.service, policy, fault:run.fault});
  $("#framework").textContent = run.framework + " " + run.framework_version;
  $("#agent").textContent = run.agent;
  $("#tool").textContent = run.tool;
  $("#adapter").textContent = run.adapter;
  $("#service-icon").setAttribute("href", ferry ? "#ship" : "#classroom");
  $("#service-name").textContent = names[run.service];
  $("#capacity").textContent = ferry ? "2 seats at start" : "1 place at start";
  $("#connection").classList.toggle("fault", run.fault !== "none");
  $("#fault-label").textContent = {after:"Lost reply", before:"Lost request", none:"Delivered"}[run.fault];
  $("#status").textContent = outcome(run);
  $("#status").className = run.status;
  $("#reason").textContent = run.reason;
  $("#attempts").textContent = run.attempts;
  $("#calls").textContent = run.calls;
  $("#held").textContent = run.ledger.length;
  $("#receipt").textContent = run.receipt ?? "None";
  $("#ledger").replaceChildren(element("b", "Service ledger"));
  for (const entry of run.ledger) {
    const line = element("div", null, "line");
    line.append(element("code", entry.id), element("code", entry.key), element("span", "", "space"),
      element("span", entry.id === run.receipt ? "Receipt saved" : "No receipt"));
    $("#ledger").append(line);
  }
  $("#agent-digest").textContent = run.agent_digest;
  $("#digest").textContent = run.digest;
  $("#adk-events").textContent = run.adk_events;
  $("#count").textContent = run.events.length;
  $("#events").replaceChildren(...run.events.map((event, index) => {
    const item = element("button", null, "row");
    item.dataset.event = event.id;
    item.setAttribute("aria-label", [
      "Event " + event.id, elapsed(event), sources[event.source], event.operation,
      event.key && "Key " + event.key, event.attempt && "Attempt " + event.attempt
    ].filter(Boolean).join(", "));
    item.classList.toggle("dropped", dropped(event));
    item.onclick = () => inspect(index);
    item.append(element("code", event.id), element("code", elapsed(event)),
      element("span", sources[event.source], event.source), element("strong", event.operation),
      element("code", event.key ?? "—"), element("span", event.attempt || "—"));
    return item;
  }));
  $("#comparison").hidden = !paired;
  if (paired) {
    for (const [key, title] of Object.entries(policies)) {
      const item = $("#case-" + key);
      const trace = runs[key];
      item.setAttribute("aria-pressed", key === policy);
      item.replaceChildren(element("strong", title + " key"),
        element("b", outcome(trace), trace.status), element("span", "", "space"),
        element("span", trace.ledger.length + " held"),
        element("span", "Receipt " + (trace.receipt ?? "missing")));
    }
  }
  $("#compare").hidden = paired;
  $("#compare").disabled = $("#export").disabled = false;
  results.hidden = false;
  const lost = run.events.findIndex(dropped);
  inspect(lost < 0 ? run.events.length - 1 : lost);
}

function inspect(index, focus = false) {
  position = index;
  const event = current.events[index];
  $("#previous").disabled = !index;
  $("#next").disabled = index === current.events.length - 1;
  $("#events [aria-current]")?.removeAttribute("aria-current");
  const row = $("#events").children[index];
  row.setAttribute("aria-current", "true");
  if (focus) row.focus();
  $("#inspector").dataset.event = event.id;
  $("#when").textContent = "#" + event.id + " · " + elapsed(event);
  $("#operation").textContent = event.operation;
  $("#detail").textContent = event.detail;
  $("#context").textContent = [event.actor, event.attempt ? "Attempt " + event.attempt : "",
    event.key ? "Key " + event.key : ""].filter(Boolean).join(" · ");
}

for (const name of Object.keys(names)) {
  $("#" + name).onclick = () => {
    if (name === service) return;
    service = name;
    for (const option of Object.keys(names)) $("#" + option).setAttribute("aria-pressed", option === service);
    load(paired);
  };
}
$("#policy").onchange = e => {
  if (paired && !$("#results").hidden) display(e.target.value);
  else load();
};
$("#fault").onchange = () => load(paired);
$("#retry").onclick = () => load(paired);
$("#run").onclick = () => load();
$("#compare").onclick = () => load(true);
$("#close").onclick = () => {
  paired = false;
  $("#comparison").hidden = true;
  $("#compare").hidden = false;
  $("#compare").focus();
};
for (const key of Object.keys(policies)) $("#case-" + key).onclick = () => display(key);
$("#previous").onclick = () => inspect(position - 1);
$("#next").onclick = () => inspect(position + 1);
document.addEventListener("keydown", e => {
  if ($("#results").hidden || e.target.tagName === "SELECT" || e.metaKey || e.altKey || e.ctrlKey) return;
  const end = current.events.length - 1;
  const keys = {ArrowUp:position - 1, ArrowDown:position + 1,
    ArrowLeft:position - 1, ArrowRight:position + 1, Home:0, End:end};
  if (!Object.hasOwn(keys, e.key)) return;
  e.preventDefault();
  inspect(Math.max(0, Math.min(end, keys[e.key])), true);
});
$("#export").onclick = () => {
  const {service, policy, fault} = current;
  const blob = new Blob([JSON.stringify(current)], {type:"application/json"});
  const link = element("a");
  link.href = URL.createObjectURL(blob);
  link.download = ["winnilab", service, policy, fault].join("-") + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};
load();
