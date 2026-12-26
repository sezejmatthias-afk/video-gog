'use strict';
async function safe(fn){
 if(W.busy)return;
 W.busy=true;
 try{await fn()}catch(e){
    if(popup.open){$('.inline-error',popup)?.remove();popup.insertAdjacentHTML('afterbegin',`<div class="inline-error notice">${esc(e.message)}</div>`)}
    else toast(e.message,true);
 }finally{W.busy=false}
}
document.addEventListener('click',e=>{
 const n=e.target.closest('[data-action]');if(!n)return;
 e.preventDefault();
 if(n.dataset.action==='notes')return menus.notes();
 safe(()=>menus[n.dataset.action](n.dataset.value||'',n));
});
document.addEventListener('submit',e=>{
 e.preventDefault();const f=e.target;
 safe(()=>forms[f.id](f,fields(f),e.submitter));
});
main.addEventListener('input',e=>{const f=e.target.closest('form');if(f)f.dataset.dirty='1'});
picker.addEventListener('change',()=>{
 const a=picker.files[0],u=W.upload;if(!a||!u)return;
 safe(async()=>{toast('导入 '+a.name);await uploadFile(a,u);if(u.kind==='master')W.tab='qc';render();toast('已导入 '+a.name)});
});
(async()=>{
 setupRail();
 try{
   const [h]=await Promise.all([request('/api/health'),refreshRecent(),views.init?.()]);
   $('#runtime-status').textContent=(h.media_ready?'本地就绪':'媒体工具待配置')+' · '+h.build;
   const id=query.get('project');
   if(id&&W.projects.some(p=>p.id===id))await openProject(id,undefined,query.get('paint')==='1'?query.get('frame')||undefined:undefined);
   else render();
   if(query.get('paint')==='1')await menus.paint();
   if(query.get('agent')==='1')await menus.agent('link');
   const help=query.get('help');
   if(help!==null){
     if(!id)history.replaceState(null,'','/');
     menus.help(guide.some(r=>r[0]===help)?help:guideStart);
   }
   if(query.get('notes')==='1'){history.replaceState(null,'',id?'/?project='+encodeURIComponent(id):'/');menus.notes()}
   startSync();
 }catch(e){main.innerHTML='<p class="loading">'+esc(e.message)+'</p>';console.error(e)}
})();
