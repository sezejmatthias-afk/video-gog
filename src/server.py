import argparse
import os
import json
import re
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, unquote, urlsplit

import maintenance
import director
import services
import studio
import media
import project_store as store
import provider
import tasks


APP_NAME = 'short-drama-workbench'
PORT = 8786
WEB = store.PACKAGE.parent / 'web'
FILES = {'/': 'index.html', '/index.html': 'index.html', '/mark.svg':'mark.svg','/favicon.ico':'videogog.ico','/app.js': 'app.js', '/style.css': 'style.css'}


import syncview
project_response=syncview.response

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.settimeout(100)

    def log_message(self, fmt, *args):
        # Limit logs to failures; file and provider requests may carry project names.
        if len(args) >= 2 and str(args[1]).isdigit() and int(args[1]) >= 500:
            sys.stderr.write(f'HTTP {args[1]}\n')

    def send(self, data, code=200):
        bytes_ = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(bytes_)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(bytes_)

    def secure(self, write=False):
        port = self.server.server_port
        hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
        if self.headers.get('Host') not in hosts:
            self.send({'error': '工作台只接受本机请求。'}, 403)
            return False
        origin = self.headers.get('Origin')
        if origin and origin not in {f'http://{host}' for host in hosts}:
            self.send({'error': '来源验证失败。'}, 403)
            return False
        if write and self.headers.get('X-Drama-Request') != 'local':
            self.send({'error': '缺少本机请求标记。'}, 403)
            return False
        return True

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.secure():
            return
        path = unquote(urlsplit(self.path).path)
        try:
            if re.fullmatch(r'/[a-z]+\.(js|css)|/guide/[a-z0-9-]+\.png',path):
                self.serve_file(WEB / path[1:])
            elif path in FILES:
                self.serve_file(WEB / FILES[path])
            elif path.startswith('/files/'):
                _, _, project_id, rest = path.split('/', 3)
                if not rest.startswith(('assets/', 'runs/')) or '..' in Path(rest).parts or '\\' in rest or ':' in rest:
                    raise store.UserError('这个文件属于内部设置。')
                self.serve_file(store.file_path(project_id, rest), downloadable=True)
            elif path=='/api/notes':
                if self.headers.get('X-Drama-Request')!='local' or self.headers.get('Sec-Fetch-Site')!='same-origin':
                    self.send({'error':'请在本机工作台打开随手记。'},403)
                    return
                import notebook
                q=parse_qs(urlsplit(self.path).query)
                self.send(notebook.read(q.get('id',[''])[0],q.get('q',[''])[0]))
            elif path == '/api/blender':
                import filmset
                self.send(filmset.status())
            elif path == '/api/health':
                self.send({'app': APP_NAME,'build':studio.BUILD,'process':os.getpid(),'root':str(store.ROOT), 'media_ready': media.FFMPEG.is_file() and media.FFPROBE.is_file(),
                           'active_agent': len(getattr(sys.modules.get('agent'),'ACTIVE',{})), 'active_paint': len(getattr(sys.modules.get('artdesk'),'ACTIVE',{})), 'skills_ready': media.SCRIPTS.is_dir(), 'project_root': str(store.DATA / 'projects')})
            elif re.fullmatch(r'/api/p/[^/]+/stamp',path):
                self.send({'token':syncview.token(path.split('/')[3])})
            elif re.fullmatch(r'/api/p/[^/]+/thumb',path):
                q=parse_qs(urlsplit(self.path).query)
                self.serve_file(syncview.thumb(path.split('/')[3],q.get('s',[''])[0],q.get('v',[''])[0],int(q.get('t',['0'])[0])),True)
            elif re.fullmatch(r'/api/p/[^/]+/history',path):
                import versions
                with store.LOCK:summary=versions.describe(store.get(path.split('/')[3]))
                self.send(summary)
            elif path=='/api/environment':
                import insights
                self.send(insights.environment())
            elif re.fullmatch(r'/api/p/[^/]+/(inventory|charges)',path):
                import insights
                self.send((insights.inventory if path.endswith('/inventory') else insights.cost)(path.split('/')[3]))
            elif path=='/api/backups':
                self.send({'items':maintenance.entries()})
            elif path=='/api/services':
                self.send(services.view())
            elif path=='/api/capabilities':
                self.send({'build':studio.BUILD,'process':os.getpid(),'actions':['show','edit','import','offer','commit','run','wait'],
                  'tasks':tasks.TITLES,'providers':[{k:a.get(k) for k in ('id','group','state','caps','model')} for a in services.view()['items']],
                  'writes':'rev required','external':'local Mock only','types':{k:sorted(v) for k,v in store.KINDS.items()}})
            elif path == '/api/projects':
                self.send({'projects': store.list_projects()})
            elif path == '/api/provider':
                config = provider.config()
                self.send({'provider': config, 'configured': provider.configured(config)})
            elif re.fullmatch(r'/api/p/[^/]+', path):
                self.send(project_response(path.rsplit('/', 1)[1]))
            elif re.fullmatch(r'/api/p/[^/]+/shot-card', path):
                project = store.get(path.split('/')[3])
                shot = store.shot_for(project, parse_qs(urlsplit(self.path).query).get('shot', [''])[0])
                self.send({'project': project['title'], 'aspect': project['ratio'], 'style': project['style'],
                           'shot': shot['id'], 'title': shot['title'], 'character': shot['character'],
                           'scene': shot['scene'], 'action': shot['action'], 'camera': shot['camera'],
                           'prompt': shot['prompt'], 'dialogue': shot['caption'],
                           'refs':shot['refs'],'sound':shot['sound'],'length_ms':shot['length_ms'],
                           'snapshot':director.snap(project,shot,services.MOCK,'文生视频'),'first_frame': shot['first'], 'last_frame': shot['last']})
            else:
                self.send({'error': '没有找到这个页面。'}, 404)
        except (store.UserError, ValueError) as error:
            self.send({'error': str(error)}, 400)
        except (ConnectionError, TimeoutError):
            self.close_connection = True

    def do_POST(self):
        if not self.secure(write=True):
            self.close_connection = True
            return
        url = urlsplit(self.path)
        path = unquote(url.path)
        try:
            match = re.fullmatch(r'/api/p/([^/]+)/(patch|sync|queue|advisor|upload|task|poll|offer|commit|backup|cache|history|charges|planning|production|agent|paint|filmset)', path)
            length = int(self.headers.get('Content-Length', '0'))
            if path=='/api/reel-import':
                import reel_import
                if not self.headers.get('Origin') or self.headers.get('Sec-Fetch-Site')!='same-origin':
                    self.close_connection=True
                    raise store.UserError('请在本机导演工作台回导。')
                result=reel_import.receive(self.rfile,length)
                self.send(project_response(result['id']),201)
                return
            if path in ('/api/manuscript/docx','/api/manuscript/pptx','/api/manuscript/pdf'):
                import manuscript
                if not self.headers.get('Origin') or self.headers.get('Sec-Fetch-Site')!='same-origin':
                    self.close_connection=True
                    raise store.UserError('请在本机工作台导入剧本。')
                if not 0<length<=manuscript.MAX_FILE:
                    self.close_connection=True
                    raise store.UserError('单份剧本文档须在 20 MB 以内。')
                self.send(manuscript.extract(self.rfile.read(length),path.rsplit('/',1)[1]))
                return
            if match and match.group(2) == 'upload':
                self.upload(match.group(1), parse_qs(url.query), length)
                return
            if not 0 <= length <= (5800000 if match and match.group(2)=='paint' else 1000000):
                raise store.UserError('请求过大。')
            body = json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(body, dict):
                raise store.UserError('请求须为 JSON 对象。')
            browser=bool(self.headers.get('Origin')) and self.headers.get('Sec-Fetch-Site')=='same-origin'
            if path=='/api/notes':
                if not browser:raise store.UserError('请在本机工作台打开随手记。')
                import notebook
                self.send(notebook.operate(body))
            elif path=='/api/restore':
                self.send(maintenance.restore(body))
            elif path=='/api/service-models':
                if not browser:raise store.UserError('服务设置仅限本机工作台页面。')
                self.send(services.inspect_draft(body))
            elif path in ('/api/services','/api/test-service'):
                if not browser: raise store.UserError('服务设置仅限本机工作台页面。')
                self.send(services.save(body) if path=='/api/services' else services.test(body['id']))
            elif path == '/api/projects':
                project = store.create(body)
                self.send(project_response(project['id']), 201)
            elif path == '/api/provider':
                if not browser: raise store.UserError('请从工作台配置。')
                config = provider.store_config(body)
                self.send({'provider': config, 'configured': provider.configured(config)})
            elif match:
                project_id, action = match.groups()
                if action in ('history','charges','planning'):
                    import versions,insights,planning
                    if not browser:raise store.UserError('请从本机工作台操作。')
                    self.send({'history':versions.operate,'charges':insights.cost,'planning':planning.operate}[action](project_id,body))
                elif action=='queue':
                    self.send(tasks.batching.control(project_id,body))
                elif action=='filmset':
                    if not browser:raise store.UserError('请在本机工作台操作。')
                    import filmset
                    self.send(filmset.control(project_id,body))
                elif action=='agent':
                    if not browser:raise store.UserError('导演任务仅供工作台同源页面操作。')
                    import agent
                    self.send(agent.operate(project_id,body))
                elif action=='paint':
                    if not browser:raise store.UserError('请在本机工作台确认。')
                    import artdesk
                    self.send(artdesk.operate(project_id,body))
                elif action=='production':
                    if not browser:raise store.UserError('请在本机工作台确认。')
                    import crew
                    self.send(crew.operate(project_id,body))
                elif action=='advisor':
                    if not browser: raise store.UserError('请从本机工作台预览并确认。')
                    import advisor
                    self.send(advisor.perform(project_id,body))
                elif action=='sync':
                    self.send(syncview.response(project_id,body))
                elif action == 'patch':
                    store.patch(project_id, body)
                    self.send(project_response(project_id))
                elif action in ('backup','cache'):
                    self.send((maintenance.backup if action=='backup' else maintenance.cache)(project_id,body))
                elif action in ('offer','commit'):
                    self.send((director.offer if action=='offer' else director.submit)(project_id,body,browser))
                elif action == 'task':
                    if body.get('kind') in ('blender','narration','screening') and not browser:raise store.UserError('请在本机工作台操作。')
                    self.send({'id': tasks.enqueue(project_id, body)}, 202)
                elif action == 'poll':
                    if not browser: raise store.UserError('请从本机任务页续查远程任务。')
                    tasks.poll(project_id, body.get('job'), body.get('remote_id'))
                    self.send({'id': body.get('job')}, 202)
            else:
                self.send({'error': '没有找到这个操作。'}, 404)
        except store.Conflict as error:
            self.send({'error':str(error),'conflict':True},409)
        except (store.UserError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            self.close_connection = True
            self.send({'error': str(error)}, 400)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception as error:
            self.close_connection = True
            self.send({'error': f'本地操作失败。{str(error)[:900]}'}, 500)

    def upload(self, project_id, query, length):
        project = store.get(project_id)
        kind = query.get('kind', ['video'])[0]
        shot = query.get('shot', [''])[0]
        name = Path(query.get('name', [''])[0]).name
        if kind=='model':
            import filmset
            if not self.headers.get('Origin') or self.headers.get('Sec-Fetch-Site')!='same-origin':
                raise store.UserError('请从本机工作台导入资产。')
            if not 0 < length <= 1024**3 or Path(name).suffix.lower() not in filmset.FORMATS:
                raise store.UserError('请选择支持的三维文件，单个文件限 1 GB。')
        elif kind not in ('music','master','ambience','effect','image','restore_media'):
            store.shot_for(project, shot)
        if kind!='model' and (not name or Path(name).suffix.lower() not in store.KINDS.get(kind, ()) or not 0 < length <= 2 * 1024 ** 3):
            raise store.UserError('文件类型不匹配，或文件超过 2 GB。')
        incoming = store.project_dir(project_id) / 'incoming'
        incoming.mkdir(exist_ok=True)
        temp = None
        try:
            with NamedTemporaryFile(dir=incoming, suffix=Path(name).suffix.lower(), delete=False) as output:
                temp = Path(output.name)
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        raise store.UserError('文件传输已中断。')
                    output.write(chunk)
                    remaining -= len(chunk)
            if kind=='model':
                filmset.import_model(project_id,name,temp,int(query.get('rev',['-1'])[0]))
                self.send(project_response(project_id),201)
                return
            project, asset = store.attach(project_id, shot, kind, name, temp, media.attachment_info(temp, kind),
                rev=int(query.get('rev',['-1'])[0]),expected=query.get('sha256',[''])[0])
            if kind == 'video':
                try:
                    media.poster(project, asset)
                except store.UserError:
                    pass
            self.send(project_response(project_id), 201)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def serve_file(self, path, downloadable=False):
        if not path.is_file():
            self.send({'error': '文件尚未生成或已经移走。'}, 404)
            return
        media_type = 'text/javascript' if path.suffix=='.js' else guess_type(path)[0] or 'application/octet-stream'
        if downloadable and path.suffix.lower() not in store.VIDEO | store.AUDIO | store.IMAGE:
            media_type = 'application/octet-stream'
        size = path.stat().st_size
        start, end, status = 0, size - 1, 200
        if header := self.headers.get('Range'):
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', header)
            if not match or not (match[1] or match[2]) or size == 0:
                self.send({'error': '媒体范围无效。'}, 416)
                return
            if match[1]:
                start = int(match[1])
                end = min(end, int(match[2])) if match[2] else end
            else:
                start = max(0, size - int(match[2]))
            if start > end:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            status = 206
        self.send_response(status)
        self.send_header('Content-Type', media_type + ('; charset=utf-8' if media_type.startswith('text/') else ''))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'private, max-age=300' if downloadable else 'no-cache')
        if status == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command == 'HEAD':
            return
        with path.open('rb') as file:
            file.seek(start)
            remaining = end - start + 1
            while remaining:
                chunk = file.read(min(remaining, 128 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', default=PORT, type=int)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    tasks.recover()
    tasks.batching.start()
    print(f'http://127.0.0.1:{args.port}/', flush=True)
    if os.name!='nt':return server.serve_forever()
    import ctypes,threading
    from ctypes import wintypes as wt
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateEventW.argtypes=[wt.LPVOID,wt.BOOL,wt.BOOL,wt.LPCWSTR]
    kernel.CreateEventW.restype=wt.HANDLE
    event=kernel.CreateEventW(None,False,False,'Local\\VideoGogExit-'+str(os.getpid()))
    if not event:raise ctypes.WinError(ctypes.get_last_error())
    handle=wt.HANDLE(event)
    def watch_exit():
        while kernel.WaitForSingleObject(handle,wt.DWORD(0xffffffff))==0:
            with store.LOCK:
                if any(getattr(sys.modules.get(n),'ACTIVE',None) for n in ('agent','artdesk','batching','filmset')):continue
                if any(j.get('state') in ('running','queued','scheduled','remote') for f in (store.DATA/'projects').glob('*/jobs.json') for j in store.read_json(f,[])):continue
            server.shutdown()
            break
    threading.Thread(target=watch_exit,daemon=True).start()
    try:server.serve_forever()
    finally:
        server.server_close()
        kernel.CloseHandle(handle)


if __name__ == '__main__':
    main()
