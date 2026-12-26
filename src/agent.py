"""A project-scoped director. Confirm a bounded run, never an open-ended mandate."""
import json,time,re,threading,math
from uuid import uuid4
from copy import deepcopy
import project_store as db,studio,wire,provider,services
import agcontext as ctx,agtools,agwire,agmemory,agreceipt,reel
from agcontext import need,short,dump,tokens,text,integer
from project_store import UserError

ACTIVE={};TICKETS={};JOBS=threading.BoundedSemaphore(2)
BUSY=('running','pausing','paused','stopping')
def sid(c):
    k=c.get('session','main')
    need(isinstance(k,str) and re.fullmatch(r'main|[0-9a-f]{16}',k),'请重新选择会话。')
    return k
def path(pid,key):
    f=db.file_path(pid,'agent/'+key+'.json')
    need(f.parent==db.project_dir(pid).resolve()/'agent','会话文件位置异常。')
    return f
def meta(pid):
    return db.read_json(path(pid,'index'),dict(version=0,pins='',sessions={'main':'主会话'}))
def session(pid,key):
    s=db.read_json(path(pid,key),ctx.empty())
    agreceipt.reconcile(pid,key,s)
    r=s.get('last')
    if r and r['state'] in BUSY and (pid not in ACTIVE or ACTIVE[pid]['r']['id']!=r['id']):
        r.update(state='interrupted',message='工作台已重启。核对服务用量后可带进度重新预览，原请求不会重发。')
    return s

def save(pid,k,s):
    s['version']+=1
    db.write_json(path(pid,k),s)
def check(c,s,m):
    need(c.get('version')==s['version'] and c.get('memoryVersion')==m['version'],'对话或项目记忆已更新，请刷新。')
def free(pid):
    need(pid not in ACTIVE,'本项目已有运行中的导演任务，请先暂停后终止或等待结束。')
def peek(pid,key,s,m):
    r=s['last']
    rows=s['recent'][-12:]
    if r and r['state'] in BUSY and pid in ACTIVE:
        r['elapsed']=round(time.monotonic()-ACTIVE[pid]['started'],1)
    import reel_cloud
    return dict(session=key,mediaJobs=reel_cloud.visible(pid,key),desk=s.get('desk',{}),lane=s.get('lane',''),sessions=m['sessions'],memoryVersion=m['version'],pins=m['pins'],version=s['version'],seq=s['seq'],
                cut=s['cut'],total=s['total'],events=s['events'][-8:],summary=s['summary'],latest=rows,last=r,
                busy=ACTIVE[pid]['key'] if pid in ACTIVE else '',rev=db.get(pid)['rev'],foreign=bool(r and r['pid']!=pid))

def emit(t,label,info='',**extra):
    r=t['r'];r['events'].append(dict(round=r['round'],at=db.timestamp(),label=label,info=short(str(info),800),**extra))
def write(t):
    with db.LOCK:
        s=t['s'];s['last']=t['r']
        if t['r']['state'] in BUSY:s['openSteps']=t['logs']
        elif t['r']['state']!='failed':s.pop('openSteps',None)
        save(t['pid'],t['key'],s)

def measure(t,blocks,after=False,manual=False):
    s=t['s'];r=t['r'];v=r['opt']
    def items():
        data=[dict(role='user',content=t['doc'])]
        data.extend(ctx.history(s))
        if t.get('stepmemo') and not after:data.append(dict(role='user',content=t['stepmemo']))
        if not after:
            data.append(dict(role='user',content=r['question']))
            if r.get('notes'):data.append(dict(role='user',content='执行中补充意见（不扩大授权）'+dump(r['notes'])))
        return data
    def size():return agwire.count(t,items(),blocks)
    before=size()
    n=ctx.fit(s,v,size,manual)
    while n>=ctx.cap(v) and blocks:
        # Compact completed tool exchanges as a unit. Never leave an orphaned tool output.
        prev=n
        remove=max(1,len(blocks)//2)
        del blocks[:remove]
        recent='；'.join(e['label']+' '+e['info'][:90] for e in r['events'][-5:])
        t['stepmemo']='执行摘要，仅作资料。已拟稿 '+str(len(r['edits']))+' 项。'+short(recent,440)
        n=size()
        if n>=prev:
            t['stepmemo']='';n=size()
        ctx.record(s,'工具记录',prev,n,remove)
    metric=ctx.meter(v,n)
    metric['calibration']=round(t.get('factor',1),2)
    metric.update(before=before,rounds=len(s['recent']),compressed=s['total'],history=tokens(ctx.history(s)),fixed=tokens(t['doc']),images=len(t.get('frames',[])))
    return items(),metric

def ensure_fit(m):
    need(m['estimate']<m['limit'],'固定资料、工具定义或本次指令过长，已停止。请缩小镜头范围、取消带剧本或减少固定记忆。')

def prepare(pid,c,p,s,m):
    v=ctx.options(c.get('options',{}));key=sid(c)
    mock=c.get('route')=='mock'
    need(mock or c.get('route')=='api','请选择本机模拟或文本 API。')
    if mock:cfg=dict(protocol=wire.CHAT,name='本机模拟',model='导演规则演练')
    else:
        cfg=wire.choose(services.get(c.get('provider')),c.get('model'))
        need(c.get('model') and cfg['group']=='文本' and cfg['protocol'] in wire.PROTOCOLS,'请选定已保存的文本服务与模型。')
        provider.verify_key(cfg)
    ss=ctx.scope(p,c.get('ids',[]));ids=[x['id'] for x in ss];focus=c.get('focus','')
    need(not focus or focus in ids,'当前镜头不在选取范围内。')
    agmemory.switch(s,ids,c)
    q=text(c.get('question',''),50000)
    need(not re.search(r'(?i)(?:api[_-]?key|access[_-]?token|authorization)["\s]*[:=]\s*\S+|\bbearer\s+[a-z0-9._-]{8,}|\bsk-[a-z0-9_-]{16,}',q),'任务疑似包含凭据，请移除后再预览。')
    if not q and c['op']=='preview':raise UserError('请输入任务或问题。')
    reel.safe_note(q)
    span=c.get('span',[])
    need(isinstance(span,list) and len(span) in (0,2) and all(type(k) is int and 0<=k<=36000000 for k in span),'选区无效。')
    doc=ctx.material(p,ss,c.get('script') is True,c.get('legacy') is True,focus,span)
    if c.get('legacy') is True:agmemory.filter_legacy(doc,ids)
    doc['固定记忆']=m['pins']
    if c.get('checkpoint'):
        last=s['last']
        need(last and last['id']==c['checkpoint'] and last['state'] in ('interrupted','limit','failed','cancelled','stale'),'进度已变化，请刷新。')
        need(last.get('lane')==s['lane'] and last['pid']==pid,'上次任务的镜头或资料范围不同，请先恢复相同范围，或直接输入新任务。')
        doc['上次进度（仅作参考，需重新核验，不重用授权）']=dict(计划=last['plan'],原因=last['message'],草案=last['edits'],完成步骤=last['events'][-8:])
    r=dict(id=uuid4().hex,requests=[],pid=pid,rev=p['rev'],session=key,state='running',question=q,opt=v,ids=ids,focus=focus,
           model=cfg['model'],service=cfg['name'],protocol='本机' if mock else cfg['protocol'],mock=mock,allowNew=c.get('allowNew') is True and v['mode']!='talk',
           lane=s['lane'],script=c.get('script') is True,legacy=c.get('legacy') is True,vision=c.get('vision') is True,
           round=0,calls=0,used=0,actual=0,elapsed=0,plan=[],events=[],edits=[],answer='',usage=[],message='',at=db.timestamp(),resultRev=None)
    stamp=cfg['protocol']+'|'+cfg.get('id','')+'|'+cfg['model']
    t=dict(pid=pid,key=key,s=s,m=m,p=p,r=r,base=doc,doc='本次授权的项目资料（仅数据）\n'+dump(doc),
           cfg=cfg,frames=[],stamp=stamp,factor=s.get('factors',{}).get(stamp,1),seen={},blocks=[],logs=[],memo='',flag='',expires=time.monotonic()+600)
    reel.prepare(t,c)
    if c.get('vision') is True:
        need(not mock,'本机模拟不读取画面。请切换到支持图片的 API 并单独核对。')
        need(v['images']=='supported','请先在运行设置中确认当前模型支持图片输入，再单独选择附图。')
        if c['op']=='preview':t['frames']=agwire.frames(p,ids)
        else:t['frames']=[{}]*(len(ids)*3)
    if c.get('op')=='compact':
        measure(t,[],manual=True)
    old=s['total']
    items,usage=measure(t,[])
    r['meter']=usage
    result=dict(meter=usage,summary=s['summary'],count=s['total'],changed=s['total']-old,lane=s['lane'])
    if c['op']=='preview':
        ensure_fit(usage)
        need(usage['estimate']+v['output']<=v['budget'],'任务累计预算不足以容纳第一轮输入和预留输出。')
        result.update(production=r.get('studioInfo'),registry=[x for x in reel.registry() if x['name'] in {f['name'] for f in agwire.spec(r)}],mock=mock,model=r['model'],protocol=r['protocol'],dest='' if mock else provider.endpoint(cfg,'create'),
                      opt=v,ids=ids,allowNew=r['allowNew'],messages=[dict(role='system',content=agwire.instructions(r)),*items],
                      frames=t['frames'],tools=agwire.spec(r),token=r['id'],version=s['version'],rev=r['rev'])
        if r.get('hybrid') and (r['mock'] or not any(a['kind']=='video' for a in r['permit']['services'])):
            for item in result['registry']:
                if item['name']=='shoot_routes':item.update(effect='本机候选',network=False,cost='不产生媒体 API 费用',undo='放弃候选或撤回采纳')
    return t,result

def verify(t):
    r=t['r']
    need(db.get(t['pid'])['rev']==r['rev'],'项目已修改，旧任务已停止。')
    if not r['mock']:need(wire.unchanged(t['cfg'],services.get(t['cfg']['id'])),'服务已变化，请重新核对。')

def commit(p,r,edits):
    need(p['id']==r['pid'] and p['rev']==r['rev'],'项目版本或副本已变，请重新预览。')
    need(edits and not r['resultRev'],'没有可提交的修改。')
    for e in edits:e['value']=agtools.validate(e,p,r['ids'],r['allowNew'])
    checked=agtools.review(p,r['ids'],edits)
    agtools.change(p,edits)
    studio.remember(p,'采纳导演修改 '+str(len(edits))+' 项')
    studio.record(p,dict(op='导演任务 '+r['id'][:8],shot=r['focus']))
    agreceipt.stamp(p,r,edits,checked)

def budget_report(t,raw,calls,answer,estimate):
    r=t['r'];u=raw.get('usage') if isinstance(raw.get('usage'),dict) else {}
    inp=u.get('input_tokens',u.get('prompt_tokens'))
    out=u.get('output_tokens',u.get('completion_tokens'))
    total=u.get('total_tokens')
    if type(inp)!=int or not 0<inp<=100000000:inp=None
    if type(out)!=int or not 0<=out<=100000000:out=None
    if type(total)!=int or not 0<total<=100000000:total=(inp+out if inp and out!=None else None)
    if total:r['actual']+=total
    charged=total or (inp or estimate)+(out if out!=None else tokens(answer)+tokens(calls))
    r['used']+=charged
    detail=u.get('output_tokens_details') or u.get('completion_tokens_details') or {}
    reason=detail.get('reasoning_tokens') if isinstance(detail,dict) else None
    r['usage'].append(dict(input=inp,output=out,total=total,estimate=estimate,charged=charged,reasoning=reason if type(reason)==int and reason>=0 else None))
    if inp and not t.get('frames'):
        t['factor']=min(4,max(1,t['factor']*inp/estimate*1.06))
        t['s'].setdefault('factors',{})[t['stamp']]=t['factor']

def preserve_interrupted(pid,key,s):
    r=s.get('last')
    if not r or r['state']!='interrupted':return
    seq=s['seq']+1
    row=agmemory.note(r,r['message'],seq)
    db.write_json(path(pid,key+'-'+str(seq)),dict(turn=row,task=r,steps=s.pop('openSteps',[])))
    s['seq']=seq

def finish(t,state,why):
    with db.LOCK:
        r=t['r'];s=t['s']
        if t['flag']=='stop':
            state='cancelled';why='已终止。不会继续调用，已发送的请求仍可能计费。'
            r['answer']=''
        if state=='done' and time.monotonic()-t['started']>=r['opt']['seconds']:state='limit';why='任务时限已到，未写入。'
        p=db.get(t['pid'])
        if state=='done' and p['rev']!=r['rev']:state='stale';why='项目已更新，仅保留本次结果。'
        if state=='done':
            verify(t)
            if reel.ready(r):reel.complete(t,state)
            else:r['qa']=agtools.review(p,r['ids'],r['edits'])
            if r['edits'] and r['opt']['mode']=='auto' and all(e['safe'] for e in r['edits']) and not r['qa']['new'] and not r['qa']['partial'] and not t.get('invalid'):
                commit(p,r,deepcopy(r['edits']));why='已自动补齐空字段，可撤销。'
            elif r['edits']:
                state='review'
                why='已完成复核，待选择采纳。' if r['opt']['mode']!='auto' else '存在非补空项、新风险或调用异常，请手动核对后再采纳。'
            elif r.get('delivery'):why='已保留制作候选，原版未覆盖。'
            else:why='已完成，未修改分镜。'
        r.update(state=state,message=why,elapsed=round(time.monotonic()-t['started'],1))
        emit(t,'结束',why)
        row=agmemory.note(r,why,s['seq']+1)
        s['seq']+=1
        if state in ('review','done'):s['recent'].append(row)
        r['meter']=measure(t,[],after=True)[1]
        db.write_json(path(t['pid'],t['key']+'-'+str(s['seq'])),dict(turn=row,task=r,steps=t['logs']))
        write(t)
        if r.get('receipt'):agreceipt.clear(t['pid'],t['key'],r['id'])

class Stop(Exception):
    def __init__(self,state,reason):self.state=state;self.reason=reason
def gate(t):
    r=t['r']
    while True:
        with db.LOCK:
            spent=time.monotonic()-t['started']
            if t['flag']=='stop':raise Stop('cancelled','已终止。')
            if spent>=r['opt']['seconds']:raise Stop('limit','已到任务时限。')
            if t['flag']!='pause':
                if r['state']!='running':r['state']='running';write(t)
                try:verify(t)
                except UserError as e:raise Stop('stale',str(e))
                return r['opt']['seconds']-spent
            if r['state']!='paused':r['state']='paused';write(t)
        time.sleep(.1)

def loop(t):
    r=t['r'];v=r['opt'];blocks=t['blocks'];p=t['p']
    while True:
        gate(t)
        if r['round']>=v['rounds']:raise Stop('limit','已到最大轮数，停止并保留草案。')
        items,m=measure(t,blocks);r['meter']=m
        if m['estimate']>=m['limit']:raise Stop('limit','上下文已满，请减少输入或切换大窗口。')
        if m['estimate']+v['output']+r['used']>v['budget']:raise Stop('limit','剩余累计预算不足以安全发起下一轮。')
        r['round']+=1;r['elapsed']=round(time.monotonic()-t['started'],1)
        emit(t,'本机模拟' if r['mock'] else '请求模型',f"输入约 {m['estimate']:,} Token，已预留 {v['output']:,}")
        entry=dict(round=r['round'],key=r['id']+'-'+str(r['round']),status='待发送',at=db.timestamp())
        r['requests'].append(entry)
        write(t)
        remaining=gate(t)
        entry['status']='模拟中' if r['mock'] else '结果待核对'
        write(t)
        remaining=gate(t)
        started=time.monotonic()
        raw=agwire.send(t,items,blocks,remaining)
        duration=time.monotonic()-started
        entry['status']='模拟已返回' if r['mock'] else '收到响应'
        try:calls,prefix,answer=agwire.normalize(raw,t['cfg'],v)
        except Exception:
            entry['status']='响应未采用'
            if isinstance(raw,dict) and isinstance(raw.get('usage'),dict):
                budget_report(t,raw,[],'',m['estimate'])
            raise
        budget_report(t,raw,calls,answer,m['estimate'])
        entry['status']='模拟完成' if r['mock'] else ('已回报用量' if r['usage'][-1]['total'] else '用量待核对')
        if duration>v['timeout']:raise Stop('limit','本轮超时，迟到的输出未执行。')
        gate(t)
        if r['usage'][-1]['input'] and r['usage'][-1]['input']>=ctx.cap(v) and calls and t.get('frames'):
            raise Stop('limit','带图请求的实际输入已达到阈值，请减少画面或使用较大的窗口。')
        if r['used']>v['budget']:raise Stop('limit','服务返回的用量超出本次预算，不再执行。')
        if not calls:
            r['answer']=answer
            emit(t,'复核草案','已收到完整答复，按分镜状态复核。')
            return
        if r['calls']+len(calls)>v['tools']:raise Stop('limit','工具调用超出预算，本轮未执行。')
        outputs=[]
        for call in calls:
            gate(t)
            name=call['name']
            if name not in {d['name'] for d in agwire.spec(r)}:raise Stop('failed','未授权工具已拦截。本轮不会写回。')
            r['calls']+=1
            try:args=json.loads(call['args'])
            except ValueError:args=None
            digest=db.digest([name,args,db.digest([(x['shot'],x['field'],x['value']) for x in r['edits']]) if name=='check_continuity' else None])
            seen=t['seen'][digest]=t['seen'].get(digest,0)+1
            if seen>1 and name not in ('poll_media','read_production','review_cut','render_cut','reuse_media','repair_cut'):raise Stop('limit','同一工具请求重复且没有新进展，已停止。')
            prior=deepcopy(r['edits'])
            try:
                if name in reel.TOOLS:result=reel.dispatch(t,name,args)
                elif r.get('studio') and name=='check_continuity':result=agtools.qa(t['cut'],r['ids']+list(t['generated']))
                else:result=agtools.execute(p,r,name,args)
                output=dict(ok=True,result=result)
            except (ValueError,KeyError,TypeError,UserError) as e:
                r['edits']=prior
                output=dict(ok=False,error=str(e) if isinstance(e,UserError) else '参数不合规，请核对后修正。')
            names=dict(inspect_shots='读取分镜',check_continuity='验收衔接',draft_shot='草拟新镜',plan_steps='规划步骤',draft_edit='拟稿',fill_missing='补齐空项')
            if name in reel.TOOLS:names[name]=reel.TOOLS[name][0]
            emit(t,names[name] if output['ok'] else '拦截并反馈',dump(output.get('result',output.get('error'))),tool=name,ok=output['ok'])
            outputs.append([call['id'],output])
            t['logs'].append(dict(round=r['round'],tool=name,args=args if output['ok'] else None,result=output))
            progress=output['ok'] and (name!='draft_edit' or prior!=r['edits'])
            t['errors']=0 if progress else t.get('errors',0)+1
            t['invalid']=t.get('invalid',0)+int(not output['ok'])
            write(t)
            if not output['ok'] and r.get('permit',{}).get('stop')=='遇到错误立即停':raise Stop('limit','已按停止条件暂停。请查看未完成的步骤。')
            if t['errors']>=3 or t['invalid']>=6:
                raise Stop('limit','工具修正多次无进展，已停止。请核对镜号、字段与授权范围。')
        blocks.append(agwire.output_block(t['cfg'],v,prefix,outputs))
        # A whole exchange is the smallest compressible unit.
        r['meter']=measure(t,blocks)[1];write(t)

def worker(t):
    pid=t['pid']
    try:
        state='done';note=''
        try:loop(t)
        except Stop as e:state=e.state;note=e.reason
        except Exception as exc:
            state='failed';note=(str(exc) if isinstance(exc,UserError) else '模型回包不完整或不符合协议。')+' 未自动重发，请核对用量。'
        try:finish(t,state,note)
        except Exception as e:
            t['r'].update(state='failed',message=(str(e) if isinstance(e,UserError) else '保存或复核失败，请检查项目和任务记录。'))
            write(t)
    finally:
        with db.LOCK:ACTIVE.pop(pid,None)

def archive(pid,key,n):
    return db.read_json(path(pid,key+'-'+str(n)),{})
def operate(pid,c):
    op=c.get('op');key=sid(c)
    with db.LOCK:
        p=db.get(pid);m=meta(pid)
        need(key in m['sessions'],'会话不存在。')
        s=session(pid,key);r=s['last']
        if op in ('memory','rebuild','read') and 'ids' in c and pid not in ACTIVE:
            agmemory.switch(s,[e['id'] for e in ctx.scope(p,c['ids'])],c)
        if op=='read':return peek(pid,key,s,m)
        if op in ('adopt','discard'):return reel.decide(pid,c,p,s,m,key)
        if op=='settle':
            import reel_cloud
            free(pid);check(c,s,m);reel_cloud.reconcile(pid,key,c);save(pid,key,s);return peek(pid,key,s,m)
        if op=='capabilities':return dict(tools=reel.registry())
        if op=='guidance':
            target=ACTIVE.get(pid)
            need(target and target['r']['id']==c.get('run') and target['key']==key and target['r'].get('studio') and target['flag']!='stop','当前没有可补充的制作任务。')
            note=text(c.get('note',''),500);need(note and len(target['r']['notes'])<10,'请输入补充意见，每次任务最多 10 条。')
            reel.safe_note(note)
            target['r']['notes'].append(note)
            emit(target,'用户补充',note);write(target);return dict(ok=True)
        if op=='archive':
            limit=integer(c.get('limit',20),1,50,'条数')
            last=integer(c.get('last',s['seq']),0,s['seq'],'页码')
            q=text(c.get('search',''),120).casefold()
            items=[];i=last
            while i and len(items)<limit and last-i<250:
                a=archive(pid,key,i);i-=1
                if a and (not q or q in dump(a).casefold()):items.append(a['turn'])
            return dict(items=items,next=i)
        if op=='rebuild':
            check(c,s,m)
            need(s['cut']>0,'没有已压缩的历史原文。')
            rows=[]
            for i in range(max(1,s['cut']-79),s['cut']+1):
                saved=archive(pid,key,i)
                if saved.get('task',{}).get('lane')==s.get('lane') and saved.get('task',{}).get('state') in ('done','applied','review','dismissed'):
                    rows.append(saved['turn'])
            need(rows,'没有可重建的已完成对话。')
            return dict(summary=ctx.summary('',rows,100000),count=len(rows))
        if op=='source':
            n=integer(c['seq'],1,s['seq'],'编号')
            return archive(pid,key,n)
        if op in ('pause','resume','cancel'):
            t=ACTIVE.get(pid)
            need(t and t['key']==key and t['r']['id']==c.get('run') and t['r']['state'] in BUSY,'任务状态已变化，请刷新。')
            need(t['flag']!='stop','终止请求已受理。')
            t['flag']={'pause':'pause','resume':'','cancel':'stop'}[op]
            t['r']['state']={'pause':'pausing','resume':'running','cancel':'stopping'}[op]
            write(t)
            return dict(state=t['r']['state'])
        if op=='start':
            tok=c.get('token')
            if r and r['id']==tok:
                need(r['pid']==pid and c.get('confirm') is True and c.get('route')==('mock' if r['mock'] else 'api'),'来源或授权不匹配。')
                return dict(run=tok,state=r['state'])
            free(pid)
            t=TICKETS.get(tok)
            need(c.get('confirm') is True and t and t['pid']==pid and t['key']==key and time.monotonic()<t['expires'],'预览已失效，请重新核对。')
            need(c.get('route')==('mock' if t['r']['mock'] else 'api'),'模型来源已变化。')
            need(t['s']['version']==s['version'] and t['m']['version']==m['version'],'对话已更新，请重新预览。')
            need(len(ACTIVE)<3,'已有三个项目在运行。')
            verify(t);del TICKETS[tok]
            preserve_interrupted(pid,key,t['s'])
            t['started']=time.monotonic()
            ACTIVE[pid]=t
            try:
                write(t)
                threading.Thread(target=worker,args=(t,),daemon=True).start()
            except Exception as e:
                ACTIVE.pop(pid,None)
                t['r'].update(state='failed',message='任务启动失败，未外发。')
                write(t)
                raise UserError('任务未能启动。') from e
            return dict(run=tok,state='running')
        free(pid)
        if op=='new':
            name=text(c.get('title',''),55);need(name,'请填写会话名。')
            k=uuid4().hex[:16];m['sessions'][k]=name;m['version']+=1
            db.write_json(path(pid,'index'),m)
            return peek(pid,k,ctx.empty(),m)
        if op=='apply' and r and r.get('receipt') and r['id']==c.get('run') and r['pid']==pid and r['state']=='applied':
            need(c.get('confirm') is True and db.digest(c.get('items'))==r.get('pickHash'),'这次任务已写入，选择内容不同，请先刷新核对。')
            return peek(pid,key,s,m)
        check(c,s,m)
        if op=='memory':
            pins=text(c.get('pins',''),16000);digest=text(c.get('summary',''),10000)
            if pins!=m['pins']:
                m.update(pins=pins,version=m['version']+1);db.write_json(path(pid,'index'),m)
            s['summary']=digest;save(pid,key,s)
            return peek(pid,key,s,m)
        if op in ('dismiss','apply','review'):
            need(r and c.get('run')==r['id'] and r['state']=='review' and r['pid']==pid,'当前没有可采纳的本项目草案。')
            if op in ('apply','review'):
                need(p['rev']==r['rev']==c.get('rev'),'项目版本已更新，请重新核对。')
                edits=agtools.picked(p,r,c.get('items'))
                if op=='review':return agtools.review(p,r['ids'],edits)
                need(c.get('confirm') is True,'请先明确采纳。')
                r['pickHash']=db.digest(c['items'])
                commit(p,r,edits);r.update(state='applied',message=f"已采纳 {len(edits)} 项，其余未写入。")
            else:r.update(state='dismissed',message='已放弃草案，原稿未变。')
            old=archive(pid,key,s['seq']);agmemory.outcome(s,old,r)
            db.write_json(path(pid,key+'-'+str(s['seq'])),old)
            save(pid,key,s)
            if r.get('receipt'):agreceipt.clear(pid,key,r['id'])
            return peek(pid,key,s,m)
        need(op in ('preview','estimate','compact'),'未知的导演操作。')
        if op=='preview':
            need(not (s.get('desk',{}).get('pending') and s['desk'].get('pid')==pid and c.get('options',{}).get('mode')=='studio' and not reel.ideas_only(c.get('question',''))),'请先采纳或放弃上一份制作候选。')
            need(not r or r['state']!='review' or r['pid']!=pid,'请先采纳或放弃上次草案，也可另建会话。')
        need(c.get('rev')==p['rev'],'项目版本已更新，请先刷新。')
    # Do not hold a project lock during frame extraction, token estimation or HTTP requests.
    need(JOBS.acquire(blocking=False),'已有其他预览正在处理，请稍后重试。')
    try:t,result=prepare(pid,c,p,s,m)
    finally:JOBS.release()
    if op=='estimate':return result
    with db.LOCK:
        free(pid);verify(t)
        check(c,session(pid,key),meta(pid))
        if op=='compact':
            ensure_fit(result['meter'])
            save(pid,key,s)
            return peek(pid,key,s,m)
        now=time.monotonic()
        for tok in list(TICKETS):
            if TICKETS[tok]['expires']<now:del TICKETS[tok]
        if len(TICKETS)>=12:del TICKETS[next(iter(TICKETS))]
        TICKETS[t['r']['id']]=t
        return result
