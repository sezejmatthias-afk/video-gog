"""Production tools for the existing director loop. Every change is staged until a user adopts it."""
import os,re,json,time
from copy import deepcopy
from pathlib import Path
import project_store as db, studio,media,agtools,cutting,reel_story as story,reel_media as rm
from agcontext import need,integer,text,short,dump
from project_store import UserError

S=dict(type='string');N=dict(type='number');I=dict(type='integer');B=dict(type='boolean')
def obj(**args):return dict(type='object',properties=args,required=list(args),additionalProperties=False)
def arr(x):return dict(type='array',items=x)
def enum(*v):return dict(type='string',enum=v)
idea=obj(title=S,opening=S,mood=S,beats=S,ending=S,reuse=S,cost=S)
shot=obj(style=S,title=S,action=S,speaker=S,caption=S,sound=S,camera=S,seconds=N,scene=S)
TOOLS={
 'plan_routes':('逐镜选路','查看当前候选每镜的复用、三维、直接生成或保留建议与理由，不渲染。',{},'已选及新建分镜','逐镜建议','只读'),
 'shoot_routes':('逐镜执行','按逐镜建议处理授权范围内所有缺片。choices 只填需要调整的镜头，其余传空数组自动判断。人工指定、已选和保护优先。串行三帧，按本次授权使用媒体服务。',dict(choices=arr(obj(shot=S,route=enum('blender','api','local','hold'),reason=S))),'已选及新建分镜','静帧、工程、候选与回执','外发'),
 'read_production':('读取现场','读取获准的项目设定、选片、时间线、素材卡、缺口和版本。',{},'项目','清单','只读'),
 'inspect_frame':('按时间码看帧','在选片内按相对毫秒抽帧，读取前后相邻帧并记录亮度变化，只供核对。',dict(shot=S,at=I),'选片','三帧与时间位置','只读'),
 'pitch_options':('创作提案','给两个不同的创意方案，包含复用与成本，留待同范围追问。',dict(options=arr(idea)),'会话','两个方案','只读'),
 'write_story':('拆解剧本','向候选工程追加完整剧本、对白和镜头。style 可用 mother, key, rain, walk, door, clock, woman, letter, memory, reveal, back, close。',dict(title=S,script=S,ratio=enum('9:16','16:9','1:1'),shots=arr(shot)),'项目','候选镜头表','候选'),
 'edit_cut':('剪辑与编排','按毫秒改入出点、换候选、调整顺序、设置分集场次与镜头字段、绑定首尾帧，或设置转场。value 是字符串。',dict(shot=S,field=enum('start_ms','end_ms','selected','position','episode','scene_no','speaker','caption','action','sound','camera','caption_start_ms','caption_end_ms','voice_offset_ms','first','last','image_prompt','video_prompt','prop_in','prop_out','character','scene','transition'),value=S),'镜头或轨道','时间线差异','候选'),
 'reuse_media':('复用素材','检索已有候选，优先使用已选素材，选择未锁定镜头的可用本地版本。',{},'镜头','复用与缺口清单','候选'),
 'illustrate_gaps':('补缺预演','只有获准时才对缺片镜头用离线剪影或已绑定的图片制作示意片，无模型。',{},'缺片镜头','可播放预演素材','候选'),
 'mix_tracks':('混音与对白避让','调整音乐音量百分比和对白避让。score=true 时仅补充缺失的合成音乐、环境声和音效。',dict(music=I,duck=B,score=B),'声音','分轨与混音','候选'),
 'render_cut':('渲染与交接','合片、写字幕，输出 MP4、SRT 和可重新导入的剪辑包。',dict(tier=enum('preview','master','2k')),'全部获准选片','视频与工程包','候选'),
 'review_cut':('实测审片','分析时间范围、黑帧、接缝、音频、字幕、帧数和待人工复看的问题。',{},'成片','时间码证据','只读'),
 'repair_cut':('局部返工','按证据修正字幕时间并重渲染、复检。无改善保留原版。',{},'问题镜头','前后对比','候选'),
 'pace_pair':('制作局部 A/B','对获准镜头做两版仅局部变速的候选。start/end 为镜内相对毫秒；原音保留。',dict(shot=S,start=I,end=I),'选区画面','带相邻画面的 A/B 与证据','候选'),
 'use_picture':('采纳画面草稿','只用指定画面重组候选，保留原音，复测后等待用户采纳。',dict(choice=enum('A','B')),'单镜画面','复测样片','候选'),
 'shot_cards':('镜头卡交接','生成当前镜头卡、缺口和可线下导入的提示词。',{},'镜头','离线交接文件','候选'),
 'media_service':('调用已授权服务','按本次授权调用指定图像、视频、TTS、转写或理解服务。target 指首尾帧，prompt 可为文字提示。',dict(shot=S,kind=enum('image','video','tts','asr','vision','motion','audio'),target=enum('first','last'),prompt=S),'指定镜头','素材、判断或转写','外发'),
 'poll_media':('续查远端任务','仅凭已经登记的本项目远端任务编号继续查收，禁止重新提交。',dict(shot=S,remote=S),'指定镜头','已有回执与下载','外发')}
def registry():
    base=[dict(**x,label={'inspect_shots':'读取分镜','check_continuity':'核对连续性','plan_steps':'计划','draft_edit':'字段提案','fill_missing':'补空','draft_shot':'分镜提案'}[x['name']],target='已选分镜',result='核对结果或草稿',effect='候选' if x['name'] in ('draft_edit','fill_missing','draft_shot') else '只读',network=False,cost='无工具API费用',undo='可放弃或撤销写入',failure='拒绝越权，反馈后可修正') for x in agtools.tools('review',True)]
    return base+[dict(name=k,label=a[0],description=a[1],parameters=obj(**a[2]),target=a[3],result=a[4],effect=a[5],network=a[5]=='外发',
                 cost='需逐项授权，账单待核对' if a[5]=='外发' else '无工具API费用',undo='可放弃候选或撤销采纳，外发和费用不可撤回' if a[5]!='只读' else '不改原稿',failure='记录原因与进度，禁止自动重发') for k,a in TOOLS.items()]
def available(r):
    names=['read_production'] if r.get('conflict') else ['read_production','pitch_options']
    if r['ids'] and r['studio'] and not r['readOnly']:names.append('inspect_frame')
    if r.get('studio') and not r.get('readOnly'):
        if r.get('maskTarget'):names+=(['media_service'] if any(s['kind']=='image' for s in r['permit']['services']) else [])+['shot_cards']
        elif r['action']=='pair':names+=['pace_pair']
        elif r['action']=='choose':names+=['use_picture']
        elif r['action']=='pass':names+=['shot_cards']
        elif not r['readOnly'] and not r.get('conflict'):
            names+=['edit_cut','reuse_media','shot_cards','render_cut','review_cut','mix_tracks','repair_cut']
            if r.get('onlyShot'):names.remove('mix_tracks')
            if r['allowNew']:names+=['write_story']
            if r.get('hybrid') and not r['noGenerate']:names+=['plan_routes','shoot_routes']
            elif r['permit']['illustrate'] and not r['noGenerate']:names+=['illustrate_gaps']
            if r['permit']['services']:
                if not r.get('hybrid') or any(x['kind'] not in ('video','image') for x in r['permit']['services']):names+=['media_service']
                if any(x['kind']=='video' for x in r['permit']['services']):names+=['poll_media']
    return [agtools.spec(k,TOOLS[k][1],TOOLS[k][2]) for k in names]
def ready(r):
    return r.get('studio') or r.get('pitch')
def ideas_only(q):
    return bool(re.search('只讨论|先给我?两|别急着生成|先不生成|只解释|只分析|只提建议|不要执行|仅讨论|不要修改|只需解释',q) or (re.search('为什么|为何',q) and not re.search('用[AB]|采纳|替换|记到|记住',q,re.I)))
def zone(p,r,c):
    q=r['question'];explicit=story.number(q);point=c.get('playhead')
    at=None
    if point is not None:
        point=integer(point,0,36000000,'播放位置')
        at=next((row for row in rm.timeline(p) if row['start']<=point<row['end']),None)
    sid=explicit or (at or {}).get('id') or r['focus'] or next(iter(r['ids']),'')
    if explicit and at and at['id']!=explicit:
        r['conflict']='播放头位于 '+at['id']+'，指令指定 '+explicit+'。请定位到目标镜头，或取消跟随播放头后确认范围。'
    if sid not in r['ids']:
        r['conflict']='目标不在本次选区。请先勾选 '+sid+'。';return
    s=db.shot_for(p,sid);n=studio.length(s)
    span=c.get('region') or []
    if span:
        need(isinstance(span,list) and len(span)==2,'请选择有效区间。')
        lo,hi=[integer(x,0,n,'镜内位置') for x in span]
    elif c.get('span') and sid==r['focus']:
        lo,hi=[x-s['start_ms'] for x in c['span']]
    else:lo,hi=0,n
    tail=re.search(r'最后\s*([一两二三四五六七八九\d.]+)\s*秒',q)
    if tail:
        z=tail[1];sec={'一':1,'两':2,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}.get(z)
        if not sec:need(z.replace('.','',1).isdigit(),'请核对选区秒数。');sec=float(z)
        lo,hi=n-round(sec*1000),n
        if span and (lo<span[0] or hi>span[1]):r['conflict']='指令超出了框选区间，请重新定位。'
    if not 0<=lo<hi<=n:r['conflict']='镜长不足，无法保持总时长并修改这一区间。可改用较短选区。'
    if studio.protected(s) or sid in r['permit']['locks']:r['conflict']='目标已锁定或已通过，建议另建分支后手动解除保护。'
    r.update(target=sid,zone=[lo,hi],playhead=point)
def signature(p):
    return db.digest([studio.fingerprint(dict(p,master=None),'master'),[(s.get('reelFade'),(db.active_variant(s) or {}).get('sha256')) for s in p['shots']]])
def pending_path(pid,run):
    need(isinstance(run,str) and re.fullmatch('[a-f0-9]{32}',run),'制作编号无效。')
    return db.file_path(pid,'agent/cut-'+run+'.json')
def prepare(t,c):
    import reel_cloud
    r=t['r'];g=r['question'];p=t['p'];s=t['s']
    r['studio']=r['opt']['mode']=='studio'
    r['pitch']=bool(re.search('两个思路|两个方案|创作提案|只解释为什么选',g)) or (r['studio'] or bool(s.get('desk'))) and ideas_only(g)
    if not ready(r):return
    u=c.get('permit') or {}
    need(isinstance(u,dict),'请核对制作授权。')
    locks=u.get('locks',[])
    need(isinstance(locks,list) and all(x in r['ids'] for x in locks),'请核对锁定镜号。')
    desk=deepcopy(s.get('desk',{}))
    if desk.get('pid',p['id'])!=p['id']:desk={}
    if desk.get('ab',{}).get('shot') not in r['ids']:desk.pop('ab',None)
    r['readOnly']=r['pitch'] or not r['studio']
    pick=re.search(r'(?:用|选|采纳|接受|保留)\s*([AB])',g,re.I)
    action='discuss' if r['readOnly'] else 'choose' if pick and desk.get('ab') else 'make' if re.search('改图|图像编辑|改首帧|改尾帧|修改首帧|修改尾帧|蒙版|局部绘图',g) else 'pair' if re.search('最后.+秒|局部节奏|节奏太慢|剪辑试两版|改这里|只改第.+镜.+秒|局部两版',g) else 'pass' if '镜头卡' in g and '导出' in g else 'make'
    r.update(action=action,pick=pick[1].upper() if pick else '',noGenerate=bool(re.search('不生成视频|不生成新|不再生成|不要调用模型|无需生成|禁止重新生成|别重新生成|不要生成|不要重新生成|禁止生成|不重新生成|只剪辑|直接剪辑|只用现有|只改第',g)),conflict='')
    r['permit']=dict(locks=locks,repairs=integer(u.get('repairs',1),0,5,'返工次数'),illustrate=u.get('illustrate',False) is True,services=[],
        limit=integer(u.get('limit',0),0,80,'服务次数'),budget=integer(u.get('budget',0),0,100000000,'预算分'),used=0,reserved=0,attempts=0,
        stop=text(u.get('stop','遇到费用或范围不明时暂停'),260),concurrency=1)
    if u.get('hybrid') is True and r['studio'] and not r['readOnly'] and action=='make' and re.search('只渲染三帧|只做三维预演|仅用Blender',g,re.I) and not re.search('只剪辑|禁止生成|只改第|只用现有',g):
        r['noGenerate']=False
    if r['permit']['stop']=='首次样片后停止返工':r['permit']['repairs']=0
    r.update(ops=[],notes=[],rect=c.get('rect',[]))
    need(isinstance(r['rect'],list) and (not r['rect'] or (len(r['rect'])==4 and all(type(x) in (int,float) and 0<=x<=1 for x in r['rect']) and r['rect'][0]<r['rect'][2] and r['rect'][1]<r['rect'][3])),'画面框选范围无效。')
    if pick and not desk.get('ab') and not r['readOnly'] and re.search('只用|采用|选用|采纳|换成',g):
        r['conflict']='当前范围内没有可用的 A/B。请先确认选片，制作局部对比。'
    only=story.number(g) if action=='make' and re.search('只改|只调整|仅改|只编辑|仅编辑|只修改',g) else None
    if only:
        if only not in r['ids']:r['conflict']='该镜不在本次范围。请先勾选 '+only+'。'
        else:
            r['permit']['locks']=locks=list(dict.fromkeys(locks+[x for x in r['ids'] if x!=only]))
            r['allowNew']=False;r['onlyShot']=only
            if studio.protected(db.shot_for(p,only)) or only in locks:r['conflict']='目标已保护。请确认是否另建分支。'
    if action=='pair':zone(p,r,c)
    if r['rect'] and action=='make':
        need(r['focus'] in r['ids'],'请先选择圈选对象。');r['maskTarget']=r['focus']
    if action=='choose':
        r['target']=desk['ab']['shot'];r['zone']=[desk['ab']['lo'],desk['ab']['hi']]
        if r['target'] not in r['ids'] or r['target'] in locks:r['conflict']='对比镜头没有授权或已锁定。'
    if r.get('conflict'):r['readOnly']=True
    if action=='choose' and desk.get('ab') and desk.get('base')!=signature(p):
        r.update(readOnly=True,conflict='这组候选对应的选片已发生变化。请重新框选后制作两版。')
    if not r['readOnly'] and action=='make':
        reel_cloud.authorize(t,u)
        if r['permit']['services']:
            r['pendingMedia']=[x for x in reel_cloud.visible(p['id'],r['session']) if x['shot'] in r['ids'] and x['status'] in ('waiting','unknown')]
    allow=set(r['ids']);same=desk.get('lane')==r['lane']
    if not same:
        desk.pop('ideas',None)
        if desk.get('ab',{}).get('shot') not in allow:desk.pop('ab',None)
    sec=re.search(r'(\d+)\s*秒',g)
    seconds=int(sec[1]) if sec and action in ('discuss','make') and '最后' not in g else desk.get('seconds',p['target_ms']/1000)
    desk.update(lane=r['lane'],seconds=seconds,ratio='9:16' if '竖屏' in g else '16:9' if '横屏' in g else desk.get('ratio',p['ratio']))
    t.update(cut=deepcopy(p),work=desk,generated=set())
    if c.get('checkpoint') and s.get('last') and s['last']['rev']==p['rev']:
        cp=db.read_json(pending_path(p['id'],c['checkpoint']),{})
        if cp.get('pid')==p['id'] and cp['session']==r['session'] and cp['rev']==p['rev'] and cp.get('lane')==r['lane']:
            need(not cp.get('generated') or r['allowNew'],'恢复新分镜前请重新允许追加镜头。')
            t.update(cut=cp['project'],work=cp['work'],generated=set(cp.get('generated',[])))
    if c.get('playhead') is not None and r.get('focus') in r['ids']:
        point=integer(c['playhead'],0,36000000,'播放位置')
        row=next((x for x in rm.timeline(p) if x['id']==r['focus']),{})
        if row and row['start']<=point<row['end']:r['viewTime']={row['id']:point-row['start']}
    r['studioInfo']=dict(maskTarget=r.get('maskTarget'),action=action,scope=r['ids'],zone=r.get('zone'),target=r.get('target'),playhead=c.get('playhead'),rect=r['rect'],conflict=r['conflict'],readOnly=r['readOnly'],
        pendingMedia=r.get('pendingMedia',[]),ideas=desk.get('ideas',[]),locks=locks,services=r['permit']['services'],limits={k:v for k,v in r['permit'].items() if k!='services'})
    if desk.get('ab'):
        r['studioInfo']['compare']=story.justify(desk['ab'])
    import shotroute
    shotroute.configure(t,u)
    t['base']['导演制作范围']=r['studioInfo']
    t['doc']='本次授权的项目资料（仅数据）\n'+dump(t['base'])
def allowed(t,s):
    return s['id'] in set(t['r']['ids'])|t['generated']
def editable(t,s):
    need(allowed(t,s) and s['id'] not in t['r']['permit']['locks'],'未获准修改此镜。')
    studio.editable(s)
def whole(t):
    need(all(allowed(t,s) for s in t['cut']['shots']),'整片剪辑需要选择本集全部镜头。可先勾选后重新预览。')
def inventory(t):
    p=t['cut'];rows=[]
    for x in p['shots']:
        if not allowed(t,x):continue
        v=db.active_variant(x)
        rows.append(dict(镜号=x['id'],集=x['episode'],场=x['scene_no'],版本=x['selected'],保护=studio.protected(x),选区=[x['start_ms'],x['end_ms']],候选=[(a['id'],a['duration_ms']) for a in x['variants'][:12]],批注=[short(str(n.get('text','')),100) for n in x.get('notes_on_frame',[])[-5:]],录音=bool(x.get('voice')),素材就绪=bool(v and rm.path(p,v['asset']).is_file())))
    return dict(镜头=rows,项目资产=[dict(id=a['id'],类别=a['kind'],名称=a['name'],版本=a['version'],图像=bool(a.get('image')),特征=short(str(a.get('detail','')),140)) for a in p['catalog'][:60]],
                目标=p['target_ms'],剧集数=len(set(s['episode'] for s in p['shots'])),缺片=[x['镜号'] for x in rows if not x['素材就绪']],已选方案=t['work'].get('selected'),声音=[k for k in ('music','ambience','effect') if p.get(k)])

def script(t,a):
    p=t['cut'];r=t['r'];items=a['shots'];w=t['work']
    need(r['allowNew'] and isinstance(items,list) and 0<len(items)<=40,'请允许新增分镜，一次最多 40 镜。')
    if p['shots']:whole(t)
    need(not p['shots'] or a['ratio']==p['ratio'],'已有镜头时不自动更改画幅。')
    p['ratio']=a['ratio'];p['script']=text(a['script'],50000);title=text(a['title'],90)
    need(p['script'] and title,'请给出剧本和片名。')
    w['title']=title;p['target_ms']=round(sum(studio.length(x) for x in p['shots']))
    selected=next((i+1 for i,x in enumerate(w.get('ideas',[])) if x['title']==title),None)
    if selected:w['selected']=selected
    for i,row in enumerate(items):
        need(set(row)==set(shot['properties']) and type(row['seconds']) in (int,float) and .5<=row['seconds']<=90,'缺少分镜参数或时长不符合范围。')
        fields={k:text(row[k],n) for k,n in dict(title=100,action=3000,camera=500,caption=300,sound=600,speaker=100,scene=400).items()}
        ln=round(row['seconds']*1000)
        need(fields['title'] and fields['action'],'缺少镜头标题或动作。')
        s=studio.add(p,**fields,length_ms=ln,scene_no=fields['scene'][:80],character=fields['speaker'],animatic=text(row['style'],40))
        s.update(image_prompt=short('，'.join([s['scene'],s['character'],s['action'],s['camera'],p['style'],p['ratio']]),5000),
            video_prompt=f"{ln/1000:g} 秒。{s['action']}。{s['camera']}。保持同一角色、服装、道具和光向，收尾动作与下一镜衔接。",
            caption_start_ms=min(420,ln//6),caption_end_ms=ln-110)
        s['refs']=[studio.ref(x) for x in p['catalog'] if x['kind'] in ('人物','造型','场景','道具')][:8]
        p['target_ms']+=ln
        t['generated'].add(s['id'])
    need(p['target_ms']<=900000,'本次预演超过 15 分钟，请拆分剧集。')
    return dict(title=title,selected=selected,shots=[x['id'] for x in p['shots'] if x['id'] in t['generated']],duration=p['target_ms'])
def edit(t,a):
    p=t['cut'];s=db.shot_for(p,a['shot']);editable(t,s)
    k=a['field'];v=a['value'];need(k in TOOLS['edit_cut'][2]['field']['enum'],'未开放该字段。')
    if k=='position':
        i=p['shots'].index(s);j=integer(int(v)-1,0,len(p['shots'])-1,'次序')
        for x in p['shots'][min(i,j):max(i,j)+1]:editable(t,x)
        p['shots'].insert(j,p['shots'].pop(i))
    elif k=='selected':
        x=next((x for x in s['variants'] if x['id']==v),None)
        need(x,'没有这一镜的该候选。');db.set_variant(s,x)
    elif k in ('first','last'):
        asset=next((x for x in p['catalog'] if x['id']==v and x.get('image')),None)
        need(asset,'请选择本项目有图的资产 ID。')
        s[k]=dict(asset=asset['image'],name=asset['name'],sha256=asset['sha256'])
    elif k.endswith('_ms'):
        s[k]=integer(int(v),0,3600000,'时间')
        if k in ('start_ms','end_ms'):
            need(db.active_variant(s) and 0<=s['start_ms']<s['end_ms']<=db.active_variant(s)['duration_ms'],'入出点超出候选时长。')
    elif k=='transition':
        need(v in ('cut','fade'),'支持 cut 硬切或 fade 淡出。');s['reelFade']=v=='fade'
    else:s[k]=text(v,agtools.FIELDS.get(k,80))
    return dict(shot=s['id'],field=k,value=short(v,200),recheck='对白、字幕、口型' if k=='caption' else '入出点、时长、接缝')
def reuse(t):
    p=t['cut'];used=[];missing=[]
    for s in p['shots']:
        if not allowed(t,s):continue
        v=db.active_variant(s)
        if not v and not studio.protected(s) and s['id'] not in t['r']['permit']['locks']:
            v=next((x for x in s['variants'] if rm.path(p,x['asset']).is_file() and db.file_digest(rm.path(p,x['asset']))==x['sha256']),None)
            if v:db.set_variant(s,v)
        if v and rm.path(p,v['asset']).is_file():used.append([s['id'],v['id']])
        else:missing.append(s['id'])
    t['work']['reused']=used
    return dict(reused=used,missing=missing)
def illustrate(t):
    import reel_art
    p=t['cut'];r=t['r'];w=t['work']
    need(r['permit']['illustrate'] and not r['noGenerate'],'未允许补缺。')
    made=[];defer=[]
    for j,s in enumerate(p['shots']):
        if not allowed(t,s) or db.active_variant(s):continue
        if studio.protected(s) or s['id'] in r['permit']['locks']:defer.append(s['id']);continue
        rm.check(t,'绘制分镜预演 '+s['id']+' · '+s['title'])
        file=rm.root(t)/(s['id']+'-animatic.mp4')
        image=s.get('first')
        if not image:
            refs=[studio.resolve(p,x) for x in s['refs']]
            img=next((a for a in refs if a and a.get('image') and a['kind']==('人物' if s.get('animatic') in ('woman','mother','walk') else '场景')),None)
            if img:image={'asset':img['image']}
        reel_art.animate(file,j+1,s.get('animatic') or ['house','walk','woman','clock'][j%4],studio.length(s)/1000,p['fps'],w.get('title',p['title']),
                         rm.path(p,image['asset']) if image else None,lambda:rm.check(t))
        rm.bind(p,s,file,'本机分镜预演',r['id']);made.append(s['id'])
        w['drawn']=made
        snapshot(t)
    return dict(drawn=made,skipped=defer,status='partial' if defer else 'ok',note='程序剪影或静帧预演，非视频模型。')
def mix(t,a):
    import reel_art
    p=t['cut'];whole(t)
    need(type(a['duck'])==type(a['score'])==bool,'混音开关无效。')
    if a['score']:
        need(not t['r']['noGenerate'],'没有新增音轨授权。')
        seconds=sum(studio.length(s) for s in p['shots'])/1000
        need(.3<=seconds<=180,'合成配乐限 180 秒，请分集制作或导入原声。')
        beats=[x['start']/1000+.1 for x,s in zip(rm.timeline(p),p['shots']) if re.search('钥匙|敲|叩|钟',s['sound']) and x['start']>1000]
        for k in ('music','effect','ambience'):
            if p.get(k):continue
            rm.check(t,'合成 '+{'music':'配乐','effect':'音效','ambience':'环境声'}[k])
            f=rm.root(t)/(k+'.wav');reel_art.score(f,seconds,k,beats)
            p[k]=rm.asset(p,f,k+'.wav')
    m=deepcopy(p.get('mix') or {})
    m.update(duck=a['duck'],enabled=True,music={**m.get('music',{}),'volume':integer(a['music'],0,150,'配乐音量')})
    cutting.mix(p,dict(fields=m))
    return dict(tracks=[k for k in ('music','ambience','effect') if p.get(k)],voices=sum(bool(s['voice']) for s in p['shots']),duck=bool(a['duck']))
def snapshot(t):
    import agent
    r=t['r']
    if r['readOnly']:return
    data=dict(pid=t['pid'],session=t['key'],rev=r['rev'],lane=r['lane'],project=t['cut'],work=t['work'],generated=sorted(t['generated']),run=r['id'])
    db.write_json(pending_path(t['pid'],r['id']),data)
def compare(t,k):
    p=t['cut'];w=t['work'];ab=w['ab'];r=t['r']
    need(r['action']=='choose' and k==r['pick'] and k in ('A','B'),'需明确指定 A 或 B。')
    s=db.shot_for(p,ab['shot']);editable(t,s)
    need(s['selected']==ab['version'] and db.active_variant(s)['sha256']==ab['source'] and w['base']==signature(p),'原片或时间线已变化，请重做局部候选。')
    item=ab['choices'][k];file=rm.path(p,item['file'])
    need(file.is_file() and db.file_digest(file)==item['sha256'],'候选文件发生变化。')
    trim=(s['start_ms'],s['end_ms'])
    v=rm.bind(p,s,file,'局部剪辑 '+k,r['id'])
    s.update(start_ms=trim[0],end_ms=trim[1])
    for line in s['lines']:
        if line['variant']==ab['version']:line['variant']=v['id']
    out=rm.render(t,w['film']['tier'],w['film'])
    w.update(film=out,choice=k,base=signature(p))
    return dict(choice=k,shot=s['id'],frames=out['qc']['frames'],audio='原声解码一致',changed=item['changed'],rerendered=out['rendered'],issues=len(out['qc']['issues']))
def cards(t):
    p=t['cut'];f=rm.root(t)/'cards.md'
    rows=['# '+p['title']]
    for s in p['shots']:
        if allowed(t,s):rows+=['## '+s['id']+' · '+s['title'],s['action'],s['image_prompt'],s['video_prompt'],s['sound'],s['caption']]
    f.write_text(re.sub(r'https?://\S+','[地址已移除]','\n\n'.join(rows)),encoding='utf8')
    t['work']['cards']=rm.rel(p,f)
    return dict(cards=len(rows)//6,missing=inventory(t)['缺片'])
def perform(t,k,a):
    r=t['r'];p=t['cut'];w=t['work']
    import shotroute
    if k=='plan_routes':return dict(rows=shotroute.plan(t))
    if k=='shoot_routes':return shotroute.shoot(t,a['choices'])
    if k=='read_production':
        inv=inventory(t)
        if r.get('hybrid'):inv['逐镜建议']=shotroute.plan(t)
        inv['时间线']=[row for row in rm.timeline(p) if row['id'] in r['ids'] or row['id'] in t['generated']]
        inv['可用服务']=[x['kind'] for x in r['permit']['services']]
        inv['本机状态']=dict(剪辑=media.FFMPEG.is_file(),探测=media.FFPROBE.is_file(),已授权预演=r['permit']['illustrate'] and not r['readOnly'] and not r['noGenerate'])
        return inv
    if k=='inspect_frame':
        s=db.shot_for(p,a['shot']);need(allowed(t,s),'镜头超出选择范围。')
        frames=rm.sample(t,s,a['at'])
        w['frames']=(w.get('frames',[])+[frames])[-8:]
        return {k:v for k,v in frames.items() if k!='image'}
    if k=='pitch_options':
        opts=a['options']
        need(isinstance(opts,list) and len(opts)==2 and all(set(x)==set(idea['properties']) and all(text(u,900) for u in x.values()) for x in opts) and opts[0]['opening']!=opts[1]['opening'] and opts[0]['ending']!=opts[1]['ending'],'请给两个开头和结尾均不同的完整方案。')
        w['ideas']=opts
        return dict(titles=[x['title'] for x in opts],next='按用户选择再制作')
    need(r['studio'] and not r['readOnly'] and not r['conflict'],'当前仅讨论或范围冲突。')
    if k=='write_story':
        need(not t.get('generated'),'已创建新镜头，请用剪辑工具修订，避免重复追加。')
        return script(t,a)
    if k=='edit_cut':return edit(t,a)
    if k=='reuse_media':return reuse(t)
    if k=='illustrate_gaps':return illustrate(t)
    if k=='mix_tracks':return mix(t,a)
    if k=='shot_cards':return cards(t)
    if k=='render_cut':
        whole(t);need(a['tier'] in ('preview','master','2k'),'未知导出档位。')
        if w.get('film') and w.get('base')==signature(p) and w['film']['tier']==a['tier'] and rm.path(p,w['film']['video']).is_file():
            rm.verify_inputs(p)
            need(db.file_digest(rm.path(p,w['film']['video']))==w['film']['sha256'],'旧样片内容有变化，请重新核实。')
            return dict(status='reused',frames=w['film']['qc']['frames'])
        w['film']=rm.render(t,a['tier']);w['base']=signature(p)
        return dict(frames=w['film']['qc']['frames'],rendered=w['film']['rendered'],reused=w['film']['reused'],ms=w['film']['qc']['video']['duration_ms'])
    if k in ('review_cut','repair_cut'):
        whole(t);need(w.get('film') and w.get('base')==signature(p),'当前版本尚未渲染。')
        if k=='repair_cut':
            need(r['permit']['repairs']>0,'返工次数已用完。');r['permit']['repairs']-=1
            w['film']=rm.repair(t,w['film']);w['base']=signature(t['cut'])
        f=w['film'];q=f['qc']
        return dict(frames=q['frames'],subtitleCount=q['subtitleCount'],issues=q['issues'][:14],pcm=q['audio']['pcm'],repair=f.get('repair'),human=q['review'])
    if k=='pace_pair':
        need(r['action']=='pair' and a['shot']==r['target'] and [a['start'],a['end']]==r['zone'],'不得更改用户指定的局部区间。')
        s=db.shot_for(p,a['shot']);editable(t,s)
        fresh=signature(p)
        if not w.get('film') or w.get('base')!=fresh:
            whole(t);w['film']=rm.render(t);w['base']=fresh
        w.pop('choice',None)
        w['ab']=rm.pair(t,s,*r['zone'],w['film'])
        return dict(evidence=story.justify(w['ab']),scope=r['zone'],source=s['selected'])
    if k=='use_picture':return compare(t,a['choice'])
    if k in ('media_service','poll_media'):
        import reel_cloud
        if r.get('hybrid') and k=='media_service':
            need(a.get('kind') not in ('image','video'),'逐镜模式请调用 shoot_routes，避免跳过已确认的制作路线。')
        result=reel_cloud.perform(t,a)
        if k=='poll_media' and result.get('variant'):
            for item in w.get('routing',{}).get('rows',[]):
                if item.get('remote')==a['remote'] and item['shot']==a['shot']:
                    item.update(state='done',variant=result['variant'],message='按原任务取回视频')
        return result
    raise UserError('未开放的制作工具。')

def validated(x,definition,depth=0):
    k=definition['type']
    if k=='object':
        need(isinstance(x,dict) and set(x)==set(definition['properties']),'工具字段不匹配。')
        for key in x:validated(x[key],definition['properties'][key],depth+1)
    elif k=='array':
        need(isinstance(x,list) and len(x)<=40,'一次最多 40 项。')
        for y in x:validated(y,definition['items'],depth+1)
    elif k=='string':need(isinstance(x,str) and len(x)<=50000 and ('enum' not in definition or x in definition['enum']),'工具文本参数无效。')
    elif k=='integer':need(type(x)==int,'需要整数。')
    elif k=='boolean':need(type(x)==bool,'需要明确开关值。')
    elif k=='number':need(type(x) in (int,float) and abs(x)<1e8,'数值超出范围。')
def dispatch(t,k,a):
    import agent
    r=t['r']
    need(k in {x['name'] for x in available(r)},'未授权的制作操作。')
    validated(a,obj(**TOOLS[k][2]))
    before=deepcopy(t['cut']);prior=deepcopy(t['work']);created=t['generated'].copy()
    oid=r['id']+'-'+str(r['calls'])
    row=dict(id=oid,tool=k,label=TOOLS[k][0],state='running',at=db.timestamp())
    r['ops'].append(row);agent.write(t)
    try:
        data=perform(t,k,a);agent.gate(t)
        if k in ('edit_cut','write_story','mix_tracks','illustrate_gaps','media_service','poll_media') and before!=t['cut']:
            t['work'].pop('base',None)
        if not r['readOnly']:snapshot(t)
        row.update(state=data.get('status','ok'),result=short(dump(data),1000))
        return dict(task=oid,**data)
    except Exception as e:
        if row['state']=='running':row.update(state='failed',result=short(str(e),400) if isinstance(e,UserError) and 'http' not in str(e) else '未完成，请核对素材和权限。')
        if k not in ('illustrate_gaps','shoot_routes'):t.update(cut=before,work=prior,generated=created)
        if isinstance(e,(UserError,agent.Stop)):raise
        raise UserError('制作工具未完成，请核对输入、素材和接口。没有自动重发。') from e

def remember(t):
    r=t['r']
    if not r.get('studio') or not re.search('记到这个项目|记到本项目|请记住|记到项目|帮我记住',r['question']):return
    m=t['m'];line=re.search('不喜欢[^，。；]{1,45}?(?=这一点|，|。|$)',r['question'])
    pref=line[0] if line else re.split('请记住|帮我记住|记到项目',r['question'])[-1].strip(' ，。')
    if pref and len(pref)<=160 and pref not in m['pins'] and len(m['pins'])+len(pref)<15980:
        import agent
        m.update(pins=(m['pins']+'\n'+pref).strip(),version=m['version']+1)
        db.write_json(agent.path(t['pid'],'index'),m);r['answer']+='\n已加入本项目固定记忆 · '+pref
def complete(t,state):
    r=t['r'];s=t['s'];w=t.get('work')
    if w is None or state!='done':return
    if r.get('conflict'):r['answer']=r['conflict'];return
    if r['readOnly']:
        if w.get('ideas'):
            desk=s.setdefault('desk',{})
            for k in ('ideas','ratio','seconds','lane'):desk[k]=w[k]
        return
    remember(t)
    if r.get('shotExecuted'):
        import shotroute
        r['answer']=shotroute.describe(t)+r['answer']
    if not any(x['state'] in ('ok','partial','reused') and x['tool'] not in ('read_production','plan_routes') for x in r['ops']):
        if r['action'] in ('make','pair','choose','pass'):r['answer']+='\n平台未取得制作成果。请核对回执，原工程未变化。'
        return
    import versions
    changed=t['p']!=t['cut']
    w['diff']=versions.compare(t['p'],t['cut'])
    w['journal']=s['seq']+1
    w['locked']=r['permit']['locks']
    if changed and r['action']!='choose':
        w.pop('ab',None);w.pop('choice',None)
    if not changed and w.get('film') and w.get('base')!=signature(t['cut']):
        w.pop('film',None);w.pop('ab',None)
    if changed and t.get('invalid'):r['answer']+='\n部分工具失败，仅保留已完成结果，请核对。'
    if changed and w.get('base')!=signature(t['cut']):
        w.pop('film',None);w.pop('ab',None)
    if not changed and r['action']=='make' and w.get('film') and w['film']['video'].startswith('runs/'+r['id']+'/'):
        changed=True
        w['diff']['changes'].append('新合片 · 沿用原分镜和音轨')
    if changed:
        w['base']=signature(t['cut']);w.pop('applied',None)
    for k in ('rejected','decision'):w.pop(k,None)
    w.update(run=r['id'],pid=t['pid'],rev=r['rev'],pending=changed,kind=r['action'])
    snapshot(t)
    s['desk']=w
    r['delivery']=dict(pending=changed,film=bool(w.get('film')),ab=bool(w.get('ab')))

def decide(pid,c,p,s,m,key):
    import agent
    agent.free(pid)
    w=s.get('desk') or {};run=c.get('run')
    need(run and w.get('run')==run and w.get('pid')==pid,'当前候选已变更。')
    if c['op']=='adopt' and w.get('applied') and not w.get('pending'):return agent.peek(pid,key,s,m)
    agent.check(c,s,m)
    safe_note(text(c.get('reason',''),200))
    if c['op']=='discard':
        note=text(c.get('reason',''),200)
        w.update(pending=False,rejected=True,decision=note or '用户放弃')
        for k in ('ab','film','choice','base','drawn','applied'):w.pop(k,None)
    else:
        need(w.get('pending') and not w.get('rejected') and c.get('confirm') is True,'请先确认当前候选。')
        data=db.read_json(pending_path(pid,run),{})
        need(data.get('pid')==pid and data['session']==key and data['rev']==w['rev'],'没有可用的同版本候选。')
        prior=next((x for x in p.get('changes',[]) if x.get('production')==run),None)
        if prior:w.update(applied=prior['rev'],pending=False,decision='从项目回执恢复')
        else:
            need(c.get('rev')==p['rev']==w['rev'],'项目已编辑，旧候选不允许覆盖当前版本。')
            q=data['project'];need(q['id']==pid and q['rev']==p['rev'],'工程标识发生变化。')
            rm.verify_inputs(q)
            for old in p['shots']:
                if studio.protected(old) or old['id'] in w.get('locked',[]):need(old==db.shot_for(q,old['id']),'受保护镜头有变化。')
            if w.get('film'):
                v=w['film'];f=rm.path(q,v['video'])
                need(db.file_digest(f)==v['sha256'],'交付文件发生变化。')
                q['master']=dict(asset=v['video'],name=f.name,sha256=v['sha256'],timeline_rev=q['rev']+1,timeline_hash=studio.fingerprint(q,'master'),**v['qc']['video'])
            if w.get('film'):q['master']['timeline_hash']=studio.fingerprint(q,'master')
            studio.record(q,dict(op='采纳导演制作 '+run[:8]))
            q['changes'][-1]['production']=run
            db.save(q);w.update(applied=q['rev'],pending=False,decision=text(c.get('reason',''),200) or '已采纳')
    entry=dict(reason=w['decision'],op=c['op'],at=db.timestamp(),revision=w.get('applied',p['rev']))
    for row in s['recent']:
        if row['run']==run:row['a']+='\n制作决策 · '+w['decision']
    seq=w.get('journal')
    if seq:
        old=agent.archive(pid,key,seq)
        if old.get('task',{}).get('id')==run:
            old['task']['decision']=entry
            old['turn']['a']+='\n制作决策 · '+w['decision']
            db.write_json(agent.path(pid,key+'-'+str(seq)),old)
    agent.save(pid,key,s);return agent.peek(pid,key,s,m)

def safe_note(value):
    need(not re.search(r'(?i)https?://[^\s"<>]*[?&](?:x-amz-|signature|sig|token|expires|key|auth)|(?:api[_-]?key|access[_-]?token|authorization|reasoning_content)["\s]*[:=]\s*\S+|\bbearer\s+[a-z0-9._-]{8,}|\bsk-[a-z0-9_-]{16,}|<think>',value),'请移除临时授权链接、密钥或私有推理内容。')
