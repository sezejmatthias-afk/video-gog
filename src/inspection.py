"""Signal-based local review. Findings are timecoded questions for a human editor."""
from pathlib import Path
from tempfile import TemporaryDirectory
import project_store as db
import studio, media
import sys, os, json
from functools import lru_cache

@lru_cache(maxsize=1)
def face_runtime():
    root=Path(sys.base_prefix)
    python=root/'python.exe'
    if python.is_file() and (root/'Lib/site-packages/skimage/data/lbpcascade_frontalface_opencv.xml').exists():
        return python
    return None

def detect(frames,w,h):
    import numpy as np
    from skimage.feature import Cascade
    import skimage
    detector=Cascade(str(Path(skimage.__file__).parent/'data/lbpcascade_frontalface_opencv.xml'))
    with Path(frames).open('rb') as f:
        result=[]
        while raw:=f.read(w*h*3):
            rgb=np.frombuffer(raw,dtype=np.uint8).reshape(h,w,3)
            boxes=detector.detect_multi_scale(rgb,scale_factor=1.2,step_ratio=1.3,min_size=(44,44),max_size=(min(w,h),min(w,h)),min_neighbor_number=5)
            result.append([[int(a[key]) for key in ('c','r','width','height')] for a in boxes])
    print(json.dumps(result))


if __name__=='__main__':
    detect(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
    sys.exit(0)



def signature(p,episode):
    return db.digest([episode,[(s['id'],s['episode'],s['selected'],s['start_ms'],s['end_ms'],s.get('voice'),s.get('voice_offset_ms'),
                 s.get('voice_trim_ms'),s.get('voice_end_ms'),s.get('mute'),s.get('notes_on_frame'),s.get('scene_no'),s.get('refs')) for s in p['shots']
                 if not episode or episode==s['episode']],p['mix']])


def scan(p,job,out,progress):
    try:
        import cv2, numpy as np
        face=None
        xml=Path(cv2.data.haarcascades)/'haarcascade_frontalface_default.xml'
        if hasattr(cv2,'CascadeClassifier') and xml.is_file():
            face=cv2.CascadeClassifier(str(xml))
            if face.empty(): face=None
        cv2.setNumThreads(2)
    except ImportError:
        raise db.UserError('本机未安装 OpenCV。可用 12 帧审片和批注逐镜检查。')
    flags=[]
    stats=[]
    previous=None
    paths=p['shots']
    def warn(kind,at,why):
        at=max(s['start_ms'],min(s['end_ms']-1,int(at)))
        if any(a['shot']==s['id'] and a['kind']==kind and abs(a['at']-at)<750 for a in flags[-12:]): return
        if len(flags)<500: flags.append(dict(kind=kind,at=at,shot=s['id'],variant=s['selected'],why=why))
    for i,s in enumerate(paths):
        v=db.active_variant(s)
        row=dict(shot=s['id'],variant=s['selected'],samples=0,face_samples=0,lip='未检查',picture='未检查')
        stats.append(row)
        if not v:
            row.update(picture='未检查 · 未选片')
            previous=None
            continue
        progress('本地审片 '+str(i+1)+' / '+str(len(paths))+'　'+s['id'])
        source=db.file_path(p['id'],v['asset'])
        if not source.exists():
            row.update(picture='未检查 · 素材缺失')
            previous=None
            continue
        duration=studio.length(s)/1000
        rate=min(10,max(.1,1400/duration))
        small=320
        w,h=(small,round(small*v['height']/v['width'])) if v['width']>=v['height'] else (round(small*v['width']/v['height']),small)
        w=max(2,w);h=max(2,h)
        nbytes=w*h*3
        sound=s.get('voice')
        silent=(p['mix'].get('voice' if sound else 'source') or {}).get('mute') or (not sound and (s['mute'] or not v['audio']))
        with TemporaryDirectory(dir=out) as temp:
            raw=Path(temp)/'video.rgb'
            pcm=Path(temp)/'voice.pcm'
            media.run([media.FFMPEG,'-loglevel','error','-ss',s['start_ms']/1000,'-i',source,'-t',duration,
                       '-an','-vf',f'fps={rate},scale={w}:{h}','-pix_fmt','rgb24','-f','rawvideo','-threads',2,raw])
            audio=None
            face_boxes=[]
            mouths=[r for r in s['notes_on_frame'] if r.get('box') and r['variant']==v['id'] and '口型' in r['note']]
            if not silent and rate>=6 and not face and face_runtime() and not mouths and min(w,h)>=44:
                try:
                    det=media.run([face_runtime(),'-E','-s',db.PACKAGE,'inspect',raw,w,h],timeout=120)
                    face_boxes=json.loads(det.stdout)
                except (db.UserError,ValueError): pass
            row['method']='人工嘴部框' if mouths else '正脸下部' if face or face_boxes else '无'
            if not silent and rate>=6 and (face or face_boxes or mouths):
                audiofile=db.file_path(p['id'],sound['asset']) if sound else source
                trim=(s.get('voice_trim_ms',0) if sound else s['start_ms'])/1000
                span=min(duration,(s.get('voice_end_ms') or sound['duration_ms'])/1000-trim) if sound else duration
                if audiofile.exists() and span>0:
                    media.run([media.FFMPEG,'-loglevel','error','-ss',trim,'-i',audiofile,'-t',span,'-vn','-ac',1,'-ar',8000,'-f','s16le',pcm])
                    audio=np.fromfile(pcm,dtype='<i2').astype('float32')/32768
            n=raw.stat().st_size//nbytes
            if not n:
                row['picture']='未检查 · 选段过短'
                previous=None
                continue
            prev=None;last_mouth=None;last_lum=None;last_diff=0;last_shift=None
            still=0; quiet_mouth=0; twitch=0; patches={}
            regions=[r for r in s['notes_on_frame'] if r.get('box') and r['variant']==v['id']]
            row.update(samples=n,hz=round(rate,2),picture='已抽样')
            with raw.open('rb') as frames:
                for f in range(n):
                    rgb=np.frombuffer(frames.read(nbytes),dtype='uint8').reshape(h,w,3)
                    at=s['start_ms']+round(f*1000/rate)
                    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
                    mean=np.array(cv2.mean(rgb)[:3])
                    lum=gray.mean()
                    if f==0 and previous and (s['episode'],s['scene_no'])==previous[:2] and np.linalg.norm(mean-previous[2])>85:
                        warn('跨镜色调',at,'与同场前镜 '+previous[3]+' 尾部色调差异明显，复核光线与场景。')
                    if f==n-1: previous=(s['episode'],s['scene_no'],mean,s['id'])
                    if prev is not None:
                        change=float(cv2.absdiff(gray,prev).mean())
                        color=float(np.linalg.norm(mean-last_color))
                        if change>48 or color>85:
                            warn('画面突变',at,'画面差分或色彩突变，确认是否为有意切镜。')
                        d=lum-last_lum
                        if d*last_diff<0 and min(abs(d),abs(last_diff))>42: warn('亮度闪变',at-1000/rate,'亮度突然变化后回落。')
                        last_diff=d
                        still=still+1 if change<.42 and color<1.5 else 0
                        if still==max(2,round(rate*1.3)): warn('画面静止',at-still*1000/rate,'连续约 1.3 秒以上变化极小，请核对是否卡帧。')
                        if rate>=5 and 1<change<55 and min(w,h)>50:
                            shift,conf=cv2.phaseCorrelate(prev.astype('float32'),gray.astype('float32'))
                            shift=np.array(shift)
                            if conf>.36 and 2.3<np.linalg.norm(shift)<.15*max(w,h):
                                twitch=twitch+1 if last_shift is not None and float(shift@last_shift)<-3 else 0
                                if twitch>=2: warn('往复抖动',at-200,'连续反向位移，请排查相机抖动或刻意摇镜。')
                                last_shift=shift
                            else: last_shift=None;twitch=0
                        else: last_shift=None;twitch=0
                    prev=gray;last_lum=lum;last_color=mean
                    for r in regions:
                        if not r['start']<=at<r['end']: continue
                        x,y,x2,y2=[round(a*b) for a,b in zip(r['box'],(w,h,w,h))]
                        if x2<=x or y2<=y: continue
                        val=np.array(cv2.mean(rgb[y:y2,x:x2])[:3])
                        if r['id'] in patches and np.linalg.norm(val-patches[r['id']])>68:
                            warn('圈选区域变色',at,'批注范围内色彩跳变，核对道具、服装或主体移动。')
                        patches[r['id']]=val
                    if audio is None: continue
                    if mouths:
                        region=next((a for a in mouths if a['start']<=at<a['end']),None)
                        if not region: last_mouth=None;quiet_mouth=0;continue
                        x,y,x2,y2=[round(a*b) for a,b in zip(region['box'],(w,h,w,h))]
                    else:
                        faces=face.detectMultiScale(gray,scaleFactor=1.13,minNeighbors=5,minSize=(44,44)) if face else face_boxes[f]
                        if len(faces)!=1: last_mouth=None;quiet_mouth=0;continue
                        x,y,fw,fh=map(int,faces[0])
                        x,y,x2,y2=x+int(.23*fw),y+int(.65*fh),x+int(.77*fw),y+int(.9*fh)
                    roi=gray[y:y2,x:x2]
                    if not roi.size: continue
                    mouth=cv2.resize(roi,(32,14))
                    row['face_samples']+=1
                    begin=round((f/rate-(s['voice_offset_ms']/1000 if sound else 0))*8000)
                    a=audio[max(0,begin):max(0,begin+round(8000/rate))]
                    voice_on=len(a)>0 and (a*a).mean()>.00055
                    if last_mouth is not None:
                        quiet_mouth=quiet_mouth+1 if voice_on and cv2.absdiff(mouth,last_mouth).mean()<4 else 0
                        if quiet_mouth>=round(rate*.6): warn('声画需复听',at-500,'有声时单人嘴部变化偏小。可能是旁白、配乐或口型不同步。')
                    last_mouth=mouth
            row['lip']='已粗查 · '+row['method'] if row['face_samples']>=rate*.6 else (
              '未检查 · 无可用声音' if silent else '未检查 · 采样率过低或缺少正脸检测器' if audio is None else '未检查 · 单人正脸不足')
    result=dict(stats=stats,flags=flags,limitation='基于原选段抽样、色差、位移和声音能量，仅供复核。不会判断人物身份、语义穿帮或音素级同步。')
    report=out/'智能审片.json'
    db.write_json(report,result)
    return dict(result,report=media.relative(p,report))
