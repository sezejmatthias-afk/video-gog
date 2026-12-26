import json
import os
import re
import subprocess
from fractions import Fraction
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

import project_store as store


import sys
SKILLS = Path(os.environ.get('DRAMA_SKILLS') or store.PACKAGE.parent / 'skills')
RUNTIME = Path(os.environ.get('DRAMA_RUNTIME') or store.DATA / 'runtime')
PYTHON = Path(os.environ.get('DRAMA_PYTHON') or Path(sys.executable).with_name('python.exe'))
BIN = Path(os.environ.get('VIDEOGOG_MEDIA_DIR') or RUNTIME / 'bin')
FFMPEG = BIN / 'ffmpeg.exe'
FFPROBE = BIN / 'ffprobe.exe'
SCRIPTS = SKILLS / 'short-drama-pipeline' / 'scripts'
if not SCRIPTS.is_dir():SCRIPTS=store.PACKAGE.parent/'skills'/'short-drama-pipeline'/'scripts'
_fonts=Path(os.environ.get('SystemRoot','C:/Windows'))/'Fonts'
FONT=next((str(_fonts/f) for f in ['msyh.ttc','msyh.ttf','simsun.ttc','Deng.ttf','seguiemj.ttf','arial.ttf'] if (_fonts/f).is_file()),'arial.ttf')
LABEL = 'AI 生成'


def run(command, cwd=None, timeout=600, check=True):
    env = {**os.environ, 'PATH': str(BIN) + os.pathsep + os.environ.get('PATH', ''),
           'HF_HUB_OFFLINE': '1', 'PYTHONIOENCODING': 'utf-8'}
    try:
        result = subprocess.run([str(item) for item in command], cwd=cwd, env=env, capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=timeout,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except FileNotFoundError as error:
        raise store.UserError(f'找不到本地依赖 {command[0]}。') from error
    except subprocess.TimeoutExpired as error:
        raise store.UserError('本地工具超时。可以先缩短处理区间再试。') from error
    if check and result.returncode:
        raise store.UserError((result.stderr.strip() or result.stdout.strip() or '本地处理失败。')[-1800:])
    return result


def probe(path):
    raw = run([FFPROBE, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path], timeout=40)
    data = json.loads(raw.stdout)
    video = next((s for s in data.get('streams', []) if s['codec_type'] == 'video'), {})
    audio = next((s for s in data.get('streams', []) if s['codec_type'] == 'audio'), {})
    fmt = data.get('format', {})
    duration = fmt.get('duration', video.get('duration', audio.get('duration', 0)))
    try:
        fps = float(Fraction(video.get('avg_frame_rate', '0/1')))
    except (ValueError, ZeroDivisionError):
        fps = 0
    seconds = float(duration) if duration not in (None, '', 'N/A') else 0
    return {'duration_ms': round(seconds * 1000), 'width': video.get('width', 0),
            'height': video.get('height', 0), 'fps': round(fps, 3), 'audio': bool(audio),
            'audio_rate': int(audio['sample_rate']) if str(audio.get('sample_rate', '')).isdigit() else None,
            'frames': int(video.get('nb_frames', 0)) if str(video.get('nb_frames', '0')).isdigit() else 0}


def attachment_info(path, kind):
    info = probe(path)
    if kind in ('video', 'master') and (not info['width'] or info['duration_ms'] < 40):
        raise store.UserError('选中的文件缺少有效视频轨或时长过短。')
    if kind in ('voice','music','ambience','effect') and (not info['audio'] or not info['duration_ms']):
        raise store.UserError('选中的文件缺少有效音轨。')
    if kind in ('first','last','image') and not info['width']:
        raise store.UserError('读取参考图片失败。')
    return info


def relative(project, path):
    return path.relative_to(store.project_dir(project['id'])).as_posix()


def poster(project, attach):
    source = store.file_path(project['id'], attach['asset'])
    target = source.with_suffix('.jpg')
    if not target.exists():
        args = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-i', source,
                '-frames:v', '1', '-vf', 'scale=720:-2:out_range=full,format=yuvj420p', '-q:v', '4', target]
        run(args, timeout=30)
    return relative(project, target)


def clock(seconds, delimiter=',', digits=3):
    factor = 10 ** digits
    value = round(max(0, seconds) * factor)
    hours, value = divmod(value, 3600 * factor)
    minutes, value = divmod(value, 60 * factor)
    whole, fraction = divmod(value, factor)
    return f'{hours:02}:{minutes:02}:{whole:02}{delimiter}{fraction:0{digits}}'


def subtitles(project, plan, out_dir, height):
    fps = project['fps']
    records = []
    for row in plan:
        shot = store.shot_for(project, row['shot'])
        clip_start = row['in'] / fps
        clip_end = row['out'] / fps
        start = clip_start + shot['caption_start_ms'] / 1000
        end = min(clip_end, clip_start + shot['caption_end_ms'] / 1000) if shot['caption_end_ms'] else clip_end
        if shot['caption'] and start < end:
            records.append({'shot': row['shot'], 'start': start, 'end': end, 'text': shot['caption']})
        from cutting import cues
        for line,a,b in cues(shot):
            if line['text']:
                records.append(dict(shot=row['shot'],text=line['text'],speaker=line['speaker'],
                    start=clip_start+(a-shot['start_ms'])/1000,end=min(clip_end,clip_start+(b-shot['start_ms'])/1000)))
    records.sort(key=lambda r:r['start'])
    srt = out_dir / 'subtitles.srt'
    srt.write_text('\n\n'.join(f"{index}\n{clock(cue['start'])} --> {clock(cue['end'])}\n{cue['text']}"
                              for index, cue in enumerate(records, start=1)) + '\n', encoding='utf-8-sig')
    width = round(height * store.RATIOS[project['ratio']][0] / store.RATIOS[project['ratio']][1])
    ass = out_dir / 'captions.ass'
    lines = [
        '[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {width}', f'PlayResY: {height}', 'WrapStyle: 0',
        '[V4+ Styles]',
        'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding',
        f'Style: 对白,Microsoft YaHei,{round(height * .047)},&H00FFFFFF,&H00FFFFFF,&H20000000,&H81000000,0,0,0,0,100,100,0,0,1,2.5,1,2,40,40,{round(height*(.156 if project['ratio']=='9:16' else .067))},1',
        f'Style: AI,Microsoft YaHei,{round(height * .102)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,3,2,0,8,20,20,{round(height*.025)},1',
        '[Events]', 'Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text',
    ]
    if project['ai_label']:
        end = clock(min(2.2, plan[-1]['out'] / fps), '.', 2)
        lines.append(f'Dialogue: 1,00:00:00.00,{end},AI,,0,0,0,,{LABEL}')
    for cue in records:
        value = cue['text'].replace('{', '｛').replace('}', '｝').replace('\\', '＼').replace('\n', r'\N')
        if project['ratio']=='9:16' and len(value)>10:
            chunks=[value[i:i+24] for i in range(0,len(value),24)]
            for i,chunk in enumerate(chunks):
                start=cue['start']+(cue['end']-cue['start'])*i/len(chunks)
                stop=cue['start']+(cue['end']-cue['start'])*(i+1)/len(chunks)
                value=r'\N'.join(chunk[j:j+8] for j in range(0,len(chunk),8))
                lines.append(f"Dialogue: 0,{clock(start, '.', 2)},{clock(stop, '.', 2)},对白,,0,0,0,,{value}")
            continue
        lines.append(f"Dialogue: 0,{clock(cue['start'], '.', 2)},{clock(cue['end'], '.', 2)},对白,,0,0,0,,{value}")
    ass.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig')
    return records


def dimensions(project, tier):
    width, height = store.RATIOS[project['ratio']]
    multiplier = {'animatic':1/3,'preview': 2 / 3, 'master': 1, '2k': 4 / 3}[tier]
    return round(width * multiplier / 2) * 2, round(height * multiplier / 2) * 2


def segment(project, shot, row, target, width, height, fps, progress=None):
    variant = store.active_variant(shot)
    path = store.file_path(project['id'], variant['asset'])
    duration = (row['out'] - row['in']) / fps
    frames = row['out'] - row['in']
    args = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-ss', row['knots'][0][1], '-i', path]
    audio_input = '0:a:0'
    delay = ''
    if shot['voice']:
        args += ['-ss',shot.get('voice_trim_ms',0)/1000,'-i', store.file_path(project['id'], shot['voice']['asset'])]
        audio_input = '1:a:0'
        delay = f",adelay={shot['voice_offset_ms']}:all=1"
        if shot.get('voice_end_ms'):
            delay=f",atrim=duration={(shot['voice_end_ms']-shot.get('voice_trim_ms',0))/1000}"+delay
    elif not variant['audio'] or shot['mute']:
        args += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
        audio_input = '1:a:0'
    vf = (f'setpts=PTS-STARTPTS,fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease:'
          f'force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,'
          f'tpad=stop_mode=clone:stop_duration={2 / fps},trim=end_frame={frames}')
    if shot.get('reelFade'):vf+=f',fade=t=out:st={max(0,duration-.28)}:d=0.28'
    if project.get('mix'):
        import sound
        start=shot['voice_offset_ms']/1000 if shot['voice'] else 0
        delay+=','+sound.filters(project['mix']['voice' if shot['voice'] else 'source'],start,duration)
    af = f'aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS{delay},apad,atrim=duration={duration:.9f}'
    args += ['-filter_complex_threads', '2', '-filter_complex', f'[0:v:0]{vf}[v];[{audio_input}]{af}[a]',
             '-map', '[v]', '-map', '[a]', '-t', f'{duration:.9f}', '-c:v', 'libx264', '-preset', 'ultrafast',
             '-crf', '16', '-threads', '4', '-c:a', 'pcm_s16le', target]
    if progress:
        progress(f"处理 {shot['id']} · {duration:.2f} 秒")
    run(args, timeout=600)


def render(project, out_dir, tier, progress, reuse=False):
    plan = store.timeline(project)
    fps = project['fps']
    if tier == '2k':
        if fps != 30:
            raise store.UserError('2K 母版采用 30 fps，请先在项目设置里切到 30 fps。')
        if any(min(store.active_variant(s)['width'], store.active_variant(s)['height']) < 1440 for s in project['shots']):
            raise store.UserError('请先为低分辨率镜头运行 2K 精修并选用精修版，或选择 1080p 导出。')
    width, height = dimensions(project, tier)
    clips_dir = out_dir / 'segments'
    clips_dir.mkdir(exist_ok=True,parents=True)
    names = []
    for index, row in enumerate(plan):
        shot = store.shot_for(project, row['shot'])
        path = clips_dir / f'clip-{index:03}.mkv'
        if reuse:
            import shutil,uuid
            v=store.active_variant(shot)
            fields=[shot.get(k) for k in ('voice','voice_offset_ms','voice_end_ms','voice_trim_ms','mute','start_ms','end_ms','reelFade')]
            k=store.digest([v['sha256'],fields,width,height,fps,project.get('mix'),1])
            cached=store.file_path(project['id'],'cache/cuts/'+k+'.mkv')
            cached.parent.mkdir(exist_ok=True,parents=True)
            if cached.is_file():progress('复用剪辑缓存 '+shot['id'])
            else:
                temp=cached.with_name(uuid.uuid4().hex+'.tmp.mkv')
                try:
                    segment(project,shot,row,temp,width,height,fps,progress)
                    temp.replace(cached)
                finally:temp.unlink(missing_ok=True)
            try:os.link(cached,path)
            except OSError:shutil.copyfile(cached,path)
        else:segment(project, shot, row, path, width, height, fps, progress)
        names += [f"file 'segments/{path.name}'", f"duration {(row['out'] - row['in']) / fps:.9f}"]
    listing = out_dir / 'concat.txt'
    listing.write_text('\n'.join(names) + '\n', encoding='ascii')
    store.write_json(out_dir / '逐镜剪辑工程.json', plan)
    captions = subtitles(project, plan, out_dir, height)
    duration = plan[-1]['out'] / fps
    output = out_dir / ('预演-非成片.mp4' if tier=='animatic' else 'preview.mp4' if tier == 'preview' else 'master.mp4')
    args = [FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '1', '-i', listing.name]
    args += ['-filter_threads', '2']
    if project.get('mix'):
        import sound
        args+=sound.graph(project,plan,duration)
    elif project['music']:
        args += ['-stream_loop', '-1', '-i', store.file_path(project['id'], project['music']['asset']),
                 '-filter_complex_threads', '2', '-filter_complex', '[1:a]volume=0.18[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]',
                 '-map', '0:v:0', '-map', '[a]']
    else:
        args += ['-map', '0:v:0', '-map', '0:a:0']
    vf = f'fps={fps}' + (',subtitles=captions.ass' if captions or project['ai_label'] else '')
    if tier=='animatic':
        vf+=",drawtext=fontfile='"+Path(FONT).as_posix().replace(':',r'\:')+"':text='分镜预演':fontsize=18:fontcolor=white:box=1:boxcolor=black@0.6:x=w-tw-12:y=6"
    args += ['-vf', vf, '-t', f'{duration:.9f}', '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '4',
             '-crf', '22' if tier == 'preview' else '17', '-c:a', 'aac', '-ar', '48000', '-ac', '2',
             '-b:a', '192k', '-movflags', '+faststart', output.name]
    progress('合片并写入字幕')
    run(args, cwd=out_dir, timeout=900)
    # These intermediates are private to this completed render; the manifest and original footage remain reusable.
    for clip in clips_dir.glob('clip-*.mkv'):
        clip.unlink()
    clips_dir.rmdir()
    origins = []
    for shot in project['shots']:
        variant = store.active_variant(shot)
        origins.append({'shot': shot['id'], 'version': variant['id'], 'file': variant['name'],
                        'sha256': variant['sha256'], 'generation': variant.get('generation')})
    return {'kind': tier, 'video': relative(project, output), 'subtitles': relative(project, out_dir / 'subtitles.srt'),
            'ass': relative(project, out_dir / 'captions.ass'), 'plan': relative(project, out_dir / '逐镜剪辑工程.json'),
            'cues': captions, 'info': probe(output), 'sha256': store.file_digest(output), 'origins': origins}


def skill_process(name, args, report=None, timeout=350):
    command = [PYTHON, '-X', 'utf8', SCRIPTS / name, *args]
    if report is not None:
        command += ['--json', report]
    return run(command, timeout=timeout, check=False)


def review(project, shot_id, variant_id, out_dir, progress):
    shot = store.shot_for(project, shot_id)
    variant = next((v for v in shot['variants'] if v['id'] == variant_id), None)
    if variant is None:
        raise store.UserError('先选择要审看的候选视频。')
    path = store.file_path(project['id'], variant['asset'])
    progress(f'生成 {shot_id} {variant_id} 的 12 帧审片图')
    frames = skill_process('review_clip.py', [path, '--out', out_dir, '--grid12', '--skip-1x', '--no-player'])
    if frames.returncode:
        raise store.UserError(frames.stderr.strip()[-1400:] or '审片图生成失败。')
    grid = out_dir / f'{path.stem}_12f_grid.jpg'
    if not grid.is_file():
        raise store.UserError('审片脚本没有输出图格。')
    cuts_file = out_dir / 'cuts.json'
    cut_result = skill_process('qc_gate.py', ['cuts', path, '--max-cuts', 0], cuts_file)
    cut_data = store.read_json(cuts_file, {})
    if not cut_data:
        raise store.UserError(cut_result.stderr.strip()[-1400:] or '跳切检查未输出报告。')
    return {'grid': relative(project, grid), 'report': relative(project, cuts_file), 'cuts': cut_data,
            'shot': shot_id, 'variant': variant_id, 'video': variant['asset']}


def conform_audio(project, master, out_dir):
    source = store.file_path(project['id'], master['asset'])
    output = out_dir / '48k-master.mp4'
    run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-i', source,
         '-map', '0:v:0', '-map', '0:a:0', '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', '-ac', '2',
         '-b:a', '192k', '-movflags', '+faststart', output])
    return {'kind': 'imported', 'video': relative(project, output), 'original': master['asset'],
            'info': probe(output), 'sha256': store.file_digest(output)}


def quality(project, export, out_dir, progress):
    master = store.file_path(project['id'], export['video'])
    info = probe(master)
    checks = []

    def check(key, label, name=None, args=None, skip=None):
        progress(label)
        if skip:
            checks.append({'key': key, 'label': label, 'state': 'skipped', 'detail': skip})
            return
        report = out_dir / f'{key}.json'
        done = skill_process(name, args, report)
        payload = store.read_json(report, {})
        if key=='speech' and not payload and done.returncode:
            checks.append({'key':key,'label':label,'state':'skipped','detail':'本机转写未完成，请核对模型缓存并手动听校。'})
            return
        status = 'passed' if done.returncode == 0 and payload else 'failed'
        if key in ('seams', 'speech', 'speed') and payload and not payload.get('pass'):
            status = 'failed'
        row = {'key': key, 'label': label, 'state': status, 'detail': done.stderr.strip()[-1200:], 'data': payload}
        if report.is_file():
            row['file'] = relative(project, report)
        if key=='speech' and row.get('data'):
            spans=export.get('cues',[])
            suspect=[seg for seg in payload.get('transcript',[]) if seg.get('end',0)>info['duration_ms']/1000+.3
                     or not any(cue['start']-1.5<=seg.get('end',0) and cue['end']+1.5>=seg.get('start',0) for cue in spans)]
            if suspect:
                row['detail']='已检查字幕覆盖。另有转写超出字幕区间或片尾，可能是背景音误识别，请实听核对。'
                row['listen']=[min(max(0,seg['start']-.3),max(0,info['duration_ms']/1000-2)) for seg in suspect]
        checks.append(row)

    timeline_file = store.file_path(project['id'], export['plan']) if export.get('plan') else None
    plan = store.read_json(timeline_file, []) if timeline_file else []
    expected = plan[-1]['out'] if plan else None
    duration = expected / project['fps'] if expected else None
    width, height = dimensions(project, '2k' if export.get('kind') == '2k' else 'master')
    args = [master, '--min-width', width, '--min-height', height, '--aspect', project['ratio'],
            '--min-fps', project['fps']]
    args += ['--min-seconds', max(0, duration - .2), '--max-seconds', duration + .2] if duration else [
        '--min-seconds', 0.1, '--max-seconds', max(60, info['duration_ms'] / 1000 + 1)]
    check('master', '母版规格与解码', 'check_master.py', args)
    check('label', '片头 AI 标识', 'qc_gate.py', ['label', master],
          skip='项目未启用片头 AI 标识检查。' if not project['ai_label'] else None)
    check('seams', '切点与接缝', 'qc_gate.py', ['seams', master, '--plan', timeline_file],
          skip='需要与此成片对应的时间线。' if not timeline_file else None)
    subtitle_file = store.file_path(project['id'], export['ass']) if export.get('ass') else None
    check('speech', '离线对白转写', 'qc_gate.py', ['blind-asr', master, '--subtitles', subtitle_file, '--threads', 2],
          skip='此成片没有可对照的对白字幕。' if not subtitle_file or not export.get('cues') else None)
    check('speed', '变速与帧连续性', 'qc_gate.py', ['speed-audit', timeline_file, '--expected-frames', expected],
          skip='需要与此成片对应的时间线。' if not timeline_file else None)
    outcome = {'kind': 'qc', 'source': export['video'], 'sha256': store.file_digest(master),
               'checks': checks, 'passed': all(row['state'] != 'failed' for row in checks)}
    report = out_dir / '质检汇总.json'
    store.write_json(report, outcome)
    outcome['report'] = relative(project, report)
    return outcome


def archive(project, export, qc, out_dir):
    master = store.file_path(project['id'], export['video'])
    if not qc['passed'] or qc['sha256'] != store.file_digest(master):
        raise store.UserError('请先完成这份母版的质检，再归档。')
    target = out_dir / '交付包.zip'
    with ZipFile(target, 'w', ZIP_DEFLATED) as package:
        package.write(master, '成片.mp4')
        if export.get('subtitles'):
            package.write(store.file_path(project['id'], export['subtitles']), '字幕.srt')
        if export.get('plan'):
            plan = store.read_json(store.file_path(project['id'], export['plan']))
            for row in plan:
                row['path'] = f"assets/{Path(row['path']).name}"
            package.writestr('逐镜剪辑工程.json', json.dumps(plan, ensure_ascii=False, indent=2))
        def redacted(x):
            if isinstance(x,dict):
                return {k:redacted(v) for k,v in x.items() if not re.search(r'(?:secret|token|password|api.?key|credential|authorization|provider_config)',k,re.I)}
            if isinstance(x,list): return [redacted(a) for a in x]
            if isinstance(x,str):
                x=re.sub(r'(?i)https?://\S+','[已隐藏地址]',x)
                return re.sub(r'(?i)[a-z]:[\\/][^\n]*','[本机路径]',x)
            return x
        def log_entry(name,obj):
            package.writestr(name,json.dumps(redacted(obj),ensure_ascii=False,indent=2))
        log_entry('QC/质检汇总.json',store.read_json(store.file_path(project['id'],qc['report'])))
        for row in qc['checks']:
            if row.get('file'):
                log_entry(f"QC/{row['key']}.json",store.read_json(store.file_path(project['id'],row['file'])))
        origins = export.get('origins', [])
        if not origins and project.get('master'):
            origins=[dict(file=project['master']['name'],sha256=project['master']['sha256'],source='外部成片')]
        log_entry('素材来源.json',origins)
        log_entry('版本与复核.json',dict(project=project['id'],revision=project['rev'],checksum=qc['sha256'],
            manual=project.get('manual',{}),mix=project.get('mix',{}),
            sources=[dict(shot=s['id'],variant=s['selected'],refs=s.get('refs'),range_ms=[s['start_ms'],s['end_ms']],
                voice=(s['voice'] or {}).get('sha256')) for s in project['shots']],
            audio={k:(project.get(k) or {}).get('sha256') for k in ('music','ambience','effect')}))
    return {'archive': relative(project, target), 'master': export['video']}


def enhance(project, shot_id, out_dir, progress):
    shot = store.shot_for(project, shot_id)
    variant = store.active_variant(shot)
    if not variant:
        raise store.UserError('先选用一个候选素材。')
    row = store.timeline(project, {shot_id})[0]
    duration = (row['out'] - row['in']) / project['fps']
    width, height = dimensions(project, 'preview')
    fps = min(30, max(12, round(variant['fps'] or 24)))
    source = out_dir / 'source.mkv'
    source_row = {**row, 'in': 0, 'out': max(1, round(duration * fps))}
    segment(project, {**shot, 'voice': None, 'mute': False}, source_row, source, width, height, fps, progress)
    plan = out_dir / 'input-plan.json'
    store.write_json(plan, [{'shot': shot_id, 'path': str(source), 'in': 0, 'out': round(duration * 30),
                            'knots': [[0, 0], [duration, duration]]}])
    progress(f'{shot_id} 正在逐镜插帧和超分')
    enhanced_dir = out_dir / 'enhanced'
    result = skill_process('upscale_2k_vfi.py', ['--plan', plan, '--out-dir', enhanced_dir,
        '--rife-dir', RUNTIME / 'models/Practical-RIFE-v4.25', '--span-weights',
        RUNTIME / 'models/2xNomosUni_span_multijpg.pth', '--dst-fps', 30, '--pad-sec', 0], timeout=1300)
    enhanced = enhanced_dir / f'{shot_id}_2K30_RIFE_NomosUni.mp4'
    if result.returncode or not enhanced.is_file():
        raise store.UserError((result.stderr.strip() or result.stdout.strip())[-1600:] or '2K 精修未输出文件。')
    with NamedTemporaryFile(dir=out_dir, suffix='.mp4', delete=False) as file:
        final = Path(file.name)
    try:
        run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-i', enhanced, '-i', source,
             '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-shortest', final])
        _, candidate = store.attach(project['id'], shot_id, 'video', f'{shot_id}-2K-{variant["id"]}.mp4',
                                    final, attachment_info(final, 'video'),{'provider':'本机 2K 精修','parent':variant['id'],'select_first':False})
    finally:
        final.unlink(missing_ok=True)
    source.unlink()
    enhanced.unlink()
    return {'video': candidate['asset'], 'shot': shot_id, 'variant': candidate['id'], 'info': candidate}
