"use strict";
const $ = selector => document.querySelector(selector);
function element(tag, value, kind) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (kind) node.className = kind;
  return node;
}
const pad = n => String(n).padStart(2, "0");
const day = e => 1 + Math.floor(e.at_ms / 86400000);
const clock = e => new Date(e.at_ms % 86400000).toISOString().slice(11, 23);
const money = cents => "$" + Math.trunc(cents / 100) + (cents % 100 ? "." + pad(cents % 100) : "");
const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
const token = location.hash.slice(1);
let data, cursor, target, controller, timer;
const snapshot = window.SNAPSHOT;

async function load(id) {
  if (snapshot) {
    const start = Math.floor(((id ?? snapshot.count) - 1) / snapshot.pageSize) * snapshot.pageSize;
    const before = {...snapshot.before};
    for (let i = 0; i < start; i++) Object.assign(before, snapshot.events[i].changes);
    return {...snapshot, start, before, events: snapshot.events.slice(start, start + snapshot.pageSize)};
  }
  const path = "/api/runs/current" + (id ? "?event=" + id : "");
  const response = await fetch(path, {
    headers: {"X-Winnilab-Token": token}, signal: controller.signal,
  });
  if (!response.ok) throw Error("Unavailable");
  return response.json();
}

function playback(on) {
  clearTimeout(timer);
  timer = null;
  const label = on ? "Pause" : "Play";
  $("#play").ariaLabel = $("#play").title = label;
  $("#play path").setAttribute("d", on ? "M5 4h3v12H5zM12 4h3v12h-3z" : "M5 3v14l12-7z");
  if (on) timer = setTimeout(() => navigate(cursor + 1, true), 900);
}

async function navigate(id, playing = false) {
  playback(false);
  controller?.abort();
  controller = new AbortController();
  const {signal} = controller;
  target = id;
  $("main").setAttribute("aria-busy", "true");
  try {
    const next = await load(id);
    if (signal.aborted) return;
    const changed = !data || next.start !== data.start;
    data = next;
    cursor = target = id ?? next.count;
    $("main").hidden = false;
    $("#error").hidden = true;
    if (changed) renderPage();
    renderSelection();
    playback(playing && cursor < data.count);
  } catch (error) {
    if (signal.aborted) return;
    $("main").hidden = true;
    $("#error").hidden = false;
    $("#reason").textContent = "Could not load " + (id ? "event #" + id : "the timeline") +
      ". Retry the connection or restart the viewer and open the new session URL.";
  } finally {
    if (!signal.aborted) $("main").removeAttribute("aria-busy");
  }
}

function step(delta) {
  navigate(Math.min(data.count, Math.max(1, (target ?? cursor ?? data.start) + delta)));
}
$("#retry").onclick = () => navigate(target);
$("#prev").onclick = () => step(-1);
$("#next").onclick = () => step(1);
$("#previous-page").onclick = () => navigate(data.start);
$("#next-page").onclick = () => navigate(data.start + data.pageSize + 1);
$("#play").onclick = () => timer ? playback(false) : navigate(cursor === data.count ? 1 : cursor || 1, true);
$("#scrub").oninput = e => navigate(Number(e.target.value));
function clearSelection() {
  playback(false);
  controller?.abort();
  $("main").removeAttribute("aria-busy");
  cursor = target = null;
  renderSelection();
}
$("#clear").onclick = clearSelection;
document.addEventListener("keydown", e => {
  if ($("main").hidden || e.altKey || e.metaKey || e.ctrlKey) return;
  switch (e.key) {
    case "ArrowUp": case "ArrowLeft": step(-1); break;
    case "ArrowDown": case "ArrowRight": step(1); break;
    case "Home": navigate(1); break;
    case "End": navigate(data.count); break;
    case "Escape": clearSelection(); break;
    default: return;
  }
  e.preventDefault();
});

function summary(e) {
  const out = e.output;
  if (typeof out.rate_cents === "number") return money(out.rate_cents);
  if (typeof out.id === "string") return out.id;
  if (typeof out.key === "string") return out.key;
  if (typeof out.status === "string") return out.status;
  if (Object.hasOwn(out, "key")) return "key: null";
  return "—";
}
function eventButton(id, label, kind) {
  const button = element("button", label, kind);
  button.dataset.event = id;
  button.onclick = () => navigate(id);
  return button;
}
function renderPage() {
  const {count, start, status, request, events, quotes} = data;
  if (snapshot) $("#mode").textContent = "Offline · Read only";
  $("#scenario").textContent = data.scenario;
  $("#label").textContent = data.label === null ? "Neutral replay" : data.label;
  $("#hotel").textContent = request.hotel;
  $("#status").textContent = {fail: "Check failed", pass: "Check passed", inconclusive: "Inconclusive"}[status];
  $("#status").className = status;
  $("#description").textContent = "Book one room at " + money(request.limit_cents) + " or less." +
    (data.compatible ? "" : " Component versions differ. Inspection only.");
  $("#held").textContent = plural(data.held, "room");
  $("#saved").textContent = plural(data.saved, "receipt");
  $("#days").textContent = plural(quotes.length, "quote");
  $("#limit").textContent = money(request.limit_cents) + " limit";
  $("#rates").hidden = !quotes.length;
  $("#scrub").max = count;
  $("#count").textContent = count;
  $("#pager").hidden = count <= data.pageSize;
  $("#previous-page").disabled = !start;
  $("#next-page").disabled = start + events.length >= count;
  $("#page").textContent = (start + 1) + "–" + (start + events.length);
  $("#events").replaceChildren(...events.map(e => {
    const op = e.operation;
    const row = eventButton(e.id, undefined, "row");
    const kind = op === "process.exit" ? "exit" : op === "commit" ? "commit" : op === "quote" ? "quote" : "";
    row.append(element("code", pad(e.id)), element("code", pad(day(e))),
      element("code", clock(e), "time"), element("strong", op, "op " + kind),
      element("span", e.component), element("code", summary(e)));
    return row;
  }));
}
function renderSelection() {
  const event = cursor && data.events[cursor - 1 - data.start];
  $("#prev").disabled = cursor === 1;
  $("#next").disabled = cursor === data.count;
  $("#clear").hidden = !event;
  $("#position").textContent = (cursor ?? "–") + " / " + data.count;
  $("#scrub").value = cursor ?? data.start + 1;
  $("#stamp").textContent = event ? "Day " + day(event) + " · " + clock(event) : "No selection";
  const list = $("#events");
  list.querySelector("[aria-current]")?.removeAttribute("aria-current");
  if (event) {
    const row = list.children[cursor - 1 - data.start];
    row.setAttribute("aria-current", "true");
    const top = row.offsetTop, bottom = top + row.offsetHeight;
    if (top < list.scrollTop || bottom > list.scrollTop + list.clientHeight) {
      list.scrollTop = top - list.clientHeight / 2;
    }
  }
  drawChart();
  inspect(event);
}

function inspect(event) {
  const panel = $("#inspector");
  panel.replaceChildren();
  if (!event) {
    delete panel.dataset.event;
    const empty = element("p", "Select an event to inspect its state and causes.");
    empty.id = "empty";
    panel.append(empty);
    return;
  }
  panel.dataset.event = event.id;
  const before = {...data.before};
  for (const item of data.events) {
    if (item.id === cursor) break;
    Object.assign(before, item.changes);
  }
  const after = {...before, ...event.changes};
  panel.append(element("code", "#" + pad(cursor) + " · Day " + day(event) + " · " + clock(event)),
    element("h3", event.operation), element("span", event.component + " · " + event.provenance));
  if (data.reason && cursor === data.count) {
    const hint = element("p", data.reason);
    hint.id = "hint";
    panel.append(hint);
  }
  if (event.parents.length) {
    const causes = element("div", "Caused by", "causes");
    for (const id of event.parents) {
      const parent = data.events[id - 1 - data.start];
      causes.append(eventButton(id, "↖ #" + pad(id) + (parent ? " " + parent.operation : "")));
    }
    panel.append(causes);
  }
  if (Object.hasOwn(event.input, "key") || Object.hasOwn(event.output, "key")) {
    const keys = element("div", undefined, "keys-io");
    for (const side of ["input", "output"]) {
      const payload = event[side];
      if (Object.hasOwn(payload, "key")) {
        keys.append(element("span", side + ".key"), element("code", JSON.stringify(payload.key)));
      }
    }
    panel.append(keys);
  }
  const rooms = element("div");
  rooms.id = "rooms";
  rooms.append(element("h4", "Hotel ledger · " + plural(after.rooms.length, "room")));
  for (const room of after.rooms) {
    const line = element("div", undefined, "line");
    line.append(element("code", room.id), element("code", room.key), element("span", "", "spacer"),
      element("b", money(room.price_cents)));
    rooms.append(line);
  }
  const receipt = element("div", "Saved receipt", "line");
  receipt.id = "receipt";
  receipt.append(element("span", "", "spacer"), element("code", after.receipt ?? "None"));
  panel.append(rooms, receipt);
  const table = element("table");
  table.id = "state";
  const header = table.insertRow();
  for (const heading of ["State", "Before", "After"]) header.append(element("th", heading));
  for (const field of ["watch_key", "backup_key", "worker", "fault_fired", "rooms", "receipt"]) {
    const row = table.insertRow();
    row.insertCell().textContent = field;
    for (const state of [before, after]) {
      const value = state[field];
      row.insertCell().textContent = field === "rooms" ? value.length : JSON.stringify(value);
    }
    if (JSON.stringify(before[field]) !== JSON.stringify(after[field])) row.className = "changed";
  }
  panel.append(table);
  for (const [label, value] of [["Raw event", event], ["State before", before], ["State after", after]]) {
    const details = element("details");
    details.append(element("summary", label), element("pre", JSON.stringify(value, null, 2)));
    panel.append(details);
  }
}

function drawChart() {
  const plot = $("#plot");
  const width = plot.clientWidth;
  if (!width || !data?.quotes.length) return;
  const {quotes, markers, request} = data;
  const selected = cursor && day(data.events[cursor - data.start - 1]);
  const limit = request.limit_cents;
  const rates = quotes.map(q => q[1]);
  const low = Math.min(limit, ...rates), high = Math.max(limit, ...rates);
  const x = i => quotes.length === 1 ? width / 2 : 24 + i * (width - 48) / (quotes.length - 1);
  const y = rate => 140 - 90 * (rate - low) / (high - low || 1);
  function svg(tag, attrs, label) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (label != null) node.textContent = label;
    return node;
  }
  const chart = svg("svg", {width, height: 176, "aria-label": "Daily room quotes"});
  const gradient = svg("linearGradient", {id:"wash", x1:0, y1:0, x2:0, y2:1});
  for (const stop of [0,1]) gradient.append(svg("stop", {offset:stop, "stop-color":"#2884ff", "stop-opacity":stop ? .015 : .16}));
  chart.append(gradient);
  const last = quotes.length - 1;
  const line = quotes.map((q,i) => x(i) + "," + y(q[1])).join(" ");
  for (const h of [48,82,116,150]) chart.append(svg("path", {d:"M0 " + h + "H" + width, stroke:"#e9eef4"}));
  chart.append(svg("polygon", {points:x(0)+",150 "+line+" "+x(last)+",150", fill:"url(#wash)"}),
    svg("path", {d:"M0 "+y(limit)+"H"+width, stroke:"#6d89ad","stroke-dasharray":"4 4"}),
    svg("polyline", {points:line, stroke:"#0866ff", "stroke-width":2, fill:"none"}));
  const stride = Math.max(1, Math.ceil(quotes.length * 24 / width));
  const selectedIndex = quotes.findIndex(([d]) => d === selected);
  const points = new Map();
  quotes.forEach(([d,rate,id],i) => {
    points.set(d,i);
    const active = d === selected;
    const cx = x(i), cy = y(rate);
    if (active) chart.append(svg("path", {d:"M"+cx+" 32V150", stroke:"#0866ff", opacity:.5}));
    if (active || quotes.length <= width / 10) {
      chart.append(svg("circle", {cx,cy,r:active ? 5 : 3,stroke:"#0866ff",fill:active ? "#0866ff":"white"}));
    }
    if (active || (i % stride === 0 && (selectedIndex < 0 || Math.abs(cx - x(selectedIndex)) > 20))) {
      chart.append(svg("text", {x:cx, y:168, fill:active?"#005be8":"#55667b", "font-weight":active ? 700:400}, d));
    }
    if (active || (!i && (selectedIndex < 0 || x(selectedIndex) - cx > 50))) {
      chart.append(svg("text", {
        x:cx, y:cy-10, fill:"#144b9f", "font-weight":600,
        stroke:"white", "stroke-width":4, "stroke-linejoin":"round", "paint-order":"stroke"
      }, money(rate)));
    }
  });
  const overlay = svg("rect", {width,height:176,fill:"transparent", cursor:"pointer"});
  const at = e => Math.min(last, Math.max(0, Math.round(last * (e.clientX - plot.getBoundingClientRect().left - 24) / (width - 48))));
  overlay.onclick = e => navigate(quotes[at(e)][2]);
  overlay.onpointermove = e => {
    const [d,rate] = quotes[at(e)];
    $("#days").textContent = "Day " + d + " · " + money(rate);
  };
  overlay.onpointerleave = () => $("#days").textContent = plural(quotes.length, "quote");
  chart.append(overlay);
  let edge = -1;
  const names = {"watch.create":"Handoff", "watch.sync":"Backup sync",commit:"Reservation"};
  for (const [d,op,id] of markers) {
    if (!points.has(d)) continue;
    const cx = x(points.get(d));
    const label = data.label === null ? op : names[op];
    const w = 18 + label.length * 6.4, left = Math.min(width - w, Math.max(0, cx - w/2));
    if (left < edge) continue;
    edge = left + 4;
    const marker = svg("g", {cursor:"pointer", role:"button", tabindex:0, "aria-label":"Day "+d+" "+label});
    marker.append(svg("path", {d:"M"+cx+" 22V"+(y(rates[points.get(d)])-20),stroke:"#a8c8f8"}),
      svg("rect",{x:left,y:1,width:w,height:22,rx:5,fill:"#eaf2ff"}),
      svg("text",{x:left+w/2,y:16,fill:"#0054d9","font-weight":600},label));
    marker.onclick = () => navigate(id);
    marker.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); navigate(id); } };
    chart.append(marker);
  }
  plot.replaceChildren(chart);
}
new ResizeObserver(drawChart).observe($("#plot"));
navigate();
