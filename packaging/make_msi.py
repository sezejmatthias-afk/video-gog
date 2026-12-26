"""Generate a per-user WiX 3 installer from the staged Windows tree."""
import hashlib,json,os,subprocess,sys,uuid,zipfile
from pathlib import Path
import xml.etree.ElementTree as xml

build=Path(sys.argv[1]).resolve()
version=sys.argv[2]
stage=build/'stage'
wix=build/'wix'
out=build/f'Video-Gog-{version}-win-x64.msi'
namespace=uuid.UUID('18c05836-d2e0-412b-946c-e6673ba5f31a')
def uid(name):return str(uuid.uuid5(namespace,name)).upper()
def key(kind,name):return kind+hashlib.sha256(name.encode('utf8')).hexdigest()[:30]
def child(node,tag,**attrs):return xml.SubElement(node,tag,attrs)
def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

manifest={}
for f in sorted(stage.rglob('*')):
    if f.resolve()!=f or f.is_symlink():raise ValueError(f)
    if not f.is_file():continue
    n=f.relative_to(stage).as_posix()
    if any(x.lower() in {'.git','__pycache__','.env','projects','keys','models','weights','verification','cache','logs'} for x in f.relative_to(stage).parts):
        raise ValueError(n)
    if f.suffix.lower() in {'.env','.sqlite','.sqlite3','.db','.log','.pt','.pt2','.pth','.onnx','.ckpt','.safetensors','.gguf','.pyc'}:raise ValueError(n)
    if not n.startswith(('app/','python/')) and n not in ('Video Gog.exe','control.py','launch.cmd'):raise ValueError(n)
    manifest[n]=hashfile(f)
for name in ('app/VideoGog.pyz','app/web/index.html','app/web/guide/health.png','python/python.exe','Video Gog.exe'):
    if name not in manifest:raise ValueError(name)
with zipfile.ZipFile(stage/'app/VideoGog.pyz') as prog:
    if prog.testzip() or not {'studio.py','server.py','__main__.py'}.issubset(prog.namelist()):raise ValueError('Invalid app')
if len(list((stage/'app/web/guide').glob('*.png')))!=48:raise ValueError('Missing illustrated user guide')
(build/'approved.json').write_text(json.dumps({'files':manifest,'file_count':len(manifest)},indent=2),encoding='utf8')

root=xml.Element('Wix',xmlns='http://schemas.microsoft.com/wix/2006/wi')
product=child(root,'Product',Id=uid('Video Gog '+version),Name='Video Gog',Language='2052',Codepage='936',Version=version,Manufacturer='Video Gog',UpgradeCode=str(namespace).upper())
child(product,'Package',Id='*',InstallerVersion='500',Compressed='yes',InstallScope='perUser',InstallPrivileges='limited',Platform='x64',SummaryCodepage='936',Description='Video Gog '+version)
child(product,'MajorUpgrade',DowngradeErrorMessage='请先卸载较新的 Video Gog。',Schedule='afterInstallInitialize')
child(product,'Media',Id='1',Cabinet='videogog.cab',EmbedCab='yes',CompressionLevel='mszip')
child(product,'Condition',Message='需要 64 位 Windows 10 或更新版本。').text='Installed OR (VersionNT64 AND WindowsBuild >= 9600)'
child(product,'Property',Id='ARPPRODUCTICON',Value='VGIcon')
child(product,'Property',Id='ARPURLINFOABOUT',Value='https://github.com/sezejmatthias-afk/video-gog')
child(product,'Property',Id='NOSHORTCUTS',Secure='yes')
child(product,'Icon',Id='VGIcon',SourceFile=str(stage/'app/web/videogog.ico'))
child(product,'Property',Id='WIXUI_INSTALLDIR',Value='INSTALLFOLDER')
ui=child(product,'UI')
child(ui,'UIRef',Id='WixUI_InstallDir')
for dlg,control,target in [('WelcomeDlg','Next','VerifyReadyDlg'),('VerifyReadyDlg','Back','WelcomeDlg')]:
    child(ui,'Publish',Dialog=dlg,Control=control,Event='NewDialog',Value=target,Order='999').text='NOT Installed'
top=child(product,'Directory',Id='TARGETDIR',Name='SourceDir')
user=child(top,'Directory',Id='LocalAppDataFolder')
programs=child(user,'Directory',Id='VGPrograms',Name='Programs')
install=child(programs,'Directory',Id='INSTALLFOLDER',Name='Video Gog')
feature=child(product,'Feature',Id='Core',Title='Video Gog',Level='1',Absent='disallow')
dirs={'':install}
def getdir(prefix):
    if prefix not in dirs:
        base,_,name=prefix.rpartition('/')
        dirs[prefix]=child(getdir(base),'Directory',Id=key('Dir',prefix),Name=name)
    return dirs[prefix]
for rel in manifest:
    prefix,_,filename=rel.rpartition('/')
    code=key('Cmp',rel)
    comp=child(getdir(prefix),'Component',Id=code,Guid=uid('file:'+rel),Win64='yes')
    child(comp,'File',Id=key('File',rel),Name=filename,Source=str(stage/rel),KeyPath='yes',DiskId='1',Checksum='yes' if filename.lower().endswith(('.exe','.dll','.pyd')) else 'no')
    child(feature,'ComponentRef',Id=code)
menu=child(child(top,'Directory',Id='ProgramMenuFolder'),'Directory',Id='VGMenu',Name='Video Gog')
desktop=child(top,'Directory',Id='DesktopFolder')
for folder,code,items in [
    (menu,'Menu',[('Video Gog',''),('Video Gog 媒体组件','--media'),('停止 Video Gog 服务','--stop')]),
    (desktop,'Desktop',[('Video Gog 6.1','')])]:
    comp=child(folder,'Component',Id=code,Guid=uid('shortcut:'+code),Win64='yes')
    child(comp,'Condition').text='NOT NOSHORTCUTS'
    for i,(name,args) in enumerate(items):
        opts={'Arguments':args} if args else {}
        child(comp,'Shortcut',Id=code+str(i),Name=name,Target='[INSTALLFOLDER]Video Gog.exe',WorkingDirectory='INSTALLFOLDER',Icon='VGIcon',**opts)
    if code=='Menu':child(comp,'RemoveFolder',Id='MenuCleanup',On='uninstall')
    child(comp,'RegistryValue',Root='HKCU',Key='Software\\Video Gog\\Installer',Name=code,Type='integer',Value='1',KeyPath='yes')
    child(feature,'ComponentRef',Id=code)
file=build/'VideoGog.wxs'
xml.ElementTree(root).write(file,encoding='utf-8',xml_declaration=True)
subprocess.run([wix/'candle.exe','-nologo','-arch','x64','-out',build/'VideoGog.wixobj',file],cwd=build,check=True)
subprocess.run([wix/'light.exe','-nologo','-sval','-cultures:zh-cn','-ext',wix/'WixUIExtension.dll','-out',out,build/'VideoGog.wixobj'],cwd=build,check=True)
print(out.name,out.stat().st_size,hashfile(out),len(manifest),'files')
