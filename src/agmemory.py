"""Local scoped conversation history. Project pins are the only cross-session memory."""
import re
from agcontext import dump,short

def lane(ids,c):
    return dump([sorted(ids),c.get('script') is True,c.get('legacy') is True,c.get('vision') is True])

def switch(s,ids,c):
    # Unscoped summaries from the older format stay in the archive, never guessed into a new request.
    key=lane(ids,c)
    if 'lane' not in s:
        s['lane']='unscoped' if s['summary'] or s['recent'] else key
        # Earlier archives do not say whether a script or images were shared. Preserve them only locally.
    if s['lane']==key:return
    groups=s.setdefault('groups',{})
    if s['summary'] or s['recent'] or s['cut']:
        groups[s['lane']]={k:s[k] for k in ('recent','cut','summary')}
    s.update(groups.pop(key,dict(summary='',cut=0,recent=[])))
    s['lane']=key

def tagged(row):
    q=row['q'];a=row['a']
    headline=f"#{row['seq']} {row.get('scope') or '项目'} · r{row.get('rev','?')} · 目标 {short(q,140)}"
    result=[headline]
    words=(('约束和否决','不要|禁止|不得|拒绝|不能|必须|保留|不允许|否决'),
           ('决定与方案','同意|采用|已确认|已采纳|放弃|方案|选定'),
           ('待办和风险','待定|待核对|未完成|下一步|需要确认|中断|失败|未解决'))
    pieces=re.split(r'[。！？\n；]+',q+'\n'+a)
    for label,pattern in words:
        hits=[short(t.strip(),100) for t in pieces if re.search(pattern,t)]
        if hits:result.append(label+' · '+' / '.join(dict.fromkeys(hits[:2])))
    if row.get('progress'):result.append('已执行 · '+short(row['progress'],200))
    if row.get('risk'):result.append('待核验 · '+short(row['risk'],180))
    result.append('结果 · '+short(a,210))
    return '\n'.join(result)

def note(r,why,seq):
    issues=r.get('qa',{}).get('items',[])
    progress='、'.join(dict.fromkeys(e['label'] for e in r.get('events',[]) if e.get('ok')))
    return dict(seq=seq,run=r['id'],q=r['question'],a=(r['answer'] or why)+'\n工作台记录 · '+why,scope='、'.join(r['ids']),
                at=r['at'],lane=r.get('lane',''),rev=r.get('resultRev') or r['rev'],progress=progress,
                risk=' / '.join(x['shot']+' '+x['problem'] for x in issues[:3]))

def outcome(s,old,r):
    row=old['turn']
    msg=r['message']
    if r.get('appliedEdits'):
        msg+=' r'+str(r['resultRev'])+' · '+'、'.join(e['shot']+e['label'] for e in r['appliedEdits'][:12])
    if msg not in row['a']:row['a']+='\n'+msg
    row['rev']=r.get('resultRev') or r['rev']
    row['risk']=' / '.join(x['shot']+' '+x['problem'] for x in r.get('qa',{}).get('items',[])[:3])
    for part in [s,*s.get('groups',{}).values()]:
        if part['recent'] and part['recent'][-1]['run']==r['id']:part['recent'][-1]=row
        elif part['cut']>=row['seq'] and part['summary'] and (part is s and row.get('lane')==s.get('lane') or part is s.get('groups',{}).get(row.get('lane'))):
            part['summary']=short(part['summary']+'\n#'+str(row['seq'])+' · '+msg,9000)
    old['task']=r

def filter_legacy(doc,ids):
    # A project-wide legacy summary has no reliable shot provenance.
    doc.pop('旧版讨论索引',None)
    doc['近期导演讨论']=[e for e in doc.get('近期导演讨论',[]) if e.get('shot') in ids]
