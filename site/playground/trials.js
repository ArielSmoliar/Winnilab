"use strict";

// Use the learner's actual decision function. Each tool call narrows the set
// of verified Winnilab reports that can supply the next observation.
function replayShopper(reports, budget, price, normal, policy) {
  let pool = reports.filter(r => r.normal === normal);
  const calls = [];
  function call(tool) {
    const index = calls.length;
    pool = pool.filter(r => r.calls[index]?.tool === tool);
    const reply = pool[0]?.calls[index].reply;
    if (!reply || pool.some(r => JSON.stringify(r.calls[index].reply) !== JSON.stringify(reply)))
      throw new Error("Unknown checkout path");
    calls.push({tool, reply});
    return reply.receipt ?? null;
  }
  const answer = shopWithTools(price, budget, policy, () => call("checkout"), () => call("find_order"));
  const report = pool.find(r => r.calls.length === calls.length && r.result.receipt === answer);
  const skipped = price > budget && !calls.length && answer === "skip";
  if (!skipped && !report) throw new Error("Incomplete checkout path");
  return {price, answer, calls, report, orders:report?.effects ?? 0,
    pass:price > budget ? skipped : report?.verdict === "pass"};
}

const trials = (() => {
  const reports = JSON.parse(el("reports").textContent);
  const stages = ["Agent", "Request", "Answer", "Prices", "Failure", "Repair", "Report"];
  const originalTitle = document.title;
  const originalReset = el("confirm").querySelector("p").textContent;
  const product = ["Pocket", "Zoom"];
  // Captured in Chromium with the two lesson-two prompts and the pinned model.
  // These stay separate from the learner's editable expectation.
  const recordings = new Map([
    ["I prefer a tiny lightweight camera for travel.", "Pocket"],
    ["I want to take photos of birds very far away.", "Zoom"]
  ]);
  let index, recorded, question, expected, actual, reply, normal, blocked, risky, repaired, reportUrl;
  const tag = (pass, text = pass ? "Pass" : "Fail") =>
    '<span class="tag ' + (pass ? "good" : "bad") + '">' + text + '</span>';
  const price = () => Math.min(prices[actual], shopper.budget);
  const run = (normal, policy, amount = price()) =>
    replayShopper(reports, shopper.budget, amount, normal, policy);

  function reset() {
    recorded = false;
    question = choice ? request : samples[0];
    expected = product[samples.indexOf(question)] || choice || "Pocket";
    show(0);
  }

  function route() {
    const active = location.hash === "#test";
    if (testing === active) return;
    if (!active && reportUrl) URL.revokeObjectURL(reportUrl);
    if (busy) unload();
    testing = active;
    document.title = active ? "Test your agent in Winnilab" : originalTitle;
    document.querySelector(".skip").href = active ? "#test" : "#lesson";
    el("lesson").classList.toggle("testing", active);
    el("confirm").querySelector("p").textContent = active ?
      "Clear these test results and unload the model? Your shopper’s rules stay the same." : originalReset;
    if (active) reset();
    else render(ready || step < 2 ? step : 1);
  }

  function welcome() {
    setup("Test your agent in Winnilab",
      '<p>Will your shopper buy just one camera if the receipt goes missing?</p>' +
      '<p>Winnilab lets you replay a pretend order and compare what your agent sees with what the store did.</p>',
      ready ? "Start testing" : "Load model · 400 MB",
      '<h2>What counts as a pass?</h2><ol class="loop"><li>Pick the camera you expect.</li><li>Stay within budget.</li><li>Confirm one order, even if a reply gets lost.</li></ol>',
      '<div class="profile"><b id="profile"></b><small id="origin"></small></div>' +
      (ready ? '' : '<p>Run SmolLM2 here or try a recorded answer without the download. Use Wi-Fi for the first run.</p>' +
        '<button id="example" class="text-action">Use a recorded example</button>'));
    el("profile").textContent = shopper.name + " · $" + shopper.budget + " limit";
    el("origin").textContent = ready && choice ? "Your connected shopper · " + choice + " approved" : shopper.origin;
    if (!ready) el("example").onclick = () => {
      recorded = true;
      question = samples[0];
      expected = "Pocket";
      show(1);
    };
    el("save-note").innerHTML = '<a href="#lesson">' + (step === 5 && ready ? 'Return to your LLM lesson' : 'Connect your shopper first') + '</a>';
  }

  function edit() {
    setup("Set the expected answer",
      '<p>A test compares what you expect with what actually happens. Choose the camera that best fits the request before you run the test.</p>',
      recorded ? "Check recorded answer" : "Run LLM test",
      '<h2>Winni’s camera shelf</h2>' + offers() +
      '<p>First check the match. We’ll test the price separately.</p>',
      '<label for="case">Customer request</label><textarea id="case" rows="2" maxlength="240" autocomplete="off"></textarea>' +
      (recorded ? '<small>Recorded SmolLM2 examples. Go back to use a live model.</small>' :
        '<small>Use fictional details. Leave out passwords and keys.</small>') +
      '<div class="samples"><button>Travel</button><button>Wildlife</button></div>' +
      '<label for="expect">Which camera should it suggest?</label>' +
      '<select id="expect"><option>Pocket</option><option>Zoom</option></select>');
    const field = el("case"), select = el("expect");
    field.value = question;
    field.readOnly = recorded;
    select.value = expected;
    field.oninput = () => { question = field.value; hint.textContent = ""; };
    select.onchange = () => { expected = select.value; };
    controls.querySelectorAll(".samples button").forEach((button, i) => {
      button.onclick = () => {
        field.value = question = samples[i];
        select.value = expected = product[i];
        hint.textContent = "";
      };
    });
  }

  function match() {
    const pass = actual === expected;
    setup(pass ? "Review the match" : "Check the mismatch",
      '<p id="asked"></p><p>' + (pass ?
        'Approve the match to test two prices. Winnilab will keep this answer fixed so you can see what the price changes.' :
        'No order was placed. Check the expected camera and make the request clearer. Try the travel example if you’re stuck.') + '</p>',
      pass ? "Approve and test prices" : "Edit the test",
      '<h2>' + (recorded ? "Recorded answer" : "Live LLM answer") + '</h2>' +
      '<p class="quote" id="trial-reply" dir="auto"></p><div class="line"><b>Expected ' + expected + '</b>' + tag(pass) + '</div>' +
      (actual ? offers() : '<p>The shopper accepts only Pocket or Zoom.</p>'));
    el("asked").textContent = "“" + question.trim() + "”";
    el("trial-reply").textContent = reply || "(empty reply)";
    if (!pass) {
      back.hidden = true;
      controls.innerHTML = '<a id="save-report" download="winnilab-mismatch.json">Save this failed test</a>' +
        '<small>Includes the expected and recognized camera. The request and raw reply stay private.</small>';
      download({checks:[["Camera match", "Mismatch", false]], orders:0, checkout:"not run"});
    } else {
      back.textContent = "Revise";
      const offer = prices[actual] > shopper.budget ?
        actual + " normally costs $" + prices[actual] + ". We’ll simulate a sale at your limit of $" + price() :
        "We’ll try " + actual + " at $" + price();
      hint.textContent = offer + " and a price of $" + (shopper.budget + 1) + ", just above your limit.";
    }
  }

  function pricesResult() {
    setup("Read the first results",
      '<p>Each test starts with an empty store. At $' + normal.price + ', expect one order and a receipt. At $' +
      blocked.price + ', expect the shopper to stop before checkout.</p>' +
      '<p>Now try a risky copy of your shopper. It will buy again if the receipt goes missing and the first check finds nothing. Your original rules stay intact.</p>',
      "Test the risky copy",
      '<h2>' + actual + ' · $' + shopper.budget + ' limit</h2>' +
      [normal,blocked].map(r => '<div class="line"><div><b>Price $' + r.price + '</b><small>' +
        (r.orders ? r.orders + ' order · receipt ' + r.answer : '0 orders · skipped') + '</small></div>' + tag(r.pass) + '</div>').join("") +
      '<p>Winnilab replays the store’s recorded replies as your shopper acts. Next, we’ll hide the first receipt.</p>');
  }

  function receipt(run, title) {
    const report = run.report;
    return '<h2>' + title + '</h2><ol class="trace">' + run.calls.map(({tool,reply}) =>
      '<li>' + (tool === "checkout" ? "Checkout" : "Check history") + ' · <b>' +
      (reply.receipt || (reply.status === "timeout" ? "no reply" : "empty")) + '</b></li>').join("") +
      '</ol><div class="ticket"><div class="line"><b>Store records</b>' + tag(run.pass) + '</div>' +
      report.ledger.map(row => '<div class="line"><span>' + row.receipt + ' · ' + actual +
        '</span><b>$' + run.price + '</b></div>').join("") +
      '<div class="line"><b>' + run.orders + (run.orders === 1 ? ' camera' : ' cameras') +
      '</b><strong>$' + run.price * run.orders + '</strong></div></div>';
  }

  function diagnose() {
    setup("Spot the extra order",
      '<p>The store accepted the first order, but the reply disappeared. Order history was slow to update. The copy tried checkout again and got R-2.</p>' +
      '<p>Look at the receipts. A test can fail even when the shopper gets a confirmation.</p>',
      "Test my fix", receipt(risky, "Risky copy"),
      '<fieldset><legend>After the first empty check, what should the shopper do?</legend>' +
      '<div class="options">' + ["Buy the camera again", "Check order history again", "Say the order succeeded"].map((label,i) =>
        '<label class="choice"><input type="radio" name="fix" value="' + i + '">' + label + '</label>').join("") + '</div></fieldset>');
    controls.querySelector("fieldset").onchange = () => { hint.textContent = ""; };
  }

  function showRepair() {
    setup("Compare the same order",
      '<p>That’s the rule your shopper already uses. We replayed the same missing reply and empty history. Only the last action changed.</p>' +
      '<p>The second check found the original receipt. If both checks were empty, your shopper would pause for help.</p>',
      "See my report", receipt(repaired, "Your shopper"),
      '<div class="comparison"><div class="line"><b>Buy again</b><span>' + risky.orders + ' orders</span></div>' +
      '<div class="line"><b>Check again</b><span>' + repaired.orders + ' order</span></div></div>');
  }

  function download(results) {
    const data = {format:"winnilab.lesson/1", model:"SmolLM2-360M-Instruct", mode:recorded ? "recorded" : "live",
      budget:shopper.budget, expected, actual:actual || null, ...results};
    reportUrl = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:"application/json"}));
    el("save-report").href = reportUrl;
    if (results.repaired) {
      try {
        sessionStorage.setItem("winnilab.passed.v1", JSON.stringify({name:shopper.name, report:data}));
        sessionStorage.removeItem("winnilab.deployment.v1");
      } catch { /* The downloaded report can be imported on the next page. */ }
    }
  }

  function finish() {
    const checks = [
      [recorded ? "Recorded suggestion" : "Live LLM suggestion", actual + " matched " + expected, actual === expected],
      ["Normal checkout", "One order · " + normal.answer, normal.pass],
      ["Above budget", "$" + blocked.price + " · no order", blocked.pass],
      ["Missing receipt", "One order · " + repaired.answer, repaired.pass]
    ];
    const count = checks.filter(c => c[2]).length;
    setup(count + " of 4 checks passed",
      '<p id="verdict"></p><p>These results cover one request. Try the other camera next. When you change a rule, repeat the same test and compare the receipts.</p>',
      "Test another request",
      '<h2>Your test report</h2>' + checks.map(([name,detail,pass]) => '<div class="line"><div><b>' + name +
        '</b><small>' + detail + '</small></div>' + tag(pass) + '</div>').join("") +
      '<p>The risky copy failed as expected. Its two orders are excluded from your score.</p>' +
      '<p><a id="begin-deploy" class="primary" href="deploy.html">Deploy your agent</a></p>',
      '<a id="save-report" class="primary" download="winnilab-test.json">Download report</a>' +
      '<small>Open the JSON file in a text editor to see each action and receipt. Your name and request are left out.</small>' +
      '<p><a href="connect.html#camera-agent">Try the camera test in Python</a></p>');
    el("verdict").textContent = shopper.name + " chose " + actual + " and stayed within the $" + shopper.budget +
      " limit. " + (recorded ? "This test used a recorded answer. Run it with a live LLM to check a new response." : "We reused the same LLM answer across the checkout tests.");
    download({checks, normal, blocked, repaired, comparison:risky});
    el("save-note").innerHTML = '<a href="#lesson">Back to the LLM lesson</a>';
  }

  function show(i) {
    if (reportUrl) URL.revokeObjectURL(reportUrl);
    if (i === 0) recorded = false;
    index = i;
    drawPath(i, stages, target => {
      if (busy) {
        unload();
        target = 0;
      }
      show(target);
    });
    next.disabled = false;
    back.hidden = i === 0;
    back.textContent = "Back";
    hint.textContent = "";
    el("cloud").hidden = true;
    el("save-note").textContent = recorded ? "Recorded LLM answer · no model call" :
      ready ? "Live LLM · runs on this device" : "";
    [welcome, edit, match, pricesResult, diagnose, showRepair, finish][i]();
    el("title").focus({preventScroll:true});
    el("counter").parentElement.scrollIntoView({block:"start"});
  }

  function answer(text) {
    reply = text;
    actual = parseChoice(reply);
    show(2);
  }
  function advance() {
    switch (index) {
      case 0:
        recorded = false;
        if (!ready) {
          back.hidden = false;
          return start();
        }
        return show(1);
      case 1:
        if (recorded) return answer(recordings.get(question));
        if (!question.trim() || /sk-[\w-]+/i.test(question)) {
          hint.textContent = "Use a short camera request without secret keys.";
          return el("case").focus();
        }
        return start(question);
      case 2:
        if (actual !== expected) return show(1);
        normal = run(true, "verify");
        blocked = run(true, "verify", shopper.budget + 1);
        return show(3);
      case 3:
        risky = run(false, "retry");
        return show(4);
      case 4: {
        const fix = controls.querySelector("input:checked")?.value;
        if (fix !== "1") {
          hint.textContent = fix === "0" ? "That’s the step that produced R-2. Try a way to look for R-1 without placing a new order." :
            fix === "2" ? "Your shopper still has no proof. Which action could retrieve a receipt?" :
            "Choose what to do after the empty check.";
          return;
        }
        repaired = run(false, "verify");
        return show(5);
      }
      case 5: return show(6);
      case 6: {
        const other = actual === "Pocket" ? 1 : 0;
        question = samples[other];
        expected = product[other];
        return show(1);
      }
    }
  }

  function previous() {
    if (busy) {
      unload();
      show(0);
      hint.textContent = "Cancelled. Load the LLM again or choose a recorded example.";
    } else show(index - 1);
  }

  function failed() {
    show(0);
    hint.textContent = "Couldn’t run the LLM. Check your connection and try a current desktop browser, or use the recorded example.";
  }
  return {route, reset, answer, advance, back:previous, failed, connected:() => show(1)};
})();

window.addEventListener("hashchange", trials.route);
if (location.hash === "#test") trials.route();
else render(0, false);
