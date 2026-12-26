'use strict';
// A separate dialog keeps the original editor, selection and files mounted.
(()=>{
 const panel=$('#notebook'), el=id=>document.getElementById('nt-'+id);
 const kinds=['笔记','软件建议','灵感'], tempKey='vg-notebook-draft';
 const buttons={
   pin:'M9 3h6l-1 7 4 4v1H6v-1l4-4zM12 15v6',
   bin:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',
   export:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
   find:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0zm-2 5 6 6',
   close:'M6 6l12 12M18 6 6 18',plus:'M5 12h14M12 5v14',
   chat:'M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1h-9l-6 4v-4H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM8 9h8M8 12h5',
   tick:'M4 12l5 5L20 6',list:'M4 6h16M4 12h16M4 18h16',back:'M19 12H5m6-6-6 6 6 6',
   link:'M7 14a5 5 0 0 1 0-7l3-3a5 5 0 0 1 7 0M17 10a5 5 0 0 1 0 7l-3 3a5 5 0 0 1-7 0M9 15l6-6'
 };
 const svg=k=>`<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${buttons[k]}"/></svg>`;
 const action=(k,name,glyph='',cls='',label=true)=>`<button type="button" class="nt-btn ${cls}" data-nt="${k}" title="${name}" aria-label="${name}">${glyph?svg(glyph):''}${label?name:''}</button>`;
 const only=(k,label,glyph)=>action(k,label,glyph,'nt-icon',false);
 const uid=()=>crypto.randomUUID().replaceAll('-','');
 const blank=()=>({id:uid(),rev:0,title:'',body:'',kind:kinds[0],place:'',pinned:false,trashed:false,question:''});
 const nameOf=n=>n.title.trim()||n.body.trim().split('\n')[0].slice(0,64)||n.question.trim().slice(0,60)||'未命名笔记';
 const values=n=>({...n,pinned:!!n.pinned,trashed:!!n.trashed});
 let cur,turns=[],items=[],trash=false,view='edit',selected='',model='',lastFocus,from,task=null,revision=0,written=0;
 let timer,pendingRead,searchNo=0,busy=false,ticket=null,appendMark=null,saveFailed=false,focusBefore;
 const waiting=new Set();
 const browsing=()=>panel.open&&cur;
 const changed=()=>revision!==written;
 const hasContent=()=>cur&&(cur.rev||cur.title.trim()||cur.body.trim()||cur.question.trim());
 const origin=()=>W.page==='project'?[P()?.title,stages.find(t=>t[0]===W.tab)?.[1],S()?.id].filter(Boolean).join(' · ').slice(0,196):
    ({home:'工作台',settings:'模型与服务 · '+group,help:'使用说明',projects:'我的项目',jobs:'任务',library:'素材库'})[W.page]||'工作台';
 const getBtn=k=>panel.querySelector('[data-nt="'+k+'"]');
 async function rpc(body,query=''){
   let r,data;
   const headers={'X-Drama-Request':'local'};
   try{
     r=await fetch('/api/notes'+query,body?{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(body)}:{headers});
     data=await r.json();
   }catch{throw Error('未收到本机工作台的回复。请检查服务后重新打开，模型请求不会自动重发。')}
   if(!r.ok){const err=Error(data.error||'本机操作未完成。');err.conflict=!!data.conflict;throw err}
   return data;
 }
 function status(s,ok=false){
   el('state').innerHTML=(ok?svg('tick'):'')+esc(s);
 }
 function alertNote(s,actions=''){
   const bar=el('info');
   bar.hidden=!s;bar.innerHTML=s?`<span>${esc(s)}</span><div>${actions}</div>`:'';
 }
 function failed(error){
   if(!panel.open)return;
   const choices=error.conflict?action('duplicate','另存副本')+action('reload','重读本机版本'):saveFailed?action('save','重试保存')+action('download','导出草稿'):'';
   alertNote(error.message,choices+(saveFailed&&cachedDraft()?.id===cur.id?action('stash','暂存到本窗口并关闭'):''));
 }
 function shell(){
   return `<header class="nt-head">
     ${action('list','笔记列表','list','nt-toggle',false)}
     <div class="nt-brand">${icon('notes')}<h2 id="notes-heading">随手记</h2><kbd>Alt+N</kbd></div>
     ${action('new','新建笔记','plus','nt-toggle',false)}
     <span id="nt-state" role="status">本机笔记</span>
     ${action('help','随手记说明','','nt-question',false)}${only('close','关闭随手记','close')}
   </header>
   <div id="nt-info" role="alert" hidden></div>
   <div class="nt-layout">
    <aside class="nt-side">
     ${action('new','新建笔记','plus','nt-primary')}
     <label class="nt-search">${svg('find')}<input aria-label="搜索笔记" id="nt-search" type="search" maxlength="160" autocomplete="off" placeholder="搜索标题、正文或分类"></label>
     <div class="nt-row" id="nt-count"></div>
     <div id="nt-items" aria-label="笔记列表"></div>
     <button class="nt-btn nt-bin" type="button" data-nt="bin"></button>
    </aside>
    <section class="nt-work" aria-label="当前笔记">
     <div class="nt-top">
      <div class="nt-tabs">${action('edit','写笔记')+action('talk','AI 讨论','chat')}</div>
      <div class="nt-tools">${only('pin','置顶笔记','pin')+only('download','导出 Markdown','export')+only('trash','移入回收站','bin')+action('restore','恢复')}</div>
     </div>
     <div id="nt-edit">
      <div class="nt-tags">${kinds.map(k=>`<button type="button" data-nt="kind" data-kind="${k}">${k}</button>`).join('')}</div>
      <input id="nt-title" maxlength="120" aria-label="笔记标题" placeholder="标题（选填）" autocomplete="off">
      <textarea id="nt-body" maxlength="50000" aria-label="笔记正文" placeholder="记下想法、待改进的地方，或一个故事灵感…" spellcheck="false"></textarea>
      <div class="nt-row nt-meta"><button class="nt-btn" type="button" data-nt="place"></button><span id="nt-size"></span></div>
      <div class="nt-end">${action('undo','撤回追加')+action('talk','和 AI 讨论','chat','nt-primary')}</div>
     </div>
     <div id="nt-chat" hidden>
      <div id="nt-models"></div>
      <details id="nt-context"><summary></summary><p></p></details>
      <div id="nt-thread" aria-label="讨论记录" aria-live="polite"></div>
      <div id="nt-ask">
       <div class="nt-ideas">${action('structure','梳理思路')+action('suggest','整理成修改建议')+action('challenge','还有哪些问题')}</div>
       <textarea id="nt-question" aria-label="讨论问题" placeholder="想和 AI 讨论什么？" maxlength="4000" rows="2"></textarea>
       <div class="nt-row"><label><input id="nt-include" type="checkbox" checked>带上最近对话</label>${action('preview','预览发送','chat','nt-primary')}</div>
      </div>
     </div>
     <section id="nt-confirm" hidden></section>
     <section id="nt-help" hidden>
       <h3>随手记使用说明</h3>
       <p>按 Alt+N 或点「随手记」随时打开。点「新建笔记」直接写，标题留空会用正文首行。编辑会自动保存到本机，按 Ctrl+S 也能保存。Esc 返回先前的操作。</p>
       <p>选择「软件建议」可以记下改动。点「标记当前位置」会在本机记录当前页面或项目和镜号。用左侧搜索、置顶或导出 Markdown。误删可在回收站恢复。</p>
       <p>点「AI 讨论」，选已配置的文本模型，输入问题并点「预览发送」。核对本条笔记、问题、可选历史和服务商，确认后请求一次，可能计费。位置标记与项目文件不会随请求发送。</p>
       <p>点「追加到笔记」保留满意的回复。笔记与讨论跨项目保存，独立于项目备份。长笔记可摘出相关段落新建一条讨论。</p>
       ${action('edit','返回笔记','back')}
     </section>
    </section>
   </div>`;
 }
 function paintList(){
   const rows=items.filter(n=>!!n.trashed===trash);
   el('count').textContent=(trash?'回收站':el('search').value?'搜索结果':'全部笔记')+' · '+rows.length;
   getBtn('bin').innerHTML=trash?svg('back')+'返回全部笔记':svg('bin')+'回收站';
   el('items').innerHTML=rows.map(n=>`<button class="nt-item" type="button" data-nt="open" data-id="${esc(n.id)}" aria-pressed="${n.id===cur?.id}">
     <strong>${n.pinned?svg('pin'):''}${esc(n.title)}</strong>
     ${n.excerpt&&!n.excerpt.startsWith(n.title)?`<span>${esc(n.excerpt)}</span>`:''}
     <small><i>${esc(n.kind)}</i>${esc(prettyDate(n.updated))}</small>
   </button>`).join('')||`<p class="nt-empty">${el('search').value?'没有找到匹配的笔记':trash?'回收站是空的':'写下第一条笔记后，<br>就能在这里找到它。'}</p>`;
 }
 async function list(){
   const seq=++searchNo,s=el('search').value;
   const data=await rpc(null,'?q='+encodeURIComponent(s));
   if(seq!==searchNo||!panel.open)return;
   items=data.items;paintList();
 }
 function put(item){
   ++searchNo;
   if(el('search').value){list().catch(failed);return}
   items=[item,...items.filter(n=>n.id!==item.id)].sort((a,b)=>b.pinned-a.pinned||b.updated.localeCompare(a.updated));
   paintList();
 }
 function cachedDraft(){
   try{return JSON.parse(sessionStorage.getItem(tempKey))}catch{return null}
 }
 function cache(){
   if(!cur||!changed())return;
   try{sessionStorage.setItem(tempKey,JSON.stringify(cur))}catch{}
 }
 function clearCache(){
   try{if(cachedDraft()?.id===cur?.id)sessionStorage.removeItem(tempKey)}catch{}
 }
 function dirty(){
   revision++;clearTimeout(timer);
   if(!hasContent()){written=revision;clearCache();status('本机笔记');return}
   cache();status('等待保存');
   timer=setTimeout(()=>flush().catch(failed),420);
 }
 async function persist(){
   while(changed()){
     const seq=revision, snapshot={...cur};
     status('保存中…');
     const saved=await rpc({op:'save',...snapshot});
     cur.rev=saved.rev;written=seq;put(saved.item);
     if(changed())cache();else clearCache();
     if(saveFailed)alertNote('');
     saveFailed=false;status('已保存到本机',true);refreshTools();
     try{local('note-id',cur.id)}catch{}
   }
 }
 async function flush(){
   clearTimeout(timer);
   if(!task&&changed())task=persist().catch(e=>{status('未保存');saveFailed=true;throw e}).finally(()=>{task=null});
   if(task)await task;
   if(changed())await flush();
 }
 function refreshTools(){
   const bin=cur.trashed;
   const pin=getBtn('pin');
   pin.hidden=bin;pin.setAttribute('aria-pressed',String(cur.pinned));
   pin.title=cur.pinned?'取消置顶':'置顶笔记';pin.setAttribute('aria-label',pin.title);
   getBtn('trash').hidden=bin||!cur.rev;getBtn('restore').hidden=!bin;
   getBtn('undo').hidden=!appendMark||bin;
   getBtn('download').disabled=!hasContent();
   el('size').textContent=[...cur.body].length+' 字';
   getBtn('place').innerHTML=svg('link')+'<span>'+esc(cur.place||'标记当前位置')+'</span>'+(cur.place?' ×':'');
   getBtn('place').title=cur.place?'取消标记 · '+cur.place:'仅在本机记录 '+from;
   getBtn('place').disabled=bin;
   panel.querySelectorAll('[data-nt=kind]').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.kind===cur.kind));b.disabled=bin});
   el('title').readOnly=el('body').readOnly=bin;
   el('body').placeholder=cur.kind==='软件建议'?'在哪一步碰到了什么问题？你希望软件怎么改？':'记下想法、待改进的地方，或一个故事灵感…';
 }
 function focusNote(){
   const field=el('body');field.focus({preventScroll:true});field.setSelectionRange(field.value.length,field.value.length);
 }
 function show(next){
   view=next;
   if(next!=='confirm')ticket=null;
   for(const mode of ['edit','chat','confirm','help'])el(mode).hidden=mode!==next;
   panel.classList.remove('nt-browse');
   getBtn('edit').setAttribute('aria-pressed',String(next==='edit'));
   getBtn('talk').setAttribute('aria-pressed',String(['chat','confirm'].includes(next)));
   panel.querySelector('.nt-tools').hidden=next==='confirm';
   if(next==='chat')drawChat();
 }
 function selectNote(n,history=[],mode='edit'){
   cur=values(n);turns=history;appendMark=null;written=revision=0;saveFailed=false;ticket=null;
   el('title').value=n.title;el('body').value=n.body;el('question').value=n.question;
   el('include').checked=true;
   refreshTools();paintList();show(mode);status(n.rev?'已保存到本机':'本机笔记',!!n.rev);
   alertNote('');
   if(cur.rev)try{local('note-id',n.id)}catch{}
   if(mode==='edit')focusNote();
   watch();
 }
 async function loadNote(id,mode='edit'){
   const data=await rpc(null,'?id='+encodeURIComponent(id));
   selectNote(data.note,data.turns,mode);
 }
 async function newNote(){
   trash=false;el('search').value='';await list();selectNote(blank());
   el('items').scrollTop=0;
 }
 function watch(){
   clearTimeout(pendingRead);
   if(!browsing()||!turns.some(t=>t.state==='waiting')||waiting.has(cur.id))return;
   const id=cur.id;
   pendingRead=setTimeout(async()=>{
     if(!browsing()||cur.id!==id)return;
     try{const data=await rpc(null,'?id='+id);if(browsing()&&cur.id===id){applyReply(data);watch()}}catch(e){failed(e)}
   },2000);
 }

 const isWaiting=()=>waiting.has(cur.id)||turns.some(t=>t.state==='waiting');
 function drawModels(){
   const choices=directorServices(),cfg=choices.find(c=>c.id===selected)||choices.find(c=>c.id===services.defaults['文本'])||choices[0];
   const none=!cfg;
   const off=isWaiting()||cur.trashed;
   el('ask').hidden=cur.trashed;
   el('question').readOnly=off;
   getBtn('preview').disabled=off||none;
   el('include').disabled=off;
   panel.querySelectorAll('.nt-ideas button').forEach(b=>b.disabled=off);
   if(none){
     const reason=popup.open||dialog.open?'关闭当前操作后，在「设置 → 文本」添加服务。':'添加文本模型后即可讨论，笔记仍会保存。';
     el('models').innerHTML=`<div class="nt-config">${reason}${popup.open||dialog.open?'':action('settings','配置文本模型')}</div>`;
     return;
   }
   selected=cfg.id;
   const ids=modelIds(cfg);if(!ids.includes(model))model=cfg.model;
   el('models').innerHTML=`<div class="nt-selects">${opts('文本服务','nt-provider',choices.map(c=>[c.id,c.name]),selected)}${opts('本次模型','nt-model',ids.map(n=>[n,n]),model)}</div>`;
 }
 function drawChat(){
   drawModels();
   const c=el('context');
   c.open=false;$('summary',c).textContent='本次笔记 · '+nameOf(cur);
   $('p',c).textContent=cur.body||'没有正文，可直接提问。';
   const thread=el('thread');
   const pending=isWaiting();
   thread.innerHTML=turns.map(t=>`<div class="nt-msg nt-user"><div>${esc(t.question)}</div></div>${t.state==='waiting'?'':`<div class="nt-msg nt-reply ${t.state==='done'?'':'nt-error'}" data-round="${t.id}">
    <small>${esc(t.service)} · ${esc(t.model)}　${esc(prettyDate(t.stamp))}${t.usage!=null?' · '+t.usage+' token':''}</small>
    <div>${esc(t.answer)}</div>
    ${t.state==='done'?`<footer>${action('copy','复制回复')}${cur.trashed?'':action('append','追加到笔记','plus')}</footer>`:''}
    </div>`}`).join('')+(pending?'<p class="nt-wait" role="status">正在等待回复… 可以关闭随手记，稍后回来查看。</p>':'');
   if(!turns.length&&!pending){
     thread.innerHTML=`<div class="nt-intro">${svg('chat')}<strong>想从哪里聊起？</strong><p>仅讨论当前笔记。你可以先选一个问题，再改成自己的说法。</p></div>`;
   }
   thread.scrollTop=thread.scrollHeight;
 }
 function ask(text){
   if(cur.question.trim()&&!confirm('将替换输入框中未发送的问题，继续吗？'))return;
   cur.question=el('question').value=text;dirty();refreshTools();el('question').focus();
 }
 async function preview(){
   if(isWaiting()||cur.trashed)return;
   if(!cur.question.trim()){el('question').focus();throw Error('先写下你想讨论的问题，或选择上方的提问方式。')}
   await flush();
   const result=await rpc({op:'preview',id:cur.id,rev:cur.rev,provider:selected,model,include:el('include').checked});
   const labels={system:'讨论规则',assistant:'此前回复',user:'此前问题'};
   ticket=result.token;
   el('confirm').innerHTML=`<h3>核对本次发送内容</h3>
    <div class="nt-dest"><strong>${esc(result.service)} · ${esc(result.model)}</strong><p>${esc(result.protocol)}　${esc(result.destination)}</p></div>
    <div class="nt-preview">${result.messages.map((m,i)=>`<details ${i===result.messages.length-1?'open':''}><summary>${i===result.messages.length-1?'当前笔记与问题':labels[m.role]}</summary><p>${esc(m.content)}</p></details>`).join('')}</div>
    <div class="nt-limit">含 ${result.rounds} 轮历史，仅发送以上文字。请求 1 次，费用以服务商为准。</div>
    <div class="nt-row">${action('talk','返回修改','back')+action('send','确认发送','','nt-primary')}</div>`;
   show('confirm');el('confirm').querySelector('[data-nt=talk]').focus();
 }
 function applyReply(data){
   if(!browsing()||cur.id!==data.note.id)return;
   turns=data.turns;
   if(!changed()&&!task&&cur.rev+1===data.note.rev&&data.note.question===''&&
       ['title','kind','body','place','pinned','trashed'].every(k=>cur[k]===values(data.note)[k])){
     cur.rev=data.note.rev;cur.question=el('question').value='';
   }
   if(data.item)put(data.item);
   const last=turns.at(-1);
   if(last?.state==='done'&&data.note.rev===cur.rev&&data.note.question&&cur.question===data.note.question&&last.question===cur.question.trim()){
     cur.question=el('question').value='';dirty();
   }
   if(view==='chat')drawChat();
   refreshTools();
 }
 async function deliver(id,token){
   try{
     const data=await rpc({op:'send',id,token,confirm:true});
     waiting.delete(id);
     if(browsing()&&cur.id===id){applyReply(data);watch()}
     else if(browsing())put(data.item);
   }catch(e){
     waiting.delete(id);
     if(browsing()&&cur.id===id){
       if(view==='chat')drawChat();refreshTools();failed(e);
       try{const data=await rpc(null,'?id='+id);applyReply(data);watch()}catch{}
     }else toast(e.message,true);
   }
 }
 function append(t){
   const before=cur.body,after=before+(before?'\n\n':'')+t.answer;
   if(after.length>50000)throw Error('正文放不下完整回复。请复制需要的段落，或新建一条笔记。');
   cur.body=el('body').value=after;appendMark={before,after};dirty();refreshTools();show('edit');focusNote();el('body').scrollTop=el('body').scrollHeight;
 }
 function download(){
   const text=['# '+nameOf(cur),cur.kind+(cur.place?' · '+cur.place:''),cur.body,cur.question?'未发问题\n\n'+cur.question:''];
   if(turns.length)text.push('## 讨论记录');
   for(const t of turns)text.push('### 我',t.question,'### '+t.service+' · '+t.model,t.answer||'等待回复');
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob(['\uFEFF'+text.filter(Boolean).join('\n\n')+'\n'],{type:'text/markdown;charset=utf-8'}));
   a.download='随手记-'+nameOf(cur).slice(0,65).replace(/[\\/:*?"<>|\u0000-\u001f]/g,'-')+'.md';a.click();
   setTimeout(()=>URL.revokeObjectURL(a.href),3000);
 }
 function dismiss(){
   const focus=lastFocus;
   panel.close();clearTimeout(pendingRead);++searchNo;ticket=null;cur=null;turns=[];items=[];panel.innerHTML='';
   if(focus?.isConnected)focus.focus({preventScroll:true});
   startSync(true);
 }
 async function perform(k,b){
   if(!saveFailed)alertNote('');
   if(k==='download'){download();return}
   if(k==='help'){show('help');return}
   if(k==='list'){panel.classList.toggle('nt-browse');if(panel.classList.contains('nt-browse'))el('search').focus();return}
   if(k==='stash'&&saveFailed&&!task&&cachedDraft()?.id===cur.id){
     clearTimeout(timer);dismiss();toast('草稿仅保留在当前窗口，关闭窗口前请重试保存或导出。');return;
   }
   if(k==='close'){await flush();dismiss();return}
   if(k==='new'){await flush();await newNote();return}
   if(k==='open'){await flush();await loadNote(b.dataset.id);return}
   if(k==='save'){await flush();return}
   if(k==='duplicate'){
     clearTimeout(timer);clearCache();cur.id=uid();cur.rev=0;cur.trashed=false;turns=[];cur.title=(nameOf(cur).slice(0,109)+' · 副本');
     el('title').value=cur.title;dirty();await flush();show('edit');await list();return;
   }
   if(k==='reload'){
     if(!confirm('放弃本窗口未保存的修改并读取本机版本？'))return;
     clearTimeout(timer);const fresh=await rpc(null,'?id='+cur.id);clearCache();selectNote(fresh.note,fresh.turns);await list();return;
   }
   if(k==='bin'){trash=!trash;el('search').value='';await list();return}
   if(k==='restore'||k==='trash'){
     await flush();cur.trashed=k==='trash';dirty();await flush();
     trash=false;el('search').value='';await list();
     if(cur.trashed)selectNote(blank());else{refreshTools();show('edit')}
     return;
   }
   if(k==='edit'){show('edit');focusNote();return}
   if(k==='talk'){show('chat');if(!cur.trashed&&!isWaiting())el('question').focus();return}
   if(k==='settings'){
     await flush();dismiss();
     if(W.page==='help'&&helpOrigin?.page==='settings')menus['help-back']();
     if(W.page!=='settings')await safe(()=>menus.settings());
     else if(group!=='文本')toast('请选择「文本」类别配置模型。');
     return;
   }
   const t=turns.find(x=>x.id===Number(b?.closest('[data-round]')?.dataset.round));
   if(k==='copy'&&t){await navigator.clipboard.writeText(t.answer);b.textContent='已复制';return}
   if(cur.trashed)return;
   if(k==='append'&&t){append(t);return}
   if(k==='undo'&&appendMark&&cur.body===appendMark.after){
     cur.body=el('body').value=appendMark.before;appendMark=null;dirty();refreshTools();focusNote();return;
   }
   if(k==='preview'){await preview();return}
   if(k==='send'&&ticket&&!isWaiting()){
     const token=ticket;waiting.add(cur.id);show('chat');refreshTools();void deliver(cur.id,token);return;
   }
   if(k==='structure'){ask('请梳理这条笔记的要点，区分已经确定的内容和还需要想清楚的问题。');return}
   if(k==='suggest'){ask('请把想法整理成一条可直接交给开发者的软件修改建议，写清使用场景、当前问题、期望行为和验收步骤。不要补造事实。');return}
   if(k==='challenge'){ask('还有哪些问题可能被我忽略？请优先指出影响最大的两点，并给出具体改进办法。');return}
   if(k==='kind')cur.kind=b.dataset.kind;
   else if(k==='place')cur.place=cur.place?'':from;
   else if(k==='pin')cur.pinned=!cur.pinned;
   else return;
   dirty();refreshTools();
 }
 async function run(k,b){
   if(busy||!browsing())return;
   busy=true;
   // Freeze only while switching records or building a local preview. Sending runs separately.
   const lock=['close','open','new','duplicate','reload','restore','trash','preview','settings'].includes(k);
   const work=panel.querySelector('.nt-work');
   if(lock)work.inert=true;
   if(k==='bin')getBtn('bin').disabled=true;
   try{await perform(k,b)}catch(e){if(panel.open)failed(e);else toast(e.message,true)}
   finally{
     busy=false;
     if(k==='bin')getBtn('bin').disabled=false;
     if(lock){
       work.inert=false;
       if(browsing()&&view==='confirm')el('confirm').querySelector('[data-nt=talk]')?.focus({preventScroll:true});
       if(browsing()&&['open','new','reload','duplicate'].includes(k)&&view==='edit')focusNote();
     }
   }
 }
 panel.addEventListener('click',e=>{
   const b=e.target.closest('[data-nt]');
   if(b){e.preventDefault();void run(b.dataset.nt,b)}
 });
 panel.addEventListener('input',e=>{
   const id=e.target.id;
   if(id==='nt-search'){void list().catch(failed);return}
   if(!cur||cur.trashed||!['nt-title','nt-body','nt-question'].includes(id))return;
   const field=id.slice(3);cur[field]=e.target.value;
   if(field==='body')appendMark=null;
   dirty();refreshTools();
 });
 panel.addEventListener('change',e=>{
   if(e.target.name==='nt-provider'){selected=e.target.value;model='';drawModels()}
   if(e.target.name==='nt-model')model=e.target.value;
 });
 panel.addEventListener('cancel',e=>{e.preventDefault();void run(view==='confirm'?'talk':'close')});
 document.addEventListener('pointerdown',e=>{focusBefore=e.target.closest('[data-action=notes]')?document.activeElement:null},true);
 document.addEventListener('keydown',e=>{
   if(e.isComposing||e.repeat)return;
   if(e.altKey&&!e.ctrlKey&&!e.shiftKey&&e.code==='KeyN'){
     e.preventDefault();e.stopImmediatePropagation();
     if(panel.open)void run('close');else void menus.notes();
   }else if(panel.open){
     if(e.key==='F1'){e.preventDefault();void run('help')}
     if(e.ctrlKey&&e.code==='KeyS'){e.preventDefault();void run('save')}
     if(e.ctrlKey&&e.key==='Enter'&&view==='chat'&&!getBtn('preview').disabled){e.preventDefault();void run('preview')}
   }
 },true);
 window.addEventListener('pagehide',cache);
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&browsing()&&changed())void flush().catch(failed)});
 menus.notes=async()=>{
   if(panel.open||busy)return;
   busy=true;lastFocus=focusBefore||document.activeElement;focusBefore=null;from=origin();
   panel.innerHTML=shell();panel.classList.remove('nt-browse');panel.showModal();
   const body=panel.querySelector('.nt-layout');body.inert=true;
   try{
     trash=false;selected='';model='';
     await list();
     const draft=cachedDraft(),last=readLocal('note-id','');
     const restore=draft&&/^[a-f0-9]{32}$/.test(draft.id);
     if(restore){
       const stored=items.some(n=>n.id===draft.id)?await rpc(null,'?id='+draft.id):null;
       selectNote(draft,stored?.turns||[]);dirty();alertNote('已恢复本窗口尚未保存的草稿。');
     }else if(items.some(n=>!n.trashed&&n.id===last))await loadNote(last);
     else selectNote(blank());
   }catch(e){selectNote(blank());failed(e)}
   finally{body.inert=false;busy=false;focusNote()}
 };
})();
