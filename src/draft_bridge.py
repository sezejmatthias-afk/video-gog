import json
import sys
import os
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_STORED, ZipFile

import media
import project_store as store


def read_timeline(draft_path):
    """Read track positions from the plain JSON variant of a native draft."""
    files = [draft_path / name for name in ('draft_content.json', 'draft_info.json')]
    content = max((path for path in files if path.is_file()), key=lambda path: path.stat().st_mtime_ns, default=None)
    if content is None:
        raise store.UserError('这份剪映草稿没有可读取的时间线。')
    try:
        data = store.read_json(content)
    except (ValueError, UnicodeError) as error:
        raise store.UserError('当前剪映保存的草稿格式无法直接读取。可在剪映导出 MP4 后导回工作台。') from error
    if not isinstance(data, dict) or not isinstance(data.get('tracks'), list):
        raise store.UserError('当前剪映保存的草稿格式无法直接读取。可在剪映导出 MP4 后导回工作台。')
    materials = data.get('materials', {})
    media_by_id = {item['id']: Path(item.get('path', '') or item.get('material_name', '')).name
                   for group in ('videos', 'audios') for item in materials.get(group, [])}
    captions = {}
    for item in materials.get('texts', []):
        content = item.get('content', '')
        try:
            formatted = json.loads(content)
        except (ValueError, TypeError):
            formatted = None
        captions[item['id']] = formatted.get('text', '') if isinstance(formatted, dict) else content

    def milliseconds(value):
        return {'start': value['start'] / 1000, 'duration': value['duration'] / 1000} if value else None

    tracks = []
    for track in data['tracks']:
        if track.get('type') not in ('video', 'audio', 'text'):
            continue
        rows = []
        for segment in track.get('segments', []):
            identifier = segment.get('material_id')
            rows.append({'file': media_by_id.get(identifier), 'text': captions.get(identifier),
                         'source_ms': milliseconds(segment.get('source_timerange')),
                         'timeline_ms': milliseconds(segment.get('target_timerange')),
                         'volume': segment.get('volume')})
        tracks.append({'name': track.get('name') or track['type'], 'type': track['type'], 'segments': rows})
    return tracks


def inspect(project, out_dir, draft):
    initial = store.read_json(store.file_path(project['id'], draft['report']))
    path = Path(initial['path'])
    if path.name != initial['name'] or not path.name.startswith('短剧工作台 '):
        raise store.UserError('只读取此项目生成的剪映草稿。')
    result = {'name': initial['name'], 'tracks': read_timeline(path)}
    report = out_dir / '剪映时间线读回.json'
    store.write_json(report, result)
    return {'name': result['name'], 'tracks': len(result['tracks']), 'report': media.relative(project, report)}


def package(project, out_dir):
    plan = store.timeline(project)
    media.subtitles(project, plan, out_dir, 1080)
    included = set()
    target = out_dir / '剪映素材包.zip'
    with ZipFile(target, 'w', ZIP_STORED) as output:
        for row in plan:
            shot = store.shot_for(project, row['shot'])
            variant = store.active_variant(shot)
            path = store.file_path(project['id'], variant['asset'])
            row['path'] = f"视频/{shot['id']}-{variant['id']}{path.suffix}"
            output.write(path, row['path'])
            if shot['voice']:
                voice = store.file_path(project['id'], shot['voice']['asset'])
                row['voice'] = f"对白/{shot['id']}{voice.suffix}"
                row['voice_start_ms'] = shot['voice_offset_ms']
                row['voice_trim_ms']=shot.get('voice_trim_ms',0)
                row['voice_end_ms']=shot.get('voice_end_ms',0)
                output.write(voice, row['voice'])
            row['mute_source'] = shot['mute'] or bool(shot['voice'])
            included.add(row['shot'])
        if project['music']:
            music = store.file_path(project['id'], project['music']['asset'])
            output.write(music, f'配乐/配乐{music.suffix}')
        for k,label in [('ambience','环境音'),('effect','音效')]:
            if project.get(k):
                path=store.file_path(project['id'],project[k]['asset'])
                output.write(path,label+'/'+label+path.suffix)
        output.writestr('混音与节拍.json',json.dumps(dict(mix=project.get('mix'),marks=project.get('marks')),ensure_ascii=False))
        output.write(out_dir / 'subtitles.srt', '字幕.srt')
        output.writestr('逐镜剪辑工程.json', json.dumps(plan, indent=2, ensure_ascii=False))
    return {'package': media.relative(project, target), 'shots': len(included)}


def native_in_worker(project_path, output_path, chosen_name):
    sys.path.insert(0, str(media.SKILLS / 'jianying-editor/scripts'))
    from jy_wrapper import JyProject, get_default_drafts_root

    project = store.read_json(Path(project_path))
    out_dir = Path(output_path)
    plan = store.timeline(project)
    if os.environ.get('DRAMA_TESTING')=='1':
        root=(store.DATA/'test-drafts').resolve()
        root.mkdir(exist_ok=True)
    else:
        root = Path(get_default_drafts_root()).expanduser().resolve()
    if not root.is_dir():
        raise store.UserError('剪映草稿目录找不到，请在剪映中新建并保存一个草稿后重试。')
    if (root / chosen_name).exists():
        raise store.UserError('测试草稿名称已存在。')
    width, height = store.RATIOS[project['ratio']]
    draft_project = JyProject(chosen_name, width=width, height=height, drafts_root=str(root), overwrite=False)
    draft_project.script.fps = project['fps']
    # Set the requested geometry explicitly, including 16:9 with vertical source media.
    draft_project._explicit_res = True
    fps = project['fps']
    premix=bool(project.get('mix'))
    if premix:
        import sound
        tracks=sound.audition(project,out_dir,lambda _:None)
        chosen=tracks['after' if project['mix']['duck'] else 'before']
        audio=draft_project.add_audio_safe(str(store.file_path(project['id'],chosen)),'0s',f"{plan[-1]['out']/fps:.6f}s",track_name='工作台混音')
        if audio is None: raise store.UserError('剪映无法导入工作台混音。')
    for row in plan:
        shot = store.shot_for(project, row['shot'])
        start = row['in'] / fps
        duration = (row['out'] - row['in']) / fps
        segment = draft_project.add_clip(row['path'], f"{row['knots'][0][1]:.6f}s", f'{duration:.6f}s',
                                         target_start=f'{start:.6f}s')
        if segment is None:
            raise store.UserError(f"剪映无法导入 {row['shot']}。")
        if premix or shot['mute'] or shot['voice']:
            segment.volume = 0.0
        if not premix and shot['voice'] and shot['voice_offset_ms'] / 1000 < duration:
            offset = shot['voice_offset_ms'] / 1000
            path = store.file_path(project['id'], shot['voice']['asset'])
            if shot.get('voice_trim_ms') or shot.get('voice_end_ms'):
                trimmed=out_dir/(shot['id']+'-对白.wav')
                media.run([media.FFMPEG,'-v','error','-y','-ss',shot.get('voice_trim_ms',0)/1000,'-i',path,'-t',min(duration-offset,((shot.get('voice_end_ms') or shot['voice']['duration_ms'])-shot.get('voice_trim_ms',0))/1000),trimmed])
                path=trimmed
            draft_project.add_audio_safe(str(path), f'{start + offset:.6f}s', f'{duration - offset:.6f}s', track_name='对白')
    cues = media.subtitles(project, plan, out_dir, height)
    for cue in cues:
        draft_project.add_text_simple(cue['text'], f"{cue['start']:.6f}s",
                                      f"{cue['end'] - cue['start']:.6f}s", track_name='字幕')
    if project['ai_label']:
        draft_project.add_text_simple(media.LABEL, '0s', f"{min(plan[-1]['out'] / fps, 2.2):.6f}s", track_name='片头标识')
    if not premix and project['music']:
        music = store.file_path(project['id'], project['music']['asset'])
        audio = draft_project.add_audio_safe(str(music), '0s', f"{plan[-1]['out'] / fps:.6f}s", track_name='配乐')
        if audio is not None:
            audio.volume = 0.18
    result = draft_project.save()
    draft_path = Path(result['draft_path']).resolve()
    if draft_path.parent != root or not (draft_path / 'draft_meta_info.json').exists():
        raise store.UserError('剪映适配未生成可核查的草稿文件。')
    timeline = read_timeline(draft_path)
    tracks = {track['name']: {'type': track['type'], 'segments': len(track['segments'])} for track in timeline}
    if sum(v['segments'] for v in tracks.values() if v['type'] == 'video') != len(plan):
        raise store.UserError('草稿的视频段数与镜头表不同。')
    store.write_json(out_dir / '剪映交接报告.json', {'name': chosen_name, 'path': str(draft_path), 'tracks': tracks,
                                                   'status': 'written', 'timeline': timeline,
                                                   'message': '已核查草稿文件和轨道。'})


def native(project, out_dir):
    plan_snapshot = out_dir / 'draft-snapshot.json'
    store.write_json(plan_snapshot, project)
    title = ''.join(c for c in project['title'] if c.isalnum() or c in ' -_')[:20].strip() or '项目'
    name = f'短剧工作台 {title} r{project["rev"]} {uuid4().hex[:5]}'
    media.run([media.PYTHON, '-X', 'utf8', store.PACKAGE, 'draft', plan_snapshot, out_dir, name], timeout=140)
    result = store.read_json(out_dir / '剪映交接报告.json')
    if not result:
        raise store.UserError('剪映未返回草稿路径。')
    return {key: value for key, value in result.items() if key != 'timeline'} | {
        'report': media.relative(project, out_dir / '剪映交接报告.json')}


if __name__ == '__main__':
    native_in_worker(*sys.argv[1:])
