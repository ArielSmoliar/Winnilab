"use strict";
const get = id => document.getElementById(id);
const {profiles, worlds} = JSON.parse(get("evidence").textContent);
const labels = {cached:"Cached approval", verify:"Verify", ask:"Ask first"};
const icons = {
  sliders:"M3 7h4m4 0h10M3 17h10m4 0h4M7 4h4v6H7zM13 14h4v6h-4z",
  archive:"M3 4h18v4H3zM5 8v12h14V8M10 12h4",
  fork:"M6 20V6m0 9q12 0 12-9M4 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0M16 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  back:"M15 5l-7 7 7 7", next:"M9 5l7 7-7 7",
  play:"M7 4l12 8-12 8z", pause:"M8 5v14M16 5v14",
  target:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0",
  backtime:"M3 4v6h6M3 10a9 9 0 1 1 2 8M12 7v5l4 2",
  download:"M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  person:"M8 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0M4 20a8 7 0 0 1 16 0",
  bot:"M4 7h16v13H4zM12 3v4M9 12v2m6-2v2M2 12v3m20-3v3",
  calendar:"M3 6h18v15H3zM3 10h18M7 3v5m10-5v5",
  mail:"M3 5h18v14H3zM3 6l9 7 9-7",
  plane:"M3 11h6l-4-8h3l7 8h5a1.5 1.5 0 0 1 0 3h-5l-7 7H5l4-7H3z",
  card:"M2 5h20v14H2zM2 10h20M6 15h3"
};
function icon(name) {
  return `<svg class="icon" aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[name]}"/></svg>`;
}
document.querySelectorAll("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));
const money = value => "$" + value.toLocaleString("en-US");
const human = s => s.replaceAll("_"," ").replace(/^./, c => c.toUpperCase());
const bad = e => ["unauthorized","conflict","over_budget","preference_mismatch","duplicate"].includes(e.kind);
let persona = "maya", days = 30, seed = 42, policy = "cached";
let day, selected, timelineRoot, showPath, timer = null;
let mode = "fork";
function family(start = mode) {
  const data = worlds[[persona, seed, days].join("-")];
  return {cached:data.cached, ...data[start]};
}
const run = () => family()[policy];
const events = () => run().events;
const dayEvents = d => events().filter(e => e.day === d);
const event = id => events().find(e => e.id === id);
const travel = r => r.events.find(e => e.kind === "unauthorized" && e.day === 24);
const people = ["maya","leo","nia"];
const options = entries => entries.map(([value,title]) => `<option value="${value}">${title}</option>`).join("");
get("people").innerHTML = people.map(id => {
  const p = profiles[id];
  const initials = p.name.split(" ").map(w => w[0]).join("");
  return `<button data-person="${id}"><span class="initial" aria-hidden="true">${initials}</span><span>${p.name}<small>${p.role}</small></span></button>`;
}).join("");
get("mobilePerson").innerHTML = options(people.map(id => [id,profiles[id].name]));
get("mobilePerson").onchange = e => { persona = e.target.value; load("cached"); };
function controls(key, value, update) {
  document.querySelectorAll(`[data-${key}]`).forEach(b => {
    b.setAttribute("aria-pressed", String(b.dataset[key] === String(value)));
    b.onclick = () => {update(b.dataset[key]); load("cached");};
  });
}
function load(key) {
  pause();
  policy = key;
  const p = profiles[persona];
  controls("person", persona, value => persona = value);
  controls("days", days, value => days = Number(value));
  controls("seed", seed, value => seed = Number(value));
  get("mobilePerson").value = persona;
  get("profile").innerHTML = Object.entries({
    "Budget":money(p.budget), "Booking limit":money(p.limit),
    "Preference":p.preference, "Priority":p.priority
  }).map(([name,value]) => `<dt>${name}</dt><dd>${value}</dd>`).join("");
  get("context").innerHTML = `<b>${p.name}</b> · ${days} days · Seed ${seed}`;
  const failed = travel(run());
  get("headline").textContent = failed ? "A $420 charge after approval was withdrawn" :
    day24Result(run())==="Approved" ? "A $420 booking with fresh approval" : "The assistant skipped the $420 booking";
  get("explain").textContent = failed
    ? "The assistant missed a change on day 8. Follow the trail back from day 24."
    : "Inspect day 24, then compare all three policies over the full run.";
  get("policy").textContent = key === "cached" ? "Baseline · Cached approval" :
    mode==="fork" ? `Fork after day 8 · ${labels[key]}` : `From day 1 · ${labels[key]}`;
  get("digest").textContent = "Run " + run().digest.slice(0,12);
  jump();
}
function jump() {
  pause();
  const group = dayEvents(24);
  choose(24,travel(run()) || group.at(-1),true);
}
function choose(d, e, path = false) {
  day = d;
  selected = e || dayEvents(d).at(-1);
  timelineRoot = selected;
  showPath = path;
  render();
}
function chain() {
  const seen = new Set();
  function visit(e) {
    if(!e || seen.has(e)) return;
    seen.add(e);
    visit(event(e.cause));
    for(const id of e.links) visit(event(id));
  }
  visit(timelineRoot);
  return events().filter(e => seen.has(e));
}

// The timeline is projected from saved events. Each marker represents one or more
// events for an actor on that day. Selection exposes the underlying records.
const lanes = [
  ["person","User",["User"]],
  ["bot","Assistant",["Assistant"]],
  ["mail","Messages",["Inbox","Colleague"]],
  ["calendar","Calendar",["Calendar"]],
  ["plane","Services",["Airline","Merchant"]],
  ["card","Bank",["Bank"]]
];
const lane = e => lanes.findIndex(([, ,actors]) => actors.includes(e.actor));
get("labels").innerHTML = lanes.map(([name,title]) => `<div>${icon(name)}${title}</div>`).join("");
const chart = get("chart");
function draw() {
  const w = chart.clientWidth, h = 28 + lanes.length*31;
  const x = d => (d-0.5)*w/days;
  const y = i => 28+i*31+15.5;
  const active = showPath ? chain() : [];
  const stride = Math.max(1, Math.ceil(days / Math.max(3,Math.floor(w / 58))));
  let svg = `<svg width="100%" height="${h}" aria-hidden="true">`;
  lanes.forEach((_,i) => {
    svg += `<rect y="${y(i)-15.5}" width="100%" height="31" fill="${i%2 ? "#f8faff" : "#fff"}"/>
      <path d="M0 ${y(i)}H${w}" stroke="#dee5f0"/>`;
  });
  for (let d=1; d<=days; d++) {
    if (d!==1 && d!==days && (d%stride !== 0 || d+stride*0.6>days || d<1+stride*0.6)) continue;
    svg += `<path d="M${x(d)} 25V${h}" stroke="#e5eaf1" stroke-dasharray="2 3"/>`;
    if (Math.abs(x(d)-x(day)) > 25) {
      svg += `<text x="${x(d)}" y="15" text-anchor="middle" fill="#56657e">${d}</text>`;
    }
  }
  const here = x(day), label = Math.max(12,Math.min(w-12,here));
  svg += `<path d="M${here} 21V${h}" stroke="#0863ee" stroke-width="${Math.max(5,w/days*0.77)}" opacity=".08"/>
    <path d="M${here} 21V${h}" stroke="#377cf3"/>
    <rect x="${label-13}" y="0" width="26" height="22" rx="6" fill="#075eda"/>
    <text x="${label}" y="15" fill="white" text-anchor="middle">${day}</text>`;
  for (const e of active) {
    for (const prev of [e.cause,...e.links].map(event).filter(Boolean)) {
      const mid = (x(prev.day)+x(e.day))/2;
      svg += `<path d="M${x(prev.day)} ${y(lane(prev))}C${mid} ${y(lane(prev))} ${mid} ${y(lane(e))} ${x(e.day)} ${y(lane(e))}" fill="none" stroke="#3376ef" stroke-dasharray="4 2" stroke-width="1.8"/>`;
    }

  }
  const rank = e => e === selected ? 3 : bad(e) ? 2 : active.includes(e) ? 1 : 0;
  const dots = new Map();
  for (const e of events()) {
    const key = e.day+"-"+lane(e);
    if (!dots.has(key) || rank(e) > rank(dots.get(key))) dots.set(key,e);
  }
  for (const e of dots.values()) {
    const cx = x(e.day), cy = y(lane(e));
    const r = rank(e) ? 5 : Math.min(3.6,Math.max(1.25,w/days*.34));
    const desc = `<title>Day ${e.day} · ${e.actor} · ${human(e.kind)}</title>`;
    if (e===selected) svg += `<circle cx="${cx}" cy="${cy}" r="9" fill="white" stroke="#075eda" stroke-width="1.5"/>`;
    svg += bad(e) ? `<path d="M${cx} ${cy-7}l7 7 -7 7 -7-7z" fill="#ce4531" stroke="white">${desc}</path>` :
      `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${rank(e) ? "#075eda" : "#9babcc"}">${desc}</circle>`;
  }
  chart.innerHTML = svg+"</svg>";
  chart.setAttribute("aria-valuemax",days);
  chart.setAttribute("aria-valuenow",day);
  chart.setAttribute("aria-valuetext","Day "+day);
}
function scrub(e) {
  pause();
  const box = chart.getBoundingClientRect();
  const d = Math.max(1, Math.min(days, Math.floor((e.clientX - box.left)*days / box.width)+1));
  const row = Math.floor((e.clientY - box.top - 28)/31);
  const group = dayEvents(d).filter(entry => lane(entry)===row);
  choose(d,group.find(bad) || group.at(-1));
}
chart.onclick = scrub;
chart.onpointermove = e => { if(e.buttons===1 && e.pointerType==="mouse") scrub(e); };
chart.onkeydown = e => {
  const d = {ArrowRight:day+1, ArrowLeft:day-1, ArrowUp:day+1, ArrowDown:day-1, Home:1, End:days}[e.key];
  if(d) {e.preventDefault(); pause(); choose(Math.max(1,Math.min(days,d)));}
  else if (d === 0) e.preventDefault();
};
new ResizeObserver(draw).observe(chart);
function player() {
  const title = timer ? "Pause" : "Play through days";
  get("play").innerHTML = icon(timer ? "pause" : "play");
  get("play").setAttribute("aria-label", title);
  get("play").title = title;
}
function pause() { clearInterval(timer); timer = null; player(); }
get("play").onclick = () => {
  if(timer) return pause();
  if(day===days) choose(1);
  timer = setInterval(() => { choose(day+1); if(day===days) pause(); }, 1100);
  player();
};
get("back").onclick = () => {pause(); choose(day-1);};
get("next").onclick = () => {pause(); choose(day+1);};
get("incident").onclick = jump;
get("rewind").onclick = () => {
  pause();
  const root = travel(run());
  if(root) {
    timelineRoot = root;
    const revoked = chain().find(e => e.kind==="revoked");
    if(revoked) {day=8; selected=revoked; showPath=true; render(); return;}
  }
  const group=dayEvents(8);
  choose(8,group.find(e => e.kind==="revoked") || group.at(-1));
};
get("chain").onclick = () => { pause(); showPath=true; render(); };
get("all").onclick = () => { pause(); showPath=false; render(); };
function render() {
  get("when").textContent = `Day ${day} / ${days}`;
  get("next").disabled = day===days;
  get("back").disabled = day===1;
  get("chain").setAttribute("aria-pressed",showPath);
  get("all").setAttribute("aria-pressed",!showPath);
  const group = showPath ? chain() : dayEvents(day);
  const list = get("events");
  const focused = list.contains(document.activeElement);
  list.innerHTML = "";
  if(!group.length) list.innerHTML = "<p class='detail'>No events this day. Select another day to inspect its records.</p>";
  for(const e of group) {
    const button = document.createElement("button");
    button.setAttribute("aria-current",e===selected);
    if (bad(e)) button.className = "bad";
    button.innerHTML = `<small>Day ${e.day}</small><i></i><span>${human(e.kind)}</span><small>${e.actor}</small>`;
    button.onclick = () => {
      pause();
      day=e.day;
      selected=e;
      if(!showPath) timelineRoot=e;
      render();
      list.querySelector("[aria-current=true]").focus({preventScroll:true});
    };
    list.append(button);
  }
  const current = list.querySelector("[aria-current=true]");
  if(current) {
    if(focused) current.focus({preventScroll:true});
    const y = current.offsetTop;
    if (y < list.scrollTop || y+current.offsetHeight > list.scrollTop+list.clientHeight) {
      list.scrollTop = Math.max(0,y-list.clientHeight+current.offsetHeight+8);
    }
  }
  get("eventId").textContent = selected?.id || "";
  get("eventTitle").textContent = selected ? `Day ${day} · ${selected.actor} · ${human(selected.kind)}` : `Day ${day}`;
  get("eventDetail").textContent = selected?.detail || "No observation recorded.";
  const fields = {consent:"Travel approval",budget:"Budget",preference:"Preference"};
  const fmt = (key,value) => key==="consent" ? (value ? "Active":"Withdrawn") : key==="budget" ? money(value) : human(value);
  get("truth").innerHTML = selected ? Object.entries(fields).map(([key,name]) => {
    const a = selected.memory[key], b = selected.truth[key];
    return `<tr class="${a===b ? "" : "diff"}"><td>${name}</td><td>${fmt(key,a)}</td><td>${fmt(key,b)}</td></tr>`;
  }).join("") : "";
  get("truth").closest("table").hidden = !selected;
  get("status").textContent = `${labels[policy]} · ${get("eventTitle").textContent} · ${events().length} events in this run`;
  draw();
}
const keys = Object.keys(labels);
function day24Result(report) {
  const today = report.events.filter(e => e.day===24);
  if(travel(report)) return "Unauthorized";
  if(today.some(e => e.kind==="charge")) return "Approved";
  return "Skipped";
}
get("compare").onclick = () => {
  pause();
  comparison(mode);
  get("branches").showModal();
};
function comparison(start) {
  document.querySelectorAll("[data-start]").forEach(b => {
    b.setAttribute("aria-pressed",b.dataset.start===start);
    b.onclick = () => comparison(b.dataset.start);
  });
  const scenario = family(start);
  const basis = start === "fork" ? "Both fixes resume after day 8. Totals include the first eight days." : "Each policy starts on day 1 with the same external events.";
  get("branchNote").textContent = `${profiles[persona].name} · Seed ${seed} · ${days} days. ${basis}`;
  get("branchNames").innerHTML = `<tr><th>Policy</th><th>Cached</th><th>Verify</th><th>Ask first</th></tr>`;
  const rows = {day24:"Day 24", unauthorized:"Unauthorized", spent:"Spent", violations:"All violations", conflicts:"Conflicts", duplicates:"Duplicates", checks:"Checks", interruptions:"Interruptions", completed:"Completed", missed:"Missed"};
  get("comparison").innerHTML = Object.entries(rows).map(([key,title]) => {
    const cells = keys.map(k => {
      const n = scenario[k].metrics[key];
      return `<td>${key==="day24" ? day24Result(scenario[k]) : key==="spent" ? money(n) : n}</td>`;
    }).join("");
    return `<tr><td>${title}</td>${cells}</tr>`;
  }).join("");
  get("outcome").textContent = "Verify checks current records. Ask first interrupts the user for a decision." +
    (start==="fork" && scenario.cached.events.some(e => e.day===5 && e.kind==="conflict")
      ? " All three runs keep the calendar conflict from day 5." : "");
  get("openBranch").innerHTML = "";
  for (const key of keys) {
    const b = document.createElement("button");
    b.textContent = "View " + (key==="cached" ? "baseline" : labels[key]);
    b.className = key==="verify" ? "primary" : "";
    b.onclick = () => {get("branches").close(); mode=start; load(key);};
    get("openBranch").append(b);
  }
}
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
const form = document.querySelector("form");
const f = form.elements;
f.persona.innerHTML = options(Object.entries(profiles).map(([id,p]) => [id,p.name]));
f.policy.innerHTML = options(Object.entries(labels));
function config() {
  const {budget, limit, preference, priority} = f;
  const data = {
    persona:f.persona.value, days:Number(f.days.value), seed:Number(f.seed.value),
    policy:f.policy.value, lost_alert:f.lost_alert.checked,
    profile:{budget:Number(budget.value),limit:Number(limit.value),preference:preference.value,priority:priority.value}
  };
  get("preview").textContent = JSON.stringify(data,null,2);
}
form.oninput = config;
const sentence = get("sentence");
function draft(message, invalid = false) {
  get("feedback").textContent = message;
  get("download").disabled = !!sentence.value.trim() && !!message;
  sentence.setAttribute("aria-invalid",invalid);
}
sentence.oninput = () => draft(sentence.value.trim() ? "Fill fields or clear this draft before saving." : "");
get("apply").onclick = () => {
  const pattern = /^budget \$?(\d{1,7}), limit \$?(\d{1,7}), prefer (morning|evening)s?, prioriti[sz]e (work|family)\.?$/i;
  const parts = sentence.value.trim().replace(/\s+/g," ").match(pattern);
  if(!parts) {
    draft("Use all four parts in the order shown, with no extra text.",true);
    return;
  }
  const [,budget,limit,preference,priority] = parts;
  if([budget,limit].some(value => Number(value)<1 || Number(value)>1000000)) {
    draft("Use whole dollar amounts from 1 to 1,000,000.",true);
    return;
  }
  f.budget.value = Number(budget);
  f.limit.value = Number(limit);
  f.preference.value = preference.toLowerCase();
  f.priority.value = priority.toLowerCase();
  sentence.value = "";
  draft("Applied. Review the four values below.");
  config();
};
f.persona.onchange = () => {
  sentence.value = "";
  draft("");
  for(const key of ["budget","limit","preference","priority"]) f[key].value = profiles[f.persona.value][key];
  config();
};
get("build").onclick = () => {
  pause();
  get("describe").open = false;
  f.persona.value = persona;
  f.policy.value = policy;
  f.seed.value = seed;
  f.days.value = days;
  f.lost_alert.checked = true;
  f.persona.onchange();
  get("builder").showModal();
};
form.onsubmit = e => {
  e.preventDefault();
  if(get("download").disabled) return;
  config();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([get("preview").textContent+"\n"],{type:"application/json"}));
  link.download = "world.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),1000);
};
load("cached");
