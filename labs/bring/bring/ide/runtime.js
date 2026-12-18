"use strict";
window.ide = await (async function () {
  const saved = @SAVED@;
  const token = location.hash.slice(1);
  async function post(path, data) {
    const response = await fetch("/" + path, {method:"POST", headers:{
      "Content-Type":"application/json", "X-Winnilab-Token":token
    }, body: JSON.stringify(data)});
    if (response.status === 403) throw Error("Open the complete session URL printed by winnilab-ide.");
    const body = await response.json();
    if (!response.ok) throw Error(body.error || "Workspace request failed.");
    return body;
  }
  // Use the same sorted object keys and safe integer limits as the Python reports.
  function canonical(value, depth=0) {
    if (depth>32 || (typeof value==="number" && !Number.isSafeInteger(value))) throw Error("Unsupported JSON value.");
    if (Array.isArray(value)) return "[" + value.map(v=>canonical(v,depth+1)).join(",") + "]";
    if (value && typeof value==="object") return "{" + Object.keys(value).sort().map(
      key=>JSON.stringify(key)+":"+canonical(value[key],depth+1)).join(",") + "}";
    return JSON.stringify(value);
  }
  function getParent(config) {
    return saved.parents.find(parent=>canonical(parent.case)===canonical(config));
  }
  function getFork(parent, checkpoint, policy) {
    const match = saved.forks.find(f=>f.comparison.parent_digest===parent.digest &&
      f.checkpoint===checkpoint && f.policy===policy);
    if (!match) throw Error("That fork requires the local workspace.");
    return {format:"winnilab-ide/1",parent, ...match, branch:saved.reports[match.comparison.branch_digest]};
  }
  async function digest(report) {
    const {digest, ...data} = report;
    const bytes = new TextEncoder().encode(canonical(data));
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,"0")).join("");
  }
  async function checkSnapshot(item) {
    const {parent,branch,policy,checkpoint,comparison:c}=item;
    const point = parent.checkpoints[checkpoint];
    if (!point || typeof policy!=="string" || !Array.isArray(c.alignment)) return false;
    const expected = structuredClone(parent.case);
    const order = expected.orders[point.agent.index];
    const changed = order.policy===policy ? null : order.key;
    order.policy=policy;
    const keys = [...expected.orders.map(o=>o.key),null];
    const kinds = ["send","lookup","decide","retry","finish","summary"];
    const byId = r=>new Map(r.operations.map(op=>[op.id,op]));
    const left=byId(parent),right=byId(branch);
    const positions = id=>{
      const op = left.get(id) || right.get(id);
      return keys.indexOf(op.key)*kinds.length + kinds.indexOf(op.kind);
    };
    const ids = [...new Set([...left.keys(),...right.keys()])].sort((a,b)=>positions(a)-positions(b));
    const alignment = ids.map(id=>({id,status:!left.has(id)?"branch_only":!right.has(id)?"parent_only":
      canonical(left.get(id))===canonical(right.get(id))?"same":"changed"}));
    const comparison = {alignment,changed_order:changed,parent_digest:parent.digest,branch_digest:branch.digest,
      same_as_parent:parent.digest===branch.digest,matches_fresh:true,fresh_digest:branch.digest};
    if (canonical(comparison)!==canonical(c)) return false;
    return canonical(expected)===canonical(branch.case) &&
      canonical(point)===canonical(branch.checkpoints[checkpoint]) &&
      parent.digest===c.parent_digest && branch.digest===c.branch_digest &&
      parent.digest===await digest(parent) && branch.digest===await digest(branch);
  }
  const catalog = saved ? saved.catalog : await post("catalog",{});
  const api = {
    ...catalog,local:!saved,readOnly:false,
    async run(config) {
      const result = saved ? getParent(config) : await post("run",config);
      if (!result) throw Error("This configuration requires the local workspace.");
      api.readOnly=false;
      return result;
    },
    async fork(parent,checkpoint,policy) {
      return saved ? getFork(parent,checkpoint,policy) : post("fork",{parent,checkpoint,policy});
    },
    async verify(item) {
      if (item?.format!=="winnilab-ide/1" || !item.parent?.case || !item.branch?.case || !item.comparison) throw Error("Open a Winnilab IDE regression file.");
      if (!saved) return post("verify",item);
      const parent = getParent(item.parent.case);
      if (parent && saved.catalog.policies.includes(item.policy)) {
        const fresh = getFork(parent,item.checkpoint,item.policy);
        if (canonical(fresh)!==canonical(item)) throw Error("This file differs from the saved simulation.");
        api.readOnly=false;
        return fresh;
      }
      if (!await checkSnapshot(item)) throw Error("The saved reports or checkpoint do not match.");
      api.readOnly=true;
      return item;
    }
  };
  return api;
})();
