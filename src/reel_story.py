"""Rule simulator. The API route uses the same schemas, tools, checks and receipts."""
import re,math
import studio,project_store as db
from agcontext import short,dump

def number(q):
    x=re.search(r'(?:第\s*([零一二三四五六七八九十两\d]+)\s*镜|\bS0*(\d+))',q,re.I)
    if not x:return ''
    n=x[1] or x[2]
    if not n.isdigit():
        n=n.replace('两','二')
        trans=lambda z:'零一二三四五六七八九'.find(z)
        if '十' in n:
            a,b=n.split('十',1)
            n=(trans(a) if a else 1)*10+(trans(b) if b else 0)
        else:n=trans(n)
    return 'S%02d'%int(n)
def scene(t):
    p=t['cut'];r=t['r']
    cast=[a['name'] for a in p['catalog'] if a['kind']=='人物']
    places=[a['name'] for a in p['catalog'] if a['kind']=='场景']
    return (cast or [short(p.get('cast') or '女儿',12)])[0],(places or ['老宅' if '老宅' in r['question']+p['brief'] else '旧居'])[0]
def options(t):
    p=t['cut'];hero,place=scene(t)
    count=sum(bool(s['selected']) for s in p['shots'])
    reusable='、'.join([a['name'] for a in p['catalog'][:10]]) or '没有已登记的角色卡或场景图'
    return [dict(title='门外的来客',opening=f'0–3 秒，{place}门外的影子先敲了三下，门内的手才抬起。',mood='从陌生威胁转为自我怀疑',
        beats=f'{hero}查监控，湿脚印由屋内向外延伸，门镜中出现自己的后背。',ending='门外的她其实是一天前来阻止自己的录像。',reuse=reusable+f'。可选片 {count} 镜。',cost='本地预演无模型费用。新增监控和背影画面需另估价。'),
        dict(title='迟到一秒的钥匙',opening=f'0–3 秒，{place}门锁响了两次，画面里钥匙仍悬在手里。',mood='由压抑的静听转为母女相认，再以时间错位反转',
        beats=f'母亲侧耳，{hero}停在院中。钟面停摆，红绳上的钥匙转动，门内传出她刚要说的话。',ending='母亲在门内把钥匙递向十年前。门外是未来的女儿，每年只能用这一秒回家。',reuse=reusable+f'。优先沿用 {count} 个选片和室内灯光。',cost='本地预演无模型费用。可用声效代替新场景，正式配音、视频成本待核。')]
def model_scene(t):
    h,l=scene(t);chosen=t['work'].get('selected',2)
    if chosen==2:
        rows=[('mother','第一声','母亲在门内侧耳，听见钥匙轻碰','这声音……','钥匙轻响，母亲先听见','母亲'),
        ('rain','空院',h+'撑伞停在'+l+'外','妈，我还没开门。','雨声','女儿'),
        ('key','红绳','红绳系着钥匙，齿端悬空','那是谁在开锁？','金属余响','母亲'),
        ('clock','一秒','钟停在差一秒的位置','每年今晚，它都停一秒。','摆钟忽停','母亲'),
        ('door','门缝','母亲避开门缝的暖光','别动，听我说。','门栓声','母亲'),
        ('walk','脚步',h+'将伞压低向前半步','你怎么知道我要回来？','踩水声','女儿'),
        ('close','第二声','钥匙向门锁靠近，在触碰前停住','因为你每次都这么问。','钥匙第二次响起','母亲'),
        ('woman','重复',h+'转向屋里的光','我明明，还没有说。','雨声减弱','女儿'),
        ('letter','旧信','一封十年前的信被推过门缝','信上是明天的日期。','纸声','女儿'),
        ('memory','倒走','秒针拨回最初的位置','你长大了。','钟声','母亲'),
        ('reveal','隔年','门里仍是十年前的母亲','我只有这一秒。','音乐收束','女儿'),
        ('back','回家','伞下的人停在院子中央，院门灯亮','妈，我回家了。','最后一声钥匙落下','女儿')]
    else:
        rows=[('house','敲门','门外传来三声轻响','谁在外面？','叩门','女儿'),('woman','疑影',h+'走向门口','我明明一个人住。','雨声','女儿'),
              ('door','门镜',l+'门镜中出现熟悉的伞','这是我的伞。','衣料声','女儿'),('walk','脚印','脚印朝门外延伸','怎么全是往外走的？','脚步','女儿'),
              ('clock','记录','时钟停在昨天','日期不对。','滴答','女儿'),('rain','监控','门口的女人回头','别进来。','风声','门外'),
              ('key','证物','手中钥匙缓慢转动','她也有钥匙。','金属声','女儿'),('mother','提醒','母亲指向墙角','看清楚时间。','轻叩','母亲'),
              ('memory','回看','录像日期露出','昨天的我？','钟声','女儿'),('close','选择','手离开门栓','她在等我。','停顿','女儿'),
              ('reveal','录像','昨天的她挡在门前','我是来阻止你的。','雨声','门外'),('back','第三声','门外再次传来三下敲门声','这回，轮到我了。','敲门','女儿')]
    return rows
def mock(t):
    import time
    time.sleep(.10)
    r=t['r'];s=t['s'];v=r['opt'];p=t['cut'];w=t['work'];g=r['question']
    events=t['logs'];calls=[];answer=''
    seen=lambda k:any(e['tool']==k for e in events)
    def do(name,**args):calls.append(dict(name=name,args=args))
    def wrote(k):return any(e['tool']==k and e['result']['ok'] for e in events)
    explain=r['readOnly'] and 'B' in g.upper()
    if events and not events[-1]['result']['ok']:
        answer='有一步需要处理。'+events[-1]['result']['error']+' 已保留前面可用的结果。'
    elif not seen('read_production'):
        do('plan_steps',steps=['核对项目、镜头和当前版本','在许可范围内选择已有素材与工具','检查结果，列出未解决的问题'])
        do('read_production')
    elif r.get('conflict'):answer='目标待确认。'+r['conflict']
    elif r['readOnly'] and not explain and re.search('思路|方案|创意|两版',g) and not seen('pitch_options'):
        do('pitch_options',options=options(t))
    elif seen('pitch_options'):
        answer='\n\n'.join('方案'+str(i+1)+' · '+x['title']+'\n'+x['opening']+'\n'+x['mood']+'。'+x['beats']+'\n'+x['ending']+'\n复用 · '+x['reuse']+'\n成本 · '+x['cost'] for i,x in enumerate(w['ideas']))
    elif r['readOnly']:
        if w.get('ab') and explain:answer=justify(w['ab'])
        else:
            inv=events[-1]['result']['result']
            answer='本机盘点 · '+short(dump(inv),740)+'。仅讨论，未执行制作。'
    elif r['action']=='pair':
        if not seen('pace_pair'):do('pace_pair',shot=r['target'],start=r['zone'][0],end=r['zone'][1])
        else:answer=justify(w['ab'])+' 两个版本均未改写原镜。'
    elif r['action']=='choose':
        if not seen('use_picture'):do('use_picture',choice=r['pick'])
        else:answer=justify(w['ab'])+' 已按所选画面重新合片，音轨解码校验一致。请确认采纳。'
    elif r.get('maskTarget'):
        if not seen('shot_cards'):do('shot_cards')
        else:answer='本机模拟不调用改图服务。已保留镜头卡，可在绘图工作室手动处理。'
    elif r['action']=='pass':
        if not seen('shot_cards'):do('shot_cards')
        else:answer='已生成镜头卡，导入选片后可以继续本地剪辑。'
    elif not p['shots'] and not r['allowNew']:answer='本项目还没有分镜。请先允许增加镜头，或导入选片。'
    elif not p['shots'] and not seen('write_story'):
        opts=w.get('ideas') or options(t)
        ix=1 if re.search('第一|第1版|方案一',g) else 2
        w['selected']=ix
        rows=model_scene(t);seconds=w.get('seconds',60)
        weights=[3,5,5,4,6,5,6,5,5,5,5,6]
        items=[dict(style=kind,title=title,action=act,speaker=who,caption=text,sound=sound,camera='固定镜头，'+('细节特写' if kind in ('key','clock','close') else '平视中景'),seconds=round(weights[i]*seconds/60,3),scene='外院' if kind in ('rain','walk','house','back') else '门内') for i,(kind,title,act,text,sound,who) in enumerate(rows)]
        do('write_story',title=opts[ix-1]['title'],script='\n'.join(x['action']+'。'+x['speaker']+'：'+x['caption'] for x in items),ratio=w.get('ratio','9:16'),shots=items)
    elif r.get('hybrid') and not seen('shoot_routes'):do('shoot_routes',choices=[])
    elif not r.get('hybrid') and not seen('reuse_media'):do('reuse_media')
    elif not r.get('hybrid') and any(not x['selected'] for x in p['shots']) and not seen('illustrate_gaps') and not r['noGenerate'] and r['permit']['illustrate']:do('illustrate_gaps')
    elif any(not x['selected'] for x in p['shots']):
        if not seen('shot_cards'):do('shot_cards')
        else:answer='已保留可用素材和当前分镜。仍有缺片，请下载镜头卡或导入素材。'
    elif any(x['id'] not in r['ids'] and x['id'] not in t['generated'] for x in p['shots']):answer='已核对选择范围。整片制作需勾选全部镜头，或先将这一集另存为独立项目。'
    elif not seen('mix_tracks') and not r.get('onlyShot') and not r['noGenerate'] and not p.get('music') and not re.search('不要配乐|不加配乐|不用配乐',g+''.join(r['notes'])):do('mix_tracks',music=58,duck=True,score=True)
    elif not seen('render_cut'):do('render_cut',tier='2k' if re.search('2[kK]',g) else 'master' if re.search('最终|正式成片|1080',g) else 'preview')
    elif not seen('review_cut'):do('review_cut')
    elif w.get('film') and any(x['problem']=='字幕错位' for x in w['film']['qc']['issues']) and r['permit']['repairs'] and not seen('repair_cut'):do('repair_cut')
    elif w.get('film'):
        f=w['film'];audit=f['qc']
        answer='已得到可播放候选 · '+str(audit['video']['duration_ms']/1000)+' 秒，'+str(audit['frames'])+' 帧，'+str(audit['subtitleCount'])+' 条字幕。'+('已复测字幕修复。' if f.get('repair') else '')+('本机 Mock 仅供复核构图与时长。' if w.get('drawn') else '沿用可用选片。')+' 请复看表演和衔接。'
    else:answer='请检查已完成的工具步骤。'
    if v['format']=='json':answer=dump(dict(calls=calls,answer=answer));calls=[]
    return dict(choices=[dict(finish_reason='tool_calls' if calls else 'stop',message=dict(content=answer,tool_calls=[dict(id=f"mock{r['round']}_{i}",type='function',function=dict(name=x['name'],arguments=dump(x['args']))) for i,x in enumerate(calls)]))])
def justify(ab):
    from reel_media import stamp
    a,b=ab['choices']['A'],ab['choices']['B']
    return f"{ab['shot']} · {stamp(ab['start'])}–{stamp(ab['end'])}。推荐 B 作为较克制的方案。相同区间内，A 的动作中点最多提前约 {a['offset']} 毫秒，B 约 {b['offset']} 毫秒，B 的节奏变化更小。实测 B 改变 {b['changed']} 帧，区间外 {b['unchanged']} 帧的解码校验及原声音轨一致。表演自然度请同位试听确认。"
