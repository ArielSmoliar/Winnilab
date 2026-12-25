"use strict";
const el = id => document.getElementById(id);
const labels = ["Your shopper", "Connect", "Ask", "Review", "Checkout", "Finish"];
const samples = ["I prefer a tiny lightweight camera for travel.", "I want to take photos of birds very far away."];
const prices = {Pocket: 90, Zoom: 170};
const makePrompt = request => "Classify the customer request as Pocket or Zoom. Write one word. Examples: Small camera for traveling => Pocket. Lightweight camera to carry in my handbag => Pocket. Photograph distant wildlife => Zoom. Pictures of birds far away => Zoom. Request: REQUEST =>".replace("REQUEST", () => request.trim());
const instructions = el("instructions"), controls = el("controls"), preview = el("preview");
const next = el("next"), back = el("back"), hint = el("hint");
const template = el("python-template").textContent;
const valid = s => s && typeof s.name === "string" && s.name.trim() && s.name.length <= 24 &&
  !/[\r\n]/.test(s.name) && [120, 150, 200].includes(s.budget);

function getShopper() {
  try {
    const s = JSON.parse(localStorage.getItem("winnilab.first-agent.v1"));
    if (valid(s) && s.step === 6 && s.tested === true && s.policy === "verify")
      return {name:s.name.trim(), budget:s.budget, origin:"From your first lesson"};
  } catch { /* Storage is optional. */ }
  return {name:"Scout", budget:150, origin:"Example shopper · no finished agent found here"};
}
let shopper = getShopper();
let step = 0, request = samples[0], raw = "", choice = "", worker, timer, downloadURL;
let ready = false, busy = false, delivery = "normal", result;

function personalize(agent) {
  return template.replace("BUDGET = 150", "BUDGET = " + agent.budget)
    .replace('NAME = "Scout"', () => "NAME = " + JSON.stringify(agent.name));
}

// Only accept a matching lesson-one export. Never execute imported code.
async function loadFile(event) {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 12000) throw new Error();
    const src = (await file.text()).replaceAll("\r\n", "\n").trim();
    const s = {name:JSON.parse(src.match(/^NAME = (.+)$/m)[1]),
      budget:Number(src.match(/^BUDGET = (\d+)$/m)[1]), origin:"Imported from lesson one"};
    if (!valid(s) || src !== personalize(s).trim()) throw new Error();
    if (!event.target.isConnected) return;
    shopper = s;
    render(0);
    hint.textContent = "Shopper imported. Your saved lesson is unchanged.";
  } catch {
    if (event.target.isConnected) hint.textContent = "Choose the original my_agent.py from lesson one. This file didn’t match, so your shopper is unchanged.";
  }
}

function prepareDownload() {
  if (downloadURL) URL.revokeObjectURL(downloadURL);
  const source = personalize(shopper).split('\nif __name__ == "__main__":')[0]
    .replace(/^.*\n/, '"""Optional cloud shopper. API charges may apply. All orders are simulated."""\n') +
    "\n" + el("extension").textContent;
  el("source").textContent = source;
  downloadURL = URL.createObjectURL(new Blob([source], {type:"text/plain;charset=utf-8"}));
  el("download").href = downloadURL;
}

function unload() {
  clearTimeout(timer);
  if (worker) {
    worker.onerror = worker.onmessage = null;
    worker.terminate();
  }
  worker = null;
  ready = busy = false;
}

let testing = false;
function parseChoice(text) {
  return /^(pocket|zoom)[.!]?$/i.test(text) ? (/^pocket/i.test(text) ? "Pocket" : "Zoom") : "";
}

function failed() {
  unload();
  if (testing) return trials.failed();
  render(1);
  hint.textContent = "Couldn’t run the model. Check your connection, close other tabs and try again in a current desktop browser. Some networks block model downloads. You can also use the optional Python project below.";
}

function receive({data, target}) {
  if (target !== worker) return;
  clearTimeout(timer);
  if (data.type === "progress" || data.type === "starting") {
    timer = setTimeout(failed, 120000);
    const meter = el("meter");
    if (data.type === "progress") {
      meter.value = Math.min(data.loaded / data.total, 1);
      el("progress").textContent = Math.round(data.loaded / 1000000) + " of 365 MB of model data";
    } else {
      meter.removeAttribute("value");
      el("progress").textContent = "Starting the model in this tab…";
    }
    return;
  }
  busy = false;
  if (data.type === "ready") {
    ready = true;
    if (testing) return trials.connected();
    render(1);
  } else if (data.type === "answer") {
    if (testing) return trials.answer(data.text);
    raw = data.text;
    choice = parseChoice(raw);
    render(3);
  } else failed();
}

function start(question) {
  busy = true;
  back.textContent = "Cancel";
  next.disabled = true;
  timer = setTimeout(failed, 120000);
  try {
    if (question === undefined) {
      next.textContent = "Loading…";
      controls.innerHTML = '<progress id="meter" max="1" aria-label="Loading model"></progress><small id="progress">Getting the model and its software…</small>';
      hint.textContent = "Keep this tab open. The first download can take several minutes.";
      const url = URL.createObjectURL(new Blob([el("worker-source").textContent], {type:"text/javascript"}));
      try {
        worker = new Worker(url, {type:"module"});
      } finally {
        URL.revokeObjectURL(url);
      }
      worker.onmessage = receive;
      worker.onerror = failed;
      worker.postMessage({type:"connect"});
    } else {
      next.textContent = "Thinking…";
      hint.textContent = "Waiting for a reply from the model on your device…";
      controls.querySelectorAll("textarea,button,select").forEach(node => node.disabled = true);
      worker.postMessage({type:"ask", prompt:makePrompt(question)});
    }
  } catch { failed(); }
}

function setup(title, description, action, side, fields = "") {
  el("title").textContent = title;
  instructions.innerHTML = description;
  controls.innerHTML = fields;
  preview.innerHTML = side;
  next.textContent = action;
}

function offers() {
  return '<div class="offer"><b>Pocket<small>Light and easy to carry</small></b><strong>$90</strong></div>' +
    '<div class="offer"><b>Zoom<small>For faraway subjects</small></b><strong>$170</strong></div>';
}

function promptEditor() {
  setup("Ask for a camera",
    '<p>A <b>prompt</b> is the message you give a model. We’ll add examples and ask it to reply with one camera name. Try the travel example first, then experiment with your own words.</p>',
    "Ask the model", '<h2>Two cameras in stock</h2>' + offers() +
    '<p>Which one would you pick? Compare your choice with the model’s answer.</p>',
    '<label for="request">What do you want to photograph?</label>' +
    '<textarea id="request" maxlength="240" rows="3" autocomplete="off" aria-describedby="privacy"></textarea>' +
    '<small id="privacy">Use fictional details. Keep passwords and secret keys out.</small>' +
    '<div class="samples"><button>Travel example</button><button>Wildlife example</button></div>' +
    '<details><summary>See the exact prompt</summary><p class="prompt" id="prompt"></p></details>');
  const input = el("request");
  input.value = request;
  input.oninput = () => {
    request = input.value;
    el("prompt").textContent = makePrompt(request);
    hint.textContent = "";
  };
  input.oninput();
  controls.querySelectorAll(".samples button").forEach((button, i) => {
    button.onclick = () => {
      input.value = samples[i];
      input.oninput();
      input.focus();
    };
  });
}

function review() {
  setup("Check the reply",
    '<p id="question"></p><p>The shopper accepts only <b>Pocket</b> or <b>Zoom</b>. Even a valid name can be a poor match. Does the suggestion fit your request?</p>',
    choice ? "Approve this camera" : "Rewrite my request",
    '<h2>Model’s reply</h2><p class="quote" id="reply" dir="auto"></p>' + offers());
  el("question").textContent = "You asked “" + request.trim() + "”";
  el("reply").textContent = raw || "(empty reply)";
  if (choice) {
    hint.textContent = choice + " costs $" + prices[choice] + ". Your limit is $" + shopper.budget +
      ". Approval lets your shopper check the price in a pretend store.";
    back.textContent = "Try again";
  } else {
    hint.textContent = "The reply didn’t match the required format. Nothing was ordered. Try the travel example or make your request more specific.";
    back.hidden = true;
  }
}

const scenarios = [
  ["normal", "Receipt arrives"],
  ["lost", "First check finds nothing"],
  ["unknown", "Both checks find nothing"],
  ["expensive", "Price rises $1 above budget"]
];

function checkout() {
  setup("Test your shopper",
    '<p>You approved <b>' + choice + '</b>. Your shopper asks the store for the price. It applies the $' + shopper.budget +
    ' limit and checks for a receipt if the shop goes quiet.</p><p>Pick a test, predict the result, then run it. Each test starts with an empty order history.</p>',
    result ? "Finish lesson" : "Run checkout",
    '<h2 id="verdict">Ready to test</h2><div id="trace"></div>',
    '<label for="delivery">What happens at the shop?</label><select id="delivery">' +
    scenarios.map(([id,title]) => '<option value="' + id + '">' + title + '</option>').join("") + '</select>' +
    '<small id="price"></small>');
  const select = el("delivery");
  select.value = delivery;
  select.onchange = () => {
    delivery = select.value;
    result = null;
    checkout();
    el("delivery").focus();
  };
  const price = delivery === "expensive" ? shopper.budget + 1 : prices[choice];
  el("price").textContent = choice + " · $" + price + " at checkout";
  const output = el("trace");
  if (!result) {
    output.textContent = shopper.name + " will check the price before placing any order.";
    return;
  }
  el("verdict").textContent = result.answer === "skip" ? "Over budget · skipped" :
    result.answer === "ask a person" ? "Paused for help" : "Receipt confirmed";
  output.innerHTML = '<ol class="trace">' + result.events.map(line => '<li>' + line + '</li>').join("") +
    '</ol><div class="receipts"><b>Store records</b><span>' + (result.receipts.join(", ") || "No orders") + '</span></div>';
  hint.textContent = result.answer === "skip" ? "The budget rule stopped the purchase. Try a cheaper camera or another test." :
    result.answer === "ask a person" ? "The store recorded one order. Your shopper can’t see it, so it asks for help before doing anything else." :
    "One order, one receipt. Try another test above or finish the lesson.";
}

function drawPath(step, labels, go) {
  el("lesson").dataset.step = step;
  el("counter").textContent = "Step " + (step + 1) + " of " + labels.length;
  el("path").replaceChildren(...labels.map((label, i) => {
    const button = document.createElement("button");
    button.innerHTML = "<span>" + (i+1) + "</span>" + label;
    button.setAttribute("aria-label", "Step " + (i+1) + ", " + label);
    button.disabled = i >= step;
    if (i === step) button.setAttribute("aria-current","step");
    button.onclick = () => go(i);
    return button;
  }));
}

function render(index, focus = true) {
  step = index;
  drawPath(step, labels, i => {
    if (busy) unload();
    render(ready || i < 2 ? i : 1);
  });
  if (step < 4) {
    delivery = "normal";
    result = null;
  }
  hint.textContent = "";
  next.disabled = false;
  back.hidden = step === 0;
  back.textContent = "Back";
  el("cloud").hidden = step !== 1 && step !== 5;
  el("cloud").open = false;
  if (!el("cloud").hidden) prepareDownload();
  el("save-note").textContent = ready ? "Model connected · runs on this device" : "";
  switch (step) {
    case 0:
      setup("Connect your agent to an LLM",
        '<p>“I want to photograph distant birds.”</p>' +
        '<p>Let the LLM suggest a camera. Your shopper still checks the budget.</p>',
        ready ? "Continue" : "Set up the model",
        '<h2>Back at Winni’s shop</h2><p>Review the suggestion before testing a pretend purchase.</p>' +
        '<p><b>No account or coding needed.</b> The first model download is about 400 MB.</p>',
        '<div class="profile"><b id="profile"></b><small id="origin"></small></div>' +
        '<details><summary>Use a different shopper</summary><p><a href="build.html">Build your first agent</a> here or choose the original <b>my_agent.py</b> you downloaded in lesson one. We read its name and budget on this device. The file never runs or uploads.</p>' +
        '<input id="import" type="file" accept=".py" aria-label="Import my_agent.py"></details>');
      el("profile").textContent = shopper.name + " · $" + shopper.budget + " limit";
      el("origin").textContent = shopper.origin;
      break;
    case 1:
      setup(ready ? "Your model is ready" : "Load a model here",
        '<p><b>SmolLM2</b> runs in your browser. No API key needed.</p>' +
        '<p>Select <b>Load model</b> below. The first download is about <b>400 MB</b>. Use Wi-Fi and a recent desktop browser. Your browser may save the files for next time.</p>',
        ready ? "Write a request" : "Load model · 400 MB",
        '<h2>What stays on your device?</h2><p>Your request, the model’s reply and the pretend orders stay in this tab.</p>' +
        '<p>We get the <a target="_blank" rel="noopener" href="https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct">model files</a> from Hugging Face and <a target="_blank" rel="noopener" href="https://huggingface.co/docs/transformers.js/">Transformers.js</a>, the software that runs them, from jsDelivr.</p>');
      if (ready) hint.textContent = "Connected. Your shopper can now ask for a recommendation.";
      break;
    case 2: promptEditor(); break;
    case 3: review(); break;
    case 4: checkout(); break;
    case 5:
      setup("Your shopper can read requests",
        '<p id="summary"></p><p>The model interpreted your words. You reviewed the match. The shopper then enforced the budget and checked the store’s records.</p>' +
        '<p><b>Try a second request.</b> Switch between travel and wildlife. For a price above your limit, choose the price rise test. Can the model override your rule?</p>',
        "Ask another question",
        '<h2>How to use this in your project</h2><ol class="loop"><li>Choose one decision that needs words, like sorting a support question.</li>' +
        '<li>List the answers your code accepts. Stop on any other reply.</li><li>Keep actions and limits in code. Test what happens when a tool fails.</li></ol>' +
        '<p><a href="#test" id="begin-tests" class="primary">Test your agent in Winnilab</a></p>',
        '<small>Close this tab or start over to unload the model. The optional Python project below uses a cloud model.</small>');
      el("summary").textContent = shopper.name + " took the model’s suggestion of " + choice + " and " +
        (result.answer === "skip" ? "skipped an over-budget purchase." :
         result.answer === "ask a person" ? "paused for help after two empty checks." : "confirmed one fictional order.");
      break;
  }
  if (focus) {
    el("title").focus({preventScroll:true});
    el("counter").parentElement.scrollIntoView({block:"start"});
  }
}

controls.addEventListener("change", event => {
  if (event.target.id === "import") loadFile(event);
});

next.onclick = () => {
  if (busy) return;
  if (testing) return trials.advance();
  if (step === 1 && !ready) return start();
  if (step === 2) {
    if (!request.trim() || /sk-[\w-]+/i.test(request)) {
      hint.textContent = "Enter a short camera request without any secret keys.";
      el("request").focus();
      return;
    }
    return start(request);
  }
  if ((step === 3 && !choice) || step === 5) return render(2);
  if (step === 4 && !result) {
    const price = delivery === "expensive" ? shopper.budget + 1 : prices[choice];
    result = runShopper(price, delivery, "verify", shopper.budget);
    return render(4);
  }
  render(step + 1);
};
back.onclick = () => {
  if (testing) return trials.back();
  if (busy) {
    unload();
    render(1);
    hint.textContent = "Cancelled. Load the model again when you’re ready.";
  } else render(step - 1);
};
el("restart").onclick = () => el("confirm").showModal();
el("confirm").onclose = () => {
  if (el("confirm").returnValue !== "yes") return;
  el("confirm").returnValue = "";
  unload();
  if (testing) return trials.reset();
  shopper = getShopper();
  request = samples[0];
  raw = choice = "";
  render(0);
};
