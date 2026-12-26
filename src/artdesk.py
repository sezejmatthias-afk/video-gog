"""Video Gog drawing workspace. Explicit drafts, one-use approval and lossless protected regions."""
import base64, hashlib, io, json, threading, time
from uuid import uuid4
from project_store import UserError, text, integer
import project_store as db
import studio, crew, services, provider, wire

MODES={'create':'文生图','edit':'对话改图','inpaint':'局部重绘','outpaint':'扩图'}
TICKETS={}
ACTIVE={}
PREVIEWS=threading.BoundedSemaphore(2)
LIMIT=16_777_216
BOUND=8192

def need(ok,reason):
    if not ok:raise UserError(reason)

def tag(a):return a['id']+'@'+str(a['version'])

def asset(p,key):
    need(isinstance(key,str) and 0<len(key)<=128,'图片编号无效，请重新选择。')
    a=next((a for a in p['catalog'] if tag(a)==key and a.get('image')),None)
    need(a and a['image'].startswith('assets/'),'图片未入库或版本已变化。请重新选择。')
    return a

def picture_bytes(p,ref):
    path=db.file_path(p['id'],ref['image'])
    need(path.is_file() and path.suffix.lower() in db.IMAGE and path.stat().st_size<=32*1024**2,'图片缺失或超过 32 MB。请换一张 PNG、JPG 或 WebP。')
    raw=path.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==ref['sha'],'原图有变化，请重新选择并核对。')
    return raw

def pixels(raw):
    from PIL import Image,ImageOps
    try:
        with Image.open(io.BytesIO(raw)) as im:
            need(im.format in ('PNG','JPEG','WEBP') and not getattr(im,'is_animated',False),'仅支持单帧 PNG、JPG 或 WebP。')
            check_size(*im.size)
            return ImageOps.exif_transpose(im).convert('RGBA')
    except UserError:raise
    except Exception as exc:raise UserError('无法读取图片。请检查图片内容和尺寸。') from exc

def check_size(w,h):
    need(0<w<=BOUND and 0<h<=BOUND and w*h<=LIMIT,'图片每边最长 8192 像素，总像素数最多 16777216。请降低分辨率或缩小扩图范围。')

def png(im):
    out=io.BytesIO()
    im.save(out,format='PNG')
    return out.getvalue()

def source(p,k):
    im=asset(p,k)
    path=db.file_path(p['id'],im['image'])
    need(path.is_file() and path.stat().st_size<=32*1024**2,'图片缺失或大于 32 MB，请重选。')
    digest=db.file_digest(path)
    need(not im.get('sha256') or im['sha256']==digest,'来源文件的校验值不一致。请重新导入。')
    return dict(key=k,name=im['name'],image=im['image'],sha=digest,simulated=bool(im.get('simulated') or im.get('art',{}).get('paint',{}).get('route')=='simulate'))

def profile(p,c):
    cards=p.setdefault('paint_cards',[])
    name=text(c.get('name',''),60)
    need(name,'请给角色卡起名。')
    labels=c.get('images',[])
    need(isinstance(labels,list) and 1<=len(labels)<=3 and all(isinstance(k,str) for k in labels) and len(set(labels))==len(labels),'请选择 1 至 3 张不同的定妆图。')
    for k in labels:source(p,k)
    card=dict(id='pc-'+uuid4().hex[:12],name=name,images=labels,detail=text(c.get('detail',''),1000))
    cards.append(card)

def history(p,key):
    rows=[];seen=set()
    while key and key not in seen and len(rows)<4:
        seen.add(key)
        obj=next((a for a in p['catalog'] if tag(a)==key),{})
        r=obj.get('art',{}).get('paint',{})
        if not r or r.get('local'):break
        if r.get('instruction'):rows.append(r['instruction'][:800])
        key=r.get('parent')
    return rows[::-1]

def mask_image(item,original):
    """White values are writable internally. Wire alpha is the inverse."""
    from PIL import Image,ImageOps
    w,h=original.size
    if item['mode']=='outpaint':
        l,t,r,b=item['pad']
        check_size(w+l+r,h+t+b)
        whole=Image.new('RGBA',(w+l+r,h+t+b))
        whole.paste(original,(l,t))
        mask=Image.new('L',whole.size,255)
        mask.paste(0,(l,t,l+w,t+h))
    else:
        whole=original
        try:
            with Image.open(io.BytesIO(item['selection'])) as src:
                need(src.format=='PNG' and src.size==whole.size and src.mode=='RGBA','蒙版与原图尺寸不符，请重新涂抹。')
                mask=src.getchannel('A').point(lambda x:255 if x>=128 else 0)
        except UserError:raise
        except Exception as e:raise UserError('无法读取蒙版。请重新涂抹。') from e
    need(mask.getbbox(),'请在画面上涂抹需要修改的区域。')
    need(mask.getextrema()[0]==0,'当前会覆盖整幅图，请保留部分区域或改用对话改图。')
    if item['local']:return whole,mask,None
    wire_mask=Image.new('RGBA',mask.size,'white')
    wire_mask.putalpha(ImageOps.invert(mask))
    return whole,mask,png(wire_mask)

def make_plan(p,c):
    mode=c.get('mode')
    need(isinstance(mode,str) and mode in MODES,'请选择绘图方式。')
    shot=c.get('shot','')
    if shot:db.shot_for(p,shot)
    # Only an explicit API route may reach a service. Older local-only clients are safe.
    route=c.get('route','fill' if c.get('local') is True else '')
    need(route in ('simulate','fill','api'),'请刷新工作台，重新选择绘图方式。')
    local=route!='api'
    fill=route=='fill'
    need('local' not in c or c['local'] is local,'绘图方式有冲突，请重新预览。')
    need(not fill or mode in ('inpaint','outpaint'),'本地合成仅适用于局部重绘和扩图。')
    cfg=None
    if not local:
        need(isinstance(c.get('provider'),str) and c['provider'] and isinstance(c.get('model'),str) and c['model'].strip(),'请先选定图像服务和模型。')
        cfg=wire.choose(services.get(c['provider']),c['model'])
        need(cfg['group']=='图像' and cfg['protocol']=='Images API','请在设置中配置 Images API。')
        provider.verify_key(cfg)
    instruction=text(c.get('instruction',''),5000)
    need(instruction or fill or (route=='simulate' and mode=='outpaint'),'写下本轮要画什么或改什么。')
    parent='' if mode=='create' else c.get('parent','')
    need(parent or mode=='create','请先选择一张底图。')
    need(isinstance(parent,str),'请重新选择底图。')
    extra=[] if fill else c.get('refs',[])
    need(isinstance(extra,list) and len(extra)<=4 and all(isinstance(k,str) for k in extra),'最多 4 张参考图。')
    card=None
    if c.get('card') and not fill:
        card=next((r for r in p.get('paint_cards',[]) if r['id']==c['card']),None)
        need(card,'请重新选择角色卡。')
    keys=list(dict.fromkeys(([parent] if parent else [])+(card['images'] if card else [])+extra))
    need(len(keys)<=4,'底图、角色卡与参考图合计最多 4 张，请减少参考图。')
    refs=[source(p,k) for k in keys]
    replacement=source(p,c.get('replacement')) if fill else None
    if fill:need(replacement['sha']!=refs[0]['sha'],'请选择一张不同的填充图。')
    size=c.get('size','auto')
    need(size in ('auto','1024x1024','1536x1024','1024x1536'),'请选择已有画幅。')
    if mode in ('inpaint','outpaint') or (route=='simulate' and mode!='create'):size='auto'
    prev=history(p,parent) if c.get('history') is True and not local else []
    parts=[]
    if prev:parts.append('同一画面的前几轮要求（已完成，以本轮为准）\n'+'\n'.join(prev))
    if card:
        positions='、'.join(str(keys.index(k)+1) for k in card['images'])
        parts.append(f"角色 {card['name']} 以第 {positions} 张图为准，保持五官、发型、身形与服饰细节一致。"+card['detail'])
    if parent:parts.append('第 1 张图片为底图，其他图仅作参考。')
    if mode=='inpaint':parts.append('只重绘蒙版允许的区域，衔接周围光色、透视与纹理，保留其余画面。')
    if mode=='outpaint':parts.append('自然延展四周空白区域，遵循原图的光线、焦距与透视。保持原图的位置和比例。')
    if instruction:parts.append(('本轮要求\n' if parts else '')+instruction)
    prompt='\n\n'.join(parts) if not local else ''
    model=cfg['model'] if cfg else ('本地合成' if fill else '本机模拟')
    item=dict(route=route,model=model,ratio=p.get('ratio','16:9'),pid=p['id'],rev=p['rev'],shot=shot,instruction=instruction,mode=mode,refs=refs,
              parent=parent,extra=extra,card=card,history=prev,prompt=prompt,local=local,size=size,
              replacement=replacement,path=crew.endpoint(cfg,refs) if cfg else '',cfg=cfg,pad=[0]*4)
    if mode=='inpaint':
        try:item['selection']=base64.b64decode(c['mask'],validate=True)
        except Exception as e:raise UserError('请重新绘制蒙版。') from e
        need(len(item['selection'])<4_000_000,'蒙版超过 4 MB，请简化笔触。')
    if mode=='outpaint':
        pad=c.get('pad')
        need(isinstance(pad,list) and len(pad)==4,'请设置左上右下四条边。')
        item['pad']=[integer(i,0,4096,'扩展像素') for i in pad]
        need(any(pad),'请设置至少一侧的扩展宽度。')
    geometry=None
    sample_base=None
    for i,ref in enumerate(refs):
        im=pixels(picture_bytes(p,ref))
        if not i and route=='simulate' and parent:sample_base=im
        if not i and mode in ('inpaint','outpaint'):
            whole,mask,alpha=mask_image(item,im)
            need(local or len(alpha)<4_000_000,'蒙版编码过大，请减少笔触。')
            hist=mask.histogram()
            geometry=dict(source=list(im.size),output=list(whole.size),editable=hist[255],protected=hist[0])
            del whole,alpha
        elif not local:need(len(png(im))<32*1024**2,'此参考图转为 PNG 后超过 32 MB，请缩小。')
        del im
    if replacement:pixels(picture_bytes(p,replacement))
    summary=dict(mode=mode,route=route,geometry=geometry,refs=refs,local=local,replacement=replacement,prompt=prompt,
                 model=model,size=size,
                 endpoint=cfg['base'].rstrip('/')+item['path'] if cfg else '',shot=shot)
    if route=='simulate':
        # Preview has no file side effects. Save uses the same deterministic rules after revalidating input.
        from PIL import Image
        import paint_sim
        candidate=paint_sim.draw(item,sample_base)
        if mode=='inpaint':candidate=Image.composite(candidate,sample_base,mask)
        summary['dims']=list(candidate.size)
        candidate.thumbnail((880,480),Image.Resampling.LANCZOS)
        summary['preview']=base64.b64encode(png(candidate)).decode('ascii')
    return item,summary

def call(item,images,alpha,key):
    need(item.get('route')=='api' and not item['local'] and item.get('cfg'),'只允许经核对的图像 API 请求。')
    fields=dict(item['cfg'],create=item['path'])
    data=dict(model=fields['model'],prompt=item['prompt'],n=1,size=item['size'])
    mime=''
    if images:
        boundary='VG'+uuid4().hex
        chunks=[]
        for k,v in data.items():
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        def add(name,filename,raw):
            chunks.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: image/png\r\n\r\n'.encode(),raw,b'\r\n'])
        for i,im in enumerate(images):add('image' if len(images)==1 else 'image[]',f'input{i}.png',png(im))
        if alpha:add('mask','mask.png',alpha)
        chunks.append(f'--{boundary}--\r\n'.encode())
        data=b''.join(chunks);mime='multipart/form-data; boundary='+boundary
    with provider.request(fields,'create',data=data,mime=mime,idempotency=key) as res:
        raw=res.read(46_000_001)
    need(len(raw)<=46_000_000,'图片回包过大。')
    try:
        row=json.loads(raw)
        image=base64.b64decode(row['data'][0]['b64_json'],validate=True)
        tokens={k:v for k,v in (row.get('usage') or {}).items() if k in ('input_tokens','output_tokens','total_tokens') and type(v) is int}
    except Exception as e:raise UserError('图片接口需要 data[0].b64_json 回包，未打开外部下载地址。') from e
    return pixels(image),tokens

def merge(whole,mask,layer):
    from PIL import Image,ImageOps,ImageChops
    aligned=layer if layer.size==whole.size else ImageOps.fit(layer,whole.size,method=Image.Resampling.LANCZOS)
    out=Image.composite(aligned,whole,mask)
    # Verify all channels, including transparent pixels, after a lossless round trip.
    encoded=png(out)
    check=pixels(encoded)
    outside=ImageOps.invert(mask)
    for before,after in zip(whole.split(),check.split()):
        need(not ImageChops.multiply(ImageChops.difference(before,after),outside).getbbox(),'检测到保护区变化，候选未入库。')
    return encoded

def render(item,key):
    p={'id':item['pid']}
    route=item['route']
    tokens={}
    mask=alpha=None
    if route=='simulate':
        import paint_sim
        base=pixels(picture_bytes(p,item['refs'][0])) if item['parent'] else None
        result=paint_sim.draw(item,base)
        images=[base]
    elif route in ('api','fill'):
        images=[pixels(picture_bytes(p,r)) for r in item['refs']]
    else:raise UserError('未识别的绘图方式，操作已停止。')
    if item['mode'] in ('inpaint','outpaint'):
        images[0],mask,alpha=mask_image(item,images[0])
    if route=='fill':result=pixels(picture_bytes(p,item['replacement']))
    elif route=='api':result,tokens=call(item,images,alpha,key)
    data=merge(images[0],mask,result) if mask is not None else png(result)
    need(len(data)<=32*1024**2,'候选大于 32 MB，已停止入库。')
    return data,tokens,list(images[0].size if mask is not None else result.size)

def receipt(pid):return db.file_path(pid,'paint-status.json')

def status(p):
    rows=db.read_json(receipt(p['id']),[])
    for row in rows:
        if row['state']=='running' and row['id'] not in ACTIVE:
            match=next((a for a in p['catalog'] if a.get('art',{}).get('paint',{}).get('receipt')==row['id']),None)
            if match:row.update(state='done',result=tag(match),changed=True,message='已从图库恢复候选，请核对版本。')
            elif row.get('local'):row.update(state='failed',message='上次本机处理已中断，可重新预览。没有外发。')
            else:row.update(state='unknown',message='上次运行中断，请查候选和服务商记录。未重发。')
    return rows

def run(key,item):
    pid=item['pid']
    try:
        data,tokens,dims=render(item,key)
        with db.LOCK:
            p=db.get(pid)
            stale=p['rev']!=item['rev']
            info=dict(route=item['route'],receipt=key,base_rev=item['rev'],changed=stale,mode=item['mode'],parent=item['parent'],
                      instruction=item['instruction'],card=item['card'],refs=item['extra'],history=bool(item['history']),
                      pad=item['pad'],local=item['local'],dims=dims,checked=item['mode'] in ('inpaint','outpaint'),
                      replacement=(item['replacement'] or {}).get('key'),usage=tokens)
            demo=item['route']=='simulate'
            row=dict(item,simulated=demo or (item['route']=='fill' and (item['refs'][0]['simulated'] or item['replacement']['simulated'])),name=(item['shot']+' · ' if item['shot'] else '')+('模拟 · ' if demo else '')+MODES[item['mode']],
                     target=None,paint=info)
            k=crew.attach_art(pid,row,data,item['cfg'] or dict(model=item['model']))
            finish=dict(state='done',result=k+'@1',changed=stale,usage=tokens,
                        message='项目已更新。结果保留为候选，请重新核对。' if stale else ('模拟图已保存，未调用模型。' if demo else '候选已保存，分镜未变。'))
    except Exception as exc:
        reason=str(exc) if isinstance(exc,UserError) else '图片处理未完成。'
        finish=dict(state='failed' if item['local'] else 'unknown',message=reason+('' if item['local'] else ' 未自动重发，请核对用量。'))
    with db.LOCK:
        try:
            rows=db.read_json(receipt(pid),[])
            for r in rows:
                if r['id']==key:r.update(finish)
            db.write_json(receipt(pid),rows)
        finally:ACTIVE.pop(key,None)

def operate(pid,c):
    op=c.get('op')
    if op=='preview':
        with db.LOCK:
            p=db.get(pid);studio.check_rev(p,c)
        need(PREVIEWS.acquire(blocking=False),'当前有其他预览正在处理，请稍后再试。')
        try:item,summary=make_plan(p,c)
        finally:PREVIEWS.release()
        with db.LOCK:
            studio.check_rev(db.get(pid),item)
            now=time.monotonic()
            for k in list(TICKETS):
                if TICKETS[k]['until']<now:del TICKETS[k]
            if len(TICKETS)>=12:del TICKETS[next(iter(TICKETS))]
            token=uuid4().hex
            TICKETS[token]=dict(item,until=now+600)
            return dict(summary,token=token,rev=p['rev'])
    with db.LOCK:
        p=db.get(pid)
        rows=status(p)
        if op=='status':return dict(rows=rows,rev=p['rev'])
        token=c.get('token')
        need(isinstance(token,str) and len(token)==32 and op=='confirm' and c.get('confirm') is True,'请先预览本次请求。')
        prior=next((r for r in rows if r['id']==token),None)
        if prior:
            need(c.get('route',prior.get('route'))==prior.get('route'),'本次确认与原回执不一致。')
            return prior
        item=TICKETS.get(token)
        need(item and item['pid']==pid and time.monotonic()<=item['until'],'预览已过期，请重新预览。')
        need(c.get('route','fill')==item['route'] and ('local' not in c or c['local'] is item['local']),'绘图方式已变化，请重新核对。')
        studio.check_rev(p,item)
        need(not any(r['state']=='running' for r in rows),'本项目仍在绘图，请先等候。')
        need(len(ACTIVE)<3,'已有三项绘图任务，请稍后再试。')
        cfg=item['cfg']
        if cfg:need(wire.unchanged(cfg,services.get(cfg['id'])),'图像服务已改动，请重新预览。')
        for ref in item['refs']+([item['replacement']] if item['replacement'] else []):picture_bytes(p,ref)
        record=dict(id=token,mode=item['mode'],state='running',shot=item['shot'],at=db.timestamp(),
                    model=item['model'],route=item['route'],local=item['local'],rev=item['rev'])
        db.write_json(receipt(pid),[record]+rows[:39])
        del TICKETS[token]
        ACTIVE[token]=pid
        try:
            threading.Thread(target=run,args=(token,item),daemon=True).start()
        except Exception as exc:
            ACTIVE.pop(token,None)
            record.update(state='failed',message='本机任务未能启动，未发出请求。')
            db.write_json(receipt(pid),[record]+rows[:39])
            raise UserError(record['message']) from exc
        return record
