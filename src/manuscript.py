"""Local-only text extraction. Ignore embedded media, links, scripts and notes."""
from io import BytesIO
from pathlib import Path
import re, shutil, subprocess, zipfile, xml.etree.ElementTree as ET
from project_store import UserError

MAX_FILE = 20 * 1024 * 1024

def _office(raw,kind):
    with zipfile.ZipFile(BytesIO(raw)) as doc:
        if len(doc.infolist()) > 6000:
            raise UserError('文档内的文件过多，请另存纯文本。')
        def xml(path):
            z=doc.getinfo(path)
            if z.file_size>16*1024*1024:
                raise UserError('单页内容过大，请拆成较短的剧本。')
            data=doc.read(z)
            if b'\0' in data or re.search(br'<!\s*(DOCTYPE|ENTITY)',data,re.I):
                raise UserError('无法读取此文档格式，可另存为 UTF-8 文本。')
            return ET.fromstring(data)
        if kind=='docx':
            parts=['word/document.xml']
        else:
            pres=xml('ppt/presentation.xml')
            links={n.get('Id'):n.get('Target','') for n in xml('ppt/_rels/presentation.xml.rels') if n.get('TargetMode')!='External'}
            parts=[]
            for a in pres.iter():
                if a.tag.split('}')[-1]!='sldId':continue
                rid=next((v for k,v in a.attrib.items() if k.endswith('}id')),None)
                target=links.get(rid,'')
                if target.startswith('/ppt/'):target=target[5:]
                if not re.fullmatch(r'slides/slide[0-9]+\.xml',target):
                    raise UserError('无法确定幻灯片顺序，请导出大纲再试。')
                parts.append('ppt/'+target)
            if not parts or len(parts)>500:raise UserError('请选择包含 1 至 500 张幻灯片的文字稿。')
        if sum(doc.getinfo(n).file_size for n in parts)>32*1024*1024:
            raise UserError('文档文本过大，请拆成较短的剧本。')
        lines=[]
        for name in parts:
            page=xml(name)
            for para in page.iter():
                if para.tag.split('}')[-1]!='p':continue
                words=[]
                for elem in para.iter():
                    tag=elem.tag.split('}')[-1]
                    if tag=='t':words.append(elem.text or '')
                    elif tag in ('tab','br','cr'):words.append(' ' if tag=='tab' else '\n')
                if words:lines.append(''.join(words))
        return '\n'.join(lines)

def extract(raw,kind):
    if not raw or len(raw)>MAX_FILE:raise UserError('单份剧本文档须在 20 MB 以内。')
    try:
        if kind in ('docx','pptx'):
            content=_office(raw,kind)
        elif kind=='pdf' and raw.startswith(b'%PDF-'):
            binary=shutil.which('pdftotext.exe')
            if not binary:raise UserError('本机未找到 pdftotext。可粘贴 PDF 正文或另存 TXT。')
            exe=Path(binary).resolve()
            result=subprocess.run([str(exe),'-enc','UTF-8','-nopgbrk','-','-'],cwd=exe.parent,input=raw,
                                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
            content=result.stdout.decode('utf8')
        else:raise UserError('请选择有效的 DOCX、PPTX 或 PDF 文件。')
    except UserError:raise
    except Exception as error:raise UserError('未能提取正文。请检查文件格式、密码或导出为 TXT。') from error
    content='\n'.join(s.strip() for s in content.splitlines() if s.strip())
    if not content:raise UserError('没有读到正文。扫描件需先做文字识别，再导入文本。')
    if len(content)>50000:raise UserError('文档超过 5 万字，请分集导入。')
    return dict(text=content)
