"""Local checked snapshots. Restore to a fresh project, never replace an active one."""
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile,ZIP_STORED
import hashlib
import json
import re
import shutil

import project_store as db
import studio
import tasks

ROOT=db.DATA/'backups'


def entries():
    return [dict(id=x.stem,size=x.stat().st_size,**db.read_json(x.with_suffix('.json'),{}))
            for x in sorted(ROOT.glob('*.zip'),key=lambda p:p.stat().st_mtime,reverse=True)
            if re.fullmatch('[0-9a-f]{16}',x.stem) and x.with_suffix('.json').is_file()]


def idle(pid):
    import artdesk,agent
    agent.free(pid)
    if pid in artdesk.ACTIVE.values():raise db.UserError('绘图进行中，请等待结果入库后再维护项目。')
    if any(j['state'] in ('queued','running') for j in tasks.read_jobs(pid)):
        raise db.UserError('请等本地任务结束，再执行维护。')


def backup(pid,c):
    with db.LOCK:
        p=db.get(pid)
        studio.check_rev(p,c)
        idle(pid)
        d=db.project_dir(pid)
        needed={a['asset'] for a in studio.all_files(p)}
        for rel in needed:
            if not db.file_path(pid,rel).is_file(): raise db.UserError('先重新定位缺失素材。')
        files=[]
        for x in d.rglob('*'):
            name=x.relative_to(d).as_posix()
            if not x.is_file() or x.is_symlink() or x.resolve()!=x or 'segments' in x.parts: continue
            if name.startswith(('assets/','runs/','agent/')) or name in ('project.json','jobs.json','before-v2.json','mock-requests.json','history-0.vgz','history-1.vgz','charges.json','paint-status.json'):
                files.append((name,x))
        ROOT.mkdir(parents=True,exist_ok=True)
        token=uuid4().hex[:16]
        path=ROOT/(token+'.partial')
        if shutil.disk_usage(ROOT).free<sum(x.stat().st_size for _,x in files)+5000000:
            raise db.UserError('备份盘可用空间不足。')
        hashes={}
        try:
            with ZipFile(path,'w',ZIP_STORED,allowZip64=True) as z:
                for name,x in files:
                    hashes[name]=db.file_digest(x)
                    z.write(x,name)
                z.writestr('manifest.json',json.dumps(hashes))
            with ZipFile(path) as z:
                if z.testzip(): raise db.UserError('备份写入后校验失败。')
            path.replace(path.with_suffix('.zip'))
            db.write_json(path.with_suffix('.json'),dict(title=p['title'],created=db.timestamp(),rev=p['rev'],project=pid,
                        sha256=db.file_digest(path.with_suffix('.zip'))))
        finally: path.unlink(missing_ok=True)
        return dict(id=token,count=len(files))


def restore(c,source_project=None,title=None):
    token=c.get('id','')
    if not re.fullmatch('[0-9a-f]{16}',token): raise db.UserError('无效备份。')
    meta=db.read_json(ROOT/(token+'.json'))
    path=ROOT/(token+'.zip')
    if not meta or not path.is_file() or path.is_symlink() or db.file_digest(path)!=meta['sha256']:
        raise db.UserError('备份缺失或校验失败，原工程未更改。')
    pid='p-'+uuid4().hex[:12]
    target=db.project_dir(pid)
    tmp=db.DATA/('restore-'+uuid4().hex)
    tmp.mkdir()
    try:
        with ZipFile(path) as z:
            hashes=json.loads(z.read('manifest.json'))
            if sum(x.file_size for x in z.infolist())+5000000>shutil.disk_usage(tmp).free:
                raise db.UserError('空间不足。')
            for name,sha in hashes.items():
                dest=(tmp/name).resolve()
                if not dest.is_relative_to(tmp) or ':' in name or '\\' in name or '..' in Path(name).parts:
                    raise db.UserError('备份路径异常。')
                dest.parent.mkdir(exist_ok=True,parents=True)
                with z.open(name) as source,dest.open('xb') as sink: shutil.copyfileobj(source,sink)
                if db.file_digest(dest)!=sha: raise db.UserError('备份中文件损坏。')
        p=db.read_json(tmp/'project.json')
        if p['schema'] not in (1,2) or p['id']!=meta['project']: raise db.UserError('项目格式或编号不匹配。')
        if source_project is not None:
            source_project.update(rev=p['rev'],next_shot=max(p['next_shot'],source_project['next_shot']))
            p=source_project
            # A fork begins a new edit chain. Keep named versions but never undo into another branch.
            import versions
            for index in (0,1):
                journal=tmp/('history-%s.vgz'%index)
                if not journal.exists():continue
                with versions.gzip.open(journal,'rt',encoding='utf8') as f:hist=json.load(f)
                hist['undo']=[];hist['redo']=[]
                with versions.gzip.open(journal,'wt',encoding='utf8') as f:json.dump(hist,f,ensure_ascii=False)
        for a in studio.all_files(p):
            x=(tmp/a['asset']).resolve()
            if not x.is_relative_to(tmp) or not x.is_file() or (a.get('sha256') and db.file_digest(x)!=a['sha256']):
                raise db.UserError('备份素材引用不完整。')
        p.update(id=pid,title=title or (p['title'][:78]+' · 恢复副本'),updated=db.timestamp())
        db.write_json(tmp/'project.json',p)
        jobs=db.read_json(tmp/'jobs.json',[])
        for j in jobs:
            if source_project is not None:j.update(restored_receipt=True)
            if j['state']=='scheduled': j.update(state='cancelled',restored_receipt=True,message='副本不会重发排程')
            if j.get('remote_id') or j.get('uncertain'):
                j['restored_receipt']=True
        db.write_json(tmp/'jobs.json',jobs)
        for plan_file in tmp.glob('runs/*/逐镜剪辑工程.json'):
            plan=db.read_json(plan_file)
            for row in plan: row['path']=str(target/'assets'/Path(row['path']).name)
            db.write_json(plan_file,plan)
        target.parent.mkdir(exist_ok=True,parents=True)
        tmp.rename(target)
        return dict(id=pid,verified=len(hashes))
    finally:
        if tmp.exists() and tmp.resolve().parent==db.DATA and tmp.name.startswith('restore-'):
            shutil.rmtree(tmp)


def cache(pid,c):
    with db.LOCK:
        p=db.get(pid)
        studio.check_rev(p,c)
        idle(pid)
        root=db.project_dir(pid)
        refs={a['asset'] for a in studio.all_files(p)}
        candidates={db.file_path(pid,v['asset']).with_suffix('.jpg') for s in p['shots'] for v in s['variants']}
        paths=[x for x in candidates if x.is_file() and not x.is_symlink() and x.parent==root/'assets' and
               re.fullmatch('[0-9a-f]{64}.jpg',x.name) and x.relative_to(root).as_posix() not in refs]
        paths.extend(x for x in db.file_path(pid,'cache/thumbs').glob('*.jpg') if x.is_file() and not x.is_symlink() and re.fullmatch('[0-9a-f]{64}.jpg',x.name))
        info=dict(files=len(paths),bytes=sum(x.stat().st_size for x in paths))
        if c.get('confirm')==db.digest(info):
            for x in paths: x.unlink()
            return dict(**info,cleared=True)
        return dict(**info,token=db.digest(info))
