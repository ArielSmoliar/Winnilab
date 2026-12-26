(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const {units,roles,policies,faults} = Workflow;
  const pages = ["Describe","Review","Run","Experiment","Compare"];
  const titles = ["Bring your own workflow","Check the steps","See what happened","Try one change","Compare your runs"];
  const buttons = ["Generate simulation","Run simulation","Try one change","Run again","Try another change"];
  const {examples,parse} = WorkflowLanguage;
  let page=0, prompt="", source=null, plan=null, notes=[], first=null, second=null, trial=null;
  const show = (instructions,controls,preview) => {
    $("instructions").innerHTML = instructions;
    $("controls").innerHTML = controls;
    $("preview").innerHTML = preview;
  };
  const field = (key,label,value,max=86400,min=1) => `<label>${label}<input id="${key}" type="number" inputmode="numeric" required min="${min}" max="${max}" value="${value}"></label>`;
  const options = (map,key) => Object.entries(map).map(([k,v])=>
    `<option value="${k}" ${String(key)===k?"selected":""}>${esc(v)}</option>`).join("");
  const select = (key,label,map,value) => `<label>${label}<select id="${key}">${options(map,value)}</select></label>`;
  const names = c => Object.fromEntries(c.steps.map((s,i)=>[i,`${i+1}. ${s.name}`]));
  function start() {
    show(`<p>A workflow is a list of actions. Tell Winni what arrives, who handles it and what happens next.</p>`,
      `<label for="description">Describe your workflow in English</label>
      <textarea id="description" rows="5" maxlength="1600" placeholder="For example, 10 orders arrive. An agent checks stock, then a person packs each order.">${esc(prompt)}</textarea>
      <div class="samples"><b>Try an example</b>${Object.keys(examples).map(k=>`<button data-example="${k}">${k}</button>`).join("")}</div>
      <input type="file" accept=".json,application/json" id="file" hidden><button class="link" id="open">Open a saved run</button>`,
      `<h2>From words to a working model</h2><p>Use “then” or a new line between actions. Add times if you know them. Winni uses simple rules to draft one sequence you can edit.</p>
      <div class="strip"><span>Describe</span>→<span>Run</span>→<span>Compare</span></div>`);
    $("description").oninput = () => {
      prompt=$("description").value;
      $("hint").textContent="";
    };
    for (const b of document.querySelectorAll("[data-example]")) b.onclick=()=>{
      $("description").value=examples[b.dataset.example];
      $("description").oninput();
      $("description").focus();
    };
    $("open").onclick=()=>$("file").click();
    $("file").onchange=async event=>{
      const file=event.target.files[0];
      if (!file) return;
      event.target.value="";
      try {
        if(file.size>8_000_000) throw Error();
        const data=JSON.parse(await file.text());
        if (page!==0) return;
        if (data.format!=="winnilab-workflow-1") throw Error();
        plan=Workflow.copy(data.changed.plan);
        prompt=source=plan.steps.map(s=>s.name).join("\n");
        notes=["Loaded the changed plan. Run it to get fresh results. Editing the description builds a new draft."];
        trial=null;
        go(1);
      } catch {
        $("hint").textContent="Choose a JSON file downloaded from the comparison in this lab.";
      }
    };
  }

  function review() {
    show(`<p>Each item follows these steps in order. An agent is software that does a task. A person handles manual work. A wait uses no worker.</p>
      <details><summary>How Winni read your description</summary><p>${esc(prompt)}</p><p>Simple English rules pick out actions and numbers. Unspecified settings start with one worker of each kind and all items arriving together.</p></details>
      ${notes.length?`<div class="rule">${notes.map(esc).join("<br>")}</div>`:""}`,
      plan.steps.map((s,i)=>`<fieldset class="step"><legend>Step ${i+1}</legend>
        <label>Action<input required maxlength="120" id="name${i}" value="${esc(s.name)}"></label>
        <div class="fields">${select("role"+i,"Who",roles,s.role)}${field("duration"+i,`Time (<span class="unit">${plan.unit}</span>)`,s.duration)}</div>
        <div class="tools"><details ${s.each!==1?"open":""}><summary>Frequency</summary>${field("each"+i,"Every Nth item",s.each,100)}<small>1 means all, 2 means items 2, 4, 6…</small></details>
        <button data-remove="${i}" aria-label="Remove step ${i+1}" ${plan.steps.length===1?"disabled":""}>Remove</button></div></fieldset>`).join("")+
      `<button id="add" class="secondary" ${plan.steps.length>=12?"disabled":""}>+ Add step</button>`,
      `<h2>Set up the batch</h2><p>A batch is the group of items you’ll run together. Workers of the same kind share one queue. The next free worker takes the item that’s been waiting longest.</p>
      <div class="fields">${field("count","Items",plan.count,100)}${select("unit","Time unit",units,plan.unit)}
      ${field("agents","Agents",plan.agents,24)}${field("people","People",plan.people,24)}</div>
      <small>Changing units relabels all times. The numbers stay the same.</small>
      <details ${plan.gap||plan.deadline?"open":""}><summary>Arrival times &amp; goals</summary>
      <div class="fields">${field("gap","Gap between items",plan.gap,86400,0)}${field("deadline","Limit per item",plan.deadline,86400,0)}</div>
      <small>Use 0 for all at once or no time limit. The clock starts when each item arrives.</small></details>
      <div id="risk"></div>`);
    const bind=(id,obj,key)=>{
      const el=$(id);
      el.oninput=()=>{
        obj[key]=el.type==="number"?el.valueAsNumber:el.value;
        el.setCustomValidity(key==="name"&&!el.value.trim()?"Name this action.":"");
        if (key==="unit") document.querySelectorAll(".unit").forEach(n=>n.textContent=plan.unit);
        if (key==="name") {
          if ($("at")) $("at").options[Number(id.slice(4))].textContent=names(plan)[id.slice(4)];
        }
      };
    };
    for (const k of ["count","unit","agents","people","gap","deadline"]) bind(k,plan,k);
    plan.steps.forEach((s,i)=>{
      for (const k of ["name","role","duration","each"]) bind(k+i,s,k);
    });
    function risk() {
      const reply=["lost","outage"].includes(plan.fault);
      $("risk").innerHTML=`<h2>What could go wrong?</h2>${select("fault","On the first attempt",faults,plan.fault)}
        ${plan.fault==="none"?"":`${select("at","Affected action",names(plan),plan.at)}
        <div class="fields">${field("every","Every Nth item",plan.every,100)}${field("wait",reply?"Wait for reply":"Extra time",plan.wait)}</div>
        <small>1 affects every item, 3 affects items 3, 6, 9… Skipped steps stay skipped.</small>
        ${reply?select("policy","If there’s no reply",policies,plan.policy)+`<small>Trying again repeats the action once. Checking uses an agent for 1 ${plan.unit} and assumes a reliable record. A pause ends the item here.</small>`:""}`}`;
      for (const k of ["every","wait","policy"]) if ($(k)) bind(k,plan,k);
      if ($("at")) $("at").onchange=()=>plan.at=Number($("at").value);
      $("fault").onchange=()=>{
        plan.fault=$("fault").value;
        if (plan.fault==="none") {
          plan.every=1;
          plan.wait=3;
        }
        risk();
        $("fault").focus();
      };
    }
    risk();
    $("add").onclick=()=>{
      if (!valid()) return;
      plan.steps.push({name:"",role:"agent",duration:2,each:1});
      review();
      $("name"+(plan.steps.length-1)).focus();
    };
    for(const button of document.querySelectorAll("[data-remove]")) button.onclick=()=>{
      const i=Number(button.dataset.remove);
      plan.steps.splice(i,1);
      if (plan.at===i) plan.fault="none";
      if (plan.at>=i) plan.at=Math.max(0,plan.at-1);
      review();
      $("add").focus({preventScroll:true});
    };
  }
  function valid() {
    const invalid=document.querySelector("#lesson :invalid:not(fieldset)");
    if (!invalid) return true;
    const details=invalid.closest("details");
    if(details) details.open=true;
    invalid.reportValidity();
    return false;
  }

  function longestQueue({totals}) {
    return totals.reduce((best,s,i)=>s.queued>totals[best].queued ? i : best,0);
  }
  function metrics() {
    const {plan:c}=first;
    const rows={passed:"Met the goal",elapsed:"Batch time",queued:"Total queue time",duplicates:"Repeated an action",paused:"Paused for help"};
    if(c.deadline) rows.late="Finished late";
    const value=(run,k)=>run.stats[k]+(["elapsed","queued"].includes(k)?" "+c.unit:k==="passed"?" / "+c.count:"");
    return `<table><thead><tr><th>Measure</th><th>Original</th>${page===4?"<th>Changed</th>":""}</tr></thead>
      <tbody>${Object.entries(rows).map(([k,name])=>`<tr><th scope="row">${name}</th><td>${value(first,k)}</td>${page===4?`<td class="${first.stats[k]===second.stats[k]?"":(second.stats[k]>first.stats[k])===(k==="passed")?"good":"bad"}">${value(second,k)}</td>`:""}</tr>`).join("")}</tbody></table>
      <small>The goal is to finish each item with no repeated actions${c.deadline?` within ${c.deadline} ${c.unit} of arrival`:""}. Queue time adds up everyone’s wait, so it can exceed the batch time.</small>`;
  }
  function trace() {
    const c=first.plan;
    const target=first.items.find(j=>j.status!=="done" || (c.deadline&&j.end-j.arrival>c.deadline))
      || first.items.find(j=>j.id%c.every===0 && first.stats.affected && j.id%c.steps[c.at].each===0)
      || first.items.at(-1);
    $("preview").innerHTML=`<h2>Follow one item</h2><p>Read from the top. Times start at zero when the batch begins.</p>
      <div class="fields">${select("item","Item",Object.fromEntries(first.items.map(j=>[j.id,"Item "+j.id])),target.id)}
      ${page===4?select("run","Run",{original:"Original",changed:"Changed"},"changed"):""}</div>
      <div id="timeline" aria-live="polite"></div>`;
    function update() {
      const r=$("run")?.value==="changed"?second:first;
      const j=r.items[Number($("item").value)-1];
      const rows=r.events.filter(e=>e.item===j.id);
      $("timeline").innerHTML=`<strong>${j.end-j.arrival} ${c.unit} from arrival · ${j.queued} ${c.unit} in queue</strong>
        <ol>${rows.map(e=>`<li class="${e.kind}"><time>${e.time} ${c.unit}</time><span>${esc(e.text)}</span></li>`).join("")}</ol>`;
    }
    $("item").onchange=update;
    if ($("run")) $("run").onchange=update;
    update();
  }
  function results() {
    const {plan:c,stats:m,totals}=first;
    const i=longestQueue(first);
    const issue=m.duplicates?`The reply was lost after “${esc(c.steps[c.at].name)}” succeeded. Trying again repeated that action on ${m.duplicates} of ${c.count} items.`:
      m.paused?`${m.paused} of ${c.count} items stopped for help when no reply arrived. ${c.fault==="lost"?"The action had already happened.":"The action never happened."}`:
      m.affected?`${m.affected} of ${c.count} items hit the disruption. ${faults[c.fault]}. ${c.fault==="slow"?"":"The response was “"+policies[c.policy]+"”."}`:
      c.fault!=="none"?"No items hit this disruption. Check its frequency and which items visit the step.":
      m.late?`${m.late} of ${c.count} items took longer than the target.`:"Every item met the goal.";
    show(`<p>${issue}</p>`,metrics()+`<p class="rule">${m.queued?`The longest total wait was at “${esc(c.steps[i].name)}”. Items spent ${totals[i].queued} ${c.unit} waiting for workers here.`:"Nobody waited for a free worker. Adding workers alone won’t speed up this run."}</p>`,"");
    trace();
  }

  // An experiment edits one parameter of a fresh copy of the baseline.
  function choices() {
    const {plan:c,stats:m}=first;
    const list=[];
    const add=(key,label,initial,why,map,max)=>list.push({key,label,initial,why,map,max});
    if(["lost","outage"].includes(c.fault)) {
      const policy=c.fault==="lost"?"check":"retry";
      add("policy","Response to a missing reply",policy===c.policy?"stop":policy,
        "A missing reply leaves the worker unsure. A check takes one time unit and assumes a reliable record. A retry repeats the action once. A pause leaves it for a person.",policies);
    }
    const slowest=longestQueue(first);
    const busy=c.steps[slowest].role;
    for(const role of busy==="human"?["human","agent"]:["agent","human"]) {
      if (!c.steps.some(s=>s.role===role)) continue;
      const key=role==="agent"?"agents":"people";
      add(key,role==="agent"?"Number of agents":"Number of people",c[key]===24?23:c[key]+1,
        "More workers can handle more items at once. They also need resources. See if the time saved is worth it.",null,24);
    }
    const suggestFault=!m.queued && c.fault==="none";
    add("fault","First attempt at “"+c.steps[c.at].name+"”",c.fault==="none"?"lost":"none",
      `Test a disruption on ${c.every===1?"each item":"every "+c.every+" items"}. Extra time or reply wait is ${c.wait} ${c.unit}. For missing replies the rule is “${policies[c.policy]}”.`,faults);
    if (suggestFault) list.unshift(list.pop());
    c.steps.forEach((s,i)=>add(i,`Step ${i+1} time · ${s.name} (${c.unit})`,s.duration>1?Math.ceil(s.duration/2):2,
      "Imagine this step takes a different amount of time. Does it change how long the whole batch takes?",null,86400));
    return list;
  }
  function experiment() {
    const list=choices();
    trial=trial||{index:0,value:list[0].initial};
    show(`<p>We’ve suggested a first experiment. Keep it or pick your own. The original run stays the same.</p>`,
      select("change","What would you like to change?",list.map(o=>o.label),trial.index)+`<div id="edit"></div>`,
      `<h2>Your original run</h2>${metrics()}`);
    function edit() {
      const {key,why,map,max}=list[trial.index];
      const old=typeof key==="number"?first.plan.steps[key].duration:first.plan[key];
      $("edit").innerHTML=`<p>Original setting <b>${esc(map?map[old]:old)}</b></p>${map?select("value","New setting",map,trial.value):field("value","New setting",trial.value,max)}
        <p class="rule">${why}</p>`;
      $("value").oninput=()=>{trial.value=map?$("value").value:$("value").valueAsNumber};
    }
    $("change").onchange=()=>{
      const index=Number($("change").value);
      trial={index,value:list[index].initial};
      $("hint").textContent="";
      edit();
    };
    edit();
  }
  function compare() {
    const {key,label,map}=choices()[trial.index];
    const before=typeof key==="number"?first.plan.steps[key].duration:first.plan[key];
    const diff=second.stats.elapsed-first.stats.elapsed;
    const passed=second.stats.passed-first.stats.passed;
    show(`<p>${esc(label)}<br><b>${esc(map?map[before]:before)} → ${esc(map?map[trial.value]:trial.value)}</b></p>
      <p class="rule">${passed?`${Math.abs(passed)} ${passed>0?"more":"fewer"} ${Math.abs(passed)===1?"item":"items"} met the goal.`:"The same number of items met the goal."}
      ${diff?`The batch ended ${Math.abs(diff)} ${plan.unit} ${diff>0?"later":"earlier"}.`:"Batch time stayed the same."}
      ${second.stats.paused?"A paused item stops the clock without completing the work.":""}</p>`,
      metrics()+`<p>Which result matters most for your users? Check the same item in both runs, then try another change against the original.</p>
      <button id="download" class="secondary">Download both runs</button>
      <small>The JSON file includes step names and event logs. Open it in step 1 to reuse the changed plan.</small>`,"");
    trace();
    $("download").onclick=()=>{
      const blob=new Blob([JSON.stringify({format:"winnilab-workflow-1",original:first,changed:second})],{type:"application/json"});
      const a=document.createElement("a");
      a.href=URL.createObjectURL(blob);
      a.download="winnilab-workflow.json";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    };
  }

  function go(n,focus=true) {
    page=n;
    document.body.dataset.step=n;
    $("counter").textContent=`Step ${n+1} of ${pages.length}`;
    $("path").innerHTML=pages.map((name,i)=>`<button aria-label="${i+1}. ${name}" ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""}><span>${i+1}</span>${name}</button>`).join("");
    Array.from($("path").children).forEach((button,i)=>button.onclick=()=>go(i));
    $("title").textContent=titles[n];
    $("kicker").textContent=n?"Bring your own workflow":"Guided lab";
    $("hint").textContent="";
    $("back").hidden=n===0;
    $("shop").hidden=n!==0;
    $("next").textContent=buttons[n];
    $("save-note").textContent=n===0?"Runs in this tab. No account or API key needed.":"Simulated times only. No real actions are taken.";
    [start,review,results,experiment,compare][n]();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>{
    try {
      $("hint").textContent="";
      if (!valid()) return;
      if(page===0 && prompt!==source) {
        ({plan,notes}=parse(prompt));
        source=prompt;
      } else if(page===1) {
        first=Workflow.run(plan);
        trial=second=null;
      } else if(page===3) {
        const {key}=choices()[trial.index];
        const c=Workflow.copy(first.plan);
        if (typeof key==="number") c.steps[key].duration=trial.value;
        else c[key]=trial.value;
        if (JSON.stringify(c)===JSON.stringify(first.plan)) throw Error("Choose a different setting to compare two runs.");
        second=Workflow.run(c);
      }
      if (page===4) {
        const list=choices();
        const index=(trial.index+1)%list.length;
        trial={index,value:list[index].initial};
      }
      go(page===4?3:page+1);
    } catch(e) {
      $("hint").textContent=e.message;
      if(page===0) $("description").focus();
      else $("hint").scrollIntoView({block:"nearest"});
    }
  };
  $("back").onclick=()=>go(page-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {
      prompt=""; notes=[];
      source=plan=trial=first=second=null;
      go(0);
    }
    $("confirm").returnValue="";
  };
  go(0,false);
})();
