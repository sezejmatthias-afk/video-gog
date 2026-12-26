'use strict';
const draftKey=k=>'vg-draft/v3/'+k;
const persistent=f=>/^(new|brief|shot|plan|style|assistant|mix|note|lines)-form$/.test(f.id)&&!f.querySelector('[type=password]');
const pending=new WeakMap();
let resumed=new Set();
function draftStatus(f,msg){
 let label=$('.save-state',f);
 if(!label){label=document.createElement('div');label.className='save-state';f.append(label)}
 label.innerHTML=esc(msg)+' '+inline('舍弃草稿','forget',f.id);
}
function stash(f,key,values){
 if(!key||!f.dataset.dirty||(!main.contains(f)&&!popup.contains(f)))return;
 clearTimeout(pending.get(f));
 const id=draftId(key,f);
 const d={values:values||$$('input:not([type=file]):not([type=password]),select,textarea',f).map((n,i)=>[n.name,i,n.value,n.checked,n.selectionStart,n.selectionEnd,n.dataset.mentions]),
  rev:Number(f.dataset.base),hash:f.dataset.hash,mode:mode,at:Date.now(),key,form:f.id,attachments:f.id==='new-form'&&!!attachments.length};
 if(f.id==='shot-form')saveShared(f,d,id);
 if(f.id==='new-form'){rememberMode(f);d.modes=structuredClone(homeModes)}
 drafts.set(id,d);
 if(!persistent(f))return;
 try{local(draftKey(id),d);draftStatus(f,'草稿已存本机 · '+new Date().toLocaleTimeString('zh-CN')+(d.attachments?'　附件需重新选择':''))}
 catch{draftStatus(f,'本机存储不可用，请及时提交')}
}
function removeDraft(id){
 drafts.delete(id);resumed.delete(id);
 try{localStorage.removeItem('yx:'+draftKey(id))}catch{}
}
function resumeDraft(f,key){
 const id=draftId(key,f);
 if(!persistent(f))return drafts.get(id);
 const d=readDraft(id)||(f.id==='shot-form'?readDraft(key+f.id):null);
 if(!d||!Array.isArray(d.values))return;
 if(!drafts.has(id))resumed.add(id);
 draftStatus(f,(resumed.has(id)?'已恢复本机草稿':'本机草稿')+' · '+prettyDate(d.at)+(d.attachments&&!attachments.length?'　请重新选择附件':''));
 return d;
}
const homeDraft=readLocal(draftKey('homenew-form'),null);
if(homeDraft&&Object.hasOwn(startModes,homeDraft.mode))mode=homeDraft.mode;
main.addEventListener('input',e=>{
 const f=e.target.closest('form');if(!f||!persistent(f))return;f.dataset.dirty='1';
 const key=main.dataset.key;
 clearTimeout(pending.get(f));
 if(!f.dataset.pinned){f.dataset.pinned='1';stash(f,key)}
 pending.set(f,setTimeout(()=>stash(f,key),200));
});
function flushDrafts(){const modal=$('#popup #brief-form[data-dirty]');if(modal)stash(modal,modal.dataset.draftKey);for(const f of $$('form[data-dirty]',main))if(persistent(f))stash(f,main.dataset.key)}
window.addEventListener('pagehide',flushDrafts);
function thumbnail(s,t=s.start_ms){
 return '/api/p/'+P().id+'/thumb?'+new URLSearchParams({s:s.id,v:s.selected,t:Math.round(t),h:picture(s)?.sha256?.slice(0,14)});
}
async function deltaView(id,force){
 const previous=W.token,hashes=W.hashes;
 if(force||!previous||!hashes)return request('/api/p/'+id);
 const status=await api('stamp',undefined,id);
 if(status.token===previous||W.token!==previous||P()?.id!==id)return;
 const r=await api('sync',{token:previous,hashes},id);
 if(r.same||W.token!==previous||P()?.id!==id)return;
 function merge(prefix,old){
   const map=new Map([...old,...r[prefix]].map(x=>[x.id,x]));
   return Object.keys(r.hashes[prefix]).map(k=>map.get(k));
 }
 return {...r,project:{...(r.project||P()),shots:merge('s',P().shots)},jobs:merge('j',W.jobs)};
}
let syncTimer;
function startSync(now=false){
 clearTimeout(syncTimer);
 if(document.hidden)return;
 const running=W.jobs.some(j=>['running','queued'].includes(j.state));
 syncTimer=setTimeout(async()=>{
   if(!W.polling&&!document.hidden&&!W.dragging&&!popup.open&&!dialog.open&&!$('#notebook').open){
     W.polling=true;try{await pollJobs()}catch{}finally{W.polling=false}
   }
   startSync()
 },now?50:running?1400:W.jobs.some(j=>j.state==='scheduled')?5500:12000);
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)flushDrafts();startSync(true)});
window.addEventListener('focus',()=>startSync(true));
hooks.push(()=>startSync());

let modelProposal;
menus['restore-plan']=()=>edit({op:'restore_plan'});
menus['ask-model']=kind=>{
 const items=directorServices();
 if(kind==='plan'&&$('#plan-form[data-dirty]'))throw Error('请先点「保存方案草稿」，让模型使用新方向。');
 if(kind==='shot'&&$('#shot-form[data-dirty]'))throw Error('请先保存本镜改动。');
 const ask=$('#assistant-form textarea')?.value||'';
 pop('文本导演 · '+(kind==='shot'?S().id:'剧本分析'),(items.length?form('advice-form',
  opts('选择服务','provider',items.map(a=>[a.id,a.name+' · '+a.protocol]),services.defaults['文本'])+
  '<div id="advice-model-box">'+adviceModelSelect(items.find(a=>a.id===services.defaults['文本'])||items[0])+'</div>'+
  area('创作要求（可选）','question',ask)+input('','kind',kind,'hidden')+submit('预览请求内容')):hint('请先在设置中添加文本服务并选择模型。支持 Chat Completions 和 Responses。'))+
  actions(btn('配置文本模型','model-settings'))+hint('只有明确确认后才会请求一次。仅发送预览中的文字，不传视频、图片或音频。'));
};
menus['model-settings']=async()=>{popup.close();group='文本';selectedService='';await menus.settings()};
forms['advice-form']=async(f,v)=>{
 const shot=v.kind==='shot'?S().id:null;
 const a=await api('advisor',{provider:v.provider,model:v.model,rev:P().rev,question:v.question+(v.kind==='plan'&&$('#plan-form')?'\n拍摄方向 '+JSON.stringify(directionValues($('#plan-form'))):''),shot,span:shot?currentSpan():[]});
 modelProposal={token:a.token,rev:a.rev,shot};
 pop('核对模型请求',hint(a.protocol+' · '+a.destination+' · '+a.model+' · r'+a.rev)+
 '<p class="notice">1 次文本调用，费用未知，服务可能计费。请求将使用已配置的认证信息。</p>'+
 a.messages.map(m=>details(m.role==='user'?'发送的剧本文字':'导演指令','<pre>'+esc(m.content)+'</pre>',m.role==='user')).join('')+
 actions(primary('同意发送这次请求','send-advice'),btn('取消','close')));
};
menus['send-advice']=async()=>{
 const a=modelProposal;
 pop('导演分析中',hint('正在等待模型，最长约 55 秒。不会自动重发。'));
 const {result:r}=await api('advisor',{...a,confirm:true});
 const body=a.shot?'<p class="notice">'+esc(r.answer)+'</p>'+Object.entries(r.fields).map(([k,v])=>details(({camera:'运镜',action:'画面',sound:'声音'})[k],hint('当前 · '+S()[k])+hint('建议 · '+v),true)).join('')+
 actions(primary('仅保留讨论','keep-advice'),Object.keys(r.fields).length&&!S().locked&&!S().approved?btn('采纳并更新本镜文稿','keep-advice','rewrite'):''):
 r.settings.map(x=>hint(x.name+' · '+x.value)).join('')+r.beats.map(x=>details(x.title+' · '+seconds(x.length_ms)+' 秒',hint(x.action)+hint(x.camera)+hint(x.sound)+hint(x.reason),true)).join('')+
 actions(primary('采用为待审方案','keep-advice'),btn('保留原稿','close'));
 pop('导演建议 · '+r.source,body);
};
menus['keep-advice']=async mode=>{
 const a=modelProposal;
 await api('advisor',{...a,adopt:true,rewrite:mode==='rewrite'});
 if(a.shot)clearForm($('#assistant-form'));else W.tab='brief';
 popup.close();await pollJobs(true);toast(a.shot?'本镜建议已保存':'已加入可编辑方案，还未建立分镜');
};

function queueFields(){
 const c=activeService();
 return pair(select('本批最大并发','parallel',[1,2,3,4],1),input('预算上限 · 元（选填）','budget','','number','min=0 step=.01'))+
 (c.protocol!=='Mock'?check('允许按原任务编号自动查结果并取回视频，最长 6 小时','autopoll'):'')+
 input('本地开始时间 · 留空立即执行','after','','datetime-local')+actions(inline('今晚 23 点','tonight'),inline('立即排队','tonight','clear'))+
 hint('单价 '+(c.protocol==='Mock'?'0':c.price??'未知')+' 元 / 秒。设置上限后，单价未知或超预算会阻止提交。请保持电脑与服务运行，过期 6 小时自动停止。远程任务查到结果后释放名额，可单独授权自动查询。');
}
menus.tonight=k=>{
 const d=new Date();d.setHours(23,0,0,0);if(d<Date.now())d.setDate(d.getDate()+1);
 $('#batch-form [name=after]').value=k?'':new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
};
function queueControls(j){
 if(!j.batch)return '';
 const info=chip('并发 '+j.batch.parallel+' · 本批预估 '+(j.batch.estimate?j.batch.estimate+' 元':'未知'));
 if(['scheduled','queued'].includes(j.state))return info+btn('取消排队','queue-cancel',j.id);
 if(j.state==='failed'&&!j.remote_id&&!j.uncertain&&!j.restored_receipt)return info+btn('回到本镜重新预检','retry-shot',j.id);
 return info;
}
menus['queue-cancel']=async id=>{await api('queue',{job:id,rev:P().rev});await pollJobs(true)};
menus['retry-shot']=async id=>{
 const j=W.jobs.find(a=>a.id===id),c=j.snapshot.parameters;
 restoreVideoModel(c);
 generationMode=c.mode;await openProject(P().id,'generate',j.shot);
 toast('已定位失败镜头。请核对服务、参数与当前文稿，再单独预检。');
};

function moveInside(delta){
 const index=focusShots().indexOf(S())+delta;
 if(index<0||index>=focusShots().length)return toast('已到本集边界');
 return edit({op:'track',track:'order',episode:focusedEpisode(),shot:S().id,to:index});
}
function draftLinks(){
 const list=[];
 try{
   for(const k of Object.keys(localStorage)){
     if(!k.startsWith('yx:'+draftKey('')))continue;
     const d=readLocal(k.slice(3),null);if(!d?.key||d.key==='home')continue;
     const p=W.projects.find(p=>d.key.startsWith(p.id));if(!p)continue;
     const location=d.key.slice(p.id.length);
     const tab=stages.find(t=>location.startsWith(t[0]));
     if(tab||location==='options')list.push({p,d,tab:tab?.[0]||'options',shot:tab?location.slice(tab[0].length):''})
   }
 }catch{}
 return list.length?`<section class="recent-drafts">${list.sort((a,b)=>b.d.at-a.d.at).slice(0,3).map(({p,d,tab,shot})=>inline('找回草稿 · '+p.title+'　'+shot+'　'+prettyDate(d.at),'continue-draft',[p.id,tab,shot,d.form].join('/'))).join('')}</section>`:''
}
menus['continue-draft']=async value=>{
 const [id,tab,shot,f]=value.split('/');
 if(shot)local('episode:'+id,'');
 if(f==='assistant-form')W.drawer=true;
 await openProject(id,tab==='options'?'brief':tab,shot);
 if(tab==='options')menus['project-options']();
 const n=document.getElementById(f);if(n){for(let a=n.closest('details');a;a=a.parentElement?.closest('details'))a.open=true;n.scrollIntoView({block:'center'})}
};
function restoreModal(){
 const f=$('#brief-form',popup);if(!f||!P())return;
 const k=P().id+'options';f.dataset.draftKey=k;f.dataset.base=P().rev;
 const d=resumeDraft(f,k);if(!d)return;
 const nodes=$$('input,select,textarea',f);
 for(const [name,i,v,checked] of d.values){const n=nodes[i];if(n&&n.name===name){n.value=v;n.checked=checked}}
 f.dataset.dirty='1';
 if(d.rev!==P().rev){
   f.dataset.base=d.rev;
   f.insertAdjacentHTML('afterbegin',`<div class="notice">草稿基于 r${d.rev}，请核对当前 r${P().rev} 后再保存。${details('当前项目资料',Object.keys(fields(f)).map(k=>hint(k+' · '+P()[k])).join(''))}${btn('已核对，继续编辑','rebase-info')}</div>`)
 }
}
popup.addEventListener('input',e=>{
 const f=e.target.closest('#brief-form');if(!f)return;
 f.dataset.dirty='1';stash(f,f.dataset.draftKey)
});
menus['rebase-info']=()=>{const f=$('#brief-form',popup);f.dataset.base=P().rev;f.querySelector('.notice')?.remove();stash(f,f.dataset.draftKey)};
