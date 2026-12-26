"""Two built-in OpenAI-compatible request/response adapters for local model configuration."""
import re
from urllib.parse import urlsplit
import project_store as db

CHAT='Chat Completions'
RESPONSES='Responses'
PROTOCOLS=(CHAT,RESPONSES)
ROUTE={CHAT:'/chat/completions',RESPONSES:'/responses'}
def address(body):
    data=dict(body)
    protocol=data.get('protocol')
    base=db.text(data.get('base',''),360).rstrip('/')
    if protocol in PROTOCOLS:
        for suffix in ('/chat/completions','/responses','/models'):
            if base.endswith(suffix):
                base=base[:-len(suffix)].rstrip('/')
                # Direct paths (including an unversioned endpoint) retain the supplied prefix.
                direct=True
                break
        else:direct=False
        prefix='' if direct or urlsplit(base).path.strip('/') else '/v1'
        for key,tail in [('create',ROUTE[protocol]),('models_path','/models')]:
            custom=db.text(data.get(key,''),360)
            if base.endswith('/v1') and custom.startswith('/v1/'):custom=custom[3:]
            if not custom:custom=prefix+tail
            if key=='create' and custom in ('/responses','/chat/completions','/v1/responses','/v1/chat/completions'):
                custom=('/v1' if custom.startswith('/v1/') else '')+tail
            data[key]=custom
    elif not data.get('models_path') and protocol!='Mock':
        data['models_path']=('/v1' if not urlsplit(base).path.strip('/') else '')+'/models'
    data['base']=base
    return data

def catalog(entries):
    if isinstance(entries,dict):entries=list(entries)
    if not isinstance(entries,list):raise db.UserError('接口没有返回模型列表，请核对目录路径或手动添加模型 ID。')
    values={}
    for r in entries[:3000]:
        if isinstance(r,dict):r=r.get('id') or r.get('model') or r.get('name')
        if not isinstance(r,str):continue
        r=r.strip()
        if 0<len(r)<=360 and not re.search(r'[\x00-\x1f\x7f]',r):values[r]=None
    return list(values)

def available(cfg):
    return catalog([cfg.get('model'),*(cfg.get('models') or [])])

def choose(cfg,requested):
    which=db.text(requested or cfg.get('model',''),360)
    if not which or which not in available(cfg):raise db.UserError('请选择该服务已保存的模型，或先在设置里添加模型 ID。')
    if which==cfg.get('model'):return cfg
    return dict(cfg,model=which,_default=cfg.get('model',''))

def unchanged(snapshot,current):
    if '_default' not in snapshot:return snapshot==current
    old=dict(snapshot)
    if old.get('model') not in available(current):return False
    old['model']=old.pop('_default')
    return old==current

def payload(cfg,msgs):
    if cfg['protocol']==CHAT:
        return dict(model=cfg['model'],messages=msgs,stream=False)
    if cfg['protocol']==RESPONSES:
        instructions='\n'.join(m['content'] for m in msgs if m['role']=='system')
        body=dict(model=cfg['model'],input=[m for m in msgs if m['role']!='system'],stream=False,store=False)
        if instructions:body['instructions']=instructions
        return body
    raise db.UserError('请先选择 Chat Completions 或 Responses 协议。')

def output(raw,protocol):
    if not isinstance(raw,dict) or raw.get('error'):raise ValueError('API error')
    if protocol==CHAT:
        choice=raw['choices'][0]
        if choice.get('finish_reason') in ('length','content_filter') or choice['message'].get('refusal'):raise ValueError('unfinished')
        content=choice['message']['content']
        if isinstance(content,str):return content.strip()
        blocks=content
    elif protocol==RESPONSES:
        if raw.get('status') not in (None,'completed'):raise ValueError('unfinished')
        if isinstance(raw.get('output_text'),str) and raw['output_text'].strip():
            return raw['output_text'].strip()
        blocks=[]
        for message in raw.get('output',[]):
            if not isinstance(message,dict):continue
            if message.get('type')=='output_text':blocks.append(message)
            if message.get('type','message')=='message' and message.get('role','assistant')=='assistant':
                content=message.get('content',[])
                if isinstance(content,str):blocks.append(dict(type='output_text',text=content))
                elif isinstance(content,list):blocks.extend(content)
    else:raise ValueError('protocol')
    if any(isinstance(b,dict) and b.get('type')=='refusal' for b in blocks):raise ValueError('refusal')
    return ''.join(b['text'] for b in blocks if isinstance(b,dict) and b.get('type') in ('text','output_text') and isinstance(b.get('text'),str)).strip()
