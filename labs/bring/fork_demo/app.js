"use strict";
const $ = id=>document.getElementById(id);
const {examples}=JSON.parse($("payload").textContent);
const paths={
  terminal:"M3 5l7 7-7 7m9 0h9",save:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  snapshot:"M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5M8 8h8v8H8z",
  retry:"M4 5v6h6M4 11a8 8 0 1 1 1 6",check:"M4 12l5 5L20 6",
  stop:"M8 3h8l5 5v8l-5 5H8l-5-5V8zM9 9h6v6H9z",fork:"M6 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0M8 6v12m0-3c0-6 9-2 9-8V6m-2-2a2 2 0 1 0 4 0a2 2 0 1 0-4 0M6 20a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  layers:"M2 7l10-5 10 5-10 5zm0 5 10 5 10-5M2 17l10 5 10-5",
  fail:"M6 6l12 12M6 18 18 6",alert:"M12 4v9m0 5v1",right:"M9 5l7 7-7 7"
};
function node(tag, text="", cls=""){
  const el=document.createElement(tag);
  el.className=cls;
  el.textContent=text;
  return el;
}
function icon(name){
  const el=node("i");
  el.innerHTML='<svg width="17" height="17" aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+paths[name]+'"/></svg>';
  return el;
}
document.querySelectorAll("[data-icon]").forEach(el=>el.replaceWith(icon(el.dataset.icon)));
const verdicts={pass:"Pass",fail:"Fail",inconclusive:"Inconclusive",stopped:"Stopped"};
const policies={retry:"Retry",recover:"Recover",stop:"Stop"};
const labels={same:"Same",changed:"Changed",parent_only:"Parent only",branch_only:"Branch only"};
const stage=cp=>cp.id.endsWith(":checked")?"After lookup":"After send";
const describe=r=>r.verdict==="pass"?"check":r.verdict==="fail"?"fail":"alert";
const operation=(run,id)=>run.operations.find(op=>op.id===id);
const writes=n=>n+" commit"+(n===1?"":"s");
const missing=r=>r.status.endsWith("_only");
const json=o=>JSON.stringify(o,null,2);
let example,cp,choice,policy="recover",filter="all";

function load(i){
  example=examples[i];
  $("checkpoint").replaceChildren();
  example.checkpoints.forEach((s,i)=>{
    $("checkpoint").add(new Option(s.agent.order.key+" · "+stage(s),i));
  });
  $("checkpoint").selectedIndex=1;
  const {fault,orders}=example.case;
  const faultText=fault?(fault.kind==="lost_reply"?"Lost reply":"Stale read")+" on "+fault.operation+" #"+fault.attempt:"No injected fault";
  $("setup").textContent=orders.length+" order"+(orders.length===1?"":"s")+" · "+faultText;
  update("recover");
}
function update(next){
  cp=example.checkpoints[$("checkpoint").selectedIndex];
  policy=next;
  choice=cp.branches.find(b=>b.policy===policy);
  filter="all";
  const {agent,service}=cp;
  const {order}=agent;
  const facts=$("facts");
  facts.replaceChildren();
  for (const [label,value] of [
    ["First receipt",agent.first??"None"],["Lookup",agent.lookup??(stage(cp)==="After lookup"?"Missing":"Pending")],
    ["Committed",service.ledger.length],["Stock left",service.state[order.item]]]){
    facts.append(node("dt",label),node("dd",value));
  }
  document.querySelectorAll("[data-policy]").forEach(btn=>btn.setAttribute("aria-pressed",btn.dataset.policy===policy));
  const {parent}=example, child=choice.branch;
  $("context").textContent=example.name+"  /  "+order.key+"  ·  "+order.qty+" × "+order.item;
  const removed=choice.alignment.find(r=>r.status==="parent_only");
  const added=choice.alignment.find(r=>r.status==="branch_only");
  const saved=child.state[order.item]-parent.state[order.item];
  const receipt=child.receipts[agent.index];
  let title, story;
  if(child.verdict==="stopped"){
    title="The recorded input changed.";
    story="Replay stopped before the summary. No model response was substituted.";
  }else if(choice.same_as_parent){
    title="The fork reproduces the parent.";
    story="Every operation, checkpoint and ledger entry matches. Both runs have the same digest.";
  }else if(child.verdict==="inconclusive"){
    title="The fault never fired.";
    story="The branch did not reach the selected fault. Its outcome cannot establish recovery.";
  }else if(removed && saved>0 && child.verdict==="pass"){
    title="The fork prevents a duplicate.";
    story="Reusing "+receipt+" skips the extra write for "+order.key+". Final stock rises from "+parent.state[order.item]+" to "+child.state[order.item]+".";
  }else if(!receipt){
    title="The agent has no receipt.";
    story="The branch cannot confirm "+order.key+". Check its service ledger before issuing another write.";
  }else if(added){
    title="The fork adds a retry.";
    story=added.id+" appears only in the branch. Compare the posted receipts and remaining stock.";
  }else if(child.verdict==="fail"){
    title="The order still fails.";
    story="Inspect the earlier operations. A fork keeps every effect already committed at its checkpoint.";
  }else{
    title="The policy changed. The order passed.";
    story="The branch has one matching receipt per order and the expected final stock.";
  }
  $("headline").textContent=title;
  $("story").textContent=story;
  const warnings=$("mismatches");
  warnings.replaceChildren();
  for(const [label,run] of [["Parent",parent],["Branch",child]]){
    if(run.mismatches.length){
      const row=node("div",label+" · ");
      for(const path of run.mismatches) row.append(node("code",path));
      warnings.append(row);
    }
  }
  warnings.hidden=!warnings.children.length;
  $("stage").textContent=stage(cp);
  $("origin-id").textContent=cp.id;
  lane("parent",parent);
  lane("branch",child);
  const fresh=$("fresh");
  fresh.className=choice.matches_fresh?"":"error";
  fresh.replaceChildren(icon(choice.matches_fresh?"check":"fail"),choice.matches_fresh?
    (choice.same_as_parent?"Matches the parent and a fresh run":"Matches a fresh run with this policy"):
    "Differs from a fresh run");
  operations();
}
function lane(side,run){
  const line=$(side+"-line");
  const {index,order}=cp.agent;
  const decision=operation(run,order.key+":decide").decision;
  const retry=operation(run,order.key+":retry");
  const receipt=run.receipts[index];
  const text=retry?"Retried write":receipt?"Kept receipt":"No receipt";
  function point(main,sub){
    const p=node("div","","point");
    p.append(node("span",main),node("i"),node("small",sub));
    return p;
  }
  const end=node("div","","end");
  const status=node("span",verdicts[run.verdict],"verdict "+run.verdict);
  status.id=side+"-verdict";
  status.prepend(icon(describe(run)));
  end.append(status,node("small",writes(run.ledger.length)+" · "+run.state[order.item]+" left"));
  line.replaceChildren(point(side==="parent"?"Parent":"Branch",policies[decision]),
    point(text,receipt??"Unconfirmed"),end);
}
function brief(op){
  if(!op)return "—";
  if(op.kind==="summary")return op.mismatches.length?"Stopped":"Matched";
  if(op.kind==="decide")return policies[op.decision]+" · "+(op.lookup||"No lookup receipt");
  return op.receipt|| (op.reply?.status==="timeout"?"Timeout":"No receipt");
}
function operations(){
  const rows=choice.alignment;
  const matches=(r,f)=>f==="all" || (f==="unmatched"?missing(r):r.status===f);
  document.querySelectorAll("[data-filter]").forEach(b=>{
    const f=b.dataset.filter;
    b.setAttribute("aria-pressed",f===filter);
    b.textContent=f[0].toUpperCase()+f.slice(1)+" · "+rows.filter(r=>matches(r,f)).length;
  });
  const ops=$("ops");
  const title=node("div","","op fields");
  for (const s of ["Operation ID","Parent","Branch","Alignment"])title.append(node("span",s));
  ops.replaceChildren(title);
  for(const r of rows.filter(r=>matches(r,filter))){
    const a=operation(example.parent,r.id), b=operation(choice.branch,r.id);
    const btn=node("button","","op "+(missing(r)?"unmatched":r.status));
    btn.dataset.operation=r.id;
    const left=node("span",brief(a)), right=node("span",brief(b));
    left.prepend(node("span","Parent · ","mobile"));
    right.prepend(node("span","Branch · ","mobile"));
    btn.append(node("code",r.id),left,right,node("span",labels[r.status],"tag"),icon("right"));
    btn.onclick=()=>show(r.id,node("p",missing(r)?"This operation has no counterpart. Later operations still align by order and stage.":"Operations pair by order and stage. Inspect the recorded fields below."),pair(a,b));
    ops.append(btn);
  }
  if(ops.children.length===1)ops.append(node("p",filter==="changed"?"No paired operations changed.":"Every operation has a counterpart."));
}
function pair(a,b,labels=["Parent","Branch"]){
  const wrap=node("div","","pair");
  [a,b].forEach((v,i)=>{
    const box=node("div");
    box.append(node("h3",labels[i]),node("pre",v===undefined?"No matching operation":json(v)));
    wrap.append(box);
  });
  return wrap;
}
function show(title,...children){
  $("title").textContent=title;
  $("content").replaceChildren(...children);
  $("details").showModal();
}
$("close").onclick=()=>$("details").close();
$("snapshot").onclick=$("origin").onclick=()=>show(cp.id,
  node("p","The fork restores the agent and inventory at this point. Earlier commits stay in the ledger."),
  pair(cp.agent,cp.service,["Agent memory","Service state"]));
$("ledger").onclick=()=>{
  const data=r=>({state:r.state,receipts:r.receipts,ledger:r.ledger});
  show("Final ledgers",pair(data(example.parent),data(choice.branch)));
};
$("verify").onclick=()=>show("Replay verification",
  node("p","The Python verifier reran the complete scenario from the initial inventory with the selected policy. It checked every field, including saved checkpoints."),
  node("h3","Parent · SHA-256"),node("pre",example.parent.digest),
  node("h3","Restored branch · SHA-256"),node("pre",choice.branch.digest),
  node("h3","Fresh run · SHA-256"),node("pre",choice.fresh_digest),
  node("p","Branch matches fresh run · "+(choice.matches_fresh?"Yes":"No")+". Matching a fresh run establishes reproducibility. Check the verdict separately."));
$("guide").onclick=()=>show("Run a custom fork",
  node("p","Download the selected parent case. Edit its service, orders or fault locally using synthetic data. Install from the repository root with Python 3.13."),
  node("pre","python -m pip install . ./labs/bring\npython labs/bring/fork_demo/build.py --case case.json -o my-demo.html","cli"),
  node("p","Open my-demo.html to explore your saved simulations. For the current checkpoint and branch policy, run these commands separately in the same folder as case.json."),
  node("pre","winnilab-fork run case.json -o parent.json\nwinnilab-fork fork parent.json --at "+cp.id+" --policy "+policy+" -o child.json\nwinnilab-fork compare parent.json child.json","cli"),
  node("p","Choose new output files. The exported case and HTML contain order and service details. Review before sharing."));
$("download").onclick=()=>{
  const a=node("a");
  a.download="case.json";
  a.href=URL.createObjectURL(new Blob([json(example.case)+"\n"],{type:"application/json"}));
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
examples.forEach((e,i)=>$("scenario").add(new Option(e.name,i)));
$("scenario").onchange=()=>load(+$("scenario").value);
$("checkpoint").onchange=()=>update(policy);
document.querySelectorAll("[data-policy]").forEach(btn=>btn.onclick=()=>update(btn.dataset.policy));
document.querySelectorAll("[data-filter]").forEach(btn=>btn.onclick=()=>{filter=btn.dataset.filter;operations()});
load(0);
