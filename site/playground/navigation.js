(()=>{
 const menu=document.querySelector('#w-links'),toggle=document.querySelector('#w-toggle');
 const setOpen=open=>{
   menu.classList.toggle('open',open);
   toggle.setAttribute('aria-expanded',String(open));
 };
 // Keep the expanded links immediately after the menu button in tab order.
 const compact=window.matchMedia('(max-width:940px)');
 const desktopAnchor=menu.previousElementSibling;
 function arrange(){
   setOpen(false);
   (compact.matches?toggle:desktopAnchor).after(menu);
 }
 arrange();
 compact.addEventListener('change',arrange);
 document.addEventListener('focusin',e=>{
   if(!toggle.contains(e.target)&&!menu.contains(e.target))setOpen(false);
 });
 toggle.onclick=()=>setOpen(!menu.classList.contains('open'));
 document.addEventListener('click',e=>{if(!toggle.contains(e.target))setOpen(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.classList.contains('open')){setOpen(false);toggle.focus()}});
})();
