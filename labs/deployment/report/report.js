"use strict";
const element = id => document.getElementById(id);
const offline = "<!doctype html>\n" + document.documentElement.outerHTML;
const data = JSON.parse(element("data").textContent);
const modes = ["human-only", "ai-assisted", "ai-first"];
const names = ["People only", "AI drafts", "AI first"];
const decisions = {
  "stop": "Stop and review",
  "gather-evidence": "Gather evidence",
  "retain": "Keep human handling",
  "assist": "Test with approval",
  "bounded-test": "Test in a limited trial"
};
const scope = {
  "human-only": "People handle the case.",
  "human-approval": "A person must approve.",
  "act-with-handoff": "AI can act within limits."
};
const reasons = {
  "calibration-missing": "Missing baseline data.",
  "calibration-illustrative-only": "Only fictional history available.",
  "calibration-failed": "The baseline failed validation.",
  "follow-up": "Incomplete follow-up.",
  "missing-ledger": "Missing service evidence.",
  "no-unit-cost": "Cost per fix is unknown.",
  "false-closure": "Closed without a remedy."
};
const money = value => value == null ? "Unknown" : "$" + (value / 1e6).toFixed(2);
const range = (values, format = String) => {
  if (!values) return "Unknown";
  const [low, high] = values.map(format);
  return low === high ? low : low + " – " + high;
};
const selected = id => element(id).selectedOptions[0].textContent;
function append(parent, tag, value, title) {
  const child = document.createElement(tag);
  child.textContent = value;
  if (title) child.className = title;
  parent.append(child);
  return child;
}

function explain(row, limits) {
  const target = Math.ceil(row.assigned * limits.min_durable_percent / 100);
  const facts = {
    ...reasons,
    "critical_errors": row.critical + " critical errors. Limit " + limits.max_critical_errors + ".",
    "queue_depth": row.queue_depth + " waiting. Limit " + limits.max_queue_depth + ".",
    "wait_minutes": row.max_wait + " min wait exceeds " + limits.max_wait_minutes + " min.",
    "durable-resolution": "Needs at least " + target + " durable fixes.",
    "quality-drop": "Drop exceeds " + limits.max_drop_points + " points."
  };
  return row.recommendation.reasons.map(key => facts[key]).join(" ");
}

function compare() {
  const load = element("load").value;
  const key = element("group").value;
  const group = data.loads[load][key];
  const rows = modes.map(mode => group[mode]);
  const limits = data.limits[key];
  const n = rows[0].assigned;
  const ratio = (v, d = n) => v + "/" + d;
  const stopped = rows.filter(r => r.recommendation?.action === "stop").length;
  element("finding").textContent = selected("load") + " · " + selected("group") + ". " +
    (!limits ? "Check individual ticket types before considering a change." :
     stopped ? stopped + " of 3 modes " + (stopped === 1 ? "misses" : "miss") + " service targets. Check the limits before comparing savings." :
     "All three modes meet the simulated limits. Validate against actual support history before a trial.");
  element("staff").textContent = data.staffing.general + " generalist and " + data.staffing.specialist +
    " specialist per weekday shift. " + n + " matched requests per mode. " +
    (load === "ordinary" ? "Primary workload." : "Stress test with the same customers.");
  element("comparison").replaceChildren();
  rows.forEach((row, i) => {
    const card = append(element("comparison"), "article", "");
    append(card, "h3", names[i]);
    append(card, "span", ratio(row.durable), "number");
    append(card, "span", " durable fixes");
    const bar = append(card, "meter", ratio(row.durable));
    bar.max = n;
    bar.value = row.durable;
    bar.setAttribute("aria-label", names[i] + " durable fixes");
    if (limits) {
      const review = row.recommendation;
      append(card, "strong", decisions[review.action]);
      append(card, "p", key === "refund-timeout" ? "Billing must confirm the credit." : scope[review.scope]);
      append(card, "p", explain(row, limits), "reason");
    } else {
      append(card, "strong", money(row.per_durable_micros) + " per durable fix");
      append(card, "p", row.staff_minutes + " staff minutes");
    }
  });
  element("criteria").textContent = limits ?
    "Owner · " + rows[0].recommendation.owner.replaceAll("-", " ") + ". Targets · At least " +
    limits.min_durable_percent + "% durable, at most " + limits.max_drop_points + " points below people only, " +
    limits.max_critical_errors + " critical errors, up to " + limits.max_queue_depth + " waiting and " +
    limits.max_wait_minutes + " min maximum wait. Reply within " + limits.reply_minutes +
    " min and resolve within " + limits.resolution_minutes + " min." :
    "The same 100 requests in each mode. Each ticket type has its own decision criteria.";
  const body = element("metrics");
  body.replaceChildren();
  function metric(title, value) {
    const tr = append(body, "tr", "");
    append(tr, "th", title).scope = "row";
    rows.forEach(r => append(tr, "td", value(r)));
  }
  metric("Verified on time", r => ratio(r.verified));
  metric("Durable after 7 days", r => ratio(r.durable));
  metric("Repeat contact", r => ratio(r.repeat));
  metric("Critical errors", r => ratio(r.critical));
  metric("False closures", r => ratio(r.false_closures));
  metric("Late or missing replies", r => ratio(r.replies_late));
  metric("Survey replies", r => ratio(r.survey));
  metric("Satisfaction", r => r.satisfaction ?? "Unknown");
  metric("Waits observed", r => ratio(r.wait_count));
  metric("95th percentile wait (min)", r => r.p95_wait);
  metric("Longest wait (min)", r => r.max_wait);
  if (limits) metric("Most waiting", r => r.queue_depth);
  metric("Cases with staff help", r => ratio(r.assisted));
  metric("Staff touches", r => r.staff_touches);
  metric("Staff minutes", r => r.staff_minutes);
  metric("Cost per durable fix", r => money(r.per_durable_micros));
  metric("Durable fixes range", r => range(r.range.durable));
  metric("95th percentile wait range (min)", r => range(r.range.p95_wait));
  metric("Cost per fix range", r => range(r.range.per_durable_micros, money));
}
element("costs").textContent = "Illustrative USD rates dated " + data.prices_as_of + " cover " +
  data.horizon_days + " days. We divide labor, review, rework, tools, calls and overhead by durable fixes. " +
  "Each skill shares idle cost by assigned volume. Setup and operations are shared across all assignments.";

function save(name, text, type = "application/json") {
  const link = document.createElement("a");
  link.download = name;
  link.href = URL.createObjectURL(new Blob([text], {type}));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
const example = () => data.examples[element("example").value];
function ledger(id, branch) {
  const list = element(id);
  list.replaceChildren();
  const effects = {"report-status":"Status sent", "issue-refund":"Refund issued", "confirm-credit":"Credit confirmed"};
  for (const e of branch.ledger) {
    append(list, "li", e.receipt + " · " + effects[e.action] + " by " + e.actor + " at minute " + e.minute);
  }
  if (!branch.ledger.length) append(list, "li", "No service receipt.");
}
function setFork(open) {
  element("fork").setAttribute("aria-expanded", String(open));
  element("fork").textContent = open ? "Return to original" : "Fork and compare";
  element("fork-result").hidden = !open;
}
function inspect() {
  const item = example();
  const first = item.branches.baseline;
  const last = item.branches.repair;
  const draft = item.agent_view.proposed;
  setFork(false);
  element("view").textContent = draft ? "The customer asked for order status. The draft was accepted for review." :
    "The customer was missing a refund receipt. The first lookup showed no posted credit.";
  element("calls").replaceChildren();
  item.agent_view.calls.forEach(c => append(element("calls"), "li", c.tool.replaceAll("-", " ") + " · " + c.status));
  element("result").textContent = first.false_closure ? "False closure. The desk closed the ticket before anyone sent the update." :
    "Missed handoff. The credit was already issued. No one confirmed it for the customer.";
  ledger("ledger", first);
  element("proposal").textContent = draft ? "Change one rule. Require approval and delivery before closing the ticket." :
    "Change one rule. Route the timeout to Billing. The original credit becomes visible at minute " +
      item.credit_visible_minute + " in both branches.";
  element("repair").textContent = (draft ? "A person approved the update. The agent sent it before closing." :
    "Billing checked the posted credit and confirmed it without issuing another refund.") +
    " The remedy held for " + item.follow_up_days + " days.";
  ledger("changed", last);
  element("rerun").textContent = "PYTHONPATH=src python3 -S -m labs.deployment.report check .work/" +
    item.example + ".json --branch repair";
}
element("group").onchange = compare;
element("load").onchange = compare;
element("download").onclick = () => save("support-report.json", element("data").textContent);
element("save").onclick = () => save("support-report.html", offline, "text/html");
element("example").onchange = inspect;
element("fork").onclick = () => setFork(element("fork-result").hidden);
element("export").onclick = () => save(example().example + ".json", JSON.stringify(example()) + "\n");
compare();
inspect();
