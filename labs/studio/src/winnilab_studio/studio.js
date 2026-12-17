"use strict";
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
function el(tag, text, kind) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (kind) node.className = kind;
  return node;
}
const axes = {
  services:["ferry", "workshop"], faults:["none", "request", "reply", "late"],
  delays:[0, 50, 150, 350], ttls:[100, 150, 250, 500]
};
const services = {ferry:"Ferry", workshop:"Workshop"};
const faults = {none:"No fault", request:"Lost request", reply:"Lost reply", late:"Late request"};
const policies = {local:"Local", shared:"Shared", reconcile:"Reconcile"};
const descriptions = {local:"New retry key", shared:"Reuse the key", reconcile:"Check ledger, then reuse"};
const faultNotes = {
  none:"Control run. The first request returns before the timeout.",
  request:"The first request never arrives. Only the retry can create a reservation.",
  reply:"The first reservation survives the lost reply. Its key expires when its age reaches the lifetime.",
  late:"The first request arrives at 370 ms, even if the retry already succeeded."
};
const snapshot = window.SNAPSHOT;
const token = location.hash.slice(1);
const passed = r => r.status === "pass";
const verdict = r => passed(r) ? "Pass" : "Fail";
const identity = r => [r.service,r.fault,r.policy,r.delay,r.ttl].join("/");
const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
const total = config => Object.values(config).reduce((n, values) => n * values.length, 1);
let report, index, chosen, finding, pending, eventIndex;
const lookup = point => index.get(identity(point));

function configuration() {
  return Object.fromEntries(Object.entries(axes).map(([name, choices]) => {
    const inputs = all("#" + name + " input");
    return [name, choices.filter((_, i) => inputs[i].checked)];
  }));
}

function draft() {
  $("#import-note").hidden = true;
  pending?.abort();
  const n = total(configuration());
  $("#estimate").textContent = n ? n + " conditions × 3 architectures" : "Select at least one of each.";
  $("#run").disabled = !n;
  $("#results").hidden = $("#error").hidden = true;
  $("#find").disabled = $("#export").disabled = true;
  $("#subtitle").textContent = "Compare three architectures under identical conditions.";
  $("#dirty").hidden = false;
  $("#dirty").textContent = n ? "Setup changed. Run the sweep to refresh the results." :
    "Choose a workload, fault, retry delay and key lifetime.";
}

function setup() {
  $("#mode").textContent = snapshot ? "Offline preview · Precomputed runs" : "Local simulation";
  for (const [name, choices] of Object.entries(axes)) {
    for (const value of choices) {
      const input = el("input");
      input.type = "checkbox";
      input.name = name;
      input.value = value;
      input.defaultChecked = true;
      const label = el("label");
      label.append(input, el("span", services[value] ?? faults[value] ?? value));
      $("#" + name).append(label);
    }
  }
  $("#builder").onchange = draft;
  $("#builder").onsubmit = e => { e.preventDefault(); sweep(); };
  $("#reset").onclick = () => { HTMLFormElement.prototype.reset.call($("#builder")); draft(); };
  $("#retry").onclick = () => sweep();
  draft();
  sweep();
}

async function fetchReport(config, signal) {
  if (snapshot) {
    const runs = snapshot.runs.filter(r => config.services.includes(r.service) &&
      config.faults.includes(r.fault) && config.delays.includes(r.delay) && config.ttls.includes(r.ttl));
    return {config, runs, witnesses:snapshot.runs};
  }
  const response = await fetch("/api/sweep", {
    method:"POST", signal, redirect:"error",
    headers:{"X-Winnilab-Token":token, "Content-Type":"application/json"},
    body:JSON.stringify(config)
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw Error(body?.error || "Request failed (HTTP " + response.status + ")");
  return body;
}

async function sweep() {
  draft();
  const config = configuration();
  if (!total(config)) return;
  pending = new AbortController();
  const {signal} = pending;
  $("#run").disabled = true;
  $("#dirty").textContent = snapshot ? "Filtering saved runs…" : "Running experiments…";
  try {
    const result = await fetchReport(config, signal);
    if (signal.aborted) return;
    if (result?.runs?.length !== total(config) * 3) throw Error("Incomplete sweep");
    report = result;
    index = new Map([...result.runs,...(result.witnesses || [])].map(r => [identity(r), r]));
    finding = null;
    $("#minimum").hidden = true;
    $("#subtitle").textContent = plural(total(config), "matched condition") + " · " +
      result.runs.length + " runs · Virtual time";
    options("service", services, config.services);
    options("fault", faults, config.faults);
    options("policy", policies, Object.keys(policies));
    compare();
    $("#results").hidden = false;
    select(lookup({
      service:config.services[0], policy:"shared", fault:config.faults.includes("reply") ? "reply" : config.faults[0],
      delay:config.delays[0], ttl:config.ttls[0]
    }));
    $("#find").disabled = $("#export").disabled = false;
    return true;
  } catch (error) {
    if (signal.aborted) return;
    $("#results").hidden = true;
    $("#error-message").textContent = error.message + ". Retry or reopen the studio.";
    $("#error").hidden = false;
  } finally {
    if (!signal.aborted) {
      $("#dirty").hidden = true;
      $("#run").disabled = false;
    }
  }
}

function options(id, labels, choices) {
  const control = $("#" + id);
  control.replaceChildren(...choices.map(value => new Option(labels[value], value)));
  control.onchange = () => change({[id]:control.value});
}

function change(fields) {
  // Off-grid minima have matched policies, but another service may have no such case.
  const base = !inGrid(chosen) && !fields.policy ? {...finding.original,policy:chosen.policy} : chosen;
  const point = lookup({...base, ...fields});
  if (inGrid(point)) dismiss();
  select(point);
}

function compare() {
  const stats = {};
  $("#comparison").replaceChildren();
  for (const [policy, label] of Object.entries(policies)) {
    const runs = report.runs.filter(r => r.policy === policy);
    const mean = field => runs.reduce((sum, r) => sum + r[field], 0) / runs.length;
    const wins = runs.filter(passed).length;
    const calls = mean("calls"), time = mean("elapsed");
    stats[policy] = {wins,calls,time};
    const button = el("button", null, "architecture");
    button.dataset.policy = policy;
    button.setAttribute("aria-label", label + ", " + descriptions[policy] + ". " + wins +
      " of " + runs.length + " passed, " + (wins / runs.length * 100).toFixed(1) + "%. " +
      calls.toFixed(2) + " calls per run, mean time " + time.toFixed(1) + " ms.");
    const title = el("span");
    title.append(el("b", label), el("small", descriptions[policy]));
    const rate = el("span", null, "rate");
    const bar = el("progress");
    bar.max = runs.length;
    bar.value = wins;
    bar.setAttribute("aria-label", "Pass rate");
    rate.append(bar, el("b", (wins / runs.length * 100).toFixed(1) + "%"));
    button.append(title, rate, el("span", wins + " / " + runs.length),
      el("span", calls.toFixed(2)), el("span", time.toFixed(1) + " ms"));
    button.onclick = () => change({policy});
    $("#comparison").append(button);
  }
  const {shared, reconcile} = stats;
  const delta = (n, places) => (n > 0 ? "+" : "") + n.toFixed(places);
  $("#tradeoff").textContent = "Reconcile vs Shared   ·   " + delta(reconcile.wins - shared.wins,0) +
    " passes   ·   " + delta(reconcile.calls - shared.calls,2) + " calls/run   ·   " +
    delta(reconcile.time - shared.time,1) + " ms/run. Ledger lookups count as calls.";
}

function inGrid(run) {
  return report.config.delays.includes(run.delay) && report.config.ttls.includes(run.ttl);
}

function select(run) {
  $("#import-note").hidden = true;
  chosen = run;
  for (const field of ["service","fault","policy"]) $("#" + field).value = run[field];
  for (const button of all("#comparison button")) {
    button.setAttribute("aria-pressed", button.dataset.policy === run.policy);
  }
  drawMatrix();
  const outside = !inGrid(run);
  $("#selected").dataset.delay = run.delay;
  $("#selected").dataset.ttl = run.ttl;
  $("#coordinates").textContent = run.delay + " ms delay · " + run.ttl + " ms lifetime" +
    (outside ? " · Outside sweep" : "");
  $("#status").textContent = verdict(run);
  $("#status").className = run.status;
  $("#reason").textContent = run.reason;
  $("#cost").textContent = plural(run.calls,"call") + " · " + run.elapsed + " ms";
  $("#ledger").replaceChildren(el("b", "Service ledger"));
  for (const entry of run.ledger) {
    const row = el("div", null, "line");
    row.append(el("code",entry.id), el("code",entry.key),
      el("small",entry.id === run.receipt ? "Receipt saved" : "No receipt","push"));
    $("#ledger").append(row);
  }
  $("#receipt").textContent = run.receipt ?? "None";
  $("#peers").replaceChildren(...Object.entries(policies).map(([policy, name]) => {
    const peer = lookup({...run, policy});
    const button = el("button",null,"peer");
    button.append(el("strong",name),el("b",verdict(peer),peer.status),
      el("small",plural(peer.calls,"call") + " · " + peer.elapsed + " ms"));
    button.setAttribute("aria-pressed",run.policy === policy);
    button.onclick = () => {
      change({policy});
      $('#peers [aria-pressed="true"]').focus({preventScroll:true});
    };
    return button;
  }));
  if (finding) {
    $("#original").setAttribute("aria-pressed",run.digest === finding.original.digest);
    $("#reduced").setAttribute("aria-pressed",run.digest === finding.reduced.digest);
  }
  showTrace(run.events);
}

function drawMatrix() {
  const {delays, ttls} = report.config;
  const table = $("#matrix");
  table.replaceChildren();
  let wins = 0;
  for (const ttl of [...ttls].reverse()) {
    const row = table.insertRow();
    const header = el("th",ttl);
    header.scope = "row";
    row.append(header);
    for (const delay of delays) {
      const point = lookup({...chosen, delay, ttl});
      const good = passed(point);
      if (good) wins++;
      const cell = el("button",null,point.status);
      cell.append(el("b",good ? "✓" : "×"),el("span",verdict(point)));
      cell.dataset.delay = delay;
      cell.dataset.ttl = ttl;
      cell.setAttribute("aria-label",delay + " ms delay, " + ttl + " ms lifetime, " + verdict(point));
      cell.setAttribute("aria-pressed",delay === chosen.delay && ttl === chosen.ttl);
      cell.title = point.reason;
      cell.onclick = () => { dismiss(); select(point); $('#matrix [aria-pressed="true"]').focus({preventScroll:true}); };
      row.insertCell().append(cell);
    }
  }
  const footer = table.insertRow();
  footer.append(el("td"));
  for (const delay of delays) {
    const col = el("th",delay);
    col.scope = "col";
    footer.append(col);
  }
  const n = delays.length * ttls.length;
  $("#slice-count").textContent = wins + " pass · " + (n - wins) + " fail";
  $("#map-note").textContent = faultNotes[chosen.fault];
}

$("#matrix").onkeydown = e => {
  const n = report.config.delays.length;
  const buttons = all("#matrix button");
  const i = buttons.indexOf(e.target);
  const to = {ArrowUp:i-n, ArrowDown:i+n, ArrowLeft:i-1, ArrowRight:i+1, Home:0, End:buttons.length-1};
  if (Object.hasOwn(to,e.key)) {
    e.preventDefault();
    buttons[to[e.key]]?.click();
  }
};

function showTrace(events) {
  $("#count").textContent = events.length;
  $("#events").replaceChildren(...events.map((event, i) => {
    const row = el("button");
    row.dataset.event = event.id;
    row.append(el("code",event.at_ms + " ms"), el("strong",event.operation),el("code",event.key ?? "—"));
    row.onclick = () => inspect(i);
    return row;
  }));
  const pivotal = events.findIndex(e => ["cache.expired","lookup.hit","cache.hit","unavailable"].includes(e.operation));
  inspect(pivotal === -1 ? events.length - 1 : pivotal);
}

function inspect(i) {
  const list = $("#events");
  eventIndex = i;
  const event = chosen.events[i];
  list.querySelector("[aria-current]")?.removeAttribute("aria-current");
  const row = list.children[i];
  row.setAttribute("aria-current","true");
  if (row.offsetTop < list.scrollTop || row.offsetTop + row.offsetHeight > list.scrollTop + list.clientHeight) {
    list.scrollTop = row.offsetTop - list.clientHeight / 2;
  }
  $("#inspector").dataset.event = event.id;
  $("#operation").textContent = "#" + event.id + " " + event.operation;
  $("#actor").textContent = event.actor + " · " + event.at_ms + " ms";
  $("#detail").textContent = event.detail;
}
$("#events").onkeydown = e => {
  const rows = $("#events").children;
  const to = {ArrowUp:eventIndex-1,ArrowDown:eventIndex+1,ArrowLeft:eventIndex-1,ArrowRight:eventIndex+1,Home:0,End:rows.length-1};
  if (Object.hasOwn(to,e.key)) {
    e.preventDefault();
    const i = Math.max(0,Math.min(rows.length-1,to[e.key]));
    inspect(i);
    rows[i].focus();
  }
};

function dismiss() {
  finding = null;
  $("#minimum").hidden = true;
}
$("#close").onclick = () => {
  if (!inGrid(chosen)) select(lookup({...finding.original,policy:chosen.policy}));
  dismiss();
  $("#find").focus();
};
$("#original").onclick = () => select(finding.original);
$("#reduced").onclick = () => select(finding.reduced);

$("#find").onclick = () => {
  const order = ["late","reply","request","none"];
  const failures = report.runs.filter(r => r.policy === chosen.policy && !passed(r));
  failures.sort((a,b) => order.indexOf(a.fault)-order.indexOf(b.fault) ||
    axes.services.indexOf(a.service)-axes.services.indexOf(b.service) || b.delay-a.delay || a.ttl-b.ttl);
  $("#minimum").hidden = false;
  $("#variants").hidden = !failures.length;
  if (!failures.length) {
    $("#finding").textContent = "No failure found for " + policies[chosen.policy];
    $("#scope").textContent = "All selected conditions passed. Try more faults or timings.";
    return;
  }
  const original = failures[0];
  const reduced = lookup({...original, ...original.minimum});
  finding = {original, reduced};
  const title = original.failure === "duplicate" ? "Duplicate reservation" : "Missing receipt";
  $("#finding").textContent = [title,policies[original.policy],services[original.service],faults[original.fault]].join(" · ");
  const timing = r => r.delay + " ms delay, " + r.ttl + " ms lifetime";
  $("#original").textContent = "Found · " + timing(original);
  $("#reduced").textContent = "Minimum · " + timing(reduced);
  $("#scope").textContent = "Same failure at the lowest delay, then the longest key lifetime, among all 16 supported timings." +
    (inGrid(reduced) ? "" : " The minimum is outside this sweep and excluded from the totals. Close to return.");
  select(reduced);
};

// Exports are compact, canonical JSON. Match every byte locally so duplicate
// keys and extra fields cannot turn into a different case during parsing.
$("#open").onclick = () => $("#file").click();
$("#file").onchange = async () => {
  const file = $("#file").files[0];
  $("#file").value = "";
  if (!file) return;
  const note = $("#import-note");
  $("#open").disabled = true;
  try {
    if (file.size > 256 * 1024) throw Error("Choose a regression under 256 KiB.");
    const bytes = new Uint8Array(await file.arrayBuffer());
    const text = new TextDecoder("utf-8", {fatal:true, ignoreBOM:true}).decode(bytes);
    if (JSON.parse(text)?.format !== "winnilab-studio/1") throw Error();
    HTMLFormElement.prototype.reset.call($("#builder"));
    if (!await sweep()) return;
    const matched = report.runs.find(({minimum, ...run}) => JSON.stringify(run) === text);
    if (!matched) throw Error();
    select(matched);
    note.textContent = (snapshot ? "Matched the saved trace" : "Reproduced in a fresh sweep") +
      " · " + policies[matched.policy] + " · " + services[matched.service] + " · " +
      faults[matched.fault] + " · " + matched.digest.slice(0,12) + ". The file stayed in your browser.";
  } catch (error) {
    note.textContent = "Case rejected. Choose an unmodified Studio export of at most 256 KiB.";
  } finally {
    $("#open").disabled = false;
  }
  note.hidden = false;
};

$("#export").onclick = () => {
  const {minimum, ...run} = chosen;
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(run)], {type:"application/json"}));
  link.download = "regression.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),30000);
};
setup();
