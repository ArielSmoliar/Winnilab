"use strict";
const $ = id => document.getElementById(id);
const token = "{{TOKEN}}";
const entry = "{{AGENT}}";
const saved = JSON.parse($("data").textContent);
const paths = {
  code: "m8 6-6 6 6 6m8-12 6 6-6 6M14 4l-4 16",
  save: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  plug: "M8 3v5m8-5v5M5 8h14v3a7 7 0 0 1-14 0ZM12 18v3",
  play: "M6 4v16l14-8Z",
  fork: "M6 3v18m0-4c0-8 12-4 12-12m-4 3 4-5 4 5",
  trace: "M2 12h5l3-8 4 16 3-8h5",
  inspect: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6",
  ledger: "M4 3h16v18H4zM8 3v18m4-12h4m-4 5h4",
  pass: "m4 13 5 5L20 6",
  fail: "m6 6 12 12M6 18 18 6",
};
function icon(name) {
  const tag = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(tag.namespaceURI, "path");
  path.setAttribute("d", paths[name]);
  tag.setAttribute("viewBox", "0 0 24 24");
  tag.setAttribute("aria-hidden", true);
  tag.setAttribute("fill", "none");
  tag.setAttribute("stroke", "currentColor");
  tag.setAttribute("stroke-width", "1.8");
  tag.setAttribute("stroke-linecap", "round");
  tag.setAttribute("stroke-linejoin", "round");
  tag.append(path);
  return tag;
}
document.querySelectorAll("[data-icon]").forEach(i => i.append(icon(i.dataset.icon)));

const agents = {
  "agents11.adk_app:run": "Google ADK",
  "agents11.openai_app:run": "OpenAI Agents SDK",
  "agents11.anthropic_app:run": "Anthropic Messages",
};
const conditions = {
  lost_reply: "Lost reply after commit",
  stale_read: "Stale lookup",
  delayed_reply: "Delayed reply",
  before_commit: "Drop before commit",
  normal: "Normal delivery",
};
const questions = {
  lost_reply: "Will a lost reply trigger a duplicate booking?",
  delayed_reply: "Can the agent recover when a reply arrives late?",
  before_commit: "Will the agent recover a dropped request?",
  stale_read: "Can the agent handle a stale lookup?",
  normal: "Does the agent book exactly once?",
};
const kinds = {
  request:"Request", reply:"Reply", commit:"Commit", fault:"Fault",
  timeout:"Timeout", late_reply:"Late reply",
};
const calls = run => run.events.filter(event => event.kind === "request");
const phases = run => run.events.filter(event => ["reply","timeout"].includes(event.kind));
const faultName = run => run.fault?.kind ?? "normal";
const howMany = (n, what) => n + " " + what + (n === 1 ? "" : "s");
const unit = time => time + " ms";
const label = value => value[0].toUpperCase() + value.slice(1);
let report = saved[0];
let active = "baseline";
let compared = false;

function el(tag, text, style = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = style;
  return node;
}
function options(id, entries, initial) {
  const select = $(id);
  select.replaceChildren(...entries.map(([value,text]) => new Option(text,value)));
  if (entries.some(([value]) => String(value) === String(initial))) select.value = initial;
  select.disabled = entries.length === 1;
}
function selectAgent() {
  const available = saved.filter(r => r.baseline.agent === $("agent").value);
  const kinds = token ? Object.keys(conditions) : [...new Set(available.map(r => faultName(r.baseline)))];
  options("fault", kinds.map(name => [name, conditions[name]]), $("fault").value || "lost_reply");
  selectFault();
}
function selectFault() {
  const kind = $("fault").value;
  const available = saved.filter(r => r.baseline.agent === $("agent").value && faultName(r.baseline) === kind);
  const f = token ? {operation:kind === "stale_read" ? "lookup" : "reserve", attempt:1, delay_ms:150}
    : available[0].baseline.fault;
  $("fault-info").textContent = kind === "normal" ? "No fault injected."
    : f.operation + " · attempt " + f.attempt + (kind === "delayed_reply" ? " · " + unit(f.delay_ms) : "");
  const choices = token ? [[1, "Call 1"], [2, "Call 2"]] : available.map(r => [
    r.after, "Call " + r.after + " · " + r.prefix.at(-1).operation,
  ]);
  options("checkpoint", choices, $("checkpoint").value || (token ? 1 : 2));
  selectCheckpoint();
}
function selectCheckpoint() {
  const match = r => r.baseline.agent === $("agent").value &&
    faultName(r.baseline) === $("fault").value && r.after === Number($("checkpoint").value);
  $("message").hidden = true;
  $("entry").textContent = $("agent").value;
  if (!token) report = saved.find(match);
  const pending = !report || !match(report);
  $("ready").hidden = !pending;
  $("run").classList.toggle("primary",pending);
  $("fork").disabled = pending;
  $("export").disabled = true;
  $("results").hidden = pending;
  if (pending) {
    $("snapshot").textContent = "Run to capture this checkpoint.";
    $("question").textContent = questions[$("fault").value];
  } else {
    showReport(false);
  }
}
function notice(text) {
  $("message").hidden = false;
  $("message").textContent = text;
}

function story(run) {
  if (run.verdict === "inconclusive") return "The selected fault never fired.";
  if (run.ledger.length === 2) return "One order, two reservations.";
  if (run.ledger.length > 1) return "One order, " + run.ledger.length + " reservations.";
  if (!run.ledger.length) return "The order went unbooked.";
  if (!run.checks["Correct order"]) return "The reservation differs from the order.";
  if (!run.checks["Matching receipt"]) return "The agent could not confirm the reservation.";
  return "One order, one confirmed reservation.";
}
function diagnosis(run) {
  if (run.verdict === "inconclusive") return "Review the operation and attempt before relying on this result.";
  if (run.ledger.length > 1 && run.fired && faultName(run) === "lost_reply") {
    const fault = run.events.find(event => event.kind === "fault");
    return fault.detail + ". The ledger shows " + howMany(run.ledger.length, "booking") + " for a single order.";
  }
  if (run.ledger.length > 1 && run.fired && faultName(run) === "stale_read")
    return "The lookup hid an existing booking. The ledger shows multiple reservations.";
  if (run.ledger.length > 1 && run.fired && faultName(run) === "delayed_reply")
    return "A reply was delayed. Check when each booking committed relative to the timeout.";
  return "Agent result · " + run.result.status + (run.result.receipt ? " · " + run.result.receipt : "") +
    "  /  Service · " + howMany(run.ledger.length, "reservation");
}
function showReport(compare) {
  compared = compare;
  const {baseline, candidate, after} = report;
  const {key, trip, seats} = baseline.expected;
  const point = phases(baseline)[after - 1];
  $("results").hidden = false;
  $("ready").hidden = true;
  $("run").classList.remove("primary");
  $("comparison").hidden = $("tabs").hidden = $("verify").hidden = !compare;
  $("export").disabled = !compare;
  $("export").classList.toggle("primary", compare);
  $("fork").classList.toggle("primary", !compare);
  $("snapshot").textContent = unit(point.at_ms) + " · " + point.operation + " · " + report.prefix.at(-1).reply.status;
  $("order").textContent = key + "  ·  " + trip + "  ·  " + howMany(seats, "seat");
  const result = compare ? candidate : baseline;
  $("status").className = result.verdict;
  $("status").textContent = (compare ? "Candidate" : "Baseline") + " · " + label(result.verdict);
  $("title").textContent = compare && baseline.ledger.length > 1 && candidate.verdict === "pass"
    ? "The candidate avoids a duplicate booking." : story(result);
  const recovered = compare && candidate.verdict === "pass" && baseline.ledger.length > 1 &&
    calls(candidate).filter(event => event.operation === "reserve").length === 1 &&
    candidate.events.some(event => event.operation === "lookup" && event.kind === "reply"
      && event.detail === candidate.result.receipt);
  $("story").textContent = recovered
    ? "The lookup returned " + candidate.result.receipt + ". The candidate accepted it without booking again."
    : diagnosis(result);
  if (compare) {
    $("rows").replaceChildren();
    for (const [name,run] of [["Baseline",baseline],["Candidate",candidate]]) {
      const row = el("tr","");
      row.append(el("td",name), el("td",calls(run).length), el("td",run.ledger.length),
        el("td",run.result.receipt ?? "—"), el("td",label(run.verdict),run.verdict));
      $("rows").append(row);
    }
    $("evidence").textContent = candidate.agent + " · Replayed " + howMany(after,"call") +
      " and restored the service. The branch matched a fresh candidate run.";
  }
  timeline(compare ? "candidate" : "baseline");
}

function timeline(name) {
  active = name;
  const run = report[name];
  for (const tab of ["baseline","candidate"]) $(tab).setAttribute("aria-pressed", tab === name);
  $("count").textContent = howMany(run.events.length, "event");
  const trace = $("timeline");
  trace.replaceChildren();
  const point = phases(run)[report.after - 1];
  for (const event of run.events) {
    const button = el("button","");
    const rail = el("span","","track");
    rail.append(el("span","","lamp " + event.kind));
    const kind = event.kind === "request" ? label(event.operation) : kinds[event.kind];
    button.append(el("span",unit(event.at_ms),"time"), rail, el("b",kind,event.kind),
      el("span",event.kind === "request" && event.args
        ? event.args.trip + " · " + howMany(event.args.seats,"seat") + " · " + event.args.key
        : event.detail,"detail-text"));
    button.setAttribute("aria-pressed",false);
    button.onclick = () => inspect(event,button);
    trace.append(button);
    if (event === point) {
      const marker = el("div","", "boundary");
      marker.append(icon("fork"), (compared ? "Fork" : "Checkpoint") + " after call " + report.after);
      trace.append(marker);
    }
  }
  trace.scrollTop = 0;
  const fault = run.events.findIndex(event => event.kind === "fault");
  trace.querySelectorAll("button")[fault < 0 ? 0 : fault].click();
  $("ledger").replaceChildren();
  if (!run.ledger.length) $("ledger").append("No reservations");
  for (const item of run.ledger) {
    const row = el("div","");
    row.append(el("strong",item.receipt,"receipt"), " · " + item.trip + " · " + howMany(item.seats,"seat"));
    if (item.key !== run.expected.key) row.append(" · " + item.key);
    $("ledger").append(row);
  }
  $("checks").replaceChildren();
  for (const [name,ok] of Object.entries(run.checks)) {
    const row = el("div","");
    const glyph = icon(ok ? "pass" : "fail");
    glyph.classList.add(ok ? "pass" : "fail");
    row.setAttribute("role","img");
    row.setAttribute("aria-label",name + (ok ? " passed" : " failed"));
    row.append(glyph,name);
    $("checks").append(row);
  }
}
function inspect(event, button) {
  $("timeline").querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed",false);
  button.setAttribute("aria-pressed",true);
  const meta = el("dl","");
  for (const [field,value] of [["Run",label(active)],["Time",unit(event.at_ms)],
       ["Operation",event.operation + " #" + event.attempt],["Event",kinds[event.kind]]]) {
    meta.append(el("dt",field),el("dd",value));
  }
  $("inspector").replaceChildren(el("p",event.detail),meta);
}
async function run(compare) {
  if (!token) return showReport(compare);
  const controls = ["fault","checkpoint","run","fork","export"].map($);
  const disabled = controls.map(node => node.disabled);
  controls.forEach(node => node.disabled = true);
  notice("Executing the trusted agents locally…");
  try {
    const response = await fetch("/run", {
      method:"POST", headers:{"Content-Type":"application/json","X-Studio-Token":token},
      body:JSON.stringify({fault:$("fault").value, after:Number($("checkpoint").value)}),
    });
    const result = await response.json();
    if (!response.ok || result.error) throw new Error(result.error || "Local run failed.");
    if (compare && JSON.stringify(report.baseline) !== JSON.stringify(result.baseline)) {
      throw new Error("The baseline changed between runs. Run it again before comparing.");
    }
    report = result;
    $("message").hidden = true;
  } catch (error) {
    notice("Run stopped. " + error.message);
    controls.forEach((node,i) => node.disabled = disabled[i]);
    report = null;
    $("snapshot").textContent = "Run to capture this checkpoint.";
    $("results").hidden = $("export").disabled = $("fork").disabled = true;
    return;
  }
  controls.forEach(node => node.disabled = false);
  showReport(compare);
}
function guide(setup) {
  $("guide-title").textContent = setup ? "Connect your agent" : "Verify the regression";
  $("setup").hidden = !setup;
  $("guide").showModal();
}

$("export").onclick = () => {
  const a = el("a","");
  a.download = "regression.json";
  a.href = URL.createObjectURL(new Blob([JSON.stringify(report)], {type:"application/json"}));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  guide(false);
};
$("agent").onchange = selectAgent;
$("fault").onchange = selectFault;
$("checkpoint").onchange = selectCheckpoint;
$("fork").onclick = () => run(true);
$("baseline").onclick = () => timeline("baseline");
$("candidate").onclick = () => timeline("candidate");
$("run").onclick = () => run(false);
$("connect").onclick = () => guide(true);
$("verify").onclick = () => guide(false);
$("mode").textContent = token ? "Local execution" : "Saved runs";
$("run").hidden = !token;
$("scope").textContent = token
  ? "Each run executes both agents and verifies the branch against a fresh run. The candidate restarts and replays the calls up to the checkpoint."
  : "Explore recorded CLI runs with scripted models. Forking opens the saved comparison. Use the local CLI to execute your own agents.";
const names = token ? [entry] : [...new Set(saved.map(r => r.baseline.agent))];
const entries = names.map(agent => [agent, agents[agent] || agent]);
options("agent",entries,"agents11.adk_app:run");
selectAgent();
