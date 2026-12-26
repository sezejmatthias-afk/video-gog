'use strict';
let attachments=[], mode='story';
function recentRows(limit){
  return W.projects.slice(0,limit).map(p=>{
    const pos=readLocal(p.id),label=stages.find(([k])=>k===pos.tab)?.[1];
    return `<button class="project-card" data-action="open" data-value="${p.id}"><strong>${esc(p.title)}</strong><small>${esc(label?label+' '+(pos.shot||''):p.shots+' 镜')} · ${esc(prettyDate(p.updated))}</small><span>›</span></button>`;
  }).join('');
}
views.projects=()=>`<div class="wrap settings"><div class="topline">${inline('‹ 工作台','home')}${primary('新建项目','new')}</div><div class="row"><h1>我的项目 ${guideButton('projects')}</h1>${P()?actions(chip(P().title),btn('版本管理','versions'),btn('另存为','fork')):''}</div><div class="project-grid gap">${recentRows()||'暂无项目'}</div>${views.backups?.()||''}</div>`;
views.home=()=>`<div class="wrap home"><section class="home-hero">
<h1>今天想拍什么？</h1>
<div class="creation-modes">${Object.entries(startModes).map(([k,v])=>`<button data-action="start-mode" data-value="${k}" aria-pressed="${mode===k}">${v.label}</button>`).join('')}</div>
<form id="new-form" class="composer">
<textarea aria-label="制作要求" name="brief" rows="4" maxlength="50000" placeholder="${startModes[mode].hint}"></textarea>
<div class="files">${attachmentList()}</div>
<div class="composer-foot">
<input name="asset" type="file" hidden multiple accept=".txt,.md,.docx,.pptx,.pdf,.srt,video/*,audio/*,image/png,image/jpeg,image/webp">
<button type="button" class="btn attach" title="支持 TXT、MD、DOCX、PPTX、文字版 PDF 及影音素材" data-action="attach">${icon('clip')} 附件</button>
<label class="compose-ratio">画幅<select name="ratio" aria-label="画幅">${['9:16','16:9','1:1'].map(r=>`<option ${r===startModes[mode].ratio?'selected':''}>${r}</option>`).join('')}</select></label>
<label class="compose-ratio">时长<input name="seconds" type="number" min=".5" step=".1" max="3600" value="${mode==='transition'?3:60}" required>秒</label>
<button class="btn primary" type="submit">${startModes[mode].start}　→</button></div>
${guideButton('home')}${details('更多选项',`<div class="form">${inline('按文案重新识别画幅和时长','infer-home')}${input('项目名称（选填）','title','','text','maxlength=100')}${mode==='review'?check('按镜头拆分，先查看切点','detect'):check('直接进入手动分镜，保留原文','manual')}</div>`)}
</form>${draftLinks()}${W.projects.length?`<section class="home-recent"><div class="row"><h2>最近项目</h2>${inline('查看全部','projects')}</div><div class="project-grid">${recentRows(4)}</div></section>`:''}</section></div>`;
const attachmentList=()=>attachments.map((file,i)=>btn(file.name+' ×','remove-file',i)).join(' ');
menus.attach=()=>$('#new-form [name=asset]').click();
menus['remove-file']=i=>{attachments.splice(+i,1);$('.files').innerHTML=attachmentList()};
menus['start-mode']=k=>{
  if(k===mode||!Object.hasOwn(startModes,k))return;
  const f=$('#new-form'),v=fields(f);
  rememberMode(f);clearForm(f);mode=k;render();
  const n=$('#new-form');
  n.elements.brief.value=v.brief;n.elements.title.value=v.title;
  applyHomeMode(n);inferHome(n);n.dataset.dirty='1';stash(n,'home');
};
function takeFiles(arr){
  attachments.push(...arr);$('.files').innerHTML=attachmentList();
}
main.addEventListener('dragover',e=>{if($('#new-form'))e.preventDefault()});
main.addEventListener('drop',e=>{if($('#new-form')){e.preventDefault();takeFiles(e.dataTransfer.files)}});
main.addEventListener('change',e=>{if(e.target.matches('#new-form [name=asset]')){takeFiles(e.target.files);e.target.value=''}});
main.addEventListener('input',e=>{
 const n=e.target;
 if(n.matches('#new-form [name=ratio],#new-form [name=seconds]')){n.dataset.fixed='1';rememberMode(n.form)}
 if(n.matches('#new-form textarea'))inferHome(n.form);
 if(n.matches('[data-length]'))n.previousElementSibling.textContent=n.value+' 秒';
});
forms['new-form']=async(f,v)=>{
 const videos=attachments.filter(x=>/^video/.test(x.type)||/\.(mp4|mov|mkv|avi|webm|m4v)$/i.test(x.name));
 if(mode==='review'&&!videos.length){menus.attach();return}
 const manuscripts=[];
 for(const x of attachments){
  const ext=x.name.split('.').pop().toLowerCase();
  if(!['txt','md','pdf','docx','pptx'].includes(ext))continue;
  if(x.size>20971520)throw Error('单份剧本文档须在 20 MB 以内。');
  const content=['txt','md'].includes(ext)?await x.text():(await request('/api/manuscript/'+ext,x,true)).text;
  if(!content.trim())throw Error(x.name+' 没有可用文字。');
  manuscripts.push(content);
 }
 const script=manuscripts.join('\n')||v.brief;
 if(script.length>50000)throw Error('剧本超过 5 万字，请分集导入。');
 const title=v.title.trim()||(mode==='story'&&script.includes('车站')&&script.includes('十年')&&script.includes('信')?'雨停以后的信':'')||(mode==='review'?videos[0].name.replace(/\.[^.]+$/,''):script.trim().split(/[\n。！？]/)[0]).slice(0,36)||'未命名短剧';
 const info={title,brief:v.brief.slice(0,8000),mode:v.manual?'manual':mode,ratio:v.ratio,target_ms:ms(v.seconds),script:script===v.brief&&!v.manual&&script.length<8000?'':script};
 const r=await request('/api/projects',info);
 W.shot='';loadProject(r);
 const id=P().id;
 clearForm(f);homeModes={};const batch=attachments;attachments=[];
 W.page='project';W.tab=mode==='review'?'shots':'brief';render();
 await refreshRecent();
 let i=0;
 for(const a of [...videos,...batch.filter(x=>!videos.includes(x))]){
   if(/\.(txt|md|docx|pptx|pdf)$/i.test(a.name))continue;
   if(/\.srt$/i.test(a.name)){if(S())await importSrt(a);else toast('建立分镜并选片后，再到按台词查找导入 SRT。');continue}
   const kind=videos.includes(a)?'video':a.type.startsWith('audio')?'music':'image';
   if(kind==='video'&&!P().shots[i])await edit({op:'add_shot',title:a.name.slice(0,100)});
   const shot=kind==='video'?P().shots[i++].id:'';
   await uploadFile(a,{kind,id,shot,rev:P().rev});
 }
 await refreshRecent();await openProject(id,W.tab,P().shots[0]?.id);
 if(v.detect&&mode==='review')await menus.cuts();
};
function planPage(p){
 const entry=(item,i,k)=>`<div class="beat" data-type="${k}"><div class="row"><strong>${k==='beats'?String(i+1).padStart(2,'0')+'　'+esc(item.title):item.name}</strong>${check('采纳','use',item.use)}</div>
 ${k==='settings'?area('','value',item.value,2):`${area('画面动作','action',item.action,2)}<div class="trio">${input('运镜','camera',item.camera)}${input('声音','sound',item.sound)}${sec('镜长（秒）','length_ms',item.length_ms)}</div>`}
 ${hint(item.reason)}</div>`;
 return `<section class="panel"><div class="row"><h2>导演方案　${chip(p.plan.source||'本地 Mock')}</h2>${actions(btn('用模型拆剧本','ask-model','plan'),inline('修改项目资料','project-options'),p.prior_plan?inline('换回上份方案','restore-plan'):'')}</div>
 <p class="lead">${esc(p.brief||p.script.slice(0,200))}</p>
 ${form('plan-form',`${crewDirection(p)}<div class="plan-settings">${p.plan.settings.map((a,i)=>entry(a,i,'settings')).join('')}</div>
 <h3>剧情节拍 · 目标 ${seconds(p.target_ms)} 秒</h3><div class="plan-beats">${p.plan.beats.map((a,i)=>entry(a,i,'beats')).join('')}</div>
 <div class="sticky actions">${submit('确认方案，建立分镜')}${btn('确认并生成白模预演','plan-preview')}${btn('保存方案草稿','save-plan')}${hint('取消勾选可忽略建议。确认后仍需单独提交视频任务。')}</div>`)}</section>`;
}
function savePlan(f,confirm){
 const collect=key=>$$(`[data-type=${key}]`,f).map(el=>Object.fromEntries($$('input,textarea',el).map(n=>[n.name,n.name==='length_ms'?ms(n.value):n.name==='use'?n.checked:n.value])));
 return edit({op:'plan',confirm,direction:directionValues(f),settings:collect('settings'),beats:collect('beats')},f);
}
forms['plan-form']=f=>savePlan(f,true);
menus['save-plan']=()=>savePlan($('#plan-form'),false);
function projectOptions(){
 const p=P();
 return form('brief-form',input('项目名称','title',p.title)+pair(select('画幅','ratio',['16:9','9:16','1:1'],p.ratio),select('帧率','fps',[24,25,30],p.fps))+
 sec('目标时长（秒）','target_ms',p.target_ms)+area('制作目标','brief',p.brief)+area('剧本原文','script',p.script,6)+area('场景共用设定','style',p.style,2)+area('角色连续性','cast',p.cast,2)+
 check('加入并检查片头 AI 标识','ai_label',p.ai_label)+actions(submit('保存文稿'),btn('导出项目记录','project-card')));
}
menus['project-options']=()=>pop('剧本与项目资料',projectOptions());
forms['brief-form']=async(f,v)=>{await edit({op:'project',fields:{...v,fps:+v.fps,ai_label:!!v.ai_label,target_ms:ms(v.target_ms)}},f);await refreshRecent()};
function shotFields(s){
 return pair(input('集','episode',s.episode),input('场','scene_no',s.scene_no))+input('镜头名称','title',s.title)+area('画面动作 · 输入 @ 引用','action',s.action,2)+
 pair(input('角色','character',s.character),input('场景','scene',s.scene))+pair(input('运镜','camera',s.camera),input('声音设计','sound',s.sound))+
 pair(input('道具起态','prop_in',s.prop_in),input('道具尾态','prop_out',s.prop_out))+
 pair(sec('计划时长（秒）','length_ms',s.length_ms),input('说话人','speaker',s.speaker))+area('对白字幕','caption',s.caption,2);
}
function shotOps(s){
 return actions(btn('前移','move','-1'),btn('后移','move','1'),btn('插入','insert'),btn('拆分','split'),btn(s.locked?'解锁':'锁定','lock',s.id));
}
function board(s){
 const a=A(),pre=latestCompleted('animatic');
 return `<div class="panel"><div class="row"><h2>分镜表</h2>${chip(`${seconds(a.duration)} 秒 · 距目标 ${a.delta>0?'+':''}${seconds(a.delta)} 秒`)}</div>
 ${actions(primary('有声预演','task','animatic'),btn('加镜头','add-shot'),btn('按集场改写','rewrite'),btn('全剧修改','batch-edit'),inline('剧本与规格','project-options'),!P().shots.length?btn('用模型拆剧本','ask-model','plan'):'')}
 ${pre?details((pre.current?'播放':'旧版')+' · 预演文件',player(pre.result.video)+dl('保存预演',pre.result.video),pre.current):''}
 <div class="boards production-cards">${focusShots().map(t=>`<article class="board ${t.id===s?.id?'selected':''}"><button class="shot-label" data-action="select-shot" data-value="${t.id}">${crewPoster(t)}<small>${t.id} · ${esc(t.episode)} / ${esc(t.scene_no)} ${t.locked?'· 锁定':t.approved?'· 通过':''}</small><b>${esc(t.title)}</b><p>${esc(t.action)}</p><small class="crew-status">${esc(shotState(t))}</small></button>
 <label class="length"><span>${seconds(t.length_ms)} 秒</span><input aria-label="${t.id} 计划时长" data-length="${t.id}" type="range" min=".1" step=".1" max="${Math.max(20,t.length_ms/1000)}" value="${t.length_ms/1000}" ${t.locked?'disabled':''}></label>
 ${rowOf(t).issues.length?`<div class="warnings">${esc(rowOf(t).issues.join('　·　'))}</div>`:''}</article>`).join('')}</div>
 ${s?actions(btn('下一步 · 镜头生成','tab','generate')):''}</div>`;
}
views.brief=()=>{
 const p=P(),s=S();if(p.plan&&!p.plan.confirmed)return planPage(p);
 return `${s?crewBar():''}<div class="project-layout crew-layout">${board(s)}<section class="panel">${s?`<div class="row"><h2>${s.id} · 分镜文稿</h2>${inline('素材库','library')}</div>${form('shot-form',crewCopy(s)+details('分镜文稿 · 动作、运镜、对白',`<div class="form">${shotFields(s)}${area('补充提示词','prompt',s.prompt,2)}</div>`,true)+referenceFields(s)+actions(submit('保存本镜'),btn('导入 MP4','upload','video'),btn('临时对白','upload','voice')))}${shotOps(s)}${details('更多',actions(btn('本场关系','relations'),btn('导入配乐','upload','music'),btn('导出镜头卡','shot-card')))}`:projectOptions()}</section></div>`;
};
main.addEventListener('change',e=>{
 if(e.target.dataset.length)safe(()=>edit({op:'shot',shot:e.target.dataset.length,fields:{length_ms:ms(e.target.value)}}));
});
menus.insert=async()=>{const id=S().id;await edit({op:'insert',shot:id});W.shot=P().shots[P().shots.findIndex(s=>s.id===id)+1].id;render()};
menus.split=()=>pop('拆分 '+S().id,form('split-form',num('距本镜入点（秒）','at',dur(S())/2000,.04)+submit('拆分并引用原素材')));
forms['split-form']=(f,v)=>edit({op:'split',shot:S().id,at:ms(v.at)},f);
menus.lock=id=>edit({op:'lock',shot:id,value:!S().locked});
menus.rewrite=()=>pop('选择要续写或改写的分镜段落',form('rewrite-form',
 actions(...['本集','本场','本镜'].map(v=>btn(v,'scope',v)))+
 P().shots.map(s=>`<div data-para="${s.id}">${check(s.id+' '+s.episode+' '+s.scene_no+(s.approved||s.locked?' · 已保护':''),'on',s===S()&&!s.locked&&!s.approved,s.locked||s.approved?'disabled':'')}${area('','t'+s.id,s.action,2)}</div>`).join('')+
 area('仅续写时填写，追加到所选段落','more','',2)+submit('核对受影响的镜头')));
menus.scope=v=>$$('[data-para]').forEach((n,i)=>{const s=P().shots[i],x=$('input',n);x.checked=!x.disabled&&s.episode===S().episode&&(v==='本集'||(v==='本场'?s.scene_no===S().scene_no:s===S()))});
forms['rewrite-form']=(f,v)=>{
 const ids=$$('[data-para]',f).filter(n=>$('input',n).checked).map(n=>n.dataset.para);
 if(ids.length&&confirm('只更新 '+ids.join('、')+' 的分镜文稿，保留剧本原文和选片。'))return edit({op:'rewrite',ids,append:!!v.more,texts:Object.fromEntries(ids.map(id=>[id,v.more||v['t'+id]]))},f);
};

const uid=a=>a.id+'@'+a.version;
const catalog=()=>[...P().catalog,...P().shots.flatMap(s=>[{id:s.id,name:s.title,kind:'镜头',version:1,image:picture(s)?.poster},...s.variants.map(v=>({id:s.id+'-'+v.id,name:s.id+' '+v.id+' '+v.name,kind:'候选',version:1,image:v.poster}))])];
const referenced=a=>P().shots.filter(s=>s.refs.some(r=>uid(r)===uid(a)));
const previewIcon=a=>a?.image?`<img class="thumb" src="${file(a.image)}" alt="">`:`<span class="thumb">${esc(a?.kind?.slice(0,2)||'图')}</span>`;
function referenceFields(s){
 const rows=catalog().filter(a=>a.id!==s.id);
 return details('参考素材 · '+s.refs.length+' 份',`<div class="ref-list">${rows.map((a,i)=>{
   const r=s.refs.find(r=>uid(r)===uid(a));
   return `<div class="refrow" data-ref="${uid(a)}">${previewIcon(a)}<div>${check(a.name+' v'+a.version,'ref'+i,!!r)}${input('','el'+i,r?.element||'','text','placeholder="借鉴元素"')}</div><label>主参考<input type="radio" name="primary" value="${uid(a)}" ${r?.primary?'checked':''}></label></div>`;
 }).join('')}</div>${inline('管理人物和素材','library')}`);
}
function gatherRefs(f){
 return $$('[data-ref]',f).filter(n=>$('input',n).checked).map(n=>{
   const a=catalog().find(a=>uid(a)===n.dataset.ref);
   return {id:a.id,version:a.version,element:$('input[type=text]',n).value,primary:$('input[type=radio]',n).checked};
 });
}
forms['shot-form']=async(f,v)=>{
 const data=mergedShot(f,v);
 for(const k of ['video','image'])if(data[k+'_mode']==='auto')data[k+'_prompt']='';
 for(const k of Object.keys(data)){
   if(k.endsWith('_ms'))data[k]=ms(data[k]);
   if(/^(ref|el)\d+$|^primary$/.test(k))delete data[k];
 }
 for(const k of ['approved','mute'])if(f.elements[k])data[k]=!!v[k];
 if($('.ref-list',f))data.refs=gatherRefs(f);
 await edit({op:'shot',shot:S().id,fields:data},f);
 toast('已保存 '+S().id);
};
let mentionTarget;
document.addEventListener('input',e=>{
 const t=e.target;
 if(!t.matches('textarea')||!P()||!['action','question','prompt','image_prompt','video_prompt'].includes(t.name))return;
 const n=$('#mention');n.hidden=t.value.slice(0,t.selectionStart).at(-1)!=='@';
 if(n.hidden)return;
 const rect=t.getBoundingClientRect();mentionTarget=t;
 n.style.top=Math.max(10,Math.min(innerHeight-265,rect.bottom))+'px';
 n.style.left=Math.max(4,Math.min(innerWidth-310,rect.left))+'px';
 n.innerHTML=catalog().map(a=>`<button data-action="mention" data-value="${uid(a)}">${previewIcon(a)}${esc(a.name)} · v${a.version}</button>`).join('')||'先在素材库添加造型或道具';
});
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#mention'))$('#mention').hidden=true});
menus.mention=v=>{
 const a=catalog().find(a=>uid(a)===v),t=mentionTarget;
 t.setRangeText(a.name+'〔'+v+'〕 ',t.selectionStart,t.selectionEnd,'end');
 const row=$(`[data-ref="${v}"]`,t.form);
 if(row)$('input',row).checked=true;
 t.form.dataset.dirty='1';crewDirty(t);t.focus();$('#mention').hidden=true;
};
menus.library=async()=>{if(!P()&&W.projects.length)await openProject(readLocal('last','')&&W.projects.some(p=>p.id===readLocal('last'))?readLocal('last'):W.projects[0].id);page('library')};
views.library=()=>`<div class="wrap"><div class="topline">${P()?inline('‹ '+P().title,'back-project'):inline('‹ 工作台','home')}${guideButton('library')}</div><h1>素材库</h1>
 ${P()?`${actions(primary('添加人物或素材','asset'),btn('导入参考图','upload','image'),btn('素材检查','inventory'))}<div class="library gap">${catalog().map(a=>`<article class="panel"><div class="row">${previewIcon(a)}${chip(a.kind+' · v'+a.version)}</div><h3>${esc(a.name)}</h3><p>${esc([a.age,a.detail,a.voice].filter(Boolean).join(' · '))}</p>
 ${actions(...referenced(a).map(s=>inline(s.episode+' '+s.id,'locate',s.id)))}
 ${a.id.startsWith('a-')?btn('查看引用与换版','asset',uid(a)):inline('查看镜头','locate',a.id.split('-')[0])}</article>`).join('')}</div>`:'请先创建或打开项目。'}</div>`;
menus.locate=id=>{if(focusedEpisode())local('episode:'+P().id,P().shots.find(s=>s.id===id)?.episode||'');return openProject(P().id,'brief',id)};
const opts=(l,n,rows,val)=>`<label>${esc(l)}<select name="${n}">${rows.map(([v,t])=>`<option value="${esc(v)}" ${val===v?'selected':''}>${esc(t)}</option>`).join('')}</select></label>`;
menus.asset=key=>{
 const a=catalog().find(a=>uid(a)===key)||{},uses=key?referenced(a):[];
 const people=new Map(P().catalog.filter(x=>x.kind==='人物').map(x=>[x.id,x.name]));
 pop(key?'新建素材版本':'新建素材',form('asset-form',
 `<input type="hidden" name="key" value="${esc(key)}">`+
 (key?chip(a.kind+' · v'+a.version):select('类别','kind',['人物','造型','场景','道具','参考图'],'人物'))+
 input('名称','name',a.name)+opts('造型所属人物','identity',[['','无'],...people],a.identity)+
 pair(input('年龄','age',a.age),input('声线','voice',a.voice))+area('服装、身份或特征','detail',a.detail,2)+
 opts('定妆图或参考图','image',[['','无'],...P().catalog.filter(x=>x.kind==='参考图').map(x=>[x.image,x.name])],a.image)+
 (key?hint('以下镜头引用此版本。选择同步范围，已定稿或锁定的镜头保留原引用。')+uses.map(s=>check(s.episode+' / '+s.id+' '+s.title,s.id,!s.locked&&!s.approved,s.locked||s.approved?'disabled':'')).join(''):'')+submit(key?'保存新版本':'添加')));
};
forms['asset-form']=(f,v)=>{
 const [id,ver]=v.key.split('@');
 return edit({op:'asset',id,version:+ver,fields:v,apply:P().shots.filter(s=>v[s.id]).map(s=>s.id)},f);
};
menus.relations=()=>pop(S().episode+' / '+S().scene_no+' · 引用关系',P().shots.filter(s=>s.episode===S().episode&&s.scene_no===S().scene_no).map(s=>`<p class="notice">${s.id} ── ${s.refs.map(r=>esc(catalog().find(a=>uid(a)===uid(r))?.name)+' v'+r.version).join('　/　')}</p>`).join(''));
