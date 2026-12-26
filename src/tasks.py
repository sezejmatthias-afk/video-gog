from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import time
import inspection
import sequence
import batching
import cutting
import sound
import director
import studio
import rehearsal
import draft_bridge
import media
import project_store as store
import provider


TITLES = {'blender':'Blender · 镜头渲染','narration':'本机对白','screening':'本地展映包','planpreview':'导演修改前后对比','scan':'本地智能审片','episode-preview':'分集预览','episode-master':'分集 1080p 成片','episode-animatic':'分集预演','reframe':'本地数字推镜','transcribe':'离线源片转写','detect':'建议画面切点','audition':'对白避让试听','animatic':'有声分镜预演','review': '审看候选', 'preview': '生成 720p 预览', 'master': '导出 1080p 成片',
          '2k': '导出 2K 成片', 'enhance': '逐镜 2K 精修', 'qc': '成片质检', 'package': '输出剪映素材包',
          'draft': '生成剪映草稿', 'inspect-draft': '读回剪映时间线', 'archive': '归档交付', 'generate': '生成视频镜头',
          'inspect-audio': '检查对白音频', 'conform': '统一回传成片音频为 48 kHz'}
POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix='drama-job')


def jobs_file(project_id):
    return store.project_dir(project_id) / 'jobs.json'


def read_jobs(project_id):
    return store.read_json(jobs_file(project_id), [])


def view_jobs(project_id,project=None):
    project=project or store.get(project_id)
    return [({k: v for k, v in job.items() if k != 'provider_config'} | {'current': is_current(project,job)})
            for job in reversed(read_jobs(project_id))]


def is_current(p,j):
    if j['kind']=='blender':
        import filmset
        s=next((s for s in p['shots'] if s['id']==j.get('shot')),None)
        return bool(s) and j.get('filmhash')==filmset.sig(p,s)
    if j['kind']=='scan': return inspection.signature(p,j.get('episode'))==j['fingerprint']
    if j['kind'] in sequence.EPISODE:
        try: p=sequence.scope(p,j['episode'])
        except store.UserError: return False
        return studio.fingerprint(p,j['kind'].split('-')[-1])==j['fingerprint']
    if j.get('fingerprint'):
        return studio.fingerprint(p,j['kind'],j.get('shot'),j.get('variant'))==j['fingerprint']
    return j['rev']==p['rev']


def find_job(project_id, job_id):
    job = next((item for item in read_jobs(project_id) if item['id'] == job_id), None)
    if job is None:
        raise store.UserError('这个任务不存在。')
    return job


def change_job(project_id, job_id, **fields):
    with store.LOCK:
        jobs = read_jobs(project_id)
        job = next(j for j in jobs if j['id'] == job_id)
        job.update(updated=store.timestamp(), **fields)
        store.write_json(jobs_file(project_id), jobs)
        return job


def recover():
    for project in store.list_projects():
        for job in read_jobs(project['id']):
            if (job.get('batch') or {}).get('autopoll') and job.get('remote_id') and job['state'] in ('remote','running'):
                batching.wake(project['id'])
            if job['kind']=='generate' and job['state'] in ('queued','scheduled','running') and job.get('batch') and not job.get('attempted') and not job.get('restored_receipt'):
                if job['state']=='running':
                    change_job(project['id'],job['id'],state='queued',message='恢复尚未提交的任务')
                batching.wake(project['id'])
                continue
            if job['state'] in ('queued', 'running'):
                if job.get('remote_id'):
                    change_job(project['id'], job['id'], state='remote', message='服务端任务可继续查询。')
                else:
                    note = '运行中断，可重新执行。'
                    if job['kind'] == 'generate' and job.get('attempted'):
                        note = '提交结果未确认，先到生成平台核对已有任务。'
                    change_job(project['id'], job['id'], state='failed', message=note,uncertain=bool(job.get('attempted') and job['kind']=='generate' and not job.get('mock')))


def find_export(project, selected_id=None):
    rolls = read_jobs(project['id'])
    allowed = ('master', '2k')
    if selected_id:
        record = next((j for j in rolls if j['id'] == selected_id and j['state'] == 'completed'
                       and j['kind'] in allowed and is_current(project,j)), None)
        if record:
            return record['result']
        raise store.UserError('选中的导出不存在。')
    imported = project.get('master')
    current = next((j for j in reversed(rolls) if is_current(project,j) and j['state'] == 'completed'
                    and j['kind'] in allowed), None)
    if imported and studio.current_master(project) and not (current and current['rev']>=imported.get('timeline_rev',0)):
        conformed = next((j for j in reversed(rolls) if j['kind'] == 'conform' and j['state'] == 'completed'
                          and j['result']['original'] == imported['asset']), None)
        if conformed:
            return conformed['result']
        return {'kind': 'imported', 'video': imported['asset']}
    if current:
        return current['result']
    raise store.UserError('请先导出这一版成片，或导入剪映成片。')


def enqueue(project_id, body,proposal=None):
    kind = body.get('kind')
    if kind not in TITLES:
        raise store.UserError('没有这个任务。')
    with store.LOCK:
        project = store.get(project_id)
        studio.check_rev(project,body)
        if kind in ('master','preview','2k','draft','package'):
            store.timeline(project)
        jobs = read_jobs(project_id)
        shot_id = body.get('shot')
        variant_id = body.get('variant')
        data = {}
        if kind=='blender':
            import filmset
            data=filmset.prepare(project,body)
            previous=next((j for j in jobs if j.get('filmhash')==data['filmhash'] and j.get('comparison')==data['comparison'] and j['state'] in ('running','queued')),None)
            if previous:return previous['id']
        if kind in ('narration','screening'):
            import screenings
            data=screenings.prepare(project,body)
        if kind=='planpreview':
            import planning
            report,after=planning.approved(project,body)
            if not report['video']:raise store.UserError('当前方案无法生成视频，请先核对文字差异和选片。')
            data['comparison']=report['signature']
            store.timeline(project);store.timeline(after)
        if kind=='scan':
            data['episode']=store.text(body.get('episode',''),80)
            if data['episode']: project=sequence.scope(project,data['episode'])
            if not any(store.active_variant(s) for s in project['shots']): raise store.UserError('请先选用至少一个视频候选。')
        if kind in sequence.EPISODE:
            data['episode']=store.text(body.get('episode',''),80)
            project=sequence.scope(project,data['episode'])
            if kind!='episode-animatic': store.timeline(project)
        if kind in ('review','enhance','generate','inspect-audio','detect','reframe','transcribe'):
            shot = store.shot_for(project, shot_id)
            selected = store.active_variant(shot)
            variant_id = variant_id or (selected or {}).get('id')
            if kind=='reframe':
                studio.editable(shot)
                data['zoom']=[store.integer(body[key],100,200,'缩放百分比') for key in ('start','end')]
            if kind == 'generate':
                if not proposal: raise store.UserError('请先预检并确认生成方案。')
                row,cfg,token,batch=proposal
                for old in reversed(jobs):
                    if old.get('signature')==row['signature'] and (
                        old['state'] in ('queued','scheduled','running','remote') or old.get('uncertain') or old.get('offer')==token):
                        return old['id']
                data.update(batch=batch,approved_edit=bool(shot['approved']),provider_config=cfg,seconds=row['seconds'],signature=row['signature'],offer=token,
                            mock=cfg['protocol']=='Mock',snapshot=row['snapshot'])
            elif kind == 'inspect-audio' and not shot['voice']:
                raise store.UserError('先为这个镜头导入单独的对白音频。')
        if kind in ('qc', 'archive'):
            data['export'] = find_export(project, body.get('source_job'))
        if kind == 'conform':
            master = project.get('master')
            if not master or not studio.current_master(project) or not master['audio']:
                raise store.UserError('请先导入这版有声成片。')
            data['master'] = master
        if kind == 'inspect-draft':
            draft = next((job for job in reversed(jobs) if job['kind'] == 'draft' and job['state'] == 'completed'
                          and (not body.get('source_job') or job['id'] == body['source_job'])), None)
            if not draft:
                raise store.UserError('先为这个项目生成一份剪映草稿。')
            data['draft'] = draft['result']
        if kind == 'archive':
            source = data['export']['video']
            qc = next((j['result'] for j in reversed(jobs) if j['kind'] == 'qc' and j['state'] == 'completed'
                       and j['result']['source'] == source and j['result']['passed']), None)
            if not qc:
                raise store.UserError('先运行对应成片的质检。')
            if project['policy'].get('strict'):
                manual=project.get('manual',{})
                if not all(manual.get(k) for k in ('picture','sound')) or manual.get('video')!=source:
                    raise store.UserError('高规格项目需要完成对应母版的人工复核。')
                if any(c['state']!='passed' for c in qc['checks'] if c['key'] not in ('label','speech')
                       or c['key']=='label' and project['ai_label'] or c['key']=='speech' and data['export'].get('cues')):
                    raise store.UserError('高规格项目仍有适用检查未通过。')
            data['qc'] = qc
        if kind != 'generate':
            prev = next((j for j in reversed(jobs) if j['state'] in ('queued', 'running') and j['kind'] == kind
                         and j.get('comparison')==data.get('comparison') and j.get('episode')==data.get('episode') and j['rev'] == project['rev'] and j['shot'] == shot_id and j['variant'] == variant_id), None)
            if prev:
                return prev['id']
        job_id = uuid4().hex[:12]
        job = {'id': job_id, 'kind': kind, 'title': TITLES[kind], 'rev': project['rev'], 'state': 'queued',
               'fingerprint':studio.fingerprint(project,kind,shot_id,variant_id), 'message': '等待执行', 'created': store.timestamp(), 'shot': shot_id, 'variant': variant_id, **data}
        if kind=='scan': job['fingerprint']=inspection.signature(project,data['episode'])
        if kind in sequence.EPISODE: job['fingerprint']=studio.fingerprint(project,kind.split('-')[-1])
        if kind=='generate' and batch['after']:
            job.update(state='scheduled',message='计划 '+batch['when']+'，需保持本机服务运行')
        jobs.append(job)
        store.write_json(jobs_file(project_id), jobs)
        if kind=='generate': batching.wake(project_id)
        else: POOL.submit(execute, project, job,after if kind=='planpreview' else None)
        return job_id


def execute(project, job,after=None):
    project_id, job_id, kind = project['id'], job['id'], job['kind']
    output = store.project_dir(project_id) / 'runs' / job_id
    output.mkdir(parents=True, exist_ok=True)

    def progress(message):
        change_job(project_id, job_id, message=message)

    change_job(project_id, job_id, state='running', message='正在执行')
    try:
        if kind in sequence.EPISODE: kind=kind.split('-')[-1]
        if kind=='planpreview':
            progress('生成修改前的本地预览')
            left=media.render(project,output/'before','preview',progress)
            progress('生成修改后的本地预览')
            right=media.render(after,output/'after','preview',progress)
            result=dict(before=left['video'],video=right['video'])
        elif kind=='blender':
            import filmset
            result=filmset.render(project,job,output,progress)
        elif kind in ('narration','screening'):
            import screenings
            result=screenings.render(project,job,output,progress)
        elif kind=='scan':
            result=inspection.scan(project,job,output,progress)
        elif kind in ('preview', 'master', '2k'):
            result = media.render(project, output, kind, progress)
        elif kind in ('reframe','transcribe'):
            result=getattr(cutting,kind)(project,job,output,progress)
        elif kind=='detect':
            result=cutting.detect(project,job,output,progress)
        elif kind=='audition':
            result=sound.audition(project,output,progress)
        elif kind=='animatic':
            result=rehearsal.animatic(project,output,progress)
        elif kind == 'review':
            result = media.review(project, job['shot'], job['variant'], output, progress)
        elif kind == 'qc':
            result = media.quality(project, job['export'], output, progress)
        elif kind == 'conform':
            result = media.conform_audio(project, job['master'], output)
        elif kind == 'enhance':
            result = media.enhance(project, job['shot'], output, progress)
        elif kind == 'package':
            result = draft_bridge.package(project, output)
        elif kind == 'draft':
            result = draft_bridge.native(project, output)
        elif kind == 'inspect-draft':
            result = draft_bridge.inspect(project, output, job['draft'])
        elif kind == 'archive':
            result = media.archive(project, job['export'], job['qc'], output)
        elif kind == 'inspect-audio':
            shot = store.shot_for(project, job['shot'])
            path = store.file_path(project_id, shot['voice']['asset'])
            report = output / '对白质检.json'
            response = media.skill_process('audio_pipeline.py', ['inspect', path], report)
            if response.returncode or not report.is_file():
                raise store.UserError(response.stderr.strip()[-1200:] or '音频报告未生成。')
            result = {'report': media.relative(project, report), 'shot': job['shot']}
        elif kind == 'generate':
            shot = store.shot_for(project, job['shot'])
            with store.LOCK:
                batching.check(store.get(project_id),job)
                change_job(project_id, job_id, attempted=True)
            if job.get('mock'):
                with store.LOCK:
                    ledger=store.project_dir(project_id)/'mock-requests.json'
                    store.write_json(ledger,store.read_json(ledger,[])+[{'id':job_id,'shot':shot['id'],'time':store.timestamp()}])
                result=director.mock_video(project,job,output)
                change_job(project_id,job_id,state='completed',message='已生成本地 Mock 候选，请审片选用。',result=result)
                return
            remote = provider.submit(project, director.wire(shot,job['snapshot']), job['provider_config'], job['seconds'], job_id)
            auto=job.get('batch',{}).get('autopoll')
            change_job(project_id, job_id, state='remote', remote_id=remote,
                       next_check=time.time()+15,poll_until=time.time()+21600 if auto else 0,
                       message='已提交，已授权自动查询原任务。' if auto else '已提交，点查结果可续查这个任务。')
            return
        change_job(project_id, job_id, state='completed', message='已生成产物', result=result)
    except Exception as error:
        uncertain = kind == 'generate' and not job.get('mock') and find_job(project_id, job_id).get('attempted') and not find_job(project_id, job_id).get('remote_id')
        note = str(error)[:1750] or type(error).__name__
        if uncertain:
            note += ' 提交状态未确认，可在服务端核对请求后通过任务编号续接。'
        change_job(project_id, job_id, state='failed', message=note, uncertain=uncertain)


def poll(project_id, job_id, recovered_id=None):
    with store.LOCK:
        job = find_job(project_id, job_id)
        if job.get('restored_receipt'):
            raise store.UserError('恢复副本仅供查阅回执。请在原工程查询服务端任务。')
        if job['kind'] != 'generate' or job['state'] not in ('remote', 'failed'):
            raise store.UserError('这个任务当前无法查询。')
        if recovered_id is not None and job.get('uncertain') and not job.get('remote_id'):
            remote_id = store.text(recovered_id, 300)
            if not remote_id:
                raise store.UserError('请填入已有任务编号。')
            job = change_job(project_id, job_id, remote_id=remote_id, uncertain=False)
        if not job.get('remote_id'):
            raise store.UserError('缺少可查询的任务编号。')
        change_job(project_id, job_id, state='running', message='正在查询已有任务')
        POOL.submit(finish_poll, store.get(project_id), job)


def finish_poll(project, job):
    project_id, job_id = project['id'], job['id']
    try:
        result = provider.poll(project, job)
        ready = bool(result.get('video'))
        state = 'completed' if ready else 'remote'
        message = '候选镜头已导入' if ready else '服务端状态 ' + result['remote_status']
        count=job.get('checks',0)+1
        change_job(project_id, job_id, state=state, message=message, result=result,checks=count,
                   next_check=time.time()+min(120,15*2**min(3,count)))
        batching.wake(project_id)
    except Exception as error:
        change_job(project_id, job_id, state='failed', message=str(error)[:1750] or type(error).__name__)
