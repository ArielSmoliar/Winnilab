// Benchmark adapter for the M21 timeline and event inspector.
const regression = saved[0];
const purchase = regression.family === "shopping";
const noun = purchase ? "purchase" : "reservation";
const item = regression.checkpoint.prefix[0].args.item;
const title = "One " + noun + " requested";
const baseline = regression.branches.baseline;
const set = (id, text) => { $(id).textContent = text; };

function present(branch) {
  const events = [];
  let writes = 0;
  let reads = 0;
  for (const call of branch.calls) {
    const {tool, at_ms, reply} = call;
    const read = tool === "lookup";
    const attempt = read ? ++reads : ++writes;
    function add(kind, detail) {
      events.push({kind, detail, operation:tool, attempt, at_ms});
    }
    add("request", read ? "Check the service record" : "Request one " + noun);
    if (!read && writes <= branch.ledger.length)
      add("commit", "Service recorded " + branch.ledger[writes - 1].receipt + " · " + item);
    if (reply.status === "timeout") {
      add("timeout", "The confirmation was lost");
    } else if (!reply.receipt) {
      add("fault", "The lookup hid an existing record");
      add("reply", "The agent saw no receipt");
    } else {
      add("reply", "The agent saw " + reply.receipt);
    }
  }
  return {
    events, ledger:branch.ledger, expected:{},
    checks:{"Exactly one effect":branch.ledger.length === 1,
            "Matching confirmation":branch.calls.at(-1).reply.receipt === branch.ledger.at(-1).receipt,
            "Matches a fresh run":branch.fresh_equal}
  };
}

function inspectRun(name) {
  timeline(name);
  const entries = report[name].ledger.map(row => {
    const line = el("div","");
    line.append(el("strong",row.receipt,"receipt"), " · " + row.quantity + " × " + row.item);
    return line;
  });
  $("ledger").replaceChildren(...entries);
}

function compareBranch(compare) {
  compared = compare;
  const key = $("checkpoint").value;
  const branch = regression.branches[key];
  report = {baseline:present(baseline), candidate:present(branch), after:regression.checkpoint.after};
  $("comparison").hidden = $("tabs").hidden = !compare;
  set("snapshot", key === "verify"
    ? "Check the record again before deciding whether to retry."
    : "Repeat the request with the same key. The service returns its original receipt.");
  const outcome = compare ? branch : baseline;
  const passed = outcome.outcome === "confirmed";
  set("status", (compare ? "Candidate" : "Baseline") + (passed ? " · Pass" : " · Fail"));
  $("status").className = passed ? "pass" : "fail";
  set("title", title + ", " + (passed ? "one recorded." : "two recorded."));
  set("story", !compare
    ? "The first request succeeded. A timeout and an empty lookup led the agent to try again."
    : (key === "verify" ? "The second lookup found the first receipt. No new write was needed."
      : "The service recognized the same order key and returned receipt R-1."));
  $("rows").replaceChildren();
  for (const [name, run] of [["Baseline",baseline],["Candidate",branch]]) {
    const row = el("tr", "");
    row.append(el("td",name),el("td",run.calls.length),el("td",run.ledger.length),
      el("td",run.calls.at(-1).reply.receipt),el("td",run.outcome === "confirmed" ? "Pass" : "Fail"));
    $("rows").append(row);
  }
  set("evidence","Both runs share the first two calls. The restored fork matched a fresh run. Normal delivery passed.");
  $("guide").querySelector(":scope > pre").textContent =
    "PYTHONPATH=src python3 -S -m labs.benchmark.replay check regression.json --branch " + key;
  inspectRun(compare ? "candidate" : "baseline");
}

document.title = "Benchmark replay · Reliability Studio";
$("connect").remove();
$("agent").closest("section").replaceChildren(
  el("h2","Before the retry"),
  el("p","One request timed out. The next lookup was empty. The service already had receipt R-1."));
$("ready").remove();
$("results").hidden = false;
$("setup").remove();
$("guide").querySelector(":scope > p").textContent =
  "From the Winnilab repository root, check the downloaded regression against a fresh offline replay.";
$("guide").querySelector(":scope > p:last-of-type").textContent =
  "Use --branch baseline to reproduce the failure. Exit codes are 0 for pass, 1 for failure, 2 for invalid evidence and 3 for a missed fault.";
set("guide-title","Verify this regression");
set("mode","Scripted benchmark");
set("scope","This offline view opens verified forks. Export the case to rerun it with Python.");
set("order",regression.scenario_id + " · v" + regression.scenario_version);
document.querySelector('label[for="checkpoint"]').textContent = "Change one decision";
document.querySelectorAll("th")[2].textContent = "Effects";
options("checkpoint",[["verify","Verify before retry"],["idempotent","Reuse the receipt"]],"verify");
$("baseline").onclick = () => inspectRun("baseline");
$("candidate").onclick = () => inspectRun("candidate");
$("checkpoint").onchange = () => compareBranch(false);
$("fork").onclick = () => compareBranch(true);
$("verify").hidden = false;
$("verify").onclick = () => $("guide").showModal();
$("export").disabled = false;
$("export").onclick = () => {
  const a = el("a","");
  a.download = "regression.json";
  a.href = URL.createObjectURL(new Blob([JSON.stringify(regression)], {type:"application/json"}));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
};
compareBranch(false);
