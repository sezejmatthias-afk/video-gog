import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from project_store import ROOT, PACKAGE, DATA
from pathlib import Path


def health(url):
    try:
        with urllib.request.urlopen(url + 'api/health', timeout=.8) as response:
            import studio
            data=json.load(response)
            folder=ROOT
            projects=DATA/'projects'
            if (data.get('app')!='short-drama-workbench' or data.get('build')!=studio.BUILD or
                Path(data.get('root',''))!=folder or Path(data.get('project_root',''))!=projects):
                raise RuntimeError('端口由其他应用、版本或数据目录占用。请等任务结束并关闭旧服务，再双击启动。')
            return True
    except (OSError, ValueError, urllib.error.URLError):
        return False


def ensure_server(port):
    url = f'http://127.0.0.1:{port}/'
    if health(url):
        return url
    folder = ROOT
    data = DATA
    data.mkdir(parents=True, exist_ok=True)
    log = data / 'server.log'
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    with log.open('ab') as output:
        proc = subprocess.Popen([sys.executable, '-X', 'utf8', str(PACKAGE), 'serve', '--port', str(port)],
                                cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    for _ in range(100):
        if health(url):
            return url
        if proc.poll() is not None:
            break
        time.sleep(.15)
    raise RuntimeError(f'工作台未启动。请查看 {log}。')


def stop_server(port):
    url=f'http://127.0.0.1:{port}/'
    if not health(url):return
    with urllib.request.urlopen(url+'api/health',timeout=3) as f:
        pid=json.load(f)['process']
    if not isinstance(pid,int) or pid<=1 or not health(url):raise RuntimeError('服务已变化')
    import ctypes
    from ctypes import wintypes as wt
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenEventW.argtypes=[wt.DWORD,wt.BOOL,wt.LPCWSTR]
    kernel.OpenEventW.restype=wt.HANDLE
    event=kernel.OpenEventW(2,False,'Local\\VideoGogExit-'+str(pid))
    if not event:raise RuntimeError('找不到该服务的退出事件')
    try:
        if not kernel.SetEvent(wt.HANDLE(event)):raise RuntimeError('无法请求退出')
    finally:kernel.CloseHandle(wt.HANDLE(event))
    for _ in range(40):
        time.sleep(.15)
        if not health(url):return
    raise RuntimeError('仍有任务在运行；请稍后重试。')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=int(os.environ.get('DRAMA_PORT','8786')))
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--stop',action='store_true')
    args = parser.parse_args()
    if args.stop:return stop_server(args.port)
    try:
        url = ensure_server(args.port)
    except RuntimeError as error:
        if args.no_browser or os.environ.get('DRAMA_NO_BROWSER')=='1':
            raise
        raise SystemExit(str(error))
    if args.no_browser or os.environ.get('DRAMA_NO_BROWSER')=='1':
        if sys.stdout: print(url)
    elif args.browser:
        webbrowser.open(url)
    else:
        from desktop import open_app
        open_app(url)


if __name__ == '__main__':
    main()
