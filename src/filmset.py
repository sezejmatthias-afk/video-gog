"""Video Gog Blender bridge. No shell, no model-generated code, local files only."""
from pathlib import Path
import os,sys,json,shutil,subprocess,time,tempfile,math,re,threading,zipfile,hashlib
import project_store as db
import studio,media
from project_store import UserError
from uuid import uuid4

FORMATS={'.blend','.glb','.gltf','.fbx','.obj','.bvh','.stl','.ply'}
BUILTINS=('human','parcel','bench','cube','letter')
LOCK=threading.Lock()
ACTIVE={}
CANCEL=set()
def exe():
    for path in [os.environ.get('VIDEOGOG_BLENDER',''),shutil.which('blender.exe') or '',*sorted(Path(os.environ.get('ProgramFiles','C:/Program Files'),'Blender Foundation').glob('Blender */blender.exe'),reverse=True)]:
        if path and Path(path).is_absolute() and Path(path).name.lower()=='blender.exe' and Path(path).is_file():return Path(path).resolve()
    raise UserError('没有找到本机 Blender，请检查安装位置或设置 VIDEOGOG_BLENDER 指向 blender.exe。')

def status():
    try:
        path=exe()
        p=subprocess.run([str(path),'--version'],capture_output=True,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
        return dict(version=p.stdout.decode('utf8','replace').splitlines()[0],path=str(path))
    except Exception:return dict(version='',path='')

def run(data,progress=lambda msg:None,key=None,checkpoint=None):
    path=exe()
    if key:progress('等待本机 Blender')
    with LOCK,tempfile.TemporaryDirectory(prefix='VG-') as folder:
        root=Path(folder)
        bridge=root/'render.py'
        if hasattr(__loader__,'archive'):
            with zipfile.ZipFile(__loader__.archive) as z:bridge.write_bytes(z.read('blender_worker.py'))
        else:bridge.write_bytes(Path(__file__).with_name('blender_worker.py').read_bytes())
        (root/'args.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        cmd=[str(path),'-b','--factory-startup','--disable-autoexec','--offline-mode','--python-exit-code','5','--python',str(bridge)]
        if checkpoint:checkpoint()
        if key in CANCEL:raise UserError('已停止本次本机渲染。')
        with open(root/'console.txt','wb') as log:
            proc=subprocess.Popen(cmd,cwd=root,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            if key:ACTIVE[key]=proc
            last='';start=time.monotonic()
            try:
                while proc.poll() is None:
                    if checkpoint:checkpoint()
                    if key in CANCEL or time.monotonic()-start>(1800 if key else 160):
                        proc.kill();proc.wait()
                        raise UserError('已停止本次本机渲染。' if key in CANCEL else 'Blender 超时，建议减小场景或使用快速预览。')
                    try:
                        msg=(root/'progress.txt').read_text(encoding='utf8')
                        if msg and msg!=last:progress(msg);last=msg
                    except (OSError,UnicodeError):pass
                    time.sleep(.35)
            finally:
                if key:ACTIVE.pop(key,None)
                if proc.poll() is None:proc.kill();proc.wait()
        if key in CANCEL:raise UserError('已停止本次本机渲染。')
        out=root/'result.json'
        if proc.returncode or not out.exists():
            err=(root/'console.txt').read_bytes()[-3000:].decode('utf-8','replace')
            problem=next((s[:230] for s in reversed(err.splitlines()) if re.match(r'^\w*(Error|Exception):',s)),None)
            raise UserError('Blender 处理失败。'+(problem or '请检查模型、贴图、本机内存与显卡。'))
        return json.loads(out.read_text(encoding='utf8'))

def import_model(pid,name,tmp,rev):
    with db.LOCK:studio.check_rev(db.get(pid),dict(rev=rev))
    suffix=tmp.suffix.lower()
    if suffix not in FORMATS:raise UserError('不支持的三维格式。')
    sha=db.file_digest(tmp)
    file='assets/'+sha+suffix
    a=next((m for m in db.get(pid).get('models',[]) if m['asset']==file),None)
    if a and db.file_path(pid,file).is_file():return
    info=run(dict(op='inspect',path=str(tmp)))
    with db.LOCK:
        p=db.get(pid);studio.check_rev(p,dict(rev=rev))
        path=db.file_path(pid,file);path.parent.mkdir(exist_ok=True)
        if not path.exists():tmp.replace(path)
        if not a:
            p.setdefault('models',[]).append(dict(id='m'+sha[:16],asset=file,sha256=sha,name=name[:150],bytes=path.stat().st_size,**info))
        studio.record(p,dict(op='导入三维资产'));db.save(p,'media')

def model(p,tag):
    m=next((m for m in p.get('models',[]) if m['id']==tag),None)
    if not m or not re.fullmatch(r'assets/[a-f0-9]{64}\.[a-z0-9]+',m['asset']) or Path(m['asset']).suffix not in FORMATS:raise UserError('未找到工程中的三维资产。')
    return m

def numbers(data,spec):
    out={}
    for key,lo,hi,default in spec:
        n=data.get(key,default)
        if type(n) not in [float,int] or not math.isfinite(n) or not lo<=n<=hi:raise UserError('调度参数 '+key+' 必须在 '+str(lo)+' 到 '+str(hi)+' 之间。')
        out[key]=round(n,4)
    return out
CAMS=[('yaw',-720,720,12),('distance',.1,500,4.8),('height',-50,100,1.4),('focus',-50,100,1.05),('pan',-100,100,0),('depth',-100,100,0),('fov',8,125,36)]
ACTS=[('x',-100,100,0),('y',-100,100,0),('z',-20,60,0),('r',-1080,1080,0),('pose',0,8,0),('arm',-120,120,0),('head',-90,90,0)]
def keys(rows,spec):
    if not isinstance(rows,list) or not 1<=len(rows)<=40:raise UserError('每条轨道需要 1 至 40 个关键帧。')
    result=sorted([numbers(r,[('t',0,100,0)]+spec) for r in rows],key=lambda r:r['t'])
    if len(set(r['t'] for r in result))!=len(rows):raise UserError('同一轨道的关键帧时间不能重合。')
    if any(r.get('pose',0)%1 for r in result):raise UserError('姿势必须为整数编号。')
    return result

def validate(p,raw):
    def choice(k,choices,default):
        v=raw.get(k,default)
        if v not in choices:raise UserError('不支持的设置 '+k)
        return v
    plan=dict(camera=keys(raw['camera'],CAMS),set=db.integer(raw.get('set',0),0,4,'布景'),
              ease=choice('ease',['smooth','linear','hold'],'smooth'),light=choice('light',['day','warm','night'],'day'),
              tracks=[],native=bool(raw.get('native')),scene=raw.get('scene',''))
    if plan['scene']:
        a=model(p,plan['scene'])
        if not a.get('meshes'):raise UserError('请选择有几何体的场景文件。')
        if plan['native'] and not a.get('cameras'):raise UserError('这个文件没有摄影机，取消沿用原机位后再试。')
    elif plan['native']:raise UserError('请先选择含摄影机的场景。')
    if not isinstance(raw['tracks'],list) or len(raw['tracks'])>12 or not raw['tracks'] and not plan['scene']:
        raise UserError('请选择一个场景或添加 1 至 12 条对象轨道。')
    for i,v in enumerate(raw['tracks']):
        asset=v['asset'];motion=v.get('motion','')
        if asset not in BUILTINS:
            m=model(p,asset)
            if not m['meshes']:raise UserError('纯动作文件请放在骨骼动作栏。')
        if motion:
            if asset in BUILTINS or not m['bones']:raise UserError('动作迁移需要已绑定骨骼的目标角色。')
            if not model(p,motion)['bones']:raise UserError('动作源需要骨骼数据。')
        vals=numbers(v,[('size',.005,100,1.8),('begin',-50000,50000,1),('end',-50000,50000,0),('loops',1,50,1),('delay',0,99,0),('until',1,100,100)])
        if vals['delay']>=vals['until'] or vals['loops']%1:raise UserError('动作入点须早于出点，循环次数须为整数。')
        if vals['end'] and vals['end']<=vals['begin']:raise UserError('动作源尾帧须大于首帧，自动取全长请将尾帧填 0。')
        plan['tracks'].append(dict(asset=asset,name=db.text(v.get('name','对象'),64),motion=motion,keys=keys(v['keys'],ACTS),
                    mapping=db.text(v.get('mapping',''),5000),clip=db.text(v.get('clip',''),180),freeze=bool(v.get('freeze')),root=bool(v.get('root')),
                    carry=db.integer(v.get('carry',0),0,12,'跟随人物'),give=db.integer(v.get('give',0),0,12,'接收人物'),
                    when=db.integer(v.get('when',50),1,99,'交接时间'),**vals))
    for i,tr in enumerate(plan['tracks']):
        for val in (tr['carry'],tr['give']):
            if val and (val>len(plan['tracks']) or val==i+1 or plan['tracks'][val-1]['carry']):raise UserError('请选择有效且互不循环的手部跟随对象。')
        if tr['give'] and not tr['carry']:raise UserError('先选持有人，再选择交接对象。')
    return plan

def sig(p,s):
    return db.digest([s['id'],s.get('filmset'),s['length_ms'],p['ratio'],p['fps']])
def prepare(p,body):
    exe()
    s=db.shot_for(p,body['shot'])
    if studio.protected(s):raise UserError('已保护的镜头请先解锁。')
    if not s.get('filmset'):raise UserError('请先保存调度。')
    validate(p,s['filmset'])
    quality=body.get('quality','draft')
    if quality not in ['draft','motion','full','final','source','pose']:raise UserError('不支持该渲染规格。')
    if s['length_ms']>120000:raise UserError('单镜最多两分钟，请拆镜后再渲染。')
    if quality in ('motion','full') and s['length_ms']>20000:raise UserError('动作小样单镜最多 20 秒，请改用三帧预览或拆镜。')
    pct=numbers(body,[('pct',0,100,50)])['pct'] if quality=='pose' else 50
    return dict(quality=quality,pct=pct,comparison=quality+str(pct),filmhash=sig(p,s))

def edit(p,c):
    import crew,tasks
    op=c['op']
    if op=='film-voice':
        import screenings
        return screenings.apply_voice(p,c)
    if op=='film-config':
        pairs=c['plans']
        if not 1<=len(pairs)<=40:raise UserError('每次保存 1 至 40 个镜头。')
        for opt in pairs:
            s=db.shot_for(p,opt['shot'])
            if studio.protected(s):raise UserError(s['id']+' 已通过或锁定。')
            s['filmset']=validate(p,opt['plan'])
    elif op=='film-adopt':
        j=tasks.find_job(p['id'],c['job'])
        s=db.shot_for(p,c['shot'])
        if j['kind']!='blender' or j['state']!='completed' or j['shot']!=s['id'] or j['filmhash']!=sig(p,s):raise UserError('机位、镜长或调度已变，请使用当前版本重新渲染。')
        frames=j['result']['stills']
        roles=c['roles']
        if not 1<=len(roles)<=3:raise UserError('请先选择静帧。')
        for role,i in roles.items():
            a=frames[db.integer(i,0,len(frames)-1,'索引')]
            if role not in ['layout','first','last','ref']:raise UserError('请选择静帧用途。')
            crew.edit(p,dict(op='crew-frame',role=role,shot=s['id'],image=a))
    else:raise UserError('不支持的操作。')

def control(pid,c):
    import tasks
    if c.get('op') in ('shared','reuse','voices'):
        import screenings
        if c['op']=='voices':return dict(names=screenings.voices())
        return screenings.reuse(pid,c)
    if c.get('op')=='demo':
        with db.LOCK:
            proj=db.get(pid);studio.check_rev(proj,c)
        rev=proj['rev'];ids=[]
        parent=db.project_dir(pid)/'incoming';parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as d,zipfile.ZipFile(__loader__.archive) as pkg:
            for name in ('信使.glb','挥手.bvh'):
                target=Path(d)/name;target.write_bytes(pkg.read('samples/'+name))
                digest=db.file_digest(target)
                import_model(pid,name,target,rev)
                ids.append('m'+digest[:16])
                rev=db.get(pid)['rev']
        return dict(ids=ids)
    if c.get('op')=='batch':
        with db.LOCK:
            p=db.get(pid);studio.check_rev(p,c)
            ids=c['ids']
            if not 1<=len(ids)<=40 or len(set(ids))!=len(ids):raise UserError('请选择 1 至 40 个镜头。')
            jobs=[dict(shot=sid,kind='blender',quality=c['quality'],rev=p['rev']) for sid in ids]
            for job in jobs:prepare(p,job)
            queued=[tasks.enqueue(pid,job) for job in jobs]
            if c.get('combine'):
                queued.append(tasks.enqueue(pid,dict(kind='screening',source='auto',rev=p['rev'],waitFor=queued.copy())))
            return dict(ids=queued)
    j=tasks.find_job(pid,c['id'])
    if j['kind']!='blender':raise UserError('请选择本机渲染任务。')
    if c['op']=='cancel' and j['state'] in ('queued','running'):
        CANCEL.add((pid,j['id']));return dict(stopped=True)
    if c['op']=='open' and j['state']=='completed':
        path=db.file_path(pid,'runs/'+j['id']+'/scene.blend')
        if not re.fullmatch('[a-f0-9]{12}',j['id']) or not path.is_file() or path.name!='scene.blend':raise UserError('未找到镜头工程。')
        # Let the user edit a new independent copy. Never overwrite a prior handoff.
        output=path.with_name('VG-'+j['shot']+'-'+uuid4().hex[:8]+'.blend')
        shutil.copyfile(path,output)
        subprocess.Popen([str(exe()),'--disable-autoexec','--offline-mode',str(output)],cwd=exe().parent,creationflags=subprocess.CREATE_NO_WINDOW)
        return dict(path=str(output))
    raise UserError('任务状态已变，请刷新任务。')

def render(p,j,folder,progress):
    s=db.shot_for(p,j['shot'])
    plan=validate(p,s['filmset'])
    files={}
    for tag in [plan['scene']]+[t[k] for t in plan['tracks'] for k in ('asset','motion')]:
        if not tag or tag in BUILTINS or tag in files:continue
        a=model(p,tag);path=db.file_path(p['id'],a['asset'])
        if not path.exists() or db.file_digest(path)!=a['sha256']:raise UserError('三维源文件缺失或变化，请重新导入。')
        files[tag]=str(path)
    total=max(2,round(s['length_ms']/1000*p['fps']))
    quality=j['quality']
    samples=total if quality=='full' else min(total,max(3,round(s['length_ms']/1000*12))) if quality=='motion' else min(total,3)
    indices=sorted(set([1+round(i*(total-1)/(samples-1)) for i in range(samples)]))
    if quality in ('source','pose'):indices=[1+round(j.get('pct',50)*(total-1)/100)]
    if shutil.disk_usage(folder).free<350*1024**2:raise UserError('本机剩余空间不足 350 MB，请先腾出空间。')
    key=(p['id'],j['id'])
    try:
        result=run(dict(op='build',plan=plan,files=files,folder=str(folder),fps=p['fps'],ratio=p['ratio'],
                        frames=total,indices=indices,quality=quality,title=s['id']+' · '+s['title']),progress,key)
        video=None
        if quality in ('motion','full'):
            progress('合成动作小样')
            video=folder/'motion.mp4'
            media.run([media.FFMPEG,'-v','error','-y','-framerate',str(len(indices)*1000/s['length_ms']),'-i',folder/'still-%04d.png','-r',p['fps'],'-t',s['length_ms']/1000,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-threads',4,video])
        from PIL import Image
        if not (folder/'scene.blend').exists():raise UserError('未生成 Blender 工程。')
        stash=[]
        for i in sorted({0,len(indices)//2,len(indices)-1}):
            f=folder/('still-%04d.png'%i)
            with Image.open(f) as im:im.verify()
            sha=db.file_digest(f);relative='assets/'+sha+'.png'
            dest=db.file_path(p['id'],relative);dest.parent.mkdir(exist_ok=True)
            if not dest.is_file():
                try:os.link(f,dest)
                except OSError:shutil.copyfile(f,dest)
            stash.append((indices[i],relative,sha))
        with db.LOCK:
            if key in CANCEL:raise UserError('已停止本次本机渲染。')
            live=db.get(p['id']);stills=[]
            for frame,relative,sha in stash:
                a=studio.asset(live,'参考图',s['id']+' · Blender F'+str(frame),image=relative,sha256=sha)
                stills.append(dict(id=a['id'],version=1,frame=frame,image=relative))
            studio.record(live,dict(op='Blender 静帧入库',shot=s['id']))
            db.save(live,'media')
        if video:
            for i in range(len(indices)):
                if i not in {0,len(indices)//2,len(indices)-1}:(folder/('still-%04d.png'%i)).unlink(missing_ok=True)
        db.write_json(folder/'镜头调度.json',dict(shot=s['id'],plan=plan,frames=total,indices=indices,info=result))
        return dict(blend=media.relative(p,folder/'scene.blend'),stills=stills,report=media.relative(p,folder/'镜头调度.json'),
                    video=media.relative(p,video) if video else '',**result)
    finally:CANCEL.discard(key)
