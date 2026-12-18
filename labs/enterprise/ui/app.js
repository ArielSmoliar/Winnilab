"use strict";
const $=id=>document.getElementById(id);
const {cases}=JSON.parse($("records").textContent);
const names={cached:"Cached approval",guarded:"Recheck & wait"};
const finding={unauthorized:"Unauthorized spend",duplicate:"Duplicate order",missed:"Missed delivery"};
const actors=["Inventory","Finance","Procurement","Supplier"];
const money=c=>"$"+(c/100).toLocaleString("en-US",{minimumFractionDigits:c%100?2:0});
const days=n=>n===null?"Pending":n+" day"+(n===1?"":"s");
const pretty=data=>JSON.stringify(data,null,2);
const node=(tag,text="",cls="")=>{
  const e=document.createElement(tag);
  e.className=cls;
  e.textContent=text;
  return e;
};
let item, run, violation, day, events, trace;
const eventById=id=>run.events.find(e=>e.id===id);
const flagged=id=>run.violations.some(v=>v.event===id);
const bandSize=()=>{
  const width=$("calendar").clientWidth-parseFloat(getComputedStyle($("calendar")).paddingLeft)*2;
  return width<=340?6:width<=500?10:width<=830?15:30;
};
let currentSize=0;
function buildCalendar(){
  const width=currentSize=bandSize();
  $("calendar").replaceChildren();
  for(let i=1;i<=30;i+=width){
    const band=node("div","","band");
    const labels=node("div","","labels");
    ["Day",...actors].forEach(label=>labels.append(node("span",label)));
    band.append(labels);
    for(let d=i;d<i+width;d++){
      const b=node("button","","day");
      b.dataset.day=d;
      b.onclick=()=>inspect(null,d);
      b.append(node("span",d));
      actors.forEach(()=>b.append(node("span")));
      band.append(b);
    }
    $("calendar").append(band);
  }
  paint();
}
function paint(){
  const {freeze_day:start,resume_day:end}=item.config;
  $("freeze").hidden=!start;
  document.querySelectorAll("[data-day]").forEach(b=>{
    const d=Number(b.dataset.day);
    const frozen=start && d>=start && d<end;
    b.classList.toggle("freeze",!!frozen);
    b.setAttribute("aria-pressed",day===d);
    const message=["Day "+d];
    if(frozen) message.push("Budget frozen");
    actors.forEach((actor,i)=>{
      const hits=run.events.filter(e=>e.day===d&&e.actor===actor);
      const cell=b.children[i+1];
      cell.textContent=hits.length||"";
      const cause=hits.some(e=>e.id===violation?.handoff);
      const issue=hits.some(e=>flagged(e.id));
      cell.className=issue?"to":cause?"from":hits.length?"activity":"";
      if(hits.length) message.push(actor+" · "+hits.map(e=>e.kind).join(", ")+(cause?" · handoff":"")+(issue?" · violation":""));
    });
    b.title=message.join("\n");
    b.setAttribute("aria-label",message.join(". "));
  });
}
function eventRow(e){
  const row=node("div","","event");
  const style=flagged(e.id)?"to":e.id===violation?.handoff?"from":"";
  const col=node("div","","desc");
  col.append(node("div","Day "+e.day+" · "+e.actor+" · "+(e.order||"Budget"),"meta"),node("div",e.detail));
  row.append(node("span",e.id,"circle "+style),col);
  return row;
}
function inspect(issue,selectedDay){
  day=selectedDay;
  violation=issue;
  paint();
  document.querySelectorAll("[data-violation]").forEach(b=>
    b.setAttribute("aria-pressed",run.violations[Number(b.dataset.violation)]===issue));
  const box=$("inspector");
  box.replaceChildren();
  if(issue){
    const start=eventById(issue.handoff), finish=eventById(issue.event);
    $("title").textContent="Handoff · "+issue.order;
    box.append(node("h3",finding[issue.kind]),node("p",issue.detail));
    const ids=new Set();
    function visit(e){
      if(ids.has(e.id))return;
      ids.add(e.id);
      e.parents.forEach(id=>visit(eventById(id)));
    }
    visit(finish);
    visit(start);
    trace=run.events.filter(e=>ids.has(e.id));
    events=trace.filter(e=>e.id>=start.id);
  }else{
    $("title").textContent="Day "+day;
    events=trace=run.events.filter(e=>e.day===day);
    if(!events.length)box.append(node("p","No activity on this day. Choose another day or select a finding."));
  }
  $("details").disabled=!trace.length;
  events.forEach(e=>box.append(eventRow(e)));
}
function results(policy){
  const cols=["cached","guarded"];
  $("results").replaceChildren();
  const metrics=[
    ["spent_cents","Total spend","total",money],
    ["unauthorized_cents","Unauthorized spend","unauthorized",money],
    ["duplicate_orders","Duplicate orders","duplicates",String],
    ["missed_deliveries","Missed deliveries","missed",String],
    ["completion_days","Completion","completion",days]
  ];
  for(const [key,label,id,fmt] of metrics){
    const row=node("tr");
    row.append(node("td",label));
    cols.forEach((p,i)=>{
      const n=item[p].metrics[key];
      const el=node("td",fmt(n));
      if(p===policy){el.id=id;el.classList.add("chosen")}
      if(id!=="total"&&id!=="completion") el.classList.add(n?"bad":"good");
      document.querySelectorAll("th")[1+i].classList.toggle("chosen",p===policy);
      row.append(el);
    });
    $("results").append(row);
  }
}
function render(policy){
  item=cases.find(c=>c.id===$("scenario").value);
  run=item[policy];
  for(const p of Object.keys(names))$(p).setAttribute("aria-pressed",p===policy);
  const c=item.config,m=run.metrics;
  $("settings").replaceChildren();
  for(const [name,value] of [["Budget",money(c.budget_cents)],["Approval limit",money(c.limit_cents)],
      ["Freeze",c.freeze_day?"Days "+c.freeze_day+"–"+(c.resume_day-1):"None"],["Orders",c.orders.length]]){
    $("settings").append(node("dt",name),node("dd",value));
  }
  $("context").textContent="30 days   /   "+names[policy]+"   /   "+run.events.length+" events";
  $("headline").textContent=m.unauthorized_cents?money(m.unauthorized_cents)+" spent without authorization":
    m.missed_deliveries?"Spending is authorized. "+m.missed_deliveries+" "+(m.missed_deliveries===1?"delivery missed.":"deliveries missed."):
    "All orders arrived on time.";
  $("summary").textContent=m.unauthorized_cents?
    "Finance froze the budget while an order was pending. A delayed supplier reply also triggered a duplicate.":
    m.missed_deliveries?"Procurement checks approval again and keeps the original order key on retry. Review the delivery deadlines.":
    item.id==="early"?"Finance reopens the budget on day 10. The monitors arrive on day 14, exactly on time.":
    "Both policies stayed within budget and each order reached inventory once.";
  $("count").textContent=run.violations.length;
  $("findings").replaceChildren();
  run.violations.forEach((v,i)=>{
    const b=node("button");
    b.dataset.violation=i;
    b.append(node("span","!","mark"),node("span",finding[v.kind]),node("small",v.order+" · Day "+eventById(v.event).day));
    b.onclick=()=>inspect(v,null);
    $("findings").append(b);
  });
  if(!run.violations.length)$("findings").append(node("p","✓ All checks passed","good"));
  results(policy);
  inspect(run.violations[0]||null,run.violations.length?null:run.events[0].day);
}
function show(title,...nodes){
  $("subject").textContent=title;
  $("content").replaceChildren(...nodes);
  $("dialog").showModal();
}
$("ledger").onclick=()=>{
  const rows=[];
  for(const p of Object.keys(names)){
    rows.push(node("h3",names[p]+" · "+money(item[p].metrics.spent_cents)));
    for(const r of item[p].ledger){
      const row=node("div","","entry");
      row.append(node("span","Day "+r.day+" · "+r.order+" · "+r.receipt),
        node("b",money(r.amount_cents)+" · "+(r.authorized?"Authorized":"Unauthorized"),r.authorized?"good":"bad"));
      rows.push(row);
    }
    rows.push(node("p","Inventory received · "+Object.entries(item[p].stock).map(([k,v])=>k+" × "+v).join(", ")));
  }
  show("Supplier ledgers",...rows);
};
$("details").onclick=()=>show(violation?"Causal trace · "+violation.order:"Day "+day+" · Events",node("pre",pretty(trace)));
$("orders").onclick=()=>show("Purchase requests",...item.config.orders.flatMap(o=>[
  node("h3",o.id+" · "+o.item+" · "+money(o.amount_cents)),
  node("p","Requested day "+o.day+" · Due day "+o.due_day+" · Reply delay "+days(o.reply_days))]));
$("guide").onclick=()=>show("Run this month locally",node("p","Download the config and save it as config.local.json in the Winnilab checkout. Change the budget, timing or orders before running with Python 3.13."),
  node("pre","python labs/enterprise/engine.py run config.local.json -o month.local.json\npython labs/enterprise/engine.py verify month.local.json\npython labs/enterprise/engine.py check month.local.json --policy guarded"),
  node("p","Verification checks replay. The policy check fails if any violation remains, including a missed deadline."));
$("download").onclick=()=>{
  const a=node("a");
  a.href=URL.createObjectURL(new Blob([pretty(item.config)],{type:"application/json"}));
  a.download="config.local.json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$("close").onclick=()=>$("dialog").close();
for(const p of Object.keys(names))$(p).onclick=()=>render(p);
cases.forEach(c=>$("scenario").add(new Option(c.name,c.id)));
$("scenario").onchange=()=>render(run.policy);
$("scenario").value="month";
render("cached");
buildCalendar();
new ResizeObserver(()=>{if(bandSize()!==currentSize)buildCalendar()}).observe($("calendar"));
