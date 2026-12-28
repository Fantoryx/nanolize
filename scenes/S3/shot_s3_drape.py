"""S3 only. Ease the armholes onto the lowered arms and let the cloth
crease where the two men bend. Work in mm on the existing cut pieces.
All offsets follow the character rigs, including the stitched edges.
"""
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree

def curve(t,a,b):
    x=((t-a)/(b-a)).clip(0,1)
    return x*x*(3-2*x)

def bell(t):
    return np.exp(-t*t)

def tuck(t,w):
    u=t/w
    return .70*bell((u-1.31)*.78)-bell(u)

def crease(x,y,x0,y0,x1,y1,rise,w):
    dx,dy=x1-x0,y1-y0
    L=np.hypot(dx,dy)
    u=(((x-x0)*dx+(y-y0)*dy)/(L*L)).clip(0,1)
    a=4*u*(1-u)
    z=((x-x0)*dy-(y-y0)*dx)/L-rise*a
    return a**1.15*tuck(z,w*(.5+.5*a))

def fan(x,y,marks):
    # start, end, arc height, width, depth of each pressed fold
    return sum(h*crease(x,y,*mark) for *mark,h in marks)


def points(mesh):
    xyz=np.empty((len(mesh.vertices),3),'f')
    mesh.shape_keys.key_blocks[0].data.foreach_get('co',xyz.ravel())
    return xyz*1000.

def fold(o,name,delta,track):
    k=o.shape_key_add(name=name,from_mix=False)
    k.data.foreach_set('co',((points(o.data)+delta)*.001).astype('f').ravel())
    for f,w in track:
        k.value=w
        k.keyframe_insert('value',frame=f)
    o.data.update()

def hang(m,delta,xyz,sleeve,arc,t):
    # Round the sewn armhole where the stripes turn down the sleeve.
    x,y,z=xyz.T
    sg=np.sign(x)
    d=curve(abs(x),117,154)*curve(z,1436,1508)*curve(abs(x),304,245)
    d*=curve(y,-142,-81)*curve(y,115,55)
    # Ease the cap into a curve along the top seam.
    band=curve(abs(x),100,162)*curve(abs(x),237,169)*curve(z,1476,1527)
    pinch=band*bell((y+22)/66.)
    delta[:,0]-=sg*pinch*29.
    delta[:,2]+=pinch*6.
    # Iron out the upper block and ease the large ridge at the back.
    a=np.arctan2(abs(x),-y-22)
    u=(a-1.63)*164.
    side=curve(z,930,1020)*curve(z,1240,1110)*curve(u,-125,-17)*curve(u,214,117)
    p=xyz+delta
    edges=np.empty((len(m.edges),2),'i')
    m.edges.foreach_get('vertices',edges.ravel())
    i,j=np.concatenate((edges,edges[:,::-1])).T
    den=np.maximum(1,np.bincount(i,minlength=len(p)))[:,None]
    q=p
    for _ in range(10):
        mean=np.array([np.bincount(i,weights=c[j],minlength=len(p)) for c in q.T]).T/den
        q=.27*q+.73*mean
    delta+=np.minimum(.91*d+.58*side,1.)[:,None]*(q-p)
    # A small ridge along the sleeve seam takes up the slack.
    ridge=sleeve*bell((arc-341)/111)*curve(t,61,12)
    delta[:,0]+=sg*ridge*(4.*bell((t-6)/7)-3*bell((t-23)/12))
    # Pull from the cuff back up the shoulder at an angle.
    fanout=fan(arc-338,t,[
        (-74,74,36,3,-7.,10.5,6),(-36,84,39,8,-3.,8.,-6.),
        (-2,121,62,12,5.,9.,7),(87,81,-52,4,-2,13,8)])
    delta[:,0]+=sg*sleeve*fanout
    # Elbow tugs the back panel forward as the sleeve descends.
    folds=fan(u,z,[(135,1068,-98,1191,7.,17,15),
                   (152,1029,-72,1139,-3.,21,-12),
                   (87,1095,-60,970,-16.,16,9)])
    delta[:,0]+=sg*folds*curve(u,155,62)
    arch=curve(abs(x),85,190)*curve(z,1425,1521)*curve(abs(x),263,200)
    arch*=curve(y,-136,-70)*curve(y,123,64)
    delta[:,2]+=arch*(32*bell((y+23.)/55.)-9.)
    delta[:,0]-=sg*arch*10.
    # A curved line, pressed into the armhole.
    delta[:,0]+=sg*ridge*(4.*bell((t-12.)/9.)-2.*bell(t/5.))
    # Let the diagonal folds finish lower toward the side.
    pull=curve(z,960,1056)*curve(z,1150,1070)*curve(u,-120,14)*curve(u,234,111)
    delta[:,0]-=sg*pull*7.
    delta[:,2]-=pull*16.
    delta[:,1]-=pull*6.
    delta[:,0]-=sg*curve(z,925,958)*curve(z,1180,1060)*bell((u-60.)/80.)*12
    roll=arc*(2.*np.pi/545.)-np.pi*.25
    radial=np.stack([-sg*.753*np.cos(roll),np.sin(roll),-.657*np.cos(roll)],axis=-1)
    wr=fan(arc,t,[
        (226,60,344,104,-11.,9.,13.),(251,87,364,138,7.,11.,10.),
        (423,118,341,18,-9.,15.,15.),(431,78,313,17,14.,14.,-12.),
        (252,126,333,7,-14.,12.,-10.),(233,76,341,101,7.,14.,-6.5)])
    wr-=curve(t,101,153)*(7.5*bell((arc-203)/46.)+6.*bell((arc-248)/39.))
    wr-=curve(t,131,159)*bell((arc-73.)/39.)*3.*(sg<0)
    wr+=8.*bell((t-27.)/12)*bell((arc-326)/57.)
    delta+=radial*(wr*sleeve)[:,None]


def stripes(ob,stitch):
    m=ob.data
    xyz=points(m)
    x,y,z=xyz.T
    sg=np.sign(x)
    # Points on the sleeve pattern already carry a metric UV map.
    # Keep the longitudinal stripes parallel between crown and turn-up.
    tex=m.uv_layers.active
    uv=np.empty((len(m.loops),2),'f')
    tex.data.foreach_get('uv',uv.ravel())
    loops=np.empty(len(m.loops),'i')
    m.loops.foreach_get('vertex_index',loops)
    sel=(uv[:,1]>=-.00001)&(uv[:,1]<.185)&(np.abs(x[loops])>110)
    params=np.zeros((len(xyz),2),'f')
    params[loops[sel]]=uv[sel]*1000.
    sleeve=np.zeros(len(xyz),'f')
    sleeve[loops[sel]]=1.
    arc,t=params.T
    roll=(arc/545.)*np.pi*2.-np.pi/4
    across=arc-338
    h=uv[sel,1]*1000.
    u=uv[sel,0]*1000.
    warp=.867*(u-338)+21*curve(h,106,9)+1.22*np.sin(0.071*h+u*.026)
    uv[sel,0]=warp*.001
    tex.data.foreach_set('uv',uv.ravel())
    # Shadow below the felled seam and on both sides of the turn.
    edge=m.attributes.new('S3_Felled','FLOAT','CORNER')
    mat=m.materials[0]
    nt=mat.node_tree
    base=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']
    shade=nt.nodes.new('ShaderNodeMixRGB')
    shade.label='Narrow sleeve seams'
    shade.blend_type='MULTIPLY'
    shade.inputs[2].default_value=(.13,.067,.037,1)
    seam=nt.nodes.new('ShaderNodeAttribute')
    seam.attribute_name=edge.name
    nt.links.new(seam.outputs['Fac'],shade.inputs[0])
    nt.links.new(base.links[0].from_socket,shade.inputs[1])
    nt.links.new(shade.outputs['Color'],base)
    # Ease out the large dome at the top of the sleeve. Trap a
    # little fullness at the seam. Press the hem nearer the arm.
    direction=np.stack([-sg*.753*np.cos(roll),np.sin(roll),-.657*np.cos(roll)],axis=-1)
    tension=curve(t,0,33)*curve(t,146,82)
    d=-tension*(7.1+7.2*bell((across-39)/42))
    d-=curve(t,81,167)*(1.7+6.4*bell((across-99)/39))
    d+=5.3*tuck(t-9,6.9)-2.5*tuck(t-154,5.9)
    # Folds fan out from the back of the raised arm and from the axilla.
    base_d=d.copy()
    d+=fan(across,t,[
        (-123,115,-34,6,-13,11,13),(-142,110,12,98,14,12,11),
        (-116,140,-6,113,-5,10,7),(-63,150,-10,22,8,10,7),
        (24,14,124,103,-6,8,8),(4,54,105,114,13,11,12),
        (33,91,92,130,3,9,5),(43,155,21,101,5,10,6),
        (-46,17,28,5,-12,7,1.8),(111,73,-52,101,16,11,15),
        (-33,28,64,46,-8,13,-10),(39,71,-52,44,10,10,8)])
    d=base_d+(d-base_d)*(1+.96*curve(t,124,85))
    # Centre the cuff on the muscle rather than on the bone.
    # The arm lies toward the rear of the pattern by about a cm.
    back=curve(t,51,110)
    d+=back*(5*bell((arc-150)/51)-7*curve(-np.sin(roll),.17,.93))
    d+=curve(t,142,176)*4*bell((arc-255)/59)
    d+=fan(across,t,[
        (-8,69,-72,26,7,9,-9.8),(-12,134,18,54,3,11,8)])
    d+=curve(t,163,176)*(4.3+2.4*bell((arc-462)/72))
    d+=fan(across,t,[
        (-80,5,-2,76,8,9,9.),(-19,7,27,93,-4,9,11.),
        (6,37,59,108,10,10,10.)])
    d-=5*curve(t,82,151)*bell((arc-358)/35)
    d+=tension*7.*bell((arc-498)/24.)
    d+=7.2*bell((t-123)/27.)*bell((arc-339)/34.)
    d+=curve(t,160,176)*(4*bell((arc-338)/32.)+3.8*bell((arc-428)/34.))
    d+=9*bell((arc-96)/53)*curve(t,22,65)*curve(t,125,87)
    d+=4.2*bell((arc-112)/24.)*bell((t-97)/23.)
    smooth=np.maximum(curve(t,0,15),.25)
    tail=curve(t,100,176)
    delta=direction*(sleeve*d*smooth)[:,None]
    delta[:,2]-=sleeve*(tension*4+2.*np.cos(roll*3+sg)*tail)
    delta[:,1]+=sleeve*back*(11.6+2.*(sg>0))
    delta[:,2]+=sleeve*back*(2.4*bell((arc-248)/66))
    pull=curve(t,117,168)*sleeve*bell((arc-162)/65.)
    delta[:,2]+=pull*18
    delta[:,0]-=sg*pull*9
    # Surface above the sleeve hangs from the shoulder seam.
    cap=curve(z,1400,1510)*curve(abs(x),101,161)*curve(abs(x),246,200)*curve(y,-120,-65)
    delta[:,2]-=cap*10.
    delta[:,1]-=cap*9.
    delta[:,0]-=sg*cap*3.
    delta[:,1]-=curve(y,-25,84)*curve(z,1253,1390)*curve(abs(x),75,152)*curve(abs(x),261,200)*12.5
    # Let the shirt collapse in the two armpits where his
    # upper arms come down against the side panels.
    armhole=curve(abs(x),84,133)*curve(abs(x),204,154)*curve(z,1170,1270)*curve(z,1370,1335)
    delta[:,0]-=sg*armhole*17.
    delta[:,0]-=curve(x,84,140)*curve(x,215,172)*curve(z,1180,1280)*curve(z,1420,1355)*42.
    delta[:,1]+=armhole*5.
    # Draw the turned-up hem round the hip, with two pressure
    # ridges from the arm as he supports the weight on that side.
    a=np.arctan2(x,-y-22)
    side=np.sin(a)
    rad=np.stack([side,-np.cos(a),np.zeros_like(x)],axis=-1)
    arc=164*(np.abs(a)-1.63)
    mask=curve(z,875,958)*curve(z,1355,1240)*curve(abs(a),.22,1.2)
    bias=curve(y,-152,55)
    cut=curve(z,1140,900)*bias
    draw=-16.*cut
    gather=fan(arc,z,[
        (-173,1026,113,1186,16,17,11),(-157,997,98,1098,21,12,10),
        (-38,1070,160,1047,-22,14,11),(-137,1186,66,1050,-6,13,9),
        (192,1058,30,1261,-20,14,9),(-70,972,102,1009,-22,10,7),
        (-56,1180,118,1274,18,14,7),(-110,911,-3,1018,13,13,10),
        (-90,1080,120,1243,-13,11,12),(-75,957,113,1014,0,13,7),
        (-49,987,-112,1176,-14,17,13),(-94,1019,49,1079,20,14,-9),
        (36,922,-72,1057,23,13,9),(-196,1010,-40,1117,-23,11,12),
        (-89,1118,-186,1202,3,14,15),(-119,911,-43,1092,6,10,11)])
    gather*=1.25
    gather+=fan(arc,z,[
        (-59,1164,-211,1129,-32,14,10),(71,1174,-125,1128,36,17,-11),
        (-36,956,-182,1046,3,12,9)])
    delta+=rad*(draw+mask*(gather-.5+2.9*bell((z-1011)/136)))[:,None]
    delta[:,2]+=cut*27.+6*mask*bell((arc+.44*(z-980))/68.)
    # Draw the rear edge close. The existing thigh contact pass
    # keeps the moving pockets and waistband clear.
    delta[:,1]-=cut*10.
    # Carry the cloth down in front, easing the excess over the belt.
    delta[:,2]+=13*mask*bell((z-976.)/120.)*bell((arc+121)/127.)
    delta[:,2]-=6*mask*bell((z-1120.)/96.)*bell((arc+70)/103.)
    hang(m,delta,xyz,sleeve,params[:,0],t)
    track=[(19,.83),(45,.99),(55,.94),(65,.88),(73,.93),(84,.59),(90,.73),(97,.58)]
    # The turned edge and the occluded side of a crease see less of the sky.
    dark=np.clip(sleeve*np.maximum((-d-10.)/16.,0.)*.25+
              mask*np.maximum(-gather/16.,0.)*.24,0,.35)
    a=np.zeros(len(uv),'f')
    a+=dark[loops]
    a[sel]=.68*bell((h-1)/4.2)+.11*bell((h-18)/4)+.53*bell((h-168)/3)+.62*bell((h-176)/2.5)
    edge.data.foreach_set('value',np.float32(a))
    # Relax the repeated chest pleats left by the high reach.
    aa=curve(y,-80,-139)*curve(z,1160,1280)*curve(abs(x),22,64)*curve(z,1424,1353)
    for sign in ('1','-1'):
        k=m.shape_keys.key_blocks.get('Lift'+sign)
        if k is None:continue
        p=np.empty_like(xyz)
        k.data.foreach_get('co',p.ravel())
        shift=p*1000.-xyz
        shift[:,:2]*=1.-.72*aa[:,None]
        k.data.foreach_set('co',np.float32((xyz+shift)*.001).ravel())
    fold(ob,'S3_Weight',delta,track)
    if stitch:
        # Use the seam triangle beneath each stitch to carry its warp.
        m.calc_loop_triangles()
        tri=np.asarray([p.vertices[:] for p in m.loop_triangles])
        index=BVHTree.FromPolygons(xyz,tri,all_triangles=True)
        base=points(stitch.data)
        matches=np.array([index.find_nearest(r)[2] for r in base])
        v=tri[matches]
        q=xyz[v]
        a,b,c=(q[:,i] for i in range(3))
        n=np.cross(b-a,c-a)
        t=np.stack([np.sum(np.cross(q[:,j-1]-base,q[:,j-2]-base)*n,axis=1) for j in range(3)],axis=1)
        t=np.clip(t/np.where(abs(t.sum(axis=1,keepdims=True))>1.e-8,t.sum(axis=1,keepdims=True),1.),0,1)
        t/=np.maximum(t.sum(axis=1,keepdims=True),.0001)
        offsets=np.sum(delta[v]*t[:,:,None],axis=1)
        fold(stitch,'S3_Weight',offsets,track)


def rust(ob):
    m=ob.data
    xyz=points(m)
    x,y,z=xyz.T
    cuff=np.empty(len(x),'f')
    m.attributes['BALD_cuff_mm'].data.foreach_get('value',cuff)
    weight=np.zeros(len(x),'f')
    weight[[i for p in m.polygons if p.material_index>0 for i in p.vertices]]=1
    top=weight.copy()
    weight*=curve(z,943,1004)*curve(z,1492,1435)*curve(cuff,24,58)
    # Relax the high ridges from the waist over a span of about 2cm.
    n=np.empty_like(xyz)
    m.vertices.foreach_get('normal',n.ravel())
    e=np.empty((len(m.edges),2),'i')
    m.edges.foreach_get('vertices',e.ravel())
    i,j=np.concatenate((e,e[:,::-1])).T
    valence=np.bincount(i).clip(1)
    u=xyz
    for _ in range(19):
        mean=np.stack([np.bincount(i,weights=c[j])/valence for c in u.T],axis=-1)
        u=u*.31+mean*.69
    settle=np.sum(n*(u-xyz),axis=1)
    settle=np.clip(settle,-12.,12.)
    # Pull narrow folds from the side and the raised sleeve.
    a=np.arctan2(abs(x),-y-26)
    side=180*(a-1.57)
    mask=curve(z,1340,1240)*curve(abs(x),236,186)
    folds=fan(side,z,[
        (-102,1062,123,1206,-11,14,10),(-202,1024,56,1113,14,14,9),
        (-134,1148,87,1187,-4,10,7),(-87,1077,158,1029,21,12,11),
        (-184,1024,14,968,-9,11,8),(175,1043,77,1195,-27,14,6),
        (-184,1162,-42,1071,1,14,-10),(-207,1214,102,1088,-34,19,9),
        (239,987,81,1088,11,13,-7),(-73,983,179,1026,6,10,5)])
    # At the shoulder, compress into the armpit.
    sleeve=curve(abs(x),173,236)
    cap=fan(y,z,[
        (-96,1323,67,1407,-6,10,6),(-13,1411,121,1292,-19,14,8),
        (-36,1300,47,1373,2,11,-7),(-87,1355,32,1469,-14,11,5),
        (-54,1252,93,1367,-6,12,8)])
    # Loose cotton trapped under the arm. Centre the sleeve
    # on the biceps and hold it away from the bend of the elbow.
    inside=curve(z,1170,1275)*curve(z,1370,1301)*curve(abs(x),297,214)*curve(abs(x),65,163)
    inside*=curve(y,22,-13)
    # Side seam and small front pull. Pin the crease at the ribbing.
    folds+=fan(side,z,[
        (-185,1074,-58,1035,-22,14,-11),(-81,1156,189,1086,6,15,14),
        (27,977,-136,1108,17,15,-11),(-140,1207,86,1144,-5,13,-14),
        (-66,1001,125,1084,-14,12,10),(-190,956,-120,1043,-2,11,-7),
        (-145,1280,138,1164,-23,17,12),(-123,1111,-272,1185,-4,19,14),
        (-73,1046,-247,1015,17,12,10),(-29,1100,-231,1157,-12,14,13),
        (-67,1039,-100,1197,10,16,-12),(217,1104,75,1187,5,12,12)])
    # Soften the crease at the leading edge and raise a
    # narrow seam between the sleevehead and the shoulder.
    upper=curve(z,1290,1410)*curve(z,1494,1455)*curve(abs(x),104,160)
    joining=abs(x)-187+.178*(z-1415)-16*bell((y+29)/42.)
    welt=3.5*bell((joining+4.)/8.2)-3*bell((joining-6)/6.)
    folds*=.72+.28*curve(side,-130,10.)
    folds+=fan(side,z,[
        (68,1034,-51,980,-12,13,8),(-173,1013,-104,1080,8,18,-8)])
    ridge=side-13-.176*(z-1033)-11*bell((z-1110)/41.)
    felled=2.4*bell((ridge+9)/6.8)-1.85*bell(ridge/5.)
    line=.44*bell(ridge/4.2)+.10*bell((ridge+10)/3.)
    d=.84*settle+mask*felled+folds*mask+cap*sleeve+.92*upper*welt
    delta=n*(d*weight)[:,None]
    delta[:,2]+=weight*mask*(13*bell((z-1063-.23*side)/81)*curve(side,-194,88)+6*bell((z-1030)/71.)*bell((side+110)/84.))
    delta[:,0]-=31*inside*np.sign(x)
    delta[:,2]-=14*inside
    # Deepest wrinkles receive little sky bounce.
    channel=m.attributes['BALD_seam']
    cavity=np.empty(len(x),'f')
    channel.data.foreach_get('value',cavity)
    low=np.maximum(-folds*mask-cap*sleeve-3.,0.)
    cavity+=weight*(.31*upper*bell((joining-8)/7.)+.026*low)
    cavity+=weight*line*mask
    channel.data.foreach_set('value',np.float32(cavity.clip(0.,1.)))
    fold(ob,'S3_Gather',delta,[(24,.97),(42,1.),(50,1.),(56,.94),(67,.86),(77,.98),(85,.67),(91,.78)])
    # The low elbow traps the near side panel against his ribs.
    # Let out the tuck for the step as his upper arm comes away.
    tuck_in=curve(z,1090,1285)*curve(z,1411,1314)*curve(x,237,210)
    tuck_in*=curve(x,54,173)*curve(y,30,-29)
    fold(ob,'S3_Underarm',tuck_in[:,None]*np.array([-36.,6.,2.]),
         [(10,.95),(39,1.),(48,1.),(59,1.),(64,1.),(70,.83),
          (75,.44),(82,.71),(87,.89),(98,.75)])
    # Near the waist, folds push up and across as Salvo bends forward.
    pinch=fan(side,z,[
        (-265,1122,19,1003,4,14,13),(-253,1070,-62,998,-11,14,11),
        (-286,1208,10,1201,20,17,9),(34,975,220,1125,4,16,-8),
        (-22,1251,125,1119,14,16,11)])
    fold(ob,'S3_Bend',n*(weight*mask*pinch)[:,None],[(58,0.),(74,.44),(85,1),(90,.86),(95,.64)])
    # Keep the original turned hem flush to the loose shirt as the belly
    # comes forward over the knees. The side seam rides slightly higher.
    hem=bpy.data.objects['BALD_Work hem']
    for cloth in (ob,hem):
        X,Y,Z=points(cloth.data).T
        side=180*(np.arctan2(abs(X),-Y-26)-1.57)
        lift=curve(Z,1142,945)
        if cloth==ob:lift*=top
        off=np.zeros((len(X),3),'f')
        off[:,2]=lift*(15*bell((side+37)/87)+27*curve(-Y,10,167))
        off[:,1]=lift*(6*curve(-Y,40,156)-5*curve(Y,-42,115))
        off[:,0]=lift*(-9*curve(abs(X),111,200)*np.sign(X))
        # Front hem lies over the weight-bearing thigh.
        clear=lift*bell((X+86)/87.)*curve(-Y,92,154)
        move=np.zeros_like(off)
        move[:,0]=6*clear
        move[:,1]=-38*clear
        move[:,2]=17*clear
        fold(cloth,'S3_Lunge',move,[(65,0.),(72,.07),(77,.4),(81,.87),(85,.99),(90,1.),(98,.62)])
        fold(cloth,'S3_AtTheBelt',off,[(33,.38),(62,.53),(77,.79),(85,1),(92,.92)])

    # Dampen the two fine-scale normal maps. At this distance their
    # texels were breaking the shoulder highlight into a checker pattern.
    mat=bpy.data.materials.get('BALD_Pigment washed cotton')
    if mat and mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type=='BUMP' and not n.label:
                n.inputs['Distance'].default_value*=.24


def adjust():
    objects=bpy.data.objects
    left=objects.get('CHECK_WorkHenley')
    if left and left.type=='MESH' and left.data.shape_keys:
        stripes(left,objects.get('CHECK_Topstitch'))
    right=objects.get('BALD_Salvo.male_casualsuit04')
    if right and right.type=='MESH' and right.data.shape_keys and objects.get('BALD_Work hem'):
        rust(right)
