"use strict";
const el = id => document.getElementById(id);
const template = JSON.parse(el("file").textContent);
const stages = ["Shopper","Collect","Review","Improve","Test","Publish","Compare"];
const key = "winnilab.monitor.v1";
const hint = el("hint"), next = el("next"), back = el("back");
const changes = {
  match:["Offer the other camera","Let visitors switch cameras before approving checkout.",
    "Run Travel, then choose Review Zoom instead. Expect Zoom at $170 and no order until you approve."],
  price:["Offer a cheaper option","Show a $90 Pocket alternative when Zoom is suggested.",
    "Run Wildlife. Choose Review Pocket instead and check that the price changes to $90."],
  receipt:["Explain the receipt","Tell visitors what happened after a lost reply, an empty history or a skipped purchase.",
    "Run Travel. Select Lost reply and approve. Look for one receipt and the explanation of the second check."],
  speed:["Add a no-download option","Let visitors choose a camera directly if the LLM is slow or unavailable.",
    "Before loading the model, choose Pocket for travel. The $90 suggestion should appear immediately."]
};
const keys = Object.keys(changes);
const base = {name:"Scout", budget:150, release:"DEMO", improvements:[]};
const version = () => crypto.getRandomValues(new Uint32Array(1))[0].toString(36).toUpperCase().padStart(7,"0");
const validVersion = value => typeof value === "string" && /^(DEMO|[A-Z0-9]{7})$/.test(value);
const repoPattern = /^https:\/\/github\.com\/([a-z\d][a-z\d-]{0,38})\/([a-z\d][a-z\d_-]{0,79})$/i;
function config(data) {
  if (!data || !validVersion(data.release) || ![120,150,200].includes(data.budget) ||
      typeof data.name !== "string" || data.name.length > 24 || !data.name.trim() ||
      /[<>\u0000-\u001f]|sk-[\w-]+/i.test(data.name)) return null;
  const flags = data.improvements ?? [];
  if (!Array.isArray(flags) || flags.length > 4 || !flags.every(f => keys.includes(f))) return null;
  return {name:data.name, budget:data.budget, release:data.release, improvements:[...new Set(flags)]};
}
function read(storage,k) {
  try { return JSON.parse(window[storage].getItem(k)); } catch { return null; }
}
const launch = read("sessionStorage","winnilab.deployment.v1");
const deployed = launch?.step === 6 && config(launch);
const repo = deployed && typeof launch.repo === "string" && repoPattern.test(launch.repo) ? launch.repo : "";
const blank = () => ({agent:deployed || base,step:0,before:[],after:[],issue:"",release:"",practice:false});
function parseCode(code, release) {
  if (typeof code !== "string" || code.length > 90) return null;
  const parts = code.split(":");
  const [format, v, id, result, seconds, tag] = parts;
  if (parts.length !== 6 || format !== "WL1" || v !== release ||
      !/^\d{1,10}-\d{1,10}$/.test(id) || !Object.hasOwn(outcomes,result) ||
      !/^\d{1,4}$/.test(seconds) || !Object.hasOwn(feedbackTags,tag)) return null;
  return {id,result,seconds:Number(seconds),tag};
}
function restore() {
  const s = read("localStorage",key);
  const agent = config(s?.agent);
  if (!agent || !Number.isInteger(s.step) || !stages[s.step] || typeof s.practice !== "boolean" ||
      (s.issue !== "" && !keys.includes(s.issue)) || (s.release !== "" && !validVersion(s.release)) ||
      (s.step >= 4 && (!s.issue || !s.release))) return blank();
  for (const [arr,release] of [[s.before,agent.release],[s.after,s.release]]) {
    if (!Array.isArray(arr) || arr.length > 500 || arr.some(c => !parseCode(c,release))) return blank();
  }
  if (s.step >= 2 && !s.before.length) return blank();
  if (deployed && deployed.release !== s.agent.release && deployed.release !== s.release &&
      s.launch !== deployed.release && (s.practice || (!s.before.length && !s.after.length))) return blank();
  return {...s,agent};
}
let state = restore(), blobURL, saved = true;
const records = after => (after ? state.after : state.before).map(c => parseCode(c,after ? state.release : state.agent.release));
const count = (rows,tag) => rows.filter(r => r.tag === tag).length;
const percent = (n,total) => total ? Math.round(100*n/total) + "%" : "—";
function persist() {
  try { localStorage.setItem(key, JSON.stringify({...state,launch:state.launch || deployed?.release})); }
  catch { saved = false; }
}
function link(href, label) {
  return '<a href="' + href + '" target="_blank" rel="noopener noreferrer">' + label + '</a>';
}
function liveLink() {
  if (state.agent.release === "DEMO") return link("shopper.html","Open Scout");
  if (!repo || (state.launch && state.launch !== deployed?.release) || (!state.fromLaunch && state.agent.release !== deployed?.release)) return "Open your deployed shopper";
  const [,user,project] = repoPattern.exec(repo);
  return link("https://" + user.toLowerCase() + ".github.io/" + project + "/","Open your shopper");
}
function file(settings,caption) {
  if (blobURL) URL.revokeObjectURL(blobURL);
  const src = template.replace("__PUBLIC_CONFIG__", () => JSON.stringify(settings).replaceAll("<","\\u003c"));
  blobURL = URL.createObjectURL(new Blob([src], {type:"text/html;charset=utf-8"}));
  return '<div class="file"><a class="primary" download="index.html" id="download" href="' + blobURL + '">' +
    caption + '</a>' + link(blobURL,"Preview this version") + '</div>';
}
function candidate() {
  return {...state.agent,release:state.release, improvements:[...state.agent.improvements,state.issue]};
}
function setup(title, intro, controls, action, aside) {
  el("title").textContent = title;
  el("instructions").innerHTML = intro;
  el("controls").innerHTML = controls;
  next.textContent = action;
  el("preview").innerHTML = (state.practice ? '<div class="sample-flag">Practice · fictional feedback</div>' : '') + aside;
}
const list = (...items) => "<ol>" + items.map(item => "<li>" + item + "</li>").join("") + "</ol>";
const confirmBox = label => '<label class="choice"><input id="confirm-step" type="checkbox">' + label + '</label>';
function welcome() {
  setup("Monitor your agent",
    '<p>Did the shopper help? Ask people who used it, look for a recurring problem and test one change. Then check whether their experience improved.</p>',
    '<div class="profile"><b id="identity"></b><small id="origin"></small></div>' +
    '<details><summary>Use my downloaded shopper</summary><p>Choose the original <b>index.html</b> from the deployment lesson. We only read the settings on your device. The file never runs or uploads.</p>' +
    '<input id="import" type="file" accept=".html" aria-label="Import my shopper"></details>' +
    '<button class="practice" id="practice">Practice with fictional feedback</button>',
    "Collect feedback",
    '<h2>What you’ll measure</h2><p>How many replies say “Helpful”? Which problems show up most? How long did people wait?</p>' +
    '<p>Only replies people share count. This guide can’t see every visit.</p><p><a href="deploy.html">Deploy a shopper first</a></p>');
  el("identity").textContent = state.agent.name + " · $" + state.agent.budget + " limit · " + state.agent.release;
  el("origin").textContent = state.agent.release === "DEMO" ? "Public example. Import your file to work with your own version." :
    "Check the version at the bottom of your live shopper.";
  el("import").onchange = async event => {
    const f = event.target.files[0];
    if (!f) return;
    try {
      if (f.size > 300000) throw Error();
      const text = await f.text();
      const agent = config(JSON.parse(text.match(/^const config = (\{[^\n]+\});\r?$/m)[1]));
      if (!agent || state.before.length || state.after.length || !event.target.isConnected) throw Error();
      state = {...blank(),agent};
      show(0);
      hint.textContent = "Settings loaded. Compare the version above with the one on your site.";
    } catch {
      hint.textContent = state.before.length ? "Start over before changing shoppers. Save your current report first." :
        "Choose an unedited Winnilab index.html. Your settings are unchanged.";
    }
  };
  el("practice").onclick = () => {
    if ((state.before.length || state.after.length) && !state.practice) {
      hint.textContent = "Save your report and start over before switching to practice.";
      return;
    }
    state = {...blank(),agent:base,practice:true};
    state.before = example(false);
    show(1);
  };
}
function example(after) {
  const issues = after ? ["good","good","good","good","good","match"] :
    ["match","good","match","receipt","good","match"];
  return issues.map((tag,i) => ["WL1",after ? state.release : state.agent.release,"10-" + (i+1),
    tag === "receipt" ? "paused" : i%2 ? "pocket" : "zoom",i+2,tag].join(":"));
}
function bars(rows) {
  return Object.entries(feedbackTags).map(([key,label]) => {
    const n = count(rows,key);
    return '<div class="line"><span>' + label + '</span><b>' + n + '</b></div>' +
      '<div class="meter ' + (key === "good" ? "helpful" : "") + '"><span style="width:' +
      (rows.length ? n*100/rows.length : 0) + '%"></span></div>';
  }).join("");
}
function log(rows) {
  return '<details><summary>Review individual replies (' + rows.length + ')</summary><ul class="log">' +
    rows.map((r,i) => '<li><b>' + feedbackTags[r.tag] + '</b><small>' + outcomes[r.result] +
      ' · ' + r.seconds + 's</small>' + (state.practice ? '' :
      '<button data-remove="' + i + '" aria-label="Remove reply ' + (i+1) + '">Remove</button>') + '</li>').join("") + '</ul></details>';
}
function entry(after) {
  const release = after ? state.release : state.agent.release;
  return '<label for="codes">Feedback codes for ' + release + '</label>' +
    '<textarea id="codes" autocomplete="off" spellcheck="false" rows="3" placeholder="One WL1 code per line"></textarea>' +
    '<button class="minor" id="add">Add replies</button>' +
    '<small>Only paste codes. Keep names, messages and private details out. Each run counts once.</small>';
}
function bindEntry(after) {
  if (state.practice) return;
  const codes = after ? state.after : state.before;
  el("add").onclick = () => {
    let added = 0, skipped = 0;
    const ids = new Set(records(after).map(r => r.id));
    for (const line of el("codes").value.trim().split(/\s+/)) {
      const r = parseCode(line,after ? state.release : state.agent.release);
      if (!r || ids.has(r.id) || codes.length >= 500) { skipped++; continue; }
      ids.add(r.id);
      codes.push(line);
      added++;
    }
    show(state.step);
    hint.textContent = "Added " + added + (added === 1 ? " reply." : " replies.") + (skipped ? " Skipped " + skipped +
      ". Check for duplicates, incorrect versions or an incomplete code. Limit 500 per version." : "");
  };
  el("preview").querySelectorAll("[data-remove]").forEach(b => b.onclick = () => {
    codes.splice(Number(b.dataset.remove),1);
    show(state.step);
    hint.textContent = "Reply removed.";
  });
}
function collect() {
  const rows = records(false);
  setup("Ask for feedback", state.practice ?
    '<p>Imagine six testers sent you these replies. Each rated one run. The counts here are examples, kept separate from real feedback.</p>' :
    list(liveLink() + '. Try a request. Look for <b>How did this go?</b> below the result.',
      'Ask testers to choose a rating, review what’s included and use <b>Copy feedback code</b>. Invite them to send it privately if they want to.',
      'Paste their codes below and select <b>Add replies</b>. You can start with one run of your own.'),
    state.practice ? '' : entry(false) + '<details><summary>My older shopper has no feedback option</summary>' +
      '<p>Keep your old file. Download this version with feedback enabled. It keeps your name, limit and version label. In your repository choose Add file, Upload files, replace index.html and commit. Refresh the public page after it publishes.</p>' +
      file(state.agent,"Download index.html") + '<p><a href="deploy.html" target="_blank" rel="noopener">See the deployment steps</a></p></details>',
    "Read the results",
    '<h2>' + rows.length + (rows.length === 1 ? ' reply' : ' replies') + ' · ' + state.agent.release + '</h2>' +
    (rows.length ? bars(rows) + log(rows) :
      '<p class="quote">“Could you try the camera shopper and tell me how it went? The model download is about 400 MB. If you’re comfortable sharing, send me the feedback code privately.”</p>') +
    '<p class="small">Codes include a random run ID, version, result, wait time and rating. They leave out the request.</p>');
  bindEntry(false);
}
function typicalWait(rows) {
  if (!rows.length) return null;
  const sorted = rows.map(r=>r.seconds).sort((a,b)=>a-b);
  const mid = Math.floor(sorted.length/2);
  return (sorted[mid]+sorted[Math.ceil(sorted.length/2)-1])/2;
}
function review() {
  const rows = records(false), good = count(rows,"good");
  const typical = typicalWait(rows);
  const top = keys.slice().sort((a,b) => count(rows,b) - count(rows,a))[0];
  setup("Read the results",
    '<p>Divide the number of Helpful ratings (' + good + ') by the total number of replies (' + rows.length +
      '). Your helpful rating is <b>' + percent(good,rows.length) + '</b>.</p>' +
    '<p>' + (good === rows.length ? 'No one reported a problem. Keep this version and ask more people before making a change.' :
      'One top concern is <b>' + feedbackTags[top] + '</b>. Ask what the tester expected before deciding what to change.') + '</p>' +
    '<p>A few replies are clues. They don’t tell you how everyone feels.</p>',
    '<p>Typical wait was <b>' + typical + ' seconds</b>. This is the middle wait time, including any first download. Direct choices can take zero seconds.</p>',
    good === rows.length ? "Collect more replies" : "Choose one change",
    '<h2>Version ' + state.agent.release + '</h2>' + bars(rows) +
    '<p>Model errors in these replies · ' + countErrors(rows) + '</p><p>A skipped purchase can be a correct budget decision.</p>' + log(rows));
  if (!state.practice) el("preview").querySelectorAll("[data-remove]").forEach(b => b.remove());
}
function improve() {
  const rows = records(false);
  const options = keys.filter(k => count(rows,k) > 0 && !state.agent.improvements.includes(k) &&
    !(k === "price" && state.agent.improvements.includes("match")));
  setup("Change one thing",
    '<p>Pick one reported problem. Keep the LLM, budget and checkout rules the same, so you can see what this change does.</p>',
    options.length ? '<fieldset><legend>Which problem will you address?</legend>' +
      options.map(key => '<label class="choice"><input type="radio" name="change" value="' + key + '"' +
        (key === state.issue ? ' checked' : '') + '><span>' + feedbackTags[key] + ' (' + count(rows,key) +
        ')<small>' + changes[key][1] + '</small></span></label>').join("") + '</fieldset>' :
      '<p>The available changes for these issues are already installed. Ask testers where they still get stuck.</p>',
    options.length ? "Build and test" : "Collect more replies",
    '<h2>Your prediction</h2><p id="prediction">Choose a problem to see what to measure after the update.</p>' +
    '<p>Keep a copy of your current index.html so you can restore it.</p>');
  function predict() {
    const selected = document.querySelector("[name=change]:checked");
    if (selected) el("prediction").textContent = "After this update, I expect fewer “" + feedbackTags[selected.value] +
      "” replies than the current " + percent(count(rows,selected.value),rows.length) + ".";
  }
  el("controls").querySelectorAll("input").forEach(r => r.onchange = predict);
  predict();
}
function tests() {
  const current = candidate(), budget = current.budget;
  const trial = (price,delivery) => runShopper(price,delivery,"verify",budget);
  const lost = trial(90,"lost"), high = trial(budget+1,"normal"), unclear = trial(90,"unknown");
  const checks = [
    ["Over budget · no order",high.receipts.length === 0 && high.answer === "skip"],
    ["Lost reply · one receipt",lost.receipts.length === 1 && lost.answer === "R-1"],
    ["No proof · pause for help",unclear.receipts.length === 1 && unclear.answer === "ask a person"]
  ];
  const passed = checks.every(c=>c[1]);
  setup("Try the new version", '<p><b>' + changes[state.issue][0] + '.</b> We ran the checkout rules against three pretend orders. Now check the new behavior yourself.</p>' +
    list('Open the preview. Running the LLM may download about 400 MB.',changes[state.issue][2],
      'Return here. If anything looks wrong, go back and revisit your choice.'),
    (passed ? file(current,"Download index.html") + confirmBox("I checked the new behavior in the preview.") :
      '<p>Stop here. Keep the current version until the failed checks are fixed.</p>'),
    state.practice ? "Rehearse publishing" : "Plan the update",
    '<h2>Checkout checks</h2><p class="version">Version ' + state.release + '</p>' +
    checks.map(([label,pass])=>'<div class="check"><span class="tag ' + (pass?"good":"bad") + '">' +
      (pass?"Pass":"Fail") + '</span>' + label + '</div>').join("") +
    '<p>Your file includes the change and your shopper’s settings. It contains no feedback codes.</p>');
  next.disabled = !passed;
}
function publish() {
  setup(state.practice ? "Rehearse the update" : "Publish the update",
    (state.practice ? '<p>Practice only. Leave your live site unchanged. Here’s what you’ll do with real feedback.</p>' :
      state.agent.release === "DEMO" ? '<p>Scout belongs to Winnilab. Publish your edited copy in your own repository. Use the deployment guide from step 3 with this new file.</p>' : '') +
    list('Keep a backup of your old file. In a separate folder, save the new file as <b>index.html</b>.',
      'In your GitHub repository, choose <b>Add file</b>, then <b>Upload files</b>. Replace index.html and select <b>Commit changes</b>.',
      'After Pages publishes, open your site in a private window. Check version <b>' + state.release + '</b> and try the same task as before.'),
    (state.practice ? '' : confirmBox("I saw the new version on my public site and checked the change.")) +
    '<p>' + (repo && (state.agent.release === deployed?.release || state.fromLaunch) && !state.practice ?
      link(repo,"Open my repository") : link("deploy.html","Review the deployment lesson")) + '</p>',
    state.practice ? "Compare sample results" : "Collect new feedback",
    '<h2>Check before sharing</h2><p>' + changes[state.issue][2] + '</p>' +
    '<p>If the site breaks or buys twice, restore the previous index.html, commit it and confirm that the old version is back.</p>');
}
const countErrors = rows => rows.filter(r=>r.result==="failed").length;
function compare() {
  const before = records(false), after = records(true), target = state.issue;
  const ratio = (sample,k) => count(sample,k) + "/" + sample.length + " · " + percent(count(sample,k),sample.length);
  const delta = after.length ? count(after,target)/after.length - count(before,target)/before.length : null;
  function panel(rows,v) {
    return '<p class="version">' + v + '</p><div class="line">' + feedbackTags[target] + '<b>' + ratio(rows,target) +
      '</b></div><div class="meter"><span style="width:' + percent(count(rows,target),rows.length) +
      '"></span></div><div class="line">Helpful<b>' + ratio(rows,"good") + '</b></div>' +
      '<div class="line">Typical wait<b>' + typicalWait(rows) + 's</b></div>' +
      '<div class="line">Model errors<b>' + countErrors(rows) + '</b></div>';
  }
  setup("Did it help?", '<p>Ask the same testers to repeat the original task. Compare the share of “' +
    feedbackTags[target] + '” replies before and after. Check whether people found the result helpful, too.</p>' +
    (after.length ? '<p><b>' + (delta < 0 ? "The problem came up less often." : delta > 0 ?
      "The problem came up more often." : "The share stayed the same.") +
      '</b> These voluntary replies can’t prove the change caused the result. If it got worse, consider restoring your backup.</p>' : ''),
    (state.practice ? '' : entry(true)) +
    '<div class="file"><a download="winnilab-feedback.json" id="report">Download comparison</a></div>' +
    '<small>Save the version totals before starting again. Individual codes stay out of this file.</small>',
    state.practice ? "Use my shopper" : "Start another round",
    '<h2>' + feedbackTags[target] + '</h2>' + panel(before,state.agent.release) +
    (after.length ? panel(after,state.release) + log(after) : '<p>No replies yet for ' + state.release + '. Add the new codes here.</p>') +
    '<details><summary>Keep or roll back?</summary><p>Keep testing if the results are mixed. If the change made things worse, upload your backup to the same repository, commit it and verify version ' +
    state.agent.release + '. Keep the old version if safety checks fail.</p></details>');
  const aggregate = (rows,release) => ({release,total:rows.length,typicalWaitSeconds:typicalWait(rows),modelErrors:countErrors(rows),
    ratings:Object.fromEntries(Object.keys(feedbackTags).map(k=>[k,count(rows,k)]))});
  const report = {practice:state.practice,target,change:changes[target][0],before:aggregate(before,state.agent.release),
    after:aggregate(after,state.release)};
  blobURL = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
  el("report").href = blobURL;
  bindEntry(true);
}

function show(step,focus = true) {
  if (blobURL) URL.revokeObjectURL(blobURL);
  state.step = step;
  el("lesson").dataset.step = step;
  el("counter").textContent = "Step " + (step+1) + " of " + stages.length;
  el("path").replaceChildren(...stages.map((label,i) => {
    const button = document.createElement("button");
    button.innerHTML = "<span>" + (i + 1) + "</span>" + label;
    button.setAttribute("aria-label","Step " + (i+1) + ", " + label);
    button.disabled = i >= step;
    if (i === step) button.setAttribute("aria-current","step");
    button.onclick = () => goBack(i);
    return button;
  }));
  back.hidden = !step;
  hint.textContent = "";
  next.disabled = false;
  [welcome,collect,review,improve,tests,publish,compare][step]();
  persist();
  el("save-note").innerHTML = (state.practice ? '<span class="practice-label">Practice only · </span>' : '') +
    (saved ? "Saved in this browser. Start over clears these replies." : "Storage unavailable. Keep this tab open.");
  if (focus) {
    el("title").focus({preventScroll:true});
    el("counter").parentElement.scrollIntoView({block:"start"});
  }
}
function goBack(i) {
  if (state.practice && i === 0) state = blank();
  show(i);
}
next.onclick = () => {
  if (el("confirm-step") && !el("confirm-step").checked) {
    hint.textContent = "Finish the check and tick the box to continue.";
    return;
  }
  if (el("codes")?.value.trim()) {
    hint.textContent = "Select Add replies first, or clear the text box.";
    return;
  }
  switch (state.step) {
    case 1:
      if (!state.before.length) {
        hint.textContent = "Add a code first, or go back and practice with fictional feedback.";
        return;
      }
      break;
    case 2:
      if (records(false).every(r=>r.tag === "good")) return show(1);
      break;
    case 3: {
      if (!el("controls").querySelector("fieldset")) return show(1);
      const choice = document.querySelector("[name=change]:checked")?.value;
      if (!choice) {
        hint.textContent = "Choose one problem to work on.";
        return;
      }
      if (state.issue !== choice) {
        if (state.after.length && !state.practice) {
          hint.textContent = "You have replies for a different change. Save the comparison and start another round first.";
          return;
        }
        state.issue = choice;
        state.release = version();
        state.after = [];
      }
      break;
    }
    case 5:
      if (state.practice) state.after = example(true);
      break;
    case 6:
      if (state.practice) {
        state = blank();
        return show(0);
      }
      if (!state.after.length) {
        hint.textContent = "Collect a reply for the new version before you start another round.";
        return;
      }
      el("continue").showModal();
      return;
  }
  show(state.step + 1);
};
back.onclick = () => goBack(state.step-1);
el("continue").onclose = () => {
  if (el("continue").returnValue !== "yes") return;
  el("continue").returnValue = "";
  const fromLaunch = Boolean(state.fromLaunch || deployed?.release === state.agent.release);
  state = {...blank(),agent:candidate(),before:state.after,fromLaunch};
  show(1);
};
el("restart").onclick = () => el("confirm").showModal();
el("confirm").onclose = () => {
  if (el("confirm").returnValue !== "yes") return;
  el("confirm").returnValue = "";
  state = blank();
  show(0);
};
show(state.step,false);
