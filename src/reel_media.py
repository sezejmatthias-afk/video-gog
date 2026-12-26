"""Verified, non-destructive picture editing and review."""
from copy import deepcopy
from pathlib import Path
import math,re,os,hashlib,json,shutil,subprocess,tempfile,zipfile
import media,studio,project_store as db,cutting
from agcontext import need,short,integer,dump
from project_store import UserError
from uuid import uuid4

def path(p,key):return db.file_path(p['id'],key)
def rel(p,f):return media.relative(p,f)
def stamp(ms):return media.clock(ms/1000,'.')[3:]
def root(t):
    d=path(t['p'],'runs/'+t['r']['id'])
    d.mkdir(exist_ok=True,parents=True)
    return d
def check(t,msg=''):
    import agent
    agent.gate(t)
    if msg:
        agent.emit(t,'制作进度',msg)
        agent.write(t)
def asset(p,file,name):
    info=media.probe(file)
    fhash=db.file_digest(file)
    dest=path(p,'assets/'+fhash+file.suffix.lower())
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():
        try:os.link(file,dest)
        except OSError:shutil.copyfile(file,dest)
    need(db.file_digest(dest)==fhash,'素材入库校验不一致。')
    return dict(name=name,asset=rel(p,dest),sha256=fhash,**info)
def bind(p,s,f,tag,run,choose=True):
    studio.editable(s);a=asset(p,f,s['id']+' · '+tag+f.suffix)
    need(a['duration_ms']>=40 and a['width']>0,'未取得可解码视频。')
    v=next((v for v in s['variants'] if v['sha256']==a['sha256']),None)
    if not v:
        v=dict(**a,id='v%02d'%(len(s['variants'])+1),created=db.timestamp(),ready_for_edit=True,generation=dict(provider=tag,task=run))
        s['variants'].append(v)
    if choose:db.set_variant(s,v)
    return v
def timeline(p):
    cursor=0;rows=[]
    for s in p['shots']:
        frames=max(1,round(studio.length(s)*p['fps']/1000))
        rows.append(dict(id=s['id'],title=s['title'],start=round(cursor*1000/p['fps']),end=round((cursor+frames)*1000/p['fps']),
                         version=s.get('selected'),locked=studio.protected(s),episode=s['episode'],scene=s['scene_no']))
        cursor+=frames
    return rows

def inputs(p,all_versions=False):
    a=[p.get(k) for k in ('music','ambience','effect')]
    for s in p['shots']:
        a+=s['variants'] if all_versions else [db.active_variant(s)]
        a+=[s.get(k) for k in ('voice','first','last')]
    return [x for x in a if x]
def verify_inputs(p):
    for a in inputs(p):
        f=path(p,a['asset']);need(f.is_file() and (not a.get('sha256') or db.file_digest(f)==a['sha256']),'素材缺失或文件版本发生变化，请先重新导入。')

def raw(cmd,timeout=120):
    res=subprocess.run([str(media.FFMPEG),'-hide_banner','-loglevel','error',*map(str,cmd)],capture_output=True,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    need(res.returncode==0,'媒体解码失败，请核对源片。')
    return res.stdout
def audio_hash(f):
    return media.run([media.FFMPEG,'-v','error','-i',f,'-map','0:a:0','-c:a','pcm_s16le','-f','hash','-hash','sha256','-']).stdout.strip().split('=')[-1]
def inspect(p,file,cues,run):
    import numpy as np
    info=media.probe(file);fps=p['fps'];dur=info['duration_ms'];rows=timeline(p)
    need(info['width']>0 and dur>0,'视频没有画面。')
    issues=[]
    def add(at,end,what,how,severity='中',confidence='高',source='本机实测'):
        row=next((x for x in rows if x['start']<=at<x['end']),rows[-1])
        issues.append(dict(shot=row['id'],version=row['version'],run=run,start=at,end=end,source=source,confidence=confidence,severity=severity,problem=what,fix=how))
    if abs(dur-rows[-1]['end'])>max(50,1000/fps):add(0,dur,'成片时长与时间线不一致','检查素材帧率和入出点。','高')
    if abs(dur-p['target_ms'])>max(100,1000/fps):add(0,dur,'目标时长相差 '+str(abs(p['target_ms']-dur))+' 毫秒','调整未锁定镜头的时长。')
    if not info['audio']:add(0,dur,'无音轨','导入或合成音轨。','高')
    a=raw(['-i',file,'-map','0:v:0','-vf','scale=48:64:flags=area,format=gray','-threads','2','-f','rawvideo','-'])
    small=np.frombuffer(a,dtype=np.uint8).reshape(-1,64,48)
    frames=len(small);need(frames>0,'没有可读取的视频帧。')
    luma=small.mean(axis=(1,2));seams=[]
    black=np.where((luma<7)&(np.percentile(small,98,axis=(1,2))<20))[0]
    for b in np.split(black,np.where(np.diff(black)>1)[0]+1) if len(black) else []:
        add(round(b[0].item()*1000/fps),round((b[-1].item()+1)*1000/fps),'黑帧区间','对照源片检查留黑或空帧。','高','中')
    for row in rows:
        j=round(row['start']*fps/1000)
        if 0<j<frames-1:
            delta=lambda x,y:round(float(np.abs(small[x].astype(float)-small[y]).mean()),1)
            seams.append(dict(shot=row['id'],at=row['start'],delta=delta(j-1,j)))
            if delta(j-1,j)>39 and delta(j+1,j)>39 and delta(j-1,j+1)<9:add(row['start'],row['start']+round(1000/fps),'疑似单帧闪切','循环查看接缝。','中','中')
    latest=0
    for cue in cues:
        a,b=round(cue['start']*1000),round(cue['end']*1000)
        if a<latest-40:add(a,b,'字卡时间交叠','确认双人对白是否需要同时出现。','中','高','字幕时码')
        if b<=a or b>dur+50 or a<0:add(max(a,0),b,'字幕超出成片边界','核对字卡起止时间。','高','高','字幕时码')
        if b-a<max(200,len(cue['text'].strip())*75):add(a,b,'字卡停留偏短','人工复看字幕可读性与对白气口。','提示','中','字幕时码')
        latest=max(latest,b)
    for s,row in zip(p['shots'],rows):
        n=studio.length(s)
        if s['caption'] and (s['caption_start_ms']>=n or s['caption_end_ms']>n or (s['caption_end_ms'] or n)<=s['caption_start_ms'] or (s.get('voice') and abs(s['caption_start_ms']-s['voice_offset_ms'])>450)):
            add(row['start'],row['end'],'字幕错位','对齐对白起点并将出点收回镜头内。','高')
        if s.get('voice') and s['voice_offset_ms']+(s.get('voice_end_ms') or s['voice']['duration_ms'])-s.get('voice_trim_ms',0)>n+60:
            add(row['start'],row['end'],'对白音轨越界','保留气口，补录或调整可用镜长。','高')
        if s['caption'] and not s.get('voice') and not db.active_variant(s).get('audio'):
            add(row['start'],row['end'],'仅字幕，未绑定对白录音','可导入对白或授权配音。','提示','高','项目记录')
        if s.get('notes_on_frame'):
            for note in s['notes_on_frame'][-4:]:
                if note.get('variant')==s['selected']:
                    at=row['start']+max(0,int(note.get('at',0))-s['start_ms'])
                    add(at,min(row['end'],at+350),short(str(note.get('text','用户标记')),150),'回到审片位置复核。','提示','用户标记','用户意见')
    evidence=dict(peak=None,rms=None,silence=[],noiseFloor=None,pcm='',audioMs=0)
    if info['audio']:
        pcm=np.frombuffer(raw(['-i',file,'-vn','-ac','1','-ar','8000','-f','s16le','-']),dtype='<i2').astype(np.float32)/32768
        dbfs=lambda v:round(float(20*np.log10(max(1e-6,v))),1)
        levels=np.sqrt(np.mean(pcm[:len(pcm)//800*800].reshape(-1,800)**2,axis=1))
        evidence.update(peak=dbfs(np.max(np.abs(pcm))),rms=dbfs(np.sqrt((pcm**2).mean())),noiseFloor=dbfs(np.percentile(levels,10)) if len(levels) else None,
                        pcm=audio_hash(file),audioMs=round(len(pcm)/8))
        quiet=np.where(levels<.001)[0]
        for g in np.split(quiet,np.where(np.diff(quiet)>1)[0]+1) if len(quiet) else []:
            if len(g)>=10:evidence['silence'].append([int(g[0])*100,int(g[-1]+1)*100])
        if evidence['peak']>=-.2:add(0,dur,'峰值接近满幅，存在削波风险','降低过响的声轨并复测。','中','中')
        if abs(evidence['audioMs']-dur)>80:add(0,dur,'音画时长偏差超过 80 毫秒','核对采样率和尾点。','高')
        if evidence['silence']:add(*evidence['silence'][0],'连续静音超过一秒','确认是否有意留白。','提示')
    return dict(video=info,frames=frames,subtitleCount=len(cues),seams=seams,audio=evidence,issues=issues,blackFrames=len(black),
            label='前 2.2 秒已请求 AI 标识，须目检' if p.get('ai_label') else '未启用 AI 标识',tracks=[k for k in ('music','ambience','effect') if p.get(k)],
            review='逐帧低分辨率亮度与接缝、音轨电平和时长。底噪为低分位电平估计。表演、口型、对白语义和动作自然度仍需人工或模型复核。')

def package(p,folder,out):
    selected=inputs(p)
    paths={a['asset'] for a in selected}
    for a in p['catalog']:
        if a.get('image') and path(p,a['image']).is_file():paths.add(a['image'])
    mapped={a:'assets/'+db.file_digest(path(p,a))+Path(a).suffix.lower() for a in paths}
    f=folder/'edit.zip'
    clean=deepcopy(p)
    for k in ('dialog','decisions','manual','summary','mentions','policy','plan','master','changes','style_history'):clean.pop(k,None)
    for s in clean['shots']:
        s['variants']=[v for v in s['variants'] if v['id']==s['selected']]
        for v in s['variants']:v['generation']=None
    def scrub(v):
        if isinstance(v,list):return [scrub(x) for x in v]
        if isinstance(v,dict):return {k:scrub(x) for k,x in v.items() if k not in ('credential','key_env','receipt','provider_config','reasoning_content','history','api_key','art','models')}
        if isinstance(v,str) and v in mapped:return mapped[v]
        if isinstance(v,str):return re.sub(r'(?i)https?://\S+|(?:bearer\s+|sk-)[\w.-]{6,}','[已移除链接或凭据]',v)
        return v
    with zipfile.ZipFile(f,'w',zipfile.ZIP_STORED,allowZip64=True) as z:
        z.writestr('project.json',dump(scrub(clean)))
        z.writestr('timeline.json',dump(timeline(p)))
        z.writestr('README.txt','以 project.json 的原始素材、入出点与分轨继续剪辑。可在导演工作台新项目中导入本包。无需安装插件。')
        z.write(folder/'subtitles.srt','subtitles.srt')
        for b,a in {b:a for a,b in mapped.items()}.items():z.write(path(p,a),b)
    out['package']=rel(p,f)

def render(t,tier='preview',keep_audio=None):
    p=t['cut'];verify_inputs(p)
    need(len(p['shots']) and all(db.active_variant(s) for s in p['shots']),'目前有缺片镜头，请先填补或手动导入。')
    need(sum(studio.length(s) for s in p['shots'])<=900000,'单次导演合片最多 15 分钟，请按集制作。')
    run=t['r']['id'];d=root(t)/('film-'+uuid4().hex[:8])
    trail=[]
    def progress(x):
        trail.append(x)
        check(t,x)
    res=media.render(p,d,tier,progress,reuse=True)
    f=path(p,res['video'])
    if keep_audio:
        old=path(p,keep_audio['video'])
        need(old.is_file() and db.file_digest(old)==keep_audio['sha256'],'原版成片已变化。')
        tmp=d/'sound.mp4'
        media.run([media.FFMPEG,'-loglevel','error','-i',f,'-i',old,'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',tmp])
        tmp.replace(f)
        need(audio_hash(f)==keep_audio['qc']['audio']['pcm'],'未能保持原版音轨，已停止采纳。')
    check(t,'逐帧检测亮度、接缝、声轨和字幕时间')
    report=inspect(p,f,res['cues'],run)
    need(abs(report['frames']-round(timeline(p)[-1]['end']*p['fps']/1000))<=1,'视频帧数异常，请检查源片。')
    out=dict(video=rel(p,f),sha256=db.file_digest(f),srt=res['subtitles'],qc=report,timeline=timeline(p),tier=tier,
             reused=[x.split()[-1] for x in trail if x.startswith('复用剪辑缓存')],rendered=[x.split()[1] for x in trail if x.startswith('处理 ')])
    db.write_json(d/'review.json',report);out['report']=rel(p,d/'review.json')
    package(p,d,out)
    return out
def repair(t,out):
    src=t['cut'];p=deepcopy(src);done=[]
    for issue in out['qc']['issues']:
        if issue['problem']!='字幕错位':continue
        s=db.shot_for(p,issue['shot'])
        if studio.protected(s) or s['id'] in t['r']['permit']['locks']:continue
        n=studio.length(s)
        a=min(n-80,max(0,s['voice_offset_ms'] if s.get('voice') else 0))
        s.update(caption_start_ms=a,caption_end_ms=n)
        done.append(s['id'])
    if not done:return out
    check(t,'字幕越界，收回出点并按对白起点重新对齐')
    t['cut']=p
    try:new=render(t,out['tier'],out)
    except Exception:
        t['cut']=src;raise
    def bugs(q):return {(x['shot'],x['problem']) for x in q['qc']['issues'] if x['severity']!='提示'}
    prev=bugs(out);after=bugs(new);ok=after<prev
    result=new if ok else out
    if not ok:t['cut']=src
    result['repair']=dict(before=out['report'],after=new['report'],beforeVideo=out['video'],afterVideo=new['video'],resolved=sorted(prev-after),remaining=sorted(prev&after),added=sorted(after-prev),kept=ok,shots=done)
    return result

def hashes(file):
    ans=media.run([media.FFMPEG,'-loglevel','error','-i',file,'-an','-pix_fmt','yuv420p','-f','framemd5','-'],timeout=120)
    return [x.rsplit(',',1)[-1].strip() for x in ans.stdout.splitlines() if x and not x.startswith('#')]

def pair(t,s,lo,hi,original):
    p=t['cut'];v=db.active_variant(s);fps=p['fps']
    need(v and not studio.protected(s),'缺少可用选片或目标镜头已保护。')
    need(abs((v.get('fps') or 0)-fps)<.01,'源片与项目帧率不一致。先手动转换为项目帧率，再做逐帧修改。')
    need(0<=lo<hi<=studio.length(s) and hi-lo>=320,'选区过短或超出该镜，请重选。')
    src=path(p,v['asset']);need(db.file_digest(src)==v['sha256'],'原始视频已变更。')
    start=round((s['start_ms']+lo)*fps/1000);end=round((s['start_ms']+hi)*fps/1000)
    need(end>start and v['duration_ms']<=120000,'请将较长素材先裁为不超过两分钟的候选。')
    rows=timeline(p);row=next(x for x in rows if x['id']==s['id'])
    a=row['start']+lo;b=row['start']+hi
    left=max(0,min(a-2250,row['start']-1200));right=min(rows[-1]['end'],max(b+2250,row['end']+1200))
    folder=root(t)/('ab-'+uuid4().hex[:8]);folder.mkdir()
    clip=path(p,original['video']);need(clip.is_file() and db.file_digest(clip)==original['sha256'],'原版预览已变化，请先重新合片。')
    result=dict(shot=s['id'],version=v['id'],start=a,end=b,lo=lo,hi=hi,left=left,right=right,source=v['sha256'],choices={},original=original['video'])
    old=hashes(src)
    need(end<=len(old)+1,'选区超过源片可解码帧。')
    ref=folder/'original.mp4'
    media.run([media.FFMPEG,'-loglevel','error','-ss',left/1000,'-i',clip,'-t',(right-left)/1000,'-c:v','libx264','-preset','veryfast','-threads','3','-c:a','aac','-ar','48000','-movflags','+faststart',ref])
    result['reference']=rel(p,ref);total=end-start
    need(len(set(old[start:end]))>1,'末段没有可变速的动作。请改用局部构图或更换候选，系统没有重新生成。')
    for k,gain in [('A',.72),('B',.38)]:
        check(t,'局部节奏 '+k+' · 保持首尾位置与原声')
        f=folder/(k+'.mp4')
        # Remap only the selected CFR frames. Fixed points at both ends, lossless video elsewhere.
        def lut(st,en):
            n=en-st-1
            return f"setpts='if(between(N,{st},{en-1}),(N-{gain}*(N-{st})*({en-1}-N)/{n})/({fps}*TB),N/({fps}*TB))',fps={fps}:round=near"
        media.run([media.FFMPEG,'-v','error','-i',src,'-map','0:v:0','-map','0:a?','-vf',lut(start,end),'-pix_fmt','yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','0','-c:a','copy',f])
        new=hashes(f)
        need(len(old)==len(new) and old[:start]==new[:start] and old[end:]==new[end:],'选区外帧不一致，拒绝局部候选。')
        if v['audio']:need(audio_hash(src)==audio_hash(f),'源片声音有差异。')
        num=sum(x!=y for x,y in zip(old,new))
        need(num>0,'选区变化不足，请改用其他素材。')
        shown=folder/(k+'-view.mp4')
        # Preview the candidate on the exact same alignment, with original mix and fixed subtitle timing.
        proj=deepcopy(p);shot=db.shot_for(proj,s['id']);item=bind(proj,shot,f,'局部节奏 '+k,t['r']['id'])
        shot.update(start_ms=s['start_ms'],end_ms=s['end_ms'])
        for line in shot['lines']:
            if line['variant']==v['id']:line['variant']=item['id']
        item['trim']=[s['start_ms'],s['end_ms']]
        u=folder/k;u.mkdir()
        media.subtitles(proj,db.timeline(proj),u,original['qc']['video']['height'])
        w,h=original['qc']['video']['width'],original['qc']['video']['height']
        offset=(row['start']-left)/1000
        vf=f"[1:v]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS-STARTPTS+{row['start']/1000}/TB,subtitles=captions.ass,setpts=PTS-{left/1000}/TB[m];[0:v][m]overlay=enable='between(t,{(a-left)/1000},{(b-left-1)/1000})':eof_action=pass[v]"
        media.run([media.FFMPEG,'-v','error','-i',ref,'-ss',s['start_ms']/1000,'-i',f,'-filter_complex_threads','2','-filter_complex',vf,
                   '-map','[v]','-map','0:a','-t',(right-left)/1000,'-c:v','libx264','-threads','3','-preset','veryfast','-c:a','copy','-movflags','+faststart',shown],cwd=u)
        need(audio_hash(shown)==audio_hash(ref),'对比片段音轨不一致。')
        result['choices'][k]=dict(clip=rel(p,shown),file=rel(p,f),sha256=db.file_digest(f),changed=num,unchanged=len(old)-total,
              gain=gain,offset=round(gain*(total-1)/4*1000/fps),audio=True,frames=len(new),first=start,last=end)
    return result

def sample(t,s,at):
    import numpy as np
    from PIL import Image
    p=t['cut'];v=db.active_variant(s)
    need(v and 0<=at<studio.length(s),'请选中视频并提供镜内有效毫秒位置。')
    f=path(p,v['asset'])
    need(db.file_digest(f)==v['sha256'],'源片已变化，请重新确认。')
    frame=1000/max(1,v['fps']);start=s['start_ms'];end=s['end_ms']
    points=[min(max(start,round(start+at+d*frame)),max(start,end-round(frame))) for d in (-1,0,1)]
    board=Image.new('RGB',(576,240));light=[]
    for i,pos in enumerate(points):
        check(t)
        rgb=raw(['-ss',pos/1000,'-i',f,'-an','-frames:v','1','-vf','scale=192:240:force_original_aspect_ratio=decrease,pad=192:240:(ow-iw)/2:(oh-ih)/2,format=rgb24','-threads','1','-f','rawvideo','-'])
        need(len(rgb)==192*240*3,'抽帧未取得有效画面。')
        img=Image.frombytes('RGB',(192,240),rgb);board.paste(img,(192*i,0))
        light.append(round(float(np.asarray(img.convert('L')).mean()),2))
    dst=root(t)/('frame-'+uuid4().hex[:12]+'.png');board.save(dst)
    return dict(image=rel(p,dst),shot=s['id'],version=v['id'],at=at,sourceMs=points,luma=light,source='本机抽帧，亮度包含画幅留边，不能证明整段动作。')
