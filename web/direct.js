'use strict';
let services={},group='文本',serviceId='local-mock',generationMode='文生视频',selectedService='',pendingOffer;
const protocolRoutes=new Map([['Chat Completions','/chat/completions'],['Responses','/responses']]);
const videoModels=new Map();
const modelIds=cfg=>[...new Set([cfg.model,...(cfg.models||[])].filter(Boolean))];
const videoDefault=()=>services.items.find(a=>a.id===services.defaults['视频']&&a.caps.length)?.id||'local-mock';
views.init=async()=>{services=await request('/api/services');serviceId=videoDefault()};
const activeService=()=>services.items.find(a=>a.id===serviceId)||services.items[0];
const videoModel=cfg=>modelIds(cfg).includes(videoModels.get(cfg.id))?videoModels.get(cfg.id):cfg.model;
function restoreVideoModel(cfg){
 const item=services.items.find(a=>a.id===cfg.provider&&a.caps.length);
 if(!item)return;
 serviceId=item.id;videoModels.set(item.id,cfg.model);
}
function apiPaths(base='',protocol,create='',models=''){
 let root=base.trim().replace(/\/+$/,'');
 const text=protocolRoutes.has(protocol),trimmed=text?root.replace(/\/(chat\/completions|responses|models)$/,''):root;
 const prefix=root!==trimmed||/^https?:\/\/[^/]+\/.+/i.test(trimmed)?'':'/v1';
 const clean=p=>text&&trimmed.endsWith('/v1')?p.trim().replace(/^\/v1\//,'/'):p.trim();
 let post=clean(create);
 if(['语音合成','音频转写','媒体证据 JSON'].includes(protocol))post=post||prefix+({'语音合成':'/audio/speech','音频转写':'/audio/transcriptions','媒体证据 JSON':'/analyze'})[protocol];
 if(protocol==='Images API')post=(trimmed.endsWith('/v1')?post.replace(/^\/v1\//,'/'):post)||prefix+'/images/generations';
 if(protocol==='Seedance')post=post||(prefix?'/api/v3':'')+'/contents/generations/tasks';
 const tail=protocolRoutes.get(protocol);
 if(text)post=!post?prefix+tail:/^\/(v1\/)?(chat\/completions|responses)$/.test(post)?(post.startsWith('/v1/')?'/v1':'')+tail:post;
 return {root:trimmed,create:post,models:clean(models)||prefix+'/models',autoPost:text?prefix+tail:'',autoModels:prefix+'/models'};
}
function protocolPicker(cfg){
 const options=[...protocolRoutes.keys()];
 if(group!=='文本')return select('API 协议','protocol',[...(group==='视频'?['JSON 任务','Seedance']:group==='图像'?['Images API']:group==='配音'?['语音合成']:group==='对白转写'?['音频转写']:['多模态审片','音频理解','视频理解'].includes(group)?['媒体证据 JSON']:[]),...options,'兼容模型目录','自定义','Mock'],cfg.protocol);
 if(cfg.protocol&&!options.includes(cfg.protocol))options.push(cfg.protocol);
 return `<fieldset class="protocol-field"><legend>API 协议</legend><div>${options.map(option=>`<label class="wire-option"><input type="radio" name="protocol" value="${esc(option)}" ${option===(cfg.protocol||options[0])?'checked':''}><span>${esc(option)}</span><code>${esc(protocolRoutes.get(option)||'已有配置')}</code></label>`).join('')}</div></fieldset>`;
}
function modelSettings(){
 const cfg=services.items.find(a=>a.id===selectedService&&a.group===group)||{};
 const items=services.items.filter(a=>a.group===group);
 const current=services.defaults[group]||(group==='视频'?'local-mock':'');
 const presets=items.map(a=>`<button type="button" class="provider-item" data-action="model" data-value="${esc(a.id)}" aria-pressed="${a.id===cfg.id}"><span>${esc(a.name)} ${a.id===current?chip('默认'):''}</span><small>${esc(a.protocol)} · ${modelIds(a).length} 个模型</small><small>${esc(a.model||a.state)}</small></button>`).join('');
 const auto=apiPaths(cfg.base,cfg.protocol),known=protocolRoutes.has(cfg.protocol);
 const create=known&&[auto.autoPost,cfg.base?.endsWith('/v1')?'/v1'+auto.autoPost:''].includes(cfg.create)?'':cfg.create;
 const models=cfg.models_path===auto.autoModels?'':cfg.models_path;
 const fixed=cfg.id==='legacy'||cfg.id==='local-mock';
 const video=group==='视频'?`<div id="video-protocol">${input('预估单价 · 元 / 秒，未知留空','price',cfg.price,'number','min=0 step=.0001')}${details('视频任务字段',`<div class="pair">${[
 ['status','查询路径 GET，含 {id}'],['id_key','任务编号字段','id'],['status_key','状态字段','status'],
 ['url_key','视频 URL 字段','url'],['download','下载路径'],['image_key','首帧字段'],['last_key','尾帧字段'],['reference_key','参考图片数组字段'],['duration_key','秒数字段']
 ].map(([k,l,d])=>input(l,k,cfg[k]??d)).join('')}</div>`+area('附加 JSON 参数，不填密钥','extra',cfg.extra||'{}'),cfg.protocol==='JSON 任务')}</div>`:'';
 const address=input('API 地址 · Base URL','base',cfg.base,'text','placeholder="https://api.example.com/v1" spellcheck="false" autocomplete="off" maxlength="360"');
 const credentials=input('API 密钥 · '+(cfg.has_key?'已配置，留空沿用':'Windows 加密保存'),'key','','password','autocomplete="new-password" placeholder="API Key"');
 const serviceName=input('服务名称','name',cfg.name,'text','placeholder="可选，默认按地址命名" maxlength="100"');
 const detail=fixed?`<h2>${esc(cfg.name)}</h2>${hint([cfg.model,cfg.protocol,...cfg.caps].join(' · '))}${cfg.id==='legacy'?hint('保留原 provider.json。要修改请另存新服务。'):btn('测试 Mock','test-model',cfg.id)}`:
 form('model-form',
  (group==='文本'?protocolPicker(cfg):pair(protocolPicker(cfg),serviceName))+
  (group==='文本'?pair(serviceName,address):address)+
  pair(credentials,input('或填环境变量名','key_env',cfg.key_env,'text','autocomplete="off" placeholder="例如 VIDEO_GOG_API_KEY"'))+
  (cfg.has_key||cfg.key_env?check('移除原有密钥或环境变量','forget'):'')+
  `<div class="api-preview"><div id="post-hint"></div><div id="get-hint"></div></div>`+
  `<section class="model-pick"><div class="row"><h2>模型选择 <small id="model-count"></small></h2><div class="actions">${btn('获取模型','fetch-models')}${btn('测试模型','probe-model')}</div></div>
  <input type="hidden" name="model_ids" value="${esc(JSON.stringify(modelIds(cfg)))}"><input type="hidden" name="picked" value="${esc(cfg.model)}">
  <div class="model-search">${input('搜索模型','filter','','search','placeholder="输入关键词筛选" autocomplete="off"')}<label>默认模型<select name="model" aria-label="默认模型"></select></label>${inline('移除','remove-model')}</div>
  <div class="manual-model">${input('手动添加模型 ID','manual','','text','placeholder="服务不提供目录时，粘贴模型 ID" autocomplete="off" maxlength="360"')}${btn('添加','add-model')}</div>
  <p class="hint" id="model-result" role="status" aria-live="polite"></p></section>`+
  details('高级设置 · 接口路径与服务 ID',`<div class="form">${pair(input('提交路径 · POST','create',create),input('模型目录 · GET','models_path',models))}${input('服务 ID','provider_id',cfg.id,'text',cfg.id?'readonly':'placeholder="留空自动生成" maxlength="50"')}</div>`,group==='视频'&&(!cfg.protocol||cfg.protocol==='JSON 任务'))+
  video+`<div class="row model-save">${check('设为'+group+'默认服务','default',cfg.id?current===cfg.id:!current)}${submit('保存服务')}</div>`);
 return `<div class="wrap service-page"><div class="topline">${P()?inline('‹ 回到项目','back-project'):inline('‹ 工作台','home')}${guideButton('settings')}</div>
 <div class="row"><h1>模型与服务</h1>${btn('环境检测','diagnose')}</div>
 <nav class="actions service-tabs" aria-label="服务类别">${services.groups.map(g=>btn(g,'group',g,g===group?'primary':'')).join('')}</nav>
 <div class="service-layout"><aside class="panel provider-list"><div class="row"><h2>${esc(group)}服务</h2>${inline('＋ 新增服务','model')}</div>${presets||hint('还没有保存服务。填写后点击“保存服务”，即可在这里切换。')}
 <p class="hint service-help">${group==='文本'?'AI 导演和剧本拆解使用这里的文本服务。每次发送前都可以改选模型。':group==='视频'?'视频可使用 Seedance、JSON 任务或本机 Mock。Seedance 填主机或含 /api/v3 的基础地址，模型 ID 可手填。':group==='图像'?'Images API 支持文生图与参考图重绘。需要 data[0].b64_json 回包。在剧本与分镜中预览并确认调用。':({配音:'导演 Agent 通过语音合成请求 WAV，先核对模型与音色 ID。',对白转写:'使用音频转写协议，上传选片音轨或对白 WAV。按镜对齐字幕，口型需要复核。',多模态审片:'选择支持图片的 Chat Completions、Responses 或媒体证据 JSON。只看单帧，需单独授权。',视频理解:'使用媒体证据 JSON，按镜发送不含音轨的连续片段。请确认服务支持视频。',音频理解:'使用媒体证据 JSON，发送选片音轨或已绑定对白。请确认服务支持 WAV。'})[group]||'支持保存配置和读取目录。在线配乐需在外部制作后手动导入。'}</p></aside><section class="panel service-editor">${detail}</section></div></div>`;
}
views.settings=modelSettings;
function defaultFor(g){
 const available=services.items.filter(a=>a.group===g&&!['legacy','local-mock'].includes(a.id));
 return (available.find(a=>a.id===services.defaults[g])||available[0])?.id||'';
}
async function showServices(g){
 services=await request('/api/services');group=g;selectedService=defaultFor(g);page('settings');
}
menus.settings=()=>showServices('文本');
menus['video-settings']=()=>showServices('视频');
menus.group=g=>{if(group===g)return;group=g;selectedService=defaultFor(g);render()};
menus.model=id=>{if(id===selectedService)return;selectedService=id;render()};
const catalogOf=f=>JSON.parse(f.elements.model_ids.value||'[]');
function showModels(f){
 const e=f.elements,ids=catalogOf(f),q=e.filter.value.trim().toLowerCase();
 const rows=ids.filter(m=>m.toLowerCase().includes(q));
 e.model.innerHTML='<option value="">'+(!ids.length?'获取模型或手动添加':!rows.length?'无匹配模型':'请选择模型')+'</option>'+rows.map(m=>`<option value="${esc(m)}">${esc(m)}</option>`).join('');
 if(rows.includes(e.picked.value))e.model.value=e.picked.value;
 e.model.disabled=!rows.length;
 $('[data-action=remove-model]',f).disabled=!e.model.value;
 $('#model-count',f).textContent=(!q?ids.length:rows.length+' / '+ids.length)+' 个';
 e.model.title=e.model.value;
}
function setModels(f,ids,model){
 const e=f.elements;
 const list=[...new Set([model,...ids].filter(Boolean))];
 if(list.length>2000)throw Error('最多保存 2000 个模型，请先移除不需要的项目。');
 e.model_ids.value=JSON.stringify(list);e.picked.value=model||list[0]||'';
 e.filter.value='';f.dataset.dirty='1';showModels(f);
}
function modelNote(f,message,error=false){
 const n=$('#model-result',f);
 n.textContent=message;n.classList.toggle('model-error',error);
}
function updateAddress(f){
 const e=f.elements,kind=e.protocol.value,text=protocolRoutes.has(kind);
 const p=apiPaths(e.base.value,kind,e.create.value,e.models_path.value);
 const safeRoot=/[?#@]/.test(p.root)?'':p.root;
 e.create.placeholder=p.autoPost||'/tasks';e.models_path.placeholder=p.autoModels;
 $('#post-hint',f).textContent=p.create?'POST  '+safeRoot+p.create:'';
 $('#get-hint',f).textContent='GET   '+safeRoot+p.models;
 $('.api-preview',f).hidden=kind==='Mock';
 $('[data-action=probe-model]',f).hidden=!text;
 $('[data-action=fetch-models]',f).hidden=kind==='Mock';
 if($('#video-protocol',f))$('#video-protocol',f).hidden=!['JSON 任务','Seedance'].includes(kind);
 modelNote(f,text?'获取模型只读取目录。测试模型会发送一条简短消息，服务商可能计费。':kind==='Mock'?'本机演示，无需填写密钥。':'可先获取目录，也可以手动添加模型 ID。');
}
hooks.push(()=>{const f=$('#model-form');if(f){showModels(f);updateAddress(f)}});

function addManualModel(f){
 const id=f.elements.manual.value.trim();
 if(!id||/[\x00-\x1f\x7f]/.test(id))throw Error('请填写有效的模型 ID。');
 setModels(f,catalogOf(f),id);f.elements.manual.value='';
 modelNote(f,'已选中 '+id+'。保存服务后可在调用时使用。');
}
menus['add-model']=()=>addManualModel($('#model-form'));
menus['remove-model']=()=>{
 const f=$('#model-form'),ids=catalogOf(f).filter(m=>m!==f.elements.model.value);
 setModels(f,ids,ids[0]);modelNote(f,'已从本地列表移除。保存服务后生效。');
};
main.addEventListener('keydown',event=>{
 if(!event.target.matches('#model-form [name=manual],#model-form [name=filter]')||event.key!=='Enter'||event.isComposing)return;
 event.preventDefault();const f=event.target.form;
 if(event.target.name==='manual')safe(()=>addManualModel(f));
 else if(f.elements.model.options.length>1){f.elements.model.selectedIndex=1;f.elements.model.dispatchEvent(new Event('change',{bubbles:true}))}
});
main.addEventListener('input',event=>{
 const t=event.target,f=t.form;if(f?.id!=='model-form')return;
 if(t.name==='filter')showModels(f);
 if(['base','create','models_path','key','key_env','manual','forget'].includes(t.name))updateAddress(f);
});
main.addEventListener('change',event=>{
 const t=event.target,f=t.form;if(f?.id!=='model-form')return;
 if(t.name==='protocol'){
  f.elements.create.value='';updateAddress(f);
 }
 if(t.name==='model'){
  const m=t.value;f.elements.picked.value=m;
  f.elements.filter.value='';showModels(f);updateAddress(f);f.dataset.dirty='1';
 }
});
function serviceBody(f){
 const {filter,manual,picked,model_ids,provider_id,...v}=fields(f);
 if(filter.trim()&&!v.model)throw Error('请在搜索结果中选一个模型或清空搜索。');
 const name=v.name.trim()||apiPaths(v.base,v.protocol).root.replace(/^https?:\/\//i,'').split('/')[0].slice(0,100)||v.protocol;
 return {...v,name,model:v.model||picked||'',id:provider_id,group,editing:!!selectedService};
}
async function contactModel(operation){
 const f=$('#model-form'),probe=operation==='probe';
 const {filter,manual,picked,model_ids,provider_id,...v}=fields(f);
 const p=apiPaths(v.base,v.protocol,v.create,v.models_path);
 if(!/^https?:\/\//i.test(p.root)||/[?#@]/.test(p.root))throw Error('请填写可信的 HTTPS 服务地址，或本机回环 HTTP 地址。');
 if(probe&&(!v.model||manual.trim()))throw Error('请先选择默认模型，手动输入的模型需要先点击“添加”。');
 const destination=p.root+(probe?p.create:p.models);
 const action=probe?'测试 '+v.protocol+' · '+v.model+'\nPOST  '+destination+'\n发送一条简短测试消息，可能计费。':'获取模型目录\nGET  '+destination+'\n仅查询模型列表。';
 if(!confirm(action+'\n将使用填写的认证信息，不发送项目内容。是否继续？'))return;
 const button=$('[data-action="'+(probe?'probe-model':'fetch-models')+'"]',f);
 button.disabled=true;modelNote(f,probe?'正在测试所选协议和模型…':'正在读取模型目录…');
 const snapshot=JSON.stringify(fields(f));
 try{
  const result=await request('/api/service-models',{...v,operation,id:provider_id,group,editing:!!selectedService,confirm:true});
  if(snapshot!==JSON.stringify(fields(f))||!f.isConnected){modelNote(f,'配置已改动，已忽略之前的返回结果。');return}
  if(probe){modelNote(f,result.note);return}
  const ids=result.models,previous=catalogOf(f);
  setModels(f,[...ids,...previous],picked||ids[0]);
  modelNote(f,'已获取 '+ids.length+' 个模型。可搜索或下拉选择，保存后生效。');
 }catch(e){modelNote(f,e.message+(probe?'':' 也可手动添加模型 ID。'),true)}
 finally{button.disabled=false}
}
menus['fetch-models']=()=>contactModel('list');
menus['probe-model']=()=>contactModel('probe');
forms['model-form']=async f=>{
 if(f.elements.manual.value.trim())addManualModel(f);
 const v=serviceBody(f);
 const models=catalogOf(f);
 if(protocolRoutes.has(v.protocol)&&!v.model)throw Error('请先获取并选择模型，或手动添加模型 ID。');
 const result=await request('/api/services',{...v,models});
 services=result;clearForm(f);selectedService=result.saved;
 if(group==='视频'){videoModels.delete(selectedService);serviceId=videoDefault()}
 render();toast('服务已保存'+(v.model?' · '+v.model:''));
};
menus['test-model']=async id=>{
 const cfg=services.items.find(x=>x.id===id);
 if(cfg.protocol!=='Mock'&&!confirm('仅查询 '+cfg.base+cfg.models_path+' 的模型目录，会发送已配置的认证信息。'))return;
 const result=await request('/api/test-service',{id});
 services=result.services;render();toast(result.note);
};
const directorServices=()=>services.items.filter(i=>i.group==='文本'&&protocolRoutes.has(i.protocol)&&i.model&&i.base);
const adviceModelSelect=cfg=>opts('本次使用的模型','model',modelIds(cfg).map(m=>[m,m]),cfg.model);
popup.addEventListener('change',e=>{
 if(!e.target.matches('#advice-form [name=provider]'))return;
 const cfg=directorServices().find(i=>i.id===e.target.value);
 if(cfg)$('#advice-model-box',popup).innerHTML=adviceModelSelect(cfg);
});

function linkFrame(s){
 const prev=P().shots[P().shots.indexOf(s)-1];
 return `<div class="references">${assetControl(s.first,'first','首帧')}${assetControl(s.last,'last','尾帧')}</div>
 ${s.link?hint('来自 '+s.link.shot+' / '+s.link.variant+' · '+s.link.frame_ms+' ms'):''}
 ${rowOf(s).stale?`<div class="notice">参考可能过期 ${btn('保留原帧','link','keep')}${btn('更新参考','link','update')}</div>`:''}
 ${actions(prev?btn('接上一镜','link','previous')+btn('手选帧','link','manual'):'',s.link?btn('解除关联','link','unlink'):'',s.first?dl('导出首帧',s.first.asset):'',s.last?dl('导出尾帧',s.last.asset):'')}`;
}
menus.link=async mode=>{
 if(mode==='manual'){
  const prev=P().shots[P().shots.indexOf(S())-1];
  if(!picture(prev))throw Error('请先为上一镜选片');
  pop('从上一镜选帧',player(picture(prev).asset)+hint('源片选区 '+seconds(prev.start_ms)+' – '+seconds(prev.end_ms)+' 秒')+primary('取当前帧','choose-frame'));
  $('video',popup).currentTime=prev.start_ms/1000;return;
 }
 await edit({op:'link',shot:S().id,mode});
};
menus['choose-frame']=()=>edit({op:'link',shot:S().id,mode:'manual',at:ms($('video',popup).currentTime)});
views.generate=()=>{
 const p=P(),s=S(),cfg=activeService();
 if(!s)return `<div class="panel">${btn('先建立分镜','tab','brief')}</div>`;
 const risk=[...A().rows].filter(r=>focusShots().some(x=>x.id===r.id&&!x.locked)).sort((a,b)=>b.risks.length-a.risks.length)[0];
 const choices=services.items.filter(a=>a.group==='视频'&&a.caps.length).map(a=>[a.id,a.name+' · '+a.state]);
 if(!cfg.caps.includes(generationMode))generationMode='文生视频';
 const variants=s.variants.map(v=>btn(v.id+' · '+seconds(v.duration_ms)+' 秒','preview-variant',v.id)).join('');
 return `<div class="project-layout"><div class="stack">
 <section class="panel"><div class="row"><h2>先试拍一镜</h2>${chip('选中 '+s.id)}</div>
 ${risk?`<p class="notice">建议先试 ${risk.id}　${risk.risks.join('、')||'没有明显高风险特征，可自由选镜'} ${inline('选这镜','select-shot',risk.id)}</p>`:''}
 ${sequence()}
 <div class="form">${pair(opts('视频服务','service',choices,serviceId),opts('生成模式','mode',cfg.caps.map(x=>[x,x]),generationMode))}${cfg.protocol!=='Mock'?opts('视频模型','video_model',modelIds(cfg).map(m=>[m,m]),videoModel(cfg)):''}</div>
 ${hint(cfg.protocol==='Mock'?'本机示意片不模拟真实模型画质，参考图仅保留在快照。':cfg.protocol==='Seedance'?'按所选模式只附带图片，镜长请使用整数秒。':'已隐藏当前服务未配置的模式。')}${crewInputs(s)}
 ${actions(primary('只试这镜','trial'),btn('选择待生成镜头','batch'),inline('跳过试拍，手动导入','upload','video'))}
 ${variants?`<div class="notice">已有候选 ${variants} ${primary('去审片','tab','shots')}</div>`:''}
 ${actions(btn('镜头卡','shot-card'),inline('另做一版','another'),inline('设置服务','video-settings'))}</section>
 <section class="panel"><h2>首尾帧与衔接</h2>${linkFrame(s)}</section>
 </div><section class="panel"><div class="row"><h2>${s.id} · 生成草稿</h2>${chip(s.locked?'已锁定':s.approved?'已通过':'可编辑')}</div>
 ${form('shot-form',crewCopy(s)+shotFields(s)+area('补充提示词','prompt',s.prompt,2)+referenceFields(s)+actions(submit('保存本镜'),btn('导入 MP4','upload','video')))}
 </section></div>`;
};
main.addEventListener('change',e=>{
 if(e.target.name==='video_model')videoModels.set(serviceId,e.target.value);
 if(e.target.name==='service'){serviceId=e.target.value;render()}
 if(e.target.name==='mode'&&W.tab==='generate')generationMode=e.target.value;
});
const pretty=v=>esc(JSON.stringify(v,null,2));
async function preflight(ids,extra={}){
 assertCleanShots(ids);
 const o=await api('offer',{rev:P().rev,provider:serviceId,model:videoModel(activeService()),mode:generationMode,shots:ids,...extra});pendingOffer=o;
 pop('核对本次提交',`<p class="notice">${esc(o.provider)} · ${esc(videoModel(activeService()))} · ${esc(o.destination)}　共 ${o.count} 次 / ${o.seconds.toFixed(2)} 秒 / ${o.cost}　项目 r${o.rev}</p>
 ${hint(o.batch.when+(o.batch.autopoll?' · 可自动查询原编号并下载，最多 6 小时':'')+' · 本批并发 '+o.batch.parallel+' · 预算 '+(o.batch.budget?o.batch.budget+' 元':'未设')+' · 费用按配置单价估计，实际以服务商为准')}${o.skipped.map(hint).join('')}
 ${o.rows.map(r=>`<article class="report"><h3>${r.shot}　${r.seconds} 秒</h3>${hint('外发素材 · '+(r.outbound.join('、')||'无，全部在本机处理'))}
 ${details('实际提示词与模型参数',`<pre>${esc(r.snapshot.prompt)}\n${pretty(r.snapshot.parameters)}\n${pretty(r.snapshot.references)}</pre>`)}</article>`).join('')}
 ${o.count?actions(primary(o.mock?'确认提交本地 Mock':'确认外发并提交','commit'),btn('返回修改','close')):hint('没有可提交的镜头。需要不同版本时请选择单镜另做一版。')}`);
}
menus.trial=()=>preflight([S().id],{trial:true});
menus.another=()=>preflight([S().id],{another:true});
menus.batch=()=>pop('单独选择待生成镜头',form('batch-form',focusShots().map(s=>check(s.id+'　'+s.title+' · '+seconds(s.length_ms)+' 秒'+(s.approved?' · 已通过':s.locked?' · 锁定':''),s.id,false,s.approved||s.locked?'disabled':'')).join('')+queueFields()+hint('相同任务会在预检时剔除，试拍结束不会自动进入批量。')+submit('预检所选镜头')));
forms['batch-form']=(f,v)=>preflight(Object.keys(v).filter(k=>/^S\d+$/.test(k)),{parallel:+v.parallel,autopoll:!!v.autopoll,budget:v.budget,after:v.after?Math.floor(new Date(v.after).getTime()/1000):0});
menus.commit=async()=>{
 const result=await api('commit',{id:pendingOffer.id,rev:pendingOffer.rev});
 popup.close();toast('已提交 '+result.ids.length+' 项。可在任务中查看。');await pollJobs(true);
};
function currentSpan(){
 const s=S(),r=W.span;
 return r&&s&&r.id===P().id+s.id+s.selected?r.range:s?[s.start_ms,s.end_ms]:[];
}
views.director=()=>{
 const p=P(),s=S(),last=p.dialog.at(-1),choices=last&&s&&last.shot===s.id&&last.variant===s.selected;
 return `<section class="panel"><div class="row"><h2>AI 导演 ${guideButton('director')}</h2>${inline('收起','director')}</div>
 ${primary('打开导演 Agent　↗','agent','panel')}
 ${hint('快捷讨论 · 默认本地规则 · '+p.title+' · r'+p.rev)}
 <div class="notice" id="scope">${s?esc([s.episode,s.id,s.selected||'未选片',currentSpan().map(seconds).join(' – ')+' 秒'].join(' / ')):'尚未建立分镜'}</div>
 ${last?`<b>${esc(last.shot)} · ${esc(last.question)}</b><div class="notice">${esc(last.answer)}</div>`:hint('讨论当前镜头、修改范围或查询任务。输入 @ 可带入素材。')}
 ${form('assistant-form',area('导演对话','question','',3)+actions(submit('本地讨论'),s?btn('模型讨论本镜','ask-model','shot'):btn('用模型拆剧本','ask-model','plan'),btn('查任务','jobs'),btn('预览时间线修改','plan-text')))}
 ${hint('可试写“第3镜缩短两秒，第5镜换用第二版，配乐结尾淡出”。按稳定镜号定位，预览后再确认。')}${choices?actions(btn('预检单镜候选','ask-candidate'),inline('调整剪辑点','tab','shots'),picture(s)?btn('独立数字推镜','zoom'):''):''}
 ${details('近期对话与已确认决定',hint(p.summary)+p.dialog.slice(-8).map(x=>`<p class="notice">${esc(x.shot+' '+x.question+'\n'+x.answer)}</p>`).join('')+p.decisions.map(d=>hint('r'+d.rev+' · '+d.text)).join(''))}
 ${details('我的风格 · 仅本项目',form('style-form',area('明确保存后才参与提示词','value',p.personal||'',2)+submit('保存风格')+p.style_history.map((x,i)=>inline('还原 '+(x||'停用'),'restore-style',i)).join('')))}
 </section>`;
};
forms['assistant-form']=(f,v)=>{
 const refs=catalog().filter(a=>v.question.includes('〔'+uid(a)+'〕')).map(a=>({id:a.id,version:a.version}));
 return edit({op:'assistant',question:v.question,shot:S()?.id,span:currentSpan(),refs},f);
};
menus['ask-candidate']=()=>{
 const a=P().dialog.at(-1);
 if(a.rev!==P().rev)throw Error('建议后项目已有变更，请按当前版本重新讨论。');
 return preflight([S().id],{instruction:a.question,rev:a.rev,another:true});
};
forms['style-form']=(f,v)=>edit({op:'style',value:v.value},f);
menus['restore-style']=i=>edit({op:'style',value:P().style_history[+i]});
