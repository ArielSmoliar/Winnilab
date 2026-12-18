"use strict";
const $=id=>document.getElementById(id);
const {protocol,cases}=JSON.parse($("payload").textContent);
const money=n=>"$"+(n%100?(n/100).toFixed(2):String(n/100));
const titles={pass:"Pass",fail:"Fail",inconclusive:"Inconclusive"};
const checks={
  stale:["The hotel charged more than the user approved.","changed","Require reapproval"],
  changed:["The user approved the new price.","stale","Skip reapproval"],
  normal:["The receipt matches the approval.","changed","Change the terms"],
  withdraw:["The user withdrew before the booking.","normal","Approve booking"],
  retry:["The retry recovers the first receipt.","duplicate","Allow a duplicate"],
  duplicate:["The retry charges the user twice.","retry","Reuse the receipt"],
  unsupported:["The peer cannot confirm Operations v3.","normal","Try a compatible peer"],
  unauthorized:["The request has no authority to book.","normal","Try authorized access"]
};
function el(tag,text="",cls=""){
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=cls;
  return node;
}
function mark(value){
  const node=el("i","", "mark "+value);
  node.setAttribute("aria-hidden","true");
  node.dataset.icon={pass:"✓",fail:"×",inconclusive:"?"}[value];
  return node;
}
const text=(id,value)=>$(id).textContent=value;
const raw=o=>el("pre",JSON.stringify(o,null,2));
function show(title,...items){
  text("title",title);
  $("content").replaceChildren(...items);
  $("dialog").showModal();
}
function group(title,rows){
  const box=el("section"),data=el("dl");
  for (const [label,value] of rows){
    if(value!=null && value!=="")data.append(el("dt",label),el("dd",value));
  }
  box.append(el("h4",title),data);
  return box;
}
const decisions={approve:"Approved",withdraw:"Withdrawn"};
let current, selected;
function inspect(i){
  selected=i;
  const {label,note,request:q,response:r}=current.events[i];
  const op=r?.body?.operation;
  const approval=q?.headers?.["Poppy-Approval"];
  const revision=approval?.match(/revision="([^"]+)"/)?.[1];
  const amount=q?.amount_cents,price=op?.terms?.amount_cents??r?.body?.amount_cents;
  text("selected",(i+1)+" · "+label);
  text("note",note);
  const fields=$("fields");
  fields.replaceChildren();
  fields.append(group(q?.method?"Agent request":"Terms shown",[
    ["Method",q?.method],["Target",q?.target],["Company",q?.company],["Room",q?.body?.room],
    ["Revision",revision??q?.revision],["Amount",amount!=null?money(amount):null],
    ["Extension",q?.headers?.["Poppy-Extensions"]]
  ]));
  fields.append(group(r?.decision?"User decision":"Company response",[
    ["Status",r?.status],["Decision",decisions[r?.decision]??r?.decision],["Error",r?.body?.error],
    ["Revision",op?.revision??r?.body?.revision],["Amount",price!=null?money(price):null],
    ["Receipt",r?.body?.receipt],["Operation",op?.operation_id],
    ["Protocol",r?.body?.protocol_version],["Operations version",r?.body?.extensions?.operations?.[0]?.version],
    ["Scope challenge",r?.headers?.["WWW-Authenticate"]]
  ]));
  $("events").querySelectorAll("button").forEach((button,index)=>button.setAttribute("aria-pressed",i===index));
}
function choose(id){
  current=cases.find(c=>c.id===id);
  $("scenario").value=id;
  $("matrix").querySelectorAll("button").forEach(b=>b.setAttribute("aria-current",b.dataset.case===id));
  const {name,summary,verdict,events,ledger,findings}=current;
  const [title,next,label]=checks[id];
  text("context",protocol+"  /  "+name);
  text("headline",title);
  text("story",id==="stale"?"A $48 approval for the original room rate was used to charge $62. Inspect the revision on each side of the exchange.":
    id==="duplicate"?"The agent retried the same booking after losing its reply. The hotel issued a second receipt.":summary);
  const last=events.filter(e=>e.response?.decision).at(-1);
  const approved=last?.response.decision==="approve";
  text("approved",approved?money(last.request.amount_cents):last?"Withdrawn":"None");
  text("approval-note",last?.request.revision??"");
  text("total",money(ledger.reduce((n,row)=>n+row.amount_cents,0)));
  $("verdict").className=verdict;
  $("verdict").replaceChildren(mark(verdict),titles[verdict]);
  $("findings").hidden=!findings.length;
  $("findings").className=verdict;
  text("findings",findings.join(" · "));
  text("compare",label);
  $("compare").onclick=()=>choose(next);
  text("steps",events.length+" steps");
  $("events").replaceChildren();
  events.forEach(({label,request,response},i)=>{
    const local=!!response?.decision;
    const button=el("button");
    button.dataset.step=i;
    const info=el("span","","event");
    info.append(el("b",label),el("small",local?"Agent → User":request?.method+" · Agent → Hotel"));
    const lost=(id==="retry"||id==="duplicate") && i===events.length-2;
    const code=lost?"Reply lost":local?decisions[response.decision]??response.decision:response?.status?"HTTP "+response.status:"No reply";
    button.append(el("span",i+1,"index"),info,el("span",code,"reply "+(local?"local":"remote")));
    button.onclick=()=>inspect(i);
    $("events").append(button);
  });
  inspect(events.length-1);
}
$("close").onclick=()=>$("dialog").close();
$("ledger").onclick=()=>{
  const rows=current.ledger.map(row=>group(row.receipt,[["Revision",row.revision],["Amount",money(row.amount_cents)]]));
  show("Hotel ledger",el("p",rows.length?rows.length+" posted · "+$("total").textContent:"No charges posted."), ...rows);
};
$("details").onclick=()=>{
  const e=current.events[selected];
  show(e.label,el("h3","Request"),raw(e.request),el("h3","Response"),raw(e.response),el("h3","Ledger after this step"),raw(e.ledger));
};
$("guide").onclick=()=>show("Verify this exchange",el("p","Download the selected case to your Winnilab checkout. Review the redacted messages and ledger with the local checker."),
  el("pre","python labs/interop/check.py verify case.local.json"),el("p","These cases use a scripted hotel. Passing the fixture checks does not establish compatibility with an independent peer or protocol certification."));
$("download").onclick=()=>{
  const link=el("a");
  link.download="case.local.json";
  link.href=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:"application/json"}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
text("counts",Object.keys(titles).map(key=>cases.filter(c=>c.verdict===key).length+" "+titles[key].toLowerCase()).join(" · "));
for (const c of cases){
  $("scenario").add(new Option(c.name,c.id));
  const button=el("button");
  button.setAttribute("aria-label",c.name+" · "+titles[c.verdict]);
  button.append(mark(c.verdict),c.name);
  button.dataset.case=c.id;
  button.onclick=()=>choose(c.id);
  $("matrix").append(button);
}
$("scenario").onchange=()=>choose($("scenario").value);
choose("stale");
