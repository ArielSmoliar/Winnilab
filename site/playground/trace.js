(() => {
  "use strict";
  const {parse,measure,simulate,report,ms,units}=TraceLab;
  const $=id=>document.getElementById(id);
  const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const num=n=>n.toLocaleString("en-US",{maximumFractionDigits:6});
  const time=t=>num(ms(t))+" ms";
  const steps=[
    ["Start","Production trace import","Open example"],
    ["Import","Get your trace ready","Check my trace"],
    ["Check","Check the recording","Replay calls"],
    ["Replay","Follow the run","Try a change"],
    ["Experiment","Change one call","Run simulation"],
    ["Compare","Compare the timing","Try another change"]
  ];
  let page=0, own=false, source=null, run=0, names=false, experiment=null, cursor=0, events=[], token=0;
  const selected=()=>source.runs[run];
  const calls=()=>selected().calls;
  const callName=i=>names&&calls()[i].name?esc(calls()[i].name):"Call "+(i+1);
  const status={ok:"Success",timeout:"Timed out",error:"Error",unknown:"No status"};
  const bad=r=>r.status==="timeout"||r.status==="error";
  const duration=r=>r.end-r.start;
  const field=(id,label,value,min,max,step=1)=>`<label>${label}<input type="number" id="${id}" value="${value}" required min="${min}" max="${max}" step="${step}"></label>`;
  const indexField=(id,label,n,max)=>field(id,label,n,1,max);
  const line=(label,value)=>`<div class="line"><span>${label}</span><b>${value}</b></div>`;
  const badge=r=>`<span class="tag ${bad(r)?"bad":r.status==="ok"?"good":"neutral"}">${status[r.status]}</span>`;
  function download(filename,text,type) {
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([text],{type}));
    a.download=filename;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  function show(intro,controls,preview) {
    $("instructions").innerHTML=`<p>${intro}</p>`;
    $("controls").innerHTML=controls;
    $("preview").innerHTML=preview;
  }
  function start() {
    show("A <b>trace</b> is a recording of what an agent did and when. You’ll follow one request, find a delay and test whether a faster call would help.",
      `<fieldset><legend>Where would you like to start?</legend>
      <label class="choice"><input type="radio" name="source" value="sample" ${!own?"checked":""}><span><b>Try the example</b><small>First time? Follow a support agent through a timeout and a retry.</small></span></label>
      <label class="choice"><input type="radio" name="source" value="local" ${own?"checked":""}><span><b>Bring my own trace</b><small>Use a local file or paste a recording. We’ll show you what to export.</small></span></label></fieldset>`,
      `<div class="eyebrow">What you’ll learn</div><h2>Where did the time go?</h2>
      <p>Spot work that happened at the same time. Then change one duration and compare the result with the recording.</p>
      <div class="mini"><span>Import</span>→<span>Replay</span>→<span>Compare</span></div>`);
    const label=()=>$("next").textContent=own?"Prepare my trace":"Open example";
    label();
    document.querySelectorAll("[name=source]").forEach(el=>el.onchange=()=>{
      own=el.value==="local";
      source=experiment=null;events=[];names=false;
      label();
    });
  }
  function ready() {
    const template=`<button class="secondary" id="template">Download CSV example</button>`;
    if(!own) {
      show("A customer asks about a return. The agent checks the order and the return policy. One call takes too long, so the agent tries again.",
        `<div class="rule"><b>What’s a call?</b><br>One piece of work, like looking up an order. Tracing tools also call it a <b>span</b>. Each row records when it started and ended.</div>
        <p>The sample is ready. Continue to check it, or download a copy to see the file format.</p>${template}`,
        `<div class="eyebrow">Fictional support request</div><h2>Five recorded calls</h2><p>Times are in milliseconds (ms). There are 1,000 ms in a second.</p>
        <table><thead><tr><th>Call</th><th>Start</th><th>End</th></tr></thead><tbody>
        ${TraceLab.sample.map(r=>`<tr><th>${r.name}<br>${badge(r)}</th><td>${r.start_ms}</td><td>${r.end_ms}</td></tr>`).join("")}</tbody></table>`);
      if(!source) load(JSON.stringify(TraceLab.sample));
    } else {
      show("Choose a finished request from your agent’s monitoring tool. Export its calls with their start and end times. If you have no recording, use the example file.",
        `<p class="rule">Use a copy you’re allowed to inspect. Remove secrets, prompts, customer details and identifying names first. Keep linked IDs consistent when replacing them.</p>
        <div id="drop"><label for="file">Choose or drop a trace file</label><input type="file" id="file" accept=".json,.jsonl,.csv,.ndjson,application/json,text/csv">
        <small>Up to 10 MB and 20,000 rows</small></div>
        <details id="pasteBox"><summary>Paste JSON or CSV instead</summary>
        <label for="paste">Trace text</label><textarea id="paste" rows="6" spellcheck="false" autocomplete="off" autocorrect="off" autocapitalize="off" placeholder="name,start_ms,end_ms,status"></textarea></details>
        <div id="loaded" role="status"></div>`,
        `<div class="eyebrow">Choose a format</div><h2>How to get a file</h2>
        <p><b>Using a monitoring tool?</b> Open its list of traces or runs. Pick the request you want to investigate. Export the full run as JSON, including the calls inside it.</p>
        <p>Winni reads OpenTelemetry JSON, LangSmith runs, Langfuse observations, Winnilab Studio traces and saved replay files.</p>
        <details><summary>Which fields does Winni read?</summary>
        <p>OpenTelemetry needs resourceSpans → scopeSpans → spans, trace and span IDs, and start and end times in quoted Unix nanoseconds.</p>
        <p>LangSmith uses runs with id, trace_id, start_time and end_time. Langfuse uses observations with id, traceId, startTime and endTime. Use complete timestamps with a time zone.</p>
        <p>Include parent links to identify groups. Studio reads each operation’s attempts as a separate run.</p></details>
        <details><summary>No export? Record a first run with Python</summary>
        <p>Optional practice for Python 3.9 or newer. No extra packages or account needed.</p>
        <ol><li><button id="recorder" class="secondary">Download record_trace.py</button><br>Save it in a private folder.</li>
        <li>Open a terminal in that folder. Run <code>python3 record_trace.py</code> or <code>py record_trace.py</code> on Windows.</li>
        <li>The example checks fictional orders on your computer. It prints the location of a new JSON file. Choose that file in this guide.</li></ol>
        <p>For a test of your own Python agent, keep the recorder next to your test script. Wrap each individual call separately. The example below uses <code>lookup()</code> to stand for a function you already have.</p>
        <pre>from record_trace import Trace
trace = Trace()
try:
    with trace.call():
        answer = lookup()
finally:
    print(trace.save())</pre>
        <small>The recorder saves call numbers, times and statuses. Your own code still runs normally. Use a test environment and inspect the file first.</small></details>
        <p><b>Only have a log?</b> Copy one row per completed call into the example spreadsheet. Replace every sample row and save it as CSV.</p>
        ${template}
        <p>Use <code>name</code>, <code>start_ms</code> and <code>end_ms</code>. Count milliseconds from the same starting point. Optional fields are <code>status</code> (ok, error or timeout) and <code>trace_id</code> to separate runs.</p>
        <small>These same fields work in a JSON array or one JSON object per line. No recordings yet? Go back and choose the example.</small>`);
      $("recorder").onclick=()=>download("record_trace.py",atob($("lesson").dataset.recorder),"text/plain");
      const clear=()=>{source=experiment=null;events=[];names=false;$("loaded").textContent="";$("hint").textContent=""};
      const file=async f=>{
        if(!f) return;
        const ticket=++token;
        clear();
        $("paste").value="";
        $("file").value="";
        if(f.size>TraceLab.maxBytes) {
          $("hint").textContent="That file exceeds 10 MB. Export fewer runs or remove payloads.";
          return;
        }
        $("loaded").textContent="Reading locally…";
        $("next").disabled=true;
        try {
          const text=await f.text();
          if(ticket!==token) return;
          load(text);
          loaded();
        } catch(e) {
          if(ticket!==token) return;
          clear();
          $("hint").textContent=e.name==="Error"?e.message:"Couldn’t read this file. Try a plain text JSON or CSV export.";
        } finally {if(ticket===token) $("next").disabled=false}
      };
      $("file").onchange=e=>file(e.target.files[0]);
      $("drop").ondragover=e=>{e.preventDefault();e.dataTransfer.dropEffect="copy"};
      $("drop").ondrop=e=>{e.preventDefault();file(e.dataTransfer.files[0])};
      $("paste").oninput=()=>{token++;$("next").disabled=false;clear()};
      if(source) loaded();
    }
    $("template").onclick=()=>download("winnilab-example.csv",TraceLab.template,"text/csv");
  }
  function loaded() {
    $("loaded").textContent=source.format+" ready · "+num(source.runs.length)+(source.runs.length===1?" run":" runs");
  }
  function load(text) {
    source=parse(text);
    run=0;
    names=!own;
    resetRun();
  }
  function resetRun() {
    const rows=calls(), m=measure(rows);
    experiment=source.saved?{...source.saved}:{
      index:m.longest,duration:duration(rows[m.longest])>1?Math.floor(duration(rows[m.longest])/2):units,
      target:own?Math.max(1,m.elapsed):900*units,mode:"follow"
    };
    cursor=0;
    events=rows.flatMap((r,i)=>[{index:i,t:r.start,finish:false},{index:i,t:r.end,finish:true}]).sort((a,b)=>a.t-b.t);
  }
  function review() {
    const size=source.runs.length;
    show("Check that you have the right request. We set the first call to zero. A bar shows how long a call lasted. Bars that overlap happened at the same time.",
      `<div class="eyebrow">${own?source.format:"Practice trace"} · ${num(size)} ${size===1?"run":"runs"}</div>
      ${size>1?indexField("run","Run number (1 to "+num(size)+")",run+1,size):""}
      ${own&&!source.saved?`<label class="choice"><input id="reveal" type="checkbox" ${names?"checked":""}><span><b>Show call names on this device</b><small>Names can be sensitive. Reports always use numbers.</small></span></label>`:""}
      <div id="facts"></div>`,"");
    function update() {
      const r=selected(), m=measure(r.calls);
      $("facts").innerHTML=`${line("Calls to replay",num(r.calls.length))}${line("Recorded window",time(r.total))}
        ${line("First to last call",time(m.elapsed))}${line("Errors or timeouts",num(m.errors))}
        ${m.unknown?line("No recognized status",num(m.unknown)):""}
        <p class="rule">${r.parents?`We left out ${num(r.parents)} parent ${r.parents===1?"span":"spans"} that group other calls. `:""}The simulation measures from the first call’s start to the last call’s end, including gaps.</p>
        ${r.missing?`<p>${num(r.missing)} missing parent links. This may be part of a longer run. Check your export.</p>`:""}
        ${source.saved?"<p>Restored the original timing and experiment settings. Results will be calculated again.</p>":""}`;
      $("preview").innerHTML=`<h2>Recorded calls</h2><div id="chart"></div>`;
      chart(0);
    }
    if($("run")) $("run").onchange=e=>{
      if(e.target.reportValidity()) {run=e.target.valueAsNumber-1;resetRun();update()}
    };
    if($("reveal")) $("reveal").onchange=e=>{names=e.target.checked;update()};
    update();
  }
  function chart(focus,alt=null,offset=null) {
    const rows=calls(), limit=6;
    const start=offset??Math.floor(focus/limit)*limit, stop=Math.min(start+limit,rows.length);
    const span=Math.max(1,measure(rows).elapsed,alt?.elapsed||0);
    const rail=(r,style)=>`<div class="rail ${style}"><i style="left:${100*r.start/span}%;width:${100*duration(r)/span}%"></i></div>`;
    $("chart").innerHTML=`<div class="axis"><span>0 ms</span><span>${time(span===1&&measure(rows).elapsed===0&&!alt?0:span)}</span></div>`+
      rows.slice(start,stop).map((r,k)=>{
        const i=start+k, revised=alt?.calls[i];
        return `<div class="bar ${page!==2&&i===focus?"chosen":""}">
          <div class="bar-label"><b>${names?`${i+1} · `:""}${callName(i)}</b>${badge(r)}</div>
          ${rail(r,"recorded")}${revised?rail(revised,"changed"):""}
          <small>${num(ms(r.start))}–${time(r.end)}${revised?` → ${num(ms(revised.start))}–${time(revised.end)}`:` · ${time(duration(r))} long`}</small></div>`;
      }).join("")+ (rows.length>limit?`<div class="nav"><button id="earlier" ${start===0?"disabled":""}>Earlier</button><small>${num(start+1)}–${num(stop)} / ${num(rows.length)}</small><button id="later" ${stop===rows.length?"disabled":""}>Later</button></div>`:"");
    if($("earlier")) {
      $("earlier").onclick=()=>chart(focus,alt,start-limit);
      $("later").onclick=()=>chart(focus,alt,stop);
    }
  }

  function replay() {
    const rows=calls(), m=measure(rows);
    show("Use the arrows to step through each start and finish. The clock is recorded time. No tools run again.",
      `<div class="deck"><div class="nav"><button id="prev" aria-label="Previous event">←</button><b id="position"></b><button id="forward" aria-label="Next event">→</button></div>
        <input type="range" min="0" max="${events.length-1}" aria-label="Recorded event" id="cursor">
        <div id="event" aria-live="polite"></div></div>
        <div class="buttons"><button id="slow">Longest call</button>${m.errors?'<button id="failure">First error or timeout</button>':""}</div>
        <div class="rule">${own?`The longest call took ${time(duration(rows[m.longest]))}. Look for other calls that ran alongside it. Changing one may leave the finish time unchanged.`:"The order lookup timed out after 500 ms. The agent waited another 100 ms, then tried again. Meanwhile, the policy check had already finished."}</div>
        <small>A timeout only tells you the caller stopped waiting. Check the service’s own records to learn whether an action took effect.</small>`,
      `<h2>Recorded timeline</h2><div id="chart"></div>`);
    function move(n) {
      cursor=n;
      const e=events[n], r=rows[e.index];
      $("position").textContent=`Event ${num(n+1)} of ${num(events.length)}`;
      $("cursor").value=n;
      $("prev").disabled=n===0;
      $("forward").disabled=n===events.length-1;
      $("event").innerHTML=`<strong>${time(e.t)}</strong><div>${callName(e.index)} ${e.finish?`ended after ${time(duration(r))}. ${badge(r)}`:"started."}</div>`;
      chart(e.index);
    }
    $("cursor").oninput=e=>move(e.target.valueAsNumber);
    $("prev").onclick=()=>move(cursor-1);
    $("forward").onclick=()=>move(cursor+1);
    $("slow").onclick=()=>move(events.findIndex(e=>e.index===m.longest&&e.finish));
    if($("failure")) $("failure").onclick=()=>move(events.findIndex(e=>e.finish&&bad(rows[e.index])));
    move(cursor);
  }

  function experimentView() {
    const x=experiment, rows=calls();
    show("Start with the longest call or choose another. Change its duration and decide which later calls would move. Keep the recorded outcomes for this timing test.",
      `${indexField("index","Call number (1 to "+num(rows.length)+")",x.index+1,rows.length)}
      <p id="which"></p>
      <div class="pair">${field("duration","New duration (ms)",ms(x.duration),0,604800000,0.000001)}
      ${field("goal","Time goal (ms)",ms(x.target),0.000001,604800000,0.000001)}</div>
      <small>The goal is the most time you want the whole run to take. One second equals 1,000 ms.</small>
      <fieldset><legend>What depends on this call?</legend>
      <label class="choice"><input type="radio" name="mode" value="follow" ${x.mode==="follow"?"checked":""}><span><b>Move later calls with it</b><small>Shift calls that started at or after its old finish by the same amount. Keep the gaps.</small></span></label>
      <label class="choice"><input type="radio" name="mode" value="fixed" ${x.mode==="fixed"?"checked":""}><span><b>Keep other starts fixed</b><small>Use this if other calls follow their own schedule.</small></span></label></fieldset>`,
      `<h2>Which calls could move?</h2><p>Highlighted below is the call you’re changing. Calls that were already running keep their timing.</p><div id="chart"></div>`);
    function describe() {
      $("which").innerHTML=`<b>${callName(x.index)}</b> · recorded duration ${time(duration(rows[x.index]))}`;
      chart(x.index);
    }
    $("index").onchange=e=>{
      if(!e.target.reportValidity()) return;
      const index=e.target.valueAsNumber-1;
      if(x.index===index) return;
      x.index=index;
      const d=duration(rows[index]);
      x.duration=d>1?Math.floor(d/2):units;
      $("duration").value=ms(x.duration);
      describe();
    };
    for(const id of ["duration","goal"]) $(id).oninput=e=>{
      if(e.target.validity.valid) x[id==="goal"?"target":"duration"]=Math.round(e.target.valueAsNumber*units);
      $("hint").textContent="";
    };
    for(const el of document.querySelectorAll("[name=mode]")) el.onchange=()=>x.mode=el.value;
    describe();
  }

  function compare() {
    const x=experiment, rows=calls(), m=measure(rows), alt=simulate(rows,x);
    const diff=alt.elapsed-m.elapsed, met=t=>t<=x.target?"Met":"Missed";
    const effect=diff===0?"The finish time stayed the same.":`The run finished ${time(Math.abs(diff))} ${diff<0?"earlier":"later"}.`;
    show(`<b>${callName(x.index)}</b> changed from ${time(duration(rows[x.index]))} to ${time(x.duration)}. ${effect}`,
      `<table><thead><tr><th>Measure</th><th>Recorded</th><th>Simulated</th></tr></thead><tbody>
      <tr><th>Elapsed time</th><td>${time(m.elapsed)}</td><td>${time(alt.elapsed)}</td></tr>
      <tr><th>Goal of ${time(x.target)}</th><td>${met(m.elapsed)}</td><td class="${alt.elapsed<=x.target?"good":"bad"}">${met(alt.elapsed)}</td></tr>
      <tr><th>Errors or timeouts</th><td>${m.errors}</td><td>${m.errors}</td></tr></tbody></table>
      <p class="rule">${alt.shifted?`${num(alt.shifted)} later ${alt.shifted===1?"call moved":"calls moved"} with the selected call.`:"All other calls kept their original start times."}
      ${diff===0?"Another call still sets the finish time.":""} The recording can’t tell us which calls depend on one another. Try the other timing rule to see how much that matters.</p>
      <p>${m.errors?"Changing a duration doesn’t fix an error. ":""}Before changing a live agent, repeat the test on several runs and verify the dependencies with your team.</p>
      <button id="save" class="secondary">Save replay file</button>
      <small>Choose “Bring my own trace” to reopen this JSON file. It includes relative timings, statuses and settings. Review it before sharing. Names, source IDs and payloads are left out.</small>
      <p><b>Did a retry change something twice?</b> <a href="simulation.html">Build an executable simulation</a> with a saved replay of a write like a booking or refund, or try the fictional refund.</p>`,
      `<h2>Same calls, two timelines</h2><div class="key"><span>Recorded</span><span>Simulated</span></div><div id="chart"></div>`);
    chart(x.index,alt);
    $("save").onclick=()=>download("winnilab-replay.json",JSON.stringify(report(rows,x),null,2),"application/json");
  }
  function go(n,focus=true) {
    token++;
    page=n;
    $("lesson").dataset.step=n;
    $("shop").hidden=n!==0;
    $("counter").textContent=`Step ${n+1} of ${steps.length}`;
    $("path").innerHTML=steps.map(([name],i)=>`<button ${i>=n?"disabled":""} ${i===n?'aria-current="step"':""} aria-label="${i+1}. ${name}"><span>${i+1}</span>${name}</button>`).join("");
    Array.from($("path").children).forEach((b,i)=>b.onclick=()=>go(i));
    $("kicker").textContent=n?(own?"Production trace import":"Practice run"):"Guided lab";
    $("title").textContent=steps[n][1];
    $("hint").textContent="";
    $("back").hidden=n===0;
    $("next").disabled=false;
    $("next").textContent=steps[n][2];
    $("save-note").textContent="Runs in this tab. No uploads or live tool calls.";
    [start,ready,review,replay,experimentView,compare][n]();
    if(focus) {
      $("title").focus({preventScroll:true});
      document.querySelector(".topline").scrollIntoView();
    }
  }
  $("next").onclick=()=>{
    $("hint").textContent="";
    const invalid=document.querySelector("#controls input:invalid");
    if(invalid) {invalid.reportValidity();return}
    try {
      if(page===1&&own&&!source) load($("paste").value);
      if(page===4) {
        if(experiment.duration===duration(calls()[experiment.index])) throw Error("Use a different duration to compare this call with the recording.");
        simulate(calls(),experiment);
      }
      go(page===5?4:page+1);
    } catch(e) {
      $("hint").textContent=e.name==="Error"?e.message:"Check the trace format. Try the CSV example first.";
      $("hint").scrollIntoView({block:"nearest"});
    }
  };
  $("back").onclick=()=>go(page-1);
  $("restart").onclick=()=>$("confirm").showModal();
  $("confirm").onclose=()=>{
    if($("confirm").returnValue==="yes") {
      own=names=false;
      source=experiment=null;
      run=cursor=0;
      events=[];
      go(0);
    }
    $("confirm").returnValue="";
  };
  go(0,false);
})();
