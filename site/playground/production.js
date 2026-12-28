(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const {parse,sample,defaults,fields,compare} = Production;
  const steps = [
    ["Start","Simulate my production environment","Choose shift records"],
    ["History","Bring two shifts","Replay the second shift"],
    ["Replay","Watch the queue build","Check against reality"],
    ["Check","How close did we get?","Try AI assistance"],
    ["AI","Give AI a first pass","Compare costs"],
    ["Costs","Price the same workload","Test a busy shift"],
    ["Pressure","What if demand jumps?","Create my plan"],
    ["Plan","Your pilot brief","Adjust the AI plan"]
  ];
  const num = n => n.toLocaleString("en-US",{maximumFractionDigits:2});
  const cash = cents => (cents/100).toLocaleString("en-US",{style:"currency",currency:"USD"});
  const pct = r => num(r.rate)+"%";
  const time = t => Math.floor(t/60)+"h "+t%60+"m";
  const field = id => {
    const [name,min,max,,step=1] = fields[id];
    return `<label>${name}<input type="number" required id="${id}" min="${min}" max="${max}" step="${step}" value="${x[id]}"></label>`;
  };
  const pair = (a,b) => `<div class="pair">${field(a)}${field(b)}</div>`;
  const line = (a,b) => `<div class="row"><span>${a}</span><b>${b}</b></div>`;
  const note = (text,ok=true) => `<p class="callout ${ok?"":"caution"}">${text}</p>`;
  const button = (id,name) => `<button class="outline" id="${id}">${name}</button>`;
  const sourceName = () => ({example:"Practice shifts",slow:"Slower second shift",file:"Local CSV"})[source];
  let x, data, source, description, step, originalStaff, generation=0;
  const example=Production.replay(parse(sample()),defaults());
  function reset() {
    x=defaults();
    source="example";
    data=parse(sample());
    description="We answer order questions.";
    go(0,false);
  }
  function download(name,text,type="text/plain") {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([text],{type}));
    a.download=name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }

  function content(intro,controls) {
    $("instructions").innerHTML="<p>"+intro+"</p>";
    $("controls").innerHTML=controls;
  }
  function start() {
    content("Could AI help your team finish requests faster? Start with two sample workdays or your own records. Everything runs here, without connecting to live systems.",
      `<label for="description">What does your team do?</label>
      <input id="description" maxlength="100" placeholder="For example, we review invoices.">
      <small>This description labels your plan. Leave out private details.</small>
      <p>Set a goal. For example, finish 90 out of every 100 requests within 30 minutes.</p>
      ${pair("goal","target")}`);
    $("description").value=description;
    $("description").oninput=e=>description=e.target.value;
  }

  function history() {
    const option=(key,title,help)=>`<label class="choice"><input type="radio" name="source" value="${key}" ${source===key?"checked":""}><span>${title}<small>${help}</small></span></label>`;
    content("A shift is eight hours of work. Use the first shift to learn how long tasks take. Save the second shift’s results for a fair check.",
      `<fieldset><legend>Which records should we use?</legend>
      ${option("example","Try Winni’s support desk","Start here. Four people work two fictional shifts.")}
      ${option("slow","Try a shift that changed","See what happens when tasks take longer.")}
      ${option("file","Use my own CSV","Open a spreadsheet saved as comma-separated values.")}
      </fieldset>
      <div id="import" ${source==="file"?"":"hidden"}>
        <ol class="loop"><li>Pick two separate, complete shifts with the same team size, one line of work and no backlog at opening. Use only records you’re allowed to use.</li>
        <li>Copy the example headings into a blank sheet. Add one row per arrival, including work finished after closing. If results are missing, use the example instead.</li>
        <li>Keep only these five whole numbers. Remove names, IDs, messages and dates. Save as CSV, then choose the file below.</li></ol>
        ${button("template","Download example CSV")}
        <label for="file">Choose a CSV up to 1 MB</label>
        <input type="file" id="file" accept=".csv,text/csv">
        <small>20–5,000 rows per shift. The file stays in this tab.</small>
      </div>`);
    for (const el of document.querySelectorAll("[name=source]")) el.onchange=()=>{
      generation++;
      source=el.value;
      data=source==="file"?null:parse(sample(source==="slow"));
      $("file").value="";
      $("import").hidden=source!=="file";
      if(data) x.staff=data.team;
      draw();
    };
    $("template").onclick=()=>download("two-shifts.csv",sample(),"text/csv");
    $("file").onchange=async e=>{
      const file=e.target.files[0];
      if(!file) return;
      const request=++generation;
      data=null;
      draw();
      $("hint").textContent="Reading the shifts…";
      try {
        if(file.size>1000000) throw Error("Choose a file under 1 MB.");
        const text=await file.text();
        if(request!==generation) return;
        data=parse(text);
        x.staff=data.team;
        draw();
      } catch(err) {
        if(request===generation) {
          $("file").value="";
          $("hint").textContent=err instanceof DOMException?"Couldn’t open that file. Choose a readable CSV.":err.message;
        }
      }
    };
  }

  const lessons = [
    start,history,
    ()=>content("The baseline is our picture of today’s team without AI. We take requests in arrival order. Each goes to the next free person.",
      `<p>We use the second shift’s arrival times and repeat the first shift’s work times in order. The later answers stay hidden until the next step.</p>
      <label for="clock">Move through the simulated shift</label>
      <input id="clock" type="range" min="0" max="480" value="60">
      <output id="clockText" for="clock"></output>
      <small>Open means a request has arrived and is still waiting or being handled. After closing, people finish any remaining work.</small>`),
    ()=>content("Now uncover what really happened on shift two. A close match makes this a useful starting point for experiments.",
      `<p>Average work counts hands-on minutes. The 95th percentile is the time by which 95% of requests finished, including time spent waiting.</p>
      <p>We allow a 10% difference in average work, five minutes in the 95th percentile and five percentage points in the share meeting your time limit.</p>
      <div id="diagnosis"></div>`),
    ()=>content("An AI agent is software that can take a task. Send some requests to AI and let people handle the rest. Keep the defaults to try it.",
      `${pair("share","agents")}${pair("duration","handoff")}
      <p>A handoff sends the request to a person after AI tries. That person still needs the full work time. We assume every other AI answer is correct.</p>
      <small>Try changing the share to zero, then back to 50%. This model assigns tasks using percentages. It never runs a live agent.</small>`),
    ()=>content("Compare the cost of finishing the same requests. Start with the original team size, then change it to see how the queue responds.",
      `${pair("staff","wage")}${pair("price","hosting")}
      <p>People get eight paid hours plus any minutes worked after closing. We pay for all configured agents when AI is used, plus each attempt.</p>
      <small>Prices are examples in US dollars. Include model and tool fees in each attempt. Setup, errors and follow-up work are excluded.</small>`),
    ()=>content("A plan that works on an ordinary day can struggle during a rush. Add requests and change how often people have to take over.",
      `${pair("volume","trouble")}
      <p>We spread extra requests across the same arrival times. We test each change separately, then both together.</p>
      <small>Try raising handoffs to 100% to see what happens if every AI attempt needs help.</small>
      <div id="experiment"></div>`),
    ()=>content("A pilot is a small trial with people in control. Use the checks below to decide what to learn before letting AI handle real work.",
      `<div id="decision"></div>
      <ol class="loop"><li>Check another pair of shifts, including a busy one. Investigate every mismatch.</li>
      <li>With approval, let AI draft replies for a small sample. People review every draft and keep all actions.</li>
      <li>Log timing, corrections, costs and repeat requests. Stop on an unsafe answer or a missed service goal. Compare against the original team.</li></ol>
      ${button("report","Download pilot brief")}
      <small>Includes your description, settings and totals. Check it before sharing. Individual records stay out of the brief.</small>
      <p><a href="economics.html">Explore costs at larger scales</a></p>`)
  ];

  // Count requests still open at each minute boundary, including work in progress.
  function backlog(rows) {
    const counts=new Array(481).fill(0);
    for(const {at,end} of rows) {
      counts[at]++;
      if(end<=480) counts[end]--;
    }
    for(let i=1;i<counts.length;i++) counts[i]+=counts[i-1];
    return counts;
  }
  function graph(series,minute) {
    const lines=series.map(([name,r])=>[name,backlog(r.rows)]);
    const max=Math.max(1,...lines.flatMap(l=>l[1]));
    const y=count=>147-count*130/max;
    return `<div class="chart">
      <div class="caption">Open requests <span>Peak · ${num(max)}</span></div>
      <svg viewBox="0 0 480 155" role="img" aria-label="Open requests over eight hours. ${lines.map(([name,v])=>name+" peaks at "+Math.max(...v)).join(". ")}">
        ${[17,82,147].map(v=>`<path d="M0 ${v}H480" stroke="#436080" stroke-dasharray="4 5"/>`).join("")}
        ${lines.map(([,v],i)=>{
          const path=v.map((n,t)=>(t?"L":"M")+t+" "+y(n).toFixed(1)).join("");
          return `<path fill="${i?"#ffd283":"#63e3cd"}" opacity=".14" d="${path} L480 147H0Z"/>
          <path fill="none" stroke="${i?"#ffd283":"#63e3cd"}" stroke-width="3" stroke-dasharray="${i?"7 4":"none"}" stroke-linejoin="round" d="${path}"/>`;
        }).join("")}
        ${minute==null?"":`<path d="M${minute} 0V151" stroke="white" stroke-width="2"/><circle cx="${minute}" cy="${y(lines[0][1][minute])}" r="6" fill="white"/>`}
      </svg>
      <div class="ticks"><span>Open</span><span>2h</span><span>4h</span><span>6h</span><span>Close</span></div>
      <div class="key">${lines.map(([name])=>`<span>${name}</span>`).join("")}</div>
    </div>`;
  }
  function table(head,rows) {
    return `<table><thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(([name,a,b])=>`<tr><th scope="row">${name}</th><td>${a}</td><td>${b}</td></tr>`).join("")}</tbody></table>`;
  }
  function sheet(heading,body,chart="") {
    $("preview").innerHTML=chart+`<div class="sheet"><h2>${heading}</h2>${body}</div>`;
  }
  function describe(r) {
    return `${num(r.met)} of ${num(r.total)} within ${x.goal} min · ${pct(r)} · 95th percentile ${num(r.p95)} min · ${cash(r.cents)}`;
  }
  const goalMet=r=>100*r.met>=x.target*r.total;
  function overview() {
    if(step===0) {
      sheet("Your shift goal",line("Finish within",x.goal+" min")+line("Target",x.target+"% of requests")+
        `<div class="winni"><img src="winni.png" width="58" height="58" alt=""><p>New here? Start with my two practice shifts. No files or coding needed.</p></div>`,
        graph([["Example shift · 120 requests",example]]));
    } else {
      const base=Production.replay(data,x);
      const t=Number($("clock").value);
      const arrived=base.rows.filter(r=>r.at<=t).length;
      const done=base.rows.filter(r=>r.end<=t).length;
      const waiting=base.rows.filter(r=>r.at<=t&&r.start>t).length;
      $("clockText").textContent=time(t)+" after opening · "+(arrived-done)+" open";
      sheet("At "+time(t),line("Arrived",arrived)+line("Waiting",waiting)+line("In progress",arrived-done-waiting)+
        line("Finished",done)+`<p>By the end of the replay, ${base.met} of ${base.total} requests finish within ${x.goal} minutes.</p>`,
        graph([["People only",base]],t));
    }
  }
  function result({base,actual,checks,match,plan,stress}) {
    const passes=stress.filter(s=>goalMet(s.result)).length;
    const label=source!=="file"?"Practice only · Fictional shifts":"Local CSV · Unverified source";
    const verdict=!match?"Recheck the baseline first":!plan.attempts?"No AI attempts in this plan":passes<4?"Revise the plan before a trial":"Consider a supervised rehearsal";
    const warning=!match?note("The baseline missed a check. Use these numbers for practice only.",false):"";
    if(step===3) {
      $("diagnosis").innerHTML=note(match?"All three checks passed. Try AI next. We haven’t tested its accuracy or savings yet.":
        "The replay missed a check. Compare shift mix, interruptions and staffing. Try a more comparable pair or continue as practice only.",match);
      sheet(match?"Close on this shift":"Mismatch on this shift",
        table(["Measure","Replay","Actual"],checks.map(([name,a,b,unit,ok])=>[name+`<small class="${ok?"pass":"miss"}">${ok?"Pass":"Miss"}</small>`,num(a)+unit,num(b)+unit]))+
        `<p>We knew when work arrived. This checks the queue model on one shift. Future demand is still unknown.</p>`,
        graph([["Replay",base],["Actual",actual]]));
    } else if(step===4||step===5) {
      const rows=[["Within "+x.goal+" min",pct(base),pct(plan)],["95% finished by",num(base.p95)+" min",num(plan.p95)+" min"]];
      if(step===5) rows.push(["Paid overtime",num(base.overtime)+" min",num(plan.overtime)+" min"],
        ["People",cash(base.labor),cash(plan.labor)],["AI",cash(base.ai),cash(plan.ai)],["Total",cash(base.cents),cash(plan.cents)]);
      const gap=plan.cents-base.cents;
      sheet(goalMet(plan)?"Plan meets the time goal":"Plan misses the time goal",
        table(["Same arrivals","Baseline","Plan"],rows)+
        (step===4?note(`${plan.attempts} requests went to AI. ${plan.returns} came back to people. People handled ${plan.total-plan.attempts+plan.returns} in all.`):
          note(gap===0?"The two shifts cost the same.":`The plan costs ${cash(Math.abs(gap))} ${gap<0?"less":"more"} for this shift.`))+warning,
        graph([["Baseline · "+base.staff+" people",base],["Plan · "+plan.staff+" people",plan]]));
    } else if(step===6) {
      if(originalStaff<1000) {
        const added=x.staff!==originalStaff;
        const other={...x,staff:added?originalStaff:originalStaff+1};
        const alternative=Production.replay(data,other,true,x.volume,x.trouble);
        $("experiment").innerHTML=`<p>With both changes and ${other.staff} people, ${pct(alternative)} finish on time for ${cash(alternative.cents)}. Your current plan has ${x.staff} people.</p>
          ${button("adjust",added?"Undo extra person":"Try one extra person")}`;
        $("adjust").onclick=()=>{
          x.staff=other.staff;
          draw();
          $("adjust").focus({preventScroll:true});
        };
      }
      sheet(passes+" of 4 meet your goal",
        `<p>A pass means at least ${x.target}% finished within ${x.goal} minutes.</p>`+
        table(["Scenario","On time","Cost"],stress.map(({name,result:r})=>[name+`<small class="${goalMet(r)?"pass":"miss"}">${goalMet(r)?"Pass":"Miss"}</small>`,pct(r),cash(r.cents)]))+
        note(passes<4?"Go back and adjust staffing or AI coverage. The brief will flag the risk if you continue.":"These four examples meet the goal. Real delays and mistakes can still change the result.",passes===4)+warning);
    } else {
      $("decision").innerHTML=note(verdict,match&&passes===4&&plan.attempts>0);
      sheet(label,line("Proposed team",plan.staff+" people · "+(plan.attempts?x.agents:0)+" AI agents")+line("Baseline checks",checks.filter(v=>v[4]).length+" of 3")+
        line("Scenarios meeting goal",passes+" of 4")+line("People only",cash(base.cents))+
        line("Proposed shift",cash(plan.cents))+line("Both changes",cash(stress[3].result.cents))+
        `<p>${num(plan.met)} of ${num(plan.total)} requests finish on time in your normal plan. Correctness and savings remain unverified.</p>`+warning);
      $("report").onclick=()=>download("winnilab-pilot.txt",[
        "Winnilab · Simulate my production environment",label,description,verdict,
        "Planning exercise only. No deployment approval or measured AI savings.",
        "\nTwo separate 8-hour shifts · "+data.team+" people · "+data.early.length+" earlier and "+data.later.length+" later arrivals",
        "Replay uses later arrivals and earlier work times. Actual outcomes are for comparison only.",
        ...checks.map(([name,a,b,unit,ok])=>[name,num(a)+unit+" replay",num(b)+unit+" observed",ok?"Pass":"Miss"].join(" · ")),
        "Limits · work 10% of replay, 95th percentile 5 min, on-time share 5 percentage points",
        "\nAssumptions",...Object.entries(fields).map(([id,[name]])=>name+"    "+num(x[id])),
        "\nPeople only · "+describe(base),"Plan · "+plan.attempts+" AI attempts, "+plan.returns+" returned to people",
        ...stress.map(({name,result:r})=>name+" · "+describe(r)+" · "+(goalMet(r)?"Pass":"Miss")),
        "\nOne queue, no breaks, no initial backlog. Human overtime paid. AI answers assumed correct unless handed off. Setup and follow-up costs excluded.",
        "Check more shifts before any trial. With approval, let AI draft only. Have people review every case and keep control of actions.",
        "Track delays, corrections, repeat contacts and cost against the original team. Stop on unsafe answers or a missed goal."
      ].join("\n"));
    }
  }
  function draw() {
    $("hint").textContent="";
    $("next").disabled=false;
    if(step===1) {
      const key=source==="file"?`<p>One row could be <code>1,15,8,3,4</code>.</p>
        ${line("shift","1 earlier · 2 later")}${line("minute","Arrival after opening · 0–479")}
        ${line("work","Active minutes · 1–480")}${line("wait","Minutes before starting · 0–1,440")}
        ${line("people","Same team · 1–1,000")}<p>Here, a request arrives 15 minutes after opening. It waits 3 minutes, then one of 4 people works on it for 8 minutes.</p>`:"";
      $("next").disabled=!data;
      sheet(data?"Both shifts are ready":"Read the five columns", (data?
        line("First shift",data.early.length+" requests")+line("Second shift",data.later.length+" requests")+
        line("People per shift",data.team)+note(source==="file"?"Format checked. Confirm these are different shifts with the same kind of work.":"These records are fictional. You can switch to your own data later."):"")+key);
      return;
    }
    for(const el of document.querySelectorAll('#controls input[type="number"]')) {
      if(!el.validity.valid) {
        const [name,min,max,,increment=1]=fields[el.id];
        $("hint").textContent=`${name} needs a value from ${min} to ${max} in steps of ${increment}.`;
        $("next").disabled=true;
        if($("experiment")) $("experiment").replaceChildren();
        sheet("Check the highlighted field","<p>Correct it to refresh the results.</p>");
        return;
      }
      x[el.id]=el.valueAsNumber;
    }
    if(step===0||step===2) overview();
    else result(compare(data,x));
  }
  function go(n,focus=true) {
    generation++;
    step=n;
    if(n===6) originalStaff=x.staff;
    $("counter").textContent=`Step ${n+1} of 8`;
    $("lesson").dataset.step=n;
    $("path").innerHTML=steps.map(([name],i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${name}"><span>${i+1}</span>${name}</button>`).join("");
    [...$("path").children].forEach((el,i)=>el.onclick=()=>go(i));
    $("kicker").textContent=n>1?sourceName()+(n>3?" · Simulation":""):"Guided lab";
    $("title").textContent=steps[n][1];
    $("next").textContent=steps[n][2];
    $("back").hidden=n===0;
    $("save-note").textContent="Work stays in this tab. Refreshing clears it.";
    lessons[n]();
    for(const el of document.querySelectorAll('#controls input[type="number"],#clock')) el.oninput=draw;
    draw();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>go(step===7?4:step+1);
  $("back").onclick=()=>go(step-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") reset();
    $("confirm").returnValue="";
  };
  reset();
})();
