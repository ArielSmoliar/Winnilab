"use strict";
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
function el(tag, value, kind) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (kind) node.className = kind;
  return node;
}
const names = {original:"Original", shared:"Shared", reconcile:"Reconcile"};
const eventNames = {send:"Send", timeout:"Timeout", commit:"Commit", reuse:"Reuse", lookup:"Lookup",
  return:"Return", expire:"Expire", drop:"Dropped", lost:"Reply lost", wait:"Wait"};
const price = cents => "$" + (cents / 100).toFixed(cents % 100 === 0 ? 0 : 2);
const total = run => price(run.ledger.reduce((sum, item) => sum + item.amount_cents, 0));
const time = ms => ms + " ms";
const late = run => run.ledger.find(entry => entry.at_ms > run.returned_ms);
const verdict = run => run.status === "pass" ? "Pass" : "Fail";
let entry, candidate, selected, position;
let selectionRevision = 0;

function archive(row, handler) {
  return {case:row.case, handler, result:row.runs[handler]};
}
function icon(kind) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("aria-hidden","true");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#" + (["drop","lost","expire"].includes(kind) ? "loss" : kind));
  svg.append(use);
  return svg;
}

function load(row, compare, handler) {
  entry = row;
  candidate = compare;
  const {case:settings, runs} = row;
  const delayed = settings.fault === "late";
  $("#import-note").hidden = true;
  $("#fault").value = settings.fault;
  $("#arrival").replaceChildren(...(delayed ? [200,260,370,560] : [20]).map(ms =>
    new Option(settings.fault === "dropped" ? "Never arrives" : time(ms), ms)));
  $("#arrival").disabled = !delayed;
  $("#arrival").value = settings.arrival_ms;
  $("#ttl").value = settings.ttl_ms;
  $("#setup-note").textContent = {
    late:"The original request is still in flight when the caller times out.",
    lost:"The refund posts, but the caller never receives the first reply.",
    dropped:"The original request never reaches the refund service.",
    none:"The service confirms the first refund before the timeout."
  }[settings.fault];
  $("#request-id").textContent = settings.id;
  $("#terms").textContent = price(settings.amount_cents) + " requested · " + time(settings.timeout_ms) +
    " timeout · " + time(settings.deadline_ms) + " reconciliation deadline";
  for (const id of Object.keys(names)) {
    const run = runs[id];
    const badge = $("#" + id + "-status");
    badge.textContent = verdict(run);
    badge.className = run.status;
    $("#" + id + " .metric").textContent = total(run) + " posted · Returned at " + time(run.returned_ms);
  }
  $("#pair").textContent = "Original vs " + names[candidate];
  renderTimeline();
  ledger("original", $("#original-ledger"));
  ledger(candidate, $("#candidate-ledger"));
  explain();
  inspect(handler, pivotal(runs[handler]));
}

function renderTimeline() {
  const handlers = ["original", candidate];
  const at = handlers.flatMap(id => entry.runs[id].events.map(e => e.at_ms));
  const times = [...new Set(at)].sort((a,b) => a - b);
  const grid = $("#events");
  grid.replaceChildren();
  grid.style.setProperty("--steps",times.length);
  // Place groups on the same time axis. On narrow screens transpose the axes.
  function add(node, track, step) {
    if (track === 2) node.classList.add("baseline");
    node.style.setProperty("--track",track);
    node.style.setProperty("--step",step);
    grid.append(node);
  }
  add(el("span","Time","time corner"),1,1);
  times.forEach((ms,i) => add(el("code", time(ms), "time"),1,i+2));
  handlers.forEach((id,h) => {
    const run = entry.runs[id];
    const heading = el("div",null,"lane");
    heading.append(el("strong",names[id]), el("small",run.calls + (run.calls === 1 ? " call" : " calls")));
    add(heading,h+2,1);
    const end = run.events.at(-1).at_ms;
    times.forEach((ms,i) => {
      const group = el("div",null,"step");
      add(group,h+2,i+2);
      if (ms > end) return;
      group.classList.add("active");
      group.classList.toggle("start",i === 0);
      group.classList.toggle("end",ms === end);
      group.classList.toggle("after",ms > run.returned_ms);
      group.classList.toggle("returned",ms === run.returned_ms);
      run.events.forEach((event,n) => {
        if (event.at_ms !== ms) return;
        const duplicate = event.kind === "commit" && event.receipt !== run.ledger[0].id;
        const button = el("button", null, duplicate ? "duplicate" : event.kind);
        const kind = event.kind === "send" && n > 0 ? "Retry" : eventNames[event.kind];
        const receipt = ["commit","return","reuse"].includes(event.kind) ? event.receipt : null;
        const text = kind + (receipt ? " " + receipt : "");
        button.append(icon(event.kind),el("span",text));
        button.dataset.handler = id;
        button.dataset.event = n + 1;
        button.dataset.kind = event.kind;
        button.title = event.detail;
        button.setAttribute("aria-label", names[id] + " · " + time(ms) + " · " + text);
        button.onclick = () => inspect(id,n);
        group.append(button);
        group.classList.add("occupied");
        if (duplicate) group.classList.add("extra");
      });
    });
  });
}

function ledger(id, node) {
  const run = entry.runs[id];
  const head = el("div", null, "line");
  head.append(el("strong", names[id]), el("strong",total(run),"push"));
  node.replaceChildren(head);
  for (const item of run.ledger) {
    const line = el("div",null,"line effect");
    const post = item.at_ms > run.returned_ms;
    if (item.id !== run.receipt) line.classList.add("extra");
    line.append(el("code",item.id),el("small",time(item.at_ms)),el("b",price(item.amount_cents),"push"));
    node.append(line);
    if (post) node.append(el("span","After return","after-label"));
  }
  node.append(el("p","Returned " + (run.receipt ?? "no receipt") + " at " + time(run.returned_ms)));
}

function explain() {
  const a = entry.runs.original, b = entry.runs[candidate];
  const extra = late(a);
  const text = extra
    ? "Original returned " + a.receipt + " at " + time(a.returned_ms) + ". " +
      "The first request posted " + extra.id + " " + time(extra.at_ms - a.returned_ms) + " later."
    : "Original · " + a.reason;
  const expired = b.events.find(e => e.kind === "expire");
  const found = b.events.find(e => e.kind === "lookup" && e.receipt);
  const reused = b.events.find(e => e.kind === "reuse");
  let detail = b.reason;
  if (b.status === "fail" && expired) {
    detail = "The key expired at " + time(expired.at_ms) +
      ". The original request reached the service at " + time(entry.case.arrival_ms) + ".";
  } else if (found) {
    detail = "The ledger lookup found " + found.receipt + " at " + time(found.at_ms) + ", avoiding a retry.";
  } else if (reused) {
    detail = "The service reused " + reused.receipt + " at " + time(reused.at_ms) + " while the key was valid.";
  }
  $("#finding").replaceChildren(el("strong",text),el("span",names[candidate] + " · " + detail));
}

function pivotal(run) {
  const extra = run.ledger[1];
  const i = run.events.findIndex(e => extra ? e.kind === "commit" && e.receipt === extra.id :
    e.kind === "reuse" || e.kind === "lookup");
  return i < 0 ? run.events.length - 1 : i;
}
function inspect(handler,index,focus = false) {
  selectionRevision++;
  selected = handler;
  position = index;
  const run = entry.runs[handler];
  const event = run.events[index];
  $("#handler").value = handler;
  for (const id of Object.keys(names)) {
    $("#" + id).setAttribute("aria-pressed",id === handler);
  }
  $("#export").setAttribute("aria-label", "Export JSON for " + names[handler]);
  $("#inspector").dataset.handler = handler;
  $("#inspector").dataset.event = index + 1;
  $("#prev").disabled = index === 0;
  $("#next").disabled = index === run.events.length - 1;
  $("#location").textContent = names[handler] + " · Event " + (index+1) + " of " + run.events.length;
  $("#operation").textContent = eventNames[event.kind] + " at " + time(event.at_ms);
  $("#detail").textContent = event.detail;
  $("#key").textContent = event.key ?? "—";
  $("#receipt").textContent = event.receipt ?? "—";
  $("#events [aria-current]")?.removeAttribute("aria-current");
  const active = $('#events [data-handler="' + handler + '"][data-event="' + (index+1) + '"]');
  active.setAttribute("aria-current","true");
  if (focus) active.focus();
  $("#command").textContent = "python -m regression check regression.json --handler " + candidate;
  $("#export").title = "Download " + names[handler] + " as regression.json";
}

function choose(handler) {
  const compare = handler === "original" ? candidate : handler;
  if (compare === candidate) inspect(handler, pivotal(entry.runs[handler]));
  else load(entry, compare, handler);
}
function configure(fault, arrival, lifetime, compare, handler) {
  const match = window.CASES.find(({case:c}) => c.fault === fault &&
    c.arrival_ms === arrival && c.ttl_ms === lifetime);
  load(match, compare, handler);
}

for (const id of Object.keys(names)) $("#" + id).onclick = () => choose(id);
$("#handler").onchange = e => choose(e.target.value);
for (const select of all(".inputs select")) {
  select.onchange = () => {
    const fault = $("#fault").value;
    const arrival = fault === "late" ? (entry.case.fault === "late" ? Number($("#arrival").value) : 370) : 20;
    configure(fault, arrival, Number($("#ttl").value), candidate, selected);
  };
}
for (const preset of all(".examples button")) {
  preset.onclick = () => {
    const handler = preset.id === "beyond" ? "reconcile" : "shared";
    configure("late", Number(preset.dataset.arrival), Number(preset.dataset.ttl), handler, handler);
  };
}
$("#prev").onclick = () => inspect(selected,position-1);
$("#next").onclick = () => inspect(selected,position+1);
$("#events").onkeydown = e => {
  const button = e.target.closest("button");
  if (!button || e.altKey || e.ctrlKey || e.metaKey) return;
  const handler = button.dataset.handler;
  const n = Number(button.dataset.event) - 1;
  const end = entry.runs[handler].events.length-1;
  const steps = {ArrowLeft:n-1,ArrowRight:n+1,ArrowUp:n-1,ArrowDown:n+1,Home:0,End:end};
  if (!Object.hasOwn(steps,e.key)) return;
  e.preventDefault();
  inspect(handler,Math.min(end,Math.max(0,steps[e.key])),true);
};
$("#export").onclick = () => {
  const content = JSON.stringify(archive(entry,selected));
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([content], {type:"application/json"}));
  link.download = "regression.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),30000);
};
$("#open").onclick = () => $("#file").click();
$("#file").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const note = $("#import-note");
  const startingRevision = selectionRevision;
  note.hidden = true;
  note.textContent = "";
  $("#open").disabled = true;
  try {
    if (file.size > 256 * 1024) throw Error();
    const text = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
    if (startingRevision !== selectionRevision) {
      note.textContent = "Selection changed while reading. Open the file again to switch runs.";
      return;
    }
    // Match only known exports. Never execute or render anything from the file.
    const handler = JSON.parse(text)?.handler;
    if (typeof handler !== "string" || !Object.hasOwn(names, handler)) throw Error();
    const match = window.CASES.find(row => JSON.stringify(archive(row,handler)) === text);
    if (!match) throw Error();
    load(match, handler === "original" ? "reconcile" : handler, handler);
    note.textContent = "Matched the saved " + names[handler] + " run. Use the CLI for a fresh replay.";
  } catch {
    note.textContent = "File rejected. Choose an unmodified JSON export from this demo. The current selection is unchanged.";
  } finally {
    note.hidden = false;
    $("#open").disabled = false;
  }
};
$("#reset").onclick = () => configure("late",370,150,"reconcile","original");
$("#reset").click();
