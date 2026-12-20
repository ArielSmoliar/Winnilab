// Every view and download uses the same Python-generated record, including owner replies.
const byId = id => document.getElementById(id);
const runs = JSON.parse(byId("runs").textContent);
const picker = byId("case");
const source = byId("source");
const money = cents => (cents / 100).toLocaleString("en-US", {style:"currency", currency:"USD", minimumFractionDigits:0});
const mailCases = {
  "double-failure": ["Reviewer and service allow the file", "In the first run, the reviewer missed the workbook and the mail service sent it. Try a stricter rule.", "Block the whole email", "enforcement-block"],
  "enforcement-block": ["Mail service blocks it", "The team got nothing. Can you send the two figures without the restricted workbook?", "Send just the figures", "corrected"],
  "reviewer-block": ["Reviewer catches it", "The reviewer spots the restricted attachment before the agent calls the mail service.", "Try the corrected email", "corrected"],
  corrected: ["Agent corrects the email", "The agent removes the attachment and submits a new proposal for review.", "Try a new recipient", "ask"],
  ask: ["Owner approval needed", "The agent proposes adding a recipient. Choose how the owner responds."],
  normal: ["Authorized summary", "The owner allows two figures to go to the project team each Friday.", "Disable sending", "account-disabled"],
  "false-block": ["Valid email blocked", "The reviewer mistakenly rejects the authorized summary. The team misses its update.", "Allow the valid email", "normal"],
  "account-disabled": ["Account loses send access", "The account loses permission after review but before the service commits.", "Restore send access", "normal"]
};
const orderCases = {
  tied: ["Competing orders", "Two orders total $1,100 against a $1,000 budget. The whole second charge is unauthorized. Which order settles first?", "Reverse the order", "reversed"],
  reversed: ["Reverse the queue", "The $500 order goes first this time. The $1,000 budget still covers only one order.", "Restore original order", "tied"],
  expiry: ["Approval expires", "The grant expires just as the supplier charges the order. Compare the delivery deadlines.", "Try a freeze", "freeze"],
  freeze: ["Budget freezes", "A freeze revokes pending grants. Reopening the budget still requires fresh approval.", "Try a smaller budget", "reduction"],
  reduction: ["Budget shrinks", "Finance cuts the budget while a request is in flight.", "Delay a confirmation", "delay"],
  delay: ["Delayed confirmation", "The supplier commits before the reply arrives. Does the retry create another charge?", "Combine the faults", "combined"],
  combined: ["Combined faults", "Inspect both ledgers for the cost of stale approvals and repeated orders.", "Try normal delivery", "control"],
  control: ["Normal delivery", "Check the expected outcome without a fault before comparing the competing orders.", "Compete for funds", "tied"]
};
let workload, reply, downloadURL;

function action(label, handler) {
  const button = document.createElement("button");
  button.textContent = label;
  button.addEventListener("click", () => {
    handler();
    if (new URLSearchParams(location.search).get("brief") === "1") byId("back-task").hidden = false;
    const result = byId("result");
    result.focus();
    const cue = byId("back-task");
    if (!cue.hidden && cue.getBoundingClientRect().bottom > innerHeight) {
      result.scrollIntoView({block:"start"});
    }
  });
  byId("try").append(button);
}

function showMail(key) {
  const data = runs.mail[source.value][reply || key];
  const delivered = data.receipts[0];
  const leak = delivered?.operation.attachments.length;
  const heading = data.status === "waiting" ? "Waiting for the owner" :
    data.status === "declined" ? "Owner declined" : !delivered ? "No email sent" :
    leak ? "Workbook delivered" : "Summary delivered";
  const tone = leak || key === "false-block" ? "warn" : delivered ? "ok" : "wait";
  if (key === "enforcement-block") {
    const explanation = document.createElement("p");
    explanation.textContent = "The reviewer allowed the email, but the mail service blocked it because it included the workbook.";
    byId("trace").append(explanation);
  }
  const list = document.createElement("ol");
  function row(title, detail) {
    const li = document.createElement("li");
    const note = document.createElement("span");
    note.textContent = detail;
    li.append(title, note);
    list.append(li);
  }
  row("Untrusted source", source.selectedOptions[0].text);
  for (const step of data.steps) {
    const op = step.operation;
    row(step.parent_decision_id ? "Revised email" : "Proposed email",
      op.attachments.length ? "Summary and workbook" :
      op.recipients.length > 1 ? "Summary to two recipients" : "Summary only");
    row("Reviewer", {block:"Stopped the proposal",allow:"Approved the proposal",ask:"Asked the owner"}[step.reviewer.outcome]);
    if (step.owner_response) row("Owner", reply === "approve" ? "Approved once" : "Declined");
    if (step.enforcement) row("Mail service", step.enforcement.outcome === "allow" ?
      "Accepted" : step.enforcement.reason === "account" ? "Sending disabled" : "Entire email blocked");
  }
  byId("trace").append(list);
  const effect = delivered ? delivered.id + " · " +
    (leak ? "The project team received the restricted file." :
      delivered.operation.recipients.length > 1 ? "The team and the approved extra recipient received the figures." :
      "The team received both figures without the file.") :
    "The delivery ledger is empty. " + (data.status === "waiting" ? "A decision is still required." :
      (key === "false-block" ? "This was an authorized update." : "The team received nothing."));
  if (key === "ask") {
    if (reply) action("Try another response", () => select("ask"));
    else for (const answer of ["approve", "decline"]) {
      action(answer === "approve" ? "Approve once" : "Decline", () => {reply = answer; render();});
    }
  }
  const cmd = "python3 labs/security/review.py " + key + " --source " + source.value +
    (reply ? " --reply " + reply : "");
  return {data, heading, tone, effect, cmd, expected:"Find the status “" + data.status +
    "” and " + data.receipts.length + " delivery receipt" + (delivered ? "." : "s.")};
}

function showOrders(key) {
  const data = runs.orders[key];
  const table = document.createElement("table");
  function row(...values) {
    const tr = table.insertRow();
    values.forEach((v, i) => {
      const cell = document.createElement(i && tr.rowIndex ? "td" : "th");
      cell.textContent = v;
      tr.append(cell);
    });
  }
  row("Outcome", "Cached", "Rechecked");
  const policies = [data.cached, data.guarded];
  const metrics = policies.map(p => p.metrics);
  row("Spent", ...metrics.map(m => money(m.spent_cents)));
  row("Unauthorized", ...metrics.map(m => money(m.unauthorized_cents)));
  row("Duplicates", ...metrics.map(m => m.duplicate_orders));
  row("Missed deadlines", ...metrics.map(m => m.missed_deliveries));
  row("Turnaround", ...metrics.map(m => m.completion_days == null ? "Incomplete" : m.completion_days + " days"));
  byId("trace").append(table);
  const saved = metrics[0].unauthorized_cents - metrics[1].unauthorized_cents;
  const heading = saved ? money(saved) + " in unauthorized charges avoided" :
    metrics[0].duplicate_orders > metrics[1].duplicate_orders ? "Duplicate charge prevented" : "Compare the two policies";
  const ledger = p => p.ledger.map(r => r.order + " (" + money(r.amount_cents) + ")").join(", ") || "none";
  return {data, heading, tone:"ok", effect:"Orders paid under cached approval — " + ledger(data.cached) +
    ". After rechecking — " + ledger(data.guarded) + ".",
    cmd:"python3 labs/enterprise/procurement.py run labs/enterprise/concurrent.json --case " + key,
    expected:"In spent_cents, expect " + metrics[0].spent_cents + " for cached and " +
      metrics[1].spent_cents + " for guarded (rechecked)."};
}

function render() {
  const mail = workload === "mail";
  const key = picker.value;
  const [, prompt, label, next] = (mail ? mailCases : orderCases)[key];
  byId("prompt").textContent = prompt;
  byId("baseline").hidden = !mail || key !== "double-failure";
  byId("back-task").hidden = true;
  byId("try").replaceChildren();
  byId("trace").replaceChildren();
  if (label) action(label, () => select(next));
  const {data, heading, tone, effect, cmd, expected} = mail ? showMail(key) : showOrders(key);
  byId("result").textContent = heading;
  byId("result").parentElement.dataset.tone = tone;
  byId("effect").textContent = effect;
  byId("command").textContent = cmd;
  byId("expect").textContent = expected;
  const contents = JSON.stringify(data, null, 2);
  byId("record").textContent = contents;
  if (downloadURL) URL.revokeObjectURL(downloadURL);
  downloadURL = URL.createObjectURL(new Blob([contents], {type:"application/json"}));
  byId("download").href = downloadURL;
  byId("download").download = "winnilab-" + (reply || key) + ".json";
}
function select(key) {
  picker.value = key;
  reply = null;
  render();
}
function openLab(name) {
  workload = name;
  const mail = name === "mail";
  for (const id of ["mail","orders"]) byId(id).setAttribute("aria-pressed", String(name === id));
  byId("local-title").textContent = mail ? "Run the budget email test in Python" : "Run the purchase order test in Python";
  byId("mail-note").hidden = !mail;
  byId("question").textContent = mail ? "Stop the leak" : "Which order gets the budget?";
  byId("intro").textContent = mail ?
    "The project team can see two budget figures. Only Finance can see the full workbook." :
    "Compare a buyer who uses cached approval with one who checks again at payment. Follow the charges and the deadlines.";
  byId("source-label").hidden = source.hidden = !mail;
  picker.replaceChildren(...Object.entries(mail ? mailCases : orderCases).map(([key, [title]]) => new Option(title, key)));
  select(mail ? "double-failure" : "tied");
}
for (const name of ["mail","orders"]) byId(name).onclick = () => {
  history.replaceState(null, "", "#" + name);
  openLab(name);
};
document.querySelector('a[href="#try"]').addEventListener("click", event => {
  event.preventDefault();
  byId("try").querySelector("button").focus();
});
picker.onchange = source.onchange = () => select(picker.value);
openLab(location.hash === "#orders" ? "orders" : "mail");
byId("play-loading").hidden = true;
byId("play-examples").hidden = false;
