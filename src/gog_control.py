import os
import argparse
import http.client
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

from start_workbench import ensure_server


class Workbench:
    def __init__(self, port):
        self.port = port

    def request(self, path, data=None, source=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=170)
        try:
            if source is not None:
                headers = {'Content-Length': str(source.stat().st_size), 'Content-Type': 'application/octet-stream', 'X-Drama-Request': 'local'}
                with source.open('rb') as file:
                    connection.request('POST', path, body=file, headers=headers)
            elif data is not None:
                connection.request('POST', path, body=json.dumps(data).encode(),
                                   headers={'Content-Type': 'application/json', 'X-Drama-Request': 'local'})
            else:
                connection.request('GET', path)
            response = connection.getresponse()
            result = json.loads(response.read())
            if response.status >= 400:
                raise RuntimeError(result.get('error', f'HTTP {response.status}'))
            return result
        finally:
            connection.close()

    def project(self, project):
        return self.request(f'/api/p/{project}')

    def edit(self, project, patch):
        if type(patch.get('rev')) is not int:
            raise ValueError('编辑指令必须携带提出方案时的 rev。')
        return self.request(f'/api/p/{project}/patch', patch)

    def import_file(self, project, shot, kind, source,rev):
        query = urlencode({'shot': shot, 'kind': kind, 'name': source.name,'rev':rev})
        return self.request(f'/api/p/{project}/upload?{query}', source=source)

    def task(self, project, payload):
        return self.request(f'/api/p/{project}/task', payload)['id']

    def wait(self, project, task_id, timeout=900):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = next((job for job in self.project(project)['jobs'] if job['id'] == task_id), None)
            if not job:
                raise RuntimeError('项目没有这个任务。')
            if job['state'] in ('completed', 'failed', 'remote', 'cancelled'):
                return job
            time.sleep(1)
        raise TimeoutError('任务仍在执行，可在工作台查看。')


def main():
    parser = argparse.ArgumentParser(description='通过同一个本地工作台服务读取和修改短剧项目。')
    parser.add_argument('--port', type=int, default=int(os.environ.get('DRAMA_PORT','8786')))
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    sub.add_parser('capabilities')
    for command in ('show', 'edit', 'import', 'run', 'wait','offer','commit'):
        group = sub.add_parser(command)
        group.add_argument('project')
        if command in ('import','run','offer','commit'):
            group.add_argument('--rev',required=True,type=int)
        if command=='offer':
            group.add_argument('shots',nargs='+')
            group.add_argument('--instruction',default='')
            group.add_argument('--parallel',type=int,default=1)
            group.add_argument('--budget',default='')
            group.add_argument('--after',type=int,default=0)
        elif command=='commit':
            group.add_argument('id')
        elif command == 'edit':
            group.add_argument('patch', type=Path, help='带 op 和 fields 的 JSON，例如 {"op":"shot","shot":"S03","fields":{"end_ms":4500}}')
        elif command == 'import':
            group.add_argument('shot', help='镜号；全片配乐或成片可以填 -')
            group.add_argument('kind', choices=('video','first','last','voice','music','master','image','ambience','effect'))
            group.add_argument('file', type=Path)
        elif command == 'run':
            group.add_argument('kind', choices=('scan','episode-master','episode-preview','episode-animatic','review','animatic','detect','audition','transcribe', 'preview', 'master', '2k', 'enhance', 'qc', 'package',
                                                'draft', 'inspect-draft', 'archive', 'inspect-audio', 'conform'))
            group.add_argument('--shot')
            group.add_argument('--variant')
            group.add_argument('--source-job')
            group.add_argument('--episode',default='')
            group.add_argument('--wait', action='store_true')
        elif command == 'wait':
            group.add_argument('task')
    create = sub.add_parser('create')
    create.add_argument('title')
    create.add_argument('--brief-file', type=Path)
    opts = parser.parse_args()
    client = Workbench(opts.port)
    ensure_server(opts.port)
    if opts.command=='capabilities':
        result=client.request('/api/capabilities')
    elif opts.command in ('offer','commit'):
        result=client.request(f'/api/p/{opts.project}/{opts.command}',vars(opts))
    elif opts.command == 'list':
        result = client.request('/api/projects')
    elif opts.command == 'create':
        result = client.request('/api/projects', {'title': opts.title, 'brief': opts.brief_file.read_text(encoding='utf-8-sig') if opts.brief_file else ''})
    elif opts.command == 'show':
        result = client.project(opts.project)
    elif opts.command == 'edit':
        result = client.edit(opts.project, json.loads(opts.patch.read_text(encoding='utf-8-sig')))
    elif opts.command == 'import':
        result = client.import_file(opts.project, opts.shot, opts.kind, opts.file,opts.rev)
    elif opts.command == 'wait':
        result = client.wait(opts.project, opts.task)
    else:
        job_id = client.task(opts.project, {'kind': opts.kind, 'shot': opts.shot, 'variant': opts.variant,
                                            'episode':opts.episode,'source_job': opts.source_job,'rev':opts.rev})
        result = client.wait(opts.project, job_id) if opts.wait else {'id': job_id}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result.get('state') == 'failed' else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError,ValueError,TimeoutError,OSError) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False),file=sys.stderr)
        sys.exit(2)
