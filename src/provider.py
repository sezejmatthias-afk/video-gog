import json
import os
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode
from mimetypes import guess_type
from pathlib import Path
from tempfile import NamedTemporaryFile

import media
import project_store as store


SETTINGS = {'name': '', 'base': '', 'model': '', 'key_env': '', 'create': '', 'status': '',
            'id_key': 'id', 'status_key': 'status', 'url_key': 'url', 'download': '',
            'image_key': '', 'last_key': '', 'duration_key': '', 'extra': '{}'}
READY = {'completed', 'succeeded', 'success', 'finished', 'done'}
FAILED = {'failed', 'error', 'cancelled', 'canceled', 'expired'}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def config():
    return {**SETTINGS, **store.read_json(store.DATA / 'provider.json', {})}


def store_config(payload,persist=True):
    with store.LOCK:
        fields = {name: store.text(payload.get(name, default), 4000 if name == 'extra' else 360)
                  for name, default in SETTINGS.items()}
        if fields['base']:
            url = urllib.parse.urlsplit(fields['base'])
            local_http = url.scheme == 'http' and url.hostname in ('localhost', '127.0.0.1', '::1')
            if (url.scheme != 'https' and not local_http) or not url.hostname or url.query or url.fragment or url.username is not None or '\\' in fields['base'] or any(c.isspace() for c in fields['base']):
                raise store.UserError('API 填 HTTPS 基础地址。本地测试可以用回环 HTTP。')
            try:
                url.port
            except ValueError as exc:
                raise store.UserError('请核对服务地址和端口。') from exc
        if fields['key_env'] and not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', fields['key_env']):
            raise store.UserError('密钥一栏填写本机环境变量名。')
        for field in ('create', 'status', 'download'):
            endpoint = fields[field]
            if endpoint and (not endpoint.startswith('/') or endpoint.startswith('//') or '#' in endpoint or '\\' in endpoint):
                raise store.UserError('接口路径须以单个斜杠开头。')
        try:
            extra = json.loads(fields['extra'] or '{}')
        except json.JSONDecodeError as error:
            raise store.UserError('附加参数必须是 JSON 对象。') from error
        if not isinstance(extra, dict):
            raise store.UserError('附加参数必须是 JSON 对象。')
        forbidden = re.compile(r'"(?:api[_-]?key|authorization|access[_-]?token|password|secret)"\s*:', re.I)
        if forbidden.search(json.dumps(extra)):
            raise store.UserError('鉴权密钥请通过本机环境变量配置。')
        if persist: store.write_json(store.DATA / 'provider.json', fields)
        return fields


def configured(fields):
    return all(fields[key] for key in ('base', 'model', 'create', 'status'))


def snapshot(fields):
    return dict(fields)


def verify_key(fields):
    if fields['key_env'] and not os.environ.get(fields['key_env']):
        raise store.UserError('指定的密钥环境变量不存在。配置后重启工作台。')


def lookup(value, path):
    for key in path.split('.') if path else []:
        if isinstance(value, dict):
            value = value.get(key)
        elif isinstance(value, list) and key.isdecimal() and int(key) < len(value):
            value = value[int(key)]
        else:
            return None
    return value


def endpoint(fields, field, remote_id=''):
    return fields['base'].rstrip('/') + fields[field].replace('{id}', urllib.parse.quote(str(remote_id), safe=''))


def request(fields, field, remote_id='', data=None, idempotency=None, draft_key='', mime='', timeout=55):
    if os.getenv('DRAMA_TESTING') and urllib.parse.urlsplit(fields['base']).hostname not in ('localhost','127.0.0.1','::1'):
        raise store.UserError('隔离环境仅支持本机服务。')
    headers = {'Accept': 'application/json'}
    if draft_key or fields.get('key_env') or fields.get('credential'):
        import services
        secret = draft_key or services.secret(fields)
        if not secret:
            raise store.UserError('本机尚未提供指定的密钥环境变量，配置后重启工作台。')
        headers['Authorization'] = f'Bearer {secret}'
    if data is not None:
        headers['Content-Type'] = mime or 'application/json'
    if idempotency:
        headers['Idempotency-Key'] = idempotency
    payload = data if mime else json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else None
    query = urllib.request.Request(endpoint(fields, field, remote_id), data=payload, headers=headers)
    try:
        return urllib.request.build_opener(NoRedirect()).open(query, timeout=timeout)
    except urllib.error.HTTPError as error:
        reason={400:'请核对协议、模型 ID 和请求格式。',401:'密钥未通过认证。',403:'请检查密钥和模型权限。',404:'请检查接口路径和模型 ID。',429:'请检查配额和请求频率。'}.get(error.code,'请核对服务状态和接口路径。')
        error.close()
        raise store.UserError(f'服务返回 HTTP {error.code}。{reason}') from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise store.UserError('连接生成服务失败或超时。请核对地址与服务状态。') from error


def json_response(response):
    with response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise store.UserError('生成服务返回的 JSON 超出大小限制。')
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise store.UserError('服务返回了无法识别的 JSON。') from error


def data_url(project, asset):
    image = store.file_path(project['id'], asset['asset'])
    if image.stat().st_size > 8 * 1024 * 1024:
        raise store.UserError('参考图超过 8 MB，请换成较小的图片。')
    return f"data:{guess_type(image)[0] or 'image/jpeg'};base64," + b64encode(image.read_bytes()).decode('ascii')


def request_body(project, shot, fields, seconds):
    payload = {**json.loads(fields['extra'] or '{}'), 'model': fields['model'],
               'prompt': shot['prompt'] or '\n'.join(part for part in (shot['character'], shot['scene'], shot['action'], shot['camera']) if part)}
    if not payload['prompt']:
        raise store.UserError('请先填写这一镜的动作或提示词。')
    if fields.get('protocol')=='Seedance':
        if seconds!=int(seconds):raise store.UserError('此接口请使用整数秒镜长。')
        content=[dict(type='text',text=payload['prompt'])]
        def include(a,role):
            content.append(dict(type='image_url',image_url={'url':data_url(project,a)},role=role))
        if shot.get('first'):include(shot['first'],'first_frame')
        if shot.get('last'):include(shot['last'],'last_frame')
        for ref in shot.get('ref_images',[]):include(dict(asset=ref),'reference_image')
        if len(shot.get('ref_images',[]))>9:raise store.UserError('请精简为至多 9 张参考图。')
        out=dict(model=fields['model'],content=content,duration=int(seconds))
        if not (shot.get('first') and shot.get('last')):out['ratio']=project['ratio']
        return out
    if fields['duration_key']:
        payload[fields['duration_key']] = seconds
    for field, role in (('image_key', 'first'), ('last_key', 'last')):
        if fields[field] and shot[role]:
            payload[fields[field]] = data_url(project, shot[role])
    if fields.get('reference_key') and shot.get('ref_images'):
        payload[fields['reference_key']]=[data_url(project,{'asset':image}) for image in shot['ref_images']]
    return payload


def submit(project, shot, fields, seconds, task_id):
    if not configured(fields):
        raise store.UserError('视频生成 API 待配置。可以先导出镜头卡或导入已有视频。')
    payload = request_body(project, shot, fields, seconds)
    verify_key(fields)
    reply = json_response(request(fields, 'create', data=payload, idempotency=task_id))
    remote_id = lookup(reply, fields['id_key'])
    if not isinstance(remote_id, (str, int)) or not remote_id:
        raise store.UserError('创建响应中找不到任务编号。请先在服务端核对这一请求。')
    return str(remote_id)


def download_response(fields, remote, url):
    if url:
        parsed = urllib.parse.urlsplit(str(url))
        local_http = parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1', '::1')
        if not parsed.hostname or parsed.username or (parsed.scheme != 'https' and not local_http):
            raise store.UserError('服务返回了无效的视频下载地址。')
        # Signed media URLs are fetched without the API Authorization header.
        if os.getenv('DRAMA_TESTING'):
            if parsed.hostname not in ('localhost','127.0.0.1','::1'): raise store.UserError('测试时只取回本机文件。')
            return urllib.request.build_opener(NoRedirect()).open(str(url),timeout=100)
        return urllib.request.build_opener(NoRedirect()).open(str(url),timeout=100)
    if fields['download']:
        return request(fields, 'download', remote)
    raise store.UserError('生成已完成，请填写下载入口或响应中的视频 URL 字段。')


def poll(project, job):
    fields = job['provider_config']
    remote = job['remote_id']
    reply = json_response(request(fields, 'status', remote))
    status = str(lookup(reply, fields['status_key']) or 'processing').lower()
    if status in FAILED:
        raise store.UserError(f'服务端任务结束，状态 {status}。')
    if status not in READY:
        return {'remote_id': remote, 'remote_status': status}
    temp_dir = store.project_dir(project['id']) / 'incoming'
    temp_dir.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=temp_dir, suffix='.mp4', delete=False) as out:
        temporary = Path(out.name)
    try:
        url = lookup(reply, fields['url_key'])
        with download_response(fields, remote, url) as source, temporary.open('wb') as out:
            limit = 1024 * 1024 * 1024
            while chunk := source.read(1024 * 1024):
                limit -= len(chunk)
                if limit < 0:
                    raise store.UserError('生成结果超过 1 GB。')
                out.write(chunk)
        info = media.attachment_info(temporary, 'video')
        current, variant = store.attach(project['id'], job['shot'], 'video', f"{job['shot']}-生成-{job['id']}.mp4",
                                        temporary, info, {'provider': fields['name'], 'model': fields['model'],
                                                           'task': remote,'snapshot':job.get('snapshot'),'select_first':False, **({'seed':reply['seed']} if isinstance(reply.get('seed'),int) else {})})
        media.poster(current, variant)
    except (urllib.error.URLError, TimeoutError) as error:
        raise store.UserError('生成结果下载失败，可以用已有任务编号重试。') from error
    finally:
        temporary.unlink(missing_ok=True)
    return {'remote_id': remote, 'remote_status': status, 'shot': job['shot'], 'variant': variant['id'],
            'video': variant['asset']}
