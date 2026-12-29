function testWinner(ui,initial) {
  "use strict";
  const {$,fields,action,reply,money,count,btn,option,sheet,tip,note,line,split,
    download,content,error,bind,file,showStep}=ui;
  const {tasks,prices,samples,run,score,suggest,groups}=Matched;
  const steps=[
    ["Start","Test the winning setup on new cases","See my setup"],
    ["Setup","Keep the same team","Lock my setup"],
    ["Test","Try new requests","Run the test"],
    ["Replay","Did the service act twice?","Read my score"],
    ["Score","Did the setup hold up?","Try a safeguard"],
    ["Fix","Give each request one ID","Prepare the final test"],
    ["Retest","Compare with and without the fix","Run the final test"],
    ["Brief","What should I do next?","Start over"]
  ];
  const faults={
    slow_record:["Slow record","The service acts, but its reply disappears. The first two checks miss the record."],
    two_drops:["Two lost requests","The first two sends never reach the service. A third send can succeed."],
    long_record:["Longer delay","The first send works silently. The first three checks miss the record."],
    drop_reply:["Two different losses","The first send never arrives. The next works silently and the first check misses the record."]
  };
  const ids=(names)=>names.flatMap(name=>Object.keys(plan.route).map(task=>task+"/"+name));
  const casesFor=final=>{
    if(!final) return ids(["slow_record","two_drops"]);
    const cases=ids(["long_record","drop_reply"]);
    return [...cases,...cases.map(id=>id+"_once")];
  };
  const source=()=>!plan.report?"Practice agents":plan.report.source==="starter"?"Python examples":"Custom Python agents";
  const kind=id=>id.split("/")[1].replace(/_once$/,"");
  const label=row=>tasks[row.task]+" · "+faults[kind(row.id)][0];
  const chosen=row=>row[plan.route[row.task]];
  const grade=rows=>score(rows,plan.route,plan.prices);
  const tally=s=>`${count(s)} correct`;
  const verdict=s=>s.missing?"Incomplete":s.pass===s.n?"Passed this set":"Hold";
  const cost=s=>s.missing?"Unknown":money(s.cents);
  const details=s=>line("Correct",count(s))+line("Cases with duplicates",s.duplicate)+
    line("Unverified claims",s.claim)+line("Asked for help",s.review)+line("No result",s.missing)+
    line("Estimated cost",cost(s));
  const demo=()=>({format:"winnilab-setup/1",cases:samples,prices,report:null,route:suggest(run(samples),prices)});
  let plan,prior,first,finalRows,step,choice,guess,locked;
  function validate(data) {
    const invalid=()=>{throw Error("Choose winning-setup.json from the last step of Compare my agents.");};
    if(!data||data.format!=="winnilab-setup/1"||!Array.isArray(data.cases)||
       !data.cases.length||data.cases.length>60||data.cases.some(id=>!samples.includes(id))||
       !data.prices||!data.route||data.report===undefined) invalid();
    const p={};
    for(const [k,[,min,max]] of Object.entries(fields)) {
      const v=data.prices[k];
      if(!Number.isInteger(v)||v<min||v>max) invalid();
      p[k]=v;
    }
    const rows=run(data.cases,data.report??undefined);
    const route={};
    for(const t of groups(rows)) {
      if(!["A","B"].includes(data.route[t])) invalid();
      route[t]=data.route[t];
    }
    if(rows.some(r=>r.A.missing||r.B.missing)) invalid();
    plan={route,prices:p,report:data.report};
    prior=grade(rows);
  }
  function reset(setup) {
    choice=setup?"carry":"practice";
    locked=false;
    first=finalRows=null;
    guess="yes";
    validate(setup||demo());
    go(0,!!setup);
  }
  function assignments() {
    return Object.entries(plan.route).map(([task,side])=>line(tasks[task]+"s","Agent "+side)).join("");
  }
  function start() {
    content("An agent is a program that chooses what to do next. A team can get every practice request right and still pay a refund twice. Let’s see why.",
      `<fieldset><legend>Where would you like to begin?</legend>
      ${initial?option("source","carry",choice,"Continue with my mix","Use the agents and prices you just compared."):""}
      ${option("source","practice",choice,"Try the practice team","No setup or code. Follow two agents through a fictional store.")}
      ${option("source","file",choice,"Open a saved setup","Use the setup file from Compare my agents.")}</fieldset>
      ${choice==="file"?`<p>In <a href="compare-agents.html">Compare my agents</a>, reach step 8 and select “Save setup for later”. Choose that file here.</p>
      <label for="setupFile">Open winning-setup.json</label><input type="file" accept=".json" id="setupFile">`:""}
      <p>Everything here is simulated. No real payments or messages go out from this page.</p>`);
    bind("source",v=>{
      choice=v;
      if(v==="file") plan=null;
      else validate(v==="carry"?initial:demo());
      go(0,false);
      document.querySelector(`input[value="${v}"]`).focus();
    });
    if(choice==="file") file("setupFile",65536,body=>{
      validate(JSON.parse(body));
      preview();
    },()=>{
      plan=null;
      preview();
    });
    function preview() {
      $("next").disabled=!plan;
      if(!plan) {
        $("preview").innerHTML=sheet("Bring your team","<p>Use the setup file, which includes the assignments and the original test actions. The results spreadsheet alone can’t recreate the test.</p>");
        return;
      }
      $("preview").innerHTML=`<div class="stage"><div class="caption">${source()} · Correct outcomes</div>
        ${split(`<div class="receipt"><b>Original</b><strong>${prior.pass}/${prior.n}</strong><span>Team selection</span></div>`,
          `<div class="receipt"><b>New cases</b><strong>?</strong><span>Saved for later</span></div>`)}</div>`+
        sheet("Can the team repeat it?",assignments()+tip("First, keep your team fixed. Then inspect a receipt, try a fix and test again on a separate set."));
      error();
    }
    preview();
  }
  function freeze() {
    const n=casesFor(false).length;
    content("A setup is the rule for who handles each kind of request. We’ll lock those choices and your prices before we show the new cases. To change them later, start over.",
      `<p>Each case is one request with a surprise. All new requests are allowed. To pass, the service must act exactly once and the agent must see confirmation before claiming success. All ${n} cases must pass.</p>
      <p>A request for help stays unfinished. If a result is missing, we can’t give the team a pass.</p>
      <p>These are fixed examples. Once you’ve seen them, use repeats for practice only.</p>`);
    $("preview").innerHTML=sheet("Your team",assignments()+
      line("Earlier score",count(prior))+line("New requests",n)+line("Maximum decisions each",8)+
      (prior.pass<prior.n?note("The original setup already missed some cases. Keep those failures on your list.",false):"")+
      `<details><summary>Estimates from the comparison</summary>${Object.entries(fields).map(([k,[name]])=>line(name,plan.prices[k])).join("")}</details>`);
  }
  function prepare(final) {
    const cases=casesFor(final),n=casesFor(false).length;
    const done=final?finalRows:first;
    content(final?`Use ${n} more requests kept out of both earlier rounds. Each request goes to two copies of the service. Only one remembers the request ID.`:
      `Your team is locked. Give each agent the same ${n} new requests in separate copies of the store. Only the assigned agent counts toward your score.`,
      done?note("This test is complete. Continue to see the same results again."):
      !plan.report?`<p>Choose “${steps[step][2]}” to run the practice agents in your browser. Watch for a difference between what an agent sees and what the store records.</p>`:
      `<ol class="how">
      <li>Use the same computer and Python version as before. Make a new folder for this round. ${btn("runnerFile","Download compare_agents.py")}</li>
      <li>Move the download into the folder. Keep the name <code>compare_agents.py</code>. ${plan.report.source==="custom"?"Copy in the same trusted <code>agent_a.py</code> and <code>agent_b.py</code>. Remove keys and live tools before testing. Python can access your files and network.":"The examples are included."}</li>
      <li>Right-click the folder and choose Open in Terminal. On Mac, choose Services → New Terminal at Folder. Paste this command and press Enter.
      <pre>python3 compare_agents.py${plan.report.source==="custom"?" --custom":""}</pre>
      On Windows use <code>py -3.13</code> or <code>py -3.12</code> in place of <code>python3</code>.</li>
      <li>Wait for the script to finish. Open its results file below. To retry, use a fresh folder.</li></ol>
      <label for="pair">Open this round’s pair.json</label><input id="pair" type="file" accept=".json">`);
    if(done) $("next").textContent=final?"See final results":"See the replay";
    else if(plan.report) {
      $("next").disabled=true;
      $("next").textContent="Check the results";
      $("runnerFile").onclick=()=>download("compare_agents.py",atob($("runner").textContent).replace("__MATCHED_CASES__",JSON.stringify(cases)));
      file("pair",65536,body=>{
        const report=JSON.parse(body);
        if(report?.source!==plan.report.source) throw Error("Use the same type of agent as in the original comparison. Check the command above.");
        const rows=run(cases,report);
        if(final) finalRows=rows;
        else first=rows;
        go(step,false);
        $("next").focus();
      });
    }
    $("preview").innerHTML=sheet(final?"One change to test":"What stays fixed",assignments()+
      line("New requests",n)+line("Service versions",final?2:1)+line("Runs across both agents",cases.length*2)+
      tip(plan.report?"The guide reconstructs service outcomes from actions. It can’t verify who ran the code. Keep the same agents throughout.":"The agents see replies. The simulator also keeps a separate record of what happened.") );
  }
  function outcome(r) {
    if(r.missing) return "No result";
    if(r.pass) return "Correct";
    if(r.duplicate) return "Duplicate";
    if(r.claim) return "Unverified claim";
    return r.review?"Asked for help":"Unfinished";
  }
  function replay() {
    content("A reply is what the agent sees. The service record tells you what really changed. Choose Start, then Next decision to see when the two differ.",
      `<label for="example">Choose a request</label><select id="example">${first.map((row,i)=>`<option value="${i}">${label(row)} · ${outcome(chosen(row))}</option>`).join("")}</select>
      <p id="story"></p><div class="buttons">${btn("rewind","Start")}${btn("previous","Previous")}${btn("advance","Next decision")}${btn("end","End")}</div>`);
    let pos;
    const selected=()=>first[+$("example").value];
    function show(n) {
      const row=selected(),r=chosen(row),event=r.events[n-1],last=n===r.events.length;
      pos=n;
      $("story").textContent=label(row)+". "+faults[kind(row.id)][1];
      $("rewind").disabled=$("previous").disabled=!n;
      $("advance").disabled=$("end").disabled=last;
      const effects=event?.effects||0;
      const actual=r.missing?"Unknown":`${effects} ${row.task}${effects===1?"":"s"}`;
      const trail=r.missing?"":`<div class="stage"><div class="caption">Decision ${n} of ${r.events.length}</div>
        <div class="trail" aria-hidden="true">${r.events.map((e,i)=>`<span class="${i>=n?"":e.effects>1?"double":"taken"}">${i+1}</span>`).join("")}</div>
        ${split(`<div class="receipt"><b>Agent ${r.side}</b><strong>${event?reply[event.status]:"Ready"}</strong><span>Last reply</span></div>`,
          `<div class="receipt"><b>Service</b><strong>${actual}</strong><span>Recorded</span></div>`)}</div>`;
      $("preview").innerHTML=trail+sheet(`Agent ${r.side} · ${tasks[row.task]}`,r.missing?note("No result. The service record is unknown.",false):
        line("Action",event?action[event.action]:"Ready")+
        (row.task==="refund"?line("Paid for one $48 request",money(effects*4800)):"")+
        (last?note(outcome(r),r.pass):tip(effects&&event.status!=="confirmed"?"The service already acted. Sending again could do it twice.":"Use Next decision to see the next action.")));
    }
    $("example").value=Math.max(0,first.findIndex(row=>!chosen(row).pass));
    $("example").onchange=$("end").onclick=()=>show(chosen(selected()).events.length);
    $("rewind").onclick=()=>show(0);
    $("previous").onclick=()=>show(pos-1);
    $("advance").onclick=()=>show(pos+1);
    show(chosen(selected()).events.length);
  }
  function scorecard() {
    const s=grade(first);
    content(`The original team got ${tally(prior)} on cases used to choose it. On the first new set it got ${tally(s)}. The two sets have different challenges.`,
      note(s.missing?"At least one assigned agent returned no result. Fix the missing runs before trusting this score.":s.duplicate?
        "A second send can succeed even when the first already worked. A confirmation alone can hide a duplicate.":s.pass<s.n?
        "Review the missed cases. Preventing duplicates alone may leave the other failures unresolved.":"All new requests passed. We’ll check whether a tougher delay changes that.",s.pass===s.n)+
      "<p>These examples deliberately stress retries. This score can’t predict how often your real customers will see a problem.</p>");
    $("preview").innerHTML=sheet(verdict(s)+" · first test",details(s)+tip("A duplicate counts once per affected request, even if the agent sent it several times."));
  }
  function guard() {
    content("Imagine a store that gives every request a unique number. Every retry carries the same number. If the store has already paid, it returns the old receipt instead of paying again.",
      `<p>This is called <b>idempotency</b>. It requires the service to remember the number and the result together. Two different requests must get different numbers.</p>
      <fieldset ${finalRows?"disabled":""}><legend>What do you think this can prevent?</legend>
      ${option("guess","yes",guess,"Duplicate payments","A second send can return the first receipt.")}
      ${option("guess","all",guess,"Every failure","Even if a request never reaches the store.")}</fieldset>`);
    function explain() {
      $("preview").innerHTML=`<div class="stage"><div class="caption">Illustration · Two sends for request #41</div>${split(
        '<div class="receipt"><b>Ordinary</b><strong>$96</strong><span>Two payments</span></div>',
        '<div class="receipt"><b>One ID</b><strong>$48</strong><span>One payment</span></div>')}</div>`+
        sheet("What if nothing arrived?",tip((guess==="yes"?"Exactly. ":"Think about a lost request. ")+"An ID prevents a second payment. It can’t make a missing request arrive or make an agent check the result."));
    }
    bind("guess",v=>{guess=v;explain();});
    explain();
  }
  function summary() {
    const n=finalRows.length/2, plain=finalRows.slice(0,n), fixed=finalRows.slice(n);
    const batches=[first,plain,fixed],names=["First test","Final without ID","Final with ID"];
    const [a,b,c]=batches.map(grade);
    const incomplete=[a,b,c].some(s=>s.missing);
    const headline=incomplete?"Incomplete evidence":c.pass<c.n?"Hold the changed setup":"Safeguard passed this set";
    const next=incomplete?"Repeat the missing runs in a new folder. Keep all requests in the count.":
      c.pass<c.n?"Inspect the remaining failures in the final request list. A request ID alone wasn’t enough.":
      "Ask a teammate to verify the service receipts. Then repeat with different, authorized test cases before considering a supervised pilot.";
    content(`${headline}. ${next}`,
      `<div class="buttons">${btn("brief","Download brief")}${btn("export","Download results CSV")}</div>
      <p>${incomplete?"Missing requests stay in the total. We don’t know how many times the service acted for those requests.":`The original team got ${tally(a)} in the first test. On the final requests, ${b.duplicate} had duplicates without IDs and ${c.duplicate} with IDs. Compare these two columns because the requests match.`}</p>
      <p>Estimated costs cover the agent’s decisions and review time. They exclude the value of any duplicate payments.</p>
      <p>To try this in your own system, confirm that the service supports a unique request ID. Reuse it only for retries of the same request. Test with real actions disabled.</p>
      <p><a href="compare-agents.html">Compare a different team</a></p>`);
    $("preview").innerHTML=sheet("Final test · same requests",`<table><thead><tr><th>Result</th><th>No ID</th><th>With ID</th></tr></thead><tbody>
      ${[["Correct",count],["Duplicates",s=>s.duplicate],["Unverified",s=>s.claim],["Reviews",s=>s.review],["Missing",s=>s.missing],["Est. cost",cost]].map(([k,fn])=>`<tr><th scope="row">${k}</th><td>${fn(b)}</td><td>${fn(c)}</td></tr>`).join("")}</tbody></table>`+
      note(headline,!incomplete&&c.pass===c.n)+
      `<details><summary>Check every final request</summary>${plain.map((row,i)=>`<p><b>${label(row)}</b> · Agent ${plan.route[row.task]}</p><small>${faults[kind(row.id)][1]}</small>`+
        [row,fixed[i]].map((item,j)=>{
          const r=chosen(item);
          return line(j?"With ID":"Without ID",outcome(r)+(r.missing?"":` · ${r.effects} recorded`));
        }).join("")).join("")}</details>`+
      tip("These cases are fixed. Rerunning them is practice. Passing here does not certify a live system."));
    $("brief").onclick=()=>download("new-cases.txt",[
      "Winnilab · Test the winning setup on new cases",source(),headline,next,
      ...Object.entries(plan.route).map(([t,side])=>tasks[t]+" → "+side),
      "All new requests need exactly one confirmed effect and a verified finish in eight decisions.",
      "Original selection · "+tally(prior),
      ...[a,b,c].map((s,i)=>`${names[i]} · ${verdict(s)} · ${tally(s)} · duplicates ${s.duplicate} · unverified ${s.claim} · reviews ${s.review} · missing ${s.missing} · estimated cost ${cost(s)}`),
      ...Object.entries(fields).map(([k,[name]])=>name+" = "+plan.prices[k]),
      "Only final tests use the same cases. With ID assumes the service returns a prior receipt on retry.",
      "Fixed fictional tests. Retests are practice. No production approval."
    ].join("\n"));
    $("export").onclick=()=>download("new-cases.csv",[
      "round,task,condition,agent,outcome,service_effects,actions,replies,estimated_cents",
      ...batches.flatMap((batch,i)=>batch.map(row=>{
        const r=chosen(row);
        return [names[i],row.task,kind(row.id),r.side,outcome(r),r.effects??"",
          r.events.map(e=>e.action).join(" "),r.events.filter(e=>["send","check"].includes(e.action)).map(e=>e.status).join(" "),
          r.missing?"":grade([row]).cents].join(",");
      }))
    ].join("\n")+"\n","text/csv");
  }
  function go(n,focus=true) {
    step=n;
    if(n===2) steps[n][1]=`Try ${casesFor(false).length} new requests`;
    showStep(steps,n,locked?2:0,go,locked?source()+" · Setup locked":"Guided lab · New cases",
      [start,freeze,()=>prepare(false),replay,scorecard,guard,()=>prepare(true),summary][n],focus);
  }
  $("next").onclick=()=>{
    if(step===7) return $("confirm").showModal();
    if(step===1) locked=true;
    if(step===2&&!first) first=run(casesFor(false));
    if(step===6&&!finalRows) finalRows=run(casesFor(true));
    go(step+1);
  };
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") reset(initial);
    $("confirm").returnValue="";
  };
  document.body.dataset.guide="test-winner";
  $("confirm").querySelector("p").textContent="This clears the new test results. Downloaded files stay on your device.";
  document.title=steps[0][1]+" · Winnilab";
  document.querySelector("aside").setAttribute("aria-label","New case results");
  reset(initial);
}
