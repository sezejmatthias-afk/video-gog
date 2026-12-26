'use strict';
// Direction settings, live copy editor and department hand-offs.
const crewLooks=['自然写实','纪实手持','温暖胶片','雨夜霓虹','古典东方','黑白影像','冷调悬疑','城市日常','水彩绘本','手绘动画','立体动画','未来都市'];
const crewPaces=['自然叙事','紧凑推进','舒缓留白','先缓后急'];
function crewDirection(p){
 const d=p.plan.direction||{},s=p.script||p.brief,choice=/悬疑|失踪|案件/.test(s)?'冷调悬疑':/古代|古装/.test(s)?'古典东方':/温暖|信封|车站/.test(s)?'温暖胶片':crewLooks[0];
 return `<section class="direction"><div class="row"><h3>拍摄方向</h3><div class="actions">${inline('采用推荐','direction-auto',choice)}${btn('检查剧本与节奏','check-plan')}</div></div>
 <div class="directions">${select('视觉风格','look',crewLooks,d.look||choice)}${select('节奏','pace',crewPaces,d.pace)}${input('情绪与结尾','mood',d.mood,'text','placeholder="例如 克制，结尾留白" maxlength="200"')}${input('目标观众','audience',d.audience,'text','placeholder="可选" maxlength="120"')}</div>
 <div class="row">${hint('按故事确定拍摄方向。套用节奏可重新分配已勾选镜头的时长。')}${inline('按节奏分配镜长','pace-plan')}</div></section>`;
}
function directionValues(f){return Object.fromEntries(['look','pace','mood','audience'].map(k=>[k,f.elements[k].value]))}
function crewDirty(n){n.dispatchEvent(new Event('input',{bubbles:true}))}
const planRows=()=>$$('#plan-form [data-type=beats]').filter(el=>$('[name=use]',el).checked);
menus['direction-auto']=choice=>{
 const f=$('#plan-form').elements;
 f.look.value=choice;f.pace.value=P().target_ms<=20000?'紧凑推进':'先缓后急';
 if(!f.mood.value)f.mood.value=choice==='冷调悬疑'?'开场埋下疑点，末镜留下悬念':'动作克制，让结尾的反应多停一拍';
 menus['pace-plan']();crewDirty(f.look);
};
menus['pace-plan']=()=>{
 const rows=planRows(),pace=$('#plan-form [name=pace]').value,n=rows.length;
 if(!n||P().target_ms<100*n)throw Error('请先选择节拍并核对目标时长。');
 const weights=rows.map((r,i)=>pace==='紧凑推进'?(i===n-1?1.3:i%2?.8:1):pace==='舒缓留白'?(i===0||i===n-1?1.6:1):pace==='先缓后急'?1.6-i/n:1);
 const total=weights.reduce((a,b)=>a+b,0),target=P().target_ms;
 const unit=target%1000===0&&target>=n*1000?1000:target%100===0?100:1;
 const minimum=unit===1000?1000:100;
 let before=0,w=0;
 rows.forEach((r,i)=>{w+=weights[i];const end=unit*Math.round(w/total*((target-n*minimum)/unit)),el=$('[name=length_ms]',r);el.value=(minimum+end-before)/1000;before=end;crewDirty(el)});
 toast('已按目标片长分配，确认方案前可继续调整。');
};
menus['check-plan']=()=>{
 const rows=planRows(),notices=[];let length=0;
 const acts=new Set();
 rows.forEach((r,i)=>{
  const t=$('[name=action]',r).value.trim(),id='第 '+(i+1)+' 镜',d=+$('[name=length_ms]',r).value;
  if(!t||acts.has(t))notices.push(id+' 画面缺失或与前面重复。');
  if(!$('[name=camera]',r).value.trim())notices.push(id+' 缺少景别和机位。');
  if(!d||d>15)notices.push(id+' 请核对可用时长。');
  if(t.length>d*22)notices.push(id+' 动作较密，建议拆开或延长镜头。');
  acts.add(t);length+=ms(d);
 });
 if(length!==P().target_ms)notices.push('选中节拍与目标相差 '+seconds(Math.abs(length-P().target_ms))+' 秒。可按节奏分配镜长。');
 pop('编剧室 · 方案检查',hint('本地检查 '+rows.length+' 镜，共 '+seconds(length)+' 秒。')+(notices.length?notices.map(n=>`<p class="notice">${esc(n)}</p>`).join(''):hint('动作、镜长与机位基础检查通过。建立分镜后可让文本模型复核剧情。'))+actions(btn('返回调整','close'),primary('按目标时长重排','adjust-time')));
};
menus['adjust-time']=()=>{menus['pace-plan']();popup.close()};
const crewAsset=r=>P().catalog.find(a=>uid(a)===uid(r));
const crewImage=s=>s.first?.asset||picture(s)?.poster||s.layout?.asset||s.refs.map(crewAsset).find(a=>a?.image)?.image||s.last?.asset;
function crewPoster(s){
 const src=crewImage(s);
 return `<span class="scene-thumb">${src?`<img loading="lazy" src="${file(src)}" alt="">`:`<span>${esc(s.id)}</span>`}</span>`;
}
const shotState=s=>[s.video_prompt?'手写稿':'自动稿',s.first&&s.last?'首尾帧':s.first?'有首帧':s.refs.length+' 份引用',s.filmset?'Blender 已保存':s.stage?'3D 已保存':'',s.variants.length?s.variants.length+' 版':'待拍'].filter(Boolean).join('  ·  ');
const crewArtServices=()=>services.items.filter(a=>a.group==='图像'&&a.protocol==='Images API'&&a.base&&a.model);
const crewSubjects=()=>[...new Map(P().catalog.filter(a=>a.kind!=='参考图').map(a=>[a.id,a])).values()];
const crewAvailable=()=>P().catalog.filter(a=>a.image);
function crewBar(){
 const ss=focusShots(),files=crewSubjects(),count=ss.filter(s=>s.selected).length,missing=files.filter(a=>!a.image).length;
 const warning=ss.reduce((n,s)=>n+(rowOf(s)?.checks?.length||0),0);
 return `<section class="crew-bar"><div class="crew-heading"><span class="crew-mark">VG</span><div><strong>导演台</strong><small>${esc(P().direction?.look||'自定风格')} · 已选片 ${count} / ${ss.length}</small></div></div><div class="crew-actions">
 ${btn('分镜总览','crew-grid')}${btn('场记检查'+(warning?' · '+warning:''),'crew-check')}${btn('定妆与场景'+(missing?' · '+missing:''),'crew-art')}${btn('3D 构图','open-stage')}${btn('Blender 片场','film-open')}${btn('批量制作','film-produce')}${btn('开拍清单','crew-take','','primary')}${guideButton('production')}</div></section>`;
}
function crewInputs(s){
 return `<div class="actions gap">${btn('3D 构图','open-stage')}${btn('Blender 片场','film-open')}${btn('生成分镜图','crew-paint','shot')}${inline('选图设首尾帧','choose-still','shot')}${inline('场记检查','crew-check')}</div>`;
}
function crewCopy(s){
 const d=rowOf(s)?.copy||{};
 const box=(k,t)=>`<div class="copy-box"><div class="row"><strong>${t}</strong><div class="actions"><small class="source-${k}">${s[k+'_prompt']?'手写稿':'自动联动'}</small>${inline('恢复自动','copy-auto',k)}</div></div>
 <input type="hidden" name="${k}_mode" value="${s[k+'_prompt']?'manual':'auto'}">
 <textarea name="${k}_prompt" aria-label="${t}" rows="${k==='video'?5:3}" maxlength="${k==='video'?32000:12000}">${esc(s[k+'_prompt']||d[k]||'')}</textarea></div>`;
 return `<section class="crew-copy"><div class="row"><h3>本镜提示词</h3><div class="actions">${inline('历史','prompt-log')}${btn('AI 改写','crew-ai','prompt')}</div></div>
 ${box('video','视频提示词')}${box('image','图像提示词')}
 ${hint('直接编辑即改用手写稿。自动稿随下方文稿保存后更新，手写稿会完整替换自动稿。')}
 ${(rowOf(s)?.checks||[]).some(a=>a.reason.includes('手写'))?'<p class="notice">分镜文稿已变，请核对手写视频稿。</p>':''}
 <div class="actions">${submit('保存本镜')}${btn('生成分镜图','crew-paint','shot')}${btn('AI 绘图工作室','paint','shot')}${btn('3D 构图','open-stage')}${inline('选图','choose-still','shot')}</div></section>`;
}
function copyLabels(f){
 for(const k of ['image','video'])if(f?.elements[k+'_mode'])$('.source-'+k,f).textContent=f.elements[k+'_mode'].value==='manual'?'手写稿':f.dataset.dirty?'自动 · 保存后更新':'自动联动';
}
hooks.push(()=>{copyLabels($('#shot-form'));const x=$('.production-cards .board.selected');if(x&&x.parentElement.scrollHeight>x.parentElement.clientHeight)x.parentElement.scrollTop=Math.max(0,x.offsetTop-x.parentElement.offsetTop-50)});
main.addEventListener('input',e=>{
 const f=e.target.form;if(f?.id!=='shot-form')return;
 if(['video_prompt','image_prompt'].includes(e.target.name))f.elements[e.target.name.split('_')[0]+'_mode'].value=e.target.value.trim()?'manual':'auto';
 copyLabels(f);
});
menus['copy-auto']=k=>{
 const f=$('#shot-form');if(f.elements[k+'_mode'].value==='manual'&&!confirm('恢复与分镜文稿联动？保存前可以继续编辑。'))return;
 f.elements[k+'_prompt'].value=rowOf(S()).copy[k];f.elements[k+'_mode'].value='auto';crewDirty(f.elements[k+'_mode']);copyLabels(f);
};
menus['prompt-log']=()=>{
 const list=(S().prompt_log||[]).map((r,i)=>details(prettyDate(r.time)+' · 稿件 '+(i+1),'<pre>'+esc([r.video_prompt||'视频自动联动',r.image_prompt||'图像自动联动',r.prompt].join('\n\n'))+'</pre>'+btn('恢复本版','restore-copy',i))).reverse();
 pop(S().id+' · 提示词历史',hint('记录最近 12 次编辑前的手写内容。恢复自动联动时使用当前分镜文稿。')+(list.join('')||hint('暂时没有历史稿。')));
};
menus['restore-copy']=i=>{assertCleanShots([S().id]);return edit({op:'crew-restore',shot:S().id,index:+i})};
menus['crew-grid']=()=>{
 pop('分镜总览 · '+focusShots().length+' 镜',actions(primary('批量白模分镜','set-batch'),btn('批量制作','film-produce'),btn('场记检查','crew-check'),btn('定妆与场景','crew-art'),btn('有声预演','crew-play'),btn('海报与封面','crew-cover'),btn('导出分镜表','crew-export'))+
 `<div class="contact-grid">${focusShots().map(s=>`<article class="contact-card"><button type="button" data-action="crew-jump" data-value="${s.id}">${crewPoster(s)}<strong>${esc(s.id+'　'+s.title)}</strong><span>${seconds(s.length_ms)} 秒 · ${esc(s.camera)}</span></button>${hint(shotState(s))}${details('实际视频提示词','<pre>'+esc(rowOf(s).copy.actual)+'</pre>')}${actions(inline('编辑本镜','crew-jump',s.id),inline('3D','grid-stage',s.id),inline('试拍','grid-shoot',s.id))}</article>`).join('')}</div>`,true);
};
menus['crew-export']=()=>downloadJson({title:P().title,ratio:P().ratio,rev:P().rev,shots:focusShots().map(s=>({id:s.id,title:s.title,episode:s.episode,ms:s.length_ms,image:s.image_prompt||rowOf(s).copy.image,video:rowOf(s).copy.actual,assets:s.refs,stage:s.stage,first:s.first?.asset,last:s.last?.asset,selected:s.selected,sound:s.sound,dialogue:s.caption}))},P().title+'-分镜表.json');
menus['crew-play']=async()=>{popup.close();await enqueue('animatic')};
menus['crew-jump']=id=>{popup.close();W.shot=id;menus.tab('brief');$('#shot-form')?.scrollIntoView({block:'nearest'})};
menus['grid-stage']=async id=>{menus['crew-jump'](id);await menus['open-stage']()};
menus['grid-shoot']=id=>{popup.close();W.shot=id;menus.tab('generate')};
menus['crew-take']=()=>{
 const ss=focusShots(),eligible=ss.filter(s=>!s.approved&&!s.locked),risk=[...eligible].sort((a,b)=>rowOf(b).risks.length-rowOf(a).risks.length)[0];
 const vis=ss.filter(s=>s.first).length;
 pop('开拍清单',`<div class="crew-summary"><strong>${ss.length} 镜　·　${seconds(ss.reduce((n,s)=>n+s.length_ms,0))} 秒</strong><p>${vis} 镜有首帧，${ss.filter(s=>s.last).length} 镜有尾帧，${ss.length-eligible.length} 镜已保护</p></div>`+
 hint('文本服务 '+directorServices().length+' 个 · 图像服务 '+crewArtServices().length+' 个 · 视频服务 '+esc(activeService().name))+
 (risk?`<p class="notice">建议试拍 ${risk.id}　${esc(rowOf(risk).risks.join('、')||'核对整体风格与节奏')}</p>`:'')+
 ss.map(s=>`<div class="take-line"><strong>${esc(s.id+' '+s.title)}</strong><span>${esc(shotState(s))}</span>${inline('检查','crew-jump',s.id)}</div>`).join('')+
 actions(risk?primary('试拍 '+risk.id,'grid-shoot',risk.id):'',eligible.length?btn('选择批量任务','crew-batch'):'',btn('进入审片','crew-review'),btn('海报与封面','crew-cover'))+hint('选择试拍后仍可核对模型和实际提示词。每次生成须单独确认。'),true);
};
menus['crew-batch']=()=>{menus['grid-shoot'](S().id);menus.batch()};
menus['crew-review']=()=>{popup.close();menus.tab('shots')};

const crewLabels={image_prompt:'图像提示词',video_prompt:'视频提示词',camera:'机位与运镜',action:'动作',sound:'声音',prop_in:'道具起态',prop_out:'道具尾态',scene:'场景',character:'角色',caption:'对白'};
let patchLines=[],patchRev,crewRequest;
function reviewTable(summary,changes,rev,localCheck=false){
 patchRev=rev;patchLines=[];
 const list=changes.map(row=>{
  const s=P().shots.find(a=>a.id===row.shot);if(!s)return '';
  const body=Object.entries(row.fields).map(([k,v])=>{
   const was=s[k]||(k==='video_prompt'?rowOf(s).copy.actual:k==='image_prompt'?rowOf(s).copy.image:'');
   if(was===v||!crewLabels[k])return '';
   const n=patchLines.push({shot:s.id,fields:{[k]:v}})-1;
   return `<div class="crew-change">${check(crewLabels[k],'c'+n,false,s.locked||s.approved?'disabled':'')}<div>${esc(was||'空')}</div><div>${esc(v)}</div></div>`;
  }).join('');
  return `<article class="report"><div class="row"><strong>${esc(s.id+' · '+s.title)} ${s.locked||s.approved?chip('已保护'):''}</strong>${inline('去编辑','crew-jump',s.id)}</div>${hint(row.reason)}${body}</article>`;
 }).join('');
 pop(localCheck?'场记检查 · 本地':'导演复核 · 选取修改',`<div class="crew-summary">${esc(summary)}</div>`+
 (localCheck?actions(primary('交给 AI 导演复核','crew-ai','review'),btn('连续性报告','continuity'),inline('查看分镜','crew-grid')):'')+
 form('crew-patch',list+(patchLines.length?`<div class="sticky actions">${submit('采纳勾选修改')}${inline('全部勾选','crew-all')}${hint('左侧为原稿，右侧为建议。手写稿独立于动作等字段。')}</div>`:actions(btn('返回','close')))),true);
}
menus['crew-check']=()=>{
 const ss=focusShots(),changes=[];
 for(const s of ss){
  const row=rowOf(s);
  for(const t of row.checks)changes.push({shot:s.id,reason:t.reason,fields:t.field?{[t.field]:t.value}:{}});
  if(row.risks.length)changes.push({shot:s.id,reason:'建议先试拍 · '+row.risks.join('，'),fields:{}});
 }
 const n=ss.filter(s=>rowOf(s).checks.length===0).length;
 reviewTable('基础检查通过 '+n+' / '+ss.length+' 镜。另列复杂动作和连续性风险，剧情合理性可由文本模型复核。',changes,P().rev,true);
};
menus['crew-all']=()=>$$('#crew-patch [type=checkbox]:not(:disabled)').forEach(n=>n.checked=true);
forms['crew-patch']=async(f,v)=>{
 const changes=patchLines.filter((_,i)=>v['c'+i]);if(!changes.length)throw Error('请先勾选建议。');
 assertCleanShots(changes.map(r=>r.shot));
 await edit({op:'crew-apply',rev:patchRev,changes});toast('已采纳 '+changes.length+' 项，可撤销。');
};
function crewService(items,group){
 if(!items.length)return '';
 const d=items.find(a=>a.id===services.defaults[group])||items[0];
 return pair(opts(group+'服务','provider',items.map(a=>[a.id,a.name+' · '+a.protocol]),d.id),adviceModelSelect(d));
}
popup.addEventListener('change',e=>{
 if(e.target.matches('.production-request [name=provider]')){
  const cfg=services.items.find(a=>a.id===e.target.value);
  $('select[name=model]',e.target.form).parentElement.outerHTML=adviceModelSelect(cfg);
 }
});
menus['crew-settings']=async g=>{popup.close();await showServices(g)};
menus['crew-ai']=scope=>{
 const items=directorServices(),all=focusShots();
 if(!items.length)return pop('连接文本导演',hint('Chat Completions 或 Responses 均可。添加服务后可审核多镜剧情、改写单镜提示词。')+actions(primary('设置文本服务','crew-settings','文本'),btn('本地检查','crew-check')));
 const sel=scope==='prompt'?[S()]:all;
 assertCleanShots(sel.map(s=>s.id));
 pop(scope==='prompt'?'AI 改写 · '+S().id:'复核剧情与连续性',form('review-request',`<div class="production-request">${crewService(items,'文本')}</div><input type="hidden" name="scope" value="${scope}">`+
 area('创作要求','intent',scope==='prompt'?'保留人物和道具，写清动作的起点、接触点、结束姿势和镜头运动。':'检查剧情因果、动作可行性、道具状态、视线与镜长。指出具体问题。',3)+
 (scope==='prompt'?hint('将预览本镜文字、资产描述和前后镜动作。'):details('选择检查范围 · 最多 40 镜',sel.map((s,i)=>check(s.id+' '+s.title,'use'+s.id,i<40)).join(''),sel.length>40))+submit('预览发送内容')));
};
forms['review-request']=(f,v)=>previewCrew({op:'review',provider:v.provider,model:v.model,scope:v.scope,intent:v.intent,ids:v.scope==='prompt'?[S().id]:focusShots().filter(s=>v['use'+s.id]).map(s=>s.id)});
async function previewCrew(data){
 const req=await api('production',{...data,rev:P().rev});crewRequest=req;
 const art=!!req.requests;
 const content=art?req.requests.map((r,i)=>`<article class="report"><strong>${i+1} · ${esc(r.name)}　${esc(r.size)}</strong>${hint(req.destination+r.path)}<div class="actions">${r.refs.map(a=>`<figure class="send-ref"><img src="${file(a.image)}"><figcaption>${esc(a.name)}</figcaption></figure>`).join('')}</div><pre>${esc(r.prompt)}</pre></article>`).join(''):req.messages.map(m=>details(m.role==='user'?'分镜与要求':'导演指令','<pre>'+esc(m.content)+'</pre>',m.role==='user')).join('');
 pop('核对模型请求',hint(req.protocol+' · '+req.model+' · '+req.destination)+`<p class="notice">${art?req.requests.length+' 次图像请求，发送下列文字和所选图片':'1 次文本请求，仅发送下列文字'}。服务商可能计费，使用已配置的认证信息。</p>`+
 content+actions(primary('同意发送本次请求','crew-send'),btn('取消','close')),true);
}
menus['crew-send']=async()=>{
 const q=crewRequest;crewRequest=null;
 pop('正在等待'+(q.requests?'图像候选':'导演建议'),hint('已确认本次请求。关闭此窗口不会取消请求，不会自动重发。'));
 const result=await api('production',{token:q.token,rev:q.rev,confirm:true});
 if(q.requests){
  await pollJobs(true);
  const list=result.ids.map(id=>P().catalog.find(a=>a.id===id)).filter(Boolean);
  pop('美术候选 · '+list.length+' 张',hint('图片已入库，原有定妆与分镜仍然保留。')+(result.error_note?`<p class="notice">${esc(result.error_note)}</p>`:'')+`<div class="contact-grid">${list.map(a=>stillCard(a,a.art.target?uid(a.art.target):'shot',a.art.shot)).join('')}</div>`+actions(btn('查看美术资产','crew-art')),true);
 }else if(result.filmPlan){receiveFilm(result)}else if(result.stage){if(S()?.id!==result.shot||P().rev!==q.rev)throw Error('项目已变化，请重新申请调度。');await menus['open-stage']('',null,result)}else reviewTable(result.summary||'请逐项核对。',result.changes,q.rev);
};
function artPrompt(a){
 const rule={'人物':'全身角色定妆，展示面孔、发型与完整服饰，单人，干净背景。','造型':'角色定妆，固定面容和身材，保持年龄、造型与服饰细节。','道具':'道具特写，展示完整轮廓和材质。','场景':'场景全景，无人物，交代空间关系与主光方向。'};
 return [rule[a.kind]||'参考图',a.name,a.age,a.detail,P().direction?.look,P().style,'单幅画面，不带文字或标识。'].filter(Boolean).join(' ');
}
function thumbArt(a){return a?.image?`<img loading="lazy" src="${file(a.image)}" alt="${esc(a.name)}">`:`<span class="art-blank">${esc(a.kind)}</span>`}
menus['crew-art']=()=>{
 const items=crewSubjects(),ss=focusShots();
 pop('美术组 · 定妆与场景',actions(primary('批量生成缺图','crew-paint','batch'),btn('导入参考图片','crew-upload'),btn('管理素材','crew-library'),btn('补充分镜资产','crew-breakdown'))+
 hint('按角色、场景和道具复用版本。新图先入候选库，采纳时只更新引用原版的未保护镜头。')+
 `<div class="contact-grid">${items.map(a=>`<article class="contact-card"><div class="art-photo">${thumbArt(a)}</div><strong>${esc(a.name)}　${chip(a.kind+' v'+a.version)}</strong>${hint(a.detail||'待补充描述')}${hint('本集引用 · '+(ss.filter(s=>s.refs.some(t=>uid(t)===uid(a))).map(s=>s.id).join(' / ')||'暂无'))}${actions(btn('生成候选','crew-paint',uid(a)),inline('选图定稿','choose-still',uid(a)))}</article>`).join('')}</div>`+
 (!items.length?hint('先点「补充分镜资产」，从未锁定镜头的文稿提取人物、场景和常见道具。'): '')+
 actions(btn('查看图片库','choose-still','shot'),inline('图像服务','crew-settings','图像')),true);
};
menus['crew-upload']=()=>{popup.close();pick('image')};
menus['crew-library']=()=>{popup.close();return menus.library()};
menus['crew-breakdown']=async()=>{
 const ids=focusShots().map(s=>s.id);assertCleanShots(ids);
 await edit({op:'crew-breakdown',ids});menus['crew-art']();
};
function stillCard(a,target,sid){
 const s=sid||S()?.id;
 return `<article class="contact-card"><div class="art-photo">${thumbArt(a)}</div><strong>${esc(a.name)} · v${a.version}</strong>${a.art?details('查看生图提示词',hint(a.art.prompt)):''}
 <div class="actions gap">${target==='shot'?(s?['首帧','尾帧','参考'].map((n,i)=>btn('设为'+n,'bind-still',[s,['first','last','ref'][i],uid(a)].join('|'))).join(''):''):primary('采纳此图','bind-art',target+'|'+uid(a))}${btn('工作室改图','paint',uid(a))}${dl('下载',a.image)}</div></article>`;
}
menus['choose-still']=target=>{
 const items=crewAvailable().reverse();
 pop(target==='shot'?(S()?.id||'')+' · 选取图片':'选择定妆或资产图',actions(btn('导入参考图片','crew-upload'),btn('返回美术组','crew-art'))+
 (items.length?`<div class="contact-grid">${items.map(a=>stillCard(a,target)).join('')}</div>`:hint('还没有图片，先导入素材、生成候选或把 3D 构图存入图库。')),true);
};
const byTag=tag=>{const [id,v]=tag.split('@');return {id,version:+v}};
menus['bind-art']=async t=>{
 const [to,from]=t.split('|'),target=byTag(to),ids=P().shots.filter(s=>!s.locked&&!s.approved&&s.refs.some(r=>uid(r)===to)).map(s=>s.id);
 assertCleanShots(ids);
 if(!confirm('将建立 '+crewAsset(target).name+' 的新版。更新未保护镜头 '+(ids.join('、')||'无')+'，已拍视频不变。'))return;
 await edit({op:'crew-assign',target,image:byTag(from)});menus['crew-art']();
};
menus['bind-still']=async t=>{
 const [shot,role,im]=t.split('|');assertCleanShots([shot]);const s=P().shots.find(x=>x.id===shot);
 if(s[role]&&!confirm('替换 '+shot+' 当前图片引用？原始文件保留。'))return;
 await edit({op:'crew-frame',role,shot,image:byTag(im)});toast(shot+' 图片引用已更新');
};
let artList=[];
menus['crew-paint']=target=>{
 const items=crewArtServices(),s=S();
 if(target==='shot')assertCleanShots([s.id]);
 artList=target==='shot'?[{name:s.id+' · '+s.title,shot:s.id,prompt:s.image_prompt||rowOf(s).copy.image}]:
 (target==='batch'?crewSubjects().filter(a=>!a.image):[crewAsset(byTag(target))]).filter(Boolean).map(a=>({name:a.name,target:byTag(uid(a)),prompt:artPrompt(a)}));
 if(!artList.length)throw Error('没有待生成的资产。可单独选择一项生成新版本。');
 const known=new Set([...(s?.refs.map(uid)||[]),s?.layout&&uid(s.layout)]),options=crewAvailable().reverse().sort((a,b)=>Number(known.has(uid(b)))-Number(known.has(uid(a))));
 const setup=items.length?crewService(items,'图像')+select('画幅规格','size',['auto','1024x1024','1536x1024','1024x1536'],'auto'):`<div class="notice">尚未连接 Images API。可将提示词复制到其他工具，再导入结果。 ${btn('设置图像服务','crew-settings','图像')}</div>`;
 pop(target==='shot'?s.id+' · 分镜图':'定妆与场景 · 生成候选',form('art-request',`<div class="production-request">${setup}</div>`+
 artList.map((a,i)=>`<section class="art-row">${check(a.name,'use'+i,i<8)}${area('图像提示词','prompt'+i,a.prompt,4)}</section>`).join('')+
 (options.length&&artList.length===1?details('添加参考图 · 最多 4 张，含白模构图与定妆',`<div class="ref-choices">${options.map(a=>`<label class="ref-choice">${thumbArt(a)}<input type="checkbox" name="artref" ${s?.layout&&uid(s.layout)===uid(a)&&target==='shot'?'checked':''} value="${uid(a)}"><span>${esc(a.name)}</span></label>`).join('')}</div>`,target==='shot'):'')+
 hint('每项生成一张，最多 8 项，依次执行。选图后使用图像编辑接口。生成不更换任何已定稿画面。')+
 actions(items.length?submit('预览图片请求'):'',btn('导出提示词','art-export'),btn('导入图片','crew-upload'))),true);
};
menus['art-export']=()=>downloadJson(artList.map((r,i)=>({...r,prompt:$('#art-request [name=prompt'+i+']').value})),'图像提示词.json');
forms['art-request']=async(f,v)=>{
 if(!v.provider)throw Error('请先设置 Images API。');
 const refs=new FormData(f).getAll('artref').map(byTag);
 const requests=artList.map((a,i)=>({...a,prompt:v['prompt'+i],refs})).filter((_,i)=>v['use'+i]);
 await previewCrew({op:'art',model:v.model,provider:v.provider,size:v.size,requests});
};

// Local cover layout uses an already selected frame. No external requests.
menus['crew-cover']=async()=>{
 const picks=focusShots().filter(crewImage);
 if(!picks.length)return pop('海报与封面',hint('请先为至少一镜设置首帧、选片或引用图片。')+actions(btn('返回分镜','crew-grid'),btn('导入图片','crew-upload')));
 pop('海报与封面',`<div class="cover-layout"><canvas id="cover-preview"></canvas>${form('cover-form',opts('封面画面','source',picks.map(s=>[s.id,s.id+' '+s.title]),S().id)+input('片名','title',P().title,'text','maxlength=100')+input('副标题','sub',P().direction?.mood||'','text','maxlength=100')+select('尺寸','aspect',['9:16','16:9','1:1'],P().ratio)+select('标题位置','layout',['底部','顶部','居中'],'底部')+submit('下载 PNG 海报')+hint('从本集已选画面裁切，保留原文件。'))}</div>`,true);
 const f=$('#cover-form'),c=$('#cover-preview');let revision=0;
 async function draw(){
  const stamp=++revision,v=fields(f),src=crewImage(picks.find(s=>s.id===v.source)),im=new Image();
  im.src=file(src);await im.decode();if(stamp!==revision)return;
  c.width=v.aspect==='16:9'?1920:1080;c.height=v.aspect==='9:16'?1920:1080;
  const ctx=c.getContext('2d'),w=c.width,h=c.height,zoom=Math.max(w/im.width,h/im.height),g=ctx.createLinearGradient(0,0,0,h);
  ctx.drawImage(im,(w-im.width*zoom)/2,(h-im.height*zoom)/2,im.width*zoom,im.height*zoom);
  const middle=v.layout==='居中',top=v.layout==='顶部';
  g.addColorStop(0,top?'#051718ee':'#07181a2b');g.addColorStop(.5,middle?'#07181aca':'#05171818');g.addColorStop(1,top?'#07181a44':'#04191bf5');
  ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
  const x=middle?w*.5:w*.08,y=top?h*.19:middle?h*.5:h*.82;
  ctx.textAlign=middle?'center':'left';ctx.fillStyle='#fffcf4';
  ctx.font='bold 105px "Microsoft YaHei"';ctx.fillText(v.title,x,y,.84*w);
  ctx.font='39px "Microsoft YaHei"';ctx.fillText(v.sub,x,y+83,.84*w);
  ctx.fillStyle='#f5c884';ctx.fillRect(middle?x-54:x,y-142,108,6);
 }
 f.oninput=()=>draw().catch(()=>toast('画面读取失败，请更换选片。',true));
 forms['cover-form']=async()=>{await draw();const a=document.createElement('a');a.href=c.toDataURL('image/png');a.download=P().title+'-海报.png';a.click()};
 await draw();
};
