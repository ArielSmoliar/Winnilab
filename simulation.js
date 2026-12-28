(() => {
  "use strict";
  const $=id=>document.getElementById(id);
  const model=retrySimulation();
  const example=JSON.parse($("example").textContent);
  const ms=n=>n.toLocaleString("en-US",{maximumFractionDigits:6})+" ms";
  const money=cents=>"$"+(cents/100).toLocaleString("en-US",{minimumFractionDigits:cents%100?2:0});
  const esc=s=>s.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const check=(condition,message)=>{if(!condition) throw Error(message)};
  const steps=[
    ["Start","Production trace to executable simulation","Open the example"],
    ["Map","Find the two attempts","Check the evidence"],
    ["Evidence","What actually changed?","Build simulation"],
    ["Replay","Follow the money","Try a fix"],
    ["Strategy","Change the retry","Compare all five"],
    ["Compare","Will the fix hold up?","Save a test"],
    ["Save","Keep a repeatable test","Try another strategy"]
  ];
  const strategies={
    repeat:["Retry as before","Send a fresh request after the timeout. This is our starting point."],
    stop:["Stop and flag it","Send nothing else. A person would need to check what happened."],
    check:["Check once","Look for a receipt just before retrying. Try again only if none is visible."],
    wait:["Wait, then check","Give the first request extra time, then check for a receipt before retrying."],
    key:["Reuse one ID","Give both requests the same tracking number. The service remembers it and ignores repeats for a set time."]
  };
  const status={timeout:"Timed out",ok:"Success",error:"Error",unknown:"No status"};
  const line=(name,value)=>`<div class="line"><span>${name}</span><b>${value}</b></div>`;
  const label=text=>`<div class="eyebrow">${text}</div>`;
  const option=(v,text,current)=>`<option value="${v}" ${v===current?"selected":""}>${text}</option>`;
  const choice=(group,id,title,desc,selected)=>`<label class="choice"><input type="radio" name="${group}" value="${id}" ${id===selected?"checked":""}><span><b>${title}</b><small>${desc}</small></span></label>`;
  const field=(id,title,v,min=1,max=model.limit,step=1)=>`<label>${title}<input id="${id}" type="number" min="${min}" max="${max}" step="${step}" value="${v}" required></label>`;
  const listen=(group,fn)=>document.querySelectorAll(`[name="${group}"]`).forEach(r=>r.onchange=()=>fn(r.value));
  let page=0, version=0, mode="sample", source, spec, evidence, run=0, a=0, b=1, names=false, mapped=false;
  let tagged=0;
  const calls=()=>source.runs[run].calls;
  const amount=(n)=>spec.cents?money(n*spec.cents):n+" "+spec.action+(n===1?"":"s");
  const origin=()=>mode==="sample"?"Fictional example":mode==="saved"?"Saved model":"Your trace";
  function download(name,content,type="application/json") {
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([content],{type}));
    link.download=name;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  function show(intro,controls,preview) {
    $("instructions").innerHTML=`<p>${intro}</p>`;
    $("controls").innerHTML=controls;
    $("preview").innerHTML=preview;
  }
  function clear() {
    version++;
    source=spec=evidence=null;
    tagged=run=a=0;
    b=1;
    names=mapped=false;
    $("hint").textContent="";
    $("next").disabled=false;
  }
  function problem(error) {
    $("hint").textContent=error.name==="Error"?error.message:"Check the file format. Try a fresh export or the example.";
    $("hint").scrollIntoView({block:"nearest"});
  }
  // Keep only the links needed to match the separate service record, in memory.
  function projectSpan(span) {
    const fields=new Map();
    if(!Array.isArray(span.attributes)) return;
    for(const row of span.attributes) {
      if(!["operation_id","attempt","amount_cents","outcome","receipt"].some(k=>row?.key==="winnilab."+k)) continue;
      if(fields.has(row.key)) throw Error("A span repeats a Winnilab attribute. Check the mapping.");
      fields.set(row.key,row.value);
    }
    if(!fields.size) return;
    tagged++;
    const str=k=>fields.get("winnilab."+k)?.stringValue;
    const int=k=>{
      const value=fields.get("winnilab."+k)?.intValue;
      return (typeof value==="string"&&/^\d+$/.test(value))||Number.isSafeInteger(value)?Number(value):NaN;
    };
    return {trace:span.traceId.toLowerCase(),id:span.spanId.toLowerCase(),kind:span.kind,code:span.status?.code,
      op:str("operation_id"),attempt:int("attempt"),cents:int("amount_cents"),outcome:str("outcome"),receipt:str("receipt")};
  }
  function linked() {
    const x=calls()[a]?.link,y=calls()[b]?.link;
    return tagged===2&&x&&y&&x.trace===y.trace&&typeof x.op==="string"&&x.op.trim()&&x.op===y.op&&
      [x,y].every(r=>(r.kind===undefined||r.kind===3)&&Number.isSafeInteger(r.cents)&&r.cents>0&&r.cents<=99999999)&&
      x.attempt===1&&y.attempt===2&&x.outcome==="timeout"&&y.outcome==="success"&&x.cents===y.cents&&
      [undefined,0,2,"STATUS_CODE_UNSET","STATUS_CODE_ERROR"].includes(x.code)&&
      [undefined,0,1,"STATUS_CODE_UNSET","STATUS_CODE_OK"].includes(y.code)&&
      x.receipt===undefined&&typeof y.receipt==="string"&&y.receipt.trim();
  }
  function match(ledger) {
    const x=calls()[a].link,y=calls()[b].link;
    check(linked()&&ledger?.operation_id===x.op&&typeof ledger.trace_id==="string"&&ledger.trace_id.toLowerCase()===x.trace,
      "The trace and operation IDs must match both attempts. Choose the corresponding service file.");
    check(ledger.complete===true&&Array.isArray(ledger.commits)&&[1,2].includes(ledger.commits.length),
      "Use a complete record with one or two credits, including any late ones. Otherwise continue with assumptions.");
    const posts=new Map(), receipts=new Set();
    for(const c of ledger.commits) {
      const id=typeof c?.span_id==="string"&&c.span_id.toLowerCase();
      check([x.id,y.id].includes(id)&&!posts.has(id)&&typeof c.receipt==="string"&&c.receipt.trim()&&!receipts.has(c.receipt)&&
        c.amount_cents===x.cents&&Number.isSafeInteger(c.at_ms)&&c.at_ms>=0&&c.at_ms<=model.limit,
        "Check the span IDs, amounts and times. Each attempt needs its own distinct receipt if it took effect.");
      receipts.add(c.receipt);
      posts.set(id,c);
    }
    const retry=posts.get(y.id);
    check(retry?.receipt===y.receipt&&retry.at_ms>=spec.retry&&retry.at_ms<=spec.reply,
      "The retry needs a matching receipt between its send and reply. Check the clock and the service record.");
    return {first:posts.get(x.id)?.at_ms??null,post:retry.at_ms};
  }

  function load(text) {
    if(mode==="saved") {
      spec=model.validate(JSON.parse(text));
      return;
    }
    tagged=0;
    source=TraceLab.parse(text,projectSpan);
    run=Math.max(0,source.runs.findIndex(r=>r.calls.some(c=>c.status==="timeout")&&r.calls.length>1));
    suggest();
  }
  function suggest() {
    const rows=calls();
    a=Math.max(0,rows.findIndex(c=>c.status==="timeout"));
    const later=c=>c.start>=rows[a].end&&c!==rows[a];
    b=rows.findIndex(c=>later(c)&&c.status==="ok"&&c.name===rows[a].name);
    if(b<0) b=rows.findIndex(c=>later(c)&&c.status==="ok");
    if(b<0) b=Math.min(a+1,rows.length-1);
    names=mode==="sample";
    mapped=mode==="sample";
    spec=evidence=null;
  }
  function readFile(input,before,after) {
    input.onchange=async()=>{
      const file=input.files[0];
      if(!file) return;
      input.value="";
      before();
      const ticket=++version;
      $("next").disabled=true;
      $("hint").textContent="";
      try {
        check(file.size<=TraceLab.maxBytes,"Choose a file up to 10 MB. Remove unrelated runs and payloads.");
        const text=await file.text();
        if(ticket===version) after(text);
      } catch(error) {if(ticket===version) problem(error)}
      finally {if(ticket===version) $("next").disabled=false}
    };
  }
  function start() {
    show("A <b>trace</b> is a recording of an agent at work. Replay a failed request, try different fixes and save a test. Nothing touches a live service.",
      `<fieldset><legend>Choose a starting point</legend>
      ${choice("source","sample","Investigate a $48 refund","First time? Winni has the trace and store records ready.",mode)}
      ${choice("source","local","Use my own trace","Find a request that timed out and succeeded on retry.",mode)}
      ${choice("source","saved","Reopen a simulation","Run a test you saved in this guide.",mode)}</fieldset>
      <div id="importer"></div>`,
      `${label("Your first investigation")}<h2>Did the customer get paid twice?</h2>
      <p>The agent hears “success” on its second try. Follow both requests to the store, compare five ways to recover and save a test you can run again.</p>`);
    $("shop").hidden=mode!=="sample";
    listen("source",value=>{clear();mode=value;start();document.querySelector("[name=source]:checked").focus()});
    if(mode==="sample") {
      $("next").textContent="Open the example";
      return;
    }
    const saved=mode==="saved";
    $("next").textContent=saved?"Run saved tests":"Inspect calls";
    $("importer").innerHTML=`${saved?"":'<p class="rule">Before opening a file, remove secrets and personal details. Keep matching IDs consistent.</p>'}<div id="drop"><label for="file">${saved?"Choose your winnilab-retry.json":"Choose a sanitized file"}</label>
      <input type="file" id="file" accept=".json,.csv,.jsonl,.ndjson"><small>Up to 10 MB · 20,000 calls</small></div>
      ${saved?"":`<details id="pasteBox"><summary>Paste JSON or CSV instead</summary><textarea aria-label="Trace text" id="paste" rows="5" spellcheck="false" autocomplete="off" autocapitalize="off"></textarea></details>`}
      <div id="loaded" role="status">${source||spec?"Loaded locally":""}</div>`;
    $("preview").innerHTML=saved?`${label("Saved simulation")}<h2>Run the same test again</h2><p>Choose the JSON file you downloaded on the last step. We’ll run all four tests again. Choose Back to explore the strategy and timeline. The original trace and receipts stay out of the file.</p>`:
      `${label("Before you open a file")}<h2>Find one request</h2>
      <ol class="loop"><li>In your monitoring tool, open a finished run. Look for two attempts at one change, like sending a message or booking a room.</li>
      <li>Export the full run as JSON. Use OpenTelemetry, LangSmith, Langfuse, Winnilab Studio or a saved <a href="trace.html">trace replay</a>.</li>
      <li>Use an authorized copy. Replace sensitive names and remove prompts, secrets and personal data. Replace IDs consistently across files.</li></ol>
      <details><summary>Only have a spreadsheet?</summary><p>Save one row per call as CSV. Count milliseconds from the same starting point. Use <code>trace_id</code> to separate runs.</p>
      <pre>name,start_ms,end_ms,status
send,0,100,timeout
send,100,110,ok</pre></details>
      <p>For the full refund example, download the <a download href="demos/m13-trace.json">trace</a> and <a download href="demos/m13-ledger.json">service record</a>. Open the trace first.</p>`;
    const reset=()=>{clear();$("loaded").textContent=""};
    readFile($("file"),()=>{reset();if(!saved) $("paste").value=""},text=>{
      load(text);
      $("loaded").textContent=saved?"Simulation ready":source.format+" · "+source.runs.length+" run(s) ready";
    });
    if(!saved) $("paste").oninput=reset;
  }

  const callName=i=>names&&calls()[i].name?esc(calls()[i].name):"Call "+(i+1);
  function mapping() {
    const rows=calls();
    const picker=(id,title,selected)=>`<label>${title}<select id="${id}">${rows.map((r,i)=>
      option(i,`${i+1} · ${callName(i)} · ${status[r.status]}`,selected)).join("")}</select></label>`;
    show("An agent asks a tool to do something. That’s a <b>call</b>. A <b>timeout</b> means the agent stopped waiting for a reply. A second attempt is a <b>retry</b>.",
      `${source.runs.length>1?`<label>Run<select id="run">${source.runs.map((r,i)=>option(i,`Run ${i+1} · ${r.calls.length} calls`,run)).join("")}</select></label>`:""}
      ${picker("original","1. Which call timed out?",a)}
      ${picker("retry","2. Which retry got a success reply?",b)}
      ${mode==="sample"?`<p class="rule">Both calls asked the store to refund the same $48. The customer should receive it once.</p>`:
      `<label class="tick"><input type="checkbox" id="mapped" ${mapped?"checked":""}>I checked that these calls tried the same change twice, with a timeout followed by success.</label>
      <small>Suggestions use timing, names and statuses. Verify missing or generic statuses in your logs. For read-only calls or other patterns, <a href="trace.html">explore timing instead</a>.</small>`}`,
      `${label(source.format+" · "+rows.length+" calls")}<h2>What the agent saw</h2>
      <p>Times run from the first call. There are 1,000 milliseconds (ms) in one second.</p>
      <div id="chain"></div>
      ${mode==="sample"?"":`<button class="secondary" id="names">${names?"Hide":"Show"} call names locally</button>`}
      <small>We’ll use just these two calls and start the clock at the first send.</small>`);
    const draw=()=>{
      $("chain").innerHTML=[a,b].map((i,j)=>{
        const c=rows[i];
        return `<div class="call"><small>${j?"Retry":"Original"} · ${ms(TraceLab.ms(c.start))} – ${ms(TraceLab.ms(c.end))}</small>
          <b>Agent → ${callName(i)}</b> <span class="tag ${c.status==="ok"?"good":"neutral"}">${status[c.status]}</span></div>`;
      }).join("");
    };
    draw();
    if($("run")) $("run").onchange=e=>{run=+e.target.value;suggest();mapping();$("run").focus()};
    if($("names")) $("names").onclick=()=>{names=!names;mapping();$("names").focus()};
    if($("mapped")) $("mapped").onchange=e=>mapped=e.target.checked;
    for(const id of ["original","retry"]) $(id).onchange=()=>{
      a=+$("original").value;b=+$("retry").value;
      spec=evidence=null;
      if($("mapped")) $("mapped").checked=mapped=false;
      $("hint").textContent="";
      draw();
    };
  }
  function build() {
    const x=calls()[a],y=calls()[b];
    check(a!==b&&x.end>x.start&&y.end>y.start&&x.end<=y.start,
      "Select two different calls with positive durations. The retry must start at or after the first timeout.");
    check(x.status!=="ok"&&["ok","unknown"].includes(y.status),
      "Choose a timeout followed by success. If the labels are wrong, correct the export first.");
    check(mapped,"Check both calls in the recording, then confirm they tried the same change.");
    if(spec) return;
    const timeout=TraceLab.ms(x.end-x.start),retry=TraceLab.ms(y.start-x.start),reply=TraceLab.ms(y.end-x.start);
    check(reply<model.limit,"Choose a shorter case to leave room for a late effect within seven days.");
    const cap=n=>Math.min(model.limit,Math.ceil(n));
    spec={format:model.format,timeout,retry,reply,post:reply,first:cap(reply+450),
      action:linked()?"refund":"",cents:linked()?x.link.cents:0,
      deadline:cap(Math.max(1000,reply*2)),lifetime:cap(Math.max(1000,reply*3)),
      wait:500,late:cap(reply+800),policy:"key"};
    if(mode==="sample") evidence=match(example.ledger);
    if(evidence) Object.assign(spec,evidence);
  }

  function evidenceView() {
    const canMatch=linked();
    show("The trace tells us what the agent heard. A separate <b>service record</b> lists what the tool actually did. Agree on what should happen before you run the test.",
      `${canMatch?`<div class="rule">Goal · Refund <b>${money(spec.cents)} once</b>, with a reply by the deadline.</div>`:
      `<label>What should happen once?<select id="action" required><option value="" disabled ${!spec.action?"selected":""}>Choose the intended change</option>${model.actions.map((k,i)=>option(k,["Issue a refund","Place an order","Make a booking","Send a message"][i],spec.action)).join("")}</select></label>
      ${spec.action==="refund"?field("price","Refund in US dollars",spec.cents/100,0.01,999999.99,0.01):""}`}
      ${canMatch&&mode==="local"?`<div id="drop"><label for="ledger">Optional · Match a separate refund record</label><input id="ledger" type="file" accept=".json">
      <small>Use a complete ledger including late credits, with times measured from the first send.</small></div>`:""}
      ${evidence?"":`<label>Model the first request<select id="fate">${option("post","It took effect despite the timeout",spec.first===null?"":"post")}${option("lost","It never took effect",spec.first===null?"lost":"")}</select></label>
      ${spec.first===null?"":field("first","Time it took effect, from first send (ms)",spec.first,0,model.limit,0.000001)}`}
      ${field("deadline","Deadline for confirmation (ms)",spec.deadline)}
      <small>Count from the first send. The test fails if the change happens twice, never happens or isn’t confirmed in time.</small>`,
      `${label(calls()[a].status==="timeout"&&calls()[b].status==="ok"?"Recorded calls":"Recorded times · outcomes you confirmed")}<h2>What we know</h2>
      ${line("Timeout",ms(spec.timeout))}${line("Retry succeeded",ms(spec.reply))}
      ${evidence?`<div class="receipt">${label(mode==="sample"?"Matched · fictional store":"Matched · supplied record")}
      ${line("Original",spec.first===null?"No credit":ms(spec.first))}${line("Retry",ms(spec.post))}
      ${line("Store total",amount(spec.first===null?1:2))}</div>
      <p>${mode==="sample"?"The retry paid $48 first. The original request was still running and paid another $48 later.":"We matched the operation, trace and attempt IDs, amounts and retry receipt. The file declares full coverage. Check its accuracy with the service owner."}</p>`:
      `<div class="rule"><b>Service outcome unknown</b><br>We’ll assume the retry took effect at its reply. You choose what happened to the first request. Later we’ll test both a lost request and a delayed one.</div>
      <details><summary>How can I verify a refund?</summary><p>Export a separate, complete list of credits from the service. Use the <a href="https://github.com/ArielSmoliar/Winnilab/blob/main/labs/evidence/INCIDENT.md">two-attempt mapping</a> to label your OpenTelemetry trace and ledger. Open that trace to enable receipt matching.</p></details>`}`);
    if($("action")) $("action").onchange=e=>{
      spec.action=e.target.value;
      spec.cents=spec.action==="refund"?4800:0;
      evidenceView();$("action").focus();
    };
    if($("fate")) $("fate").onchange=e=>{
      spec.first=e.target.value==="lost"?null:Math.min(model.limit,Math.ceil(spec.reply+450));
      evidenceView();$("fate").focus();
    };
    if($("ledger")) readFile($("ledger"),()=>{
      evidence=null;
      spec.first=null;spec.post=spec.reply;
      evidenceView();
    },text=>{
      evidence=match(JSON.parse(text));
      Object.assign(spec,evidence);
      evidenceView();
    });
    for(const key of ["deadline","price","first"]) if($(key)) $(key).oninput=e=>{
      if(e.target.validity.valid) {
        const n=e.target.valueAsNumber;
        if(key==="price") spec.cents=Math.round(100*n);
        else spec[key]=n;
      }
    };
  }

  function timeline(result,index) {
    return `<ol class="events">${result.events.map((e,i)=>`<li class="${e.kind}" ${i===index?'aria-current="step"':""} ${i>index?"hidden":""}>
      <time>${ms(e.at)}</time><span>${e.text}</span></li>`).join("")}</ol>`;
  }
  function resultCard(r) {
    return `<div class="receipt"><div class="line"><b>${amount(r.count)}</b>
      <span class="tag ${r.pass?"good":"bad"}">${r.reason}</span></div>
      ${line("Confirmed",r.confirmed===null?"Never":ms(r.confirmed))}</div>`;
  }
  function replay() {
    const result=model.run(spec,"repeat"), end=result.events.length-1;
    $("title").textContent=spec.cents?"Follow the money":"Follow both requests";
    const note=mode==="saved"?"Rebuilt from saved settings. No source records are attached.":evidence?
      "The service times come from the matched record.":"The service times are assumptions. The call times come from your trace.";
    show("The clock starts at the first send. Use <b>Next event</b> to follow the original retry strategy. Watch the service total even after the agent gets a reply.",
      `<div class="deck"><div id="event" aria-live="polite"></div><div id="running"></div>
      <input type="range" min="0" max="${end}" value="0" id="cursor" aria-label="Simulation event">
      <div class="nav"><button id="prev">Previous</button><button id="forward">Next event</button><button id="end">See end</button></div></div>
      <p>${note}</p><p id="meaning" class="rule" aria-live="polite"></p>`,
      `${label("Simulation · original strategy")}<h2>One ${spec.action} requested</h2>
      <div id="balance" class="receipt"></div><div id="history"></div>`);
    const draw=i=>{
      const e=result.events[i];
      $("cursor").value=i;
      $("next").textContent=i===end?"Try a fix":"Finish replay";
      $("event").innerHTML=`Event ${i+1} of ${end+1}<strong>${ms(e.at)}</strong>${e.text}`;
      $("running").textContent="Service total · "+amount(e.count);
      $("prev").disabled=i===0;
      $("forward").disabled=$("end").disabled=i===end;
      $("history").innerHTML=timeline(result,i);
      $("balance").innerHTML=line("Service total",amount(e.count))+line("Agent confirmation",e.confirmed===null?"Waiting":ms(e.confirmed));
      $("meaning").textContent=i===end?(result.count>1?"The agent saw one success, but the service recorded "+amount(2)+" in this replay. Now try preventing the duplicate.":result.pass?"This case passed. Would a delayed first request change that?":"One change took effect, but confirmation missed the deadline."):"A timeout can leave the first request running at the service.";
    };
    $("prev").onclick=()=>draw(+$("cursor").value-1);
    $("forward").onclick=()=>draw(+$("cursor").value+1);
    $("end").onclick=()=>draw(end);
    $("cursor").oninput=e=>draw(+e.target.value);
    draw(0);
  }

  function strategy() {
    show("Pick a rule for the agent to follow after a timeout. First try <b>Reuse one ID</b>. Then try checking once. Can the agent spot a request still in flight?",
      `<fieldset><legend>Recovery strategy</legend>${model.policies.map(k=>choice("strategy",k,...strategies[k],spec.policy)).join("")}</fieldset>
      <div id="settings"></div>`,
      `${label("Simulation · your case")}<div id="trial" aria-live="polite"></div>
      <details><summary>How does the service behave?</summary><p>The retry takes the same time as before. A check instantly sees any completed change, including one at the exact check time. It can miss a change still in progress.</p>
      <p>A shared ID, also called an <b>idempotency key</b>, works only if the service supports it. The first completed change starts the protection period. At expiry, another request can take effect. A blocked retry returns the original success.</p></details>`);
    function draw() {
      const r=model.run(spec);
      $("trial").innerHTML=`<h2>${strategies[spec.policy][0]}</h2>${resultCard(r)}${timeline(r,r.events.length-1)}`;
    }
    function settings() {
      const key=spec.policy==="key"?"lifetime":spec.policy==="wait"?"wait":null;
      $("settings").innerHTML=key?field(key,key==="wait"?"Extra wait before checking (ms)":"How long the service remembers an ID (ms)",spec[key]):"";
      if(key) $(key).oninput=e=>{
        if(!e.target.validity.valid) {$("trial").textContent="Enter a positive whole number of milliseconds.";return}
        spec[key]=e.target.valueAsNumber;
        draw();
      };
      draw();
    }
    listen("strategy",k=>{spec.policy=k;settings()});
    settings();
  }

  function compare() {
    show("What if the first request was lost, finished just as the agent timed out, or took even longer? Pick a strategy below to compare those tests with your case.",
      `<div class="pair">${field("late","Long delay from send (ms)",spec.late,Math.floor(spec.reply)+1)}
      ${field("deadline","Deadline (ms)",spec.deadline)}</div>
      <small>The long delay sets when the first request takes effect.${spec.post+spec.lifetime<=model.limit&&spec.post+spec.lifetime>spec.reply?" Try "+ms(Math.ceil(spec.post+spec.lifetime))+" to see what happens when the shared ID expires.":""}</small>
      <div id="scores"></div><p class="rule">A pass means exactly one ${spec.action} and a confirmation by the deadline. Each row uses the same cases, even if two happen to match.</p>`,
      `${label("Simulated outcomes")}<div id="cases" aria-live="polite"></div>`);
    function draw() {
      const results=model.policies.map(k=>model.suite(spec,k));
      $("scores").innerHTML=`<table><thead><tr><th>Strategy</th><th>Your case</th><th>Passed</th></tr></thead><tbody>${results.map((rs,i)=>{
        const k=model.policies[i];
        return `<tr><th><button data-strategy="${k}" aria-pressed="${k===spec.policy}">${strategies[k][0]}</button></th><td><span class="tag ${rs[0].pass?"good":"bad"}">${rs[0].reason}</span></td><td>${rs.filter(r=>r.pass).length}/4</td></tr>`;
      }).join("")}</tbody></table>`;
      document.querySelectorAll("[data-strategy]").forEach(el=>el.onclick=()=>{
        spec.policy=el.dataset.strategy;
        draw();
        document.querySelector(`[data-strategy="${spec.policy}"]`).focus({preventScroll:true});
      });
      const suite=results[model.policies.indexOf(spec.policy)];
      const fail=suite.find(r=>!r.pass);
      const explain=spec.policy==="key"?`The service remembers an ID for ${ms(spec.lifetime)}. A repeat at or after expiry can go through. Try a longer protection period.`:
        spec.policy==="stop"?"Stopping avoids a second write but leaves the agent without confirmation.":
        spec.policy==="wait"?`The agent waits ${ms(spec.wait)}. Waiting can miss the deadline or still be too short to see a late change.`:
        spec.policy==="check"?"A check sees only completed changes. The first request can still arrive later.":"A new request can repeat a change that’s still in progress.";
      $("cases").innerHTML=`<h2>${strategies[spec.policy][0]}</h2>
        <p>${fail?.reason==="Late reply"?"Confirmation came after the deadline. Open the case below to check when the agent heard back.":fail?explain:"All four passed. Try a longer delay or a tighter deadline to find the limit."}</p>
        <small>Expand a case to replay its events.</small>
        ${suite.map(r=>`<details><summary><span>${r.label}</span><span class="tag ${r.pass?"good":"bad"}">${r.reason}</span></summary>
        <small>First effect · ${r.first===null?"Never":ms(r.first)}</small>${resultCard(r)}${timeline(r,r.events.length-1)}</details>`).join("")}`;
    }
    for(const k of ["late","deadline"]) $(k).oninput=()=>{
      if(document.querySelector("#controls input:invalid")) {
        $("scores").textContent="";
        $("cases").textContent="Use whole milliseconds. The long delay must exceed "+ms(spec.reply)+" and the deadline must be positive.";
        return;
      }
      for(const key of ["late","deadline"]) spec[key]=$(key).valueAsNumber;
      draw();
    };
    draw();
  }

  function save() {
    const suite=model.suite(spec);
    const passed=suite.filter(r=>r.pass).length;
    show("A <b>regression test</b> repeats the same checks after a change. Save your settings now so you can spot a mistake if it comes back.",
      `<button id="save" class="primary">Download simulation</button>
      <ol class="loop"><li>Keep <code>winnilab-retry.json</code> in a private folder.</li>
      <li>Next time, choose <b>Reopen a simulation</b> on the first screen. Select that file and run the comparison again.</li>
      <li>Change one setting and repeat. Check any fix with your actual service in a test environment before release.</li></ol>
      <small>Includes relative times, action, amount and rules. Review before sharing. Source names, IDs, receipts and payloads are omitted.</small>
      <details><summary>Optional · Run an automated test</summary>
      <p>If you use Node.js, save this file beside your simulation.</p>
      <button id="script" class="secondary">Download check-retry.cjs</button>
      <p>Open a terminal in that folder and run this command.</p><pre>node check-retry.cjs</pre>
      <p>The script runs the saved model offline. Exit code 0 means all four passed. Code 1 means a check failed. To test updated settings, supply the new file name.</p>
      <pre>node check-retry.cjs winnilab-retry.json</pre>
      </details>`,
      `${label("Selected strategy · "+origin())}<h2>${strategies[spec.policy][0]}</h2>
      <div class="receipt">${line("Tests passed",passed+" of 4")}${line("Goal",amount(1)+" once")}${line("Deadline",ms(spec.deadline))}</div>
      ${suite.map(r=>line(r.label,`<span class="tag ${r.pass?"good":"bad"}">${r.reason}</span>`)).join("")}
      <p>${passed===4?"This strategy passed these assumptions.":"A failing case is useful. Save it, then go back and try a fix."} The test runs the model only. It can’t verify changes to your live agent.</p>
      <p><a href="real-agent.html">Test your own Python agent next →</a></p>`);
    $("save").onclick=()=>download("winnilab-retry.json",JSON.stringify(model.validate(spec),null,2));
    $("script").onclick=()=>download("check-retry.cjs",regressionFile(spec),"text/javascript");
  }

  function go(n,focus=true) {
    version++;
    page=n;
    $("lesson").dataset.step=n;
    $("shop").hidden=true;
    $("counter").textContent=`Step ${n+1} of ${steps.length}`;
    $("path").innerHTML=steps.map(([name],i)=>`<button ${i>=n||mode==="saved"&&i>0&&i<3?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${name}"><span>${i+1}</span>${name}</button>`).join("");
    Array.from($("path").children).forEach((btn,i)=>btn.onclick=()=>go(i));
    $("kicker").textContent=n?origin()+" · "+steps[n][0]:"Guided lab";
    $("title").textContent=steps[n][1];
    $("hint").textContent="";
    $("back").hidden=n===0;
    $("next").disabled=false;
    $("next").textContent=steps[n][2];
    $("save-note").textContent="Runs in this tab. No uploads or live tool calls.";
    [start,mapping,evidenceView,replay,strategy,compare,save][n]();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>{
    $("hint").textContent="";
    const invalid=document.querySelector("#controls :invalid");
    if(invalid) {invalid.reportValidity();return}
    try {
      if(page===0) {
        if(mode==="saved") {
          check(spec,"Choose a saved simulation first.");
          go(5);return;
        }
        if(!source) load(mode==="sample"?JSON.stringify(example.trace):$("paste").value);
      }
      if(page===1) build();
      if(page===3&&!$("end").disabled) {
        $("end").click();
        $("meaning").scrollIntoView({block:"center"});
        return;
      }
      if(page>=2) spec=model.validate(spec);
      go(page===6?4:page+1);
    } catch(error) {problem(error)}
  };
  $("back").onclick=()=>go(page===3&&mode==="saved"?0:page-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {clear();mode="sample";go(0)}
    $("confirm").returnValue="";
  };
  go(0,false);
})();
