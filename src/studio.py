"""Shared story development, versioned references and edit operations."""
import re
from copy import deepcopy as clone
from uuid import uuid4
import project_store as db
from project_store import UserError, text, integer, active_variant, shot_for, digest

BUILD='6.1.0'
META={'episode':80,'scene_no':80,'sound':600,'prop_in':300,'prop_out':300,'speaker':100}
KINDS=('人物','造型','场景','道具','参考图')
BASE=dict(target_ms=60000,catalog=[],decisions=[],dialog=[],summary='',style_history=[],
          plan=None,mix={},marks=[],manual={},policy={},mentions=[])
DEFAULTS=dict(episode='第 1 集',scene_no='场 1',sound='',prop_in='',prop_out='',speaker='',
              refs=[],image_prompt='',video_prompt='',notes_on_frame=[],locked=False,link=None,lines=[],history=[],framing=None)


def normalize(p):
    for k,v in BASE.items():
        if k not in p: p[k]=clone(v)
    for s in p['shots']:
        for k,v in DEFAULTS.items():
            if k not in s: s[k]=clone(v)
        s.setdefault('length_ms',s['end_ms']-s['start_ms'] or 5000)
    return p


def add(p,title='',**fields):
    n=p['next_shot']
    p['next_shot']+=1
    s=dict.fromkeys(db.SHOT_TEXT,'')
    s.update(id=f'S{n:02}',title=text(title,100) or f'镜头 {n}',variants=[],selected=None,
             start_ms=0,end_ms=0,voice_offset_ms=0,caption_start_ms=0,caption_end_ms=0,
             first=None,last=None,voice=None,mute=False,approved=False,length_ms=5000,**clone(DEFAULTS))
    s.update(fields)
    p['shots'].append(s)
    return s


def prepare(p,body):
    normalize(p)
    if body.get('ratio') in db.RATIOS: p['ratio']=body['ratio']
    p['target_ms']=integer(body.get('target_ms',60000),500,3600000,'目标时长')
    p['mode']=body.get('mode','manual')
    if p['mode'] in ('story','transition'): p['plan']=plan(p)
    if p['mode']=='review': add(p,'导入片段')


def plan(p):
    idea=p['script'] or p['brief']
    station='车站' in idea and '信' in idea and '十年' in idea and p['mode']=='story'
    if p['mode']=='transition':
        items=[('衔接动作',idea[:1000] or '前景掠过画面，遮住切点','保持运动方向与速度','用环境声跨过切点','用遮挡隐藏两段素材的差异。')]
        cast='沿用前后镜主体与服装'
        scene='进入画面 → 遮挡 → 离开画面'
        decision='确定遮挡物、运动方向和前后画面的关键帧'
    elif station:
        items=[
          ('雨刚停','屋檐最后一滴雨落下，女孩收伞，露出手里的信。','低机位从水洼抬到手部','滴水，站内广播渐近','用水滴交代雨停，让信自然入画。'),
          ('站台寻人','女孩沿黄线走，核对信封上的站台号。','侧面跟拍，信封留在画面下方','湿鞋底踏过石砖','为后面的交接建立方向。'),
          ('隔窗递信','女孩靠近玻璃，倒影中另一只手接住信封，两人的表情短暂重叠。','中近景缓慢推进，停在两只手上','车厢低鸣，纸张轻响','倒影与双手交接容易错位，建议先试这一镜。'),
          ('熟悉的字迹','接信的人翻过信封，指腹停在同样的签名上。','特写定机，焦点从手移到名字','环境声收窄，保留呼吸','给观众留出辨认字迹的时间。'),
          ('十年后的我','十年后的她打开信，抬头，露出与女孩相同的小动作。','从邮戳拉焦到眼睛','一声轻笑，钢琴进入','让年龄变化和相同动作共同揭示身份。'),
          ('放晴','两人在玻璃两侧相视一笑，阳光落在拆开的信纸上。','缓慢拉远，最后停两秒','钢琴延音，远处列车离站','用停顿收尾，保留温暖的余韵。')]
        cast='女孩和十年后的她是同一人。两人都习惯用拇指轻抚信封。'
        scene='雨后的车站 · 湿润的石砖、玻璃倒影，冷灰天光渐转暖'
        decision='确认两个年龄的造型和尾声是否留一句“我收到啦”。'
    else:
        parts=[v.strip() for v in re.split(r'[\n。！？]+',idea) if v.strip()] or ['写下开场画面']
        beats=[('开场','远景交代空间','环境声先入','先建立空间和主角位置。'),('转折','中景跟随主体','突出动作音','让变化发生在画面里。'),('余韵','近景停留','留出一拍静默','给观众消化结尾的时间。')]
        n=min(max(len(parts),3 if p['target_ms']>=6000 else 1),36,max(1,p['target_ms']//500))
        items=[]
        for i in range(n):
            name,cam,snd,why=beats[0 if i==0 else 2 if i==n-1 else 1]
            act='。'.join(parts[round(i*len(parts)/n):round((i+1)*len(parts)/n)]) if len(parts)>=n else (parts[i] if i<len(parts) else ('主角停下，观察变化' if i<n-1 else '主角作出回应，画面停留'))
            items.append((name+f' {i+1}',act[:2800],cam,snd,why))
        cast=p['cast'] or '主角 · 确认身份、服装与声音'
        scene=p['style'] or '主场景 · 保持空间方向与光源一致'
        decision='确认主角动机、转折和收尾情绪，按需改写各镜。'
    n=len(items)
    return dict(station=station,confirmed=False,settings=[
        dict(key=k,name=name,value=v,reason=why,use=True) for k,name,v,why in [
        ('cast','人物',cast,'每次出场都能对照身份和造型。'),('style','场景与光线',scene,'为同场镜头提供统一参照。'),
        ('decision','待决定',decision,'在建立分镜前确认创作取舍。')]],
        beats=[dict(title=title,action=act,camera=cam,sound=snd,reason=why,use=True,
             length_ms=round((i+1)*p['target_ms']/n)-round(i*p['target_ms']/n),index=i)
             for i,(title,act,cam,snd,why) in enumerate(items)])


def remember(p,note):
    p['decisions']=(p['decisions']+[dict(rev=p['rev']+1,at=db.timestamp(),text=note)])[-40:]


def asset(p,kind,name,**fields):
    a=dict(id='a-'+uuid4().hex[:10],version=1,kind=kind,name=name,**fields)
    p['catalog'].append(a)
    return a


def ref(a,element='',primary=False):
    return dict(id=a['id'],version=a['version'],element=element or a['kind'],primary=primary)


def options(p):
    rows=list(p['catalog'])
    for s in p['shots']:
        rows.append(dict(id=s['id'],version=1,name=s['title'],kind='镜头'))
        for v in s['variants']:
            rows.append(dict(id=s['id']+'-'+v['id'],version=1,name=v['name'],kind='候选',image=v.get('poster')))
    return rows


def resolve(p,r):
    return next((a for a in options(p) if a['id']==r['id'] and a['version']==r['version']),None)


def validate_refs(p,rows):
    if not isinstance(rows,list) or len(rows)>50: raise UserError('每镜最多选 50 个参考。')
    out=[]
    for r in rows:
        a=resolve(p,r)
        if not a: raise UserError('引用版本已失效。')
        out.append(ref(a,text(r.get('element',''),200),bool(r.get('primary'))))
    if sum(r['primary'] for r in out)>1: raise UserError('只能指定一份主参考。')
    return out


def uses(p,a):
    return [s for s in p['shots'] if any((r['id'],r['version'])==(a['id'],a['version']) for r in s['refs'])]


def confirm_plan(p,c):
    pl=p['plan']
    if not pl or pl['confirmed']: raise UserError('当前没有待确认方案。')
    for field in ('settings','beats'):
        if len(c[field])!=len(pl[field]): raise UserError('方案内容已变，请重新核对。')
        for row,update in zip(pl[field],c[field]):
            row['use']=bool(update.get('use'))
            for k in ('title','action','camera','sound','value'):
                if k in row: row[k]=text(update.get(k,row[k]),db.SHOT_TEXT.get(k,META.get(k,3000)))
            if field=='beats': row['length_ms']=integer(update['length_ms'],100,3600000,'镜长')
    import crew
    if c.get('direction') is not None:pl['direction']=crew.direction(c['direction'])
    if not c.get('confirm'): return
    p['direction']=pl.get('direction',{})
    beats=[b for b in pl['beats'] if b['use']]
    if not beats: raise UserError('至少保留一个剧情节拍。')
    for row in pl['settings']:
        if row['use']:
            if row['key']=='decision': remember(p,row['value'])
            else: p[row['key']]=row['value']
    if pl['station']:
        if pl['settings'][0]['use']:
            person=asset(p,'人物','她',detail=p['cast'])
            young=asset(p,'造型','车站女孩',identity=person['id'],age='18',detail='浅蓝雨衣',voice='轻快、气声')
            older=asset(p,'造型','十年后的她',identity=person['id'],age='28',detail='米色风衣',voice='平静、温柔')
        letter=asset(p,'道具','信封',detail='象牙色，蓝色邮戳')
    place=asset(p,'场景','雨后车站' if pl['station'] else '主场景',detail=p['style']) if pl['settings'][1]['use'] and not any(b.get('assets') and any(a.get('kind')=='场景' for a in b['assets']) for b in beats) else None
    for row in beats:
        i=row['index']
        s=add(p,**{k:row[k] for k in ('title','action','camera','sound','length_ms')},scene=p['style'][:400],character=p['cast'][:400])
        if place: s['refs'].append(ref(place,'光线和空间'))
        if pl['station']:
            if pl['settings'][0]['use']:
                looks=([young] if i<2 else [older] if i in (3,4) else [young,older])
                s['character']='、'.join(a['name'] for a in looks)
                s['refs']+=[ref(a,'年龄、服装与声线',j==0) for j,a in enumerate(looks)]
            states=['女孩 · 未拆']*3+['十年后的她 · 未拆']*2+['十年后的她 · 已拆']*2
            s.update(prop_in=states[i],prop_out=states[i+1])
            s['refs'].append(ref(letter,'纸张与邮戳'))
        crew.breakdown(p,s,row)
        if s.get('video_prompt'):crew.mark_bound(p,s)
    p['script']=p['script'] or '\n'.join(b['title']+'　'+b['action'] for b in beats)[:50000]
    pl['confirmed']=True
    remember(p,f'确认导演方案，新增 {len(beats)} 镜')


def length(s):
    return s['end_ms']-s['start_ms'] if active_variant(s) else s['length_ms']


def protected(s):
    return s['approved'] or s['locked']


def editable(s):
    if s['locked']: raise UserError(f"{s['id']} 已锁定，请先解锁。")


def analysis(p):
    cursor=0
    rows=[]
    prev=None
    for s in p['shots']:
        v=active_variant(s)
        dur=length(s)
        issues=[]
        risks=[]
        if not v: issues.append('缺视频，预演将用参考图或文字卡')
        elif abs(dur-s['length_ms'])>100: issues.append('与计划相差 %+.2f 秒'%((dur-s['length_ms'])/1000))
        if s['voice'] and s['voice_offset_ms']+(s.get('voice_end_ms') or s['voice']['duration_ms'])-s.get('voice_trim_ms',0)>dur:
            issues.append('对白超时，镜尾会截断')
        if s['caption'] and len(s['caption'])*220>min(dur,s['caption_end_ms'] or dur)-s['caption_start_ms']:
            issues.append('按每秒约 4.5 字估算，台词超长')
        if s.get('lines') and not any(a['variant']==s['selected'] and a['end']>s['start_ms'] and a['start']<s['end_ms'] for a in s['lines']):
            issues.append('当前候选或选区未使用已导入的字幕')
        if s['caption_end_ms']>dur or (s['caption'] and s['caption_start_ms']>=dur): issues.append('字幕超出当前镜头')
        if prev and (prev['episode'],prev['scene_no'])==(s['episode'],s['scene_no']):
            if s['prop_in'] and prev['prop_out'] and s['prop_in']!=prev['prop_out']: issues.append('道具起始与上一镜尾态不同')
            if s['character'] and prev['character'] and s['character']!=prev['character']: issues.append('出场人物有变化，请核对衔接')
        for pat,why in [('倒影|反射|镜面','倒影需同步'),('接住|递给|交接|两只手','双手交接易错位'),('口型|说话|对白','口型需对齐'),('跑|追逐|连续动作','跨镜动作需衔接')]:
            if re.search(pat,s['action']+s['camera']+('对白' if s['caption'] else '')): risks.append(why)
        link=s['link']
        stale=False
        if link:
            src=next((a for a in p['shots'] if a['id']==link['shot']),None)
            stale=not src or [src['selected'],src['start_ms'],src['end_ms']]!=link['range']
            if stale: issues.append('衔接参考可能过期')
        rows.append(dict(id=s['id'],start=cursor,end=cursor+dur,issues=issues,risks=risks,stale=stale))
        cursor+=dur
        prev=s
    import sequence,crew
    crew.review(p,rows)
    return dict(rows=rows,duration=cursor,delta=cursor-p['target_ms'],continuity=sequence.continuity(p))


def edit_asset(p,c):
    old=resolve(p,c) if c.get('id') else None
    data=c['fields']
    kind=old['kind'] if old else data['kind']
    if kind not in KINDS: raise UserError('素材类型无效。')
    fields={k:text(data.get(k,(old or {}).get(k,'')),1000 if k=='detail' else 100)
            for k in ('name','age','voice','detail','identity')}
    if not fields['name']: raise UserError('请填写名称。')
    if kind=='造型' and not any(a['kind']=='人物' and a['id']==fields['identity'] for a in p['catalog']):
        raise UserError('请先选择人物身份。')
    image=data.get('image',(old or {}).get('image'))
    if image and image not in [a.get('image') for a in p['catalog']]: raise UserError('图片还未入库。')
    a=asset(p,kind,**fields,image=image)
    if old:
        a.update(id=old['id'],version=max(x['version'] for x in p['catalog'] if x['id']==old['id'])+1)
        for s in uses(p,old):
            if not protected(s) and s['id'] in c.get('apply',[]):
                for r in s['refs']:
                    if r['id']==a['id'] and r['version']==old['version']: r['version']=a['version']
                if kind=='造型': s['character']=s['character'].replace(old['name'],a['name'])[:400]
        remember(p,f"{kind} {a['name']} → v{a['version']}")


def extra_fields(p,s,f):
    for k,limit in META.items():
        if k in f: s[k]=text(f[k],limit) or ('第 1 集' if k=='episode' else '')
    if 'length_ms' in f: s['length_ms']=integer(f['length_ms'],100,3600000,'镜长')
    if 'refs' in f:
        prior={(r['id'],r['version']):i for i,r in enumerate(s['refs'])}
        s['refs']=sorted(validate_refs(p,f['refs']),key=lambda r:prior.get((r['id'],r['version']),999))


def edit(p,c):
    op=c['op']
    if op.startswith('film-'):
        import filmset
        return filmset.edit(p,c)
    if op.startswith('crew-'):
        import crew
        return crew.edit(p,c)
    if op=='restore_plan' and p.get('prior_plan') and not p['shots']:
        p['plan'],p['prior_plan']=p['prior_plan'],p['plan']
        return
    if op=='plan': return confirm_plan(p,c)
    if op in ('episode','track','undo_track','ack'):
        import sequence
        return sequence.edit(p,c)
    if op=='asset': return edit_asset(p,c)
    if op=='rewrite':
        targets=[shot_for(p,i) for i in c['ids']]
        for s in targets:
            if not protected(s):
                content=text(c['texts'][s['id']],3000)
                s['action']=text((s['action']+'\n' if c.get('append') else '')+content,3000)
        remember(p,'分镜文稿调整 '+'、'.join(s['id'] for s in targets if not protected(s)))
        return
    if op=='lock':
        shot_for(p,c['shot'])['locked']=bool(c['value'])
        return
    if op in ('split','insert'):
        s=shot_for(p,c['shot'])
        editable(s)
        n=add(p,'新镜头',episode=s['episode'],scene_no=s['scene_no'])
        if op=='split':
            from cutting import split
            split(s,n,integer(c.get('at'),40,length(s)-40,'拆分点'))
        p['shots'].insert(p['shots'].index(s)+1,p['shots'].pop())
        return
    if op in ('assistant','restore_settings','style','undo','link','rate','manual','policy'):
        import director
        return director.edit(p,c)
    import cutting
    return cutting.edit(p,c)


def fingerprint(p,kind,shot=None,variant=None):
    if kind in ('review','inspect-audio','enhance','detect','reframe','transcribe','generate'):
        s=next((s for s in p['shots'] if s['id']==shot),{})
        if kind=='generate': return digest([shot,p['style'],p['cast'],p.get('personal'),[s.get(k) for k in ('camera','action','character','scene','refs','sound','caption','length_ms','prompt','first','last','video_prompt','prop_in','prop_out')]])
        if kind=='inspect-audio':
            return digest(s.get('voice'))
        return digest([shot,s.get('selected'),s.get('start_ms'),s.get('end_ms')])
    keys=('id','selected','start_ms','end_ms','voice','voice_trim_ms','voice_offset_ms','mute','caption',
          'lines','caption_start_ms','caption_end_ms','ambience','effect','framing')
    if any(s.get('voice_end_ms') for s in p['shots']): keys+=('voice_end_ms',)
    if kind=='animatic':
        keys+=('length_ms','first','last','layout','action','title','camera','sound','refs')
    return digest([(p.get('master') or {}).get('asset'),[p.get(k) for k in ('ratio','fps','ai_label','music','mix','ambience','effect')],
                   [[s.get(k) for k in keys] for s in p['shots']]])


def check_rev(p,c):
    if type(c.get('rev')) is not int or c['rev']!=p['rev']:
        shot=next((s for s in p['shots'] if s['id']==c.get('shot')),None)
        now=shot or p
        diffs=[f'{k} 当前 {str(now.get(k))[:90]} / 提议 {str(v)[:90]}' for k,v in c.get('fields',{}).items() if now.get(k)!=v]
        last=[f"r{r['rev']} {r['op']} {r['shot']} {' '.join(r['fields'])}" for r in p.get('changes',[])[-6:]]
        raise db.Conflict(f"方案 r{c.get('rev','未指定')} 与项目 r{p['rev']} 冲突。保留草稿，请核对后重新提出。\n"+'\n'.join((diffs+last)[:8]))


def record(p,c):
    p['changes']=(p.get('changes',[])+[dict(rev=p['rev']+1,op=c.get('op','导入'),shot=c.get('shot') or '',
                      fields=list(c.get('fields',{}))[:18])])[-30:]


def all_files(p):
    files=[p.get(k) for k in ('music','master','ambience','effect')]+p.get('models',[])
    for s in p['shots']:
        files.extend(s['variants']+[s.get(k) for k in ('first','last','voice')])
    files.extend(dict(name=a['name'],asset=a['image'],sha256=a['sha256']) for a in p['catalog']
                 if a.get('image') and a.get('sha256'))
    return list({a['asset']:a for a in files if a}.values())



def current_master(p):
    m=p.get('master') or {}
    return m.get('timeline_rev')==p['rev'] or (bool(m.get('timeline_hash')) and m['timeline_hash']==fingerprint(p,'master'))
