"""One-task media permissions. No model can provide a URL, credential or local path."""
import json,base64,io,re,math
from urllib.parse import urlsplit
from pathlib import Path
from uuid import uuid4
import wire,services,provider,artdesk,media,studio,reel_media as rm,project_store as db
from agcontext import need,short,text,integer,dump
from project_store import UserError
KINDS={'image':('图像',('Images API',)),'video':('视频',('Seedance','JSON 任务')),'tts':('配音',('语音合成',)),
       'asr':('对白转写',('音频转写',)),'vision':('多模态审片',('媒体证据 JSON',*wire.PROTOCOLS)),
       'motion':('视频理解',('媒体证据 JSON',)),'audio':('音频理解',('媒体证据 JSON',))}
def authorize(t,u):
    r=t['r'];allow=r['permit'];profiles=u.get('services',[])
    need(isinstance(profiles,list) and len(profiles)<=7,'请核对服务授权。')
    t['profiles']={}
    if not profiles:return
    need(not r['mock'],'本机模拟禁止向外发出媒体请求。')
    for x in profiles:
        k=x['kind'];need(k in KINDS and k not in t['profiles'],'重复或不支持的服务。')
        cfg=wire.choose(services.get(x['id']),x['model'])
        need(cfg['group']==KINDS[k][0] and cfg['protocol'] in KINDS[k][1] and cfg['base'] and cfg['create'],'服务类别或协议不符。')
        price=integer(x.get('price'),1,100000000,'每次封顶估价（分）')
        cap=integer(x.get('count'),1,80,'服务调用数')
        need(allow['limit']>0 and allow['budget']>=price,'服务总次数或金额不足。')
        voice=text(x.get('voice','alloy'),100)
        t['profiles'][k]=cfg
        allow['services'].append(dict(kind=k,id=cfg['id'],name=cfg['name'],model=cfg['model'],protocol=cfg['protocol'],
                         dest=provider.endpoint(cfg,'create'),price=price,count=cap,voice=voice))
def ledger(pid):return db.file_path(pid,'agent/media-jobs.json')
def visible(pid,key):
    return [{k:v for k,v in x.items() if k in ('shot','kind','provider','model','remote','status','run','id','estimated','billed','rev')} for x in db.read_json(ledger(pid),[]) if x.get('session')==key and x['pid']==pid][-60:]
def clean(s,n=700):
    value=text(s,n)
    need(not re.search(r'https?://|authorization|bearer\s|(?:sk-|token=|signature=)|<think>|reasoning_content',value,re.I),'回包含敏感字段，未采用。')
    return value
def fetch_clip(p,s,kind,f):
    v=db.active_variant(s);need(v,'分析需要已选视频。')
    begin=s['start_ms'];duration=s['end_ms']-begin
    need(0<duration<=60000,'一次允许分析最多 60 秒的选中片段。')
    src=rm.path(p,v['asset'])
    if kind in ('audio','asr') and s['voice']:
        src=rm.path(p,s['voice']['asset']);begin=s.get('voice_trim_ms',0)
        duration=min(duration,(s.get('voice_end_ms') or s['voice']['duration_ms'])-begin)
    if kind in ('audio','asr'):
        need(media.probe(src)['audio'],'片段没有音轨，请绑定对白。')
        args=['-vn','-ar','16000','-ac','1','-c:a','pcm_s16le']
    else:args=['-an','-vf','scale=360:-2','-c:v','libx264','-threads','2','-crf','24']
    media.run([media.FFMPEG,'-v','error','-y','-ss',begin/1000,'-i',src,'-t',duration/1000,*args,f])
    need(f.stat().st_size<=24*1024**2,'片段超过 24 MB，请缩短选区。')
    return f.read_bytes()
def audio_form(cfg,data):
    b='VG'+uuid4().hex
    return (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{cfg["model"]}\r\n--{b}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()+data+f'\r\n--{b}--\r\n'.encode(),'multipart/form-data; boundary='+b)
def call(t,k,cfg,a,conf,rec,rows):
    p=t['cut'];s=db.shot_for(p,a['shot']);pid=p['id'];key=rec['id']
    def save(**v):
        rec.update(v);db.write_json(ledger(pid),rows)
    def submit(payload,mime='',binary=False):
        with provider.request(cfg,'create',data=payload,idempotency=key,mime=mime,timeout=t['r']['opt']['timeout']) as response:
            if not binary:return provider.json_response(response)
            data=response.read(32*1024**2+1);need(len(data)<=32*1024**2,'音频回包过大。');return data
    folder=rm.root(t);target=a.get('target','first');prompt=a.get('prompt','')
    if k=='video':
        if not rec.get('remote'):
            shot=dict(s,prompt=prompt or s['video_prompt'])
            remote=provider.submit(p,shot,cfg,studio.length(s)/1000,key)
            need(re.fullmatch(r'[A-Za-z0-9_.:-]{1,160}',remote),'未收到安全任务编号，请查服务端。')
            save(remote=remote,status='waiting')
        remote=rec['remote'];rm.check(t)
        reply=provider.json_response(provider.request(cfg,'status',remote,timeout=t['r']['opt']['timeout']))
        returned=provider.lookup(reply,cfg['id_key'])
        need(returned is None or str(returned)==remote,'远端任务号不匹配，忽略乱序回包。')
        state=str(provider.lookup(reply,cfg['status_key']) or 'waiting').lower()
        if state in provider.FAILED:save(status='failed');raise UserError('远端已失败，请检查服务回执。')
        if state not in provider.READY:return dict(status='waiting',remote=remote,next='用 poll_media 查询同一任务')
        url=provider.lookup(reply,cfg['url_key'])
        if url:need(urlsplit(url).netloc==urlsplit(cfg['base']).netloc and urlsplit(url).scheme==urlsplit(cfg['base']).scheme,'下载域名与授权地址不同，请从服务商下载后手动导入。')
        f=folder/(key+'.mp4')
        with provider.download_response(cfg,remote,url) as source,f.open('wb') as out:
            limit=512*1024**2
            while chunk:=source.read(1024**2):
                limit-=len(chunk);need(limit>=0,'下载超过 512 MB。');out.write(chunk)
        rm.check(t)
        item=rm.bind(p,s,f,'视频候选',key,not s['selected'])
        return dict(remote=remote,variant=item['id'],duration=item['duration_ms'],hash=item['sha256'][:16])
    if k=='image':
        from PIL import Image,ImageDraw
        need(target in ('first','last'),'请选择首帧或尾帧。')
        refs=[];base=s.get(target);mask=None;wiremask=None
        if base:refs.append(artdesk.pixels(rm.path(p,base['asset']).read_bytes()))
        for ref in s['refs']:
            card=studio.resolve(p,ref)
            if card and card.get('image') and len(refs)<4:refs.append(artdesk.pixels(rm.path(p,card['image']).read_bytes()))
        route=cfg['create']
        if refs:
            need(route.endswith('/generations'),'参考图编辑需支持同服务的 images/edits。')
            route=route.rsplit('/',1)[0]+'/edits'
        box=t['r']['rect']
        if box:
            need(base,'局部改图需要本镜已绑定首帧或尾帧。')
            w,h=refs[0].size;mask=Image.new('L',(w,h))
            ImageDraw.Draw(mask).rectangle([round(x*n) for x,n in zip(box,(w,h,w,h))],fill=255)
            need(mask.getextrema()==(0,255),'请保留蒙版外区域。')
            from PIL import ImageOps
            alpha=Image.new('RGBA',(w,h),'white');alpha.putalpha(ImageOps.invert(mask));wiremask=artdesk.png(alpha)
        item=dict(route='api',local=False,cfg=cfg,path=route,prompt=prompt or s['image_prompt'],size='auto')
        layer,tokens=artdesk.call(item,refs,wiremask,key)
        f=folder/(key+'.png');f.write_bytes(artdesk.merge(refs[0],mask,layer) if mask else artdesk.png(layer))
        image=rm.asset(p,f,'导演候选.png')
        card=studio.asset(p,'参考图',s['id']+' · '+target,image=image['asset'],sha256=image['sha256'])
        s[target]=image
        return dict(card=card['id'],bound=target,hash=image['sha256'][:16],mask=bool(mask),usage=tokens)
    if k=='tts':
        need(s.get('caption'),'请先填写对白字幕。')
        f=folder/(key+'.wav');f.write_bytes(submit(dict(model=cfg['model'],input=s['caption'],voice=conf['voice'],response_format='wav'),binary=True))
        au=rm.asset(p,f,'对白.wav');need(au['audio'] and au['duration_ms']>0,'未取得配音音频。')
        s.update(voice=au,voice_offset_ms=0,voice_trim_ms=0,voice_end_ms=0,caption_start_ms=0,caption_end_ms=min(studio.length(s),au['duration_ms']+250))
        if not s['selected']:s['length_ms']=max(s['length_ms'],au['duration_ms']+420)
        return dict(duration=au['duration_ms'],shotDuration=studio.length(s),overrun=au['duration_ms']>studio.length(s))
    if k=='vision':
        import agwire
        v=s.get('first') or s.get('last')
        if s['selected']:
            src=rm.path(p,db.active_variant(s)['asset'])
            f=folder/(key+'.jpg')
            position=s['start_ms']+t['r'].get('viewTime',{}).get(s['id'],studio.length(s)//2)
            media.run([media.FFMPEG,'-v','error','-ss',position/1000,'-i',src,'-frames:v','1','-vf','scale=480:-2:out_range=full,format=yuvj420p',f])
        else:need(v,'请先选择视频或绑定首尾图。');f=rm.path(p,v['asset'])
        need(f.stat().st_size<=8388608,'图片超过 8 MB。')
        data=artdesk.png(artdesk.pixels(f.read_bytes()));typ='image/png'
    else:
        ext='.mp4' if k=='motion' else '.wav';typ='video/mp4' if k=='motion' else 'audio/wav'
        data=fetch_clip(p,s,k,folder/(key+ext))
    if k=='asr':
        result=submit(*audio_form(cfg,data))
        s['caption']=clean(result['text'],300);s['caption_start_ms']=s['voice_offset_ms'] if s['voice'] else 0
        s['caption_end_ms']=studio.length(s)
        return dict(transcript=s['caption'],timing='按镜头对齐，需复核口型')
    uri='data:'+typ+';base64,'+base64.b64encode(data).decode()
    question=prompt or '检查当前素材，描述可观测问题、影响、置信度和建议，不推测未提供内容。'
    if cfg['protocol'] in wire.PROTOCOLS and k=='vision':
        chat=cfg['protocol']==wire.CHAT
        parts=[dict(type='text' if chat else 'input_text',text=question),dict(type='image_url',image_url={'url':uri}) if chat else dict(type='input_image',image_url=uri)]
        reply=submit(dict(model=cfg['model'],**({'messages':[dict(role='user',content=parts)]} if chat else {'input':[dict(role='user',content=parts)],'store':False})))
        issue=clean(wire.output(reply,cfg['protocol']))
    else:
        reply=submit(dict(model=cfg['model'],kind=k,prompt=question,media=uri))
        issue=clean(reply['text'])
    evidence=dict(shot=s['id'],version=s.get('selected'),source='模型判断 · '+cfg['name'],start=s['start_ms'],end=s['end_ms'],confidence='待核对',severity='待核对',problem=issue,fix='人工复看',coverage={'motion':'连续选片，无音频','audio':'选片或对白音轨','vision':'单幅静帧'}[k])
    if k=='vision' and s.get('selected'):evidence.update(start=position,end=position+1)
    t['work'].setdefault('opinions',[]).append(evidence)
    return evidence

def perform(t,a):
    import agent,reel
    r=t['r'];p=t['cut'];scope=r['permit']
    k=a.get('kind','video');sid=a['shot'];s=db.shot_for(p,sid)
    need(k in t.get('profiles',{}) and reel.allowed(t,s),'服务或镜头没有授权。')
    if r.get('maskTarget'):need(k=='image' and sid==r['maskTarget'],'只允许在圈选镜头内处理图片。')
    if k in ('image','video','tts','asr'):
        reel.editable(t,s);need(not studio.protected(s),'镜头已锁定或通过。')
    need(not r['noGenerate'] or k not in ('image','video','tts'),'本次禁止重新生成。')
    cfg=t['profiles'][k];conf=next(x for x in scope['services'] if x['kind']==k)
    need(wire.unchanged(cfg,services.get(cfg['id'])),'服务已变化，请重新确认。')
    rows=db.read_json(ledger(p['id']),[])
    match=lambda x:x['pid']==p['id'] and x['shot']==sid and x['provider']==cfg['id'] and x['model']==cfg['model'] and x['kind']==k
    fingerprint=db.digest([sid,s.get('selected'),s.get('caption'),s.get('action'),a,cfg['model'],cfg['base'],r.get('rect')])
    key=r['ops'][-1]['id']
    if k=='video':
        need(provider.configured(cfg),'请核对视频创建与查询路径。')
        if cfg['protocol']=='Seedance':need(studio.length(s)%1000==0,'Seedance 需要整数秒镜长。')
    provider.verify_key(cfg)
    if k=='tts':need(s.get('caption'),'请先填写对白字幕。')
    if k=='image' and r.get('rect'):need(s.get(a['target']),'圈选改图需要先绑定首帧或尾帧。')
    if k in ('asr','motion','audio'):need(s.get('selected'),'请先选择视频。')
    if k=='vision':need(s.get('selected') or s.get('first') or s.get('last'),'请先绑定图片或视频。')
    if 'remote' in a:
        rec=next((x for x in rows if match(x) and x.get('session')==r['session'] and x.get('remote')==a['remote'] and x['status']=='waiting'),None)
        need(rec and rec['base']==db.digest(cfg['base']) and rec['rev']==p['rev'],'待查编号、服务地址或项目版本不匹配。')
    else:
        prior=next((x for x in reversed(rows) if match(x) and (x['status'] in ('waiting','unknown') or x['hash']==fingerprint and x['status']=='done' and x['rev']==p['rev'])),None)
        need(not prior,'此镜已有相同结果或在途请求，请核对媒体回执和已有任务，禁止重复提交。')
        need(scope['used']<scope['limit'] and scope['reserved']+conf['price']<=scope['budget'] and sum(1 for x in rows if x['run']==r['id'] and x['kind']==k)<conf['count'],'媒体次数或预算不足，未发出请求。')
        scope['used']+=1;scope['reserved']+=conf['price']
        rec=dict(id=key,session=r['session'],run=r['id'],pid=p['id'],rev=p['rev'],shot=sid,base=db.digest(cfg['base']),provider=cfg['id'],model=cfg['model'],kind=k,status='unknown',hash=fingerprint,estimated=conf['price'],billed=None)
        rows.append(rec);db.write_json(ledger(p['id']),rows)
    r['ops'][-1].update(receipt=rec['id'],state='unknown')
    agent.write(t);agent.gate(t)
    try:
        result=call(t,k,cfg,a,conf,rec,rows)
        if result.get('status')!='waiting':rec.update(status='done',result=result)
        return dict(receipt=rec['id'],estimated=rec['estimated'],billed=None,**result)
    except agent.Stop:raise
    except Exception as e:
        if isinstance(e,UserError) and 'HTTP 429' in str(e):rec['status']='failed'
        r['ops'][-1].update(state=rec['status'],result='未匹配任务或回包未通过校验。按原编号核对，未重发。')
        raise UserError('媒体操作未完成。请核对回执和已有任务，不会盲目重发。') from None
    finally:db.write_json(ledger(p['id']),rows)

def reconcile(pid,key,c):
    rows=db.read_json(ledger(pid),[])
    rec=next((x for x in rows if x.get('session')==key and x.get('pid')==pid and x['id']==c.get('receipt')),None)
    need(rec and c.get('confirm') is True,'请先核对本会话媒体回执。')
    if c.get('action')=='failed':
        need(rec['status'] in ('waiting','unknown'),'只能核对尚未确定结果的任务。')
        rec.update(status='failed',manual='用户核实未成功')
    elif c.get('action')=='remote':
        remote=text(c.get('remote',''),160)
        need(rec['kind']=='video' and rec['status']=='unknown' and not rec.get('remote') and re.fullmatch(r'[A-Za-z0-9_.:-]{1,160}',remote),'需核对未知任务及其视频编号。')
        need(not any(x.get('remote')==remote and x['provider']==rec['provider'] for x in rows),'这个任务编号已经记录。')
        rec.update(status='waiting',remote=remote,manual='用户补录编号')
    else:need(c.get('action')=='bill','核对选项无效。')
    if c.get('bill') not in (None,''):rec.update(billed=integer(int(c['bill']),0,100000000,'账单分'))
    rec['checked']=db.timestamp()
    db.write_json(ledger(pid),rows)
