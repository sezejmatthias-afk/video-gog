"""Provider registry. Secrets use Windows DPAPI, outside project directories."""
import ctypes as ct
import base64
import os
import json
import re
from urllib.parse import urlsplit
from uuid import uuid4

import project_store as db
import provider

GROUPS=('文本','图像','视频','配音','音乐','多模态审片','对白转写','视频理解','音频理解')
PATH=db.DATA/'services.json'
MOCK=dict(id='local-mock',name='本地 Mock',protocol='Mock',model='slate-v1',group='视频',models=['slate-v1'],
          state='仅 Mock',caps=['文生视频','图生视频','首尾帧','参考素材'],cost=0)
PRIVATE=db.DATA/'keys'


class Blob(ct.Structure):
    _fields_=[('length',ct.c_ulong),('ptr',ct.c_void_p)]


def protect(data,encrypt):
    if os.name!='nt': raise db.UserError('当前系统请使用密钥环境变量。')
    buf=ct.create_string_buffer(data)
    inp=Blob(len(data),ct.addressof(buf))
    out=Blob()
    fn=ct.windll.crypt32.CryptProtectData if encrypt else ct.windll.crypt32.CryptUnprotectData
    if not fn(ct.byref(inp),None,None,None,None,1,ct.byref(out)):
        raise db.UserError('Windows 当前用户无法访问此凭据。')
    try: return ct.string_at(out.ptr,out.length)
    finally: ct.windll.kernel32.LocalFree(ct.c_void_p(out.ptr))


def secret(cfg):
    handle=cfg.get('credential')
    if handle:
        if not re.fullmatch('[a-f0-9]{32}',handle): raise db.UserError('无效的凭据引用。')
        item=db.read_json(PRIVATE/(handle+'.json'),{})
        if item.get('base')!=cfg.get('base'): raise db.UserError('地址已变，请重新提供密钥。')
        return protect(base64.b64decode(item['blob']),False).decode()
    return os.environ.get(cfg.get('key_env') or '') or ''


def config():
    data=db.read_json(PATH,dict(items=[],defaults={}))
    # Read pre-3.1.1 endpoint defaults without rewriting users' saved configurations.
    import wire
    for item in data['items']:
        if item.get('protocol') in wire.PROTOCOLS and item.get('base'):
            paths=wire.address(item)
            if paths['base']==item['base'].rstrip('/'):
                item['create']=paths['create']
                item['models_path']=paths['models_path']
    legacy=provider.config()
    if provider.configured(legacy):
        data['items'].append({**legacy,'id':'legacy','name':legacy['name'] or '原视频接口',
            'group':'视频','protocol':'JSON 任务','state':'未验证','caps':caps(legacy),'models':[legacy['model']]})
    data['items'].insert(0,MOCK)
    return data


def caps(cfg):
    if cfg.get('protocol')=='Mock': return MOCK['caps'] if cfg['group']=='视频' else []
    if cfg.get('protocol')=='Seedance':return list(MOCK['caps'])
    if cfg.get('group','视频')!='视频' or cfg.get('protocol','JSON 任务')!='JSON 任务': return []
    out=['文生视频']
    if cfg['image_key']:
        out+=['图生视频']
        if cfg['last_key']: out+=['首尾帧']
    if cfg.get('reference_key'): out+=['参考素材']
    return out


def get(pid):
    item=next((v for v in config()['items'] if v['id']==pid),None)
    if not item: raise db.UserError('请先保存服务。')
    return item


def view():
    data=config()
    data['groups']=GROUPS
    data['items']=[dict(a) for a in data['items']]
    for item in data['items']:
        item['has_key']=bool(item.get('credential') or item.get('key_env') and os.getenv(item['key_env']))
        item.pop('credential',None)
    return data



def compose(body,old):
    import wire
    body=wire.address(body)
    group,protocol=body['group'],body['protocol']
    if group not in GROUPS or protocol not in ('Mock','JSON 任务','兼容模型目录','自定义','Images API','Seedance','语音合成','音频转写','媒体证据 JSON',*wire.PROTOCOLS):
        raise db.UserError('请选择服务类别与协议。')
    if protocol in ('语音合成','音频转写','媒体证据 JSON'):
        expect={'语音合成':('配音',),'音频转写':('对白转写',),'媒体证据 JSON':('视频理解','音频理解','多模态审片')}
        if group not in expect[protocol]:raise db.UserError('该媒体协议不适用于当前服务类别。')
        default={'语音合成':'/audio/speech','音频转写':'/audio/transcriptions','媒体证据 JSON':'/analyze'}[protocol]
        body['create']=body.get('create') or ('' if urlsplit(body['base']).path.strip('/') else '/v1')+default
    if protocol=='Images API':
        if group!='图像':raise db.UserError('Images API 仅用于图像。')
        path='' if urlsplit(body['base']).path.strip('/') else '/v1'
        body['create']=body.get('create') or path+'/images/generations'
        if body['base'].endswith('/v1') and body['create'].startswith('/v1/'):body['create']=body['create'][3:]
    if protocol=='Seedance':
        if group!='视频':raise db.UserError('请在视频分组配置。')
        path='' if urlsplit(body['base']).path.strip('/') else '/api/v3'
        endpoint=body.get('create') or path+'/contents/generations/tasks'
        body.update(create=endpoint,status=endpoint+'/{id}',id_key='id',status_key='status',url_key='content.video_url',extra='{}',key_env=body.get('key_env',''))
    cfg=provider.store_config(body,persist=False)
    if protocol!='Mock' and not cfg['base']:raise db.UserError('请先填写 API 地址。')
    if old and old.get('group')!=group:raise db.UserError('服务类别已变，请重新选择。')
    cfg.update(group=group,protocol=protocol,models=[],state='未配置')
    for k in ('models_path','reference_key'):
        cfg[k]=db.text(body.get(k,''),180)
    if cfg['models_path'] and (not re.fullmatch(r'/(?!/)[a-zA-Z0-9._/-]+',cfg['models_path']) or '..' in cfg['models_path'].split('/')):
        raise db.UserError('模型目录只能填写当前服务下的路径，如 /models。')
    if any('?' in cfg[k] for k in ('create','status','download')):raise db.UserError('接口路径内请勿保存查询参数或密钥。')
    key=db.text(body.get('key',''),4096)
    if body.get('forget'):cfg['key_env']=''
    if key and cfg['key_env']:raise db.UserError('API 密钥和环境变量名请只填一项。')
    if key and ('\n' in key or '\r' in key):raise db.UserError('密钥内含换行，请重新粘贴。')
    if old.get('base','').rstrip('/')!=cfg['base'] and old.get('key_env') and old['key_env']==cfg['key_env']:
        raise db.UserError('地址已更改，请先清空环境变量引用，保存后再配置。')
    if key:
        if not key.isascii() or not key.isprintable():raise db.UserError('密钥应只含英文字符、数字或符号。')
    elif old.get('credential') and not cfg['key_env'] and not body.get('forget'):
        if old['base'].rstrip('/')!=cfg['base']:raise db.UserError('API 地址已变，请明确移除旧密钥或重新填写。')
        cfg['base']=old['base']
        cfg['credential']=old['credential']
    return cfg,key

def save(body):
    import wire
    with db.LOCK:
        pid=db.text(body.get('id',''),50)
        if not pid:pid='provider-'+uuid4().hex[:8]
        if not re.fullmatch(r'[a-zA-Z0-9_.-]+',pid) or pid in ('legacy','local-mock'):
            raise db.UserError('Provider ID 须为唯一的字母、数字、点或横线组合。')
        data=db.read_json(PATH,dict(items=[],defaults={}))
        old=next((a for a in data['items'] if a['id']==pid),{})
        if bool(old)!=bool(body.get('editing')):raise db.UserError('服务 ID 已存在或已更改。')
        cfg,key=compose(body,old)
        group,protocol=cfg['group'],cfg['protocol']
        if not cfg['name']:raise db.UserError('请填写服务名称。')
        supplied=body.get('models',old.get('models',[]) if cfg['base']==old.get('base') else [])
        if not isinstance(supplied,list):raise db.UserError('模型清单格式无效。')
        models=wire.catalog([cfg['model'],*supplied])
        if len(models)>2000:raise db.UserError('每个服务最多可保存 2000 个模型。')
        if protocol in (*wire.PROTOCOLS,'Images API','Seedance','语音合成','音频转写','媒体证据 JSON') and not models:raise db.UserError('请获取并选择模型，或手动添加模型 ID。')
        price=None
        if group=='视频' and body.get('price') not in ('',None):
            from batching import amount
            price=str(amount(body['price']))
        if key:
            handle=uuid4().hex
            db.write_json(PRIVATE/(handle+'.json'),dict(base=cfg['base'],blob=base64.b64encode(protect(key.encode(),True)).decode()))
            cfg['credential']=handle
        if price is not None:cfg['price']=price
        cfg.update(id=pid,models=models,model=models[0] if models else '')
        cfg['caps']=caps(cfg)
        if protocol=='Mock':
            cfg.update(state='仅 Mock',models=['slate-v1'] if group=='视频' else ['mock'],cost=0)
            cfg['model']=cfg['model'] or cfg['models'][0]
        else:
            cfg['state']='未验证' if cfg['caps'] or protocol=='Images API' or group=='文本' and protocol in wire.PROTOCOLS else '仅配置'
        if old and all(cfg.get(k)==old.get(k) for k in ('base','key_env','credential','protocol','models_path','group','create','model')):
            cfg['state']=old['state']
        data['items']=[a for a in data['items'] if a['id']!=pid]+[cfg]
        if body.get('default'):data['defaults'][group]=pid
        elif data['defaults'].get(group)==pid:data['defaults'].pop(group,None)
        db.write_json(PATH,data)
    return {**view(),'saved':pid}

def list_models(cfg,key=''):
    import wire
    if cfg['protocol']=='Mock':return ['slate-v1' if cfg['group']=='视频' else 'mock']
    if not cfg.get('base') or not cfg.get('models_path'):raise db.UserError('请先填写服务地址和模型目录路径。')
    provider.verify_key(cfg)
    reply=provider.json_response(provider.request(cfg,'models_path',draft_key=key))
    items=reply.get('data',reply.get('models')) if isinstance(reply,dict) else reply
    if isinstance(items,dict) and isinstance(items.get('models'),list):items=items['models']
    models=wire.catalog(items)[:2000]
    if not models:raise db.UserError('服务没有列出可用模型。请手动添加模型 ID。')
    return models

def inspect_draft(body):
    import wire
    pid=body.get('id')
    old=get(pid) if body.get('editing') else {}
    if old and old.get('id') in ('legacy','local-mock'):raise db.UserError('内置服务无需外部配置。')
    cfg,key=compose(body,old)
    if body.get('confirm') is not True:raise db.UserError('外发请求需要单独确认。')
    if body.get('operation')=='probe':
        if cfg['protocol'] not in wire.PROTOCOLS or not cfg['model']:raise db.UserError('请选择协议与一个模型。')
        provider.verify_key(cfg)
        query=wire.payload(cfg,[{'role':'user','content':'Reply only with OK.'}])
        raw=provider.json_response(provider.request(cfg,'create',data=query,draft_key=key))
        try:
            if not wire.output(raw,cfg['protocol']):raise ValueError()
        except Exception as exc:raise db.UserError('已收到回复，但没有可用正文。请核对模型和协议。未自动重试。') from exc
        return dict(note=cfg['protocol']+' · '+cfg['model']+' 已返回有效文本。')
    if body.get('operation')!='list':raise db.UserError('未知的模型操作。')
    return dict(models=list_models(cfg,key))

def test(pid):
    import wire
    cfg=get(pid)
    if cfg['protocol']=='Mock':return dict(note='本机 Mock 可用，不连接外部服务。',services=view())
    models=list_models(cfg)
    if pid=='legacy':return dict(note='已读取目录。',services=view(),models=models)
    with db.LOCK:
        if cfg!=get(pid):raise db.UserError('配置已变，已忽略旧目录。')
        data=db.read_json(PATH)
        item=next(a for a in data['items'] if a['id']==pid)
        item.update(models=wire.catalog([*models,*wire.available(cfg)]),state='目录已验证')
        db.write_json(PATH,data)
    return dict(note='已读取模型目录，尚未请求生成。',services=view())
