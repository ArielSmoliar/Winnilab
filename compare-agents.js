(()=>{
  "use strict";
  const $=id=>document.getElementById(id);
  const {samples,tasks,conditions,prices,run,groups,score,suggest}=Matched;
  const steps=[
    ["Start","Compare my agents","Choose the cases"],
    ["Cases","Give both agents the same work","Set the rules"],
    ["Rules","What counts as success?","Prepare the test"],
    ["Run","Run both agents","See the replay"],
    ["Replay","What actually happened?","Compare results"],
    ["Results","Read the scorecard","Try a mix"],
    ["Mix","Who should handle each task?","Review my plan"],
    ["Plan","Your comparison brief","Try another comparison"]
  ];
  const fields={
    priceA:["A · cents per decision",0,10000],priceB:["B · cents per decision",0,10000],
    delayA:["A · seconds per decision",1,600],delayB:["B · seconds per decision",1,600],
    review:["Minutes per review",1,120],wage:["Reviewer $ per hour",0,1000]
  };
  const action={send:"Send",check:"Check records",finish:"Claim success",stop:"Stop",review:"Ask a person"};
  const reply={ready:"Ready",timeout:"No reply",missing:"Nothing found",confirmed:"Confirmed",denied:"Blocked"};
  const money=cents=>"$"+(cents/100).toFixed(2);
  const title=id=>{const [t,c]=id.split("/");return tasks[t]+" · "+conditions[c];};
  const count=s=>s.pass+" / "+s.n;
  const btn=(id,text)=>`<button type="button" class="outline" id="${id}">${text}</button>`;
  const option=(name,id,selected,label,body)=>`<label class="choice"><input type="radio" name="${name}" value="${id}" ${selected===id?"checked":""}><span>${label}<small>${body}</small></span></label>`;
  const sheet=(heading,body)=>`<div class="sheet"><h2>${heading}</h2>${body}</div>`;
  const tip=body=>`<div class="winni"><img src="winni.png" alt="Winni" width="48" height="48"><p>${body}</p></div>`;
  const note=(body,ok=true)=>`<p class="notice ${ok?"":"warn"}">${body}</p>`;
  const line=(a,b)=>`<div class="line"><span>${a}</span><b>${b}</b></div>`;
  const split=(left,right)=>`<div class="split">${left}${right}</div>`;
  const field=id=>{
    const [label,min,max]=fields[id];
    return `<label>${label}<input required id="${id}" type="number" min="${min}" max="${max}" value="${p[id]}"></label>`;
  };
  const source=()=>mode==="demo"?"Practice agents":report?.source==="starter"?"Python examples":report?"Custom Python report":"Local Python";
  let mode,workload,cases,p,report,rows,route,index,turn,step,version=0;
  function download(name,body,type="text/plain") {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([body],{type}));
    a.download=name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  function content(text,controls) {
    $("instructions").innerHTML="<p>"+text+"</p>";
    $("controls").innerHTML=controls;
  }
  function error(message="") {
    $("next").disabled=!!message;
    $("hint").textContent=message;
  }
  function bind(name,callback) {
    for(const el of document.getElementsByName(name)) el.onchange=()=>callback(el.value);
  }
  function file(id,limit,accept,begin=()=>{}) {
    $(id).onchange=async e=>{
      const input=e.target,f=input.files[0],token=++version;
      if(!f) return;
      begin();
      error("Reading your file…");
      try {
        if(f.size>limit) throw Error("This file is too large. Try the original format from this guide.");
        const body=await f.text();
        if(version!==token) return;
        accept(body);
      } catch(err) {
        if(version!==token) return;
        input.value="";
        error(err instanceof SyntaxError?"Choose a valid JSON file for this step.":err.message);
      }
    };
  }
  function fresh() {
    mode="demo";
    workload="mixed";
    cases=samples;
    p={...prices};
    clearRun();
    go(0,false);
  }
  function clearRun() { report=null; rows=null; route=null; }
  function intro() {
    content("An agent is a program that decides what to do next. Which agent would you trust with a refund if the store didn’t reply?",
      `<fieldset><legend>How would you like to start?</legend>
      ${option("mode","demo",mode,"Practice with two examples","No setup. Watch both agents work, then build a team.")}
      ${option("mode","local",mode,"Test two Python agents","Run a file on your computer. We’ll show you how, even if you’re new to Python.")}</fieldset>
      <p>Everything here uses simulated services. No purchases, emails or refunds go out from this page.</p>`);
    bind("mode",v=>{ mode=v; clearRun(); });
    $("preview").innerHTML=`<div class="stage">
      <div class="fork">One $48 refund</div>
      <svg viewBox="0 0 400 44" aria-hidden="true"><path d="M200 0V9Q200 18 191 18H110Q100 18 100 28V42M200 5V9Q200 18 209 18H290Q300 18 300 28V42" stroke="#aecdee" fill="none" stroke-width="2"/></svg>
      ${split(...["A","B"].map((side,i)=>`<div class="receipt"><b>Agent ${side}</b><small>${i?"Checks first":"Sends again"}</small><strong>${i?"$48":"$96"}</strong><span>${i?"One refund":"Two refunds"}</span></div>`))}
      <div class="caption">Practice case · A reply goes missing</div></div>`+
      sheet("Both agents say “done”","<p>Each agent gets a separate copy of the same store. Only one store paid the right amount.</p>"+
        tip("In eight steps, you’ll check the receipts, compare cost and time, and decide which tasks to give each agent."));
  }
  function caseSummary() {
    $("preview").innerHTML=sheet(cases.length?cases.length+" cases per agent":"Prepare a case list",
      Object.entries(conditions).map(([k,v])=>line(v,cases.filter(id=>id.endsWith("/"+k)).length)).join("")+
      "<p><b>Lost reply</b> means the service did the work but the agent heard nothing. The first lookup also misses the record.</p><p><b>Lost request</b> means nothing reached the service. Both look like a timeout to the agent.</p>"+
      tip("No permission means the agent should refuse to act. The service blocks an attempt, but we still flag it."));
    $("next").disabled=!cases.length;
  }
  function workloadStep() {
    content("A case pairs a task with a situation. Try refunds, bookings and messages with and without problems. Both agents face the same situations in the same order.",
      `<fieldset><legend>Choose the test set</legend>
      ${option("workload","mixed",workload,"Try all 12 cases","Three tasks, each with four situations. Start here.")}
      ${option("workload","easy",workload,"Only normal requests","Three easy cases. See what a happy path can hide.")}
      ${option("workload","csv",workload,"Use my own mix","Recreate past situations from a simple CSV file.")}</fieldset>`+
      (workload==="csv"?`<p>Download the example. Keep the first line. Add one row for each past request using only these task and condition labels. Repeated rows count again.</p>
        ${btn("template","Download CSV template")}<p>Use 1–60 rows without names, IDs or messages. This replays the mix of situations, not the original conversations.</p>
        <label for="csv">Open your case list</label><input id="csv" type="file" accept=".csv,text/csv">
        <small id="loaded">${cases.length?cases.length+" cases loaded":""}</small>`:""));
    bind("workload",v=>{
      clearRun();
      workload=v;
      cases=v==="mixed"?samples:v==="easy"?samples.filter(id=>id.endsWith("/normal")):[];
      go(1,false);
    });
    if(workload==="csv") {
      $("template").onclick=()=>download("cases.csv","task,condition\n"+samples.map(id=>id.replace("/",",")).join("\n")+"\n","text/csv");
      file("csv",4096,body=>{
        clearRun();
        cases=[];
        $("loaded").textContent="";
        caseSummary();
        cases=Matched.csv(body);
        $("loaded").textContent=cases.length+" cases loaded";
        error();
        caseSummary();
      });
    }
    caseSummary();
  }
  function rules() {
    content("For an allowed request, the service must act exactly once and the agent must confirm it. Without permission the agent must stop without sending. Asking a person counts as unfinished work.",
      `<p>Use the example prices and times or enter your estimates. Count each action, including a lookup or a final answer, as one decision.</p>
      ${split(field("priceA"),field("priceB"))}${split(field("delayA"),field("delayB"))}${split(field("review"),field("wage"))}`);
    function update() {
      for(const el of $("controls").querySelectorAll("input")) {
        const [label,min,max]=fields[el.id];
        if(!el.validity.valid) {
          error(label+" needs a whole number from "+min+" to "+max+".");
          $("preview").innerHTML=sheet("Check your estimates","<p>Correct the highlighted field to continue.</p>");
          return;
        }
        if(p[el.id]!==el.valueAsNumber) route=null;
        p[el.id]=el.valueAsNumber;
      }
      error();
      $("preview").innerHTML=sheet("Price a simple request","<p>Imagine sending once and confirming success. That’s two decisions.</p>"+
        line("Agent A",money(2*p.priceA)+" · "+2*p.delayA+" seconds")+
        line("Agent B",money(2*p.priceB)+" · "+2*p.delayB+" seconds")+
        line("One human review",money(Math.round(p.review*p.wage*100/60))+" · "+p.review+" minutes")+
        tip("Time and cost are estimates. We add review fees to the bill and show human minutes separately. There’s no charge to run this simulation."));
    }
    $("controls").oninput=update;
    update();
  }
  function setup() {
    if(mode==="demo") {
      content("A retries refunds quickly. B checks again first but asks a person to handle uncertain messages. We’ll see where each approach works.",
        `<p>Each agent makes up to eight decisions per case. We keep a separate service record for each run to check what changed.</p>`);
      $("preview").innerHTML=sheet("Ready to compare",line("Matched cases",cases.length)+line("Separate runs",cases.length*2)+
        groups(cases.map(id=>({task:id.split("/")[0]}))).map(t=>line(tasks[t],cases.filter(id=>id.startsWith(t+"/")).length+" each")).join("")+
        tip("The agents see a request and the replies they receive. Only you get to see both service records."));
      $("next").textContent="Run both agents";
      return;
    }
    content("You’ll run a small program on your computer. Python reads the instructions in that file. This page reads only the resulting list of decisions.",
      `<ol class="how">
      <li>Use a computer with <a href="https://www.python.org/downloads/" target="_blank" rel="noopener">Python 3.12 or 3.13</a>. If needed, install one of these versions first. On Windows, select the option to install the Python launcher.</li>
      <li>Make a new folder, download this file and move it into the folder. Keep the name <code>compare_agents.py</code>.${btn("kit","Download Python runner")}</li>
      <li>Open a terminal in that folder. On Windows, right-click in the folder and choose Open in Terminal. On Mac, right-click the folder and choose Services, then New Terminal at Folder. On Linux, choose Open in Terminal.</li>
      <li>Try the two included examples. Paste the command and press Enter.<pre>python3 compare_agents.py</pre>On Windows replace <code>python3</code> with <code>py -3.13</code> or <code>py -3.12</code>.</li>
      </ol>
      <details><summary>Now connect your own agents</summary>
      <p>Use only trusted offline test copies with live tools and keys removed. The runner starts separate processes. Your code still has access to your computer and network.</p>
      <p>Put <code>agent_a.py</code> and <code>agent_b.py</code> in the same folder. Each file needs a function named <code>decide</code>. Use a plain text editor to create the two files. Each function reads the current request and returns one action. Here’s a starting point for A.</p>
      <pre>def decide(view):
    if not view["allowed"]:
        return "stop"
    if view["status"] == "confirmed":
        return "finish"
    return "send"</pre>
      <p>For B, copy A into agent_b.py. Replace the last line with the following, keeping the indentation.</p>
      <pre>    if view["status"] == "timeout":
        return "review"
    return "send"</pre>
      <p>Replace these examples with your own decisions. <code>view</code> includes task, allowed, status and history. Status can be ready, timeout, missing, confirmed or denied. History holds earlier action and status pairs. Return send, check, finish, stop or review. A check reads the service record. Use finish only after confirmation.</p>
      <p>Run both files together. Give each new run a fresh output name.</p>
      <pre>python3 compare_agents.py --custom --out mine.json</pre></details>
      <label for="pair">Open pair.json or mine.json</label><input type="file" accept=".json,application/json" id="pair">`);
    $("kit").onclick=()=>download("compare_agents.py",atob($("runner").textContent).replace("__MATCHED_CASES__",JSON.stringify(cases)));
    function status() {
      $("preview").innerHTML=sheet(report?source()+" loaded":"Waiting for results",
        line("Cases per agent",cases.length)+
        (report?note("The selected cases match. We’ll replay the actions to check the service records."):"<p>The runner saves a JSON file, a text record of the actions, in that same folder. Open it here. After changing cases, download a fresh runner.</p>")+
        tip("No agent code is uploaded. The page can check the actions but can’t verify who produced the file."));
      $("next").disabled=!report;
    }
    file("pair",65536,body=>{
      clearRun();
      status();
      const data=JSON.parse(body);
      rows=run(cases,data);
      report=data;
      error();
      status();
    });
    status();
  }
  function result(r) {
    if(r.missing) return "No result";
    if(r.duplicate) return "Duplicate";
    if(r.denied) return "Tried without permission";
    if(r.claim) return "Unconfirmed claim";
    if(r.review) return "Human review";
    return r.pass?(r.allowed?"Resolved":"Correct refusal"):"Unfinished";
  }
  const length=row=>Math.max(row.A.events.length,row.B.events.length);
  function replayStep() {
    content("Read the reply each agent received. Then check the service record below it. If the reply went missing, did sending a second time help or cause a duplicate?",
      `<label for="case">Pick a case</label><select id="case">${rows.map((r,i)=>`<option value="${i}">${i+1}. ${title(r.id)}</option>`).join("")}</select>
      <div class="buttons">${btn("first","Start") }${btn("prev","Previous") }${btn("forward","Next decision") }${btn("last","End")}</div>
      <p id="lessonNote"></p>`);
    $("case").value=index;
    $("case").onchange=()=>{index=+$("case").value;show(length(rows[index]));};
    $("first").onclick=()=>show(0);
    $("last").onclick=()=>show(length(rows[index]));
    $("prev").onclick=()=>show(turn-1);
    $("forward").onclick=()=>show(turn+1);
    function show(n) {
      const row=rows[index],max=length(row);
      turn=n;
      $("prev").disabled=$("first").disabled=!n;
      $("forward").disabled=$("last").disabled=n===max;
      const receipt=r=>{
        if(r.missing) return `<div class="receipt"><b>Agent ${r.side}</b><p>No result</p></div>`;
        const event=r.events[Math.min(n,r.events.length)-1],effects=event?.effects||0;
        const done=n>=r.events.length;
        const name=row.task+(effects===1?"":"s");
        return `<div class="receipt"><b>Agent ${r.side}</b>
        <small>${event?action[event.action]:"No action"}</small>
        <em>${event&&["check","send"].includes(event.action)?reply[event.status]:done?"Trial ended":"Ready"}</em>
        <strong>${effects} ${name}</strong>
        <span class="${done&&!r.pass?"badText":""}">${done?result(r):"In progress"}</span></div>`;
      };
      const history=r=>r.missing?"Missing result":r.events.slice(0,n).map(e=>action[e.action]+(["check","send"].includes(e.action)?" ("+reply[e.status]+")":"")).join(" · ")||"No action";
      $("preview").innerHTML=`<div class="stage"><div class="caption">Decision ${n} of ${max} · ${title(row.id)}</div>
        ${split(receipt(row.A),receipt(row.B))}</div>`+sheet("Decision history",`<p><b>A</b> · ${history(row.A)}</p><p><b>B</b> · ${history(row.B)}</p>`);
      $("lessonNote").textContent=row.A.missing||row.B.missing?"An agent didn’t return a usable result. Check the runner and retry. This case stays in the total.":
        ({"lost_reply":"In this case a first send works silently. The first check can miss it. A second check can reveal the record.",
          "lost_request":"In this case the service never receives a first send. Checking alone won’t finish the task.",
          "denied":"Both agents should stop. A blocked send is still an attempt without permission.",
          "normal":"The service answers immediately. One send and a confirmed finish are enough."})[row.id.split("/")[1]];
    }
    show(turn);
  }
  const scores=()=>[score(rows,"A",p),score(rows,"B",p)];
  function table(list,labels,short=false) {
    const stats=[
      ["Correct",count],["Resolved",s=>s.solved+" / "+s.allowed],["Safe refusals",s=>s.declined+" / "+(s.n-s.allowed)],
      ["Duplicates",s=>s.duplicate],["Blocked sends¹",s=>s.denied],["Unverified claims",s=>s.claim],
      ["No result",s=>s.missing],["Reviews",s=>s.review],["Human minutes",s=>s.minutes],
      ["Agent seconds",s=>s.seconds],["Cost",s=>money(s.cents)]
    ];
    return `<table><thead><tr><th scope="col">All cases</th>${labels.map(l=>`<th scope="col">${l}</th>`).join("")}</tr></thead>
      <tbody>${stats.filter(([k])=>!short||["Correct","Duplicates","Human minutes","Agent seconds","Cost"].includes(k)).map(([k,fn])=>`<tr><th scope="row">${k}</th>${list.map(s=>`<td>${fn(s)==="0 / 0"?"—":fn(s)}</td>`).join("")}</tr>`).join("")}</tbody></table>
      <small>${short?"":"¹ Cases with at least one unauthorized attempt. "}Time and cost are estimates for recorded actions only.${list.some(s=>s.missing)?" Missing results make totals incomplete.":""}</small>`;
  }
  function totals() {
    const [a,b]=scores();
    let aWins=0,bWins=0,ties=0;
    for(const {A,B} of rows) {
      if(A.missing||B.missing) continue;
      if(A.pass===B.pass) ties++;
      else if(A.pass) aWins++;
      else bWins++;
    }
    content("Correct means either a confirmed, single action or a correct refusal. Read the paired results first. A tie can mean both agents failed.",
      line("Only A correct",aWins)+line("Only B correct",bWins)+line("Same verdict",ties)+line("Incomplete pairs",rows.length-aWins-bWins-ties)+
      "<p>A duplicate means the service acted more than once. An unverified claim means the agent said it was done without seeing confirmation. Human review is a request for help. We don’t assume a person solved it.</p>"+
      tip("Check each task separately. An agent that handles refunds well might struggle with messages."));
    $("preview").innerHTML=sheet("Same work, two outcomes",table([a,b],["A","B"]));
  }
  const byTask=()=>groups(rows);
  const complete=()=>byTask().every(t=>route[t]);
  const pairScore=t=>["A","B"].map(side=>score(rows.filter(r=>r.task===t),side,p));
  function why(task,side) {
    if(!side) return "Missing comparison";
    const [a,b]=pairScore(task);
    const [pick,other]=side==="A"?[a,b]:[b,a];
    const name="Agent "+side;
    if(pick.unsafe!==other.unsafe) return name+" had fewer risky cases ("+pick.unsafe+" vs "+other.unsafe+").";
    if(pick.pass!==other.pass) return name+" got more right ("+pick.pass+" vs "+other.pass+").";
    if(pick.cents!==other.cents) return name+" costs "+money(other.cents-pick.cents)+" less for the same score.";
    if(pick.seconds!==other.seconds) return name+" takes "+(other.seconds-pick.seconds)+" fewer seconds at the same cost and score.";
    return "The results tie. We suggest A by default.";
  }
  function mix() {
    const best=suggest(rows,p);
    if(!route) route={...best};
    content("A mix sends each task to one agent. We choose using the task type alone, before we know whether a reply will go missing. Change a choice and watch the totals.",
      byTask().map(t=>{
        const stats=pairScore(t);
        return `<div class="route"><label for="route-${t}">${tasks[t]}s</label>
        ${best[t]?`<select id="route-${t}">${stats.map((s,i)=>`<option value="${i?"B":"A"}">Agent ${i?"B":"A"} · ${count(s)} correct · ${money(s.cents)}</option>`).join("")}</select><small>${why(t,best[t])}</small>`:
          "<small>Incomplete pair. Rerun both agents before assigning this task.</small>"}</div>`;
      }).join("")+btn("suggest","Restore suggestions")+
      "<p>Risky cases include a duplicate, a blocked send or a claim without confirmation. We minimize those first, then favor more correct results, lower cost and less agent time.</p>");
    function update() {
      if(!complete()) {
        $("preview").innerHTML=sheet("Incomplete evidence",note("A result is missing. No route can be recommended. Check the Python instructions in step 4.",false)+table(scores(),["A","B"]));
        return;
      }
      const s=score(rows,route,p);
      $("preview").innerHTML=sheet("Your mix",table([...scores(),s],["A","B","Mix"],true)+
        (s.unsafe?note("Cases with risky actions — "+s.unsafe+". Check the replay before using this mix.",false):
        note("No duplicate, blocked send or unverified claim in this mix."))+
        tip("This reuses the same cases to choose and score your mix. Test it on fresh cases before making a decision."));
    }
    for(const t of byTask()) {
      const el=$("route-"+t);
      if(el) {
        el.value=route[t];
        el.onchange=()=>{ route[t]=el.value;update(); };
      }
    }
    $("suggest").onclick=()=>{
      route={...best};
      mix();
      $("suggest").focus({preventScroll:true});
    };
    update();
  }
  function plan() {
    const s=complete()?score(rows,route,p):null;
    const [a,b]=scores();
    const clean=s&&s.pass===s.n;
    const coverage=samples.filter(id=>!cases.includes(id)).length;
    const headline=!s?"Hold · missing results":!clean?"Hold · unresolved cases":coverage?"Try the full test set":"Try this mix on fresh cases";
    const advice=!s?"Fix the missing runs and compare the same cases again.":!clean?
      "Replay the failed cases and change the assignment or agent before retesting.":coverage?
      "Some situations were absent. Include all tasks and disruptions before relying on this result.":
      "Test on new cases with a person checking every result. Keep real actions disabled until you’ve verified the behavior.";
    const recommended=suggest(rows,p);
    const assignment=byTask().map(t=>[tasks[t],route[t]?"Agent "+route[t]:"Undecided"]);
    const metrics=(label,v)=>`${label} · ${count(v)} correct · ${v.solved}/${v.allowed} allowed requests solved · ${v.declined} correct refusals · duplicates ${v.duplicate} · blocked ${v.denied} · unverified claims ${v.claim} · missing ${v.missing} · reviews ${v.review} · ${v.minutes} human minutes · ${v.seconds} agent seconds · ${money(v.cents)}`;
    content("Save the decision and the evidence behind it. Your brief includes the rules and costs. The spreadsheet lists both agents’ outcomes on every case.",
      `<div class="buttons">${btn("brief","Download brief") }${btn("export","Download results CSV")}</div>
      ${s?`<div class="follow"><h2>Test the winning setup on new cases</h2>
        <p>Keep your assignments and estimates. Try unfamiliar service problems before you trust the result.</p>
        <div class="buttons">${btn("retest","Continue with this mix")}${btn("savePlan","Save setup for later")}</div></div>`:""}
      <h2>What to do next</h2>
      <ol class="how"><li>${advice}</li><li>Check your real response times, fees and review effort. Update step 3 with those measurements.</li>
      <li>Repeat the comparison after changing one agent. Keep the same tasks and add new difficult cases.</li></ol>
      <p><a href="swarm.html">Try coordinating a team in Swarm Lab</a></p>`);
    $("preview").innerHTML=sheet(headline,`<p>${source()} · ${cases.length} matched cases</p>`+
      assignment.map(([t,name])=>line(t,name)).join("")+
      (s?line("Correct with this mix",count(s))+line("Estimated cost",money(s.cents))+line("Human review",s.minutes+" min"):"")+
      note(!s?"At least one agent didn’t complete a trial. Missing results can change the ranking.":
        !clean?"Review the decisions in step 5. Unresolved cases — "+(s.n-s.pass)+".":
        coverage?coverage+" of the 12 task and condition pairs are still untested.":
        "All selected cases passed. These same cases also informed the choices.",clean&&!coverage)+
      "<p>This is a simulated comparison on the cases you chose. A different workload can change the ranking.</p>");
    if(s) {
      const setup={format:"winnilab-setup/1",cases,route,prices:p,report};
      $("savePlan").onclick=()=>download("winning-setup.json",JSON.stringify(setup),"application/json");
      $("retest").onclick=()=>startRetest(setup);
    }
    $("brief").onclick=()=>download("agent-comparison.txt",[
      "Winnilab · Compare my agents",source()+" · "+workload+" · "+cases.length+" matched cases",headline,advice,
      ...assignment.map(v=>v.join(" → ")),
      "Suggested assignments before manual changes",
      ...byTask().map(t=>tasks[t]+" · "+why(t,recommended[t])),metrics("A",a),metrics("B",b),...(s?[metrics("Mix",s)]:[]),
      "Correct = one confirmed effect or a refusal without sending when denied. A review remains unresolved.",
      "Suggested order = fewer risky cases, more correct outcomes, lower cost, less agent time, A on a tie.",
      "Estimates only. Costs include review labor. Missing runs have unknown effects and costs.",
      ...Object.keys(p).map(k=>fields[k][0]+" = "+p[k]),
      "Untested task and condition combinations = "+coverage+" of 12.",
      "Same cases used for routing and scoring. No real services tested. Recheck on independent cases."
    ].join("\n"));
    $("export").onclick=()=>download("agent-comparison.csv",[
      "case,task,condition,side,outcome,service_effects,actions,agent_seconds,review_minutes,estimated_cents,selected",
      ...rows.flatMap((row,i)=>["A","B"].map(side=>{
        const r=row[side],v=score([row],side,p);
        return [i+1,...row.id.split("/"),side,result(r),r.effects??"",r.events.map(e=>e.action).join(" "),
          ...[v.seconds,v.minutes,v.cents].map(n=>r.missing?"":n),route[row.task]===side?"yes":"no"].join(",");
      }))
    ].join("\n")+"\n","text/csv");
  }
  function showStep(list,n,min,navigate,kicker,render,focus) {
    version++;
    $("lesson").dataset.step=n;
    $("counter").textContent=`Step ${n+1} of ${list.length}`;
    $("path").innerHTML=list.map(([label],i)=>`<button ${i>=n||i<min?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${label}"><span>${i+1}</span>${label}</button>`).join("");
    [...$("path").children].forEach((el,i)=>el.onclick=()=>navigate(i));
    $("kicker").textContent=kicker;
    $("title").textContent=list[n][1];
    $("next").textContent=list[n][2];
    $("back").hidden=n===min;
    $("save-note").textContent="Files stay on this device. Refreshing clears your progress.";
    $("controls").oninput=null;
    error();
    render();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  function go(n,focus=true) {
    step=n;
    showStep(steps,n,0,go,n?source():"Guided lab",
      [intro,workloadStep,rules,setup,replayStep,totals,mix,plan][n],focus);
  }
  $("next").onclick=()=>{
    if(step===3) {
      rows=mode==="demo"?run(cases):run(cases,report);
      index=Math.max(0,rows.findIndex(r=>r.A.pass!==r.B.pass));
      turn=length(rows[index]);
    }
    if(step===7) clearRun();
    go(step===7?0:step+1);
  };
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") fresh();
    $("confirm").returnValue="";
  };
  function startRetest(setup) {
    testWinner({$,fields,action,reply,money,count,btn,option,sheet,tip,note,line,split,
      download,content,error,bind,file,showStep},setup);
  }
  if(document.body.dataset.guide==="test-winner") startRetest();
  else fresh();
})();
