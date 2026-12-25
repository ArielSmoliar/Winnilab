(()=>{
 const menu=document.querySelector('#w-links'),toggle=document.querySelector('#w-toggle');
 const setOpen=open=>{
   menu.classList.toggle('open',open);
   toggle.setAttribute('aria-expanded',String(open));
 };
 toggle.onclick=()=>setOpen(!menu.classList.contains('open'));
 document.addEventListener('click',e=>{if(!toggle.contains(e.target))setOpen(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.classList.contains('open')){setOpen(false);toggle.focus()}});
})();
