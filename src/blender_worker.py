"""Executed only inside a fresh offline Blender instance with auto-execution disabled."""
import bpy,sys,json,math,re,struct
from mathutils import Vector,Quaternion,Matrix
from math import sin,cos,pi,radians,sqrt,floor,atan2
from pathlib import Path
V=Vector
cfg=json.loads(Path('args.json').read_text(encoding='utf8'))
scene=bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def log(s):Path('progress.txt').write_text(s,encoding='utf8')
def finish(v):Path('result.json').write_text(json.dumps(v,ensure_ascii=False),encoding='utf8')
def update():bpy.context.view_layer.update()
def select_frame(frame):
    scene.frame_set(int(floor(frame)),subframe=frame-floor(frame));update()
def mesh(o):return o.type in ('MESH','CURVE','FONT','SURFACE','META')
def bounds(obs):
    update()
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[e.matrix_world@V(v) for o in obs if mesh(o) and not o.hide_render for e in [o.evaluated_get(dg)] for v in e.bound_box]
    if not pts:return V((0,0,0)),V((0,0,0))
    return V(tuple(min(q[i] for q in pts) for i in range(3))),V(tuple(max(q[i] for q in pts) for i in range(3)))
def load(path):
    path=Path(path);ext=path.suffix.lower();fp=str(path)
    existed=set(bpy.data.objects);old=set(bpy.data.actions)
    log('读取 '+ext.upper().lstrip('.')+' 资产')
    if ext=='.blend':
        with bpy.data.libraries.load(fp,link=False) as (src,dst):
            dst.objects=list(src.objects)
        for o in dst.objects:
            if o and o.name not in scene.objects:scene.collection.objects.link(o)
        if any(o.library is not None for o in bpy.data.objects):raise ValueError('请将外链资产本地化后再导入。')
    elif ext in ('.glb','.gltf'):
        if ext=='.glb':
            with path.open('rb') as f:
                h=f.read(20)
                if h[:4]!=b'glTF' or h[16:]!=b'JSON':raise ValueError('需要 GLB 2.0。')
                meta=json.loads(f.read(min(struct.unpack('<I',h[12:16])[0],67108864)))
        else:meta=json.loads(path.read_text(encoding='utf-8-sig'))
        if any(x.get('uri') and not x['uri'].startswith('data:') for k in ('buffers','images') for x in meta.get(k,[])):
            raise ValueError('请使用已嵌入贴图和网格的 GLB 或 glTF。')
        bpy.ops.import_scene.gltf(filepath=fp,import_pack_images=True,disable_bone_shape=True)
    elif ext=='.fbx':bpy.ops.import_scene.fbx(filepath=fp,use_image_search=False,use_anim=True)
    elif ext=='.obj':
        # Keep OBJ geometry self-contained. Do not resolve material paths from an uploaded file.
        file=Path('local.obj')
        with path.open('rb') as src,file.open('wb') as dest:
            for line in src:
                if not line.lstrip().lower().startswith((b'mtllib',b'call ',b'csh ')):dest.write(line)
        bpy.ops.wm.obj_import(filepath=str(file.resolve()))
    elif ext=='.bvh':bpy.ops.import_anim.bvh(filepath=fp,target='ARMATURE',use_fps_scale=True)
    elif ext=='.ply':bpy.ops.wm.ply_import(filepath=fp)
    elif ext=='.stl':bpy.ops.wm.stl_import(filepath=fp)
    else:raise ValueError('不支持的资产。')
    obs=[o for o in bpy.data.objects if o not in existed and o.name in scene.objects]
    if not obs:raise ValueError('文件中没有可导入对象。')
    if len(obs)>12000:raise ValueError('单个资产超过 12000 个对象，请精简后导入。')
    for o in obs:
        if o.type=='LIGHT':o.hide_render=True
    actions=[a for a in bpy.data.actions if a not in old]
    select_frame(1)
    return obs,actions
def rig(obs):return max((o for o in obs if o.type=='ARMATURE'),key=lambda o:len(o.pose.bones),default=None)
def info(obs,actions):
    a,b=bounds(obs)
    bones=list(rig(obs).pose.bones.keys()) if rig(obs) else []
    clips=[dict(name=x.name,first=round(x.frame_range[0],3),last=round(x.frame_range[1],3)) for x in actions if x.frame_range[1]>x.frame_range[0]]
    if not any(mesh(o) for o in obs) and not bones:raise ValueError('未找到可用网格或骨骼。')
    return dict(meshes=sum(mesh(o) for o in obs),size=[round(x,3) for x in b-a],bones=len(bones),boneNames=bones[:512],clips=clips[:120],
                cameras=sum(o.type=='CAMERA' for o in obs),external=sum(im.source=='FILE' and not im.packed_file for im in bpy.data.images))
def link(o):
    scene.collection.objects.link(o);return o
def null(name):
    o=link(bpy.data.objects.new(name,None));o.empty_display_size=.08;return o
def key(o,frame,attrs=('location','rotation_euler')):
    for a in attrs:o.keyframe_insert(data_path=a,frame=frame)
def bone_id(s):
    v=s.split(':')[-1].lower().replace('mixamorig','').replace('bip001','').replace('def-','')
    v=re.sub('[^a-z0-9\u4e00-\u9fff]','',v)
    v=v.replace('left','l').replace('right','r')
    if v.endswith(('l','r')) and v[:-1] in ('upperarm','forearm','thigh','shin','hand','foot','arm','leg','shoulder','calf','upperleg','lowerleg','lowerarm'):v=v[-1]+v[:-1]
    v=v.replace('upperarm','arm').replace('lowerarm','forearm').replace('thigh','upleg').replace('upperleg','upleg').replace('lowerleg','leg').replace('shin','leg').replace('calf','leg').replace('wrist','hand')
    return {'pelvis':'hips','hip':'hips','spine001':'spine1','spine002':'spine2','spine01':'spine','spine02':'spine1','spine03':'spine2'}.get(v,v)
def links(src,dst,overrides):
    byid={bone_id(b.name):b for b in src.pose.bones}
    custom={}
    for line in overrides.splitlines():
        if not line.strip():continue
        if '=' not in line:raise ValueError('映射请每行使用 源骨骼=目标骨骼。')
        a,b=(s.strip() for s in line.split('=',1))
        if a not in src.pose.bones or b not in dst.pose.bones:raise ValueError('映射中不存在的骨骼 '+line)
        custom[b]=src.pose.bones[a]
    pairs=[]
    for target in dst.pose.bones:
        source=custom.get(target.name) or src.pose.bones.get(target.name) or byid.get(bone_id(target.name))
        if source:
            basis=(dst.matrix_world@target.bone.matrix_local).to_quaternion().inverted()@(src.matrix_world@source.bone.matrix_local).to_quaternion()
            pairs.append((source,target,basis))
    if not pairs:raise ValueError('骨骼名称不匹配，请填写自定义映射。')
    return pairs
def choose_action(owner,actions,name):
    if not name:return
    action=next((a for a in actions if a.name==name or re.sub(r'\.\d{3}$','',a.name)==name),None)
    if not action:raise ValueError('找不到选中的动作片段。')
    anim=owner.animation_data_create()
    for track in anim.nla_tracks:track.mute=True
    anim.action=action
    if hasattr(action,'slots') and len(action.slots):
        slot=next((s for s in action.slots if s.target_id_type=='OBJECT'),None)
        if slot:anim.action_slot=slot
def retime(obs,acts,tr,N,record):
    dst=rig(obs);extra=[];src=dst;pairs=[]
    if tr['motion']:
        extra,acts=load(cfg['files'][tr['motion']]);src=rig(extra)
        for o in extra:o.hide_render=True
        if not src or not dst:raise ValueError('找不到骨骼。')
        pairs=links(src,dst,tr['mapping'])
        record.append(tr['name']+' · 已匹配 '+str(len(pairs))+' / '+str(len(dst.pose.bones))+' 根目标骨骼')
    if tr['clip']:
        if not src:raise ValueError('独立动作片段选择需要骨架，物体动画请沿用原片段。')
        choose_action(src,acts,tr['clip'])
    if not acts and not pairs:return
    default=max([float(a.frame_range[1]) for a in acts]+[1])
    first=tr['begin'];last=tr['end'] or (float(src.animation_data.action.frame_range[1]) if src and src.animation_data and src.animation_data.action else default)
    if last<first:last=first
    if tr['freeze']:last=first
    def source_time(frame):
        u=max(0,min(1,((frame-1)*100/(N-1)-tr['delay'])/(tr['until']-tr['delay'])))
        return first+(last-first)*((u*tr['loops'])%1 if u<1 else 1)
    if pairs:
        samples=[]
        for f in range(1,N+1):
            select_frame(source_time(f))
            samples.append([(q@s.matrix_basis.to_quaternion()@q.inverted(),q@s.location.copy()) for s,t,q in pairs])
        dst.animation_data_clear()
        for _,t,_ in pairs:t.rotation_mode='QUATERNION'
        for f,pack in enumerate(samples,1):
            for (s,t,_),(rot,loc) in zip(pairs,pack):
                if f>1 and t.rotation_quaternion.dot(rot)<0:rot.negate()
                t.rotation_quaternion=rot
                t.keyframe_insert(data_path='rotation_quaternion',frame=f)
                if not t.parent and tr['root']:
                    t.location=loc*t.bone.length/max(.0001,s.bone.length)
                    t.keyframe_insert(data_path='location',frame=f)
        for o in extra:bpy.data.objects.remove(o,do_unlink=True)
    else:
        # Shift actions onto NLA tracks. Preserve each native action and slot.
        for o in obs:
            ad=o.animation_data
            if not ad or not ad.action:continue
            a=ad.action;slot=getattr(ad,'action_slot',None)
            ad.action=None
            for row in ad.nla_tracks:row.mute=True
            row=ad.nla_tracks.new()
            st=row.strips.new('镜头动作',1,a)
            if slot and hasattr(st,'action_slot'):st.action_slot=slot
            st.action_frame_start=first;st.action_frame_end=max(first+.01,last)
            st.use_animated_time=True
            for f in range(1,N+1):
                st.strip_time=source_time(f);st.keyframe_insert('strip_time',frame=f)
            st.frame_end=N+1
            if dst and o==dst and not tr['root']:
                for b in o.pose.bones:
                    if not b.parent and bone_id(b.name) in ('hips','root'):
                        # Keep vertical weight transfer but suppress horizontal drift in the root's rest frame.
                        con=b.constraints.new('LIMIT_LOCATION');con.owner_space='LOCAL'
                        axis=max(range(3),key=lambda i:abs((b.bone.matrix_local.to_3x3().col[i])[2]))
                        for i,letter in enumerate('xyz'):
                            if i!=axis:
                                setattr(con,'use_min_'+letter,True);setattr(con,'use_max_'+letter,True)
    select_frame(1)

materials={}
def mat(h):
    if h not in materials:
        rgb=[(int(h[i:i+2],16)/255)**2.2 for i in (0,2,4)]+[1]
        m=bpy.data.materials.new('VG · '+h);m.diffuse_color=rgb;m.use_nodes=True
        node=next(a for a in m.node_tree.nodes if a.type=='BSDF_PRINCIPLED')
        node.inputs['Base Color'].default_value=rgb;node.inputs['Roughness'].default_value=.62
        materials[h]=m
    return materials[h]
def primitive(p,name,kind,xyz,dims,h,edge=0):
    if kind=='ball':bpy.ops.mesh.primitive_uv_sphere_add(segments=18,ring_count=12)
    elif kind=='cyl':bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=1,depth=2)
    else:bpy.ops.mesh.primitive_cube_add(size=2)
    o=bpy.context.object;o.name=name
    if p:o.parent=p
    o.location=xyz
    if kind=='ball':
        for poly in o.data.polygons:poly.use_smooth=True
    if edge:
        o.data.transform(Matrix.Diagonal((*[v/2 for v in dims],1)))
        m=o.modifiers.new('Soft edge','BEVEL');m.width=edge;m.segments=3
    else:o.scale=[v/2 for v in dims]
    o.data.materials.append(mat(h));return o
def box(p,name,xyz,dims,h,e=.012):return primitive(p,name,'box',xyz,dims,h,e)
def ball(p,name,xyz,dims,h):return primitive(p,name,'ball',xyz,dims,h)
def decorate(idx):
    if idx==4:return
    a=null(['白棚','列车站台','室内','公园'][idx])
    def b(x,y,z,l,w,h,c,edge=.01):return box(a,'布景',(x,y,z),(l,w,h),c,edge)
    b(0,0,-.08,50,50,.16,'b6c6c5' if idx!=3 else 'b4c4a1')
    if idx==0:
        b(0,6,4,35,.2,8,'cedada')
        for i in range(-6,7):b(i,0,.002,.01,18,.004,'96aaaa',0)
        for i in range(-5,6):b(0,i,.002,18,.01,.004,'96aaaa',0)
    if idx==1:
        b(0,5.55,1.5,32,1.8,2.9,'d7ded9',.12)
        b(0,4.62,.93,32,.09,.19,'c36637')
        b(0,4.625,2.62,32,.08,.12,'2e5960')
        for k in range(-12,13,2):
            b(k,4.608,1.86,1.63,.086,.91,'35515c',.035)
            b(k,4.548,1.86,.034,.04,.92,'a1abab')
        for k in range(-9,11,3):
            b(k+.6,2.62,1.89,.14,.18,3.76,'476672')
            b(k+.6,1.1,3.55,.15,4,.15,'456476')
            b(k+.62,1.08,3.46,.09,2.6,.024,'ffeac0')
        b(0,1.2,3.78,25,4.65,.21,'4b6a72')
        b(0,3,.006,28,.17,.012,'e8bb5b')
        b(0,3.73,.009,28,.5,.018,'536469')
        for i in range(-9,10):b(i,1,.003,.01,6,.006,'91a6a5',0)
    if idx==2:
        b(0,4,2.1,16,.18,4.2,'cfbea6');b(0,3.85,.135,16,.2,.27,'6f5242')
        for i in [-2.5,0,2.5]:
            b(i,3.815,2.36,1.95,.14,1.9,'e9e1c9')
            b(i,3.71,2.36,1.8,.08,1.79,'8faab3')
            b(i,3.65,2.36,.065,.1,1.85,'eee3d0')
            b(i,3.65,2.36,1.9,.1,.064,'eee3d0')
        b(0,0,.006,6,3.6,.01,'a58069')
    if idx==3:
        b(0,0,.004,15,3,.008,'d7c8a9')
        for i in range(-5,6):
            x=i*1.85;y=4.7+.84*sin(i*3)
            b(x,y,1.48,.25,.28,2.98,'76543f')
            for k in [-1,0,1]:ball(a,'树冠',(x+k*.53,y,2.8+cos(i+k)*.58),(2.1,1.8,2.1),'648976' if i%2 else '587761')
def prop(name,parent):
    if name=='parcel':
        box(parent,'行李箱',(0,0,.31),(.47,.25,.6),'cb773b',.056)
        for x in [-.15,.15]:box(parent,'皮扣',(x,0,.31),(.037,.26,.61),'7c4e34')
        box(parent,'拉手',(0,0,.65),(.17,.036,.084),'5b4339')
    if name=='cube':box(parent,'道具块',(0,0,.5),(1,1,1),'c88d56',.045)
    if name=='bench':
        for y in [-.17,0,.17]:box(parent,'长椅',(0,y,.443),(1.55,.156,.065),'9e6941')
        for x in [-.68,.68]:
            for y in [-.16,.16]:box(parent,'支腿',(x,y,.213),(.065,.075,.426),'415159')
    if name=='letter':
        box(parent,'信封',(0,0,0),(.235,.013,.14),'f5d08b',.003)
        for sign in [-1,1]:
            o=box(parent,'折边',(.058*sign,-.009,.023),(.145,.004,.006),'b67a4e',.001);o.rotation_euler.y=-sign*.62
        ball(parent,'印章',(0,-.012,-.013),(.033,.009,.033),'a64b39')
def tween(rows,t,kind='smooth'):
    if len(rows)==1 or t<=rows[0]['t']:return dict(rows[0])
    if t>=rows[-1]['t']:return dict(rows[-1])
    i=next(i for i,k in enumerate(rows) if k['t']>t);a,b=rows[i-1:i+1]
    u=(t-a['t'])/(b['t']-a['t'])
    if kind=='smooth':u=u*u*(3-2*u)
    if kind=='hold':u=0
    return {k:(a[k]+(b[k]-a[k])*u) for k in a}
def pose_weights(rows,t,kind):
    vals=[]
    for i in range(9):
        vals.append(tween([dict(t=v['t'],w=int(v['pose']==i)) for v in rows],t,kind)['w'])
    return vals
def mannequin(parent,tr,N,fps,ease,index):
    suit=['eee9d8','78a8aa','cc9269','9a9bb8'][index%4];pants=['73898b','476574','755c51','5d6680'][index%4];skin='ebdabe'
    def limb(name,width,color,start=None):
        o=primitive(parent,name,'cyl',(0,0,0),(width,width,1),color)
        o.rotation_mode='QUATERNION'
        return o
    def segment(o,a,b,f):
        d=b-a;o.location=(a+b)*.5;o.scale.z=max(.001,d.length*.5)
        q=d.to_track_quat('Z','Y')
        if q.dot(o.rotation_quaternion)<0:q.negate()
        o.rotation_quaternion=q;key(o,f,('location','rotation_quaternion','scale'))
    hips=ball(parent,'骨盆',(0,0,0),(.34,.245,.255),pants)
    chest=ball(parent,'胸腔',(0,0,0),(.438,.28,.57),suit)
    spine=limb('腰',.268,suit);neck=limb('颈',.126,skin)
    head=ball(parent,'头部',(0,0,0),(.253,.265,.331),skin)
    ball(head,'面向',(0,-.975,-.055),(.36,.4,.33),skin)
    arms=[];legs=[];hands=[]
    for k in [-1,1]:
        side='右' if k<0 else '左'
        a=[ball(parent,side+'肩',(0,0,0),(.155,.15,.165),suit),limb(side+'上臂',.129,suit),ball(parent,side+'肘',(0,0,0),(.124,.124,.124),suit),limb(side+'前臂',.104,suit),ball(parent,side+'手掌',(0,0,0),(.091,.122,.15),skin)]
        arms.append(a);hands.append(a[-1])
        legs.append([limb(side+'大腿',.161,pants),ball(parent,side+'膝',(0,0,0),(.144,.14,.15),pants),limb(side+'小腿',.128,pants),ball(parent,side+'足',(0,0,0),(.121,.24,.102),'40505a')])
    steps=[tween(tr['keys'],100*i/(N-1),ease) for i in range(N)]
    dist=[0]
    for a,b in zip(steps,steps[1:]):dist.append(dist[-1]+math.hypot(b['x']-a['x'],b['y']-a['y'])*1.8/tr['size'])
    for i,v in enumerate(steps):
        f=i+1;t=100*i/(N-1);w=pose_weights(tr['keys'],t,ease)
        sit=w[5];reach=w[3]+w[4];gait=dist[i]*pi/.48
        walk=min(1,(dist[min(i+2,N-1)]-dist[max(0,i-2)])*fps/2)
        phase=sin(gait);static=(1-walk)*w[1]
        hipZ=.919-.39*sit-.043*(walk*abs(phase)+static)
        base=V((0,0,hipZ));torso=base+V((0,-.053*reach-.081*sit,.337))
        hips.location=base;chest.location=torso
        segment(spine,base,torso,f);segment(neck,torso+V((0,0,.16)),torso+V((0,0,.315)),f)
        head.location=torso+V((0,-.023,.363));head.rotation_euler=(.24*w[7],.05*w[6],radians(v['head'])-1.13*w[6])
        for o in [hips,chest,head]:key(o,f)
        for side,arm,leg in zip([-1,1],arms,legs):
            sx=side*.112
            step=side*(.23*walk*phase+.205*static)
            lift=walk*.094*max(0,cos(gait)*side)
            ankle=V((sx,-step*(1-sit)-.425*sit,.086+lift))
            joint=base+V((sx*.85,0,0))
            axis=(ankle-joint);axislen=axis.length;axis.normalize()
            mid=V((0,axis.z,-axis.y)).normalized()
            knee=(joint+ankle)/2+mid*sqrt(max(0,.421**2-(axislen*.5)**2))
            segment(leg[0],joint,knee,f);segment(leg[2],knee,ankle,f)
            leg[1].location=knee;leg[3].location=ankle+V((0,-.041,-.035))
            leg[3].rotation_euler.x=-.35*lift/.094
            for o in [leg[1],leg[3]]:key(o,f)
            lead=side==-1;extend=w[4]+w[7]+w[8]+(w[3] if lead else 0)
            wave=w[2] if lead else 0
            angle=(.104+1.06*extend+.63*sit-.34*(step/.23)+radians(v['arm'])*lead)
            shoulder=torso+V((side*.211,0,.123))
            turn=1.36*wave+.13
            elbow=shoulder+V((side*sin(turn),-sin(angle)*cos(turn),-cos(angle)*cos(turn)))*.305
            bend=angle+.18+.45*extend+.62*sit+.65*w[7]
            palm=elbow+V((-side*(.29*extend+.11*wave),-sin(bend)*(1-wave)-.17*wave,-cos(bend)*(1-wave)+.94*wave)).normalized()*.29
            if wave:palm.x+=wave*.07*sin(i/fps*8)
            segment(arm[1],shoulder,elbow,f);segment(arm[3],elbow,palm,f)
            arm[0].location=shoulder;arm[2].location=elbow;arm[4].location=palm;arm[4].rotation_euler.x=-bend
            for o in [arm[0],arm[2],arm[4]]:key(o,f)
    return hands[0]

def create_track(tr,idx,N,fps,ease,notes):
    tag=tr['asset'];root=null('T%02d · '%(idx+1)+tr['name']);item=null('对地与比例');item.parent=root
    hand=None;scale=1
    if tag=='human':
        scale=tr['size']/1.78;hand=mannequin(item,tr,N,fps,ease,idx)
    elif tag in ('parcel','bench','cube','letter'):
        prop(tag,item);scale=tr['size']/{'parcel':.69,'bench':.475,'cube':1,'letter':.14}[tag]
        if tag=='letter' and not tr['carry']:item.location.z=tr['size']*.5
    else:
        obs,acts=load(cfg['files'][tag]);body=rig(obs)
        retime(obs,acts,tr,N,notes)
        low,high=bounds(obs);ext=high-low
        scale=tr['size']/max(.0001,ext.z if ext.z>.0001 else max(ext))
        item.location=V((-(low.x+high.x)/2,-(low.y+high.y)/2,-low.z if not tr['carry'] else -(low.z+high.z)/2))*scale
        for o in obs:
            if o.type=='CAMERA':o.hide_render=True
            if not o.parent:o.parent=item
        if body:
            bone=next((b for b in body.pose.bones if bone_id(b.name)=='rhand'),None)
            if bone:hand=(body,bone)
        elif any(k['pose'] for k in tr['keys']):notes.append(tr['name']+' · 静态模型只应用位置和旋转。')
    item.scale=(scale,scale,scale)
    for f in range(1,N+1):
        t=100*(f-1)/(N-1);v=tween(tr['keys'],t,ease)
        root.location=(v['x'],v['y'],v['z']);root.rotation_euler.z=radians(v['r']);key(root,f)
    return root,hand
def point(h):
    if isinstance(h,tuple):
        obj,b=h
        return obj.matrix_world@((b.head+b.tail)/2)
    if not h:raise ValueError('未找到手掌。请使用人偶或带 RightHand 骨骼的角色。')
    return h.matrix_world.translation
def tracking(objects,plan,N):
    for tr,(root,hand) in zip(plan['tracks'],objects):
        if not tr['carry']:continue
        first=objects[tr['carry']-1][1];second=objects[tr['give']-1][1] if tr['give'] else None
        for f in range(1,N+1):
            select_frame(f);t=100*(f-1)/(N-1)
            a=point(first)
            if tr['give']:
                alpha=max(0,min(1,(t-tr['when']+5)/10));a=a.lerp(point(second),alpha*alpha*(3-2*alpha))
            v=tween(tr['keys'],t,plan['ease']);root.location=a+V((v['x'],v['y'],v['z']))
            key(root,f,('location',))
def camera_for(plan,N):
    cam=link(bpy.data.objects.new('VG · 摄影机',bpy.data.cameras.new('导演机位')))
    cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=24
    cam.data.clip_start=.025;cam.data.clip_end=1400
    for f in range(1,N+1):
        v=tween(plan['camera'],100*(f-1)/(N-1),plan['ease'])
        a=radians(v['yaw']);d=v['distance']
        cam.location=(v['pan']+d*sin(a),v['depth']-d*cos(a),v['height'])
        cam.rotation_euler=(pi/2-atan2(v['height']-v['focus'],d),0,a)
        cam.data.lens=12/math.tan(radians(v['fov'])/2)
        key(cam,f);cam.data.keyframe_insert('lens',frame=f)
    return cam
def lighting(key):
    night=key=='night';warm=key=='warm'
    world=bpy.data.worlds.new('VG · 环境')
    scene.world=world;world.color=(.14,.2,.29) if night else (.59,.72,.81)
    world.use_nodes=True
    node=next(x for x in world.node_tree.nodes if x.type=='BACKGROUND')
    node.inputs['Color'].default_value=(*world.color,1)
    node.inputs['Strength'].default_value=.26 if night else .57
    def area(name,pos,col,energy,size):
        a=bpy.data.lights.new(name,'AREA');a.energy=energy;a.shape='DISK';a.size=size;a.color=col
        light=link(bpy.data.objects.new(name,a));light.location=pos;light.rotation_euler=(V((0,0,1))-V(pos)).to_track_quat('-Z','Y').to_euler()
    area('主光',(-3,-3.8,5.4),(1,.73,.46) if warm else (.48,.66,1) if night else (1,.87,.73),840 if not night else 290,4.8)
    area('填充',(4.3,-1,3.8),(.56,.79,1),335 if not night else 130,4.2)
    area('边光',(1.5,3.5,4.5),(1,.53,.21),1050 if warm else 640,2.5)
def build():
    scene.name=cfg['title'][:42];plan=cfg['plan'];N=cfg['frames'];fps=cfg['fps'];notes=[]
    folder=Path(cfg['folder']);quality=cfg['quality']
    scene.frame_start=1;scene.frame_end=N;scene.render.fps=fps
    scene.render.fps_base=1
    src=None
    if plan['scene']:
        objects,actions=load(cfg['files'][plan['scene']])
        src=next((o for o in objects if o.type=='CAMERA' and o.name.startswith('VG · 摄影机')),None) or next((o for o in objects if o.type=='CAMERA'),None)
        if plan['native'] and not src:raise ValueError('场景文件缺少摄影机。')
    else:decorate(plan['set'])
    lighting(plan['light'])
    objects=[]
    for idx,tr in enumerate(plan['tracks']):
        log('编排 '+str(idx+1)+' / '+str(len(plan['tracks']))+' · '+tr['name'])
        objects.append(create_track(tr,idx,N,fps,plan['ease'],notes))
    tracking(objects,plan,N)
    scene.camera=src if plan['native'] else camera_for(plan,N)
    for k in sorted(set(t['t'] for track in plan['tracks']+[{'keys':plan['camera']}] for t in track['keys'])):
        scene.timeline_markers.new(str(k)+'%',frame=1+round((N-1)*k/100))
    r=scene.render
    r.resolution_percentage=100
    w,h={'16:9':(1920,1080),'9:16':(1080,1920),'1:1':(1280,1280)}[cfg['ratio']]
    factor=.4 if quality in ('motion','full') else .5 if quality!='final' else 1
    light=quality in ('director','economy')
    if light:
        factor=(640 if quality=='director' else 384)/max(w,h)
        r.use_simplify=True
        r.simplify_subdivision_render=0
        r.threads_mode='FIXED';r.threads=4
        if hasattr(scene.cycles,'texture_limit_render'):scene.cycles.texture_limit_render='1024'
    r.resolution_x=int(round(w*factor/2))*2;r.resolution_y=int(round(h*factor/2))*2
    r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.compression=14
    r.use_compositing=False;r.use_sequencer=False;r.film_transparent=False
    scene.render.filepath='//VG-render-'
    r.engine='BLENDER_WORKBENCH'
    shade=scene.display.shading
    shade.light='STUDIO';shade.color_type='MATERIAL';shade.show_shadows=True;shade.show_cavity=True
    shade.cavity_type='WORLD';shade.show_specular_highlight=True
    shade.background_type='WORLD';scene.display.render_aa='5'
    if light:
        shade.show_cavity=False;shade.show_shadows=False
        scene.display.render_aa='FXAA'
    if quality=='final':
        r.threads_mode='FIXED';r.threads=max(2,min(12,(__import__('os').cpu_count() or 4)-2))
        r.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True
        scene.cycles.max_bounces=4;scene.cycles.device='CPU'
        scene.cycles.adaptive_threshold=.08
    else:scene.view_settings.view_transform='Standard'
    select_frame(1)
    for ob in scene.objects:ob.select_set(False)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                v=area.spaces.active;v.region_3d.view_perspective='CAMERA';v.overlay.show_overlays=False
                v.shading.color_type='MATERIAL';v.shading.show_cavity=True
    for im in bpy.data.images:
        if im.source=='FILE' and not im.packed_file:
            notes.append('未嵌入的贴图 '+im.name+' 可能需要重新定位。')
    for txt in list(bpy.data.texts):txt.use_module=False
    log('保存可编辑镜头工程')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'scene.blend'),compress=True,relative_remap=False)
    for n,f in enumerate(cfg['indices']):
        log('Blender 渲染 '+str(n+1)+' / '+str(len(cfg['indices']))+' · F'+str(f))
        select_frame(f);r.filepath=str(folder/('still-%04d.png'%n))
        bpy.ops.render.render(write_still=True)
    return dict(notes=notes[:16],frames=N,version=bpy.app.version_string,objects=len(scene.objects),
                width=r.resolution_x,height=r.resolution_y)
if cfg['op']=='inspect':finish(info(*load(cfg['path'])))
else:finish(build())
