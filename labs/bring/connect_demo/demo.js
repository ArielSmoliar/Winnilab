"use strict";
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
let app = "adk", scenario = "lost_reply", policy = "naive", index = 0, pair;
const names = {
  request:"Request", commit:"Booked", fault:"Fault", reply:"Reply", timeout:"Timeout", late_reply:"Late reply"
};
const reasons = {
  normal: "The ferry sends a receipt and the lookup confirms it. Both policies stop after one reservation.",
  before_commit: "The first request never reached the ledger. The lookup finds no booking, so both policies correctly try again.",
  lost_reply: "The ferry booked R-1 before the confirmation disappeared. A lookup found it. The original app still retried and booked R-2.",
  delayed_reply: "The first receipt arrives after the 100 ms deadline. The original app retries despite a successful lookup.",
  stale_read: "The ferry returned a valid receipt. A stale lookup hid the booking, so the original app reserved another seat."
};
function press(attr, value) {
  document.querySelectorAll("[data-"+attr+"]").forEach(b => b.setAttribute("aria-pressed", b.dataset[attr]===value));
}
function make(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function summary(label, report) {
  const card = make("section", null, "card");
  const head = make("div", null, "flex");
  const pass = report.verdict==="pass";
  const tag = report.verdict==="inconclusive" ? "– Inconclusive" : pass ? "✓ Pass" : "× Fail";
  head.append(make("h2", label), make("div", null, "grow"), make("span", tag, "badge "+report.verdict));
  const count = report.ledger.length;
  const bottom = make("div", null, "flex line");
  bottom.append(make("span", "Ferry ledger"), make("div", null, "grow"),
    make("code", report.ledger.map(r=>r.receipt).join("  ·  ") || "Empty"));
  card.append(head, make("div",count+" reservation"+(count===1?"":"s"),"num"),
    make("p","Receipt returned to the app · "+(report.result.receipt || "None")), bottom);
  return card;
}
function render() {
  const attempt = $("attempt").value;
  const delay = scenario==="delayed_reply" ? parseInt($("delay").value,10) : 150;
  pair=data[app][scenario==="normal" ? "normal" : [scenario,attempt,delay].join("/")];
  press("sdk",app);
  press("test",scenario);
  $("settings").hidden = scenario==="normal";
  $("delayControl").hidden = scenario!=="delayed_reply";
  const missed = pair.naive.report.verdict==="inconclusive";
  const failed = pair.naive.report.verdict==="fail";
  $("title").textContent = missed ? "The fault never fired." : failed ? "One request. Two reservations." :
    scenario==="before_commit" ? "This retry was necessary." : "One request. One reservation.";
  $("reason").textContent = missed ? "The app never made a second "+pair.naive.config.fault.operation+" call. Select First attempt to exercise this fault." :
    scenario==="delayed_reply" && delay<=100 ? "The reply arrives within the 100 ms deadline. Change the reply time to 101 ms to see the first duplicate." : reasons[scenario];
  $("pair").replaceChildren(summary("Original",pair.naive.report),summary("Fixed",pair.safe.report));
  const logs = pair[policy].report.events;
  const extra = logs.findIndex(e=>e.kind==="commit" && e.attempt===2);
  index=extra<0 ? logs.length-1 : extra;
  timeline();
}
function timeline(focus=false) {
  const report=pair[policy].report;
  press("policy",policy);
  const trace=$("trace");
  trace.replaceChildren();
  report.events.forEach((event,i)=>{
    const button=make("button",null,"event "+event.kind);
    button.setAttribute("aria-pressed",i===index);
    const label=event.kind==="request" ? event.operation==="reserve" ? event.attempt===2?"Retry":"Reserve" : "Lookup" : names[event.kind];
    const time=event.at_ms+" ms";
    button.setAttribute("aria-label",time+" "+label+", "+event.operation+" "+event.attempt+", "+event.detail);
    button.append(make("span",time,"time"),make("span",null,"dot"),make("em",label));
    button.onclick=()=>{index=i;timeline(true)};
    trace.append(button);
  });
  if(focus) trace.children[index].focus({preventScroll:true});
  const e=report.events[index];
  $("step").textContent=e.at_ms+" ms · "+e.operation+" #"+e.attempt+" · "+names[e.kind];
  $("why").textContent=e.detail+(e.kind==="commit"&&e.attempt===2&&report.ledger.length===2?" · Both seats now belong to the same order.":"");
  $("prev").disabled=index===0;
  $("next").disabled=index===report.events.length-1;
  $("module").textContent=report.agent+" · saved run";
}
document.querySelectorAll("[data-sdk]").forEach(b=>b.onclick=()=>{app=b.dataset.sdk;render()});
document.querySelectorAll("[data-test]").forEach(b=>b.onclick=()=>{scenario=b.dataset.test;$("attempt").value="1";render()});
document.querySelectorAll("[data-policy]").forEach(b=>b.onclick=()=>{policy=b.dataset.policy;render()});
$("prev").onclick=()=>{index--;timeline()};
$("next").onclick=()=>{index++;timeline()};
$("delay").onchange=$("attempt").onchange=render;
function download(filename,obj) {
  const link=make("a",null);
  link.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)+"\n"], {type:"application/json"}));
  link.download=filename;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
$("save").onclick=()=>download("report-"+app+"-"+policy+".json",pair[policy].report);
let trial;
const namePattern=/^[a-zA-Z][a-zA-Z0-9_]{0,127}$/;
function validEntry(value) {
  const parts=value.split(":");
  return parts.length===2 && parts[0].split(".").every(v=>namePattern.test(v)) && namePattern.test(parts[1]);
}
function updateInit(){
  const entry=$("entry").value.trim();
  const valid=validEntry(entry);
  $("initError").textContent=entry&&!valid?"Use module:function, for example desk:run.":"";
  $("entry").setAttribute("aria-invalid",String(Boolean(entry&&!valid)));
  $("copy").disabled=!valid;
  $("copyNote").textContent="";
  const f=pair[policy].config.fault;
  let flags=f?" --fault "+f.kind:"";
  if(f?.attempt>1) flags+=" --attempt "+f.attempt;
  if(f?.kind==="delayed_reply") flags+=" --delay-ms "+f.delay_ms;
  $("initCommands").textContent=valid ?
    "winnilab-connect init "+entry+flags+" &&\nwinnilab-connect preview trial.json" :
    "Enter your Python entry point to generate the commands.";
}
$("entry").oninput=updateInit;
$("copy").onclick=async()=>{
  const code=$("initCommands");
  try{
    await navigator.clipboard.writeText(code.textContent);
    $("copyNote").textContent="Commands copied.";
  }catch{
    const range=document.createRange();
    range.selectNodeContents(code);
    const selection=window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    $("copyNote").textContent="Commands selected. Use your device’s Copy action.";
  }
};
function updateForm(){

  trial=pair[policy].config;
  $("issue").textContent="";
  try {
    if (!$("project").hidden) {
      const values=Object.fromEntries(new FormData($("mapper")));
      const {agent,param,write,read,key,trip,seats,args}=values;
      const name=v=>namePattern.test(v);
      if(!validEntry(agent))
        throw Error("Enter your Python module and function, e.g. ferry.app:run");
      if(![param,write,read].every(name)||write===read||write==="lookup"||read==="reserve")
        throw Error("Use valid parameter and distinct tool names. Keep the built-in route names unchanged.");
      if(!key.trim()||!trip.trim()||!Number.isSafeInteger(+seats)||+seats<1) throw Error("Check your expected order.");
      const kwargs=JSON.parse(args.trim()||"{}");
      if(!kwargs||Array.isArray(kwargs)||typeof kwargs!=="object"||Object.hasOwn(kwargs,param)||!Object.keys(kwargs).every(name))
        throw Error("Use a JSON object with valid argument names and omit the URL parameter.");
      trial={...trial,agent,kwargs,url_param:param,tools:{[write]:"reserve",[read]:"lookup"},expected:{key,trip,seats:+seats}};
    }
  } catch(error){
    trial=null;
    $("issue").textContent=error instanceof SyntaxError ? "Enter valid JSON arguments." : error.message;
  }
  $("download").disabled=!trial;
  $("preview").textContent=trial?JSON.stringify(trial,null,2):"Complete the fields above.";
}
function mode(id){
  const manualEntry=$("mapper").elements.agent;
  if(!$("project").hidden) $("entry").value=manualEntry.value;
  if(!$("automatic").hidden) manualEntry.value=$("entry").value.trim();
  for(const button of ["sample","custom","manual"]) $(button).setAttribute("aria-pressed",button===id);
  $("fileSetup").hidden=id==="custom";
  $("automatic").hidden=id!=="custom";
  $("example").hidden=id!=="sample";
  $("project").hidden=id!=="manual";
  $("dialogTitle").textContent=id==="sample"?"Test your agent · "+(policy==="naive"?"Original":"Fixed"):"Test your agent";
  if(id==="custom") updateInit();
  else updateForm();
}
$("mapper").oninput=updateForm;
for (const id of ["sample","custom","manual"]) $(id).onclick=()=>mode(id);
$("download").onclick=()=>download("trial.json",trial);
$("close").onclick=()=>$("dialog").close();
function modal(title,setup) {
  $("dialogTitle").textContent=title;
  $("config").hidden=!setup;
  $("local").hidden=setup;
  $("dialog").showModal();
  $("dialog").scrollTop=0;
}
$("setup").onclick=()=>{
  $("commands").textContent="git clone https://github.com/ArielSmoliar/Winnilab.git\ncd Winnilab\npython3.13 -m venv .venv\n. .venv/bin/activate\npython -m pip install . './labs/bring["+app+"]'\ncd labs/bring";
  mode("sample");
  modal("Test your agent · "+(policy==="naive"?"Original":"Fixed"),true);
};
$("load").onclick=()=>$("file").click();
$("file").onchange=async()=>{
  const f=$("file").files[0];
  if (!f) return;
  $("file").value="";
  const local=$("local");
  local.replaceChildren();
  try {
    if (f.size>1048576) throw Error();
    const r=JSON.parse(await f.text());
    if(r.format!=="winnilab.connect/1"||!["pass","fail","inconclusive"].includes(r.verdict)
        ||typeof r.agent!=="string"||typeof r.result?.status!=="string"||!Array.isArray(r.ledger)
        ||!Array.isArray(r.events)||!r.events.every(e=>Number.isSafeInteger(e.at_ms)&&typeof e.detail==="string")
        ||!r.ledger.every(l=>typeof l.receipt==="string")) throw Error();
    local.append(make("p","Unverified local observations. This view reads your file without running code or uploading it."),
      summary("Reported result",r),make("p",r.agent),make("pre",r.events.map(e=>e.at_ms+" ms · "+e.operation+" · "+e.detail).join("\n")));
    modal("Local report",false);
  } catch {
    local.replaceChildren(make("p","Select a Winnilab Connect JSON report up to 1 MiB."));
    modal("Could not open report",false);
  }
};
render();
