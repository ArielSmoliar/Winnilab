(() => {
  "use strict";
  const {missions,sizes,defaults,modes,allocation,inspect}=Swarm;
  const $=id=>document.getElementById(id);
  const num=n=>n.toLocaleString("en-US");
  const sec=n=>num(n)+" s";
  const pages=[
    ["Mission","Swarm Lab","Build my team"],
    ["Roles","Give each agent a job","Set the workload"],
    ["Workload","Split up the work","Share instructions"],
    ["Memory","Keep everyone in sync","Run the swarm"],
    ["Results","Follow a case","Try one change"],
    ["Experiment","Change one thing","Run again"],
    ["Compare","Compare your runs","Try another change"]
  ];
  const presets={small:"First run",team:"Team",enterprise:"Enterprise",large:"Large enterprise"};
  const labels={routing:"Delegation",order:"Task order",memory:"Memory",leads:"Coordinators",agents:"Total agents"};
  const guidance={
    routing:"Dedicated teams can leave agents waiting while another team is busy. A shared queue lets any free worker pick up the next task. Here, either worker takes the same time.",
    order:"Parallel tasks can overlap. Doing them one at a time may leave workers waiting for a previous task.",
    memory:"Sharing keeps instructions current, but every final check takes longer. Look at outdated results and late cases together.",
    leads:"Coordinators assign tasks and combine results. Give them more of the team and fewer agents will be available for the three tasks.",
    agents:"Changing the total adds or removes workers. The coordinator count stays fixed. Check whether the coordinators can keep up."
  };
  let page=0, preset="small", c=defaults(), original=null, changed=null, caseId=1, trial=null, pending=false;
  const mission=()=>missions[c.mission];
  const settings=(key,value)=>modes[key]?modes[key][value]:num(value);
  const number=(id,label,value,min,max)=>`<label>${label}<input id="${id}" type="number" inputmode="numeric" required min="${min}" max="${max}" value="${value}"></label>`;
  const select=(id,label,map,value)=>`<label>${label}<select id="${id}">${Object.entries(map).map(([k,v])=>`<option value="${k}" ${k===value?"selected":""}>${v}</option>`).join("")}</select></label>`;
  const choices=(key,legend,descriptions)=>`<fieldset><legend>${legend}</legend><div class="pick">
    ${Object.entries(modes[key]).map(([k,v],i)=>`<label class="choice"><input type="radio" name="${key}" value="${k}" ${k===c[key]?"checked":""}><span><b>${v}</b><small>${descriptions[i]}</small></span></label>`).join("")}</div></fieldset>`;
  function show(intro,controls,preview="") {
    $("instructions").innerHTML=`<p>${intro}</p>`;
    $("controls").innerHTML=controls;
    $("preview").innerHTML=preview;
  }
  function start() {
    show("An <b>agent</b> is software that does a job. A <b>swarm</b> is a team of agents working toward one goal. You’ll give them a mission, run it and see where they get stuck.",
      select("mission","What will your team work on?",Object.fromEntries(Object.entries(missions).map(([k,m])=>[k,m.name])),c.mission)+
      `<fieldset><legend>Choose a starting size</legend><div class="sizes">${Object.entries(sizes).map(([k,s])=>`<label>
      <input type="radio" name="size" value="${k}" ${preset===k?"checked":""}><span>${presets[k]}<b>${num(s.agents)} agents</b><small>${num(s.cases)} cases</small></span></label>`).join("")}</div>
      <small>New to agents? Start with four. You can adjust the numbers in the next steps.</small></fieldset>`);
    function brief() {
      $("preview").innerHTML=`<div class="eyebrow">Your mission</div><h2>${mission().name}</h2>
        <p>${mission().goal} One case is one request for the team to handle.</p>
        <div class="overview"><b>${num(c.agents)} agents</b><b>${num(c.cases)} cases</b></div>`;
    }
    $("mission").onchange=()=>{
      c.mission=$("mission").value;
      c.times=[...mission().times];
      brief();
    };
    for(const input of document.querySelectorAll("[name=size]")) input.onchange=()=>{
      preset=input.value;
      Object.assign(c,sizes[preset]);
      brief();
    };
    brief();
  }

  function sync(update) {
    const controls=$("controls");
    for (const el of controls.querySelectorAll("input")) {
      el.oninput=()=>{
        if(el.id==="agents" && el.validity.valid) $("leads").max=el.valueAsNumber-3;
        if(el.checkValidity()) {
          if(["agents","leads","cases","rate","deadline","change"].includes(el.id)) preset="";
          if(el.type==="radio") c[el.name]=el.value;
          else if(el.id.startsWith("duration")) c.times[Number(el.id.slice(-1))]=el.valueAsNumber;
          else c[el.id]=el.valueAsNumber;
        }
        if (!controls.querySelector(":invalid")) update();
      };
    }
    update();
  }
  function team() {
    show("A <b>coordinator</b> gives each case to workers and combines their answers. Giving someone a task is called <b>delegation</b>.",
      `<div class="pair">${number("agents","Total agents",c.agents,4,10000)}${number("leads","Coordinators",c.leads,1,c.agents-3)}</div>
      <small>Use 4–10,000 agents in total. Keep at least one coordinator and three workers. Coordinators share one queue for sending tasks and combining answers.</small>`+
      choices("routing","Who gets the next task?",["Give each task its own group of workers.","Let the next free worker take any task."]));
    sync(()=>{
      const counts=allocation(c);
      const tasks=counts.length===2?["All three tasks"]:mission().tasks;
      $("preview").innerHTML=`<div class="eyebrow">${mission().name}</div><h2>${num(c.agents)} agents on duty</h2>
        <div class="node"><img src="winni.png" width="40" height="40" alt=""><span><b>${num(c.leads)} coordinator${c.leads===1?"":"s"}</b><small>Send out three tasks per case</small></span></div>
        <div class="branches">${tasks.map((t,i)=>`<div class="branch tone${i+1}"><b>${t}</b><span>${num(counts[i+1])} worker${counts[i+1]===1?"":"s"}</span></div>`).join("")}</div>
        <div class="node"><b>Combine all three answers</b></div>
        <p>${c.routing==="pooled"?"Each worker can do any of the three tasks.":"Workers stay in their assigned groups, even if another group has a long queue."}</p>`;
    });
  }
  function workload() {
    show("Each case needs three tasks. You decide how many cases come in and whether the tasks can happen at the same time.",
      `<div class="pair">${number("cases","Cases",c.cases,1,100000)}${number("rate","Cases per second",c.rate,0,100000)}</div>
      <small>Up to 100,000 cases. Use 0 for a single burst.</small>`+
      choices("order","How should each case run?",["Start all three tasks as workers become free.","Finish each task before starting the next."])+
      `<details><summary>Adjust task times in seconds</summary>${mission().tasks.map((label,i)=>number("duration"+i,label,c.times[i],1,3600)).join("")}</details>`);
    sync(()=>{
      const parallel=c.order==="parallel";
      const span=parallel?Math.max(...c.times):c.times.reduce((a,b)=>a+b);
      let offset=0;
      $("preview").innerHTML=`<div class="eyebrow">One case without queues</div><h2>${num(span)} seconds of tasks</h2>
        <p>${parallel?"These bars overlap because three workers can start together.":"The next task waits for the previous answer."}</p>
        <div class="bars">${mission().tasks.map((t,i)=>{
          const bar=lane(i+1,t,offset,c.times[i],span,sec(c.times[i]));
          if(!parallel) offset+=c.times[i];
          return bar;
        }).join("")}</div>
        <small>One second to delegate and at least one to combine come on top of this. Busy agents can add waiting time.</small>
        <p class="rule">${num(c.cases*3)} tasks for ${num(c.agents-c.leads)} workers. ${c.rate?`The last cases arrive at ${sec(Math.floor((c.cases-1)/c.rate))}.`:"All cases arrive together."}</p>`;
    });
  }
  function lane(i,name,offset,length,total,caption) {
    return `<div class="lane tone${i}"><div><b>${name}</b><span>${caption}</span></div><div class="track"><span style="left:${100*offset/total}%;width:${100*length/total}%"></span></div></div>`;
  }
  function memory() {
    show("Things change while agents work. <b>Shared memory</b> means the team can look up the latest instruction in one place.",
      choices("memory","Where do agents get instructions?",["Keep the instruction sent with each case, even if it changes.","Read the latest instruction for task three. Check again before combining."])+
      `<div class="pair">${number("change","Update at second",c.change,0,10000000)}${number("deadline","Target seconds",c.deadline,1,10000000)}</div>
      <small>Use 0 for no update. The time target starts when each case arrives.</small>`);
    sync(()=>{
      $("preview").innerHTML=`<div class="eyebrow">${mission().name}</div>
        <h2>${c.change?`At ${sec(c.change)}`:"No change planned"}</h2>
        <p>${c.change?mission().update:`The instruction stays at “${mission().old}”.`}</p>
        <p class="rule">${c.memory==="copy"?"A coordinator combines the answers in 1 second. A case can finish with old instructions.":"Combining takes 2 seconds including a fresh check. Fixing an old answer adds 2 more seconds."}</p>
        <h3>What counts as success?</h3><p>Finish within ${sec(c.deadline)} of arrival using the correct instruction when the coordinator starts combining answers.</p>
        <small>${num(c.agents)} agents · ${num(c.cases)} cases · ${modes.order[c.order]}</small>`;
    });
  }

  function report() {
    const a=original.stats, b=changed?.stats, compare=page===6;
    const metrics={passed:"On time & current",stale:"Outdated",late:"Late",fixed:"Corrected at review",p95:"95% finished within",elapsed:"Batch time",active:"Agents used",utilization:"Time busy"};
    const format=(s,key)=>["p95","elapsed"].includes(key)?sec(s[key]):num(s[key])+(key==="utilization"?"%":"");
    const bottleneck=run=>{
      const waits=run.stats.waits, longest=Math.max(...waits), i=waits.indexOf(longest);
      if(!longest) return "No queueing in this run.";
      const name=["delegation",...mission().tasks,"combining results"][i];
      return `Longest average wait at <b>${name}</b> · ${num(Math.round(100*longest/c.cases)/100)} s per case.`;
    };
    const difference=compare?b.passed-a.passed:0;
    const summary=compare?`<b>${labels[trial.key]}</b> · ${settings(trial.key,c[trial.key])} → ${settings(trial.key,trial.value)}<br>
      ${difference?`${num(Math.abs(difference))} ${difference>0?"more":"fewer"} ${Math.abs(difference)===1?"case":"cases"} met both goals.`:"The same number met both goals."}`:
      `<b>${num(a.passed)} of ${num(c.cases)} cases</b> finished within ${sec(c.deadline)} with current instructions. ${a.stale?"Follow an outdated case to see where the update was missed.":a.late?"Follow a slow case to find the wait.":"Inspect the handoffs for one case."}`;
    show(summary,`<table><thead><tr><th>${num(c.cases)} cases</th><th>Original</th>${compare?"<th>Changed</th>":""}</tr></thead>
      <tbody>${Object.entries(metrics).map(([k,label])=>{
        const color=!compare||a[k]===b[k]||["fixed","active","utilization"].includes(k)?"":(b[k]>a[k])===(k==="passed")?"good":"bad";
        return `<tr><th scope="row">${label}</th><td>${format(a,k)}</td>${compare?`<td class="${color}">${format(b,k)}</td>`:""}</tr>`;
      }).join("")}</tbody></table>
      <small>Times are in simulated seconds. Late and outdated can overlap. Time busy is the share of all available agent time spent working.</small>
      <div class="rule">${compare?"Original · ":""}${bottleneck(original)}${compare?`<br>Changed · ${bottleneck(changed)}`:""}</div>
      ${compare?`<p>${b.stale<a.stale && b.late>a.late?"Fewer outdated answers came at the cost of more late cases. Check which queue grew before moving workers.":b.stale?"Some cases used old instructions. Check when each agent got its copy.":b.late?"Check the longest wait before adding agents. A bigger team only helps if it serves the busy queue.":"Every case met both goals. Try a larger workload or a shorter target to test the limits."}</p>
        <button id="adopt" class="secondary">Use changed run as original</button>`:""}
      <details><summary>How long did the team wait?</summary>
      <p>Average time before each task starts, in seconds per case. Parallel waits can overlap.</p>
      <table><thead><tr><th>Stage</th><th>Original</th>${compare?"<th>Changed</th>":""}</tr></thead><tbody>
      ${["Delegate",...mission().tasks,"Combine"].map((t,i)=>`<tr><th>${t}</th><td>${(a.waits[i]/c.cases).toFixed(2)}</td>${compare?`<td>${(b.waits[i]/c.cases).toFixed(2)}</td>`:""}</tr>`).join("")}</tbody></table></details>
      <div class="exports"><button id="download" class="secondary">Save report</button><button id="csv" class="secondary">Cases · CSV</button><button id="workers" class="secondary">Agents · CSV</button></div>
      <small>JSON includes settings, totals and the selected case. The CSV files list every case or agent in each run.</small>`,
      `<h2>Inside one case</h2><small>Pick a case, then use the arrows under its timeline to follow each handoff.</small>
      <div class="pair">${number("caseId","Case number",caseId,1,c.cases)}${compare?select("view","Show run",{original:"Original",changed:"Changed"},"changed"):""}</div>
      <div class="jumps"><button id="slow">Slowest case</button><button id="affected"></button></div>
      <div id="case"></div>
      <details id="agentPanel"><summary>Inspect an individual agent</summary>
        <div class="pair"></div><div id="work"></div>
      </details>`);
    const active=()=>compare&&$("view").value==="changed"?changed:original;
    function agentPanel() {
      const run=active();
      const id=Math.min($("agentId")?.valueAsNumber||1,run.config.agents);
      $("agentPanel").querySelector(".pair").innerHTML=number("agentId","Agent number",id,1,run.config.agents);
      const update=()=>{
        if (!$("agentId").reportValidity()) return;
        const a=Swarm.agent(run,$("agentId").valueAsNumber);
        $("work").innerHTML=`<p><b>${a.role}</b> · ${num(a.tasks)} assignments<br>${sec(a.busy)} working · ${a.utilization}% of batch time</p>
          ${a.last?`<button id="lastCase" class="secondary">See last case · ${num(a.last)}</button>`:"<p>This agent received no work.</p>"}`;
        if(a.last) $("lastCase").onclick=()=>{trace(a.last);$("caseId").focus()};
      };
      $("agentId").onchange=update;
      update();
    }
    function trace(id) {
      caseId=id;
      $("caseId").value=id;
      const run=active(), stats=run.stats;
      $("affected").hidden=!stats.example;
      $("affected").textContent=stats.stale?"Outdated case":"Corrected case";
      const j=inspect(run,id), s=j.stages, span=j.end-j.arrival;
      const outcome=[j.stale?"Outdated":j.fixed?"Corrected":"Current",j.late?"late":"on time"].join(" · ");
      const update=run.config.change;
      const events=[{t:j.arrival,txt:`Case ${num(id)} arrives.`}];
      if(update && update>=j.arrival && update<=j.end) events.push({t:update,txt:mission().update});
      s.forEach((row,i)=>{
        const wait=row.start-row.ready;
        events.push({t:row.start,txt:`Agent ${num(row.agent)} · ${row.label}. ${wait?`Waited ${sec(wait)} for this agent. `:""}${i===4?`The current instruction is “${j.expected}”. ${j.fixed?"The coordinator corrects the answer.":j.stale?"The coordinator keeps the old answer.":""}`:""}`});
        if(i===0||i===3) events.push({t:i===0?row.end:row.start,txt:i===0?`The coordinator delegates three tasks. ${run.config.memory==="copy"?`Workers receive “${j.initial}”.`:"Workers can read the shared record."}`:`This worker uses “${j.initial}”.`});
      });
      events.push({t:j.end,txt:`Case ${num(id)} finishes with “${j.final}”. ${outcome}.`});
      events.sort((x,y)=>x.t-y.t);
      $("case").innerHTML=`<div class="offer"><b>${sec(span)} total</b><span class="tag ${j.passed?"good":"bad"}">${outcome}</span></div>
      <div class="bars">${s.map((r,i)=>lane(i,r.label,r.start-j.arrival,r.end-r.start,span,`${num(r.start)}–${sec(r.end)}`)).join("")}</div>
      <small>Each bar shows when an agent was working. Overlap means agents worked together.</small>
      <div class="playback"><div class="pager"><button id="prevEvent" aria-label="Previous event">←</button><b id="position"></b><button id="nextEvent" aria-label="Next event">→</button></div>
      <input id="cursor" type="range" aria-label="Event in selected case" min="0" max="${events.length-1}" value="0">
      <div id="event" aria-live="polite"></div></div>
      <p>Used <b>${j.final}</b> · Expected <b>${j.expected}</b></p>`;
      const move=n=>{
        const event=events[n];
        $("cursor").value=n;
        $("position").textContent=`Event ${n+1} of ${events.length}`;
        $("event").textContent=sec(event.t)+" · "+event.txt;
        $("prevEvent").disabled=n===0;
        $("nextEvent").disabled=n===events.length-1;
        $("case").querySelectorAll(".lane").forEach((lane,i)=>lane.classList.toggle("active",s[i].start<=event.t&&event.t<s[i].end));
      };
      $("cursor").oninput=e=>move(e.target.valueAsNumber);
      $("prevEvent").onclick=()=>move($("cursor").valueAsNumber-1);
      $("nextEvent").onclick=()=>move($("cursor").valueAsNumber+1);
      move(0);
    }
    $("caseId").onchange=e=>{
      if(e.target.reportValidity()) trace(e.target.valueAsNumber);
    };
    $("slow").onclick=()=>trace(active().stats.slowest);
    $("affected").onclick=()=>trace(active().stats.example);
    agentPanel();
    if(compare) {
      $("view").onchange=()=>{trace(caseId);agentPanel()};
      $("adopt").onclick=()=>{
        original=changed;
        c={...original.config,times:[...original.config.times]};
        trial=changed=null;
        preset="";
        go(4);
      };
    }
    trace(caseId);
    const runs=compare?[original,changed]:[original];
    $("download").onclick=()=>save("json","application/json",[JSON.stringify({format:"winnilab-swarm-1",runs:runs.map(r=>({
      config:r.config,stats:r.stats,case:inspect(r,caseId)
    }))},null,2)]);
    $("workers").onclick=()=>{
      const lines=["run,agent,role,assignments,busy_s,utilization_pct,last_case\n"];
      runs.forEach((r,k)=>{
        for(let id=1;id<=r.config.agents;id++) {
          const a=Swarm.agent(r,id);
          lines.push([k?"changed":"original",id,a.role,a.tasks,a.busy,a.utilization,a.last||""].join(",")+"\n");
        }
      });
      save("csv","text/csv",lines,"agents");
    };
    $("csv").onclick=()=>{
      const lines=["run,case,arrival_s,end_s,elapsed_s,late,outdated,corrected,met_goal,delegate_agent,worker_1,worker_2,worker_3,combine_agent\n"];
      runs.forEach((r,k)=>{
        for(let id=1;id<=r.config.cases;id++) {
          const j=inspect(r,id);
          lines.push([k?"changed":"original",id,j.arrival,j.end,j.end-j.arrival,j.late,j.stale,j.fixed,j.passed,...j.stages.map(s=>s.agent)].join(",")+"\n");
        }
      });
      save("csv","text/csv",lines);
    };
  }
  function save(ext,type,parts,suffix="cases") {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob(parts,{type}));
    a.download="winnilab-swarm"+(ext==="csv"?"-"+suffix:"")+"."+ext;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }

  const experimentKeys=()=>Object.keys(labels).filter(k=>(k!=="leads"||c.agents>4) && (k!=="agents"||c.leads<9997));
  function experiment() {
    const keys=experimentKeys();
    const pick=key=>{
      const value=modes[key]?Object.keys(modes[key]).find(v=>v!==c[key]):
        key==="agents"?(c.agents===10000?Math.max(c.leads+3,9000):Math.min(10000,c.agents+Math.max(1,Math.floor(c.agents/4)))):
        c.leads===c.agents-3?c.leads-1:Math.min(c.agents-3,Math.ceil(c.leads*1.5));
      return {key,value};
    };
    if(!trial) trial=pick(original.stats.stale?"memory":c.agents>4?"leads":"routing");
    if(trial.value===null) trial=pick(trial.key);
    show("Keep the same cases, arrivals and time target. We’ve picked a change to try. You can choose a different one.",
      select("changeKey","What will you change?",Object.fromEntries(keys.map(k=>[k,labels[k]])),trial.key)+`<div id="setting"></div>`,
      `<div class="eyebrow">Original run</div><h2>${num(original.stats.passed)} of ${num(c.cases)} met both goals</h2>
      <ul>${Object.keys(labels).map(k=>`<li class="setting"><b>${labels[k]}</b><span>${settings(k,c[k])}</span></li>`).join("")}</ul>
      <p>Before running again, predict which will change most. Will fewer cases be late, or will fewer use old instructions?</p>`);
    function edit() {
      const {key,value}=trial;
      $("hint").textContent="";
      $("setting").innerHTML=`<p>Original setting · <b>${settings(key,c[key])}</b></p>`+
        (modes[key]?select("newValue","New setting",modes[key],value):
          key==="leads"?number("newValue","New coordinator count",value,1,c.agents-3):number("newValue","New total agents",value,c.leads+3,10000))+
        `<p class="rule">${guidance[key]}</p>`;
      $("newValue").oninput=e=>{trial.value=modes[key]?e.target.value:e.target.valueAsNumber};
    }
    $("changeKey").onchange=e=>{trial=pick(e.target.value);edit()};
    edit();
  }
  function go(n,focus=true) {
    page=n;
    $("lesson").dataset.step=n;
    $("shop").hidden=n!==0;
    $("counter").textContent=`Step ${n+1} of ${pages.length}`;
    $("path").innerHTML=pages.map(([label],i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${label}"><span>${i+1}</span>${label}</button>`).join("");
    Array.from($("path").children).forEach((b,i)=>b.onclick=()=>go(i));
    $("kicker").textContent=n?"Swarm Lab · "+mission().name:"Guided lab";
    $("title").textContent=pages[n][1];
    $("hint").textContent="";
    $("back").hidden=n===0;
    $("next").textContent=pages[n][2];
    $("save-note").textContent=n?"Simulated seconds · No live agents or data":"Runs in your browser. No coding, account or API key needed.";
    [start,team,workload,memory,report,experiment,report][n]();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  // Use the same model in a dedicated worker for large simulations, including
  // when the guide is loaded as a local file without a web server.
  async function simulate(config) {
    if(config.cases<2000 || typeof Worker==="undefined") return Swarm.run(config);
    const script=`${createSwarmModel.toString()}
      self.onmessage=e=>{
        const run=createSwarmModel().run(e.data);
        self.postMessage(run,[run.rows.buffer,run.agents.buffer]);
      };`;
    const url=URL.createObjectURL(new Blob([script],{type:"text/javascript"}));
    let worker;
    try {
      worker=new Worker(url);
      return await new Promise((resolve,reject)=>{
        worker.onmessage=e=>resolve(e.data);
        worker.onerror=e=>{e.preventDefault();reject(Error("Worker unavailable"))};
        worker.postMessage(config);
      });
    } catch {
      return Swarm.run(config);
    } finally {
      worker?.terminate();
      URL.revokeObjectURL(url);
    }
  }
  $("next").onclick=async()=>{
    if(pending) return;
    const invalid=document.querySelector("#controls input:invalid");
    if(invalid) {
      const details=invalid.closest("details");
      if(details) details.open=true;
      invalid.reportValidity();
      return;
    }
    if(page===5&&trial.value===c[trial.key]) {
      $("hint").textContent="Choose a setting different from the original.";
      return;
    }
    if(page===3||page===5) {
      pending=true;
      $("hint").textContent="Running "+num(c.cases)+" cases…";
      $("lesson").inert=$("restart").disabled=$("path").inert=true;
      try {
        if(page===3) {
          original=await simulate(c);
          trial=changed=null;
          caseId=original.stats.example||original.stats.slowest;
        } else changed=await simulate({...c,[trial.key]:trial.value});
      } catch(e) {
        $("hint").textContent=e.message;
        return;
      } finally {
        pending=false;
        $("lesson").inert=$("restart").disabled=$("path").inert=false;
      }
    }
    if(page===6) {
      const keys=experimentKeys();
      const nextKey=keys[(keys.indexOf(trial.key)+1)%keys.length];
      trial={key:nextKey,value:null};
    }
    go(page===6?5:page+1);
  };
  $("back").onclick=()=>go(page-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {
      preset="small"; c=defaults(); caseId=1;
      original=changed=trial=null;
      go(0);
    }
    $("confirm").returnValue="";
  };
  go(0,false);
})();
