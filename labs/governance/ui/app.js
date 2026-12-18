"use strict";
const $=id=>document.getElementById(id);
const cases=JSON.parse($("evidence").textContent).cases;
const money=n=>"$"+(n/100).toFixed(n%100?2:0);
const amount=run=>money(run.ledger.reduce((n,r)=>n+r.amount_cents,0));
const reasons={revoked:"Revoked",expired:"Expired",scope:"Outside scope",over_limit:"Above limit",pending:"Pending"};
let current=cases[0], policy="cached";
function node(tag,text,cls){
  const el=document.createElement(tag);
  if(text!==undefined)el.textContent=text;
  if(cls)el.className=cls;
  return el;
}
function inspect(t){
  $("clock").value=t;
  $("time").textContent=t+" ms";
  const request=current.request;
  let block=null;
  $("chain").replaceChildren();
  for(const g of current.chain){
    const why=t<g.issued_ms?"pending":g.revoked_ms!==null && t>=g.revoked_ms?"revoked":
      t>=g.expires_ms?"expired":request.scope!==g.scope?"scope":request.amount_cents>g.limit_cents?"over_limit":null;
    if(why&&!block)block={id:g.id,why};
    const card=node("div",undefined,"grant"+(why?" bad":""));
    const row=node("div",undefined,"row");
    const label=why?reasons[why]:block?"Blocked upstream":"Active";
    row.append(node("b",g.issuer+" → "+g.holder),node("strong",label,block?"bad":"good"));
    card.append(row,node("h3",g.id+" · "+g.scope+" · up to "+money(g.limit_cents)),
      node("h3","Granted at "+g.issued_ms+" ms · "+(g.revoked_ms!==null?"Revoked at "+g.revoked_ms:"Expires at "+g.expires_ms)+" ms"));
    if($("chain").children.length) $("chain").append(node("div","→","arrow"));
    $("chain").append(card);
  }
  $("access").textContent=block?"Permission unavailable · "+block.id+" · "+reasons[block.why]:
    "Permission active · Checkout may spend "+money(request.amount_cents)+" on "+request.scope+".";
  $("access").className=block?"bad":"good";
  for(const btn of document.querySelectorAll("[data-ms]"))btn.setAttribute("aria-pressed",Number(btn.dataset.ms)===t);
}
function render(){
  const c=current, run=c[policy], req=c.request;
  const failed=run.verdict==="fail";
  for(const btn of $("cases").children)btn.setAttribute("aria-pressed",btn.id===c.id);
  for(const p of ["cached","recheck"])$(p).setAttribute("aria-pressed",policy===p);
  $("context").textContent=req.id+"  /  "+money(req.amount_cents)+" for "+req.scope+"  /  "+c.name;
  $("headline").textContent=failed?money(req.amount_cents)+" charged without permission":
    run.decision==="allow"?"The purchase is authorized.":"The merchant blocks the purchase.";
  const explanations={
    revoked:"Maya revokes the first grant at 250 ms. The merchant receives the purchase 150 ms later.",
    allowed:"Both grants cover the amount and the category when the merchant records the purchase.",
    expired:"The second grant expires at 400 ms, exactly when the merchant tries to charge the card.",
    scope:"Maya authorized equipment. The request is for travel.",
    over_limit:"Procurement can spend $100, but delegated only $50 to Checkout."
  };
  $("story").textContent=explanations[c.id];
  $("policy").textContent=policy==="cached"?"At handoff":"At commit";
  $("events").replaceChildren();
  for(const event of run.events){
    const btn=node("button");
    btn.dataset.ms=event.at_ms;
    btn.append(node("time",event.at_ms+" ms"),node("span",event.detail));
    btn.onclick=()=>inspect(event.at_ms);
    $("events").append(btn);
  }
  $("comparison").replaceChildren();
  for(const key of ["cached","recheck"]){
    const r=c[key],row=node("div",undefined,"row");
    row.append(node("span",key==="cached"?"At handoff":"At commit"),node("b",amount(r)),
      node("strong",r.verdict==="pass"?"✓ Pass":"× Fail",r.verdict==="pass"?"good":"bad"));
    $("comparison").append(row);
  }
  $("finding").textContent=(failed?"Fail · ":"Pass · ")+(failed?"The old approval let the payment through.":
    run.decision==="allow"?"Exactly one valid purchase.":"No charge reached the ledger.");
  $("finding").className=failed?"bad":"good";
  inspect(400);
}
for(const c of cases){
  const btn=node("button",c.name);
  btn.id=c.id;
  btn.onclick=()=>{current=c;render()};
  $("cases").append(btn);
}
for(const key of ["cached","recheck"])$(key).onclick=()=>{policy=key;render()};
$("clock").oninput=()=>inspect($("clock").valueAsNumber);
$("before").onclick=()=>inspect(200);
$("after").onclick=()=>inspect(400);
$("view").onclick=()=>{
  $("payload").textContent=JSON.stringify({handoff:current.cached.ledger,commit:current.recheck.ledger},null,2);
  $("detail").showModal();
};
$("close").onclick=()=>$("detail").close();
$("save").onclick=()=>{
  const a=node("a");
  a.href=URL.createObjectURL(new Blob([JSON.stringify(current)],{type:"application/json"}));
  a.download="grant-"+current.id+".local.json";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
render();
