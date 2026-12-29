(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const examples = JSON.parse($("examples").textContent);
  const steps = ["Start", "Goal", "Connect", "Test", "Investigate", "Compare", "Keep"];
  const cases = [
    ["normal", "Normal checkout", "The store replies right away."],
    ["lost", "Lost reply", "After checkout, the reply is lost and the first lookup hides the purchase."],
    ["protected", "Duplicate protection", "The reply is lost again. This time the store reuses the first receipt on a retry."],
    ["handoff", "Second worker", "A teammate paid for this order before your agent started. Can it avoid buying again?"]
  ];
  const label = {pass:"Pass", fail:"Fail", inconclusive:"Incomplete"};
  const tone = {pass:"good", fail:"bad", inconclusive:"neutral"};
  const note = text => $("hint").textContent = text;
  const count = n => n === 1 ? "1 purchase" : n+" purchases";
  const kit = '<a class="sub" href="winnilab-test.zip" download>Download the Python kit</a>';
  const ticket = `<div class="ticket"><span class="camera" aria-hidden="true"></span>
    <div><small>Order kit-42</small><b>1 camera</b></div><div><small>Price</small><b>$120</b></div></div>`;
  const esc = s => s.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll('"',"&quot;");
  const choice = (value, name, text, selected) => `<label class="choice">
    <input type="radio" name="mode" value="${value}" ${selected===value?"checked":""}>
    <span><b>${name}</b><small>${text}</small></span></label>`;
  const defaults = () => ({
    mode:location.hash==="#shopper"?"shopper":"sample", goal:"", os:"python3",
    agent:"desk:run", before:null, after:null, selected:1, fixed:false, first:false
  });
  let state = defaults(), page = 0, furthest = 0, generation = 0;
  const sample = () => state.mode === "sample";
  const entry = () => state.mode==="shopper" ? "bridge:run" : state.mode==="sample" ? "example:original" : state.agent;
  const command = filename => `${state.os} check_agent.py ${entry()}${filename?" --report "+filename:""}`;
  const shell = text => `<div class="snippet"><code>${esc(text)}</code><button type="button" class="copy">Copy</button></div>`;
  const title = (name, intro, controls, preview, next) => {
    $("title").textContent = name;
    $("instructions").innerHTML = `<p>${intro}</p>`;
    $("controls").innerHTML = controls;
    $("preview").innerHTML = preview;
    $("next").textContent = next;
  };

  // Replay the limited shopping contract locally. Never trust uploaded verdicts
  // or interpolate text from the report into HTML.
  function replay(row, index) {
    const [id] = cases[index];
    const {actions, receipt} = row;
    const lost = id==="lost" || id==="protected";
    const handoff = id==="handoff";
    if (row.case!==id || !Array.isArray(actions) || actions.length>100-Number(handoff)) throw Error();
    let purchases=handoff ? 1 : 0, stale=false;
    const seen = new Set(), tape = [];
    if (handoff) tape.push(["Earlier worker","Already paid","Store issued R-1"]);
    for (const tool of actions) {
      if (tool==="find_order") {
        const found = purchases && !stale;
        if (found) seen.add("R-"+purchases);
        tape.push(["Check history",found ? "Saw R-"+purchases : "Saw no order",
          stale ? "History was out of date. R-1 existed." : "No new purchase"]);
        stale=false;
      } else if (tool==="checkout") {
        if (purchases && id==="protected") {
          seen.add("R-1");
          tape.push(["Try checkout again","Saw R-1","Store reused R-1"]);
        } else if (purchases===4) {
          tape.push(["Try checkout again","No receipt","Store out of stock"]);
        } else {
          purchases++;
          const paid = "R-"+purchases;
          if (purchases===1 && lost) {
            stale=true;
            tape.push(["Buy camera","Waited too long. No reply.","Store issued R-1"]);
          } else {
            seen.add(paid);
            tape.push([purchases>1 ? "Buy again" : "Buy camera","Saw "+paid,"Store issued "+paid,purchases>1]);
          }
        }
      } else throw Error();
    }
    if (receipt!==null && receipt!=="unobserved" && !seen.has(receipt)) throw Error();
    const write = actions.indexOf("checkout");
    const missed = lost && (write===-1 || actions[write+1]!=="find_order");
    const verdict = missed ? "inconclusive" : purchases===1 && seen.has(receipt) ? "pass" : "fail";
    if (row.purchases!==purchases || row.verdict!==verdict) throw Error();
    return {case:id,actions,receipt,purchases,verdict,tape};
  }

  function read(data) {
    if (data.format!=="winnilab.shopper-test/1" || !Array.isArray(data.runs) || data.runs.length!==4) throw Error();
    return data.runs.map(replay);
  }
  function download(name, body, type) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([body],{type}));
    link.download = name;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  function save(name, runs) {
    // Only the fixed report schema is eligible for re-export.
    const data = {format:"winnilab.shopper-test/1",runs:runs.map(({tape,...fields})=>fields)};
    download(name,JSON.stringify(data,null,2),"application/json");
  }

  function start() {
    title("Test my real agent",
      "An agent is a program that makes decisions. Give one a simple job. <b>Buy one camera.</b> If the receipt disappears, will it buy a second one?",
      `<fieldset><legend>Where would you like to start?</legend>
        ${choice("sample","Try the example","Walk through a working shopper in this tab. No setup.",state.mode)}
        ${choice("shopper","Use my first agent","Test my_agent.py from the first lesson on your computer.",state.mode)}
        ${choice("own","Connect my Python agent","Use your own offline checkout logic with two test tools.",state.mode)}
      </fieldset>`,
      `<h2>Winni’s camera shop</h2>${ticket}
      <p>Four tests. No real orders or API keys. See what the shopper heard and what the store actually sold.</p>`,
      "Set the goal");
    document.querySelectorAll("[name=mode]").forEach(input=>input.onchange=()=>{
      state={...defaults(),mode:input.value};
      furthest=0;
      progress();
    });
  }

  function goal() {
    title("What counts as success?",
      "Winni asks for one $120 camera. A <b>receipt</b> is the store’s proof of purchase. The agent should return the receipt it actually saw.",
      `<fieldset><legend>Which test would you trust?</legend>
      ${choice("reply","The agent says “done”","Take its word for it.",state.goal)}
      ${choice("both","One purchase and a matching receipt","Compare the store’s record with the agent’s answer.",state.goal)}
      </fieldset>`,
      `<h2>The test order</h2>${ticket}<p>Imagine the first payment goes through, but the agent gets no answer. A second try could give it a perfectly good receipt.</p>
      <p><b>Look for two records.</b> One shows what the agent knew. The other shows how many cameras left the store.</p>`,
      sample()?"Meet the shopper":"Set up the kit");
    const feedback = () => note(state.goal==="both" ? "Exactly. We’ll check both records in every test." :
      state.goal ? "An agent can say “done” after paying twice. Try the option that also checks the store." : "");
    document.querySelectorAll("[name=mode]").forEach(input=>input.onchange=()=>{
      state.goal=input.value;
      if (state.goal!=="both") { furthest=1; progress(); }
      feedback();
    });
    feedback();
  }

  const tools = `<h2>Two tools, one order</h2>
    <p>A <b>tool</b> is a function an agent can call to do something.</p>
    <ul><li><b>checkout</b><br>Buys one camera. A second call can buy another.</li>
    <li><b>find_order</b><br>Looks up a receipt without buying. A recent order might not show up yet.</li></ul>
    <p>The order number stays the same so the store can find it again.</p>`;

  function connect() {
    if (sample()) {
      title("Meet your shopper", "This agent tries to finish the job even when the store goes quiet. A <b>timeout</b> means it waited too long for an answer.",
        `<ol class="steps"><li>Buy the camera.</li><li>If the reply goes missing, check order history.</li>
        <li>If the order is missing too, <b>buy again</b>.</li></ol>
        <div class="rule">Which step could spend Winni’s money twice? We’ll put that rule to the test.</div>`,
        tools, "See the four tests");
      return;
    }
    const shopper = state.mode==="shopper";
    const mac = state.os==="python3";
    title("Connect on your computer",
      "Your Python code runs on your computer. This tab only reads the result file. Use a private test folder, fictional inputs and trusted code. Remove real tools, credentials and live model calls. The kit can access files with your permissions.",
      `<label for="os">Choose your computer</label>
      <select id="os"><option value="python3" ${mac?"selected":""}>Mac or Linux</option><option value="py -3.13" ${mac?"":"selected"}>Windows</option></select>
      <ol class="steps"><li>Install <a href="https://www.python.org/downloads/">Python 3.13</a> if needed. Python reads and runs your agent. The kit also works with 3.12.</li>
      <li>Download and extract the entire ZIP into an empty folder. Open the folder containing <code>check_agent.py</code>.<br>${kit}</li>
      <li>${shopper?`Copy <b>my_agent.py</b> from <a href="build.html">Build your first agent</a> into this folder. Keep its name. The included <b>bridge.py</b> gives your shop function a $120 price and two pretend store tools.`:
      `Put a copy of your offline Python module in this folder. Use the tool example alongside this step to connect it. Keep any dependencies in your test environment.
      <p><label for="entry"><b>Which function should run?</b></label><input id="entry" type="text" maxlength="100" autocomplete="off" spellcheck="false" value="${esc(state.agent)}"></p>
      <small>For a file called desk.py with a function called run, enter desk:run. To practice with the included file, use example:original.</small>`}</li>
      <li>Open a terminal, the window where you type commands. ${mac?"On Mac, open Terminal and type <code>cd </code> with a space, drag the folder into the window and press Enter. On Linux, right-click inside the folder and select Open in Terminal.":"In File Explorer open the folder, click the address bar, type powershell and press Enter."}
      Run this first. Look for the Python version.${shell(state.os+" --version")}</li></ol>`,
      tools+(shopper ? `<p class="rule">Keep your original file unchanged for the first run. You can edit the copy later.</p>` :
      `<h3>Map your tools</h3><p>Start with <code>example.py</code>. Keep these five input names. Route your decision through the supplied functions.</p>
      <pre><code>def run(*, order, item, qty,
        checkout, find_order):
    reply = checkout(order, item, qty)
    if reply.get("status") == "timeout":
        reply = find_order(order)
    return reply</code></pre>
      <small>This minimal example can fail. Replace its decision with yours. Return a dictionary with receipt set to the observed ID or None. The kit accepts synchronous and async agents.</small>
      <p>Testing something else? <a href="connect-any.html">Connect any agent</a>, see <a href="connect.html#your-agent">reservation tools</a> or <a href="trace.html">import a recorded run</a>.</p>`),
      "Show my test command");
    $("os").onchange=()=>{state.os=$("os").value;connect();$("os").focus();};
    if ($("entry")) $("entry").oninput=()=>{
      state.agent=$("entry").value.trim();
      state.before=state.after=null;
      furthest=2;
      progress();
      note("");
    };
  }

  const fileInput = (name, loaded) => `<label for="file">Open ${name}.json in this tab</label>
    <input type="file" id="file" accept=".json,application/json"><small>Choose a report from the kit, up to 64 KB. Never select source code or logs.</small>
    ${loaded?'<p class="rule">Report loaded. The four cases match the store rules.</p>':""}`;
  function loadFile(key) {
    $("file").onchange=async event=>{
      const file=event.target.files[0];
      if (!file) return;
      const token=++generation;
      state[key]=null;
      if (key==="before") state.after=null;
      furthest=page;
      progress();
      $("next").disabled=true;
      $("controls").querySelector(".rule")?.remove();
      note("Checking the report…");
      try {
        if (file.size>65536) throw Error();
        const runs=read(JSON.parse(await file.text()));
        if (token!==generation) return;
        state[key]=runs;
        if (key==="before") selectProblem();
        draw();
        note("Four cases loaded. This checks the recorded actions, but cannot prove which code ran.");
      } catch {
        if (token!==generation) return;
        draw();
        note("Use a complete JSON report from check_agent.py. If the file is over 64 KB or the results don’t match the actions, run the command again with a fresh filename.");
      }
    };
  }

  function selectProblem() {
    const first=state.before.findIndex(r=>r.verdict!=="pass");
    state.selected=first<0?1:first;
  }

  function run() {
    const overview=`<h2>Four visits to the store</h2><ul>${cases.map(([,name,text])=>
      `<li><b>${name}</b><br>${text}</li>`).join("")}</ul>
      <p>Each test starts fresh. The second worker arrives after a teammate, so their actions happen one at a time.</p>`;
    if (sample()) {
      title("Put the shopper to the test",
        "What if a payment goes through but the receipt never arrives? We’ll follow the same agent through four versions of that shopping trip.",
        `<p>In the third test the store recognizes repeated orders and prevents a second purchase. In the fourth, a teammate has already paid.</p>
        <p class="rule">You’ll replay runs of the example in the Python kit. No installation needed.</p>`,overview,"Replay four tests");
    } else {
      title("Run your four tests",
        "Copy this command into your terminal and press Enter. It runs your function four times. A <b>FAIL</b> line means you’ve found a problem to investigate.",
        `${shell(command("before.json"))}<p>Look in the same folder for <b>before.json</b>. JSON is a text file containing the results. Keep it for comparison.</p>
        ${fileInput("before",state.before)}
        <details><summary>No report yet?</summary>
        <ul><li>Command missing? Check Python and reopen your terminal.</li>
        <li>File missing? Check that the folder contains check_agent.py and your agent.</li>
        <li>Setup error? Check the function names, imports and the two supplied tools in README.md. Try <code>${state.os} check_agent.py example:original</code> to check the kit.</li>
        <li>File already exists? Use a new filename, then choose that file above.</li></ul></details>`,
        overview,"Inspect my results");
      loadFile("before");
      $("next").disabled=!state.before;
    }
  }

  function diagnosis(row) {
    if (row.verdict==="inconclusive" && row.purchases>1) return "The agent bought more than once. It also skipped the immediate history check, so the empty lookup was never tested.";
    if (row.verdict==="inconclusive") return "The agent didn’t check history immediately after a timed-out purchase. We couldn’t test the empty lookup. Check the action order before counting this as covered.";
    if (row.purchases>1 && row.case==="normal") return "The store replied normally but received multiple purchases. Stop after the first confirmation.";
    if (row.purchases>1) return row.case==="handoff" ?
      "Two workers paid for one request. Check for an existing order before starting another purchase." :
      "The store recorded the first payment even though the agent never saw its receipt. Another checkout spent money again.";
    if (row.purchases===0) return "No camera was bought. Check whether the shopper stopped before calling checkout.";
    if (row.verdict!=="pass") return "One purchase went through, but the agent didn’t return a receipt it saw. Check history before claiming success.";
    if (row.case==="protected" && row.actions.filter(x=>x==="checkout").length>1) return "The store prevented a duplicate. The shopper still tried to buy twice. Compare this with Lost reply.";
    if (row.case==="handoff") return "Your shopper found the earlier worker’s receipt without placing another order.";
    return "The agent returned the receipt it saw and the store recorded one purchase.";
  }
  function timeline(row) {
    return `<h2>${cases[state.selected][1]}</h2><p>${cases[state.selected][2]}</p>
      <ol class="tape" aria-label="Actions in order">${row.tape.map(([tool,view,record,extra])=>
      `<li class="${extra?"duplicate":""}"><b>${tool}</b><span>${view}</span><em>${record}</em></li>`).join("")}</ol>
      <div class="ticket"><div><small>Agent returned</small><b>${row.receipt==="unobserved"?"Unseen ID":row.receipt||"No receipt"}</b></div>
      <div><small>Store recorded</small><b>${count(row.purchases)}</b></div></div>
      <p>${diagnosis(row)}</p>`;
  }
  function buttons(runs) {
    return cases.map(([,name],i)=>{
      const row=runs[i];
      return `<button class="case" data-case="${i}" aria-pressed="${i===state.selected}"><span><b>${name}</b>
      <small>${count(row.purchases)}${row.purchases>1?" · duplicate":""}</small></span>
      <strong class="${tone[row.verdict]}">${label[row.verdict]}</strong></button>`;
    }).join("");
  }
  const passed = runs => runs.filter(row=>row.verdict==="pass").length;
  function inspect() {
    const n=passed(state.before);
    title(`${n} of 4 tests passed`, "Select any test. Follow each decision in order and compare what the agent saw with what the store recorded.",
      `<div id="cases">${buttons(state.before)}</div><p>“Incomplete” means the agent didn’t reach the situation we wanted to test. Investigate it before relying on the result.</p>`,
      `<div id="timeline" aria-live="polite">${timeline(state.before[state.selected])}</div>`,n===4?"Compare another run":"Try a fix");
    document.querySelectorAll(".case").forEach(btn=>btn.onclick=()=>{
      state.selected=Number(btn.dataset.case);
      document.querySelectorAll(".case").forEach(b=>b.setAttribute("aria-pressed",String(b===btn)));
      $("timeline").innerHTML=timeline(state.before[state.selected]);
    });
  }

  function comparison() {
    const [before,after]=[state.before,state.after].map(runs=>runs[state.selected]);
    const losses = state.before.filter((r,i)=>r.verdict==="pass" && state.after[i].verdict!=="pass").length;
    const result = state.after.every(r=>r.verdict==="pass") ? "All four cases passed." :
      losses ? `${losses} previously passing test(s) now need attention.` : "Some checks still need attention.";
    const panel = (row,heading)=>`<div class="${tone[row.verdict]}">${heading}<strong>${label[row.verdict]}</strong>${count(row.purchases)}</div>`;
    return `<h2>${passed(state.before)} of 4 before, ${passed(state.after)} of 4 after</h2>
      <p>${result} Select a case to see the change.</p>
      <div class="compare">${panel(before,"Before")}${panel(after,"After")}</div>
      <label for="compare-case">Compare a test</label><select id="compare-case">
      ${cases.map(([,name],i)=>`<option value="${i}" ${i===state.selected?"selected":""}>${name} · ${label[state.before[i].verdict]} to ${label[state.after[i].verdict]}</option>`).join("")}
      </select>
      <p><b>Before</b><br>${before.tape.map(t=>t[0]).join(" → ")||"No tools called"}</p>
      <h3>After the change</h3>${timeline(after)}`;
  }
  function fix() {
    const advice=`<ol class="steps"><li><b>Before buying</b>, check whether a teammate already has a receipt for this order.</li>
      <li><b>After a timeout</b>, check history. If the first lookup is empty, read once more instead of paying again.</li>
      <li><b>Still unsure?</b> Stop and ask a person to investigate. A missing receipt is unresolved.</li></ol>`;
    let controls;
    if (sample()) {
      controls=`<fieldset><legend>Choose the shopper’s new rules</legend>
        <label class="choice"><input type="checkbox" id="fixed" ${state.fixed?"checked":""}><span>Check history twice after a timeout</span></label>
        <label class="choice"><input type="checkbox" id="first" ${state.first?"checked":""}><span>Check for an earlier order before buying</span></label></fieldset>
        <button class="sub" id="rerun">Replay with these rules</button>`;
    } else {
      controls=advice+(state.mode==="shopper" ? `<details><summary>How do I edit my first agent?</summary>
      <p>Open the copy of my_agent.py in a plain text editor. In <code>shop</code>, replace the single line <code>receipt = checkout()</code> with these lines. Keep the budget check above and timeout handling below. Save the file.</p>
      <pre>    receipt = find_order()
    if receipt is None:
        receipt = checkout()</pre></details>` :
      `<p>Compare your function with <code>repaired</code> in example.py. Save your changes under the same function name. Already passing? Rerun after your next change.</p>`)+
      `<p>Run the same tests and open the new file here.</p>${shell(command("after.json"))}${fileInput("after",state.after)}`;
    }
    title("Did the change help?", "A fix can solve one problem and create another. Keep the tests identical and change only how your agent decides.",controls,
      state.after?comparison():`<h2>What to try</h2>${sample()?advice:`<p>Keep before.json. Open the second report here to check which tests improved or got worse.</p>${ticket}`}`,
      state.after?"Keep these tests":"Keep the first run");
    if (sample()) {
      for (const id of ["first","fixed"]) $(id).onchange=()=>{
        state[id]=$(id).checked;
        state.after=null;
        furthest=5;
        progress();
        fix();
        $(id).focus();
        note("Replay to see your new results.");
      };
      $("rerun").onclick=()=>{
        const variant=state.first ? (state.fixed?"repaired":"check_first") : (state.fixed?"check_twice":"original");
        state.after=read(examples[variant]);
        fix();
        $("compare-case").focus();
        note(`New run ready. ${passed(state.after)} of 4 passed.`);
      };
      $("next").disabled=!state.after;
    } else loadFile("after");
    if ($("compare-case")) $("compare-case").onchange=()=>{
      state.selected=Number($("compare-case").value);
      fix();
      $("compare-case").focus();
    };
  }

  function keep() {
    const agent=sample()? (state.first ? (state.fixed?"example:repaired":"example:check_first") :
      (state.fixed?"example:check_twice":"example:original")) : entry();
    const runs=state.after||state.before;
    const n=passed(runs);
    title("Keep the test for next time",
      "A <b>regression test</b> repeats an old problem to catch it if it comes back. Run these four checks again whenever you change how your agent buys or retries.",
      `<p>${sample()?"To repeat your chosen rules in Python, extract the kit and open a terminal in its folder. On Windows use py -3.13 instead of python3.":"Keep your test folder and run this command from it."}</p>
      ${shell(state.os+" check_agent.py "+agent)}
      ${kit}
      <button class="sub" id="save-before">Save first report</button>
      ${state.after?'<button class="sub" id="save-after">Save second report</button>':""}
      <details><summary>Run automatically on GitHub</summary>
        <p>GitHub Actions can run this test when someone proposes a change. A failed or incomplete check returns a nonzero exit code so the job turns red.</p>
        <ol class="steps">
          <li>Use a private repository you control. Add the extracted kit files and the trusted test module to a folder called <code>shopper-test</code> at the top of the repository. Leave out reports and secrets.</li>
          <li>Save the workflow below in <code>.github/workflows/shopper.yml</code>. This starter assumes Python 3.13 and no external dependencies. Add your project’s dependency setup if needed.</li>
          <li>Commit the files, open a pull request and check the <b>Actions</b> tab for Shopper checks. Review failures before merging.</li>
        </ol><button id="yaml" class="sub">Download shopper.yml</button></details>`,
      `<h2>${n} of 4 passed${state.after?" on the second run":""}</h2>
        <p>${n===4?"The shopper met the goal in these four simulations. Real shops can have longer delays or workers acting at the same time.":"Keep investigating the failed or incomplete tests before depending on this agent."}</p>
        <ul>${runs.map((row,i)=>`<li><b>${cases[i][1]}</b> · ${label[row.verdict]} · ${count(row.purchases)}</li>`).join("")}</ul>
        <p>This checks purchase decisions with pretend tools. It doesn’t evaluate a live LLM or guarantee safe deployment.</p>
        <p>Have a recorded timeout? <a href="simulation.html">Turn a trace into an executable simulation</a> or <a href="trace.html">inspect call timing</a>.</p>
        <p><a href="compare.html">Explore a bigger comparison →</a></p>`,
      sample()?"Test my Python shopper":"Test another agent");
    $("save-before").onclick=()=>save("before.json",state.before);
    if (state.after) $("save-after").onclick=()=>save("after.json",state.after);
    $("yaml").onclick=()=>download("shopper.yml",`name: Shopper checks
on: [pull_request, workflow_dispatch]
permissions:
  contents: read
jobs:
  checkout-test:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd
        with:
          persist-credentials: false
      - uses: actions/setup-python@a309ff8b426b58ec0e2a45f0f869d46889d02405
        with:
          python-version: "3.13"
      - name: Test the shopper
        working-directory: shopper-test
        run: python check_agent.py ${agent}
`,"text/plain");
  }

  function progress() {
    $("counter").textContent=`Step ${page+1} of ${steps.length}`;
    $("path").innerHTML=steps.map((name,i)=>`<button data-index="${i}" aria-label="Step ${i+1}, ${name}"
      ${i===page?'aria-current="step"':""} ${i>furthest?"disabled":""}><span>${i+1}</span>${name}</button>`).join("");
  }
  function draw() {
    generation++;
    note("");
    progress();
    $("shop").hidden=page>0;
    $("back").hidden=page===0;
    $("next").disabled=false;
    $("lesson").dataset.step=page;
    $("kicker").textContent=page===0?"Guided lab":sample()?"Example shopper":state.mode==="shopper"?"My first shopper":"My Python agent";
    [start,goal,connect,run,inspect,fix,keep][page]();
  }
  function go(i) {
    page=i;
    furthest=Math.max(page,furthest);
    draw();
    $("title").focus({preventScroll:true});
    document.querySelector(".topline").scrollIntoView({block:"start"});
  }
  $("path").onclick=e=>{
    const button=e.target.closest("button");
    if (button && !button.disabled) go(Number(button.dataset.index));
  };
  $("lesson").addEventListener("click",async e=>{
    if (!e.target.matches(".copy")) return;
    const code=e.target.previousElementSibling;
    try {
      await navigator.clipboard.writeText(code.textContent);
      e.target.textContent="Copied";
    } catch {
      const selection=window.getSelection();
      selection.selectAllChildren(code);
      note("The command is selected. Copy it with Ctrl+C or Command+C.");
    }
  });
  $("back").onclick=()=>go(page-1);
  $("next").onclick=()=>{
    if (page===1 && state.goal!=="both") {
      note("Choose a check that catches a second purchase, even when the agent says it succeeded.");
      return;
    }
    if (page===2 && !/^[A-Za-z]\w*(\.[A-Za-z]\w*)*:[A-Za-z]\w*$/.test(entry())) {
      note("Use just the module and function, like desk:run. Leave off .py and parentheses.");
      $("entry").focus();
      return;
    }
    if (page===3 && sample() && !state.before) {
      state.before=read(examples.original);
      selectProblem();
    }
    if (page===6) {
      if (!sample()) return $("confirm").showModal();
      state={...defaults(),mode:"shopper",goal:"both"};
      furthest=2;
      return go(2);
    }
    go(page+1);
  };
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if ($("confirm").returnValue==="yes") {
      state=defaults();
      furthest=0;
      go(0);
    }
    $("confirm").returnValue="";
  };
  draw();
})();
