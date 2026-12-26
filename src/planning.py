"""Plan a local edit against an immutable revision. No unreviewed model actions."""
import re
from copy import deepcopy
from decimal import Decimal
import studio,project_store as db,cutting

N=r'[零一二两三四五六七八九十百\d]+(?:\.\d+)?'
def number(v):
    t=v.replace('两','二')
    for i,x in enumerate('零一二三四五六七八九'):t=t.replace(x,str(i))
    for x,d in [('百',100),('十',10)]:
        if x in t:
            a,b=t.split(x,1)
            return number(a or '1')*d+number(b or '0')
    return Decimal(t)

def parse(text):
    out=[]
    for phrase in re.split('[,，。；;、\n]+',text):
        t=re.sub(r'\s+','',phrase)
        if not t:continue
        if re.fullmatch(r'(?:保留|保持)(?:原来|原有|原本)?的?(?:对白|台词|字幕)(?:不变)?',t):
            out.append(dict(op='keep'));continue
        m=re.fullmatch(r'(?:把|将)?(?:背景音乐|音乐|配乐|BGM)(?:在)?(?:结尾|最后|片尾|末尾)?(?:用)?('+N+r'秒)?(?:逐渐|慢慢)?(?:减弱|减小|淡出)(?:('+N+r')秒)?',t,re.I)
        if m:
            out.append(dict(op='fade',ms=int(number((m[1] or '').rstrip('秒') or m[2] or '2')*1000)));continue
        m=re.fullmatch(r'(?:把|将)?(?:全剧|所有镜头中|每一镜中|全剧中)?(.{1,60}?)(?:的)(?:服装|造型|衣服)(?:改为|改成|换成|换为|统一为)(.{1,120})',t)
        if m:out.append(dict(op='costume',who=m[1],value=m[2]));continue
        m=re.fullmatch(r'(?:把|将)?(?:第?('+N+r')个?镜(?:头)?|[sS](\d+))(.+)',t)
        if not m:raise db.UserError('没有识别这一句，请改写或拆开操作。'+t[:100])
        idx=number(m[1] or m[2])
        if idx!=int(idx):raise db.UserError('镜号必须是整数。')
        sid='S%02d'%int(idx);v=m[3]
        a=re.fullmatch(r'(缩短|剪短|减去|延长|改为|改成)('+N+r')秒',v)
        b=re.fullmatch(r'(?:选择|选用|换用|换成|改用|改为|用|切换到)(?:第|v|V)?('+N+r')(?:版|个版本|号候选)?',v)
        if a:out.append(dict(op='length',shot=sid,mode=a[1],ms=int(number(a[2])*1000)))
        elif b:
            ver=number(b[1])
            if ver!=int(ver):raise db.UserError('候选编号必须是整数。')
            out.append(dict(op='variant',shot=sid,version='v%02d'%int(ver)))
        else:raise db.UserError('没有识别镜头操作，请写成“第3镜缩短两秒”或“第5镜换用第二版”。')
    return out

def bulk(p,a,notes,skips):
    key=a.get('field','character')
    if key not in ('character','action','scene','camera','prompt','sound','caption'):raise db.UserError('请选择可修改的文稿字段。')
    old=db.text(a.get('who',''),150);new=db.text(a.get('value',''),280)
    if not old or not new or old==new:raise db.UserError('请填入不同的原文和新内容。')
    wardrobe=a['op']=='costume'
    ids={t['id'] for t in p['catalog'] if t['kind']=='人物' and t['name']==old}
    matched={}
    for s in p['shots']:
        refs=[]
        if wardrobe:
            for r in s['refs']:
                t=studio.resolve(p,r)
                if t and t['kind']=='造型' and (t.get('identity') in ids or t['name']==old):
                    refs.append(t)
        direct=old in s[key]
        if not direct and not refs and not (wardrobe and any(r['id'] in ids for r in s['refs'])):continue
        if studio.protected(s):
            skips.append(s['id']+' 已锁定或已复核，保留原稿');continue
        before=s[key]
        if wardrobe:
            line=old+'服装：'+new
            label='【'+old+'服装：'
            content=re.sub(re.escape(label)+r'[^】]*】','',before).strip()+' 【'+line+'】'
            for t in refs:matched.setdefault((t['id'],t['version']),[]).append(s['id'])
        else:content=before.replace(old,new)
        s[key]=db.text(content,db.SHOT_TEXT.get(key,studio.META.get(key,400)))
        if s[key]!=before:notes.append(dict(id=s['id'],before=before,after=s[key]))
    for (key,v),apply in matched.items():
        t=studio.resolve(p,dict(id=key,version=v))
        detail=re.sub(r'【服装：[^】]*】','',t.get('detail','')).strip()+' 【服装：'+new+'】'
        studio.edit_asset(p,dict(id=key,version=v,fields=dict(detail=detail),apply=apply))
    if wardrobe:skips.append('将调整人物描述与已关联造型的服装说明。原图和现有视频保持原样，复核参考图后再自行生成。')
    else:skips.append('只更新匹配的文稿字段，不替换原始素材。')

def plan(p,c):
    q=deepcopy(p);changes=[];notes=[];video=False
    ops=[dict(op='replace',field=c.get('field'),who=c.get('who'),value=c.get('value'))] if c.get('mode')=='replace' else parse(db.text(c.get('text',''),1200))
    if not ops or len(ops)>40:raise db.UserError('请填写 1 到 40 个修改要求。')
    keep=any(a['op']=='keep' for a in ops)
    fade=None
    for a in ops:
        op=a['op']
        if op=='keep':continue
        if op in ('costume','replace'):
            bulk(q,a,changes,notes);continue
        if op=='fade':fade=a['ms'];continue
        s=db.shot_for(q,a['shot'])
        if studio.protected(s):raise db.UserError(s['id']+' 已锁定或已复核，请先明确解除保护。')
        old=db.active_variant(s);before=studio.length(s)
        if op=='length':
            val=a['ms'];mode=a['mode']
            total=val if mode in ('改为','改成') else before+(val if mode=='延长' else -val)
            if old:
                s['end_ms']=db.integer(s['start_ms']+total,s['start_ms']+max(40,1000//q['fps']),old['duration_ms'],s['id']+' 源片出点')
                if total<before and old.get('audio') and not s.get('voice') and not s['mute']:
                    if keep:raise db.UserError(s['id']+' 对白可能已混入原声，请先导入独立对白，或移除保留对白要求并复听。')
                    notes.append(s['id']+' 原声与画面一起裁短，无法单独保留被裁掉的原声。')
            else:s['length_ms']=db.integer(total,100,3600000,'计划镜长')
        else:
            v=next((x for x in s['variants'] if x['id']==a['version']),None)
            if not v:raise db.UserError(s['id']+' 没有 '+a['version']+' 候选，未修改任何镜头。')
            if v==old:continue
            if old and old.get('audio') and not s.get('voice') and not s['mute']:
                if keep:raise db.UserError(s['id']+' 对白可能已混入原声。请先导入独立对白，或移除保留对白要求并复听。')
                notes.append(s['id']+' 的原声将随候选切换。')
            s['history']=(s['history']+[[s['selected'],s['approved']]])[-20:]
            db.set_variant(s,v)
        dur=studio.length(s)
        if s['voice'] and s['voice_offset_ms']+(s.get('voice_end_ms') or s['voice']['duration_ms'])-s.get('voice_trim_ms',0)>dur:
            if keep:raise db.UserError(s['id']+' 的独立对白会被截断，请减少裁切秒数。')
            notes.append(s['id']+' 独立对白超出镜尾，应用前请复听。')
        if s['caption'] and (s['caption_start_ms']>=dur or s['caption_end_ms']>dur):notes.append(s['id']+' 字幕超出新镜尾，请核对。')
        if s.get('lines'):notes.append(s['id']+' 源片字幕与候选关联，请核对换片或裁切后的字幕。')
        if old or db.active_variant(s):video=True
        changes.append(dict(id=s['id'],before='%s · %.3f 秒'%((old or {}).get('id','计划'),before/1000),after='%s · %.3f 秒'%(s['selected'] or '计划',dur/1000)))
    if fade is not None:
        if not q.get('music'):raise db.UserError('尚未导入独立配乐。请先添加配乐，或删去淡出要求。')
        db.integer(fade,1,60000,'淡出毫秒')
        if not q.get('mix'):
            cutting.mix(q,dict(fields={'enabled':True}))
            notes.append('将启用分层混音，音乐按选段播放一次。请检查结尾是否仍有音乐。')
        mix=q['mix']['music']
        if mix['mute'] or not mix['volume']:raise db.UserError('配乐已静音。')
        changes.append(dict(id='配乐',before='淡出 %.2f 秒'%(mix['fade_out']/1000),after='淡出 %.2f 秒'%(fade/1000)))
        mix['fade_out']=fade;video=True
    if not changes:raise db.UserError('没有可修改的镜头，请核对原文、候选、锁定与已复核状态。')
    before=sum(map(studio.length,p['shots']));after=sum(map(studio.length,q['shots']))
    if keep:notes.append('保留独立对白、音频偏移和字幕字段。混合原声无法拆分，仍需实际复听。')
    if before!=after:notes.append('后续切点随片长变化，背景轨起点不变。')
    ready=video and all(db.active_variant(s) for s in p['shots']+q['shots'])
    if video and not ready:notes.append('有镜头尚未选片，可核对差异，完整选片后才能生成对比视频。')
    result=dict(changes=changes,notes=notes,before=before,after=after,video=ready)
    result['signature']=db.digest([p['id'],p['rev'],ops,result])
    return result,q

def approved(p,c):
    result,q=plan(p,c)
    if result['signature']!=c.get('signature'):raise db.Conflict('请重新预览方案后再操作。')
    return result,q

def operate(pid,c):
    import syncview
    with db.LOCK:
        p=db.get(pid);studio.check_rev(p,c)
        if c.get('op')=='preview':return plan(p,c)[0]
        if c.get('op')!='apply':raise db.UserError('方案操作无效。')
        result,q=approved(p,c)
        studio.record(q,dict(op='应用导演方案',fields={a['id']:1 for a in result['changes']}))
        db.save(q)
        return syncview.response(pid)
