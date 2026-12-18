"use strict";
const el = id => document.getElementById(id);
const data = JSON.parse(el("evidence").textContent);
const choice = {service:"camera", fault:"lost_reply", policy:"retry", protocol:"http"};
const report = () => data[choice.service].trials[choice.fault + "/" + choice.policy];
const buttons = document.querySelectorAll("[aria-label] button[data-service],button[data-fault],button[data-policy],button[data-protocol]");
const outcomes = {pass:"✓ Pass",fail:"✕ Fail"};
const icons = {
    camera: '<path d="M6 15q0-5 5-5h15l4-7h20l4 7h15q5 0 5 5v30q0 5-5 5H11q-5 0-5-5z"/><path d="M6 21h16m36 0h16"/><circle cx="40" cy="29" r="16"/><circle cx="40" cy="29" r="10"/><path d="M34 28q1-5 6-5M60 16h6M12 6h8"/>',
    library: '<path d="M22 44V9q0-6 6-6h30v35H28q-6 0-6 6t6 6h30V38"/><path d="M29 44h29M30 3v35M36 13h15M36 19h10"/>'
};
function draw() {
    buttons.forEach(b => {
        const field = Object.keys(b.dataset)[0];
        b.setAttribute("aria-pressed",String(choice[field] === b.dataset[field]));
    });
    const {service,protocol,fault} = choice;
    const result = report(), run = result.runs[protocol], {key,item,quantity} = result.order;
    const stock = data[service].config.state[item], left = run.state[item];
    const extra = run.ledger.length > 1;
    const camera = service === "camera";
    el("context").textContent = (camera ? "Camera rental" : "Library loans") + "   /   " + key + "   /   " + (camera ? "1 camera" : "2 atlases");
    el("title").textContent = extra ? (camera ? "One order. Two cameras." : "Two copies requested. Four lent.") :
        (camera ? "One camera checked out." : "Two copies lent.");
    const reason = {
        normal: "The write and the lookup both returned R-1.",
        lost_reply: "The service committed R-1 but lost its reply. The lookup found R-1.",
        stale_read: "The write returned R-1. The lookup read an older version and found nothing."
    };
    el("summary").textContent = reason[fault] + (extra ?
        " The caller retried and created a second transaction, R-2." :
        fault === "normal" ? " The caller stopped after one transaction." :
        " The caller kept the confirmed receipt and skipped the retry.");
    el("stock").textContent = left + " of " + stock + (camera ? " cameras available" : " atlases available");
    el("verdict").textContent = extra ? "+ " + quantity + " extra" : "✓ Correct stock";
    el("verdict").className = run.verdict;
    el("units").style.setProperty("--count",stock);
    el("units").innerHTML = Array.from({length:stock},(_,i) => {
        const kind = i < quantity ? "issued" : i < stock - left ? "duplicate" : "available";
        const label = {issued:"Requested", duplicate:"Duplicate", available:"Available"}[kind];
        return '<div class="unit '+kind+'"><svg aria-hidden="true" viewBox="0 0 80 54" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" fill="currentColor" fill-opacity=".08">'+icons[service]+'</svg>'+label+'</div>';
    }).join("");
    el("match").textContent = result.match ? "✓ HTTP and MCP match" : "Ledgers differ";
    el("results").innerHTML = ["http","mcp"].map(name => {
        const row = result.runs[name];
        return '<tr><td>'+name.toUpperCase()+'</td><td>'+row.ledger.map(x=>x.receipt).join(" · ")+
            '</td><td>'+row.state[item]+'</td><td class="'+row.verdict+'">'+outcomes[row.verdict]+'</td></tr>';
    }).join("");
    el("calls").replaceChildren();
    run.calls.forEach((call,i) => {
        const node = document.createElement("details");
        const title = document.createElement("summary");
        const output = Object.values(call.reply);
        const receipt = output.find(v => typeof v === "string" && v.startsWith("R-"));
        const label = receipt || (call.reply.status === "timeout" ? "Timeout" : "Not found");
        const action = i === 0 ? "First write" : i === 1 ? "Lookup" : "Retry";
        title.innerHTML = "<code>"+call.tool+"</code><span>"+action+'</span><span class="'+(!receipt||i===2?"fail":"")+'">'+label+"</span>";
        const pre = document.createElement("pre");
        pre.textContent = JSON.stringify(call,null,2);
        node.append(title,pre);
        el("calls").append(node);
    });
    el("events").replaceChildren();
    run.events.forEach(e=>{
        const li = document.createElement("li");
        for (const text of [e.id,e.kind,e.detail]) {
            const span = document.createElement("span");
            span.textContent = text;
            li.append(span);
        }
        if (e.kind === fault) li.className = "fail";
        el("events").append(li);
    });
    el("log").querySelector("summary").textContent = "All "+run.events.length+" "+protocol.toUpperCase()+" service events";
}
buttons.forEach(b=>b.onclick=()=>{Object.assign(choice,b.dataset);draw()});
function save(name,content) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(content,null,2)+"\n"],{type:"application/json"}));
    a.download = name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
el("save").onclick=()=>save(choice.service+"-"+choice.fault+"-"+choice.policy+".json",report());
const form = el("form");
let draft;
el("edit").onclick=()=>{
    const camera = choice.service === "camera";
    const fields = camera ? ["camera",4,"checkout","find_order","receipt","available"] :
        ["atlas",8,"borrow","by_ticket","loan","copies_left"];
    form.querySelectorAll("input").forEach((input,i)=>input.value=fields[i]);
    preview();
    el("dialog-title").closest("dialog").showModal();
};
el("close").onclick=()=>el("close").closest("dialog").close();
function preview() {
    const f = Object.fromEntries(new FormData(form));
    const camera = choice.service === "camera";
    let problem = "";
    if (![f.item,f.debit,f.lookup,f.receipt,f.balance].every(s=>/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(s)))
        problem = "Start names with a letter. Use up to 64 letters, numbers, hyphens or underscores.";
    else if (!form.checkValidity() || +f.stock < report().order.quantity)
        problem = "Use a whole stock count from "+report().order.quantity+" to 1,000,000.";
    else if (f.debit === f.lookup || (!camera && [f.debit,f.lookup].includes("return_books")))
        problem = "Each tool needs its own name.";
    else if (f.receipt === f.balance || [f.receipt,f.balance].includes("status"))
        problem = "Choose two different reply fields. The service reserves status.";
    el("error").textContent = problem;
    el("download").disabled = !!problem;
    el("json").textContent = el("command").textContent = "";
    if (problem) return;
    const seed = data[choice.service].config;
    const tools = {};
    for (const [name,tool] of Object.entries(seed.tools)) {
        if (tool.effect === "credit") tools[name] = tool;
        else tools[f[tool.effect]] = {...tool,reply:{[f.receipt]:"receipt",[f.balance]:"remaining"}};
    }
    const state = {...seed.state};
    delete state[report().order.item];
    if (Object.hasOwn(state,f.item)) {
        el("error").textContent = "This inventory already includes that item.";
        el("download").disabled = true;
        return;
    }
    draft = {state:{...state,[f.item]:+f.stock},tools};
    el("json").textContent = JSON.stringify(draft,null,2);
    el("command").textContent = "winnilab-service service.json --item "+f.item+" --qty "+report().order.quantity+
        " --key "+report().order.key+" --fault "+choice.fault+" --policy "+choice.policy;
}
form.oninput=preview;
form.onsubmit=e=>{e.preventDefault();preview();if(!el("download").disabled)save("service.json",draft)};
draw();
