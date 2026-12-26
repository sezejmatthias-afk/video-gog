"""6.1: one bounded shot plan shared by the director, approval preview and media tools."""
from copy import deepcopy
import re,shutil,time,uuid
import project_store as db, studio, filmset, media, reel_media as rm
from project_store import UserError
from agcontext import need,integer,short
from PIL import Image
NAMES={'api':'直接用 API','blender':'Blender → API','reuse':'复用素材','hold':'保留 / 待处理','local':'仅 Blender'}
PROFILE='4 GB 轻量 · Workbench · 640 px · 串行三帧'
GIVE=r'交接|交给|递给|递出|递过|接过|接住|传递|交到|搀扶|拥抱|握手|hand.?off|hands? over|embrace'
REACH=r'拿起|抓住|拾起|提起|弯腰|(?<!避)(?<!离)开门|关门|推门|拉门|推过门缝|敲门|拥住|触碰前|伸向|伸出手|拉开|伸手|取出|放下|夹起|捡起|转动门|opens? (?:a |the )?door|pick[s]? up'
MOVE=r'走进|走向|走出|走近|走过|冲进|后退|穿过|转身|跑向|起身|坐下|追逐|追赶|绕过|走位|奔跑|跨过|迈步|向前半步|后退半步|回身|起立|walk[s]? (?:to|into|out)|runs? (?:to|into)|turns? around|sits? down'
CAM=r'长镜头|跟拍|环绕|绕拍|跟随|穿行|一镜到底|横移|越肩移动|推轨|tracking shot|dolly|orbit'
def classify(s):
    if s.get('filmset'):return 'blender','沿用已保存的片场调度与绑定资产'
    if s.get('stage'):return 'blender','沿用本镜三组白模机位和站位'
    txt=' '.join(s.get(k,'') or '' for k in ('action','camera','title','video_prompt','prompt'))
    txt=re.sub(r'(?:不需要|无需|不要|没有|避免|禁止|不做|无)(?:任何)?[^，。、；\n]{0,12}(?:跟拍|走位|运镜|转身|交接|移动|动作)','',txt)
    for pat,reason in [(GIVE,'双人接触或交接'),(REACH,'手部与道具接触'),(MOVE,'人物走位或姿态变化'),(CAM,'连续机位运动'),('群像|多人|三人|人群|群演|错身','多人空间关系')]:
        m=re.search(pat,txt,re.I)
        if m:return 'blender',reason+' · '+m[0]
    if s.get('prop_in') and s.get('prop_out') and s['prop_in']!=s['prop_out']:return 'blender','道具首尾状态发生变化'
    return 'api','已有构图，直接沿用静帧' if s.get('first') else '以表情、对白或环境为主，省去三维步骤'

def configure(t,u):
    r=t['r'];g=r['question']
    if not u.get('hybrid') is True or r['action']!='make' or r['readOnly'] or r.get('maskTarget') or r['noGenerate']:return
    pins=u.get('routes',{})
    need(isinstance(pins,dict) and all(k in r['ids'] and val in ('api','blender','hold','local') for k,val in pins.items()),'请核对每镜指定的方式。')
    localOnly=bool(re.search(r'只(?:要|渲染|做|用)?(?:三帧|三维|Blender)|仅(?:做|用)?(?:三维|Blender)|只做本地三维',g,re.I))
    if re.search(r'不(?:要|用|许)?(?:调用|走|用)?\s*(?:视频)?API|只(?:用|做)?(?:本机|本地)|不外发|仅预演',g,re.I):
        need(not r['permit']['services'],'要求本地处理时请关闭媒体外发。')
    if localOnly:need(not r['permit']['services'],'你要求仅本机制作，请先关闭媒体外发。')
    enable=u.get('blender',True) is True and not re.search(r'(?:不使用|禁用|不要|跳过|不用|不调用)\s*Blender',g,re.I)
    cap=integer(u.get('maxBlender',6),0,40,'三维镜头上限') if enable else 0
    r['hybrid']=dict(max=cap,pins=pins,localOnly=localOnly,redraw=u.get('redraw') is True and not localOnly,profile=PROFILE)
    r['shotPlan']=plan(t)
    t['work'].pop('routing',None)
    r['studioInfo']['routing']=dict(profile=PROFILE,max=cap,localOnly=localOnly,redraw=r['hybrid']['redraw'],rows=r['shotPlan'],mock=r['mock'])

def plan(t,advice=None):
    import reel
    r=t['r'];p=t['cut'];opts=r['hybrid'];rows=[];count=0
    for s in p['shots']:
        if not reel.allowed(t,s):continue
        sid=s['id'];manual=opts['pins'].get(sid);way,why=classify(s)
        if s.get('selected'):way,why='reuse','沿用已选镜头'
        elif manual=='hold':way,why='hold','按用户指定'
        elif s.get('variants') and not manual:way,why='reuse','已有可复用候选'
        elif studio.protected(s) or sid in r['permit']['locks']:way,why='hold','已锁定或已通过'
        elif manual:way,why=manual,'按用户指定'
        elif opts['localOnly']:way,why='local','按指令仅预演三帧'
        elif advice and sid in advice and not s.get('filmset') and not s.get('stage'):
            way,why=advice[sid]
        if way in ('local','blender'):
            if count>=opts['max']:way,why='hold','未启用 Blender 或本次三维镜数已达上限，不转为付费生成'
            else:
                count+=1
                if opts['localOnly']:way='local'
        if way=='api' and opts['localOnly']:way,why='hold','仅允许本机三维预演'
        rows.append(dict(shot=sid,route=way,label=NAMES[way].replace("API","Mock") if r["mock"] else NAMES[way],reason=why,manual=bool(manual)))
    return rows

def blocking(p,s):
    if s.get('filmset'):return filmset.validate(p,deepcopy(s['filmset'])),'已存片场'
    stage=s.get('stage') or {}
    def key(t,x=0,y=0,r=0,pose=0):return dict(t=t,x=x,y=y,r=r,pose=pose)
    def track(keys,name='人物',asset='human',size=1.78,**kw):return dict(keys=keys,name=name,asset=asset,size=size,**kw)
    def actor(*rows):return track([key(*a) for a in rows])
    txt=' '.join(s.get(f,'') for f in ('title','action','camera','video_prompt'))
    give=re.search(GIVE,txt,re.I);move=re.search(MOVE,txt,re.I);follow=re.search(CAM,txt,re.I)
    wide=p['ratio']=='9:16'
    if stage.get('frames'):
        fs=stage['frames']
        need(len(fs)==3,'白模关键姿态不完整。')
        cam=[dict(t=i*50,**{k:a[k] for k in ('pan','focus','height','yaw','distance','fov')}) for i,a in enumerate(fs)]
        tracks=[]
        for j in range(stage['count']):
            points=[]
            for i,a in enumerate(fs):
                b=a['actors'][j];points.append(dict(key(i*50,b['x'],-b['z'],b['rot'],b['pose']),arm=b['arm'],head=b['head']))
            tracks.append(track(points,'人物 '+str(j+1)))
        prop=stage.get('prop',0)
        if prop:
            tag=['','cube','parcel','letter','bench'][prop]
            if tag=='letter':
                tracks.append(track([key(0,0,-.04)],'信封',tag,.18,carry=1,give=2 if len(tracks)==2 and give else 0))
            else:tracks.append(track([key(i*50,a['propX'],-a['propZ']) for i,a in enumerate(fs)],'道具',tag,.55))
        return filmset.validate(p,dict(set=stage['set'],tracks=tracks,camera=cam)),'白模机位'
    if give:
        tracks=[actor((0,-1.05,0,85),(35,-.64,0,70),(50,-.64,0,70,3),(62,-.64,0,70,3),(100,-.74,0,48)),
                actor((0,.68,0,-62),(36,.64,0,-70),(50,.64,0,-70,4),(62,.64,0,-70,4),(100,.74,0,-25,7))]
        if re.search('递|交接|交给|接过|接住|传递|hand',txt,re.I):
            tracks.append(track([key(0,0,-.04)],'交接物示意','letter',.18,carry=1,give=2,when=50))
        kind='双人空间与接触'
    elif '坐下' in txt:
        tracks=[actor((0,0,0,0),(50,0,0,0,5),(100,0,0,0,5)),track([key(0,0,.18)],'座位','bench',.48)]
        kind='坐姿'
    elif re.search(REACH,txt,re.I):
        tracks=[actor((0,-.45,0,35),(50,-.23,0,60,8),(100,-.28,0,38,7)),track([key(0,.46,-.1)],'接触位示意','cube',.65)]
        kind='伸手接触示意'
    elif re.search('多人|三人|人群|群像',txt):
        tracks=[actor((0,x,.3*abs(x),-25*x),(50,x*.87,0,-40*x,6),(100,x*.8,0,0)) for x in (-.8,0,.8)]
        kind='三人站位'
    else:
        tracks=[actor((0,-.64,.3,70,1),(50,-.12,0,55,1),(100,.38,0,-12,6)) if move else actor((0,0,0,0),(100,0,0,20,6))]
        kind='人物走位' if move else '机位变化'
    distance=(7.2 if wide else 4.6) if len(tracks)>1 else (5.6 if wide else 3.85)
    cam=[dict(t=t,yaw=(i-1)*15 if follow else 4,distance=distance-i*.26 if follow else distance,
              pan=(-.45+i*.38) if follow and move else 0,focus=1.0,height=1.42,fov=36) for i,t in enumerate([0,50,100])]
    location=s.get('scene','')+' '+s.get('title','')
    setting=1 if re.search('车站|站台|月台|列车|火车',location) else 3 if re.search('公园|街道|户外|树林|草坪|庭院|外院|郊外',location) else 2 if re.search('室内|房间|门内|客厅|卧室|教室|办公室|屋内|老宅',location) else 0
    return filmset.validate(p,dict(set=setting,tracks=tracks,camera=cam)),kind

def render(t,s,row):
    import agent
    p=t['cut'];r=t['r']
    duration=studio.length(s)
    need(120<=duration<=120000,'三帧预演需要 0.12 至 120 秒，请先调整镜长。')
    plan,kind=blocking(p,s)
    files={};inputs={}
    for tag in [plan['scene']]+[tr[k] for tr in plan['tracks'] for k in ('asset','motion')]:
        if not tag or tag in filmset.BUILTINS or tag in files:continue
        a=filmset.model(p,tag);f=rm.path(p,a['asset'])
        need(f.is_file() and db.file_digest(f)==a['sha256'],'三维源文件缺失或变化，请重新导入。')
        files[tag]=str(f);inputs[tag]=a['sha256']
    ident=db.digest(['61.v1',s['id'],plan,inputs,p['ratio'],p['fps'],duration])
    cache=rm.path(p,'agent/frames-'+ident+'.json')
    stored=db.read_json(cache,{})
    def apply(bundle,hit):
        picture=bundle['stills']
        row.update(cache=hit,blocking=kind,blend=bundle['blend'],frames=[x['asset'] for x in picture],
                   width=bundle['width'],height=bundle['height'],version=bundle['version'],samples=bundle['indices'],
                   seconds=bundle['seconds'],engine='Workbench',notes=bundle.get('notes',[])[:3])
        if not s.get('filmset'):s['filmset']=plan
        for name,item in [('first',picture[0]),('last',picture[-1])]:
            if not s.get(name):s[name]=deepcopy(item)
        row['preserved']=[n for n,i in [('first',0),('last',-1)] if s[n]['asset']!=picture[i]['asset']]
    if stored and stored.get('fingerprint')==ident:
        try:
            if len(stored['stills'])==3 and all(db.file_digest(rm.path(p,a['asset']))==a['sha256'] for a in stored['stills']) and db.file_digest(rm.path(p,stored['blend']))==stored['sha256']:
                apply(stored,True);return
        except (OSError,KeyError,UserError):pass
    need(shutil.disk_usage(rm.root(t)).free>350*1024**2,'预演空间不足 350 MB。')
    n=max(3,round(duration*p['fps']/1000))
    indices=[1,1+round((n-1)/2),n]
    start=time.monotonic();key=(p['id'],uuid.uuid4().hex)
    def progress(msg):rm.check(t,s['id']+' · '+msg)
    for quality in ['director','economy']:
        folder=rm.root(t)/('block-'+uuid.uuid4().hex[:12]);folder.mkdir()
        try:
            result=filmset.run(dict(op='build',plan=plan,files=files,folder=str(folder),fps=p['fps'],ratio=p['ratio'],
                    frames=n,indices=indices,quality=quality,title=s['id']+' · '+s['title']),progress,key,lambda:agent.gate(t))
            break
        except UserError as err:
            if quality=='economy' or 'Blender 处理失败' not in str(err):raise
            progress('首次渲染失败，降低分辨率后在本机重试一次')
    blend=folder/'scene.blend'
    need(blend.is_file() and blend.stat().st_size>100,'Blender 工程未写完。')
    stills=[]
    for i,num in enumerate(indices):
        f=folder/('still-%04d.png'%i)
        with Image.open(f) as im:
            need(im.size==(result['width'],result['height']) and im.format=='PNG','静帧格式不正确。')
            im.verify()
        asset=rm.asset(p,f,s['id']+' · Blender F'+str(num)+'.png')
        stills.append(asset)
    bundle=dict(fingerprint=ident,stills=stills,blend=rm.rel(p,blend),sha256=db.file_digest(blend),indices=indices,
                version=result['version'],width=result['width'],height=result['height'],notes=result['notes'],seconds=round(time.monotonic()-start,2))
    db.write_json(cache,bundle)
    apply(bundle,False)

def prompt(s):
    return s.get('video_prompt') or s.get('prompt') or '，'.join(x for x in (s['scene'],s['character'],s['action'],s['camera'],s['title']) if x)

def permitted_stills(t,s):
    p=t['cut'];targets=[k for k in ('first','last') if s.get(k)]
    for k in targets:
        a=s[k];path=rm.path(p,a['asset'])
        need(path.is_file() and path.stat().st_size<=8*1024**2,'请核对静帧文件和 8 MB 限制。')
        need(not a.get('sha256') or db.file_digest(path)==a['sha256'],'绑定静帧已变化，需重新预览。')
        with Image.open(path) as im:
            need(im.format in ('PNG','JPEG','WEBP') and not getattr(im,'is_animated',False),'仅可使用静态 PNG、JPEG 或 WebP。')
            im.verify()
    return targets

def make_mock(t,s,row,idx):
    """Exercise image-only request construction; return a local timing board, never a paid result."""
    import provider,reel_art,paint_sim
    p=t['cut'];r=t['r'];targets=permitted_stills(t,s)
    name=rm.root(t)/('mock-'+uuid.uuid4().hex[:12])
    if r['hybrid']['redraw'] and row.get('frames'):
        for k in targets:
            if k in row['preserved']:continue
            f=name.with_name(name.name+'-'+k+'.png')
            with Image.open(rm.path(p,s[k]['asset'])) as im:paint_sim.grade(im.convert('RGBA'),s['image_prompt']).convert('RGB').save(f)
            s[k]=rm.asset(p,f,s['id']+' Mock '+k+'.png')
            row.setdefault('imagePass',[]).append(k)
    body=provider.request_body(p,dict(s,prompt=prompt(s),ref_images=[]),
         dict(extra='{}',model='video-mock',protocol='JSON 任务',duration_key='duration',image_key='first',last_key='last'),studio.length(s)/1000)
    need(all(body[k].startswith('data:image/') for k in targets),'模拟视频只收静帧。')
    row.update(mock=True,attachments=targets,model='本机 Mock · 示意片')
    f=name.with_suffix('.mp4');dur=studio.length(s)/1000
    if row.get('frames'):
        # Static pose hold. No interpolation is presented as generated motion.
        inputs=[s['first']['asset'],row['frames'][1],s['last']['asset']]
        fps=p['fps'];total=round(dur*fps)
        args=[media.FFMPEG,'-v','error','-y']
        filters=[]
        for i,asset in enumerate(inputs):
            args.extend(['-loop','1','-framerate',str(fps),'-i',rm.path(p,asset)])
            w,h=row['width'],row['height']
            frames=round(total*(i+1)/3)-round(total*i/3)
            filters.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,trim=end_frame={frames},setpts=PTS-STARTPTS[c{i}]")
        media.run(args+['-filter_complex_threads','1','-filter_complex',';'.join(filters)+';[c0][c1][c2]concat=n=3:v=1:a=0[v]','-map','[v]','-frames:v',str(total),'-r',str(fps),'-threads','2','-c:v','libx264','-pix_fmt','yuv420p',f])
    else:
        ref=s.get('first') or s.get('last')
        reel_art.animate(f,idx+1,s.get('animatic') or ['house','walk','woman','clock'][idx%4],dur,p['fps'],p['title'],
                         rm.path(p,ref['asset']) if ref else None,lambda:rm.check(t))
    item=rm.bind(p,s,f,'导演 · Mock 示意片',r['id'])
    row.update(variant=item['id'],state='mock',message='本机 Mock · 三帧定时预演' if row.get('frames') else '本机 Mock · 示意片')
    t['work'].setdefault('drawn',[]).append(s['id'])

def cloud_call(t,row,kind,target,description):
    import agent,reel_cloud,reel
    r=t['r']
    sub=dict(id=r['id']+'-h'+str(len(r['ops'])),tool='media_service',label=row['shot']+' · '+kind+' '+target,state='running',at=db.timestamp())
    r['ops'].append(sub)
    try:
        result=reel_cloud.perform(t,dict(kind=kind,shot=row['shot'],target=target or 'first',prompt=description))
        sub.update(state=result.get('status','ok'),result=short(str(result),340))
        row.setdefault('receipts',[]).append(result['receipt'])
        if result.get('remote'):row['remote']=result['remote']
        reel.snapshot(t)
        return result
    except Exception:
        if sub['state']=='running':sub.update(state='failed',result='条件不满足，未提交。')
        raise
    finally:agent.write(t)

def submit(t,s,row):
    import reel_cloud,provider,json
    r=t['r'];p=t['cut'];caps=r['permit'];profiles=t['profiles']
    if 'video' not in profiles:
        row.update(state='local' if row.get('frames') else 'hold',message='未授权视频服务，保留本地结果');return
    cfg=profiles['video'];targets=permitted_stills(t,s)
    if cfg['protocol']=='Seedance':need(studio.length(s)%1000==0,'Seedance 需要整数秒镜长。')
    else:
        need(not json.loads(cfg.get('extra') or '{}'),'逐镜模式不发送自定义扩展，请先移除扩展参数。')
        keys=[cfg['image_key' if x=='first' else 'last_key'] for x in targets]
        need(all(keys) and len(set(keys))==len(keys) and not set(keys)&{'model','prompt',cfg.get('duration_key')},'JSON 视频服务须配置对应的首尾图片字段。')
    need(provider.configured(cfg),'视频接口缺少提交或查询配置。')
    need(not s.get('ref_images'),'请先单独核对额外图片，逐镜制作只发送首尾静帧。')
    need(prompt(s).strip(),'请补齐本镜动作或提示词。')
    draw=[]
    if r['hybrid']['redraw'] and row.get('frames'):
        draw=[k for k in targets if k not in row['preserved']]
    jobs=['image']*len(draw)+['video']
    counts={c['kind']:c for c in caps['services']}
    need(all(k in counts for k in jobs),'启用了首尾帧重绘，请授权图像服务或关闭重绘。')
    cost=sum(counts[k]['price'] for k in jobs)
    need(caps['used']+len(jobs)<=caps['limit'] and caps['reserved']+cost<=caps['budget'],'本镜完整流程超出次数或预算，不发起新请求。')
    records=db.read_json(reel_cloud.ledger(p['id']),[])
    for k in set(jobs):
        need(not any(x['kind']==k and x['shot']==s['id'] and x['status'] in ('waiting','unknown') for x in records),'有在途或待核实请求，请查询原任务。')
        need(sum(x['run']==r['id'] and x['kind']==k for x in records)+jobs.count(k)<=counts[k]['count'],'单类服务授权次数不足。')
    for k in draw:
        rm.check(t,'重绘 '+s['id']+' · '+k)
        cloud_call(t,row,'image',k,(s['image_prompt'] or prompt(s))+'。保留这张参考图的机位、人物姿态与构图，'+('首帧' if k=='first' else '尾帧'))
        row.setdefault('imagePass',[]).append(k)
    row.update(attachments=permitted_stills(t,s),model=cfg['model'])
    rm.check(t,'按授权制作视频 '+s['id'])
    result=cloud_call(t,row,'video','',prompt(s))
    if result.get('status')=='waiting':
        row.update(state='waiting',message='等待原任务 · 请续查')
    else:row.update(variant=result['variant'],state='done',message='已绑定视频候选')

def shoot(t,choices):
    import reel,agent
    p=t['cut'];r=t['r'];w=t['work']
    need(r.get('hybrid') and not r['readOnly'] and not r['noGenerate'] and not r.get('maskTarget'),'不允许逐镜制作。')
    need(not r.get('shotExecuted'),'本轮已执行逐镜制作，请核对现有回执。')
    override={}
    for c in choices:
        sid=c['shot'];s=db.shot_for(p,sid)
        need(reel.allowed(t,s) and sid not in override,'建议镜号重复或未获授权。')
        why=c['reason'].strip()
        need(why and len(why)<=120,'请用一句话说明选路理由。')
        reel.safe_note(why)
        override[sid]=(c['route'],'导演建议 · '+why)
    rows=plan(t,override)
    need(rows and len(rows)<=40,'请选择 1 至 40 镜。')
    r['shotExecuted']=True
    routing=w['routing']=dict(rows=rows,profile=PROFILE,run=r['id'],mock=r['mock'])
    made=0
    for idx,row in enumerate(rows):
        sid=row['shot'];s=db.shot_for(p,sid);way=row['route']
        rm.check(t,f"{sid} · {row['label']} · {row['reason']}")
        try:
            if way=='reuse':
                v=db.active_variant(s)
                if not v:
                    need(not studio.protected(s) and sid not in r['permit']['locks'],'保护中，未自动选择其他素材。')
                    v=next((x for x in s['variants'] if rm.path(p,x['asset']).is_file() and db.file_digest(rm.path(p,x['asset']))==x['sha256']),None)
                    if v:db.set_variant(s,v)
                need(v and rm.path(p,v['asset']).is_file() and db.file_digest(rm.path(p,v['asset']))==v['sha256'],'素材待修复，未重新生成。')
                row.update(state='reuse',variant=v['id'],message='原有选片 · '+v['id'])
            elif way=='hold':row.update(state='hold',message='不执行')
            else:
                reel.editable(t,s)
                need(not studio.protected(s),'已保护。')
                if way in ('blender','local'):
                    render(t,s,row)
                    row.update(state='local',message='已渲染三帧，保留本地工程')
                    reel.snapshot(t)
                if way!='local':
                    if r['mock'] or ('video' not in t.get('profiles',{}) and r['permit']['illustrate'] and not row['manual'] and not r['hybrid']['redraw']):
                        if r['permit']['illustrate']:make_mock(t,s,row,idx)
                        elif way=='api':row.update(state='hold',message='未允许模拟预演')
                    else:submit(t,s,row)
                if row['state'] in ('mock','local','done'):made+=1
        except agent.Stop:raise
        except (UserError,OSError,ValueError,KeyError,TypeError,IndexError) as exc:
            msg=short(str(exc),175) if isinstance(exc,UserError) and '://' not in str(exc) else '请检查本镜的调度、资产及服务配置。'
            row.update(state='error',message=msg)
            if r['permit']['stop']=='遇到错误立即停':
                for after in rows[idx+1:]:after.update(state='hold',message='按停止条件跳过')
                break
        finally:
            w.pop('base',None)
            reel.snapshot(t)
    blocked=[a['shot'] for a in rows if a.get('state') in ('hold','error','waiting')]
    stats=dict(status='partial' if blocked else 'ok',made=made,blocked=blocked,blender=sum(bool(x.get('frames')) for x in rows),
               saved=sum(bool(x.get('cache')) for x in rows),mock=sum(bool(x.get('mock')) for x in rows),
               reused=sum(x.get('state')=='reuse' for x in rows))
    routing['summary']=stats
    return dict(**stats,shots=[(x['shot'],x['route'],x.get('state'),x.get('remote',''),x.get('message','')[:80]) for x in rows])

def describe(t):
    rows=t['work'].get('routing',{}).get('rows',[])
    if not rows:return ''
    b=sum(bool(x.get('frames')) for x in rows);m=sum(x.get('state')=='mock' for x in rows)
    issues='、'.join(x['shot'] for x in rows if x.get('state') in ('error','hold','waiting'))
    return f"逐镜制作 · Blender {b} 镜，模拟视频 {m} 镜。"+('待处理 '+issues+'。' if issues else '')
