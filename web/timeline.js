'use strict';
const episodeNames=()=>[...new Set(P().shots.map(s=>s.episode))];
function focusedEpisode(){
 const x=readLocal('episode:'+P().id,'');return x&&P().shots.some(s=>s.episode===x)?x:'';
}
function focusShots(){const k=focusedEpisode();return k?P().shots.filter(s=>s.episode===k):P().shots}
function matchScene(){if(!focusShots().some(s=>s.id===W.shot))W.shot=focusShots()[0]?.id||''}
function episodeBar(){
 if(!P().shots.length)return '';
 const ep=focusedEpisode(),n=A().continuity?.filter(x=>!x.note).length||0;
 return `<div class="episode-bar"><div class="actions"><select id="eps" aria-label="当前分集"><option value="">全剧 · ${episodeNames().length} 集</option>${episodeNames().map(k=>`<option ${ep===k?'selected':''} value="${esc(k)}">${esc(k)} · ${P().shots.filter(s=>s.episode===k).length} 镜</option>`).join('')}</select>${inline('分集管理','episodes')}${ep?btn('导出本集','episode-export'):''}</div>
 <div class="actions">${inline('连续性'+(n?' · '+n+' 项待看':''),'continuity')}${btn(scanTitle(),'scan-panel')}</div></div>`;
}
function setScope(name,shot){
 local('episode:'+P().id,name);W.shot=shot||'';matchScene();popup.close();render()
}
main.addEventListener('change',e=>{if(e.target.id==='eps')setScope(e.target.value)});
menus.episodes=()=>{
 const p=P(),eps=episodeNames();
 pop('分集管理',eps.map(ep=>{
  const shots=p.shots.filter(a=>a.episode===ep);
  return `<article class="report"><div class="row"><b>${esc(ep)}</b>${chip(shots.filter(picture).length+' / '+shots.length+' 镜已选片')}</div>${actions(btn('进入本集','focus-ep',ep),inline('改名','rename-ep',ep),inline('分集交付','episode-export',ep))}</article>`
 }).join('')+details('新建一集或复用片段',form('episode-form',input('集名 · 已有同名集会追加','name','第 '+(eps.length+1)+' 集','text','required maxlength=80')+
 details('复用已有分镜 · 不勾会新建空白镜头',p.shots.map(s=>check(s.episode+' · '+s.id+' '+s.title,s.id)).join(''))+
 check('连同候选、选区、字幕和对白一起引用','footage',true)+hint('各集分别编辑，原片保留一份。角色库、画幅和背景音轨共用，分集成片从本集零点起混音。')+submit('建立并进入本集')),true));
};
menus['focus-ep']=v=>{W.tab='brief';setScope(v)};
menus['rename-ep']=async old=>{
 const name=prompt('新集名',old)?.trim();if(!name||name===old)return;
 await edit({op:'episode',mode:'rename',old,name});setScope(name)
};
forms['episode-form']=async(f,v)=>{
 const ids=P().shots.filter(s=>v[s.id]).map(s=>s.id),index=P().shots.length;
 await edit({op:'episode',name:v.name,ids,footage:!!v.footage});W.tab='brief';setScope(v.name.trim(),P().shots[index]?.id)
};
function episodeOutput(ep){
 const rows=W.jobs.filter(j=>j.episode===ep&&j.state==='completed');
 return rows.slice(0,5).map(j=>`<div class="report">${chip(j.current?'当前版本':'旧版')} ${esc(j.title)} · r${j.rev} ${actions(dl('下载视频',j.result.video,ep+'-'+j.id+'.mp4'),dl('字幕',j.result.subtitles,ep+'.srt'))}</div>`).join('');
}
menus['episode-export']=ep=>{
 ep=ep||focusedEpisode();
 const items=P().shots.filter(a=>a.episode===ep),lost=items.filter(s=>!picture(s));
 pop(ep+' · 分集交付',hint(items.length+' 镜 · '+seconds(items.reduce((a,s)=>a+dur(s),0))+' 秒　共用项目背景音轨，从本集开头播放。')+
 (lost.length?hint('仍缺选片　'+lost.map(x=>x.id).join('、')):'')+
 actions(btn('本集预演','ep-task','animatic'),btn('本集 720p 预览','ep-task','preview'),primary('本集 1080p 导出','ep-task','master'))+
 hint('进度在任务页查看。整剧质检和剪映交接使用全剧时间线。')+episodeOutput(ep)+btn('查看任务','ep-jobs'));
 popup.dataset.episode=ep;
};
menus['ep-jobs']=()=>{popup.close();return menus.jobs()};
menus['ep-task']=async kind=>{const episode=popup.dataset.episode;popup.close();await enqueue('episode-'+kind,{episode})};
menus.continuity=()=>{
 const items=A().continuity||[],ep=focusedEpisode(),rows=items.filter(a=>!ep||focusShots().some(s=>s.id===a.shot));
 pop('连续性核对 · '+(ep||'全剧'),hint('对照同场的角色、道具和场景，跨集跟踪同一人物同年龄的造型版本。剧情需要的变化可记下缘由。')+
 (rows.map(a=>`<article class="report"><div class="row"><b>${a.prev} → ${a.shot}　${esc(a.kind)}</b>${chip(a.note?'已核对':'待复核',a.note?'good':'warn')}</div>${hint(a.detail)}${a.note?hint(a.note):''}${actions(inline('看前镜','jump-shot',a.prev),btn('检查本镜','jump-shot',a.shot),inline(a.note?'重新标记':'记录原因','ack',a.key))}</article>`).join('')||hint('当前引用中未发现上述差异。请另行实看画面。')));
};
menus.ack=async key=>{
 const old=A().continuity.find(x=>x.key===key);let reason=old.note?'':prompt('说明这是有意的变化，或记录复核结论。')?.trim();
 if(!old.note&&!reason)return;
 await edit({op:'ack',key,reason});menus.continuity()
};
menus['jump-shot']=id=>{W.tab='brief';setScope(P().shots.find(s=>s.id===id).episode,id)};

const constrain=(v,a,b)=>Math.min(b,Math.max(a,v));
let zoomScale=1,deskTime=0,deskScroll=0,deskId='',lanes=[],speedPx=100,segments=[];
function mapTracks(){
 const p=P();lanes=[];segments=[];
 let pos=0;
 function add(kind,label,base,start,end,limit,s=null,offset=0,options={}){
   const x=kind==='caption'||kind==='line'?start:offset;
   if(end<=start)return;
   lanes.push({kind,label,base,start,end,limit,s,offset,left:base+x,length:end-start,...options})
 }
 for(const s of focusShots()){
   const v=picture(s),n=dur(s);
   segments.push({s,pos,end:pos+n});
   add('video',s.id+'　'+s.title,pos,v?s.start_ms:0,v?s.end_ms:n,v?.duration_ms||3600000,s);
   if(s.voice&&s.voice_offset_ms<n){
     const a=s.voice_trim_ms||0;
     add('voice',s.voice.name,pos,a,Math.min(s.voice_end_ms||s.voice.duration_ms,a+n-s.voice_offset_ms),s.voice.duration_ms,s,s.voice_offset_ms,{window:n});
   }else if(v?.audio&&!s.mute&&!s.voice)add('voice','同步原声 · '+s.id,pos,0,n,n,s,0,{fixed:true});
   if(s.caption)add('caption',s.caption,pos,s.caption_start_ms,Math.min(n,s.caption_end_ms||n),n,s);
   for(const l of lineRows(s))add('line',l.text,pos,l.start-s.start_ms,l.end-s.start_ms,n,s,0,{line:l.id});
   pos+=n
 }
 for(const kind of ['music','ambience','effect']){
   const a=p[kind];if(!a)continue;
   const m=(kind==='music'?p.mix:p.mix[kind])||{};
   add(kind,a.name,0,m.trim||0,m.end||a.duration_ms,a.duration_ms,null,m.offset||0,{window:pos})
 }
 return pos;
}
const cutClock=t=>[Math.floor(t/60000),Math.floor(t/1000)%60].map(x=>String(x).padStart(2,'0')).join(':')+'.'+String(Math.floor(t%1000)).padStart(3,'0');
function segmentAt(t){return segments.find(a=>t>=a.pos&&t<a.end)||segments.at(-1)}
function clipLabel(a){
 const v=a.s&&picture(a.s),p=a.kind==='video'&&v;
 const lock=a.fixed||a.s?.locked||a.s?.approved;
 const thumb=p?`<img alt="" loading="lazy" draggable="false" src="${thumbnail(a.s)}">`:'';
 return `<div role="button" tabindex="0" aria-label="${esc(a.label)}" title="${esc(a.label)} · ${seconds(a.length)} 秒" class="piece ${lock?'protected':''} ${a.s&&a.s.id===W.shot?'selected':''}" data-piece="${lanes.indexOf(a)}" style="left:${a.left*speedPx}px;width:${a.length*speedPx}px">
 ${thumb}<span>${esc(a.label)}<small>${seconds(a.length)} s</small></span>${!lock?`<i data-side="left"></i><i data-side="right"></i>`:''}</div>`
}
function workstation(){
 const p=P(),ep=focusedEpisode(),id=p.id+':'+ep;
 if(id!==deskId){deskTime=0;deskScroll=0;deskId=id;zoomScale=1}
 const length=mapTracks();if(!length)return '';
 const available=Math.min(1300,Math.max(290,window.innerWidth-(W.drawer?620:328)));
 speedPx=constrain((available/length)*zoomScale,.0008,.34);
 deskTime=constrain(deskTime,0,length-1);
 const extent=Math.max(length,...lanes.map(a=>a.left+a.length)),width=Math.ceil(extent*speedPx)+45;
 const step=[100,200,500,1000,2000,5000,10000,30000,60000,120000,300000,600000].find(n=>n*speedPx>=74)||600000;
 const marks=[];
 for(let x=0;x<=extent;x+=step)marks.push(`<small style="left:${x*speedPx}px">${cutClock(x).slice(0,step<1000?7:5)}</small>`);
 const groups={video:'画面',voice:'声音',caption:'字幕',line:'字幕稿',music:'配乐',ambience:'环境',effect:'音效'};
 const rows=Object.entries(groups).filter(([k])=>['video','voice','caption','music'].includes(k)||lanes.some(a=>a.kind===k));
 const ticks=p.hide_beats?[]:p.marks.map(t=>t.ms+(p.mix.offset||0)-(p.mix.trim||0)).filter(t=>t>=0&&t<length);
 const a=segmentAt(deskTime),v=picture(a.s);
 return `<section class="cutdesk"><div class="cut-top"><b>${esc(ep||'全剧')} · 多轨剪辑</b>${btn('导演改片','plan-open')}<div class="actions">${p.before_track?.rev===p.rev?btn('撤销拖动','undo-track'):''}${btn('−','tl-zoom','-')}${inline('适配','tl-zoom')}${btn('＋','tl-zoom','+')}${ep?primary('预览本集','ep-preview'):primary('生成混音预览','task','preview')}</div></div>
 <div class="monitor"><div class="monitor-pic"><video id="cut-source" preload="metadata" playsinline muted ${v?'src="'+file(v.asset)+'"':''}></video><span id="cut-missing"></span></div>
 <div class="monitor-info"><strong id="cut-time">${cutClock(deskTime)}</strong> / ${cutClock(length)}<p id="cut-desc"></p>
 <div class="actions">${btn('◀ 1 帧','frame-step','-1')}${btn('播放原片','cut-play')}${btn('1 帧 ▶','frame-step','1')}${inline('进审片','goto-head')}</div>
 <p id="drag-info">拖动画面排序，拖两侧裁切。点刻度看源片，下方预览可听最终混音。</p></div></div>
 <div class="track-area"><div class="track-names"><div>轨道</div>${rows.map(([k,l])=>`<div class="lane-${k}">${l}</div>`).join('')}</div>
 <div class="track-scroll"><div class="track-base" style="width:${width}px;--beat:${step*speedPx}px">
 <div id="rule">${marks.join('')}</div>
 ${rows.map(([k,l])=>`<div class="track lane-${k}">${lanes.filter(a=>a.kind===k).map(clipLabel).join('')||`<span class="absent">${k==='music'?'导入配乐后可调整取用区间':k==='caption'?'在分镜或审片页填写字幕':'可导入对白'}</span>`}</div>`).join('')}
 ${ticks.slice(0,500).map(t=>`<i class="music-tick" style="left:${t*speedPx}px"></i>`).join('')}<i id="cut-head" style="left:${deskTime*speedPx}px"></i>
 </div></div></div></section>${ep?episodeOutput(ep):''}`;
}
menus['tl-zoom']=k=>{zoomScale=k?constrain(zoomScale*(k==='+'?1.6:.625),.4,32):1;deskScroll=k?deskTime*speedPx*1.45:0;render()};
menus['ep-preview']=()=>enqueue('episode-preview',{episode:focusedEpisode()});
menus['undo-track']=()=>edit({op:'undo_track'});
menus['goto-head']=()=>menus['edit-shot'](segmentAt(deskTime).s.id);
menus['frame-step']=d=>showFrame(deskTime+Number(d)*1000/P().fps);
menus['cut-play']=async()=>{
 const n=$('#cut-source');if(!picture(segmentAt(deskTime).s))throw Error('这镜还未选片');
 if(n.paused){n.muted=false;await n.play()}else n.pause()
};
function showFrame(t,seek=true){
 const n=$('#cut-source');if(!n)return;
 deskTime=constrain(Math.round(t),0,segments.at(-1).end-1);
 const a=segmentAt(deskTime),v=picture(a.s),src=v?file(v.asset):'';
 $('#cut-time').textContent=cutClock(deskTime);
 $('#cut-head').style.left=deskTime*speedPx+'px';
 $('#cut-desc').textContent=a.s.id+' · '+a.s.title+(v?'　'+v.id+'　源片 '+cutClock(a.s.start_ms+deskTime-a.pos):' · 待选片');
 $('#cut-missing').textContent=v?'':a.s.title;
 n.hidden=!v;
 if(seek){
   n.pause();if(v){if(n.getAttribute('src')!==src)n.src=src;n.currentTime=(a.s.start_ms+deskTime-a.pos)/1000}
 }
}
hooks.push(()=>{
 const sc=$('.track-scroll');if(!sc)return;
 sc.scrollLeft=deskScroll;sc.onscroll=()=>deskScroll=sc.scrollLeft;
 const n=$('#cut-source');
 showFrame(deskTime);
 n.onplay=()=>{$('[data-action=cut-play]').textContent='暂停'};
 n.onpause=()=>{if($('[data-action=cut-play]'))$('[data-action=cut-play]').textContent='播放原片'};
 n.ontimeupdate=()=>{
   if(n.paused||n.seeking)return;
   const a=segmentAt(deskTime),t=ms(n.currentTime)-a.s.start_ms+a.pos;
   if(t>=a.end){n.pause();showFrame(a.end-1)}else showFrame(t,false)
 };
});
views.timeline=()=>workstation()+timeline()+mixPanel(P());

function dragResult(a,side,d){
 const {kind,limit,offset,start,end,left,length,s}=a;
 const row={op:'track',track:kind,shot:s?.id,start,end,offset,line:a.line},fps=P().fps;
 if(kind==='video'){
   if(!side){
     const next=segmentAt(left+length/2+d);row.to=segments.indexOf(next);row.episode=focusedEpisode();row.track='order';
     return {row,left:next.pos,length,label:'移动到第 '+(row.to+1)+' 镜'}
   }
   d=Math.round(Math.round(d*fps/1000)*1000/fps);
   if(!picture(s)){row.end=constrain(length+(side==='left'?-d:d),100,3600000)}
   else if(side==='left')row.start=constrain(start+d,0,end-40);
   else row.end=constrain(end+d,start+40,limit)
 }else if(['caption','line'].includes(kind)){
   if(side==='left')row.start=constrain(start+d,0,end-40);
   else if(side==='right')row.end=constrain(end+d,start+40,limit);
   else {row.start=constrain(start+d,0,limit-length);row.end=row.start+length}
 }else{
   const max=a.window||3600000;
   if(side==='left'){row.start=constrain(start+d,Math.max(0,start-offset),end-40);row.offset=offset+row.start-start}
   else if(side==='right')row.end=constrain(end+d,start+40,Math.min(limit,start+max-offset));
   else row.offset=constrain(offset+d,0,Math.max(0,max-(kind==='voice'?Math.min(length,max):40)));
 }
 const at=kind==='video'?left+row.start-start:['caption','line'].includes(kind)?a.base+row.start:a.base+row.offset;
 return {row,left:at,length:row.end-row.start,label:'起点 '+cutClock(at)+'　取用 '+seconds(row.start)+' – '+seconds(row.end)+' 秒'}
}
function pickPiece(i){
 const a=lanes[i];if(a.s){W.shot=a.s.id;local(P().id,{tab:'timeline',shot:W.shot})}
 deskTime=a.left;render();
}
main.addEventListener('keydown',e=>{
 const i=e.target.dataset.piece;
 if(i!=null&&e.key==='Enter')pickPiece(i)
});
main.addEventListener('pointerdown',e=>{
 if(e.button!==0||W.busy||W.dragging)return;
 const n=e.target.closest('[data-piece],#rule');if(!n)return;
 const ruler=n.id==='rule',a=ruler?null:lanes[n.dataset.piece],side=e.target.dataset.side;
 const start=e.clientX,rev=P().rev;let pending;
 const locked=a&&(a.fixed||a.s?.locked||a.s?.approved);
 const scrub=x=>showFrame((x-$('#rule').getBoundingClientRect().left)/speedPx);
 const move=ev=>{
    if(ruler){scrub(ev.clientX);return}
    const dx=ev.clientX-start;if(locked||Math.abs(dx)<3&&!pending)return;
    pending=dragResult(a,side,Math.round(dx/speedPx));
    n.classList.add('moving');n.style.left=pending.left*speedPx+'px';n.style.width=pending.length*speedPx+'px';
    $('#drag-info').textContent=pending.label
 };
 const finish=ev=>{
   W.dragging=false;
   n.removeEventListener('pointermove',move);n.removeEventListener('pointerup',finish);n.removeEventListener('pointercancel',finish);n.removeEventListener('lostpointercapture',finish);
   if(ruler)return;
   if(ev.type!=='pointerup'){render();return}
   if(!pending){if(locked)toast('同步原声跟随画面，受保护镜头请先解除保护。');pickPiece(n.dataset.piece);return}
   safe(async()=>{
    try{
     if(['music','ambience','effect'].includes(a.kind)&&!P().mix.enabled&&!confirm('拖动音轨会启用分层混音，配乐按实际区间播放一次。继续吗？')){render();return}
     if($('#mix-form[data-dirty]')&&['music','ambience','effect'].includes(a.kind))throw Error('请先保存未提交的混音参数。');
     if(a.s)W.shot=a.s.id;
     deskTime=pending.left;
     await edit({...pending.row,rev});toast('已保存 · '+pending.label)
    }catch(err){render();throw err}
   })
 };
 W.dragging=true;e.preventDefault();n.setPointerCapture(e.pointerId);
 n.addEventListener('pointermove',move);n.addEventListener('pointerup',finish);n.addEventListener('pointercancel',finish);n.addEventListener('lostpointercapture',finish);
 if(ruler)scrub(start)
});

function lastScan(){return W.jobs.find(j=>j.kind==='scan'&&(j.episode||'')===focusedEpisode())}
function scanTitle(){
 const j=lastScan();return '智能审片'+(j?.state==='running'?' · 分析中':j?.state==='completed'&&j.current?' · '+j.result.flags.length:'')
}
menus['scan-panel']=()=>{
 const job=lastScan(),r=job?.result;
 const head=hint('只处理本机已选视频区间。按画面、圈选区色差、相机位移和单人嘴部活动找疑点，可能误报。旁白、遮挡与复杂运动请人工复核。也可在批注中圈定嘴部并写入“口型”，再扫描选定时段。')+
 actions(primary('扫描'+(focusedEpisode()||'全剧'),'scan'),btn('检查分镜连续性','continuity'),r?dl('保存审片报告',r.report):'');
 pop('本地智能审片',head+(r?`<p class="notice">${job.current?'本版':'旧版本，请重新扫描'} · ${r.flags.length} 条线索　${esc(r.limitation)}</p>
 ${details('逐镜检查范围',r.stats.map(a=>hint(a.shot+' · '+a.picture+' '+a.samples+' 帧　嘴部 '+a.lip)).join(''),true)}
 ${r.flags.map((f,i)=>`<article class="report"><div class="row"><b>${esc(f.kind)}　${f.shot}</b>${job.current?btn('定位 '+timecode(f.at),'scan-go',i):chip('旧版')}</div>${hint(f.why)}</article>`).join('')}`:hint(job?.message||'扫描完成后，可点击每条提示定位原片。')));
};
menus.scan=async()=>{popup.close();await enqueue('scan',{episode:focusedEpisode()})};
menus['scan-go']=i=>{
 const j=lastScan(),item=j.result.flags[+i];
 if(!j.current)throw Error('项目已有变更，请重查。');
 popup.close();W.tab='shots';W.shot=item.shot;render();
 watched().currentTime=item.at/1000;watched().scrollIntoView({block:'center'});toast(item.why)
};
