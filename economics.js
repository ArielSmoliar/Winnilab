(() => {
  "use strict";
  const $=id=>document.getElementById(id);
  const {fields,compare,simulate,stress,format,read}=Economics;
  const {price,wage,review}=$("lesson").dataset;
  const examples={
    support:["Customer support","Answer order questions and flag tricky cases."],
    invoice:["Invoice processing","Find invoices that don’t match orders."],
    it:["IT help desk","Handle requests for account access."]
  };
  function defaults(example) {
    const base={example,demand:120000,target:98,baseline:0.85,duration:3,calls:2,price:+price,
      hosting:4,setup:240000,fail:8,recovery:90,staff:140,review:+review,wage:+wage,
      agents:1000,volume:150,fault:15};
    const overrides={
      support:{},
      invoice:{demand:9000,duration:4,fail:12,staff:25,review:10,baseline:2.10,setup:45000,agents:100,fault:22},
      it:{demand:550000,duration:5,fail:5,staff:560,review:8,baseline:1.10,setup:500000,agents:10000,fault:12}
    };
    return {...base,...overrides[example]};
  }
  const steps=[
    ["Start","Enterprise Agent Economics","Set a daily goal"],
    ["Goal","What does success mean?","Price the agents"],
    ["Agents","What does one agent cost?","Plan human review"],
    ["People","Who handles exceptions?","Compare plans"],
    ["Compare","How many agents fit?","Test a busy day"],
    ["Stress test","Where does the plan break?","Review my plan"],
    ["Plan","Is a pilot worth testing?","Compare again"]
  ];
  const num=n=>n.toLocaleString("en-US",{maximumFractionDigits:4});
  const dollars=(c,precise=false)=>c==null?"—":(c>0&&c<1&&precise?"< $0.01":
    (c/100).toLocaleString("en-US",{style:"currency",currency:"USD",minimumFractionDigits:precise?2:0,maximumFractionDigits:2}));
  const rate=r=>100*r.success/r.demand;
  const pct=r=>Math.floor(10000*r.success/r.demand)/100+"%";
  const day=r=>r.payback===null?"No payback":r.payback===0?"No setup cost":num(r.payback)+" workday"+(r.payback===1?"":"s");
  const status=r=>`<span class="tag ${r.meets?"good":"bad"}">${r.meets?"Meets goal":"Below goal"}</span>`;
  const label=s=>`<div class="eyebrow">${s}</div>`;
  const row=(k,v)=>`<div class="line"><span>${k}</span><b>${v}</b></div>`;
  const pair=(a,b)=>`<div class="pair">${a}${b}</div>`;
  let x=defaults("support"),step=0,token=0,restored=false;
  function input(k,help="") {
    const [title,min,max,increment=1]=fields[k];
    return `<label class="field">${title}<input type="number" id="${k}" min="${min}" max="${max}" step="${increment}"
      value="${x[k]}" required inputmode="${increment===1?"numeric":"decimal"}">${help?`<small>${help}</small>`:""}</label>`;
  }
  const note=text=>`<p class="rule">${text}</p>`;
  function show(intro,controls) {
    $("instructions").innerHTML=`<p>${intro}</p>`;
    $("controls").innerHTML=controls;
  }
  function start() {
    $("shop").hidden=false;
    show("An <b>AI agent</b> is software that does a task for you. Compare 100, 1,000 and 10,000 agents to see what gets done and what it costs.",
      `<fieldset><legend>Choose a fictional workday</legend>
      ${Object.entries(examples).map(([id,[title,desc]])=>`<label class="choice"><input type="radio" name="example" value="${id}" ${x.example===id?"checked":""}>
        <span><b>${title}</b><small>${desc}</small></span></label>`).join("")}</fieldset>
      <small class="tip">First time? Try Customer support with the example numbers.</small>
      `);
    $("restore").innerHTML=`<details><summary>Reopen a saved plan</summary><label for="file">Choose your Winnilab economics JSON file</label>
      <input id="file" type="file" accept=".json,application/json"><small>We’ll recalculate the results in this tab.</small></details>`;
    document.querySelectorAll("[name=example]").forEach(el=>el.onchange=()=>{
      token++;restored=false;x=defaults(el.value);
      $("file").value="";$("hint").textContent="";$("next").disabled=false;draw();
    });
    $("file").onchange=async e=>{
      const file=e.target.files[0];
      if(!file) return;
      const ticket=++token;
      $("next").disabled=true;
      $("hint").textContent="";
      try {
        if(file.size>100000) throw Error("Choose the original plan file, under 100 KB.");
        const saved=read(JSON.parse(await file.text()));
        if(ticket!==token) return;
        x=saved;restored=true;go(6);
      } catch(err) {
        if(ticket===token) $("hint").textContent=err.name==="Error"?err.message:"This file couldn’t be read. Try the original JSON download.";
      } finally {if(ticket===token) {$("next").disabled=false;$("file").value=""}}
    };
  }
  function goal() {
    show("Count one task for each request that needs an answer. A <b>success</b> means it was done correctly by closing time, with or without a person’s help.",
      input("demand","Use a typical day from your own records, or keep the example.")+
      input("target","If you need 98 of every 100 tasks done correctly, enter 98.")+
      input("baseline","Divide today’s full operating cost by the number of successful tasks. We’ll compare the same amount of finished work.")+
      note("Use US dollars throughout. All prices here are examples. No billing account is needed."));
  }
  function agents() {
    show("One agent handles one task at a time. An <b>LLM call</b> is one request to the AI model. A task might take two calls, one to read the request and one to draft a reply.",
      input("duration","Include time the agent spends waiting for tools. Each agent has seven working hours.")+
      pair(input("calls"),input("price"))+
      input("hosting","Include servers and software. You pay for every agent, even when it’s idle.")+
      input("setup","Add the initial work to connect, test and train your team. This is paid once."));
  }
  function people() {
    show("An <b>escalation</b> happens when an agent can’t finish a task and passes it to a person. Some tasks still fail after review.",
      pair(input("fail"),input("recovery"))+
      `<small>With 90% recovery, people solve 9 of every 10 tasks they review.</small>`+
      pair(input("staff"),input("review"))+
      input("wage","Use pay plus benefits. Each reviewer is paid for a full eight-hour shift.")+
      `<button id="cover" class="secondary"></button>`);
    $("cover").onclick=()=>{
      x.staff=simulate(x).needed;
      $("staff").value=x.staff;
      draw();
    };
  }
  function comparison() {
    show("All plans get the same requests and paid reviewers. Choose a team to inspect. Start with plans that meet the goal, then compare the cost of each success.",
      `<div id="plans" role="group" aria-label="Compare agent counts"></div>`+
      input("agents","Choose 1 to 10,000. We’ll keep the three standard plans for comparison.")+
      `<div id="pick" aria-live="polite"></div>`);
  }
  function pressure() {
    show(`Keep <b>${num(x.agents)} agents</b> and <b>${num(x.staff)} reviewers</b>. Test one change at a time, then both together. The team stays the same in every run.`,
      input("volume","100 means a normal day. Try 150 for 50% more requests.")+
      input("fault",`Normally ${x.fail}% of tasks need a person. What if the agent struggles more often?`)+
      `<div id="finding"></div><button id="restaff" class="secondary">Change staffing</button>`);
    $("restaff").onclick=()=>go(3);
  }
  const summary=r=>r.meets?(r.margin>0?"This meets the goal at a lower cost per success.":"This meets the goal without a cost advantage."):"This misses the daily goal. Check capacity before using the cost estimate.";
  function plan() {
    const r=simulate(x), rows=stress(x);
    const robust=rows.every(t=>t.meets&&t.margin>0);
    $("title").textContent=robust?"Test the plan on a small pilot":!r.meets?"Close the service gap":r.margin<=0?"Revisit the costs":"Check the risk before scaling";
    show(`For <b>${num(x.agents)} agents</b> and <b>${num(x.staff)} reviewers</b>, ${num(r.success)} of ${num(x.demand)} tasks succeed on a normal day. ${summary(r)}`,
      `<div class="verdict">${label("Break-even · Recovering setup costs")}<strong>${day(r)}</strong>
      <small>${explainPayback(r)}</small></div>
      <h2>Plan a small trial</h2>
      <ol class="loop"><li>Pick a normal day and a busy day from your records. Compare actual volumes, review times and outcomes with these estimates.</li>
      <li>Replay a small sample alongside the current team. Keep people in control of real decisions.</li>
      <li>Measure repeat work and errors as well as cost. Revisit this plan with the observed numbers.</li></ol>
      <div class="downloads"><button class="primary" id="save">Save plan</button><button class="secondary" id="report">Download brief</button></div>
      <small>Reopen the JSON plan on the first screen. The text brief includes your inputs and comparisons. Review both before sharing.</small>`);
    $("save").onclick=()=>download("winnilab-economics.json",JSON.stringify({format,inputs:x},null,2),"application/json");
    $("report").onclick=()=>download("winnilab-economics.txt",report(),"text/plain");
  }

  function explainPayback(r) {
    if(!r.success) return "There are no successes to compare with the current process.";
    if(r.margin<=0) return "The plan saves nothing per day at the current cost per success.";
    if(!x.setup) return "The plan has no upfront cost and costs less per success.";
    return `${dollars(x.setup*100)} setup divided by ${dollars(r.margin)} less per day for the same successes, rounded up. ${r.meets?"Assumes the day repeats.":"The service goal is still missed."}`;
  }
  function diagnosis(r) {
    const list=[];
    if(r.unstarted) list.push(`${num(r.unstarted)} tasks never reach an agent. Consider more agents or shorter tasks.`);
    if(r.waiting) list.push(`${num(r.waiting)} tasks are waiting at close. Covering all current handoffs takes ${num(r.needed)} reviewers.`);
    if(r.unresolved) list.push(`${num(r.unresolved)} reviews still end without a fix. Look at why those cases failed.`);
    return list.join(" ")||"All requests finish successfully. Try a busier day to find the limit.";
  }
  function bill(r) {
    return `<div class="bill">${row("LLM calls",dollars(r.llm))}${row("Hosting",dollars(r.fixed))}
      ${row("Paid review shifts",dollars(r.people))}${row("Daily total",dollars(r.daily))}</div>`;
  }
  function bar(r) {
    return `<div class="meter" aria-hidden="true"><i style="width:${rate(r)}%"></i><em style="left:${x.target}%"></em></div>`;
  }
  function flow(r) {
    return `<div class="flow">${label("From opening to close")}
      ${row("Incoming tasks",num(r.demand))}
      ${row("Finished by agents",num(r.direct))}
      ${row("Sent to people",num(r.escalated))}
      ${row("Fixed by people",num(r.rescued))}
      ${row("Never started",num(r.unstarted))}
      ${row("Waiting for review",num(r.waiting))}
      ${row("Reviewed without a fix",num(r.unresolved))}
      ${row("Successful tasks",num(r.success))}</div>`;
  }
  const preview=html=>$("preview").innerHTML=html;
  function overview(r) {
    const results=compare(x).rows;
    preview(`${label(examples[x.example][0]+" · fictional workday")}
      <h2>${num(x.demand)} requests at opening</h2>
      <p>How much work gets done by closing time?</p>
      <div class="bars">${results.map(t=>`<div><b>${num(t.agents)} agents</b>${bar(t)}<strong>${pct(t)}</strong></div>`).join("")}</div>
      <small>The line marks your ${x.target}% goal. We’ll work out what each team costs.</small>`);
  }
  function goals() {
    const target=Math.ceil(x.demand*x.target/100);
    preview(`${label("Your daily target")}<h2>${num(target)} successful tasks</h2>
      <div class="target" aria-hidden="true">${Array.from({length:100},(_,i)=>`<i class="${i<x.target?"filled":""}"></i>`).join("")}</div>
      <small>Each square represents 1% of the work. Green squares show the goal.</small>
      ${row("Tasks allowed to miss",num(x.demand-target))}
      ${row("Current cost for this output",dollars(target*Math.round(x.baseline*100)))}
      <p>Use the same definition of success for both teams. If a customer has to ask twice, consider counting it as a miss.</p>`);
  }
  function agentCosts(r) {
    preview(`${label(`Working example · ${num(x.agents)} agents`)}
      <h2>${num(Math.floor(420/x.duration))} tasks per agent at most</h2>
      <p>Seven hours gives each agent 420 minutes. We leave the last hour for people to finish reviews.</p>
      ${row("Tasks attempted",num(r.tried))}${row("Tasks never started",num(r.unstarted))}
      <div class="bill">${row(num(r.tried*x.calls)+" LLM calls",dollars(r.llm))}
      ${row(num(x.agents)+" hosted agents",dollars(r.fixed))}${row("Daily agent cost",dollars(r.fixed+r.llm))}</div>
      <small>We charge for calls on every attempt, even if it fails. Staff costs come next. We’ll use setup costs to calculate payback.</small>`);
  }
  function reviewers(r) {
    $("cover").disabled=r.needed>fields.staff[2];
    $("cover").textContent=r.needed>fields.staff[2]?"Above the staffing limit":`Use ${num(r.needed)} reviewers to cover all handoffs`;
    preview(`${label(`Review desk · ${num(x.agents)} agents`)}<h2>${num(r.escalated)} tasks need help</h2>
      <p>Agents hand off cases as they finish. Each person reviews one at a time. Move the clock to see how the queue changes.</p>
      <div class="clock">
      <div class="readout"><label for="minute">Waiting for review</label><b id="waiting"></b></div>
      <svg viewBox="0 0 480 100" preserveAspectRatio="none" aria-hidden="true">
        <path fill="#d2f5e9" d="M0 100 ${r.queue.map((v,t)=>`L${t} ${100-94*v/Math.max(1,r.peak)}`).join(" ")} L480 100Z"/>
        <path fill="none" stroke="#087967" stroke-width="2" vector-effect="non-scaling-stroke" d="${r.queue.map((v,t)=>`${t?"L":"M"}${t} ${100-94*v/Math.max(1,r.peak)}`).join(" ")}"/>
        <line id="needle" y1="0" y2="100" stroke="#2059ed" stroke-width="2"/>
      </svg>
      <input aria-label="Minutes after opening" id="minute" type="range" min="0" max="480" value="${r.queue.indexOf(r.peak)}">
      <div class="axis"><span>Open</span><span id="moment"></span><span>Close</span></div></div>
      ${row("Most waiting at once",num(r.peak))}${row("Reviews completed",num(r.reviewed))}
      ${row("Fixed by people",num(r.rescued))}${row("Waiting at close",num(r.waiting))}
      ${row("Review hours used",num(Math.round(r.reviewed*x.review/60*10)/10)+" of "+num(8*x.staff))}
      ${row("Paid shifts",dollars(r.people))}
      ${note(`<b>${num(r.needed)} reviewers</b> can finish all the handoffs by closing. That includes time spent waiting for the first cases. A review can still end without a fix.`)}`);
    const seek=()=>{
      const t=$("minute").valueAsNumber;
      $("needle").setAttribute("x1",t);
      $("needle").setAttribute("x2",t);
      $("waiting").textContent=num(r.queue[t]);
      $("moment").textContent=`${Math.floor(t/60)}h ${t%60}m elapsed`;
      $("minute").setAttribute("aria-valuetext",$("moment").textContent+", "+num(r.queue[t])+" waiting");
    };
    $("minute").oninput=seek;
    seek();
  }
  function plans({rows,winner,chosen:r}) {
    $("plans").innerHTML=rows.map(t=>`<button class="plan" data-size="${t.agents}" aria-pressed="${t.agents===x.agents}">
      <span><b>${num(t.agents)} agents</b>${status(t)}</span>
      ${bar(t)}<span>${pct(t)} done <b>${t.unit===null?"No successes":dollars(t.unit,true)+" per success"}</b></span></button>`).join("");
    document.querySelectorAll(".plan").forEach(btn=>btn.onclick=()=>{
      x.agents=Number(btn.dataset.size);$("agents").value=x.agents;
      draw();
      document.querySelector('.plan[aria-pressed=true]')?.focus({preventScroll:true});
    });
    $("pick").innerHTML=note(winner?`<b>Lowest cost per success at your ${x.target}% goal · ${num(winner.agents)} agents.</b>${winner.margin<=0?" It doesn’t beat your current cost.":""}`:
      "None of these plans meet the goal. Check the review queue and tasks that never started.");
    const equal=rows.find(t=>t.agents!==r.agents&&t.success===r.success&&t.daily!==r.daily);
    const insight=equal?`The ${num(equal.agents)}-agent plan finishes the same amount of work for ${dollars(Math.abs(equal.daily-r.daily))} ${equal.daily>r.daily?"more":"less"} per day.`:diagnosis(r);
    preview(`${label(`Selected · ${num(x.agents)} agents`)}<h2>${num(r.success)} of ${num(x.demand)} done</h2>
      <p>${insight}</p>${bill(r)}
      ${row("Cost per successful task",dollars(r.unit,true))}
      ${row("Your current cost per success",dollars(x.baseline*100,true))}
      <small>Daily cost divided by successful tasks, excluding setup. The line on each bar marks your success goal.</small>
      <details><summary>Follow the work</summary>${flow(r)}${row("Average successes per hour",num(Math.round(r.success/8*10)/10))}</details>`);
  }
  function scenarios() {
    const rows=stress(x),worst=rows.reduce((a,b)=>rate(a)<rate(b)?a:b);
    const units=rows.map(r=>r.unit).filter(v=>v!==null);
    const range=units.length?dollars(Math.min(...units),true)+" to "+dollars(Math.max(...units),true):"No completed tasks";
    $("finding").innerHTML=note(`<b>${worst.label} · ${pct(worst)} success</b><br>${diagnosis(worst)}`);
    preview(`${label("Four simulated workdays")}<h2>${rows.filter(t=>t.meets).length} of 4 meet the goal</h2>
      <p>Open a day to see the queue and bill.</p>${rows.map(r=>`<details class="scenario"><summary>${r.label} · ${pct(r)} ${status(r)}</summary>
      ${bar(r)}${row("Demand",num(r.demand))}${row("Need help",r.fail+"%") }
      ${row("Successful",num(r.success))}${row("Never started",num(r.unstarted))}
      ${row("Waiting at close",num(r.waiting))}${row("Reviewers needed",num(r.needed))}
      ${row("Reviews without a fix",num(r.unresolved))}${bill(r)}${row("Per success",dollars(r.unit,true))}</details>`).join("")}
      <div class="range">${label("Cost per success")}<b>${range}</b></div>
      <small>These are examples under your assumptions. They don’t tell us how likely each day is. Days with zero successes have no unit cost.</small>`);
  }
  function brief(r) {
    preview(`${label(examples[x.example][0]+" · modeled day")}<h2>${num(x.agents)} agents · ${num(x.staff)} people</h2>
      <p>${pct(r)} successful · goal ${x.target}%</p>${bar(r)}${bill(r)}
      ${row("Cost per success",dollars(r.unit,true))}
      ${row("Current cost for "+num(r.success)+" successes",dollars(r.equivalent))}
      ${row(r.margin<0?"Extra cost per day":"Potential savings per day",dollars(Math.abs(r.margin)))}
      ${row("One-time setup",dollars(x.setup*100))}
      ${row("Days meeting the goal",stress(x).filter(t=>t.meets).length+" of 4")}
      <small>Comparison assumes you can avoid today’s costs for the same output. Missed work has no dollar penalty here. Check the service goal first.</small>
      <p><a href="optimize.html">Find the best team for my goals</a></p>
      <details><summary>How the simulation works</summary>
      <p>All requests arrive at opening. Agents work for seven hours and finish in batches. We round cumulative handoffs to whole tasks. People take the next available task until hour eight, with no overtime. Unfinished work stays on that day’s report.</p>
      <p>Each attempt uses the same number of calls. All agents and reviewers are paid even when idle. Only completed reviews can recover failures. No extra tools, retries, demand spikes within a day or later repeat requests are modeled.</p>
      <p>For a smaller desk with specialist queues and repeat visits, try the <a href="support.html">support simulator</a> and <a href="support-report.html">cost report</a>.</p></details>`);
  }

  function report() {
    const {rows,winner,chosen}=compare(x);
    const describe=r=>[
      `${num(r.agents)} agents · ${num(r.demand)} requests · ${r.fail}% need help`,
      `${num(r.success)} successful (${pct(r)}) · ${r.meets?"Goal met":"Goal missed"} · ${dollars(r.unit,true)} per success`,
      `${num(r.escalated)} handoffs · ${num(r.needed)} reviewers needed · ${num(r.waiting)} waiting at close · ${num(r.unresolved)} unsuccessful reviews · ${num(r.unstarted)} never started`,
      `${dollars(r.daily)} per day including ${dollars(r.llm)} LLM, ${dollars(r.fixed)} hosting and ${dollars(r.people)} staff`,
      `Equivalent current cost ${dollars(r.equivalent)} · daily difference ${dollars(r.margin)} · ${day(r)}`
    ].join("\n");
    return [
      "Winnilab · Enterprise Agent Economics",examples[x.example][0]+" · Illustrative USD estimates",
      "Selected plan",describe(chosen),summary(chosen),explainPayback(chosen),
      "Only count savings on comparable work. Unserved work has no dollar penalty in this model.",
      "\nInputs",...Object.entries(fields).map(([k,[name]])=>`${k==="fault"?"Stress test · ":""}${name}    ${num(x[k])}`),
      "\nPlans",winner?`Lowest cost per success meeting the goal · ${num(winner.agents)} agents`:"No plan meets the goal.",
      ...rows.map(describe),"\nSensitivity to assumptions",...stress(x).map(r=>r.label+"\n"+describe(r)),
      "\nAll tasks arrive at opening. Agents work seven hours. Reviewers have eight paid hours. No retries or carryover.",
      "Payback assumes identical days and avoidable current spending. A dash means no tasks succeeded.",
      "Compare a normal and a busy historical day before a small supervised pilot. Check errors and repeat requests."
    ].join("\n");
  }
  function download(name,body,type) {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([body],{type}));
    a.download=name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  function draw() {
    const inputs=[...document.querySelectorAll("#controls input[type=number]")];
    const bad=inputs.find(el=>!el.validity.valid);
    $("next").disabled=Boolean(bad);
    if($("cover")) $("cover").disabled=Boolean(bad);
    if(bad) {
      const [title,min,max,stepSize=1]=fields[bad.id];
      $("hint").textContent=`${title} needs a value from ${num(min)} to ${num(max)} in steps of ${stepSize}.`;
      for(const id of ["plans","pick","finding"]) if($(id)) $(id).replaceChildren();
      preview("<h2>Check your inputs</h2><p>Complete the highlighted field to update your estimate.</p>");
      return;
    }
    $("hint").textContent="";
    for(const el of inputs) x[el.id]=el.valueAsNumber;
    const r=simulate(x);
    [overview,goals,agentCosts,reviewers,()=>plans(compare(x)),scenarios,brief][step](r);
  }
  function go(n,focus=true) {
    token++;
    step=n;
    $("counter").textContent=`Step ${n+1} of ${steps.length}`;
    $("lesson").dataset.step=n;
    $("path").innerHTML=steps.map(([name],i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${name}"><span>${i+1}</span>${name}</button>`).join("");
    [...$("path").children].forEach((btn,i)=>btn.onclick=()=>go(i));
    $("shop").hidden=true;
    $("restore").replaceChildren();
    $("kicker").textContent=n?examples[x.example][0]+(restored?" · Reopened plan":" · Daily estimate"):"Guided lab";
    $("title").textContent=steps[n][1];
    $("next").textContent=steps[n][2];
    $("back").hidden=n===0;
    $("save-note").textContent="Estimates only · No uploads or live calls";
    [start,goal,agents,people,comparison,pressure,plan][step]();
    for(const el of document.querySelectorAll("#controls input[type=number]")) el.oninput=draw;
    draw();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>go(step===6?4:step+1);
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {x=defaults("support");restored=false;go(0)}
    $("confirm").returnValue="";
  };
  go(0,false);
})();
