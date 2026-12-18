"use strict";
const $=id=>document.getElementById(id);
const {examples}=JSON.parse($("payload").textContent);
const names={S:"Support",B:"Billing"};
const stages={deliver:"Receive",decide:"Decide",send:"Send",retry:"Retry",publish:"Publish"};
const dollars=c=>"$"+(c%100?(c/100).toFixed(2):String(c/100));
const total=run=>dollars(run.ledger.reduce((sum,r)=>sum+r.amount_cents,0));
const lost=run=>run.events.some(e=>e.stage==="send"&&e.agent==="S"&&e.action!=="skipped"&&!e.receipt);
const pretty=obj=>JSON.stringify(obj,null,2);
const verdict=run=>run.verdict==="pass"?"Pass":"Fail";
let rows, row, run, race, serial, branch=false;

function node(tag,text="",cls=""){
  const el=document.createElement(tag);
  el.textContent=text;
  el.className=cls;
  return el;
}
function show(title,...children){
  $("title").textContent=title;
  $("content").replaceChildren(...children);
  $("detail").showModal();
  $("content").scrollTop=0;
}
function pair(a,b,titles=["Original · Agent keys","Fork · Shared key"]){
  const box=node("div","","pair");
  [a,b].forEach((data,i)=>{
    const part=node("div");
    part.append(node("h3",titles[i]),node("pre",pretty(data)));
    box.append(part);
  });
  return box;
}
function load(){
  const example=examples.find(e=>e.case.fault===$("fault").value);
  rows=example.rows;
  const enabled=example.case.fault==="lost_reply";
  race=enabled?"SBSBSBSBS":"SBSBSBSB";
  serial=enabled?"SSSSSBBBB":"SSSSBBBB";
  $("setup").textContent=enabled?"If Support sends, the service loses its reply. Support retries with the same key.":"Both agents receive their replies. No retry is scheduled.";
  $("summary").textContent="Team pass counts across "+rows.length+" orders of these turns.";
  $("order").replaceChildren();
  rows.forEach(({parent},i)=>$("order").add(new Option((i+1)+" · "+parent.schedule,i)));
  $("bars").replaceChildren();
  for(const key of ["parent","branch"]){
    const count=rows.filter(r=>r[key].verdict==="pass").length;
    const metric=node("div","","metric"),track=node("div","","track"),fill=node("div");
    metric.append(node("span",key==="parent"?"Agent keys":"Shared key"),node("b",count+" / "+rows.length+" pass"));
    fill.style.width=(100*count/rows.length)+"%";
    track.append(fill);
    $("bars").append(metric,track);
  }
  choose(race);
}
function choose(schedule){
  $("order").selectedIndex=rows.findIndex(r=>r.parent.schedule===schedule);
  render();
}
function render(){
  row=rows[$("order").selectedIndex];
  run=branch?row.branch:row.parent;
  $("race").setAttribute("aria-pressed",run.schedule===race);
  $("serial").setAttribute("aria-pressed",run.schedule===serial);
  $("parent").setAttribute("aria-pressed",!branch);
  $("fork").setAttribute("aria-pressed",branch);
  const issue=row.parent.conflict;
  const loss=run.case.fault==="none"?"Normal delivery":lost(run)?"Support lost reply":"Loss enabled, no send by Support";
  $("context").textContent=run.case.id+"  ·  "+dollars(run.case.amount_cents)+" requested  ·  "+loss;
  $("headline").textContent=run.conflict?"Both agents pass. The team refunds twice.":
    issue?"One shared key prevents a second refund.":"The second agent sees the receipt.";
  $("story").textContent=run.conflict?
    "Support and Billing each credit "+dollars(run.case.amount_cents)+". The customer receives "+total(run)+" for one request.":
    issue?"The fork keeps the same ordering. Both agents use "+run.case.id+" and the service credits "+total(run)+" once.":
    "One agent publishes before the other decides. Only one sends a credit, even with separate keys.";
  const decisions=run.events.filter(e=>e.stage==="decide");
  $("finding").textContent=(run.conflict?"First conflict":issue?"Shared key":"No conflict")+" · Steps "+decisions.map(e=>e.step).join(" and ");
  $("finding").className=run.conflict?"bad":"good";
  $("explain").textContent=run.conflict?
    "Both read an empty receipt field and choose different keys. The service accepts both.":
    issue?"Both still decide to issue. The service treats the second send as the same request.":
    names[decisions[1].agent]+" reads "+decisions[1].receipt+" and skips its own credit.";
  graph();
  outcomes();
  $("comparison").textContent="Original "+total(row.parent)+" → Fork "+total(row.branch)+" · Same handoff and ordering";
}
function label(e){
  switch(e.action){
    case "delivered":return "Request";
    case "issue":return "Issue";
    case "skip":return "Skip";
    case "skipped":return "Skipped";
    case "credited":return "+"+dollars(run.case.amount_cents);
    case "reused":return "Reuse";
    case "published":return e.receipt;
  }
}
function graph(){
  const lanes=$("lanes"), n=run.events.length;
  lanes.replaceChildren();
  $("ticks").replaceChildren();
  lanes.parentNode.style.setProperty("--n",n);
  for(const id of ["S","B"]){
    const actor=node("div",names[id],"actor "+id);
    actor.prepend(node("b",id));
    const rail=node("div","","rail "+id);
    actor.style.gridRow=rail.style.gridRow=id==="S"?1:2;
    lanes.append(actor,rail);
  }
  if(row.parent.conflict){
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    const line=document.createElementNS(svg.namespaceURI,"line");
    svg.setAttribute("class","join"+(run.conflict?"":" good"));
    svg.setAttribute("aria-hidden","true");
    const x=id=>(run.events.find(e=>e.agent===id&&e.stage==="decide").step-.5)*100/n+"%";
    line.setAttribute("x1",x("S"));line.setAttribute("y1","25%");
    line.setAttribute("x2",x("B"));line.setAttribute("y2","75%");
    svg.append(line);lanes.append(svg);
  }
  for(const e of run.events){
    $("ticks").append(node("span",e.step));
    const btn=node("button","","event "+e.agent);
    btn.dataset.step=e.step;
    btn.style.setProperty("--col",e.step+1);
    btn.style.setProperty("--row",e.agent==="S"?1:2);
    const loss=e.stage==="send"&&e.agent==="S"&&lost(run);
    let detail=label(e);
    if(e.action==="issue"){
      btn.classList.add("issue");
      if(run.conflict)btn.classList.add("bad");
    }
    const heading=loss?"Lost reply":stages[e.stage];
    btn.append(node("i",e.step+" · "+names[e.agent]),node("span",heading),node("small",detail));
    const title="Step "+e.step+" · "+names[e.agent]+" · "+stages[e.stage];
    btn.setAttribute("aria-label",title+" · "+detail+(loss?" · Lost reply":""));
    btn.onclick=()=>show(title,node("p",loss?"The service processed this send but Support received no reply. Its next turn retries the same key.":
      "Shared shows the published receipt after this turn. A skipped turn keeps the ordering intact without sending another credit."),
      pair(row.parent.events[e.step-1],row.branch.events[e.step-1]));
    lanes.append(btn);
  }
}
function outcomes(){
  $("outcomes").replaceChildren();
  for(const id of ["S","B","team"]){
    const team=id==="team", actor=team?run:run.agents[id], tr=node("tr");
    const amount=node("td",team?total(run):dollars(actor.credits*run.case.amount_cents));
    const result=node("td",verdict(actor),actor.verdict);
    if(team){amount.id="total";result.id="team"}
    tr.append(node("td",team?"Team":names[id]),
      node("td",team?"Exactly one credit":"At most one credit and a receipt"),
      node("td",team?run.ledger.map(r=>r.receipt).join(", "):actor.receipt),amount,result);
    $("outcomes").append(tr);
  }
}
$("sweep").onclick=()=>{
  const grid=node("div","","grid");
  for(const r of rows){
    const btn=node("button",r.parent.schedule+" · "+total(r.parent),r.parent.verdict);
    btn.setAttribute("aria-current",row===r);
    btn.onclick=()=>{$("detail").close();choose(r.parent.schedule)};
    grid.append(btn);
  }
  const passes=rows.filter(r=>r.branch.verdict==="pass").length;
  const coverage=run.case.fault==="lost_reply"?" The loss fires in "+rows.filter(r=>lost(r.parent)).length+" runs. In the others Support skips its send.":"";
  show("All "+rows.length+" orderings",node("p","Each button shows the original total. Choose an ordering to inspect it with the selected policy. The shared key passes "+passes+" of "+rows.length+" orderings."+coverage),grid);
};
$("conflict").onclick=()=>{
  const decisions=r=>r.events.filter(e=>e.stage==="decide");
  show("First decisions",node("p",$("explain").textContent),pair(decisions(row.parent),decisions(row.branch)));
};
$("handoff").onclick=()=>show("Handoff checkpoint",node("p","The dispatcher gives both agents the same request. The fork restores both inboxes and every queued turn, then changes how the agents choose their keys."),node("pre",pretty(run.handoff)));
$("ledger").onclick=()=>show("Compare ledgers",node("p","Only committed credits appear below. Reusing an earlier receipt creates no new credit."),pair(row.parent.ledger,row.branch.ledger));
$("verify").onclick=()=>show("Replay the saved handoff",node("p","Choose Download parent. From a Winnilab checkout with Python 3.13, save parent.local.json at the repository root. Choose a new output filename for each fork."),
  node("pre","python -m pip install . ./labs/regression\nwinnilab-team verify parent.local.json\nwinnilab-team fork parent.local.json --at handoff --policy shared -o child.local.json\nwinnilab-team verify child.local.json"),
  node("h3","Original · SHA-256"),node("pre",row.parent.digest),node("h3","Shared key · SHA-256"),node("pre",row.branch.digest));
$("download").onclick=()=>{
  const a=node("a");
  a.download="parent.local.json";
  a.href=URL.createObjectURL(new Blob([JSON.stringify(row.parent)],{type:"application/json"}));
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$("close").onclick=()=>$("detail").close();
$("race").onclick=()=>choose(race);
$("serial").onclick=()=>choose(serial);
$("order").onchange=render;
$("fault").onchange=load;
$("parent").onclick=()=>{branch=false;render()};
$("fork").onclick=()=>{branch=true;render()};
load();
