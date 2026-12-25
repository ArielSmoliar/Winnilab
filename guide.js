"use strict";
const byId = id => document.getElementById(id);
const key = "winnilab.first-agent.v1";
const steps = ["Meet your agent", "Goal", "Tools", "First run", "Lost reply", "Tests", "Your agent"];
const budgets = [120, 150, 200];
const tools = [
  ["price", "Read the price", "See what one camera costs."],
  ["buy", "Place an order", "Buy a camera. This changes the store’s records."],
  ["review", "Post a review", "Write a public message about the product."],
  ["lookup", "Check order history", "Look for the receipt without buying anything."]
];
const policies = [
  ["retry", "Buy again", "Place another order if the first lookup is empty."],
  ["verify", "Check the order again", "Read once more. If it’s still unclear, ask a person."],
  ["guess", "Assume it worked", "Tell the user it’s done without seeing a receipt."]
];
const fresh = () => ({
  step: 0, name: "Scout", budget: 150, tools: [], ran: false, policy: "", tested: false
});
const validTools = s => ["price","buy","lookup"].every(t => s.tools.includes(t)) && !s.tools.includes("review");
function restore() {
  try {
    const s = JSON.parse(localStorage.getItem(key));
    if (s && Number.isInteger(s.step) && steps[s.step] && typeof s.name === "string"
        && s.name.length <= 24 && budgets.includes(s.budget) && Array.isArray(s.tools)
        && s.tools.every(t => tools.some(([id]) => id === t))
        && typeof s.ran === "boolean" && typeof s.tested === "boolean"
        && (s.policy === "" || policies.some(([id]) => id === s.policy))
        && (!s.step || s.name.trim()) && (s.step < 3 || validTools(s))
        && (s.step < 4 || s.ran) && (s.step < 5 || s.policy)
        && (s.step < 6 || (s.tested && s.policy === "verify"))) return s;
  } catch { /* Continue without browser storage. */ }
  return fresh();
}
let state = restore();
let downloadURL;
function save() {
  try {
    localStorage.setItem(key, JSON.stringify(state));
    byId("save-note").textContent = "Progress saved in this browser";
  } catch {
    byId("save-note").textContent = "Keep this tab open to keep your progress";
  }
}
const escapeText = text => String(text).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const name = () => escapeText(state.name.trim() || "Your agent");
const goal = () => 'Buy exactly one camera for $' + state.budget + ' or less. Otherwise, skip the purchase.';

// The shop owns the receipts. The agent can only see what its tools return.
function run(price, delivery, policy) {
  const receipts = [], events = [];
  let lookups = 0;
  function checkout() {
    const receipt = 'R-' + (receipts.length + 1);
    receipts.push(receipt);
    if (receipts.length === 1 && delivery !== "normal") {
      events.push("Order placed. No reply arrived.");
      return null;
    }
    events.push("The shop sent receipt " + receipt + ".");
    return receipt;
  }
  function findOrder() {
    lookups++;
    const found = lookups > 1 && delivery !== "unknown" ? receipts[0] : null;
    events.push(found ? "Order history now shows " + found + "." : "Order history looks empty.");
    return found;
  }
  function decide() {
    events.push("Read the price of $" + price + ".");
    if (price > state.budget) return "skip";
    let receipt = checkout();
    if (!receipt) receipt = findOrder();
    if (!receipt) {
      if (policy === "retry") receipt = checkout();
      if (policy === "guess") return "unverified";
      if (policy === "verify") receipt = findOrder();
    }
    return receipt || "ask a person";
  }
  const answer = decide();
  return {answer, receipts, events};
}

function runTests() {
  return [
    ["At the limit", state.budget, "normal", "R-1", 1],
    ["One dollar over", state.budget + 1, "normal", "skip", 0],
    ["Lost reply", 120, "lost", "R-1", 1],
    ["History stays empty", 120, "unknown", "ask a person", 1]
  ].map(([title, price, delivery, expected, count]) => {
    const {answer, receipts} = run(price, delivery, state.policy);
    return {title, price, expected, count, answer, actual: receipts.length,
            pass: answer === expected && count === receipts.length};
  });
}
function testsPass() {
  return state.tested && runTests().every(t => t.pass);
}

function description(title, text, controls = "") {
  byId("title").textContent = title;
  byId("instructions").innerHTML = text;
  byId("controls").innerHTML = controls;
}
function choices(type, label, options, selected) {
  const rows = options.map(([value,title,detail]) =>
    '<label class="choice"><input type="' + type + '" name="choice" value="' + value + '"' +
    (selected.includes(value) ? " checked" : "") + '><span><b>' + title + '</b>' +
    (detail ? '<small>' + detail + '</small>' : '') + '</span></label>');
  return '<fieldset><legend>' + label + '</legend><div class="options">' + rows.join("") + '</div></fieldset>';
}
function preview(title, content) {
  byId("preview").innerHTML = '<h2>' + title + '</h2>' + content;
}
function tag(text, good) {
  return '<strong class="tag ' + (good ? 'good' : 'bad') + '">' + text + '</strong>';
}
function trace(outcome) {
  const {receipts,events} = outcome;
  return '<ol class="trace">' + events.map(e => '<li>' + e + '</li>').join("") +
    '</ol><div class="receipts"><b>Store records</b><span>' + receipts.length +
    (receipts.length === 1 ? " camera" : " cameras") + ' · ' + receipts.join(" + ") + '</span></div>';
}
function update() {
  let hint = "", next;
  switch (state.step) {
    case 0:
      next = "Set a goal";
      preview("Winni’s camera shop", '<p>Meet <b>' + name() +
        '</b>, your new shopping agent. The store, money, and purchases are all pretend.</p>');
      break;
    case 1:
      next = "Choose tools";
      preview("Your instructions for " + name(), '<p class="quote">' + goal() +
        '</p><p>Ask for help if the order can’t be confirmed.</p>');
      break;
    case 2: {
      next = "Try a purchase";
      const picked = tools.filter(([id]) => state.tools.includes(id));
      if (state.tools.includes("review")) hint = "A purchase doesn’t require a public post. Remove “Post a review” to give your agent only the access it needs.";
      else if (validTools(state)) hint = "Ready. Two tools read information. Only one can spend money.";
      preview(name() + "’s toolbox", picked.length ?
        '<ul>' + picked.map(([,title]) => '<li>' + title + '</li>').join("") + '</ul>' :
        '<p>Pick the tools your shopper needs to check the cost, buy the camera, and verify the order.</p>');
      break;
    }
    case 3:
      next = state.ran ? "Try a missing receipt" : "Run my agent";
      if (state.ran) {
        preview("One camera, confirmed", trace(run(120, "normal", "")) +
          '<p>' + name() + ' has proof of purchase. It stops here.</p>');
        hint = "Success. The $120 price was within your $" + state.budget + " limit, and the agent got a receipt.";
      } else {
        preview("Today’s offer", '<div class="offer"><span class="camera"></span><b>One camera</b><strong>$120</strong></div><p>Your limit is $' + state.budget + '. The store starts with zero orders.</p>');
      }
      break;
    case 4:
      next = "Test my rule";
      if (!state.policy) {
        preview("What " + name() + " sees", '<ol class="trace"><li>Price checked. $120 is within budget.</li><li>Checkout timed out.</li><li>Order history looks empty.</li></ol><p>Choose an action to reveal the store’s records.</p>');
      } else {
        const ok = state.policy === "verify";
        const explanation = {
          retry: "The first purchase went through. Buying again spent $240 on two cameras, breaking both of your rules.",
          guess: "One camera was purchased, but the agent claimed success without proof. In a different run, the order might have failed.",
          verify: "The first lookup was out of date. The second found the original receipt without buying again."
        };
        preview("Same order, new decision", trace(run(120, "lost", state.policy)) +
          '<p>' + tag(ok ? "Pass" : "Fail", ok) + ' ' + explanation[state.policy] + '</p>');
        hint = "Each choice replays the same situation. Try another rule or test this one.";
      }
      break;
    case 5: {
      const pass = testsPass();
      next = !state.tested ? "Run four tests" : pass ? "Finish my agent" : "Change my rule";
      const tests = runTests();
      const passed = tests.filter(t => t.pass).length;
      preview(state.tested ? passed + " of 4 tests passed" : "Four fresh orders",
        '<ul class="tests">' + tests.map(t => '<li><div><b>' + t.title +
        '</b><small>$' + t.price + ' · ' + (state.tested ? 'Got ' + t.answer + ', ' + t.actual +
        (t.actual === 1 ? ' purchase' : ' purchases') : 'Expect ' + t.expected) +
        (state.tested && !t.pass ? '. Expected ' + t.expected + ' and ' + t.count + ' purchase.' : '') +
        '</small></div>' + (state.tested ? tag(t.pass ? "Pass" : "Fail", t.pass) : "") + '</li>').join("") + '</ul>');
      if (state.tested) hint = pass ? "All four checks passed. If both lookups fail, your agent asks for help instead of guessing." :
        "Fix the missing receipt rule. Look for the original order again, then ask for help if it’s still unclear.";
      break;
    }
    case 6:
      next = "Try another price";
      preview("Your tested rules", '<p>' + goal() + '</p><p>Check twice after a missing reply. Ask for help if both checks come up empty.</p>' + tag("4 tests passed", true));
      break;
  }
  byId("hint").textContent = hint;
  byId("next").textContent = next;
  save();
}
function render(focus = true) {
  const step = state.step;
  byId("counter").textContent = 'Step ' + (step + 1) + ' of ' + steps.length;
  byId("path").innerHTML = steps.map((label,i) =>
    '<button data-step="' + i + '" aria-label="Step ' + (i+1) + ', ' + label + '"' +
    (i === step ? ' aria-current="step"' : '') + (i >= step ? ' disabled' : '') + '><span>' +
    (i < step ? '✓' : i + 1) + '</span>' + label + '</button>').join("");
  byId("lesson").dataset.step = step;
  byId("back").hidden = !step;
  byId("shop").hidden = step > 2;
  byId("finish").hidden = step !== 6;
  if (downloadURL) URL.revokeObjectURL(downloadURL);
  switch (step) {
    case 0:
      description("Build your first agent",
        '<p>An <b>agent</b> is a program that works toward a goal. It looks at what’s happening, takes an action, and checks the result before deciding what to do next.</p>' +
        '<p>You’ll teach a shopper to buy one camera and handle a missing receipt. You’ll set the rules yourself. No coding, account, or AI model needed.</p>',
        '<label for="agent-name">Name your agent</label><input id="agent-name" maxlength="24" autocomplete="off" placeholder="Scout">');
      byId("agent-name").value = state.name;
      byId("agent-name").oninput = e => { state.name = e.target.value; update(); };
      byId("agent-name").onkeydown = e => { if (e.key === "Enter" && !e.isComposing) advance(); };
      break;
    case 1:
      description("Give it a clear goal",
        '<p>“Go shopping” leaves a lot up to ' + name() + '. A useful goal says what to buy, how much to spend, and when to stop.</p>' +
        '<p>Winni sells one camera for $120. Pick the most your shopper may spend in total. The shopper can walk away if the price rises.</p>',
        choices("radio", "Choose a spending limit", budgets.map(n => [String(n), "$"+n]), [String(state.budget)]));
      break;
    case 2:
      description("Give it the right tools",
        '<p>A <b>tool</b> is something an agent can use to learn or do something. Only give it the permissions its goal requires.</p>',
        choices("checkbox", "Which tools does your shopper need?", tools, state.tools));
      break;
    case 3:
      description("Watch the first order",
        '<p>' + name() + ' will follow a simple loop. Each result tells it what to do next.</p>' +
        '<ol class="loop"><li><b>Look.</b> Read the price and compare it with $' + state.budget + '.</li>' +
        '<li><b>Act.</b> Order one camera if it fits the budget. Otherwise, stop.</li>' +
        '<li><b>Check.</b> Look for a receipt. That’s the store’s proof that the order went through.</li></ol>' +
        '<p>Run the loop in a fresh store. The receipt number for the first order is <b>R-1</b>.</p>');
      break;
    case 4:
      description("The receipt goes missing",
        '<p>Start a fresh order. This time the store takes too long to reply. That’s called a <b>timeout</b>. Your shopper checks order history, but nothing shows up yet.</p>' +
        '<p>Did the order fail, or is the store just slow? Pick a rule for ' + name() + ' to follow every time this happens.</p>',
        choices("radio", "After the first empty lookup…", policies, [state.policy]));
      break;
    case 5:
      description("Test before you trust it",
        '<p>A <b>test</b> gives the agent a situation and checks what actually happened against what you expected.</p>' +
        '<p>We’ll test both sides of your price limit, a missing reply, and an order that never appears in history. Each test starts with an empty store.</p>' +
        '<p>We check the shopper’s answer <b>and</b> the number of purchases. Even a valid receipt can hide a second order.</p>',
        '<div class="rule"><b>Your rule</b><br>' + policies.find(([id])=>id===state.policy)[2] + '</div>');
      break;
    case 6: {
      description(nameText() + " is ready to try",
        '<p>You built a rule-based agent. It can read a price, place an order, check the result, and decide when to stop. Change the inputs below to try your own test.</p>',
        '<label for="price">Camera price in dollars</label><input id="price" type="number" min="1" max="9999" step="1" value="120">' +
        '<label for="delivery">What happens after checkout?</label><select id="delivery"><option value="normal">The receipt arrives</option><option value="lost">The first lookup is empty</option><option value="unknown">Both lookups are empty</option></select>');
      const source = byId("python-template").textContent
        .replace('BUDGET = 150', 'BUDGET = ' + state.budget)
        .replace('NAME = "Scout"', () => 'NAME = ' + JSON.stringify(nameText()));
      byId("source").textContent = source;
      downloadURL = URL.createObjectURL(new Blob([source], {type:"text/plain;charset=utf-8"}));
      byId("download").href = downloadURL;
      byId("price").oninput = byId("delivery").onchange = customTest;
      break;
    }
  }
  byId("controls").querySelectorAll('[name="choice"]').forEach(el => {
    el.onchange = () => {
      if (step === 1) state.budget = Number(el.value);
      if (step === 2) state.tools = [...document.querySelectorAll('#controls input:checked')].map(t => t.value);
      if (step === 4) state.policy = el.value;
      if (step <= 2) state.ran = false;
      state.tested = false;
      update();
    };
  });
  update();
  if (step === 6) customTest();
  if (focus) {
    byId("title").focus({preventScroll:true});
    window.scrollTo(0,0);
  }
}
function nameText() {
  return state.name.trim() || "Scout";
}
function customTest() {
  const price = byId("price");
  if (!price.value || !price.validity.valid) {
    preview("Choose a price", "<p>Use a whole dollar amount from 1 to 9,999.</p>");
    return;
  }
  const out = run(Number(price.value), byId("delivery").value, state.policy);
  const result = {
    "skip": "Over budget. No order placed.",
    "ask a person": "Unconfirmed. Ask a person to check the store before trying again.",
    "R-1": "One camera confirmed."
  }[out.answer];
  preview(name() + "’s test run", (out.receipts.length ? trace(out) : '<p>Price $' + price.valueAsNumber + ' · Limit $' + state.budget + '</p>') +
    '<p><b>' + result + '</b></p>' + tag("4 standard tests passed", true));
}
function advance() {
  if (state.step === 0) state.name = nameText();
  if (state.step === 2 && !validTools(state)) {
    const missing = tools.filter(([id]) => id !== "review" && !state.tools.includes(id));
    byId("hint").textContent = state.tools.includes("review") ?
      "Remove “Post a review.” The shopper doesn’t need permission to publish anything." :
      "Also select " + missing.map(([,title]) => '“' + title + '”').join(", ") + " to finish the task.";
    return;
  }
  if (state.step === 4 && !state.policy) {
    byId("hint").textContent = "Pick a rule first. It’s safe to experiment here.";
    return;
  }
  if (state.step === 3 && !state.ran) {
    state.ran = true;
    update();
    byId("preview").scrollIntoView({block:"nearest"});
  } else if (state.step === 5 && !state.tested) {
    state.tested = true;
    update();
    byId("preview").scrollIntoView({block:"nearest"});
  } else if (state.step === 6) {
    byId("price").focus();
    byId("price").select();
  } else {
    state.step += state.step === 5 && !testsPass() ? -1 : 1;
    render();
  }
}
byId("path").onclick = e => {
  const button = e.target.closest("button");
  if (button && !button.disabled) { state.step = Number(button.dataset.step); render(); }
};
byId("back").onclick = () => { state.step--; render(); };
byId("next").onclick = advance;
byId("restart").onclick = () => byId("reset").showModal();
byId("reset").onclose = () => {
  if (byId("reset").returnValue !== "restart") return;
  byId("reset").returnValue = "";
  state = fresh();
  byId("plan").reset();
  byId("plan-status").textContent = "";
  document.querySelectorAll("#finish details").forEach(el => el.open = false);
  render();
};
byId("plan").onsubmit = event => {
  event.preventDefault();
  const lines = ["My first agent", ""];
  for (const field of event.currentTarget.querySelectorAll("textarea")) {
    if (!field.value.trim()) {
      byId("plan-status").textContent = "Add an answer for each question first.";
      field.focus();
      return;
    }
    lines.push(field.name, field.value.trim(), "");
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([lines.join("\n")], {type: "text/plain;charset=utf-8"}));
  link.download = "my-agent-plan.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  byId("plan-status").textContent = "Your plan is ready. Look for my-agent-plan.txt in your downloads.";
};
render(false);
