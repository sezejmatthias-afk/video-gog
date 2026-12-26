'use strict';

const main = document.querySelector('#main');
const recent = document.querySelector('#recent');
const picker = document.querySelector('#media-picker');
const dialog = document.querySelector('#compare-dialog');
const query = new URLSearchParams(location.search);
const workspace = {
  page: 'home', tab: 'shots', project: null, projects: [], jobs: [], shot: '',
  provider: {}, configured: false, busy: false, upload: null, playing: null, jobKey: '',
};

const stages = [
  ['brief', '剧本与分镜'], ['generate', '镜头生成'], ['shots', '审片与选片'],
  ['timeline', '剪辑与剪映'], ['qc', '质检与导出'],
];
const startModes = {
  story: { label: '短剧创作', hint: '描述故事、角色或想拍的画面…', start:'先出方案',ratio:'9:16' },
  transition: { label: '转场制作', hint: '描述转场前后的画面、衔接动作和时长…', start:'设计转场', ratio: '9:16' },
  review: { label: '已有视频', hint: '可补充这段视频要改的地方…', start: '导入并审片', ratio: '16:9' },
};
const stateLabels = { scheduled:'已排程',cancelled:'已取消', queued: '排队中', running: '运行中', completed: '已完成', failed: '失败', remote: '等待服务端' };
const checkLabels = { passed: '通过', failed: '待处理', skipped: '未检查' };

function esc(value = '') {
  return String(value ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
}

const picture = shot => shot.variants.find(variant => variant.id === shot.selected);
const currentShot = () => workspace.project?.shots.find(shot => shot.id === workspace.shot) || workspace.project?.shots[0];
const file = path => path ? `/files/${workspace.project.id}/${path.split('/').map(encodeURIComponent).join('/')}` : '';
const seconds = ms => (Number(ms || 0) / 1000).toFixed(3).replace(/0$/, '');
const prettyDate = timestamp => timestamp ? new Date(timestamp).toLocaleString('zh-CN', {month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit'}) : '';

function button(label, action, value = '', style = '') {
  return `<button type="button" class="btn ${style}" data-action="${action}" data-value="${esc(value)}">${esc(label)}</button>`;
}

function chip(label, type = '') {
  return `<span class="chip ${type}">${esc(label)}</span>`;
}

function dl(label, path, name) {
  return path ? `<a class="btn" href="${file(path)}" download="${esc(name || path.split('/').at(-1))}">${esc(label)}</a>` : '';
}

function input(label, name, value, type = 'text', misc = '') {
  return `<label>${esc(label)}<input name="${name}" type="${type}" value="${esc(value)}" ${misc}></label>`;
}

function area(label, name, value, rows = 3) {
  return `<label>${esc(label)}<textarea name="${name}" rows="${rows}">${esc(value)}</textarea></label>`;
}

function select(label, name, options, chosen) {
  return `<label>${esc(label)}<select name="${name}">${options.map(value =>
    `<option ${String(value) === String(chosen) ? 'selected' : ''}>${esc(value)}</option>`).join('')}</select></label>`;
}

function toast(message, error = false) {
  const node = document.querySelector('#toast');
  node.textContent = message;
  node.classList.toggle('error', error);
  node.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { node.hidden = true; }, error ? 8500 : 3850);
}

async function request(path, value, raw = false) {
  const response = await fetch(path, value === undefined ? {} : {
    method: 'POST', headers: { 'X-Drama-Request': 'local', 'Content-Type': raw ? 'application/octet-stream' : 'application/json' },
    body: raw ? value : JSON.stringify(value),
  });
  const data = await response.json();
  if(response.status===409) showConflict(data.error);
  if (!response.ok) throw new Error(data.error ?? '本地服务请求失败。');
  return data;
}

function updateRecent() {
  recent.innerHTML = workspace.projects.slice(0, 9).map(project => `<button data-action="open" data-value="${esc(project.id)}" class="${workspace.project?.id === project.id && ['project', 'jobs'].includes(workspace.page) ? 'active' : ''}">${esc(project.title)}</button>`).join('') || '<small>暂无项目</small>';
  document.querySelectorAll('[data-nav]').forEach(node => node.classList.toggle('active', node.dataset.nav === workspace.page));
}

async function refreshRecent() {
  workspace.projects = (await request('/api/projects')).projects;
  updateRecent();
}

function loadProject(result) {
  W.token=result.token;W.hashes=result.hashes;
  workspace.analysis=result.analysis;W.currentMaster=result.current_master;workspace.missing=result.missing||[];
  workspace.project = result.project;
  W.jobKey=jobKey(result);
  workspace.jobs = result.jobs;
  if (!result.project.shots.some(shot => shot.id === workspace.shot)) {
    workspace.shot = result.project.shots[0]?.id || '';
  }
}

function sequence() {
  const p = workspace.project;
  if (!p.shots.length) return '<p class="hint gap">添加第一个镜头，或先导入已有视频。</p>';
  return `<div class="sequence" aria-label="镜头表">${focusShots().map(shot => {
    const selected = picture(shot);
    return `<button class="shot-button ${currentShot()?.id === shot.id ? 'active' : ''}" data-action="select-shot" data-value="${esc(shot.id)}" title="${esc(shot.title)}"><span class="shot-image">${selected ? `<img src="${thumbnail(shot)}" alt="" loading="lazy">` : `<span class="timecode">${shot.id}</span>`}</span><span class="name">${shot.id} · ${esc(shot.title)}</span></button>`;
  }).join('')}</div>`;
}

function player(path, empty = '导入或选择一段视频来预览。', poster = '') {
  const ratio = workspace.project?.ratio;
  const layout = ratio === '9:16' ? 'portrait' : ratio === '1:1' ? 'square' : '';
  return `<div class="player-box ${layout}">${path ? `<video src="${file(path)}" ${poster ? `poster="${file(poster)}"` : ''} preload="metadata" controls playsinline aria-label="视频预览"></video>` : `<div class="empty">${esc(empty)}</div>`}</div>`;
}

function latestCompleted(kind, latestRevision = false) {
  return workspace.jobs.find(job => job.kind === kind && job.state === 'completed' && (!latestRevision || job.current));
}

function assetControl(asset, kind, name) {
  return `<div class="ref">${asset ? `<img src="${file(asset.asset)}" alt="${name}">` : ''}
    ${button(asset ? `替换${name}` : `导入${name}`, 'upload', kind)}${asset ? button('移除引用', 'detach', kind, 'inline') : ''}</div>`;
}

function timeline() {
  const p = workspace.project;
  const latest = latestCompleted('preview', true) || latestCompleted('master', true) || latestCompleted('preview') || latestCompleted('master');
  const draft = latestCompleted('draft');
  const readback = latestCompleted('inspect-draft');
  const pack = latestCompleted('package');
  return `<div class="project-layout"><section class="panel"><div class="panel-head"><h2>整片预览</h2>${latest && !latest.current ? chip('旧版预览', 'warn') : ''}</div>
    ${player(latest?.result.video, '选片后点生成预览，即可检查整体节奏。')}
    <div class="actions gap">${button('生成 720p 预览', 'task', 'preview', 'primary')}${latest ? dl('下载预览', latest.result.video) : ''}</div></section><div class="stack">
    <section class="panel"><h2>剪映交接</h2><p class="hint gap">草稿按当前镜头顺序、入出点、音轨和字幕创建。精剪完成后，可导入剪映输出的成片复检。</p>
    <div class="actions gap">${button('生成剪映草稿', 'task', 'draft', 'primary')}${button('打包剪映素材', 'task', 'package')}${button('导入剪映成片', 'upload', 'master')}</div>
    ${draft ? `<p class="hint gap asset-name">${esc(draft.result.name)}<br>${esc(draft.result.path)}</p><div class="actions gap">${dl('查看草稿交接报告', draft.result.report)}${button('复制草稿名', 'copy-draft')}${button('读回时间线', 'task', 'inspect-draft')}${readback?.result.name === draft.result.name ? dl('下载时间线', readback.result.report) : ''}</div>` : ''}
    ${pack ? `<div class="actions gap">${dl('下载素材包', pack.result.package)}</div>` : ''}</section>
    <section class="panel"><h2>全片配乐</h2><div class="actions gap">${button(p.music ? '替换配乐' : '导入配乐', 'upload', 'music')}</div>
    ${p.music ? `<p class="hint gap">${esc(p.music.name)}</p><div class="player-box"><audio src="${file(p.music.asset)}" controls preload="none"></audio></div>` : '<p class="hint gap">配乐会在合片时按低音量叠加到对白下方。</p>'}</section></div></div>`;
}

function diagnosticLines(check) {
  const data = check.data ?? {};
  if (check.key === 'master' && check.state === 'failed') {
    const labels = {resolution: '分辨率', aspect: '画幅', fps: '帧率', constant_fps: '恒定帧率',
      stereo: '双声道', sample_rate: `48 kHz 采样率（当前 ${Number(data.audio?.sample_rate || 0) / 1000} kHz）`,
      duration: '成片时长', clean_decode: '完整解码'};
    const failed = Object.entries(data.checks || {}).filter(([, passed]) => !passed).map(([key]) => labels[key] || key);
    if (failed.length) return `<p class="hint">待处理 · ${failed.map(esc).join('、')}</p>`;
  }
  const notes = (check.listen||[]).map(t=>button('复听 '+t.toFixed(2)+' s','seek',t,'inline'));
  for (const marker of (data.seams ?? data.edges ?? []).filter(row => row.flags?.length)) {
    const at = Number(marker.cut_sec ?? marker.time_sec ?? marker.time_s ?? marker.t ?? 0);
    notes.push(button(`${at.toFixed(2)} s · ${marker.flags.join('，')}`, 'seek', String(at), 'inline'));
  }
  for (const entry of data.low_recall_lines ?? []) {
    const raw = entry.start_s ?? entry.start ?? entry.t0 ?? (Array.isArray(entry.time) ? entry.time[0] : entry.time);
    const at = Number(typeof raw === 'string' ? raw.split('-')[0] : raw);
    if (Number.isFinite(at)) notes.push(button(`${at.toFixed(2)} s · ${entry.expected ?? entry.ref ?? entry.text ?? '对白待核对'}`, 'seek', String(at), 'inline'));
  }
  return notes.length ? `<div class="actions">${notes.join('')}</div>` : '';
}

function qc() {
  const p = workspace.project;
  const best = workspace.jobs.find(j => ['master', '2k'].includes(j.kind) && j.state === 'completed' && j.current);
  const imported = W.currentMaster && (!best || best.rev<p.master.timeline_rev) ? p.master : null;
  const conformed = imported && workspace.jobs.find(j => j.kind === 'conform' && j.state === 'completed' && j.result.original === imported.asset);
  const target=conformed?.result?.video||imported?.asset||best?.result.video;
  const report = workspace.jobs.find(j => j.kind === 'qc' && j.current && j.state === 'completed' &&
    j.result.source===target);
  const old = latestCompleted('qc');
  const deliver = workspace.jobs.find(j=>j.kind==='archive'&&j.current&&j.state==='completed'&&j.result.master===target);
  const qcData = report?.result || old?.result;
  const mediaPath = conformed?.result?.video || report?.result.source || imported?.asset || best?.result.video || old?.result.source || p.master?.asset;
  return `<div class="project-layout"><section class="panel"><div class="panel-head"><h2>成片</h2>${p.master ? chip('已导入外部成片') : ''}</div>${player(mediaPath, '先导出本地成片，或导入剪映成片。')}
    <div class="actions gap">${button('导出 1080p', 'task', 'master', 'primary')}${button('导出 2K', 'task', '2k')}${button('导入成片', 'upload', 'master')}${best ? dl('下载成片', best.result.video) + dl('下载字幕', best.result.subtitles) : ''}</div></section>
    <section class="panel"><div class="panel-head"><h2>质检记录</h2>${qcData ? chip(report ? (qcData.passed ? '已执行项通过' : '有问题') : '旧版结果', report ? (qcData.passed ? 'good' : 'bad') : 'warn') : ''}</div>
    <div class="actions gap">${button('运行质检', 'task', 'qc', 'primary')}${button('归档交付', 'task', 'archive')}${imported?.audio && !conformed ? button('统一为 48 kHz 音频', 'task', 'conform') : ''}${conformed ? dl('下载 48 kHz 版', conformed.result.video) : ''}${qcData ? dl('汇总报告', qcData.report) : ''}${deliver ? dl('下载交付包', deliver.result.archive) : ''}</div><div class="gap">
    ${qcData ? qcData.checks.map(check => `<article class="report"><div class="row"><strong>${esc(check.label)}</strong>${chip(checkLabels[check.state], check.state === 'passed' ? 'good' : check.state === 'failed' ? 'bad' : '')}</div>${check.detail ? `<p class="hint">${esc(check.detail)}</p>` : ''}${diagnosticLines(check)}${check.file ? dl('报告', check.file) : ''}</article>`).join('') : '<p class="hint">质检结果会显示在这里，支持按镜头和切点回看。</p>'}</div></section></div>`;
}

function jobs() {
  const rows = workspace.jobs.map(job => {
    const tags = [job.episode,job.shot, job.variant, `r${job.rev}`, prettyDate(job.updated || job.created)].filter(Boolean).join(' · ');
    const tone = job.state === 'failed' ? 'bad' : job.state === 'completed' ? 'good' : 'warn';
    const result = job.result || {};
    return `<article class="job"><div class="row"><strong>${esc(job.title)}</strong>${chip(stateLabels[job.state], tone)}</div><p class="hint">${esc(tags)}</p><p>${esc(job.message)}</p>
    <div class="actions gap">${filmJobTools(job)}${queueControls(job)}${['remote', 'failed'].includes(job.state) && job.remote_id ? button('查结果', 'poll', job.id) : ''}${job.uncertain ? button('按任务编号续查', 'recover', job.id) : ''}${result.before?dl('修改前',result.before):''}${result.video ? dl(result.before?'修改后':'视频', result.video) : ''}${result.report ? dl('报告', result.report) : ''}${result.archive ? dl('交付包', result.archive) : ''}${result.package ? dl('素材包', result.package) : ''}</div></article>`;
  }).join('');
  return `<div class="wrap"><div class="topline"><span>${esc(workspace.project?.title || '工作台')}</span>${workspace.project ? button('回到项目', 'back-project', '', 'inline') : ''}</div>${P()?actions(btn('生成费用','costs'),btn('版本管理','versions')):''}<div class="head"><h1>任务记录 ${guideButton('jobs')}</h1><p>查看实际生成的文件、处理状态和可继续执行的任务。</p></div><section class="panel jobs-panel"><div id="jobs-content">${rows || '<p class="hint">打开项目并执行一个环节后，任务会出现在这里。</p>'}</div></section></div>`;
}

function downloadJson(body, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(body, null, 2)], {type: 'application/json'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}


const W=workspace, $=(sel,root=document)=>root.querySelector(sel), $$=(sel,root=document)=>[...root.querySelectorAll(sel)];
const popup=$('#popup'), P=()=>W.project, S=currentShot, A=()=>W.analysis, rowOf=s=>A().rows.find(r=>r.id===s.id);
const btn=button, primary=(name,a,v='')=>btn(name,a,v,'primary'), inline=(name,a,v='')=>btn(name,a,v,'inline');
const pair=(a,b)=>`<div class="pair">${a}${b}</div>`;
const num=(l,k,v,min=0,step=.001)=>input(l,k,v,'number',`step="${step}" min="${min}" required`);
const check=(l,k,v=false,x='')=>`<label class="toggle"><input type="checkbox" name="${k}" ${v?'checked':''} ${x}>${esc(l)}</label>`;
const hint=t=>`<p class="hint">${esc(t)}</p>`, actions=(...b)=>`<div class="actions gap">${b.join('')}</div>`;
const details=(title,body,open=false)=>`<details ${open?'open':''}><summary>${esc(title)}</summary>${body}</details>`;
const submit=(label,cls='primary')=>`<button class="btn ${cls}" type="submit">${esc(label)}</button>`;
const form=(id,body)=>`<form class="form" id="${id}">${body}</form>`;
const api=(action,data,id=P().id)=>request(`/api/p/${id}/${action}`,data);
const ms=n=>Math.round(1000*Number(n)), fields=f=>Object.fromEntries(new FormData(f));
const sec=(l,n,v)=>num(l,n,seconds(v)), dur=s=>picture(s)?s.end_ms-s.start_ms:s.length_ms;
const menus={}, forms={}, views={}, hooks=[], closer=[], drafts=new Map(), playheads=new Map(), folds=new Map();
const readLocal=(k,def={})=>{try{return JSON.parse(localStorage.getItem('yx:'+k))??def}catch{return def}};
const local=(k,v)=>localStorage.setItem('yx:'+k,JSON.stringify(v));
const icons={agent:'M5 5h14a2 2 0 012 2v9a2 2 0 01-2 2H9l-5 3v-3a2 2 0 01-2-2V7a2 2 0 012-2M12 2v3M7 10v2m5-2v2m5-2v2',paint:'M4 21l5-1L21 8l-5-5L4 15zM13 6l5 5M2 6h6M5 3v6',notes:'M13 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-8M18 2l4 4-11 11-5 1 1-5zM15 5l4 4',new:'M5 12h14M12 5v14',projects:'M3 6h7l2 2h9v12H3z M3 6V4h7l2 2h7',library:'M3 4h18v16H3z M3 16l5-5 4 4 3-3 6 6M15 8h1',jobs:'M4 6h1m4 0h11M4 12l2 2 4-5m2 3h8M4 18h1m4 0h11',help:'M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14',settings:'M4 7h6m4 0h6M4 17h10m4 0h2M10 5h4v4h-4zM14 15h4v4h-4z',collapse:'M3 4h18v16H3zM9 4v16',clip:'M9 12l6-6a3 3 0 0 1 4 4L9 20a5 5 0 0 1-7-7L13 2M7 15l8-8'};
const icon=k=>`<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
const navs={new:'新建项目',projects:'我的项目',agent:'导演 Agent',paint:'AI 绘图工作室',library:'素材库',jobs:'任务',notes:'随手记',help:'使用说明',settings:'设置',collapse:'收起侧栏'};
function guideButton(key){
  return "<button type=\"button\" class=\"btn guide-question\" aria-label=\"打开本页使用说明\" title=\"本页使用说明 (F1)\" data-action=\"help\" data-value=\""+esc(key)+'">？</button>';
}
function setupRail(){
  $('.brand span:last-child').textContent='Video Gog';
  $('.brand').title='Video Gog · 返回首页';
  $('.new-project').remove();
  $('.rail-links').innerHTML=Object.entries(navs).map(([k,l])=>`<button title="${l}" aria-label="${l}" data-nav="${k}" data-action="${k}">${icon(k)}<span>${l}</span>${k==='help'?'<kbd>F1</kbd>':''}</button>`).join('');
  $('[data-nav=help]').setAttribute('aria-keyshortcuts','F1');
  $('[data-nav=help]').title='使用说明 (F1)';
  const journal=$('[data-nav=notes]');
  journal.title='随手记 (Alt+N)';
  journal.setAttribute('aria-haspopup','dialog');
  journal.setAttribute('aria-keyshortcuts','Alt+N');
  journal.setAttribute('aria-controls','notebook');
  railMode(readLocal('compact',false));
}
function railMode(compact){
  $('.shell').classList.toggle('compact',compact);
  const toggle=$('[data-nav=collapse]');
  toggle.title=compact?'展开侧栏':'收起侧栏';
  toggle.setAttribute('aria-label',toggle.title);
  toggle.setAttribute('aria-expanded',String(!compact));
}
const dialogTools=closeAction=>`<div class="note-shortcuts"><button type="button" title="随手记 (Alt+N)" class="btn inline" data-action="notes">${icon('notes')}随手记</button>${inline('关闭',closeAction)}</div>`;
function pop(title,body,wide=false){
  popup.classList.toggle('wide',wide);
  popup.innerHTML=`<div class="row"><h2>${esc(title)}</h2>${dialogTools('close')}</div>${body}`;
  if(!popup.open)popup.showModal();
  restoreModal();
}
function showConflict(msg){
 if(W.page==='agent')return pop('版本冲突',hint(msg)+actions(btn('刷新并保留任务草稿','ag-refresh')));
 if(W.page==='paint')return pop('版本冲突',`<p class="notice">${esc(msg)}</p>${actions(btn('刷新并保留绘图草稿','pd-refresh'))}`);
 pop('版本冲突',`<p class="notice">${esc(msg)}</p>${actions(btn('查看新版本并保留草稿','reload'),btn('放弃本页草稿并重读','discard'))}`);
}
function saveView(){
  const key=main.dataset.key;
  if(!key)return;
  for(const f of $$('form[data-dirty]',main)){
    const values=$$('input:not([type=file]):not([type=password]),select,textarea',f).map((n,i)=>[n.name,i,n.value,n.checked,n.selectionStart,n.selectionEnd,n.dataset.mentions]);
    stash(f,key,values);
  }
  folds.set(key,$$('details',main).map(d=>d.open));
  for(const n of $$('video,audio',main)){if(n.readyState)playheads.set(key+n.src,n.currentTime);n.pause()}
}
function restoreView(key){
  main.dataset.key=key;
  $$('details',main).forEach((d,i)=>{if(folds.get(key)?.[i]!=null)d.open=folds.get(key)[i]});
  for(const f of $$('form',main)){
    const data=resumeDraft(f,key);
    if(f.id==='new-form')applyHomeMode(f,data);
    f.dataset.hash=JSON.stringify([...new FormData(f)].filter(([k,v])=>typeof v==='string'&&!/secret|password|^key$/i.test(k)));
    f.dataset.base=key==='home'||key.startsWith('service:')?0:P()?.rev??0;
    if(!data)continue;
    if(data.rev!==Number(f.dataset.base)){
      f.dataset.base=data.rev;
      f.dataset.hash=data.hash;
      f.insertAdjacentHTML('afterbegin',`<div class="notice">项目有新改动，草稿基于 r${data.rev}。${inline('核对差异','diff',f.id)} ${inline('舍弃此草稿','forget',f.id)}</div>`);
    }
    const nodes=$$('input:not([type=file]):not([type=password]),select,textarea',f);
    if(f.id==='shot-form'&&data.shared){restoreShared(f,data,nodes);continue}
    for(const [name,i,v,checked,a,b,refs] of data.values){
      const n=nodes[i];if(!n||n.name!==name)continue;
      n.value=v;n.checked=checked;
      if(a!=null)n.setSelectionRange(a,b);if(refs)n.dataset.mentions=refs;
    }
    f.dataset.dirty='1';
  }
  for(const n of $$('video,audio',main)){
    let t=playheads.get(key+n.src);
    if(t==null&&n.matches('#viewer'))t=S().start_ms/1000;
    if(t)n.currentTime=t;
  }
}
function clearForm(f){
  if(f){const key=f.dataset.draftKey||main.dataset.key;
    clearTimeout(pending.get(f));removeDraft(draftId(key,f));delete f.dataset.dirty
  }
}
function render(){
  if(W.page==='help')return;
  closeGuide();
  saveView();
  if(W.page==='project')matchScene();
  const key=W.page==='home'?'home':W.page==='project'?P().id+W.tab+W.shot:W.page==='settings'?'service:'+group+':'+selectedService:W.page+(P()?.id||'');
  if(W.page==='project'){
    const p=P();matchScene();const s=S();
    local(p.id,{tab:W.tab,shot:W.shot});local('last',p.id);
    history.replaceState(null,'','/?project='+p.id);
    const body=views[W.tab]();
    const open=W.drawer??readLocal('director',false);
    main.innerHTML=`<div class="wrap stage"><div class="row bread">${inline('‹ 工作台','home')}<div class="actions">${versionTools()}${inline('任务','jobs')}${guideButton(W.tab)}${btn('✦ AI 导演','director','','accent')}</div></div>
      <div class="row titlebar"><h1>${esc(p.title)}</h1><small>${p.shots.length} 镜　已选 ${p.shots.filter(picture).length} 镜　${p.ratio}　${p.fps} fps　·　r${p.rev}</small></div>
      <nav class="tabs">${stages.map(([id,l],i)=>`<button class="tab ${W.tab===id?'active':''}" data-action="tab" data-value="${id}"><b>0${i+1}</b>${l}</button>`).join('')}</nav>
      ${episodeBar()}
      ${W.missing?.length?`<div class="notice">素材缺失。请选择与原件校验值相同的文件。${W.missing.map(a=>btn('重新定位 '+a.name,'relink',a.sha256)).join('')}</div>`:''}
      <div class="desk ${open?'with-ai':''}"><div class="desk-body">${body}</div><aside id="director">${views.director?.()||''}</aside></div>
      <p class="page-foot">Video Gog · 本机项目 ${p.id}　${s?.id||''}　${W.jobs.filter(j=>['running','queued'].includes(j.state)).length} 项处理中　${inline('查看任务','jobs')}</p></div>`;
  }else{
    main.innerHTML=views[W.page]();
  }
  restoreView(key);
  updateRecent();
  const strip=$('.sequence');const active=$('.shot-button.active');if(strip&&active)strip.scrollLeft=Math.max(0,active.offsetLeft-strip.offsetLeft-strip.clientWidth/2+60);
  hooks.forEach(h=>h());
  refreshRailTitle();
}
async function openProject(id,tab,shot){
  const pos=readLocal(id);
  const result=await request('/api/p/'+id);
  W.shot=shot||pos.shot||'';loadProject(result);
  W.tab=tab||pos.tab||(P().shots.length?'shots':'brief');
  W.page='project';W.jobKey=jobKey(result);render();
}
function page(name){W.page=name;render();window.scrollTo(0,0)}
function goHome(){history.replaceState(null,'','/');page('home')}
async function edit(cmd,f=null){
  const rev=cmd.rev??(f?.dataset.base?Number(f.dataset.base):P().rev);
  const result=await api('patch',{...cmd,rev});
  clearForm(f);loadProject(result);popup.close();render();
}
async function enqueue(kind,extra={}){
  const s=S(),task={kind,rev:P().rev,...extra};
  if(['review','enhance','inspect-audio','detect','reframe','transcribe'].includes(kind))Object.assign(task,{shot:s.id,variant:s.selected});
  if(kind==='inspect-draft')task.source_job=latestCompleted('draft')?.id;
  const r=await api('task',task);
  toast('已加入任务 · '+r.id);await pollJobs(true);
  return r.id;
}
function jobKey(r){return r.project.rev+'|'+r.jobs.map(j=>j.id+j.state+j.message).join('|')}
async function pollJobs(force=false){
  if(!P()||W.busy&&!force||!['project','jobs'].includes(W.page))return;
  const id=P().id,r=await deltaView(id,force);
  if(!r||W.dragging||!['project','jobs'].includes(W.page))return;
  if(id!==P()?.id||W.busy&&!force)return;
  if(force||r.token!==W.token||jobKey(r)!==W.jobKey){
    if(!force&&(popup.open||dialog.open||$('#notebook').open||$('form[data-dirty]',main)||document.activeElement?.closest('form')||$$('video,audio',main).some(n=>!n.paused))){
      if(P().rev!==r.project.rev&&!$('.external',main))$('.bread',main)?.insertAdjacentHTML('beforeend',`<span class="external">有新版本 ${inline('核对','reload')}</span>`);
      return;
    }
    W.jobKey=jobKey(r);loadProject(r);render();
  }
}
function pick(kind,expected){
  W.upload={kind,expected,id:P().id,shot:S()?.id||'',rev:P().rev};
  picker.accept=['music','voice','effect','ambience'].includes(kind)?'audio/*,.flac,.wav': ['first','last','image'].includes(kind)?'image/jpeg,image/png,image/webp': kind==='restore_media'?'*/*':'video/*,.mkv';
  picker.value='';picker.click();
}
async function uploadFile(blob,{kind,expected,id,shot,rev}){
  const q=new URLSearchParams({kind,shot,name:blob.name,rev,sha256:expected||''});
  const result=await request(`/api/p/${id}/upload?${q}`,blob,true);
  if(P()?.id===id)loadProject(result);
}
Object.assign(menus,{
 home:goHome,new:()=>{goHome();$('#new-form textarea')?.focus()},open:id=>openProject(id),
 collapse:()=>{const compact=!$('.shell').classList.contains('compact');railMode(compact);local('compact',compact)},
 projects:async()=>{await refreshRecent();page('projects')},jobs:async()=>{if(!P()&&W.projects.length)await openProject(W.projects[0].id);page('jobs')},
 'back-project':()=>openProject(P().id,W.tab,W.shot),
 tab:t=>{W.tab=t;render();window.scrollTo(0,0)},close:()=>popup.close(),
 'add-shot':async()=>{await edit({op:'add_shot',episode:focusedEpisode()||'第 1 集'});W.shot=P().shots.at(-1).id;render()},
 'select-shot':v=>{W.shot=v;render()},'edit-shot':v=>{W.tab='shots';W.shot=v;render()},
 'pick-variant':v=>edit({op:'select',shot:S().id,variant:v}),
 detach:k=>edit({op:'detach',shot:S().id,kind:k}),move:v=>focusedEpisode()?moveInside(+v):edit({op:'move',shot:S().id,delta:+v}),
 upload:v=>pick(v),relink:h=>pick('restore_media',h),
 task:k=>enqueue(k),poll:async id=>{await api('poll',{job:id});await pollJobs(true)},
 recover:async id=>{const remote_id=prompt('填写服务端已有任务编号');if(remote_id){await api('poll',{job:id,remote_id});await pollJobs(true)}},
 'project-card':()=>downloadJson(P(),P().title+'.json'),
 'shot-card':async()=>downloadJson(await api('shot-card?shot='+S().id),S().id+'-镜头卡.json'),
 'copy-draft':async()=>{await navigator.clipboard.writeText(latestCompleted('draft').result.name);toast('草稿名已复制')},
 seek:v=>{const n=$('video',main);if(n){n.currentTime=+v;n.focus()}},
 director:()=>{const open=$('.desk').classList.toggle('with-ai');W.drawer=open;local('director',open);refreshRailTitle()},
 reload:async()=>{popup.close();await pollJobs(true)},discard:async()=>{$$('form',main).forEach(clearForm);await menus.reload()},
 forget:id=>{const f=$('#'+id);if(popup.contains(f)){clearForm(f);popup.close();menus['project-options']();return}clearForm(f);render()},
 diff:id=>{const f=$('#'+id);pop('草稿与最新内容',`<p>左边是当前草稿，右边是项目保存值。</p>${Object.entries(fields(f)).filter(([k,v])=>String(v)!==String((id==='brief-form'?P():S())?.[k])).map(([k,v])=>`<p class="notice">${esc(k)}　${esc(v)} ↔ ${esc((id==='brief-form'?P():S())?.[k])}</p>`).join('')}${btn('重新核对后以当前版本编辑','rebase',id)}`)},
 rebase:id=>{const f=$('#'+id);f.dataset.base=P().rev;popup.close();f.querySelector('.notice')?.remove();stash(f,main.dataset.key)},
});
views.jobs=jobs;
views.timeline=timeline;views.qc=qc;
