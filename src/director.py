"""Validated local director, capability checks and revision-bound shot proposals."""
import json
import re
import os
from pathlib import Path
from copy import deepcopy
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
import time
from uuid import uuid4

import project_store as db
from project_store import UserError, active_variant,shot_for, text,integer,digest
import studio
import media
import provider
import rehearsal
import services
import wire as models_api

OFFERS={}
PROMPT_KEYS=('title','character','scene','action','camera','prompt','caption','sound','prop_in','prop_out','length_ms','refs','first','last','image_prompt','video_prompt')


def snap(p,s,cfg,mode,instruction=''):
    refs=[]
    for r in s['refs']:
        a=studio.resolve(p,r) or {}
        refs.append({**r,**{k:a[k] for k in ('name','kind','age','detail','voice','image') if k in a}})
    layers=dict(共用场景=p['style'],人物设定=p['cast'],本镜场景=s['scene'],人物=s['character'],动作=s['action'],
        运镜=s['camera'],道具状态=' → '.join(a for a in [s['prop_in'],s['prop_out']] if a),
        版本参考=' / '.join(' '.join(str(a.get(k,'')) for k in ('name','age','detail','voice','element'))+' v'+str(a['version']) for a in refs),
        声音=s['sound'],对白=s['caption'],补充=s['prompt'],本次修改=instruction,个人偏好=p.get('personal',''))
    prompt='\n'.join(f'{k}：{v}' for k,v in layers.items() if v)
    import crew
    copy=crew.prompts(p,s,prompt,refs)
    prompt=copy['actual']
    if instruction and s.get('video_prompt'):prompt+='\n本次修改：'+instruction
    return dict(copy=copy,shot=s['id'],episode=s['episode'],source=s['selected'],source_range=[s['start_ms'],s['end_ms']],
        fields={k:s.get(k,'') for k in PROMPT_KEYS},layers=layers,prompt=prompt,references=refs,
        parameters=dict(provider=cfg['id'],name=cfg['name'],model=cfg['model'],protocol=cfg['protocol'],mode=mode,
                        ratio=p['ratio'],fps=p['fps'],extra=json.loads(cfg.get('extra','{}') or '{}')))


def wire(s,snapshot):
    mode=snapshot['parameters']['mode']
    return {**s,'prompt':snapshot['prompt'],'first':s['first'] if mode in ('图生视频','首尾帧') else None,
            'last':s['last'] if mode=='首尾帧' else None,
            'ref_images':[r['image'] for r in snapshot['references'] if r.get('image')] if mode=='参考素材' else []}


def offer(pid,body,browser=False):
    import tasks
    with db.LOCK:
        p=db.get(pid)
        studio.check_rev(p,body)
        cfg=models_api.choose(services.get(body.get('provider','local-mock')),body.get('model'))
        mock=cfg['protocol']=='Mock'
        if cfg['group']!='视频' or not cfg.get('caps'): raise UserError('此服务未接入视频生成，请选择本地 Mock 或导出镜头卡。')
        if not mock:
            if not browser: raise UserError('外部工具仅可生成本地 Mock。联网任务须在工作台核对。')
            if os.getenv('DRAMA_TESTING') and urlsplit(cfg['base']).hostname not in ('127.0.0.1','localhost'):
                raise UserError('隔离测试只能使用回环 Mock。')
            if not provider.configured(cfg): raise UserError('请先配置视频服务。')
            provider.verify_key(cfg)
        ids=body['shots']
        if not isinstance(ids,list) or not 1<=len(ids)<=100 or len(set(ids))!=len(ids): raise UserError('请明确勾选镜号。')
        if body.get('trial') and len(ids)!=1: raise UserError('试拍仅限一镜。')
        rows=[]; skipped=[]; jobs=tasks.read_jobs(pid)
        instruction=text(body.get('instruction',''),2000)
        mode=body.get('mode','文生视频')
        if mode not in cfg['caps']: raise UserError('服务不支持此模式。请导出参考图和镜头卡。')
        for sid in ids:
            s=shot_for(p,sid)
            if s['locked'] or (s['approved'] and (len(ids)>1 or not instruction)):
                skipped.append(sid+' 已锁定或已通过');continue
            snapshot=snap(p,s,cfg,mode,instruction)
            if not snapshot['prompt']: raise UserError(f'{sid} 请先填写画面动作。')
            actual=wire(s,snapshot)
            if (mode in ('图生视频','首尾帧') and not s['first']) or (mode=='首尾帧' and not s['last']) or (mode=='参考素材' and not actual['ref_images']):
                raise UserError(sid+' 缺少所选模式需要的图片。')
            if p['policy'].get('pair') and mode=='首尾帧' and any(k in snapshot['parameters']['extra'] for k in ('ratio','reference_audio')):
                raise UserError('本项目启用了首尾帧限制，请去掉 ratio 和 reference_audio。')
            duration=s['length_ms']/1000
            if not .1<=duration<=120: raise UserError(sid+' 请将单镜时长设为 0.1 至 120 秒。')
            snapshot['parameters']['seconds']=duration
            if not mock: provider.request_body(p,actual,cfg,duration)
            sig=digest([sid,snapshot['fields'],snapshot['layers'],snapshot['parameters'],cfg])
            prev=next((j for j in reversed(jobs) if j.get('signature')==sig and (j['state'] not in ('failed','cancelled') or j.get('uncertain') or j.get('remote_id'))),None)
            if prev and (prev['state']!='completed' or not(body.get('another') and len(ids)==1)):
                skipped.append(sid+' 已有相同任务 '+prev['id']);continue
            outbound=[] if mock else ['文字提示词、模型及参数']+[actual[k]['name'] for k in ('first','last') if actual[k]]+actual['ref_images']
            rows.append(dict(shot=sid,seconds=duration,snapshot=snapshot,signature=sig,outbound=outbound))
        token=uuid4().hex
        import batching
        batch=batching.limits(body,rows,cfg)
        summary=dict(batch=batch,id=token,rev=p['rev'],rows=rows,skipped=skipped,count=len(rows),seconds=sum(r['seconds'] for r in rows),
                     provider=cfg['name'],destination='仅本机' if mock else cfg['base'],cost=(batch['estimate']+' 元') if batch['estimate'] else '未知，可能收费',mock=mock)
        now=time.monotonic()
        for key in list(OFFERS):
            if OFFERS[key]['expires']<now: del OFFERS[key]
        OFFERS[token]=dict(pid=pid,rev=p['rev'],cfg=cfg,summary=summary,expires=now+600)
        return summary


def submit(pid,body,browser=False):
    import tasks
    with db.LOCK:
        key=body.get('id')
        o=OFFERS.get(key)
        if not o or o['pid']!=pid or time.monotonic()>o['expires']: raise UserError('预检已过期，请重新预检。')
        if not o['summary']['mock'] and not browser: raise UserError('请在工作台确认外发。')
        if o.get('result'): return o['result']
        p=db.get(pid)
        studio.check_rev(p,o)
        studio.check_rev(p,body)
        cfg=o['cfg']
        if not models_api.unchanged(cfg,services.get(cfg['id'])): raise db.Conflict('服务已更改，请重新预检。')
        out=[]
        for r in o['summary']['rows']:
            out.append(tasks.enqueue(pid,dict(kind='generate',rev=p['rev'],shot=r['shot']),proposal=(r,cfg,key,o['summary']['batch'])))
        o['result']=dict(ids=out)
        return o['result']


def mock_video(p,job,folder):
    s=shot_for(p,job['shot'])
    snapshot=job['snapshot']
    alt=bool(snapshot['layers']['本次修改'])
    path=rehearsal.picture(p,s,folder,job['seconds'],True,alt)
    info=media.attachment_info(path,'video')
    meta={'provider':'本机 Mock','model':snapshot['parameters']['model'],'task':job['id'],'snapshot':snapshot,
          'select_first':False}
    project,v=db.attach(p['id'],s['id'],'video',s['id']+'-Mock-'+job['id']+'.mp4',path,info,meta)
    media.poster(project,v)
    return dict(video=v['asset'],shot=s['id'],variant=v['id'],mock=True)


def reference(p,s,c):
    mode=c['mode']
    if mode=='keep':
        s['link']=None
        return
    if mode=='unlink':
        s.update(first=None,link=None)
        return
    pos=p['shots'].index(s)
    if mode=='update' and s['link']:
        src=shot_for(p,s['link']['shot'])
    else:
        if pos==0: raise UserError('这是第一镜。')
        src=p['shots'][pos-1]
    v=active_variant(src)
    if not v: raise UserError('请先为来源镜头选片。')
    path=db.file_path(p['id'],v['asset'])
    at=integer(c.get('at',src['end_ms']-1),src['start_ms'],src['end_ms']-1,'源时间')
    # Query presentation timestamps, including VFR. Choose the last actually displayed frame.
    frames=json.loads(media.run([media.FFPROBE,'-v','error','-select_streams','v:0','-read_intervals',
           f"{max(0,at/1000-2)}%{at/1000+1}",'-show_entries','frame=best_effort_timestamp_time','-of','json',path]).stdout)
    pts=[float(row['best_effort_timestamp_time']) for row in frames.get('frames',[]) if 'best_effort_timestamp_time' in row]
    visible=[t for t in pts if t*1000<=at+.0001]
    if not visible: raise UserError('没有找到选区内可见的帧，请手选。')
    t=max(visible)
    base=db.project_dir(p['id'])/'assets'
    with NamedTemporaryFile(suffix='.png',dir=base,delete=False) as f: tmp=Path(f.name)
    try:
        media.run([media.FFMPEG,'-v','error','-y','-ss',max(0,t-.00001),'-i',path,'-frames:v','1',tmp])
        if not tmp.stat().st_size: raise UserError('抽帧失败。')
        sha=db.file_digest(tmp)
        rel='assets/'+sha+'.png'
        if not (base.parent/rel).exists(): tmp.replace(base.parent/rel)
    finally: tmp.unlink(missing_ok=True)
    s.update(first=dict(asset=rel,name=src['id']+'-'+v['id']+'-frame.png',sha256=sha),
             link=dict(shot=src['id'],variant=v['id'],frame_ms=round(t*1000,3),range=[v['id'],src['start_ms'],src['end_ms']]))


def respond(p,s,c):
    import tasks
    q=text(c['question'],2000)
    if not q: raise UserError('请描述要讨论或调整的内容。')
    span=c.get('span') or ([s['start_ms'],s['end_ms']] if s else [])
    refs=studio.validate_refs(p,c.get('refs',[]))
    if re.search('进度|任务|排队',q):
        answer='最近任务\n'+'\n'.join(f"{j.get('shot') or '全片'} {j['title']} · {j['state']} · {j['message']}" for j in tasks.view_jobs(p['id'])[:4])
    elif not s: answer='先确认导演方案，或手动建立分镜。没有选定镜头，未提交任务。'
    else:
        row=next(r for r in studio.analysis(p)['rows'] if r['id']==s['id'])
        answer=f"只处理 {s['id']}，保留原片和其他镜头。"
        if re.search('推进|运镜|慢|减速|表情|口型',q):
            answer+='合成画面里，整段减速也会改变表演、口型和片长。原运镜无法单独提取。可改入出点，或对独立数字推镜调整起止缩放。'
        if re.search('圈|修补|颜色|批注|局部',q): answer+='圈选只用于定位，当前服务无法区域修补。'
        answer+=f"\n本镜 {studio.length(s)/1000:.3f} 秒。等长重做不移动相邻切点，独立对白和配乐保留，表情、内嵌原声和口型无法保证。缩短则截去镜尾，后续切点提前，需重听对白。"
        if row['risks']: answer+='\n风险 · '+'、'.join(row['risks'])
        answer+='\nMock 只生成整镜示意片，需另行预检提交。'
    p['dialog'].append(dict(shot=s['id'] if s else '',variant=s and s['selected'],rev=p['rev']+1,
                        span=span,question=q,answer=answer,refs=refs))
    if len(p['dialog'])>14:
        old=p['dialog'][:-8]
        p['summary']=(p['summary']+'\n'+'\n'.join(f"{a['shot']} {a['variant']} r{a['rev']} · {a['question'][:80]}" for a in old))[-2000:]
        p['dialog']=p['dialog'][-8:]


def edit(p,c):
    op=c['op']
    if op=='style':
        p['personal']=text(c.get('value',''),800)
        p['style_history']=(p['style_history']+[p['personal']])[-20:]
        return
    if op=='policy':
        p['policy']={k:bool(c.get(k)) for k in ('pair','history','strict')}
        return
    if op=='manual':
        p['manual']={'fingerprint':studio.fingerprint(p,'qc'),'video':text(c['video'],240),
           'picture':bool(c.get('picture')),'sound':bool(c.get('sound')),'note':text(c.get('note',''),1200),'at':db.timestamp()}
        return
    s=shot_for(p,c['shot']) if c.get('shot') else None
    if op=='assistant': return respond(p,s,c)
    if not s: raise UserError('未选择镜头。')
    studio.editable(s)
    if op=='link': return reference(p,s,c)
    if op=='undo':
        if not s['history']: raise UserError('暂无可撤销的选片。')
        vid,approved=s['history'].pop()
        if not vid:
            active_variant(s)['trim']=[s['start_ms'],s['end_ms']]
            s.update(selected=None,start_ms=0,end_ms=0,approved=False)
        else:
            db.set_variant(s,next(v for v in s['variants'] if v['id']==vid))
            s['approved']=approved
        return
    v=next((x for x in s['variants'] if x['id']==c['variant']),None)
    if not v: raise UserError('候选不存在。')
    if op=='rate':
        v['score']=integer(c['score'],0,5,'评分')
        return
    snapshot=(v.get('generation') or {}).get('snapshot')
    if not snapshot: raise UserError('没有生成参数快照。')
    for k in PROMPT_KEYS:
        if k in snapshot['fields']: s[k]=deepcopy(snapshot['fields'][k])
        elif k in ('video_prompt','image_prompt'):s[k]=''
    s['link']=None
    s['approved']=False
    s['restored']=snapshot['parameters']
    studio.remember(p,s['id']+' 从 '+v['id']+' 还原生成草稿，保留选片')
