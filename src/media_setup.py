"""Explicit download or import of the Windows media tools. No model downloads."""
import hashlib, os, shutil, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path
from project_store import DATA

ZIP_NAME='ffmpeg-9.1-essentials_build.zip'
URL='https://github.com/GyanD/codexffmpeg/releases/download/9.1/'+ZIP_NAME
LENGTH=119467219
DIGEST='b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd'
FILES={'ffmpeg.exe':'ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07',
       'ffprobe.exe':'df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08'}
DEST=DATA/'runtime'/'bin'

def download(output):
    for attempt in range(4):
        position=output.stat().st_size if output.exists() else 0
        if position==LENGTH:return
        req=urllib.request.Request(URL,headers={'User-Agent':'VideoGog-Setup','Range':'bytes=%d-'%position})
        try:
            with urllib.request.urlopen(req,timeout=45) as resp:
                if resp.status==206:
                    if not resp.headers.get('Content-Range','').startswith(f'bytes {position}-'):raise ValueError('Wrong range')
                elif resp.status==200:position=0
                else:raise ValueError('HTTP '+str(resp.status))
                with output.open('ab' if position else 'wb') as f:
                    while position<LENGTH:
                        block=resp.read(min(256*1024,LENGTH-position))
                        if not block:break
                        position+=len(block)
                        f.write(block)
                if position==LENGTH:return
        except (TimeoutError,OSError):
            if attempt==3:raise
        time.sleep(1)
    raise OSError('Download incomplete')

def digest(f):
    with f.open('rb') as handle:return hashlib.file_digest(handle,'sha256').hexdigest()

def install(source):
    DEST.parent.mkdir(parents=True,exist_ok=True)
    if DEST.resolve()!=DEST:raise ValueError('Invalid component directory')
    with tempfile.TemporaryDirectory(dir=DEST.parent,prefix='media-') as folder:
        temp=Path(folder)
        if source=='--download':
            arc=temp/ZIP_NAME
            download(arc)
        else:arc=Path(source)
        if arc.stat().st_size!=LENGTH or digest(arc)!=DIGEST:raise ValueError('FFmpeg 9.1 ZIP checksum failed')
        unpack=temp/'bin'
        unpack.mkdir()
        with zipfile.ZipFile(arc) as z:
            for name in (*FILES,'LICENSE','README.txt'):
                with z.open(ZIP_NAME[:-4]+'/'+('bin/' if name in FILES else '')+name) as src,(unpack/name).open('wb') as f:
                    shutil.copyfileobj(src,f)
                if name in FILES and digest(unpack/name)!=FILES[name]:raise ValueError('Unexpected executable')
        if DEST.exists():
            if all((DEST/n).is_file() and digest(DEST/n)==h for n,h in FILES.items()):return
            if any(DEST.iterdir()):raise FileExistsError('保留现有组件。请另设 VIDEOGOG_MEDIA_DIR。')
            DEST.rmdir()
        unpack.rename(DEST)

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('指定 FFmpeg 9.1 Essentials ZIP 路径或 --download')
    install(sys.argv[1])
