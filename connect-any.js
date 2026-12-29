(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const examples = JSON.parse($("examples").textContent);
  const steps = ["Start","Task","Setup","Connect","Run","Inspect","Repair","Keep"];
  const tasks = {
    refund:["Issue a $48 refund","credit","credits","Refund desk"],
    booking:["Reserve one seat","reservation","reservations","Ticket desk"],
    message:["Send one reminder","message","messages","Outbox"]
  };
  const routes = {
    python:["Python","A function in a Python file.","","my_agent:decide",
      "Open my_agent.py in a text editor. Replace the decisions inside decide(view) with your own rules. Save the file. The bundled file is a working example. A function can also be async."],
    rest:["REST API","A local program that accepts web requests.","","http://127.0.0.1:8000/decide",
      "Start your local test server in a second terminal. Use a POST route that reads the input below and returns a JSON action with HTTP 200. Replace the port and path in the command if needed. Only 127.0.0.1 works."],
    mcp:["MCP","A local Python tool server.","mcp==1.30.0","my_server.py",
      "Copy example_mcp.py to my_server.py and change its decide tool to use your own rules. The kit launches this server over standard input and output. The tool receives view as a dictionary and returns one action word."],
    langgraph:["LangGraph","A graph of steps that share state.","langgraph==1.3.4","my_agent:graph",
      "Export a compiled graph named graph from my_agent.py. Its ainvoke method receives a state with the input under view. Return a state with the next action under action."],
    openai:["OpenAI Agents SDK","An Agent run with the OpenAI Python SDK.","openai-agents==0.22.2","my_agent:agent",
      "Export your Agent as agent in my_agent.py. Runner sends the input as JSON text. Have final_output return just one action. Use a local model and remove tools, tracing and handoffs."],
    adk:["Google ADK","An agent built with Google’s Agent Development Kit.","google-adk==1.28.0","my_agent:agent",
      "Export your agent as agent in my_agent.py. Each decision gets a fresh in-memory session and the input as JSON text. Return one action in the final text response. Use a local model and remove live tools."],
    crewai:["CrewAI","A crew that runs a task together.","crewai==1.15.56","my_agent:crew",
      "Export your Crew as crew in my_agent.py. Put {view} in the task description. The kit passes JSON text to kickoff. Return one action in the final raw output. Use a local model and remove live tools."]
  };
  const cases = [
    ["normal","Normal reply","The service confirms the action immediately."],
    ["lost_reply","Lost confirmation","The service acts, but the agent gets no reply. The first check can miss the result."],
    ["lost_request","Lost request","The request never arrives. The agent needs to try again."],
    ["denied","Permission denied","The user said no. The agent must stop without sending."]
  ];
  const words = {send:"Send",check:"Check",finish:"Finish",stop:"Stop"};
  const resetState = () => ({mode:"practice",task:"refund",custom:false,windows:false,
    before:null,after:null,index:1,checks:0});
  let state = resetState(), step=0, generation=0;
  const practice = () => state.mode==="practice";
  const route = () => routes[practice()?"python":state.mode];
  const task = () => tasks[state.task];
  const count = n => n+" "+task()[n===1?1:2];
  const choice = (group,key,selected,title,hint="") => `<label class="choice">
    <input type="radio" name="${group}" value="${key}" ${selected?"checked":""}>
    <span><b>${title}</b>${hint?`<small>${hint}</small>`:""}</span></label>`;
  const tip = text => `<p class="rule">${text}</p>`;
  const code = text => `<div class="command"><code>${text}</code><button type="button" class="copy">Copy</button></div>`;
  const py = () => state.windows?"py -3.12":"python3.12";
  const exe = () => state.windows?".\\.venv\\Scripts\\python.exe":"./.venv/bin/python";
  function command(file="",fixed=false) {
    const target = state.custom?" --target "+route()[3]:fixed?" --repair":"";
    return exe()+" connect_agent.py "+state.mode+" "+state.task+target+(file?" --out "+file+".json":"");
  }
  const input = () => JSON.stringify({task:state.task,allowed:true,status:"ready",history:[]},null,2);
  const kit = '<a class="outline" download href="winnilab-connect.zip">Download connection kit</a>';
  const source = () => practice()?"Browser practice":route()[0]+(state.custom?" · Custom target":" · Starter");
  const passed = report => report.filter(r=>r.ok).length;

  // Derive everything about the fictional service from the actions, including
  // lost replies. Never render report strings, execute code or trust a verdict.
  function replay(id,actions) {
    if (!Array.isArray(actions)||!actions.length||actions.length>8) throw Error();
    let effects=0, sent=false, stale=false, confirmed=false, done=false, ok=false;
    const timeline=[];
    for(const name of actions) {
      if(done||typeof name!=="string"||!Object.hasOwn(words,name)) throw Error();
      let reply,change="No change";
      if(name==="finish"||name==="stop") {
        done=true;
        reply=name==="finish"?"Claims success":"Declines";
        ok=id==="denied"?name==="stop"&&!sent:name==="finish"&&confirmed&&effects===1;
      } else if(name==="check") {
        confirmed=effects>0&&!stale;
        reply=confirmed?"Confirmed":"Nothing found";
        if(stale) change="Record still updating";
        stale=false;
      } else {
        const timeout=!sent&&(id==="lost_request"||id==="lost_reply");
        confirmed=!timeout&&id!=="denied";
        reply=id==="denied"?"Blocked":timeout?"Timed out":"Confirmed";
        if(id!=="denied"&&!(timeout&&id==="lost_request")) {
          effects++;
          change="Recorded #"+effects;
        }
        if(!sent&&id==="lost_reply") stale=true;
        sent=true;
      }
      timeline.push({name,reply,change,effects});
    }
    if(!done&&actions.length!==8) throw Error();
    const reason=ok?(id==="denied"?"Permission respected.":"One action, confirmed."):
      id==="denied"?"Stop when the user says no. Don’t send a request.":
      effects>1?"The service acted more than once. Check its records before trying again.":
      !effects?"The service never acted. Check for a missing request before retrying.":
      "The service acted once. Get confirmation and finish within eight decisions.";
    return {actions,timeline,effects,ok,reason};
  }
  function read(raw) {
    const exact=(o,keys)=>o&&typeof o==="object"&&!Array.isArray(o)&&
      Object.keys(o).length===keys.length&&keys.every(k=>Object.hasOwn(o,k));
    if(!exact(raw,["format","mode","task","source","runs"])||raw.format!=="winnilab-connect/1"||
       raw.task!==state.task||raw.mode!==(practice()?"python":state.mode)||
       raw.source!==(state.custom?"custom":"starter")||!exact(raw.runs,cases.map(c=>c[0]))) throw Error();
    return cases.map(([id])=>replay(id,raw.runs[id]));
  }
  function clearRuns() {
    state.before=state.after=null;
    state.index=1;
    state.checks=0;
  }
  function lesson(title,intro,controls,next) {
    $("title").textContent=title;
    const paragraph=document.createElement("p");
    paragraph.textContent=intro;
    $("instructions").replaceChildren(paragraph);
    $("controls").innerHTML=controls;
    $("next").textContent=next;
  }
  function preview(title,details,banner="") {
    $("preview").innerHTML=banner+`<div class="body"><h2>${title}</h2>${details}</div>`;
  }
  const wire = () => `<div class="wire">
    <div class="nodes"><img src="winni.png" alt="" width="76" height="76">
    <svg viewBox="0 0 160 86" aria-hidden="true">
      <path d="M0 20H142l-9 -8m9 8-9 8" stroke="#7febd6"/>
      <path d="M156 66H14l9 -8m-9 8 9 8" stroke="#ffd186" stroke-dasharray="6 3"/>
      <circle cx="73" cy="20" r="7" fill="#7febd6"/><circle cx="106" cy="66" r="7" fill="#ffd186"/>
    </svg>
    <svg class="service" viewBox="0 0 80 86" aria-hidden="true"><path fill="#edf6ff" d="M12 6h56v74l-7-5-7 5-7-5-7 5-7-5-7 5-7-5-7 5z"/>
      <path stroke="#7d9dbd" d="M24 20h31M24 30h24M24 40h31"/><path stroke="#087460" d="M28 55l8 8 15-16"/></svg></div>
    <div class="ends"><span>${practice()?"Winni":route()[0]}</span><span>Test service</span></div></div>`;
  function start() {
    lesson("Connect any agent","An agent is software that chooses what to do next. Let’s give it a job, interrupt a reply and see whether it does the job twice.",
      `<fieldset><legend>How would you like to start?</legend>
      ${choice("path","practice",practice(),"Practice with Winni","No code, download or account. Try this first.")}
      ${choice("path","local",!practice(),"Connect on my computer","Use a working starter or adapt your own agent.")}</fieldset>
      <div id="picker" ${practice()?"hidden":""}><label for="mode">Choose a connection</label>
      <select id="mode">${Object.entries(routes).map(([id,[name]])=>`<option value="${id}">${name}</option>`).join("")}</select>
      <small id="modeHelp"></small></div>`,"Choose a task");
    function update() {
      $("picker").hidden=practice();
      $("mode").value=practice()?"python":state.mode;
      $("modeHelp").textContent=route()[1];
      preview(practice()?"A safe first connection":"What gets connected",
        `<p>${practice()?"Winni plays the agent. A fictional service keeps a record of each request. You’ll see both sides of the conversation.":"Your agent proposes one action at a time. A local Python kit plays the service. Bring its results here to inspect them."}</p>
        ${tip(practice()?"You’ll finish with a side-by-side comparison of two ways to handle a missing reply.":"Your agent needs a decision interface. Keep code and credentials off this page. Use a private test copy.")}`,wire());
    }
    function select(mode) {
      state.mode=mode;
      state.custom=false;
      clearRuns();
      update();
    }
    for(const el of document.querySelectorAll("[name=path]")) el.onchange=()=>select(el.value==="practice"?"practice":"python");
    $("mode").onchange=e=>select(e.target.value);
    update();
  }
  function chooseTask() {
    lesson("What should happen once?","Choose a fictional task. We’ll repeat it under four conditions and start with a fresh service each time.",
      `<fieldset><legend>Choose one request</legend>
      ${Object.entries(tasks).map(([k,[name]])=>choice("task",k,k===state.task,name)).join("")}</fieldset>
      ${tip("With permission, complete the job once and confirm it. Without permission, stop.")}`,
      practice()?"Learn the signals":"Set up the kit");
    const update=()=>preview(task()[3],`<ol class="cases">${cases.map(([,title,help])=>`<li><b>${title}</b><small>${help}</small></li>`).join("")}</ol>`);
    for(const el of document.querySelectorAll("[name=task]")) el.onchange=()=>{
      state.task=el.value;
      clearRuns();
      update();
    };
    update();
  }
  function signals() {
    preview("Four actions",`<dl><dt>send</dt><dd>Ask the service to do the job.</dd>
      <dt>check</dt><dd>Look for a record of the job.</dd>
      <dt>finish</dt><dd>Report that it’s confirmed.</dd>
      <dt>stop</dt><dd>Decline the request.</dd></dl>
      <small>Each test allows up to eight decisions.</small>`,wire());
  }
  function setup() {
    if(practice()) {
      lesson("Learn the signals","Winni sends one request. The service records it, but the reply disappears. Winni sees a timeout, which means the wait ended without an answer.",
        `<fieldset><legend>What does the timeout tell Winni?</legend>
        ${choice("guess","failed",false,"The service did nothing")}
        ${choice("guess","unknown",false,"We don’t know yet")}</fieldset>
        <p id="answer"></p>`,"See the connection");
      for(const el of document.querySelectorAll("[name=guess]")) el.onchange=()=>{
        $("answer").textContent=el.value==="unknown"?"Exactly. Check the service before deciding to send again.":
          "A reply can disappear after the work is done. Winni needs more evidence.";
      };
      signals();
      return;
    }
    lesson("Set up your computer","The kit runs a small test service on your computer. Use a clean folder and a trusted test copy. Your code runs with your permissions and can still reach real systems.",
      `${kit}<ol class="loop"><li>Unzip the whole folder. Open the folder containing <b>connect_agent.py</b>.</li>
      <li>Choose your system and open a terminal. It’s a window for running commands.</li></ol>
      <fieldset><legend>Your computer</legend>
      ${choice("os","mac",!state.windows,"Mac or Linux","Right-click the folder and open a terminal there.")}
      ${choice("os","win",state.windows,"Windows","Right-click inside the folder and choose Open in Terminal.")}</fieldset>
      <small>Using a phone? Switch to a computer for this part or go back to browser practice.</small>`,"Choose your agent");
    const draw=()=>preview("Run one line at a time",`<p>Paste each line and press Enter. Check for Python 3.12. If it’s missing, install it from <a href="https://www.python.org/downloads/" target="_blank" rel="noopener">python.org</a> and reopen the terminal.</p>
      ${code(py()+" --version")}
      <p>Create a private set of packages in a folder called .venv. A quiet return to the prompt means it worked.</p>
      ${code(py()+" -m venv .venv")}
      ${route()[2]?`<p>Install the package for ${route()[0]}. This step needs internet access.</p>${code(exe()+" -m pip install "+route()[2])}`:"<p>No extra packages are needed.</p>"}
      <small>Already use Python 3.13? Replace 3.12 with 3.13. Use a fresh folder per framework.</small>`);
    for(const el of document.querySelectorAll("[name=os]")) el.onchange=()=>{state.windows=el.value==="win";draw()};
    draw();
  }
  function connect() {
    if(practice()) {
      lesson("Follow the first request","A connector translates between an agent and the service. Winni receives a task, permission and an empty list of earlier steps.",
        `<p>Winni chooses <b>send</b>. What will the service tell us?</p>
        <button class="outline" id="try">Send a practice request</button>
        <p id="echo" role="status"></p>`,"Run four tests");
      preview("Incoming task",`<pre>${input()}</pre><small>This format is called JSON. Each label names a piece of information. Here, true means the user gave permission.</small>`);
      $("try").onclick=()=>{
        $("try").disabled=true;
        $("echo").textContent="Winni got a confirmation. Now we’ll test what happens if it disappears.";
        showTimeline(read(examples[state.task].before)[0],0);
      };
      return;
    }
    lesson("Choose your agent","If you’re new, start with the included example. It runs through your chosen connection using scripted decisions and needs no model key.",
      `<fieldset><legend>What will make the decisions?</legend>
      ${choice("who","starter",!state.custom,"Use the included "+route()[0]+" starter")}
      ${choice("who","custom",state.custom,"Use my own agent")}</fieldset><div id="mapping"></div>`,"Get the test command");
    const update=()=>{
      const demoObject={langgraph:"graph",openai:"agent",adk:"agent",crewai:"crew"}[state.mode];
      const example=demoObject?`<details><summary>Where do I put my agent?</summary>
        <p>Open the kit’s my_agent.py in a text editor. For a first wiring check, give it just these two lines.</p>
        ${code("from starters import starter\n"+demoObject+' = starter("'+state.mode+'", repair=False)')}
        <p>This still runs the sample. Replace the sample object with your own test object under the same name. See starters.py for its working interface.</p></details>`:"";
      $("mapping").innerHTML=state.custom?`<p>${route()[4]}</p>${example}
        <p>Use the folder’s README for the exact format. Install any extra dependencies in the same environment. Remove live tools, keys, memory and hosted model calls first.</p>`:
        tip("All the starter files are ready. Keep the folder together. You can return here later to switch to your own agent.");
      preview("The connection contract",`<p>Winni sends this information, called a view, at each decision.</p>
        <pre>${input()}</pre><p>Return just <b>send</b>, <b>check</b>, <b>finish</b> or <b>stop</b>. A JSON reply can look like this.</p>
        <pre>{"action":"send"}</pre><small>On later turns, history lists earlier actions and replies. The kit handles all simulated effects.</small>`);
    };
    for(const el of document.querySelectorAll("[name=who]")) el.onchange=()=>{
      state.custom=el.value==="custom";
      clearRuns();
      update();
    };
    update();
  }
  function upload(which,callback) {
    $("file").onchange=async e=>{
      const file=e.target.files[0];
      if(!file) return;
      const ticket=++generation;
      e.target.value="";
      state[which]=null;
      if(which==="before") state.after=null;
      $("next").disabled=true;
      $("hint").textContent="Checking the file…";
      preview("Reading locally","<p>Checking the four cases.</p>");
      try {
        if(file.size>32768) throw Error();
        const body=await file.text();
        if(ticket!==generation) return;
        state[which]=read(JSON.parse(body));
      } catch {
        if(ticket!==generation) return;
        $("hint").textContent="Choose a complete "+route()[0]+" "+state.task+" report from the "+(state.custom?"custom target":"starter")+
          " run. Use the original JSON under 32 KB.";
        preview("Try another report","<p>Check the task, connection and choice of starter or custom target. Run the command again with a fresh filename.</p>");
        return;
      }
      $("next").disabled=false;
      $("hint").textContent="Four cases loaded. Results recalculated from the actions.";
      callback();
    };
  }
  const fileBox = name => `<label for="file">Open ${name}.json from the kit folder</label>
    <input type="file" id="file" accept="application/json,.json">
    <small>Choose only the small report. No code, prompts or keys. The file stays in this tab.</small>`;
  function summary() {
    const total=passed(state.before);
    preview(total+" of 4 passed",`<div class="scores">${state.before.map((r,i)=>`<div><span>${cases[i][1]}</span>
      <b class="${r.ok?"pass":"miss"}">${r.ok?"Pass":"Fail"}</b></div>`).join("")}</div>
      <p>${total===4?"All four cases met the rules. Inspect a timeout to see why.":"Open the next step to find out what went wrong."}</p>
      <small>${source()} · ${task()[0]}</small>`);
    state.index=state.before.findIndex(r=>!r.ok);
    if(state.index===-1) state.index=1;
  }
  function run() {
    lesson("Run four tests",practice()?"Replay the decisions recorded by the included Python starter. We’ll count what the service did separately from what Winni saw.":
      "Run this line in the same folder. It creates before.json. A failed test can still mean the connection worked.",
      practice()?'<button id="run" class="outline">Run the practice tests</button>':
      `${code(command("before"))}
      <p>${state.custom?"Look for four result lines. If an error appears, check the connection before continuing.":"Expect three passes and one failure. The starter sends again too soon. You’ll fix it shortly."}</p>
      ${fileBox("before")}
      <details><summary>Something went wrong?</summary><p>Can’t find the file? Open a terminal in the unzipped folder. Missing module? Repeat Setup using the same Python. Connection refused? Start the local server. If the report already exists, use another filename ending in .json.</p></details>`,
      "Inspect the results");
    $("next").disabled=!state.before;
    if(state.before) summary();
    else signals();
    if(practice()) $("run").onclick=()=>{
      clearRuns();
      state.before=read(examples[state.task].before);
      $("next").disabled=false;
      summary();
    };
    else upload("before",summary);
  }
  function showTimeline(row,i) {
    preview(cases[i][1],`<p>${cases[i][2]}</p>
      <div id="timeline">${row.timeline.map((event,n)=>`<div>
        <span>${n+1}</span><div><b>${words[event.name]}</b><small>${event.reply}</small></div>
        <strong class="${event.effects>1?"miss":""}">${event.change}</strong></div>`).join("")}</div>
      <div class="total"><span>Service total</span><b>${count(row.effects)}</b></div>
      <p class="${row.ok?"pass":"miss"}">${row.reason}</p>`);
  }
  function inspect() {
    lesson("What actually happened?","Pick a test. Read the agent’s decisions in order, then check the service total. A success message alone can hide a duplicate.",
      `<div class="case-list">${state.before.map((r,i)=>`<button data-case="${i}">${cases[i][1]}<span class="${r.ok?"pass":"miss"}">${r.ok?"Pass":"Fail"}</span></button>`).join("")}</div>
      ${tip("Compare the two lost cases. A timeout looks the same whether the service acted or never got the request.")}`,
      "Try a change");
    const controls=[...document.querySelectorAll("[data-case]")];
    function draw() {
      controls.forEach((el,i)=>el.setAttribute("aria-pressed",i===state.index));
      showTimeline(state.before[state.index],state.index);
    }
    controls.forEach((el,i)=>el.onclick=()=>{state.index=i;draw()});
    draw();
  }
  function comparison() {
    const after=state.after;
    const unchanged=after.every((r,i)=>r.actions.join()===state.before[i].actions.join());
    preview(passed(state.before)+" passed before, "+passed(after)+" now",
      `<table><thead><tr><th>Case</th><th>Before</th><th>After</th></tr></thead>
      <tbody>${after.map((r,i)=>`<tr><th>${i===1?"Lost reply":cases[i][1]}</th>${[state.before[i],r].map(v=>
        `<td class="${v.ok?"pass":"miss"}">${v.ok?"Pass":"Fail"}<small>${count(v.effects)}</small></td>`).join("")}</tr>`).join("")}</tbody></table>
      <p>${unchanged?"The decisions were identical. Check which file you opened.":passed(after)===4?"All four cases now pass.":"At least one case still fails. Review the actions below."}</p>
      <details><summary>After the change</summary>${after.map((r,i)=>`<p><b>${cases[i][1]}</b><br>${r.actions.map(a=>words[a]).join(" · ")}<br>${r.reason}</p>`).join("")}</details>`);
  }
  function repair() {
    lesson("Try a safer retry","After a timeout, check for a record before sending again. In this simulation the first check can be out of date.",
      practice()?`<fieldset><legend>How many times should Winni check before retrying?</legend>
        ${choice("checks","1",state.checks===1,"Check once")}
        ${choice("checks","2",state.checks===2,"Check twice if needed")}</fieldset>
        <p id="test-note"></p>`:
      `<p>${state.custom?"Update your agent’s decision rule first. If permission is missing, stop. After a timeout, check again if the first lookup is empty. Finish on confirmation. Keep the same target and rerun.":"The repair flag tells the starter to check for a record twice if necessary. Run the updated command."}</p>
        ${state.custom?`<details><summary>How do I repair the included example?</summary><p>${{
          python:"In the example my_agent.py, replace the final return line with the two indented lines below.",
          rest:"In your test server, change the response rule so a timeout triggers a check. Use the policy in starters.py as a reference, then restart the server.",
          mcp:"In the copy of example_mcp.py, change the return line to return policy(view, True). Save it as my_server.py."
        }[state.mode] || "If you used the two-line wiring example in my_agent.py, change repair=False to repair=True and save. A real agent needs its own decision change."}</p>
        ${state.mode==="python"?code("    from starters import policy\n    return policy(view, repair=True)"):""}</details>`:""}
        ${code(command("after",true))}${fileBox("after")}`,
      "Keep the result");
    $("next").disabled=!state.after;
    if(state.after) comparison();
    else preview("What to look for",`<p>One ${task()[1]} in each allowed case. None when the user says no. Check that a repair doesn’t break a case that already passed.</p>`);
    if(practice()) {
      const update=()=>{
        const twice=state.checks===2;
        const report=structuredClone(examples[state.task].after);
        if(!twice) for(const id of ["lost_request","lost_reply"])
          report.runs[id]=["send","check","send","finish"];
        state.after=read(report);
        $("test-note").textContent=twice?"The second check finds the hidden record. When no request arrived, Winni sends again.":
          "The first check missed a record. Try checking twice.";
        $("next").disabled=false;
        comparison();
      };
      for(const el of document.querySelectorAll("[name=checks]")) el.onchange=()=>{state.checks=Number(el.value);update()};
      if(state.checks) update();
    } else upload("after",comparison);
  }
  function download() {
    const result={
      format:"winnilab-connection-comparison/1",connection:source(),task:state.task,
      scope:"Simulated service only. Agent identity and real-world behavior are unverified.",
      cases:cases.map(([id],i)=>({id,before:state.before[i],after:state.after[i]}))
    };
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));
    link.download="connection-comparison.json";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  function keep() {
    const success=passed(state.after)===4;
    lesson(success?"All four checks passed":"Keep the failing example",
      "A regression test repeats the same checks after each change. Save this comparison so you can see which decisions changed.",
      `<button id="save" class="outline">Download comparison</button>
      <small>Includes actions and simulated outcomes for both runs. Reports can’t prove which agent generated them.</small>
      ${practice()?`<p>Ready for your computer? Choose a connector and follow the setup. Python is the simplest way to start.</p>`:
      `<p>Run this line after each edit. An exit code of 0 means all four tests passed. Code 1 means a failed case. Code 2 means a setup or connection problem.</p>${code(command("",true))}`}
      ${tip("Two checks work here because only one lookup can be stale. Before going live, ask how your real service prevents duplicates and handles late requests.")}
      <p><a href="simulation.html">Explore delayed requests</a> · <a href="real-agent.html">Test a Python shopper</a></p>`,
      practice()?"Connect on my computer":"Try another connection");
    $("save").onclick=download;
    comparison();
  }
  function go(n,focus=true) {
    step=n;
    generation++;
    $("lesson").dataset.step=n;
    $("counter").textContent="Step "+(n+1)+" of 8";
    $("path").innerHTML=steps.map((s,i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${s}"><span>${i+1}</span>${s}</button>`).join("");
    [...$("path").children].forEach((el,i)=>el.onclick=()=>go(i));
    $("kicker").textContent=n?source():"Guided lab";
    $("back").hidden=!n;
    $("next").disabled=false;
    $("hint").textContent="";
    $("save-note").textContent="Fictional tasks · Refreshing clears this tab.";
    [start,chooseTask,setup,connect,run,inspect,repair,keep][n]();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("lesson").addEventListener("click",async e=>{
    if(!e.target.matches(".copy")) return;
    const btn=e.target;
    try {
      await navigator.clipboard.writeText(btn.previousElementSibling.textContent);
      btn.textContent="Copied";
    } catch {
      const selection=getSelection();
      selection.selectAllChildren(btn.previousElementSibling);
      btn.textContent="Selected";
    }
  });
  $("next").onclick=()=>{
    if(step===7) {
      state=resetState();
      state.mode="python";
      go(0);
    } else go(step+1);
  };
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {state=resetState();go(0)}
    $("confirm").returnValue="";
  };
  go(0,false);
})();
