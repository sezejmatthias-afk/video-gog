'use strict';
(()=>{
const defaults={window:128000,threshold:100000,output:4096,rounds:8,tools:18,seconds:300,timeout:65,budget:600000,effort:'default',format:'native',mode:'review',images:'off',capacity:'assumed'};
const names={window:'上下文窗口',threshold:'自动压缩阈值',output:'最大输出',rounds:'最多轮数',tools:'最多工具调用',seconds:'任务时限（秒）',timeout:'单次超时（秒）',budget:'累计 Token 预算'};
const bounds={window:[4096,4000000],threshold:[1024,4000000],output:[256,128000],rounds:[1,100],tools:[1,200],seconds:[5,7200],timeout:[3,600],budget:[1024,100000000]};
const labels={running:'执行中',paused:'已暂停',pausing:'暂停中',stopping:'终止中',review:'等待采纳',done:'已完成',applied:'已采纳',dismissed:'已放弃',limit:'达到限制',cancelled:'已终止',failed:'未完成',interrupted:'运行中断',stale:'版本变化'};
const modes={talk:'仅讨论',review:'协作确认',auto:'仅自动补空',studio:'授权范围内自动执行'};
const effort={default:'模型默认',none:'关闭 · none',minimal:'最小 · minimal',low:'低 · low',medium:'中 · medium',high:'高 · high',xhigh:'最高 · xhigh'};
const n=x=>Number(x||0).toLocaleString('zh-CN');
const b=(name,a,k='',cls='')=>btn(name,'ag-'+a,k,cls);
const opt=(k,v,sel)=>`<option value="${esc(k)}"${sel===k?' selected':''}>${esc(v)}</option>`;
const picks=(name,opts,sel,extra='')=>`<select id="ag-${name}" aria-label="${esc(extra||name)}">${Object.entries(opts).map(([k,v])=>opt(k,v,sel)).join('')}</select>`;
let state,source='mock',model='',pref,question='',ids=[],vision=false,script=false,allow=false,legacy=false,checkpoint='',timer,delay,seq=0,preview,historyPage,project='',sv='',fetching=false;
const busy=()=>state?.busy===state?.session&&!!state?.busy;
const here=()=>W.page==='agent'&&(P()?.id||'')===project&&!!$('#ag-root');
const current=()=>[project,state?.session,seq].join('/');
const storeKey=()=> 'director5/'+project+'/'+state.session;
const profile=()=> 'director5-pref/'+JSON.stringify([source,model]);
const method=()=>source==='mock'?'mock':'api';
const saves=()=>{try{local(storeKey(),{question,ids,allow,script,legacy,focus:S()?.id||''})}catch{toast('本机草稿空间不足，请先复制任务内容。',true)}};
const laneKey=()=>JSON.stringify([[...ids].sort(),script,legacy,vision]);
const sameLane=()=>!state.lane||laneKey()===state.lane;
const scopeData=()=>({ids,script,legacy,vision});
const call=(op,extra={})=>api('agent',{op,session:state.session,version:state.version,memoryVersion:state.memoryVersion,rev:P().rev,...(['memory','rebuild'].includes(op)?scopeData():{}),...extra},project);
async function loadLane(){
 if(!busy()&&!state.busy)state=await call('read',scopeData())
}
function params(){
 const focus=ids.includes(focusShot)?focusShot:ids.includes(S()?.id)?S().id:ids[0]||'';
 return {...stampCut(),route:method(),provider:source,model,ids,focus,span:pref.mode!=='studio'&&focus&&focus===S()?.id?currentSpan().map(Math.round):[],vision,script,legacy,allowNew:allow,checkpoint,question,options:{...pref}}
}
function resetCfg(){
 const cfg=directorServices().find(c=>c.id===source);
 if(!cfg){source='mock';model=''}else if(!modelIds(cfg).includes(model))model=cfg.model;
 const old=readLocal(profile());
 pref={...defaults,window:source==='mock'?128000:16384,...old,mode:'review'};
 if(old?.window&&!old?.capacity)pref.capacity='confirmed';
 vision=false
}
function choose(s,seed=''){
 resetCut();state=s;seq++;checkpoint='';preview=null;
 source='mock';model='';resetCfg();
 const last=readLocal(storeKey())||{};
 question=seed||last.question||'';script=last.script??!P().shots.length;legacy=!!last.legacy;allow=last.allow??!P().shots.length;
 const shot=S()?.id||'';
 ids=last.focus===shot&&Array.isArray(last.ids)?last.ids.filter(k=>P().shots.some(a=>a.id===k)):[];
 if(!ids.length&&shot)ids=[shot];
 if(s.busy===s.session&&s.last){ids=s.last.ids}
 if(s.last?.studio||s.desk?.run)makeMode();
 try{local('ag-last/'+project,s.session)}catch{}
}
async function enter(pid,session,seed=''){
 if(popup.open)popup.close();
 clearTimeout(timer);clearTimeout(delay);
 await refreshRecent();services=await request('/api/services');
 if(pid){
  const data=await request('/api/p/'+pid);
  const k=session||readLocal('ag-last/'+pid,'main');
  const info=await api('agent',{op:'read',session:k},pid).catch(e=>{if(k==='main')throw e;return api('agent',{op:'read',session:'main'},pid)});
  W.shot=pid===P()?.id?W.shot:readLocal(pid).shot||'';
  loadProject(data);project=pid;choose(info,seed);if(!sameLane())await loadLane()
 }else{project='';state=null;seq++}
 page('agent')
}
menus.agent=async k=>{
 if(W.page==='project')requireSaved();
 if(k==='here'&&S()){
  const s=S(),start=s.start_ms,end=s.end_ms,at=rowOf(s).start+Math.max(0,Math.min(end-start-1,Math.round(($('#viewer')?.currentTime||0)*1000)-start));
  const z=currentSpan().map(x=>Math.round(x-start)),box=pendingBox?.slice()||[];
  await enter(P().id);head=at;region=z;rect=box;focusShot=s.id;if(box.length){ids=[s.id];await loadLane()}
  await setGoal(box.length?'圈选改图。只修改 '+s.id+' 已绑定首帧的圈选部分，保留其他区域。':'改这里。只改 '+s.id+' 的局部节奏，声音与总时长不变，先用本地剪辑试两版。',!box.length);return
 }
 const seed=k==='panel'?$('#assistant-form textarea')?.value||'':'';
 return enter(P()?.id,k==='link'?query.get('session')||'':'',seed)
};
menus['ag-refresh']=()=>enter(project,state?.session);
menus['ag-open']=pid=>enter(pid);
menus['ag-return']=()=>openProject(project,P().shots.length?'shots':'brief',W.shot);
menus['ag-settings']=()=>showServices('文本');
menus['ag-create']=()=>pop('新建项目',form('ag-create',input('项目名称','title','导演练习','text','required maxlength="90"')+area('故事梗概或剧本','script','',5)+hint('可先试用模拟拆镜，保存候选后再进入分镜页。')+submit('进入导演 Agent')));
forms['ag-create']=async(f,v)=>{
 const a=await request('/api/projects',{...v,mode:'manual'});await enter(a.project.id,'','请将剧本拆成分镜，保留情节顺序。')
};
menus['ag-session']=()=>pop('新建会话',form('ag-session-new',input('会话名称','title','新讨论','text','required maxlength="55"')+hint('新会话只共享本项目资料与固定记忆，单独维护对话、摘要和任务记录。')+submit('创建会话')));
forms['ag-session-new']=async(f,v)=>{const s=await call('new',{title:v.title});popup.close();choose(s);render()};
function title(){
 return `<div class="ag-row ag-head"><div class="ag-line"><i class="ag-icon">${icon('agent')}</i><h1>导演 Agent</h1>${guideButton('agent')}</div>
 <div class="ag-line">${picks('project',{...(!project?{'':'选择项目'}:{}),...Object.fromEntries(W.projects.map(p=>[p.id,p.title]))},project,'选择项目')}${b('导入剪辑包','import')}${project?b('＋ 新建','create')+b('返回分镜','return')+b('刷新','refresh'):b('＋ 新建项目','create','','primary')}</div></div>`
}
function meter(m){
 if(!m)return hint('正在核算上下文…');
 const bad=m.estimate>=m.limit;
 return `<div class="ag-row"><strong>上下文窗口</strong><small>${m.calibration>1?'用量校准 × '+n(m.calibration):'本机估算'}</small></div>
 <div class="ag-usage ${bad?'ag-bad':''}" title="按序列化输入估算，服务端统计优先"><b>${n(m.estimate)}</b> / ${n(m.window)} Token <strong>${m.percent}%</strong></div>
 <div class="ag-bar" role="meter" aria-label="上下文占用" aria-valuenow="${Math.min(m.percent,100)}" aria-valuemin="0" aria-valuemax="100" title="竖线为实际压缩阈值"><i style="width:${Math.min(100,m.percent)}%"></i><u style="left:${100*m.limit/m.window}%"></u></div>
 <div class="ag-list"><div><span>自动压缩</span><b>${n(m.limit)} T</b></div><div><span>距压缩阈值</span><b>${n(m.available)} T</b></div><div><span>输出预留 / 余量</span><b>${n(m.reserve)} / ${n(m.margin)}</b></div>
 <div><span>同范围历史</span><b>${m.rounds} 轮对话</b></div></div>
 ${bad?'<p class="ag-alert">输入已超限，请缩小范围或调整预算。</p>':m.before>m.estimate?hint('预压缩 '+n(m.before)+' → '+n(m.estimate)+' T，运行后保存。'):''}
 ${m.capacity==='assumed'&&source!=='mock'?hint('暂用保守窗口，请在运行设置中按模型核对。'):''}
 ${m.limit<m.threshold?hint('输出预留与安全余量已扣除，提前压缩。'):''}`
}
function quota(r){
 if(!r)return '';
 const last=r.usage.at(-1);
 return `<div class="ag-row"><strong>${busy()?'本次任务':'最近任务'}</strong><small>${esc(labels[r.state])}</small></div>
 <div class="ag-list"><div><span>模型轮数</span><b>${r.round} / ${r.opt.rounds}</b></div><div><span>工具调用</span><b>${r.calls} / ${r.opt.tools}</b></div><div><span>耗时</span><b>${r.elapsed} / ${r.opt.seconds} 秒</b></div>
 <div><span>累计消耗${r.used!==r.actual?'（含估算）':''}</span><b>${n(r.used)} / ${n(r.opt.budget)} T</b></div><div><span>剩余预算</span><b>${n(Math.max(0,r.opt.budget-r.used))} T</b></div></div>
 ${last?hint(last.total?'上轮服务回报 '+n(last.total)+' T'+(last.input!=null?'，输入 '+n(last.input):'')+(last.output!=null?'，输出 '+n(last.output):'')+(last.reasoning!=null?'，含推理 '+n(last.reasoning):''):'上轮估算 '+n(last.charged)+' T，未取得服务用量。'):''}`
}
function side(){
 const x=state.events.at(-1);
 return `<aside class="ag-side"><section class="ag-box"><div class="ag-flow" id="ag-meter">${meter(busy()?state.last.meter:null)}</div>
 <div class="ag-row ag-sep"><span>已压缩 <b id="ag-compressed">${state.total}</b> 次</span>${b('立即压缩','compress','','inline')}</div>
 ${x?hint('上次 '+n(x.before)+' → '+n(x.after)+' T'):''}</section>
 <section class="ag-box ag-flow"><div class="ag-row"><strong>项目记忆</strong>${b('管理','memory','','inline')}</div>
 <p class="ag-clip">${esc(state.pins||'固定人物设定、世界观和不能改动的内容。')}</p>
 <div class="ag-row"><small>${state.seq} 条原始记录</small>${b('查阅原文','archive','','inline')}</div></section>
 <section class="ag-box ag-flow" id="ag-quota" ${state.last?'':'hidden'}>${quota(state.last)}</section></aside>`
}
function composer(){
 const shots=P().shots,sk=S()?.id;
 const cfg=directorServices().find(i=>i.id===source);
 return `<section class="ag-box ag-flow ag-composer"><div class="ag-row"><div class="ag-line"><strong>本次任务</strong><span class="ag-tag">r${P().rev}</span>${(focusShot||sk)?`<small>${esc(focusShot||sk)} · ${esc(shots.find(x=>x.id===(focusShot||sk))?.title||'')}</small>`:''}</div>
 <div class="ag-line">${b('制作样片','studio')}${b('能力清单','caps','','inline')}${b('运行设置','config','','inline')}${guideButton('reelstart')}</div></div>
 <div class="ag-select">${picks('source',{'mock':'本机模拟',...Object.fromEntries(directorServices().map(c=>[c.id,c.name]))},source,'服务来源')}
 ${cfg?picks('model',Object.fromEntries(modelIds(cfg).map(k=>[k,k])),model,'文本模型'):b('配置文本模型','settings','','inline')}${picks('mode',modes,pref.mode,'执行权限')}</div>
 <div class="ag-row"><span class="ag-note">${source==='mock'?'规则演练 · 不调用模型':esc(cfg?.protocol)+' · 确认后可能计费'}　${pref.rounds} 轮上限 · ${pref.tools} 次工具</span><small>${source==='mock'?'无模型推理':esc(effort[pref.effort])}</small></div>
 ${pref.mode==='auto'?'<p class="ag-alert">仅当全部改动都是空白机位、声音或提示词时自动写入，其余需采纳。模拟也会执行。</p>':''}
 ${pref.mode==='studio'?permitLine():''}
 <label for="ag-input" class="ag-sr">导演任务</label><textarea rows="4" id="ag-input" maxlength="50000" placeholder="例如，检查相邻镜头的道具和人物衔接，补齐空白提示词。">${esc(question)}</textarea>
 <div class="ag-line ag-quick">${shots.length?b('检查衔接','example','check')+b('补齐空项','example','fill')+b('修改机位','example','camera'):b('拆成分镜','example','split')}${sameLane()&&(state.latest.length||state.summary)?b('延续上轮','example','last'):''}</div>
 <div class="ag-row"><div class="ag-line">${b(shots.length?'已选 '+ids.length+' / '+shots.length+' 镜':'项目资料','scope')}${script?'<small>含剧本</small>':''}${vision?'<small>含静帧</small>':''}${checkpoint?'<small>含上次进度</small>':''}</div>
 ${b('预览任务　↗','preview','','primary')}</div></section>`
}
function qaView(q){
 if(!q)return '';
 const row=x=>`<p class="ag-check"><strong>${esc(x.shot+' · '+x.kind)}</strong>　${esc(x.problem+'。'+x.fix)}</p>`;
 const stats=typeof q.before==='number'?`<div class="ag-compare"><div>原稿待核对<strong>${q.before}</strong></div><div>解决<strong>${q.fixed.length}</strong></div><div>新增<strong>${q.new.length}</strong></div><div>修改后待核对<strong>${q.count}</strong></div></div>`:'';
 return stats+details('分镜复核 · '+q.shots+' 镜 · '+q.count+' 项待核对',
 hint('规则核对文字和资产记录。成片中的动作、人物与画面仍需检查。')+
 (q.partial?hint('问题较多，变化对比仅限前 120 条记录。'):'')+
 (q.fixed?.length?details('已解决的原稿问题',q.fixed.map(x=>`<p>${esc(x.shot+' · '+x.problem)}</p>`).join('')):'')+
 (q.new?.length?details('新增问题',q.new.map(row).join(''),true):'')+q.items.map(row).join('')+
 (q.sources?.length?details('依据与资料范围',q.sources.map(x=>`<p>${esc(x.shot)} · ${x.locked?'只读':'可编辑'} · 引用 ${x.refs} 份 · ${x.frames?'有首尾帧记录':'无首尾帧记录'} · ${x.video?'已选片':'未选片'}</p>`).join('')):''))
}
function task(){
 const r=state.last;if(!r)return `<div class="ag-empty"><strong>从范围到复核</strong><div>读取项目资料　›　规划步骤　›　调用工具　›　验收草案</div><p>先选择上方示例，再预览发送内容和操作范围。模拟只演练规则支持的操作。</p></div>`;
 const live=busy(),review=r.state==='review'&&!state.foreign,can=review&&r.rev===P().rev;
 const buttons=live?b(r.state==='paused'||r.state==='pausing'?'继续':'暂停','control',r.state==='paused'||r.state==='pausing'?'resume':'pause')+b('终止','control','cancel'):['failed','limit','cancelled','interrupted','stale'].includes(r.state)?b('带进度重新预览','retry'):'';
 const events=r.events.map(e=>`<div class="ag-event"><span>${e.round}</span><b>${esc(e.label)}</b><p>${esc(e.info)}</p></div>`).join('');
 return `<section class="ag-box ag-flow"><div class="ag-row"><div class="ag-line"><strong>${esc(labels[r.state])}</strong><span class="ag-tag">${esc(r.model)}</span><small>第 ${r.round} / ${r.opt.rounds} 轮</small></div><div class="ag-line">${live&&r.studio?b('补充意见','note')+b('手动接手','hand'):''}${buttons}</div></div>
 <div class="ag-run-meta">${esc([r.service,r.protocol,modes[r.opt.mode],r.ids.join('、')||'项目资料','r'+r.rev].join(' · '))}</div>
 ${!live&&r.lane&&r.lane!==laneKey()?hint('上次任务来自其他资料范围。本次输入不自动带入这段对话。'):''}
 <p class="ag-clip">${esc(r.question)}</p>
 ${r.plan.length?`<ol class="ag-plan">${r.plan.map(k=>`<li>${esc(k)}</li>`).join('')}</ol>`:''}
 ${r.answer?`<div class="ag-answer">${esc(r.answer)}</div>`:''}
 ${r.message?hint(r.message):hint('在途请求可能已计费。暂停在下一步生效，终止后丢弃迟到结果。')}
 ${r.edits.length?`<div class="ag-row"><strong>${r.edits.length} 项草案</strong><div class="ag-line">${review?b('放弃草案','dismiss'):''}${b(can?'对比并采纳':'查看草案','diff','',can?'primary':'')}</div></div>`:''}
 ${r.appliedEdits?.length?details('实际采纳 · '+r.appliedEdits.length+' 项',r.appliedEdits.map(e=>`<article class="ag-diff"><strong>${esc(e.shot+' · '+e.label)}</strong><pre>${esc(e.field==='new'?JSON.stringify(e.value,null,2):e.value)}</pre></article>`).join('')):''}
 ${r.resultRev?`<div class="ag-row"><small>已写入 r${r.resultRev}</small>${r.resultRev===P().rev&&!state.foreign?b('撤销该次修改','undo'):''}</div>`:''}
 ${qaView(r.qa)}
 ${r.receipt?`<p class="ag-proof">写入回执 ${esc(r.receipt.run.slice(0,10))} · r${r.receipt.rev} · ${r.receipt.count} 项</p>`:''}
 ${receipts(r)}
 ${r.requests?.length?details('请求回执 · '+r.requests.length+' 轮',r.requests.map((e,i)=>`<p class="ag-check">第 ${e.round} 轮 · ${esc(e.status)} · ${esc(e.key)}${r.usage[i]?.total?' · '+n(r.usage[i].total)+' T':''}</p>`).join('')):''}
 ${details('执行记录 · '+r.events.length,events,live)}
 </section>`
}


const defaultsForCut=()=>({hybrid:true,blender:true,maxBlender:6,redraw:false,routes:{},illustrate:true,budget:0,limit:0,repairs:1,services:[],locks:[],stop:'允许完成其余步骤'});
let permit=defaultsForCut(),head=null,region=[],rect=[],version='',reelAt=0,looping=false,viewKey='',focusShot='';
const clockAt=ms=>timecode(Math.max(0,Math.round(ms))).slice(ms>=3600000?0:3,-1);
const spanText=z=>z?.length?z.map(clockAt).join(' – '):'';
const resetCut=()=>{permit=defaultsForCut();head=null;region=[];rect=[];focusShot='';version='';viewKey='';looping=false;reelAt=0};
function stampCut(){
 return pref.mode!=='studio'?{}:{permit:{...permit,routes:Object.fromEntries(Object.entries(permit.routes||{}).filter(([k])=>ids.includes(k))),locks:permit.locks.filter(k=>ids.includes(k))},playhead:head,rect,region}
}
const makeMode=()=>{pref.mode='studio';if(!P().shots.length)allow=true};
async function setGoal(text,all=false){
 makeMode();
 if(all){ids=P().shots.slice(0,40).map(x=>x.id);vision=false;await loadLane()}
 if(text)question=text;
 saves();refresh();const input=$('#ag-input');input?.focus();input?.scrollIntoView({block:'center'})
}
menus['ag-studio']=async()=>setGoal(!question||question.startsWith('请将剧本拆成分镜')?(P().shots.length?'优先复用已有选片，剪辑出样片并检查字幕。':'做一条 60 秒竖屏悬疑短剧。开头三秒抓住人，结尾留反转。先给我两个思路，别急着生成。'):'',true);
menus['ag-idea']=k=>setGoal('采用第'+(k==='1'?'一':'二')+'版，优先复用素材，按这版出一个能看的样片。');
menus['ag-import']=()=>pop('导入剪辑包',form('ag-import',hint('选择从这里导出的可编辑工程 ZIP。会新建独立项目，不改动原件。')+'<input type="file" accept=".zip" required name="zip">'+submit('导入为新项目')));
forms['ag-import']=async f=>{
 const zip=f.elements.zip.files[0];if(!zip||zip.size>2147483648)throw Error('请选择 2 GB 以内的工程包。');
 const r=await request('/api/reel-import',zip,true);await enter(r.project.id);await setGoal('直接剪辑，复查字幕和声音。',true);toast('镜头与分轨已回导为新项目')
};
const mediaKinds={image:'图像',video:'视频',tts:'配音',asr:'对白转写',vision:'多模态审片',motion:'视频理解',audio:'音频理解'};
const mediaProfiles=k=>services.items.filter(x=>x.group===mediaKinds[k]&&x.base&&['Images API','Seedance','JSON 任务','语音合成','音频转写','媒体证据 JSON',...(k==='vision'?['Chat Completions','Responses']:[])].includes(x.protocol));
menus['ag-caps']=async()=>{
 const reply=await call('capabilities');
 const list=reply.tools.map(x=>details(x.label+' · '+(x.network?'需单次任务授权':'本地可调用'),hint(x.description)+hint([x.target,x.result,x.effect,x.cost,x.undo,x.failure].join(' · '))+`<pre>${esc(JSON.stringify(x.parameters,null,2))}</pre>`)).join('');
 const online=Object.keys(mediaKinds).map(k=>`<div class="ag-row"><b>${mediaKinds[k]}</b><span>${mediaProfiles(k).length?'已配置 · 仍需授权和实测':'需要配置'}</span></div>`).join('');
 pop('导演能力清单',`<div class="ag-flow ag-modal"><section class="vg-info"><strong>本机可用</strong>${hint('规则示例、选片复用、局部节奏、剪辑与混音、字幕复测、工程包。2K 交付要求 30 fps 且选片短边至少 1440。')}${online}</section>
 ${hint('人工接力 · Blender、精修、配乐素材、口型与表演判断。无服务时可以导入现成素材，不能凭空补录真人对白。')}
 ${hint('以下列出所有注册工具。实际开放范围由本次模式、选区、保护状态和授权共同决定。')}${list}</div>`,true)
};
const routeLabels={auto:'导演判断',api:'直接用 API',blender:'Blender → API',local:'仅渲染三帧',hold:'暂不制作'};
function routeOptions(lim){
 const shots=P().shots.filter(s=>ids.includes(s.id));
 const controls=shots.map(s=>{
   const keep=s.selected||s.locked||s.approved;
   return `<label class="vg-route-choice"><span><b>${esc(s.id)}</b>　${esc(s.title)}</span>${keep?'<small>保留现有内容</small>':`<select aria-label="${esc(s.id)} 制作方式" name="route-${esc(s.id)}">${Object.entries(routeLabels).map(([k,label])=>opt(k,source==='mock'?label.replace('API','Mock'):label,permit.routes?.[s.id]||'auto')).join('')}</select>`}</label>`
 }).join('');
 return `<section class="vg-router"><div class="ag-row"><strong>逐镜制作</strong>${guideButton('hybrid')}</div>
 ${check('导演按每镜内容选择 Blender 或 API','hybrid',permit.hybrid)}
 <div class="ag-config">${check('允许在本机启动 Blender','blender',permit.blender)}${lim('最多渲染几镜（0–40）','maxBlender',permit.maxBlender,40)}</div>
 ${hint('4 GB 轻量 · 串行渲染三帧，长边 640 像素。超过上限的复杂镜头暂留。关闭逐镜制作可沿用原流程。')}
 ${check('先重绘新渲染的首尾帧，再做视频','redraw',permit.redraw)}
 ${hint(source==='mock'?'本机 Mock 用调色模拟重绘，视频用示意片。Blender 真实运行，不外发。':'重绘需授权图像服务，每镜最多两次，可附所选项目图卡。视频只带文字与已绑定静帧。')}
 ${controls?details('逐镜指定方式 · '+shots.length+' 镜',controls):hint('建立分镜后自动判断，已有镜头还可以单独指定。')}</section>`
}
function routeBoard(info,preview=false){
 if(!info)return '';
 const rows=info.rows||[],isMock=info.mock;
 const n=key=>rows.filter(x=>x.route===key).length;
 const label=key=>({blender:'Blender → '+(isMock?'Mock':'API'),api:isMock?'直接 Mock':'直接 API',reuse:'复用',local:'仅 Blender',hold:'暂留'})[key];
 const tiles=rows.map(x=>{
    const stills=x.frames?.map((im,i)=>`<a href="${file(im)}" target="_blank" rel="noopener"><img src="${file(im)}" loading="lazy" alt="${esc(x.shot)} F${x.samples[i]}"><span>F${x.samples[i]}</span></a>`).join('');
    const state=x.state==='error'?'error':x.state==='hold'||x.state==='waiting'?'hold':x.route;
    const trace=x.frames?`<div class="vg-stills">${stills}</div><div class="ag-row"><small>${esc(x.blocking)} · ${x.width}×${x.height} · ${x.cache?'已复用缓存':x.seconds+' 秒'}</small>${dl('下载 .blend',x.blend)}</div>${x.preserved?.length?hint('保留原有'+x.preserved.map(n=>n==='first'?'首帧':'尾帧').join('、')):''}${x.notes?.length?hint(esc(x.notes.join(' · '))):''}`:'';
    return `<article class="vg-route-row"><div class="ag-row"><b>${esc(x.shot)}　<span data-kind="${esc(state)}">${esc(label(x.route))}</span></b><small>${esc(x.reason)}</small></div>
    ${x.message?`<p class="vg-route-msg">${esc(x.message)}${x.attachments?' · 视频输入 '+x.attachments.length+' 张静帧':''}${x.imagePass?.length?' · 重绘 '+x.imagePass.length+' 张':''}</p>`:''}${trace}</article>`
 }).join('');
 const summary=`复用 ${n('reuse')}　Blender ${n('blender')+n('local')}　${isMock?'直接 Mock':'直接 API'} ${n('api')}　暂留 ${n('hold')}`;
 const caption=preview?(rows.length?'逐镜建议':'新分镜创建后逐镜判断'):'逐镜制作结果';
 return `<section class="vg-router"><div class="ag-row"><strong>${caption}</strong>${preview?b('调整路线','permit','','inline'):guideButton('hybrid')}</div>
 ${rows.length?`<div class="vg-tally">${summary}</div>`:''}
 ${preview?hint(esc(info.profile)+' · 最多 '+info.max+' 镜。'+(isMock?'Blender 真实运行，API 只做本机模拟。':'模型可调整自动项，按指定服务次数与预算执行。无视频授权不提交。')+(info.redraw?' 开启重绘。':'')+' 保留已选和锁定。'):''}
 ${tiles?`<div class="vg-route-list">${tiles}</div>`:''}</section>`
}
function permitMenu(){
 const lim=(label,name,v,max)=>input(label,name,v,'number',`min="0" max="${max}" step="1" required`);
 const opts=Object.entries(mediaKinds).map(([k,name])=>{
  const a=permit.services.find(v=>v.kind===k)||{},list=mediaProfiles(k);
  if(!list.length)return `<p class="ag-check">${esc(name)}　未配置可用接口 · 手动接力</p>`;
  return `<div class="vg-service"><label>${esc(name)}<select name="service-${k}"><option value="">不授权</option>${list.map(x=>modelIds(x).map(v=>opt(JSON.stringify([x.id,v]),x.name+' · '+v,JSON.stringify([a.id,a.model]))).join('')).join('')}</select></label>${lim('最多次数',k+'Count',a.count||1,80)}${lim('单次估价上限（分）',k+'Price',a.price||0,100000000)}${k==='tts'?input('音色 ID','voice',a.voice||'alloy'):''}</div>`
 }).join('');
 const stops=['允许完成其余步骤','遇到错误立即停','首次样片后停止返工'];
 pop('制作授权 · 仅本次任务',form('ag-permit',`<div class="ag-flow ag-modal">
 ${hint('先制作候选，采纳后写入。镜头保护始终有效。收费服务默认关闭，用量以供应商账单为准。')}
 ${routeOptions(lim)}
 ${check('缺片时允许本机绘制分镜预演（仅示意）','illustrate',permit.illustrate)}
 <div class="ag-config">${lim('自动返工上限','repairs',permit.repairs,5)}<label>停止条件<select name="stop">${stops.map(k=>opt(k,k,permit.stop)).join('')}</select></label></div>
 ${ids.length?details('本次额外锁定 · '+permit.locks.length+' 镜',ids.map(k=>check(k,'lock'+k,permit.locks.includes(k))).join('')):''}
 <strong>媒体外发与费用　${guideButton('reelcloud')}</strong>
 ${source==='mock'?hint('本机模拟禁用所有媒体外发。实际调用需先选择已配置的文本模型。'):`<div class="ag-config">${lim('媒体总次数','limit',permit.limit,80)}${lim('媒体总预算（分）','budget',permit.budget,100000000)}</div>${hint('逐项选择服务和型号，填写保守估价。未填或超预算不能提交。文字模型按运行设置单独限制 Token，无法预知实际金额。')}${opts}`}
 ${submit('保存并返回任务')}</div>`),true)
}
menus['ag-permit']=permitMenu;
forms['ag-permit']=(f,v)=>{
 const selected=[];
 for(const k in mediaKinds){
  if(!v['service-'+k])continue;
  const [id,model]=JSON.parse(v['service-'+k]),price=+v[k+'Price'],count=+v[k+'Count'];
  if(!price||!count||!+v.limit||price>+v.budget)throw Error('请核对次数与估价，单次估价须在总预算内。');
  selected.push({kind:k,id,model,price,count,voice:v.voice||'alloy'})
 }
 const routes=Object.fromEntries(ids.filter(id=>v['route-'+id]&&v['route-'+id]!=='auto').map(id=>[id,v['route-'+id]]));
 permit={hybrid:!!v.hybrid,blender:!!v.blender,maxBlender:+v.maxBlender,redraw:!!v.redraw,routes,illustrate:!!v.illustrate,budget:+v.budget||0,limit:+v.limit||0,repairs:+v.repairs,locks:ids.filter(k=>v['lock'+k]),services:selected,stop:v.stop};
 popup.close();refresh()
};
function permitLine(){
 return `<div class="vg-auth"><div class="ag-line">${b('制作授权','permit')}<small>${permit.hybrid?'逐镜判断 · Blender ≤ '+(permit.blender?permit.maxBlender:0)+' 镜 · ':''}${permit.illustrate?'允许预演':'仅用选片'} · 返工 ≤ ${permit.repairs} 次 · ${permit.services.length?permit.services.length+' 项媒体服务':'不外发媒体'}</small></div>
 <div id="vg-area">${areaLine()}</div></div>`
}
function areaLine(){
 const scope=[head!==null?'跟随 '+clockAt(head):'',region.length?'镜内 '+spanText(region):'',rect.length?'已圈选画面':''].filter(Boolean);
 return scope.length?`<small>${scope.join(' · ')}</small> ${b('清除定位','clearpoint','','inline')}`:''
}
function preflight(x){
 const a=x.production;if(!a)return '';
 const t=a.limits;
 return `<section class="vg-info"><strong>${a.readOnly?'只讨论 · 禁止制作':({make:'制作候选 · 采纳前保留原件',pair:'仅本地节奏 A/B · 原声与时长不变',choose:'仅替换选区画面 · 原声复用',pass:'导出镜头卡'})[a.action]}</strong>
 ${a.conflict?`<p class="ag-alert">${esc(a.conflict)}</p>`:''}
 ${a.target?hint(a.target+'　镜内 '+spanText(a.zone)+(a.rect?.length?' · 已圈选':'')):''}
 ${a.maskTarget?hint('仅允许在 '+a.maskTarget+' 已绑定的首帧或尾帧上使用圈选矩形，画面构图需一致。'):''}${a.readOnly?'':hint((a.locks.length?'额外锁定 '+a.locks.join('、')+' · ':'')+t.stop+' · 返工 ≤ '+t.repairs+' 次 · '+(t.illustrate?'允许本机预演':'不补示意片'))}
 ${a.services.length?`<p class="notice">授权发送相关媒体、文字和工具结果。媒体最多 ${t.limit} 次，估价总额 ≤ ¥${(t.budget/100).toFixed(2)}，实际账单未知。文字费用另计。</p>${a.services.map(y=>`<p>${esc(mediaKinds[y.kind]+' · '+y.name+' / '+y.model+' · '+y.dest)} · 最多 ${y.count} 次 × ¥${(y.price/100).toFixed(2)}</p>`).join('')}`:hint('本次没有授权额外媒体服务。')}
 ${routeBoard(a.routing,true)}
 ${details('可调用工具 · '+x.registry.length,x.registry.map(k=>`<p class="ag-check"><b>${esc(k.label)}</b>　${esc([k.target,k.effect,k.result,k.cost,k.undo,k.failure].join(' · '))}</p>`).join(''))}</section>`
}
function receipts(r){
 if(!r.ops)return '';
 const rows=r.ops.map(x=>`<article class="ag-check"><b>${esc(x.label+' · '+({ok:'完成',running:'执行中',partial:'部分完成',failed:'未完成',unknown:'结果未知',waiting:'待查询',reused:'复用'})[x.state])}</b> <small>${esc(x.id)}</small>${x.result?`<pre>${esc(x.result)}</pre>`:''}</article>`).join('');
 return (busy()?`<div class="vg-info">${esc(r.events.at(-1)?.info.slice(0,110)||'正在读取现场…')}</div>`:'')+
 details('制作回执 · '+r.ops.length,`<div id="vg-receipts">${hint('任务 '+r.id+' · 媒体提交 '+r.permit.used+' 次 · 预留 '+r.permit.reserved+' 分 · 实际账单需向服务商核对')}${rows}</div>`)
}
menus['ag-note']=()=>pop('追加导演意见',form('ag-note',area('下一次模型请求带上补充意见','note','',3)+hint('补充意见不能扩大权限，已发出的请求不撤销。')+submit('送入当前任务')));
forms['ag-note']=async(f,v)=>{await call('guidance',{run:state.last.id,note:v.note});popup.close();toast('意见已登记')};
menus['ag-hand']=async()=>{
 if(busy()){await call('pause',{run:state.last.id});toast('已请求暂停。手动改稿后旧任务将失效。')}
 await openProject(project,P().shots.length?'shots':'brief',focusShot||W.shot)
};

const desk=()=>state.desk||{};
const nowFilm=()=>desk().film;
const clips=()=>{const w=desk(),a=w.ab;return {film:w.film.video,...(a?{ref:a.reference,A:a.choices.A.clip,B:a.choices.B.clip}:{})}};
const vgOffset=()=>version==='film'?0:desk().ab?.left||0;
const vgShot=ms=>nowFilm()?.timeline.find(k=>ms>=k.start&&ms<k.end)||nowFilm()?.timeline.at(-1);
function workPanel(){
 const w=desk(),f=w.film,a=w.ab,q=f?.qc;
 if(w.pid&&w.pid!==project)return '';
 const stale=!!w.run&&(w.applied||w.rev)!==P().rev;
 const decisions=`<div class="ag-line">${w.pending&&!stale?b('采纳到项目','decide','adopt','primary'):''}${w.pending||a&&!w.choice?b('放弃候选','decide','discard'):''}${w.applied&&!stale&&(!a||w.choice)?b('撤回采纳','undo-cut'):''}${btn('版本与分支','versions')}${b('手动接手','hand')}${guideButton('reelback')}</div>`;
 const ideas=w.ideas?.length?`<div class="vg-duo">${w.ideas.map((x,j)=>`<article class="vg-info"><strong>0${j+1}　${esc(x.title)}</strong><p>${esc(x.opening)}</p><p>${esc(x.mood)} · ${esc(x.beats)}</p><p>结尾　${esc(x.ending)}</p>${hint(x.reuse+' · '+x.cost)}${!w.pending?b('采用方案'+(j+1),'idea',String(j+1)):''}</article>`).join('')}</div>`:'';
 const note=w.decision?hint('上次决定 · '+w.decision):'';
 const flags=(w.pending||f||w.cards)?`<div class="ag-row"><strong>${esc(w.title||P().title)}</strong><div class="ag-line"><span class="ag-tag">${w.pending?'待采纳':w.choice?'已采用 '+w.choice+' 画面':a?'局部对比':w.applied?'已采纳 r'+w.applied:'制作记录'}</span>${guideButton('reelcut')}</div></div>${stale?'<p class="ag-alert">项目已经改动。以下文件保留为历史参考，请按最新选片重新制作。</p>':''}`:'';
 let screen='';
 if(f){
  if(viewKey!==w.run){viewKey=w.run;version=a&&!w.choice?'ref':'film';reelAt=a?Math.max(0,a.start-650):0;looping=false}
  if(!clips()[version])version='film';
  const pairButtons=a?`<div class="ag-line vg-tabs">${Object.entries({film:'全片',ref:'原版',A:'A 版',B:'B 版'}).map(([k,v])=>b(v,'switch',k,k===version?'selected':'')).join('')}</div>`:'';
  const issue=x=>`<div class="ag-check">${b(x.shot+' · '+clockAt(x.start),'seek',String(x.start),'inline')} ${esc([x.version,x.source,x.severity,x.confidence].filter(Boolean).join(' · '))}<p>${esc(x.problem)}　${esc(x.fix)}</p></div>`;
  const diff=f.repair;
  screen=`<div class="vg-screen"><div class="vg-monitor"><video id="vg-video" playsinline controls preload="auto" src="${file(clips()[version])}"></video></div>
   <div class="vg-side">${pairButtons}
   <div class="ag-row"><strong id="vg-live">${clockAt(reelAt)}</strong><small>${clockAt(q.video.duration_ms)}　${q.video.width} × ${q.video.height}</small></div>
   ${a?`<section class="vg-info"><strong>${esc(a.shot)}　${spanText([a.start,a.end])}</strong>
   <p>动作中点提前约 A ${a.choices.A.offset} ms / B ${a.choices.B.offset} ms。B 的速度变化较小。原音保留。</p>
   ${!stale&&!w.pending&&!w.choice?actions(b('只用 A 画面','pick-cut','A'),b('只用 B 画面','pick-cut','B','primary')):hint('A / B 为局部对比文件，完整结果请选「全片」。')}</section>`:hint('点击下方镜号定位。暂停后设置入点、出点，再说“改这里”。')}
   <div class="ag-line">${b('循环接缝','cycle')}${b('只听声音','listen')}${b('定位抽帧','still')}${b('定入点','point','in')}${b('定出点','point','out')}</div>
   <div class="ag-row"><small id="vg-scope">${esc(spanText(region)||'暂停后可定位')}</small>${b('改这里　↘','here','','primary')}</div>
   <div class="ag-line">${dl('下载 MP4',f.video)}${dl('字幕',f.srt)}${dl('可编辑工程',f.package,'Video-Gog-剪辑包.zip')}</div></div></div>
   <div class="vg-strip">${f.timeline.map(x=>`<button type="button" data-action="ag-seek" data-value="${x.start}" data-vg="${esc(x.id)}" style="flex-grow:${x.end-x.start}" title="${esc(x.title)}"><b>${esc(x.id)}</b><small>${clockAt(x.start).slice(0,5)}</small></button>`).join('')}</div>
   ${decisions}
   ${details('审片实测 · '+q.frames+' 帧 · '+q.subtitleCount+' 条字幕 · '+q.issues.length+' 项复核',hint(q.review)+hint('音频 '+q.audio.audioMs+' ms · 峰值 '+(q.audio.peak??'未测')+' dBFS · 黑帧 '+q.blackFrames+' · 复用 '+f.reused.length+' 镜 · 处理 '+(f.rendered.join('、')||'仅合片'))+dl('实测报告',f.report)+(diff?`<p>复测 · 解决 ${diff.resolved.length} 项，遗留 ${diff.remaining.length} 项，新增 ${diff.added.length} 项。${diff.kept?'已保留修复':'保留原版'}</p>${actions(dl('修复前',diff.beforeVideo),dl('前报告',diff.before),dl('修复后',diff.afterVideo),dl('后报告',diff.after))}`:'')+q.issues.map(issue).join(''))}`
 }
 const media=(state.mediaJobs||[]).length?details('媒体任务与费用 · '+state.mediaJobs.length,state.mediaJobs.slice().reverse().map(x=>`<p class="ag-check">${esc([x.shot,mediaKinds[x.kind],x.status,x.provider,x.remote||x.id,'预留 '+x.estimated+' 分',x.billed==null?'账单待核对':'实付 '+x.billed+' 分'].join(' · '))}　${b('核对','settle',x.id,'inline')}</p>`).join('')):'';
 const frames=(w.frames||[]).map(x=>`<figure><img style="max-width:100%" alt="相邻三帧" src="${file(x.image)}"><figcaption>${esc(x.shot+' · '+x.version+'　'+x.sourceMs.map(clockAt).join(' / ')+'　'+x.source)}</figcaption></figure>`).join('');
 const diffList=w.pending&&w.diff?details('候选影响 · '+w.diff.changes.length+' 项',hint('时间线 '+clockAt(w.diff.before)+' → '+clockAt(w.diff.after))+w.diff.changes.map(text=>`<p>${esc(text)}</p>`).join('')):'';
 const more=(w.opinions||[]).map(x=>`<p class="ag-check">${esc([x.shot,x.source,x.coverage,x.problem].join(' · '))}</p>`).join('');
 if(!media&&!more&&!frames&&!flags&&!ideas&&!note&&!w.routing)return '';
 return `<section class="ag-box ag-flow vg-desk">${flags}${screen||((w.pending||w.cards)?decisions:'')}${diffList}${routeBoard(w.routing)}${frames?details('按时间码抽帧',frames):''}${w.cards?dl('下载镜头卡',w.cards):''}${more?details('模型给出的审片意见',more):''}${media}${ideas&&(f||w.pending)?details('回看两个思路',ideas):ideas}${note}</section>`
}
function updateScope(){
 if($('#vg-area'))$('#vg-area').innerHTML=areaLine();
 if($('#vg-scope'))$('#vg-scope').textContent=region.length?'镜内 '+spanText(region):head===null?'暂停后可定位':'已定位 '+clockAt(head)
}
function follow(){
 const v=$('#vg-video');if(!v)return;
 reelAt=Math.round(v.currentTime*1000)+vgOffset();
 const s=vgShot(reelAt);$('#vg-live').textContent=(s?.id||'')+'　'+clockAt(reelAt);
 for(const n of $$('.vg-strip button'))n.classList.toggle('active',n.dataset.vg===s?.id);
 const a=desk().ab;
 if(looping&&version==='film'&&a&&reelAt>=a.right&&!v.paused)v.currentTime=a.left/1000
}
function wireViewer(){
 const v=$('#vg-video');if(!v)return;
 const pos=Math.max(0,(reelAt-vgOffset())/1000);
 const ready=()=>{v.currentTime=Math.min(pos,v.duration||pos);follow()};
 if(v.readyState)ready();else v.onloadedmetadata=ready;
 v.ontimeupdate=follow;v.onseeked=follow;v.onpause=()=>{if(v.isConnected){follow();head=Math.max(0,Math.min(reelAt,nowFilm().qc.video.duration_ms-1));updateScope()}};
 v.loop=looping&&version!=='film'
}
hooks.push(()=>{if(here()&&$('#vg-video'))wireViewer()});
menus['ag-switch']=k=>{
 const v=$('#vg-video'),a=desk().ab,at=Math.round(v.currentTime*1000)+vgOffset(),play=!v.paused;
 version=k;reelAt=k==='film'||at>=a.left&&at<a.right?at:a.start;
 v.onpause=null;v.src=file(clips()[k]);wireViewer();
 for(const n of $$('.vg-tabs button'))n.classList.toggle('selected',n.dataset.value===k);
 if(play)v.play().catch(()=>{})
};
menus['ag-seek']=k=>{
 const v=$('#vg-video');if(!v)return;
 v.pause();if(version!=='film')menus['ag-switch']('film');
 reelAt=+k;v.currentTime=reelAt/1000;head=reelAt;region=[];focusShot=vgShot(head).id;updateScope()
};
menus['ag-cycle']=(_,n)=>{
 looping=!looping;n.classList.toggle('selected',looping);
 const v=$('#vg-video'),a=desk().ab;
 v.loop=looping&&(!a||version!=='film');
 if(looping){if(a&&version==='film')v.currentTime=a.left/1000;else v.currentTime=0;v.play().catch(()=>{})}
};
menus['ag-listen']=(_,n)=>{n.classList.toggle('selected',$('#vg-video').classList.toggle('audio-only'))};
menus['ag-clearpoint']=()=>{head=null;region=[];focusShot='';rect=[];updateScope()};
menus['ag-still']=()=>{
 const v=$('#vg-video');v.pause();follow();if(!v.videoWidth)throw Error('请等播放器载入画面。');
 const cv=document.createElement('canvas');cv.width=v.videoWidth;cv.height=v.videoHeight;cv.getContext('2d').drawImage(v,0,0);
 const name=vgShot(reelAt).id+'-'+version+'-'+reelAt+'ms';
 pop('当前画面 · '+vgShot(reelAt).id+'　'+clockAt(reelAt),`<div style="text-align:center"><img alt="本机抽帧" style="max-width:100%;max-height:64vh" src="${cv.toDataURL()}"><p><a class="btn" download="${esc(name)}.png" href="${cv.toDataURL()}">保存 PNG</a></p></div>`)
};
menus['ag-point']=k=>{
 const v=$('#vg-video');v.pause();follow();const s=vgShot(reelAt);
 if(region.length&&focusShot!==s.id)throw Error('入点和出点需在同一镜，先清除定位。');
 focusShot=s.id;const at=Math.round(reelAt-s.start),z=region.slice();if(!z.length)z.push(0,s.end-s.start);z[k==='in'?0:1]=at;
 if(z[0]>=z[1])throw Error('出点需要晚于入点。');
 region=z;head=Math.min(s.end-1,reelAt);updateScope()
};
menus['ag-here']=async()=>{
 const v=$('#vg-video');v.pause();follow();const s=vgShot(reelAt);
 if(desk().pending)throw Error('先采纳这份候选，再对其中的镜头做局部修改。');
 if(!P().shots.find(x=>x.id===s.id&&x.selected===s.version)||(desk().applied||desk().rev)!==P().rev)throw Error('项目版本已变，请重新合片。');
 if(region.length&&focusShot!==s.id)throw Error('播放位置和框选镜号不一致，先清除定位。');
 head=Math.min(s.end-1,reelAt);focusShot=s.id;
 if(!ids.includes(s.id))ids=[s.id];
 await setGoal('改这里。只调整 '+s.id+' 的局部节奏，原声、对白和总时长不变，先用本地剪辑试两版。')
};
menus['ag-pick-cut']=async k=>{
 if(!ids.includes(desk().ab.shot))ids=[desk().ab.shot];
 await setGoal('只用 '+k+' 的画面，声音保留原版，复核时长和衔接。');await menus['ag-preview']()
};
menus['ag-decide']=op=>pop(op==='adopt'?'采纳制作候选':'放弃制作候选',form('ag-decide',`<input type="hidden" name="op" value="${op}">${hint(op==='adopt'?'校验项目修订和素材后写入。可以在版本管理里撤销或另存分支。':'不改原项目。已经提交的远端任务和费用不会撤销。')}${area('决定理由（可选）','reason','',2)}${submit(op==='adopt'?'确认采纳':'确认放弃')}`));
forms['ag-decide']=async(f,v)=>{
 state=await call(v.op,{run:desk().run,confirm:true,reason:v.reason});
 popup.close();loadProject(await request('/api/p/'+project));
 if(v.op==='adopt'){ids=P().shots.slice(0,40).map(x=>x.id);allow=false;vision=false;makeMode()}
 head=null;region=[];rect=[];saves();await loadLane();refresh();toast(v.op==='adopt'?'已写入，原件和版本保留':'已放弃候选')
};
menus['ag-settle']=id=>{
 const x=state.mediaJobs.find(t=>t.id===id),open=['unknown','waiting'].includes(x.status),add=x.status==='unknown'&&x.kind==='video'&&!x.remote;
 pop('手动核对媒体回执',form('ag-settle',hint(x.provider+' · '+x.shot+' · '+(x.remote||id))+
  hint('请先在服务商查看原任务和实际账单。核对仅更新本地记录，不会发起查询或重新提交。')+
  `<input type="hidden" name="receipt" value="${esc(id)}"><select name="action"><option value="bill">登记实付金额</option>${open?'<option value="failed">已向服务商核实未成功</option>':''}${add?'<option value="remote">补录原任务编号，留待续查</option>':''}</select>`+
  (add?input('原视频任务编号','remote',''):'')+input('实付金额（分），未知可留空','bill',x.billed??'','number','min="0" step="1"')+submit('确认核对')))
};
forms['ag-settle']=async(f,v)=>{
 if(v.action==='failed'&&!confirm('仅在核实远端没有成功结果后确认，之后将允许重新授权提交。'))return;
 state=await call('settle',{...v,confirm:true});popup.close();refresh();toast('媒体回执已更新')
};
menus['ag-undo-cut']=async()=>{
 if((desk().applied||0)!==P().rev)throw Error('版本已变化，请打开版本管理。');
 const r=await historyRequest('undo');loadProject(r);state=await call('read');refresh();toast('已撤销项目写入，回执保留')
};

views.agent=()=>{
 const start=`<div class="ag-page" id="ag-root">${title()}`;
 if(!state||!project)return start+`<section class="ag-hero"><small>VIDEO GOG　/　06</small><h2>从一段故事到可播放的样片</h2><p>选择已有项目，或用新项目试跑。默认本机模拟，不需要密钥。</p>${b('＋ 新建项目','create','','primary')}<div class="ag-line">${W.projects.slice(0,4).map(p=>b(esc(p.title),'open',p.id)).join('')}</div></section></div>`;
 const valid=ids.filter(k=>P().shots.some(s=>s.id===k));
 if(!valid.length&&S()?.id)valid.push(S().id);
 if(valid.join()!==ids.join()){ids=valid;saves()}
 const old=sameLane()?state.latest.filter(t=>t.run!==state.last?.id):[];
 return start+`<div class="ag-grid"><div class="ag-flow ag-left">
 <div class="ag-row ag-session"><div class="ag-line">${picks('session',state.sessions,state.session,'会话')}${b('＋ 新会话','session','','inline')}</div><small>${esc(P().title)} · ${state.seq} 次任务</small></div>
 ${state.busy&&!busy()?`<p class="ag-alert">当前项目有任务运行中。${b('查看进度','active')}</p>`:''}
 ${!busy()?workPanel()+composer():''}
 <div id="ag-task">${task()}</div>
 ${old.length?details('近期上下文 · '+old.length+' 轮',old.map(t=>`<article class="ag-recent"><strong>${esc(t.q)}</strong><p>${esc(t.a)}</p></article>`).join('')):''}
 </div>${side()}</div></div>`
};
let ticketNo=0;
async function estimate(){
 if(!here()||busy()||!state||state.busy)return;
 const id=++ticketNo,k=current();
 try{
  const m=await call('estimate',params());
  if(here()&&k===current()&&!busy()&&id===ticketNo)$('#ag-meter').innerHTML=meter(m.meter)
 }catch(e){if(here()&&k===current()&&id===ticketNo&&!busy())$('#ag-meter').innerHTML=hint(e.message)}
}
function refresh(){const y=scrollY;render();window.scrollTo(0,y)}
async function poll(){
 clearTimeout(timer);if(!here()||!state)return;
 const k=current();
 try{
  const data=await call('read');
  if(k!==current()||!here())return;
  if(W.busy||popup.open||$('#notebook').open){timer=setTimeout(poll,450);return}
  if(data.busy===state.session){
   state=data;$('#ag-compressed').textContent=data.total;$('#ag-meter').innerHTML=meter(data.last.meter);$('#ag-task').innerHTML=task();
   const box=$('#ag-quota');box.hidden=false;box.innerHTML=quota(data.last);
   timer=setTimeout(poll,440)
  }else{
   if(P().rev!==data.rev){const q=await request('/api/p/'+project);if(!here()||k!==current())return;loadProject(q)}
   state=data;seq++;checkpoint='';refresh()
  }
 }catch(e){if(k===current()&&here()){toast('读取进度失败，将继续查询，不会重发。',true);timer=setTimeout(poll,3000)}}
}
hooks.push(()=>{
 clearTimeout(timer);clearTimeout(delay);ticketNo++;
 if(W.page!=='agent')return;
 const query=new URLSearchParams({agent:'1'});
 if(project){query.set('project',project);query.set('session',state.session)}
 history.replaceState(null,'','/?'+query);
 if(state){if(busy())timer=setTimeout(poll,180);else if(!state.busy)delay=setTimeout(estimate,80);else $('#ag-meter').innerHTML=hint('同项目的另一会话正在运行。可切换至该会话查看上下文占用。')}
});
document.addEventListener('agent-resume',()=>{if(here()&&busy())poll()});
main.addEventListener('input',e=>{
 if(!here()||e.target.id!=='ag-input')return;
 question=e.target.value;saves();clearTimeout(delay);ticketNo++;delay=setTimeout(estimate,280)
});
main.addEventListener('change',e=>{
 if(!here())return;
 const t=e.target,k=t.value;
 if(t.id==='ag-project'){if(W.busy){t.value=project;return}return safe(()=>enter(k))}
 if(t.id==='ag-session'){if(W.busy){t.value=state.session;return}return safe(()=>enter(project,k))}
 if(t.id==='ag-mode'){pref.mode=k;if(k==='studio')makeMode();refresh()}
 if(t.id==='ag-source'||t.id==='ag-model'){
  if(t.id==='ag-source'){source=k;model=''}else model=k;
  resetCfg();permit=defaultsForCut();checkpoint='';refresh()
 }
});
menus['ag-active']=()=>enter(project,state.busy);
menus['ag-example']=k=>{
 const v={fill:'检查镜头衔接，补齐机位、声音和两类提示词的空白项，再复核。',check:'只检查人物、道具连续性和动作节奏，不要修改。',camera:'运镜改为中景缓慢推近，在人物抬头时停住。',split:'请把剧本按情节顺序拆成分镜，写明动作、机位和声音。',last:'延续上一轮的讨论，复核还没有解决的问题。'};
 if(question.trim()&&question!==v[k]&&!confirm('将输入框替换为示例？'))return;
 question=v[k];const field=$('#ag-input');field.value=question;field.focus();saves();estimate()
};
menus['ag-config']=()=>pop('运行与上下文设置',form('ag-config',
 hint('设置按服务和模型保存到此浏览器。窗口是配置值，请按服务商支持的实际容量填写。默认 100,000 个输入 Token 触发压缩，小窗口提前触发。最大输出包含模型推理消耗，程序只预留一次。')+
 `<div class="ag-config">${Object.entries(names).map(([k,title])=>input(title,k,pref[k],'number',`min="${bounds[k][0]}" max="${bounds[k][1]}" step="1" required`)).join('')}
 <label>推理强度${picks('effort',effort,pref.effort,'推理强度')}</label>
 <label>工具协议${picks('format',{native:'原生工具调用',json:'结构化 JSON'},pref.format,'工具协议')}</label></div>
 ${source==='mock'?'':check('此模型支持图片输入（每次仍需在镜头范围内单独允许）','images',pref.images==='supported')}`+
 hint('默认不传强度。请按模型支持的档位选择。每次模型回复计一轮，工具逐项计数。累计预算含输入与输出，窗口还会留出安全余量。模拟不运行模型。')+
 actions(submit('保存设置'),b('恢复默认','defaults'))),true);
menus['ag-defaults']=()=>{for(const k in names)$('#ag-config [name='+k+']').value=defaults[k];$('#ag-format').value='native';$('#ag-effort').value='default'};
forms['ag-config']=async(f,v)=>{
 const next={...pref,capacity:'confirmed',images:v.images?'supported':'off',effort:$('#ag-effort').value,format:$('#ag-format').value};
 if(!v.images)vision=false;
 for(const k in names)next[k]=+v[k];
 if(next.window-next.output-Math.max(256,Math.min(8192,Math.ceil(next.window*.02)))<1024)throw Error('窗口太小，请减少预留输出。');
 local(profile(),{...next,mode:'review'});pref=next;popup.close();refresh()
};
menus['ag-scope']=()=>{
 const list=P().shots.map(s=>`<label class="ag-mark"><input type="checkbox" name="shotPick" value="${esc(s.id)}" ${ids.includes(s.id)?'checked':''}>${esc(s.id+' · '+s.title)}${s.locked||s.approved?' · 只读':''}</label>`).join('');
 pop('授权资料和镜头',form('ag-scope',
 hint('项目目标、设定、决定与固定记忆随请求提供。历史和摘要只自动带入同一会话、相同镜头组合与相同资料范围的记录。一次最多 40 镜。')+
 (list?actions(b('当前镜头','choose','one'),b('相邻三镜','choose','three'),b('本集前 40 镜','choose','episode'),b('清空选择','choose','none'))+`<div class="ag-scope">${list}</div>`:'')+
 check('带上完整剧本', 'script',script)+check('带上旧版导演对这些镜头的近期讨论','legacy',legacy)+check('允许提议追加分镜，逐项确认','allow',allow)+
 (source==='mock'?hint('本机可制作示意样片和实测媒体。模型审片需另选支持对应媒体的服务。'):pref.images!=='supported'?hint('若模型支持附图，请先在「运行设置」中开启图片输入。'):check('附选片的首中尾缩略帧或已有首尾图（最多 3 镜）','vision',vision))+
 submit('使用所选范围')),true)
};
menus['ag-choose']=k=>{
 const a=P().shots.filter(s=>s.episode===S()?.episode),i=a.findIndex(s=>s.id===S()?.id);
 const j=Math.max(0,Math.min(i-1,a.length-3));
 const arr=k==='one'?[S()]:k==='three'?a.slice(j,j+3):k==='episode'?a.slice(0,40):[];
 for(const c of $$('#ag-scope [name=shotPick]'))c.checked=arr.some(s=>s.id===c.value)
};
forms['ag-scope']=async(f,v)=>{
 const keys=new FormData(f).getAll('shotPick');
 if(P().shots.length&&(!keys.length||keys.length>40))throw Error('请选择 1 到 40 个镜头。');
 if(v.vision&&(!keys.length||keys.length>3))throw Error('附静帧时请选择 1 到 3 个镜头。');
 ids=keys;allow=!!v.allow;vision=!!v.vision;script=!!v.script;legacy=!!v.legacy;checkpoint='';saves();popup.close();await loadLane();refresh()
};
menus['ag-preview']=async()=>{
 if(!question.trim())throw Error('请填写任务。');
 if(busy())return;
 clearTimeout(delay);ticketNo++;
 let result;
 try{result=await call('preview',params())}
 catch(err){delay=setTimeout(estimate,300);throw err}
 $('#ag-meter').innerHTML=meter(result.meter);
 const v=result.opt;
 preview={result,ctx:current(),body:JSON.stringify(params())};
 pop(result.mock?'核对本机模拟':'核对外发与预算',`<div class="ag-flow ag-modal">
 <div class="ag-row"><strong>${esc(result.protocol+' · '+result.model)}</strong><span>${esc(modes[v.mode])}</span></div>
 ${result.mock?hint('仅使用本机规则模拟，不调用模型，没有模型费用。'):`<p class="notice">将向 ${esc(result.dest)} 发送以下资料及后续工具结果。授权本次任务内最多 ${v.rounds} 次模型请求，可能多次计费。媒体服务以本页逐项授权为准，不会发布作品。</p>`}
 <p>项目 ${esc(P().title)} · r${result.rev}　${esc(result.ids.join('、')||'无分镜')}${result.allowNew?' · 可提议追加分镜':''}</p>
 ${preflight(result)}
 <p>本次附带同范围历史 ${result.meter.rounds} 轮${result.summary?'及当前摘要':''}。${result.mock?'':'切换服务或模型后请重新核对下方完整输入。'}</p>
 <p>最多 ${v.rounds} 轮 · ${v.tools} 次工具 · ${n(v.budget)} T · ${v.seconds} 秒　${result.mock?'规则演练':esc(effort[v.effort])}</p>
 <p>${esc(question)}</p>${v.mode==='auto'?'<p class="notice">已选择有限自动。仅在全为空白机位、声音和提示词时直接写入，其他修改等你采纳。</p>':''}
 <div class="ag-frame-list">${result.frames.map(a=>`<figure><img src="${esc(a.url)}"><figcaption>${esc(a.label)}</figcaption></figure>`).join('')}</div>
 ${meter(result.meter)}
 ${details('完整输入 · '+result.messages.length+' 条',result.messages.map(m=>`<strong>${esc(m.role)}</strong><pre>${esc(m.content)}</pre>`).join(''))}
 ${details('工具范围与参数',`<pre>${esc(JSON.stringify(result.tools,null,2))}</pre>`)}
 ${actions(b(result.mock?'开始本机模拟':'授权本次任务并发送','start','','primary'),btn('返回修改','close'))}</div>`,true)
};
menus['ag-start']=async()=>{
 const a=preview;
 if(!a||a.ctx!==current()||a.body!==JSON.stringify(params()))throw Error('输入或范围有变化，请重新预览。');
 clearTimeout(delay);ticketNo++;preview=null;
 try{await call('start',{confirm:true,token:a.result.token,route:method()})}
 catch(e){popup.close();throw Error(e.message+' 请刷新核对进度，未重发。')}
 popup.close();question='';checkpoint='';permit=defaultsForCut();rect=[];head=null;region=[];saves();
 state=await call('read');refresh()
};
menus['ag-control']=async op=>{await call(op,{run:state.last.id});clearTimeout(timer);timer=setTimeout(poll,30)};
menus['ag-retry']=async()=>{
 const r=state.last;
 if(question&&question!==r.question&&!confirm('用上次目标替换当前输入？'))return;
 if(r.vision&&!vision)throw Error('上次任务含图片，请重新核对模型和附图授权后再恢复。');
 if(r.ids.some(k=>!P().shots.some(s=>s.id===k)))throw Error('上次任务的镜头已变化，请新建任务。');
 if(r.studio){makeMode();allow=!!r.allowNew;if(r.hybrid){permit={...permit,hybrid:true,blender:r.hybrid.max>0,maxBlender:r.hybrid.max,routes:r.hybrid.pins||{},redraw:r.hybrid.redraw}}if(r.permit?.services?.length&&(!permit.services.length||source==='mock')){question=r.question;refresh();throw Error('请先选择模型并重新设置媒体授权，再点带进度重新预览。')}}
 ids=r.ids;script=!!r.script;legacy=!!r.legacy;vision=!!r.vision;checkpoint=r.id;question=r.question;saves();await loadLane();refresh();await menus['ag-preview']()
};

menus['ag-memory']=async()=>{await loadLane();pop('项目记忆与会话摘要',form('ag-memory',
 hint('当前范围 · '+(ids.join('、')||'项目')+(script?' · 剧本':'')+(legacy?' · 旧讨论':'')+(vision?' · 静帧':''))+ 
 area('项目固定记忆 · 所有会话共享','pins',state.pins,5)+
 area('本会话摘要 · 可修正或清空','summary',state.summary,7)+
 hint('固定记忆不参与自动压缩。清空摘要只移除摘要内容，历史原文仍可查阅。'+(state.cut?'已归档至第 '+state.cut+' 次任务。':''))+
 actions(b('将摘要加入固定记忆','pin'),state.cut?b('从原文重建摘要','rebuild'):'')+
 state.events.map(x=>hint('第 '+x.index+' 次 · '+x.kind+' · '+n(x.before)+' → '+n(x.after)+' T')).join('')+
 submit('保存记忆')),true)};
menus['ag-rebuild']=async()=>{
 const area=$('#ag-memory [name=summary]');
 if(area.value.trim()&&!confirm('将用最近 80 次已归档任务中的完整对话重建本地摘要。保存后生效。'))return;
 const x=await call('rebuild');area.value=x.summary;area.focus()
};
menus['ag-pin']=()=>{
 const p=$('#ag-memory [name=pins]'),s=$('#ag-memory [name=summary]').value.trim();
 if(!s)throw Error('摘要为空。');
 if(p.value.includes(s))throw Error('摘要已在固定记忆内。');
 const v=[p.value.trim(),s].filter(Boolean).join('\n');
 if(v.length>16000)throw Error('固定记忆最多 16,000 字，请先精简。');
 p.value=v;p.focus()
};
forms['ag-memory']=async(f,v)=>{state=await call('memory',v);popup.close();refresh()};
menus['ag-compress']=async()=>{
 await loadLane();if(!state.latest.length)throw Error('当前范围没有待压缩的完整对话。');
 state=await call('compact',params());refresh();toast('压缩已完成。原文可在「查阅原文」中找回。')
};
const newFields={title:'标题',action:'画面动作',camera:'机位',sound:'声音',length_ms:'时长（毫秒）'};
function newShotEdit(i,v){
 return `<div class="ag-config">${Object.entries(newFields).map(([k,name])=>k==='length_ms'?input(name,'s'+i+k,v[k],'number','min="100" max="3600000" step="1"'):area(name,'s'+i+k,v[k],2)).join('')}</div>`
}
function selectedChanges(f){
 const data=new FormData(f);
 const items=data.getAll('pick').map(k=>{
  const e=state.last.edits[+k];
  const value=e.field==='new'?Object.fromEntries(Object.keys(newFields).map(n=>[n,n==='length_ms'?Number(data.get('s'+k+n)):data.get('s'+k+n)])):data.get('v'+k);
  return {i:+k,value}
 });
 if(!items.length)throw Error('至少勾选一项。');
 return items
}
function clearReview(){
 const box=$('#ag-review-result');if(box)box.replaceChildren()
}
popup.addEventListener('input',e=>{if(e.target.closest('#ag-apply'))clearReview()});
menus['ag-review']=async()=>{
 const f=$('#ag-apply'),items=selectedChanges(f),q=await call('review',{run:state.last.id,items});
 if(f.isConnected&&JSON.stringify(items)===JSON.stringify(selectedChanges(f))){
  const out=$('#ag-review-result');out.innerHTML=qaView(q);$('#ag-apply .ag-decision').scrollIntoView({block:'end'})
 }
};
menus['ag-diff']=()=>{
 const r=state.last,edit=r.state==='review'&&r.rev===P().rev&&!state.foreign;
 const list=r.edits.map((e,i)=>`<article class="ag-diff">
 <div class="ag-row"><label class="ag-mark">${edit?`<input type="checkbox" name="pick" value="${i}" checked>`:''}${esc(e.shot+' · '+e.label)}</label><small>${esc(e.reason)}</small></div>
 <p>原值　${esc(e.before||'空')}</p>${e.field==='new'?(edit?newShotEdit(i,e.value):`<pre>${esc(JSON.stringify(e.value,null,2))}</pre>`):edit?area('修改后','v'+i,e.value,2):`<pre>${esc(e.value)}</pre>`}</article>`).join('');
 pop(edit?'核对并选择修改':'草案记录',`<div class="ag-modal">${edit?form('ag-apply',hint('来自 r'+r.rev+' · '+(r.ids.join('、')||'新增分镜')+'。只采纳勾选项，未选项会放弃。')+actions(b('全选','pick','all'),b('全不选','pick','none'))+list+'<div id="ag-review-result" aria-live="polite"></div><div class="ag-decision">'+actions(b('复核所选修改','review'),submit('确认写入所选项'))+'</div>'):list}</div>`,true)
};
menus['ag-pick']=k=>{clearReview();$$('#ag-apply [name=pick]').forEach(c=>c.checked=k==='all')};
forms['ag-apply']=async(f,v)=>{
 const r=state.last,items=selectedChanges(f);
 assertCleanShots(r.ids);
 try{state=await call('apply',{run:r.id,items,confirm:true})}
 catch(e){
  const x=await call('read').catch(()=>null);
  if(x?.last?.receipt?.run!==r.id)throw e;
  state=x
 }
 popup.close();loadProject(await request('/api/p/'+project));refresh();toast(state.last.message)
};
menus['ag-dismiss']=async()=>{if(!confirm('放弃本次草案？原稿不变，仍可查看记录。'))return;state=await call('dismiss',{run:state.last.id});refresh()};
menus['ag-undo']=async()=>{
 if(state.last.resultRev!==P().rev||!confirm('撤销刚才采纳的这次导演修改？'))return;
 const result=await historyRequest('undo');loadProject(result);state=await call('read');refresh();toast('已撤销，项目记忆和执行记录保留。')
};
function download(name,data){
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),el=document.createElement('a');
 el.href=url;el.download=name;el.click();setTimeout(()=>URL.revokeObjectURL(url),5000)
}
menus['ag-archive']=async (value='')=>{
 const last=Number(value),search=last?historyPage?.search||'':'';
 await displayArchive(search,last)
};
async function displayArchive(search,last){
 const x=await call('archive',{search,...(last?{last}:{})});
 historyPage={last,search};
 pop('会话原文与执行记录',`<div class="ag-modal ag-flow">${form('ag-search',input('搜索本会话原文','search',search)+submit('搜索'))}
 ${x.items.map(a=>`<article class="ag-diff"><div class="ag-row"><strong>第 ${a.seq} 次 · ${esc(prettyDate(a.at))}</strong><div class="ag-line">${!busy()?b('引用到输入','quote',a.seq):''}${b('导出本次记录','download',a.seq)}</div></div><p>${esc(a.q)}</p><pre>${esc(a.a)}</pre></article>`).join('')||hint('这一页没有匹配记录。')}
 ${x.next?b('继续查看更早记录','archive',x.next):''}</div>`,true)
}
forms['ag-search']=(f,v)=>displayArchive(v.search,0);
menus['ag-quote']=async k=>{
 const r=(await call('source',{seq:Number(k)})).turn;
 const text=[question,'引用历史 #'+r.seq+'（仅作资料）',r.q,r.a].filter(Boolean).join('\n');
 if(text.length>50000)throw Error('引用后超过 50,000 字，可选择要引用的原文手动复制。');
 question=text;checkpoint='';saves();popup.close();refresh();$('#ag-input').focus()
};
menus['ag-download']=async k=>download('Video-Gog-'+project+'-'+state.session+'-'+k+'.json',await call('source',{seq:Number(k)}));
})();
