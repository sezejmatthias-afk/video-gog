'use strict';
// Home uses explicit settings until the user asks for inference again.
let homeModes=homeDraft?.modes||{};
function rememberMode(f){
 const entry=homeModes[mode]={};
 for(const k of ['seconds','ratio']){
  const n=f.elements[k];
  if(n.dataset.fixed)entry[k]=n.value;
 }
}
function applyHomeMode(f,d){
 if(d?.modes)homeModes=d.modes;
 for(const [k,v] of Object.entries(homeModes[mode]||{})){
  if(!['seconds','ratio'].includes(k))continue;
  f.elements[k].value=v;f.elements[k].dataset.fixed='1';
 }
}
function inferHome(f){
 const {brief,ratio,seconds}=f.elements,t=brief.value;
 if(!ratio.dataset.fixed){
  if(/竖屏|9[:：]16/.test(t))ratio.value='9:16';
  else if(/横屏|16[:：]9/.test(t))ratio.value='16:9';
  else if(/方形|1[:：]1(?!\d)/.test(t))ratio.value='1:1';
 }
 if(seconds.dataset.fixed)return;
 const spans=[...t.matchAll(/(\d+(?:\.\d+)?)\s*(分钟|分(?:钟)?(?=\s*\d+秒)|秒)/g)];
 const picks=spans.map(m=>{
   const start=t.slice(0,m.index).slice(-20),end=t.slice(m.index+m[0].length,m.index+m[0].length+20);
   const explicit=/(?:总时长|总长度|总长|全片|全剧|片长|成片|整条|整片|总共|一共|共计|整部|目标时长|短片共|短剧共|片子共|全长)(?:的?时长)?[约为需是共计要达控制在：:，\s]*$/.test(start);
   const local=/(?:开头|片尾|结尾|最初|最后|前|后|第|镜头|镜|停留|暂停|停顿|转场|淡入|淡出|等待|持续|定格|倒数|等待|停|用时)[约为需是共计要达：:\s]*$/.test(start);
   const global=/(?:拍|做|制作|输出|生成)(?:一条|一段|一个|一部)?[约\s]*$/.test(start)||/^\s*(?:的)?(?:横屏|竖屏)?(?:短片|短剧|成片|影片|视频|全片)/.test(end);
   const value=m[2]==='秒'?+m[1]:60*Number(m[1])+(Number(end.match(/^\s*(\d+(?:\.\d+)?)\s*秒/)?.[1])||0);
   return {score:explicit?4:local?0:global?3:spans.length===1?1:0,value};
 }).filter(a=>a.score&&a.value>=.5&&a.value<=3600).sort((a,b)=>b.score-a.score);
 if(picks.length)seconds.value=picks[0].value;
}
menus['infer-home']=()=>{
 const f=$('#new-form');for(const k of ['ratio','seconds'])delete f.elements[k].dataset.fixed;
 inferHome(f);f.dataset.dirty='1';stash(f,'home');toast('已重新启用自动识别。');
};
const readDraft=id=>drafts.get(id)||readLocal(draftKey(id),null);
const shotIds=key=>['brief','generate','shots'].map(t=>key.replace(/(brief|generate|shots)(S\d+)$/,t+'$2')+'shot-form');
function draftId(key,f){
 if(f.id!=='shot-form')return key+f.id;
 const ids=shotIds(key);
 // Preserve separate pre-upgrade drafts until each has been explicitly handled.
 const pending=ids.filter(id=>readDraft(id));
 if(!pending.length)return ids[0];
 if(pending.length===1){
   const old=readDraft(pending[0]);
   if(!old.shared&&old.key!==key)return key+f.id;
   return pending[0];
 }
 return key+f.id;
}
function saveShared(f,d,id){
 const old=readDraft(id);
 const nodes=$$('input:not([type=file]):not([type=password]),select,textarea',f);
 const shared={...(old?.shared||{})};
 for(const a of d.values){
  const n=nodes[a[1]],r=n?.closest('[data-ref]');
  shared[r?r.dataset.ref+'/'+n.type:a[0]]=a;
 }
 d.shared=shared;
 if($('.ref-list',f)){
  d.referenceList=$$('[data-ref]',f).filter(n=>$('input',n).checked).map(n=>{
    const [key,v]=n.dataset.ref.split('@');
    return {id:key,version:+v,element:$('input[type=text]',n).value,primary:$('input[type=radio]',n).checked};
  });
 }else d.referenceList=old?.referenceList;
}
function restoreShared(f,d,nodes){
 for(const n of nodes){
  const r=n.closest('[data-ref]'),a=d.shared[r?r.dataset.ref+'/'+n.type:n.name];
  if(!Array.isArray(a))continue;
  if(n.type!=='radio')n.value=a[2];
  n.checked=a[3];
  if(a[4]!=null)n.setSelectionRange(a[4],a[5]);
  if(a[6])n.dataset.mentions=a[6];
 }
 f.dataset.dirty='1';
}
function mergedShot(f,visible){
 const d=readDraft(draftId(main.dataset.key,f)),data={};
 for(const [k,a] of Object.entries(d?.shared||{})){
  if(k.includes('/')||f.elements[k])continue;
  data[k]=['approved','mute'].includes(k)?a[3]:a[2];
 }
 if(d?.referenceList&&!$('.ref-list',f))data.refs=d.referenceList;
 return {...data,...visible};
}
function assertCleanShots(ids){
 const dirty=ids.filter(id=>shotIds(P().id+'brief'+id).some(k=>readDraft(k))||id===W.shot&&$('#shot-form[data-dirty]'));
 if(dirty.length)throw Error(dirty.join('、')+' 有未保存的修改，请先保存本镜或舍弃该草稿。');
}
function refreshRailTitle(){
 placeDirector();
 const n=$('.bread [data-action=director]');
 if(n)n.setAttribute('aria-expanded',String($('.desk')?.classList.contains('with-ai')));
}
menus['preview-variant']=id=>{
 const s=S(),v=s.variants.find(x=>x.id===id);
 if(!v)throw Error('候选不存在，请返回重新选择。');
 const [a,b]=trim(s,v);
 pop(s.id+' · 预览候选 '+v.id,`<video class="candidate-preview" controls preload="auto" src="${file(v.asset)}"></video>${hint(v.name+' · '+seconds(a)+' – '+seconds(b)+' 秒')}${actions(chip(s.selected===v.id?'当前选片':'正在预览，当前选片未变'),s.selected!==v.id&&!s.locked?primary('采纳 '+v.id,'adopt-variant',id):'',btn('返回生成页','close'))}`,true);
 const player=$('.candidate-preview',popup);
 player.currentTime=a/1000;
 player.ontimeupdate=()=>{if(!player.paused&&player.currentTime>=b/1000)player.pause()};
 player.onplay=()=>{if(player.currentTime<a/1000||player.currentTime>=b/1000)player.currentTime=a/1000};
};
popup.addEventListener('close',()=>{$$('video,audio',popup).forEach(n=>n.pause())});
menus['adopt-variant']=async id=>{
 assertCleanShots([S().id]);await edit({op:'select',shot:S().id,variant:id});
 menus.tab('shots');toast('已采纳 '+id+'，可撤销选片。');
};

// Journal operations always send the revision the editor displayed.
const versionTools=()=>`<div class="version-tools"><button type="button" data-action="history-edit" data-value="undo" aria-label="撤销项目编辑" title="撤销项目编辑 (Ctrl+Z)">↶</button><button type="button" data-action="history-edit" data-value="redo" aria-label="重做项目编辑" title="重做项目编辑 (Ctrl+Y)">↷</button>${inline('版本管理','versions')}</div>`;
const historyRequest=(op,extra={})=>api('history',{rev:P().rev,op,...extra});
function acceptProject(result){
 popup.close();loadProject(result);W.jobKey=jobKey(result);matchScene();render();
}
function requireSaved(){
 if($('#shot-form[data-dirty],#mix-form[data-dirty],#plan-form[data-dirty]',main))throw Error('当前页有未提交的修改，请先保存或舍弃草稿。');
}
menus['history-edit']=async op=>{
 requireSaved();
 const result=await historyRequest(op);acceptProject(result);toast((op==='undo'?'已撤销':'已重做')+' · r'+P().rev);
};
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.isComposing||e.repeat||W.page!=='project'||popup.open||dialog.open||$('#notebook').open||W.dragging||e.altKey||!e.ctrlKey||e.target.closest('input,textarea,select,[contenteditable]'))return;
 const key=e.key.toLowerCase();
 if(key!=='z'&&key!=='y')return;
 e.preventDefault();safe(()=>menus['history-edit'](key==='y'||e.shiftKey?'redo':'undo'));
});
function versionsDialog(h){
 const controls=actions(btn('撤销 · '+h.undo,'history-edit','undo'),btn('重做 · '+h.redo,'history-edit','redo'),btn('另存为新项目','fork'));
 const rows=h.named.map(x=>`<div class="report"><div class="row"><div><strong>${esc(x.name)}</strong>${hint('r'+x.rev+' · '+prettyDate(x.time))}</div>${actions(btn('对比当前','compare-version',x.id),inline('另存为','fork',x.id))}</div></div>`).join('');
 pop('版本管理 · '+P().title,controls+hint('输入框外按 Ctrl+Z 撤销、Ctrl+Y 重做。保留最近 '+h.limit+' 步项目编辑。导入素材或收到新候选会开启新的撤销记录。任务、素材文件和费用保持不变。')+
 form('save-version-form',input('给当前已保存的版本命名','name','','text','maxlength=90 required placeholder="例如 第一集粗剪"')+submit('保存命名版本'))+
 `<h3 class="gap">已保存版本</h3>${rows||hint('还没有命名版本。保存后可比较分镜、选片与片长，或恢复成独立副本。')}`);
}
menus.versions=async()=>versionsDialog(await api('history'));
forms['save-version-form']=async(f,v)=>{requireSaved();versionsDialog(await historyRequest('save',{name:v.name}));toast('已保存命名版本')};
menus['compare-version']=async id=>{
 const r=await historyRequest('compare',{version:id});
 pop('已存版本 → 当前项目',hint('片长 '+seconds(r.before)+' 秒 → '+seconds(r.after)+' 秒')+
  (r.changes.map(x=>`<p class="report">${esc(x)}</p>`).join('')||hint('分镜、片长和主要交付设置没有差异。'))+
  actions(btn('返回版本管理','versions'),btn('另存为新项目','fork',id),primary('恢复此版本','restore-version',id)));
};
menus['restore-version']=async id=>{
 requireSaved();
 if(!confirm('将当前工程切换到所选版本？当前内容可在版本管理中撤销。新增原文件与任务保留。'))return;
 acceptProject(await historyRequest('restore',{version:id}));await refreshRecent();toast('已恢复到新修订 r'+P().rev);
};
menus.fork=id=>{
 pop('另存为新项目',hint('复制已保存的项目、候选和本机素材。会创建一份完整备份，副本不会重复发送任务。')+
 form('fork-form',input('新项目名称','name',P().title.slice(0,88)+' · 副本','text','maxlength=100 required')+`<input type="hidden" name="version" value="${esc(id||'')}">`+submit('另存并打开')));
};
forms['fork-form']=async(f,v)=>{
 requireSaved();const r=await historyRequest('fork',v);
 popup.close();await refreshRecent();await openProject(r.id,'brief');toast('已打开独立副本。');
};

// Local diagnostics never contact a configured model server.
menus.diagnose=()=>{
 pop('环境检测',hint('正在检查本机工具、显卡、模型文件和磁盘空间…'));
 const page=$('#popup h2');
 request('/api/environment').then(r=>{
 if(!popup.open||$('#popup h2')!==page)return;
 pop('环境检测',hint('仅检查本机。模型文件存在不代表已经完成推理测试。')+
 r.rows.map(x=>`<div class="report"><div class="row"><strong>${esc(x.name)}</strong>${chip(x.ok?'就绪':'请检查',x.ok?'good':'warn')}</div>${hint(x.detail)}</div>`).join('')+actions(btn('重新检测','diagnose')));
 }).catch(e=>{if(popup.open&&$('#popup h2')===page)pop('环境检测',hint(e.message)+actions(btn('重新检测','diagnose'))) });
};
let inventoryRows=[],costRows=[],costFilter={ep:'',shot:''};
menus.inventory=async()=>{inventoryRows=(await api('inventory')).rows;menus['inventory-show']('all')};
menus['inventory-show']=k=>{
 const filters={all:['全部',()=>true],shared:['重复引用',a=>a.refs.length>1],same:['相同内容',a=>a.copies>1],idle:['未引用',a=>!a.refs.length],lost:['缺失',a=>a.missing]};
 const list=inventoryRows.filter(filters[k][1]);
 pop('素材检查',hint('统计当前项目。重复引用共用同一个文件。未引用素材仍可能用于历史版本或剪映，请保留原件。')+
 actions(...Object.entries(filters).map(([id,[name,test]])=>btn(name+' '+inventoryRows.filter(test).length,'inventory-show',id,id===k?'primary':'')))+
 (list.map(x=>`<div class="report"><div class="row"><strong>${esc(x.name)}</strong>${x.missing?chip('文件缺失','bad'):chip((x.size/1048576).toFixed(2)+' MB')}</div>${hint(x.refs.join('、')||'当前镜头未引用')}${hint(x.path)}${x.missing&&x.sha?btn('重新定位原文件','inventory-link',x.sha):''}</div>`).join('')||hint('此分类没有素材。')),true);
};
menus['inventory-link']=hash=>{popup.close();menus.relink(hash)};
menus.costs=async()=>{costFilter={ep:'',shot:''};costRows=(await api('charges')).rows;costDialog()};
function costDialog(){
 const {ep,shot}=costFilter,list=costRows.filter(r=>(!ep||ep===r.episode)&&(!shot||shot===r.shot));
 const options=(label,items)=>[['',label],...[...new Set(items)].map(x=>[x,x])];
 const sum=k=>(list.reduce((t,r)=>t+Math.round(Number(r[k]||0)*1e4),0)/1e4).toFixed(4).replace(/(\.\d{2})0{1,2}$/,'$1');
 const rows=list.map(r=>`<div class="report"><div class="row"><strong>${esc(r.episode)} · ${esc(r.shot)}　${esc(stateLabels[r.state]||r.state)}</strong>${r.mock?chip('本机 Mock','good'):inline(r.actual===''?'登记实付':'更正实付','cost-edit',r.id)}</div>
 ${hint(prettyDate(r.time)+' · '+r.id+'　预估 '+(r.estimate!==''?r.estimate+' 元':'待核价')+'　实付 '+(r.actual===''?'待核对':r.actual+' 元'))}</div>`).join('');
 pop('生成费用 · '+P().title,`<div id="cost-filter" class="form">${pair(opts('分集','ep',options('全剧',costRows.map(x=>x.episode)),ep),opts('镜号','shot',options('全部镜头',costRows.filter(x=>!ep||x.episode===ep).map(x=>x.shot)),shot))}</div>
 <div class="notice">${list.length} 条视频任务　已发起 ${list.filter(r=>r.sent).length} 次　已知预估 ¥${sum('estimate')}　已核实实付 ¥${sum('actual')}　待核对 ${list.filter(r=>r.actual==='').length} 条</div>
 ${hint('预估按各镜单价与计划秒数计算，含排队任务。实付按服务商账单手动核对，未知金额不计入合计。Mock 为 0 元。')}${rows||hint('此范围还没有视频生成任务。')}`,true);
}
popup.addEventListener('change',e=>{
 if(!e.target.closest('#cost-filter'))return;
 costFilter[e.target.name]=e.target.value;
 if(e.target.name==='ep')costFilter.shot='';
 costDialog();
});
menus['cost-edit']=id=>{
 const r=costRows.find(x=>x.id===id);
 pop('核对实付 · '+r.shot,hint('请对照服务商账单。留空会恢复为待核对。')+
 form('charge-form',input('实付金额（元）','amount',r.actual,'number','min=0 step=0.0001')+`<input type="hidden" name="job" value="${esc(id)}">`+actions(submit('保存实付'),inline('返回','cost-return'))));
};
menus['cost-return']=costDialog;
forms['charge-form']=async(f,v)=>{costRows=(await api('charges',{...v,rev:P().rev,previous:costRows.find(x=>x.id===v.job).actual})).rows;costDialog()};

// Show the proposed diff separately from an optional local pair of rendered previews.
let proposedEdit=null,planWatch=null;
function planInput(value=''){
 pop('导演改片 · 本机预览',hint('按镜头编号定位，可组合裁短、延长、换版和配乐淡出。只读取已保存的工程。')+
  form('timeline-request',area('输入修改要求','text',value,4)+hint('示例　第3镜缩短两秒，第5镜换用第二版，保留原来的对白，背景音乐在结尾逐渐减弱。')+
  actions(submit('核对修改范围'),inline('全剧修改','batch-edit'))));
}
menus['plan-open']=()=>planInput($('#assistant-form textarea')?.value||'');
menus['plan-text']=()=>{const text=$('#assistant-form textarea')?.value.trim();return text?previewChanges({text,fromDirector:true}):planInput()};
function bulkInput(data={}){
 pop('全剧修改',hint('按文本查找并替换，或统一人物的服装说明。保留已锁定、已复核的镜头。')+
 form('global-replace',opts('修改范围','field',[['costume','人物服装'],['character','角色'],['action','画面动作'],['scene','场景'],['camera','运镜'],['sound','声音'],['caption','对白字幕'],['prompt','补充提示词']],data.field||'costume')+
 input('人物名称或要查找的原文','who',data.who||'','text','required maxlength=150')+
 input('新服装说明或替换内容','value',data.value||'','text','required maxlength=120')+
 actions(submit('预览受影响的镜头'),inline('导演改片','plan-open'))));
}
menus['batch-edit']=()=>bulkInput();
forms['global-replace']=(f,v)=>previewChanges(v.field==='costume'?{...v,text:v.who+'的服装改为'+v.value}:{...v,mode:'replace'});
forms['timeline-request']=(f,v)=>previewChanges(v);
async function previewChanges(data){
 requireSaved();
 const request={...data,rev:P().rev,op:'preview'};
 const plan=await api('planning',request);
 proposedEdit={request:{...request,signature:plan.signature},plan,id:P().id};
 presentPlan();
}
function presentPlan(){
 const {plan:r,request:q}=proposedEdit;
 const cards=r.changes.map(a=>`<section class="change-row"><strong>${esc(a.id)}</strong><div>${esc(a.before||'空白')}</div><span>→</span><div>${esc(a.after)}</div></section>`).join('');
 pop('核对修改 · r'+q.rev,`<div class="row plan-summary"><b>全剧　${seconds(r.before)} 秒 → ${seconds(r.after)} 秒</b>${chip(r.changes.length+' 项修改')}</div>
 ${cards}${r.notes.map(t=>`<p class="notice">${esc(t)}</p>`).join('')}<div id="plan-watch"></div>
 ${actions(primary('确认应用全部修改','plan-apply'),r.video?btn('生成前后对比视频','plan-video'):'',inline('返回修改','plan-revise'))}
 ${hint('预览使用本机素材，不会提交模型任务。确认后以一个步骤保存，输入框外按 Ctrl+Z 可整组撤销。')}`,true);
}
menus['plan-revise']=()=>{const q=proposedEdit.request;q.field?bulkInput(q):planInput(q.text)};
menus['plan-apply']=async()=>{
 const {id,request:q,plan}=proposedEdit;
 if(id!==P().id)throw Error('项目已改变，请重新预览。');
 assertCleanShots(plan.changes.map(a=>a.id).filter(k=>/^S\d+$/.test(k)));
 const r=await api('planning',{...q,op:'apply'});
 if(q.fromDirector)clearForm($('#assistant-form'));
 acceptProject(r);proposedEdit=null;toast('已应用修改，可撤销本次全部改动。');
};
menus['plan-video']=async()=>{
 const {id,request:q}=proposedEdit;
 if(id!==P().id)throw Error('请在原项目中重新预览。');
 const {id:job}=await api('task',{...q,kind:'planpreview'});
 const region=$('#plan-watch'),button=$('[data-action=plan-video]',popup);button.disabled=true;
 clearTimeout(planWatch);
 const check=async()=>{
  if(!popup.open||!region.isConnected||P()?.id!==id)return;
  try{
   const record=(await request('/api/p/'+id)).jobs.find(j=>j.id===job);
   if(!popup.open||!region.isConnected)return;
   if(!record)throw Error('请到任务页查看结果。');
   if(record.state==='completed'){
    const player=(label,path)=>`<div><b>${label}</b><video controls playsinline preload="metadata" src="${file(path)}"></video></div>`;
    region.innerHTML=`<div class="plan-pair">${player('修改前',record.result.before)}${player('修改后',record.result.video)}</div>${actions(btn('同步播放','play-plan'),btn('暂停','pause-plan'),btn('切换试听','switch-plan'),dl('下载修改后预览',record.result.video))}`;
    $$('video',region)[0].muted=true;
    return;
   }
   if(record.state==='failed')throw Error(record.message);
   region.textContent='生成本机对比视频中，关闭窗口后可在任务中查看。'+record.message;
   planWatch=setTimeout(check,1200);
  }catch(e){region.textContent=e.message;button.disabled=false}
 };
 await check();
};
menus['play-plan']=async()=>{const pair=$$('#plan-watch video');for(const v of pair)v.currentTime=0;await Promise.all(pair.map(v=>v.play()))};
menus['pause-plan']=()=>$$('#plan-watch video').forEach(v=>v.pause());
menus['switch-plan']=()=>{const [a,b]=$$('#plan-watch video');a.muted=!a.muted;b.muted=!a.muted;toast('正在试听'+(a.muted?'修改后':'修改前'))};
popup.addEventListener('close',()=>clearTimeout(planWatch));

function placeDirector(){
 const head=$('.bread'),drawer=$('#director');
 if(!head||!drawer||W.page!=='project')return;
 const top=Math.max(12,Math.ceil(head.getBoundingClientRect().bottom)+7);
 drawer.style.setProperty('--drawer-top',Math.min(innerHeight*.42,top)+'px');
}
hooks.push(placeDirector);
window.addEventListener('resize',placeDirector);
window.addEventListener('scroll',placeDirector,{passive:true});
