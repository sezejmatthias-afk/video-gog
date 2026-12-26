"""Reopen portable timelines as independent projects. Never extract user-provided paths."""
import re,zipfile,json,shutil,tempfile
from pathlib import Path
from uuid import uuid4
import project_store as db,studio,reel_media as rm,cutting
from agcontext import need,integer,text

def receive(src,n):
    need(0<n<=2*1024**3,'仅支持不超过 2 GB 的 Video Gog 剪辑包。')
    with tempfile.TemporaryFile() as out:
        while n:
            chunk=src.read(min(n,1024**2))
            need(chunk,'上传中断。')
            n-=len(chunk);out.write(chunk)
        out.seek(0)
        return restore(out)

def restore(f):
    pid='p-'+uuid4().hex[:12];dest=db.project_dir(pid)
    dest.mkdir(parents=True)
    try:
        with zipfile.ZipFile(f) as z,tempfile.TemporaryDirectory(dir=dest) as tmp:
            n=z.namelist()
            need(len(n)==len(set(n))<=650 and sum(x.file_size for x in z.infolist())<=2*1024**3 and z.getinfo('project.json').file_size<8000000,'包内文件过大或重复。')
            need(all(x in ('timeline.json','subtitles.srt','project.json','README.txt') or re.fullmatch(r'assets/[a-f0-9]{64}\.[a-z0-9]{2,5}',x) for x in n),'工程内含未知条目。')
            obj=json.loads(z.read('project.json'))
            need(0<len(obj['shots'])<=300 and obj['ratio'] in db.RATIOS and obj['fps'] in db.FPS,'请检查工程画幅、帧率和镜头数量。')
            p=dict(id=pid,schema=2,rev=0,shots=[],next_shot=1,master=None,music=None,fps=obj['fps'],ratio=obj['ratio'],ai_label=bool(obj.get('ai_label')),title=text(obj['title'],90)+' · 回导')
            for k,limit in dict(script=50000,brief=8000,style=3000,cast=8000).items():p[k]=text(obj.get(k,''),limit)
            studio.prepare(p,dict(mode='manual',target_ms=obj['target_ms'],ratio=p['ratio']))
            def get(x,kind):
                key=x['asset'];d=Path(key)
                need(key in n and key.startswith('assets/') and d.suffix in db.KINDS[kind] and d.stem==x.get('sha256',d.stem),'素材类型、路径或摘要不符。')
                file=Path(tmp)/d.name
                if not file.exists():
                    with z.open(key) as src,file.open('wb') as out:shutil.copyfileobj(src,out)
                    need(db.file_digest(file)==d.stem,'素材校验失败。')
                return file
            catalog={}
            for old in obj.get('catalog',[])[:300]:
                a=studio.asset(p,text(old['kind'],40),text(old['name'],130),detail=text(old.get('detail',''),4000))
                if old.get('image'):
                    img=rm.asset(p,get(dict(asset=old['image']),'image'),'参考图')
                    a.update(image=img['asset'],sha256=img['sha256'])
                catalog[old['id']]=a
            seen=set()
            for old in obj['shots']:
                sid=old['id']
                need(re.fullmatch(r'S[0-9]{2,6}',sid) and sid not in seen,'镜号无效。')
                seen.add(sid);s=studio.add(p);s['id']=sid
                for k,limit in {**db.SHOT_TEXT,**dict(camera=500,episode=80,scene_no=100,speaker=100,sound=600,image_prompt=12000,video_prompt=32000,prop_in=400,prop_out=400)}.items():s[k]=text(old.get(k,''),limit)
                s['refs']=[studio.ref(catalog[x['id']]) for x in old.get('refs',[]) if x['id'] in catalog][:16]
                v=next(x for x in old['variants'] if x['id']==old['selected'])
                new=rm.bind(p,s,get(v,'video'),'工程回导',pid)
                for line in old.get('lines',[]):
                    if line.get('variant')!=v['id']:continue
                    lo=integer(line['start'],0,new['duration_ms']-1,'台词入点')
                    hi=integer(line['end'],lo+1,new['duration_ms'],'台词出点')
                    s['lines'].append(dict(id=uuid4().hex[:10],variant=new['id'],start=lo,end=hi,speaker=text(line['speaker'],100),text=text(line['text'],1000)))
                for k in ('voice','first','last'):
                    if old.get(k):s[k]=rm.asset(p,get(old[k],k),k)
                for k in ('start_ms','end_ms','caption_start_ms','caption_end_ms','voice_offset_ms','voice_trim_ms','voice_end_ms'):
                    s[k]=integer(old.get(k,0),0,3600000,'剪辑区间')
                need(s['start_ms']<s['end_ms']<=new['duration_ms'],'镜头入出点无效。')
                for k in ('locked','approved','mute','reelFade'):s[k]=bool(old.get(k))
            p['next_shot']=max(int(s[1:]) for s in seen)+1
            for k in ('music','ambience','effect'):
                if obj.get(k):p[k]=rm.asset(p,get(obj[k],k),k)
            cutting.mix(p,dict(fields=obj.get('mix',{})))
            rm.verify_inputs(p)
        with db.LOCK:return db.save(p)
    except Exception as exc:
        if not db.project_file(pid).exists() and dest==db.project_dir(pid):shutil.rmtree(dest,ignore_errors=True)
        if isinstance(exc,db.UserError):raise
        raise db.UserError('剪辑包不完整或格式不支持，未改动现有项目。') from None
