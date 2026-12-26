"""Local SAPI audition, combined screening exports and copy-on-import shared assets."""
from pathlib import Path
import base64,html,subprocess,os,shutil,json,zipfile
from copy import deepcopy
import project_store as db
import studio,media,filmset
from project_store import UserError

def voices(rows=None,folder=None):
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    code=r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$s=New-Object -ComObject SAPI.SpVoice
$all=$s.GetVoices()
if($env:VG_VOICE_JOB -eq 'render'){
 $rows=Get-Content -Encoding UTF8 -LiteralPath 'dialogue.json' -Raw | ConvertFrom-Json
 foreach($r in $rows){
  $target=Join-Path -Path (Get-Location).Path -ChildPath ($r.id+'.wav')
  $file=New-Object -ComObject SAPI.SpFileStream
  $file.Format.Type=22
  $file.Open($target,3,$false)
  try{
   $s.AudioOutputStream=$file
   $s.Voice=$all.Item([int]$r.voice)
   $s.Rate=[int]$r.rate
   [void]$s.Speak([string]$r.line,16)
  }finally{$file.Close()}
 }
}else{
 $names=@()
 for($i=0;$i -lt $all.Count;$i++){$names+=$all.Item($i).GetDescription()}
 ConvertTo-Json -InputObject $names -Compress
}
"""
    if rows:db.write_json(folder/'dialogue.json',rows)
    try:
        p=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(code.encode('utf-16le')).decode()],
         cwd=folder or ps.parent,env=dict(os.environ,VG_VOICE_JOB='render' if rows else 'list'),timeout=360 if rows else 12,
         creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,capture_output=True,check=True)
        return [] if rows else json.loads(p.stdout.decode('utf-8-sig'))
    except Exception as e:raise UserError('无法使用 Windows 本机语音。请检查语音包或导入录音。') from e

def prepare(p,c):
    if c['kind']=='screening':
        import tasks
        source=c.get('source','auto')
        if source!='auto':
            j=tasks.find_job(p['id'],source)
            if j['kind'] not in ('master','2k','animatic','preview') or j['state']!='completed' or not tasks.is_current(p,j):
                raise UserError('请选择与项目一致的最新导出。')
        if not p['shots']:raise UserError('请先建立分镜。')
        wait=c.get('waitFor',[])
        if not isinstance(wait,list) or len(wait)>40:raise UserError('请核对待合成列表。')
        return dict(source=source,waitFor=wait,comparison=db.digest([source,wait]))
    items=c.get('items',[])
    if not 1<=len(items)<=160:raise UserError('每批选择 1 到 160 镜。')
    names=voices();rows=[]
    for i,a in enumerate(items):
        s=db.shot_for(p,a['shot'])
        if studio.protected(s):raise UserError('已保护镜头请取消勾选。')
        voice=db.integer(a['voice'],0,len(names)-1,'发音人')
        line=db.text(a['line'],500)
        if not line:raise UserError('已勾选的镜头需要填写对白。')
        rows.append(dict(id='V%03d'%i,shot=s['id'],line=line,voice=voice,name=names[voice],rate=db.integer(a['rate'],-6,6,'语速'),length=studio.length(s)))
    return dict(items=rows,comparison=db.digest(rows))
def render(p,j,folder,progress):
    if j['kind']=='narration':
        progress('使用 Windows 离线语音合成对白')
        voices(j['items'],folder)
        rows=[]
        for a in j['items']:
            path=folder/(a['id']+'.wav')
            info=media.attachment_info(path,'voice')
            rows.append(dict(**a,asset=media.relative(p,path),duration=info['duration_ms'],sha=db.file_digest(path)))
        return dict(lines=rows)
    import tasks,rehearsal
    if j['source']=='auto':
        current=tasks.view_jobs(p['id'],p)
        for jid in j.get('waitFor',[]):
            a=next((a for a in current if a['id']==jid),None)
            if not a or a['kind']!='blender' or a['state']!='completed' or not a['current']:
                raise UserError('部分 Blender 任务未完成或版本已过期。请先检查本批任务。')
        for s in p['shots']:
            if db.active_variant(s):continue
            take=next((a for a in current if a['kind']=='blender' and a['shot']==s['id'] and a['state']=='completed' and a['current'] and a['result'].get('video')),None)
            exact=next((a for a in current if a['id'] in j.get('waitFor',[]) and a.get('shot')==s['id']),None)
            if exact:take=exact if exact['result'].get('video') else None
            latest=exact or next((a for a in current if a['kind']=='blender' and a['shot']==s['id'] and a['state']=='completed' and a['current']),None)
            if not take and latest:
                still=latest['result']['stills']
                s.update(layout={'asset':still[len(still)//2]['image']},first=None,last=None)
            if take:
                clip=take['result']['video']
                s['variants'].append(dict(id='local-blender',name='动作预演',asset=clip,audio=False,sha256=db.file_digest(db.file_path(p['id'],clip)),duration_ms=s['length_ms']))
                s.update(selected='local-blender',start_ms=0,end_ms=s['length_ms'])
        video=rehearsal.animatic(p,folder,progress)['video']
        kind='animatic'
    else:
        task=tasks.find_job(p['id'],j['source']);video=task['result']['video'];kind=task['kind']
    title=html.escape(p['title']);rows=[];start=0
    for n,s in enumerate(p['shots']):
        dur=max(1,round(studio.length(s)/1000*p['fps']))
        rows.append(f'<button type="button" data-time="{start/p["fps"]:.5f}"><small>{start//p["fps"]//60:02d}:{start//p["fps"]%60:02d}</small>　{html.escape(s["id"])} · {html.escape(s["title"])}</button>')
        start+=dur
    badge='分镜预演 · 非成片' if kind=='animatic' else '剪辑预览' if kind=='preview' else '成片'
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>"""+title+"""</title><style>body{max-width:1240px;margin:5vh auto;background:#0b1f24;color:#eef2e7;padding:0 5%;font:16px system-ui}small{color:#79d7bf}
main{display:grid;grid-template-columns:minmax(0,3fr) minmax(230px,1fr);gap:24px}video{width:100%;max-height:76vh;background:#071517;border-radius:12px}aside{overflow:auto;max-height:76vh}
button{display:block;font:inherit;padding:16px;background:none;border:0;border-bottom:1px solid #214448;color:inherit;width:100%;text-align:left;cursor:pointer}button.on,button:hover{background:#194f4a}
@media(max-width:720px){main{grid-template-columns:1fr}}</style><body><small>VIDEO GOG　 / 　"""+badge+"""</small><h1>"""+title+"""</h1><main><video controls playsinline preload="metadata" src="film.mp4"></video><aside>"""+''.join(rows)+"""</aside></main>
<script>const v=document.querySelector('video'),a=[...document.querySelectorAll('button')];for(const b of a)b.onclick=()=>{v.currentTime=+b.dataset.time;v.play()};v.ontimeupdate=()=>{const c=a.filter(b=>+b.dataset.time<=v.currentTime).pop();for(const b of a)b.classList.toggle('on',b===c)}</script></body></html>"""
    progress('打包独立播放器和影片')
    out=folder/'本地展映.zip'
    with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED,allowZip64=True) as z:
        z.writestr('index.html',doc);z.write(db.file_path(p['id'],video),'film.mp4')
    return dict(video=video,archive=media.relative(p,out))

def apply_voice(p,c):
    import tasks
    j=tasks.find_job(p['id'],c['job'])
    if j['kind']!='narration' or j['state']!='completed' or not c['ids']:raise UserError('请先选择对白候选。')
    for sid in c['ids']:
        s=db.shot_for(p,sid);a=next((a for a in j['result']['lines'] if a['shot']==sid),None)
        if studio.protected(s) or not a:raise UserError('镜头已保护或对白已失效。')
        path=db.file_path(p['id'],a['asset'])
        if path.suffix.lower()!='.wav' or db.file_digest(path)!=a['sha']:raise UserError('对白文件已有变化，请重新生成。')
        file='assets/'+a['sha']+'.wav';dst=db.file_path(p['id'],file);dst.parent.mkdir(exist_ok=True)
        if not dst.is_file():shutil.copyfile(path,dst)
        s.update(voice=dict(name='本机对白 · '+sid,asset=file,sha256=a['sha'],**media.attachment_info(dst,'voice')),
                 voice_trim_ms=0,voice_end_ms=0,voice_offset_ms=0)

def reuse(pid,c):
    with db.LOCK:
        p=db.get(pid);source=db.get(c['source'])
        if source['id']==pid:raise UserError('请选择另一个项目。')
        entries=[('model',a) for a in source.get('models',[])]+[('art',a) for a in source['catalog'] if a.get('kind') in ('人物','造型','场景','道具','参考图')]
        if c['op']=='shared':
            return dict(rev=source['rev'],entries=[dict(n=i,name=a['name'],kind=a.get('kind','3D / 动作'),version=a.get('version',1)) for i,(k,a) in enumerate(entries)])
        studio.check_rev(p,c);studio.check_rev(source,{'rev':c['sourceRev']})
        if not 1<=len(c['ids'])<=80:raise UserError('请选择 1 至 80 份资产。')
        for idx in c['ids']:
            typ,a=entries[db.integer(idx,0,len(entries)-1,'素材')]
            file=a.get('asset') if typ=='model' else a.get('image')
            if file:
                if not file.startswith('assets/') or Path(file).suffix.lower() not in db.IMAGE|filmset.FORMATS:raise UserError('只复用项目图片与三维文件。')
                src=db.file_path(source['id'],file);dst=db.file_path(pid,file)
                if not src.is_file() or db.file_digest(src)!=a.get('sha256'):raise UserError('原始素材已变，请核对。')
                dst.parent.mkdir(exist_ok=True)
                if not dst.exists():shutil.copyfile(src,dst)
            if typ=='model':
                if not any(m['id']==a['id'] for m in p.get('models',[])):p.setdefault('models',[]).append(deepcopy(a))
            else:
                fields={k:a[k] for k in ('image','sha256','detail','age','voice','style') if k in a and isinstance(a[k],str)}
                studio.asset(p,a['kind'],a['name'],**fields)
        studio.record(p,dict(op='跨项目导入资产'));db.save(p,'media')
        return dict(ok=True)
