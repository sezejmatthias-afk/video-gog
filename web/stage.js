'use strict';
// The viewport never sends frames. Only explicitly exported stills enter a project.
(()=>{
let T,renderer,scene,camera,canvas,frames,design,idx=0,who=0,active,drag,token=0;
const roles=['首帧','关键姿态','尾帧'],poses=['自然站立','迈步','抬手示意','递出物件','接取物件','坐姿','回望'];
const firstActor=(x,rot,pose)=>({x,z:0,rot,pose,head:0,arm:0});
const byName=n=>$('#set-panel [name='+n+']');
function starting(s){
 const text=s.title+s.action+s.scene,second=/两人|两只手|交接|递给|接住|对话/.test(text)||s.refs.filter(a=>['造型','人物'].includes(crewAsset(a)?.kind)).length>1;
 const vertical=P().ratio==='9:16';
 const d=vertical&&second?5.15:/特写/.test(s.camera)?1.8:/近景|脸部/.test(s.camera)?2.55:/远景|全景|拉远/.test(s.camera)?6.4:4.2;
 const base={distance:d,height:/低机位|仰拍/.test(s.camera)?.62:1.45,focus:d<2.7?1.42:1.01,fov:36,yaw:second?24:/侧面/.test(s.camera)?58:12,pan:0,propX:0,propZ:.58,
 actors:[firstActor(second?-.59:0,second?62:15,0),firstActor(.59,-62,0)]};
 const data={frames:[0,1,2].map(()=>structuredClone(base)),set:/站台|车站|列车/.test(text)?1:/屋|家|门|室内|客厅/.test(text)?2:/树|林|公园/.test(text)?3:0,count:second?2:1,prop:/信封|递信|手里的信|打开信|拆开的信|一封信|接信/.test(text)?3:/行李箱/.test(text)?2:/长椅/.test(text)?4:/桌/.test(text)?1:0};
 if(second&&/接住|递|交接|接取|交给/.test(text)){data.frames[1].actors[0].pose=3;data.frames[1].actors[1].pose=4;data.frames[2].actors[1].pose=3}
 else if(/走|跑|迈步/.test(text)){data.frames[0].actors[0].x=-.7;data.frames[1].actors[0].pose=1;data.frames[2].actors[0].x=.7}
 else if(/坐下|坐在/.test(text)){data.frames[1].actors[0].pose=5;data.frames[2].actors[0].pose=5}
 else if(/回望|回头/.test(text)){data.frames[1].actors[0].pose=6}
 else if(data.prop===3&&/打开|翻过|签名|拆开|字迹/.test(text)){data.frames[1].actors[0].pose=4}
 else if(/抬手|挥手/.test(text)){data.frames[1].actors[0].pose=2;data.frames[2].actors[0].pose=2}
 if(/推进|推近/.test(s.camera))data.frames[2].distance=Math.max(vertical&&second?4.7:1,d-.6);
 return data;
}
window.initialStage=starting;
function group(parent,x=0,y=0,z=0){const g=new T.Group();parent.add(g);g.position.set(x,y,z);return g}
function place(parent,geo,color,x=0,y=0,z=0,rough=.68){
 const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,roughness:rough}));
 m.castShadow=m.receiveShadow=true;m.position.set(x,y,z);parent.add(m);return m;
}
const box=(p,c,x,y,z,a,b,d)=>place(p,new T.BoxGeometry(a,b,d),c,x,y,z);
function ball(p,c,x,y,z,a,b,d){const s=place(p,new T.SphereGeometry(1,24,18),c,x,y,z);s.scale.set(a,b,d);return s}
function limb(p,c,d,r,t){
 const m=place(p,new T.CylinderGeometry(r,t,d,18),c,0,-d/2,0);
 ball(p,c,0,0,0,r,r,r);ball(p,c,0,-d,0,t,t,t);
 return group(p,0,-d,0)
}
function actor(a,i){
 const skin=0xfff7e9,coat=i?0x789995:0xe6e5da,lower=i?0x547b79:0xb2bcb6,pose=a.pose,step=pose===1,sit=pose===5;
 const p=group(scene,a.x,sit?.53:step?.88:.94,a.z);p.rotation.y=a.rot*Math.PI/180;
 const torso=group(p);torso.rotation.x=sit?.13:pose===3?.11:0;
 torso.rotation.y=pose===6?-.59:0;
 ball(p,lower,0,.015,0,.181,.142,.115);
 const b=place(torso,new T.CylinderGeometry(.211,.157,.405,24),coat,0,.27,0);b.scale.z=.59;
 ball(torso,coat,0,.47,.005,.223,.088,.123);
 ball(torso,skin,0,.56,0,.069,.11,.073);
 const head=group(torso,0,.702,.02);head.rotation.y=(pose===6?-1.03:0)+a.head*Math.PI/180;
 ball(head,skin,0,.02,0,.113,.153,.125);ball(head,skin,0,-.036,.025,.096,.095,.112);
 ball(head,skin,0,-.01,.131,.023,.032,.028);
 for(const sign of [-1,1]){
  const hip=group(p,sign*.095,-.018,0);hip.rotation.z=sign*(sit?.04:.067);
  hip.rotation.x=sit?-1.53:step?sign*.34-.125:-.05;
  const knee=limb(hip,lower,.424,.085,.062);knee.rotation.x=sit?1.58:step?.24:.09;
  const ankle=limb(knee,lower,.414,.061,.043);
  ball(ankle,0x526664,0,-.025,.054,.064,.051,.135);
  const arm=group(torso,sign*.207,.461,0),lead=sign===-1,extended=pose===3&&lead||pose===4;
  arm.rotation.z=sign*(pose===2&&lead?2.06:extended?.063:.136);
  arm.rotation.x=(lead?-a.arm*Math.PI/180:0)+(step?-.32*sign:extended?-1.04:sit?-.68:.065);
  arm.rotation.y=extended?-sign*.21:0;
  const elbow=limb(arm,coat,.302,.072,.05);elbow.rotation.x=pose===2&&lead?-1.05:extended?-.66:sit?-.85:-.24;
  const wrist=limb(elbow,coat,.253,.049,.034);
  ball(wrist,skin,0,-.061,.003,.044,.08,.031);
  if(lead&&design.prop===3&&(i===(idx===2&&design.count===2?1:0))){
   const env=box(wrist,0xd79847,0,-.105,.035,.22,.127,.011);
   env.rotation.x=extended?1.48:0;
  }
 }
 if(sit){
  box(p,0x879691,0,-.088,-.03,.45,.08,.45);
  for(const x of [-.16,.16])for(const z of [-.16,.16])box(p,0x879691,x,-.317,z,.035,.42,.035)
 }
}
function stageSet(v){
 const grey=0xabc0c0,dark=0x536f71,pale=0xe2e4da;
 box(scene,0xb7c6c3,0,-.065,0,28,.12,27).castShadow=false;
 const grid=new T.GridHelper(26,26,0x96aaa8,0xa3b5b1);grid.position.y=.001;scene.add(grid);
 if(design.set===1){
  for(let i=-8;i<=8;i+=2){
   box(scene,grey,i,1.59,-2.3,.13,3.25,.19);
   box(scene,dark,i,3.2,-.95,.11,.15,4.3);
   box(scene,0xfceacf,i,3.09,-.75,.096,.04,2.1)
  }
  box(scene,grey,0,3.34,-1,18,.12,4.8);
  box(scene,0xb99457,0,.007,-1.36,20,.012,.1);
  box(scene,pale,0,1.45,-4.4,21,2.9,1);
  for(let i=-9;i<=9;i+=1.5)box(scene,0x729396,i,1.6,-3.88,1.27,.94,.06);
  box(scene,dark,0,.73,-3.88,21,.11,.08);
 }else if(design.set===2){
  box(scene,pale,0,1.59,-3.2,10,3.25,.14);box(scene,grey,-4.1,1.59,0,.16,3.25,6.5);
  box(scene,dark,1.7,1.44,-3.07,1.48,2.87,.1);
  box(scene,0xefe8d7,1.7,1.42,-3,1.28,2.75,.07);
  ball(scene,0x997345,1.24,1.1,-2.93,.05,.05,.048);
  box(scene,0x9cbabc,-1.2,1.84,-3.08,2.56,1.61,.13);
  for(let i=0;i<=3;i++)box(scene,pale,-2.5+i*.86,1.84,-2.995,.04,1.64,.06);
  box(scene,pale,-1.2,1,-2.93,2.8,.055,.37);
 }else if(design.set===3){
  for(let i=-6;i<=6;i+=2){
   const z=-3.8-Math.abs(i)%3;box(scene,dark,i,1.25,z,.22,2.5,.22);
   for(let j=0;j<3;j++)ball(scene,j%2?0x97aea2:0x809d92,i+(j-1)*.64,2.6+(j%2),z,.94,1.17,1.15);
  }
 }
 const o=group(scene,v.propX,0,v.propZ);
 if(design.prop===1){box(o,pale,0,.75,0,1.54,.075,.72);for(const x of [-.64,.64])for(const z of [-.24,.24])box(o,dark,x,.36,z,.057,.73,.057)}
 if(design.prop===2){box(o,0xc79660,0,.29,0,.4,.56,.24);box(o,dark,0,.61,0,.18,.08,.05)}
 if(design.prop===4){box(o,grey,0,.23,0,1.65,.46,.5);box(o,dark,0,.64,-.22,1.65,.34,.09)}
}
function disposeScene(){
 if(scene)scene.traverse(m=>{m.geometry?.dispose();if(m.material)m.material.dispose();m.shadow?.dispose()});scene=null;
}
function draw(){
 if(!T||!renderer||!canvas.isConnected)return;
 disposeScene();scene=new T.Scene();
 scene.background=new T.Color(0xc8d9dc);scene.fog=new T.Fog(0xc8d9dc,6,23);
 const v=frames[idx],angle=v.yaw*Math.PI/180;
 camera=new T.PerspectiveCamera(v.fov,canvas.width/canvas.height,.035,65);
 camera.position.set(v.pan+v.distance*Math.sin(angle),v.height,v.distance*Math.cos(angle));
 camera.lookAt(v.pan,v.focus,0);
 const amb=new T.HemisphereLight(0xfffbef,0x879fa6,1.76);scene.add(amb);
 const sun=new T.DirectionalLight(0xfff2dc,2.36);sun.position.set(4,7,3);sun.castShadow=true;
 sun.shadow.mapSize.set(1024,1024);sun.shadow.bias=-.0004;sun.shadow.normalBias=.012;
 scene.add(sun);stageSet(v);v.actors.slice(0,design.count).forEach(actor);
 renderer.render(scene,camera);
 const visible=v.actors.slice(0,design.count).some(a=>{
  const pt=new T.Vector3(a.x,a.pose===5?1:1.44,a.z).project(camera);return Math.abs(pt.x)<1&&Math.abs(pt.y)<1&&Math.abs(pt.z)<1;
 });
 $('#set-message').textContent=visible?'拖动画面旋转机位 · 滚轮调整距离':'人物可能在画外，请核对机位或按「全景」。';
}
function syncControls(){
 const v=frames[idx];
 for(const n of $$('input,select',$('#set-panel'))){
  const k=n.name;const obj=['set','prop','count'].includes(k)?design:Object.hasOwn(v,k)?v:v.actors[who];
  n.value=obj[k];if(n.type==='range')n.previousElementSibling.textContent=Number(n.value).toFixed(+n.step<1?2:0);
 }
 for(const el of $$('#set-studio [data-action=pose-index]'))el.setAttribute('aria-pressed',String(+el.dataset.value===idx));
 for(const el of $$('#set-studio [data-action=stage-actor]'))el.setAttribute('aria-pressed',String(+el.dataset.value===who));
 $('[data-action=stage-actor][data-value="1"]').disabled=design.count<2;
 $('#set-prop').hidden=![1,2,4].includes(design.prop);
 draw();
}
const slider=(label,k,min,max,step=.05)=>`<label class="stage-slider">${label}<output></output><input type="range" name="${k}" min="${min}" max="${max}" step="${step}"></label>`;
const pickList=(name,k,options)=>opts(name,k,options.map((v,i)=>[i,v]),0);
function clear(){
 ++token;disposeScene();renderer?.dispose();renderer?.forceContextLoss();renderer=null;drag=null;
}
popup.addEventListener('close',()=>{if(!popup.open&&renderer)clear()});
menus['open-stage']=async(value,n,proposal)=>{
 assertCleanShots([S().id]);clear();const id=token,s=S(),p=P();
 active={shot:s.id,rev:p.rev,pid:p.id};
 design=structuredClone(proposal?.stage||s.stage||starting(s));frames=design.frames;idx=who=0;
 const prior=p.shots[p.shots.indexOf(s)-1];
 pop(s.id+' · 3D 构图　'+s.title,`<div id="set-studio"><div class="set-left">
 ${proposal?hint("AI 建议 · 尚未保存　"+proposal.summary):""}<div class="row"><div class="actions">${roles.map((t,i)=>btn(t,'pose-index',i)).join('')}</div>${inline('复制到下一姿态','pose-copy')}${btn('AI 调度','set-ai')}${btn('转到 Blender','stage-film')}</div>
 <div class="set-view"><canvas id="viewfinder" aria-label="3D 镜头预览"></canvas><div id="set-message">正在加载本机三维组件…</div></div>
 <div class="row">${actions(btn('全景','angle-set','wide'),btn('中近景','angle-set','medium'),btn('侧面','angle-set','side'),btn('俯视','angle-set','high'))}${prior?.stage?inline('沿用上一镜尾态','set-prev'):''}</div>
 ${hint('保存构图会记录三组机位与站位。导出时只生成当前姿态的静态图，白模可作为图像重绘参考。')}
 <div class="actions gap">${primary('保存构图','stage-store')}${btn('保存到图片库','stage-store','image')}${btn('设为首帧','stage-store','first')}${btn('设为尾帧','stage-store','last')}${inline('下载 PNG','set-download')}</div></div>
 <div class="form" id="set-panel"><strong>场景调度</strong>
 ${pair(pickList('布景','set',['白棚','站台','室内','公园']),select('人数','count',[1,2],design.count))}
 ${pickList('道具','prop',['无','桌子','行李箱','手中信封','长椅'])}<div id="set-prop">${slider('道具左右','propX',-4,4)}${slider('道具前后','propZ',-4,4)}</div>
 <strong>摄影机</strong>${slider('旋转角度','yaw',-180,180,1)}${slider('机位高度','height',.15,6)}${slider('拍摄距离','distance',1,14)}${slider('焦点高度','focus',0,2.8)}${slider('水平取景','pan',-3,3)}${slider('视场角','fov',15,85,1)}
 <div class="actions">${btn('人物 A','stage-actor',0)}${btn('人物 B','stage-actor',1)}</div>
 ${pickList('姿态','pose',poses)}${slider('左右','x',-4,4)}${slider('前后','z',-4,4)}${slider('身体朝向','rot',-180,180,1)}${slider('头部朝向','head',-75,75,1)}${slider('抬臂','arm',-90,90,1)}</div></div>`,true);
 canvas=$('#viewfinder');
 try{
  if(!T)T=await import('/three.js');
  if(id!==token||!canvas.isConnected||!popup.open)return;
  renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});
  renderer.setSize(...(p.ratio==='9:16'?[720,1280]:p.ratio==='1:1'?[960,960]:[1280,720]),false);
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap;
  syncControls();
 }catch(e){$('#set-message').textContent='三维预览不可用。请检查浏览器 WebGL 与硬件加速，或导入外部构图。';return}
 $('#set-panel').oninput=e=>{
  const n=e.target,k=n.name,v=frames[idx];if(!k)return;
  const obj=['set','prop','count'].includes(k)?design:Object.hasOwn(v,k)?v:v.actors[who];
  obj[k]=+n.value;if(design.count<2)who=0;syncControls()
 };
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,frames[idx].yaw,frames[idx].height]};
 canvas.onpointermove=e=>{if(!drag)return;frames[idx].yaw=Math.max(-180,Math.min(180,Math.round(drag[2]+(e.clientX-drag[0])*.5)));frames[idx].height=Math.max(.15,Math.min(6,drag[3]+(e.clientY-drag[1])*.01));syncControls()};
 canvas.onpointerup=canvas.onpointercancel=()=>{drag=null};
 canvas.onwheel=e=>{e.preventDefault();frames[idx].distance=Math.max(1,Math.min(14,frames[idx].distance+Math.sign(e.deltaY)*.3));syncControls()};
};
menus['stage-film']=()=>{const cur=structuredClone(design);clear();filmOpen(newFilm({...S(),stage:cur}))};
menus['set-ai']=()=>{
 const items=directorServices();if(!items.length)throw Error('请先在设置中添加文本服务。可先保存当前构图。');
 const working=structuredClone(design);clear();
 pop('AI 调度 · '+S().id,form('stage-request','<div class="production-request">'+crewService(items,'文本')+'</div>'+area('调度要求','intent','结合本镜动作安排两端姿态与机位，让关键动作出现在画面中间。')+hint('预览只包含分镜文字和当前三组坐标。生成后先看白模效果，保存构图才会写回。')+submit('预览请求')+btn('返回当前构图','back-set')));
 menus['back-set']=()=>menus['open-stage']('',null,{stage:working,summary:'返回原构图'});
 forms['stage-request']=async(f,v)=>previewCrew({op:'review',scope:'stage',ids:[S().id],intent:v.intent,provider:v.provider,model:v.model,layout:working});
};
menus['pose-index']=i=>{idx=+i;syncControls()};
menus['stage-actor']=i=>{who=+i;syncControls()};
menus['pose-copy']=()=>{if(idx===2)throw Error('当前已经是尾帧。');frames[idx+1]=structuredClone(frames[idx]);idx++;syncControls()};
menus['set-prev']=()=>{const prev=P().shots[P().shots.indexOf(S())-1].stage;design=structuredClone(prev);frames=design.frames=[0,1,2].map(()=>structuredClone(prev.frames[2]));idx=who=0;syncControls()};
menus['angle-set']=which=>{Object.assign(frames[idx],{wide:{yaw:0,distance:5.6,height:1.45,focus:1,pan:0,fov:36},medium:{distance:P().ratio==='9:16'&&design.count===2?4.5:2.65,height:1.56,focus:1.31,fov:36},side:{yaw:64,distance:4,height:1.4},high:{yaw:20,distance:2,height:5,focus:.6,fov:44}}[which]);syncControls()};
function stillName(){return S().id+'-'+roles[idx]+'-构图.png'}
menus['set-batch']=()=>{
 const shots=focusShots().filter(s=>!s.locked&&!s.approved&&!s.layout&&!s.first&&!s.selected);
 if(!shots.length)return pop('批量白模分镜',hint('当前没有缺构图的可编辑镜头。已有画面可在单镜 3D 构图中单独更新。'));
 pop('批量白模分镜',hint('用已存机位或本地预设渲染中间姿态。仅写入本机图库和分镜缩略图，保留现有首尾帧。一次最多 24 镜。')+
 form('layout-batch',shots.map((s,i)=>check(s.id+'　'+s.title+' · '+(s.stage?'已有机位':'自动摆位'),s.id,i<24)).join('')+submit('开始本机渲染')));
};
menus['plan-preview']=async()=>{
 const f=$('#plan-form'),n=planRows().length;
 if(!f.reportValidity())return;
 if(!n||n>24)throw Error('单次白模预演支持 1 至 24 镜。长剧本可先建立分镜，再分批渲染。');
 if(!confirm('按当前方案建立 '+n+' 镜，自动绘制白模并合成本机预演？不会调用外部模型。'))return;
 await savePlan(f,true);
 const ids=focusShots().map(s=>s.id);
 if(!ids.length)throw Error('请先选择分镜。');
 await drawBatch(Object.fromEntries(ids.map(id=>[id,true])),true);
};
forms['layout-batch']=async(f,v)=>drawBatch(v,false);
async function drawBatch(v,preview){
 const shots=focusShots().filter(s=>v[s.id]&&!s.locked&&!s.approved&&!s.layout&&!s.first&&!s.selected);
 if(!shots.length||shots.length>24)throw Error('请勾选 1 至 24 镜。');
 assertCleanShots(shots.map(s=>s.id));clear();
 const p=P(),layouts=[];
 pop('本机白模预演','<div class="set-view"><canvas id="viewfinder"></canvas><div id="set-message">准备渲染</div></div><p id="set-progress" class="hint"></p>'+hint('关闭将停止后续镜头，已完成的图片会保留。'));
 canvas=$('#viewfinder');
 try{
  if(!T)T=await import('/three.js');
  renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});
  renderer.setSize(...(p.ratio==='9:16'?[720,1280]:p.ratio==='1:1'?[960,960]:[1280,720]),false);
  renderer.shadowMap.enabled=true;
  for(const s of shots){
   if(!popup.open||!canvas.isConnected)break;
   design=structuredClone(s.stage||starting(s));frames=design.frames;idx=1;
   draw();$('#set-progress').textContent=s.id+' · 已完成 '+layouts.length+' / '+shots.length;
   const blob=await new Promise(ok=>canvas.toBlob(ok,'image/png'));
   if(!blob)throw Error('当前显卡未能输出画面，请在设置里检测环境。');
   const name=s.id+'-白模构图.png';
   await uploadFile(new File([blob],name,{type:'image/png'}),{kind:'image',id:p.id,shot:s.id,rev:P().rev});
   const a=P().catalog.at(-1);
   if(a.name!==name||a.kind!=='参考图')throw Error('图库已变动，请核对最后导入的图片。');
   const r=await api('patch',{op:'crew-frame',shot:s.id,role:'layout',image:byTag(uid(a)),stage:design,rev:P().rev});
   loadProject(r);layouts.push(s.id);
  }
 }finally{clear();popup.close();render()}
 if(preview&&layouts.length===shots.length){await enqueue('animatic');return}
 if(layouts.length){toast('已在本机生成 '+layouts.length+' 张白模分镜图。');menus['crew-grid']()}
};

menus['set-download']=()=>{if(!renderer)throw Error('请先启用 WebGL。');draw();const a=document.createElement('a');a.download=stillName();a.href=canvas.toDataURL('image/png');a.click()};
menus['stage-store']=async kind=>{
 if(!renderer)throw Error('未载入 3D 预览。');
 if(kind&&S()[kind]&&!confirm('替换当前帧引用？原文件会保留。'))return;
 draw();const snap=structuredClone(design),name=stillName();
 const blob=kind?await new Promise(ok=>canvas.toBlob(ok,'image/png')):null;
 if(kind&&!blob)throw Error('无法导出当前画面。');
 const a=active;
 const r=await api('patch',{op:'crew-stage',shot:a.shot,stage:snap,rev:a.rev},a.pid);
 if(a.pid===P()?.id)loadProject(r);
 if(kind){
  try{await uploadFile(new File([blob],name,{type:'image/png'}),{kind,id:a.pid,shot:a.shot,rev:r.project.rev});if(kind==='image'){
   const img=P().catalog.at(-1);if(img.name!==name)throw Error('请核对新入库图片。');
   loadProject(await api('patch',{op:'crew-frame',role:'layout',shot:a.shot,rev:P().rev,image:byTag(uid(img))}));
  }}
  catch(e){active.rev=r.project.rev;throw Error('已保存构图。图片入库失败，请重新导出。'+e.message)}
 }
 popup.close();clear();render();toast(kind?'构图和图片已保存':'已保存三组关键姿态');
};
})();
