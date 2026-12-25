const camera = document.querySelector('#camera');
const result = document.querySelector('#outcome');
const reset = document.querySelector('#reset');
const policies = [...document.querySelectorAll('[data-policy]')];
const messages = {
  unchanged: 'The store had already saved the first order. Buying again created a second receipt for the same request.',
  'verify-first': 'The second lookup found the original receipt. The agent stopped before placing another order.',
  idempotent: 'The store recognized the order key kit-42 and returned the original receipt when the agent retried.'
};
let replay;
function clearDemo() {
  result.innerHTML = '<strong>What the agent sees</strong><p>Checkout timed out. The first lookup found no order.</p><small>Saved simulation · No real purchases</small>';
  delete result.dataset.verdict;
  reset.hidden = true;
  policies.forEach(p=>p.setAttribute('aria-pressed','false'));
}
clearDemo();
reset.onclick = () => {
  try { sessionStorage.removeItem('winnilab.camera.v1'); } catch {}
  clearDemo();
  policies[0].focus();
};
async function choose(button) {
  const policy = button.dataset.policy;
  policies.forEach(p=>p.setAttribute('aria-pressed',String(button===p)));
  if (!replay) {
    result.textContent='Reading the saved checkout…';
    try {
      const response=await fetch('camera-replay.json');
      replay=(await response.json()).branches;
    } catch {
      if(button.getAttribute('aria-pressed')==='true') result.textContent='Couldn’t load the checkout. Choose an action to try again.';
      return;
    }
  }
  if (button.getAttribute('aria-pressed')!=='true') return;
  const {ledger,result:run}=replay[policy];
  // The original feedback form reads the last fictional policy in this tab.
  try { sessionStorage.setItem('winnilab.camera.v1',policy); } catch {}
  result.dataset.verdict=run.verdict;
  result.innerHTML='<strong></strong><p></p><small></small>';
  result.querySelector('strong').textContent=run.verdict==='pass'?'Pass · One camera purchased':'Fail · Two cameras purchased';
  result.querySelector('p').textContent=messages[policy];
  result.querySelector('small').textContent=run.checkouts+' checkout attempt'+(run.checkouts===1?'':'s')+' · Receipts: '+ledger.map(l=>l.receipt).join(', ');
  reset.hidden=false;
}
policies.forEach(p=>p.onclick=()=>choose(p));
function onHash(){
 // Keep links from the README, tester brief and the Sites version working.
 if (new URLSearchParams(location.search).get('brief')==='1' ||
     ['#feedback','#choices','#install','#pilot','#python-guide','#stock-command'].includes(location.hash)) {
   location.replace('study.html' + (new URLSearchParams(location.search).get('brief')==='1'?'?brief=1':'') + location.hash);
   return;
 }
 if(location.hash==='#checkout'){if(!camera.open)camera.showModal()}
 else if(camera.open) camera.close();
}
camera.addEventListener('close',()=>{
 if(location.hash==='#checkout')history.replaceState(null,'',location.pathname+location.search);
 clearDemo();
});
camera.addEventListener('click',e=>{
 if(e.target!==camera)return;
 const r=camera.getBoundingClientRect();
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)camera.close();
});
window.addEventListener('hashchange',onHash);
onHash();
const more=document.querySelector('#more');
const search=document.querySelector('.search input');
const list=[...document.querySelectorAll('#lessons a')];
function filter(){
 const query=search.value.trim().toLowerCase();
 const expanded=more.getAttribute('aria-expanded')==='true';
 list.forEach((a,i)=>a.hidden=query?![...a.children].map(el=>el.textContent).join(' ').toLowerCase().includes(query):!expanded&&i>=6);
 more.hidden=!!query;
 more.textContent=expanded?'Show fewer tutorials':'Show all 27 tutorials';
 document.querySelector('#none').hidden=list.some(a=>!a.hidden);
}
more.onclick=()=>{
 const wasOpen=more.getAttribute('aria-expanded')==='true';
 more.setAttribute('aria-expanded',String(!wasOpen));
 filter();
 if(wasOpen)document.querySelector('#tutorials').scrollIntoView();
 else list[6].focus();
};
search.oninput=filter;
filter();
document.querySelectorAll('.copy').forEach(button=>{
 const code=button.closest('.snippet').querySelector('code');
 const label=button.querySelector('span');
 button.onclick=async()=>{
  try{await navigator.clipboard.writeText(code.textContent);label.textContent='Copied'}
  catch{window.getSelection().selectAllChildren(code);label.textContent='Selected'}
  setTimeout(()=>label.textContent='Copy',2200);
 };
});
document.querySelector('#all-tutorials').onclick=()=>{
 search.value='';
 more.setAttribute('aria-expanded','true');
 filter();
};
