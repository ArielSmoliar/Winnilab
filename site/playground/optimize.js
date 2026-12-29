(() => {
  "use strict";
  const $=id=>document.getElementById(id);
  const {fields,routes,cases,priorities,presets,defaults,search,rank,stress}=Optimizer;
  const steps=[
    ["Start","Optimize my agent architecture","Set my goals"],
    ["Goals","What counts as a good day?","Meet the models"],
    ["Models","Who gets the tricky requests?","Set team limits"],
    ["Team","How big can the team be?","Find a plan"],
    ["Search","Read the search results","Compare trade-offs"],
    ["Compare","What matters most?","Test a tougher day"],
    ["Stress","Will this team hold up?","Prepare my brief"],
    ["Plan","Your architecture brief","Try different goals"]
  ];
  const num=n=>n.toLocaleString("en-US",{maximumFractionDigits:4});
  const cash=c=>"$"+(c/100).toLocaleString("en-US",{minimumFractionDigits:c%100?2:0,maximumFractionDigits:2});
  const pct=r=>num(r.resolved*100/r.demand)+"%";
  const time=t=>t===null?"Missed":(t>=60?Math.floor(t/60)+"h ":"")+t%60+"m";
  const row=(a,b)=>`<div class="row"><span>${a}</span><b>${b}</b></div>`;
  const note=(s,ok=true)=>`<p class="callout ${ok?"":"caution"}">${s}</p>`;
  const sheet=(title,body)=>`<section class="sheet"><h2>${title}</h2>${body}</section>`;
  const tip=s=>`<div class="winni"><img src="winni.png" width="52" height="52" alt="Winni"><p>${s}</p></div>`;
  const button=(id,label)=>`<button class="outline" id="${id}">${label}</button>`;
  const field=id=>{
    const [name,min,max,step=1]=fields[id];
    return `<label>${name}<input required type="number" id="${id}" value="${x[id]}" min="${min}" max="${max}" step="${step}"></label>`;
  };
  const pair=(a,b)=>`<div class="pair">${field(a)}${field(b)}</div>`;
  const choice=(name,i,selected,label,desc)=>`<label class="choice"><input type="radio" name="${name}" value="${i}" ${selected===i?"checked":""}><span>${label}<small>${desc}</small></span></label>`;
  const team=r=>`${num(r.quick)} Quick · ${num(r.expert)} Expert · ${num(r.staff)} reviewers`;
  const routing=[
    "Give every request to Quick.",
    "Give every request to Expert.",
    "Start with Quick. Pass unresolved requests to Expert."
  ];
  const routeText=r=>routing[r.route]+(r.staff?" Send unresolved requests to a person.":" Leave any remaining requests unresolved.");
  const goal=()=>Math.ceil(x.demand*x.target/100);
  const budget=()=>Math.round(x.budget*100);
  const cost=r=>row("LLM calls",cash(r.calls))+row("Agent hosting",cash(r.hosting))+row("Reviewers",cash(r.labor))+row("Total per day",cash(r.cost));
  const rule=()=>robust?"All four days":"Normal day";
  const pilot=[
    "Pick a small set of past requests. Remove personal details and mark the correct answers.",
    "Run the proposed route on copies with live actions switched off. Have a person check every answer, including those the agent marked solved.",
    "Measure time, cost and how often each model needs help. If you use both models, also measure how often Expert needs help on forwarded requests.",
    "Enter those measurements here and repeat the search. If a target fails, adjust the plan before trying live traffic.",
    "Start with a small supervised group. Keep the old route available and switch back if cost, quality or timing misses the agreed limits."
  ];
  let x,step,priority,robust,rows,result,days,version=0;
  function reset() {
    x=defaults();
    priority=0;
    robust=false;
    go(0,false);
  }
  function content(text,controls="") {
    $("instructions").innerHTML="<p>"+text+"</p>";
    $("controls").innerHTML=controls;
  }
  function download(name,body,type="text/plain") {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([body],{type}));
    a.download="winnilab-architecture."+name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }

  // Follow a representative batch before staffing or deadlines constrain it.
  function flow() {
    const count=Math.min(x.demand,1000),sent=Math.round(count*x.quickFail/100);
    const left=Math.round(sent*x.hardFail/100);
    const stop=(y,name,n,output,color)=>`<g transform="translate(0 ${y})">
      <rect x="3" y="0" width="164" height="54" rx="12" fill="#193f70" stroke="#6185ad"/>
      <text x="85" y="34" text-anchor="middle" fill="white">${name}</text>
      <path d="M168 27h44m-6 -6 6 6 -6 6" stroke="${color}" fill="none" stroke-width="2"/>
      <text x="226" y="34" fill="${color}">${num(n)} ${output}</text></g>`;
    return `<div class="chart"><div class="caption">Sample handoffs <span>${num(count)} requests</span></div>
      <svg viewBox="0 0 416 248" role="img" aria-label="Before team limits, Quick solves ${count-sent}, Expert solves ${sent-left} more and ${left} go to review.">
      <path stroke="#92b7e4" stroke-width="2" d="M85 55v137" stroke-dasharray="4 4"/>
      <g fill="#d1e6ff" font-size="17"><text x="100" y="82">${num(sent)} passed on</text><text x="100" y="177">${num(left)} passed on</text></g>
      ${stop(1,"Quick",count-sent,"solved","#63e3cd")}
      ${stop(96,"Expert",sent-left,"solved","#63e3cd")}
      ${stop(191,"Human",left,"to review","#ffd283")}</svg></div>`;
  }
  function previewInputs() {
    if(step===0) return flow()+sheet("One possible route",
      "<p>Quick tries each request. Expert takes the ones Quick can’t solve. A person checks what’s left. We’ll test whether you need both models.</p>"+
      tip("Start with the sample numbers. You can change them as you learn what each one means."));
    if(step===1) return sheet("Your finish line",`<div class="big">${num(goal())}</div>
      requests resolved within ${x.deadline} hours`+row("Requests allowed to miss",num(x.demand-goal()))+
      row("Daily spending limit",cash(budget()))+tip("Every request counts. One left in the queue at your deadline counts as a miss, even if someone solves it later."));
    if(step===2) return flow()+sheet("Three routes to test",
      row("Quick only","Quick → Human")+row("Expert only","Expert → Human")+row("Two stages","Quick → Expert → Human")+
      "<p>Only unsolved requests move to the next stage. The diagram assumes enough time and workers for every handoff.</p>");
    return sheet("What we’ll try",row("Agents working at once","1 to "+num(x.limit))+row("Human reviewers","0 to "+num(x.people))+
      row("One full reviewer shift",cash(Math.round(x.wage*100)*8))+
      "<p>We’ll sample team sizes from small to large. For two stages we’ll try assigning about 10%, 25% or 50% of agents to Expert.</p>"+
      tip("We pay for the whole team, even when idle. Each completed model call also costs money. A request that reaches both models costs two calls."));
  }

  function start() {
    content("An agent is a software worker. <b>Architecture</b> means who does what and when to ask for help. Let’s find a team that meets your deadline and budget.",
      `<fieldset><legend>Pick a practice day</legend>${presets.map(([label,desc],i)=>choice("example",i,x.example,label,desc)).join("")}</fieldset>`);
    for(const el of document.getElementsByName("example")) el.onchange=()=>{
      x=defaults(+el.value);
      priority=0;
      robust=false;
      go(0,false);
    };
    $("import").open=false;
    $("file").value="";
    $("file").onchange=async e=>{
      const file=e.target.files[0],token=++version;
      if(!file) return;
      try {
        if(file.size>32000) throw Error("Choose a saved architecture file under 32 KB.");
        const saved=Optimizer.read(JSON.parse(await file.text()));
        if(token!==version) return;
        x=saved.inputs;
        priority=saved.priority;
        robust=saved.robust;
        run();
        go(7);
      } catch(err) {
        if(token===version) {
          $("hint").textContent=err instanceof SyntaxError?"Choose a valid JSON file from step 8.":err.message;
          $("file").value="";
        }
      }
    };
  }
  function goals() {
    content("Imagine every request arrives when the day starts. Choose how many must be solved by your deadline and how much you can spend for the whole eight-hour day.",
      pair("demand","target")+pair("deadline","budget")+
      "<p>Try the example first, or enter your own numbers. A 98% goal means solving at least 98 out of every 100 requests on time.</p>");
  }
  function models() {
    content("An agent asks an LLM, or model, for an answer. Quick and Expert are fictional models. Each attempt is one call. We assume the agent knows when to ask for help.",
      pair("quick","expert")+pair("quickCost","expertCost")+pair("quickFail","expertFail")+
      `<div class="single">${field("hardFail")}</div><small>Of the requests Quick sends to Expert, what percentage still need a person? These can be harder than average.</small>`);
  }
  function limits() {
    content("An agent handles one request at a time for seven hours. A reviewer works for eight hours, taking the next request that needs help. Enter the largest team you could use. We’ll also try smaller teams.",
      pair("limit","people")+pair("hosting","wage")+pair("review","recovery")+
      "<p>Use zero reviewers to try AI alone. Keep the examples if you’re unsure. No real agents run or incur charges.</p>");
  }
  function run() {
    rows=search(x,robust);
    select();
  }
  function select() {
    result=rank(rows,priority);
    days=stress(x,result.best);
  }
  function chart() {
    const max=rows.reduce((v,r)=>Math.max(v,r.cost),Math.max(budget(),1));
    const px=c=>Math.round(10+396*c/max);
    const py=r=>Math.round(10+152*(1-r));
    const points=[new Set(),new Set()];
    for(const r of rows) points[+r.match].add(`M${px(r.cost)} ${py(r.resolved/r.demand)}h.1`);
    const r=result.best;
    return `<div class="chart"><div class="caption">Plans tested <span>Normal day</span></div>
    <div class="ticks">100% solved</div>
    <svg viewBox="0 0 416 172" aria-hidden="true">
    <path d="M10 10H406 M10 86H406 M10 162H406" stroke="#355378" fill="none"/>
    <path d="M${px(budget())} 0V170 M0 ${py(x.target/100)}H416" stroke="#fce1ae" stroke-dasharray="5 4"/>
    <g fill="none" stroke-linecap="round" stroke-width="4">
    <path d="${[...points[0]].join("")}" stroke="#8ea9cb" opacity=".65"/>
    <path d="${[...points[1]].join("")}" stroke="#63e3cd"/>
    <circle cx="${px(r.cost)}" cy="${py(r.resolved/r.demand)}" r="7" stroke="#ffd283"/></g></svg>
    <div class="ticks"><span>0% · $0</span><span>Daily cost → ${cash(max)}</span></div>
    <div class="key"><span>Meets goals</span><span>Misses</span><span>Selected</span></div></div>`;
  }
  function diagnosis() {
    const {best:r,cheapest}=result;
    if(robust) return "No sampled plan passed all four tests. The example below shows a normal day only. Check which limits broke or try changing the team and budget.";
    if(cheapest) return `The least expensive plan to reach the target costs ${cash(cheapest.cost)}, which is ${cash(cheapest.cost-budget())} over budget. Try a higher budget or a later deadline.`;
    const most=rows.reduce((n,p)=>Math.max(n,p.resolved),0);
    return `Even without a budget limit, the best result was ${num(most)} solved. You need ${num(goal()-most)} more. Try more agents or reviewers, a later deadline, or check the model assumptions.${r.affordable?"":" No tested team fits this budget."}`;
  }
  function editButtons() {
    return `<div class="buttons">${button("adjust","Edit goals")}${button("resize","Edit team limits")}</div>`;
  }
  function wireEdits() {
    $("adjust").onclick=()=>go(1);
    $("resize").onclick=()=>go(3);
  }
  function summary(r) {
    return row("Team",team(r))+row("Solved on time",num(r.resolved)+" of "+num(r.demand))+
      row("Time to "+x.target+"%",time(r.time))+row("Whole day",cash(r.cost));
  }
  function results() {
    const r=result.best;
    $("title").textContent=result.count?num(result.count)+" plans fit your goals":"No plan fits yet";
    content(`We tested <b>${num(rows.length)} different teams</b>. A match must resolve at least ${x.target}% within ${x.deadline} hours and cost no more than ${cash(budget())} per day. This is a sample of possible teams.${robust?" You’re requiring all four stress tests to pass.":""}`,
      (result.count?note(priorities[priority]+" · "+routes[r.route])+
        `<p>${routeText(r)} The team has room for ${cash(budget()-r.cost)} more in the daily budget and solves ${num(r.resolved-r.goal)} requests above the minimum.</p>`:
        note(diagnosis(),false))+
      "<p>Each dot represents a team. Higher means more solved. Further left means less money. The dotted lines show your limits.</p>"+editButtons());
    wireEdits();
    $("preview").innerHTML=chart()+sheet(result.count?"Selected team":"Example only · "+(r.affordable?"best within budget":"lowest cost"),summary(r));
  }
  function compare() {
    content("Pick a priority. We’ll keep your limits and rank teams by their normal-day results. Time to goal means when you’ve solved enough requests. Most resolved counts everything solved by the deadline.",
      `<fieldset><legend>Rank matching plans by</legend>${priorities.map((label,i)=>{
        const a=rank(rows,i).best;
        return choice("priority",i,priority,label,result.count?
          cash(a.cost)+" · "+time(a.time)+" · "+num(a.resolved)+" solved":"No qualifying team");
      }).join("")}</fieldset>${editButtons()}`);
    wireEdits();
    for(const el of document.getElementsByName("priority")) {
      el.disabled=!result.count;
      el.onchange=()=>{
        priority=+el.value;
        select();
        comparison();
      };
    }
    comparison();
  }
  function comparison() {
    const r=result.best,base=rank(rows,0).best;
    const delta=r.cost-base.cost;
    const diff=delta?`Compared with the lowest cost, spend ${cash(delta)} more per day to ${priority===1?"reach the goal "+(base.time-r.time)+" minutes sooner":"resolve "+num(r.resolved-base.resolved)+" more on time"}.`:
      "This team has the lowest daily cost among matching plans.";
    $("preview").innerHTML=sheet("Best team for each route",
      `<small>${priorities[priority]} · ${rule()} required</small>`+
      routes.map((name,i)=>{
        const a=result.alternatives[i];
        return row(name,a?cash(a.cost)+" · "+time(a.time):"No match");
      }).join("")+
      (result.count?note(diff):note(diagnosis(),false))+
      `<h3>${result.count?"Selected":"Example only"} · ${routes[r.route]}</h3><p>${team(r)}</p>`+cost(r)+
      `<details><summary>Where did the requests go?</summary>
      ${row("First calls all day",num(r.first))}${row("Second calls all day",num(r.second))}
      ${row("Completed reviews all day",num(r.reviewed))}
      ${row("Solved by agents on time",num(r.byAI))}${row("Fixed by people on time",num(r.resolved-r.byAI))}
      ${row("Missed the deadline",num(r.demand-r.resolved))}
      ${row("Peak waiting for people",num(r.peak))}${row("Still waiting for people at close",num(r.waiting))}</details>`);
  }
  const verdict=r=>r.pass?"Pass":!r.affordable?(r.time===null?"Both missed":"Over budget"):"Too few solved";
  function pressure() {
    content("Keep the same team. First send 25% more requests. Then try a day when each model needs help 5 percentage points more often, like 15% rising to 20%. Finally try both changes together.",
      `<p>Each day has the same deadline and budget. Can you find a team that passes every day?</p>
      <div class="buttons">${button("rescan",robust?"Return to normal-day search":"Find a team for all four days")}</div>
      <div id="change" role="status"></div>${editButtons()}`);
    wireEdits();
    $("rescan").onclick=()=>{
      robust=!robust;
      run();
      pressure();
      $("rescan").focus({preventScroll:true});
    };
    const r=result.best,passes=days.filter(d=>d.pass).length;
    const base=robust?rank(rows.map(d=>({...d,match:d.pass})),priority).best:r;
    $("change").innerHTML=robust?result.count?
      note(`${num(result.count)} plans pass all four tests. Normal-day cost changes from ${cash(base.cost)} to ${cash(r.cost)}. We’ll use this new selection in your brief.`):
      note(diagnosis(),false):note("Normal-day search · "+(result.count?priorities[priority]:"No match. Showing an example only."),!!result.count);
    $("preview").innerHTML=sheet(passes+" of 4 days pass",
      `<p>${team(r)}</p>`+days.map((d,i)=>`<div class="day">
        <div><b>${cases[i]}</b><strong class="${d.pass?"pass":"miss"}">${verdict(d)}</strong></div>
        <div class="meter"><div style="width:${100*d.resolved/d.demand}%"></div><i style="left:${x.target}%"></i></div>
        <small>${num(d.resolved)} of ${num(d.demand)} · ${pct(d)} · ${cash(d.cost)}</small></div>`).join("")+
      `<small>Mark at ${x.target}% · ${x.deadline} hours · ${cash(budget())} limit</small>`+
      tip("These are four what-if tests. The number that pass doesn’t predict the chance of success."));
  }
  function report() {
    const r=result.best;
    return [
      "Winnilab · Optimize my agent architecture",presets[x.example][0],
      result.count?"Candidate for a supervised pilot":"NO MATCH · Example only",
      priorities[priority]+" · "+rule()+" required",
      num(result.count)+" matching plans out of "+num(rows.length)+" sampled",
      routes[r.route]+" · "+team(r),routeText(r),
      "Normal day · "+cash(r.calls)+" calls + "+cash(r.hosting)+" hosting + "+cash(r.labor)+" reviewers",
      "First calls "+num(r.first)+" · Second calls "+num(r.second)+" · Completed reviews "+num(r.reviewed),
      "Solved on time by agents "+num(r.byAI)+" and by people "+num(r.resolved-r.byAI),
      "",...days.map((d,i)=>`${cases[i]} · ${verdict(d)} · ${num(d.resolved)}/${num(d.demand)} solved · ${time(d.time)} to goal · ${cash(d.cost)} total`),
      "More work adds 25% volume. More help adds 5 percentage points to each handoff rate, capped at 100%.",
      "","Assumptions",...Object.entries(fields).map(([k,[name]])=>name+" = "+x[k]),
      "All work arrives at opening. Agents finish by hour seven. Reviewers finish by hour eight.",
      "Only unresolved requests move on. The simulation assumes all errors are detected and rounds cumulative counts.",
      "Whole-shift staffing and hosting plus completed calls. No tool fees, retries or repeat visits.",
      "Sampled team sizes. Two-stage plans assign about 10%, 25% or 50% of agents to Expert.",
      "Simulated outcomes only. Validate the estimates before spending money.",
      "","Pilot checklist",...pilot.map((s,i)=>(i+1)+". "+s)
    ].join("\n");
  }
  function finish() {
    const r=result.best;
    content(result.count?"You have a candidate to test on a small scale. Save your assumptions so you can rerun the search with measured numbers.":
      "This example misses your requirements. Save the gaps for discussion, then change your goals or team before planning a pilot.",
      `<div class="buttons">${button("brief","Download brief")}${button("save","Save plan (JSON)")}</div>
      <small>The text brief explains the decision. Reopen the JSON file in step 1 to repeat the search.</small>
      <h2>How to check it in practice</h2><ol class="loop">${pilot.map(s=>"<li>"+s+"</li>").join("")}</ol>
      <p><a href="production.html">Compare the simulation with real shifts</a></p>`);
    $("brief").onclick=()=>download("txt",report());
    $("save").onclick=()=>download("json",JSON.stringify({format:Optimizer.format,inputs:x,priority,robust},null,2),"application/json");
    const passes=days.filter(d=>d.pass).length;
    $("preview").innerHTML=sheet(result.count?routes[r.route]:"No match · example only",
      `<small>${priorities[priority]} · ${rule()} required</small><p>${routeText(r)}</p>`+summary(r)+
      note(`${passes} of 4 days pass. ${!result.count?"Revisit your constraints.":passes===4?"Confirm the results on past requests.":"Return to the stress test to look for a stronger plan."}`,passes===4)+
      `<details><summary>Review the assumptions</summary>
      ${Object.entries(fields).map(([k,[name]])=>row(name,num(x[k]))).join("")}
      <p>All requests arrive together. We round cumulative handoffs to whole requests. We assume the agents flag every error. We leave out retries, repeat visits and tool fees.</p></details>`);
  }
  function draw() {
    $("hint").textContent="";
    $("next").disabled=false;
    for(const el of document.querySelectorAll('#controls input[type="number"]')) {
      if(!el.validity.valid) {
        const [name,min,max,increment=1]=fields[el.id];
        $("hint").textContent=`${name} needs a value from ${min} to ${max} in steps of ${increment}.`;
        $("next").disabled=true;
        $("preview").innerHTML=sheet("Check the highlighted field","<p>Correct it to refresh the preview.</p>");
        return;
      }
      if(x[el.id]!==el.valueAsNumber) robust=false;
      x[el.id]=el.valueAsNumber;
    }
    $("preview").innerHTML=previewInputs();
  }
  const lessons=[start,goals,models,limits,results,compare,pressure,finish];
  function go(n,focus=true) {
    version++;
    step=n;
    $("counter").textContent=`Step ${n+1} of 8`;
    $("lesson").dataset.step=n;
    $("path").innerHTML=steps.map(([name],i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${name}"><span>${i+1}</span>${name}</button>`).join("");
    [...$("path").children].forEach((el,i)=>el.onclick=()=>go(i));
    $("kicker").textContent=n?presets[x.example][0]+(n>3?" · Simulation":""):"Guided lab";
    $("title").textContent=steps[n][1];
    $("next").textContent=steps[n][2];
    $("back").hidden=n===0;
    $("import").hidden=n!==0;
    $("hint").textContent="";
    $("save-note").textContent="Work stays in this tab. Refreshing clears it.";
    if(n===4) run();
    lessons[n]();
    if(n<4) {
      for(const el of document.querySelectorAll('#controls input[type="number"]')) el.oninput=draw;
      draw();
    }
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>go(step===7?1:step+1);
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") reset();
    $("confirm").returnValue="";
  };
  reset();
})();
