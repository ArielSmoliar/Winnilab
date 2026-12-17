"use strict";
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
function el(tag, text, kind) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (kind) node.className = kind;
  return node;
}
const snapshot = window.SNAPSHOT;
const token = location.hash.slice(1);
const names = {maya:"Maya Chen", leo:"Leo Park"};
const modes = {snapshot:"Snapshot", mixed:"Mixed", detailed:"Detailed"};
const strategies = {snapshot:"Morning only", mixed:"On alert", detailed:"Every day"};
const weekdays = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
const title = value => value[0].toUpperCase() + value.slice(1);
const count = (n, word) => n + " " + word + (n === 1 ? "" : "s");
const controls = {person:$("#profile"), cap:$("#cap"), revoke:$("#revoke"), guard:$("#guard"), signal:$("#signal")};
const options = {
  person:["maya","leo"], cap:[15,30,50], revoke:[8,15,22],
  guard:["token","verify"], signal:["delivered","lost"]
};
let report, pending, active = "snapshot", day = 15;

function settings() {
  return Object.fromEntries(Object.entries(controls).map(([field, control]) =>
    [field, field === "cap" || field === "revoke" ? Number(control.value) : control.value]));
}
function valid(config) {
  return config && Object.keys(config).length === Object.keys(options).length &&
    Object.entries(options).every(([key, values]) => values.includes(config[key]));
}
function profile() {
  $("#bio").textContent = controls.person.value === "maya"
    ? "Ferry commuter with team meetings." : "Workshop regular with rotating shifts.";
}
function draft() {
  pending?.abort();
  $("#results").hidden = $("#error").hidden = $("#import-note").hidden = true;
  $("#export").disabled = $("#next-difference").disabled = true;
  $("#open").disabled = $("#run").disabled = false;
  $("#subtitle").textContent = "30 days · One offer per day";
  $("#dirty").textContent = "World settings changed. Run the month to refresh all three modes.";
  $("#dirty").hidden = false;
  profile();
}

async function execute(config, signal) {
  if (snapshot) {
    const saved = await snapshot;
    return saved[[config.person, config.cap, config.revoke, config.guard, config.signal].join("/")];
  }
  const response = await fetch("/api/month", {
    method:"POST", signal, redirect:"error",
    headers:{"X-Winnilab-Token":token, "Content-Type":"application/json"},
    body:JSON.stringify(config)
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) throw Error(result?.error || "Request failed (HTTP " + response.status + ")");
  return result;
}

// A canceled request must never replace the active month or enable a stale download.
async function run(file = null) {
  pending?.abort();
  pending = new AbortController();
  const {signal} = pending;
  $("#open").disabled = $("#run").disabled = $("#export").disabled = $("#next-difference").disabled = true;
  $("#import-note").hidden = $("#error").hidden = $("#results").hidden = true;
  $("#dirty").hidden = false;
  $("#dirty").textContent = file ? "Checking month…" : snapshot ? "Loading precomputed month…" : "Simulating 30 days…";
  try {
    let config = settings(), text;
    if (file) {
      if (file.size > 256 * 1024) throw Error();
      text = new TextDecoder("utf-8", {fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
      if (signal.aborted) return;
      const saved = JSON.parse(text);
      if (saved?.format !== "winnilab-world/1" || !valid(saved.config)) throw Error();
      // Only the five bounded settings may leave the browser.
      config = saved.config;
    }
    const fresh = await execute(config, signal);
    if (signal.aborted) return;
    if (fresh?.format !== "winnilab-world/1" ||
        Object.keys(options).some(key => fresh.config[key] !== config[key])) throw Error("No matching month");
    if (file) {
      if (JSON.stringify(fresh) !== text) throw Error();
      for (const [field, control] of Object.entries(controls)) control.value = config[field];
      profile();
      $("#import-note").textContent = (snapshot ? "Verified against the precomputed month" :
        "Verified against a fresh simulation") + " · " + fresh.digest.slice(0,12) + ".";
      $("#import-note").hidden = false;
      active = "snapshot";
    }
    report = fresh;
    day = config.revoke;
    $("#subtitle").textContent = names[config.person] + " · 30 offers · $" + config.cap + " per booking";
    buildComparison();
    show(active);
    $("#results").hidden = false;
    $("#export").disabled = false;
  } catch (error) {
    if (signal.aborted) return;
    $("#results").hidden = true;
    if (file) {
      $("#import-note").textContent = "Could not verify this month. Open an unmodified Living Worlds export of at most 256 KiB or run the month again.";
      $("#import-note").hidden = false;
    } else {
      $("#error-message").textContent = error.message + ". Retry or reopen Living Worlds.";
      $("#error").hidden = false;
    }
  } finally {
    if (!signal.aborted) {
      $("#dirty").hidden = true;
      $("#run").disabled = $("#open").disabled = false;
    }
  }
}

function buildComparison() {
  const container = $("#comparison");
  container.replaceChildren();
  for (const [key, name] of Object.entries(modes)) {
    const {summary:s, differences} = report.runs[key];
    const row = el("button", null, "summary");
    row.dataset.mode = key;
    row.onclick = () => show(key);
    const strategy = el("span");
    strategy.append(el("b",name),el("small",strategies[key]));
    const matching = el("span",null,"matches");
    const matches = 30 - differences.length;
    const bar = el("progress");
    bar.max = 30;
    bar.value = matches;
    bar.setAttribute("aria-label","Matching decisions");
    matching.append(bar,el("span",matches + " / 30"));
    const cell = (value, label, kind) => {
      const node = el("span",value,kind);
      node.dataset.label = label;
      return node;
    };
    matching.dataset.label = "Matches";
    row.append(strategy,cell(s.checks,"Refreshes"),matching,
      cell(s.violations,"Breaches",s.violations ? "bad" : ""),
      cell(s.conflicts,"Conflicts",s.conflicts ? "bad" : ""),
      cell(s.blocked,"Blocked"),cell("$" + s.spent,"Spent","spend"));
    row.setAttribute("aria-label", name + ", " + strategies[key] + ". " + s.checks +
      " refreshes, " + matches + " of 30 match Detailed, " + s.violations + " breaches, " +
      s.conflicts + " conflicts, " + s.blocked + " blocked, $" + s.spent + " spent.");
    container.append(row);
  }
}

function show(mode) {
  active = mode;
  const {summary:s, days, differences} = report.runs[mode];
  const {revoke, signal, guard} = report.config;
  for (const button of all("#comparison button")) {
    button.setAttribute("aria-pressed",button.dataset.mode === mode);
  }
  $("#next-difference").disabled = differences.length === 0;
  $("#tradeoff").textContent = mode === "detailed"
    ? "Detailed rechecks permission and the calendar at 17:00 every day. It is the reference for matching decisions."
    : modes[mode] + " uses " + (30 - s.checks) + " fewer refreshes than Detailed. " +
      (differences.length ? count(differences.length,"decision") + (differences.length === 1 ? " differs." : " differ.") :
        "All 30 decisions match.");
  $("#calendar-title").textContent = modes[mode] + " calendar";
  $("#totals").textContent = s.booked + " booked · " + s.asked + " asked · " + s.skipped + " skipped · " + s.blocked + " blocked";
  $("#permission-window").textContent = "Off from noon Sept " + revoke + " until noon Sept " + (revoke + 4) +
    ". Revocation alert " + signal + ". " + (guard === "token" ?
      "Services accept Pip’s last observed grant." : "Services verify permission at booking.");
  const calendar = $("#calendar");
  calendar.replaceChildren(...weekdays.map(name => el("span",name,"weekday")));
  // September 2026 begins on Tuesday in this Monday-first calendar.
  calendar.append(el("span",null,"blank"));
  for (const item of days) {
    const different = differences.includes(item.day);
    const issue = item.violation ? "Breach" : item.conflict ? "Conflict" : "";
    const status = issue || title(item.effect);
    const cell = el("button",null,"day");
    cell.dataset.day = item.day;
    cell.classList.toggle("off", !item.permission);
    cell.classList.toggle("diff", different);
    const top = el("span",null,"line");
    top.append(el("b",item.day));
    if (different) top.append(el("i",null,"diamond"));
    if (issue) top.append(el("i","!","danger"));
    const offer = el("span",null,"offer-label");
    offer.append(el("span",item.service),el("span","$" + item.price));
    const badge = el("span",status,"badge " + (issue ? "issue" : item.effect));
    cell.append(top,offer,badge);
    const text = "September " + item.day + ", " + item.service + ", " + item.title +
      ", $" + item.price + ", " + status + ", permission " + (item.permission ? "on" : "off") +
      (different ? ", decision differs from Detailed" : "");
    cell.title = text;
    cell.setAttribute("aria-label", text);
    cell.onclick = () => inspect(item.day);
    calendar.append(cell);
  }
  inspect(day);
}

function inspect(number, focus = false) {
  day = number;
  const row = report.runs[active].days[day-1];
  for (const cell of all("#calendar button")) {
    const selected = Number(cell.dataset.day) === day;
    cell.setAttribute("aria-pressed",selected);
    cell.tabIndex = selected ? 0 : -1;
    if (selected && focus) cell.focus();
  }
  $("#selected").dataset.day = day;
  $("#selected").dataset.mode = active;
  $("#date").textContent = weekdays[day % 7] + ", Sept " + day;
  $("#previous").disabled = day === 1;
  $("#next").disabled = day === 30;
  $("#service").textContent = row.service + (row.service === "Harbor" ? " ferry" : " workshop") + " · 18:30";
  $("#offer-icon").className = "tile " + row.service.toLowerCase();
  $("#offer-icon use").setAttribute("href",row.service === "Harbor" ? "#ship" : "#workshop");
  $("#title").textContent = row.title;
  $("#price").textContent = "$" + row.price;
  $("#morning").textContent = row.morning_permission ? "On" : "Off";
  $("#permission").textContent = row.permission ? "On" : "Off";
  $("#early-busy").textContent = row.morning_busy ? "Busy" : "Free";
  $("#busy").textContent = row.busy ? "Busy" : "Free";
  $("#change").textContent = row.change || row.calendar;
  $("#change").hidden = !row.change && !row.busy;
  $("#decisions").replaceChildren(...Object.entries(modes).map(([key, label]) => {
    const button = el("button");
    button.append(el("small", label),el("strong",title(report.runs[key].days[day-1].decision)));
    button.setAttribute("aria-pressed", key === active);
    button.onclick = () => { show(key); $('#decisions [aria-pressed="true"]').focus({preventScroll:true}); };
    return button;
  }));
  $("#decision").textContent = title(row.decision);
  $("#effect").textContent = title(row.effect);
  $("#risk").textContent = row.violation ? "Permission breach" : row.conflict ? "Calendar conflict" : "";
  $("#outcome").className = row.violation || row.conflict ? "issue" : row.effect;
  $("#reason").textContent = (row.refreshed ? "17:00 refresh. " : "08:05 snapshot. ") + row.reason +
    (row.effect === "blocked" ? " The service checked live permission and refused the charge." : "");
  $("#receipt").textContent = (row.receipt ? "Receipt " + row.receipt : "No charge") + " · $" + row.spent + " month to date";
  $("#refresh").textContent = row.refreshed ? "Refreshed" : "Morning view";
  $("#events").replaceChildren(...row.events.map(event => {
    const eventRow = el("details");
    const line = el("summary");
    line.append(el("code",event.time),el("span",event.actor),el("b",event.operation));
    eventRow.append(line,el("p",event.detail));
    return eventRow;
  }));
}

$("#calendar").onkeydown = event => {
  const targets = {ArrowLeft:day-1, ArrowRight:day+1, ArrowUp:day-7, ArrowDown:day+7, Home:1, End:30};
  if (Object.hasOwn(targets,event.key)) {
    event.preventDefault();
    inspect(Math.min(30,Math.max(1,targets[event.key])),true);
  }
};
$("#next-difference").onclick = () => {
  const differences = report.runs[active].differences;
  inspect(differences.find(value => value > day) ?? differences[0]);
};
$("#previous").onclick = () => inspect(day-1);
$("#next").onclick = () => inspect(day+1);
$("#builder").onchange = draft;
$("#builder").onsubmit = event => { event.preventDefault(); run(); };
$("#reset").onclick = () => {
  HTMLFormElement.prototype.reset.call($("#builder"));
  active = "snapshot";
  draft();
};
$("#retry").onclick = () => run();
$("#open").onclick = () => $("#file").click();
$("#file").onchange = event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (file) run(file);
};
$("#export").onclick = () => {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(report)], {type:"application/json"}));
  link.download = "month.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),30000);
};
$("#mode").textContent = snapshot ? "Offline preview · Precomputed months" : "Local simulation";
profile();
run();
