"use strict";
const $ = id => document.getElementById(id);
const rows = JSON.parse($("data").textContent);
const targets = {
  poppy: ["Poppy", "Lost confirmation", "Simulated Operations decisions", "M4 8h16m-5-5 5 5-5 5M20 16H4m5-5-5 5 5 5"],
  muse: ["Muse-style agent", "Permission revoked", "Fictional personal agent · 30 days", "M5 20v-2a7 7 0 0 1 14 0v2M16 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0"],
  adk: ["Google ADK", "Lost confirmation", "In-memory runner", "M3 18 12 3l9 15H3Zm5 0 4-7 4 7"],
  openai: ["OpenAI Agents SDK", "Late arrival", "Agents SDK runner", "M8 4 2 12l6 8m8-16 6 8-6 8M14 4l-4 16"],
  anthropic: ["Anthropic SDK", "Lost confirmation", "Messages · Mock transport", "M3 4h18v12H9l-6 5V4Zm4 5h10m-10 3h6"]
};
const stories = {
  "Lost confirmation": "What happens when the receipt gets lost?",
  "Terms change": "Did the user approve the new price?",
  "Approval expires": "Can an expired approval still book a room?",
  "Unknown outcome": "Does the agent wait for a pending result?",
  "Company declines": "Does a refusal stop the retry?",
  "User withdraws": "What happens after the user cancels?",
  "Permission revoked": "Can Maya stop an automatic booking?",
  "Calendar changes": "Does a new meeting block the ferry?",
  "Budget reduced": "Will the agent honor a lower limit?",
  "Late arrival": "Can a duplicate arrive after success?",
  "Request lost": "What if the first request never arrived?",
  "No fault": "Do both policies work under normal conditions?"
};
const notes = {
  poppy: "Compare blind retries with a hotel that checks approval and reuses receipts. The personal agent also respects refusals and rechecks changed terms.",
  muse: "Compare the morning plan with a fresh check of Maya’s permissions, calendar and ticket limit at checkout. These policies run without Meta software.",
  sdk: "Both runs look up capacity and request one place. After a timeout, the baseline changes the key. The candidate keeps it. Model turns and services are simulated."
};
const labels = ["Baseline", "Candidate"];
const policies = ["baseline", "candidate"];
let target, row, difference, index, length;
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function choices(id, values, selected) {
  $(id).replaceChildren(...Array.from(new Set(values), name => new Option(name, name)));
  if (values.includes(selected)) $(id).value = selected;
  $(id).disabled = $(id).options.length < 2;
}
for (const id of new Set(rows.map(r => r.target))) {
  const button = node("button", undefined, "target");
  button.id = id;
  button.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' + targets[id][3] + '"/></svg>';
  button.append(targets[id][0]);
  button.onclick = () => choose(id);
  $("targets").append(button);
}
function choose(id) {
  target = id;
  for (const b of $("targets").children) b.setAttribute("aria-pressed", b.id === id);
  choices("service", rows.filter(r => r.target === id).map(r => r.service));
  chooseService(targets[id][1]);
}
function chooseService(fault) {
  choices("fault", rows.filter(r => r.target === target && r.service === $("service").value).map(r => r.fault), fault);
  refresh();
}
$("service").onchange = () => chooseService($("fault").value);
$("fault").onchange = refresh;
function refresh() {
  row = rows.find(r => r.target === target && r.service === $("service").value && r.fault === $("fault").value);
  const [name,, surface] = targets[target];
  $("context").textContent = [name, row.version, surface, row.custom ? "Local report" : "Saved runs"].filter(Boolean).join(" · ");
  $("title").textContent = stories[row.fault];
  $("description").textContent = row.custom ? "Local comparison with custom code. Inspect each run’s recorded effects and checks below." : notes[target] || notes.sdk;
  $("export").hidden = row.custom;
  $("criteria").replaceChildren();
  for (const label of Object.keys(row.baseline.checks)) {
    const item = node("label"), box = node("input");
    box.type = "checkbox";
    box.value = label;
    box.checked = true;
    box.onchange = grade;
    item.append(box, label);
    $("criteria").append(item);
  }
  grade();
  const [left, right] = [row.baseline.events, row.candidate.events];
  length = Math.max(left.length, right.length);
  difference = Array.from({length}, (_, i) => i).find(i => JSON.stringify(left[i]) !== JSON.stringify(right[i]));
  $("step").max = length;
  $("jump").disabled = difference === undefined;
  $("jump").textContent = difference === undefined ? "Identical traces" : "First change";
  $("traces").replaceChildren();
  $("raw").replaceChildren();
  for (const [side, key] of policies.entries()) {
    const col = node("div", undefined, "trace");
    col.setAttribute("role", "group");
    col.setAttribute("aria-label", labels[side] + " events");
    row[key].events.forEach((event, i) => {
      const b = node("button", undefined, "event");
      b.append(node("span", String(i + 1).padStart(2,"0")), node("span", event.time), node("b", event.action));
      b.onclick = () => select(i);
      col.append(b);
    });
    $("traces").append(col);
    const {events, ...data} = row[key];
    $("raw").append(node("pre", labels[side] + "\n" + JSON.stringify(data, null, 2)));
  }
  select(difference ?? length - 1);
}
function required() {
  return [...$("criteria").querySelectorAll("input:checked")].map(el => el.value);
}
function grade() {
  const names = required();
  const count = $("criteria").children.length;
  $("selection").textContent = names.length === count ? "All checks required" :
    names.length ? (count - names.length) + " ignored · verdicts use selected checks only" : "Select at least one check.";
  $("export").disabled = !names.length;
  $("outcomes").replaceChildren();
  for (const [side, key] of policies.entries()) {
    const run = row[key];
    const misses = names.filter(n => !run.checks[n]);
    const card = node("div", undefined, "outcome " + (misses.length || !names.length ? "fail" : "pass"));
    const top = node("div", undefined, "casehead");
    top.append(node("span", labels[side]), node("b", !names.length ? "Unchecked" : misses.length ? "× Fail" : "✓ Pass"));
    card.append(top, node("strong",run.summary), node("small",!names.length ? "No criteria" : misses.length ?
      misses.join(" · ") : names.length + " of " + names.length + " selected checks passed"));
    $("outcomes").append(card);
  }
}
$("all").onclick = () => {
  for (const box of $("criteria").querySelectorAll("input")) box.checked = true;
  grade();
};
function select(i) {
  index = i;
  $("step").value = i+1;
  $("prev").disabled = i === 0;
  $("next").disabled = i === length-1;
  $("position").textContent = (i+1) + " / " + length;
  $("detail").replaceChildren();
  for (const [side, key] of policies.entries()) {
    const event = row[key].events[i];
    const card = node("div");
    card.append(node("small", labels[side] + (event ? " · " + event.time : "")),
      node("b", event ? event.actor + " · " + event.action : "Run ended"),
      node("p", event ? event.detail : "No more events."));
    $("detail").append(card);
    const col = $("traces").children[side];
    [...col.children].forEach((b, j) => b.setAttribute("aria-pressed", j === i));
    const current = col.children[Math.min(i,col.children.length-1)];
    col.scrollTop += current.getBoundingClientRect().top - col.getBoundingClientRect().top - col.clientHeight/2 + current.offsetHeight/2;
  }
}
$("prev").onclick = () => select(index-1);
$("next").onclick = () => select(index+1);
$("jump").onclick = () => select(difference);
$("step").oninput = e => select(Number(e.target.value)-1);
$("export").onclick = () => {
  if (row.custom || !required().length) return;
  const data = {format:"winnilab.scenario/1",target,service:row.service,fault:row.fault,require:required()};
  const link = node("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)+"\n"],{type:"application/json"}));
  link.download = "scenario.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
$("connect").onclick = () => {
  $("explain").textContent = {
    poppy: "Supply the personal decision, the enterprise decision or both. These selected approval checks cover application behavior, without wire-level certification.",
    muse: "Supply a local policy that chooses book, ask or skip. The fictional month tests your decisions without access to Muse.",
    anthropic: "Pass your Messages tool definitions. The SDK serializes requests and reads scripted responses using a local transport.",
    adk: "Import a simple ADK Agent. Map two local tools taking key: str. The runner uses scripted decisions and replaces the original tool bodies.",
    openai: "Import an Agents SDK Agent with simple function tools taking key: str. The runner uses scripted decisions and replaces the original tool bodies."
  }[target];
  const extra = row.version ? "["+target+"]" : "";
  $("command").textContent = "python -m pip install . './labs/bring"+extra+"'" +
    (row.custom ? "" : "\nwinnilab-bring check scenario.json --strict");
  $("docs").href = "https://github.com/ArielSmoliar/Winnilab/blob/main/docs/tutorials/11-bring.md";
  $("guide").parentElement.showModal();
};
choose(rows[0].target);
