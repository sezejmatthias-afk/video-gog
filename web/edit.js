'use strict';
const watched=()=>$('#viewer');
let watchingId='',pendingBox=null,ab=null,abTimer,playListTimer;
const trim=(s,v)=>s.selected===v.id?[s.start_ms,s.end_ms]:v.trim||[0,v.duration_ms];
const timecode=t=>[Math.floor(t/3600000),Math.floor(t/60000)%60,Math.floor(t/1000)%60].map(x=>String(x).padStart(2,'0')).join(':')+'.'+String(Math.floor(t%1000)).padStart(3,'0');
const inUse=(s,n)=>s.selected===n.variant&&n.end>s.start_ms&&n.start<s.end_ms;
function variantInfo(v){
 const g=v.generation,meta=g?.snapshot;
 return `<div class="report"><div class="row"><strong>${v.id} · ${esc(g?.provider||'本地导入')}</strong>${inline((v.score||'未')+' 评分','rate',v.id)}</div>
 ${hint(v.name+' · '+v.width+'×'+v.height+' · '+v.fps+' fps')}
 ${meta?details('参数快照与来源',`<pre>${pretty(g)}</pre>${btn('还原为新草稿','restore-settings',v.id)}`):''}
 </div>`;
}
function reviewPanel(s,v){
 const job=W.jobs.find(j=>j.kind==='review'&&j.state==='completed'&&j.shot===s.id&&j.variant===s.selected);
 const markers=job?.result.cuts?.results?.flatMap(r=>r.cuts)||[];
 return `<div class="row"><h2>${s.id}　${esc(s.title)}</h2>${primary('导入候选','upload','video')}</div>
 ${v?`<div class="screen"><video id="viewer" src="${file(v.asset)}" playsinline controls preload="auto"></video><svg id="ink" viewBox="0 0 1000 1000" preserveAspectRatio="none"></svg></div>
 <div class="row gap"><span class="mono" id="clock">${timecode(s.start_ms)}</span><div class="actions">
 ${btn('−1 帧','frame','-1')}${btn('+1 帧','frame','1')}${btn('区间循环','loop')}${btn('圈选批注','draw')}${btn('改这里','agent','here')}</div></div>
 <div class="actions gap">${btn('按镜头拆分','cuts')+btn('数字推镜','zoom')}${btn('按台词查找','lines')}${btn('12 帧审片','task','review')}${inline('逐镜 2K','task','enhance')}</div>`:`<div class="empty-film">${s.variants.length?'点下方候选选片，或打开对比后采纳。':'还没有原片，可手动导入或试拍。'}</div>`}
 <div class="variant-row">${s.variants.map(x=>btn(x.id+' · '+seconds(trim(s,x)[1]-trim(s,x)[0])+'s','pick-variant',x.id,x===v?'selected':'')).join('')}
 ${s.variants.length>1?primary('A/B 对比','compare'):''}${s.history.length?inline('撤销选片','undo'):''}</div>
 ${v?hint('源片 ['+seconds(s.start_ms)+', '+seconds(s.end_ms)+') 秒 · 成片 ['+seconds(rowOf(s).start)+', '+seconds(rowOf(s).end)+') 秒 · '+v.fps+' → '+P().fps+' fps'):''}
 ${sequence()}
 ${job?`<img class="frame-grid" src="${file(job.result.grid)}" alt="12 帧审片图">${actions(...markers.slice(0,20).map(c=>btn('切点 '+c.sec+'s','seek',c.sec)),dl('切点报告',job.result.report))}`:''}
 ${v?annotationPanel(s,v):''}
 ${details('候选来源与评分',s.variants.map(variantInfo).join(''))}`;
}
views.shots=()=>{
 const p=P(),s=S(),v=s&&picture(s);
 if(!s)return `<section class="panel">${btn('添加镜头','add-shot')}</section>`;
 return `<div class="project-layout">
 <section class="panel">${reviewPanel(s,v)}</section>
 <div class="stack"><section class="panel"><div class="row"><h2>取用区间与对白</h2>${chip(s.locked?'已锁定':s.approved?'已复核':'待复核')}</div>
 ${rowOf(s).issues.length?`<div class="warnings gap">${esc(rowOf(s).issues.join(' · '))}</div>`:''}
 ${form('shot-form',input('镜头名称','title',s.title)+
 (v?pair(sec('源片入点（秒）','start_ms',s.start_ms),sec('源片出点（不含）','end_ms',s.end_ms))+actions(inline('当前帧设入点','set-trim','start_ms'),inline('当前帧后设出点','set-trim','end_ms')):'')+
 area('对白字幕','caption',s.caption,2)+pair(sec('字幕入点 · 镜内秒','caption_start_ms',s.caption_start_ms),sec('字幕出点 · 0 跟随镜尾','caption_end_ms',s.caption_end_ms))+
 sec('对白起点 · 镜内秒','voice_offset_ms',s.voice_offset_ms)+check('原片静音','mute',s.mute)+
 (v?check('已人工复核选用版本','approved',s.approved):'')+actions(submit('保存本镜'),btn('剪辑与剪映','tab','timeline')))}
 ${shotOps(s)}${p.last_cut?btn('撤销拆镜或删段','undo-cut'):''}</section>
 <section class="panel"><h2>独立对白</h2>${s.voice?`<audio controls src="${file(s.voice.asset)}"></audio>`:''}
 ${actions(btn(s.voice?'替换对白':'导入对白','upload','voice'),s.voice?btn('检查对白','task','inspect-audio')+btn('解除','detach','voice'):'',btn('录临时对白','record'))}
 ${hint(s.voice?'独立对白将替换本镜原声。':'混合原声无法直接分轨。')}</section></div></div>`;
};
menus.rate=id=>{const n=prompt('候选评分 0–5');if(n!==null)return edit({op:'rate',shot:S().id,variant:id,score:+n})};
menus['restore-settings']=async id=>{await edit({op:'restore_settings',shot:S().id,variant:id});const cfg=S().restored;restoreVideoModel(cfg);generationMode=cfg.mode;menus.tab('generate')};
menus.undo=()=>edit({op:'undo',shot:S().id});
menus['undo-cut']=()=>edit({op:'undo_cut'});
menus['set-trim']=k=>{
 const s=S(),v=picture(s),n=$('#shot-form').elements[k];
 n.value=seconds(Math.min(v.duration_ms,ms(watched().currentTime)+(k==='end_ms'?Math.round(1000/(v.fps||30)):0)));
 n.dispatchEvent(new Event('input',{bubbles:true}));
};
function setSpan(a,b){
 W.span={id:P().id+S().id+S().selected,range:[a,b]};
 if($('#scope'))$('#scope').textContent=[S().episode,S().id,S().selected,seconds(a)+' – '+seconds(b)+' 秒'].join(' / ');
}
menus.frame=step=>{
 const n=watched();n.pause();n.currentTime=Math.max(0,n.currentTime+(+step)/(picture(S()).fps||P().fps));
};
function playRanges(n,list,loop=false){
 clearInterval(playListTimer);
 let i=0;const begin=()=>{n.currentTime=list[i][0]/1000;n.play().catch(()=>{})};
 begin();
 playListTimer=setInterval(()=>{
   if(!n.isConnected||n.paused&&!n.ended){clearInterval(playListTimer);return}
   if(n.currentTime*1000>=list[i][1]-8||n.ended){
     if(++i===list.length){if(!loop){n.pause();clearInterval(playListTimer);return}i=0}
     begin();
   }
 },16);
}
menus.loop=()=>{
 const n=watched(),r=currentSpan();
 if(!n.paused){n.pause();clearInterval(playListTimer);return}
 playRanges(n,[r],true);
};
function annotationPanel(s,v){
 return details('批注与时间选区 · '+s.notes_on_frame.length,form('note-form',
 pair(sec('源起点','start',s.start_ms),sec('源终点','end',Math.min(s.end_ms,s.start_ms+2000)))+
 actions(btn('用播放头设起点','note-start'),btn('循环所选','note-loop'))+
 area('批注 · 暂停后可拖动画圈','note','',2)+submit('保存批注'))+
 s.notes_on_frame.map(a=>`<article class="report"><b>${a.variant}　${seconds(a.start)}–${seconds(a.end)}s</b> ${chip(a.resolved?'已解决':a.variant!==v.id?'其他版本':inUse(s,a)?'使用中':'当前未使用')}
 <p>${esc(a.note)}</p>${actions(btn('回看','note-show',a.id),btn('带入 AI 导演','note-ask',a.id),inline(a.resolved?'重新打开':'标为已解决','resolve',a.id))}</article>`).join(''));
}
function drawBox(box){
 const n=$('#ink');if(!n)return;
 if(!box){n.innerHTML='';return}
 const [x,y,r,b]=box;
 n.innerHTML=`<ellipse cx="${(x+r)*500}" cy="${(y+b)*500}" rx="${(r-x)*500}" ry="${(b-y)*500}" fill="#ffbd3318" stroke="#ffd556" stroke-width="3" vector-effect="non-scaling-stroke"/>`;
}
function alignInk(){
 const v=watched(),n=$('#ink');if(!v?.videoWidth||!n)return;
 const z=Math.min(v.clientWidth/v.videoWidth,v.clientHeight/v.videoHeight);
 n.style.width=(z*v.videoWidth)+'px';n.style.height=(z*v.videoHeight)+'px';
}
hooks.push(()=>{
 const n=watched();if(!n)return;
 const s=S(),key=P().id+s.id+s.selected;
 if(key!==watchingId){pendingBox=null;watchingId=key}
 const ink=$('#ink');
 n.addEventListener('loadedmetadata',alignInk);window.onresize=alignInk;
 n.addEventListener('timeupdate',()=>{
   if(!n.isConnected||watched()!==n)return;
   const t=ms(n.currentTime);$('#clock').textContent=timecode(t);
   if(!pendingBox)drawBox(s.notes_on_frame.find(a=>a.variant===s.selected&&a.start<=t&&t<a.end)?.box);
 });
 let start;
 const point=e=>{const b=ink.getBoundingClientRect();return [(e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height].map(x=>Math.max(0,Math.min(1,x)))};
 ink.onpointerdown=e=>{ink.setPointerCapture(e.pointerId);start=point(e)};
 ink.onpointermove=e=>{if(!start)return;const [x,y]=point(e);pendingBox=[Math.min(start[0],x),Math.min(start[1],y),Math.max(start[0],x),Math.max(start[1],y)];drawBox(pendingBox)};
 ink.onpointerup=e=>{ink.onpointermove(e);start=null;ink.classList.remove('drawing');$('#note-form textarea').focus()};
});
menus.draw=()=>{
 const n=watched();n.pause();pendingBox=null;alignInk();$('#ink').classList.add('drawing');
 menus['note-start']();toast('在画面上拖动画圈，然后填写批注。');
};
menus['note-start']=()=>{
 const f=$('#note-form'),s=S(),v=picture(s);f.closest('details').open=true;
 const t=Math.min(ms(watched().currentTime),v.duration_ms-1);
 f.elements.start.value=seconds(t);f.elements.end.value=seconds(Math.min(t+2000,v.duration_ms));f.dataset.dirty='1';setSpan(t,ms(f.elements.end.value));
};
menus['note-loop']=()=>{const v=fields($('#note-form'));setSpan(ms(v.start),ms(v.end));menus.loop()};
forms['note-form']=async(f,v)=>{
 await edit({op:'note',shot:S().id,variant:S().selected,start:ms(v.start),end:ms(v.end),box:pendingBox,note:v.note},f);pendingBox=null;
};
const findNote=id=>S().notes_on_frame.find(n=>n.id===id);
menus.resolve=id=>edit({op:'resolve',id,shot:S().id});
menus['note-show']=id=>{
 const a=findNote(id),s=S(),v=s.variants.find(x=>x.id===a.variant);
 if(a.variant!==s.selected){pop('回看 '+a.variant,player(v.asset)+hint(a.note)+btn('选用并定位','note-adopt',id));$('video',popup).currentTime=a.start/1000;return}
 setSpan(a.start,a.end);watched().pause();watched().currentTime=a.start/1000;drawBox(a.box);watched().scrollIntoView({block:'center'});
};
menus['note-adopt']=async id=>{await menus['pick-variant'](findNote(id).variant);menus['note-show'](id)};
menus['note-ask']=id=>{
 const a=findNote(id);if(a.variant!==S().selected)throw Error('请先回到对应候选。');
 setSpan(a.start,a.end);if(!$('.desk.with-ai'))menus.director();
 const t=$('#assistant-form textarea');t.value=`批注 ${a.variant} ${timecode(a.start)} – ${timecode(a.end)} · ${a.note}。保留其他画面与对白，请先给方案。`;t.form.dataset.dirty='1';t.focus();
};
function abStop(){cancelAnimationFrame(abTimer);if(ab)ab.n.forEach(n=>n.pause())}
function abSeek(msTime,play=false){
 const {n,r}=ab;
 ab.t=Math.min(msTime,ab.max);
 $('#ab-seek').value=ab.t;
 $('#ab-time').textContent=seconds(ab.t)+' / '+seconds(ab.max)+' s';
 for(let i=0;i<2;i++){
   const [a,b]=r[i],v=n[i],ended=ab.t>=b-a;
   const target=ended?Math.max(a,b-1000/(ab.v[i].fps||30)):(a+ab.t);
   if(!play||ended||Math.abs(v.currentTime*1000-target)>90){
     if(Math.abs(v.currentTime*1000-target)>1)v.currentTime=target/1000;
   }
   if(ended){v.pause();$('#ab-status'+i).textContent='已到出点 · 停帧'}
   else{$('#ab-status'+i).textContent=timecode(a+ab.t);if(play&&v.paused)v.play().catch(()=>{})}
 }
}
function abLoad(){
 abStop();
 const s=S(),v=$$('select',dialog).map(n=>s.variants.find(x=>x.id===n.value));
 const r=v.map(x=>trim(s,x)),n=$$('video',dialog);
 ab={v,r,n,t:0,max:Math.max(...r.map(([a,b])=>b-a))};
 $('#ab-seek').max=ab.max;
 n.forEach((x,i)=>{x.src=file(v[i].asset);x.muted=i===1;x.currentTime=r[i][0]/1000;$('#ab-range'+i).textContent='源 ['+r[i].map(seconds).join(', ')+') s'});
 const meta=v.map(x=>x.generation?.snapshot||{}),a=meta[0],b=meta[1];
 const diff=['layers','parameters','fields'].flatMap(k=>[...new Set([...Object.keys(a[k]||{}),...Object.keys(b[k]||{})])].filter(key=>JSON.stringify(a[k]?.[key])!==JSON.stringify(b[k]?.[key])).map(key=>`<p class="notice"><b>${esc(key)}</b>　${pretty(a[k]?.[key])} → ${pretty(b[k]?.[key])}</p>`));
 $('#ab-diff').innerHTML=diff.join('')||hint('没有可比的生成参数差异。');
 abSeek(0);
}
menus.compare=()=>{
 const s=S(),list=s.variants;
 watched()?.pause();
 dialog.innerHTML=`<div class="row"><h2>${s.id} · 同步对比</h2>${dialogTools('close-ab')}</div>
 <div class="pair gap">${[0,1].map(i=>`<section><div class="form">${opts(i?'B':'A','side',list.map(v=>[v.id,v.id+' · '+v.name]),i?(list.at(-1).id===s.selected?list.at(-2).id:list.at(-1).id):s.selected||list.at(-2).id)}</div>
 <video playsinline preload="auto"></video><div class="row"><span id="ab-range${i}" class="hint"></span><span class="mono" id="ab-status${i}"></span></div>
 ${actions(btn(i?'听 B':'听 A','ab-sound',i),btn('采纳 '+(i?'B':'A'),'ab-pick',i))}</section>`).join('')}</div>
 <input type="range" min="0" step="1" id="ab-seek"><div class="row"><div class="actions">${primary('联动播放','ab-play')}${btn('暂停','ab-pause')}${btn('静音','ab-sound','-1')}${btn('选区回放','ab-loop')}</div><span id="ab-time"></span></div>
 ${details('设置差异','<section id="ab-diff"></section>')}`;
 dialog.showModal();abLoad();
 $$('select',dialog).forEach(n=>n.onchange=abLoad);
 $('#ab-seek').oninput=e=>{abStop();abSeek(+e.target.value)};
};
menus['ab-play']=(_,__,loop=false)=>{
 abStop();let origin=performance.now()-(ab.t>=ab.max?0:ab.t);
 function tick(){
  if(!dialog.open)return;
  abSeek(Math.round(performance.now()-origin),true);
  if(ab.t>=ab.max){if(!loop){abStop();return}origin=performance.now();abSeek(0)}
  abTimer=requestAnimationFrame(tick);
 }
 tick();
};
menus['ab-loop']=()=>{abSeek(0);menus['ab-play']('','',true)};
menus['ab-pause']=abStop;
menus['ab-pick']=async i=>{const id=ab.v[+i].id;dialog.close();await menus['pick-variant'](id)};
menus['ab-sound']=i=>ab.n.forEach((v,j)=>v.muted=j!==+i);
menus['close-ab']=()=>dialog.close();
dialog.addEventListener('close',abStop);

let cutEdit,cutEpoch=0;
function cutList(){
 const s=S(),v=picture(s),cuts=cutEdit.points.sort((a,b)=>a-b);
 const parts=[s.start_ms,...cuts,s.end_ms];
 $('#cuts-list').innerHTML=parts.slice(0,-1).map((t,i)=>`<article class="cut-block">
 <canvas width="160" height="90" data-at="${t}"></canvas>
 <div><strong>${timecode(t)} – ${timecode(parts[i+1])}</strong>
 ${i?actions(btn('前后回放','cut-see',t),btn('−1 帧','cut-shift',i+'/-1'),btn('+1 帧','cut-shift',i+'/1'),btn('删点合并','cut-remove',i)):hint('取用原片，不复制视频段。')}</div>
 </article>`).join('');
 const gen=++cutEpoch;
 const thumb=document.createElement('video');
 thumb.src=file(v.asset);thumb.muted=true;thumb.preload='auto';
 let q=$$('canvas[data-at]',popup);
 function next(){
   if(!popup.open||gen!==cutEpoch||!q.length){thumb.removeAttribute('src');thumb.load();return}
   const canvas=q.shift();
   thumb.onseeked=()=>{
     const ctx=canvas.getContext('2d'),r=Math.min(canvas.width/thumb.videoWidth,canvas.height/thumb.videoHeight);
     ctx.drawImage(thumb,(160-thumb.videoWidth*r)/2,(90-thumb.videoHeight*r)/2,thumb.videoWidth*r,thumb.videoHeight*r);
     next();
   };
   thumb.currentTime=(+canvas.dataset.at+.1)/1000;
 }
 thumb.onloadedmetadata=next;
}
function cutWindow(points){
 const s=S(),v=picture(s);
 cutEdit={rev:P().rev,shot:s.id,points:[...points]};
 pop('按画面拆镜 · '+s.id,`<div class="pair gap cutting"><div>
 <video src="${file(v.asset)}" controls playsinline preload="auto"></video>
 <div class="form">${sec('源片秒数 · 可直接输入','point',s.start_ms)}</div>
 ${actions(btn('播放头打点','cut-add','cursor'),btn('按秒数加点','cut-add'),btn('检测画面切换','cut-detect'))}
 <p id="detect-state" class="hint">切点只表示画面变化，剧情分场需另行确认。</p>
 </div><section id="cuts-list"></section></div>${actions(primary('确认按区间拆镜','cut-apply'),btn('取消','close'))}`,true);
 $('video',popup).currentTime=s.start_ms/1000;
 cutList();
}
menus.cuts=async()=>{
 watched()?.pause();
 const prev=W.jobs.find(j=>j.kind==='detect'&&j.current&&j.shot===S().id&&j.state==='completed');
 cutWindow(prev?.result.points||[]);
 if(!prev)await menus['cut-detect']();
};
menus['cut-detect']=async()=>{
 const current=cutEdit;
 const job=await api('task',{kind:'detect',shot:S().id,rev:current.rev});
 $('#detect-state').textContent='正在检测，仍可手动打点。';
 const id=P().id;
 const timer=setInterval(async()=>{
   if(!popup.open||!$('#cuts-list')||current!==cutEdit){clearInterval(timer);return}
   try{
     const result=await request('/api/p/'+id);
     const j=result.jobs.find(j=>j.id===job.id);
     if(!j||!['completed','failed'].includes(j.state)||!$('#cuts-list'))return;
     clearInterval(timer);
     if(j.state==='failed'){$('#detect-state').textContent='检测不可用，可手动打点。'+j.message;return}
     current.points=[...new Set([...current.points,...j.result.points])];
     $('#detect-state').textContent=`建议 ${j.result.points.length} 处画面变化。可微调，剧情分场需另行确认。`;
     cutList();
   }catch{clearInterval(timer)}
 },450);
};
menus['cut-add']=mode=>{
 const t=ms(mode?$('video',popup).currentTime:$('[name=point]',popup).value);
 if(!Number.isFinite(t)||t<S().start_ms+40||t>S().end_ms-40||cutEdit.points.some(x=>Math.abs(x-t)<40))throw Error('切点需在区间内，间隔至少 40 毫秒。');
 cutEdit.points.push(t);cutList();
};
menus['cut-remove']=i=>{cutEdit.points.splice(+i-1,1);cutList()};
menus['cut-shift']=x=>{
 const [i,step]=x.split('/').map(Number);
 cutEdit.points[i-1]+=Math.round(step*1000/(picture(S()).fps||P().fps));cutList();
};
menus['cut-see']=t=>playRanges($('video',popup),[[Math.max(S().start_ms,+t-600),Math.min(+t+600,S().end_ms)]]);
menus['cut-apply']=()=>edit({op:'cuts',...cutEdit});
function lineRows(s){
 return s.lines.filter(l=>inUse(s,l)).map(a=>({...a,start:Math.max(a.start,s.start_ms),end:Math.min(a.end,s.end_ms)}));
}
async function importSrt(a){
 await edit({op:'srt',shot:S().id,text:await a.text()});
}
function linesWindow(){
 const s=S(),v=picture(s),rows=lineRows(s);
 watched()?.pause();
 pop('按台词找画面 · '+s.id,`<div class="pair gap cutting"><div>
 <video playsinline controls src="${file(v.asset)}"></video>
 ${btn('离线转写','transcribe')}${asrButton(s)}
 <label class="btn gap">导入 SRT<input type="file" hidden id="srt-upload" accept=".srt"></label>
 ${hint('SRT 使用源片时间，导入会更新同源选片的字幕。未知说话人可手动指认。')}
 ${s.caption?`<p class="notice">本镜对白 · ${esc(s.caption)} ${btn('定位','line-go',s.start_ms+s.caption_start_ms)}</p>`:''}
 </div><div>${input('查找台词或说话人','lineSearch','')}
 ${form('lines-form',rows.map((a,i)=>`<article class="report" data-line="${a.id}"><div class="row">${check('第 '+(i+1)+' 句','c'+i)}${inline(timecode(a.start)+' – '+timecode(a.end),'line-go',a.start)}</div>
 ${input('说话人','s'+i,a.speaker)}${area('台词','t'+i,a.text,2)}</article>`).join('')||
 hint('可导入本机 SRT。已有单镜字幕可直接在审片页改写。'))}</div></div>
 ${rows.length?actions(primary('只改字幕','text-only'),btn('试听所选','line-listen'),btn('预览剪掉片段','line-delete')):''}`,true);
 $('#srt-upload').onchange=e=>safe(async()=>{const a=e.target.files[0];if(a&&confirm('导入到使用同一源片的未锁定镜头？')){await importSrt(a);linesWindow()}});
 $('[name=lineSearch]',popup).oninput=e=>$$('[data-line]',popup).forEach(n=>n.hidden=!($('textarea',n).value+$('input[type=text]',n).value).includes(e.target.value));
}
menus.lines=linesWindow;
menus['line-go']=t=>{const n=$('video',popup);n.pause();n.currentTime=+t/1000};
menus['text-only']=()=>{
 const f=$('#lines-form'),data=fields(f),values={};
 lineRows(S()).forEach((a,i)=>values[a.id]={speaker:data['s'+i],text:data['t'+i]});
 return edit({op:'subtitle',shot:S().id,values},f);
};
function chosenLines(){
 const rows=lineRows(S()).filter((a,i)=>$('#lines-form').elements['c'+i].checked);
 if(!rows.length)throw Error('请先勾选台词。');
 return rows;
}
menus['line-listen']=()=>playRanges($('video',popup),chosenLines().map(a=>[a.start,a.end]));
let deletion;
menus['line-delete']=()=>{
 const s=S(),rows=chosenLines(),plan=[];let cur=s.start_ms;
 for(const r of rows){if(r.start>cur)plan.push([cur,r.start]);cur=Math.max(cur,r.end)}
 if(cur<s.end_ms)plan.push([cur,s.end_ms]);
 if(!plan.length||plan.some(([a,b])=>b-a<40))throw Error('请保留至少 40 毫秒的有效片段。');
 deletion={plan,ids:rows.map(r=>r.id),shot:s.id,rev:P().rev};
 const delta=dur(s)-plan.reduce((sum,[a,b])=>sum+b-a,0);
 pop('预览删段 · 原文件保留',player(picture(s).asset)+`<div class="notice">移除 ${rows.length} 句对应的画面、原声、镜内对白及字幕。全片缩短 ${seconds(delta)} 秒，后续切点提前。全片配乐仍按原起点播放，请复核衔接。\n${rows.map(r=>timecode(r.start)+'　'+esc(r.text)).join('\n')}</div>`+actions(btn('播放保留的源片段','listen-cut'),primary('确认剪掉','apply-delete'),btn('取消','lines')));
};
menus['listen-cut']=()=>playRanges($('video',popup),deletion.plan);
menus['apply-delete']=()=>edit({op:'delete_lines',...deletion});
let rec;
menus.record=async()=>{
 const stream=await navigator.mediaDevices.getUserMedia({audio:true});
 const context=new AudioContext(),source=context.createMediaStreamSource(stream),proc=context.createScriptProcessor(2048,1,1),chunks=[];
 proc.onaudioprocess=e=>chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
 source.connect(proc);proc.connect(context.destination);
 rec={stop:()=>{proc.disconnect();source.disconnect();stream.getTracks().forEach(t=>t.stop());context.close()},chunks,rate:context.sampleRate};
 pop('临时录音 · 本机保存',hint('正在录制，关闭即放弃。')+primary('停止并绑定本镜','save-voice'));
};
menus['save-voice']=async()=>{
 const {chunks,rate}=rec;rec.stop();rec=null;
 const count=chunks.reduce((n,c)=>n+c.length,0);
 const out=new ArrayBuffer(44+count*2),dv=new DataView(out);
 const tag=(i,t)=>[...t].forEach((c,j)=>dv.setUint8(i+j,c.charCodeAt(0)));
 tag(0,'RIFF');tag(8,'WAVEfmt ');tag(36,'data');
 for(const [i,n] of [[4,36+2*count],[16,16],[24,rate],[28,rate*2],[40,2*count]])dv.setUint32(i,n,true);
 for(const [i,n] of [[20,1],[22,1],[32,2],[34,16]])dv.setUint16(i,n,true);
 let pos=44;for(const a of chunks)for(const n of a){dv.setInt16(pos,Math.max(-1,Math.min(n,1))*32767,true);pos+=2}
 await uploadFile(new File([out],'临时对白.wav'),{kind:'voice',id:P().id,shot:S().id,rev:P().rev});
 popup.close();render();
};
popup.addEventListener('close',()=>{if(rec){rec.stop();rec=null}$$('video,audio',popup).forEach(n=>n.pause())});

const tracks={voice:'对白',source:'原片混合声',music:'配乐',ambience:'环境音',effect:'音效'};
function beatPanel(p){
 const mix=p.mix;
 const b=p.marks.map(t=>({...t,time:t.ms+(mix.offset||0)-(mix.trim||0)})).filter(t=>t.ms>=(mix.trim||0)&&(!mix.end||t.ms<mix.end));
 const suggestions=A().rows.slice(0,-1).map((r,i)=>{
   const s=p.shots[i],n=p.shots[i+1];
   if([s,n].some(x=>x.locked||x.approved||x.voice||x.caption||lineRows(x).length))return '';
   const near=b.filter(t=>Math.abs(t.time-r.end)<220).sort((a,b)=>Math.abs(a.time-r.end)-Math.abs(b.time-r.end))[0];
   return near?inline(s.id+' 尾 → '+seconds(near.time)+'s','edit-shot',s.id):'';
 }).join('');
 return `${hint('输入歌曲源时间。标记随音乐裁切和起点移动。只建议 220 毫秒内的空闲切点，不自动改剪辑。')}
 ${actions(btn('分析节拍','beat','auto'),btn('手动添加','beat','manual'),btn('校准','beat','align'),btn(p.hide_beats?'显示':'隐藏','beat','hide'),btn('清除自动标记','beat','clear'))}
 ${p.hide_beats?'':`<div class="marks gap">${b.map(t=>chip((t.manual?'手动 ':'')+seconds(t.time)+' s',t.manual?'good':'')).join(' ')}</div>${actions(suggestions||hint('暂时没有合适的切点。'))}`}`;
}
menus.beat=mode=>{
 const c={op:'beat',mode};
 if(['align','manual'].includes(mode)){
   const value=prompt(mode==='manual'?'歌曲源时间（秒）':'全部标记平移（秒，可为负值）');
   if(value===null)return;
   c[mode==='manual'?'at':'by']=ms(value);
 }
 return edit(c);
};
function mixPanel(p){
 const m=p.mix,last=latestCompleted('audition',true);
 const knobs=Object.entries(tracks).map(([k,l])=>{
  const a=m[k]||{};
  return `<article class="report"><div class="row"><strong>${l}</strong>${check('静音',k+'mute',a.mute)}</div>
   <div class="trio">${num('音量 %',k+'volume',a.volume??(k==='music'?18:100),0,1)}${sec('淡入（秒）',k+'in',a.fade_in)}${sec('淡出（秒）',k+'out',a.fade_out)}</div>
   ${['ambience','effect'].includes(k)?actions(btn('导入'+l,'upload',k),hint(p[k]?.name||'未添加')):''}</article>`;
 }).join('');
 return `<section class="panel gap"><div class="row"><h2>分层混音</h2>${chip(m.enabled?'已启用':'沿用旧版混音')}</div>
 ${hint('对白按镜替换原声。混合音轨无法直接拆分。启用后各独立音轨按实际长度播放一次，修改混音复用原选片。')}
 ${form('mix-form',check('启用分层混音','enabled',m.enabled)+check('独立对白期间压低配乐','duck',m.duck)+
 `<div class="trio">${sec('配乐起点（秒）','offset',m.offset)}${sec('音乐入点','trim',m.trim)}${sec('出点 · 0 到尾','end',m.end)}</div>`+
 details('音量、淡入淡出与独立音轨',knobs)+actions(submit('保存混音'),btn('试听避让前后','task','audition')))}
 ${last?['before','after'].map(k=>`<p>${k==='before'?'避让前':'避让后'}<audio src="${file(last.result[k])}" controls></audio></p>`).join(''):''}
 ${details('更多 · 音乐节拍',p.music?beatPanel(p):hint('先导入本地歌曲，包括从 Music Dog 导出的音频。'))}</section>`;
}
forms['mix-form']=(f,v)=>{
 const cfg={enabled:!!v.enabled,duck:!!v.duck,offset:ms(v.offset),trim:ms(v.trim),end:ms(v.end)};
 for(const k of Object.keys(tracks))cfg[k]={mute:!!v[k+'mute'],volume:+v[k+'volume'],fade_in:ms(v[k+'in']),fade_out:ms(v[k+'out'])};
 return edit({op:'mix',fields:cfg},f);
};
views.timeline=()=>timeline()+mixPanel(P());
views.qc=()=>{
 const p=P(),best=W.jobs.find(j=>['master','2k'].includes(j.kind)&&j.state==='completed'&&j.current);
 const useImported=W.currentMaster&&(!best||best.rev<p.master.timeline_rev);
 const conformed=useImported&&W.jobs.find(j=>j.kind==='conform'&&j.state==='completed'&&j.result.original===p.master.asset);
 const video=conformed?.result?.video||(useImported?p.master.asset:best?.result.video||'');
 const review=p.manual.video===video?p.manual:{};
 return qc()+`<div class="project-layout gap"><section class="panel"><h2>人工复核</h2>
 ${video?form('manual-form',`<input name="video" type="hidden" value="${esc(video)}">`+check('已实看画面、切点和标识','picture',review.picture)+check('已实听对白、字幕和配乐','sound',review.sound)+area('复核记录','note',review.note,2)+submit('保存复核记录')):hint('先导出对应版本，再播放核对。')}
 ${actions(btn('回审片修改','tab','shots'),btn('去调混音','tab','timeline'))}</section>
 <section class="panel"><h2>项目选项</h2>${form('policy-form',check('首尾帧模式禁用 ratio 和 reference_audio','pair',p.policy.pair)+check('启用古装造型、器物与时代复核提示','history',p.policy.history)+check('高规格归档需适用项全过并完成人工复核','strict',p.policy.strict)+submit('保存项目选项'))}
 ${p.policy.history?hint('请核对年代、服饰形制、道具和场景，记录在项目文稿或复核意见中。'):''}</section></div>`;
};
forms['manual-form']=(f,v)=>edit({op:'manual',...v},f);
forms['policy-form']=(f,v)=>edit({op:'policy',...v},f);

menus.zoom=()=>{
 const s=S(),v=picture(s);
 if(!v)throw Error('请先选片。');
 const parent=v.generation?.digital;
 pop('独立数字推镜 · '+s.id,form('zoom-form',
 hint((parent?'将从原始 '+parent.base+' 重设推镜。':'将给原画面增加一次数字推镜。无法移除素材已合成的原运镜。')+' 居中裁切会减少边缘画面。按项目帧率重编码，速度和声音保持，片长约 '+seconds(dur(s))+' 秒。')+
 pair(num('入点缩放 %','start',parent?.start??100,100,1),num('出点缩放 %','end',parent?.end??105,100,1))+
 hint('支持 100–200%。减小两端差值可放缓数字推镜。先作为新候选，对比后再采纳。')+submit('渲染本镜候选')));
};
forms['zoom-form']=async(f,v)=>{popup.close();await enqueue('reframe',{start:+v.start,end:+v.end})};
function asrButton(s){
 const j=W.jobs.find(j=>j.kind==='transcribe'&&j.state==='completed'&&j.result.source===picture(s)?.asset);
 return j?dl('核对 SRT',j.result.report)+btn('采用转写','use-asr',j.id):'';
}
menus.transcribe=async()=>{popup.close();await enqueue('transcribe');toast('完成后重新打开按台词查找，核对并采用转写。')};
menus['use-asr']=async id=>{
 const j=W.jobs.find(j=>j.id===id);
 const result=await fetch(file(j.result.report));if(!result.ok)throw Error('转写文件缺失。');
 if(confirm('更新使用同一源片的未锁定镜头字幕？')){await edit({op:'srt',shot:S().id,text:await result.text()});linesWindow()}
};
