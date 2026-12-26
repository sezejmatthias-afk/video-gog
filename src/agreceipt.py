"""Local write-ahead record for a single project change. Recovery never repeats a model call or edit."""
import project_store as db
from agcontext import need
from copy import deepcopy
import agmemory

def staged(pid,key):
    import agent
    return agent.path(pid,key+'-pending')

def stamp(p,r,edits,checked):
    pid=p['id'];key=r['session']
    proof=dict(run=r['id'],rev=p['rev']+1,count=len(edits),hash=db.digest(edits))
    p['changes'][-1]['agentReceipt']=proof
    expected=deepcopy(r)
    expected.update(receipt=proof,applied=len(edits),resultRev=proof['rev'],qa=checked,appliedEdits=edits)
    pending=staged(pid,key)
    db.write_json(pending,dict(pid=pid,auto=r['state']!='review',task=expected))
    db.save(p)
    r.update(expected)

def clear(pid,key,run):
    pending=staged(pid,key)
    if pending.exists() and db.read_json(pending).get('task',{}).get('id')==run:pending.unlink(missing_ok=True)

def reconcile(pid,key,s):
    import agent
    file=staged(pid,key)
    if not file.is_file() or pid in agent.ACTIVE:return
    data=db.read_json(file)
    if data.get('pid')!=pid:return
    last=s.get('last')
    result=data['task']
    if not last or last['id']!=result['id']:return
    if last.get('receipt')==result['receipt'] and last['state'] in ('done','applied'):
        clear(pid,key,last['id']);return
    p=db.get(pid)
    if not any(e.get('agentReceipt')==result['receipt'] for e in p.get('changes',[])):
        if p['rev']==result['rev']:
            clear(pid,key,last['id'])
            return
        last.update(state='interrupted',message='无法匹配项目写入回执。请先检查项目版本和当前内容，未自动重试。')
        return
    auto=data['auto']
    result.update(state='done' if auto else 'applied',message='已从项目回执核对写入 '+str(result['applied'])+' 项，未重复执行。')
    n=s['seq']+int(auto)
    existing=agent.archive(pid,key,n)
    if not existing or existing['task']['id']!=result['id']:
        existing=dict(task=result,turn=agmemory.note(result,result['message'],n),steps=s.get('openSteps',[]))
    s['last']=result;s['seq']=n
    if auto:s['recent'].append(existing['turn'])
    agmemory.outcome(s,existing,result)
    s.pop('openSteps',None)
    db.write_json(agent.path(pid,key+'-'+str(n)),existing)
    agent.save(pid,key,s)
    clear(pid,key,result['id'])
