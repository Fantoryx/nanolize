"""Details of Lucia's head in the neutral pose, local forward -Y.
The bundle and short hairs are bound to actual scalp and brow roots.
Lengths in the grooming guides are millimetres.
"""
import bpy
import numpy as np
import math
from mathutils import Vector as V
import base as B
import humankit as hk

PREFIX='TEAL_'
SEED=40531
TEMPLE=2
NAPE=11
FLECKS=19
K=22
STREAKS=15
FRINGE=2730

def data(attr,name,cols):
    v=np.empty(len(attr)*cols,np.float32)
    attr.foreach_get(name,v)
    return v.reshape(len(attr),cols)
def setdata(attr,name,v):
    attr.foreach_set(name,np.ascontiguousarray(v,np.float32).ravel())

def pigment(mat,melanin,red,scatter,rough=.32):
    h=next(n for n in mat.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
    h.inputs['Melanin'].default_value=melanin
    h.inputs['Melanin Redness'].default_value=red
    h.inputs['Random Color'].default_value=scatter
    h.inputs['Roughness'].default_value=rough

def chignon(hair,rng):
    cu=hair.data
    v=data(cu.points,'position',3).reshape(len(cu.curves),-1,3)
    knot=v[-len(v)//6:]
    # Shift the coiled stop up and back, taper the last loops.
    pivot=knot[:,4:].mean((0,1))
    u=np.clip(np.arange(v.shape[1])/2.7,0,1)[None,:,None]
    knot+=u*((knot-pivot)*(.301,.40,.321)+np.array((-.008,.023,.019)))
    center=knot[:,4:].mean((0,1))
    d=knot-center
    x,y,z=np.moveaxis(d,-1,0)
    a=np.arctan2(x,y-.51*z)
    scallop=.085*np.sin(4*a+z*66)+.049*np.cos(9*a+z*35)+.13*np.sin(2*a+.45)
    knot+=u*(d*scallop[:,:,None]+np.stack((.16*z,-.08*x,.137*y-.103*x),-1))
    # A few pulled loops catch the sun above the knot.
    loose=rng.choice(len(knot),195,replace=False)
    knot[loose]+=d[loose]*np.linspace(0,.24,v.shape[1])[None,:,None]**1.15
    scalp=v[:-len(knot)]
    # Slight bunching of the combed-back hair.
    d=scalp-np.array((0,-.055,1.595))
    x,y,z=np.moveaxis(d,-1,0)
    a=np.arctan2(x,.6*z-y)
    lanes=(.017*np.sin(14*a-.98+z*24)+.011*np.cos(23*a+2+z*31)+.009*np.sin(31*a+z*74))
    scalp+=d*lanes[...,None]*np.sin(np.linspace(0,np.pi,v.shape[1]))[None,:,None]**.5
    setdata(cu.points,'position',v)
    pigment(cu.materials[0],.55,.67,.247,.305)
    return v

def eyebrows(hair,rng):
    cu=hair.data
    n=len(cu.curves)
    p=data(cu.points,'position',3).reshape(n,-1,3)
    r=data(cu.points,'radius',1).reshape(n,-1)
    # Ease the line over the arch and interrupt the edge.
    t=np.linspace(0,1,p.shape[1])
    ax=abs(p[...,0])
    p[...,2]+=(.0019*np.exp(-((ax-.014)/.011)**2)-.00145*np.exp(-((ax-.042)/.013)**2))
    p[...,2]+=rng.normal(0,.00084,(n,1))*t[None,:]
    p[...,1]-=.00019
    r*=np.clip(rng.normal(.678,.21,(n,1)),.09,1.13)
    r*=1.-.26*np.exp(-((ax-.015)/.008)**2)
    pigment(cu.materials[0],.575,.57,.29,.38)
    setdata(cu.points,'position',p)
    setdata(cu.points,'radius',r)

def drift(ob,wind,lag):
    # Two offsets with independent keys, almost zero at the hairline.
    n=PREFIX+'Gust'
    cu=ob.data
    mod=ob.modifiers.new(n,'NODES')
    tree=bpy.data.node_groups.new(n,'GeometryNodeTree');mod.node_group=tree
    for io in ('INPUT','OUTPUT'):
        tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    node=tree.nodes.new;link=tree.links.new
    feed=node('NodeGroupInput').outputs[0]
    for layer,field,track in [
       ('Breeze',wind,[(233,.26),(243,.05),(256,.43),(264,.77),(275,.18),(283,-.03),(294,.59),(305,.75),
        (315,.31),(327,.48),(337,.22),(346,.08),(361,.45),(378,.58),(383,.73),(395,.82),(406,.48),(414,.64),
        (430,.27),(448,.52),(458,.24),(469,.39),(479,.84),(493,.25),(507,.54),(529,.33),(542,.06),(562,.38),
        (578,.24),(604,.63),(649,.16),(671,.49),(687,.23),(706,.58),(722,.44)]),
       ('Lag',lag,[(236,.1),(248,-.15),(256,-.46),(261,.19),(268,.57),(277,-.55),(282,.38),(288,-.23),(295,.11),
        (304,-.13),(313,-.32),(317,.81),(321,-.29),(325,.54),(334,.83),(340,-.42),(346,.52),(352,-.13),
        (357,.19),(364,-.11),(380,.2),(386,-.14),(393,.13),(418,.16),(428,-.29),(436,.53),(444,-.52),(453,.37),
        (461,-.5),(468,-.79),(474,.43),(481,-.48),(487,.33),(492,-.18),(502,.08),(518,-.37),(524,.51),(530,-.32),
        (540,.21),(548,-.11),(567,.02),(587,.24),(606,-.1),(637,.12),(655,-.08),(687,.04),(706,.17),(722,-.14)])]:
        attr=cu.attributes.new(PREFIX+layer,'FLOAT_VECTOR','POINT')
        setdata(attr.data,'vector',field)
        get=node('GeometryNodeInputNamedAttribute');get.data_type='FLOAT_VECTOR'
        get.inputs['Name'].default_value=attr.name
        mul=node('ShaderNodeVectorMath');mul.operation='SCALE'
        link(get.outputs[0],mul.inputs[0])
        for f,g in B.frames():
            inp=mul.inputs['Scale']
            inp.default_value=B.at(track,g)[0]
            inp.keyframe_insert('default_value',frame=f)
        move=node('GeometryNodeSetPosition')
        link(feed,move.inputs['Geometry']);link(mul.outputs[0],move.inputs['Offset'])
        feed=move.outputs[0]
    link(feed,node('NodeGroupOutput').inputs[0])

def hairline(coll,body):
    """Short new growth along the swept hairline. The hair thins in patches,
    and the direction changes at the temples where it follows the ear."""
    rng=np.random.default_rng(SEED+105)
    surf=hk._Surface(body)
    co=surf.co
    cover=data(body.data.attributes['hk_scalp'].data,'value',1)[:,0]
    p=co[surf.tv].mean(1)
    x,y,z=p.T
    mask=surf.body_tri & (z>1.566)&(y<-.062)&((z>1.612)|(abs(x)>.059))
    fade=cover[surf.tv].mean(1)
    band=mask*np.exp(-((fade-.36)/.26)**2)
    points,nn,uv,tr,b=surf.sample(band,FRINGE*3,rng)
    x,y,z=points.T
    c=(cover[surf.tv[tr]]*b).sum(1)
    patch=.54+.23*np.sin(x*216+y*356-z*123)+.12*np.sin(682*x+64*z)+.18*np.sin(367*z-117*y)
    dense=patch*np.exp(-((c-.47)/.28)**2)
    keep=rng.choice(len(c),size=FRINGE,replace=False,p=dense/dense.sum())
    p=points[keep];n=nn[keep];c=c[keep,None]
    uv=uv[keep]
    x,y,z=p.T
    taper=np.clip((c+.09)*1.3,.18,1.)
    # Individual hairs loop off the surface at the temples.
    sweep=np.stack((-.1+.71*np.sin(113*x+5*y)+.34*np.sign(x),.88+.63*np.sign(x)*np.sin(z*97),1.16+.33*np.cos(x*267)),1)
    sweep+=rng.normal(0,.37,n.shape)
    tangent=hk._unit(sweep-n*(sweep*n).sum(1)[:,None])
    side=np.cross(tangent,n)
    length=(.006+taper*.016)*rng.uniform(.5,1.36,c.shape)
    u=np.linspace(0.,1.,14)[None,:]
    s=u*length
    w=side[:,None,:]
    lift=.0041*rng.uniform(.27,1.2,c.shape)*np.sin(2.72*u)
    wiggle=(.0016*np.sin(3.82*u)+.00047*np.sin(8.74*u))*rng.normal(0,1,c.shape)
    fall=-5.22*s*s+lift
    pts=p[:,None,:]+s[:,:,None]*tangent[:,None,:]+fall[:,:,None]*n[:,None,:]+wiggle[:,:,None]*w
    mat=hk._hair_material(PREFIX+'Temple_silk','brown',0.,.317)
    pigment(mat,.501,.71,.26,.35)
    ob=hk._curves_object(PREFIX+'Fringe',body,pts,uv,.000034,.000006,mat,
                        (.56+.48*taper)*rng.uniform(.61,1.15,c.shape))
    coll.objects.link(ob)
    bpy.context.scene.collection.objects.unlink(ob)
    wind=u[:,:,None]**2*w*.0019
    drift(ob,wind,wind*.5*np.sin(z[:,None,None]*434))


def catmull(path,t):
    p=np.asarray(path)
    h=t*(len(p)-1)
    i=np.clip(h.astype(int),0,len(p)-2)
    q=(h-i)[...,None]
    a,b,c,d=p[(i-1).clip(0)],p[i],p[i+1],p[(i+2).clip(0,len(p)-1)]
    return b+.5*q*((c-a)+q*((2*a-5*b+4*c-d)+q*(-a+3*b-3*c+d)))

def loose_hair(coll,body,hair,v,rng):
    uv=data(hair.data.attributes['surface_uv_coordinate'].data,'vector',2)
    roots=v[:len(v)*5//6,0,:]*1000
    rr=[];points=[];radius=[];air=[];lag=[]
    t=np.linspace(0,1,K)[None,:,None]
    def tuft(guide,n,thick=1,play=1,sprawl=1.):
        base=np.asarray(guide,float)
        dis=np.sum((roots-base[0])**2,1)
        m=min(max(12,int(n*.81)),120)
        idx=rng.choice(np.argpartition(dis,m)[:m],size=n)
        rr.extend(idx.tolist())
        q=np.clip(rng.normal(.99,.052,(n,1)),.7,1.08)*t[:,:,0]
        p=catmull(base,q)
        p+=(roots[idx,None,:]-base[0])*(1.-t)**1.73
        # Individual breaks in each lock, the centre held together.
        ends=rng.normal(0,1,(n,1,3))
        bends=rng.normal(0,1,(n,2,3))
        offset=t**1.3*ends*2.8+np.sin(t*3.5)*bends[:,0:1]*.84+np.sin(t*7.1)*bends[:,1:]*.71
        p+=sprawl*offset+rng.normal(0,.117,p.shape)*t
        points.extend(p*.001)
        radius.extend(np.clip(rng.normal(thick,.13,n),.34,1.3))
        k=rng.uniform(.79,1.16,(n,1,1))*play
        air.extend(k*((t**1.7)*np.array([.006,.010,.003])+np.sin(4*t)*t*.0014*ends))
        lag.extend(k*(t**1.34)*np.array([-.011,-.0047,.0012]))
    # Side locks curl over the ridge in front of the ear, swept temples.
    for s in (-1,1)[:TEMPLE]:
        warp=np.array((s,1,1))
        tuft(np.array([(70,-86,1597),(75,-89,1592),(74,-94,1582),(74,-95,1576),(77,-91,1566),
                       (78,-82,1559),(76,-79,1554),(73,-84,1553),(73,-87,1557)])*warp,94,1.12,.44,.65)
        tuft(np.array([(70,-88,1583),(75,-91,1579),(76,-90,1570),(74,-83,1565),(73,-79,1556)])*warp,56,.8,.52)
        tuft(np.array([(72,-87,1605),(77,-96,1605),(74,-101,1595),(71,-101,1584),(74,-96,1579)])*warp,29,.75,.4)
        tuft(np.array([(57,-107,1632),(59,-113,1633),(63,-112,1628),(67,-104,1621),(70,-96,1616),
                       (74,-85,1622),(72,-76,1632)])*warp,71,.76,.13)
        for j in range(6):
            k=j*3
            tuft(np.array([(28+k,-121,1650-j*2),(34+k,-124,1651-j*2),(44+k,-122,1645-j*3),
                         (50+k,-114+j,1642-j*3),(63+k*.6,-105,1639-j*4),(64+k*.56,-98,1634-j*3)])*warp,13,.74,.12,1.4)
        tuft(np.array([(60,-10,1541),(70,-12,1535),(67,-9,1526),(59,-8,1516),(56,-6,1500),
                       (54,-4,1487),(46,-1,1478)])*warp,41,.89,.63)
    # A few locks escaped the twist at the temple. Use several different
    # strand lengths on the same route, interrupted by individual curls.
    for s in (-1,1):
        warp=np.array((s,1,1))
        strand=np.array([(63,-103,1618),(70,-112,1616),(73,-113,1608),
              (76,-111,1597),(80,-105,1589),(83,-96,1582),
              (85,-89,1575),(85,-87,1566),(82,-91,1559),(78,-94,1560)])
        strand[:,-1]+=(0 if s<0 else 6)
        tuft(strand*warp,73,.92,.42,.77)
        tuft((strand+[-.5,-1.3,1.81])*warp,24,.73,.48,1.55)
        tuft(np.array([(70,-88,1608),(75,-98,1601),(83,-98,1590),(85,-94,1581),
            (82,-83,1572),(82,-80,1562),(83,-83,1559),(84,-85,1560)])*warp,25,.81,.75,.8)
    # The soft front locks lean over the hairline instead of lying
    # parallel to the pulled-back strands. A few catch the rim light.
    locks=[
       (87,[(14,-125,1660),(2,-138,1656),(-13,-147,1647),(-27,-149,1635),
          (-41,-151,1627),(-52,-136,1620),(-65,-115,1624),(-72,-94,1629),(-73,-82,1639)]),
       (68,[(1,-127,1660),(-11,-140,1650),(-28,-150,1636),(-42,-148,1625),
           (-51,-137,1613),(-59,-130,1606),(-68,-113,1603),(-76,-90,1609)]),
       (36,[(-19,-128,1656),(-29,-147,1634),(-43,-148,1621),(-52,-141,1610),
           (-61,-132,1604),(-68,-112,1605),(-71,-100,1612)]),
       (11,[(8,-127,1661),(18,-141,1647),(25,-151,1632),(28,-153,1627),
           (32,-151,1621),(35,-147,1623)]),
       (49,[(-77,-52,1598),(-91,-56,1588),(-93,-56,1578),(-89,-54,1574),
           (-87,-43,1571),(-85,-29,1573),(-82,-22,1583)]),
       (26,[(-70,-21,1560),(-85,-18,1552),(-82,-10,1538),(-73,-6,1526),
           (-70,-10,1517),(-70,-14,1505),(-66,-9,1498),(-61,-5,1499)]),
       (37,[(-57,9,1550),(-65,8,1533),(-68,4,1515),(-68,1,1508),
           (-71,1,1498),(-73,8,1483),(-68,14,1473),(-62,16,1474)])]
    for j,(n,guide) in enumerate(locks):
        tuft(guide,n,.96,.38 if j<5 else 1.07,.95)
        tuft(guide,n//4,.68,.57 if j<5 else 1.28,2.31)
    # Loose strands at the crown, a flyaway on either side of a wider loop.
    for k in range(18):
        a=rng.uniform(-1.4,1.6)
        u=np.array([math.sin(a),-math.cos(a),0.])
        h=rng.uniform(4,16)
        p=np.array([-5,-46,1596])
        path=[p+u*math.cos(t)*94+[0,0,math.sin(t)*96] for t in np.linspace(.64,2.34,12)]
        for j,v in enumerate(path):
            q=j/11
            v[2]+=(3+h*math.sin(q*math.pi)+2*math.sin(q*9+2*a))
            v[0]+=8*math.sin(4*q)
            v[1]+=12*q
        tuft(path,int(rng.integers(5,16)),.84,.52,1.05)
    for j in range(NAPE):
        sign=-1 if j%2==0 else 1
        x=sign*rng.uniform(12,50)
        y=9-.008*x*x
        a=rng.uniform(0,6.28);length=rng.uniform(55,97)
        guide=[]
        for k in range(7):
            q=k/6
            guide.append([x*(1-q*.37)+sign*(7*math.sin(5*q+a)+8*q),
                          y+12+20*math.sin(3.3*q)+(14+(j%3)*7)*q,1521+abs(x)*.065-length*q])
        tuft(guide,int(rng.integers(21,48)),.83,1.59,1.1)
    # A thin fan of flyaways at the stop.
    for j in range(STREAKS):
        a=j*math.tau/STREAKS+rng.uniform(-.12,.12)
        s,c=math.sin(a),math.cos(a)
        o=np.array([-7,51,1714])
        guide=[(s*29,-4+18*c,1679)]
        for k in range(7):
            h=a+k*.25
            u=37+rng.uniform(5,14)*math.sin(k*.48)
            guide.append(o+[u*math.sin(h),u*math.cos(h)+2*k,12+15*math.sin(k*.59)-.5*u*math.cos(h)])
        tuft(guide,11,.76,.51)
    mat=hair.data.materials[0].copy();mat.name=PREFIX+'Sun_bleached_ends'
    pigment(mat,.52,.68,.247)
    ob=hk._curves_object(PREFIX+'Loosened_hair',body,np.asarray(points),uv[rr],.000062,.000012,mat,np.asarray(radius))
    coll.objects.link(ob)
    bpy.context.scene.collection.objects.unlink(ob)
    drift(ob,np.asarray(air),np.asarray(lag))

class Pencil:
    """Tiny shorthands for surface details drawn on top of the kit."""
    def __init__(self,mat):
        self.tree=mat.node_tree
        self.p=next(n for n in self.tree.nodes if n.type=='BSDF_PRINCIPLED')
        self.link=self.tree.links.new
        self.rest=next((n.outputs['Vector'] for n in self.tree.nodes if n.type=='ATTRIBUTE'
                       and n.attribute_name=='rest_position'),None)
    def node(self,name):
        return self.tree.nodes.new('ShaderNode'+name)
    def old(self,sock):return self.p.inputs[sock].links[0].from_socket
    def send(self,sock,val):self.link(val,self.p.inputs[sock])
    def put(self,sockets,args):
        for s,v in zip(sockets,args):
            if hasattr(v,'is_linked'):self.link(v,s)
            else:s.default_value=v
    def calc(self,op,*args):
        n=self.node('Math');n.operation=op
        self.put(n.inputs,args)
        return n.outputs[0]
    def mix(self,mode,fac,x,y):
        n=self.node('MixRGB');n.blend_type=mode
        self.put(n.inputs,(fac,x,y))
        return n.outputs[0]
    def color(self,mode,fac,y):
        self.send('Base Color',self.mix(mode,fac,self.old('Base Color'),y))
    def bump(self,x,s,d,invert=False):
        n=self.node('Bump')
        n.inputs['Strength'].default_value=s
        n.inputs['Distance'].default_value=d
        n.invert=invert
        self.link(x,n.inputs['Height'])
        self.link(self.old('Normal'),n.inputs['Normal'])
        self.send('Normal',n.outputs[0])
    def noise(self,scale,depth=2):
        t=self.node('TexNoise')
        t.inputs['Scale'].default_value=scale
        t.inputs['Detail'].default_value=depth
        self.link(self.rest,t.inputs['Vector'])
        return t.outputs['Fac']
    def split(self,x):
        n=self.node('SeparateXYZ')
        self.link(x,n.inputs[0])
        return n.outputs
    def attr(self,name):
        at=self.node('Attribute');at.attribute_name=name
        return at
    def linear(self,x,slope,c):return self.calc('MULTIPLY_ADD',x,slope,c)
    def product(self,x,y):return self.calc('MULTIPLY',x,y)
    def limit(self,x):
        n=self.node('Clamp');self.link(x,n.inputs[0])
        return n.outputs[0]
    def value_keys(self,name,track):
        node=self.node('Value');node.label=name
        for f,g in B.frames():
            node.outputs[0].default_value=B.at(track,g)[0]
            node.outputs[0].keyframe_insert('default_value',frame=f)
        return node.outputs[0]

def image(name,pix):
    height,width=pix.shape[:2]
    im=bpy.data.images.new(PREFIX+name,width,height,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(pix,np.float32).ravel())
    im.update();im.pack()
    return im

def portrait_map():
    # Tangent coordinates in mm, front of face. R for capillary colour,
    # G for pigmentation and B for relief, stored in the file.
    size=1536
    rng=np.random.default_rng(SEED+1)
    axis=(np.arange(size,dtype=np.float32)+.5)/size
    u=(axis[None,:]-.5)*176
    z=1479+176*axis[:,None]
    def cloud(f):
        # Short patches model the irregular margins of each area of sun.
        n=int(f)
        d=rng.random((n+1,n+1),dtype=np.float32)-.5
        i=(axis*n).astype(int);t=axis*n-i
        t=(t*t*(3-2*t)).astype(np.float32)
        a=d[:,i]*(1-t)+d[:,i+1]*t
        return a[i]*(1-t[:,None])+a[i+1]*t[:,None]
    mottled=cloud(17)+.55*cloud(45)+.45*cloud(120)+.28*cloud(280)
    fine=cloud(300)+.75*cloud(560)
    # Camera-side cheek has caught more sun.
    x=np.abs(u)+.52*mottled+.16*fine
    y=z+.15*mottled+.132*fine
    def dot(a,b,c,d):
        return np.exp(-((x-a)/c)**2-((y-b)/d)**2)
    flush=(.62*dot(0,1557,14.5,13)+.28*dot(0,1572,10.1,16)
         +.58*dot(39,1553,24.5,16)*np.where(u<0,1.,.81)
         +.12*dot(0,1493,16,10)+.20*dot(32,1571,15,4))
    flush=flush*(1+.69*mottled+.21*fine)+.068*mottled+.046*fine
    # A handful of small irregular tan flecks (radius .25 - .95 mm)
    spots=np.zeros_like(x)
    for j in range(FLECKS):
        xx=rng.uniform(18,57)*(-1 if j%3 else 1)
        zz=rng.uniform(1540,1567)+.12*abs(xx)
        r=rng.uniform(.43,1.21)
        if j==2:xx,zz,r=-47,1549,1.32
        I=abs(z[:,0]-zz)<2.4
        J=abs(u[0]-xx)<2.4
        a=(u[:,J]-xx)/r
        b=(z[I]-zz)/r
        ij=np.ix_(I,J)
        m=np.clip(1.3-.68*(a*a+b*b*rng.uniform(.53,1.64)+.67*fine[ij]+.37*mottled[ij]),0,1)
        spots[ij]+=rng.uniform(.42,.91)*m
    # Paired creases beyond the canthi, crescent below lower lid, and
    # the shallow line either side of the mouth while cheeks are raised.
    lines=np.zeros_like(x)
    def line(dist,width,envelope):
        return np.exp(-(dist/width)**2)*envelope
    for i in range(3):
        slope=.09-.28*i+.08*rng.random()
        lines+=line(y-1579.4-(x-45)*slope,.22+.07*i,dot(50.4,1579-i,6,4.7))*(.52-.09*i)
    lines+=line(y-1571.2-.022*(x-31)**2,.45,dot(33,1571,11.7,3.6))*.53
    lines+=line(y-1568.1-.019*(x-30)**2,.24,dot(33,1569,10,3.8))*.32
    lines+=line(y-1590.8+.02*(x-31)**2,.46,dot(32,1591,12.3,5))*.38
    lines+=line(x-30+.39*(y-1522)+.014*(y-1522)**2,.85,dot(26,1529,10,11))*.31
    lines+=line(x-33+.12*(y-1513)+.029*(y-1513)**2,.52,dot(33,1516,6,6))*.25
    lines+=line(y-1611.5-.0028*(x-9)**2-1.1*mottled,.33,dot(5,1612,22,5))*.27
    lines*=np.clip(.91+.61*mottled+.38*fine,.2,1.15)
    return image('Summer_skin',np.clip(np.stack((flush,spots,lines,np.ones_like(x)),2),0,1))

def model_expression(body):
    """Sculpt the cheek into the smile action units and carry depth
    differences in the neutral head through every key, in millimetres."""
    m=body.data
    keys=m.shape_keys.key_blocks
    co=data(keys[0].data,'co',3)*1000
    x,y,z=co.T
    a=abs(x)
    s=np.sign(x)
    ext=np.clip((-y-95)/19,0,1)
    # The cartilage round one nostril and the sweep from jaw to ear
    # differ slightly across the two sides.
    def spot(u,v,width,height):
        return np.exp(-((a-u)/width)**2-((z-v)/height)**2)*ext
    base=np.zeros_like(co)
    base[:,0]=.62*spot(0,1551,18,15)+.52*spot(2,1495,27,21)-.44*spot(36,1540,14,24)
    base[:,2]=s*(.49*spot(12,1546,6.3,4)+.38*spot(42,1556,17,15)-.71*spot(38,1598,21,9))
    base[:,1]=s*(.81*spot(44,1548,20,17)-.6*spot(42,1515,25,13))
    # Change of plane at the base of the nose, hollows below the lip,
    # softer mound on either side of the chin, slight malar crescent.
    groove=(a-29+.47*(z-1522)+.006*(z-1522)**2)
    fold=np.exp(-(groove/2.24)**2)*spot(24,1531,15.,13.)
    bag=spot(31,1570,13.5,4.6)
    base[:,1]+=.417*fold+.48*spot(0,1502,16,3.8)-.51*spot(13,1493,12,7)
    base[:,1]-=.51*bag+.72*spot(19,1541,15,7)+.73*spot(30,1537,10,17)
    # Nasolabial fat pad rolls up and out when the zygomaticus shortens.
    # The mouth corner pulls in to make a shallow dimple on her right.
    mound=spot(34,1547,18,14)+.4*spot(24,1537,9,17)
    outer=spot(50,1553,16,19)
    dimple=spot(31,1519,4,7)
    for k in keys:
        delta=base.copy()
        if k.name.startswith('mouthSmile'):
            w=np.clip((.5 if k.name.endswith('Left') else -.5)*x*.19+.5,0,1)
            delta[:,2]+=w*(1.84*mound+.8*outer+.75*bag+1.13*dimple)
            delta[:,1]+=w*(-1.66*mound-.432*outer+.84*fold+.21*bag+
                         dimple*(1.04 if k.name.endswith('Right') else .66))
            delta[:,0]+=w*s*(1.05*mound+.56*outer+.62*dimple)
        elif k.name.startswith('cheekSquint'):
            w=(x>0 if k.name.endswith('Left') else x<0)
            delta[:,1]-=w*(.67*spot(35,1566,11,4)+.73*spot(46,1563,11,10))
            delta[:,2]+=w*(1.12*spot(30,1563,18,8)+.46*outer)
        elif k.name.startswith('browDown'):
            w=(x>0 if k.name.endswith('Left') else x<0)
            delta[:,1]-=w*.97*spot(6,1599,4,10)
        setdata(k.data,'co',data(k.data,'co',3)+delta*.001)


def complexion(body):
    skin,lips,nails=body.data.materials[:3]
    # Reduce red in the neutral skin before modelling the local flush.
    c=Pencil(skin)
    hs=next(n for n in c.tree.nodes if n.label=='hk_tone')
    hs.inputs['Value'].default_value=.852
    hs.inputs['Saturation'].default_value=1.082
    c.p.inputs['Subsurface Weight'].default_value=.65
    c.p.inputs['Coat Roughness'].default_value=.21
    # A damp lid margin, with dry skin immediately below.
    wet=next(n for n in c.tree.nodes if n.type=='SEPARATE_COLOR' and n.inputs[0].links[0].from_node.attribute_name=='hk_mask1').outputs[2]
    c.send('Coat Weight',c.product(c.old('Coat Weight'),.46))
    c.send('Roughness', c.calc('ADD',c.old('Roughness'),c.product(wet,.246)))
    x,y,z=c.split(c.rest)
    # Face only. UV fixed to rest points so pigmentation follows expressions.
    front=c.limit(c.linear(y,-51.,-4.9))
    uv=c.node('CombineXYZ')
    c.put(uv.inputs,(c.linear(x,1/.176,.5),c.linear(z,1/.176,-1.479/.176),0))
    pr=c.node('TexImage');pr.image=portrait_map();pr.extension='CLIP'
    c.link(uv.outputs[0],pr.inputs['Vector'])
    red,dots,lines=c.split(pr.outputs[0])
    c.color('MULTIPLY',c.product(red,front),(1.117,.694,.64,1.))
    c.color('MULTIPLY',c.product(dots,front),(.501,.368,.269,1.))
    a=c.value_keys('Laugh lines',[(236,.47),(255,.66),(267,.57),(288,.46),(310,.54),
        (316,.67),(324,.93),(331,.89),(349,.5),(432,.61),(475,.72),(490,.95),(521,.56),(541,.76),(608,.6),(717,.89)])
    crease=c.product(c.product(lines,front),c.linear(a,.81,.377))
    c.color('MULTIPLY',crease,(.518,.399,.361,1))
    c.bump(crease,.91,.00073,True)
    # Fine albedo structure kept in register with relief even during a blink.
    pores=next(n for n in c.tree.nodes if n.type=='TEX_VORONOI')
    pores.inputs['Scale'].default_value=1980.
    c.color('MULTIPLY',.48,c.linear(pores.outputs['Distance'],.27,.861))
    mottled=c.noise(341,4)
    c.color('MULTIPLY',.58,c.linear(mottled,.674,.663))
    # A few unevenly polished areas on apex of cheeks and brow.
    grain=c.noise(1610,2)
    c.color('MULTIPLY',front,c.linear(grain,.334,.834))
    c.bump(c.product(front,grain),.21,.000115)
    c.send('Roughness',c.calc('MAXIMUM',.08,c.calc('ADD',c.old('Roughness'),c.linear(mottled,.28,-.171))))
    # Lower lip catches the sky. Break the vertical creases into small runs.
    m=Pencil(lips)
    m.p.inputs['Subsurface Weight'].default_value=.79
    m.p.inputs['Coat Roughness'].default_value=.195
    m.color('MULTIPLY',.86,(1.08,1.21,1.19,1))
    ridge=next(n for n in m.tree.nodes if n.type=='MATH' and n.operation=='SINE')
    v=ridge.inputs[0].links[0].from_socket
    m.link(m.calc('ADD',v,m.linear(m.noise(390,2),6.8,-3.4)),ridge.inputs[0])
    k=next(n for n in m.tree.nodes if n.type=='BUMP' and n.inputs['Height'].is_linked and n.inputs['Height'].links[0].from_node==ridge)
    k.inputs['Distance'].default_value=.000085
    m.bump(m.noise(714,4),.29,.00029)
    m.send('Coat Weight',m.linear(m.noise(191,3),.42,.007))

def irises(P):
    # Slate-green in shadow, a warmer ring inside the limbus.
    mat,cornea=P['eyes'].data.materials[:2]
    c=Pencil(mat)
    hs=next(n for n in c.tree.nodes if n.type=='HUE_SAT')
    hs.inputs['Saturation'].default_value=.78
    hs.inputs['Value'].default_value=1.04
    x,_,z=c.split(c.rest)
    a=c.calc('SUBTRACT',c.calc('ABSOLUTE',x),.03119)
    b=c.calc('SUBTRACT',z,1.5803)
    r=c.calc('SQRT',c.calc('ADD',c.product(a,a),c.product(b,b)))
    iris=c.product(c.limit(c.linear(r,1020,-2.42)),c.limit(c.linear(r,-1620,9.52)))
    c.color('MULTIPLY',iris,(1.35,1.61,1.47,1))
    c.color('MIX',c.product(iris,.179),(.206,.279,.231,1))
    # Radial stroma fibres and a narrow honey-coloured ring at the pupil.
    # Rotating the eyes carries both the radial and the original colour.
    rad=c.calc('MAXIMUM',r,.0001)
    uv=c.node('CombineXYZ')
    c.put(uv.inputs,(c.calc('DIVIDE',a,rad),c.calc('DIVIDE',b,rad),c.product(r,157)))
    fibers=c.node('TexNoise')
    fibers.inputs['Scale'].default_value=12.6
    fibers.inputs['Roughness'].default_value=.67
    fibers.inputs['Detail'].default_value=2.75
    c.link(uv.outputs[0],fibers.inputs['Vector'])
    ray=fibers.outputs['Fac']
    wisps=c.product(iris,c.limit(c.linear(ray,4.14,-1.72)))
    inside=c.product(iris,c.limit(c.linear(r,-860,3.67)))
    c.color('MULTIPLY',iris,c.linear(ray,.8,.63))
    c.color('MIX',c.product(.436,wisps),(.213,.325,.289,1))
    c.color('MIX',c.product(inside,wisps),(.441,.312,.154,1))
    c.color('MULTIPLY',iris,(1.32,1.45,1.36,1))
    # Deep edge to the iris, fine capillaries on the exposed outer sclera.
    limbus=c.product(c.limit(c.linear(r,2470,-12.95)),c.limit(c.linear(r,-1800,11.3)))
    c.color('MULTIPLY',limbus,(.69,.72,.77,1))
    sclera=c.limit(c.linear(r,470.,-2.93))
    c.color('MULTIPLY',sclera,(1.51,1.43,1.39,1.))
    veins=c.node('TexVoronoi')
    veins.feature='DISTANCE_TO_EDGE'
    veins.inputs['Scale'].default_value=333
    c.link(c.rest,veins.inputs['Vector'])
    factor=c.product(c.limit(c.linear(veins.outputs[0],-43.,1.)),sclera)
    c.color('MULTIPLY',factor,(1.02,.851,.831,1))
    outer=c.limit(c.linear(r,340,-2.98))
    c.color('MULTIPLY',outer,(1.047,.85,.818,1))
    c2=Pencil(cornea)
    c2.p.inputs['Roughness'].default_value=.033
    c2.p.inputs['Specular IOR Level'].default_value=.807
    c2.p.inputs['Coat Weight'].default_value=.505
    c2.p.inputs['Coat Roughness'].default_value=.059

def make(arm,coll,P):
    model_expression(P["body"])
    rng=np.random.default_rng(SEED)
    v=chignon(P['hair'],rng)
    eyebrows(P['brows'],rng)
    loose_hair(coll,P['body'],P['hair'],v,rng)
    hairline(coll,P['body'])
    complexion(P["body"])
    irises(P)
    import region_teal_eyes as gaze
    gaze.make(P)
