"""Only scoped, validated storyboard operations. A tool may draft but never commit a change."""
from copy import deepcopy
import re
import studio,crew,project_store as db
from agcontext import need,text,integer,scope,short,dump
from project_store import UserError

FIELDS={**crew.LIMITS,'length_ms':12}
NAMES={'action':'动作','camera':'镜头','sound':'声音','prop_in':'道具起始','prop_out':'道具结束','character':'人物','scene':'场景','caption':'台词','image_prompt':'静帧提示词','video_prompt':'视频提示词','length_ms':'计划毫秒','new':'新增镜头'}
SAFE={'camera','sound','image_prompt','video_prompt'}
STRING={'type':'string'}
def spec(name,desc,props):
    return dict(name=name,description=desc,parameters=dict(type='object',properties=props,required=list(props),additionalProperties=False))
def tools(mode,allow_new):
    defs=[spec('inspect_shots','核对授权范围内的分镜信息、参考资产和保护状态。',{}),
          spec('check_continuity','对当前草案做文字与素材一致性验收，检查节奏、动作和前后衔接。',{}),
          spec('plan_steps','列出本次任务的简短可验证步骤，只列操作目标，不能输出私有推理。',{'steps':dict(type='array',items=STRING)})]
    if mode!='talk':
        defs.append(spec('draft_edit','提议修改一个镜头字段。value 是完整替换文本，length_ms 用整数字符串。可基于验收结果重新修订。',dict(shot=STRING,field=dict(type='string',enum=list(FIELDS)),value=STRING,reason=STRING)))
        defs.append(spec('fill_missing','根据现有分镜内容补齐空缺的机位、声音、静帧和视频稿，不覆盖已有字段。',{}))
        if allow_new:defs.append(spec('draft_shot','在项目最后追加一个分镜草稿，需用户单独采纳。',dict(title=STRING,action=STRING,camera=STRING,sound=STRING,seconds={'type':'number'})))
    return defs

def validate(edit,p,ids,allow_new):
    k=edit['field'];sid=edit['shot'];v=edit['value']
    if k=='new':
        need(allow_new and isinstance(v,dict),'未允许添加新镜头。')
        need(set(v)=={'title','action','camera','sound','length_ms'},'新增镜头字段不完整。')
        v={key:text(v[key],limit) for key,limit in [('title',100),('action',3000),('camera',500),('sound',600)]}|{'length_ms':integer(v['length_ms'],100,3600000,'计划毫秒')}
        need(v['title'] and v['action'],'新镜头需要标题和动作。')
        return v
    need(k in FIELDS and sid in ids,'字段或镜头超出本次范围。')
    s=db.shot_for(p,sid)
    need(not studio.protected(s),'此镜已锁定或通过复核。')
    if k=='length_ms':
        need(not s['selected'],'已有成片的镜头请在时间线修改。')
        need(isinstance(v,str) and re.fullmatch('[0-9]{1,7}',v),'请使用整毫秒。')
        return str(integer(int(v),100,3600000,'计划毫秒'))
    val=text(v,FIELDS[k]);need(val,'不能把字段清空。')
    return val

def change(p,edits):
    edits=sorted(edits,key=lambda e:e['field']=='video_prompt')
    for e in edits:
        k=e['field'];v=e['value']
        if k=='new':studio.add(p,**v)
        elif k=='length_ms':db.shot_for(p,e['shot'])['length_ms']=int(v)
        else:crew.edit(p,dict(op='crew-apply',changes=[dict(shot=e['shot'],fields={k:v})]))

def stage(p,r,shot,k,v,why):
    e=dict(shot=shot,field=k,value=v,reason=text(why,600))
    e['value']=validate(e,p,r['ids'],r['allowNew'])
    e['before']='' if k=='new' else str(db.shot_for(p,shot).get(k,''))
    e['safe']=k in SAFE and not e['before'].strip()
    e['label']=NAMES[k]
    old=next((i for i,a in enumerate(r['edits']) if k!='new' and (a['shot'],a['field'])==(shot,k)),None)
    if old is not None:r['edits'].pop(old)
    if e['before']==e['value']:return '与当前内容相同，未保留修改。'
    need(len(r['edits'])<200 and len(dump(r['edits']))+len(dump(e))<350000,'草案过大，请分批修改。')
    r['edits'].append(e)
    return f"{shot} {NAMES[k]} 已加入草案。"

def fill(p,r):
    count=0
    for s in scope(p,r['ids']):
        if studio.protected(s):continue
        scene='，'.join(str(a) for a in [s['scene'],s['character'],s['action'] or s['title']] if a)
        v={'camera':'中景，平视，固定机位。动作落定后保留半秒。','sound':('对白前后保留环境声，控制背景音量。' if s['caption'] else '保留现场环境声，动作接触时突出同步音效。')}
        cam=s['camera'] or v['camera']
        v.update(image_prompt=short('，'.join(a.rstrip('，。； ') for a in (scene,cam,p['style'],p.get('personal',''),p['ratio']) if a),9000),
          video_prompt=f"{studio.length(s)/1000:g} 秒，{scene}。{cam} 开始时保持人物位置，结束时保留{(s['prop_out'] or '动作落点')}，与下一镜衔接。")
        for k,val in v.items():
            if not s.get(k,'').strip() and not any(e['shot']==s['id'] and e['field']==k for e in r['edits']):
                stage(p,r,s['id'],k,val,'根据镜头内容补齐空白，保持原有字段。');count+=1
    return dict(新增草案=count,总计=len(r['edits']))

def inspect(p,ids):
    return [dict(镜号=s['id'],标题=s['title'],保护=studio.protected(s),时长=studio.length(s),
                空字段=[NAMES[k] for k in ('camera','sound','image_prompt','video_prompt') if not s.get(k)],参考数=len(s['refs'])) for s in scope(p,ids)]

def qa(p,ids,edits=()):
    q=deepcopy(p)
    if edits:change(q,edits)
    selected=set(ids)|{s['id'] for s in q['shots'][len(p['shots']):]}
    rows=[];prev=None;refs={}
    for s in q['shots']:
        if s['id'] not in selected:prev=None;continue
        issues=[]
        def flag(kind,problem,fix):issues.append(dict(shot=s['id'],kind=kind,problem=problem,fix=fix))
        for k in ('action','camera','sound','image_prompt','video_prompt'):
            if not s.get(k):flag('缺项','缺少'+NAMES[k],'补齐'+NAMES[k]+'。')
        if len(s['caption'])*220>studio.length(s):flag('节奏','台词可能超时','缩短台词或延长时长。')
        if re.search('快速|疾速',s['camera']) and re.search('缓慢|固定',s['camera']):flag('机位','运镜指令可能冲突','明确各时段机位。')
        if re.search('交接|接住|递给|跑|跳|转身',s['action']) and studio.length(s)<2000:flag('动作','复杂动作时间较短','分成起势、接触和落点，考虑拆镜。')
        if prev and prev['episode']==s['episode'] and s['scene_no']==prev['scene_no']:
            if prev['prop_out'] and s['prop_in'] and prev['prop_out']!=s['prop_in']:flag('道具','起始状态与上一镜结束不符','核对 '+prev['id']+' 的道具结束状态。')
            if prev['character'] and s['character'] and prev['character']!=s['character']:flag('人物','人物名单变化','确认出入画或转场。')
        for ref in s['refs']:
            a=studio.resolve(q,ref)
            if not a:flag('资产','有无法定位的引用','重新选择素材。');continue
            if a['kind'] in ('人物','造型'):
                if a['id'] in refs and refs[a['id']]!=a['version']:flag('造型','同一角色引用不同版本','核对服装和造型是否有意变化。')
                refs[a['id']]=a['version']
        if not s['selected']:flag('待验证','缺少已选视频','生成并选片后复核动作与成片。')
        rows.extend(issues);prev=s
    return dict(shots=len(selected),count=len(rows),items=rows[:120],limited=len(rows)>120)

def execute(p,r,name,args):
    defs={t['name']:t for t in tools(r['opt']['mode'],r['allowNew'])}
    need(name in defs,'此工具不在本轮允许范围内。')
    need(isinstance(args,dict) and set(args)==set(defs[name]['parameters']['properties']),'参数不完整或超出工具定义。')
    if name=='plan_steps':
        steps=args['steps'];need(isinstance(steps,list) and 1<=len(steps)<=10,'请用 1 到 10 个步骤。')
        r['plan']=[text(t,150) for t in steps]
        return dict(步骤=r['plan'])
    if name=='inspect_shots':return inspect(p,r['ids'])
    if name=='check_continuity':
        a=qa(p,r['ids'],r['edits'])
        return dict(镜头=a['shots'],问题数=a['count'],核对项=a['items'][:30])
    if name=='fill_missing':return fill(p,r)
    if name=='draft_edit':return stage(p,r,args['shot'],args['field'],args['value'],args['reason'])
    if name=='draft_shot':
        sec=args['seconds'];need(type(sec) in (int,float) and .1<=sec<=3600,'秒数超出范围。')
        return stage(p,r,'新增','new',{**{k:args[k] for k in ('title','action','camera','sound')},'length_ms':round(sec*1000)},'待确认的新增分镜。')
    raise UserError('工具未开放。')

def review(p,ids,edits):
    before=qa(p,ids)
    after=qa(p,ids,edits)
    def identity(v):return (v['shot'],v['kind'],v['problem'])
    a=set(map(identity,before['items']));b=set(map(identity,after['items']))
    after['before']=before['count']
    after['fixed']=[v for v in before['items'] if identity(v) not in b]
    after['new']=[v for v in after['items'] if identity(v) not in a]
    after['partial']=before['limited'] or after['limited']
    after['sources']=[dict(shot=s['id'],frames=bool(s.get('first') or s.get('last')),video=bool(s['selected']),
                           refs=len(s['refs']),locked=bool(studio.protected(s))) for s in scope(p,ids)]
    return after

def picked(p,r,items):
    need(isinstance(items,list) and 1<=len(items)<=len(r['edits']),'请选择需要的修改。')
    edits=[];seen=set()
    for row in items:
        need(isinstance(row,dict) and set(row)<=set(('i','value')) and 'i' in row,'只允许修改候选值。')
        i=integer(row['i'],0,len(r['edits'])-1,'修改序号')
        need(i not in seen,'修改重复。');seen.add(i)
        e=deepcopy(r['edits'][i])
        e['value']=row.get('value',e['value'])
        e['value']=validate(e,p,r['ids'],r['allowNew'])
        edits.append(e)
    return edits
