"""Episode scope, non-destructive edit operations, and continuity checks."""
from copy import deepcopy
import project_store as db
import studio

TRACKS=('music','ambience','effect')
KEYS=('start_ms','end_ms','caption_start_ms','caption_end_ms','voice_offset_ms','voice_trim_ms','voice_end_ms','approved','length_ms')
EPISODE=('episode-preview','episode-master','episode-animatic')


def scope(p,name):
    if not name: raise db.UserError('请指定一集。')
    rows=[s for s in p['shots'] if s['episode']==name]
    if not rows: raise db.UserError('分集已更改或没有镜头。')
    return {**p,'title':p['title']+' · '+name,'shots':rows,'master':None}


def manage(p,c):
    name=db.text(c['name'],80)
    if not name: raise db.UserError('请填写集名。')
    if c.get('mode')=='rename':
        q=scope(p,c['old'])
        if any(s['episode']==name for s in p['shots']): raise db.UserError('集名重复。')
        for s in q['shots']:
            studio.editable(s)
            s['episode']=name
    elif c.get('ids'):
        ids=c['ids']
        if not isinstance(ids,list) or not 1<=len(ids)<=100 or len(set(ids))!=len(ids): raise db.UserError('请选择要复用的镜头。')
        for sid in ids:
            a=db.shot_for(p,sid)
            s=studio.add(p)
            original=s['id']
            s.update(deepcopy(a),episode=name,id=original,locked=False,approved=False,history=[],link=None,notes_on_frame=[],copied_from=sid)
            if not c.get('footage'):
                s.update(variants=[],selected=None,start_ms=0,end_ms=0,voice=None,voice_offset_ms=0,voice_trim_ms=0,voice_end_ms=0,lines=[])
    else: studio.add(p,'开场',episode=name)
    studio.remember(p,'编辑分集 '+name)


def snapshot(p):
    return dict(order=[s['id'] for s in p['shots']],mix=deepcopy(p['mix']),
                values={s['id']:{k:s[k] for k in KEYS if k in s} for s in p['shots']})


def edit(p,c):
    if c['op']=='episode': return manage(p,c)
    if c['op']=='ack':
        key=c['key']
        if not any(r['key']==key for r in continuity(p)): raise db.UserError('此提示已发生变化。')
        reason=db.text(c.get('reason',''),300)
        notes=p.setdefault('continuity_notes',{})
        if reason: notes[key]=reason
        else: notes.pop(key,None)
        return
    if c['op']=='undo_track':
        old=p.get('before_track')
        if not old or old['rev']!=p['rev']: raise db.UserError('已有其他编辑，为保护新改动不能撤回。')
        p['shots']=[db.shot_for(p,i) for i in old['order']]
        for s in p['shots']:
            for k in KEYS: s.pop(k,None)
            s.update(old['values'][s['id']])
        if old.get('lines'):
            db.shot_for(p,old['lines'][0])['lines']=old['lines'][1]
        p['mix']=old['mix']
        del p['before_track']
        return
    p['before_track']={**snapshot(p),'rev':p['rev']+1}
    k=c['track']
    if k in TRACKS:
        import cutting
        if not p.get(k): raise db.UserError('请先导入音轨。')
        dest,a,b=bounds(c,p[k]['duration_ms'])
        if not p['mix']: cutting.mix(p,dict(fields=dict(enabled=True)))
        cfg=p['mix'] if k=='music' else p['mix'][k]
        cfg.update(offset=dest,trim=a,end=b)
        return
    s=db.shot_for(p,c['shot'])
    if studio.protected(s): raise db.UserError('请先解除锁定或取消本镜通过状态。')
    dur=studio.length(s)
    if k=='order':
        stream=scope(p,c['episode'])['shots'] if c.get('episode') else list(p['shots'])
        if s not in stream: raise db.UserError('镜头不属于本集。')
        i=stream.index(s)
        j=db.integer(c['to'],0,len(stream)-1,'位置')
        slots=[idx for idx,a in enumerate(p['shots']) if a in stream]
        if any(studio.protected(a) for a in p['shots'][min(slots[i],slots[j]):max(slots[i],slots[j])+1]):
            raise db.UserError('请勿移动已锁定或已通过的镜头。')
        stream.insert(j,stream.pop(i))
        for idx,row in zip(slots,stream): p['shots'][idx]=row
    elif k=='video':
        v=db.active_variant(s)
        if v:
            _,start,end=bounds(c,v['duration_ms'])
            s.update(start_ms=start,end_ms=end)
        else: s['length_ms']=db.integer(c['end'],100,3600000,'镜长')
    elif k=='line':
        line=next((l for l in s['lines'] if l['id']==c.get('line') and l['variant']==s['selected']),None)
        if not line: raise db.UserError('源字幕已变化。')
        _,a,b=bounds(c,dur)
        p['before_track']['lines']=[s['id'],deepcopy(s['lines'])]
        line.update(start=s['start_ms']+a,end=s['start_ms']+b)
    elif k=='caption' and s['caption']:
        _,a,b=bounds(c,dur)
        s.update(caption_start_ms=a,caption_end_ms=b)
    elif k=='voice' and s['voice']:
        dest,a,b=bounds(c,s['voice']['duration_ms'])
        if dest>=dur: raise db.UserError('对白起点应在镜头内。')
        s.update(voice_offset_ms=dest,voice_trim_ms=a,voice_end_ms=b)
    else: raise db.UserError('此轨道尚无可编辑素材。')


def bounds(c,limit):
    a=db.integer(c['start'],0,limit-40,'入点')
    b=db.integer(c['end'],a+40,limit,'出点')
    dest=db.integer(c.get('offset',0),0,3600000,'时间线起点')
    return dest,a,b


def continuity(p):
    assets={(a['id'],a['version']):a for a in p['catalog']}
    last={}
    appearance={}
    flags=[]
    for s in p['shots']:
        sid=s['id']
        def warn(kind,prev,detail):
            key=db.digest([kind,prev['id'],sid,detail,prev['episode'],s['episode'],s['scene_no'],s['selected'],prev['selected']])[:20]
            flags.append(dict(kind=kind,shot=sid,prev=prev['id'],detail=detail,key=key,note=p.get('continuity_notes',{}).get(key,'')))
        a=[assets.get((r['id'],r['version'])) for r in s['refs']]
        tags={}
        for item in a:
            if not item: continue
            kind=item['kind']
            if kind=='参考图': continue
            label=item['name']+' v'+str(item['version'])
            tags.setdefault(kind,[]).append(label)
            if kind=='造型':
                identity=item.get('identity') or item['id']
                k=(identity,item.get('age',''))
                before=appearance.get(k)
                if before and before[0]!=s and before[1]!=label:
                    warn('服装与造型',before[0],before[1]+' → '+label+'。请核对年龄、服装和声线。')
                appearance[k]=(s,label)
        prev=last.get((s['episode'],s['scene_no']))
        if prev:
            old,base=prev
            for field,title in [('character','人物'),('scene','场景')]:
                if old[field] and s[field] and old[field]!=s[field]:
                    warn(title,old,old[field][:100]+' → '+s[field][:100])
            if old['prop_out'] and s['prop_in'] and old['prop_out']!=s['prop_in']:
                warn('道具状态',old,old['prop_out']+' → '+s['prop_in'])
            for kind in ('人物','造型','场景','道具'):
                x=sorted(base.get(kind,[]));y=sorted(tags.get(kind,[]))
                if x!=y: warn(kind+'参考',old,('、'.join(x) or '未关联')+' → '+('、'.join(y) or '未关联'))
        last[(s['episode'],s['scene_no'])]=(s,tags)
    return flags
