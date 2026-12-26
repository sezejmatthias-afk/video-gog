import hashlib
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4


PACKAGE = Path(__loader__.archive).resolve()
ROOT = PACKAGE.parent.parent
DATA = Path(os.environ.get('DRAMA_WORKBENCH_DATA', Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Video Gog' / 'data')).resolve()
LOCK = threading.RLock()
RATIOS = {'16:9': (1920, 1080), '9:16': (1080, 1920), '1:1': (1080, 1080)}
FPS = (24, 25, 30)
VIDEO = {'.mp4', '.mov', '.mkv', '.webm', '.m4v', '.avi'}
IMAGE = {'.jpg', '.jpeg', '.png', '.webp'}
AUDIO = {'.wav', '.flac', '.mp3', '.m4a', '.ogg', '.aac'}
KINDS = {'video': VIDEO, 'master': VIDEO, 'first': IMAGE, 'last': IMAGE, 'voice': AUDIO, 'music': AUDIO}
KINDS.update(image=IMAGE, ambience=AUDIO, effect=AUDIO, restore_media=VIDEO | AUDIO | IMAGE)
SHOT_TEXT = {'title': 100, 'action': 3000, 'character': 400, 'scene': 400, 'camera': 500,
             'prompt': 8000, 'caption': 300, 'notes': 3000}


class UserError(Exception):
    pass


class Conflict(UserError):
    pass


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix='.writing-', delete=False) as output:
        temp = Path(output.name)
        output.write(json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8'))
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path, default=None):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else default


def project_dir(project_id):
    if not re.fullmatch(r'p-[a-f0-9]{12}|demo', project_id):
        raise UserError('项目编号无效。')
    base = DATA / 'projects'
    path = base / project_id
    if path.resolve() != base.resolve() / project_id:
        raise UserError('项目目录不在工作台内。')
    return path


def project_file(project_id):
    return project_dir(project_id) / 'project.json'


def get(project_id):
    project = read_json(project_file(project_id))
    if not project:
        raise UserError('这个项目不存在。')
    import studio
    return studio.normalize(project)


def file_path(project_id, relative):
    base = project_dir(project_id).resolve()
    path = (base / relative).resolve()
    if not path.is_relative_to(base) or path == base:
        raise UserError('素材路径不在这个项目中。')
    return path


from functools import lru_cache
@lru_cache(maxsize=256)
def project_card(path,mtime,size,ino):
    p=read_json(path)
    return dict(id=p['id'],title=p['title'],updated=p['updated'],shots=len(p['shots']),ratio=p['ratio'])

def list_projects():
    paths = (DATA / 'projects').glob('*/project.json')
    items=[]
    for path in paths:
        st=path.stat()
        items.append(project_card(path,st.st_mtime_ns,st.st_size,st.st_ino))
    return sorted(items,key=lambda p:p['updated'],reverse=True)


def text(value, limit):
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise UserError(f'文本须在 {limit} 字以内。')
    return value.replace('\r\n', '\n').replace('\r', '\n').strip()


def integer(value, minimum, maximum, label):
    if type(value) is not int or not minimum <= value <= maximum:
        raise UserError(f'{label}须在 {minimum} 至 {maximum} 之间。')
    return value


def create(payload, project_id=None):
    project_id = project_id or f'p-{uuid4().hex[:12]}'
    with LOCK:
        if project_file(project_id).exists():
            raise UserError('该项目已存在。')
        project = {
            'schema': 2, 'id': project_id, 'rev': 0, 'title': text(payload.get('title', ''), 100) or '未命名短剧',
            'brief': text(payload.get('brief', ''), 8000), 'script': text(payload.get('script', ''), 50000),
            'style': '', 'cast': '', 'ratio': '16:9', 'fps': 30, 'ai_label': False,
            'next_shot': 1, 'shots': [], 'music': None, 'master': None, 'updated': timestamp(),
        }
        import studio
        studio.prepare(project,payload)
        write_json(project_file(project_id), project)
        return project


def shot_for(project, shot_id):
    for shot in project['shots']:
        if shot['id'] == shot_id:
            return shot
    raise UserError('这个镜头不存在。')


def active_variant(shot):
    return next((v for v in shot['variants'] if v['id'] == shot['selected']), None)


def save(project,event='edit'):
    path=project_file(project['id'])
    prior=read_json(path)
    if prior and prior.get('schema',1)==1:
        backup=path.with_name('before-v2.json')
        if not backup.exists():
            write_json(backup,prior)
    if prior and prior.get('master') and prior['master'].get('timeline_rev')==prior['rev'] and project.get('master')==prior.get('master'):
        import studio
        project['master'].setdefault('timeline_hash',studio.fingerprint(studio.normalize(prior),'master'))
    project['schema']=2
    project['rev'] += 1
    project['updated'] = timestamp()
    import versions
    versions.capture(prior,project,event)
    write_json(project_file(project['id']), project)
    return project


def patch(project_id, command):
    with LOCK:
        project = get(project_id)
        import studio
        studio.check_rev(project,command)
        operation = command.get('op')
        if operation == 'project':
            fields = command.get('fields', {})
            if 'target_ms' in fields:
                project['target_ms']=integer(fields['target_ms'],500,3600000,'目标时长')
            for key, cap in {'title': 100, 'brief': 8000, 'script': 50000, 'style': 3000, 'cast': 6000}.items():
                if key in fields:
                    project[key] = text(fields[key], cap)
            project['title'] = project['title'] or '未命名短剧'
            if fields.get('ratio', project['ratio']) not in RATIOS or fields.get('fps', project['fps']) not in FPS:
                raise UserError('画幅或帧率无效。')
            project['ratio'] = fields.get('ratio', project['ratio'])
            project['fps'] = fields.get('fps', project['fps'])
            if 'ai_label' in fields:
                if type(fields['ai_label']) is not bool:
                    raise UserError('请选择标识开关。')
                project['ai_label'] = fields['ai_label']
        elif operation == 'paint-profile':
            import artdesk
            artdesk.profile(project,command)
        elif operation == 'add_shot':
            studio.add(project,command.get('title',''),episode=text(command.get('episode',''),80) or '第 1 集')
        elif operation not in ('shot','move','select','detach'):
            studio.edit(project,command)
        else:
            shot = shot_for(project, command.get('shot'))
            studio.editable(shot)
            if operation == 'shot':
                fields = command.get('fields', {})
                import crew
                changed=('video_prompt' in fields and fields['video_prompt']!=shot.get('video_prompt',''))
                crew.log_prompt(shot,fields)
                studio.extra_fields(project,shot,fields)
                trim_changed = False
                for key, cap in SHOT_TEXT.items():
                    if key in fields:
                        shot[key] = text(fields[key], cap)
                if changed:crew.mark_bound(project,shot)
                variant = active_variant(shot)
                if variant and ('start_ms' in fields or 'end_ms' in fields):
                    length = variant['duration_ms']
                    start = integer(fields.get('start_ms', shot['start_ms']), 0, length - 40, '入点毫秒')
                    end = integer(fields.get('end_ms', shot['end_ms']), start + 40, length, '出点毫秒')
                    trim_changed = (start, end) != (shot['start_ms'], shot['end_ms'])
                    if trim_changed:
                        shot['approved'] = False
                    shot.update(start_ms=start, end_ms=end)
                for key, label in {'voice_offset_ms': '对白起点', 'caption_start_ms': '字幕入点',
                                   'caption_end_ms': '字幕出点'}.items():
                    if key in fields:
                        shot[key] = integer(fields[key], 0, 3600000, label)
                if shot['caption_end_ms'] and shot['caption_end_ms'] <= shot['caption_start_ms']:
                    raise UserError('字幕出点应晚于入点。填 0 可跟随镜头结束。')
                for key in ('mute', 'approved'):
                    if key in fields:
                        if type(fields[key]) is not bool:
                            raise UserError('开关值无效。')
                        shot[key] = fields[key] and not trim_changed if key == 'approved' else fields[key]
            elif operation == 'select':
                variant = next((v for v in shot['variants'] if v['id'] == command.get('variant')), None)
                if not variant:
                    raise UserError('候选版本不存在。')
                if shot['selected']!=variant['id']:
                    shot['history']=(shot['history']+[[shot['selected'],shot['approved']]])[-20:]
                set_variant(shot, variant)
            elif operation == 'move':
                index = project['shots'].index(shot)
                delta = integer(command.get('delta'), -1, 1, '移动步数')
                if 0 <= index + delta < len(project['shots']):
                    studio.editable(project['shots'][index + delta])
                    project['shots'][index], project['shots'][index + delta] = project['shots'][index + delta], shot
            elif operation == 'detach':
                key = command.get('kind')
                if key not in ('voice', 'first', 'last'):
                    raise UserError('可移除的是对白或参考图引用。')
                shot[key] = None
                if key=='first': shot['link']=None
                if key=='voice': shot.update(voice_trim_ms=0,voice_end_ms=0)
            else:
                raise UserError('无法识别这个编辑操作。')
        studio.record(project,command)
        return save(project)


def set_variant(shot, variant):
    if shot['selected'] == variant['id']:
        return
    previous = active_variant(shot)
    if previous:
        previous['trim'] = [shot['start_ms'], shot['end_ms']]
    start, end = variant.get('trim', [0, variant['duration_ms']])
    shot.update(selected=variant['id'], start_ms=start, end_ms=end, approved=False)


def attach(project_id, shot_id, kind, name, temp, info, generation=None, rev=None, expected=None):
    if Path(name).suffix.lower() not in KINDS.get(kind, ()):
        raise UserError('请选择该用途支持的媒体文件。')
    suffix = Path(name).suffix.lower()
    checksum = file_digest(temp)
    relative = f'assets/{checksum}{suffix}'
    with LOCK:
        project = get(project_id)
        import studio
        if rev is not None:
            studio.check_rev(project,dict(rev=rev,shot=shot_id))
        if kind=='restore_media':
            if not expected or checksum!=expected:
                raise UserError('文件校验值不同，请选择原素材。')
            found=next((a for a in studio.all_files(project) if a.get('sha256')==checksum),None)
            if not found:
                raise UserError('项目中没有这一引用。')
            target=file_path(project_id,found['asset'])
            if target.exists():
                raise UserError('文件仍在，请核对引用。')
            target.parent.mkdir(exist_ok=True)
            temp.replace(target)
            return project,found
        shot = shot_for(project, shot_id) if kind not in ('music','master','image','ambience','effect') else None
        if shot and not generation:
            studio.editable(shot)
        if kind == 'video':
            previous = next((v for v in shot['variants'] if v['asset'] == relative), None)
            if previous and not generation:
                return project, previous
        target = file_path(project_id, relative)
        target.parent.mkdir(exist_ok=True)
        if not target.is_file():
            temp.replace(target)
        asset = {'name': Path(name).name, 'asset': relative, 'sha256': checksum, **info}
        if kind == 'video':
            asset.update(id=f"v{len(shot['variants']) + 1:02}", created=timestamp(),
                         generation=generation, ready_for_edit=True)
            shot['variants'].append(asset)
            if not shot['selected'] and not studio.protected(shot) and (not generation or generation.get('select_first',True)):
                set_variant(shot, asset)
                if project.get('mode')=='review' and len(shot['variants'])==1:
                    shot['length_ms']=asset['duration_ms']
                    if len(project['shots'])==1: project['target_ms']=asset['duration_ms']
        elif kind == 'master':
            asset['timeline_rev'] = project['rev'] + 1
            project['master'] = asset
            asset['timeline_hash']=studio.fingerprint(project,'master')
        elif kind in ('music','ambience','effect'):
            if kind=='music' and (project.get(kind) or {}).get('asset')!=relative:
                project['marks']=[]
            if project.get('mix') and (project.get(kind) or {}).get('asset')!=relative:
                cfg=project['mix'] if kind=='music' else project['mix'][kind]
                cfg.update(trim=0,end=0,offset=0)
            project[kind] = asset
        elif kind=='image':
            studio.asset(project,'参考图',asset['name'],image=relative,sha256=checksum)
        else:
            shot[kind] = asset
            if kind=='first': shot['link']=None
            if kind=='voice': shot.update(voice_trim_ms=0,voice_end_ms=0)
        studio.record(project,dict(op='导入 '+kind,shot=shot_id))
        return save(project,'media'), asset


def timeline(project, subset=None):
    shots = [s for s in project['shots'] if subset is None or s['id'] in subset]
    if not shots:
        raise UserError('请先添加一个镜头并导入视频。')
    cursor = 0
    fps = project['fps']
    plan = []
    for shot in shots:
        variant = active_variant(shot)
        if not variant:
            raise UserError(f"{shot['id']} 还没有选用素材。")
        frames = max(1, round((shot['end_ms'] - shot['start_ms']) * fps / 1000))
        start = shot['start_ms'] / 1000
        plan.append({'shot': shot['id'], 'in': cursor, 'out': cursor + frames,
                     'path': str(file_path(project['id'], variant['asset'])), 'effect': '',
                     'variant':variant['id'],'source_ms':[shot['start_ms'],shot['end_ms']],
                     'source_fps':variant.get('fps'),'timeline_fps':fps,'range':'[in,out)',
                     'knots': [[0, start], [frames / fps, start + frames / fps]]})
        cursor += frames
    return plan
