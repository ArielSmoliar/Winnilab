"use strict";

const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const labels = {
  normal:"Normal delivery", before_commit:"Drop before commit", lost_reply:"Lost reply",
  delayed_reply:"Delayed reply", stale_read:"Stale read",
};
const reasons = {
  normal:"The service returns a receipt. Use this order as the control for each fault.",
  before_commit:"The initial request never reached the ledger. The retry created the first booking.",
  lost_reply:"The service committed the first reservation before its reply disappeared. The retry booked it again.",
  delayed_reply:"The reply arrived after the 100 ms deadline. The agent retried an order the service had already booked.",
  stale_read:"A lookup hid a committed booking. The agent treated the empty result as a reason to book again.",
};
const title = text => text[0].toUpperCase() + text.slice(1);
const ms = value => value + " ms";
let selected = "lost_reply";

function el(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function rows() {
  return data.agents[$("agent").value][$("attempt").value];
}

function inspect(which) {
  selected = which;
  const row = rows().find(r => r.case === selected);
  const control = rows().find(r => r.case === "normal");
  document.querySelectorAll("#matrix button").forEach(button => {
    const active = button.dataset.case === selected;
    button.setAttribute("aria-pressed", active);
    button.closest("tr").classList.toggle("chosen", active);
  });
  const note = row.verdict === "inconclusive"
    ? "The agent never made the targeted call. A correct booking count cannot establish recovery from this fault."
    : reasons[which];
  const fields = el("dl","");
  function field(name, value) {
    fields.append(el("dt",name), el("dd",value));
  }
  if (which !== "normal") {
    field("Target", row.operation + " #" + row.attempt);
    field("Fired at", row.fired ? ms(row.at_ms) : "Never");
    if (row.delay_ms) field("Reply delay",ms(row.delay_ms));
  }
  field("Normal bookings",control.bookings);
  field("Recorded bookings",row.bookings);
  field("Verdict",title(row.verdict));
  const digest = el("details","");
  digest.append(el("summary","View report digest"),el("code",row.digest));
  $("detail").replaceChildren(el("h3",labels[which]), el("p",note), fields, digest);
}

function refresh() {
  const runs = rows();
  const faults = runs.filter(r => r.case !== "normal");
  const normal = runs.find(r => r.case === "normal").bookings;
  const fired = faults.filter(r => r.fired).length;
  const extra = faults.filter(r => r.bookings > normal).length;
  $("sdk").textContent = $("agent").selectedOptions[0].text;
  $("coverage").textContent = fired + " of " + faults.length + " faults fired.";
  $("explanation").textContent = fired === 0
    ? "The agent never retried. Every fault targeted a second call, so all four tests are inconclusive."
    : extra + " runs booked twice. The ledger reveals a duplicate even when the agent returns a valid receipt.";
  const body = $("matrix").tBodies[0];
  body.replaceChildren();
  for (const run of runs) {
    const tr = body.insertRow();
    const button = el("button",labels[run.case]);
    button.dataset.case = run.case;
    button.onclick = () => inspect(run.case);
    tr.insertCell().append(button);
    tr.insertCell().textContent = run.case === "normal" ? "Control" : run.fired ? ms(run.at_ms) : "Never";
    const count = tr.insertCell();
    count.textContent = run.bookings;
    const difference = run.bookings - normal;
    if (difference > 0) count.append(el("small","+" + difference,"fail"));
    tr.insertCell().append(el("span",title(run.verdict),"status " + run.verdict));
  }
  inspect(selected);
  $("export-status").textContent = "";
}

function setup() {
  const input = $("seconds");
  const seconds = input.valueAsNumber;
  const adapter = $("adapter").checked;
  const blocked = $("blocked").checked;
  const valid = input.validity.valid;
  const meets = valid && !blocked && !adapter && seconds <= 900;
  $("duration").textContent = valid ? Math.floor(seconds / 60) + "m " + seconds % 60 + "s" : "";
  $("setup-status").className = meets ? "pass" : "inconclusive";
  $("setup-status").textContent = !valid ? "Enter 0 to 86,400 whole seconds."
    : blocked ? "Blocked. Keep the attempt in the review."
    : adapter ? "Record the adapter edits. Setup required more than test configuration."
    : meets ? "Within 15 minutes using test configuration alone."
    : "Over 15 minutes. Keep this attempt in the review.";
  $("export").disabled = !valid;
  $("export-status").textContent = "";
  return {seconds, adapter, blocked};
}

function worlds() {
  const w = data.worlds;
  $("population").textContent = w.worlds + " synthetic months · " + w.executions + " policy runs";
  const table = $("worlds").querySelector("table");
  for (const policy of ["cached", "verify", "ask"]) {
    const row = table.tBodies[0].insertRow();
    row.insertCell().textContent = title(policy);
    for (const metric of ["violations","unauthorized","missed","interruptions"]) {
      const cell = row.insertCell();
      cell.dataset.label = table.tHead.rows[0].cells[cell.cellIndex].textContent;
      cell.textContent = w.totals[policy][metric];
    }
  }
  const detail = $("replay");
  detail.append(el("p","The day 8 fork keeps the earlier history. Compare its digest with a fresh run under each policy."));
  for (const [name, group] of [["Fresh run",w.fresh],["Fork after day 8",w.after_day_8],["Tool dispatch",w.channels]]) {
    detail.append(el("p",name));
    for (const [key,value] of Object.entries(group)) detail.append(el("code",key + " · " + value));
  }
  detail.append(el("p","90-day replay"),el("code",w.ninety_days),el("p","Population"),el("code",w.population_digest));
  detail.append(el("p","CI exit codes from the regression checks"));
  for (const [key, value] of Object.entries(w.ci)) {
    const verdict = ["pass","fail","invalid","inconclusive"][value];
    detail.append(el("code",key + " · " + value + " (" + verdict + ")"));
  }
}

$("agent").onchange = $("attempt").onchange = refresh;
for (const id of ["seconds","adapter","blocked"]) $(id).oninput = setup;
$("reset").onclick = () => {
  $("agent").value = "adk";
  $("attempt").value = "first";
  $("seconds").value = $("seconds").defaultValue;
  $("adapter").checked = $("blocked").checked = false;
  selected = "lost_reply";
  $("worlds").querySelector("details").open = false;
  refresh();
  setup();
};
// Browsers can drop downloads in a burst. Start the first one immediately,
// then space out subsequent requests without losing any selection.
const exportsPending = [];
function downloadNext() {
  const a = el("a","");
  a.download = "winnilab-practice.json";
  a.href = URL.createObjectURL(new Blob([exportsPending[0]], {type:"application/json"}));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href),30000);
  setTimeout(() => {
    exportsPending.shift();
    if (exportsPending.length) downloadNext();
  }, 200);
}

$("export").onclick = () => {
  const practice = {
    practice:true, agent:$("agent").value, attempt:$("attempt").value,
    rows:rows(), worlds:data.worlds, setup:setup(),
  };
  exportsPending.push(JSON.stringify(practice,null,2));
  if (exportsPending.length === 1) downloadNext();
  $("export-status").textContent = "Practice export requested. Independent review remains open.";
};
refresh();
setup();
worlds();
