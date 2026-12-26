"""Local environment, asset usage, and confirmed-vs-estimated video charges."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import shutil, sys, subprocess, re, importlib.util
import media,studio,tasks,project_store as db

def environment():
    data=[]
    def mark(name,ok,description):
        data.append(dict(name=name,ok=bool(ok),detail=description))
    def run(args):
        try:
            r=subprocess.run(args,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=20 if args[0]==media.PYTHON else 6,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if r.returncode==0:return r.stdout.strip()
        except (OSError,subprocess.TimeoutExpired):pass
        return ''
    mark('Python',media.PYTHON.is_file(),sys.version.split()[0]+(' · 随安装包提供' if media.PYTHON.parent==db.ROOT/'python' else ' · 自定义环境'))
    for name,exe in [('FFmpeg',media.FFMPEG),('FFprobe',media.FFPROBE)]:
        v=run([exe,'-version'])
        mark(name,v,v.splitlines()[0][:88] if v else '请从开始菜单打开 Video Gog 媒体组件，或设置 VIDEOGOG_MEDIA_DIR。')
    gpu=run(['nvidia-smi','--query-gpu=name,memory.free','--format=csv,noheader'])
    mark('NVIDIA 显卡与可用显存',gpu,gpu or '未读到显卡信息，可继续使用 CPU 导出。')
    cuda=run([media.PYTHON,'-B','-c','import torch; print(torch.version.cuda if torch.cuda.is_available() else "")'])
    mark('PyTorch CUDA',cuda,('运行库 '+cuda) if cuda else '当前无法确认 GPU 加速，仍可进行普通剪辑。')
    modeldir=media.RUNTIME/'models'
    for name,ok in [('RIFE 插帧',any((modeldir/'Practical-RIFE-v4.25').rglob('*.pkl'))),('SPAN 超分',(modeldir/'2xNomosUni_span_multijpg.pth').is_file()),
        ('Whisper 转写',importlib.util.find_spec('faster_whisper') and any((Path.home()/'.cache/huggingface/hub').glob('models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots/*/model.bin')))]:
        mark(name,ok,'已找到本地模型文件' if ok else '未检测到依赖或模型文件')
    free=shutil.disk_usage(db.DATA).free/1024**3
    mark('项目盘剩余空间',free>=10,'%.2f GB'%free+(' · 建议导出长片前先预留空间。' if free<10 else ''))
    return dict(rows=data)

def inventory(pid):
    p=db.get(pid);use=defaultdict(set);names={};sha={}
    def add(rel,where=None,name='',digest=None):
        if not rel:return
        if where:use[rel].add(where)
        names.setdefault(rel,name or Path(rel).name)
        if digest:sha[rel]=digest
    def item(a,where):
        if a:add(a['asset'],where,a.get('name'),a.get('sha256'))
    for k,title in [('music','配乐'),('master','母片'),('ambience','环境音'),('effect','音效')]:item(p.get(k),title)
    for m in p.get('models',[]):item(m,'三维资产库')
    for a in p['catalog']:
        add(a.get('image'),('素材库 / '+a['name']) if a.get('kind')!='参考图' else None,a['name'],a.get('sha256'))
    for s in p['shots']:
        for a in s['variants']:item(a,s['id']+' / '+a['id'])
        for k,label in [('first','首帧'),('last','尾帧'),('voice','对白')]:item(s.get(k),s['id']+' / '+label)
        for r in s['refs']:
            a=studio.resolve(p,r) or {}
            add(a.get('image'),s['id']+' / 参考',a.get('name',''),a.get('sha256'))
    assets=db.file_path(pid,'assets')
    if assets.is_dir():
        for f in assets.iterdir():
            if not f.is_file() or f.is_symlink():continue
            if f.suffix=='.jpg' and any(f.with_suffix(s).exists() for s in db.VIDEO):continue
            rel='assets/'+f.name
            add(rel)
    rows=[];groups=defaultdict(list)
    for rel,name in names.items():
        f=db.file_path(pid,rel)
        found=f.is_file()
        digest=sha.get(rel) or (db.file_digest(f) if found else '')
        if digest:groups[digest].append(rel)
        rows.append(dict(path=rel,name=name,refs=sorted(use[rel]),size=f.stat().st_size if found else 0,
             missing=not found,sha=sha.get(rel,''),digest=digest))
    for r in rows:r['copies']=len(groups[r.pop('digest')])
    return dict(rows=rows)

def cost(pid,c=None):
    with db.LOCK:
        p=db.get(pid);jobs=[j for j in tasks.read_jobs(pid) if j['kind']=='generate']
        f=db.file_path(pid,'charges.json')
        amounts=db.read_json(f,{})
        if c is not None:
            studio.check_rev(p,c)
            j=next((j for j in jobs if j['id']==c.get('job')),None)
            if not j or j.get('mock'):raise db.UserError('只能核对非 Mock 视频任务。')
            value=str(c.get('amount','')).strip()
            if value and not re.fullmatch(r'\d{1,8}(?:\.\d{1,4})?',value):raise db.UserError('请填写非负金额，最多四位小数。')
            if amounts.get(j['id'],'')!=c.get('previous',''):raise db.Conflict('金额已经变化，请重新读取。')
            if value:amounts[j['id']]=value
            else:amounts.pop(j['id'],None)
            db.write_json(f,amounts)
        rows=[]
        for j in reversed(jobs):
            batch=j.get('batch') or {}
            meta=j.get('snapshot') or {}
            mock=bool(j.get('mock') or (meta.get('parameters') or {}).get('protocol')=='Mock')
            rate=str(batch.get('price') or '')
            est=Decimal(0) if mock else Decimal(rate)*Decimal(str(j['seconds'])) if rate and j.get('seconds') is not None else None
            rows.append(dict(id=j['id'],shot=j.get('shot') or '未分镜',episode=meta.get('episode') or '未分集',
                state=j['state'],time=j['created'],mock=mock,actual='0' if mock else amounts.get(j['id'],''),
                sent=bool(j.get('attempted') or j.get('remote_id') or j['state'] in ('remote','completed')),
                estimate=str(est.quantize(Decimal('.0001'),rounding=ROUND_HALF_UP)) if est is not None else ''))
        return dict(rows=rows)
