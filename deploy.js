"use strict";
const el = id => document.getElementById(id);
const reports = JSON.parse(el("reports").textContent);
const stages = ["Agent", "File", "GitHub", "Upload", "Publish", "Check", "Share"];
const key = "winnilab.deployment.v1";
const hint = el("hint"), next = el("next"), back = el("back");
const allowedBudget = n => [120,150,200].includes(n);
const nameOK = name => typeof name === "string" && name.trim() && name.length <= 24 &&
  !/[<>\u0000-\u001f]|sk-[\w-]+/i.test(name);
const sitePattern = /^https:\/\/github\.com\/([a-z\d](?:[a-z\d-]{0,37}[a-z\d])?)\/([a-z\d][a-z\d_-]{0,79})\/?$/i;
const version = () => crypto.getRandomValues(new Uint32Array(1))[0].toString(36).toUpperCase().padStart(7,"0");
const sample = () => ({name:"Scout", budget:150, mode:"sample", release:version(), repo:"", step:0});
const read = k => {
  try { return JSON.parse(sessionStorage.getItem(k)); } catch { return null; }
};

// Only use recognized lesson settings. Imported files never supply code or markup.
function fromReport(data, name) {
  if (data?.format !== "winnilab.lesson/1" || data.model !== "SmolLM2-360M-Instruct" ||
      !["live","recorded"].includes(data.mode) || !allowedBudget(data.budget) ||
      !["Zoom","Pocket"].includes(data.actual) || data.expected !== data.actual ||
      !Array.isArray(data.checks) || data.checks.length !== 4 || !data.checks.every(c => c[2] === true) ||
      data.blocked?.price !== data.budget + 1 || data.blocked.answer !== "skip" ||
      data.blocked.orders !== 0 || data.blocked.calls?.length !== 0 || data.blocked.pass !== true) return null;
  const price = Math.min(data.actual === "Zoom" ? 170 : 90, data.budget);
  for (const [i, run] of [data.normal,data.repaired,data.comparison].entries()) {
    if (run?.price !== price || run.orders !== reports[i].effects || run.answer !== reports[i].result.receipt ||
        run.pass !== (i !== 2) || JSON.stringify(run.report) !== JSON.stringify(reports[i])) return null;
  }
  return {...sample(), budget:data.budget, name:nameOK(name) ? name : "Scout", mode:data.mode};
}

function initial() {
  const saved = read(key);
  if (saved && allowedBudget(saved.budget) && nameOK(saved.name) &&
      ["sample","recorded","live"].includes(saved.mode) && /^[A-Z0-9]{7}$/.test(saved.release) &&
      typeof saved.repo === "string" && Number.isInteger(saved.step) && stages[saved.step] &&
      (!saved.repo || sitePattern.test(saved.repo)) && (saved.step < 3 || saved.repo)) return saved;
  const passed = read("winnilab.passed.v1");
  return fromReport(passed?.report, passed?.name) || sample();
}
let state = initial(), fileURL, storage = true;
function save() {
  try { sessionStorage.setItem(key, JSON.stringify(state)); }
  catch { storage = false; }
}
function publicURL() {
  const [,owner,project] = sitePattern.exec(state.repo);
  return "https://" + owner.toLowerCase() + ".github.io/" + project + "/";
}
function external(url, label, style = "") {
  return '<a href="' + url + '" class="' + style + '" target="_blank" rel="noopener noreferrer">' + label + '</a>';
}
function list(...items) {
  return "<ol>" + items.map(item => "<li>" + item + "</li>").join("") + "</ol>";
}
function confirmBox(text) {
  return '<label class="choice"><input type="checkbox" id="done">' + text + '</label>';
}
function setup(title, intro, controls, action, side) {
  el("title").textContent = title;
  el("instructions").innerHTML = intro;
  el("controls").innerHTML = controls;
  el("preview").innerHTML = side;
  next.textContent = action;
}

function welcome() {
  setup("Deploy your agent",
    '<p>Give your camera shopper a public web address. Anyone with the link can ask it for a recommendation. Checkout stays simulated.</p>' +
    '<p>Use a computer and a free GitHub account. We’ll prepare one file and walk through publishing it. No coding or API key needed.</p>',
    '<label for="name">Public shopper name</label><input id="name" maxlength="24" autocomplete="off">' +
    '<small id="source"></small><details id="import-options"><summary>Import a test report</summary>' +
    '<p>Choose <b>winnilab-test.json</b> from the <a href="llm.html#test">testing lesson</a>. Your file stays here. Imported reports omit names, so you can pick a new one.</p>' +
    '<input type="file" id="import" aria-label="Choose a passing test report" accept=".json"></details>',
    "Prepare my file",
    '<h2>What goes online?</h2><div class="line"><span>Public</span><b>Name, $' + state.budget +
    ' limit and code</b></div><div class="line"><span>Left out</span><b>Test report and past requests</b></div>' +
    '<p>' + external("shopper.html","Try the published example") + '</p>');
  el("name").value = state.name;
  el("source").textContent = state.mode === "sample" ? "Example shopper · $150 limit. Bring your own report below or continue with Scout." :
    "4 checks passed · $" + state.budget + " limit · " + (state.mode === "live" ? "Live LLM test" : "Recorded answer in the test. This demo uses the live LLM.");
  if (state.mode === "sample") el("import-options").open = true;
  el("import").onchange = async event => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 65536) throw Error();
      const agent = fromReport(JSON.parse(await file.text()));
      if (!agent) throw Error();
      if (!event.target.isConnected) return;
      state = agent;
      show(0);
      hint.textContent = "Test report loaded. Check the public name and budget.";
    } catch {
      if (event.target.isConnected) hint.textContent = "That file didn’t match a passing Winnilab report. Your settings haven’t changed. Finish all four checks and download the report again.";
    }
  };
}

function fileStep() {
  const {name,budget,release} = state;
  const config = JSON.stringify({name,budget,release}).replaceAll("<","\\u003c");
  const source = JSON.parse(el("file").textContent).replace("__PUBLIC_CONFIG__", () => config);
  fileURL = URL.createObjectURL(new Blob([source], {type:"text/html;charset=utf-8"}));
  setup("Save your shopper",
    '<p><b>index.html</b> is the first file a website opens. It contains your shopper’s prompt, budget and rule to check twice for a missing receipt.</p>' +
    list('Preview the page and check the name and budget. Close the preview to return here.',
         'Download the file into an empty folder. If your browser adds a number, rename it to <b>index.html</b>.'),
    '<div class="file"><a class="primary" id="download" download="index.html">Download index.html</a>' +
    external(fileURL, "Preview my page") + '</div>' +
    confirmBox('I saved index.html and I’m comfortable making the name, budget and code public.'),
    "Set up GitHub",
    '<h2 id="identity"></h2><div class="line">Spending limit<b>$' + budget + '</b></div>' +
    '<div class="line">Model<b>SmolLM2</b></div><div class="line">Version<b>' + release + '</b></div>' +
    '<p>Each visitor chooses when to download about 400 MB. The LLM runs in their browser. Requests stay on their device.</p>' +
    '<p>This is a public learning demo. It can’t charge a card or send an order to a store.</p>');
  el("identity").textContent = name;
  el("download").href = fileURL;
}

function github() {
  setup("Create a project",
    '<p>A GitHub <b>repository</b> is a folder online. Create a new one for this demo.</p>' +
    list(external("https://github.com/signup","Create an account") + ' and verify your email, or sign in. Keep this guide open.',
      'Open ' + external("https://github.com/new","New repository") + '. Choose your personal account. Name the project <b>camera-shopper</b> or another unused name.',
      'Choose <b>Public</b>. Turn on <b>Add README</b> to start with a short description. Select <b>Create repository</b>.',
      'Copy the new project’s address from the browser and paste it below.'),
    '<label for="repo">GitHub repository address</label><input id="repo" type="url" autocomplete="off" spellcheck="false" placeholder="https://github.com/yourname/camera-shopper">' +
    '<small>Only paste the public project link. Never enter a password or access token here.</small>',
    "Upload instructions",
    '<h2>Check your settings</h2><div class="line">Owner<b>Your username</b></div>' +
    '<div class="line">Visibility<b>Public</b></div><div class="line">Add README<b>On</b></div>' +
    '<p>GitHub Pages can host a public demo on GitHub Free. The files and their history will be public.</p>' +
    '<p>' + external("https://docs.github.com/en/repositories/creating-and-managing-repositories/quickstart-for-repositories","GitHub’s repository guide") + '</p>');
  el("repo").value = state.repo;
}

function upload() {
  setup("Upload one file",
    list('Open your repository and select the <b>Code</b> tab. Stay in the top folder where you see README.md.',
      'Choose <b>Add file</b>, then <b>Upload files</b>. Drag in only <b>index.html</b>. Keep reports, keys and other files off GitHub.',
      'Enter a short message such as “Add my shopper”. Choose the option to commit directly to the main branch, then <b>Commit changes</b>. A commit saves this version.'),
    confirmBox("I see index.html beside README.md in my repository."),
    "Set up Pages",
    '<h2>Look for these files</h2><span class="file-name">README.md</span><span class="file-name">index.html</span>' +
    external(state.repo,"Open my repository","primary") +
    '<p>If your branch has a different name from <b>main</b>, remember it for the next step.</p>');
}

function publish() {
  setup("Turn on GitHub Pages",
    '<p>This step makes the shopper accessible as a website. Only continue if you want it public.</p>' +
    list('Open the repository’s <b>Settings</b> tab and choose <b>Pages</b>.',
      'Under <b>Build and deployment</b>, set Source to <b>Deploy from a branch</b>.',
      'Select <b>main</b> or the branch you used. Choose <b>/ (root)</b>, the top folder. Select <b>Save</b>.',
      'Wait for the site link in Pages. This can take up to ten minutes. Refresh the settings page to check.'),
    confirmBox("GitHub shows my site link."),
    "Check my site",
    '<h2>Expected site address</h2><p class="address">' + publicURL() + '</p>' +
    external(state.repo + "/settings/pages","Open Pages settings","primary") +
    '<details><summary>No link yet?</summary><p>Check that index.html is in the selected folder and branch. Look in the repository’s Actions tab for a failed build. Confirm your email and check you own this public project.</p></details>' +
    '<p>' + external("https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site","GitHub Pages instructions") + '</p>');
}

function verify() {
  setup("Check the live shopper",
    '<p>Open the public site in a new tab. Check the name and $' + state.budget + ' limit. Look for version <b>' + state.release + '</b> at the bottom.</p>' +
    list('Select <b>Travel</b>, then <b>Load model and ask</b>. Allow about 400 MB on the first run.',
      'Expect <b>Pocket · $90</b>. Choose <b>Lost reply</b> and <b>Approve simulation</b>.',
      'Look for one order and receipt <b>R-1</b>. Copy the code after “Launch check passed” into this guide.'),
    '<label for="code">Launch check code</label><input id="code" autocomplete="off" spellcheck="false" maxlength="24">' +
    '<small>This checks the result you bring back. Winnilab doesn’t contact your website.</small>' +
    confirmBox("I ran this check on the public site, outside the preview."),
    "Check result",
    '<h2>Your public demo</h2><p class="address">' + publicURL() + '</p>' +
    external(publicURL(),"Open my site","primary") +
    '<details><summary>Page missing or out of date?</summary><p>Open ' + external(state.repo + "/settings/pages","Pages settings") +
    ' and choose Visit site. A 404 means the page wasn’t found. Check the spelling of index.html and allow time to publish. For a stale version, try a private window.</p></details>' +
    '<details><summary>No launch code?</summary><p>Use Wi-Fi and a recent desktop browser. Retry the exact Travel example with Lost reply selected. Check the version and hold off on sharing if the result differs.</p></details>');
}

function share() {
  setup("Share your shopper",
    '<p>The code matches this version. Ask one person to open the link, try a different request and tell you what they expected. Mention the model download and simulated checkout.</p>',
    '<a class="address" id="public-link" target="_blank" rel="noopener noreferrer" href="' + publicURL() + '">' + publicURL() + '</a>' +
    '<button id="copy">Copy site link</button><p>Keep a copy of this working index.html. Write down the request and the expected result so you can repeat the check after an update.</p>',
    "Monitor and improve",
    '<h2>After launch</h2><p><a href="monitor.html">Learn to monitor this version</a> using optional feedback codes.</p><details open><summary>Update or roll back</summary><p>Test your change first. Upload the new index.html to the same folder, commit and check the published version. If something breaks, upload your last working file and commit again.</p></details>' +
    '<details><summary>Take the site offline</summary><p>In ' + external(state.repo + "/settings/pages","Pages settings") +
    ', use the menu beside the live URL and select <b>Unpublish site</b>. To stop future deployments, set the source branch to <b>None</b> and save. Check the link in a private window. The repository and its history remain public.</p>' +
    '<p>' + external("https://docs.github.com/en/pages/getting-started-with-github-pages/unpublishing-a-github-pages-site","GitHub’s unpublishing guide") + '</p></details>');
  el("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(publicURL());
      hint.textContent = "Link copied.";
    } catch { hint.textContent = "Select the site link above and copy it manually."; }
  };
}

function show(i, focus = true) {
  if (fileURL) URL.revokeObjectURL(fileURL);
  state.step = i;
  el("lesson").dataset.step = i;
  el("counter").textContent = "Step " + (i + 1) + " of " + stages.length;
  el("path").replaceChildren(...stages.map((label, n) => {
    const button = document.createElement("button");
    button.innerHTML = "<span>" + (n + 1) + "</span>" + label;
    button.setAttribute("aria-label", "Step " + (n + 1) + ", " + label);
    button.disabled = n >= i;
    if (n === i) button.setAttribute("aria-current", "step");
    button.onclick = () => show(n);
    return button;
  }));
  back.hidden = i === 0;
  hint.textContent = "";
  [welcome,fileStep,github,upload,publish,verify,share][i]();
  save();
  el("save-note").textContent = storage ? "Progress stays in this tab." : "Keep this guide open. Reloading will clear your progress.";
  if (focus) {
    el("title").focus({preventScroll:true});
    el("counter").parentElement.scrollIntoView({block:"start"});
  }
}
function warn(id, message) {
  hint.textContent = message;
  el(id).focus();
}
next.onclick = () => {
  if (el("done") && !el("done").checked) return warn("done", "Finish the step and tick the box to continue.");
  switch (state.step) {
    case 0: {
      const name = el("name").value.trim();
      if (!nameOK(name)) return warn("name","Choose a short public name without brackets, keys or private details.");
      if (state.name !== name) state.release = version();
      state.name = name;
      break;
    }
    case 2: {
      const match = sitePattern.exec(el("repo").value.trim());
      if (!match) return warn("repo","Use https://github.com/username/project with no extra path. Choose a project name with letters, numbers, hyphens or underscores.");
      state.repo = "https://github.com/" + match[1] + "/" + match[2];
      break;
    }
    case 5:
      if (el("code").value.trim().toUpperCase() !== state.release + "-R1")
        return warn("code","That code doesn’t match your file. Check the version on the live page and repeat the Travel test.");
      break;
    case 6: location.href = "monitor.html"; return;
  }
  show(state.step + 1);
};
back.onclick = () => show(state.step - 1);
el("restart").onclick = () => el("confirm").showModal();
el("confirm").onclose = () => {
  if (el("confirm").returnValue !== "yes") return;
  el("confirm").returnValue = "";
  state.repo = "";
  state.release = version();
  show(0);
};
show(state.step, false);
