"use strict";
const $ = selector => document.querySelector(selector);
const el = (tag, value, kind) => {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (kind) node.className = kind;
  return node;
};
const names = {original:"Original", shared:"Shared", reconcile:"Reconcile"};
const descriptions = {original:"New key", shared:"Same key", reconcile:"Ledger first"};
const ms = n => n + " ms";
const interval = (a,b) => a === b ? ms(a) : a + "–" + ms(b);
const money = n => "$" + (n / 100).toFixed(n % 100 ? 2 : 0);
const sample = window.SAMPLE;
let current, active, arrival, origin, initial;
let revision = 0;
const reject = reason => { throw Error(reason); };
const object = value => value !== null && typeof value === "object" && !Array.isArray(value);

function fields(obj, path, list) {
  if (!object(obj)) reject(path + " must be a JSON object.");
  const required = list.split(" ");
  for (const key of required) {
    if (!Object.hasOwn(obj, key)) reject(path + "." + key + " is required.");
  }
  if (Object.keys(obj).length !== required.length) reject("Unexpected field in " + path + ".");
}

function validate(caller, ledger, settings) {
  fields(caller, "caller", "id amount_cents timeout_ms returned_ms receipt");
  fields(ledger, "ledger", "id retry original");
  fields(ledger.retry, "ledger.retry", "at_ms amount_cents receipt");
  fields(ledger.original, "ledger.original", "earliest_ms latest_ms amount_cents receipt");
  fields(settings, "settings", "ttl_ms deadline_ms");
  for (const [path,record] of Object.entries({caller,ledger})) {
    if (typeof record.id !== "string" || !/^[a-z][a-z0-9-]{0,39}$/.test(record.id)) {
      reject(path + ".id must be a lowercase request identifier of up to 40 characters.");
    }
  }
  const records = {caller,"ledger.retry":ledger.retry, "ledger.original":ledger.original,settings};
  for (const [path,record] of Object.entries(records)) {
    for (const [field,value] of Object.entries(record)) {
      if (field === "receipt") {
        if (typeof value !== "string" || !/^R-[1-9][0-9]{0,3}$/.test(value)) {
          reject(path + ".receipt must be R-1 through R-9999.");
        }
      } else if (field !== "id" && (!Number.isInteger(value) || value < 1 || value > 1000000)) {
        reject(path + "." + field + " must be an integer from 1 to 1,000,000.");
      }
    }
  }
  if (caller.timeout_ms <= 10) reject("caller.timeout_ms must be greater than 10.");
  if (settings.deadline_ms <= caller.timeout_ms) reject("Deadline must exceed the " + ms(caller.timeout_ms) + " timeout.");
  const width = ledger.original.latest_ms - ledger.original.earliest_ms + 1;
  if (width < 1 || width > 1001) reject("Latest must be between the earliest arrival and 1,000 ms later.");
}

// The retry and the original can arrive in either order after an empty lookup.
// At exactly one lifetime apart the second arrival sees an expired key.
function outcome(name, t, caller, settings) {
  const {deadline_ms:d,ttl_ms:ttl} = settings;
  if (name === "reconcile" && t <= d) return {returned:d, failed:false, found:true};
  const returned = (name === "reconcile" ? d : caller.timeout_ms) + 10;
  const failed = name === "original" || Math.abs(t - returned) >= ttl;
  return {returned,failed,found:false};
}

function summarize(name, first, last, caller, settings) {
  let failed = 0, latest = 0;
  const ranges = [];
  for (let t = first; t <= last; t++) {
    const result = outcome(name,t,caller,settings);
    latest = Math.max(latest, result.returned);
    if (result.failed) {
      failed++;
      const previous = ranges.at(-1);
      if (previous && previous[1] + 1 === t) previous[1] = t;
      else ranges.push([t,t]);
    }
  }
  return {passed:last-first+1-failed, failed, first_failure_ms:ranges[0]?.[0] ?? null,
    max_return_ms:latest, failure_ranges:ranges};
}

function build(caller, ledger, settings) {
  validate(caller,ledger,settings);
  const at = caller.timeout_ms + 10;
  const {retry,original} = ledger;
  const conflicts = [];
  const check = (field, ok) => { if (!ok) conflicts.push(field); };
  check("ledger.id",ledger.id === caller.id);
  check("caller.returned_ms",caller.returned_ms === at);
  check("caller.receipt",caller.receipt === "R-1");
  check("ledger.retry.at_ms",retry.at_ms === at);
  check("ledger.retry.amount_cents",retry.amount_cents === caller.amount_cents);
  check("ledger.retry.receipt",retry.receipt === "R-1");
  check("ledger.original.amount_cents",original.amount_cents === caller.amount_cents);
  check("ledger.original.receipt",original.receipt === "R-2");
  check("ledger.original.latest_ms",original.latest_ms > at);
  const first = Math.max(original.earliest_ms,at + 1), last = original.latest_ms;
  const report = {tested:last-original.earliest_ms+1,matched:0,first_ms:null,last_ms:null,conflicts,strategies:{}};
  if (!conflicts.length) {
    Object.assign(report,{matched:last-first+1,first_ms:first,last_ms:last});
    for (const name in names) report.strategies[name] = summarize(name,first,last,caller,settings);
  }
  return {version:1,caller,ledger,settings,report};
}

function rebuild() {
  revision++;
  $("#import-note").hidden = true;
  const read = id => /^\d+$/.test($(id).value) ? Number($(id).value) : NaN;
  const {caller,ledger} = current;
  const original = {...ledger.original,earliest_ms:read("#earliest"),latest_ms:read("#latest")};
  try {
    current = build(caller,{...ledger,original},{ttl_ms:read("#ttl"),deadline_ms:read("#deadline")});
  } catch (error) {
    $("#error").textContent = error.message;
    $("#error").hidden = false;
    $("#results").hidden = $("#conflicts").hidden = $(".evidence").hidden = $(".coverage").hidden = true;
    $("#export").disabled = true;
    return;
  }
  render();
}

function setInputs(data, source) {
  revision++;
  initial = data;
  current = data;
  origin = source;
  active = "reconcile";
  arrival = 370;
  $("#earliest").value = data.ledger.original.earliest_ms;
  $("#latest").value = data.ledger.original.latest_ms;
  $("#ttl").value = data.settings.ttl_ms;
  $("#deadline").value = data.settings.deadline_ms;
  $("#import-note").hidden = true;
  render();
}

function render() {
  const {caller:c,ledger:l,report:r} = current;
  const {retry,original} = l;
  $("#error").hidden = true;
  $(".evidence").hidden = $(".coverage").hidden = false;
  $("#export").disabled = false;
  $("#request-id").textContent = c.id;
  const edited = !equal(current.ledger,initial.ledger) ? " · Edited arrival window" :
    !equal(current.settings,initial.settings) ? " · Edited policy" : "";
  $("#source").textContent = origin + edited + " · One refund requested";
  $("#matched").textContent = r.matched;
  $("#tested").textContent = r.tested;
  $("#caller-facts").textContent = money(c.amount_cents) + " requested · " + c.receipt + " returned at " + ms(c.returned_ms);
  $("#caller-detail").textContent = "Timeout at " + ms(c.timeout_ms) + ". Retry sent with a new key.";
  $("#ledger-facts").textContent = retry.receipt + " at " + ms(retry.at_ms) + " · " +
    original.receipt + " at " + interval(original.earliest_ms,original.latest_ms);
  $("#ledger-detail").textContent = money(retry.amount_cents) + " retry + " + money(original.amount_cents) +
    " original · " + money(retry.amount_cents + original.amount_cents) + " posted";
  $("#results").hidden = !r.matched;
  $("#conflicts").hidden = !!r.matched;
  if (!r.matched) {
    $("#conflicts ul").replaceChildren(...r.conflicts.map(path => el("li",path)));
    return;
  }
  $("#window").textContent = interval(r.first_ms, r.last_ms);
  $("#scope").textContent = (r.tested > r.matched ?
    (r.tested-r.matched) + " arrival times excluded. The retry must post first. " : "") +
    "Counts cover matching milliseconds only. They do not estimate probability.";
  $("#arrival").min = r.first_ms;
  $("#arrival").max = r.last_ms;
  $("#arrival").disabled = r.matched === 1;
  const tickCount = Math.min(5, r.matched);
  $("#ticks").replaceChildren(...Array.from({length:tickCount},(_,i) =>
    el("span",Math.round(r.first_ms + i*(r.matched-1) / Math.max(1,tickCount-1)))));
  $("#bands").replaceChildren(...Object.keys(names).map(makeBand));
  select(active, arrival);
}

function makeBand(name) {
  const {first_ms:first,last_ms:last,matched,strategies} = current.report;
  const result = strategies[name];
  const button = el("button",null,"row band");
  button.id = name;
  button.setAttribute("aria-label", names[name] + ", " + descriptions[name] + ". " +
    result.passed + " pass, " + result.failed + " fail. Latest return " + ms(result.max_return_ms));
  const label = el("span",null,"strategy");
  label.append(el("strong",names[name]),el("small",descriptions[name]));
  const track = el("span",null,"track");
  let start = first;
  function segment(a,b,fails) {
    if (a > b) return;
    const width = b - a + 1;
    const stripe = el("span",null,fails ? "unsafe" : "safe");
    stripe.style.width = (100 * width / matched) + "%";
    stripe.title = interval(a,b) + (fails ? " · Fail" : " · Pass");
    track.append(stripe);
  }
  for (const [a,b] of result.failure_ranges) {
    segment(start,a-1,false);
    segment(a,b,true);
    start = b+1;
  }
  segment(start,last,false);
  const stat = (key,value) => {
    const span = el("span",value,key);
    span.id = name + "-" + key;
    return span;
  };
  button.append(label,track,stat("passed",result.passed),stat("failed",result.failed),stat("max",ms(result.max_return_ms)));
  button.onclick = e => {
    const box = track.getBoundingClientRect();
    const point = e.detail && e.target.closest(".track") ?
      first + Math.floor((e.clientX-box.left)*matched / box.width) : arrival;
    select(name,point);
  };
  return button;
}

function select(name,t) {
  revision++;
  const {first_ms,last_ms,matched,strategies} = current.report;
  active = name;
  arrival = Math.max(first_ms,Math.min(t,last_ms));
  for (const band of document.querySelectorAll(".band")) band.setAttribute("aria-pressed",band.id === name);
  $("#arrival").value = arrival;
  $("#arrival").setAttribute("aria-valuetext", ms(arrival));
  $("#cursor").textContent = ms(arrival);
  $("#prev").disabled = arrival === first_ms;
  $("#next").disabled = arrival === last_ms;
  $("#bands").style.setProperty("--point",(100 * (arrival-first_ms+.5) / matched) + "%");
  const {failure_ranges:ranges,first_failure_ms:first,failed} = strategies[name];
  $("#boundary-title").textContent = names[name] + " · " + failed + (failed === 1 ? " failure" : " failures");
  $("#range-summary").textContent = failed ?
    "Fails at " + ranges.map(([a,b]) => interval(a,b)).join(" and ") + ", inclusive." :
    "All matching arrivals pass within this evidence window.";
  $("#first-failure").disabled = !failed;
  $("#first-failure").textContent = failed ? "First failure · " + ms(first) : "No counterexample";
  displayFix();
  inspect();
}

function displayFix() {
  const {report,settings,caller} = current;
  const {first_ms:first,last_ms:last,strategies} = report;
  const summary = strategies[active];
  $(".repair").hidden = !summary.failed;
  if (!summary.failed) return;
  const name = active === "shared" ? "shared" : "reconcile";
  const next = {...settings};
  let action;
  if (name === "shared") {
    next.ttl_ms = last - (caller.timeout_ms + 10) + 1;
    action = "Set lifetime to " + ms(next.ttl_ms);
  } else {
    if (strategies.reconcile.failed) {
      // Try a round deadline that covers the latest arrival. Very short lifetimes
      // can open a second failure band before the retry. Recheck the whole window.
      const target = last - 10 - settings.ttl_ms + 1;
      next.deadline_ms = Math.min(last, Math.max(settings.deadline_ms+1,Math.ceil(target/50)*50));
      if (summarize(name,first,last,caller,next).failed) next.deadline_ms = last;
    }
    action = (active === "original" ? "Reconcile at " : "Set deadline to ") + ms(next.deadline_ms);
  }
  const candidate = summarize(name,first,last,caller,next);
  $("#tradeoff").textContent = "Would pass " + report.matched + " of " + report.matched +
    ". Latest return " + summary.max_return_ms + " → " + ms(candidate.max_return_ms) + ".";
  $("#fix").textContent = action;
  $("#fix").onclick = () => {
    active = name;
    $("#ttl").value = next.ttl_ms;
    $("#deadline").value = next.deadline_ms;
    rebuild();
    $("#arrival").focus({preventScroll:true});
  };
}

function inspect() {
  const {caller,settings} = current;
  const {returned,failed,found} = outcome(active,arrival,caller,settings);
  const trace = $("#trace");
  trace.replaceChildren();
  function event(at,text,kind) {
    const row = el("li",null,kind);
    row.append(el("code",ms(at)),el("span",text));
    trace.append(row);
  }
  const {deadline_ms:d,ttl_ms:ttl} = settings;
  const probe = $("#inspector");
  Object.assign(probe.dataset,{handler:active,arrival});
  $("#probe-title").textContent = names[active] + " at " + ms(arrival);
  $("#status").className = failed ? "fail" : "pass";
  $("#status").textContent = failed ? "Fail" : "Pass";
  event(caller.timeout_ms, active === "reconcile" ? "Timeout. Wait for the ledger check." : "Timeout. Send the retry.");
  let receipt = "R-1";
  if (found) {
    $("#explanation").textContent = "The original posts by the deadline. The ledger still holds its receipt even if the key expires.";
    event(arrival,"Original posts R-1.","posted");
    event(d,"Lookup finds R-1. Return without retrying.","posted");
  } else {
    if (active === "reconcile") event(d,"No refund yet. Send the retry.");
    const earlier = Math.min(arrival,returned), later = Math.max(arrival,returned);
    const originalFirst = arrival <= returned;
    const expiry = earlier + ttl;
    if (active === "original") {
      $("#explanation").textContent = "The retry uses a different key. The late original can post a second refund.";
    } else {
      $("#explanation").textContent = "The same key is used " + ms(later-earlier) + " apart. " +
        (failed ? "It expires at " + ms(expiry) + ", before or at the second arrival." :
          "It is valid until " + ms(expiry) + ", so the second arrival reuses R-1.");
    }
    event(earlier,originalFirst ? "Original posts R-1." : "Retry posts R-1. Caller receives R-1.","posted");
    if (failed && active !== "original") event(expiry,"Key expires. R-1 remains posted.","expiry");
    if (originalFirst && failed) receipt = "R-2";
    const second = originalFirst ? "Retry" : "Original";
    event(later,second + (failed ? " posts R-2." : " reuses R-1.") +
      (originalFirst ? " Caller receives " + receipt + "." : ""),failed ? "extra" : "posted");
  }
  $("#outcome").replaceChildren(el("b",money(caller.amount_cents * (failed ? 2 : 1)) + " posted"),
    el("span","Returned " + receipt + " at " + ms(returned)));
}

$("#first-failure").onclick = () => select(active,current.report.strategies[active].first_failure_ms);
$("#prev").onclick = () => select(active,arrival-1);
$("#next").onclick = () => select(active,arrival+1);
$("#arrival").oninput = e => select(active,Number(e.target.value));
$("#reset").onclick = () => setInputs(build(sample.caller,sample.ledger,sample.settings),"Synthetic example");
for (const input of document.querySelectorAll(".inputs input")) input.oninput = rebuild;

// JSON.parse checks the grammar but discards duplicate keys and number spelling.
// Inspect tokens as well, before using any values from the file.
async function read(file) {
  if (file.size > 65536) reject("Each JSON file must fit within 64 KiB.");
  let text, value;
  try {
    text = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
    value = JSON.parse(text);
  } catch {
    reject("Choose valid UTF-8 JSON files.");
  }
  const stack = [];
  for (const match of text.matchAll(/"(?:[^"\\]|\\.)*"|[{}\[\]]|-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?/g)) {
    const token = match[0];
    if (token === "{" || token === "[") {
      stack.push(new Set());
      if (stack.length > 32) reject("JSON nesting is too deep.");
    } else if (token === "}" || token === "]") {
      stack.pop();
    } else if (token[0] === '"') {
      if (/^\s*:/.test(text.slice(match.index + token.length))) {
        const key = JSON.parse(token), keys = stack.at(-1);
        if (keys.has(key)) reject("Duplicate JSON key. Each field must appear only once.");
        keys.add(key);
      }
    } else if (/[eE.]/.test(token) || !Number.isSafeInteger(Number(token))) {
      reject("Use plain JSON integers without decimals or exponents.");
    }
  }
  return value;
}

function equal(a,b) {
  if (a === b) return true;
  if (Array.isArray(a)) return Array.isArray(b) && a.length === b.length && a.every((v,i) => equal(v,b[i]));
  return object(a) && object(b) && Object.keys(a).length === Object.keys(b).length &&
    Object.keys(a).every(key => Object.hasOwn(b,key) && equal(a[key],b[key]));
}

function verify(inputs) {
  if (inputs.length === 1) {
    const saved = inputs[0];
    fields(saved,"handoff","version caller ledger settings report");
    if (saved.version !== 1) reject("Expected a version 1 handoff.");
    const data = build(saved.caller,saved.ledger,saved.settings);
    if (!equal(saved.report,data.report)) reject("Handoff report differs from the recalculated result.");
    return data;
  }
  const caller = inputs.find(o => object(o) && Object.hasOwn(o,"timeout_ms"));
  const ledger = inputs.find(o => object(o) && Object.hasOwn(o,"original"));
  if (!caller || !ledger || caller === ledger) reject("Select one caller record and one ledger record.");
  return build(caller,ledger,{ttl_ms:150,deadline_ms:Number.isInteger(caller.timeout_ms) ?
    Math.max(400,caller.timeout_ms+1) : 400});
}

$("#open").onclick = () => $("#file").click();
$("#file").onchange = async event => {
  const files = Array.from(event.target.files);
  event.target.value = "";
  if (!files.length) return;
  const note = $("#import-note");
  const opening = revision;
  $("#open").disabled = true;
  try {
    if (files.length > 2) reject("Select exactly two records or one handoff.");
    const data = verify(await Promise.all(files.map(read)));
    if (opening !== revision) {
      note.textContent = "Selection changed while reading. Open the files again to replace this case.";
      return;
    }
    setInputs(data,files.length === 1 ? "Imported handoff" : "Imported records");
    note.textContent = files.length === 1 ? "Verified every field against the browser model." :
      "Loaded both records. Check the policy settings before exporting.";
  } catch (error) {
    note.textContent = "Import rejected. " + error.message + " The existing case is unchanged.";
  } finally {
    note.hidden = false;
    $("#open").disabled = false;
  }
};

function download(data,filename) {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data)],{type:"application/json"}));
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),30000);
}
$("#caller-file").onclick = () => download(sample.caller,"caller.json");
$("#ledger-file").onclick = () => download(sample.ledger,"ledger.json");
$("#export").onclick = () => download(current,"evidence.json");
$("#reset").click();
