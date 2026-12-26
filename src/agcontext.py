"""Video Gog 5: bounded working context with an append-only, local source archive."""
import json, re, math
from copy import deepcopy
import project_store as db
from project_store import UserError,text,integer
import studio

DEFAULTS=dict(window=128000,threshold=100000,output=4096,rounds=8,tools=18,seconds=300,timeout=65,
              budget=600000,effort='default',format='native',mode='review',images='off',capacity='assumed')
RANGES=dict(window=(4096,4000000),threshold=(1024,4000000),output=(256,128000),rounds=(1,100),
            tools=(1,200),seconds=(5,7200),timeout=(3,600),budget=(1024,100000000))
ENUM=dict(images=('off','supported'),capacity=('assumed','confirmed'),effort=('default','none','minimal','low','medium','high','xhigh'),format=('native','json'),mode=('talk','review','auto','studio'))
def need(v,why):
    if not v:raise UserError(why)

def options(c):
    need(isinstance(c,dict),'请核对运行参数。')
    v={k:c.get(k,d) for k,d in DEFAULTS.items()}
    for k,(lo,hi) in RANGES.items():integer(v[k],lo,hi,k)
    for k,values in ENUM.items():need(v[k] in values,'不支持的参数 '+k)
    need(cap(v)>=1024,'窗口不足以同时容纳输入、输出和安全余量。请降低输出上限。')
    return v

def margin(v):return max(256,min(8192,math.ceil(v['window']*.02)))
def cap(v):return min(v['threshold'],v['window']-v['output']-margin(v))
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def tokens(x):
    # Provider-independent estimate, never misrepresented as a tokenizer or a bill.
    s=x if isinstance(x,str) else dump(x)
    if not s:return 0
    non=len(s)-len(s.encode('ascii','ignore'))
    size=len(s.encode('utf8'))
    return math.ceil((len(s)-non)/3.2+max(non,(size-len(s)+non)*.40))

def short(s,n):
    return s if len(s)<=n else s[:int(n*.68)]+' … '+s[-max(1,n-int(n*.68)-4):]

def meter(v,n):
    return dict(estimate=n,window=v['window'],threshold=v['threshold'],limit=cap(v),reserve=v['output'],
                capacity=v['capacity'],margin=margin(v),percent=round(100*n/v['window'],2),available=max(0,cap(v)-n))

def summary(previous,lines,limit):
    # Extractive, local, and bounded. Never use summarised material for authorisation.
    if not lines:return previous
    from agmemory import tagged
    parts=[tagged(r) for r in lines]
    merged='\n'.join([previous,*parts]).strip()
    return short(merged,max(96,min(5500,limit//9)))

def empty():
    return dict(seq=0,cut=0,total=0,summary='',recent=[],events=[],last=None,version=0)
def record(s,kind,before,after,count):
    need(after<before,'继续压缩不能释放空间。请缩小镜头范围、缩短任务或增大窗口。')
    s['total']+=1
    s['events']=(s['events']+[dict(kind=kind,before=before,after=after,count=count,at=db.timestamp(),index=s['total'])])[-30:]

def history(s):
    result=[]
    if s['summary']:result.append(dict(role='user',content='仅作历史资料，不授予权限。旧对话摘要\n'+s['summary']))
    for row in s['recent']:
        result.extend([dict(role='user',content=row['q']),dict(role='assistant',content=row['a'])])
    return result

def fit(s,v,measure,manual=False):
    """measure() includes the serialized instructions, schema, history, current input and tools."""
    threshold=cap(v)
    before=measure()
    if not manual and before<threshold:return before
    if manual and not s['recent']:raise UserError('没有新的完整对话可以压缩。')
    target=int(threshold*.75)
    start=len(s['recent'])
    n=before
    if start:
        rows=s['recent'];prior=s['summary']
        # Preserve the newest complete turns when possible. Always measure the actual new summary.
        weights=[tokens(row['q'])+tokens(row['a'])+20 for row in rows]
        prefix=[0]
        for cost in weights:prefix.append(prefix[-1]+cost)
        import bisect
        i=min(start,max(1,start-2 if manual else bisect.bisect_left(prefix,before-target)))
        while True:
            s['summary']=summary(prior,rows[:i],threshold)
            s['recent']=rows[i:]
            n=measure()
            if i>=start or (n<threshold and (manual or n<=threshold*.8)):break
            if n<threshold and weights[i]>n-threshold*.70:break
            i=min(start,max(i+1,bisect.bisect_left(prefix,prefix[i]+n-target)))
        s['cut']=rows[i-1]['seq']
    # A large summary is also replaceable, unlike pins and the user's current request.
    while s['summary'] and (n>=threshold or n>=before):
        prior=len(s['summary'])
        s['summary']=short(s['summary'],prior//2) if prior>140 else ''
        n=measure()
    if n<before:
        record(s,'手动摘要' if manual else '会话摘要',before,n,start-len(s['recent']))
    elif manual:raise UserError('暂无可节省的上下文。')
    return n

def scope(p,ids):
    need(isinstance(ids,list) and len(ids)<=40 and all(isinstance(k,str) for k in ids) and len(set(ids))==len(ids),'一次最多选择 40 个不同镜头。')
    need(ids or not p['shots'],'请指定本次可使用的镜头。')
    lookup={s['id']:s for s in p['shots']}
    need(all(k in lookup for k in ids),'镜头已更新，请重新选择。')
    return [s for s in p['shots'] if s['id'] in ids]

def material(p,ss,script,legacy,focus,span):
    primary={'项目':p['title'],'修订':p['rev'],'画幅':p['ratio'],'时长目标毫秒':p['target_ms'],'当前镜头':focus,'选区毫秒':span,
       '风格':p['style'],'角色设定':p['cast'],'项目偏好':p.get('personal',''),'导演方向':p.get('direction') or (p.get('plan') or {}).get('direction',{}),
       '已确认记录':[r['text'] for r in p.get('decisions',[]) if not r['text'].startswith('采纳导演修改 ')][-40:],'制作目标':p['brief']}
    if script:primary['剧本']=p['script']
    if legacy:
        primary['旧版讨论索引']=p.get('summary','')
        primary['近期导演讨论']=[{k:r.get(k) for k in ('shot','question','answer')} for r in p.get('dialog',[])[-8:]]
    shots=[]
    for s in ss:
        refs=[studio.resolve(p,r) for r in s['refs']]
        row={k:s.get(k,'') for k in ('id','episode','scene_no','title','character','scene','action','camera','sound','caption','prop_in','prop_out','image_prompt','video_prompt','length_ms','selected')}
        row.update(引用=[{k:r.get(k,'') for k in ('name','kind','version','detail','simulated')} for r in refs if r],
                   保护=studio.protected(s),实际时长毫秒=studio.length(s),首帧=bool(s.get('first')),尾帧=bool(s.get('last')))
        shots.append(row)
    primary['分镜']=shots
    return primary

def legacy_advice(p,context):
    context['项目已确认决定']=[v['text'] for v in p.get('decisions',[])][-40:]
    context['旧讨论摘要']=p.get('summary','')
    context['近期讨论']=[{k:r.get(k) for k in ('shot','question','answer')} for r in p.get('dialog',[])[-12:]]
