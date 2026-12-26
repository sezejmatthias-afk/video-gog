"""Local revision tokens, incremental view updates and content-addressed thumbnails."""
from pathlib import Path
import threading
import os
import uuid
from functools import lru_cache
import project_store as db
import studio, tasks, media


def info(f):
    try:
        s=f.stat()
        return [s.st_mtime_ns,s.st_size,s.st_ino]
    except FileNotFoundError: return []


def token(pid):
    return db.digest([info(db.project_file(pid)),info(tasks.jobs_file(pid)),info(db.project_dir(pid)/'assets')])


def summary(p):
    files={}
    def exists(path):
        if path not in files: files[path]=db.file_path(p['id'],path).is_file()
        return files[path]
    for s in p['shots']:
        for v in s['variants']:
            rel=Path(v['asset']).with_suffix('.jpg').as_posix()
            v['poster']=rel if exists(rel) else None
    return dict(analysis=studio.analysis(p),current_master=studio.current_master(p),
                missing=[a for a in studio.all_files(p) if not exists(a['asset'])])


def response(pid,known=None):
    known=known or {}
    with db.LOCK:
        mark=token(pid)
        if mark==known.get('token'): return {'same':True}
        p=db.get(pid)
        jobs=tasks.view_jobs(pid,p)
        extras=summary(p)
    previous=known.get('hashes',{})
    hashes={}
    for prefix,rows in [('s',p.pop('shots')),('j',jobs)]:
        hashes[prefix]={r['id']:db.digest(r) for r in rows}
        if known:
            extras[prefix]=[r for r in rows if hashes[prefix][r['id']]!=previous.get(prefix,{}).get(r['id'])]
        elif prefix=='s': p['shots']=rows
    hashes['p']=db.digest({k:v for k,v in p.items() if k!='shots'})
    if not known or hashes['p']!=previous.get('p'): extras['project']=p
    if not known: extras['jobs']=jobs
    return dict(**extras,token=mark,hashes=hashes)


THUMB=threading.BoundedSemaphore(2)
def thumb(pid,sid,vid,at):
    p=db.get(pid)
    s=db.shot_for(p,sid)
    v=next((item for item in s['variants'] if item['id']==vid),None)
    if not v or not 0<=at<v['duration_ms']: raise db.UserError('画面位置无效。')
    src=db.file_path(pid,v['asset'])
    if not src.is_file(): raise db.UserError('需要先找回源文件。')
    folder=db.file_path(pid,'cache/thumbs')
    out=folder/(db.digest([v['asset'],info(src),at,3])+'.jpg')
    if out.is_file(): return out
    with THUMB:
        if out.is_file(): return out
        folder.mkdir(exist_ok=True,parents=True)
        temp=folder/(uuid.uuid4().hex+'.tmp.jpg')
        try:
            media.run([media.FFMPEG,'-hide_banner','-loglevel','error','-ss',str(at/1000),'-i',src,
                       '-frames:v','1','-vf','scale=240:-2:out_range=full,format=yuvj420p','-threads','1',temp],timeout=20)
            if not temp.exists(): raise db.UserError('此处未解码到画面。')
            if not out.exists(): temp.replace(out)
        finally:
            temp.unlink(missing_ok=True)
        pictures=list(folder.glob('?'*64+'.jpg'))
        if len(pictures)>500:
            for f in sorted(pictures,key=info)[:60]:
                try: f.unlink(missing_ok=True)
                except OSError: pass
    return out
