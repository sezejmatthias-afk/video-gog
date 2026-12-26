"""CPU-only drawing rehearsal. The renderer has no provider, model or service dependency."""
from hashlib import sha256
import random
from PIL import Image, ImageDraw, ImageOps

def format_size(size,ratio):
    if size!='auto':return tuple(int(i) for i in size.split('x'))
    return {'9:16':(720,1280),'1:1':(1024,1024)}.get(ratio,(1280,720))

def look(text):
    text=text.lower()
    for tone,keys in [('mono',('黑白','灰度','monochrome')),('night',('夜','星空','月色','night')),
                      ('cold',('冷','蓝','雪','雨','cold')),('warm',('暖','夕阳','黄昏','日落','橙','sunset')),
                      ('light',('明亮','提亮','白天','晴','bright'))]:
        if any(k in text for k in keys):return tone
    return 'neutral'

def landscape(item):
    # A reproducible landscape test card, with a day, night or dusk palette.
    text=item['instruction']
    rng=random.Random(sha256(text.encode()).digest())
    w,h=format_size(item['size'],item['ratio'])
    tone=look(text)
    top,sky,low,sun,far,mid,dark,water,spark={
        'warm':('#423f79','#ec7979','#ffcf8e','#fff3bc','#bc6570','#824763','#282f50','#be6971','#ffd696'),
        'night':('#081427','#1f426f','#6495af','#f6efd2','#34537a','#233952','#101c31','#284c6c','#a3cee0'),
        'cold':('#17345c','#548dbc','#c3dff1','#f4f8fc','#5c86a7','#2c5878','#142e42','#4b84a6','#bee0ef'),
    }.get(tone,('#207c94','#85c9c6','#ffe2b2','#fff5c8','#6a9b9a','#357879','#102f3a','#50959a','#d1edcf'))
    def gradient(a,b,n):
        line=Image.new('RGB',(1,2),a);line.putpixel((0,1),Image.new('RGB',(1,1),b).getpixel((0,0)))
        return line.resize((w,n),Image.Resampling.BILINEAR)
    horizon=round(h*.64)
    im=Image.new('RGB',(w,h),dark)
    k=round(h*.34)
    im.paste(gradient(top,sky,k));im.paste(gradient(sky,low,horizon-k),(0,k))
    im.paste(gradient(low,water,h-horizon),(0,horizon))
    draw=ImageDraw.Draw(im)
    x,y=int(w*rng.uniform(.31,.70)),int(h*.32)
    r=int(min(w,h)*(.073 if tone=='night' else .102))
    if tone=='night':
        for _ in range(100):
            u=rng.randrange(w);v=rng.randrange(y)
            draw.ellipse((u,v,u+1,v+1),fill=sun)
    draw.ellipse((x-r,y-r,x+r,y+r),fill=sun)
    for n in range(8):
        u=rng.randint(0,w);v=rng.randint(h//5,int(h*.44))
        draw.rounded_rectangle((u-w//10,v,u+w//15,v+rng.randint(2,5)),3,fill=sky)
    for layer,(color,level) in enumerate(((far,.415),(mid,.50),(dark,.57))):
        points=[(0,horizon)]
        for i in range(13):
            u=int(i*w/12)
            v=min(horizon,int(h*(level+rng.uniform(-.085,.042)+.11*max(0,1-abs(u-x)/(.4*w)))))
            points.append((u,v))
        draw.polygon(points+[(w,horizon)],color)
    for _ in range(240):
        v=rng.randrange(horizon,h);u=rng.randrange(w)
        width=rng.randint(w//300,w//24)
        draw.line((u,v,u+width,v),spark if abs(u-x)<.10*w else water,rng.randint(1,3))
    # Near bank, sailboat and receding trees establish relative scale.
    draw.polygon([(0,.72*h),(.14*w,.75*h),(.43*w,.90*h),(.68*w,h),(0,h)],dark)
    for i in range(28):
        u=rng.randrange(int(w*.32));v=int(h*(.72+.5*u/w))
        size=int(rng.uniform(.09,.24)*h*(1.1-u/w*2))
        for j in range(3):
            a=size*(.13+j*.05);b=v-size+j*.24*size
            draw.polygon([(u,b),(u-a,b+.56*size),(u+a,b+.56*size)],dark)
    cx,cy=int(w*.74),int(h*.76)
    q=min(w,h)//22
    draw.polygon([(cx-q,cy),(cx+q,cy),(cx+q*.65,cy+q*.25),(cx-q*.55,cy+q*.25)],dark)
    draw.line((cx,cy,cx,cy-2*q),dark,2)
    draw.polygon([(cx-3,cy-q*1.9),(cx-q*.9,cy-q*.12),(cx-3,cy-q*.12)],sun)
    draw.polygon([(cx+3,cy-q*1.45),(cx+q*.73,cy-q*.12),(cx+3,cy-q*.12)],spark)
    if tone=='mono':im=ImageOps.grayscale(im)
    return im.convert('RGBA')

def grade(im,text):
    tone=look(text)
    if tone=='mono':
        out=ImageOps.grayscale(im).convert('RGBA');out.putalpha(im.getchannel('A'));return out
    slopes,offsets={
        'warm':((1.12,1.0,.86),(14,6,0)), 'cold':((.78,1.01,1.12),(0,5,10)),
        'night':((.41,.57,.74),(4,8,18)), 'light':((1.1,1.1,1.08),(12,12,12)),
        'neutral':((1.07,.95,.89),(7,2,9))
    }[tone]
    lut=[max(0,min(255,round(i*f+o))) for f,o in zip(slopes,offsets) for i in range(256)]
    return im.point(lut+list(range(256)))

def extend(im,pad):
    # Grow by reflections of the current plane, including when a border exceeds a side.
    left,top,right,bottom=pad
    while left or top or right or bottom:
        w,h=im.size
        a,b,c,d=min(left,w),min(top,h),min(right,w),min(bottom,h)
        wide=Image.new('RGBA',(w+a+c,h+b+d));wide.paste(im,(a,b))
        if a:wide.paste(ImageOps.mirror(im.crop((0,0,a,h))),(0,b))
        if c:wide.paste(ImageOps.mirror(im.crop((w-c,0,w,h))),(w+a,b))
        if b:wide.paste(ImageOps.flip(wide.crop((0,b,wide.width,2*b))),(0,0))
        if d:wide.paste(ImageOps.flip(wide.crop((0,b+h-d,wide.width,b+h))),(0,b+h))
        im=wide
        left-=a;top-=b;right-=c;bottom-=d
    return im

def draw(item,base):
    assert item['route']=='simulate' and item['cfg'] is None
    if item['mode']=='create':return landscape(item)
    if item['mode']=='outpaint':return extend(base,item['pad'])
    return grade(base,item['instruction'])
