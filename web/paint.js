'use strict';
// One drawing surface per project and shot. Gallery entries are immutable versions.
(()=>{
const modes={create:'文生图',edit:'对话改图',inpaint:'局部重绘',outpaint:'扩图',compare:'版本对比'};
const labels={running:'绘图中',done:'已入库',unknown:'需核对',failed:'未完成'};
let d, scope='', project='', engine, displayed, cursor, turn=0, busyPaint=false, checkTimer, records=[], preview, generation=0;
const images=()=>P()?.catalog.filter(a=>a.image&&a.image.startsWith('assets/'))||[];
const asset=k=>images().find(a=>uid(a)===k);
const meta=a=>a?.art?.paint;
const thumb=(a,label='')=>a?`<img src="${esc(file(a.image))}" alt="${esc(label||a.name)}" loading="lazy">`:'';
const selected=(k,v)=>k===v?' selected':'';
const option=(k,t,v)=>`<option value="${esc(k)}"${selected(k,v)}>${esc(t)}</option>`;
const current=()=>W.page==='paint'&&P()?.id===project&&!!$('#pd-desk');
const protectedMode=()=>['inpaint','outpaint'].includes(d.mode);
// API opt-in belongs to the open drawing session. Never persist it in drafts.
let apiChosen=false;
const localMode=()=>protectedMode()&&d.local===true;
const routeKind=()=>localMode()?'fill':apiChosen?'api':'simulate';
const isSim=a=>a?.simulated||meta(a)?.route==='simulate';
const samples={create:'黄昏，山间湖面上有一艘小帆船。',edit:'改为冷色调',inpaint:'把选区改为暖色调',outpaint:'向画布外延展'};
const demoTips={create:'用山湖样图练习构图。试试「黄昏」「夜景」「黑白」。',edit:'用调色演示修改。支持暖色、冷色、黑白、夜景、提亮。',inpaint:'只调整涂抹区域的颜色。试试「暖色」「黑白」或「提亮」。',outpaint:'镜像延展边缘，保留原图。可在下方记录扩图意图。'};
const line=a=>a?.art?.paint?.instruction||a?.art?.prompt||a?.name||'';
const version=a=>{const n=images().findIndex(x=>uid(x)===uid(a));return 'V'+String(n+1).padStart(2,'0')};
const label=a=>version(a)+' · '+a.name;
const optsFor=(k,list=images())=>[...list].reverse().map(a=>option(uid(a),label(a),k)).join('');
const sessionKey=()=> 'paint43/'+P().id+'/'+(S()?.id||'book');
const viewRoot=()=>$('#pd-desk');
const tools=(l,a,v='',cl='')=>btn(l,'pd-'+a,v,cl);
function editMark(){
 const data=JSON.stringify([routeKind(),d.mode,d.base,d.prompt,d.strokes,d.inverse,d.pad,d.local,d.replacement,d.refs,d.card,d.size,d.history,d.provider,d.model]);
 let h=2166136261;for(let i=0;i<data.length;i++)h=Math.imul(h^data.charCodeAt(i),16777619);
 return h
}
function keep(){
 if(!d||!scope)return;
 try{local(scope,d)}catch{toast('本机草稿空间已满，暂时只保留在本页。请导出或减少笔触。',true)}
}
function adopt(key,asEdit=true){
 if(key!==d.base){d.strokes=[];d.redo=[];d.inverse=false;d.zoom=1;d.base=key;d.alt=''}
 if(asEdit)d.mode='edit';
}
function restore(override=''){
 const k=sessionKey(),previous=readLocal(k)||{};
 apiChosen=false;preview=null;generation++;
 project=P().id;scope=k;
 d=Object.assign({base:'',mode:'create',prompt:'',refs:[],card:'',size:'auto',history:true,
  pad:[128,0,128,0],radius:48,strokes:[],redo:[],inverse:false,brush:'paint',zoom:1,alt:'',side:false,
  local:false,replacement:'',provider:'',model:'',slider:50,details:false},previous);
 if(!Object.hasOwn(modes,d.mode))d.mode='create';
 for(const k of ['refs','strokes','redo'])if(!Array.isArray(d[k]))d[k]=[];
 if(!Array.isArray(d.pad)||d.pad.length!==4||!d.pad.every(v=>Number.isInteger(v)&&v>=0&&v<=4096))d.pad=[128,0,128,0];
 if(typeof d.prompt!=='string')d.prompt='';
 if(!Number.isFinite(d.zoom)||d.zoom<1||d.zoom>5)d.zoom=1;
 if(!Number.isFinite(d.radius)||d.radius<2||d.radius>320)d.radius=48;
 if(!['paint','rect','erase'].includes(d.brush))d.brush='paint';
 const validStroke=s=>s&&['paint','rect','erase'].includes(s.kind)&&Number.isFinite(s.r)&&s.r>=2&&s.r<=320&&Array.isArray(s.points)&&s.points.length&&s.points.every(t=>Array.isArray(t)&&t.length===2&&t.every(Number.isFinite));
 if(!d.strokes.every(validStroke)||!d.redo.every(validStroke)){
  d.strokes=[];d.redo=[];d.inverse=false;toast('本机笔触草稿损坏，请重新核对选区。底图与文字已保留。',true)
 }
 if(!(P().paint_cards||[]).some(r=>r.id===d.card))d.card='';
 if(!asset(d.replacement))d.replacement='';
 if(override&&asset(override)){adopt(override);d.prompt=''}
 if(!asset(d.base)){
  const key=S()?.first?.asset||S()?.layout?.asset;
  const existing=key&&images().find(a=>a.image===key);
  adopt(existing?uid(existing):images().length?uid(images().at(-1)):'',false);
 }
 if(d.mode==='compare'&&(images().length<2||!asset(d.alt)||d.alt===d.base))d.mode='edit';
 if(!d.base&&d.mode!=='create')d.mode='create';
 d.refs=d.refs.filter(k=>asset(k));
 if(!previous.mode&&override==='shot'){
  d.prompt=S()?.image_prompt||rowOf(S())?.copy?.image||'';
  if(d.base)d.mode='edit';
 }
 pickEngine();
 records=[];busyPaint=false;
 keep()
}
function pickEngine(){
 const items=crewArtServices();
 if(!d.provider){
  const cfg=items.find(a=>a.id===services.defaults['图像'])||items[0];
  if(cfg){d.provider=cfg.id;d.model=cfg.model}
 }
 engine=items.find(a=>a.id===d.provider);
}
function repaint(){
 if(!current())return;
 keep();const y=scrollY, scroll=$('#pd-strip')?.scrollLeft||0;
 render();window.scrollTo(0,y);if($('#pd-strip'))$('#pd-strip').scrollLeft=scroll;
}
function route(){
 const q=new URLSearchParams({paint:1});
 if(P())q.set('project',P().id);
 if(S())q.set('frame',S().id);
 history.replaceState(null,'','/?'+q);
}
menus.paint=async (arg='')=>{
 if(popup.open)popup.close();
 if(W.page==='project'&&arg==='shot')requireSaved();
 await refreshRecent();services=await request('/api/services');
 if(P()){
  const id=P().id,shot=W.shot;
  const data=await request('/api/p/'+id);
  W.shot=shot;loadProject(data);restore(arg);
 }
 route();page('paint');
};
async function switchProject(id){
 const res=await request('/api/p/'+id);
 W.shot=P()?.id===id?W.shot:readLocal(id).shot||'';loadProject(res);restore();route();page('paint');
}
menus['pd-new']=()=>pop('新建画册',form('pd-new',input('画册名称','title','新画册','text','maxlength="90" required')+hint('画册保存在「我的项目」，可以只做图片，稍后再添加镜头。')+submit('建立画册')));
forms['pd-new']=async(f,v)=>{
 if(!v.title.trim())throw Error('请输入名称。');
 const result=await request('/api/projects',{title:v.title,mode:'manual'});
 popup.close();loadProject(result);await refreshRecent();restore();route();page('paint');
};
menus['pd-settings']=()=>showServices('图像');
menus['pd-return']=()=>openProject(P().id,'brief',W.shot);
menus['pd-refresh']=()=>{if(popup.open)popup.close();return switchProject(P().id)};
menus['pd-shot']=()=>{if(S()){d.prompt=S().image_prompt||rowOf(S())?.copy.image||'';repaint()}};
const projectPicker=()=>`<select id="pd-project" aria-label="选择绘图项目">${P()?'':option('','选择已有项目','')}${W.projects.map(a=>option(a.id,a.title,P()?.id)).join('')}</select>`;
function top(){
 return `<div class="pd-top"><div class="pd-title"><span class="pd-glyph">${icon('paint')}</span><h1>AI 绘图工作室</h1>${guideButton('paint')}</div>
 <div class="pd-tools">${projectPicker()}${tools('＋ 新建画册','new')}${P()?.shots.length?tools('返回分镜','return') :''}</div></div>`
}
function empty(msg,caption){
 return `<div class="pd-empty"><svg viewBox="0 0 168 102" width="150" fill="none" aria-hidden="true">
 <path d="M7 29V7h25m104 0h25v22M7 73v22h25m104 0h25V73" stroke="#88d7bd" stroke-width="1.4"/>
 <circle cx="111" cy="39" r="14" fill="#f0c580"/>
 <path d="m23 78 43-52 53 52H23Z" fill="#346558"/><path d="m56 78 40-31 25 12 24 19Z" fill="#75b4a1"/>
 <path d="M27 78h119" stroke="#aacbbe"/></svg>
 <strong>${msg}</strong><p>${caption}</p>${P()?`<div class="pd-tools">${d.mode==='create'&&routeKind()==='simulate'?tools('试用示例','sample','','primary'):''}${tools('导入图片','upload')}</div>`:tools('新建画册','new','','primary')}</div>`
}
function tabs(){
 return `<div class="pd-tabs" role="group" aria-label="绘图工具">${Object.entries(modes).map(([k,v])=>`<button type="button" data-action="pd-mode" data-value="${k}" aria-pressed="${d.mode===k}">${v}</button>`).join('')}</div>`
}
function bar(){
 const a=asset(d.base);
 if(d.mode==='inpaint'&&a)return `<div class="pd-toolbar"><div class="pd-tools">${[['paint','画笔'],['erase','橡皮'],['rect','矩形']].map(([v,t])=>tools(t,'tool',v,d.brush===v?'pd-on':'')).join('')}<label>笔宽 <input aria-label="笔宽" id="pd-radius" type="range" min="2" max="320" value="${d.radius}"><output id="pd-r">${d.radius}</output></label></div><div class="pd-tools">${tools('撤销','undo')}${tools('重做','redo')}${tools('反选','invert','',d.inverse?'pd-on':'')}${tools('清空','clear')}</div></div>`;
 if(d.mode==='outpaint'&&a)return `<div class="pd-toolbar"><div class="pd-tools">${['左','上','右','下'].map((n,i)=>`<label>${n}<input aria-label="${n}侧扩展像素" type="number" min="0" max="4096" data-pad="${i}" value="${d.pad[i]}"></label>`).join('')} px</div><div class="pd-tools">${tools('横向','pad','x')}${tools('纵向','pad','y')}${tools('四周','pad','all')}</div></div>`;
 return ''
}
function surface(){
 if(d.mode==='compare')return comparison();
 const a=asset(d.base);
 const msg=d.mode==='create'?(routeKind()==='simulate'?'试画一张分镜':'写下你想拍的画面'):'选择需要修改的底图';
 const caption=d.mode==='create'?(routeKind()==='simulate'?'用示例练习文生图，或导入自己的图片开始改图。':'直接输入文字，或导入图片后继续创作。'):'支持 PNG、JPEG、WebP，也能选择项目里的分镜图。';
 return `<div class="pd-board"><div class="pd-boardtop"><span>${d.mode==='create'?'新画面 · '+esc(d.size):a?esc(label(a)):'画布'}</span>
 <div class="pd-tools">${a&&d.mode!=='create'?tools('−','zoom','-')+tools(d.zoom===1?'适应':Math.round(d.zoom*100)+'%','zoom','0')+tools('＋','zoom','+')+dl('下载',a.image):''}</div></div>
 ${bar()}<div class="pd-field" id="pd-field">${!a||d.mode==='create'?empty(msg,caption):`<div class="pd-frame" id="pd-frame"><canvas id="pd-image"></canvas><canvas id="pd-mask" aria-label="涂抹修改范围"></canvas><span id="pd-cursor"></span></div>`}</div>
 <div class="pd-caption"><span id="pd-caption">${d.mode==='inpaint'?'珊瑚色为可修改区 · Ctrl Z 撤销笔触':d.mode==='outpaint'?'网格为待填充区域 · 原图像素保留':d.mode==='create'?'当前不使用底图':'当前版本作为下一轮的底图'}</span><span id="pd-dims"></span></div></div>`
}
function filmstrip(){
 const all=images().reverse();
 return `<section class="pd-reel"><div class="pd-row"><strong>图库与版本 <small>${all.length}</small></strong><div class="pd-tools">${tools('导入图片','upload')}${tools('刷新','refresh')}</div></div>
 <input id="pd-file" type="file" multiple hidden accept="image/png,image/jpeg,image/webp">
 <div id="pd-strip">${all.map(a=>`<button class="pd-pic" title="${esc(label(a))}" data-action="pd-pick" data-value="${esc(uid(a))}" aria-pressed="${d.base===uid(a)&&d.mode!=='create'}">${thumb(a)}<span>${version(a)} · ${isSim(a)?'模拟':esc(modes[meta(a)?.mode]||a.kind)}</span></button>`).join('')||`<p>导入的原图和每一轮候选都会保存在这里。可直接把图片拖进工作室。</p>`}</div></section>`
}
function comparison(){
 const a=asset(d.alt),b=asset(d.base);
 if(!a||!b)return `<div class="pd-board">${empty('需要两张图片','导入第二张图片，或在原图上继续修改。')}</div>`;
 return `<div class="pd-board"><div class="pd-toolbar pd-ab"><label>A<select id="pd-a">${optsFor(d.alt)}</select></label><label>B<select id="pd-b">${optsFor(d.base)}</select></label>${tools(d.side?'滑动对比':'并排对比','side')}</div>
 <div class="pd-field pd-compare ${d.side?'pd-side':''}" style="--split:${d.slider}%"><figure>${thumb(a)}<b>A</b></figure><figure>${thumb(b)}<b>B</b></figure>${d.side?'':`<i></i><input aria-label="对比滑块" id="pd-split" type="range" min="0" max="100" value="${d.slider}">`}</div>
 <div class="pd-caption">${tools('从 A 继续','branch',uid(a))}${d.side?'完整画幅':'拖动分界线'}${tools('从 B 继续','branch',uid(b))}</div></div>`
}
function proof(a){
 if(!a)return '';
 const m=meta(a);
 return `<article class="pd-proof"><strong>${esc(label(a))}</strong><p>${esc(line(a))}</p>${m?hint((m.dims||[]).join(' × ')+' · '+a.art.model+(m.checked?' · 保护区校验通过':'')+(m.changed?' · 回传时项目已变，请复核':'')):''}
 ${a.art?.prompt?details('实际发送的提示词',`<pre>${esc(a.art.prompt)}</pre>`):''}
 <div class="pd-tools">${dl('下载',a.image)}${m?.parent&&asset(m.parent)?tools('回到上版','branch',m.parent):''}${a.art?tools('复用要求','reuse',uid(a)):''}</div></article>`
}
function binder(){
 const a=asset(d.base);
 if(!a||d.mode==='create')return '';
 const targets=P().catalog.filter(a=>['场景','道具','人物','造型'].includes(a.kind)&&!P().catalog.some(b=>b.id===a.id&&b.version>a.version));
 return `<section class="pd-deliver"><div class="pd-row"><strong>使用 ${version(a)}</strong>${inline('撤销项目操作','history-edit','undo')}</div><div class="pd-tools">
 ${S()?['设为首帧','设为尾帧','设为参考'].map((t,i)=>tools(t,'apply',['first','last','ref'][i])).join(''):tools('新建第一个镜头','addshot')}
 ${targets.length?tools('定妆与场景','assign'):''}${tools('从此图继续','branch',d.base)}</div>
 ${hint(S()?'只在确认后写入 '+S().id+'。已锁定或通过的镜头受保护。':'此画册可作为独立项目使用。')}</section>`
}
function refGrid(card){
 const list=images().reverse();
 return `<div class="pd-refgrid">${list.map(a=>`<label title="${esc(label(a))}">${thumb(a)}<input type="checkbox" name="${card?'card-image':'pd-ref'}" value="${esc(uid(a))}" ${(card?d.base===uid(a):d.refs.includes(uid(a)))?'checked':''}><span>${version(a)}</span></label>`).join('')}</div>`
}
function chain(a){
 const rows=[],visited=new Set();
 while(a&&meta(a)&&!visited.has(uid(a))){
  visited.add(uid(a));rows.push(a);a=asset(meta(a).parent);
 }
 return rows.reverse()
}
function panel(){
 const a=asset(d.base),card=(P().paint_cards||[]).find(c=>c.id===d.card);
 if(d.mode==='compare')return `<div class="pd-panel"><h2>版本详情</h2>${proof(asset(d.alt))}${proof(a)}${binder()}</div>`;
 const thread=d.mode!=='create'&&a?chain(a):[];
 const available=crewArtServices();
 const isLocal=localMode(),demo=routeKind()==='simulate';
 const switches=[['simulate','本机模拟'],['api','图像 API'],...(protectedMode()?[['fill','本地合成']]:[])];
 const selector=`<div class="pd-segment" role="group" aria-label="处理方式">${switches.map(([k,title])=>`<button type="button" class="btn" data-action="pd-route" data-value="${k}" aria-pressed="${k===routeKind()}">${title}</button>`).join('')}</div>`;
 const demoNote=`<div class="pd-demo"><div class="pd-row"><strong>本机模拟 · 不调用模型</strong>${inline('配置模型','pd-settings')}</div><p>${demoTips[d.mode]} 无外发，免密钥。</p></div>`;
 const rows=thread.map(x=>`<button type="button" class="pd-turn" data-action="pd-branch" data-value="${esc(uid(x))}">${thumb(x)}<span><b>${version(x)} · ${isSim(x)?'模拟 · ':''}${esc(modes[meta(x).mode])}</b>${esc(line(x))}</span></button>`).join('');
 const options=`<div class="pd-row"><strong>图像服务</strong>${inline('配置模型','pd-settings')}</div>
 ${available.length?`<div class="pd-pair"><select id="pd-provider" aria-label="图像服务">${engine?'':option('','重新选择服务','')}${available.map(i=>option(i.id,i.name,d.provider)).join('')}</select><select id="pd-model" aria-label="选择绘图模型">${engine?(!modelIds(engine).includes(d.model)?option('','请选择模型',''):'')+modelIds(engine).map(m=>option(m,m,d.model)).join(''):''}</select></div>`:hint('还没有图像服务。先配置 Images API，或用两张本地图片试试局部合成与扩图。')}`;
 const choices=`<div class="pd-row"><strong>${demo?'角色参考':'角色一致性'}</strong>${inline('＋ 保存角色卡','pd-card')}</div>
 <select id="pd-card-choice" aria-label="角色卡">${option('','不使用角色卡',d.card)}${(P().paint_cards||[]).map(c=>option(c.id,c.name+' · '+c.images.length+' 张',d.card)).join('')}</select>
 ${card?`<div class="pd-cardline">${card.images.map(k=>thumb(asset(k))).join('')}<small>${esc(card.detail||'保持外貌与造型')}</small></div>`:''}
 ${images().length?`<details id="pd-refs" ${d.details?'open':''}><summary>其他参考图 · 已选 <span id="pd-count">${d.refs.length}</span></summary>${refGrid(false)}${hint('底图、角色卡与参考图合计最多 4 张。')}</details>`:''}`;
 return `<aside class="pd-panel">
 <div class="pd-row"><h2>${modes[d.mode]}</h2>${S()?inline('带入本镜提示词','pd-shot'):''}</div>
 ${selector}
 ${isLocal?`<label>填充图<select id="pd-fill">${option('','选择本地填充图','')}${optsFor(d.replacement,images().filter(o=>uid(o)!==d.base))}</select></label>${hint('仅在本机将填充图按画布比例居中裁切，再合成到可修改区。不会生成新内容。')}`:demo?demoNote:options}
 ${!protectedMode()&&(!demo||d.mode==='create')?`<label>画幅规格<select id="pd-size">${[['auto','自动'],['1024x1024','方形 · 1024 × 1024'],['1536x1024','横向 · 1536 × 1024'],['1024x1536','纵向 · 1024 × 1536']].map(([k,l])=>option(k,l,d.size)).join('')}</select></label>`:''}
 ${rows&&!isLocal?`<div class="pd-thread">${rows}</div>${!demo&&meta(a)&&!meta(a).local?`<label class="pd-toggle"><input id="pd-history" type="checkbox" ${d.history?'checked':''}> 附上最近 4 轮 API 要求，每轮最多 800 字</label>`:''}`:''}
 <label class="pd-write">${isLocal||demo&&d.mode==='outpaint'?'版本备注（选填）':d.mode==='create'?'画面描述':'本轮修改要求'}
 <textarea id="pd-prompt" maxlength="5000" rows="4" placeholder="${demo?samples[d.mode]:isLocal?'记录本次合成用途':d.mode==='create'?'雨后的站台，低机位，暖色灯光映在水面上…':d.mode==='inpaint'?'把涂抹处的信封换成牛皮纸，保留手指…':d.mode==='outpaint'?'向两侧延伸站台，延续阳光和地砖透视…':'把背景改为黄昏，保留人物姿态和构图…'}">${esc(d.prompt)}</textarea></label>
 ${!isLocal?choices:''}${demo&&(d.card||d.refs.length)?hint('模拟仅核对所选参考，不生成相似人物。'):''}
 <div class="pd-submit">${!isLocal&&!demo&&!available.length?primary('设置图像服务','pd-settings'):primary(demo?'预览模拟效果':isLocal?'预览本地合成':'预览本轮请求','pd-preview')}</div>
 <div id="pd-status" role="status"></div>${d.mode!=='create'?binder():''}
 </aside>`
}
views.paint=()=>{
 if(!P())return `<div class="pd-page">${top()}<section class="pd-board pd-start">${empty('从一张图开始','选择已有项目或新建画册。默认使用本机模拟，无需密钥和模型。')}</section></div>`;
 if(scope!==sessionKey())restore();
 return `<div class="pd-page" id="pd-desk">${top()}<div class="pd-row pd-modes">${tabs()}
 ${P().shots.length?`<select id="pd-framepick" aria-label="选择镜头">${P().shots.map(s=>option(s.id,s.id+' · '+s.title,W.shot)).join('')}</select>`:''}</div>
 <div class="pd-grid"><div class="pd-work">${surface()}${filmstrip()}${d.mode!=='create'&&d.mode!=='compare'&&asset(d.base)?proof(asset(d.base)):''}</div>${panel()}</div></div>`
};
menus['pd-mode']=k=>{
 if(k==='compare'){
  const choices=images().filter(a=>uid(a)!==d.base);
  if(images().length<2||!d.base||!choices.length)return toast('请先导入或生成至少两张图片。');
  if(!asset(d.alt)||d.alt===d.base)d.alt=asset(meta(asset(d.base))?.parent)?meta(asset(d.base)).parent:uid(choices.at(-1));
 }
 d.mode=k;repaint()
};
menus['pd-branch']=key=>{adopt(key);d.prompt='';d.local=false;repaint()};
menus['pd-reuse']=key=>{const x=asset(key),m=meta(x);d.prompt=line(x);
 if(m){d.card=m.card?.id||'';d.refs=m.refs||[]}
 if(d.mode==='compare')d.mode='edit';repaint()};
menus['pd-pick']=key=>{
 const prev=d.base;
 if(d.mode==='compare'){if(key!==prev){adopt(key,false);d.alt=prev}}
 else adopt(key,d.mode==='create');
 repaint()
};
menus['pd-route']=k=>{
 if(!['simulate','api','fill'].includes(k)||k==='fill'&&!protectedMode())return;
 apiChosen=k==='api';d.local=k==='fill';preview=null;repaint()
};
menus['pd-sample']=async()=>{
 if(routeKind()!=='simulate'||d.mode!=='create')return;
 if(!d.prompt.trim()){d.prompt=samples.create;$('#pd-prompt').value=d.prompt;keep()}
 await menus['pd-preview']()
};
menus['pd-upload']=()=>$('#pd-file').click();
async function upload(files){
 const items=[...files],pid=P().id;
 if(!items.length)return;
 if(items.length>12)throw Error('一次最多导入 12 张图片。');
 const old=d.base;
 try{
  for(const f of items){
   if(!/\.(png|jpg|jpeg|webp)$/i.test(f.name)||f.size>32*1024*1024)throw Error('请选择 32 MB 以内的 PNG、JPG 或 WebP。');
   let obj;try{obj=await createImageBitmap(f)}catch{throw Error('无法解码这张图片。')}
   const ok=obj.width<=8192&&obj.height<=8192&&obj.width*obj.height<=16777216;
   obj.close();if(!ok)throw Error('单边请控制在 8192 像素内，最多 16777216 像素。');
   await uploadFile(f,{kind:'image',id:pid,shot:W.shot,rev:P().rev});
   const latest=uid(images().at(-1));
   if(localMode()&&old)d.replacement=latest;else adopt(latest,d.mode==='create');
  }
  toast('已导入 '+items.length+' 张，原图保留。')
 }finally{repaint()}
}
menus['pd-card']=()=>{
 if(!images().length)throw Error('请先导入定妆图，或在工作室生成一张。');
 pop('保存角色卡',form('pd-card',input('角色名称','name','','text','required maxlength="60"')+
  area('要保持的特征','detail','',2)+hint('选择 1 至 3 张定妆图。卡片在本项目的其他镜头中也能使用。')+refGrid(true)+submit('保存并选用')),true)
};
forms['pd-card']=async(f,v)=>{
 const result=await api('patch',{op:'paint-profile',name:v.name,detail:v.detail,images:new FormData(f).getAll('card-image'),rev:P().rev});
 loadProject(result);d.card=P().paint_cards.at(-1).id;popup.close();repaint()
};
menus['pd-side']=()=>{d.side=!d.side;repaint()};
menus['pd-addshot']=async()=>{
 await edit({op:'add_shot',title:'画册镜头'});W.shot=P().shots.at(-1).id;restore();repaint();
};
menus['pd-apply']=async role=>{
 assertCleanShots([W.shot]);
 if(S().locked||S().approved)throw Error('此镜已锁定或已通过，请先在分镜里解除保护。');
 if(!confirm('把 '+label(asset(d.base))+' 用于 '+S().id+' 的'+({first:'首帧',last:'尾帧',ref:'参考图'})[role]+'？原始文件保留。'))return;
 await edit({op:'crew-frame',shot:W.shot,role,image:byTag(d.base)});toast(W.shot+' 已更新，可撤销项目操作。')
};
menus['pd-assign']=()=>{
 const list=P().catalog.filter(a=>['场景','道具','人物','造型'].includes(a.kind)&&!P().catalog.some(b=>b.id===a.id&&b.version>a.version));
 pop('将图片用于美术资产',hint('确认后建立新版。只更新未锁定、未通过的镜头。')+list.map(a=>tools(a.kind+' · '+a.name+' v'+a.version,'commit',uid(a))).join(' '))
};
menus['pd-commit']=async key=>{
 const ids=P().shots.filter(s=>!s.locked&&!s.approved&&s.refs.some(r=>uid(r)===key)).map(s=>s.id);
 assertCleanShots(ids);
 if(!confirm('建立新版本，更新引用的镜头 '+(ids.join('、')||'无')+'？'))return;
 await edit({op:'crew-assign',target:byTag(key),image:byTag(d.base)});toast('美术版本已保存。')
};
// Keep all brush points in source pixels. The DOM scales only the view.
function layout(){
 const box=$('#pd-frame'),field=$('#pd-field'),c=$('#pd-image');if(!box||!c)return;
 const factor=Math.max(.001,Math.min((field.clientWidth-28)/c.width,(field.clientHeight-28)/c.height))*d.zoom;
 box.style.width=c.width*factor+'px';box.style.height=c.height*factor+'px';
}
function stroke(ctx,s){
 const {kind,points,r}=s;
 ctx.globalCompositeOperation=kind==='erase'?'destination-out':'source-over';
 ctx.fillStyle=ctx.strokeStyle='#ff654e';ctx.lineWidth=r;ctx.lineCap='round';ctx.lineJoin='round';
 const [x,y]=points[0];
 if(kind==='rect'){
  const [a,b]=points.at(-1);ctx.fillRect(x,y,a-x,b-y)
 }else if(points.length<2){
  ctx.beginPath();ctx.arc(x,y,r/2,0,Math.PI*2);ctx.fill()
 }else{
  ctx.beginPath();ctx.moveTo(x,y);
  for(const [a,b] of points.slice(1))ctx.lineTo(a,b);
  ctx.stroke()
 }
}
function draw(extra){
 const c=$('#pd-mask');if(!c)return;
 const ctx=c.getContext('2d');
 ctx.clearRect(0,0,c.width,c.height);
 for(const s of d.strokes)stroke(ctx,s);
 if(extra)stroke(ctx,extra);
 if(d.inverse){ctx.globalCompositeOperation='xor';ctx.fillStyle='#ff654e';ctx.fillRect(0,0,c.width,c.height)}
 ctx.globalCompositeOperation='source-over'
}
function setCanvas(){
 const c=$('#pd-image'),mask=$('#pd-mask');
 if(!c||!displayed||(!current()&&W.page!=='help'))return;
 const [l,t,r,b]=d.mode==='outpaint'?d.pad:[0,0,0,0];
 const w=displayed.naturalWidth+l+r,h=displayed.naturalHeight+t+b;
 if(w>8192||h>8192||w*h>16777216){
  $('#pd-dims').textContent='超出像素上限，请减小范围';$('#pd-frame').hidden=true;return
 }
 $('#pd-frame').hidden=false;
 c.width=mask.width=w;c.height=mask.height=h;
 const ctx=c.getContext('2d');ctx.drawImage(displayed,l,t);
 mask.classList.toggle('pd-drawing',d.mode==='inpaint');
 if(d.mode==='inpaint')draw();
 $('#pd-dims').textContent=w+' × '+h+' px';
 layout()
}
let watch;
function canvas(){
 if(watch)watch.disconnect();
 displayed=null;cursor=null;
 const c=$('#pd-mask'),original=asset(d.base);
 if(!c||!original)return;
 const src=new Image();
 src.onload=()=>{if(!c.isConnected||W.page!=='paint'&&W.page!=='help')return;
  displayed=src;setCanvas();watch=new ResizeObserver(()=>layout());watch.observe($('#pd-field'))
 };
 src.onerror=()=>{if(c.isConnected)$('#pd-caption').textContent='原图无法读取，请检查素材或重新导入。'};
 src.src=file(original.image);
 if(d.mode!=='inpaint')return;
 const point=e=>{
  const rect=c.getBoundingClientRect();
  return [Math.round((e.clientX-rect.left)*c.width/rect.width),Math.round((e.clientY-rect.top)*c.height/rect.height)]
 };
 const dot=$('#pd-cursor');
 function move(e){
  const pos=point(e),scale=c.clientWidth/c.width;
  Object.assign(dot.style,{display:'block',left:pos[0]*scale+'px',top:pos[1]*scale+'px',width:d.radius*scale+'px',height:d.radius*scale+'px'});
  if(cursor&&cursor.id===e.pointerId){
   if(cursor.kind==='rect')cursor.points[1]=pos;
   else if(pos.join()!=cursor.points.at(-1).join())cursor.points.push(pos);
   draw(cursor)
  }
 }
 c.onpointerdown=e=>{
  if(cursor||e.button!==0||!displayed)return;
  c.setPointerCapture(e.pointerId);cursor={kind:d.brush,r:d.radius,id:e.pointerId,points:[point(e)]};
  move(e);draw(cursor)
 };
 c.onpointermove=move;
 c.onpointerleave=()=>dot.style.display='none';
 c.onpointerup=e=>{
  if(cursor?.id!==e.pointerId)return;
  move(e);d.strokes.push(cursor);cursor=null;d.redo=[];keep();dot.style.display='none';
 };
 c.onpointercancel=()=>{cursor=null;draw();dot.style.display='none'}
}
menus['pd-tool']=k=>{d.brush=k;repaint()};
menus['pd-undo']=()=>{if(d.strokes.length)d.redo.push(d.strokes.pop());draw();keep()};
menus['pd-redo']=()=>{if(d.redo.length)d.strokes.push(d.redo.pop());draw();keep()};
menus['pd-clear']=()=>{d.strokes=[];d.redo=[];d.inverse=false;draw();keep()};
menus['pd-invert']=()=>{d.inverse=!d.inverse;repaint()};
menus['pd-zoom']=k=>{d.zoom=k==='0'?1:Math.max(1,Math.min(5,d.zoom+(k==='+'?.5:-.5)));layout();keep();
 const n=$('[data-action=pd-zoom][data-value="0"]');n.textContent=d.zoom===1?'适应':Math.round(d.zoom*100)+'%'};
menus['pd-pad']=k=>{
 const x=k==='y'?0:Math.min(1024,Math.ceil((displayed?.naturalWidth||1024)/4));
 const y=k==='x'?0:Math.min(1024,Math.ceil((displayed?.naturalHeight||1024)/4));
 d.pad=[x,y,x,y];repaint()
};
main.addEventListener('input',e=>{
 if(!current())return;
 const t=e.target;
 if(t.id==='pd-prompt')d.prompt=t.value;
 else if(t.id==='pd-radius'){d.radius=+t.value;$('#pd-r').textContent=t.value}
 else if(t.id==='pd-split'){d.slider=+t.value;t.parentElement.style.setProperty('--split',t.value+'%')}
 else if(t.dataset.pad!=null){d.pad[+t.dataset.pad]=Math.min(4096,Math.max(0,Math.trunc(+t.value)));setCanvas()}
 else return;
 keep()
});
main.addEventListener('change',e=>{
 if(W.page!=='paint')return;
 const t=e.target,k=t.value;
 if(W.busy&&['pd-project','pd-framepick'].includes(t.id)){t.value=t.id==='pd-project'?P()?.id||'':W.shot;return}
 if(t.id==='pd-project'&&k)return safe(()=>switchProject(k));
 if(!current())return;
 if(t.id==='pd-framepick'){
  W.shot=k;local(P().id,{tab:'brief',shot:k});restore();route();repaint();return
 }
 if(t.id==='pd-file')return safe(()=>upload(t.files));
 if(t.id==='pd-size')d.size=k;
 else if(t.id==='pd-history')d.history=t.checked;
 else if(t.id==='pd-fill')d.replacement=k;
 else if(t.id==='pd-model')d.model=k;
 else if(t.id==='pd-provider'){d.provider=k;pickEngine();d.model=engine?.model||'';repaint()}
 else if(t.id==='pd-card-choice'){d.card=k;repaint()}
 else if(t.name==='pd-ref'){
  d.refs=$$('[name=pd-ref]:checked',main).map(el=>el.value);$('#pd-count').textContent=d.refs.length+''
 }else if(t.id==='pd-a'||t.id==='pd-b'){
  if(t.id==='pd-a'){if(k===d.base)adopt(d.alt,false);d.alt=k}
  else{const a=k===d.alt?d.base:d.alt;adopt(k,false);d.alt=a}
  repaint()
 }else if(t.dataset.pad!=null)t.value=d.pad[+t.dataset.pad];
 keep()
});
main.addEventListener('toggle',e=>{if(current()&&e.target.id==='pd-refs'){d.details=e.target.open;keep()}},true);
for(const name of ['dragover','drop'])main.addEventListener(name,e=>{
 if(!current()||!e.dataTransfer.types.includes('Files'))return;
 e.preventDefault();if(name==='drop')safe(()=>upload(e.dataTransfer.files))
});
document.addEventListener('keydown',e=>{
 if(!current()||d.mode!=='inpaint'||popup.open||$('#notebook').open||e.target.closest('input,textarea,select')||!e.ctrlKey)return;
 const k=e.key.toLowerCase();if(['y','z'].includes(k)){e.preventDefault();menus[k==='y'||e.shiftKey?'pd-redo':'pd-undo']()}
});
function selectionPreview(){
 if(!protectedMode())return '';
 const source=$('#pd-image'),mask=$('#pd-mask');
 const c=document.createElement('canvas');
 const ratio=Math.min(1,840/source.width,440/source.height);
 c.width=source.width*ratio;c.height=source.height*ratio;
 const ctx=c.getContext('2d');
 ctx.scale(ratio,ratio);
 if(d.mode==='outpaint'){ctx.fillStyle='#ff9279';ctx.fillRect(0,0,source.width,source.height)}
 ctx.drawImage(source,0,0);
 if(d.mode==='inpaint'){ctx.globalAlpha=.6;ctx.drawImage(mask,0,0)}
 return `<img class="pd-mask-preview" src="${c.toDataURL()}" alt="珊瑚色修改范围">`
}
menus['pd-preview']=async()=>{
 if(!current()||busyPaint)return;
 if(d.mode!=='create'&&!asset(d.base))throw Error('请先导入或从图库选择底图。');
 if(protectedMode()&&(!displayed||$('#pd-frame')?.hidden))throw Error('请等待底图加载，并核对画布尺寸。');
 const kind=routeKind();
 if(kind==='api'&&(!engine||!modelIds(engine).includes(d.model)))throw Error('请选择可用的图像服务和模型。');
 if(kind==='simulate'&&!d.prompt.trim()&&d.mode!=='outpaint'){
  $('#pd-prompt').focus();throw Error('请写下模拟要求，例如「'+samples[d.mode]+'」。')
 }
 const body={op:'preview',route:kind,rev:P().rev,shot:W.shot,mode:d.mode,parent:d.base,instruction:d.prompt,
  size:d.size,refs:d.refs,card:d.card,local:kind!=='api',pad:d.pad};
 if(kind==='api')Object.assign(body,{provider:d.provider,model:d.model,history:d.history});
 if(kind==='fill')body.replacement=d.replacement;
 if(d.mode==='inpaint')body.mask=$('#pd-mask').toDataURL('image/png').split(',')[1];
 const image=kind==='simulate'?'':selectionPreview();
 const initial=scope,stamp=editMark(),q=await api('paint',body);
 if(!current()||initial!==scope)return;
 if(q.route!==kind||q.local!==(kind!=='api'))throw Error('绘图方式未能核对，请刷新工作台。');
 if(stamp!==editMark())throw Error('已修改画面或参数，请重新预览。');
 preview={...q,scope,stamp,mode:d.mode,base:d.base,prompt:d.prompt};
 const g=q.geometry,demo=q.route==='simulate';
 pop(demo?'本机模拟预览':q.local?'核对本地合成':'核对本轮绘图',`<div class="pd-confirm"><strong>${esc(q.shot||P().title)} · ${modes[q.mode]} · ${esc(q.model)}</strong>
 ${demo?`<figure class="pd-demo-preview"><img src="data:image/png;base64,${q.preview}" alt="本机模拟效果"><figcaption>模拟图 · ${q.dims.join(' × ')} px</figcaption></figure>${hint('仅供流程演练。没有外发或模型费用。保存模拟图会开启新的项目撤销记录。')}`:q.local?hint('仅处理本机图片，无外发、无模型费用。'):`<p class="notice">1 次图像请求，可能计费。发送下列文字和图片${g?'及蒙版':''}。服务商对蒙版与多图的支持各有不同。不会自动重试。</p>${hint(q.endpoint+' · '+q.size)}`}
 ${!q.local&&q.refs.some(r=>r.simulated)?`<p class="notice">本次将把模拟图作为图片发送给所选服务，请核对底图与参考图。</p>`:''}
 ${demo&&g?hint('原图受保护区域 '+g.protected.toLocaleString()+' 像素，保存时逐像素核验。'):''}
 ${g&&!demo?`<p>珊瑚色区域可改动 · ${g.output.join(' × ')} px · 保护 ${g.protected.toLocaleString()} 像素</p>${image}${hint('返回图先按画布比例居中裁切，工作室只取可改动范围并核对其他像素。请检查交界处。')}`:''}
 <div class="pd-sources">${[...q.refs,...(q.replacement?[q.replacement]:[])].map((r,i)=>`<figure>${thumb(r)}<figcaption>${i+1} · ${esc(r.name)}</figcaption></figure>`).join('')}</div>
 ${demo&&d.prompt?`<pre>${esc(d.prompt)}</pre>`:q.prompt?`<pre>${esc(q.prompt)}</pre>`:''}
 ${actions(primary(demo?'保存模拟图':q.local?'确认合成':'确认发送 1 次','pd-confirm'),btn('返回修改','close'))}</div>`,true)
};
menus['pd-confirm']=async()=>{
 const q=preview;
 if(!q||q.scope!==scope||!current()||q.route!==routeKind()||q.stamp!==editMark())throw Error('请重新核对本次请求。');
 preview=null;
 busyPaint=true;generation++;clearTimeout(checkTimer);
 d.submitted={token:q.token,mode:q.mode,base:q.base,prompt:q.prompt,stamp:q.stamp};keep();
 try{
  await api('paint',{op:'confirm',confirm:true,route:q.route,local:q.local,token:q.token});
  popup.close();showStatus('本地已受理，正在处理。离开此页不会重复提交。')
 }catch(e){
  if(popup.open&&$('#popup [data-action=pd-confirm]'))popup.close();toast(e.message+' 请刷新核对回执，未自动重发。',true)
 }finally{poll()}
};
popup.addEventListener('close',()=>{if(!popup.open)preview=null});
function showStatus(message=''){
 if(!current())return;
 const last=records[0],node=$('#pd-status');if(!node)return;
 node.innerHTML=`<p>${esc(message||(last?labels[last.state]+' · '+(last.message||'请等待结果'):'候选先入库，不会自动更换镜头。'))}</p>${last?inline('查看回执','pd-log'):''}`;
 for(const button of $$('[data-action=pd-preview],[data-action=pd-sample]',main))button.disabled=busyPaint;
}
menus['pd-log']=()=>pop('工作室回执',hint('本项目最近 40 项。本机模拟和本地合成没有模型费用。API 费用以服务商账单为准。')+records.map(r=>`<article class="report"><b>${esc([prettyDate(r.at),r.shot,modes[r.mode],r.model,labels[r.state]].filter(Boolean).join(' · '))}</b>${hint((r.message||'等待中')+' · '+r.id.slice(0,10)+(r.usage?.total_tokens?' · '+r.usage.total_tokens+' tokens':''))}${asset(r.result)?tools('查看这版','result',r.result):''}</article>`).join(''));
menus['pd-result']=key=>{popup.close();menus['pd-branch'](key)};
async function poll(){
 clearTimeout(checkTimer);
 if(!current())return;
 const n=++generation,id=project,frame=scope;
 const valid=()=>current()&&id===P().id&&frame===scope&&n===generation;
 try{
  const res=await api('paint',{op:'status'});
  if(!valid())return;
  records=res.rows;busyPaint=records.some(a=>a.state==='running');
  const saved=d.submitted,own=saved&&records.find(r=>r.id===saved.token);
  if(own&&own.state!=='running'&&!W.busy&&!popup.open&&!$('#notebook').open&&!cursor){
   if(own.state==='done'){
    const data=await request('/api/p/'+id);
    if(!valid())return;
    if(W.busy||popup.open||cursor||$('#notebook').open){checkTimer=setTimeout(poll,800);return}
    loadProject(data);
    const follow=!own.changed&&frame===sessionKey()&&saved.stamp===editMark()&&asset(own.result)&&d.base===saved.base&&d.mode===saved.mode&&d.prompt===saved.prompt;
    if(follow){
     adopt(own.result);d.prompt='';d.local=false;d.refs=[];d.alt=saved.base;
    }
    delete d.submitted;keep();repaint();toast(follow?(own.route==='simulate'?'模拟图已保存，可继续改图。':'候选已入库，可接着改图。'):'新候选已入库，保留当前编辑。');return
   }
   delete d.submitted;keep()
  }
  if(saved&&!own&&!busyPaint&&!W.busy){delete d.submitted;keep()}
  showStatus(res.rev!==P().rev&&!busyPaint?'本项目有更新，请点「刷新」读取新版本。':'');
  if(busyPaint||d.submitted)checkTimer=setTimeout(poll,800)
 }catch{if(valid()){showStatus('服务暂不可用，正在查询回执。不会重发。');checkTimer=setTimeout(poll,3500)}}
}
hooks.push(()=>{
 if(W.page!=='paint'){clearTimeout(checkTimer);watch?.disconnect();return}
 if(!P())return;
 route();canvas();showStatus();
 const strip=$('#pd-strip'),chosen=$('#pd-strip [aria-pressed=true]');
 if(chosen&&strip){
  const a=strip.getBoundingClientRect(),b=chosen.getBoundingClientRect();
  if(b.left<a.left)strip.scrollLeft+=b.left-a.left;
  else if(b.right>a.right)strip.scrollLeft+=b.right-a.right
 }
 const thread=$('.pd-thread');if(thread)thread.scrollTop=thread.scrollHeight;
 clearTimeout(checkTimer);checkTimer=setTimeout(poll,50)
});
document.addEventListener('paint-resume',()=>{if(current()){if(displayed)setCanvas();poll()}});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&current())poll()});
})();
