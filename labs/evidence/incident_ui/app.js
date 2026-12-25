"use strict";
const $ = id => document.getElementById(id);
const {cases, issues, handoff, fixes} = JSON.parse($("payload").textContent);
const icons = {
  open:"M3 6h7l2 3h9v11H3zM3 12h18",
  save:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  both:"M3 4h12v12H3zM9 16v4h12V8h-6",
  one:"M3 3h18v18H3zM7 12l4 4 6-7",
  partial:"M6 3h12v18l-3-2-3 2-3-2-3 2zM10 8h4m-4 4h2",
  missing:"M4 4h4M4 4v4m12-4h4v4m0 8v4h-4M4 16v4h4m0-8h8",
  conflict:"M12 3l10 18H2zM12 10v4m0 3v.1",
  terminal:"M4 5l6 7-6 7m9 0h7",
  shield:"M12 2L3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6"
};
document.querySelectorAll("[data-icon]").forEach(el => {
  el.innerHTML = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[el.dataset.icon]+'"/></svg>';
});
const money = cents => "$" + (cents/100).toLocaleString("en-US", {minimumFractionDigits:cents%100 ? 2 : 0});
const attemptName = n => n===1 ? "Original" : n===2 ? "Retry" : "Unlinked";
const time = t => t+" ms";
const node = (tag, label="", cls="") => {
  const e = document.createElement(tag);
  e.textContent = label;
  e.className = cls;
  return e;
};

// Only the published normalized report schema can cross the file boundary.
// Reject duplicate JSON keys (even with escapes) by counting key tokens.
function parse(text) {
  const r = JSON.parse(text);
  const fields = (obj, keys) => {
    if (!obj || typeof obj!=="object" || Array.isArray(obj) ||
        Object.keys(obj).sort().join(" ")!==keys || keys.split(" ").some(k=>!Object.hasOwn(obj,k))) throw Error();
  };
  const integer = (x, min=0) => Number.isInteger(x) && x>=min && x<=1000000;
  const receipt = x => x===null || (typeof x==="string" && /^R-([1-9]|[12][0-9]|3[0-3])$/.test(x));
  fields(r, "amount_cents attempts commits completeness format issues verdict");
  if (r.format!=="winnilab-incident/1" || !integer(r.amount_cents,1) ||
      !["single","duplicate","inconclusive"].includes(r.verdict) ||
      !["complete","partial","missing"].includes(r.completeness) ||
      !Array.isArray(r.attempts) || r.attempts.length!==2 ||
      !Array.isArray(r.commits) || r.commits.length>32 ||
      (r.completeness==="missing" && r.commits.length!==0) ||
      !Array.isArray(r.issues) || new Set(r.issues).size!==r.issues.length ||
      !r.issues.every(s=>issues.includes(s)) ||
      (r.verdict==="inconclusive") !== !!r.issues.length) throw Error();
  const tokens = text.match(/"(?:[^"\\]|\\.)*"\s*:/g);
  if (tokens.length!==17 + r.commits.length*4) throw Error();
  r.attempts.forEach((a,i)=>{
    fields(a, "attempt end_ms outcome receipt start_ms");
    if (a.attempt!==i+1 || !integer(a.start_ms) || !integer(a.end_ms) ||
        a.end_ms<=a.start_ms || !receipt(a.receipt) ||
        (i===0 ? a.receipt!==null || a.start_ms!==0 || a.outcome!=="timeout" : a.outcome!=="success")) throw Error();
  });
  r.commits.forEach((c,i)=>{
    fields(c,"amount_cents at_ms attempt receipt");
    if (![1,2,null].includes(c.attempt) || !integer(c.amount_cents,1) || !integer(c.at_ms) ||
        !receipt(c.receipt) || c.receipt==="R-33" || (i && c.at_ms<r.commits[i-1].at_ms)) throw Error();
  });
  if (r.verdict!=="inconclusive") {
    const retry = r.attempts[1];
    if (r.completeness!=="complete" || retry.start_ms<r.attempts[0].end_ms ||
        r.commits.length!==(r.verdict==="duplicate"?2:1) ||
        !r.commits.some(c=>c.attempt===2 && c.receipt===retry.receipt) ||
        new Set(r.commits.map(c=>c.attempt)).size!==r.commits.length ||
        r.commits.some((c,i)=>!c.attempt || c.amount_cents!==r.amount_cents || c.receipt!=="R-"+(i+1) ||
          c.at_ms<r.attempts[c.attempt-1].start_ms || (c.attempt===2 && c.at_ms>retry.end_ms))) throw Error();
  }
  return r;
}

let current, key, selected, index;
const total = () => current.commits.reduce((sum,c)=>sum+c.amount_cents,0);
function load(choice, report) {
  current = report;
  key = choice;
  $("error").hidden = true;
  document.querySelectorAll("[data-case]").forEach(b=>b.setAttribute("aria-pressed",b.dataset.case===key));
  $("source").textContent = key ? "Fictional refund  /  OpenTelemetry" : "Imported report · Unverified · Local only";
  $("verdict").className = report.verdict;
  $("verdict").textContent = {single:"Single credit", duplicate:"Duplicate", inconclusive:"Inconclusive"}[report.verdict];
  const amount = money(report.amount_cents);
  $("headline").textContent = {
    duplicate:"One "+amount+" refund. Two credits.",
    single:"One "+amount+" refund. One credit.",
    missing:"The trace alone can’t confirm a credit.",
    partial:"One visible credit. Is there another?",
    conflicting:"The credit amounts disagree."
  }[key] || "Imported refund · "+amount;
  $("story").textContent = {
    duplicate:"The caller saw only R-1. The original request posted after the retry, bringing the total to "+money(total())+".",
    single:"The retry produced the only credit in the complete ledger. The original request timed out.",
    missing:"The caller received a receipt on retry. Check the service records before drawing a conclusion.",
    partial:"The retry matches R-1. A partial ledger leaves the original request unresolved.",
    conflicting:"Two rows reference the attempts, but only one matches the requested amount."
  }[key] || "The file supplies this verdict. Recheck it against the trace and ledger with the CLI.";
  $("issues").replaceChildren(...report.issues.map(s=>node("li",s)));
  $("issues").hidden=!report.issues.length;
  $("fix").hidden=key!=="duplicate";
  $("download").disabled=!key;
  $("download").title=key?"Download the sanitized demo report":"Re-export disabled for unverified imports";
  $("completeness").textContent = {missing:"Unavailable",partial:"Partial",complete:"Complete"}[report.completeness];
  ledger();
  timeline();
  select(1);
}
function ledger(){
  const box = $("ledger");
  box.replaceChildren();
  if (!current.commits.length) {
    box.append(node("p","No credit records to inspect. A timeout does not tell us whether money moved.","empty"));
    return;
  }
  const row = (tag, values, cls="")=>{
    const el = node(tag,"","entry "+cls);
    el.append(...values.map(x=>node("span",x)));
    box.append(el);
    return el;
  };
  row("div",["Receipt","Attempt","Posted","Amount"],"fields");
  current.commits.forEach((c,i)=>{
    const b = row("button",[c.receipt||"Unknown",attemptName(c.attempt),time(c.at_ms),money(c.amount_cents)]);
    b.dataset.commit=i;
    b.onclick=()=>select(c.attempt,i);
  });
  const sum = node("div", "", "total");
  sum.append(node("span",current.verdict==="inconclusive"?"Visible rows only":"Total credited"),node("b",money(total())));
  box.append(sum);
}
function timeline(){
  const {attempts, commits} = current;
  const end = Math.max(...attempts.map(a=>a.end_ms),...commits.map(c=>c.at_ms));
  const max = key ? 600 : Math.ceil(end/4)*4;
  const px = $("plot").clientWidth;
  const pos = t=>100*t/max+"%";
  const grid = $("grid"), marks = $("marks"), lines = $("lines");
  grid.replaceChildren();
  marks.replaceChildren();
  lines.replaceChildren();
  const steps = px<340 ? 2 : 4;
  for(let i=0;i<=steps;i++){
    const tick=node("div","","tick");
    tick.style.left=(100*i/steps)+"%";
    tick.append(node("span",i===steps ? time(max) : max*i/steps));
    grid.append(tick);
  }
  for (const y of [58,110,172]){
    const track=node("div","","track");
    track.style.top=y+"px";
    grid.append(track);
  }
  attempts.forEach((a,i)=>{
    const b=node("button","","span");
    b.dataset.attempt=a.attempt;
    const outcome=(i?"Success":"Timeout")+" · "+time(a.end_ms);
    b.setAttribute("aria-label",outcome+" · "+attemptName(a.attempt)+" from "+time(a.start_ms));
    b.style.cssText="left:"+pos(a.start_ms)+";width:"+pos(a.end_ms-a.start_ms)+";top:"+(i?98:46)+"px";
    const right = px*(1-a.end_ms/max);
    const inside = px*(a.end_ms-a.start_ms)/max>125 && right<130;
    if (right>130 || inside) b.append(node("i",outcome,inside?"inside":""));
    b.onclick=()=>select(a.attempt);
    marks.append(b);
  });
  commits.forEach((c,i)=>{
    const x = c.at_ms*1000/max;
    if (c.attempt) {
      const a = attempts[c.attempt-1], x0 = a.end_ms*1000/max, y = c.attempt===1?58:110;
      const path = document.createElementNS("http://www.w3.org/2000/svg","path");
      path.setAttribute("d","M"+x0+" "+y+" C"+x0+" 145 "+x+" 88 "+x+" 172");
      path.setAttribute("vector-effect","non-scaling-stroke");
      path.setAttribute("fill","none");
      path.setAttribute("stroke-dasharray","4 3");
      path.dataset.line=i;
      lines.append(path);
    }
    const b=node("button","","marker");
    b.style.left=pos(c.at_ms);
    b.dataset.post=i;
    b.onclick=()=>select(c.attempt,i);
    b.setAttribute("aria-label","Inspect "+(c.receipt||"unknown receipt")+" at "+time(c.at_ms));
    b.append(node("strong"));
    if (c.receipt && (key || (x>100 && x<900 && !commits.some((d,j)=>j!==i && Math.abs(c.at_ms-d.at_ms)/max*px<60)))) b.append(node("span",c.receipt));
    marks.append(b);
  });
}
function select(attempt, i){
  selected=attempt;
  index=i===undefined?current.commits.findIndex(c=>c.attempt===attempt):i;
  const commit=current.commits[index];
  const a=current.attempts[attempt-1];
  document.querySelectorAll("[data-commit],[data-post],[data-attempt]").forEach(b=>{
    const active=b.dataset.attempt ? +b.dataset.attempt===attempt : +(b.dataset.commit??b.dataset.post)===index;
    b.setAttribute("aria-pressed", active);
  });
  document.querySelectorAll("[data-line]").forEach(path=>{
    const active=+path.dataset.line===index;
    path.setAttribute("stroke",active?"#075ed8":"#acb8ce");
    path.setAttribute("stroke-width",active?"2":"1.5");
  });
  $("identity").textContent=attempt?attemptName(attempt)+" · "+attempt+"/2":"Unlinked credit";
  const panel=$("inspect");
  panel.replaceChildren();
  const dl=node("dl");
  function pair(k,v){dl.append(node("dt",k),node("dd",v))}
  if (a){
    pair("Client span",time(a.start_ms)+" – "+time(a.end_ms));
    pair("Caller saw",attempt===1?"Timeout":a.receipt||"No receipt");
  }
  if (commit) pair("Posted credit",(commit.receipt||"Unknown")+" · "+money(commit.amount_cents)+" at "+time(commit.at_ms));
  else pair("Posted credit","Unknown");
  panel.append(dl);
  const gap=commit && a ? commit.at_ms-a.end_ms:null;
  let note;
  if (!a) note="The service entry has no matching attempt. Its origin is unresolved.";
  else if (!commit) note=current.verdict==="single"?"No credit for this attempt appears in the complete ledger.":"No linked entry in the supplied evidence. The effect remains unknown.";
  else if (gap>0 && attempt===1) note="The service recorded this credit "+time(gap)+" after the timeout.";
  else if (attempt===2 && a.receipt && a.receipt===commit.receipt) note="The retry returned the same receipt recorded for this credit.";
  else note="Inspect both the amount and the receipt before attributing this credit.";
  panel.append(node("p",note));
  $("caption").textContent=commit && a ? attemptName(attempt)+" → "+(commit.receipt||"Unknown")+" · Linked by span ID, independent of posting order." : "Select a client span to inspect its service evidence.";
}
let request=0;
document.querySelectorAll("[data-case]").forEach(b=>b.onclick=()=>{request++;load(b.dataset.case,cases[b.dataset.case])});
$("open").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];
  if (!file) return;
  const turn=++request;
  e.target.value="";
  try{
    if (file.size>65536) throw Error();
    const text = new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
    if(turn===request) load(null,parse(text));
  }catch{
    if(turn!==request) return;
    $("error").textContent="Could not open this file. Choose a single Winnilab incident report up to 64 KiB. The previous view is unchanged.";
    $("error").hidden=false;
  }
};
function download(name,data){
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+"\n"],{type:"application/json"}));
  const a=node("a");a.download=name;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$("download").onclick=()=>{if(key)download("incident.json",current)};
function simulate(result){
  const {deadline_ms, credits, passed, total_cents} = result;
  document.querySelectorAll("[data-deadline]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.deadline===deadline_ms));
  const expiry=deadline_ms+10+150;
  $("fix-result").className=passed?"pass":"fail";
  $("fix-result").replaceChildren(
    node("strong","Simulated "+(passed?"pass":"failure")+" · "+credits+" credit"+(credits===1?"":"s")+" · "+money(total_cents)),
    node("span","The retry posts at "+time(deadline_ms+10)+". Its 150 ms key expires at "+time(expiry)+
      (passed?", after the original arrives. The service reuses the credit.":expiry===560?", exactly when the original arrives. The service posts twice.":", before the original arrives. The service posts twice."))
  );
}
for(const result of fixes){
  const b=node("button",time(result.deadline_ms));
  b.dataset.deadline=result.deadline_ms;
  b.onclick=()=>simulate(result);
  $("deadlines").append(b);
}
$("fix").onclick=()=>{simulate(fixes[1]);$("handoff").showModal()};
$("dismiss").onclick=()=>$("handoff").close();
$("sample").onclick=()=>download("m13-handoff.json",handoff);
$("guide").onclick=()=>$("help").showModal();
$("close").onclick=()=>$("help").close();
for(const r of Object.values(cases))parse(JSON.stringify(r));
load("duplicate",cases.duplicate);
let width=$("plot").clientWidth;
new ResizeObserver(()=>{
  if ($("plot").clientWidth!==width){
    width=$("plot").clientWidth;
    timeline();
    select(selected,index);
  }
}).observe($("plot"));
