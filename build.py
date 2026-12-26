"""Build a clean Windows x64 package from pinned, verified inputs."""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
LOCK = json.loads((ROOT/'packaging/lock.json').read_text('utf8'))
VERSION = '6.1.0'

def hashfile(f):
    with f.open('rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()

def fetch(spec, cache):
    cache.mkdir(parents=True,exist_ok=True)
    dst = cache / spec['name']
    if not dst.exists():
        part = dst.with_suffix(dst.suffix+'.part')
        print('Downloading',dst.name,flush=True)
        with urllib.request.urlopen(spec['url'],timeout=150) as r, part.open('wb') as out:
            shutil.copyfileobj(r,out)
        if hashfile(part)!=spec['sha256']: raise RuntimeError('Checksum mismatch '+dst.name)
        part.replace(dst)
    if dst.is_symlink() or hashfile(dst)!=spec['sha256']: raise RuntimeError('Invalid dependency '+dst.name)
    return dst

def unpack(archive, dst, wheel=False):
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            rel=PurePosixPath(i.filename)
            if i.is_dir():continue
            if wheel and ('tests' in rel.parts or '__pycache__' in rel.parts or rel.suffix in ('.pyc','.pyo')):continue
            if wheel and rel.suffix.lower() in ('.onnx','.pkl','.pt','.pth','.gguf','.safetensors','.h5','.tflite','.xml','.caffemodel'):
                raise ValueError('Unexpected model or data '+str(rel))
            file=dst/rel
            if not file.resolve().is_relative_to(dst.resolve()) or ':' in i.filename:raise ValueError(i.filename)
            file.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as inp,file.open('wb') as out:shutil.copyfileobj(inp,out)

def dependencies(build,stage):
    home=stage/'python'
    unpack(fetch(LOCK['python'],build), home)
    (home/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n../app/VideoGog.pyz\n',encoding='ascii')
    for spec in LOCK['wheels']:
        unpack(fetch(spec,build/'wheels'),home/'Lib/site-packages',True)
    print('Verified Python runtime and',len(LOCK['wheels']),'wheels',flush=True)

def assemble(stage):
    app=stage/'app'
    app.mkdir(parents=True,exist_ok=True)
    def cp(src,dest):
        if not src.is_file() or src.resolve()!=src:raise ValueError(str(src))
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
    entries=sorted((ROOT/'src').glob('*.py'))
    with zipfile.ZipFile(app/'VideoGog.pyz','w',zipfile.ZIP_DEFLATED) as z:
        for f in entries:
            if f.resolve()!=f:raise ValueError(str(f))
            compile(f.read_bytes(),f.name,'exec')
            z.write(f,f.name)
        for name in ('samples/信使.glb','samples/挥手.bvh'):
            z.write(ROOT/name,name)
    for f in (ROOT/'web').rglob('*'):
        if f.is_file() and f.suffix in {'.css','.js','.html','.png','.ico','.svg'}:cp(f,app/f.relative_to(ROOT))
    for f in (ROOT/'docs').glob('*'):
        if f.suffix in ('.md','.txt'):cp(f,app/'docs'/f.name)
    for name in ['audio_pipeline.py','review_clip.py','check_master.py','upscale_2k_vfi.py','qc_gate.py']:
        cp(ROOT/'tools'/name,app/'skills/short-drama-pipeline/scripts'/name)
    for name in ('launch.cmd','control.py'):cp(ROOT/name,stage/name)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/optimize+','/target:winexe','/platform:x64','/codepage:65001',
                    '/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll','/win32icon:'+str(app/'web/videogog.ico'),
                    '/out:'+str(stage/'Video Gog.exe'),ROOT/'launcher/VideoGog.cs'],check=True)
    print('Compiled',len(entries),'modules and the desktop launcher',flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--build-dir',type=Path,default=ROOT/'build')
    parser.add_argument('--only',choices=['runtime','app','msi','all'],default='all')
    args=parser.parse_args()
    build=args.build_dir.resolve()
    stage=build/'stage'
    if stage.resolve()!=stage:raise ValueError('Invalid stage')
    if args.only in ('runtime','all'):
        if stage.exists() and any(stage.iterdir()):raise SystemExit('Use a fresh build directory for a clean build')
        dependencies(build,stage)
    if args.only in ('app','all'):
        assemble(stage)
    if args.only in ('msi','all'):
        unpack(fetch(LOCK['wix314'],build),build/'wix')
        subprocess.run([sys.executable,'-B',ROOT/'packaging/make_msi.py',build,VERSION],check=True)

if __name__=='__main__':main()
