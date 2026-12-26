"""Launch the local studio in its own Chromium application window on Windows."""
from pathlib import Path
import os, subprocess, time, ctypes as ct, webbrowser
from ctypes import wintypes as wt


def window(pid=None,activate=False):
    if os.name!='nt': return 0
    u=ct.windll.user32
    handles=[]
    @ct.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    def visit(hwnd,unused):
        p=wt.DWORD()
        u.GetWindowThreadProcessId(hwnd,ct.byref(p))
        if not u.IsWindowVisible(hwnd) or p.value!=pid: return True
        kind=ct.create_unicode_buffer(128)
        u.GetClassNameW(hwnd,kind,128)
        if not kind.value.startswith('Chrome_WidgetWin'): return True
        title=ct.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd,title,512)
        if 'Video Gog' not in title.value: return True
        handles.append(hwnd)
        return False
    u.EnumWindows(visit,0)
    if not handles: return 0
    handle=wt.HWND(handles[0])
    if activate:
        if u.IsIconic(handle): u.ShowWindow(handle,9)
        u.SetForegroundWindow(handle)
    return handles[0]


def set_icon(hwnd):
    u=ct.windll.user32
    u.LoadImageW.restype=wt.HANDLE
    icon=str(Path(__loader__.archive).resolve().parent/'web'/'videogog.ico')
    for which,size in [(0,16),(1,48)]:
        image=u.LoadImageW(None,icon,1,size,size,0x10)
        if image: u.SendMessageTimeoutW(wt.HWND(hwnd),0x80,which,wt.LPARAM(image),2,500,None)


def open_app(url):
    if os.name!='nt': return webbrowser.open(url)
    from project_store import DATA
    folder=DATA/'desktop'/url.split(':')[-1].strip('/')
    folder.mkdir(exist_ok=True,parents=True)
    file=folder/'window.pid'
    if file.is_file():
        try:
            if window(int(file.read_text(encoding='ascii')),True): return
        except (OSError,ValueError): pass
    roots=[Path(os.environ.get(k,'C:/Program Files')) for k in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA')]
    for child in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
        for root in roots:
            app=root/child
            if not app.is_file(): continue
            try:
                proc=subprocess.Popen([str(app),'--user-data-dir='+str(folder),'--app='+url,
                   '--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync',
                   '--disable-extensions','--disable-background-mode','--window-size=1460,980'],
                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(60):
                    hwnd=window(proc.pid)
                    if hwnd:
                        file.write_text(str(proc.pid),encoding='ascii')
                        set_icon(hwnd)
                        return
                    if proc.poll() is not None: break
                    time.sleep(.15)
                if proc.poll() in (None,0): return
            except OSError: continue
    webbrowser.open(url)
