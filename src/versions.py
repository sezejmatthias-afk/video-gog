"""Revision-keyed history. Publish a new journal slot before the project pointer."""
import gzip, json, os, tempfile
from copy import deepcopy
from uuid import uuid4
import project_store as db
import studio

LIMIT=30
def slot(p):
    return db.file_path(p['id'], 'history-%d.vgz'%(p['rev']%2))

def load(p):
    f=slot(p)
    if f.is_file():
        try:
            with gzip.open(f,'rt',encoding='utf8') as stream:
                h=json.load(stream)
            if h.get('rev')==p['rev']: return h
        except (ValueError, OSError, EOFError) as exc:
            raise db.UserError('版本记录无法读取，请先检查项目备份。') from exc
    return dict(undo=[],redo=[],named=[],rev=p['rev'])

def write(p,h):
    target=slot(p)
    h['rev']=p['rev']
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as out:
        name=out.name
    try:
        with gzip.open(name,'wt',encoding='utf8',compresslevel=3) as stream:
            json.dump(h,stream,ensure_ascii=False,separators=(',',':'))
        os.replace(name,target)
    finally:
        if os.path.exists(name): os.unlink(name)

def capture(prior,new,event):
    if not prior:return
    h=load(prior)
    if event in ('undo','redo'):
        src,dst=(event,'undo' if event=='redo' else 'redo')
        h[src].pop()
        h[dst]=(h[dst]+[prior])[-LIMIT:]
    elif event=='media':
        # A newly attached or generated asset must never vanish on Ctrl+Z.
        h['undo']=[]; h['redo']=[]
    else:
        h['undo']=(h['undo']+[prior])[-LIMIT:]
        h['redo']=[]
    write(new,h)

def describe(p):
    h=load(p)
    return dict(undo=len(h['undo']),redo=len(h['redo']),limit=LIMIT,
                named=[{k:x[k] for k in ('id','name','time','rev')} for x in reversed(h['named'])])

def named(p,c):
    entry=next((x for x in load(p)['named'] if x['id']==c.get('version')),None)
    if not entry:raise db.UserError('找不到该版本，请重新选择。')
    return deepcopy(entry['project'])

def replace(p,target,event):
    q=studio.normalize(deepcopy(target))
    q.update(id=p['id'],rev=p['rev'],next_shot=max(q['next_shot'],p['next_shot']),changes=p.get('changes',[]))
    q.pop('before_track',None)
    studio.record(q,dict(op={'undo':'撤销编辑','redo':'重做编辑','restore':'恢复命名版本'}[event]))
    return db.save(q,event)

def compare(old,p):
    changes=[]
    for field,label in [('title','项目名称'),('script','剧本'),('brief','创作要求'),('style','风格'),('cast','人物设定'),('mix','混音'),('music','配乐'),('catalog','素材库'),('models','三维资产'),('ratio','画幅'),('fps','帧率'),('plan','导演方案'),('target_ms','目标时长'),('marks','节拍'),('policy','交付要求')]:
        if old.get(field)!=p.get(field): changes.append('全剧 · '+label)
    if [s['id'] for s in old['shots']]!=[s['id'] for s in p['shots']]:changes.append('分镜数量或顺序已变化')
    a={s['id']:s for s in old['shots']};b={s['id']:s for s in p['shots']}
    for k in dict.fromkeys([*a,*b]):
        if k not in a or k not in b:
            changes.append(k+(' · 新增' if k in b else ' · 移除'))
        elif a[k]!=b[k]:
            labels=dict(title='标题',action='画面动作',caption='字幕',character='人物',scene='场景',camera='运镜',sound='声音',prompt='提示词',image_prompt='图像稿',video_prompt='视频稿',stage='构图',filmset='Blender 调度',refs='参考',approved='复核',locked='锁定',voice='对白',episode='分集',lines='台词',notes_on_frame='批注',variants='候选')
            parts=[lab for key,lab in labels.items() if a[k].get(key)!=b[k].get(key)]
            if a[k]['selected']!=b[k]['selected']:parts.append((a[k]['selected'] or '未选')+' → '+(b[k]['selected'] or '未选'))
            if studio.length(a[k])!=studio.length(b[k]):parts.append('%.2f → %.2f 秒'%(studio.length(a[k])/1000,studio.length(b[k])/1000))
            changes.append(k+' · '+(' / '.join(parts) or '镜头设置'))
    return dict(before=sum(map(studio.length,old['shots'])),after=sum(map(studio.length,p['shots'])),changes=changes)

def operate(pid,c):
    import syncview, maintenance
    with db.LOCK:
        p=db.get(pid);studio.check_rev(p,c)
        op=c['op'];h=load(p)
        if op=='list':return describe(p)
        if op=='save':
            name=db.text(c.get('name',''),90)
            if not name:raise db.UserError('请为版本命名。')
            h['named'].append(dict(id=uuid4().hex,name=name,time=db.timestamp(),rev=p['rev'],project=p))
            write(p,h)
            return describe(p)
        if op=='compare':return compare(named(p,c),p)
        if op=='fork':
            q=named(p,c) if c.get('version') else p
            title=db.text(c.get('name',''),100) or (q['title'][:90]+' · 副本')
            return maintenance.restore({'id':maintenance.backup(pid,c)['id']},q,title)
        if op in ('undo','redo'):
            if not h[op]:raise db.UserError('当前没有可%s的编辑。'%('撤销' if op=='undo' else '重做'))
            q=h[op][-1]
        elif op=='restore':q=named(p,c)
        else:raise db.UserError('版本操作无效。')
        maintenance.idle(pid)
        replace(p,q,op)
        return syncview.response(pid)
