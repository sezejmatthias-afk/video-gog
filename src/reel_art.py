"""Procedural, offline illustrated animatics. No model, network, terminal or weights."""
import math,random,wave,subprocess
from pathlib import Path
import media
W,H=432,768

def draw_scene(index,kind,title,portrait,accent,source=None):
    from PIL import Image,ImageDraw,ImageFilter,ImageFont,ImageOps
    import numpy as np
    R=random.Random(439+index)
    dusk=kind in ('memory','clock','reveal')
    sky=(118,62,45) if dusk else (17,48,66)
    y=np.arange(H)[:,None,None]/H
    a=(np.array(sky)[None,None,:]*4*y*(1-y)+np.array([4,12,20])).astype('uint8')
    im=Image.fromarray(np.repeat(a,W,axis=1))
    d=ImageDraw.Draw(im,'RGBA')
    teal='#458481';pale='#a4cdc2';dark='#07141f';ink='#0c2634';warm='#ffc572';red='#ba462b'
    def poly(points,c):d.polygon(points,c)
    def oval(x,y,r,c):d.ellipse((x-r,y-r,x+r,y+r),c)
    def box(a,c):d.rectangle(a,c)
    def line(p,c,w=1):d.line(p,fill=c,width=w,joint='curve')
    def glow(x,y,r,c):
        for j in range(18,0,-1):oval(x,y,r*j/18,(*c,5+int((18-j)**1.45)))
    mx=313 if index%2 else 104
    glow(mx,167,118,(176,230,207));oval(mx,167,48,'#e1e3ba')
    for _ in range(37):
        x=R.randrange(-40,W);yy=R.randrange(130,380)
        box((x,yy,x+R.randrange(12,84),yy+2),(183,202,196,20))
    for depth in range(3):
        pt=[(-10,600)]+[(x,int(290+depth*54+42*math.sin(x*.024+index+depth)+R.uniform(-16,14))) for x in range(-10,460,13)]+[(450,600)]
        poly(pt,['#325263','#1d414c','#12323e'][depth])
    # Deep eaves with tile ridges, timber beams, a wet courtyard and warm window lattice.
    for x,base,sc in [(-50,436,.54),(429,410,.66),(216,480,1.0)]:
        def pt(u,v):return int(x+sc*u),int(base+sc*v)
        poly([pt(-165,0),pt(-165,-118),pt(165,-118),pt(165,0)],ink)
        for j in range(-3,4):
            u=j*44;col=['#915639','#733e31','#e89959','#ffc574'][(j+index)%4]
            poly([pt(u-17,-95),pt(u+17,-95),pt(u+17,-12),pt(u-17,-12)],col)
            for z in range(-12,18,8):line([pt(u+z,-95),pt(u+z,-12)],ink,2)
            for z in range(-81,-15,15):line([pt(u-17,z),pt(u+17,z)],dark,2)
            line([pt(u-21,-102),pt(u-21,0)],dark,7)
        poly([pt(-208,-160),pt(-179,-147),pt(-130,-151),pt(0,-205),pt(130,-151),pt(179,-147),pt(208,-160),pt(177,-103),pt(-177,-103)],dark)
        for u in range(-174,180,12):
            line([pt(u*.68,-184+abs(u)*.22),pt(u,-112-abs(u)**2*.00027)],'#224451',2)
        line([pt(-207,-158),pt(-154,-137),pt(0,-127),pt(154,-137),pt(207,-158)],teal,3)
        line([pt(-178,-103),pt(178,-103)],'#98472e',3)
        for u in [-146,146]:
            ax,ay=pt(u,-78);glow(ax,ay,37,(255,123,28))
            d.ellipse((ax-8,ay-13,ax+8,ay+13),'#fa7541')
            line([(ax,ay+12),(ax,ay+29)],red,2)
    box((0,480,W,H),ink)
    for i in range(265):
        x=R.randrange(W);yy=R.randrange(483,H);w=R.randrange(3,24)
        line([(x-w,yy),(x+w,yy)],(243,169,86,R.randint(40,130)) if abs((x%100)-50)<23 else (107,172,176,60),1)
    for i in range(6):line([(i*78,482),(i*265-460,768)],dark,2)
    if kind in ('door','reveal','clock','key','memory','letter','close'):
        box((0,0,W,H),'#0e242b')
        for x in range(-82,475,90):
            box((x,0,x+74,H),'#17343c')
            for j in range(35):
                y0=R.randrange(720);xx=x+R.randrange(75)
                line([(xx,y0),(xx,y0+R.randrange(34,141))],(94,139,130,23))
            box((x+74,0,x+78,H),'#050f16')
        glow(229,340,225,(255,155,62))
        box((218,0,223,H),'#ffca7e')
        for x in [40,255]:
            box((x,60,x+130,280),dark);box((x+8,70,x+122,270),'#b46a3b')
            for y0 in range(70,278,33):
                for xx in range(x+8,x+117,28):
                    line([(xx,y0),(xx+14,y0+16),(xx+28,y0),(xx+14,y0-16),(xx,y0)],ink,4)
            line([(x+69,70),(x+69,266)],ink,6)
            oval(x+67,368,45,dark);oval(x+66,368,37,'#744326')
            oval(x+66,368,30,'#221e1b');oval(x+66,368,13,warm)
            d.ellipse((x+28,366,x+103,452),outline='#d39450',width=8)
        if kind in ('clock','memory'):
            oval(216,365,161,dark);oval(216,365,154,'#936d42');oval(216,365,148,'#132b30')
            for n in range(60):
                c=math.cos(n*math.pi/30);s=math.sin(n*math.pi/30)
                line([(216+c*128,365+s*128),(216+c*142,365+s*142)],warm,4 if n%5==0 else 1)
            line([(155,427),(216,365),(222,245)],warm,6);oval(216,365,10,red)
        if kind=='letter':
            poly([(44,255),(350,210),(386,477),(80,520)],'#d4bc87')
            line([(44,255),(232,381),(350,210)],'#795537',3);oval(231,372,28,red)
            d.text((231,372),'封',font=ImageFont.truetype(media.FONT,23),fill=warm,anchor='mm')
    if kind in ('key','letter','close'):
        box((0,0,W,H),(0,9,15,116))
        c=(218,299)
        glow(216,354,172,(255,150,36))
        line([(85,0),(218,296)],'#b73c28',5)
        for delta,col in [(6,dark),(0,'#b98141'),(-2,'#ffda86')]:
            x,y1=c[0]+delta,c[1]
            d.ellipse((x-48,y1-48,x+48,y1+48),outline=col,width=11)
            line([(x,y1+49),(x+31,y1+213)],col,13)
            for offset in (165,200):line([(x+27,y1+offset),(x+64,y1+offset-8)],col,14)
        for j in range(11):line([(214+j%3,251),(200+j*3,278)],red,2)
    if kind in ('woman','mother','reveal','walk','back','rain','door'):
        x=142 if kind in ('mother','walk') else 272
        on=kind in ('reveal','mother','door','woman')
        sc=1.65 if on else .85
        y1=366 if on else 416
        def p(u,v):return (int(x+u*sc),int(y1+v*sc))
        def body(pts,c):poly([p(*u) for u in pts],c)
        old=kind=='mother'
        base='#427775' if old else '#8a2f2b'
        body([(-62,67),(-22,31),(25,34),(58,60),(94,258),(-107,264)],base)
        body([(-23,26),(23,20),(21,64),(-28,82)],'#b67954')
        body([(-36,10),(-33,-31),(-14,-51),(21,-41),(36,-7),(45,5),(35,10),(29,28),(18,37),(-7,27)],'#f1bb87')
        body([(-35,-37),(-15,-61),(20,-58),(38,-27),(8,-35),(-18,-10),(-24,42),(-49,76),(-38,10),(-48,-13)],'#19262a' if old else dark)
        oval(*p(-32,-44),int(19*sc),'#26373b' if old else dark)
        if old:
            for i in range(4):line([p(-40,-34+i*4),p(-12,-57+i),p(22,-46+i)],'#78938b',2)
        line([p(-55,-55),p(-17,-28)],warm,3)
        line([p(4,-10),p(23,-14),p(30,-11)],'#402f29',3)
        line([p(9,-5),p(27,-5)],'#372728',2);oval(*p(22,-5),2,dark)
        line([p(24,17),p(33,16)],red,2)
        body([(-29,33),(12,72),(30,41),(41,50),(-8,138),(-72,260),(-67,102)],'#19484e' if old else '#54222a')
        line([p(-29,35),p(11,75),p(33,42)],'#e4a36c',4)
        line([p(10,75),p(-52,219)],'#ae7255',3)
        for j in range(4):line([p(-51+j*13,94),p(-87+j*17,236)],(11,26,39,88),6)
        if not on:
            poly([p(-148,-52),p(-104,-82),p(-41,-109),p(7,-116),p(97,-91),p(154,-52)],'#cc442d')
            for xx in range(-143,154,30):line([p(5,-116),p(xx,-52)],'#7b2f28',2)
            line([p(51,-55),p(51,112)],'#ac8057',4)
    if source:
        with Image.open(source) as pic:im=ImageOps.fit(pic.convert('RGB'),(W,H))
        d=ImageDraw.Draw(im,'RGBA')
    for j in range(110):
        line([(0,j),(W,j)],(1,9,18,int(165*(1-j/110))),1)
    for j in range(255):
        line([(0,H-j-1),(W,H-j-1)],(1,9,18,int(237*(1-j/255))),1)
    return np.array(im)

def animate(path,number,kind,seconds,fps,caption='',source=None,check=lambda:None):
    import numpy as np,cv2
    cv2.setNumThreads(1)
    from PIL import Image,ImageDraw,ImageFont
    bg=draw_scene(number,kind,caption,'','',source)
    font=lambda n:ImageFont.truetype(media.FONT,n)
    tag=Image.new('RGBA',(W,H));d=ImageDraw.Draw(tag)
    d.line((25,36,25,50),fill='#e28752',width=3)
    d.text((36,33),'分镜预演    /    '+str(number).zfill(2),font=font(13),fill='#fff0cf')
    if number==1 and caption:
        d.text((W//2,548),'  '.join(caption[:7]),font=font(38),fill='#fce1b0',anchor='mm',stroke_width=1,stroke_fill='#392a23')
        d.line((136,588,296,588),fill='#ca8d56')
    top=np.asarray(tag);m=top[:,:,3]>0
    rng=random.Random(number);rain=[(rng.randrange(460),rng.randrange(824),rng.randint(310,670)) for _ in range(105)]
    sparks=[(rng.randrange(W),rng.randrange(H),rng.random()) for _ in range(58)]
    cmd=[str(media.FFMPEG),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','17','-threads','3','-pix_fmt','yuv420p',str(path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        frames=round(seconds*fps)
        for i in range(frames):
            if i%fps==0:check()
            t=i/fps;u=i/max(1,frames-1);ease=u*u*(3-2*u)
            scale=1.055+(.073*ease if number%3==1 else .028*(1-ease))
            mat=cv2.getRotationMatrix2D((W*.5,H*.45),0,scale);mat[0,2]+=(ease-.5)*19*(-1 if number%2 else 1)
            im=cv2.warpAffine(bg,mat,(W,H))
            if kind in ('walk','rain','back','house','woman'):
                layer=im.copy()
                for x,y,v in rain:
                    yy=int((y+t*v)%824)-24;xx=int((x-t*39)%460)
                    cv2.line(layer,(xx,yy),(xx-2,yy+int(v/18)),(158,192,199),1,cv2.LINE_AA)
                cv2.addWeighted(layer,.32,im,.68,0,dst=im)
                for x,y,v in sparks[:9]:
                    if y<510:continue
                    size=int((t*19+v*24)%24);cv2.ellipse(im,(x,y),(size,size//5),0,0,360,(80,114,123),1)
            else:
                for x,y,v in sparks:
                    b=round(80+65*math.sin(t*2+v*10))
                    cv2.circle(im,(int(x+9*math.sin(t+v*10)),int((y-t*(13+v*14))%H)),1,(b,round(b*.75),43),-1)
            im[m]=top[m,:3]
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=30):raise RuntimeError('animatic encoding failed')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stderr.close()

def score(path,duration,kind,beats):
    import numpy as np
    sr=48000;count=round(duration*sr)
    data=np.zeros(count,dtype=np.float32)
    rng=np.random.default_rng(728)
    def tone(start,dur,hz,level,decay=.95,attack=.018):
        pos=int(start*sr);n=min(count-pos,int(dur*sr))
        if n<=0:return
        t=np.arange(n)/sr;env=np.minimum(t/attack,1)*np.exp(-t/decay)*np.minimum((dur-t)*10,1)
        data[pos:pos+n]+=level*env*(np.sin(hz*6.283185*t)+.16*np.sin(hz*12.568*t+.15))
    if kind=='effect':
        for s in [0.32,0.63,1.11,*beats]:
            for j,f in enumerate((1218,1705,875,3124)):tone(s+.036*j,1.4,f,.074,.27+j*.069,.002)
        for s in beats:tone(s-.12,1.2,73,.21,.29)
    elif kind=='music':
        for i in range(0,int(duration),4):
            root=[73.42,65.41,55,58.27,49][i//4%5]
            tone(i,5.8,root,.18,4,.87);tone(i,4.3,root*1.5,.078,3,.62)
            tone(i+1.3,4,root*4,.05,1.42);tone(i+2.55,3,root*6,.023,1.8)
        for s in np.arange(2,duration,1.08):
            if s<duration-3:tone(s,.46,46,.12,.116)
    else:
        noise=rng.standard_normal(count)*.043
        data+=np.convolve(noise,np.ones(6)/6,mode='same')
        for t in np.arange(.15,duration,.29):tone(t,.1,rng.uniform(410,951),.013,.03)
    data*=np.minimum(1,np.minimum(np.arange(count)/1200,np.arange(count)[::-1]/24000))
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,sr,0,'NONE','not compressed'));f.writeframes((np.clip(data,-.94,.94)*32767).astype('<i2').tobytes())
