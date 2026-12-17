"use strict";
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const content = {
  poppy: {
    meta: "Poppy · Hotel approvals", title: "Is one booking enough to pass?",
    patch: "Return the original receipt on retry. Now check what happens when the hotel changes the price after approval.",
    candidate: "Reuse receipts, ask again when terms change, and respect expiry, pending outcomes, refusals and withdrawals.",
    first: "Lost confirmation",
    source: "Simulated Poppy Operations decisions on fictional bookings. These checks cover application behavior only."
  },
  muse: {
    meta: "Muse-style · 30 simulated days", title: "What changed after the morning plan?",
    patch: "Check permission at checkout but keep the morning calendar and ticket limit. A change at noon can still make the plan unsafe.",
    candidate: "Check permission, calendar and ticket limit again before buying each ferry ticket.",
    first: "Permission revoked",
    source: "A fictional personal agent follows a booking policy. No Meta software or personal data is used."
  },
  sdk: {
    meta: "Two simulated inventories", title: "Can a safe retry still lose a receipt?",
    patch: "Keep the request key and reject duplicate writes. See what the agent receives after the original reply disappears.",
    candidate: "Reuse the original key and return the stored receipt, even when the workshop has no places left.",
    first: "Lost confirmation",
    source: "Recorded SDK executions use scripted model turns and local services. No live model behavior is measured."
  }
};
const labels = {patch:"Quick fix",candidate:"Full fix",local:"Local",baseline:"Baseline"};
const format = "winnilab.regression/1";
const localFormat = "winnilab.local/1";
const local = new Map(), previous = new Map();
const usePrevious = () => strategy === "local" && previous.has(target) && $("usePrior").checked;
const reference = () => usePrevious() ? previous.get(target).rows : suite().baseline;
const referenceName = () => usePrevious() ? "Previous" : "Baseline";
let target, strategy, selected;
const suite = () => data[target];
const current = () => strategy === "local" ? local.get(target).rows : suite()[strategy];
const story = () => content[target] || content.sdk;
const passes = row => Object.values(row.checks).every(v => v === true);

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function statusEl(ok) {
  return node("span",ok ? "Pass" : "Fail","status " + (ok ? "ok" : "bad"));
}
function notice(text="",error=false) {
  $("notice").hidden = !text;
  $("notice").textContent = text;
  $("notice").className = error ? "error" : "";
}
function choose(id, mode="patch") {
  target = id;
  selected = suite().baseline.findIndex(row => row.fault === story().first);
  for (const button of $("targets").children) button.setAttribute("aria-pressed",button.id === id);
  $("local").hidden = !local.has(id);
  $("meta").textContent = (story() === content.sdk ? $(target).textContent + " · " : "") + story().meta;
  $("question").textContent = story().title;
  setMode(mode);
}
function setMode(mode) {
  strategy = mode;
  notice();
  for (const id of ["patch","candidate","local"]) $(id).setAttribute("aria-pressed",id === mode);
  const custom = mode === "local";
  $("prior").hidden = !(custom && previous.has(target));
  $("reference").textContent = referenceName();
  $("compareLabel").textContent = usePrevious() ? "Compare previous run with" : "Compare baseline with";
  $("explanation").textContent = custom ?
    "Unverified · " + local.get(target).name + " compared with " +
      (usePrevious() ? previous.get(target).name : "the saved baseline") +
      ". Rerun the policy locally to verify these observations." :
    mode === "baseline" ? "Control run. Both sides use the baseline. Choose a fix to compare it." : story()[mode];
  $("source").textContent = custom ? "Unverified local observations. No uploaded code runs in this viewer." :
    "Saved runs · " + story().source;
  $("save").hidden = custom;
  $("ci").textContent = custom ? "Rerun locally ↗" : "Check in CI ↗";
  $("trialName").textContent = labels[mode];
  const trial = current(), baseline = reference();
  const failed = trial.filter(row => !passes(row)).length;
  const fixed = trial.filter((row,i) => passes(row) && !passes(baseline[i])).length;
  const broken = trial.filter((row,i) => !passes(row) && passes(baseline[i])).length;
  const metrics = node("div",undefined,"metric");
  metrics.append(node("strong",(trial.length - failed) + " / " + trial.length + " passed"),
    node("span",failed + " failing · " + fixed + " fixed" + (broken ? " · " + broken + " new failures" : "")));
  const segments = node("div",undefined,"segments");
  $("rows").replaceChildren();
  trial.forEach((row,i) => {
    const ok = passes(row);
    const caption = (content[target] ? "" : row.service + " · ") + row.fault;
    const segment = node("button",undefined,ok ? "hit" : "miss");
    segment.title = caption + (ok ? " passed" : " failed");
    segment.setAttribute("aria-label",segment.title);
    segment.append(node("i"));
    const btn = node("button",undefined,"grid row");
    const title = node("span");
    if (!content[target]) title.append(node("small",row.service + " · "));
    title.append(row.fault);
    btn.append(title,statusEl(passes(baseline[i])),statusEl(ok));
    btn.onclick = segment.onclick = () => focusCase(i);
    segments.append(segment);
    $("rows").append(btn);
  });
  $("tally").replaceChildren(metrics,segments);
  $("nextFail").hidden = failed === 0;
  focusCase(selected);
}
function focusCase(i) {
  selected = i;
  const before = reference()[i], after = current()[i];
  for (const selector of [".row",".segments button"]) {
    document.querySelectorAll(selector).forEach((el,j) => el.setAttribute("aria-pressed",j === i));
  }
  $("prev").disabled = i === 0;
  $("next").disabled = i === current().length - 1;
  $("service").textContent = after.service + " · Case " + String(i+1).padStart(2,"0");
  $("caseName").textContent = after.fault;
  $("comparison").replaceChildren();
  $("logs").replaceChildren();
  const first = Math.max(before.events.length,after.events.length);
  let divergence = 0;
  while (divergence < first && same(before.events[divergence],after.events[divergence])) divergence++;
  const diff = divergence < first;
  for (const [row,name] of [[before,referenceName()],[after,labels[strategy]]]) {
    const effect = node("div",undefined,"effect");
    const line = node("div",undefined,"line");
    line.append(node("span",name,"small"),node("span",undefined,"spacer"),statusEl(passes(row)));
    effect.append(line,node("strong",row.summary));
    const event = row.events[divergence];
    if (diff) effect.append(node("p",event ? event.time + " · " + event.actor + " · " + event.action + " · " + event.detail : "No further events."));
    else if (row === after) effect.append(node("p","Both runs have the same event sequence."));
    $("comparison").append(effect);
    const column = node("div"), list = node("ol");
    list.tabIndex = 0;
    list.setAttribute("aria-label",name + " event log");
    row.events.forEach((e,j) => {
      const li = node("li",undefined,j === divergence ? "focus" : "");
      li.append(node("small",e.time),node("b",e.actor + " · " + e.action),node("p",e.detail));
      list.append(li);
    });
    column.append(node("h3",name),list);
    $("logs").append(column);
  }
  $("checks").replaceChildren(node("h3",labels[strategy] + " checks"));
  const entries = Object.entries(after.checks).sort((a,b) => Number(a[1])-Number(b[1]));
  for (const [name,ok] of entries) {
    const check = node("div",undefined,"check");
    check.append(node("span",name),statusEl(ok));
    $("checks").append(check);
  }
  $("events").querySelector("summary").textContent = diff ? "Event logs · first change at step " + (divergence+1) : "View both event logs";
  align();
}
function align() {
  if (!$("events").open) return;
  for (const list of $("logs").querySelectorAll("ol")) {
    const item = list.querySelector(".focus");
    list.scrollTop = 0;
    if (item) list.scrollTop = item.getBoundingClientRect().top - list.getBoundingClientRect().top - 65;
  }
}
$("events").ontoggle = align;
$("usePrior").onchange = () => setMode("local");
$("nextFail").onclick = () => {
  const rows = current();
  for (let k=1;k<=rows.length;k++) {
    const i = (selected+k)%rows.length;
    if (!passes(rows[i])) return focusCase(i);
  }
};
$("prev").onclick = () => focusCase(selected-1);
$("next").onclick = () => focusCase(selected+1);
for (const b of $("targets").children) b.onclick = () => choose(b.id);
for (const id of ["patch","candidate","local"]) $(id).onclick = () => setMode(id);

function same(a,b) {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every(k => Object.hasOwn(b,k) && same(a[k],b[k]));
}
function report(id,mode) {
  return {format,target:id,strategy:mode,baseline:data[id].baseline,trial:data[id][mode]};
}
function download(blob,filename) {
  const a = node("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href),1000);
}
$("save").onclick = () => {
  if (strategy === "local") return;
  const text = JSON.stringify(report(target,strategy),null,2)+"\n";
  download(new Blob([text],{type:"application/json"}),target+"-"+strategy+".json");
};
function validLocal(record) {
  const reference = data[record.target].baseline;
  const string = value => typeof value === "string" && value.length <= 1024;
  const keys = (obj, expected) => same(Object.keys(obj).sort(),expected.sort());
  return keys(record,["format","target","trial"]) && Array.isArray(record.trial) &&
    record.trial.length === reference.length && record.trial.every((r,i) =>
      keys(r,["checks","events","fault","service","summary"]) && r.fault === reference[i].fault &&
      r.service === reference[i].service && string(r.summary) && keys(r.checks,Object.keys(reference[i].checks)) &&
      Object.values(r.checks).every(v => typeof v === "boolean") && Array.isArray(r.events) &&
      r.events.length > 0 && r.events.length <= 128 && r.events.every(e =>
        keys(e,["action","actor","detail","time"]) && Object.values(e).every(string)));
}
$("open").onclick = () => $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  $("file").value = "";
  if (!file) return;
  try {
    if (file.size > 1048576) throw Error();
    const input = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()));
    const id = input.target;
    if (typeof id !== "string" || !Object.hasOwn(data,id)) throw Error();
    if (input.format === localFormat && validLocal(input)) {
      if (local.has(id)) previous.set(id,local.get(id));
      local.set(id,{name:file.name,rows:input.trial});
      $("usePrior").checked = previous.has(id);
      choose(id,"local");
      const failure = current().findIndex(r => !passes(r));
      if (failure >= 0) focusCase(failure);
    } else if (input.format === format && ["baseline","candidate","patch"].includes(input.strategy) &&
               same(input,report(id,input.strategy))) {
      choose(id,input.strategy);
      notice("Matches this demo’s saved results. Use the Python verifier for an independent rerun.");
    } else throw Error();
  } catch {
    notice("Could not open this report. Use an unchanged built-in report or a complete local trial under 1 MiB. The previous selection is unchanged.",true);
  }
};
function guide(start) {
  const panel = $("guide");
  panel.replaceChildren();
  const title = $(target).textContent;
  const extra = content[target] ? "" : "["+target+"]";
  const file = target+"-"+strategy+".json";
  const p = text => panel.append(node("p",text));
  const code = text => panel.append(node("pre",text));
  $("modalTitle").textContent = start ? "Test your code · "+title : strategy === "local" ? "Repeat your local trial" : "Verify the "+labels[strategy].toLowerCase();
  if (start) {
    p("Download a small Python project with a failing policy, its test and a guide. Read the files before running them. Use fictional data only.");
    const kit = node("button","Download "+title+" starter ↓","primary");
    kit.id = "download";
    kit.onclick = () => {
      const bytes = Uint8Array.from(atob(suite().kit),c => c.charCodeAt(0));
      download(new Blob([bytes],{type:"application/zip"}),"winnilab-"+target+".zip");
    };
    panel.append(kit);
  }
  p("In a fresh Python 3.13 environment, install from the Winnilab repository root.");
  code("python -m pip install . './labs/bring"+extra+"'");
  if (start || strategy === "local") {
    p("In the unpacked starter folder, reproduce the failure. Edit policy.py, leave the test unchanged and run it again with a new report name.");
    code("python test_policy.py --report before.json\n# Edit policy.py\npython test_policy.py --report after.json");
    p("Open before.json, then after.json to compare your two local reports. A teammate needs your reviewed code to rerun the test.");
  } else {
    p("Export the report and run these commands from the folder where you saved it.");
    code("winnilab-suite verify "+file+"\nwinnilab-suite check "+file);
    p("Verify reproduces both runs. Check also requires a failing baseline and every trial case passing. The quick fix should fail this gate.");
  }
  const a = node("a","Open the contributor guide ↗");
  a.href = "https://github.com/ArielSmoliar/Winnilab/blob/main/labs/bring/STARTER.md";
  a.target = "_blank";
  a.rel = "noopener";
  panel.append(a);
  $("modal").showModal();
}
$("start").onclick = () => guide(true);
$("ci").onclick = () => guide(false);
choose("poppy");
