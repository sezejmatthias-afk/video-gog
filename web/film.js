'use strict';
// Per-shot blocking, asset handoff, preview and retargeting.
let deck,blenderStatus;
const builtin=[['human','关节人偶'],['parcel','行李箱'],['letter','信封'],['bench','长椅'],['cube','道具块']];
const poseNames=['站立','迈步','挥手','递出','接取','坐下','回望','读信','前伸'];
const filmModels=()=>P().models||[],filmFind=k=>filmModels().find(a=>a.id===k);
function filmSel(label,k,options,value){
 return `<label>${esc(label)}<select name="${k}">${options.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(value)?'selected':''}>${esc(l)}</option>`).join('')}</select></label>`;
}
const fnum=(label,k,v,min,max,step=.01)=>input(label,k,v,'number',`step="any" min="${min}" max="${max}" required`);
const filmKey=(t=0,x=0,y=0,r=0,pose=0)=>({t,x,y,r,z:0,arm:0,head:0,pose});
function makeTrack(asset='human',idx=0){
 const m=filmFind(asset);
 return {asset,name:m?.name.slice(0,50)||((builtin.find(q=>q[0]===asset)?.[1]||'模型')+' '+(idx+1)),size:({human:1.78,parcel:.64,bench:.47,letter:.15})[asset]||Math.min(100,Math.max(.05,m?.size[2]||1)),
  motion:'',clip:'',begin:1,end:0,delay:0,until:100,loops:1,root:false,freeze:false,carry:0,give:0,when:50,mapping:'',
  keys:[0,50,100].map(t=>filmKey(t,idx?Math.min(2.5,idx*.7):0))};
}
function newFilm(s){
 const stage=s.stage||window.initialStage(s);
 const camera=stage.frames.map((a,i)=>({t:i*50,pan:a.pan,depth:0,focus:a.focus,height:a.height,yaw:a.yaw,distance:a.distance,fov:a.fov}));
 const tracks=Array.from({length:stage.count},(_,i)=>{
  const tr=makeTrack('human',i);
  tr.keys=stage.frames.map((a,j)=>{const v=a.actors[i];return {...filmKey(j*50,v.x,-v.z,v.rot,v.pose),arm:v.arm,head:v.head}});
  return tr;
 });
 if(stage.prop){
  const item=makeTrack(['','cube','parcel','letter','bench'][stage.prop],stage.count);
  if(stage.prop===3){
   item.carry=1;item.give=stage.count===2&&/递|接住|交接/.test(s.action+s.title)?2:0;
   item.keys.forEach(a=>Object.assign(a,{x:0,y:-.04,z:0}));
  }else item.keys.forEach((k,i)=>Object.assign(k,{x:stage.frames[i].propX,y:-stage.frames[i].propZ}));
  tracks.push(item);
 }
 return {set:stage.set,scene:'',native:false,light:'day',ease:'smooth',camera,tracks};
}
const filmAt=(keys,t,kind)=>{
 if(t<=keys[0].t)return {...keys[0],t};
 if(t>=keys.at(-1).t)return {...keys.at(-1),t};
 const i=keys.findIndex(k=>k.t>t),a=keys[i-1],b=keys[i];let f=(t-a.t)/(b.t-a.t);
 if(kind==='smooth')f=f*f*(3-2*f);if(kind==='hold')f=0;
 return Object.fromEntries(Object.keys(a).map(k=>[k,k==='t'?t:k==='pose'?(f<.5?a:b).pose:+(a[k]+f*(b[k]-a[k])).toFixed(3)]));
};
const filmKeys=()=>deck.index<0?deck.plan.camera:deck.plan.tracks[deck.index].keys;
const filmEdited=()=>{deck.dirty=true;const n=$('#film-dirty');if(n)n.textContent='待保存'};
const filmGuard=()=>{if(!deck||P()?.id!==deck.pid||S()?.id!==deck.sid||P().rev!==deck.rev)throw Error('工程已有更新。请重新打开片场，核对后再保存。')};
const shotFilms=id=>W.jobs.filter(j=>j.kind==='blender'&&j.shot===id);
function filmOpen(plan=null){
 const s=S();assertCleanShots([s.id]);
 deck={pid:P().id,sid:s.id,rev:P().rev,plan:structuredClone(plan||s.filmset||newFilm(s)),index:0,t:0,dirty:!!plan||!s.filmset};
 if(!deck.plan.tracks.length)deck.index=-1;
 drawFilm();
 if(!blenderStatus)request('/api/blender').then(v=>{blenderStatus=v;const node=$('#film-engine');if(node)node.textContent=v.version||'未检测到 Blender'}).catch(()=>{});
}
menus['film-open']=()=>filmOpen();
function drawFilm(){
 const d=deck,q=d.plan,models=filmModels(),tr=q.tracks[d.index],keys=filmKeys(),k=filmAt(keys,d.t,q.ease);
 const source=tr&&filmFind(tr.asset),mot=tr&&(filmFind(tr.motion)||source),clip=mot?.clips||[];
 const subjects=[...builtin,...models.filter(m=>m.meshes).map(m=>[m.id,m.name])];
 const trackNames=[['0','不跟随'],...q.tracks.map((r,i)=>[String(i+1),r.name]).filter(([i])=>+i!==d.index+1)];
 const keypad=keys.map((v,i)=>`<button type="button" data-action="film-time" data-value="${v.t}" class="film-point ${v.t===d.t?'on':''}" title="${v.t}%" style="left:${v.t}%"></button>`).join('');
 const keyUI=tr?[
  fnum(tr.carry?'左右偏移':'左右 X','x',k.x,-100,100),fnum(tr.carry?'前后偏移':'纵深 Y','y',k.y,-100,100),fnum(tr.carry?'高度偏移':'高度 Z','z',k.z,-20,60),fnum('朝向 °','r',k.r,-1080,1080,1),
  ...(tr.asset==='human'?[filmSel('人偶动作','pose',poseNames.map((s,i)=>[i,s]),k.pose),fnum('抬臂 °','arm',k.arm,-120,120,1),fnum('转头 °','head',k.head,-90,90,1)]:[])].join(''):
  [fnum('环绕 °','yaw',k.yaw,-720,720,1),fnum('距离','distance',k.distance,.1,500),fnum('机位高度','height',k.height,-50,100),fnum('视点高度','focus',k.focus,-50,100),fnum('水平取景','pan',k.pan,-100,100),fnum('景深方向','depth',k.depth,-100,100),fnum('垂直视场 °','fov',k.fov,8,125,1)].join('');
 const trackUI=tr?`<div class="fgrid">${input('对象名称','name',tr.name,'text','maxlength="64"')}${filmSel('模型','asset',subjects,tr.asset)}${fnum('高度 m','size',tr.size,.005,100,.001)}</div>
 ${source?hint(source.meshes+' 个几何体 · '+source.bones+' 根骨骼 · '+source.clips.length+' 个动作'+(source.external?' · 存在外部贴图，建议打包后导入。':'')):''}
 ${source?.bones?filmSel('骨骼动作源','motion',[['','模型自带动作'],...models.filter(a=>a.bones&&a.clips.length).map(a=>[a.id,a.name])],tr.motion):''}
 ${source&&(source.bones||clip.length)?`<div class="film-anim">${source.bones?filmSel('动作片段','clip',[['','沿用活动片段'],...clip.map(c=>[c.name,c.name+' · F'+c.first+'–'+c.last])],tr.clip):''}${details('动作裁切、循环与骨骼映射',`<div class="fgrid">${fnum('起帧','begin',tr.begin,-50000,50000)}${fnum('止帧 · 0 自动','end',tr.end,-50000,50000)}${fnum('循环次数','loops',tr.loops,1,50,1)}${fnum('入点 %','delay',tr.delay,0,99)}${fnum('出点 %','until',tr.until,1,100)}</div>${check('保留骨架根位移','root',tr.root)}${check('定格在起帧','freeze',tr.freeze)}
 ${tr.motion?area('手动映射 · 每行写 源骨骼=目标骨骼','mapping',tr.mapping,3)+hint('源骨骼　'+mot.boneNames.join(' · '))+hint('目标骨骼　'+source.boneNames.join(' · ')):hint('需要迁移动作时，先导入 BVH 或带动画的绑定模型。')}`,!!tr.motion)} </div>`:''}
 ${tr.asset!=='human'?details('跟随右手与道具交接',`<div class="fgrid">${filmSel('持有人','carry',trackNames,tr.carry)}${filmSel('接收人','give',trackNames,tr.give)}${fnum('交接点 %','when',tr.when,1,99,1)}</div>${hint('选择持有人后，坐标表示相对手掌的位置。接收人需具有人偶关节或 RightHand 骨骼。')}`,!!tr.carry):''}`:hint('从上方拖动机位。场景沿用原相机时，此轨道暂不生效。');
 const j=shotFilms(S().id)[0];
 pop(S().id+' · Blender 片场',`<div id="film-work">
 <div class="film-head"><span class="film-signal" id="film-engine">${esc(blenderStatus?.version||'正在检测本机…')}</span><span id="film-dirty">${d.dirty?'待保存':'已保存'}</span>
 ${btn('导入 3D / 动作','film-import')}${btn('资产库 · '+models.length,'film-library')}${btn('体验动作迁移','film-example')}${btn('AI 调度','film-ai')}${guideButton('filmset')}
 <input type="file" id="film-files" accept=".blend,.glb,.gltf,.obj,.fbx,.stl,.ply,.bvh" multiple hidden></div>
 <div class="film-grid"><div class="film-main">
 <div class="film-view"><canvas width="1000" height="570" id="film-map"></canvas><span>俯视调度图　·　拖动对象设关键帧</span></div>
 <div class="film-strip"><div class="row"><strong id="film-time"></strong>${actions(inline('播放走位','film-play'),btn('添加关键帧','film-add-key'),inline('删帧','film-drop-key'))}</div>
 <div class="film-line"><input aria-label="分镜时间" type="range" id="film-scrub" min="0" max="100" step=".1" value="${d.t}"><div id="film-points">${keypad}</div></div></div>
 <div class="film-tools">${[{'name':'摄影机'},...q.tracks].map((o,i)=>btn((i?i+' · ':'')+o.name,'film-track',String(i-1),d.index===i-1?'primary':'')).join('')}${inline('＋ 添加对象','film-new')}</div>
 <div class="film-tools">${btn('走入画面','film-preset','walk')}${btn('双人交接','film-preset','give')}${btn('跟拍推进','film-preset','push')}${inline('沿用上镜尾态','film-prev')}${inline('从 3D 构图读取','film-reset')}</div>
 </div><div class="film-panel">
 <div class="fgrid">${filmSel('场景','scene',[['','本机布景'],...models.filter(m=>m.meshes).map(m=>[m.id,m.name])],q.scene)}
 ${q.scene?check('原摄影机','native',q.native):filmSel('布景','set',['白棚','站台','室内','公园','无地面'].map((v,i)=>[i,v]),q.set)}
 ${filmSel('节奏','ease',[['smooth','缓入缓出'],['linear','匀速'],['hold','阶梯']],q.ease)}</div>
 ${filmSel('精渲布光','light',[['day','日光'],['warm','暖调'],['night','蓝调夜景']],q.light)}
 <div class="row"><strong>${tr?'对象 '+(d.index+1):'摄影机'}</strong>${tr?inline('移除此轨','film-drop'):''}</div>${trackUI}
 <div class="row"><strong id="film-position">${keys.some(v=>v.t===d.t)?'关键帧':'插值位置'} · ${d.t}%</strong>${btn('复制到尾帧','film-copy')}</div><div class="fgrid" id="film-fields">${keyUI}</div>
 ${hint('坐标单位为米。移动时间后修改参数会添加关键帧。俯视图显示轨道位置，模型外观请用三帧预览确认。')}
 </div></div>
 <div class="film-footer">${btn('保存调度','film-save')}${primary('三帧预览','film-render','draft')}${btn('动作小样','film-render','motion')}${btn('逐帧小样','film-render','full')}${btn('精渲三帧','film-render','final')}${inline('渲染当前姿态','film-render','pose')}${j?btn('最近结果','film-result',j.id):''}</div>
 ${hint('全部在本机运行。渲染自动保存调度，静帧进入图库。精渲使用 Cycles，耗时较长。')}
 </div>`,true);
 filmPaint();
}

function filmPaint(){
 const canvas=$('#film-map');if(!canvas)return;
 const g=canvas.getContext('2d'),d=deck,q=d.plan,cam=filmAt(q.camera,d.t,q.ease),a=cam.yaw*Math.PI/180;
 const dots=q.tracks.map(r=>filmAt(r.keys,d.t,q.ease)),camera={x:cam.pan+cam.distance*Math.sin(a),y:cam.depth-cam.distance*Math.cos(a)};
 const scale=d.scale||Math.min(100,820/(2+Math.max(...[...dots,camera].map(v=>Math.abs(v.x)))*2),518/(Math.max(...[...dots,camera].map(v=>Math.abs(v.y)),3)+2.4));
 const x=v=>500+scale*v,y=v=>185-scale*v;d.scale=scale;
 g.fillStyle='#10292b';g.fillRect(0,0,1000,570);g.lineWidth=1;
 const stroke=(x1,y1,x2,y2,c)=>{g.strokeStyle=c;g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.stroke()};
 const grid=Math.max(1,Math.ceil(34/scale));
 for(let i=-15;i<=15;i++){stroke(x(i*grid),0,x(i*grid),570,'#264141');stroke(0,y(i*grid),1000,y(i*grid),'#264141')}
 g.font='19px sans-serif';g.fillStyle='#94bcb1';g.textAlign='left';g.fillText(grid+' m / 格',26,535);
 const width=Math.tan(cam.fov*Math.PI/360)*cam.distance*({'16:9':16/9,'9:16':9/16,'1:1':1}[P().ratio]);
 const h=x(camera.x),v=y(camera.y);
 g.fillStyle='#85d2b815';g.beginPath();g.moveTo(h,v);
 for(const m of [-1,1])g.lineTo(x(cam.pan+m*width*Math.cos(a)),y(cam.depth+m*width*Math.sin(a)));
 g.closePath();g.fill();g.lineWidth=2;g.strokeStyle='#628d85';g.stroke();
 g.save();g.translate(h,v);g.rotate(-a);g.fillStyle=d.index<0?'#ffca82':'#a1dbcc';g.fillRect(-21,-9,42,29);g.fillRect(-9,-20,18,11);g.restore();
 d.hit=[{x:h,y:v,i:-1}];
 dots.forEach((pt,i)=>{
  const tr=q.tracks[i],color=i===d.index?'#f8bc6c':'#83d6bb';
  g.beginPath();tr.keys.forEach((b,j)=>{g[j?'lineTo':'moveTo'](x(b.x),y(b.y))});g.strokeStyle=color;g.setLineDash([6,6]);g.stroke();g.setLineDash([]);
  const holder=tr.carry?dots[(tr.give&&d.t>=tr.when?tr.give:tr.carry)-1]:null;
  const u=x(pt.x+(holder?.x||0)),m=y(pt.y+(holder?.y||0))+(holder?34:0);
  const angle=pt.r*Math.PI/180;
  d.hit.push({x:u,y:m,i});
  g.lineWidth=4;stroke(u,m,u+Math.sin(angle)*35,m+Math.cos(angle)*35,color);
  g.beginPath();g.arc(u,m,21,0,Math.PI*2);g.fillStyle=color;g.fill();
  g.fillStyle='#10292b';g.textAlign='center';g.font='bold 22px sans-serif';g.fillText(i+1,u,m+8);
  g.fillStyle=color;g.font='18px sans-serif';g.textAlign=holder?'center':i%2?'left':'right';g.fillText(tr.name.slice(0,12),u+(holder?0:i%2?7:-7),m+(holder?46:-36));
 });
 $('#film-time').textContent=seconds(S().length_ms*d.t/100)+' / '+seconds(S().length_ms)+' 秒　·　F'+(1+Math.round((Math.max(2,Math.round(S().length_ms*P().fps/1000))-1)*d.t/100));
 $('#film-scrub').value=d.t;
}
function filmSeek(t){
 deck.t=+Math.max(0,Math.min(100,t)).toFixed(1);filmPaint();
 const keys=filmKeys(),pt=filmAt(keys,deck.t,deck.plan.ease);
 for(const n of $$('#film-fields [name]'))n.value=pt[n.name];
 $('#film-position').textContent=(keys.some(a=>a.t===deck.t)?'关键帧':'插值位置')+' · '+deck.t+'%';
 for(const n of $$('#film-points button'))n.classList.toggle('on',+n.dataset.value===deck.t);
}
function ensureKey(){
 const rows=filmKeys();let k=rows.find(v=>v.t===deck.t);
 if(!k){
  if(rows.length>=40)throw Error('每轨最多 40 个关键帧。');
  k=filmAt(rows,deck.t,deck.plan.ease);rows.push(k);rows.sort((x,y)=>x.t-y.t);
  $('#film-points')?.insertAdjacentHTML('beforeend',`<button type="button" data-action="film-time" data-value="${k.t}" class="film-point on" style="left:${k.t}%"></button>`);
 }
 filmEdited();return k;
}
popup.addEventListener('input',e=>{
 const n=e.target;if(!n.closest('#film-work')||!deck)return;
 deck.play=false;
 if(n.id==='film-scrub')return filmSeek(+n.value);
 if(!n.name||n.type==='file'||n.type==='number'&&!n.validity.valid)return;
 const v=n.type==='checkbox'?n.checked:n.type==='number'||['set','pose','carry','give'].includes(n.name)?+n.value:n.value;
 const q=deck.plan,tr=q.tracks[deck.index];filmEdited();
 if(n.closest('#film-fields')){
  try{ensureKey()[n.name]=v;$('#film-position').textContent='关键帧 · '+deck.t+'%'}catch(e){toast(e.message,true)}
 }else if(['set','scene','native','light','ease'].includes(n.name)){
  q[n.name]=v;if(n.name==='scene'){q.native=!!filmFind(v)?.cameras;drawFilm()}
 }else if(tr){
  tr[n.name]=v;
  if(n.name==='asset'){const item=makeTrack(v,deck.index);q.tracks[deck.index]={...item,keys:tr.keys};drawFilm()}
  if(n.name==='motion'){tr.mapping='';tr.clip='';tr.begin=1;tr.end=0;drawFilm()}
  if(n.name==='carry'){if(!v)tr.give=0;for(const key of tr.keys)key.x=key.y=key.z=0;drawFilm()}
 }
 filmPaint();
});
const filmPointer=e=>{const r=e.target.getBoundingClientRect();return [(e.clientX-r.left)*1000/r.width,(e.clientY-r.top)*570/r.height]};
popup.addEventListener('pointerdown',e=>{
 if(e.target.id!=='film-map')return;
 const [x,y]=filmPointer(e),point=deck.hit.find(b=>Math.hypot(x-b.x,y-b.y)<29);if(!point)return;
 deck.play=false;if(point.i!==deck.index){deck.index=point.i;drawFilm();return}
 e.target.setPointerCapture(e.pointerId);deck.drag={x,y,key:filmAt(filmKeys(),deck.t,deck.plan.ease)};
});
popup.addEventListener('pointermove',e=>{
 if(e.target.id!=='film-map'||!deck?.drag||!e.target.hasPointerCapture(e.pointerId)||!e.buttons)return;
 const [x,y]=filmPointer(e),d=deck.drag;
 const a=deck.index<0?'pan':'x',b=deck.index<0?'depth':'y';
 try{const pt=ensureKey();pt[a]=+(d.key[a]+(x-d.x)/deck.scale).toFixed(2);pt[b]=+(d.key[b]-(y-d.y)/deck.scale).toFixed(2);filmSeek(deck.t)}catch(e){deck.drag=null;toast(e.message,true)}
});
popup.addEventListener('pointerup',()=>{if(deck)deck.drag=null});
menus['film-time']=v=>{deck.play=false;filmSeek(+v)};
menus['film-track']=v=>{deck.index=+v;drawFilm()};
menus['film-add-key']=()=>{ensureKey();drawFilm()};
menus['film-drop-key']=()=>{const a=filmKeys(),i=a.findIndex(k=>k.t===deck.t);if(i<0||a.length===1)throw Error('请选择一个可删除的关键帧，至少保留一帧。');a.splice(i,1);deck.t=a[Math.max(0,i-1)].t;filmEdited();drawFilm()};
menus['film-copy']=()=>{const a=filmAt(filmKeys(),deck.t,deck.plan.ease);deck.t=100;Object.assign(ensureKey(),a,{t:100});drawFilm()};
menus['film-new']=()=>{if(deck.plan.tracks.length>=12)throw Error('每镜最多 12 条对象轨道。');deck.index=deck.plan.tracks.length;deck.plan.tracks.push(makeTrack('human',deck.index));filmEdited();drawFilm()};
menus['film-drop']=()=>{
 const i=deck.index;if(i<0)return;
 deck.plan.tracks.splice(i,1);for(const a of deck.plan.tracks){for(const k of ['carry','give'])if(a[k]===i+1)a[k]=0;else if(a[k]>i+1)a[k]--;if(!a.carry)a.give=0}
 deck.index=-1;filmEdited();drawFilm();
};
menus['film-play']=(_,n)=>{
 if(deck.play){deck.play=false;return}
 const d=deck;d.play=true;n.textContent='暂停';
 const start=performance.now()-(d.t<100?d.t*S().length_ms/100:0);
 function tick(now){if(d!==deck||!d.play||!n.isConnected){n.textContent='播放走位';return}
  filmSeek(Math.min(100,(now-start)*100/S().length_ms));if(d.t>=100){d.play=false;n.textContent='播放走位'}else requestAnimationFrame(tick)
 }requestAnimationFrame(tick)
};
function replaceTrack(which){
 if(!confirm('将替换当前调度草稿，点保存调度后才会写入。'))return;
 const a=structuredClone(which);
 deck.plan=a;deck.index=a.tracks.length?0:-1;deck.scale=0;deck.t=0;filmEdited();drawFilm()
}
menus['film-reset']=()=>replaceTrack(newFilm(S()));
menus['film-prev']=()=>{
 const prev=P().shots[P().shots.indexOf(S())-1];if(!prev)throw Error('没有上一镜。');
 const q=structuredClone(prev.filmset||newFilm(prev));q.camera=[{...q.camera.at(-1),t:0}];for(const tr of q.tracks){tr.keys=[{...tr.keys.at(-1),t:0}];if(tr.give){tr.carry=tr.give;tr.give=0}}
 replaceTrack(q)
};
menus['film-preset']=mode=>{
 const q=deck.plan,tr=q.tracks[deck.index];
 if(mode==='give'){
  const a=makeTrack(),b=makeTrack('human',1),c=makeTrack('letter',2);
  a.keys=[filmKey(0,-1.25,0,85),filmKey(35,-.64,0,70),filmKey(50,-.64,0,70,3),filmKey(62,-.64,0,70,3),filmKey(100,-.74,0,48)];
  b.keys=[filmKey(0,.68,0,-62),filmKey(36,.64,0,-70),filmKey(50,.64,0,-70,4),filmKey(62,.64,0,-70,4),filmKey(100,.74,0,-25,7)];
  Object.assign(c,{carry:1,give:2,when:56,size:.18,keys:[filmKey(0,0,-.04,0)]});
  return replaceTrack({...q,tracks:[a,b,c],native:false,camera:[0,50,100].map((t,i)=>({t,yaw:10-i*4,distance:4.5-.45*i,height:1.47,focus:1.07+i*.07,pan:0,depth:0,fov:36,...(P().ratio==='9:16'?{distance:8-i}: {})}))})
 }
 if(mode==='walk'){
  if(!tr)throw Error('请先选择一个对象。');
  tr.keys=[filmKey(0,-1.4,.4,79),filmKey(72,.12,0,70),filmKey(100,.12,0,18,2)];
 }else{
  const c={...q.camera[0]};q.native=false;q.camera=[{...c,t:0},{...c,t:100,distance:+Math.max(.3,c.distance*.73).toFixed(2),focus:1.31,yaw:c.yaw+12}];deck.index=-1;
 }
 deck.scale=0;deck.t=0;filmEdited();drawFilm()
};

async function saveFilm(){
 filmGuard();
 for(const n of $$('#film-work input'))if(!n.checkValidity()){n.reportValidity();throw Error('请核对输入值。')}
 if(deck.dirty){
  const r=await api('patch',{op:'film-config',shot:deck.sid,plans:[{shot:deck.sid,plan:deck.plan}],rev:deck.rev});
  loadProject(r);deck.rev=P().rev;deck.plan=structuredClone(S().filmset);deck.dirty=false;render();
 }
}
menus['film-save']=async()=>{await saveFilm();drawFilm();toast('已保存本镜调度')};
menus['film-render']=async q=>{
 await saveFilm();const id=await enqueue('blender',{shot:deck.sid,quality:q,pct:deck.t});await filmResult(id)
};
menus['film-import']=()=>$('#film-files').click();
popup.addEventListener('change',e=>{
 if(e.target.id!=='film-files')return;
 const files=Array.from(e.target.files);if(!files.length)return;
 safe(async()=>{
  filmGuard();
  if(!confirm('导入 '+files.length+' 个文件到项目副本。仅选择可信来源。请先内嵌贴图，OBJ 仅读取几何。Blender 将在本机后台检查，不运行模型脚本。'))return;
  const id=deck.pid;
  try{
   for(const f of files){
    pop('Blender 正在读取资产',hint(f.name+' · 检查网格、骨骼与动画。关闭窗口不会中断导入。'));
    await uploadFile(f,{id,kind:'model',rev:deck.rev,shot:deck.sid});deck.rev=P().rev;
   }
  }catch(e){drawFilm();throw e}
  render();menus['film-library']()
 });
});
menus['film-library']=()=>{
 const models=filmModels();
 pop('三维资产库 · '+models.length,actions(primary('返回片场','film-return'),btn('跨项目复用','film-share'),guideButton('filmasset'))+
 hint('支持 BLEND、GLB、内嵌 glTF、FBX、OBJ、STL、PLY 和 BVH。单个文件限 1 GB。只保存本机副本，外链贴图请先打包。')+
 (models.length?`<div class="film-cards">${models.map(m=>`<article class="report"><strong>${esc(m.name)}</strong>
 ${hint(m.meshes+' 个几何体 · '+m.bones+' 根骨骼 · '+m.cameras+' 台摄影机')}
 ${hint(m.size.join(' × ')+' m · '+m.clips.length+' 个动作 · '+(m.bytes/1048576).toFixed(2)+' MB')}
 ${m.external?hint('存在未嵌入贴图，请检查材质。'):''}
 ${m.clips.length?details('动作清单',m.clips.map(c=>hint(c.name+' · F'+c.first+' – F'+c.last)).join('')):''}
 ${m.bones?details('骨骼名称',hint(m.boneNames.join(' · '))):''}
 ${actions(m.meshes?btn('加入镜头','film-use',m.id):'',m.meshes?inline('用作场景','film-scene',m.id):'',m.meshes&&m.cameras?inline('独立回读','film-roundtrip',m.id):'',m.bones&&m.clips.length?inline('动作给当前对象','film-motion',m.id):'',dl('取回源件',m.asset,m.name))}</article>`).join('')}</div>`:hint('从片场点「导入 3D / 动作」添加文件。没有模型时可直接使用内置人偶和布景。')),true);
};
menus['film-return']=()=>drawFilm();
menus['film-use']=id=>{if(deck.plan.tracks.length>=12)throw Error('最多 12 条对象轨道。');deck.index=deck.plan.tracks.length;deck.plan.tracks.push(makeTrack(id,deck.index));filmEdited();drawFilm()};
menus['film-example']=async()=>{
 filmGuard();
 if(!confirm('将内置信使 GLB 和挥手 BVH 复制到项目，并设置示例调度草稿。原有调度在保存前保持不变。'))return;
 pop('正在准备示例',hint('Blender 正在本机读取角色骨架和动作。'));
 const result=await api('filmset',{op:'demo',rev:deck.rev});
 await pollJobs(true);
 const actor=makeTrack(result.ids[0]),suitcase=makeTrack('parcel',1);
 actor.motion=result.ids[1];actor.name='信使';actor.keys=[filmKey(0,-.24,0,16),filmKey(100,-.24,0,16)];suitcase.keys=[filmKey(0,.4,-.17,-10)];
 deck.rev=P().rev;deck.plan={set:1,scene:'',native:false,ease:'smooth',light:'warm',tracks:[actor,suitcase],
 camera:[0,100].map(t=>({t,yaw:t?8:20,pan:0,depth:0,distance:(P().ratio==='9:16'?5.3:4.2)-t*.004,focus:1.03,height:1.47,fov:36}))};deck.index=0;deck.t=50;deck.scale=0;filmEdited();drawFilm();
};
menus['film-roundtrip']=id=>replaceTrack({...deck.plan,scene:id,native:true,tracks:[]});
menus['film-scene']=id=>{deck.plan.scene=id;deck.plan.native=!!filmFind(id).cameras;filmEdited();drawFilm()};
menus['film-motion']=id=>{
 const tr=deck.plan.tracks[deck.index];
 if(!filmFind(tr?.asset)?.bones)throw Error('先在片场选中一个已绑定的三维角色，再附加骨骼动作。');
 Object.assign(tr,{motion:id,begin:1,end:0,clip:'',mapping:''});filmEdited();drawFilm();
};
menus['film-ai']=()=>{
 const items=directorServices();if(!items.length)return pop('AI 调度',hint('先在设置中添加 Chat Completions 或 Responses 文本服务。现在可以用走入画面、双人交接和跟拍推进。')+actions(btn('返回片场','film-return'),btn('设置文本服务','crew-settings','文本')));
 filmGuard();pop('AI 调度 · '+deck.sid,form('film-intent',`<div class="production-request">${crewService(items,'文本')}</div>`+area('动作与机位要求','intent','结合分镜安排走位、停顿、交接和摄影机运动。保留造型和模型。')+hint('仅发送本镜文稿、轨道名称和坐标。不会上传模型、图片和视频。结果先写入调度草稿。')+actions(submit('预览请求'),btn('返回片场','film-return'))));
};
forms['film-intent']=(f,v)=>{filmGuard();return previewCrew({op:'review',scope:'filmset',provider:v.provider,model:v.model,ids:[deck.sid],intent:v.intent,layout:deck.plan})};
function receiveFilm(result){
 filmGuard();deck.plan=result.filmPlan;deck.scale=0;deck.dirty=true;deck.t=0;drawFilm();
 $('#film-work').insertAdjacentHTML('afterbegin',`<div class="notice">待确认 · ${esc(result.summary)}　${inline('放弃并重新读取','film-open')}</div>`)
}
function filmJobTools(j){
 if(j.kind==='screening'&&j.state==='completed')return btn('播放展映','film-show',j.id);
 if(j.kind==='narration'&&j.state==='completed')return btn('试听临时对白','voice-result',j.id);
 if(j.kind!=='blender')return '';
 return btn('查看镜头','film-result',j.id)+(j.state==='completed'?dl('镜头工程',j.result.blend,j.shot+'.blend'):'')
}
async function filmResult(id){
 const pid=P().id;
 const draw=j=>{
  const r=j.result,wait=['queued','running'].includes(j.state);
  if(!wait&&r){
   const a=r.stills;
   pop(j.shot+' · Blender 渲染结果',`<div id="film-results">${hint(r.version+' · '+r.width+' × '+r.height+' · '+r.frames+' 帧 · '+r.objects+' 个对象')}
   ${r.notes.map(hint).join('')}${j.current?'':'<p class="notice">调度或镜长已变。可以查看旧图，重新渲染后再绑定。</p>'}
   ${r.video?player(r.video,'',r.stills[0].image):''}<div class="film-cards">${a.map((f,i)=>`<article><img src="${file(f.image)}" alt="F${f.frame}"><div class="row">F${f.frame} ${dl('PNG',f.image,j.shot+'-F'+f.frame+'.png')}</div>
   ${j.current?actions(...[['首帧','first'],['构图','layout'],['尾帧','last']].map(([n,k])=>inline(n,'film-bind',j.id+'|'+k+'|'+i))):''}</article>`).join('')}</div>
   ${actions(j.current&&a.length>=2?primary('绑定首尾帧与构图','film-bind',j.id+'|all'):'',btn('在 Blender 中打开','film-launch',j.id),dl('下载 .blend',r.blend,j.shot+'-scene.blend'),r.video?dl('动作小样',r.video):'',btn('返回本镜','film-jump',j.shot),guideButton('filmrender'))}
   ${hint('视频小样留在本机。构图可用作生成分镜图的参考，绑定帧后请核对试拍请求。')}</div>`,true);
  }else{
   pop(j.shot+' · Blender 渲染',`<div id="film-wait" data-job="${id}">${hint(j.message)}${wait?'<progress></progress>'+hint('关闭窗口后可在任务里查看。'):''}${actions(wait?btn('停止本次渲染','film-cancel',id):'',btn('查看任务','film-jobs'),btn('回到本镜','film-jump',j.shot))}</div>`);
  }
  if(wait)setTimeout(async()=>{
   if(P()?.id!==pid||$('#film-wait')?.dataset.job!==id)return;
   try{await pollJobs(true);if($('#film-wait')?.dataset.job===id){const job=W.jobs.find(x=>x.id===id);if(job)draw(job)}}catch(e){toast(e.message,true)}
  },1600)
 };
 await pollJobs(true);const j=W.jobs.find(x=>x.id===id);if(!j)throw Error('任务已变化，请从任务记录查看。');draw(j)
}
menus['film-result']=filmResult;
menus['film-jobs']=()=>{popup.close();return menus.jobs()};
menus['film-jump']=id=>{if(!P().shots.some(s=>s.id===id))throw Error('原镜头已移除。');popup.close();W.shot=id;W.page='project';menus.tab('brief');filmOpen()};
menus['film-bind']=async val=>{
 const [id,role,i]=val.split('|'),j=W.jobs.find(j=>j.id===id),s=P().shots.find(s=>s.id===j.shot);
 if(!s)throw Error('原镜头已移除。');assertCleanShots([s.id]);
 const roles=role==='all'?{first:0,layout:Math.floor(j.result.stills.length/2),last:j.result.stills.length-1}:{[role]:+i};
 if(Object.keys(roles).some(k=>s[k])&&!confirm('更新 '+s.id+' 现有引用？原图和选片保留。'))return;
 await edit({op:'film-adopt',job:id,shot:s.id,roles});toast(s.id+' 静帧已绑定');
};
menus['film-launch']=async id=>{const r=await api('filmset',{op:'open',id});toast('已另存可编辑副本 · '+r.path)};
menus['film-cancel']=async id=>{await api('filmset',{op:'cancel',id});toast('已请求停止本镜渲染')};

let sharedSet,fromDeck=false;
menus['film-share']=()=>{
 fromDeck=!!$('#film-work')||!!$('[data-action=film-return]',popup);
 const other=W.projects.filter(p=>p.id!==P().id);
 pop('跨项目复用',hint('从本机其他项目复制模型、动作、人物定妆、场景或道具。使用独立副本，来源不变。')+
 (other.length?form('film-source',filmSel('来源项目','source',other.map(p=>[p.id,p.title]),other[0].id)+submit('读取资产清单')):hint('当前只有一个项目。'))+actions(btn('返回',fromDeck?'film-return':'film-produce')));
};
forms['film-source']=async(f,v)=>{
 const data=await api('filmset',{op:'shared',source:v.source});sharedSet={...data,source:v.source,destRev:P().rev};
 pop('选择要复制的资产',form('film-reuse',data.entries.map(a=>check(a.kind+' · '+a.name+' · v'+a.version,'a'+a.n)).join('')+actions(data.entries.length?submit('复制所选'):'暂无资产',btn('返回',fromDeck?'film-return':'film-produce'))));
};
forms['film-reuse']=async(f,v)=>{
 const data=sharedSet;await api('filmset',{op:'reuse',source:data.source,sourceRev:data.rev,rev:data.destRev,ids:data.entries.filter(m=>v['a'+m.n]).map(m=>m.n)});
 await pollJobs(true);if(fromDeck){deck.rev=P().rev;menus['film-library']()}else menus['film-produce']();toast('资产已复制到当前项目')
};
menus['film-produce']=()=>{
 const shots=focusShots(),eligible=shots.filter(s=>!s.approved&&!s.locked);
 const valid=W.jobs.filter(j=>['master','2k','animatic','preview'].includes(j.kind)&&j.current&&j.state==='completed');
 const voices=W.jobs.find(j=>j.kind==='narration'&&j.state==='completed'),screen=W.jobs.find(j=>j.kind==='screening'&&j.state==='completed');
 pop('批量制作 · 本机片场',`<section class="crew-summary"><strong>${shots.length} 镜 · 已编排 ${shots.filter(s=>s.filmset).length} 镜</strong>
 ${hint('本机批量优先使用每镜已保存的 Blender 调度，其余按现有 3D 构图或分镜文字自动摆位。锁定或已通过的分镜跳过。')}
 ${actions(primary('编排与批量渲染','film-batch'),btn('本机配音','voice-start'),btn('跨项目复用','film-share'),btn('查看任务','film-jobs'),guideButton('filmflow'))}
 </section>${voices?actions(btn('试听最近配音','voice-result',voices.id)):''}
 <h3>合成与展映</h3>${hint('可按全片顺序自动合成。先用选片，缺片时依次使用本版动作小样、Blender 静帧或分镜卡。展映包只含本地播放器和视频，解压后双击 index.html 即可观看。')}
 ${form('film-screen',filmSel('整片来源','source',[['auto','本机合成 · 含动作及静帧预演'],...valid.map(j=>[j.id,j.title+' · '+prettyDate(j.created)])],'auto')+actions(submit('制作展映包'),screen?btn('查看最近展映','film-show',screen.id):''))}
 <h3>模型拍摄</h3>${hint('本机批量任务只调用 Blender 和本地媒体工具。确认构图、定妆、首尾帧和提示词后，可进入开拍清单提交视频模型。')}
 ${actions(btn('开拍清单','crew-take'),btn('定妆与场景','crew-art'),btn('场记检查','crew-check'))}`);
};
menus['film-batch']=()=>{
 const ss=focusShots().filter(s=>!s.approved&&!s.locked);
 if(!ss.length)throw Error('没有未保护的分镜。');
 pop('编排与批量渲染',hint('选择 1 至 40 镜。待编排镜头会先保存调度。已有调度、首尾帧和选片均保留。逐镜排队渲染，动作小样单镜上限 20 秒。')+
 form('film-queue',filmSel('本机渲染方式','quality',[['draft','首、中、尾三帧'],['motion','动作小样 · 每秒 12 次采样'],['full','逐帧小样 · 按项目帧率'],['final','Cycles 精渲三帧'],['source','工程与中帧']],'draft')+
 check('完成后合成全片预演并打包展映','combine',true)+ss.map((s,i)=>check(s.id+' · '+s.title+' · '+seconds(s.length_ms)+' 秒 · '+(s.filmset?'已有调度':'自动摆位'),'s'+s.id,i<40&&!s.selected)).join('')+actions(submit('确认本机批量任务'),btn('返回','film-produce'))));
};
forms['film-queue']=async(f,v)=>{
 const shots=focusShots().filter(s=>v['s'+s.id]),ids=shots.map(s=>s.id);
 if(shots.length<1||shots.length>40)throw Error('请勾选 1 至 40 镜。');
 if(shots.some(s=>s.length_ms>(['motion','full'].includes(v.quality)?20000:120000)))throw Error('单镜超时长限制，请拆镜或改选渲染模式。');
 assertCleanShots(ids);
 const plans=shots.filter(s=>!s.filmset).map(s=>({shot:s.id,plan:newFilm(s)}));
 if(plans.length){const r=await api('patch',{op:'film-config',plans,rev:P().rev});loadProject(r);render()}
 const queued=await api('filmset',{op:'batch',quality:v.quality,ids,combine:!!v.combine,rev:P().rev});await pollJobs(true);await menus['film-jobs']();toast('已安排 '+queued.ids.length+' 个本机任务')
};
forms['film-screen']=async(f,v)=>{await enqueue('screening',{source:v.source});await menus['film-jobs']()};
menus['film-show']=id=>{
 const j=W.jobs.find(x=>x.id===id);pop('本地展映 · '+(j.current?'当前版本':'历史版本'),player(j.result.video)+actions(dl('下载展映包',j.result.archive),dl('保存视频',j.result.video))+hint('在本机解压文件，双击 index.html，点击镜头标题跳转。'),true)
};
menus['voice-start']=async()=>{
 const q=await api('filmset',{op:'voices'}),names=q.names.map((n,i)=>[i,n]),ss=focusShots().filter(s=>!s.approved&&!s.locked);
 if(!names.length||!ss.length)throw Error('未检测到本机语音或没有可修改的分镜。');
 const zh=names.find(a=>/huihui|Chinese|中文/i.test(a[1]))?.[0]||0;
 pop('本机配音 · 临时对白',hint('使用 Windows 离线语音，只生成试听候选。优先读取对白字幕，空白时用画面动作作为临时旁白。勾选需要的镜头。')+
 form('voice-form',ss.map((s,i)=>`<section class="art-row">${check(s.id+' · '+s.title+' · '+seconds(dur(s))+' 秒'+(s.voice?' · 已有配音':''),'use'+s.id,i<160&&!s.voice)}
 <div class="fgrid">${filmSel('发音人','voice'+s.id,names,zh)}${fnum('语速 −6 至 6','rate'+s.id,0,-6,6,1)}${input('说话人','speaker'+s.id,s.speaker||'旁白','text','readonly')}</div>${area('试听文字','line'+s.id,(s.caption||s.action).slice(0,500),2)}</section>`).join('')+actions(submit('生成试听候选'),btn('返回','film-produce'))),true)
};
forms['voice-form']=async(f,v)=>{
 const items=focusShots().filter(s=>v['use'+s.id]).map(s=>({shot:s.id,voice:+v['voice'+s.id],rate:+v['rate'+s.id],line:v['line'+s.id]}));
 if(items.length<1||items.length>160)throw Error('请勾选 1 至 160 镜。');
 assertCleanShots(items.map(a=>a.shot));await enqueue('narration',{items});await menus['film-jobs']()
};
menus['voice-result']=id=>{
 const j=W.jobs.find(x=>x.id===id);
 pop('试听临时对白',hint('试听候选不会改动字幕。勾选后采纳会替换该镜头的配音引用，并将对白起点设为 0。')+form('voice-bind',`<input type="hidden" name="job" value="${id}">`+
 j.result.lines.map(a=>{
  const s=P().shots.find(s=>s.id===a.shot),blocked=!s||s.approved||s.locked,over=s&&a.duration>dur(s);
  return `<div class="art-row">${check(a.shot+' · '+seconds(a.duration)+' 秒'+(over?' · 超出镜长 '+seconds(a.duration-dur(s))+' 秒':'')+(s?.voice?' · 替换已有对白':''),'use'+a.shot,!blocked&&!over&&!s.voice,blocked?'disabled':'')}${hint(a.line)}<audio controls preload="none" src="${file(a.asset)}" style="max-width:100%"></audio> ${dl('保存 WAV',a.asset)}</div>`
 }).join('')+actions(submit('采纳所选对白'),btn('重新配音','voice-start'))))
};
forms['voice-bind']=async(f,v)=>{
 const ids=P().shots.filter(s=>v['use'+s.id]).map(s=>s.id);assertCleanShots(ids);
 if(!ids.length)throw Error('请先勾选试听候选。');
 if(P().shots.some(s=>ids.includes(s.id)&&s.voice)&&!confirm('替换所选镜头的原配音引用？原录音文件仍保留。'))return;
 await edit({op:'film-voice',ids,job:v.job});toast('已绑定 '+ids.length+' 段本机对白')
};
