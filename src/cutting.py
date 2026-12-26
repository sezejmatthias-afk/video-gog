"""All input times in ms. Source ranges are half-open, timeline is derived."""
from copy import deepcopy as clone
import project_store as db
import studio
from project_store import UserError,integer,text,shot_for,active_variant


def slice_shot(s,start,end):
    """start/end relative to the current selection. Retain source annotations."""
    n=clone(s)
    n['length_ms']=end-start
    if active_variant(s):
        n.update(start_ms=s['start_ms']+start,end_ms=s['start_ms']+end)
    n['approved']=False
    t=s['caption_start_ms']
    z=s['caption_end_ms'] or studio.length(s)
    if t>=end or z<=start:
        n.update(caption='',caption_start_ms=0,caption_end_ms=0)
    else:
        n.update(caption_start_ms=max(0,t-start),caption_end_ms=min(z,end)-start)
    if s['voice']:
        offset=s['voice_offset_ms']-start
        trim=s.get('voice_trim_ms',0)+max(0,-offset)
        if offset>=end-start or trim>=(s.get('voice_end_ms') or s['voice']['duration_ms']):
            n.update(voice=None,voice_offset_ms=0,voice_trim_ms=0)
        else:
            n.update(voice_offset_ms=max(0,offset),voice_trim_ms=trim)
    return n


def split(s,n,at):
    tail=slice_shot(s,at,studio.length(s))
    tail.update(id=n['id'],title=s['title'][:90]+' · 后段',history=[])
    n.update(tail)
    s.update(slice_shot(s,0,at))



import re
import math
import json
from uuid import uuid4
import media


def detect(p,job,out,progress):
    s=shot_for(p,job['shot'])
    v=active_variant(s)
    if not v: raise UserError('请先选片。')
    path=db.file_path(p['id'],v['asset'])
    progress('检测画面变化，不自动建立分镜')
    # Downsample for analysis only. Keep original presentation times.
    raw=media.run([media.FFMPEG,'-v','info','-i',path,'-vf',
        r"scale=192:-2,format=rgb24,select=gt(scene\,0.22),showinfo",'-an','-f','null','-'],timeout=240)
    points=[]
    for val in re.findall(r'pts_time:\s*([0-9.]+)',raw.stderr):
        t=round(float(val)*1000)
        if s['start_ms']+40<=t<=s['end_ms']-40 and (not points or t-points[-1]>=100):
            points.append(t)
    result=dict(asset=v['asset'],variant=v['id'],points=points[:500],more=len(points)>500)
    db.write_json(out/'cuts.json',result)
    return {**result,'report':media.relative(p,out/'cuts.json')}


def srt(source,v):
    records=[]
    def parse(m):
        h,n,s,f=re.split('[:,.]',m)
        return ((int(h)*60+int(n))*60+int(s))*1000+int(f.ljust(3,'0'))
    pattern=r'(\d{1,3}:\d\d:\d\d[,.]\d{1,3})'
    for block in re.split(r'\n\s*\n',text(source,700000).lstrip('\ufeff')):
        match=re.search(pattern+r'\s*-->\s*'+pattern+r'.*\n(.+)',block.replace('\n','\n'))
        if not match: continue
        start,end=map(parse,match.group(1,2))
        line=block[match.start(3):].strip()
        if not 0<=start<end<=v['duration_ms']+75:
            raise UserError('字幕时间超出源片，先核对原片与 SRT。')
        records.append(dict(id=uuid4().hex[:10],variant=v['id'],start=start,end=min(v['duration_ms'],end),
                            speaker='说话人 1',text=text(line,1000)))
    if not records: raise UserError('没有读取到 SRT 时间码。')
    return records


def cues(s):
    for a in s['lines']:
        if a['variant']!=s['selected']: continue
        lo=max(s['start_ms'],a['start'])
        hi=min(s['end_ms'],a['end'])
        if hi>lo: yield a,lo,hi


def ranges(s,c):
    lo,hi=s['start_ms'],s['end_ms']
    if not active_variant(s): raise UserError('先选用一个候选。')
    if c['op']=='cuts':
        pts=sorted(set(integer(t,lo+40,hi-40,'切点') for t in c['points']))
        if not 1<=len(pts)<=500: raise UserError('请提供 1 至 500 个切点。')
        rows=list(zip([lo]+pts,pts+[hi]))
    else:
        selected=sorted((a,b) for line,a,b in cues(s) if line['id'] in c.get('ids',[]))
        if not selected: raise UserError('请先选择当前镜头使用的台词。')
        rows=[]
        cur=lo
        for a,b in selected:
            if a>cur: rows.append((cur,a))
            cur=max(cur,b)
        if cur<hi: rows.append((cur,hi))
    if not rows or any(b-a<40 for a,b in rows): raise UserError('操作会留下不足 40 毫秒的镜头或删空本镜，请调整范围。')
    return rows


def apply_ranges(p,s,c):
    intervals=ranges(s,c)
    i=p['shots'].index(s)
    rows=[]
    for j,(a,b) in enumerate(intervals):
        part=slice_shot(s,a-s['start_ms'],b-s['start_ms'])
        if j:
            part.update(id=f"S{p['next_shot']:02}",title=s['title'][:86]+f' · {j+1}',history=[])
            p['next_shot']+=1
        rows.append(part)
    p['shots'][i:i+1]=rows
    p['last_cut']=dict(snapshot=s,ids=[n['id'] for n in rows],fingerprint=db.digest(rows))
    studio.remember(p,'调整 '+s['id']+' 源片区间，保留 '+str(intervals)[:250])


def undo(p):
    last=p.get('last_cut')
    if not last: raise UserError('没有可撤销的拆镜或删段。')
    rows=[s for s in p['shots'] if s['id'] in last['ids']]
    if not rows or db.digest(rows)!=last['fingerprint']:
        raise UserError('相关片段已改动，无法安全覆盖。可从备份恢复。')
    i=p['shots'].index(rows[0])
    if p['shots'][i:i+len(rows)]!=rows: raise UserError('请先恢复原顺序。')
    p['shots'][i:i+len(rows)]=[last['snapshot']]
    p.pop('last_cut')


def track(cfg,k):
    val=cfg.get(k,{})
    return dict(volume=integer(val.get('volume',18 if k=='music' else 100),0,200,'音量'),
        mute=bool(val.get('mute')),fade_in=integer(val.get('fade_in',0),0,60000,'淡入'),
        fade_out=integer(val.get('fade_out',0),0,60000,'淡出'))


def mix(p,c):
    cfg=c['fields']
    if not cfg.get('enabled'):
        p['mix']={}
        return
    m={k:track(cfg,k) for k in ('voice','music','ambience','effect','source')}
    m.update(enabled=True,duck=bool(cfg.get('duck')),offset=integer(cfg.get('offset',0),0,3600000,'配乐起点'),
             trim=integer(cfg.get('trim',0),0,3600000,'音乐入点'),end=integer(cfg.get('end',0),0,3600000,'音乐出点'))
    if p.get('music') and not m['trim']<(m['end'] or p['music']['duration_ms'])<=p['music']['duration_ms']:
        raise UserError('配乐取用区间无效。')
    for k in ('ambience','effect'):
        m[k].update({key:v for key,v in p['mix'].get(k,{}).items() if key in ('offset','trim','end')})
    p['mix']=m


def beat(p,c):
    if not p.get('music'): raise UserError('请先导入音乐。')
    ticks=p['marks']
    limit=p['music']['duration_ms']
    if c['mode']=='manual':
        ticks.append(dict(ms=integer(c['at'],0,limit-1,'歌曲时间'),manual=True))
    elif c['mode']=='hide': p['hide_beats']=not p.get('hide_beats',False)
    elif c['mode']=='align':
        offset=integer(c['by'],-60000,60000,'偏移')
        for t in ticks: t['ms']=min(limit-1,max(0,t['ms']+offset))
    elif c['mode'] in ('auto','clear'):
        p['marks']=[t for t in ticks if t['manual']]
        if c['mode']=='auto':
            import numpy as np
            path=db.file_path(p['id'],p['music']['asset'])
            import subprocess
            samples=subprocess.run([str(media.FFMPEG),'-loglevel','error','-i',str(path),'-t','900','-ar','8000',
                    '-ac','1','-f','s16le','-'],capture_output=True,timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            a=np.frombuffer(samples.stdout,'<i2').astype(float)
            if len(a)<1600: raise UserError('音乐过短，可手动标记。')
            rms=np.sqrt(np.mean(a[:len(a)//160*160].reshape(-1,160)**2,axis=1))
            flux=np.maximum(0,np.diff(rms,prepend=0))
            prev=-20
            for i in np.where(flux>max(np.percentile(flux,92),np.max(rms)*.09))[0]:
                if i-prev>=10 and i*20<limit:
                    p['marks'].append({'ms':int(i*20),'manual':False});prev=i
    else: raise UserError('节拍操作无效。')


def edit(p,c):
    op=c['op']
    if op=='undo_cut': return undo(p)
    if op=='mix': return mix(p,c)
    if op=='beat': return beat(p,c)
    s=shot_for(p,c.get('shot'))
    v=active_variant(s)
    if op=='note':
        if not v or c.get('variant')!=v['id']: raise UserError('请重新核对批注候选。')
        a=integer(c['start'],0,v['duration_ms']-1,'开始')
        b=integer(c['end'],a+1,v['duration_ms'],'结束')
        box=c.get('box')
        if box is not None and (len(box)!=4 or not all(type(x) in (float,int) and 0<=x<=1 for x in box)
                  or box[0]>=box[2] or box[1]>=box[3]): raise UserError('批注坐标无效，请重新圈选。')
        s['notes_on_frame'].append(dict(id=uuid4().hex[:10],variant=v['id'],start=a,end=b,box=box,
                             note=text(c['note'],1500),resolved=False))
        return
    if op=='resolve':
        a=next((a for a in s['notes_on_frame'] if a['id']==c['id']),None)
        if not a: raise UserError('批注已不存在。')
        a['resolved']=not a['resolved']
        return
    studio.editable(s)
    if op=='srt':
        if not v: raise UserError('先选用源片。')
        lines=srt(c['text'],v)
        for t in p['shots']:
            if t['locked'] or (active_variant(t) or {}).get('asset')!=v['asset']: continue
            t['lines']=[l for l in t['lines'] if l['variant']!=t['selected']]+[dict(l,variant=t['selected']) for l in lines]
        return
    if op=='subtitle':
        for a in s['lines']:
            if a['variant']==s['selected'] and a['id'] in c['values']:
                row=c['values'][a['id']]
                a.update(text=text(row['text'],1000),speaker=text(row['speaker'],100) or '说话人 1')
        return
    if op in ('cuts','delete_lines'): return apply_ranges(p,s,c)
    raise UserError('无法识别这个编辑操作。')


def reframe(p,job,out,progress):
    s=shot_for(p,job['shot'])
    v=active_variant(s)
    if not v: raise UserError('请先选片。')
    # Regenerate from original selection when changing an earlier digital zoom.
    parent=(v.get('generation') or {}).get('digital')
    base=next((a for a in s['variants'] if parent and a['id']==parent['base']),v)
    first=(parent['offset'] if parent else 0)+s['start_ms']
    fps=p['fps']
    n=max(1,round(studio.length(s)*fps/1000))
    width=base['width']//2*2; height=base['height']//2*2
    a,b=job['zoom']
    expr=(f"fps={fps},scale=iw*2:ih*2,zoompan=z='{a/100}+({(b-a)/100})*on/{max(1,n-1)}':"
          f"x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={width}x{height}:fps={fps},format=yuv420p")
    dest=out/'digital.mp4'
    progress('从原始选区渲染数字推镜，保持速度和声音')
    media.run([media.FFMPEG,'-v','error','-y','-ss',first/1000,'-i',db.file_path(p['id'],base['asset']),
               '-vf',expr,'-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-c:a','aac','-t',studio.length(s)/1000,dest])
    import director,services
    snapshot=director.snap(p,s,services.MOCK,'本地数字推镜')
    snapshot['parameters']=dict(provider='FFmpeg',zoom=[a,b],seconds=studio.length(s)/1000)
    gen=dict(provider='本地数字推镜',task=job['id'],select_first=False,snapshot=snapshot,
             digital=dict(base=base['id'],offset=first,start=a,end=b))
    q,candidate=db.attach(p['id'],s['id'],'video',s['id']+'-数字推镜.mp4',dest,media.attachment_info(dest,'video'),gen)
    media.poster(q,candidate)
    return dict(shot=s['id'],variant=candidate['id'],video=candidate['asset'])


def transcribe(p,job,out,progress):
    from pathlib import Path
    import os
    os.environ['HF_HUB_OFFLINE']='1'
    path=next((Path.home()/'.cache/huggingface/hub').glob('models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots/*/model.bin'),None)
    if not path: raise UserError('未找到本机 Whisper 缓存。可导入 SRT。')
    from faster_whisper import WhisperModel
    s=shot_for(p,job['shot'])
    v=active_variant(s)
    if not v or not v['audio']: raise UserError('需选用带原声音轨的候选。')
    progress('离线识别源片中文语音')
    model=WhisperModel(str(path.parent),device='cpu',compute_type='int8',cpu_threads=3,local_files_only=True)
    segments,_=model.transcribe(str(db.file_path(p['id'],v['asset'])),language='zh',beam_size=3,vad_filter=True)
    lines=[f"{i}\n{media.clock(t.start)} --> {media.clock(min(v['duration_ms']/1000,t.end))}\n{t.text.strip()}"
           for i,t in enumerate(segments,1) if t.text.strip()]
    if not lines: raise UserError('没有识别到中文语音，请手动导入字幕或填写本镜对白。')
    target=out/'源片转写.srt'
    target.write_text('\n\n'.join(lines),encoding='utf-8-sig')
    return dict(report=media.relative(p,target),lines=len(lines),source=v['asset'])
