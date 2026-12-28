"""EGRET | S1 • island flush.  Mesh builder works in mm, flight in metres.
Body local axes X right, Y beak, Z dorsal.  Wings share their mesh including
the deformation basis. Only scalar controls and the flight curves are keyed.
"""
from os import environ as _film_env
import sys, random
from math import sin, cos, pi, atan2, sqrt, hypot, acos, radians as rad
import numpy as np
import bpy
from mathutils import Vector as V, Euler
import base
sys.path.insert(0,(_film_env["FILM_ROOT"] + "/kit"))
import supplied

SEED=71173
N=base.FLOCK_SIZE
NEAR=len(base.PASSES)
TOUCHES=base.EGRET_TOUCH
FPS=base.FPS
END=base.FRAMES+2
CYCLE=2*pi
PRIMARIES=10
SECONDARIES=14
HARMONICS=5
DETAIL_COUNT=18
SPRAY_COUNT=11
CREAM={2,4,7,21,23,37,43,49,63,82,102}
NICKS={0,1,2,3,4,6,9}
TUFT={0,2,3,4,6,7,8,9,19,26,35,47,50,108}
MUD={0,1,3,4,5,9,28,53,82}
SPREAD={0,1,4,6,9}
EARLY_BEND={1,5,11,14,22,28,30,39,53,61,66,74,83,94,100,125}
PAUSE={36,38,49,51,54,63}
SKIM={1,3,4,7,16}
DUCK=set(range(9))
# The first to pick up the alarm mantle their wings a little before the
# general rush. Peak frames, strength and windward side of the shrug.
ALARM={0:(522,.286,1),18:(525,.18,-1),21:(523,.215,1),
       22:(526,.247,-1),26:(529,.169,1),29:(528,.231,-1)}
ease=base.ease
mix=base.mix

# ---- Soft white plumage and bare parts --------------------------------
def surface(name,colour,rough=.56,trans=0.):
    m=bpy.data.materials.new('EGRET_'+name)
    m.use_nodes=True
    m.diffuse_color=(*colour,1)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    if trans:
        p.inputs['Sheen Weight'].default_value=.14
        p.inputs['Sheen Roughness'].default_value=.6
        n=nt.nodes.new('ShaderNodeBsdfTranslucent')
        n.inputs[0].default_value=(.79,.748,.64,1)
        q=nt.nodes.new('ShaderNodeMixShader')
        q.inputs[0].default_value=trans
        nt.links.new(p.outputs[0],q.inputs[1])
        nt.links.new(n.outputs[0],q.inputs[2])
        nt.links.new(q.outputs[0],nt.nodes.get('Material Output').inputs[0])
        p.location=(-350,500);n.location=(-350,-180);q.location=(30,320)
    return m

class Paint:
    """Small tools for wiring rest-space pigment and fibre relief."""
    def __init__(self,m):
        self.nt=m.node_tree
        self.nodes=self.nt.nodes
        self.bs=self.nodes.get('Principled BSDF')
        self.trans=next((n for n in self.nodes if n.type=='MIX_SHADER'),None)
        self.link=self.nt.links.new
    def node(self,name):
        return self.nodes.new('ShaderNode'+name)
    def val(self,socket,x):
        if isinstance(x,(float,int,tuple)):socket.default_value=x
        else:self.link(x,socket)
    def scalar(self,op,a,b=0.,clamp=False):
        n=self.node('Math');n.operation=op;n.use_clamp=clamp
        self.val(n.inputs[0],a);self.val(n.inputs[1],b)
        return n.outputs[0]
    def vec(self,op,a,b):
        n=self.node('VectorMath');n.operation=op
        self.val(n.inputs[0],a);self.val(n.inputs[3 if op=='SCALE' else 1],b)
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    def attr(self,key):
        n=self.node('Attribute');n.attribute_name=key
        return n.outputs['Vector']
    def xyz(self,v):
        n=self.node('SeparateXYZ');self.link(v,n.inputs[0])
        return n.outputs
    def combine(self,x,y,z):
        n=self.node('CombineXYZ')
        for k,v in enumerate([x,y,z]):self.val(n.inputs[k],v)
        return n.outputs[0]
    def noise(self,co,scale=1,detail=2):
        n=self.node('TexNoise')
        self.val(n.inputs[0],co)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.59
        return n.outputs[0]
    def tint(self,t,a,b):
        n=self.node('MixRGB')
        for i,v in enumerate((t,a,b)):self.val(n.inputs[i],v)
        return n.outputs[0]
    def bias(self,a,t,b,clamp=False):
        return self.scalar('ADD',a,self.scalar('MULTIPLY',t,b),clamp)
    def through(self,fine):
        # Transmission of a second layer of keratin. The first layer has a
        # diffuse transmission lobe, the layers above it filter the incident
        # sunlight. No alpha on camera, reflected or refracted sightlines.
        path=self.node('LightPath')
        atten=self.node('BsdfTransparent')
        atten.inputs[0].default_value=(1.,.98,.945,1.)
        join=self.node('MixShader')
        self.link(self.scalar('MULTIPLY',fine,path.outputs['Is Shadow Ray']),join.inputs[0])
        self.link(self.trans.outputs[0],join.inputs[1])
        self.link(atten.outputs[0],join.inputs[2])
        self.link(join.outputs[0],self.nodes.get('Material Output').inputs[0])
    def finish(self,col,rough,height,dist,trans=None,strength=.38):
        n=self.node('Bump')
        n.inputs['Strength'].default_value=strength;n.inputs['Distance'].default_value=dist
        self.val(n.inputs['Height'],height)
        self.link(n.outputs['Normal'],self.bs.inputs['Normal'])
        self.val(self.bs.inputs['Base Color'],col)
        self.val(self.bs.inputs['Roughness'],rough)
        if trans is not None:self.val(self.trans.inputs[0],trans)
        arrange(self.nt)

def arrange(nt):
    # Keep node groups readable after appending into the full set.
    depths={}
    def place(n,d):
        if depths.get(n,-1)>=d:return
        depths[n]=d
        for s in n.inputs:
            for l in s.links:place(l.from_node,d+1)
    for n in nt.nodes:
        if n.type in {'OUTPUT_MATERIAL','GROUP_OUTPUT'}:place(n,0)
    rows={}
    for n,d in depths.items():
        n.location=(420-d*243,-rows.get(d,0))
        rows[d]=rows.get(d,0)+({'BSDF_PRINCIPLED':760,'TEX_NOISE':505,
             'GROUP_INPUT':250,'VECTOR_MATH':284,'ATTRIBUTE':260,'MIX_RGB':226}.get(n.type,216))

def mantle_shader(m,downy=False,wing=False):
    p=Paint(m)
    # Local coordinates at rest. Plumage stays put through all neck folds.
    rest=p.attr('nap')
    alignment=p.vec('MULTIPLY',rest,(620,138,614))
    down=p.noise(alignment,1.05,2.3)
    flakes=p.noise(rest,96,3)
    grain=p.bias(down,flakes,.48)
    tone=p.bias(.405,grain,.382)
    white=p.vec('SCALE',(.975,.989,1.),tone)
    neck,nape,throat=p.xyz(p.attr('mantle'))
    buff=p.xyz(p.node('ObjectInfo').outputs['Color'])[0]
    mask=p.bias(nape,throat,.4)
    warmth=p.scalar('MULTIPLY',mask,p.bias(.105,buff,.865))
    pigment=p.tint(warmth,white,(.624,.347,.148,1))
    if wing:
        # Thin membrane behind the bone thins further towards the wrist.
        # The loose coverts above and below it also filter the light.
        chord,wrist,depth=p.xyz(p.attr('quill'))
        film=p.bias(p.bias(.465,chord,.357),wrist,.361)
        window=p.bias(film,depth,-.516,True)
        p.through(window)
        trans=p.bias(.069,window,.203)
    elif downy:
        p.through(p.bias(.33,down,.49))
        trans=p.bias(.09,down,.058)
    else:
        # The deep body casts a solid shadow. Only the layer of short
        # velvet on the rim of the neck catches appreciable backlight.
        facing=p.node('LayerWeight').outputs['Facing']
        fluff=p.scalar('MULTIPLY',facing,facing)
        p.val(p.bs.inputs['Sheen Weight'],p.bias(.16,facing,.25))
        p.through(p.bias(.022,fluff,.628))
        trans=p.bias(p.bias(.028,down,.058),fluff,.147)
    p.finish(pigment,p.bias(.515,flakes,.31),grain,.00076,trans,.55)

def vane_shader(m,primary):
    p=Paint(m)
    # Signed distance from the rachis (mm), length (mm) and fractional
    # ray along the feather. Bend barbs out along each asymmetric web.
    u,v,t=p.xyz(p.attr('quill'))
    across=p.scalar('ABSOLUTE',u)
    # The pale shaft sits in a shallow channel, with two webs of slightly
    # different value. Pigment and translucency are continuous in the fold.
    island=p.node('NewGeometry').outputs['Random Per Island']
    barb=p.bias(v,across,p.bias(-1.52,t,.84))
    texture=p.noise(p.combine(p.scalar('MULTIPLY',u,.15),barb,island),.65,2.35)
    loose=p.noise(p.combine(p.scalar('MULTIPLY',u,.069),barb,island),.213,2.1)
    field=p.bias(p.bias(-.265,texture,.29),loose,.24)
    spine=p.bias(1,across,-1.14,True)
    trough=p.bias(1,across,-.24 if primary else -.32,True)
    margin=p.bias(0,across,.076 if primary else .108,True)
    shade=p.bias(.429 if primary else .505,island,.109)
    shade=p.bias(p.bias(shade,field,.91),t,.061)
    shade=p.bias(p.bias(shade,margin,.168 if primary else .121),p.bias(.5,u,.067,True),-.083)
    shade=p.bias(p.bias(shade,trough,-.112),spine,.214)
    detail=p.bias(p.bias(field,trough,-.181),spine,.237)
    col=p.vec('SCALE',(.91,.962,1.) if primary else (.967,.985,1.),shade)
    trans=p.bias(.151 if primary else .123,t,.145 if primary else .076)
    trans=p.bias(p.bias(trans,margin,.063),spine,-.109)
    fine=p.scalar('MULTIPLY',p.bias(.47 if primary else .703,t,.215),p.bias(1.,spine,-.44))
    p.through(fine)
    p.finish(col,p.bias(.48,loose,.277),detail,.00173,trans,.52)

def bill_shader(m,lower):
    p=Paint(m)
    v=p.attr('nap')
    _,y,z=p.xyz(v)
    rough=p.noise(p.vec('MULTIPLY',v,(913.,246.,897.)),.9,1.3)
    edge=p.bias(-3.74,y,22.0,True)
    tip=p.bias(-9.33,y,39.6,True)
    pigment=p.tint(edge,(.322,.156,.031,1),(.409,.148,.014,1) if lower else (.678,.296,.038,1))
    pigment=p.tint(tip,pigment,(.324,.102,.019,1))
    pigment=p.vec('SCALE',pigment,p.bias(.75,rough,.42))
    p.finish(pigment,p.bias(.27,rough,.221),rough,.00021)

def white_vanes():
    m=surface('Remiges',(.745,.755,.728),.59,.26)
    vane_shader(m,True)
    return m

def materials():
    vane=supplied.take('EGRET',lambda name:white_vanes(),white_vanes)
    mt=dict(
      white=surface('Winter',(.776,.77,.71),.69,.036),
      down=surface('Nap',(.755,.728,.69),.68,.12),
      arm=surface('Patagium',(.776,.765,.737),.71,.135),
      cream=surface('Buff',(.726,.54,.302),.68,.05),
      covert=surface('Coverts',(.79,.776,.726),.67,.135),
      flight=vane,
      shaft=surface('Quill',(.726,.686,.595),.51,.085),
      amber=surface('Maxilla',(.82,.37,.022),.4),
      ochre=surface('Gape',(.56,.184,.012),.5),
      lores=surface('Lore',(.421,.257,.061),.56),
      iris=surface('Iris',(.728,.446,.061),.28),
      eye=surface('Cornea',(.011,.008,.005),.095),
      horn=surface('Horn',(.033,.029,.025),.39),
      scute=surface('Scute',(.052,.046,.037),.49),
      claw=surface('Claws',(.019,.016,.014),.31),
      leg=surface('Tibiotarsus',(.093,.062,.033),.46),
      silt=surface('Mud',(.113,.067,.029),.6),
      foam=surface('Aerated',(.796,.871,.866),.18),
      water=surface('Spindrift',(.91,.96,.99),.08))

    mantle_shader(mt['white'])
    mantle_shader(mt['down'],True)
    mantle_shader(mt['arm'],wing=True)
    vane_shader(mt['covert'],False)
    bill_shader(mt['amber'],False);bill_shader(mt['ochre'],True)
    water=mt['water'].node_tree.nodes['Principled BSDF']
    water.inputs['IOR'].default_value=1.333
    water.inputs['Transmission Weight'].default_value=.971
    rim=mt['foam'].node_tree.nodes['Principled BSDF']
    rim.inputs['Transmission Weight'].default_value=.62
    rim.inputs['IOR'].default_value=1.333
    return mt

class Skin:
    """Grid patches and variable elliptical rings. All axes in mm."""
    def __init__(self):
        self.v=[];self.uv=[];self.fi=[];self.mat=[]
    def point(self,co,uv=(0.,0.,0.)):
        self.v.append(tuple(co))
        self.uv.append(uv)
        return len(self.v)-1
    def poly(self,idx,mat):
        self.fi.append(tuple(idx))
        self.mat.append(mat)
    def bridge(self,a,b,mat,closed=False,rev=False):
        for i in range(0 if closed else 1,len(a)):
            q=(a[i-1],a[i],b[i],b[i-1])
            self.poly(q[::-1] if rev else q,mat)
    def rings(self,sections,mat,n=12):
        last=None
        for j,(c,x,z) in enumerate(sections):
            ring=[]
            for k in range(n):
                a=k*CYCLE/n
                ring.append(self.point(V(c)+cos(a)*V(x)+sin(a)*V(z),(k/n,j/(len(sections)-1),0)))
            if last is None:self.poly(ring[::-1],mat)
            else:self.bridge(last,ring,mat,True)
            last=ring
        self.poly(last,mat)
    def tube(self,rows,mat,n=8):
        # center x,y,z, radius, optional perpendicular radius
        cs=[V(row[:3]) for row in rows]
        x=V((1,0,0))
        sec=[]
        for j,(c,row) in enumerate(zip(cs,rows)):
            d=(cs[min(len(cs)-1,j+1)]-cs[max(0,j-1)]).normalized()
            if abs(x.dot(d))>.98:x=V((0,1,0))
            z=d.cross(x).normalized()
            x=z.cross(d).normalized()
            sec.append((c,row[3]*x,row[-1]*z))
        self.rings(sec,mat,n)
    def ball(self,c,r,mat,n=12,steps=8):
        x,y,z=c; a,b,d=r
        section=[]
        for j in range(steps+1):
            theta=3.095*(j/steps-.5)
            section.append(((x,y,z+d*sin(theta)),(a*cos(theta),0,0),(0,b*cos(theta),0)))
        self.rings(section,mat,n)
    def loft_y(self,rows,mat,n):
        self.rings([((0,y,z),(rx,0,0),(0,0,-rz)) for y,z,rx,rz in rows],mat,n)
    def mesh(self,name,mt,uv=False):
        m=bpy.data.meshes.new("EGRET_"+name)
        m.from_pydata(np.asarray(self.v)*.001,[],self.fi)
        slots={}
        for k in dict.fromkeys(self.mat):
            slots[k]=len(slots);m.materials.append(mt[k])
        m.polygons.foreach_set('material_index',np.array([slots[k] for k in self.mat],np.int32))
        m.polygons.foreach_set('use_smooth',np.ones(len(self.fi),bool))
        if uv:attribute(m,'quill',np.array(self.uv))
        m.update()
        return m

def attribute(m,key,arr):
    a=m.attributes.new(key,'FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',np.ascontiguousarray(arr,dtype='f').ravel())

# The skin follows both outlines of the neck, rather than a tube swept
# around its centreline. Each station is (dorsal Y,Z, ventral Y,Z, half width).
# Wider station spacing over keel, tight stations on inside of the return.
PROFILE=np.array([
 (-148,10,-148,9,1),(-135,17,-134,-4,18),(-112,26,-109,-23,32),
 (-83,36,-80,-40,41),(-50,45,-51,-51,49),(-17,52,-22,-53,53),
 (15,54,6,-48,52),(39,50,32,-42,50),(59,43,57,-35,47),
 (72,35,84,-31,44),(80,32,109,-25,42),(84,34,130,-18,40),
 (86,41,143,-8,37),(90,50,148,5,33.5),(96,60,146,18,29.4),
 (105,70,144,30,25.2),(116,78,147,38,23.3),(129,84,153,41,23.5),
 (144,87,160,42,24.3),(159,87,168,43,23.9),(171,84,177,44,21.4),
 (181,80,186,46,19.5),(190,75,195,49,15.6),(197,71,201,53,10.7),
 (203,68,204,57,5),(206,64,206,63,.65)],float)

def anatomy(u):
    i=max(0,min(int(u),len(PROFILE)-2))
    t=max(0,min(1,u-i))
    a=PROFILE[max(i-1,0)];b=PROFILE[i];c=PROFILE[i+1];d=PROFILE[min(i+2,len(PROFILE)-1)]
    return b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d)))

def contour(row,angle,offset=0):
    y,z,v,w,width=row
    a=sin(angle);d=hypot(y-v,z-w)
    y1=(y+v)*.5+a*(v-y)*(.5+offset/d)
    z1=(z+w)*.5+a*(w-z)*(.5+offset/d)
    return ((width+offset)*cos(angle),y1,z1)

def belt(u,a):
    # Neck, crown and throat masks.
    return (ease((u-9.85)/8.4),ease((u-13)/5)*ease((22-u)/2)*ease((-sin(a)-.18)*1.5),
            ease((u-6)/4)*ease((15-u)/3)*ease((sin(a)-.4)*2))

def plumage(s,u,a,length,w,h,g,mat='down',fray=False):
    # Follow the mantle to a soft tip with low relief, lifting at the edge.
    drift=g.uniform(-.11,.11)
    drop=g.uniform(.08,.32) if not fray else .18
    row=None
    for t,k in ((0,.67),(.47,1),(.79,.92),(.945,.55),(1,.045)):
        v=u-length*t
        sec=anatomy(v)
        theta=a+drift*(.19+t*t)
        nextrow=[]
        for l in (-1.,0.,1.):
            loc=theta+k*l*w/max(11,sec[4])
            rise=h*(.36*t+.63*sin(t*2)+t*t*.28-.36*l*l)-drop
            if fray:rise+=h*t**2
            nextrow.append(s.point(contour(sec,loc,rise),belt(v,loc)))
        if row:s.bridge(row,nextrow,mat,rev=True)
        row=nextrow

def jacket(s,g,tuft):
    # Flowing scapulars, upper tail coverts, belly flanks and down.
    for start,count,len1,w,h in [(6.3,15,3.8,9,.94),(5,13,3.3,8,.97),
                                  (4.1,12,3.2,8,.76),(8.0,15,3,9,.83)]:
        for j in range(count):
            a=pi*1.5+(j/(count-1)-.5)*2.67+g.uniform(-.055,.055)
            plumage(s,start+g.uniform(-.32,.32),a,len1*g.uniform(.91,1.08),w*g.uniform(.72,1.14),
                     h*g.uniform(1.05,1.6),g,'down')
    for n in range(396):
        u=g.uniform(4.1,14.8);a=g.uniform(-.23,pi+.23)
        l=g.uniform(.75,1.9) if u>9 else g.uniform(.87,1.89)
        plumage(s,u,a,l,g.uniform(2,6),g.uniform(.42,.94),g)
    for j in range(189):
        u=g.uniform(14.7,21.6);a=g.uniform(-pi,pi)
        plumage(s,u,a,g.uniform(.65,2.1),g.uniform(1.3,3.8),g.uniform(.45,.84),g)
    # Disturb the outline, especially at nape and at the fold above the keel.
    for j in range(183):
        u=g.uniform(4,16);a=g.uniform(-pi,pi)
        if j<43:a=g.uniform(-2.38,-.82);u=g.uniform(13.3,18.4)
        plumage(s,u,a,g.uniform(1,2.05),g.uniform(.27,1.28),g.uniform(.48,1.56),g,fray=True)
    if tuft:
        for a in (.95,1.44,1.98):
            for k in range(8):
                plumage(s,g.uniform(10.8,12.4),a+g.uniform(-.18,.18),
                        g.uniform(1.1,2.3),g.uniform(.6,2.24),g.uniform(1.22,2.5),g,'down',True)
    # Crown feathers combed back over the bend of the neck, with a few
    # loose pennules. Lay them along the dorsal contour, below the brow.
    for j in range(111):
        a=-pi/2+g.uniform(-1.16,1.16)
        u=g.uniform(17.5,20.77)
        short=j<64
        width=g.uniform(1.22,2.32) if short else g.uniform(.32,.94)
        h=g.uniform(.61,1.44) if short else g.uniform(.76,2.25)
        plumage(s,u,a,g.uniform(2.84,4.95),width,h,g,fray=not short)

def rectrices(s,near,g):
    """Six pairs of short rectrices. Shorter coverts drape from either
    side of the rump onto the fan, with longer tufts down the flanks."""
    for layer,count in ([(0,12),(1,11),(-1,12),(2,15),(-2,14)] if near else [(0,8)]):
        for j in range(count):
            t=2*j/(count-1)-1
            outside=t*t
            over=abs(layer)
            side=-1 if layer<0 else 1
            end=(-183,-163,-145)[over]+(9,7,4)[over]*outside+g.uniform(-4.8,3.7)*(over+.9)
            start=(-90,-77,-61)[over]+g.uniform(-5,6)
            drift=g.uniform(-2.5,2.5)
            bend=g.uniform(-.85,.8)
            w=g.uniform(8.,10.4) if layer else g.uniform(9.1,11.6)
            across=(-1,-.7,-.31,0,.34,.69,1.) if near else (-1,0,1)
            if over:across=(-1,-.56,0,.57,1.)
            tt=[0,.17,.32,.47,.63,.76,.846,.912,.957,.986,1.] if near else [0,.5,.84,.965,1.]
            row=None
            for f in tt:
                center=t*mix((12,13,15)[over],(34.,29.,27.)[over],f**1.5)+drift*sin(f*pi)
                y=mix(start,end,f)
                width=w*(.18+.84*sin(f*2.04))*sqrt(1-.999*max((f-.757)/.243,0.)**2)
                nr=[]
                for k in across:
                    u=k*width
                    if abs(k)>.98 and f<.99:u+=g.uniform(-.21,.2)
                    x=center+u
                    # Long, almost flat cupped surfaces with a flexible
                    # shaft. The central pair overlies the two neighbours.
                    z=6.5-.058*(abs(y)-94)-.00335*x*x-1.1*outside
                    z+=2.21*sin(f*pi)+(1.67*bend-1.36*outside)*f*f
                    if not layer:
                        z+=f**4*(3.23*sin(52*t)+.62*k)
                    if layer:
                        z+=side*((11.1 if over==1 else 22.8)*(1-f**2.06)
                                 +(.72 if over==1 else 2.45)+2*sin(f*pi))
                        z+=side*max(0.,1.-abs(t))*(1.-f)*3.2
                    z+=side*((1-k*k)*.64-.76*k*t)
                    nr.append(s.point((x,y+.16*u*t,z),(u,start-y,f)))
                if row:s.bridge(row,nr,'covert' if layer else 'flight',rev=side>0)
                row=nr

def bare_parts(s,near):
    n=18 if near else 8
    # Low culmen with a shallow saddle at the nares and slightly darker
    # mandibular horn. Slender tip, the mandible ends just behind it.
    s.loft_y([(180,65,10,5),(193,65,12.2,7.43),(202,65,11.3,6.49),
              (210,65.2,9.3,6.29),(221,65.1,7.64,5.82),(234,64.7,5.59,4.94),
              (245,63.2,3.83,3.41),(252,61.8,1.85,1.94),(256,60.5,.36,.44)],'amber',n)
    s.loft_y([(183,59,12,5),(196,57.9,11.7,4.75),(207,57.4,10.2,4.2),
              (216,57.4,8.7,3.99),(228,58,6.4,3.2),(247,58.7,3.2,1.77),
              (254,59.9,.58,.66)],'ochre',n)
    for sign in (-1,1):
        def t(rows,material,nn):
            s.tube([(x*sign,*r) for x,*r in rows],material,nn)
        t([(16.9,172,66,3.48,4),(17.2,182,66,4.21,6.5),(14.1,191,65,3.61,6.1),
           (10.5,200,64,2.5,6.13),(8.56,210,62,.9,2.4)],'lores',13 if near else 6)
        s.ball((sign*19.63,179.8,67.05),(2.58,6.35,5.68),'horn',n,n//2)
        s.ball((sign*20.59,180.2,67.1),(2.29,5.28,4.78),'iris',n,n//2)
        s.ball((sign*22,180.86,67.2),(1.72,2.95,2.82),'eye',n,n//2)
        if near:
            t([(20.2,175,59,.16),(21.11,181,60,.57),(19.45,185,61,.82),
               (15.23,193,60,.94),(11.6,201,60,.87),(10,208,60,.75),
               (8.1,218,60.2,.64),(3.85,245,60.2,.48),(1.08,254,60,.19)],'horn',6)
            t([(11.3,201,66,.2),(10,207,66,.73),(8.48,215,65.7,.24)],'horn',7)
            # The mobile upper lid shades the top of the iris. The lower
            # orbital rim turns to straw coloured skin towards the gape.
            t([(20.64,173.2,67.9,.45),(21.66,175,70.2,.64),(22.06,179.7,71.53,.68),
               (21.34,183,71.22,.61),(20.72,186.1,68.65,.29)],'horn',8)
            t([(20.5,171,69.54,.93),(21.,177.1,72.03,1.64),
               (20,182,72.68,1.4),(17.7,189,70.3,.58)],'cream',8)
            t([(20.72,172.9,65.2,.58),(21.48,177,62.76,1.23),
               (21.42,181,62.34,1.32),(20.14,185.4,63.94,.72)],'lores',8)
            t([(19.4,177,62,.45),(17.3,185,59,1.17),
               (14.7,192,57.4,.44)],'white',8)

def body(mt,near,tuft):
    s=Skin();g=random.Random(SEED+91+tuft)
    n=32 if near else 12
    row=None
    for u in np.linspace(0,len(PROFILE)-1,51 if near else 26):
        sect=anatomy(u);new=[]
        for j in range(n):
            a=CYCLE*j/n
            new.append(s.point(contour(sect,a,g.uniform(-.13,.13)),belt(u,a)))
        if row:s.bridge(row,new,'white',True)
        else:s.poly(new[::-1],'white')
        row=new
    s.poly(row,'white')
    if near:jacket(s,g,tuft)
    elif tuft:
        for a in (.65,1.12,1.66,1.98,2.23):plumage(s,12,a,2.3,4,2.85,g,fray=True)
    a=len(s.v)
    rectrices(s,near,g)
    b=len(s.v)
    bare_parts(s,near)
    tail_uv=s.uv[a:b]
    s.uv[a:b]=[(0,0,0)]*(b-a)
    s.uv[b:]=[(1,0,0)]*(len(s.v)-b)
    for k,(q,r) in enumerate(zip(s.v,s.uv)):
        # A stout heron. Keep a deep, compact S between keel and head.
        x,y,z=q
        s.v[k]=(x,y-8*r[0],z-4*r[0])
    m=s.mesh('Mantle',mt)
    attribute(m,'mantle',np.array(s.uv))
    attribute(m,'nap',np.array(s.v)*.001)
    quill=np.zeros((len(s.v),3))
    quill[a:b]=tail_uv
    attribute(m,'quill',quill)
    # Lateral spread follows the bank. A small pitch change is distributed
    # over the actual feathers and fades out inside the rump.
    fan=np.zeros_like(quill)
    for k in range(a,b):
        x,y,z=s.v[k]
        a1=ease((-y-88)/87)
        fan[k]=(.00029*x*a1,.0029*abs(x*.03)*a1,.008*a1)
    attribute(m,'fan',fan)
    return m

def neck_group():
    ng=bpy.data.node_groups.new('EGRET_S_curve','GeometryNodeTree')
    for direction in ['INPUT','OUTPUT']:
        ng.interface.new_socket(name="Geometry",in_out=direction,socket_type='NodeSocketGeometry')
    ids=[ng.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocketFloat').identifier
         for name in ('Nod','Level','Look','Upright','Rudder')]
    add=ng.nodes.new;link=ng.links.new
    gi=add('NodeGroupInput');go=add('NodeGroupOutput')
    n=add("GeometryNodeInputNamedAttribute");n.data_type='FLOAT_VECTOR'
    n.inputs['Name'].default_value="mantle"
    split=add("ShaderNodeSeparateXYZ");link(n.outputs[0],split.inputs[0])
    angles=add("ShaderNodeCombineXYZ")
    for j in range(3):link(gi.outputs[j+1],angles.inputs[j])
    def scale(v,s):
        m=add("ShaderNodeVectorMath");m.operation='SCALE'
        if type(v)==tuple:m.inputs[0].default_value=v
        else:link(v,m.inputs[0])
        link(s,m.inputs[3])
        return m.outputs[0]
    field=add('GeometryNodeInputPosition')
    rot=add('ShaderNodeVectorRotate');rot.rotation_type='EULER_XYZ'
    rot.inputs['Center'].default_value=(0,.118,.03)
    link(field.outputs[0],rot.inputs['Vector'])
    link(scale(angles.outputs[0],split.outputs[0]),rot.inputs['Rotation'])
    upright=scale((0,-.034,.042),gi.outputs['Upright'])
    move=add('GeometryNodeSetPosition')
    link(gi.outputs[0],move.inputs[0])
    link(rot.outputs['Vector'],move.inputs['Position'])
    fan=add('GeometryNodeInputNamedAttribute');fan.data_type='FLOAT_VECTOR'
    fan.inputs['Name'].default_value='fan'
    offset=add('ShaderNodeVectorMath');offset.operation='ADD'
    link(scale(upright,split.outputs[0]),offset.inputs[0])
    link(scale(fan.outputs[0],gi.outputs['Rudder']),offset.inputs[1])
    link(offset.outputs[0],move.inputs['Offset'])
    link(move.outputs[0],go.inputs[0])
    arrange(ng)
    return ng,ids

def leg(mt,near,muddy):
    """Feathered breeches, two long bones and toes. Bones aim down (-Z)."""
    n=16 if near else 6
    s=Skin();g=random.Random(SEED+372*muddy)
    s.tube([(0,1,7,17,18),(0,1,-10,17,19),(0,0,-19,15,16),
            (0,0,-32,11,13),(0,.3,-45,7.2,8.3),(0,0,-57,3.8,4)],'white',n)
    if near:
        # Tibial coverts end in wisps, with broken outlines on both flanks.
        for j in range(42):
            a=j*2.4
            x=cos(a);y=sin(a)
            length=g.uniform(33,59)
            t=(length-33)/26
            end=13-7.7*t
            s.tube([(x*12,y*14,-12,4),(x*(12-4*t),y*(14-5*t),-22-12*t,3),
                    (x*end,y*end,-length,.16)],'white',6)
    s.tube([(0,0,-46,4.4),(0,-.16,-72,3.4),(0,-.5,-84,3.13,3.36),
            (0,-.33,-103,3.16,3.43),(0,0,-110,3.68,4),(0,0,-116,4.61)],'leg',n)
    s.ball((0,0,-116),(4.85,5.5,4.7),'horn',n,7 if near else 4)
    if near:
        for j in range(9):
            z=-89-2.78*j
            s.tube([(0,-.27,z,3.28+j*.06,3.39+j*.07),
                    (0,-.27,z-.56,3.23+j*.06,3.49+j*.07)],'horn',10)
    upper=s.mesh('Hock',mt)
    s=Skin()
    s.tube([(0,0,1,4.26),(0,.05,-10,3.6,3.98),(0,.3,-31,3.1,3.34),
           (0,.31,-56,3.02,3.1),(0,.13,-72,3.4,3.44),
           (0,0,-78,4.1,3.74)],'horn',n)
    if near:
        for j in range(27):
            z=-8-2.48*j
            r=3.18+.38*((j-16)/15)**2+.06*g.random()
            s.tube([(0,.33,z,r),(0,.33,z-.6,r+.096)],'scute',9)
        if muddy:
            for j in range(22):
                a=j*2.4
                s.ball((2.74*cos(a),2.74*sin(a),g.uniform(-77,-59)),
                       (g.uniform(.71,1.3),1.1,g.uniform(1.2,3)),'silt',6,4)
    lower=s.mesh('Tarsus',mt)
    s=Skin()
    s.ball((0,0,0),(5.1,6,3.7),'silt' if muddy else 'horn',n,6 if near else 4)
    curl=[(0.,0.,0.)]*len(s.v)
    for j,(x,y) in enumerate(((-11,35),(.7,43),(11.85,36),(-6,-19))):
        t='silt' if muddy else 'horn'
        z=g.uniform(-1,.6)
        s.tube([(0,0,0,2.38),(x*.23,y*.29,1.3,2.02),
                (.5*x,y*.52,z,1.86),(x*.71,y*.68,z,1.72),
                (x*.88,.82*y,1,1.45),(x,y,1.14,1.55)],t,8 if near else 5)
        s.tube([(x*.98,y*.98,1.13,1.49),(x*1.13,y*1.108,1.31,1.14),
                (x*1.21,y*1.17,.04,.84),(x*1.26,y*1.21,-3.19,.2)],'claw',7 if near else 4)
        if near:
            for v in (.37,.68,.98):
                s.ball((v*x,v*y,1.1 if v>.8 else z),(1.8,2.24,1.67),t,8,4)
            # Fold each digit from the pad, then curl it a little further
            # at the distal joint. The claw travels with the last segment.
            for xx,yy,zz in s.v[len(curl):]:
                t=max(0.,min(1.,yy/y))
                pull=.255 if j!=3 else .09
                da=(-.076,-.134,-.177,-.119)[j]
                db=(-.11,-.16,-.268,.14)[j]
                y1=yy*cos(da)-zz*sin(da)
                z1=yy*sin(da)+zz*cos(da)
                flex=db*ease((t-.43)/.27)
                dy=y1-.61*y*cos(da)
                dz=z1-.61*y*sin(da)
                y2=y1+dy*(cos(flex)-1)-dz*sin(flex)
                z2=z1+dy*sin(flex)+dz*(cos(flex)-1)
                curl.append((-.001*x*t*pull,.001*(y2-yy),.001*(z2-zz)))
    toes=s.mesh('Toes',mt)
    if near:attribute(toes,'grip',curl)
    return upper,lower,toes

def toe_group():
    ng=bpy.data.node_groups.new('EGRET_Digits','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    key=ng.interface.new_socket(name='Relax',in_out='INPUT',socket_type='NodeSocketFloat').identifier
    add=ng.nodes.new;link=ng.links.new
    gi=add('NodeGroupInput');go=add('NodeGroupOutput')
    move=add('GeometryNodeSetPosition')
    field=add('GeometryNodeInputNamedAttribute');field.data_type='FLOAT_VECTOR'
    field.inputs['Name'].default_value='grip'
    scale=add('ShaderNodeVectorMath');scale.operation='SCALE'
    link(field.outputs[0],scale.inputs[0]);link(gi.outputs[1],scale.inputs[3])
    link(gi.outputs[0],move.inputs[0]);link(scale.outputs[0],move.inputs['Offset'])
    link(move.outputs[0],go.inputs[0])
    arrange(ng)
    return ng,key

# ---- Wings -------------------------------------------------------------
# Leading contour, length of fleshy chord, leading radius, Z of camber line.
CARPUS=np.array([
 (8,56,121,22,19),(25,65,122,24,21),(46,65,114,23,24),
 (70,57,106,20,26),(97,49,95,15.3,26),(114,48,90,13,26),
 (133,53,88,12.1,25),(160,70,89,11,24),(184,87,91,10,23),
 (207,99,95,9.7,23),(221,102,98,9.5,22),(236,100,96,9.4,22),
 (255,96,92,8.8,22),(278,88,86,7.6,21),(304,78,78,6,19.5),
 (334,66,67,4.6,18),(355,58,53,3.2,17),(375,49,39,2.5,16),
 (392,40,27,1.7,15),(408,30,12,.9,14),(421,21,1,.1,13),(455,5,1,.1,9)
],float)

def smooth_sections():
    cols=[]
    for j in range(len(CARPUS)-1):
        a,b,c,d=CARPUS[max(0,j-1)],CARPUS[j],CARPUS[j+1],CARPUS[min(j+2,len(CARPUS)-1)]
        for t in np.arange(8)*.125:
            cols.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
    cols.append(CARPUS[-1])
    rows=np.array(cols).T
    return [tuple(np.interp(x,rows[0],c) for c in rows[1:]) for x in range(501)]
SPAN=smooth_sections()
def foil(x):
    n=min(max(0,int(x)),499);t=x-n
    return tuple(a+(b-a)*t for a,b in zip(SPAN[n],SPAN[n+1]))
def leading(x):
    return foil(x)[0]
def camber(x,y,side=0):
    f,c,r,z=foil(x)
    d=f-y
    h=z+.089*d-.00091*d*d
    if side:
        t=min(1,max(0,d/c))
        h+=side*3.04*r*sqrt(t)*(1-t)**1.5
    return h

def forearm(s,near):
    row=None
    n=14 if near else 6
    for x in ([v[0] for v in CARPUS[:-1]] if not near else np.linspace(12,421,57)):
        l,c,r,z=foil(x)
        new=[]
        for j in range(n*2):
            t=.5+.5*cos(pi*j/n)
            y=l-c*t
            h=camber(x,y,(1 if j<=n else -1))
            new.append(s.point((x,y,h),(t,x/422,r/24)))
        if row:s.bridge(row,new,'arm',True,True)
        else:s.poly(new,'arm')
        row=new
    s.poly(row[::-1],'arm')

def fringe(s,rows,dx,dy):
    # A tapered group of strands follows the curvature of the vane, with
    # a shorter split on one lip. Use a separate stream for the fine wear.
    g=random.Random(SEED+761*rows[0][0])
    d=V((dx,dy,0)).normalized()
    across=V((-d.y,d.x,0))
    for j in range(g.randint(8,18)):
        sign=g.choice((-1,1))
        v=rows[g.randrange(-8,-1)]
        first=0 if sign<0 else -1
        end=first-sign
        a=V(s.v[v[first]])
        b=V(s.v[v[end]])
        r=g.uniform(.6,1.85)
        half=across*r*.47
        delta=g.uniform(.5,2.17)*sign*across+V((0,0,g.uniform(-.45,.58)))
        delta+=d*g.uniform(1.9,5.4)
        start=a.lerp(b,.21)
        uv=s.uv[v[first]]
        l=s.point(start-half,uv)
        u=s.point(start+half,uv)
        k=s.point(start+delta*.76+half*.56,uv)
        m=s.point(start+delta*.74-half*.53,uv)
        tip=s.point(start+delta,uv)
        s.poly((u,l,m,k),'flight')
        s.poly((k,m,tip),'flight')

def feather(s,g,a,b,w,near,side=0,nick=False,digit=-1,small=False):
    """A curved asymmetric vane, narrow outer web, leading crown, fine splits.
    Forearm and hand use the same surface as their respective covert beds."""
    x,y=a;dx,dy=b[0]-x,b[1]-y
    l=hypot(dx,dy);nx=-dy/l;ny=dx/l
    bow=g.uniform(-.26,.22)*w
    twist=g.uniform(.46,.81)
    jitter=g.uniform(-.75,.75)
    base=len(s.v)
    if not near:
        across=(-1,0,1)
        stations=([0,.54,.86,1.] if side else [0,.48,.733,.839,.929,.983,1.])
    elif small:
        across=(-1,-.55,0,.47,1)
        stations=[0,.35,.68,.91,.988,1.]
    elif side:
        across=(-1,-.53,0,.6,1)
        stations=[0,.21,.46,.65,.8,.907,.963,.99,1]
    else:
        across=(-1,-.8,-.53,-.19,0,.17,.53,.82,1.)
        stations=[0,.16,.27,.39,.51,.63,.73,.78,.835,.89,.93,.955,.974,.988,.997,1]
    slits={}
    if near and not small:
        if nick:slits[.947]=(-1,.52)
        if not side:
            for j in range(g.choice([0,1,1,2])):
                slits[g.uniform(.69,.97)]=(g.choice([-1,1]),g.uniform(.085,.277))
        for a1 in slits:stations.extend([a1-.006,a1,a1+.005])
        stations.sort()
    last=None
    bias=(.881 if digit>=0 and not side else .898)+g.uniform(-.067,.043)
    phase=g.uniform(-pi,pi)
    mat='covert' if side else 'flight'
    rows=[]
    for t in stations:
        # Web tapers strongly in outermost two primaries.
        scale=(.37+.64*ease((t+.05)/.67))*(1-.042*t)
        if digit>=3 and not side:
            scale*=1-(.146 if digit<7 else .186)*ease((t-.735)/.207)
        scale*=sqrt(max(.0006,1-max(0,(t-bias)/(1-bias))**2))
        if side and not small:scale*=1.12
        curl=sin(pi*t)
        row=[]
        for k in across:
            kw=k*(1-.143*k)
            if t in slits:
                edge,depth=slits[t]
                if k*edge>.0:kw*=1-depth*abs(k)**1.4
            off=kw*scale*w
            h=t
            if near and k*k>.98:
                off+=g.uniform(-.326,.36)*scale
                h=min(1.,t+g.uniform(-.0031,.0031))
            xx=x+dx*h+nx*(off+bow*curl)
            yy=y+dy*h+ny*(off+bow*curl)
            tilt=twist*kw*scale*(1.72 if digit>3 else 1)
            roundness=(.79 if side else 1.36)*(1-abs(k)**1.7)*scale
            if side:
                rise=side*(.35+(.68 if not small else .69)*t+roundness+.71*tilt+.51*jitter)
                if small:rise+=side*(.51*t*t+.23*sin(phase+6*t))
            else:
                rise=tilt+roundness+jitter*t*t*1.58+.47*sin(t*7+phase)*t
            if near and not small:
                rise+=.55*sin(7.4*k+9*t+phase)*ease((t-.77)/.23)
            zz=camber(xx,yy,side)+rise
            # Coordinates along/across each rachis in mm. Third channel measures tip.
            row.append(s.point((xx,yy,zz),(off,l*t,t)))
        if last:s.bridge(last,row,mat,False,side>=0)
        last=row
        rows.append(row)
    if near and not side:
        fringe(s,rows,dx,dy)
        shaft=[]
        for t in (.27,.36,.43,.48,.55,.6,.67,.72,.75,.79,.83,.86,.9,.947):
            curl=sin(pi*t)
            xx=x+dx*t+nx*bow*curl;yy=y+dy*t+ny*bow*curl
            zz=camber(xx,yy)+jitter*t*t*1.58+.47*sin(t*7+phase)*t+1.18
            shaft.append((xx,yy,zz,.74-.63*t,.87-.8*t))
        s.tube(shaft,'shaft',7)
    if digit>=0 and not side:
        for k in range(base,len(s.v)):s.digit[k]=digit

def remiges(s,g,near,nicked):
    secs=[]
    for j in range(SECONDARIES):
        t=j/(SECONDARIES-1)
        x=23+t*188
        tip=(32+t*222+6*sin(t*5.8)+g.uniform(-2.4,2.4),
             -116-16*sin(pi*t)+6*sin(2*pi*t)+g.uniform(-4.15,4.15))
        base=(x,leading(x)-14)
        secs.append((base,tip))
        feather(s,g,base,tip,g.uniform(11.4,13.8),near)
    ends=[(273,-116),(296,-117),(321,-117),(345,-114),(376,-107),
          (406,-96),(431,-75),(446,-46),(449,-12),(436,23)]
    assert len(ends)==PRIMARIES
    for j,end in enumerate(ends):
        x=217+j*10.5
        start=(x,leading(x)-14)
        w=(13.4,13.9,14.9,16.5,17.9,18.8,19.5,18.9,17.1,14.9)[j]
        tip=(end[0]+g.uniform(-1,1),end[1]+g.uniform(-1.6,1.6))
        secs.append((start,tip))
        notch=(nicked==1 and j==7) or (nicked==2 and j==5)
        feather(s,g,start,tip,w,near,nick=notch,digit=j)
    if near:coverts(s,g,secs)
    else:
        for side in (-1,1):
            for j,(a,b) in enumerate(secs):
                f=(.62 if side>0 else .54)+g.uniform(-.048,.048)
                dest=(mix(a[0],b[0],f),mix(a[1],b[1],f))
                feather(s,g,a,dest,10.9+max(0,j-14)*.57,False,side)

def coverts(s,g,secs):
    # Greater coverts hide the roots of remiges. The lessers follow the ulna
    # into a cuff around the wrist, on both dorsal and ventral surfaces.
    for side in (-1,1):
        for j,(a,b) in enumerate(secs):
            width=10.97 if j<14 else min(15,11.4+.67*(j-14))
            width*=g.uniform(.91,1.08)
            reach=.606 if side>0 else .526
            reach+=.049*cos(j*.36)+g.uniform(-.057,.059)
            dest=(mix(a[0],b[0],reach)+g.uniform(-2,2),mix(a[1],b[1],reach))
            feather(s,g,a,dest,width,True,side)
        for layer in range(3):
            count=[30,35,39][layer]
            for j in range(count):
                x=26+(311-13*layer)*j/count+g.uniform(-1.7,1.7)
                sweep=12+4*sin(j*.38)+max(0,x-181)*.32
                sweep*=1-.18*layer
                edge=leading(x)
                xx=x+sweep
                ratio=[.882,.636,.4][layer]+g.uniform(-.055,.067)
                dest=(xx,leading(xx)-ratio*foil(xx)[1])
                start=(x,edge-g.uniform(2,9))
                feather(s,g,start,dest,g.uniform(7,10)-.61*layer,True,side,small=True)
        # The projecting alula and its shorter neighbours.
        for j in range(4):
            x=222-4*j
            feather(s,g,(x,leading(x)-5),(319-10*j,63-5*j),8.,True,side)
        for j in range(18):
            x=g.uniform(30,128)
            feather(s,g,(x,leading(x)-.7),(x+g.uniform(3,13),leading(x)-24),g.uniform(3.4,6.2),True,side,small=True)

def shoulder(s,g):
    """Long axillaries bridge the keel and the undersides of the arms.
    Shorter scapulars fan from the mantle, across the root of the wing."""
    for side in (-1,1):
        for tier,count in enumerate((14,17,21)):
            for j in range(count):
                q=(j+.5+g.uniform(-.29,.26))/count
                y0=43-82*q+3*tier
                y1=y0-(14+48*q)*g.uniform(.74,1.12)
                start=g.uniform(18,23)
                width=g.uniform(5.05,9.46)-tier*.51
                length=g.uniform(79,103)-tier*20
                tilt=g.uniform(-1.1,1.1)
                bow=g.uniform(-6.,5.)
                height=(35 if side<0 else 8.9)*(1-.47*abs(2*q-1)**2)
                row=None
                # Keep the fringe and outline intact. Spend fewer faces on
                # buried webs and on the near-linear run inside the breast.
                for f,taper in ((0,.42),(.3,.87),(.47,.97),(.64,1),
                                (.81,.85),(.93,.61),(.975,.38),(1,.04)):
                    nr=[]
                    for k in ((-1.,-.55,0.,.58,1.) if tier==0 else (-1.,0.,1.)):
                        off=taper*width*k
                        x=start+f*length+.25*off
                        y=mix(y0,y1,f)+bow*sin(pi*f)+off
                        bulge=height*(1-f)**(2.76 if side<0 else 1.78)
                        if side>0:bulge-=14.5*(1-f)**3.92
                        h=camber(x,y,side)+side*(bulge+1.11+.91*(1-k*k)+tilt*k)
                        nr.append(s.point((x,y,h),(off,f*length,f)))
                    if row:s.bridge(row,nr,'covert',rev=side>0)
                    row=nr
    # Marginal coverts wrap around the leading radius. Sparse lifted
    # strands interrupt the edge without a uniform fuzzy halo.
    for j in range(143):
        x0=g.uniform(36,322)
        w=g.uniform(.54,3.07)
        end=g.uniform(.41,1.04)*g.choice([1,1,-1])
        drift=g.uniform(2,14)
        lift=g.uniform(.21,1.04)
        row=None
        for t,taper in ((0,.44),(.2,.89),(.44,1.),(.73,.74),(.91,.42),(1.,.025)):
            nr=[]
            a=end*(t-.251)
            for k in (-1.,0.,1.):
                x=x0+drift*t+k*taper*w
                l,c,r,z=foil(x)
                y=l-.49*c*(1.-cos(a))
                h=camber(x,y,1 if a>0 else -1)
                d=lift*(1.2*t**.45-.23*k*k-.18)
                nr.append(s.point((x,y-cos(a)*d,h+sin(a)*d)))
            if row:s.bridge(row,nr,'down',rev=end<0)
            row=nr

def wing(mt,near,nicked):
    s=Skin();s.digit={}
    g=random.Random(SEED+267*int(nicked))
    forearm(s,near)
    remiges(s,g,near,nicked)
    if near:shoulder(s,g)
    m=s.mesh('Remiges',mt,True)
    pts=np.array(s.v)
    attribute(m,'nap',pts*.001)
    wing_basis(m,pts,s.digit)
    return m

def wing_basis(m,p,digits):
    """Integrate local angle over span. A lag in hand angle curls the outer
    wing under the raised wrist on recovery. Fourier-compress the cycle."""
    x,y,z=p.T
    axis=np.arange(0.,461.)
    root=np.clip((axis-19)/27,0,1)
    fore=smooth((axis-87)/97)
    hand=smooth((axis-193)/119)
    tip=smooth((axis-278)/145)
    def pose(ph):
        # Upper arm rises first. Elbow tucks back, wrist leads, tips
        # lag and fold under on recovery. Inner webs follow the humerus.
        r=((1-sin(ph))*.5)**3
        load=((1+sin(ph))*.5)**2
        # The carpal joint holds the arch. The heavier primaries trail it
        # under load, then flex below the wrist as the ulna rises again.
        arm_ang=12+39*cos(ph+.18)
        wrist_ang=4+49*cos(ph+.02)+15*r
        finger_ang=-7+51*cos(ph-.50)-28*r
        a=np.deg2rad((1-fore)*arm_ang+fore*wrist_ang
                     +hand*(finger_ang-wrist_ang)+tip*(17*sin(ph-.20)-3*r))
        a*=root
        # Integrate along the leading edge, with sweep concentrated at
        # finger roots. Elbow retracts on recovery, before the wrist.
        sweep=np.deg2rad((-17*r*(1-fore)+fore*(22*r-4*load)
                -hand*(57*r+3*load)+tip*4*sin(ph)))*root
        ca=np.cos(a)
        cx=np.interp(x,axis,np.cumsum(ca*np.cos(sweep))-1)
        cz=np.interp(x,axis,np.cumsum(np.sin(a)))
        cy=np.interp(x,axis,np.cumsum(ca*np.sin(sweep)))
        aa=np.interp(x,axis,a)
        t=smooth((x-31)/210)
        toward_hand=smooth((x-178)/115)
        washout=.112*np.sin(ph-.28)*t + r*(.095*t+.16*toward_hand)
        dz=z-23+(64-y)*washout
        # Unload some projected span as the elbow folds back.
        cx*=1-r*(.031*t+.021*toward_hand)
        cy+=20*r*t-10*load*t
        ychord=64+(y-64)*(1-r*t*.10)
        return np.column_stack([cx-dz*np.sin(aa),cy+ychord,23+cz+dz*np.cos(aa)])
    # The long fingers open out past one another a little on loaded strokes.
    spread=np.zeros_like(p)
    for i,j in digits.items():
        t=ease((x[i]-255)/180)
        a=max(j-3,0)/6
        spread[i,:]=(5.8*sin(j)*t,(35*a-10)*t,7*t*t*sin(j*2))
    attribute(m,'splay',spread*.001)
    # Pressure behind the leading spar turns the chord, chiefly out on
    # the hand. Retain a common leading edge on all the layers.
    pivot=np.interp(x,CARPUS[:,0],CARPUS[:,1]-.22*CARPUS[:,2])
    arm=(pivot-y)*smooth((x-45)/229)
    attribute(m,'wash',np.column_stack([.51*arm,np.zeros_like(arm),.863*arm])*.001)
    pts=np.array([pose(k*CYCLE/32) for k in range(32)])
    modes=np.fft.rfft(pts,axis=0)*(.001/32)
    attribute(m,'mean',modes[0].real)
    for h in range(1,HARMONICS+1):
        attribute(m,'s'+str(h),-2*modes[h].imag)
        attribute(m,'c'+str(h),2*modes[h].real)
    t=np.clip((x-12)/438,0,1)
    rest=np.column_stack([27+34*np.sin(pi*(.26+.72*t))+.43*(z-23),
                          57-226*t+.14*(y-44),
                          5+(.409*(y+12))+.39*(z-17)])
    attribute(m,'roost',rest*.001)

def deform_group():
    ng=bpy.data.node_groups.new("EGRET_Wrist",'GeometryNodeTree')
    for direction in ['INPUT','OUTPUT']:
        ng.interface.new_socket(name="Geometry",in_out=direction,socket_type='NodeSocketGeometry')
    ids=[ng.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocketFloat').identifier
         for name in ('Phase','Extension','Splay','Twist')]
    add=ng.nodes.new
    link=ng.links.new
    gi=add('NodeGroupInput'); go=add('NodeGroupOutput')
    def arg(s,v):
        if isinstance(v,(float,int)):s.default_value=v
        else:link(v,s)
    def scalar(k,a,b=0):
        nd=add("ShaderNodeMath");nd.operation=k
        arg(nd.inputs[0],a);arg(nd.inputs[1],b)
        return nd.outputs[0]
    def vec(k,a,b):
        nd=add("ShaderNodeVectorMath");nd.operation=k
        arg(nd.inputs[0],a);arg(nd.inputs[3 if k=='SCALE' else 1],b)
        return nd.outputs[0]
    def attr(name):
        nd=add("GeometryNodeInputNamedAttribute");nd.data_type='FLOAT_VECTOR'
        nd.inputs['Name'].default_value=name
        return nd.outputs[0]
    out=attr('mean')
    for h in range(1,HARMONICS+1):
        angle=scalar('MULTIPLY',gi.outputs['Phase'],h)
        for k,p in [('COSINE','c'),('SINE','s')]:
            out=vec('ADD',out,vec('SCALE',attr(p+str(h)),scalar(k,angle)))
    out=vec('ADD',out,vec('SCALE',attr('splay'),gi.outputs['Splay']))
    out=vec('ADD',out,vec('SCALE',attr('wash'),gi.outputs['Twist']))
    t=gi.outputs['Extension']
    out=vec('ADD',vec('SCALE',out,t),vec('SCALE',attr('roost'),scalar('SUBTRACT',1,t)))
    move=add("GeometryNodeSetPosition")
    link(out,move.inputs['Position']);link(gi.outputs[0],move.inputs[0]);link(move.outputs[0],go.inputs[0])
    arrange(ng)
    return ng,ids

# ---- Performances ----------------------------------------------------
# Edit bearings here, then inspect from the moving lens. Positions are in
# metres. The orientation of a travelling bird is solved from its track.
# Keep the separate() pass after path authoring. It runs only at build time.
# Uncouple neighbours which are seen in the same 20 degrees of sky.
# These small differences in Hz accumulate from the first push, retaining
# the launch times, deep opening beat, and 3 to 3.5 Hz transit.
CADENCE={12:-.127,14:.185,16:-.225,18:-.18,26:-.151,
         30:.209,32:-.17,33:-.112,34:.129,35:.24}
def phases(i,frames):
    age=frames-base.ROOST[i][0]
    freq=3+(i%9)/17
    if i==4:freq=3.32
    if i==9:freq=3.18
    if i<NEAR:
        f=base.PASSES[i][2]
        # Pin both value and velocity of the flap guide at the crossing.
        target=atan2(base.egret_flap(i,f-.25)-base.egret_flap(i,f+.25),
                     2*sin(CYCLE*freq*.25/FPS)*base.egret_flap(i,f))
        # Integrate a linear change of beat frequency over eight frames.
        # The first beat is already loaded, the last has the guide phase.
        target+=CYCLE*round((3.22*(f-base.ROOST[i][0])/FPS-target/CYCLE))
        duration=f-base.ROOST[i][0]
        early=max(3.,min(3.49,(target*FPS/CYCLE-5*freq)/(duration-5)))
        u=np.clip(frames-f+9,0,8)
        smoothstep=u*u/16+np.maximum(frames-f+1,0)
        phase=target+CYCLE/FPS*((frames-f)*early+(freq-early)*(smoothstep-5))
        return np.maximum(-.54,phase)
    g=random.Random(SEED+i)
    initial=g.uniform(-.24,.24)
    freq=g.uniform(3.078,3.42)+CADENCE.get(i,0)
    stroke=(age+initial)*CYCLE*freq/FPS
    # A swell of effort after the leap, then uncorrelated changes in rate.
    phase=g.uniform(0,CYCLE)
    stroke+=.128*np.sin(.117*age+phase)+.045*np.sin(.066*age+i)
    return np.maximum(-.45,stroke)

# Northbound low group, keyed by roost number. Columns are departure angle
# N of W, speed, intermediate and bend headings, bend start/duration,
# last heading and two Z marks. Integrate speed, not screen positions.
LOW={
10:(25.27,9.85,26.43,45.13,586.4,43.4,66.76,-27.02,-26.71),
11:(-2.64,9.82,19.77,13.02,569.2,54.3,35.84,-26.95,-26.49),
12:(22.58,9.92,20.93,32.57,582.4,62.4,84.61,-25.94,-25.84),
13:(20.90,9.99,24.77,13.14,577.8,40.0,32.21,-26.22,-26.42),
14:(11.58,9.92,16.93,22.39,575.7,38.0,72.25,-26.66,-26.82),
15:(13.99,9.92,20.4,16.33,568.6,50.9,47.99,-25.33,-25.38),
16:(6.12,9.96,45.4,22.08,564.9,40.5,75.05,-27.,-26.37),
17:(-2.37,9.93,28.89,15.37,580.3,53.9,76.44,-26.95,-26.55)}
# Peel out toward the nose of the camera between the other groups.
# Ground speed, initial heading, climb, frames before easing the climb,
# start of the long turn, turn rate and early steering correction.
BLUE={
    18:(9.978, -6.26, 20.38, 15.18, 585.8, 40.77, 12.44),
    25:(9.99, -10.33, 30.13, 9.95, 574.25, 39.0, 15.41),
    32:(9.998, 14.95, 14.59, 25.92, 578.48, 33.32, -6.39),
    27:(9.964, -4.61, 36.21, 19.41, 568.37, 36.14, -4.7),
    30:(10.0, 7.28, 16.71, 13.16, 581.72, 29.37, 12.03),
    33:(9.998, 5.32, 17.6, 4.11, 599.31, 40.64, 16.49),
    26:(9.992, 15.08, 36.53, 10.36, 593.31, 36.37, -4.35),
    28:(9.824, -4.68, 37.43, 21.11, 580.01, 39.07, 0.64),
    31:(9.99, 20.1, 26.29, 15.11, 568.43, 25.1, -9.13),
    34:(9.482, 20.79, 29.66, 9.33, 568.26, 28.38, -15.32),
    29:(9.452, 19.01, 38.83, 28.1, 582.0, 22.42, -13.21),
    36:(9.99, 17.08, 38.78, 26.59, 590.06, 27.43, -0.82),
    38:(9.994, -10.14, 34.08, 26.17, 570.67, 34.67, 10.34),
    39:(9.994, 17.89, 31.73, 27.11, 582.11, 24.65, -1.11),
    44:(9.884, -8.46, 38.97, 24.56, 591.54, 31.54, 16.76),
    41:(9.99, -5.06, 38.67, 8.54, 582.98, 37.17, 14.22),
}
def smooth(x):
    u=np.clip(x,0,1)
    return u*u*(3-2*u)
def integral(dt,rate):
    return np.cumsum(dt*(rate+np.roll(rate,1))*.5)
def elapsed(age):
    t=np.maximum(0,age/FPS)
    return np.where(t<.28,t*t/.56,t-.14)
def low_track(i,fr):
    f,p,*_=base.ROOST[i]
    a0,sp,b0,b1,start,dur,b2,z,z2=LOW[i]
    tt=elapsed(fr-f)
    theta=np.deg2rad(a0+(b0-a0)*smooth((fr-f-4)/28)+(b1-b0)*smooth((fr-start)/dur)
                     +(b2-b1)*smooth((fr-638)/54))
    speed=sp-.44*smooth((fr-618)/46)
    dt=np.diff(tt,prepend=0)
    x=p[0]-integral(dt,speed*np.cos(theta))
    y=p[1]+integral(dt,speed*np.sin(theta))
    h=p[2]+(z-p[2])*smooth(tt/2.36)+(z2-z)*smooth((tt-2.36)/3.1)+.15*np.sin(tt*1.89+i)*smooth(tt)
    return np.column_stack((x,y,h))

def blue_track(i,fr):
    start,p,*_=base.ROOST[i]
    speed,heading,tilt,coast,turn,rate,inc=BLUE[i]
    age=fr-start
    # The branch birds drop into motion a little sooner than the waders.
    t=np.maximum(age/FPS,0)
    dt=np.diff(np.where(t<.189,.35*t+.65*t*t/.378,t-.061425),prepend=0)
    yaw=np.deg2rad(heading+inc*smooth((age-3)/38)+75*smooth((fr-turn)/(75/rate*FPS)))
    elev=np.deg2rad(tilt+(4-tilt)*smooth((fr-start-coast)/27))
    vx=-speed*np.cos(elev)*np.cos(yaw);vy=speed*np.cos(elev)*np.sin(yaw);vz=speed*np.sin(elev)
    return np.column_stack([integral(dt,v) for v in (vx,vy,vz)])+p

def high_track(fr):
    # A shallow S before the last overhead turn. Accelerate out of the
    # reeds, dip and pull up past the cap. Preserve the survey pass in XYZ.
    f,p0,*_=base.ROOST[9]
    h=np.deg2rad(20.84-50.06*smooth((fr-599.89)/16.41)
                  +153.38*smooth((fr-618.2)/44.8))
    t=np.maximum((fr-f)/FPS,0.)
    tt=np.where(t<.175,.37*t+.63*t*t/.35,t-.0875*.63)
    dt=np.diff(tt,prepend=0)
    _,_,pass_f,dx,dy,dz=base.PASSES[9]
    goal=np.array(base.camera_pos(pass_f))+(dx,dy,dz)-p0
    j=int(np.argmin(np.abs(fr-pass_f)))
    z=tt*goal[2]/tt[j]
    z+=smooth((fr-576)/23)*smooth((pass_f-fr)/22)*.47
    z+=np.cumsum(smooth((fr-617.62)/11.95)*smooth((693-fr)/39)*6.12/FPS)
    speed=9.967-.86*smooth((fr-617)/15)
    ds=np.sqrt(np.maximum((speed*dt)**2-np.diff(z,prepend=0)**2,0.))
    x=integral(ds,-np.cos(h));y=integral(ds,np.sin(h))
    return np.column_stack((x*goal[0]/x[j],y*goal[1]/y[j],z))+p0

def separate(pts,frames):
    """Anticipatory avoidance. Fit smooth counter-arcs around closest
    encounters, respecting planted feet and the ten fixed near passages."""
    lim=1.16
    times=np.array([row[0] for row in base.ROOST])[:,None]
    free=smooth((frames-times)/9)
    free[:NEAR]*=0
    # Closest approaches in whole frames with half-frame sampling.
    for it in range(4):
        # Use a conservative sphere just outside extended remiges.
        q=pts[:,25:,:]-np.array([255,-367,-18])
        g=np.sum(q*q,axis=2)
        d=g[:,None,:]+g[None,:,:]-2*np.einsum('ikd,jkd->ijk',q,q)
        shift=np.zeros_like(pts)
        for i,j in zip(*np.where(np.tril(d.min(axis=2)<lim*lim,-1))):
            a,b=free[i],free[j]
            d2=np.where((a[25:]+b[25:])>.32,d[i,j],100.)
            k=25+np.argmin(d2)
            line=pts[i,k]-pts[j,k]
            dist=np.linalg.norm(line)
            if dist>=lim:continue
            # The correction starts well ahead of the encounter.
            push=.78*(lim-dist)*line/max(.001,dist*(a[k]+b[k]))
            bump=np.exp(-.5*((frames-frames[k])/9.4)**2)[:,None]
            shift[i]+=push*bump*a[:,None];shift[j]-=push*bump*b[:,None]
        pts+=shift
    return pts

def crosswind(fr,points):
    """Bank past the pilot. Curve away from the group before the pass,
    drop below the next pair beyond it. Exact water tap and pass in XY."""
    t,x0,y0=TOUCHES[4]
    _,_,f,dx,dy,dz=base.PASSES[4]
    goal=np.array(base.camera_pos(f)[:2])+(dx,dy)-(x0,y0)
    k=t-fr[0];j=f-fr[0]
    def bend(x):
        u=np.clip(x,0.,1.)
        return u-.05*np.sin(CYCLE*u)
    points[:,2]+=.43*smooth((fr-550)/23)*smooth((f-fr)/14)
    points[:,2]-=1.91*smooth((fr-586)/21)*smooth((642-fr)/30)
    points[:,2]+=.178*smooth((fr-557)/22)*smooth((606-fr)/16)
    # Integrate horizontal airspeed. Adjust the initial bearing to hit
    # the survey point while keeping speed constant through the skid.
    speed=9.87
    h=lambda a:a+(-46-a)*bend((fr-577)/13)+131*bend((fr-590)/58)
    dz=np.gradient(points[:,2])*FPS
    step=np.sqrt(np.maximum(0,speed*speed-dz*dz))/FPS
    def xy(a):
        x=integral(step,-np.cos(np.deg2rad(h(a))))
        y=integral(step,np.sin(np.deg2rad(h(a))))
        return np.column_stack((x-x[k],y-y[k]))
    a=27.
    for _ in range(3):
        q=xy(a)[j]
        a+=1.19*np.rad2deg(atan2(goal[1],-goal[0])-atan2(q[1],-q[0]))
    pos=xy(a)
    scaled=pos*goal/pos[j]+(x0,y0)
    # Only replace the airborne arc beyond the water contact.
    points[k:,:2]=scaled[k:]

def cloud_track(i,fr):
    """Resolve the guide into climb angle and bearing. Level out with
    undiminished airspeed; the foremost branch birds turn north first."""
    launch,p,v,when,rate=base.ROOST[i]
    g=random.Random(SEED*17+i)
    age=fr-launch
    dt=np.diff(elapsed(age),prepend=0)
    speed=np.clip(np.linalg.norm(v),8.38,9.79)
    head=np.arctan2(v[1],-v[0])
    angle=np.arctan2(v[2],np.hypot(*v[:2]))
    release=when*FPS
    # Northbound leaders clear the return view ahead of the camera.
    if i in (19,20,35,40,45):release-=21
    bend=rad(75)
    if 49<=i<98:
        # Neighbours choose the short way out, ahead of the next flush.
        w=1.-smooth((i-77)/21)
        w*=smooth((i-49)/12)
        head+=rad(w*g.uniform(4,22))
        release+=(g.uniform(5,23)-release)*w
        rate+=w*7
        bend-=rad(w*12)
    if i>=46:
        # Small groups rise together, a few stay closer to the water.
        angle=np.clip(angle+rad(7.7*cos(i*.51)+g.uniform(-6,9)),rad(15),rad(53))
    phase=g.uniform(0.,CYCLE)
    yaw=head+bend*smooth((age-release)/(75*FPS/rate))
    yaw+=rad(3.8)*np.sin(age*.062+phase)
    # Recover speed into horizontal motion after reaching the canopy.
    coast=np.clip(when*FPS,65,80)
    elev=angle+(rad(3.8)-angle)*smooth((age-coast+21)/40)
    elev+=rad(g.uniform(2.6,7.2))*np.sin(age*.08+phase*1.3)
    speed+=g.uniform(.08,.24)*np.cos(age*.105+phase*.6)
    xy=np.cos(elev)
    return np.column_stack([integral(dt,w*speed) for w in
                           (-xy*np.cos(yaw),xy*np.sin(yaw),np.sin(elev))])+p

# Closest birds of the low pair abandon the north turn for a moment.
# Final push-off duration, entry/exit frames and swept angles in degrees.
PEEL={7:(5.6,31.947,34.,-1.7,21.,2.54,57.96,9.8157),
      8:(4.55,33.649,22.,-.2,18.,7.9,58.09,9.8822)}

def veer(fr,i,pos):
    duration,north,angle,offset,length,release,rise,speed=PEEL[i]
    launch,p,*_=base.ROOST[i]
    hit=base.PASSES[i][2]
    t=np.maximum(0,(fr-launch)/FPS)
    tau=duration/FPS
    dt=np.diff(np.where(t<tau,t*t/(2*tau),t-tau*.5),prepend=0)
    yaw=np.deg2rad(north-angle*smooth((fr-hit-offset+length)/length)
                   +(angle+63)*smooth((fr-hit-release)/rise))
    ds=np.sqrt(np.maximum(0,(speed*dt)**2-np.diff(pos[:,2],prepend=p[2])**2))
    local=np.column_stack([integral(ds,v) for v in (-np.cos(yaw),np.sin(yaw))])
    j=hit-fr[0]
    pos[:,:2]=p[:2]+local*(pos[j,:2]-p[:2])/local[j]

def flights(frames):
    pts=np.array([[base.egret_pos(i,f) for f in frames] for i in range(N)])
    for i,(start,p,v,t,r) in enumerate(base.ROOST):
        a=frames-start
        sec=elapsed(a)
        g=random.Random(SEED+709*i)
        if i in LOW:pts[i]=low_track(i,frames)
        elif i in BLUE:pts[i]=blue_track(i,frames)
        elif i==9:pts[i]=high_track(frames)
        elif i>=18:pts[i]=cloud_track(i,frames)
        else:
            # Catch a little crosswind, straighten at the survey marks.
            until=base.PASSES[i][2]-frames
            arc=smooth((a-7)/18)*smooth((until+1)/23)
            pts[i,:,1]+=arc*g.uniform(-.32,.37)
            pts[i,:,2]+=arc*g.uniform(.075,.41)
        # The 94 ms crouch precedes the first loaded stroke.
        crouch=(.045+.009*sin(i*7))*np.exp(-((a+1)/1.24)**2)*np.clip((a+3)/2,0,1)
        if i in EARLY_BEND:crouch+=.018*np.exp(-((a+3)/2)**2)
        if i in PAUSE:crouch+=.021*np.exp(-((a+7)/1.85)**2)
        pts[i,:,2]-=crouch
        if i<len(TOUCHES):
            f,x,y=TOUCHES[i]
            k=int(np.argmin(abs(frames-f)))
            drop=pts[i,k,2]-(base.WATER_Z+.224)
            pts[i,:,2]-=drop*np.exp(-((frames-f)/2.6)**2)
            # Initial push over the tussock followed by a free step down.
            pts[i,:,2]+=.071*smooth(a/2.8)*smooth((6-a)/2.65)
        else:
            kick=.54 if i in LOW else .27 if i<NEAR else g.uniform(.155,.34)
            pts[i,:,2]+=kick*smooth((a+.4)/5)*smooth((25-a)/20)
        if i in SKIM:
            pts[i,:,2]-=.13*smooth((a-7)/6)*smooth((35-a)/15)
        pts[i,:,2]-=.012*np.cos(phases(i,frames))*np.clip((a-7)/4,0,1)
    crosswind(frames,pts[4])
    for pair in PEEL:veer(frames,pair,pts[pair])
    # Seat the breast centre at the lens marks to submillimetre precision.
    # Centre the stroke's heave on the mark over the preceding and next
    # two beats. This keeps both the stroke and the velocity at the mark.
    for i,(_,_,f,dx,dy,dz) in enumerate(base.PASSES):
        point=np.array(base.camera_pos(f))+(dx,dy,dz)
        off=point-pts[i,f-frames[0]]
        pts[i]+=smooth(1.-np.abs(frames-f)/15)[:,None]*off
    paths=separate(pts,frames)
    # Restore cruise speed after local evasions. Keep surveyed passages
    # fixed, spend and recover the slip over the rest of each arc.
    for i in range(NEAR,N):
        pos=paths[i]
        delta=np.diff(pos,axis=0,prepend=pos[:1])
        speed=np.linalg.norm(delta,axis=1)*FPS
        trim=np.clip(speed,8.06,9.99)-speed
        trim*=smooth((frames-base.ROOST[i][0]-8)/4)
        delta*= (trim/np.maximum(.1,speed))[:,None]
        paths[i]+=np.cumsum(delta,axis=0)
    return paths

def curves(ob,fr,columns):
    """Single object action with bulk fcurves. The same keys drive shutter samples."""
    ac=bpy.data.actions.new(ob.name+'•Flight')
    for path,axis,vals in columns:
        if isinstance(vals,tuple):f,v=vals
        else:f,v=fr,vals
        fc=ac.fcurves.new(path,index=axis)
        fc.keyframe_points.add(len(f))
        fc.keyframe_points.foreach_set('co',np.column_stack([f,v]).astype('f').ravel())
        fc.update()
    ob.animation_data_create().action=ac

def xyz(key,coords):
    return [(key,axis,val) for axis,val in enumerate(np.asarray(coords).T)]

def pose(i,frm,p,ph):
    start,anchor,v,t,r=base.ROOST[i]
    a=frm-start
    g=random.Random(SEED+i)
    # Look down the smoothed tangent, compensate part of the crosswind.
    # Body pitch travels less than the flight angle on a steep departure.
    def blur(col,sigma):
        r=int(3*sigma)
        w=np.exp(-.5*(np.arange(-r,r+1)/sigma)**2)
        return np.convolve(np.pad(col,(r,r),mode='edge'),w/w.sum(),mode='valid')
    step=np.median(np.diff(frm))
    vx,vy,vz=[np.gradient(col,frm)*FPS for col in p.T]
    vx,vy,vz=[blur(col,1.9/step) for col in (vx,vy,vz)]
    air=1.1 if i>=10 else .53 if i!=9 else .12
    yaw=np.unwrap(-np.arctan2(vx,vy+air))
    j=int(np.where(a>=5)[0][0])
    yaw[:j]=yaw[j]
    yaw=blur(yaw,2.6/step)
    flying=smooth((a+.8)/6)
    speed=np.hypot(vx,vy)
    pitch=(rad(g.uniform(30,40))-rad(7)*smooth((a+4)/3))*(1-flying)
    pitch+=(rad(2)+np.arctan2(vz,np.maximum(speed,5.5))*.64)*flying
    pitch+=rad(.81)*np.sin(ph+.72)*flying
    # Bank derives from the local curvature of each bird's own path.
    rate=-np.gradient(yaw,frm)*FPS
    bank=np.arctan2(speed*blur(rate,2.4/step),9.81)
    bank+=rad(1.4)*np.sin(a*.135+i)*flying
    bank*=smooth((a-6)/7)
    if i==4:
        # Carry the bank a fraction longer before rolling out. The feet
        # lie just below the dark far wing and the bill is in clear air.
        arc=smooth((frm-580)/9)*smooth((597-frm)/6)
        yaw+=rad(20.1)*arc
        bank-=rad(3.2)*arc
        pitch+=rad(1.7)*arc
    if i==9:
        yaw+=rad(12)*smooth((frm-603)/12)*smooth((628-frm)/8)
    yaw+=rad(g.uniform(-26,27))*(1-smooth((a+3)/5))
    return np.column_stack((pitch,bank,yaw))
def head_cues(i,frames,angles):
    start=base.ROOST[i][0]
    g=random.Random(SEED+i*17)
    scan=g.uniform(485,513)
    turn=rad(g.uniform(-51,51))
    nod=rad(g.uniform(-12,5))
    a=frames-start
    sm=smooth
    lift=sm((a+5)/8)
    alert=sm((frames-scan)/6)
    g2=random.Random(SEED+255*i)
    glance=g2.uniform(-.37,.42)
    glance_time=508+.625*(start-531)+g2.uniform(-7,8)
    # Heads turn toward the disturbance before the crouches travel along
    # the shore. Stagger both the length and the start of each response.
    tip=sm((frames-glance_time)/g2.uniform(3,6))*sm((-a-3)/7)
    if i in DUCK:
        duck=np.exp(-((frames-base.PASSES[i][2]+5)/4)**2)
    else:duck=0.
    pitch=-angles[:,0]+rad(1.4)-.14*duck+nod*(1-alert)
    bank=-angles[:,1]*.93
    yaw=(turn*(1-alert)-.13*alert)*(1-lift)-.19*angles[:,1]
    yaw+=glance*tip
    pitch+=rad(4)*tip
    yaw+=rad(g.uniform(2.5,7.1))*np.sin(a*.129+i*3.5)*lift
    if i==9:
        yaw+=rad(36)*sm((frames-601)/10)*sm((627-frames)/6)
    if i==0:
        yaw+=rad(19)*sm((frames-566)/7)*sm((582-frames)/6)
    if i==7:
        yaw-=rad(22)*sm((frames-587)/7)*sm((605-frames)/6)
    if i==8:
        yaw-=rad(14)*sm((frames-593)/6)*sm((606-frames)/5)
    if i==4:
        yaw+=rad(21)*sm((frames-579)/8)*sm((598-frames)/6)
        lead=sm((frames-580)/4)*sm((589-frames)/3)
        yaw+=rad(21)*lead
        pitch+=rad(8)*lead
    if i==5:
        glance=sm((frames-581)/7)*sm((596-frames)/4)
        yaw-=rad(9)*glance
        pitch-=rad(2)*glance
    # Keep the bill level even on the steep turns. The relative rotation
    # is applied progressively along the S rather than as a hinge.
    out=[]
    for rot,x,y,z in zip(angles,pitch,bank,yaw):
        target=Euler((rot[0]+x,rot[1]+y,rot[2]+z)).to_matrix()
        local=Euler(rot).to_matrix().transposed() @ target
        out.append(tuple(local.to_euler()))
    return np.array(out)

UPPER=.116
LOWER=.078
def legs(i,side,frames,ang,p):
    """Two-link IK. Target is a foot in the landing frame, then a trailing
    angle. The first six keep a step in reserve, into the film's pool."""
    t0=base.ROOST[i][0]
    hip=V((.018*side,-.036,-.034))
    g=random.Random(SEED+13*i+side)
    lag=g.uniform(0,4)
    foot_z=base.ROOST_FEET[i][2]
    sweep=g.uniform(-1.571,-1.502)
    if i==8:sweep+=.096*side
    bend=g.uniform(.186,.339)
    poses=[]
    for f,(pitch,bank,yaw),z in zip(frames,ang,p[:,2]):
        t=f-t0
        step=i<len(TOUCHES)
        rise=(t-6 if step else t)
        ankle=V((hip.x,0,foot_z-z))
        # Free the claws before stepping down from the 21 cm root ball.
        # Swing from the hock. The forward reach finishes at the toe mark.
        ankle.z+=.043*ease(t/2)*ease((6-t)/3.8)
        if step:
            ankle.y+=.03*ease(t/2.8)*ease((6-t)/2.2)
            ankle.z-=.2108*ease((t-2.67)/3.33)*ease((14-t)/8)
        # Transform planted ankle to body space for the two-bone solve.
        a=ankle.y*cos(pitch)+ankle.z*sin(pitch)-hip.y
        b=ankle.z*cos(pitch)-ankle.y*sin(pitch)-hip.z
        l=max(.046,min(UPPER+LOWER-.00005,hypot(a,b)))
        line=atan2(a,-b)
        top=line-acos((UPPER**2+l*l-LOWER**2)/(2*l*UPPER))
        shin=line+acos((LOWER**2+l*l-UPPER**2)/(2*l*LOWER))
        trail=ease((rise-lag)/9)
        # Slightly stagger the trailing feet as the straggler banks
        # overhead. Recover the parallel leg carriage on the downstroke.
        drift=side*.043*ease((f-600)/14)*ease((625-f)/8) if i==9 else 0.
        # One hock trails the bank a little. The feet close in the slipstream
        # and the outer toe swings through a smaller arc than the hock.
        drift+=side*.044*sin(t*.168+i)*trail
        if i==3:
            drift-=side*.076*ease((f-576)/6)*ease((590-f)/5)
        if i==4:
            drift-=(.062+.024*side)*ease((f-582)/7)*ease((598-f)/6)
            drift+=.172*ease((f-589)/3.2)*ease((596-f)/3.1)
            drift-=side*.042*ease((f-590)/2.6)*ease((598-f)/4)
        top=mix(top,sweep+.043*sin(t*.25+i+.3*side),trail)+drift
        shin=mix(shin,sweep+bend+.056*sin(t*.23+i-.5*side),ease((rise-lag)/12))+drift
        toe=mix(-pitch,-3.12+bend+.135*sin(i+side)+.052*sin(t*.227+side),
                ease((rise-lag)/12))+drift*.67
        poses.append((top,shin-top,toe-shin))
    return hip,np.array(poses)

def perform(i,frames,pts,lib,mod,coll):
    prefix=('Near' if i<9 else 'Over' if i==9 else 'Wake' if i<18 else 'Cloud')
    prefix='EGRET_'+prefix+'%03d_'%i
    def part(label,m,parent=None):
        ob=bpy.data.objects.new(prefix+label,m)
        coll.objects.link(ob)
        if parent:ob.parent=parent
        return ob
    start=base.ROOST[i][0]
    near=i<DETAIL_COUNT
    body=part('Breast',lib['body',near,i in TUFT])
    body.color=((.71+.23*sin(i*2.)) if i in CREAM else 0.,.5,.5,1)
    step=1 if near else 2
    # preserve contact frames; simplify just the distant cruise
    inds=np.where((frames>=start-12)&((frames<=start+19)|((frames-start)%step==0)))[0]
    fr=frames[inds]; p=pts[inds]
    ph=phases(i,fr)
    ang=pose(i,fr,p,ph)
    fh=np.r_[np.arange(419,fr[0],3),fr]
    h=head_cues(i,fh,np.vstack([np.tile(ang[0],(len(fh)-len(fr),1)),ang]))
    body.cycles.use_deform_motion=True
    ng,ids=mod[0]
    bmod=body.modifiers.new('EGRET_look','NODES');bmod.node_group=ng
    controls=[]
    for j,key in enumerate(ids):
        path=bmod.path_from_id()+'["'+key+'"]'
        if j<3:vals=(fh,h[:,j])
        elif j==3:
            vals=([start-5,start-1,start+6],[1,.43,0])
            if i in ALARM:
                peak,amount,_=ALARM[i]
                vals=([peak-7,peak-4,peak+1,start-4,start-1,start+6],
                      [.71,.82,1.19+amount,1.22,.43,0])
        else:
            # Set the tail late in each power stroke, fan a little into
            # the turn. No separate tail action in the opening leap.
            vals=smooth((fr-start-6)/9)*(.56*np.sin(ang[:,1])**2+.175*np.cos(ph-.72))
        controls.append((path,0,vals))
    curves(body,fr,xyz('location',p)+xyz('rotation_euler',ang)+controls)
    ng,ids=mod[1]
    for side,sym in [(-1,'L'),(1,'R')]:
        nick=(1+i%2) if i in NICKS and side==(1 if i%3 and i!=4 else -1) else 0
        w=part('Wing.'+sym,lib['wing',near,nick],body)
        w.scale.x=side
        w.cycles.use_deform_motion=True
        m=w.modifiers.new('EGRET_arc','NODES')
        m.node_group=ng
        paths=[m.path_from_id()+'["'+key+'"]' for key in ids]
        asym=side*.029*np.sin(i+.16*(fr-start))
        opening=([start-4,start-3,start-2,start-1,start,start+1],[0,.04,.25,.76,.96,1])
        if i in ALARM:
            peak,amount,wind=ALARM[i]
            opening=([peak-5,peak-3,peak,start-4,start-3,start-2,start-1,start,start+1],
                     [0,.022,amount*(1+.26*side*wind),.058,.082,.27,.76,.96,1])
        controls=[(paths[0],0,ph+asym),(paths[1],0,opening)]
        if i in SPREAD:
            peak=base.PASSES[i][2]-(0 if i==4 else 1)
            controls.append((paths[2],0,([peak-3,peak-1,peak+.5,peak+2.2],[0,.74,1,0])))
        # One wing works harder at the entry to a bank. Vary extension a
        # little each stroke. Keep the six waders just clear of the pool.
        age=fr-start
        g=random.Random(SEED+i*41)
        phase=g.uniform(.1,CYCLE)
        bias=g.uniform(-2.5,2.5)
        lift=bias+2.55*np.sin(age*.193+phase)
        lift+=side*(2*np.sin(age*.109+2*phase)+np.gradient(ang[:,1],fr)*14)
        lift+=np.cos(ph-.35)*(1.7*np.sin(age*.132+phase)-1.)
        lift*=smooth((age-9)/10)
        if i==3:
            # Short loaded stroke, near arm clears the eye in profile.
            lift-=16.3*np.exp(-((fr-584)/1.57)**2)
        elif i==4:
            # Check the roll with the outside arm before the feet swing
            # through. The upwind hand is still bowed on the next stroke.
            lift+=(26.1 if side>0 else 1.7)*np.exp(-((fr-591.77)/1.49)**2)
            # A differential angle of attack checks the roll. Start
            # feathering the outer hand just before the bottom reversal.
            warp=(.229 if side>0 else -.056)*np.exp(-((fr-589.8)/1.32)**2)
            controls.append((paths[3],0,warp))
        elif i==7:
            lift+=side*6.3*np.exp(-((fr-597.9)/2.85)**2)
        elif i==8:
            lift-=side*9.5*np.exp(-((fr-596.9)/1.94)**2)
            lift-=6.3*np.exp(-((fr-600.3)/1.8)**2)
        elif i==9:
            # Open above the pilot, deliver a full stroke then peel away.
            lift+=5.4*np.exp(-((fr-617)/1.71)**2)
            lift-=18.5*np.exp(-((fr-620.83)/1.45)**2)
            lift+=(14.6 if side<0 else 21.3)*np.exp(-((fr-618.66)/1.34)**2)
        elif i==0:
            lift+=(5.-side*11.5)*np.exp(-((fr-575)/2.4)**2)
        if i<len(TOUCHES):
            lift+=np.interp(age,[0,2,3.5,4.65,5.2,6.8,8,10],[0,6,15,20,18,4,0,0])
        controls.append(('rotation_euler',1,np.deg2rad(-side*lift)))
        curves(w,fr,controls)
        a,b,c=lib['leg',near,i in MUD]
        top=part('Thigh.'+sym,a,body)
        shin=part('Shin.'+sym,b,top)
        toes=part('Foot.'+sym,c,shin)
        shin.location.z=-UPPER;toes.location.z=-LOWER
        idx=np.where((fr<=start+21)|((fr-start)%(1 if i<10 else 4)==0))[0]
        ff=fr[idx]
        hip,angles=legs(i,side,ff,ang[idx],p[idx])
        top.location=hip
        toes.rotation_mode='ZYX'
        for o,a in zip([top,shin,toes],angles.T):
            c=[('rotation_euler',0,a)]
            if o==toes:
                close=smooth((ff-start-9)/12)
                az=-side*np.deg2rad(17-close*(10.5+3.5*np.sin(.134*ff+i+side)))
                c.append(('rotation_euler',2,az))
                if i==3:
                    roll=-rad(19.-3.5*side)*smooth((ff-577)/6)*smooth((592-ff)/6)
                    c.append(('rotation_euler',1,roll))
                if near:
                    group,key=mod[2]
                    relax=o.modifiers.new('EGRET_fold','NODES')
                    relax.node_group=group
                    o.cycles.use_deform_motion=True
                    # Don't curl until the last thrust, including the pause
                    # for those birds that take a final step on the water.
                    lag=ff-start-(6 if i<len(TOUCHES) else 0)
                    grip=smooth((lag-1.)/9)*(.61+.17*np.sin(lag*.18+i+side)+
                                    .09*np.cos(lag*.317+i-side))
                    c.append((relax.path_from_id()+'["'+key+'"]',0,grip))
            curves(o,ff,c)

def spurs(i,f,x,y,mt,coll):
    """A torn lip of water and two sprays leave the toes. Keys loft the
    fast rim and drag it along the surface. RIVER owns the spreading rings."""
    g=random.Random(SEED+784*i+3)
    s=Skin()
    offsets=[]
    for side in (-1,1):
        previous=None
        phase=g.uniform(0,CYCLE)
        for j in range(31):
            a=-2.3+4.6*j/30
            d=(cos(a),sin(a))
            # The foot draws a longer sheet in its direction of travel.
            b=(d[0]*g.uniform(.97,1.07),d[1]*.61)
            amp=1+.38*cos(6*a+phase)+g.uniform(-.22,.17)
            amp*=sqrt(max(.04,cos(1.52*a/2.3)))
            row=[]
            for k,u in enumerate((0,.28,.74,.91,1.,.99,.89,.71,.26,0)):
                r=8+u*u*28+3.3*sin(pi*u)+(3 if k>4 else 0)
                px=(b[0]*r+6*u);py=(side*(18+5*u)+b[1]*r)
                pz=(-20+58*u*amp)
                row.append(s.point((px,py,pz)))
                offsets.append((px,py,pz,u))
            if previous:s.bridge(previous,row,'foam',True)
            else:s.poly(row[::-1],'water')
            previous=row
        s.poly(row,'water')
    data=s.mesh('Splash',mt)
    o=bpy.data.objects.new('EGRET_Kick%02d'%i,data)
    coll.objects.link(o)
    o.cycles.use_deform_motion=True
    # Mesh X aligned with the horizontal velocity at contact.
    a=base.egret_pos(i,f-.5)
    o.rotation_euler.z=atan2(y-a[1],x-a[0])
    o.shape_key_add(name='EGRET_Rising')
    k=o.shape_key_add(name='EGRET_Break')
    for p,(px,py,pz,u) in zip(k.data,offsets):
        # Dispersing droplets pull the rim outward as the sheet falls.
        p.co=(.001*(1.69*px+u*55),.001*(py*1.42),.001*(pz*1.25+4*u))
    for dt,val in [(-.2,0),(1,.17),(2.5,.68),(4.6,1)]:
        k.value=val
        k.keyframe_insert(data_path='value',frame=f+dt)
    data.shape_keys.name='EGRET_Rim%02d'%i
    data.shape_keys.animation_data.action.name='EGRET_Break%02d'%i
    t=np.array([-.7,-.15,.36,1.17,2.2,3.8,5.8,7.5])
    travel=np.array([0,.002,.013,.028,.05,.061,.074,.081])
    height=np.array([-.105,-.060,-.022,-.003,-.01,-.04,-.084,-.105])
    coords=np.column_stack([x+travel*cos(o.rotation_euler.z),y+travel*sin(o.rotation_euler.z),
                            base.WATER_Z+height])
    curves(o,t+f,xyz('location',coords))

def sprays(mt,coll):
    g=random.Random(SEED+59)
    s=Skin();s.ball((0,0,0),(2.7,2.7,3.4),'water',7,4)
    mesh=s.mesh('Drops',mt)
    for j,(f,x,y) in enumerate(TOUCHES):
        spurs(j,f,x,y,mt,coll)
        for n in range(SPRAY_COUNT):
            d=bpy.data.objects.new('EGRET_Spray%02d.%02d'%(j,n),mesh)
            coll.objects.link(d);d.scale*=g.uniform(.54,1.34)
            vz=g.uniform(.46,1.66)
            t=np.linspace(-.018,2*vz/9.81+.027,8)
            vx=g.uniform(-1.92,.29);vy=g.uniform(-.55,1.22)
            coords=np.column_stack([x+t*vx,y+t*vy+.018*(-1 if n%2 else 1),
                                    base.WATER_Z+t*(vz-4.905*t)])
            d.rotation_euler.z=atan2(vy,vx)
            curves(d,f+t*FPS+g.uniform(-.15,.6),xyz('location',coords)+[
                   ('rotation_euler',1,np.arctan2(hypot(vx,vy),vz-9.81*t))])

def build():
    coll=bpy.data.collections.new('EGRET')
    bpy.context.scene.collection.children.link(coll)
    mt=materials()
    lib={}
    for near in (False,True):
        for special in (False,True):
            for key,fn in [('body',body),('leg',leg),('wing',wing)]:
                if key=='wing' and special and not near:continue
                lib[key,near,special]=fn(mt,near,special)
    lib['wing',True,2]=wing(mt,True,2)
    mod=neck_group(),deform_group(),toe_group()
    frames=np.arange(500,END+1)
    pts=flights(frames)
    for i in range(N):
        perform(i,frames,pts[i],lib,mod,coll)
    sprays(mt,coll)
    meshes={ob.data for ob in coll.objects}
    print('EGRET',N,'birds;',len(meshes),'linked meshes;',sum(len(m.polygons) for m in meshes),'unique faces')
