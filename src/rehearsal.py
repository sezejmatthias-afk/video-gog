"""Local animatics, test slates and frame references. No network."""
from pathlib import Path
from copy import deepcopy
import textwrap

from PIL import Image, ImageDraw, ImageFont, ImageOps

import media
import studio
import project_store as db


def font(size):
    return ImageFont.truetype(media.FONT,size)


def slate(p,s,path,mock=False,alt=False):
    w,h=media.dimensions(p,'animatic')
    base=Image.new('RGB',(w,h),'#17253c')
    top='#9cbfc9' if not alt else '#9ba2c7'
    draw=ImageDraw.Draw(base)
    if mock:
        # Original schematic platform, glass, envelope and platform number.
        draw.rectangle((0,0,w,h*.63),fill=top)
        for x in range(-w,w*2,max(8,w//5)):
            draw.polygon([(x,h*.34),(x+w*.14,h*.21),(x+w*.28,h*.34)],fill='#7695a5')
            draw.rectangle((x,h*.33,x+w*.22,h*.48),fill='#7695a5')
        draw.rectangle((0,h*.42,w,h*.57),fill='#e0dbcd')
        for x in range(0,w,w//7):
            draw.rounded_rectangle((x+7,h*.44,x+w//7-5,h*.51),5,fill='#3a586d')
        draw.rectangle((0,h*.54,w,h*.55),fill='#cd7653')
        draw.polygon([(0,h*.13),(w,h*.03),(w,h*.19),(0,h*.27)],fill='#20384e')
        draw.rectangle((w*.16,0,w*.2,h*.64),fill='#34485a')
        draw.line((0,h*.64,w,h*.64),width=5,fill='#f5c779')
        a,b,c,d=w*.38,h*.43,w*.76,h*.62
        draw.rounded_rectangle((a,b,c,d),5,fill='#f9e8c9',outline='#ae8056',width=3)
        draw.line([(a,b),((a+c)/2,b+(d-b)*.6),(c,b)],fill='#b48453',width=4)
        draw.ellipse((w*.545,h*.52,w*.595,h*.52+w*.05),fill='#ae5341')
        draw.text((w*.08,h*.32),s['id'],fill='#ffffff',font=font(34))
    else:
        image=s.get('first') or s.get('last') or s.get('layout')
        if not image:
            for r in sorted(s['refs'], key=lambda x:not x['primary']):
                a=studio.resolve(p,r)
                if a and a.get('image'):
                    image={'asset':a['image']}
                    break
        side=bool(image) and w>=h*1.5
        if image:
            # Keep the full frame visible under the header, including the edges of the set.
            aw,ah=(int(w*.66),h-52) if side else (w,int(h*.64)-34)
            with Image.open(db.file_path(p['id'],image['asset'])) as im:
                frame=ImageOps.contain(ImageOps.exif_transpose(im).convert('RGB'),(aw,ah),Image.Resampling.LANCZOS)
                base.paste(frame,((aw-frame.width)//2,34+(ah-frame.height)//2))
        else:
            draw.rounded_rectangle((w*.08,h*.17,w*.92,h*.55),12,fill='#28435e')
            draw.text((w*.13,h*.215),s['id'],font=font(42),fill='#8fddd5')
            draw.multiline_text((w*.13,h*.35),textwrap.fill(s['camera'][:32],max(10,w//34)),font=font(18),fill='white')
    size=max(14,round(min(w,h)*.045))
    if not mock and side:
        x=int(w*.69)
        title='\n'.join(textwrap.wrap(s['title'][:18],9)[:2])
        draw.multiline_text((x,h*.21),title,font=font(size+2),fill='#f9d8ad')
        txt='\n'.join(textwrap.wrap(s['action'] or s['sound'] or '待补画面',max(8,int(w*.28/size)))[:6])
        draw.multiline_text((x,h*.39),txt,font=font(size),fill='white',spacing=6)
        draw.text((x,h*.84),str(round(s['length_ms']/1000,2))+' 秒',font=font(size-2),fill='#acd8d0')
    else:
        draw.text((w*.075,h*.67),s['title'][:20],font=font(size+2),fill='#f9d8ad')
        txt='\n'.join(textwrap.wrap(s['action'] or s['sound'] or '待补画面',max(12,int(w*.84/size))))[:140]
        draw.multiline_text((w*.075,h*.76),txt,font=font(size),fill='white',spacing=6)
    draw.rectangle((0,0,w,32),fill='#111c2d')
    draw.text((10,4),('MOCK  /  本地占位片' if mock else '预演  /  分镜卡')+'   '+s['id'],font=font(16),fill='#acd8d0')
    base.save(path)


def picture(p,s,folder,seconds,mock=False,alt=False):
    png=folder/(s['id']+'.png')
    slate(p,s,png,mock,alt)
    path=folder/(s['id']+'.mp4')
    fps=p['fps']
    w,h=media.dimensions(p,'animatic')
    args=[media.FFMPEG,'-v','error','-y','-loop','1','-framerate',fps,'-i',png]
    if mock:
        frames=max(1,round(seconds*fps))
        strength=.035 if alt else .105
        vf=(f"scale=iw*2:ih*2,zoompan=z='1+{strength}*on/{frames}':x='iw/2-iw/zoom/2':"
            f"y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={fps},format=yuv420p")
        args+=['-f','lavfi','-i',f"sine=frequency={240+int(s['id'][1:])*22}:sample_rate=48000",'-af','volume=0.14','-c:a','aac']
    else:
        vf='format=yuv420p'
    media.run(args+['-vf',vf,'-c:v','libx264','-threads','3','-preset','ultrafast','-t',seconds,path])
    png.unlink()
    return path


def animatic(project,folder,progress):
    p=deepcopy(project)
    plan=studio.analysis(p)
    if not plan['rows']:
        raise db.UserError('请先建立分镜。')
    db.write_json(folder/'预演计划.json',plan)
    for s in p['shots']:
        if db.active_variant(s):
            continue
        progress('绘制分镜卡 '+s['id'])
        path=picture(p,s,folder,s['length_ms']/1000)
        s['variants'].append(dict(id='board',name=path.name,asset=media.relative(p,path),audio=False,
                                  sha256=db.file_digest(path),duration_ms=s['length_ms']))
        s.update(selected='board',start_ms=0,end_ms=s['length_ms'])
    result=media.render(p,folder,'animatic',progress)
    result.update(report=media.relative(p,folder/'预演计划.json'))
    return result
