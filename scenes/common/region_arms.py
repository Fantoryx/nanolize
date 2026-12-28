"""09 | hard court retrofit. All drawing dimensions below in millimetres.
The chest and the upper arm, forearm, wrist and hand mounts drive gross
motion. Each Kit batches a link in mount space. Local Z of HAND_R is the
handle axis. The socket turns freely under the little finger.

Extension points for the next pass
    surface / paints     common paint and edge attributes
    pauldron / rook      S4 stencil, eye and lift handle
    forearm / cuff       S5 service bay and the hand tally
    yoke / fist          S6 grip and pivot clearances
    shared_poses         common seconds for local motion in both takes
"""
import bpy, math, random
from math import sin, cos, pi, atan2, radians as rad, sqrt
from mathutils import Vector as V, Quaternion as Q, Matrix
import base as B

SEED=92017
SIDES=(('R',-1),('L',1))
N_FINGERS=4
N_CLAW_DIGITS=4 # includes the opposing jaw
N_ELBOW_FOLDS=11
HAND_AZIMUTH=-78.
N_HOSES=2   # per side
N_VENTS=5
N_SHACKLES=len(SIDES)
EYE_STEPS=40
WEAR_SEED=51729
SHAKE_HZ=2.
PAD_SEGMENTS=36
TRIGGER_LEAD=.025
REPLAY_RATE=800. # samples per story second where the two takes overlap
SHACKLE_PIN=(58,-119,-76)
HANDLE_PIN=(24,137,-27)
DT=1./144.       # physical integration step in story seconds
STROKE_PRESSURE={'drive':.78,'push':.58,'smash':1.}
SQUEEZES=tuple((f,STROKE_PRESSURE[name]) for f,actor,name,_ in B.STROKES
               if actor==B.RED)+((703,.42),) # soft racket salute
MM=1000.
U=B.UPPER[B.RED]*MM
F=B.FORE[B.RED]*MM
PALM=B.PALM[B.RED]*MM
GR=B.GRIP_R*MM
WRAP_BEGIN=6.695-B.BUTT*MM     # after the flared butt cap
X,Y,Z=B.X,B.Y,B.Z
O=V((0,0,0)); I=Q((1,0,0,0))
def rx(d):return Q(X,rad(d))
def ry(d):return Q(Y,rad(d))
def rz(d):return Q(Z,rad(d))
def frame(a,b):
    return Matrix((a,b,a.cross(b))).transposed().to_quaternion()
YZ=frame(Y,Z)
XZ=frame(X,Z)
def polar(r,d,z=0):
    return V((r*cos(rad(d)),r*sin(rad(d)),z))
def bind(name,parent,mesh=None,p=O,q=I):
    obj=bpy.data.objects.new('ARMS_'+name,mesh)
    C.objects.link(obj)
    if isinstance(parent,str):B.attach(obj,B.RED,parent)
    else:obj.parent=parent
    obj.location=V(p)/MM
    obj.rotation_mode='QUATERNION'
    obj.rotation_quaternion=q
    if mesh is None:obj.empty_display_size=.020
    return obj

def edge(poly,d):
    """Signed inward offset of a CCW contour."""
    if not d:return poly
    out=[]
    for i,p in enumerate(poly):
        u=(p-poly[i-1]).normalized()
        v=(poly[(i+1)%len(poly)]-p).normalized()
        a=u+v
        out.append(p+V((-a.y,a.x))*d/max(.12,1+u.dot(v)))
    return out

class Kit:
    def __init__(self,name,parent,p=O,q=I):
        self.n=name; self.parent=parent;self.p=p;self.q=q
        self.v=[];self.faces=[];self.tags=[];self.smooth=[];self.w=[]
    def point(self,v,w=0):
        self.v.append(tuple(V(v)*.001));self.w.append(w)
    def face(self,f,m,sm=False):
        self.faces.append(f);self.tags.append(m);self.smooth.append(sm)
    def join(self,a,b,n,m,sm=True,closed=True):
        for i in range(n if closed else n-1):
            j=(i+1)%n
            self.face((a+i,a+j,b+j,b+i),m,sm)
    def done(self):
        me=bpy.data.meshes.new('ARMS_'+self.n)
        me.from_pydata(self.v,[],self.faces)
        mats=list(dict.fromkeys(self.tags))
        for m in mats:me.materials.append(M[m])
        me.polygons.foreach_set('material_index',[mats.index(m) for m in self.tags])
        me.polygons.foreach_set('use_smooth',self.smooth)
        a=me.attributes.new('ARMS_edge','FLOAT','POINT')
        a.data.foreach_set('value',self.w)
        me.set_sharp_from_angle(angle=rad(51))
        me.update()
        return bind(self.n,self.parent,me,self.p,self.q)
    def plate(self,m,p,path,h,b=0,q=I,run=0):
        """Rolled edge on a plate cut in local xy, about centre of thickness."""
        poly=list(map(V,path))
        if sum(pt.x*poly[(i+1)%len(poly)].y-pt.y*poly[(i+1)%len(poly)].x for i,pt in enumerate(poly))<0:poly.reverse()
        n=len(poly); p=V(p); h*=.5;b=min(b,h*.96)
        prof=[(0,-h,1),(0,h,1)]
        if b:
            prof=[(b,-h,.58),(.23*b,-h+.23*b,1),(0,-h+b,.68),
                  (0,h-b,.75),(.23*b,h-.23*b,1),(b,h,.65)]
        if run:prof=[(b+run,-h,0)]+prof+[(b+run,h,0)]
        off=len(self.v)
        for j,(inset,z,w) in enumerate(prof):
            for x,y in edge(poly,inset):self.point(p+q@V((x,y,z)),w)
            if j:self.join(off+(j-1)*n,off+j*n,n,m,False)
        self.face(tuple(reversed(range(off,off+n))),m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)
    def box(self,m,p,dim,b=0,c=0,q=I,run=0):
        x,y,z=dim;x*=.5;y*=.5
        path=[(-x,-y),(x,-y),(x,y),(-x,y)]
        if c:
            c=min(c,x*.96,y*.96)
            path=[(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
        self.plate(m,p,path,z,b,q,run)
    def lathe(self,m,p,profile,q=I,n=32,ring=False,angles=None,sm=True):
        """Follow a (radius,z,optional edge factor) section up the outside.
        Rings can turn under the lip and continue back through a bore."""
        p=V(p); off=len(self.v);a0,span=(0,360) if angles is None else angles
        table=[q@polar(1,a0+span*i/(n if angles is None else n-1)) for i in range(n)]
        axis=q@Z
        for j,row in enumerate(profile):
            r,z=row[:2]; w=row[2] if len(row)>2 else 0
            at=p+axis*z
            for t in table:self.point(at+t*r,w)
            if j:self.join(off+(j-1)*n,off+j*n,n,m,sm,angles is None)
        last=len(self.v)-n
        if ring:self.join(last,off,n,m,sm,angles is None)
        else:
            self.face(tuple(reversed(range(off,off+n))),m)
            self.face(tuple(range(last,last+n)),m)
        if angles is not None:
            self.face(tuple(range(off,last+1,n)),m)
            self.face(tuple(reversed(range(off+n-1,last+n,n))),m)
    def cyl(self,m,p,r,h,b=0,q=I,n=32):
        t=.5*h; b=min(.92*t,b,r*.7)
        prof=[(r,-t),(r,t)]
        if b:prof=[(r-b,-t,.4),(r,b-t,1),(r,t-b,1),(r-b,t,.4)]
        self.lathe(m,p,prof,q,n,sm=n>9)
    def ring(self,m,p,r,i,h,b=.4,q=I,n=32,angles=None):
        t=.5*h; b=min(.9*t,b,(r-i)*.45)
        sec=[(r,-t),(r,t),(i,t),(i,-t)]
        if b:sec=[(r-b,-t,.2),(r,b-t,1),(r,t-b,1),(r-b,t,.4),(i,t),(i,-t)]
        self.lathe(m,p,sec,q,n,True,angles,n>8)
    def orb(self,m,p,r,n=32,k=15,q=I):
        self.lathe(m,p,[(r*cos(a),r*sin(a)) for a in [pi*(i/k-.5)*.997 for i in range(k+1)]],q,n)
    def rod(self,m,a,b,r,w=.45,n=16):
        a,b=V(a),V(b)
        self.cyl(m,(a+b)*.5,r,(b-a).length,w,Z.rotation_difference((b-a).normalized()),n)
    def hose(self,m,path,r,n=12,w=0):
        path=list(map(V,path)); right=None
        for i,p in enumerate(path):
            d=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            if right is None:right=d.orthogonal().normalized()
            up=d.cross(right).normalized();right=up.cross(d)
            off=len(self.v)
            for j in range(n):
                a=j*(2*pi/n)
                self.point(p+(right*cos(a)+up*sin(a))*(r[i] if type(r)==list else r),w)
            if i:self.join(off-n,off,n,m)
            else:self.face(tuple(reversed(range(off,off+n))),m)
        self.face(tuple(range(off,off+n)),m)

def rgb(h):return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
def surface(mat,b,h,r,metal,name):
    # All maps in local metric coordinates. Random per island displaces and
    # ages different pressings, the stamped edges bias flaking into the bends.
    nt=mat.node_tree
    b.location=(400,100)
    nt.nodes.get('Material Output').location=(725,100)
    xy={}
    def node(id,rank):
        a=nt.nodes.new('ShaderNode'+id)
        y=xy.get(rank,1200)
        a.location=(340-220*rank,y)
        xy[rank]=y-(450 if id in ('TexImage','TexNoise') else 230)
        return a
    def put(input,x):
        if isinstance(x,bpy.types.NodeSocket):nt.links.new(x,input)
        else:input.default_value=x
    def op(typ,x,y,z=None,rank=2,clamp=False):
        a=node('Math',rank);a.operation=typ;a.use_clamp=clamp
        put(a.inputs[0],x);put(a.inputs[1],y)
        if z is not None:put(a.inputs[2],z)
        return a.outputs[0]
    def ma(x,y,z,rank=2,clamp=False):return op('MULTIPLY_ADD',x,y,z,rank,clamp)
    def mul(x,y,rank=2):return op('MULTIPLY',x,y,rank=rank)
    def add(x,y,rank=2):return op('ADD',x,y,rank=rank)
    def mix(w,x,y,rank=1):
        a=node('MixRGB',rank)
        for index,v in enumerate((w,x,y)):put(a.inputs[index],v)
        return a.outputs[0]
    def vm(typ,x,y,rank):
        a=node('VectorMath',rank);a.operation=typ
        put(a.inputs[0],x);put(a.inputs[1],y)
        return a.outputs[0]
    def noise(sz,det,rank=9,grain=.63):
        a=node('TexNoise',rank)
        put(a.inputs[0],uv)
        a.inputs['Scale'].default_value=sz
        a.inputs['Detail'].default_value=det
        a.inputs['Roughness'].default_value=grain
        return a.outputs[0]
    def plate(img,scale):
        a=node('TexImage',9)
        a.image=img
        a.projection='BOX';a.projection_blend=.13
        put(a.inputs[0],vm('MULTIPLY',uv,(1/scale,)*3,10))
        return a.outputs[0]
    p=node('TexCoord',13).outputs['Object']
    seed=node('ObjectInfo',13).outputs['Random']
    island=node('NewGeometry',13).outputs['Random Per Island']
    uv=vm('ADD',p,vm('MULTIPLY',add(seed,island,12),(.185,.274,.419),11),10)
    a=node('Attribute',10);a.attribute_name='ARMS_edge';edge_fac=a.outputs['Fac']
    blotch=noise(18,4); grit=noise(217,3); grain=noise(1450,2)
    variation=ma(blotch,.65,ma(grit,.41,ma(island,.18,.263,7),6),5)
    col=vm('MULTIPLY',rgb(h)[:3],variation,4)
    scuff=plate(fine,.336)
    roughness=ma(blotch,.58,ma(grit,.33,r-.455,5),4)
    roughness=ma(scuff,-.33,roughness,3)
    height=ma(grit,.29,ma(grain,.44,mul(blotch,.78,6),5),4)
    height=ma(scuff,-.89,height,3)
    paint=name in ('red','ox','ivory','transfer','lid','putty')
    exposed=name in ('steel','chrome','gun','iron','brass')
    if paint or exposed:
        damage=plate(coarse,.413) if coarse else ma(grit,4.4,-2.5,8,True)
        # Loss of paint is rare on the planes. Edges and scraped corners
        # interrupt the gloss, followed by a thin border of old primer.
        sc=ma(grain,.43,ma(grit,1.22,ma(blotch,.84,-1.22,8),7),6)
        sc=ma(damage,.52 if paint else .28,sc,5)
        sc=ma(scuff,.43,sc,5)
        sc=ma(edge_fac,.43 if paint else .36,sc,4)
        key=.565 if paint else .61
        primer=ma(sc,16,-16*key,3,True)
        chip=ma(sc,19,-19*(key+.095),3,True)
        oxid=ma(grit,3.6,-1.37,5,True)
        if paint:
            if name=='red':
                col=mix(.094,col,rgb('846352'),4)
            old=rgb('7C431F' if name!='ivory' else '775F44')
            col=mix(primer,col,old,3)
            bare=mix(oxid,rgb('403732'),rgb('9F9B91'),3)
            col=mix(chip,col,bare,2)
            metal=ma(chip,.73,metal*.76,2)
            roughness=ma(primer,.21,roughness,2)
            roughness=ma(chip,-.25,roughness,1)
            b.inputs['Coat Weight'].default_value=.155 if name=='red' else .078
            b.inputs['Coat Roughness'].default_value=.32
            height=ma(primer,-.64,height,2)
            if name=='transfer':
                # Chalked stencilling. Scatter breaks in the cream down to
                # old enamel, in the same direction as the steel grain.
                erode=ma(grain,.84,ma(grit,1.34,ma(blotch,1.1,-1.71,6),5),4)
                erode=ma(scuff,.66,erode,3)
                col=mix(ma(erode,18,-3.85,2,True),col,rgb('732825'),2)
                height=ma(erode,-.44,height,2)
        else:
            col=mix(primer,col,rgb('987657' if name in ('chrome','steel','brass') else 'A59F91'),2)
            roughness=ma(edge_fac,-.067,roughness,2)
            height=ma(primer,-.24,height,2)
    elif name in ('turn','mill','blued'):
        # Cold-turned working lands. Infrequent galling interrupts
        # a polished rim. Skip image fetches on the narrow highlights.
        roughness=ma(grit,.17,ma(blotch,.24,r-.203,4),3)
        roughness=ma(edge_fac,-.038,roughness,2)
        damage=ma(grit,1.44,ma(blotch,.81,-1.44,6),5)
        worn=ma(damage,12.,0.,4,True)
        col=mix(worn,col,rgb('645544'),2)
        roughness=ma(worn,.22,roughness,1)
        height=ma(grit,.21,mul(worn,.42))
    elif name=='oil':
        roughness=ma(grit,.46,.061,2)
    if name in ('soot','stain'):
        cloud=ma(blotch,1.2,ma(grit,.99,ma(grain,.94,-1.56,7),6),5)
        alpha=ma(edge_fac,ma(cloud,2.65,1.18,3),0.,2,True)
        put(b.inputs['Alpha'],alpha)
        col=mix(ma(cloud,1.9,.38,3,True),rgb('915438'),rgb('201B17' if name=='soot' else '130F0C'))
        height=ma(grain,.33,height)
    if name=='spall':
        # A rubbed-through patch. Point weight sets its footprint. The pitted
        # rim stays oxidised, the raised middle is scoured bright by use.
        rust=ma(grit,1.52,ma(grain,1.27,ma(blotch,.61,-1.97,6),5),4)
        cut=ma(edge_fac,1.21,rust,3)
        put(b.inputs['Alpha'],ma(cut,6.1,-1.93,2,True))
        steel=ma(cut,4.85,-3.27,2,True)
        col=mix(steel,rgb('522D20'),mix(ma(grit,3.6,-1.31,3,True),rgb('35302E'),rgb('A6A49F'),2))
        roughness=ma(steel,-.23,.58,1)
        metal=ma(steel,.61,.24,2)
        height=ma(steel,.38,ma(grain,.72,height,3),2)
    put(b.inputs['Base Color'],col)
    put(b.inputs['Roughness'],roughness)
    put(b.inputs['Metallic'],metal)
    bump=node('Bump',1)
    bump.inputs['Distance'].default_value=.00024 if paint else .000128
    bump.inputs['Strength'].default_value=.53 if paint else (.42 if exposed else .64)
    put(bump.inputs['Height'],height)
    put(b.inputs['Normal'],bump.outputs[0])

def layers():
    global coarse, fine
    import assets, supplied
    def picture(name,channel):
        im=assets.image(assets.path(name,channel),'Non-Color')
        if im.users==0:im.name='ARMS_'+name+'_'+channel
        return im
    def edge_oxide():return None
    fine=picture('acg_scratches005','color')
    coarse=supplied.take('ARMS',lambda name:picture(name,'opacity'),edge_oxide)

def paints():
    layers()
    red,wine,bone,dark,_=B.PALETTE[B.RED]
    for name,h,r,metal in (
        ('red',red,.414,.225),('ox',wine,.46,.31),('ivory',bone,.42,.2),('transfer','DCC8A6',.513,.11),
        ('turn','B0B9BE',.194,.94),('mill','879099',.285,.89),('blued','333B40',.259,.89),
        ('iron','484441',.47,.77),('oil','211C17',.275,.25),('grip','252323',.56,.09),
        ('gun',dark,.39,.74),('black','17181A',.63,.05),('chrome','B4B2A9',.26,.93),
        ('steel','878580',.37,.82),('brass','AC824F',.37,.77),('lid','447573',.41,.23),
        ('soot','362A22',.51,.26),('stain','49331E',.26,.34),('rust','643624',.65,.23),('putty','9B8B6D',.59,.13),
        ('spall','695147',.40,.56)):
        mat=bpy.data.materials.new('ARMS_'+name)
        mat.use_nodes=True; b=mat.node_tree.nodes.get('Principled BSDF')
        mat.diffuse_color=rgb(h)
        b.inputs['Base Color'].default_value=rgb(h)
        b.inputs['Metallic'].default_value=metal
        b.inputs['Roughness'].default_value=r
        surface(mat,b,h,r,metal,name)
        M[name]=mat

def screw(k,p,q=I,r=5,m='steel',*,wash=True,key=None,grade=0):
    """Countersunk socket. An actual hex recess below the head's lip."""
    p=V(p); z=q@Z
    if wash:
        k.cyl('oil',p+.035*r*z,r*1.25,.14*r,.05*r,q,18 if r<5 else 24)
    n=16 if r<5 else 24
    a=q@rz(rng.uniform(0,60) if key is None else key)
    if grade:
        k.cyl('iron',p+.13*r*z,r*1.15,.17*r,.06*r,q,22)
    h=.47 if grade else .42
    # Dark flat bottom and six cut walls just inside a turned, bevelled head.
    k.ring(m,p+.245*r*z,r,.5*r,(h-.06)*r,.078*r,a,6 if grade else n)
    k.ring('gun',p+.218*r*z,.515*r,.438*r,.353*r,.025*r,a,12)
    k.ring('iron',p+.203*r*z,.502*r,.417*r,.35*r,0,a,6)
    k.cyl('black',p+.104*r*z,.438*r,.12*r,0,a,6)
def stop(k,p,q=I,r=2,m='steel'):
    k.cyl('oil',V(p)+(q@Z)*.055*r,r*1.15,.18*r,.035*r,q,12)
    k.cyl(m,V(p)+(q@Z)*.135*r,r,.33*r,.088*r,q,12)
def tube_curve(points,steps=4):
    # Cardinal spline. Clamped ends for bundle ferrules.
    pts=list(map(V,points))
    out=[]
    for i in range(len(pts)-1):
        a,b=pts[i:i+2]
        u=(b-pts[max(i-1,0)])*.5
        v=(pts[min(i+2,len(pts)-1)]-a)*.5
        for j in range(steps):
            t=j/steps
            out.append(a.lerp(b,t*t*(3-2*t))+u*(1-t)**2*t-v*t*t*(1-t))
    return out+[pts[-1]]
def helix(k,p,q,r,h,wire,loops,m='steel',n=12):
    pts=[]
    for i in range(int(n*loops)+1):
        pts.append(V(p)+q@polar(r,360*i/n,h*(i/(loops*n)-.5)))
    k.hose(m,pts,wire,6)

# Impact damage follows lines of force. Markings below are built into the
# metal surface, never image planes. Depth differences in tenths of a mm.
def stain(k,p,q,width,height,density=.76,m='soot',n=28):
    # One flecked dry stain. Vary rim, density and breakup, not the light.
    p=V(p);off=len(k.v)
    k.point(p,density)
    d=1
    for j in range(n):
        a=2*pi*j/n
        d=.5*d+.5*rng.uniform(.66,1.34)
        k.point(p+q@V((width*.5*cos(a)*d,height*.5*sin(a)*d,0)),0)
    for j in range(n):
        k.face((off,off+j+1,off+(j+1)%n+1),m)

def trail(k,m,p,q,length,width,angle=0.,rough=.38,steps=11,taper=.28,depth=0):
    """Ribbon with an irregular edge, in the local XY plane of a panel."""
    p=V(p);q=q@rz(angle)
    off=len(k.v);jitter=0.
    for i in range(steps+1):
        u=i/steps
        b=sin(pi*u)**taper
        jitter=.72*jitter+rng.uniform(-rough,rough)*.32
        for s in (-1,1):
            y=.5*s*max(.08,b)*(1+rng.uniform(-rough,rough))+jitter
            k.point(p+q@V(((u-.5)*length,y*width,depth)),.15)
        if i:
            j=off+2*i;k.face((j-2,j,j+1,j-1),m)
def scrape(k,p,q,length,width,angle,heavy=False):
    # A knock breaking through the primer and the stretched scratches after.
    p=V(p);q=q@rz(angle)
    trail(k,'rust' if heavy else 'ox',p,q,length,width,rough=.78,steps=25)
    trail(k,'oil' if heavy else 'iron',p,q,length*.83,width*.77,rough=.8,steps=26,depth=.053)
    trail(k,'iron' if heavy else 'steel',p,q,length*.84,width*.45,rough=.75,steps=30,depth=.089)
    for i in range(11 if heavy else 5):
        m=rng.choice(('steel','oil','steel','rust','iron','chrome'))
        at=p+q@V((rng.uniform(-.4,.4)*length,rng.uniform(-.93,.93)*width,.106+i*.011))
        trail(k,m,at,q,length*rng.uniform(.06,.53),rng.uniform(.17,.92),rng.uniform(-7,7),rough=.74,steps=7)
    for i in range(35 if heavy else 6):
        at=p+q@V((rng.uniform(-.54,.54)*length,rng.gauss(0,.47)*width,.18+i*.0027))
        s=rng.uniform(.23,2.65) if heavy else rng.uniform(.19,1.55)
        trail(k,rng.choice(('iron','oil','rust','putty')),at,q,s*1.44,s,rng.uniform(-23,23),rough=.81,steps=4)
def torn_patch(k,m,p,q,outline,step=1.3,jitter=.48):
    # Solid, shallow relief. Frayed perimeter and a few lost flecks.
    corners=list(map(V,outline))
    verts=[]
    for i,x in enumerate(corners):
        y=corners[(i+1)%len(corners)]
        count=1+int((y-x).length/step)
        d=(x-y).normalized();n=V((d.y,-d.x))
        for j in range(count):
            pt=x.lerp(y,j/count)
            if j:pt+=n*rng.uniform(-1,1)*jitter
            verts.append(pt)
    k.plate(m,p,verts,.18,0,q)

def rubbed(k,p,q,length,width,angle):
    """Irregular contact strip and parallel feathering at the exit end."""
    state=rng.getstate()
    q=q@rz(angle)
    n=42
    off=len(k.v)
    for i in range(n+1):
        u=i/n
        w=width*(.56+.37*sin(pi*u))*(1-.40*u)
        v=width*.048*cos(u*7.)
        for y,d in [(-1,0),(-.45,.59),(0,1.),(.43,.72),(1.,0)]:
            point=V(((u-.5)*length,y*w+v,.02))
            k.point(p+q@point,d*sin(pi*u)**.4*rng.uniform(.8,1.16))
        if i:
            j=off+i*5
            for a in range(j,j+4):k.face((a-5,a,a+1,a-4),'spall')
    for i in range(16):
        x=rng.uniform(-.42,.36)*length
        y=rng.gauss(0,.24)*width
        m=rng.choice(['chrome','steel','gun','iron','rust'])
        trail(k,m,p+q@V((x,y,.05+.006*i)),q,length*rng.uniform(.04,.27),rng.uniform(.22,.92),
              rng.uniform(-4,4),.79,13)
    rng.setstate(state)

def rook(k,s):
    # Worn turret transfer. The missing crenellation is different on each side.
    p=V((109.10,48*s,-35))
    q=YZ@rz((1.4 if s==1 else -3.1))
    def flip(shape):
        return [(x*s,y)for x,y in shape]
    top=[(-30,33),(-23,45),(-15,45),(-15,34),(-8,34),(-8,45),(7,45),(7,34),(16,34),(16,45),(27,45),(26,22),
         (17,16),(18,10),(-20,10),(-20,15),(-29,23)]
    if s>0:top=[(-30,45)]+top[2:9]+[(16,40),(21,42),(26,32)]+top[11:]
    torn_patch(k,'transfer',p,q,flip(top))
    torn_patch(k,'transfer',p,q,flip([(-19,7),(18,7),(16,-12),(21,-23),(23,-31),(-25,-31),(-23,-23),(-17,-12)]))
    torn_patch(k,'transfer',p,q,flip([(-30,-35),(28,-35),(27,-44),(-23,-44),(-24,-41),(-31,-41)]))
    # Grunge sits over and through the cream, revealing the same enamel.
    for i in range(33):
        at=p+q@V((rng.gauss(0,10),rng.uniform(-37,37),.14+.005*i))
        trail(k,'ox' if i%3==0 else 'red',at,q,rng.uniform(1.2,7.3),rng.uniform(.38,2.7),rng.uniform(-32,32),.89,5)
    stain(k,p+q@V((6,11,.34)),q@rz(53 if s<0 else -7),91,55,.98)
    rubbed(k,p+q@V((3,5 if s<0 else 14,.39)),q,56 if s<0 else 46,10.8 if s<0 else 9.2,48 if s<0 else -7)
    for i in range(6):
        at=p+q@V((rng.uniform(-20,15),rng.uniform(-25,27),.75+.017*i))
        trail(k,rng.choice(('putty','ox','iron')),at,q,rng.uniform(10,43),rng.uniform(.26,.86),(49 if s<0 else -8)+i-3,.8)

def lift_eye(k,s):
    """Bent lifting lug with an open bore, welded to the same cover that
    carries the sprung grab. Its upper rim is worn through to nickel."""
    q=frame(Z,s*Y)@ry(s*7)
    p=V((-6,s*139,-57 if s<0 else -50))
    # The bottom of the ring flattens into the weld. Build re-entrant
    # edge loops, retaining a worn bevel on both sides of the through hole.
    n=EYE_STEPS
    off=len(k.v)
    for i,(r,z,w) in enumerate([(2,-5,.1),(.6,-4.5,.89),(0,-3,.75),(0,3,.84),
            (.42,4.35,1),(2,5,.22),(-12,5,.21),(-10.7,4,1),(-10.45,3,.9),
            (-10.45,-3,.98),(-10.8,-4.2,.85),(-12,-5,.24)]):
        for j in range(n):
            a=2*pi*j/n
            if r>=0:
                x=(23.8-r)*cos(a);y=(18.4-r)*sin(a)
                if y<0.:
                    m=min((17-r)/max(.001,-y),(27.3-r)/max(.001,abs(x)))
                    x*=m;y*=m
            else:x=-r*cos(a);y=-r*sin(a)
            k.point(p+q@V((x,y,z)),w)
        if i:
            a=off+n*(i-1)
            for j in range(n):
                j1=(j+1)%n
                m='ox' if i in (1,11) else 'red'
                if 7<=i<=11:
                    m='iron' if j>n*.5 or j<2 else 'steel'
                    if 5<=j<11 and i in (7,8):m='chrome'
                k.face((a+j,a+j1,a+n+j1,a+n+j),m,True)
    k.join(off+11*n,off,n,'red',False)
    at=p+q@V((0,-15.7,0))
    k.box('ox',at,(58,5.6,15),1.3,2,q)
    for sign in (-1,1):
        # Hand weld with short scallops, dulled by older paint.
        knots=[at+q@V((j,1.1+.23*sin(2.2*j),sign*(6+.3*cos(1.7*j)))) for j in range(-25,26)]
        k.hose('iron' if sign==s else 'ox',knots,[1.69+.28*sin(i*2) for i in range(len(knots))],8,.46)

def shoulder_wear(k,s):
    # Three clusters of related damage near hard points. Keep the middle
    # of the panel quiet. A dedicated stream isolates changes to the patina.
    state=rng.getstate();rng.seed(WEAR_SEED+s)
    q=rx(-90*s)
    def at(x,z,h=.18):
        return V((x,s*(122+h),z))
    for x,z in [(24,-92),(24,38)]:
        stain(k,at(x-6,z,.08),q@rz(14),65,46,.88)
        for i in range(7):
            y=rng.uniform(8,23)*rng.choice((-1,1))
            trail(k,rng.choice(['ox','iron','rust']),at(x+y,z+3,.19+.015*i),q,
                  rng.uniform(3,16),rng.uniform(.39,1.17),rng.uniform(-5,35),.79)
    for x,z,angle,length,w in [(-56,83,4*s,42,3.1),(-26,80,-13*s,21,2.5),(41,82,3*s,37,1.21)]:
        scrape(k,at(x,z),q,length,w,angle,s<0 and x<0)
        for i in range(6):
            trail(k,rng.choice(['ox','steel','rust']),at(x+rng.uniform(-12,12),z+rng.uniform(-3,3),.57+.02*i),q,
                rng.uniform(3,19),rng.uniform(.39,.72),angle+rng.uniform(-3,3),.79)
    # Running marks below the forward upper mounting screw, caught by
    # the small flange at the plate edge.
    p=V((109.085,s*85,21))
    stain(k,p,YZ@rz(-11*s),24,60,.84,'stain')
    for i in range(14):
        trail(k,rng.choice(['ox','ox','iron','rust','rust']),p+V((.04+.012*i,rng.uniform(-4.,5.),rng.uniform(-8,19))),
            YZ,rng.uniform(2,31),rng.uniform(.27,1.32),94*s+rng.uniform(-4,5),.85)
    stain(k,(109.06,s*32,-90),YZ@rz(47*s),60,29,.83)
    for i in range(11):
        trail(k,rng.choice(['steel','ox','iron']),V((109.10+.024*i,s*rng.uniform(23,36),rng.uniform(-98,-84))),
            YZ,rng.uniform(5,36),rng.uniform(.28,1.61),s*rng.uniform(43,50),.88)
    rng.setstate(state)

def axle(side,s):
    sh=V(B.SHOULDER[B.RED])*MM;sh.y*=s
    mount=bind('Bridge_'+side,'CHEST',None,sh)
    k=Kit('Axle_'+side,mount)
    q=rx(-90*s)
    k.lathe('gun',O,[(79,-145),(82,-143,.8),(82,-137,.32),(78,-134,1),(78,-130),
              (72,-125,.83),(68,-124),(65,-111),(57,-109),(51,-102)],q,52)
    k.ring('steel',(0,-125*s,0),72,59,3,.6,q,46)
    k.ring('oil',(0,-128*s,0),76,68,2,.2,q,46)
    # Convex dome and matching concave ball seat. The taper is ground
    # back to let RED draw the arm across his chest after the first drive.
    seat=[(sqrt(81.45**2-z*z),z) for z in (-71,-73,-75,-77,-79,-80,-81,-81.3)]
    k.lathe('iron',O,[(57,-119),(59,-114,.55),(62,-111),(62,-108),(53,-102,1),
            (50,-100),(49,-85,.85),(44,-82),(44,-74),(42,-71)]+seat+
            [(5,-92),(12,-119)],q,52,True)
    for t,r in ((-108,62),(-87,50)):
        k.ring('oil',(0,t*s,0),r+.2,r-5,2.7,.25,q,48)
        k.ring('steel',(0,(t+2.2)*s,0),r,r-5,1.88,.3,q,48)
    k.ring('gun',(0,-80*s,0),48,42,8,.85,q,46)
    k.ring('chrome',(0,-76*s,0),46.5,42,4,.65,q,46)
    k.ring('oil',(0,-72*s,0),45,41.5,4,.5,q,42)
    k.ring('brass',(0,-74*s,0),46,42,1.2,.15,q,38)
    for j in range(5):
        a=j*72+15
        at=q@polar(50,a,-96)
        k.box('gun',at,(9,20,17),2,3,q@rz(a))
        stop(k,at+q@polar(5.1,a),q@rz(a)@ry(90),4.1,'iron')
    # Pair of offset electrical jumpers at the top of the axle.
    for i in (-1,1):
        x=i*14
        path=[(x,-125,66),(x,-118,75),(x,-108,78),(x,-88,78),(x,-81,69),(x,-81,53)]
        k.hose('black' if i==-1 else 'gun',tube_curve([(x,y*s,z) for x,y,z in path]),4.12,10)
        k.cyl('steel',(x,-81*s,51),6.25,13,1,I,8)
        k.cyl('brass',(x,-81*s,58),4.7,2,.3,I,14)
    # The clevis projects clear of the barrel. Each pierced eye has a
    # separate running surface on the single long centre pin.
    ax,ay,az=SHACKLE_PIN;ay*=s
    k.plate('gun',(0,ay,0),[(19,-40),(45,-33),(67,-66),(63,-81),(49,-82),(25,-61)],17,2.64,XZ)
    k.cyl('iron',(ax,ay,az),13,18.2,1,q,24)
    k.cyl('steel',(ax,ay,az),6.67,46,1,q,22)
    for sign in (-1,1):
        k.cyl('chrome',(ax,ay+sign*21,az),9.2,3,.6,q,20)
        k.cyl('gun',(ax,ay+sign*23,az),7.8,3,.6,q,6)
    k.done()
    k=Kit('Shackle_'+side,mount,(ax,ay,az))
    path=[(0,-15,-9),(0,-15,-21),(0,-15,-33)]+[(0,-15*cos(i*pi/18),-33-15*sin(i*pi/18))for i in range(1,19)]+[(0,15,-21),(0,15,-9)]
    k.hose('steel',path,4.4,14)
    if side=='R':
        k.hose('chrome',path[6:17],[4.3,4.48]+[4.58]*7+[4.44,4.31],14)
    for j in [-1,1]:
        k.ring('iron',(0,15*j,0),10.7,7.86,8,.81,rx(90),24)
        k.ring('chrome',(0,15*j,0),8,7.03,8.5,.38,rx(90),20)
        k.cyl('iron',(0,15*j,-11.84),5.01,4.39,.6,I,14)
    swing(k.done(),side,s,False)

def trailing_motion():
    """Sample the whole lead-in on a common time grid, then bake only the
    visible seconds. Thus a ring falling in S5 continues the same arc in S6.
    Pair of physical pendulums + shorter, spring-loaded carry handles."""
    N=max(1,int(B.now(B.N+1)/DT)+4)
    pts={(side,is_handle):[] for side,s in SIDES for is_handle in (True,False)}
    lead=[]
    def fixed(pin,s):return V((pin[0],pin[1]*s,pin[2]))*.001
    for frame in range(-8,N+1):
        t=frame*DT
        p=B.pose(B.RED,t);c,cq=p['CHEST']
        g,q=p['HAND_R']
        d=(q.inverted()@(p['WRIST_R'][0]-g)).normalized()
        orientation=q@Q(Z,atan2(-d.y,-d.x))@Q(Y,math.asin(max(-1,min(d.z,1))))
        lead.append((p['WRIST_R'][0],orientation@Z))
        for side,s in SIDES:
            u,uq=p['UPPER_'+side]
            cap=cq@shell_frame(side,s,cq.inverted()@uq@-Z,t)
            pts[(side,False)].append((u+cq@fixed(SHACKLE_PIN,s),cq))
            pts[(side,True)].append((u+cap@fixed(HANDLE_PIN,s),cap))
    result={}
    for (side,handle),rows in pts.items():
        s=1 if side=='L' else -1
        limit=rad(15.2 if handle else 33)
        omega=2*pi*((4.82+.12*s) if handle else SHAKE_HZ+.063*s)
        friction=14.1 if handle else 6.2
        # Fixing backlash, then a padded stop at the end of travel.
        angle=0.;speed=0.;keys=[]
        for j in range(1,len(rows)-1):
            centre,q=rows[j]
            acceleration=((rows[j-1][0]-centre)+(rows[j+1][0]-centre))*(1/DT**2)
            field=q.inverted()@(V((0,0,-B.G))-acceleration)
            if handle:
                force=-s*field.x/.041
                torque=390.*math.tanh(force/390.)-omega**2*angle
            else:
                force=-field.x*cos(angle)+field.z*sin(angle)
                torque=(omega**2/B.G)*21*math.tanh(force/21)-10.8*angle
            speed+=DT*(torque-speed*friction)
            angle+=DT*speed
            if abs(angle)>limit:
                angle=math.copysign(limit,angle);speed*=-.19
            keys.append(angle)
        result[side,handle]=keys
    result["Pilot"]=line_reaction(lead)
    return result

def swing(o,side,s,handle):
    samples=lag[side,handle]
    rotation=Z if handle else Y
    for f,t in action_times():
        x=max(0.,min(len(samples)-1.0001,t/DT+7))
        i=int(x)
        a=B.mix(samples[i],samples[i+1],x-i)
        o.rotation_quaternion=Q(rotation,a)
        o.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(o)

# A sliding race between shoulder and shield takes out the upper-arm twist.
# The opening stays over the inboard stub. Near abduction the shaft passes
# its pole, so feather in a continuous roll instead of flipping there.
ROLL_R=((1,0),(84,-5),(120,-65),(149,-52),(168,0),(190,-87),(216,-55),
    (246,-12),(265,2),(284,1),(301,5),(350,-33),(377,-25),(392,-9),(401,29),
    (411,104),(421,170),(425,186),(430,109),(496,48),(512,-11),(532,-49),
    (555,8),(577,0),(591,-72),(605,-135),(635,-122),(666,-53),(687,-54),(720,-119))
ROLL_L=((1,-12),(145,-11),(166,21),(187,-90),(207,24),(222,28),(231,-76),
    (251,-28),(289,-20),(309,-6),(325,102),(351,138),(380,126),(395,94),
    (407,39),(421,-41),(493,-91),(536,-80),(560,-7),(580,-15),(608,-86),
    (653,-74),(678,-34),(708,-57),(720,-57))
def shell_frame(side,s,d,t):
    turn=(Y*s).rotation_difference(d)@rx(s*90)
    phi=rad(B.curve(t,*(ROLL_R if side=='R' else ROLL_L)))
    k=atan2(d.x*s,-d.z)
    diff=atan2(sin(phi-k),cos(phi-k))
    return turn@Q(Z,k+diff*B.ramp(s*d.y,.41,.82))

def cheek(k,outline,s):
    """Outer cheek of a shoulder. The paint on the return continues around
    the radius. Model the dents through the edge, so that the fresh cuts
    and older, rounded scars can also interrupt the silhouette."""
    path=list(map(V,outline))
    if s>0:path.reverse()
    randomizer=random.Random(WEAR_SEED+310*s)
    # distance into the blank, distance from the skin, wear bias
    rolls=[(5,-8.8,.1),(1.9,-8.8,.3),(.5,-8.3,.86),(0,-6.8,.7),
           (0,-2,.92),(.36,-.88,1),(1.08,-.25,.98),(2,0,.67),(4.5,0,.14),(9.,0,0)]
    rail=[edge(path,o) for o,_,_ in rolls]
    tracks=[]
    # Overlapping knocks on the 3 leading corners. Local y increases
    # outboard. The longest drag on the racket side runs into a dent.
    knocks=([(79,-118,18,.84),(14,-116,22,.95),(-21,-114,21,1.33),
             (-43,-86,12,.64),(101,-65,11,.88),(90,71,19,.5)] if s<0 else
            [(100,-102,18,.69),(57,-119,14,.7),(-25,-109,11,.84),
             (-48,-76,16,.98),(102,22,12,.65),(75,72,9,.89)])
    for i,u in enumerate(path):
        j=(i+1)%len(path)
        n=max(3,round((path[j]-u).length/2.32))
        for m in range(n):
            t=m/n
            y,z=u.lerp(path[j],t);y*=s
            depth=max(strength*max(0,1-math.hypot(y-a,z-b)/r)**.64
                       for a,b,r,strength in knocks)
            hit=depth*(.65+.6*randomizer.random())
            if randomizer.random()<.076:hit+=randomizer.uniform(.25,.81)
            tracks.append((i,j,t,hit,depth))
    off=len(k.v);count=len(tracks)
    for j,(pad,x,w) in enumerate(rolls):
        a=off+j*count
        for i,l,t,hit,depth in tracks:
            rasp=randomizer.uniform(.71,1.24)
            dx=.93*hit**1.4*max(0,1-pad/3)*B.ramp(x,-5,-1)
            pt=rail[j][i].lerp(rail[j][l],t)
            pull=rail[-1][i].lerp(rail[-1][l],t)-pt
            pt+=pull*dx*.13
            k.point((109+x-dx*.46,pt.x,pt.y),w+rasp*hit*(.21,.26,.37,.53,1,1.19,1,.91,.64,0)[j])
        if j:k.join(a-count,a,count,'red',False)
    k.face(tuple(reversed(range(off,off+count))),'ox')
    k.face(tuple(range(a,a+count)),'red')

def bearing_ball(k,s):
    """Burnished track of the socket with a grease tide at each reversal.
    Wipe follows the ball. The thin trap at the joint between the shells
    is recessed, flush with the spherical bearing."""
    r=80.7
    q=ry(90)
    # Axis is local X, seen edge on in most reaches.
    profile=[(-89.8,'steel'),(-85,'steel'),(-79,'steel'),(-73,'steel'),
             (-67,'steel'),(-61,'steel'),(-57,'steel'),(-54,'steel'),(-52.3,'iron'),
             (-51.7,'oil'),(-51,'steel'),(-50,'turn'),(-47,'steel')]
    for i in range(-42,43,6):
        profile.append((i,'steel'))
    profile += [(46,'steel'),(47,'turn'),(47.62,'oil'),(48.22,'iron'),(50.5,'steel'),
                (55,'steel'),(63,'steel'),(71,'steel'),(79,'steel'),(85,'steel'),(89.8,'steel')]
    n=64
    for j,(angle,m) in enumerate(profile):
        radius=r-(.34 if m=='oil' else 0.)
        a=len(k.v)
        for i in range(n):
            w=.51 if m=='iron' else .07
            k.point(q@polar(radius*cos(rad(angle)),360*i/n,radius*sin(rad(angle))),w)
        if j:k.join(a-n,a,n,m)
        else:k.face(tuple(reversed(range(a,a+n))),'steel')
    k.face(tuple(range(a,a+n)),'steel')
    # Partial oil crescents. Only on one side of the joint where the
    # spherical land slides under the edge of the socket.
    rn=random.Random(14+s)
    for start,arc,lat,width in ((100*s,97,23,4.2),(91*s,82,18,1.6),(66*s,92,-29,3.7)):
        q=rz(14*s)@rx(-12)
        for i in range(57):
            u=i/56.
            a=start+arc*(u-.5)
            b=lat+2*sin(u*3.42)
            spread=width*(.55+.64*rn.random())*sin(u*pi)**.6
            o=len(k.v)
            for v,w in ((-1,0),(-.25,.72),(0,.89),(.5,.24),(1,0)):
                angle=rad(b+v*spread)
                k.point(q@polar(80.96*cos(angle),a,80.96*sin(angle)),w)
            if i:k.join(o-5,o,5,'stain',True,False)

def pauldron(side,s):
    root=bind('Tilt_'+side,'UPPER_'+side)
    transforms=[]
    for f,p in poses.items():
        q=p['CHEST'][1];u=p['UPPER_'+side][1]
        d=q.inverted()@u@-Z
        turn=shell_frame(side,s,d,B.now(f))
        transforms.append((f,O,u.inverted()@q@turn))
    B.keyposes(root,transforms)
    k=Kit('Pauldron_'+side,root)
    # Lower supports ride on the annular bearing of the upper arm.
    cutout=(90*s-113,226)
    k.ring('iron',(0,0,-94),81,74.3,25,1.25,n=48,angles=cutout)
    k.ring('gun',(0,0,-103),82.4,76,3.1,.44,n=46,angles=cutout)
    k.ring('chrome',(0,0,-82),79.8,76,2.4,.4,n=46,angles=cutout)
    for i in [-1,1]:
        k.box('ox',(i*83,s*17,-89),(15,71,42),3.9,6)
        k.cyl('iron',(i*84,s*17,-89),19,17,2,ry(90),22)
    # Recess the return flange on the inside for the last few degrees of
    # reach as the carrier folds back behind the chest on the failed return.
    k.box('ox',(0,s*99.5,-26),(202,211,11),2.3,21,XZ,4)
    k.box('gun',(0,s*103,-26),(218,216,5),1,25,XZ,2)
    # Rolled projecting edge with a folded end at the R side.
    # The rising fold at the front clears a fully flexed forearm.
    lip=[(-114,-119),(-93,-143),(43,-143),(79,-127),(114,-98),(114,68),(93,94),(-93,94),(-114,68)]
    k.plate('red',(0,s*113,0),lip,18,3.4,XZ,6)
    if side=='R':
        # Last centimetre kicked inwards by a fall.
        n0=len(k.v)-8*len(lip)
        for j in range(n0,len(k.v)):
            x,y,z=k.v[j]
            bend=B.ramp(-z,.088,.134)*B.ramp(x,.054,.1)
            k.v[j]=(x-.005*bend,y+.011*bend,z+.005*bend)
    panel=[(s*y,z)for y,z in [(102,73),(102,-106),(78,-121),(-22,-114),(-51,-73),(66,71)]]
    for i in [-1,1]:
        k.plate('ox',(i*90.65,0,0),panel,17.7,3,YZ,4)
        k.plate('gun',(i*99.36,0,0),panel,2.22,.6,YZ)
        if i==1:cheek(k,panel,s)
        else:k.plate('red',(i*104.6,0,0),panel,8.8,1.99,YZ,4)
        for j,(y,z) in enumerate([(79,46),(76,-94),(-17,-76)]):
            p=V((i*109,s*y,z));q=ry(90*i)
            # Old counterbores. Only three flats of the renewed nut are bright.
            k.ring('oil',p,12.4,6,1,.24,q,24)
            k.ring('iron',p+q@Z*.35,10.7,6,1.27,.17,q,24)
            k.ring('steel',p+q@Z*.6,9.52,7.75,1.4,.23,q,22)
            screw(k,p+q@Z*.68,q,7.6,'steel' if (side=='R')!=(j==1) else 'iron',wash=False,grade=1)
            if i==1:
                at=p+V((.042,-5.3*s,-9))
                stain(k,p+V((.035,-1.2*s,-3.1)),YZ,39,48,.80)
                if (s<0 and j==0) or (s>0 and j==1):
                    stain(k,at+V((.034,0,-4)),YZ@rz(-30*s),13,32,.86,'stain')
                    trail(k,'rust',at+V((.06,3.2*s,-2)),YZ,17,1.03,81*s,.9)
        # A crack along the folded return.
        k.box('iron',(i*104,98*s,-19),(3,5,175),.56,1)
    rook(k,s)
    if side=='R':
        stain(k,(109.067,s*91,-37),YZ,23,118,.58)
        scrape(k,(109.17,s*94,-42),YZ,63,1.78,88,False)
        scrape(k,(109.16,s*19,-111),YZ,32,2.1,5,False)
        trail(k,'steel',(109.88,s*53,13),YZ,48,.71,-75)
    else:
        stain(k,(109.08,s*9,-104),YZ,78,26,.71)
        scrape(k,(109.16,s*21,-108),YZ,44,2.3,-8,False)
        trail(k,'iron',(109.81,s*23,-36),YZ,31,.74,-70,.73)
        trail(k,'steel',(109.86,s*26,-37),YZ,13,.43,-74,.82)
    # Outside of shield, away from the face. Inset web and two protected tabs.
    out=rx(-90*s)
    k.box('ox',(-44,s*124,-26),(78,117,7),1.6,14,XZ,3)
    k.box('gun',(-44,s*127.6,-26),(62,89,4),1.1,9,XZ,1)
    for j in range(5):
        z=-26+15*j-30
        k.box('iron',(-44,131*s,z),(49,5.8,7),.93,2,rx(-18*s))
    for x,z in [(-86,37),(86,37),(-86,-96),(86,-96)]:
        screw(k,(x,122*s,z),out,5.6,'iron')
    # Service stripe in two parts, with nick and the flange scrape below it.
    torn_patch(k,'transfer',(68,s*122.1,-32),XZ,[(-12,-32),(4,-51),(11,-48),(11,5),(-12,29)])
    torn_patch(k,'transfer',(68,s*122.1,-32),XZ,[(-12,32),(11,10),(11,24),(-12,45)])
    scrape(k,(62,122.34*s,-31),out,36,3.25,25*s,True)
    lift_eye(k,s)
    shoulder_wear(k,s)
    # Same angular language on the rear flank. Small slotted cooler cover.
    k.plate('iron',(-110,0,0),[(s*y,z) for y,z in [(0,-102),(-14,-87),(33,-8),(73,-7),(74,-99)]],4,1,YZ)
    for i in range(4):
        k.box('black',(-112.3,s*(18+i*5),-82+17*i),(1.2,45-i,9),.4,.4)
        k.box('gun',(-114,s*(18+i*5),-79+17*i),(4,47-i,4),.58,1)
    # Two cheeks at each end. Shaft runs through the gap between them.
    ax,ay,_=HANDLE_PIN
    for z in (-92,38):
        k.box('ox',(ax,123*s,z),(34,6,38),1.5,2.7)
        for a in (-1,1):
            k.plate('iron',(ax,ay*s,z+a*11.45),[(x,y*s) for x,y in
                   [(-14,-13),(14,-13),(10,5),(6,9),(-5,9),(-11,5)]],7.3,1.2)
            k.ring('steel',(ax,ay*s,z+a*7.49),9.45,7.34,.61,.18,I,22)
        k.cyl('steel',(ax,ay*s,z),7.4,34,.9,I,22)
        k.ring('brass',(ax,ay*s,z+15.77),9.06,6.5,1.4,.3,I,18)
        k.cyl('gun',(ax,ay*s,z+18.65),7.8,5,.8,I,6)
        k.cyl('gun',(ax,ay*s,z-16.6),8.2,3,.72,I,18)
    k.done()
    grab(side,s,root)

def grab(side,s,root):
    ax,ay,az=HANDLE_PIN
    h=Kit('Grab_'+side,root,(ax,ay*s,az))
    path=[(0,s*8.5,-65),(0,s*22,-65)]+[(0,s*(22+13*sin(i*pi/18)),-52-13*cos(i*pi/18)) for i in range(1,10)]
    path+=[(0,s*35,z) for z in (-43,-31,-27,-22,-20,-17)]
    path+=[(0,s*35,0)]+[(x,y,-z) for x,y,z in path[::-1]]
    if side=='R':
        path=[p for p in path if p[2]<-36]+[(0,-35,-36+i*.72) for i in range(36)]+[p for p in path if p[2]>-10.8]
    h.hose('ox',path,5.45,18,.33)
    if side=='R':
        # Uneven sideways blow. The lip of the torn paint continues away
        # from the deep part of the dent as a thin bright scratch.
        cut_rng=random.Random(WEAR_SEED+125)
        def groove(y,z):
            a=(y+.035)*1000.
            return (z+.023)*1000.+1.6*a+.057*a*a
        off=len(h.v)-18*len(path)
        for j in range(off,len(h.v)):
            x,y,z=h.v[j]
            w=groove(y,z)
            m=B.ramp(x,-.0015,.0043)*B.ramp(abs(w),5.6,.84)
            h.v[j]=(x-(.0024+cut_rng.uniform(-.00018,.00012))*m,y+.00016*m,z)
            h.w[j]=min(1.,h.w[j]+m)
        # Only the deformed tube's outside quads carry the damaged finish.
        for j,face in enumerate(h.faces):
            if len(face)==4:
                x,y,z=sum((V(h.v[t]) for t in face),O.copy())*.25
                if x<.0005:continue
                w=groove(y,z)+cut_rng.uniform(-1.23,1.23)
                if abs(w)<1.62:
                    h.tags[j]=cut_rng.choice(('steel','chrome','iron','steel'))
                elif abs(w)<2.76:
                    h.tags[j]=cut_rng.choice(('gun','rust','iron','ox'))
                elif 3<w<8 and cut_rng.random()<.17:
                    h.tags[j]=cut_rng.choice(('iron','rust','putty'))
    for v in (-1,1):
        h.ring('gun',(0,0,65*v),9.35,7.92,13,.36,I,20)
        h.ring('steel',(0,0,65*v+5*v),9.85,8,1.5,.22,I,20)
        h.cyl('iron',(0,12.3*s,65*v),6.81,8.6,.72,rx(90),16)
    swing(h.done(),side,s,True)

def driver_cover(k,s):
    # Retained inspection plate. A pressed steel keeper protects two
    # short runs of wire where the cable guide returns into the spar.
    q=YZ
    def at(x,y,h):return V((35+h,x,-186+y))
    k.box('iron',at(0,0,0),(10,64,65),1.7,3)
    k.plate('gun',at(0,-2,5),[(-26,-17),(-18,-25),(19,-25),(26,-17),
                                  (26,19),(22,25),(-21,25),(-26,20)],3,1.15,q,2.2)
    k.box('black',at(-1,0,6.6),(39,30,.73),.24,2.8,q)
    for i in range(5):
        v=-11+5.5*i
        k.rod('iron' if i!=2 else 'ox',at(-19,v,6.65),at(17,v,6.65),1.88,.36,12)
        for u in (-15.,13.):
            k.ring('steel',at(u,v,6.63),2.36,1.56,2.86,.25,rx(90),12)
    k.box('gun',at(4,0,8.1),(12,39,2.8),.54,1.8,q)
    k.box('iron',at(4,0,9.44),(5,36,.76),.26,1.1,q)
    for v in (-16.,16.):stop(k,at(4,v,9.68),q,2.2,'steel')
    state=rng.getstate()
    for d in (-1,1):
        screw(k,at(-17*d,19*d,6.63),q,3.6,'iron')
    stain(k,at(-6,-20,6.57),q,20,8,.81,'stain')
    rng.setstate(state)

def upper_arm(side,s):
    k=Kit('Drive_'+side,'UPPER_'+side)
    bearing_ball(k,s)
    k.lathe('gun',O,[(59,-134),(64,-132,1),(70,-128),(72,-122,.8),(72,-111),
                     (74,-106),(74,-101),(71.5,-97,.8),(56,-79),(49,-70,.9),(43,-62)],n=48)
    k.ring('oil',(0,0,-71.5),50.6,44,4,1,n=44)
    k.ring('steel',(0,0,-76.0),54.7,49,3,.4,n=44)
    k.ring('gun',(0,0,-103),74.1,68,6,1,n=48)
    k.ring('gun',(0,0,-120),75.3,69,17,1.6,n=48)
    k.ring('chrome',(0,0,-131),68.3,59,4,.63,n=44)
    k.ring('gun',(0,0,-137),65,58,10,1.3,n=44)
    k.cyl('iron',(0,0,-149),55,22,2,I,24)
    for i in range(12):
        a=i*30+15
        k.box('iron',polar(74.5,a,-120),(3.3,13,11),1,1.3,rz(a))
    # Stamped spar over split fork. Chamfer face clears the folding sleeve.
    k.box('gun',(-7,0,-185),(91,107,82),5,18,run=4)
    k.plate('iron',O,[(-52,-218),(-52,-171),(-27,-152),(25,-153),(32,-179),(26,-215),(12,-229),(-37,-229)],78,4,XZ,4)
    driver_cover(k,s)
    # The fork cheeks are on the upper link, the cover discs rotate outside.
    for i in [-1,1]:
        q=rx(-i*90)
        xz=[(-46,-157),(23,-157),(37,-182),(32,-225),(18,-268),
                (27,-U+11),(21,-U-20),(-25,-U-28),(-46,-U+7),(-56,-U+87)]
        k.plate('gun',(0,i*49.25,0),xz,21,3.6,XZ,4)
        k.box('iron',(-6,i*61.6,-192),(63,71,6),1.54,11,XZ,3)
        k.box('gun',(-6,i*65,-192),(51,60,4),1,9,XZ,2)
        k.plate('iron',(0,i*61,0),[(-37,-228),(18,-228),(12,-259),(-33,-259)],3,.88,XZ)
        for x,z in [(-25,-214),(12,-170)]:screw(k,(x,67*i,z),q,4.65,'steel')
        for z in (-183,-190,-197,-204):
            k.box('black',(-6,67.22*i,z),(31,1.25,4),.48,.34)
        k.box('ox',(-6,68.13*i,-175),(26,1.76,6),.47,.6)
        stop(k,(-10,i*62,-243),q,6.1,'iron')
        # Hardened thrust collar. A lip of lubricant remains on the seat.
        p=V((0,0,-U))
        k.lathe('blued',p,[(56,36),(58.9,37),(60,39),(60,57),(58,60)],q,56)
        k.cyl('mill',p+i*48.65*Y,60.39,14.42,.74,q,48)
        k.ring('oil',p+i*40.3*Y,60.46,58,2.85,.32,q,56)
        k.ring('turn',p+i*54.47*Y,60.66,58,2.04,.36,q,56)
        k.ring('iron',p+i*44.12*Y,60.54,58,1.05,.24,q,56)
        k.ring('oil',p+i*58.61*Y,59.5,56,1.63,.4,q,56)
        k.ring('steel',(0,60*i,-U),59,43,4,.7,q,36)
        k.ring('oil',(0,62*i,-U),60,41,1.5,.3,q,36)
        k.ring('brass',(0,61*i,-U),57,53,2.8,.4,q,36)
    k.cyl('iron',(0,0,-U),31,143,2,rx(90),32)
    # Oil manifold above the fold and protector shoe.
    k.box('iron',(-46,0,-232),(22,70,39),3,5)
    k.box('gun',(-54,0,-236),(16,65,24),2,3)
    k.box('iron',(-54,0,-160),(12,68,30),2,3)
    k.box('gun',(-42,0,-260),(31,65,22),2.2,4)
    k.box('black',(-48,0,-267),(33,62,13),1.6,3)
    k.ring('gun',(0,0,-U),68.2,61,62,.92,XZ,13,(111,34))
    k.ring('steel',(0,0,-U),69,66,60,.7,XZ,6,(137,5))
    k.done()
    loom(side,s)

def loom(side,s):
    k=Kit('Loom_'+side,'UPPER_'+side)
    for i in range(N_HOSES):
        y=16*(1-2*i)
        r=6.5 if i else 7.15
        pts=[(-56,y,-153),(-67,y,-155),(-77,y,-163),(-79,y,-177),
             (-81-3*i,y*.86,-191-i*5),(-78,y,-214),(-77,y,-225),(-72,y,-232),(-58,y,-236)]
        k.hose('black' if i else 'grip',tube_curve(pts,4),r,14)
        for z,x in [(-154,-59),(-236,-60)]:
            q=ry(-90)
            k.cyl('iron',(x,y,z),11.7,9,1,q,6)
            k.cyl('steel',(x-5.5,y,z),9.8,5,.68,q,20)
            k.ring('gun',(x-6.9,y,z),10.2,8,1.2,.3,q,18)
        for z,x in [(-177,-79),(-214,-78)]:
            k.box('iron',(-61,y,z),(25,15,13),1.4,3)
            k.box('gun',(x+3,y,z),(22,21,12),2.1,5)
            k.ring('steel' if i else 'iron',(x,y,z),10.7,8,7,.54,I,20)
            stop(k,(x+5,y+(11 if y>0 else -11),z),rx(-90 if y>0 else 90),3.8)
    # Narrow return lead to the encoder with a dull brass braid.
    p=[(-53,1,-151),(-66,-6,-161),(-71,-7,-179),(-67,-10,-206),(-65,-5,-226),(-57,0,-237)]
    k.hose('ox',tube_curve(p),2.9,9)
    k.hose('iron',tube_curve([V(a)+V((1,6,0)) for a in p]),2.4,9)
    for z in (-168,-213):
        k.box('iron',(-71,-3,z),(5,19,5),.64,1)
    k.done()

def elbow(side,s):
    k=Kit('Hinge_'+side,'FORE_'+side)
    k.cyl('black',O,58.85,72,2,rx(90),56)
    for i in range(-4,5):
        # Open relief grooves between hardened ridges. A chamfer on
        # the freshly ground crest makes a much tighter glint.
        p=V((0,7.7*i,0))
        at=len(k.tags)
        k.lathe('blued',p,[(59.83,-2.16),(61.2,-1.47,.62),(61.56,-1.04,1),
                (61.56,.57,.71),(61.17,.97,.61),(60.84,1.66),(59.9,2.14)],XZ,48)
        k.tags[at+48:at+192]=['turn' if i not in (-3,3) else 'mill']*144
    k.box('gun',(-6,0,-74),(69,67,70),4.6,7)
    # Rotating plate and a purged seal. The inspection lid on the R outside
    # came from a different machine and has a mismatched retaining key.
    for i in [-1,1]:
        q=rx(-90*i)
        k.cyl('gun',(0,i*67,0),62,8,1.65,q,40)
        k.ring('mill',(0,i*67,0),64,59,6,.75,q,56)
        k.ring('chrome',(0,i*71,0),60,54,1.6,.34,q,40)
        k.ring('oil',(0,i*72,0),58.5,49,2.6,.4,q,42)
        k.cyl('ox',(0,i*76,0),56,7,1.54,q,40)
        k.ring('red',(0,i*81,0),54,30,11,2.7,q,48)
        k.ring('oil',(0,i*86,0),34,20,3,.46,q,42)
        k.ring('steel',(0,i*87.1,0),32.6,27.8,2.7,.35,q,40)
        k.ring('black',(0,i*88,0),29.7,26,3,.55,q,40)
        mismatch=side=='R' and i==s
        cap='lid' if mismatch else 'gun'
        k.cyl(cap,(0,i*89,0),27.3,7.5,1.26,q,40)
        k.ring('mill',(0,i*92.4,0),26.3,24.8,1.,.26,q,40)
        k.cyl('gun',(0,i*92.7,0),10,2,.32,q,24)
        screw(k,(0,i*93.6,0),q,8.15,'steel' if mismatch else 'iron',grade=1,wash=False)
        start=(87 if s==1 else 222)+27*i
        k.ring('oil',(0,i*86.55,0),37,33.7,.35,.09,q,26,(start,128))
        k.ring('iron',(0,i*86.59,0),36.4,35.45,.23,.06,q,13,(start+56,56))
        stain(k,q@polar(35,start+55,86.72),q@rz(start+55),19,30,.83,'stain')
        for j in range(4):
            a=j*90+28
            p=q@polar(44,a,86.5)
            screw(k,p,q,4.2,'iron')
            if j==1:
                k.box('ivory',p+q@rz(a)@V((5,0,2)),(5,1.9,1.18),.29,.42,q@rz(a))
        for j in range(6):
            a=j*60+(17 if mismatch else 0)
            stop(k,q@polar(20.5,a,92.6),q,2.9,'brass' if j==1 and mismatch else 'iron')
        if mismatch:
            scrape(k,q@polar(16.2,137,92.9),q,19,1.5,76)
            k.ring('putty',(0,i*92.84,0),24,21,.39,.1,q,17,(252,52))
        k.ring('ox',(0,75*i,0),56.4,52,4,.56,q,12,(76,42))
    k.ring('turn',(0,-67*s,0),64.17,61,2.42,.32,XZ,56)
    k.box('gun',(-39,0,-63),(20,63,25),2.4,5)
    k.ring('gun',(0,0,0),68.2,61,62,.92,XZ,13,(217,33))
    k.ring('steel',(0,0,0),69,66,60,.7,XZ,6,(220,6))
    k.done()
    gaiter(side)

def gaiter(side):
    """Folding dust boot over the outside of each elbow. The two beads have
    fixed seats on the links. Shape keys interpolate angle, not film time."""
    folds=N_ELBOW_FOLDS
    def vertices(bend):
        out=[]
        # Fold height falls as the backs of the links open.
        for j in range(folds*4+1):
            u=j/(folds*4)
            a=rad(143+(76+bend)*u)
            crest=(0,.86,1,.86)[j%4]
            r=63.62+crest*(12.5-6.9*bend/140.)
            for y,dr in [(-31,-2),(-30,0),(-26,1),(26,1),(30,0),(31,-2)]:
                out.append(((r+dr)*cos(a),y,(r+dr)*sin(a)))
        return out
    k=Kit('Bellows_'+side,'UPPER_'+side,(0,0,-U))
    for v in vertices(0):k.point(v)
    for j in range(folds*4):
        k.join(j*6,(j+1)*6,6,'grip' if j%4 in (1,2) else 'black',True,False)
    o=k.done()
    basis=o.shape_key_add(name='ARMS_Fold0')
    keys=o.data.shape_keys
    keys.name='ARMS_Boot_'+side
    angles=[]
    for f,p in poses.items():
        d=p['UPPER_'+side][1].inverted()@p['FORE_'+side][1]@-Z
        angles.append((f,math.degrees(atan2(d.x,-d.z))))
    for n in range(1,15):
        k=o.shape_key_add(name='ARMS_Fold'+str(n),from_mix=False)
        for pt,v in zip(k.data,vertices(n*10)):pt.co=V(v)/MM
        for f,a in angles:
            k.value=max(0.,1.-abs(a*.1-n))
            k.keyframe_insert('value',frame=f)
    B.linear(keys)

def barrel(k,p,rows):
    """Swaged octagonal motor cover. Section z, half size, corner, finish, edge."""
    off=len(k.v);p=V(p)
    for j,(z,x,y,c,m,w) in enumerate(rows):
        for u,v in [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]:
            k.point(p+V((u,v,z)),w)
        if j:k.join(off+8*j-8,off+8*j,8,m,False)
    k.face(tuple(reversed(range(off,off+8))),rows[0][4])
    k.face(tuple(range(len(k.v)-8,len(k.v))),rows[-1][4])

def slots(k,p,q,n,width,height,m):
    """A formed grille with through-cut rolled slots, folded fins behind,
    and a grease-darkened landing under the pressed metal cover."""
    p=V(p)
    def pos(x,y,z):return p+q@V((x,y,z))
    dy=height/n; half=width*.5
    k.box('black',pos(0,0,.86),(width+1,height+1,1.8),.44,.8,q)
    # The grating behind the long slots.
    for j in range(13):
        x=(j-6)*.132*half
        k.box('iron' if j%3 else 'gun',pos(x,0,2.2),(1.5,height-4,.94),.26,.4,q)
    for j in range(n):
        y=dy*(j-(n-1)*.5)
        k.box('gun',pos(0,y+1.3,4.48),(width-4,6,1.2),.26,1,q@rx(23))
        k.box('iron',pos(0,y-1.3,3.23),(width-4,1.35,1.1),.29,.24,q)
        # Rings j: boundary of the pressed cell, through to slot return.
        origin=len(k.v)
        contour=[]
        for r in range(4):
            for t in (0,30,45,60,90):
                a=rad(90*r+t)
                contour.append((1 if r in (0,3) else -1,1 if r<=1 else -1,cos(a),sin(a)))
        count=len(contour)
        for level,(h,r,x,b,wear) in enumerate(((6,0,half,dy*.5,0.),(9.8,0,half,dy*.5,0.),
                (9.8,4.,half-6.7,4.98,.25),(9.2,3.25,half-7.45,4.23,.92),(8.37,3.,half-7.7,3.98,.54),
                (6.04,3.,half-7.7,3.98,.12))):
            for sx,sy,u,v in contour:
                if r==0:
                    # Continuous rectangular border, no coincident vertices.
                    xx=sx*x*max(.16,min(1.,abs(u)*sqrt(2)))
                    yy=sy*b*max(.16,min(1.,abs(v)*sqrt(2)))
                else:xx=sx*(x-r)+r*u;yy=sy*(b-r)+r*v
                k.point(pos(xx,y+yy,h),wear)
            if level:
                a=origin+(level-1)*count
                if level==1:
                    for d in range(count):
                        nxt=(d+1)%count
                        # Don't close a side shared by adjacent cells.
                        if d in (2,3,4,5,6) and j<n-1:continue
                        if d in (12,13,14,15,16) and j>0:continue
                        k.face((a+d,a+nxt,a+nxt+count,a+d+count),m)
                else:k.join(a,a+count,count,m,level in (3,4,5))
        k.join(origin+count*5,origin,count,'gun',False)

def vent_panel(k,side,s,i):
    q=frame(X,-i*Z)
    p=V((-7,i*84,-212))
    def pt(x,y,z):return p+q@V((x,y,z))
    outside=i==s
    # Clip-in, gasketed inspection door with four open folds behind.
    contour=[(-45,-57),(-25,-78),(29,-78),(47,-53),(47,44),(22,74),(-25,74),(-49,48),(-49,-39)]
    k.plate('gun',pt(0,0,0),contour,7.9,1.43,q,2.2)
    k.plate('ox',pt(0,0,4.5),contour,5.7,1.35,q,2.7)
    k.plate('red',pt(0,0,8.28),[(x*.964,y*.974) for x,y in contour],5.6,1.8,q,3)
    k.box('oil',pt(0,0,11.44),(78,84,2.87),.53,6,q)
    slots(k,pt(0,0,12.4),q,N_VENTS,70,75,'iron' if outside else 'ox')
    for j,x in enumerate((-20,19)):
        y=(-56,55)[j]
        k.ring('oil',pt(x,y,11.13),9.65,6.9,.82,.2,q,22)
        k.ring('steel',pt(x,y,11.43),8.48,6.45,.76,.21,q,22)
        screw(k,pt(x,y,11.59),q,6.21,'steel' if outside else 'iron',wash=False)
        if j==1:stain(k,pt(x,y,11.23),q,36,32,.69)
    if outside:
        torn_patch(k,'ivory',pt(6,-57,11.19),q,[(-13,-7),(20,-7),(24,-2),(20,5),(-12,5)])
        for d in (0,6,12):
            trail(k,'ox',pt(3+d,-58,11.45),q,7,2,70,.25,5)
        trail(k,'iron',pt(14,-57,11.5),q,34,.87,6,.82)
    else:
        k.box('iron',pt(15,-55,11.32),(29,17,1.5),.51,2.3,q)
        for x in [7,15,23]:stop(k,pt(x,-55,12.16),q,2.4,'gun')
    scrape(k,pt(-25,51,11.21),q,27,2.7,-14,True)
    if side=='R' and outside:
        stain(k,pt(39,-19,11.28),q,13,58,.74,'stain')

def gauge(k,centre,q):
    """Protected dry-break test port, two spanner flats and a projecting poppet."""
    p=V(centre);z=q@Z
    def at(h):return p+h*z
    k.cyl('oil',at(.2),23,2.3,1,q,36)
    k.cyl('iron',at(3),21,5.5,1.2,q,32)
    k.ring('steel',at(5.2),19.6,14,2.86,.77,q,32)
    k.ring('brass',at(8.5),17.7,11,8.4,1.45,q@rz(14),6)
    k.ring('oil',at(8),13.2,8,5,.78,q,30)
    k.ring('brass',at(10.8),11.8,7.9,9.6,1.2,q,32)
    k.cyl('gun',at(10.2),7.72,6,.5,q,24)
    k.cyl('chrome',at(12.8),4.76,3,1,q,24)
    k.ring('steel',at(13.1),12.12,10.49,1.47,.21,q,32)
    k.ring('oil',at(11.1),12.31,9.5,1.21,.16,q,32)
    k.ring('iron',at(7.6),12.25,9.5,1.05,.13,q,32)
    for d in (163,215,324):
        k.ring('oil',at(1.3),23.6,19,.56,.05,q,8,(d,31))
    stain(k,p+z*.15,q@rz(-8),56,54,.69,'stain')

def tally(k,p,q):
    """Pocket marks scratched into a bare patch under the R cuff."""
    p=V(p)
    def at(x,y,z):return p+q@V((x,y,z))
    k.box('gun',p,(55,33,3.8),1.2,5.1,q)
    torn_patch(k,'putty',at(0,0,1.94),q,[(-24,-11),(-20,-14),(21,-14),(25,-8),(24,10),(19,14),(-22,13),(-25,9)],1.2,.32)
    for i,x in enumerate((-15,-9.2,-3.5,2,10,15.74)):
        ang=rng.uniform(74,88);y=rng.uniform(-2,1)
        trail(k,'oil',at(x,y,2.15),q,rng.uniform(17,22),rng.uniform(2.28,3.04),ang,.33,12)
        trail(k,'chrome',at(x-.82,y,2.19),q,11,.33,ang,.7)
    trail(k,'gun',at(-7,0,2.23),q,28,2.73,-24,.45,17)
    stain(k,at(11,-5,2.32),q,18,16,.76)
    for i in range(5):
        trail(k,'steel',at(rng.uniform(-1,12),rng.uniform(-7,-1),2.34+.03*i),q,rng.uniform(7,18),rng.uniform(.34,1.5),11,.56)
    restore=rng.getstate()
    for x in (-21,21):
        stain(k,at(x,0,2.14),q,8,17,.86)
        screw(k,at(x,1,2.19),q,2.71,'iron' if x>0 else 'mill',key=27)
    rubbed(k,at(-2,-12.8,2.4),q,27,2.27,5)
    rng.setstate(restore)

def wrist_rim(k,s):
    """Scallops through the enamel where the tool rides against the
    boards. A dark line of dirt remains just behind the retainer."""
    state=rng.getstate()
    rng.seed(95+s)
    k.ring('gun',(0,0,-296.48),61.8,57,1.58,.34,n=48)
    k.ring('mill',(0,0,-299.47),59.39,57.86,1.35,.35,n=48)
    # Worn heel. Carry the largest knocks through the adjoining lacquer.
    for start,span in ((-178,48),(52+11*s,21),(-52,16)):
        for j in range(3):
            k.ring(('iron','oil','stain')[j],(0,0,-297-j*.41),63.6-.53*j,57.9,1.1,.25,
                   I,17,(start+j*4,span-j*2))
        n=max(12,span)
        for j in range(n+1):
            a=start+span*j/n
            w=rng.uniform(.48,1.23)*sin(j*pi/n)**.48
            off=len(k.v)
            # Follow both the flat and its return. Shape is a linear
            # 2.7 mm chamfer with the lips worn to base metal.
            for r,z,cut in ((59,297.11,0),(62,297.11,.48),(63.31,297.11,1),
                            (64.7,295.78,.97),(66.11,294.3,.87),(66.11,292,.2),(66.11,290,0)):
                k.point(polar(r,a,-z),cut*w)
            if j:k.join(off,off-7,7,'spall',False,False)
    for j in (148,170,203,-42):
        k.ring('oil',(0,0,-297.06),57.2,53.48,.4,.08,I,9,(j,11))
    rng.setstate(state)

def cuff(k,side,s):
    q=frame(Y,-Z)
    p=V((-84,0,-211))
    def pt(x,y,z):return p+q@V((x,y,z))
    # Distinct removable cap, left deliberately unvented. Cream patches
    # continue around two folds of the cover beyond the central plane.
    plate=[(-45,-47),(-31,-68),(31,-68),(46,-54),(48,23),(36,60),(25,68),(-30,68),(-46,53)]
    k.plate('ox',pt(0,0,0),plate,8,2,q,3)
    k.plate('red',pt(0,0,4.5),[(x*.974,y*.96)for x,y in plate],6,1.3,q,4)
    x=12*s
    gauge(k,pt(x,-20,7.5),q)
    if side=='R':
        tally(k,pt(9,42,8.95),q@rz(2.6))
        torn_patch(k,'transfer',pt(31,-12,7.62),q,[(-8,-41),(5,-36),(6,29),(1,35),(-8,32)])
        scrape(k,pt(31,-20,7.88),q,32,3.36,-74)
        scrape(k,pt(-31,27,7.71),q,45,1.82,88)
    else:
        torn_patch(k,'transfer',pt(0,34,7.62),q,[(-38,-15),(40,-9),(36,14),(-35,7)])
        scrape(k,pt(22,33,7.93),q,24,4,-15,True)
    for x,y in [(-28,50),(28,-51)]:
        screw(k,pt(x,y,7.51),q,5.56,'gun')
    for j in range(3):
        x=-16+j*9 if side=='R' else 10+j*9
        trail(k,'oil',pt(x,6,7.62),q,9,1.86,67,.1)
    # Thin crossed stress lines just below the test boss.
    for i in range(6):
        trail(k,'iron' if i<4 else 'steel',pt(-6+rng.uniform(-9,7),11+rng.uniform(-5,7),7.79+.02*i),q,
              rng.uniform(7,22),rng.uniform(.25,.74),rng.uniform(24,36),.53)

def service_band(k,p,q,s,end):
    """Paired passes of a stencil brush up to the swage. One end of the
    old marking is rubbed away below the service latch."""
    state=rng.getstate()
    rng.seed(WEAR_SEED+122*s+end)
    outline=[(-24.5,-15),(18,-15.65),(19,-13.7),(24,-12.3),(24.3,14.6),
             (12,15.2),(-22.3,15.3),(-24.2,11.8)]
    torn_patch(k,'transfer',p+q@Z*.09,q,outline,1.45,.43)
    torn_patch(k,'transfer',p+Z*21+q@Z*.09,q,[(-24,-2),(24,-2.1),(24,.5),(18,2),(-23.9,1.8)],2,.3)
    stain(k,p+q@V((13*s,-6,.24)),q@rz(35),21,27,.68)
    rubbed(k,p+q@V((8*s,-2,.4)),q,31,5.25 if end==1 else 9.21,30*s)
    for i in range(6):
        trail(k,rng.choice(['ox','iron','steel']),p+q@V((rng.uniform(-12,12),rng.uniform(-9,10),.6+.015*i)),
              q,rng.uniform(4.,21.),rng.uniform(.35,1.53),rng.uniform(31,44)*s,.73)
    rng.setstate(state)

def forearm(side,s):
    fixed='FORE_'+side
    race=bind('Roll_'+side,fixed)
    # Stop-limited floating armour bearing shares wrist pronation. A separate
    # part of the socket remains fixed to the yoke.
    def arm_roll(p,f):
        if side=='R':
            g=p[fixed][1].inverted()@p['GRIP'][1]
            flex=p['UPPER_'+side][1].inverted()@p[fixed][1]@-Z
            return -.32*(g@Y).x*(1.-B.ramp(flex.z,.22,.55))
        return .13*B.curve(B.now(f),(1,0),(144,.4),(179,-.6),(205,.23),(230,-.81),
            (265,.22),(354,-1),(425,.68),(547,.25),(602,-.53),(667,.33),(710,0))
    B.keyposes(race,((f,O,Q(Z,arm_roll(p,f))) for f,p in poses.items()))
    k=Kit('CuffBearing_'+side,fixed)
    k.cyl('gun',(0,0,-198),48,212,2.78,I,40)
    k.cyl('steel',(0,0,-108),56,15,2.5,I,48)
    k.cyl('gun',(0,0,-115),60,11,1.5,I,48)
    k.ring('oil',(0,0,-121),57,45,4,.5,n=40)
    k.ring('chrome',(0,0,-123.5),57.5,45,2.7,.4,n=40)
    for j in range(12):
        k.box('iron',polar(58.9,30*j,-114),(5,11,7),.9,1,rz(j*30))
    # Retainer measured back from the wrist seat.
    k.ring('gun',(0,0,41-F),54,26,17,1.5,n=44)
    k.ring('oil',(0,0,33-F),47,29,6,.6,n=44)
    k.ring('brass',(0,0,31-F),44.6,28,3.6,.66,n=48)
    k.ring('steel',(0,0,28.5-F),40,26,7.5,1.4,n=48)
    k.ring('gun',(0,0,26-F),37,26,4,.63,n=44)
    k.ring('iron',(0,0,24-F),34,26,4,.95,n=40)
    k.ring('oil',(0,0,23.3-F),32.45,26,2.8,.43,n=40)
    for j in range(7):
        stop(k,polar(32,51.43*j,22-F),rx(180),2.4,'gun')
    k.done()
    k=Kit('Gauntlet_'+side,race)
    k.cyl('iron',(0,0,-130),60.2,10,1.1,I,42)
    for j in range(18):
        k.box('gun',polar(59.5,20*j,-131),(6.1,8.1,9),.5,1,rz(j*20))
    k.cyl('gun',(0,0,-140),64,10,1.1,I,44)
    # Main hollow casting with swaged chamfers and a rolled wrist rim.
    barrel(k,(-7,0,0),[(-291,60,63,29,'gun',.14),(-287,68,72,32,'ox',.74),
        (-279,71,76,35,'ox',.26),(-278,72,79,37,'gun',.56),(-274,73,80,36,'gun',.35),
        (-269,77,84,36,'red',1),(-263,78,85,36,'red',.22),(-240,78,85,36,'red',0),
        (-200,78,85,36,'red',0),(-165,78,85,36,'red',.13),(-154,75,83,36,'red',.88),
        (-149,71,78,33,'red',.34),(-146,64,70,32,'ox',.81),(-142,60,67,30,'ox',.06)])
    for i in [-1,1]:
        vent_panel(k,side,s,i)
        # Narrow service stripes caught between the castings.
        for end in [-1,1]:
            q=frame(V((-i,end,0)).normalized(),Z)
            p=V((-7+end*60,i*67,-194 if i==s else -237))
            if i==s:
                service_band(k,p,q,s,end)
            else:
                k.box('ox',p,(28,57,5),1,4,q)
                k.box('iron',p+(q@Z)*3,(21,39,3),.75,3,q)
                for x in (-7,0,7):
                    k.box('gun',p+q@V((x,0,4.5)),(2.2,27,1.3),.41,.4,q)
    cuff(k,side,s)
    latch(k,s)
    k.ring('red',(0,0,-290),66,52,14,2.8,n=56)
    k.ring('oil',(0,0,-297),60,48,4,.8,n=44)
    k.ring('steel',(0,0,-299.4),59,54,3,.5,n=44)
    k.ring('gun',(0,0,-302.6),59,50,5,.9,n=44)
    for j in range(8):
        k.box('iron',polar(55,j*45+17,-304.7),(7,18,3),1,2,rz(j*45+17))
    k.ring('oil',(0,0,-305.4),54,45,1,.18,n=44)
    k.ring('oil',(0,0,-297),62.5,59,2,.46,I,23,(139,80))
    wrist_rim(k,s)
    k.done()

def latch(k,s):
    """Grey aluminium over-centre catch for the paint-red split covering.
    Fits entirely inside the old flat plate's swept volume at full flex."""
    # Local X runs across the cuff, Y towards the elbow.
    q=YZ
    def at(x,y,h):return V((71+h,x,-196+y))
    outline=[(-36,-31),(-25,-42),(24,-42),(34,-34),(34,30),(23,41),(-24,41),(-36,33)]
    k.plate('gun',at(0,0,0),outline,5.45,1.12,q,3)
    k.plate('red',at(0,0,3.5),[(x*.93,y*.96) for x,y in outline],5.4,1.16,q,3)
    k.box('oil',at(-3,1,6.49),(44,69,2),.48,4,q)
    # Two jaws, a bowed stainless strap and a brass hinge knuckle.
    k.box('iron',at(-3,-21,8.9),(36,22,4.75),1.1,3,q)
    k.box('steel',at(-3,24,8.9),(36,18,4.75),1.,2.8,q)
    k.box('iron',at(-3,2,8.18),(29,31,3.45),.96,1,q)
    k.box('gun',at(-3,1,10.12),(21,22,1.8),.42,2,q)
    k.box('steel',at(-3,-1,11.25),(16,24,1.22),.36,2,q@rx(-2))
    k.cyl('brass',at(-3,13,9.45),2.5,42,.43,rx(90),18)
    for u in (-17,11):
        k.cyl('steel',at(u,13,9.2),3.24,8,.7,rx(90),18)
    for j in (-1,1):
        stop(k,at(-3+11*j,-22,11.17),q,3.01,'gun')
    for i in (-1,0,1):
        k.box('gun',at(-3,21+i*2.6,11.23),(22,.95,.41),.16,.22,q)
    for y in (-26,-14,12,24):
        k.box('ox',at(25,y,6.32),(3,8,1.1),.34,.6,q@rz(-18*s))
    # A file mark and a hairline trail of grease from under the strap.
    state=rng.getstate();rng.seed(WEAR_SEED+9*s)
    trail(k,'iron',at(-4,25,11.63),q,28,.86,14*s,.6)
    stain(k,at(20,-5,6.3),q,18,42,.83,'stain')
    scrape(k,at(-26,-11,6.31),q,33,2.8,87)
    rng.setstate(state)

def wrist(side,s):
    """Rolling wrist ferrule. Fork pins extend through the ball, orthogonal
    to the arm. The black wiper fits under the retaining nut."""
    k=Kit('Wrist_'+side,'WRIST_'+side)
    if side=='L':k.orb('steel',O,18.3,40,20)
    k.lathe('gun',O,[(18.6,10.8),(19.5,11.3,.65),(20.7,13.3),(20.7,20.7),
                    (26,23.5,.76),(27,25),(27,33),(25,34),(8,34),(8,18),(11,15),(15.2,11.2)],n=40,ring=True)
    k.ring('oil',(0,0,11.25),18.93,15.32,1.4,.26,n=40)
    k.ring('steel',(0,0,15),22,19,5,.85,n=40)
    k.ring('gun',(0,0,17.2),21.55,19,1,.2,n=40)
    k.ring('brass',(0,0,19),21.1,18,1.3,.26,n=40)
    k.ring('chrome',(0,0,22),24.1,21,1,.18,n=40)
    k.ring('gun',(0,0,32),30,26,8,1,n=40)
    k.ring('steel',(0,0,28),29,26,1.7,.25,n=40)
    k.ring('oil',(0,0,34),31,26,2,.4,n=40)
    for i in range(8):
        k.box('iron',polar(29.9,45*i,31),(2.4,9,4),.55,.8,rz(45*i))
    k.done()

def palm_boot(yaw,fork,rotations):
    """The oil lines for the hand run under a seven-fold gaiter, from
    the hollow heel to the back of the rotating bearing. Let the pleats
    open along a cylinder concentric with the trunnions. The envelope
    clears the flared butt. Only the rear saddle touches the heel."""
    root=-114.
    folds=7
    def section(pitch):
        arc=pitch-10.-root
        # A domed back leaves space for both knuckle stops either side.
        for j in range(folds*6+1):
            phi=rad(root+arc*j/(folds*6))
            ridge=(0,.26,.83,1,.83,.26)[j%6]
            a=(8.3-5.35*B.ramp(arc,18,142))*ridge
            for y,dr in [(-29,-2),(-28,-.6),(-26,0),(-21,.18),(-12,.45),
                         (0,.67),(12,.45),(21,.18),(26,0),(28,-.6),(29,-2),
                         (29,-4.8),(26,-6),(14,-6),(0,-6),(-14,-6),(-26,-6),(-29,-4.8)]:
                r=math.sqrt(64.4**2-y*y)+.52+dr+.77*a
                # Inner and outer roots roll onto the cylindrical seats.
                r+=B.ramp(j/(folds*6),.84,1.)*2.
                yield V((-r*cos(phi),y,r*sin(phi)))
    k=Kit('Fist_Concertina',yaw)
    for pt in section(-84):k.point(pt)
    n=18
    for j in range(6*folds):
        # Inside of the fold is dulled by graphite.
        a=n*j
        for i in range(n):
            l=(i+1)%n
            m='black' if j%6 in (0,5) else 'grip'
            if j%6 in (2,3) and i in (0,1,8,9):m='oil'
            k.face((a+i,a+n+i,a+n+l,a+l),m,True)
    k.face(tuple(range(n)),'black')
    k.face(tuple(reversed(range(len(k.v)-n,len(k.v)))),'black')
    obj=k.done()
    obj.shape_key_add(name='ARMS_Seat')
    key=obj.data.shape_keys
    key.name='ARMS_Gaiter'
    # Angle samples keep interpolation error below .2 mm, even on a
    # straight follow-through. No driver expressions at render time.
    for i in range(1,22):
        a=i*6-84
        sh=obj.shape_key_add(name='ARMS_Pitch%+d'%a,from_mix=False)
        for v,p in zip(sh.data,section(a)):v.co=p*.001
        for f,p in rotations:
            w=max(0.,1-abs((p-a)/6))
            sh.value=w
            sh.keyframe_insert('value',frame=f)
    B.linear(key)
    # A forked seat, with room for the flange of the butt cap.
    k=Kit('Fist_BootClip',yaw)
    for sign in (-1,1):
        k.box('blued',(20.1,sign*17.5,-54.4),(9.2,15,9),1.1,2.1,rz(sign*8))
        k.box('steel',(23.5,sign*16.2,-57.3),(9.2,19,8.3),1.28,2.44,rz(sign*8))
    k.box('gun',(26,0,-57.2),(10.9,57,9),1.42,2.6)
    k.box('iron',(30.8,0,-57),(3.6,55,8),.73,1.2)
    for sign in (-1,1):
        stop(k,(32.6,sign*21,-56.6),ry(90),2.6,'turn')
    k.done()
    k=Kit('Fist_BootSeat',fork)
    k.box('blued',(-67,0,-12),(7,49,10),1.23,3.1)
    k.box('steel',(-68,0,-14),(8,52,6.4),1.12,2.1)
    k.box('gun',(-70,0,-18),(6,54,7),1.12,1.9)
    for sign in (-1,1):
        stop(k,(-70,sign*21,-21.6),rx(180),2.34,'mill')
    k.done()

def line_reaction(samples):
    """Flex of the hose loop under inertia normal to its chord. The
    displacement is in mm. A stop under the clip limits its excursion."""
    omega=2*pi*11.63
    x=v=0.
    out=[]
    for j in range(1,len(samples)-1):
        p,z=samples[j]
        acc=(samples[j-1][0]-p+samples[j+1][0]-p)/(DT**2)
        force=(V((0,0,-B.G))-acc).dot(z)
        v+=DT*(10800*math.tanh(force/69)-omega*omega*x-48*v)
        x+=DT*v
        out.append(x)
    return out

def pressure_lines(fork):
    """A pair of short flexible jumpers from the rotating feed collar
    to the metering ports on the cheeks. Crimps remain on the hard ends."""
    state=rng.getstate();rng.seed(713)
    k=Kit('Fist_Gland',fork)
    spin=ry(90)
    for at,r,h,m in [(-98.7,27.52,3.4,'mill'),(-96,28.66,4.8,'gun'),
                     (-93.62,28.71,1.7,'turn'),(-92.25,27.52,1.7,'blued')]:
        k.ring(m,(at,0,0),r,22.72,h,.52,spin,42)
    hose=Kit('Fist_Pilot',fork)
    weights=[]
    for s in (-1,1):
        u=V((0,s*.655,.756)).normalized()
        axis=Z.rotation_difference(u)
        origin=V((-96.62,0,0))
        k.cyl('iron',origin+u*28.5,6.79,7,1.2,axis,18)
        k.cyl('mill',origin+u*32,5.87,5,.54,axis,6)
        k.ring('gun',origin+u*34.5,5.4,3,3.5,.6,axis,14)
        # Each pair of flats sits on a washer. The fibre layer is just
        # proud of the undercut of the retaining nut.
        x=-68.2 if s>0 else -69.6
        y=s*42
        end=V((x,y,21.8))
        k.cyl('oil',end,6.73,1.37,.3,n=20)
        k.cyl('mill',end+Z*1.4,6.34,1.58,.45,n=18)
        k.cyl('iron',end+Z*3.41,5.51,3.62,.43,rz(32*s),6)
        k.cyl('turn',end+Z*5.74,4.31,2.8,.26,n=18)
        k.cyl('brass' if s==1 else 'steel',end+Z*7.57,4.87,4,.38,n=18)
        k.ring('iron',end+Z*9.4,4.55,2.83,1.5,.28,n=16)
        pts=[origin+32.66*u,origin+39*u,V((-95.1,s*30,35.7)),V((-90.32,s*34,40)),
             V((-82,s*39,42.5+s)),V((-74.8,s*41,41.6+s)),V((x-1.4,y,37.8)),
             end+Z*11.44,end+Z*8.35]
        curve=tube_curve(pts,5)
        def weight(u):return B.ramp(u,.08,.48)*(1-B.ramp(u,.54,.87))
        dia=3.39 if s==1 else 3.7
        hose.hose('grip' if s<0 else 'black',curve,dia,14)
        for j in range(len(curve)):
            weights.extend([(s,weight(j/(len(curve)-1)))]*14)
        for i,m,h in ((5,'steel',1.54),(12,'ox' if s<0 else 'putty',4.8),(15,'gun',1.08),
                      (32,'gun',2.9),(34,'mill',1.04)):
            p=curve[i]
            q=Z.rotation_difference((curve[i+1]-curve[i-1]).normalized())
            j=len(hose.v)
            hose.ring(m,p,dia+.55,dia-.54,h,.24,q,14)
            for x,y_,z in hose.v[j:]:
                u=(i+(V((x,y_,z))*MM-p).dot(q@Z)/(curve[i+1]-p).length)/(len(curve)-1)
                weights.append((s,weight(u)))
    k.done()
    ob=hose.done()
    ob.shape_key_add(name='ARMS_Lead')
    keys=ob.data.shape_keys
    keys.name='ARMS_Lead'
    sw=ob.shape_key_add(name='ARMS_Reaction',from_mix=False)
    sw.slider_min=-1
    for v,(s,w) in zip(sw.data,weights):
        # Deflect sideways rather than drawing the hose longer.
        v.co+=V((-.00091,-s*.00246,.00091))*w
    for f,t in action_times():
        x=max(0.,min(len(lag['Pilot'])-1.0001,t/DT+7))
        j=int(x)
        a=B.mix(lag['Pilot'][j],lag['Pilot'][j+1],x-j)
        sw.value=max(-1.,min(1.,.35*squeeze(t,3)+a*.306))
        sw.keyframe_insert('value',frame=f)
    B.linear(keys)
    rng.setstate(state)

def heel(fork):
    """Protect the two pilot lines and support the trunnion bearings.
    Pitch X points from the wrist ball into the hand. The inner line of
    the casting follows the swept radius of the swivel and the glove.
    The elbow can roll behind it. The handle bore remains open."""
    state=rng.getstate();rng.seed(8217)
    k=Kit('Fist_Cradle',fork)
    q=ry(90)
    # A castellated lip around the front of the bearing captures the
    # ball against the forearm cup. Inscribed oil groove and thrust race.
    at=V((-80,0,0))
    k.lathe('blued',at,[(20.4,-5),(22,-4,.73),(22.3,1),(23,2,.3),(23,6,.56),
             (21,10,1),(18,13,.89),(14.5,15),(11.4,15),(14.6,12),
             (16.8,8.6),(18.5,3.2),(18.8,0),(18.25,-5)],q,48,True)
    k.ring('mill',at+X*2.3,23.46,22,4,.65,q,48)
    k.ring('turn',at+X*5.2,23.68,22.2,1.4,.38,q,48)
    k.ring('oil',at+X*6.66,23,21,1.64,.4,q,40)
    k.ring('steel',at+X*9.1,22,20,3.15,.68,q,40)
    k.ring('gun',at-3.6*X,22.84,21,3.3,.76,q,40)
    # The oval flanges form a broad palm heel around the two pin ends.
    for s in (-1,1):
        def outline(coords):return [(-x,s*y) for x,y in coords]
        base=outline([(13,55.6),(42.6,55.6),(51.2,52.2),(56.8,40.7),(62,26),
                 (66,11),(80,11),(84,19),(84,29),(75,41),(60,65),(50,72),
                 (24,72),(14,68)])
        k.plate('iron',O,base,29.3,2.4)
        shell=outline([(16,55.92),(43,55.92),(51.6,52.4),(58,34),(64,19),
                (71,16),(81,21),(85,27),(82,37),(62,66),(53,73),
                (34,75),(21,72),(16,68)])
        # Inner dark gasket and thin raised seam on red casting.
        for up in (1,-1):
            k.plate('gun',(0,0,up*14.79),shell,3.5,1.18)
            k.plate('mill',(0,0,up*17),shell,2.4,.82)
            a=len(k.v)
            k.plate('red' if up>0 else 'ox',(0,0,up*19.56),shell,4.52,1.58,run=1.7)
            patina=random.Random(3461+s+3*up)
            for j in range(a,len(k.v)):
                x,y_,z=k.v[j]
                if abs(y_)>.063 and x<-.032:k.w[j]*=patina.uniform(1.16,1.79)
            if up<0:continue
            # A work-polished corner. One side replaced, one with two
            # scuff fans running in the direction of the drive.
            if s>0:
                torn_patch(k,'transfer',(-50,61,21.91),rz(31),[(-6,-8),(4,-9),(5,9),(-5,9)])
                rubbed(k,V((-49,61,21.99)),I,21,3.3,41)
                scrape(k,(-58,58,21.98),I,12,1.78,51)
            else:
                rubbed(k,V((-64,-48,21.94)),I,23,4,-51)
                trail(k,'putty',(-63,-43,22.04),I,14,.8,-43)
            for j,(x,y,r) in enumerate([(25,64,3.69),(71,28,4.05)]):
                p=V((-x,s*y,21.78))
                stain(k,p+.116*Z,rz(-13*s),24,14,.93)
                screw(k,p,I,r,'mill' if j or s==1 else 'iron',grade=j)
            # Tapered wear rail on the exposed outer elbow of the fork.
            # One has rubbed down past the coating into the hard facing.
            old=rng.getstate()
            rail=outline([(29.6,70.6),(36.8,65.8),(48.2,64.7),(55.6,60.2),
                          (66.5,48.6),(61.4,60.5),(54.2,68.4),(49.2,70.9),(34.8,72.1)])
            k.plate('gun',(0,0,22.06),rail,1.21,.46)
            k.plate('iron' if s<0 else 'ox',(0,0,22.98),rail,1.48,.65)
            if s<0:
                scraped=outline([(34.4,70.2),(47.7,66.4),(54.2,64.1),(58,62.1),
                                 (54.1,66.8),(49.7,69.1),(42.6,69.72)])
                k.plate('mill',(0,0,23.53),scraped,1.12,.46)
                scrape(k,(-46,-69.1,24.14),I,14.1,1.87,-9)
            else:
                trail(k,'rust',(-49,67.8,23.76),I,9.2,.95,-9)
                trail(k,'transfer',(-46,68.21,23.87),I,8.7,3.53,-10)
            # A shallow rib continues down the inside leg to the port.
            k.box('ox',(-36.6,61*s,22.16),(11.8,2.6,2.19),.89,1.16,rz(-4*s))
            rng.setstate(old)
        # Hardened running surface in the pivot cover, narrow strip of red
        # wraps over the pin. Two different screws replaced on the outside.
        c=V((0,s*60.6,0))
        k.ring('blued',c,16.81,14.18,10.7,1.12,rx(90),36)
        k.ring('mill',c+Y*s*2.8,17.16,16.2,2.7,.32,rx(90),36)
        k.ring('ox',c+Y*s*6.2,16.6,11.88,4.13,1,rx(90),32)
        k.ring('red',c+Y*s*8,15.22,11.4,1.94,.6,rx(90),30)
        # Pair of fixed crossover lines into the side of the gathered hoses.
        for j in range(2):
            curve=tube_curve([(-68-4.5*j,s*18,9),(-64-j*4,s*17.8,19),
                    (-60.5-j*3,s*(19+3.2*j),22.7+4.7*j),(-55.9-j*2,s*(27+4*j),19+6*j),
                    (-54.9-j*2,s*(35+6*j),12+4*j),(-57-j*4,s*45,6)])
            k.hose('grip' if j==1 else 'black',curve,2.86,10)
            for ix in (5,14):
                u=(curve[ix+1]-curve[ix-1]).normalized()
                k.ring('steel' if j==0 else 'brass',curve[ix],3.5,2.38,3.6,.45,Z.rotation_difference(u),12)
    k.done()
    rng.setstate(state)

def yoke():
    # Pole of the bearing follows the projection of the forearm in palm XY.
    # Elevation pivots about the trunnions through the tool centre.
    yaw=bind('Fist_Swivel','HAND_R')
    fork=bind('Fist_Pitch',yaw)
    poses_y=[];poses_x=[]
    for f,p in poses.items():
        h,q=p['HAND_R']
        d=(q.inverted()@(p['WRIST_R'][0]-h)).normalized()
        poses_y.append((f,O,Q(Z,atan2(-d.y,-d.x))))
        poses_x.append((f,O,Q(Y,math.asin(max(-1,min(d.z,1))))))
    B.keyposes(yaw,poses_y);B.keyposes(fork,poses_x)
    k=Kit('Fist_Race',yaw)
    k.ring('gun',(0,0,-46.7),30.1,20,8,1,n=44)
    k.ring('steel',(0,0,-46.5),30.8,28,3.6,.4,n=44)
    k.ring('brass',(0,0,-49),29.9,26,1,.15,n=44)
    k.ring('oil',(0,0,-43),28,19,2,.25,n=44)
    for j in range(10):
        stop(k,polar(24.6,36*j,-50.7),rx(180),1.94,'steel')
    for s in [-1,1]:
        path=[(s*y,z)for y,z in [(26,-50),(43,-50),(52,-43),(52,1),(45.6,1),(45.6,-34),(38,-43.8),(26,-43.8)]]
        k.plate('iron',O,path,16,1.4,YZ)
        k.box('gun',(0,s*52,-28),(12,3,30),1,1)
        k.box('ox',(0,s*53.4,-28),(8,1.8,21),.65,1)
        for z in (-38,-17):stop(k,(0,s*54,z),rx(-90*s),1.8)
        k.ring('steel',(0,s*49,0),11,7.68,8,1,rx(90),32)
        k.ring('brass',(0,s*53.5,0),10.7,7.68,.95,.2,rx(90),24)
        k.ring('oil',(0,s*54.32,0),11,7.62,.74,.1,rx(90),24)
    k.done()
    k=Kit('Fist_Yoke',fork)
    k.orb('steel',(-PALM,0,0),18.3,40,20)
    k.cyl('iron',(-PALM,0,0),7.6,58,1,rx(90),24)
    for s in [-1,1]:
        out=rx(-90*s)
        # One flared forging per cheek, with a raised rib continuing round
        # the bend. Inside corners clear the swivel even at 82 deg of pitch.
        arc=[(-x,s*y) for x,y in [(0,55.5),(36,55.3),(46,55.3),(50,51),
            (63,27),(66,20),(80,20),(80,28),(77,29),(72,35),
            (59,60),(50,67),(43,70),(26,70),(11,66),(0,65)]]
        k.plate('gun',O,arc,23,2.14)
        stripe=[(-x,y*s) for x,y in [(11,58),(43,58),(49,53),(64,28),(69,27),
            (67,35),(54,58),(46,65),(26,65),(12,62)]]
        for flip in (-1,1):
            k.plate('iron',(0,0,flip*11.75),stripe,2.2,.73)
            for x,y in ((19,61),(62.5,37)):
                stop(k,(-x,s*y,flip*12.85),rx(90*(1-flip)),2.12,'steel')
            for j in range(3):
                k.box('gun',(-30-4.1*j,s*61.6,flip*12.84),(1.6,5,.65),.26,.38,rz(14*s))
        k.box('ox',(-35,s*68,0),(29,6,22),1.72,3.9)
        k.box('red',(-34,s*70.2,0),(22,4.9,20.1),1.67,3.24)
        for j in (-1,1):stop(k,(-34+6.4*j,72.6*s,0),out,2.47,'gun')
        k.cyl('chrome',(0,s*54.6,0),7.5,4.8,.3,rx(90),32)
        k.cyl('iron',(0,s*60.2,0),15.2,10.6,1.4,out,32)
        k.ring('gun',(0,s*65.8,0),11.8,7,1.5,.28,out,28)
        k.ring('brass',(0,s*66.5,0),9.6,7,1.15,.16,out,28)
        screw(k,(0,s*66.8,0),out,7.6,'steel',wash=False,grade=1)
        k.cyl('gun',(-PALM,s*23.6,0),10.45,10.4,1.3,out,28)
        k.cyl('chrome',(-PALM,s*17,0),9.4,2.8,.35,out,24)
        k.cyl('oil',(-PALM,s*29,0),9.13,1.3,.2,out,24)
        screw(k,(-PALM,s*29.5,0),out,5.2,'steel',wash=False)
        # Pilot and return lines, clipped on the outside of the fork. The
        # cheek protects them from the butt when the wrist is fully laid back.
        for z in (-4.,4.):
            path=[(-x,s*y,z) for x,y in [(10,63),(16,68),(27,71),(35,71),
                (45,70),(56,65),(65,54),(72,37),(78,27)]]
            curve=tube_curve(path)
            k.hose('grip' if z<0 else 'oil',curve,2.83,12)
            for j in (4,22,26,28):
                a=curve[j];axis=(curve[j+1]-curve[j-1]).normalized()
                k.ring('brass' if j in (4,28) else 'steel',a,3.35,2.56,
                       4.24 if j in (4,28) else 1.61,.26,Z.rotation_difference(axis),14)
        umbilical(k,s)
    k.done()
    heel(fork)
    pressure_lines(fork)
    palm_boot(yaw,fork,[(f,math.degrees(q.to_euler().y)) for f,_,q in poses_x])

def umbilical(k,s):
    """Corrugated electrical trunk on the sheltered inside of the yoke.
    Kept outside the swept width of the swivel. Smooth ferrules at both ends."""
    path=[(-79,20*s,3*s),(-69,22*s,5*s),(-62,24*s,6*s),(-58,29*s,5*s),
          (-56,36*s,3*s),(-56,43*s,2*s),(-56,50*s,2*s)]
    pts=tube_curve(path,10)
    k.hose('grip',pts,4.56,12)
    for i in range(5,len(pts)-2,3):
        q=Z.rotation_difference((pts[i+1]-pts[i-1]).normalized())
        if i in (5,53):
            k.ring('steel',pts[i],5.81,4.08,4.91,.74,q,20)
        elif 9<i<51:
            k.ring('black' if i!=47 else 'iron',pts[i],5.14,4.15,1.38,.38,q,16)

def squeeze(t,index=0):
    val=0.
    for f,amp in SQUEEZES:
        dt=t-B.T(f)
        val+=amp*B.ramp(dt,-TRIGGER_LEAD,-.001*(3-index))*(1.-B.ramp(dt,.019,.162+.009*index))
    return val

def squeeze_keys(index):
    samples=set(poses)
    for g,_ in SQUEEZES:
        for dt in (-TRIGGER_LEAD,-.018,-.009,.019,.043,.082,.162+.009*index):
            f=B.local(B.SHOT,B.T(g)+dt)
            if 0<=f<=B.N+1:samples.add(f)
    for f in B._times(samples):yield f,squeeze(B.now(f),index)

def close_keys(o,direction,index=0):
    for f,val in squeeze_keys(index):
        o.location=-direction*val*.001
        o.keyframe_insert('location',frame=f)
    B.linear(o)

def cushion(o,index,direction,z):
    """The glue line moves with the shoe. The loaded rubber flares a little
    at the edges, with absolutely no movement on the actual grip surface."""
    o.shape_key_add(name='ARMS_Rest')
    keys=o.data.shape_keys
    keys.name='ARMS_Cushion'+str(index)
    load=o.shape_key_add(name='ARMS_Compressed',from_mix=False)
    for pt in load.data:
        v=pt.co*MM
        r=math.hypot(v.x,v.y)
        if r<GR+.45:continue
        u=min(1.,(r-GR)/(20.1-GR))
        v-=direction*u
        v.z+=(v.z-z)*u*(1-u)*.195
        pt.co=v/MM
    for f,val in squeeze_keys(index):
        load.value=val
        load.keyframe_insert('value',frame=f)
    B.linear(keys)

# little to index. Height, pad width, curl azimuth, drive travel in mm.
DIGITS=((-30,15.4,7.5,1.34),(-11,17.3,3,1.68),(10,18.5,-1,1.84),(36.7,19,-6.5,1.63))
TIP_ROTATION=(4.1,4.72,5.08,3.54)
def conform(k):
    # The actual overgrip has eight subtle flats. Its outside radius
    # reaches GR at the corners, falling by up to .23 mm in between.
    # Bed the elastomer on it, allowing ~20 microns for tape compression.
    # This applies to the INWARD surface of each pad only.
    for i,(x,y,z) in enumerate(k.v):
        r=math.hypot(x,y)*MM
        if abs(r-GR)>.001:continue
        a=atan2(y,x)+rad(HAND_AZIMUTH)
        off=(a%(pi/4))-pi/8
        low=1.64*max(0,1-(z*MM-WRAP_BEGIN)/13.)**1.6
        cut=(GR+low)*(1-.21*(1-cos(pi/8)/cos(off)))-.027
        k.v[i]=(x*cut/r,y*cut/r,z)

def return_drive(k,palm):
    """Two exposed take-up rollers under a sprung strap on the back of
    the glove. The cable tracks and centres follow the closed fist."""
    q=frame(-Y,Z)
    def pt(x,y,h):return V((-40.24-h,-x+2,3+y))
    contour=[(-9,-18),(-7,-21),(5,-21),(9,-17),(9,17),(6,21),(-6,21),(-9,15)]
    k.plate('black',pt(0,0,.07),contour,.67,.22,q)
    # The rear of the wheel is buried in the grease seal of the palm.
    for j,s in enumerate((-1,1)):
        centre=pt(.3,s*12.65,1.3)
        k.cyl('oil',centre,6.5,2.05,.24,q,24)
        k.ring('steel',centre+q@Z*.9,6.17,5.54,.44,.12,q,24)
        wheel=Kit('Fist_Roller'+str(j),palm,centre,q)
        wheel.ring('iron',(0,0,1.29),5.62,1.7,1.28,.26,I,24)
        for a in (0,120,240):
            wheel.cyl('black',polar(3.6,a,1.93),1.18,.29,.13,I,14)
        wheel.cyl('brass',(0,0,1.22),1.78,1.63,.32,I,16)
        wheel.box('oil',(0,0,2.04),(2.7,.69,.18),.06,.12)
        o=wheel.done()
        for f,val in squeeze_keys(1+j):
            o.rotation_quaternion=q@rz(11+j*28-18*s*val)
            o.keyframe_insert('rotation_quaternion',frame=f)
        B.linear(o)
    for u,m in ((-6.27,'steel'),(-4.84,'brass'),(5.79,'steel')):
        k.hose(m,tube_curve([pt(u*.9,-14,1.4),pt(u,-11,1.88),pt(u*.88,1,1.9),
                     pt(u,10,1.9),pt(u*.8,13,1.4)]),.7,8)
    # Low U-shaped retainer covers the moving tendons. Two tiny stakes.
    for u in (-8,8):
        k.box('gun',pt(u,-.75,1),(3,11,2.12),.62,.6,q)
        stop(k,pt(u,-.75,2.23),q,1.42,'brass')
    k.box('ox',pt(0,-.75,2.31),(14,9,1.28),.36,1.3,q)
    k.box('steel',pt(-1,-.75,2.98),(6,1.4,.12),.05,.16,q)

def fist():
    palm=bind('Fist_Pronator','HAND_R',q=rz(HAND_AZIMUTH))
    k=Kit('Fist_Palm',palm)
    k.ring('iron',(0,0,-40.7),28,18,2.4,.6,n=44)
    k.ring('chrome',(0,0,-39.5),26,18,.9,.18,n=44)
    # End the palm behind the fixed hinge pins. The moving little finger
    # can now squeeze without digging into the near edge of the palm.
    k.ring('gun',(0,0,1),31,17,82,1,I,26,(147,69))
    # Support the heel of the hand separately over the flare. A straight
    # loft between the two ends would lift off the middle of the wrap.
    k.lathe('grip',O,[(17.3,-38,.2),(18,-37.3,1),(18,39.3,1),(17.3,40,.4),
            (GR,40),(GR,-34.3),(GR,-36.3),(GR,-38)],I,27,True,(155,50))
    conform(k)
    k.box('gun',(-28,0,1),(13,34,81),2.2,4)
    k.box('ox',(-34,2,2),(10,34,78),2,4)
    k.plate('red',(-37.9,0,2),[(-12,-34),(10,-34),(17,-24),(17,30),(10,39),(-4,39),(-11,32),(-11,7),(-16,2),(-16,-28)],4.8,1.51,YZ,2)
    for z in (-24,31):screw(k,(-40.3,4,z),ry(-90),3.3)
    return_drive(k,palm)
    # Split cap and exposed tendon rollers in the index/thenar notch.
    k.plate('steel',(-27,0,43),[(-6,-10),(-4,-14),(3,-14),(8,-8),(8,14),(-6,14)],4,.8)
    for y in (-7,8): screw(k,(-27,y,45),I,2.5)
    for i in range(3):
        x=-30.8+i*3.4
        k.hose('brass' if i!=1 else 'gun',tube_curve([(x,-16,6),(x-2,-18,23),(x,-19,33),(x+3,-14,40),(x+2,-10,41)]),1.16,8)
    k.done()
    for i in range(N_FINGERS):finger(palm,i,*DIGITS[i])
    thumb(palm)
    yoke()

def finger(palm,i,z,h,a,travel):
    # Two independent contact patches per digit. Worn tips have shiny
    # exposed brass carriers at the return lip of the high-pressure patch.
    k=Kit('Fist_Pads'+str(i),palm)
    for j,d in enumerate((104+a,38+a)):
        t=(h-3)*.5
        bed=[(GR,t),(GR,-t)]
        if i==0:bed.insert(1,(GR,WRAP_BEGIN+13.-z))
        k.lathe('grip' if j==0 else 'oil',(0,0,z),[(20.37,-t,.2),(20.87,.5-t,1),
                (20.87,t-.5,1),(20.37,t,.4)]+bed,I,PAD_SEGMENTS,True,(d-28,56))
        k.ring('iron',(0,0,z),22.6,20.1,h-4,.3,I,14,(d-27,54))
        for border in (-1,1):
            k.ring('black',(0,0,z+border*(h*.5-1.6)),20.1,15.8,.8,.14,I,12,(d-26,52))
        if j==1:
            k.ring('steel',(0,0,z),18.5,GR+.16,h-6,.22,I,5,(d-29.3,1.42))
            k.ring('brass',(0,0,z+h*.5-1.2),17.3,GR+.21,.51,.16,I,15,(d-19,29+i))
    conform(k)
    cushion(k.done(),i,polar(travel,68+a),z)
    # Basal hinge nested inside the backplate.
    k=Kit('Fist_Anchor'+str(i),palm)
    k.cyl('gun',polar(28,138+a*.62,z),7.3,h-1.2,.7,I,20)
    k.cyl('steel',polar(28,138+a*.62,z),5.4,h,.6,I,18)
    stop(k,polar(28,138+a*.62,z+h*.5),I,2.65)
    k.done()
    finger_body=Kit('Fist_Finger'+str(i),palm)
    tip=Kit('Fist_Return'+str(i),palm)
    # Laminate the tendon guides, the drive halves and their removable covers.
    for j,d in enumerate((104+a,38+a,(-34,-33,-31,-28)[i]+a)):
        k=tip if j==2 else finger_body
        width=(25.8,26.7,28)[j]+(0,-.8,.6,.45)[i]
        span=(53,51,(64,62,58,52)[i])[j]
        shell=rz(d)
        k.ring('gun',(0,0,z),32,21.1 if j<2 else 17.3,h-1.6,.8,I,10,(d-span*.5,span))
        for sign in (-1,1):
            k.ring('steel',V((0,0,z+sign*(h*.5-1.5))),32.6,22.8,1.05,.27,I,9,(d-span*.46,span*.92))
        k.box('black',polar(32.3,d,z),(4,width+.6,h-.5),1,3,shell)
        # Replacement index shell wraps the far corner. The short finger
        # retains a darker undercoat on its root plate.
        m={(3,1):'ivory',(0,2):'ivory',(3,0):'transfer',(0,0):'ox',
           (2,2):'red',(1,1):'ox',(0,1):'red'}.get((i,j),'red')
        # Stepped corners on the bend side of each knuckle.
        hh=h*.5-.63; w=width*.5
        cut=[(-w+2.9,-hh),(w-4,-hh),(w,-hh+3.8),(w,hh-2.3),(w-2.4,hh),
             (-w+2,hh),(-w,hh-2),(-w,-hh+2.9)]
        if j==2: nail(k,i,shell,m,d,z,w,hh)
        else:
            k.plate(m,polar(36,d,z),cut,6.9,1.25,shell@YZ,1)
            screw(k,polar(39.42,d,z)+shell@V((0,(-3.1 if j==0 else .6),.2)),shell@ry(90),2.42,'steel')
        if j!=2:
            for side in (1,-1):
                k.box('ox' if m=='red' else 'putty',polar(39.44,d,z+side*1.7)+shell@V((0,6.8,0)),(.27,3.28,.68),.1,.2,shell)
        else:
            k.ring('grip',(0,0,z),18,16.71,h-4,.42,I,23,(d-span*.43,span*.78))
            k.ring('oil',(0,0,z),32.4,23.6,h-3.1,.67,I,6,(d-span*.50-1.3,5))
            for v in (-3,3):
                k.ring('iron',(0,0,z+v),29.5,23.3,1.6,.32,I,6,(d-span*.5-1.92,5))
    if i==3:
        # The lateral faces are exposed on the outboard digit only.
        # Guard the tendons against the steel nose of the thumb.
        for j,d in enumerate((104+a,38+a,(-28)+a)):
            k=tip if j==2 else finger_body
            at=V((0,0,z+h*.5))
            k.ring('blued',at-Z,33.4,19.3,2,.7,I,11,(d-20,40))
            k.ring('mill',at,33.2,20.6,1.25,.37,I,11,(d-18,36))
            k.ring('red' if j==2 else 'ox',at+1.18*Z,34.6,21.5,2.3,.78,I,14,(d-16,32))
            k.ring('turn',at+1.25*Z,21.6,20.11,1.41,.34,I,12,(d-15,30))
            stop(k,at+polar(27.5,d+3.7,2.35),I,2.1,'iron')
    k=finger_body
    for j,d in enumerate((71+a,7+a)):
        p=polar(28.4,d,z)
        k.cyl('iron',p,5.85,h-.25,.43,I,20)
        k.cyl('chrome',p,4.58,h+.45,.45,I,20)
        for n in (-1,1):
            k.ring('brass',p+Z*n*(h*.5-.74),6.1,4.7,.9,.2,I,16)
            k.ring('gun',p+Z*n*2.4,6.04,4,.62,.1,I,16)
        if i==3:
            k.ring('turn',p+Z*(h*.5+.55),6.01,3.57,1.74,.34,I,22)
            k.ring('oil',p+Z*(h*.5+1.24),4.59,2.9,.73,.17,I,19)
            screw(k,p+Z*(h*.5+1.53),I,3.28,'mill',grade=1,wash=False)
        else:screw(k,p+Z*(h*.5+.1),I,2.68,'steel',wash=False)
    o=k.done()
    close_keys(o,polar(travel,68+a),i)
    # Curl the terminal link around its actual distal pin. The index has a
    # shorter throw where the opposing thumb stops it against the handle.
    centre=polar(28.4,7+a,z)
    tip.v=[tuple(V(x)-centre/MM) for x in tip.v]
    tip.parent=o;tip.p=centre
    end=tip.done()
    for f,val in squeeze_keys(i):
        end.rotation_quaternion=rz(-TIP_ROTATION[i]*val)
        end.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(end)

def nail(k,i,shell,m,d,z,w,h):
    """Rolled replaceable end plates, with the fastener set in the dry
    end, deeper wear on the projecting lip, and a fresh primer repair."""
    state=rng.getstate();rng.seed(127+i*4)
    w*= (.8,.91,.96,1.0)[i]
    hh=h-(1.88 if i in (1,2) else 1.44)
    q=shell@YZ
    def pt(x,y,r):return polar(r,d,z)+q@V((x,y,0))
    # Stagger the projections so the little finger peels back slightly.
    r=(38.3,39.72,41.42,40.52)[i]
    contour=[(-w+4,-hh),(w-2,-hh),(w,-hh+2.1),(w,hh-1.5),(w-2,hh),(-w+4,hh),(-w,hh-3.5),(-w,-hh+3)]
    k.plate('mill',pt(0,0,33.95),contour,2.64,.84,q)
    k.plate('blued',pt(0,0,35.36),contour,1.53,.46,q)
    k.box('mill',pt(-1,hh+.19,r-2.64),(w*1.42,1.47,2.15),.56,.67,q)
    a=len(k.v)
    k.plate(m,pt(0,0,(34.7+r)/2),contour,r-34.7,1.73,q,1.)
    for ix in range(a,len(k.w)):
        x,y,_=q.inverted()@V(k.v[ix])*MM
        if x< -w*.57:k.w[ix]*=rng.uniform(1.22,1.86)
    # Struck tip. Part of the rubbed strip has gone clear to silver.
    if i in (1,2,3):
        torn_patch(k,'ivory' if i==3 else 'transfer',pt(-w+6,0,r+.057),q,
           [(-2,-hh+1.2),(3,-hh+1),(3.7,hh-2),(.9,hh-1.35),(-2.4,hh-2.2)],.95,.36)
    if i==2:
        trail(k,'steel',pt(-6,-1,r+.13),q,8,1.3,23,.69)
    if i==0:
        torn_patch(k,'putty',pt(0,0,r+.05),q,
             [(-6,-4),(4,-4),(6,-1),(4,2),(0,4),(-5,3)],1,.44)
    if i==2:
        # A die-struck chamfer leaves a visible lip beside the torqued pin.
        k.plate('gun',pt(4,.51,r+.08),[(-4.6,-2.3),(-2.4,-4.25),(2.1,-4.25),(4.1,-2.11),
                  (4.1,3.1),(2.5,4.15),(-2.4,4.15),(-4.6,2.5)],.71,.27,q)
    p=pt(4 if i>0 else 2,.51,r+(.43 if i==2 else -.04))
    screw(k,p,q,3.13 if i!=0 else 2.65,'turn' if i==2 else 'steel',grade=i==1)
    rng.setstate(state)

def abductor(k):
    """Support for the base of the thumb. Spring return and a travel
    witness under a split oil guard. The arc follows the rotary bore."""
    state=rng.getstate();rng.seed(72)
    # Leave the finger return side of the actuator open.
    k.ring('blued',(0,0,-12),35.7,22.4,49.7,1.16,I,22,(-138,48))
    k.ring('iron',(0,0,-28),37.21,21.8,18.1,1.62,I,20,(-133,43))
    k.ring('mill',(0,0,-35),37.5,21.41,2.1,.56,I,20,(-135,44))
    k.ring('oil',(0,0,-37.6),31.4,21.2,2,.36,I,20,(-135,44))
    a=-123
    q=rz(a)@YZ
    def pt(x,y,d):return polar(d,a,-11)+q@V((x,y,0))
    shield=[(-10,-19),(-5,-24),(8,-24),(13,-17),(12,8),(7,21),(-6,21),(-11,14)]
    k.plate('iron',pt(0,0,34.7),shield,5.2,1.33,q)
    k.plate('gun',pt(0,0,37.8),shield,2.7,.87,q)
    k.plate('red',pt(0,0,39.63),[(x*.91,y*.97) for x,y in shield],3.84,1.38,q)
    # Inspect the pivot through the top of the swing. One replaced bolt
    # has a split rust-red torque mark across the head.
    p=pt(-.13,10,41.45)
    k.cyl('oil',p,8.61,1.4,.35,q,24)
    k.ring('turn',p+.68*(q@Z),7.91,5.53,1.8,.34,q,20)
    k.ring('iron',p+.75*(q@Z),5.4,4.43,1.4,.42,q,16)
    screw(k,p+1.41*(q@Z),q,4.33,'blued',grade=1)
    trail(k,'ox',pt(5.55,10,43.31),q,5.8,1.5,3,.43)
    stop(k,pt(-1.23,-16.32,41.45),q,2.15,'mill')
    rubbed(k,pt(7.42,-8,41.64),q,17,1.74,92)
    # Taut tendon laid into the open side, captured under two fairleads.
    c=polar(31,-89,-8)
    k.cyl('gun',c,4.54,37,.81,I,16)
    k.cyl('turn',c,4.83,22,.4,I,20)
    helix(k,c,I,4.8,21,.79,6,'iron',16)
    for i in (-1,1):
        k.cyl('iron',c+Z*i*13,5.94,4.67,.41,I,14)
        k.ring('brass',c+Z*i*11.33,6.1,5.2,1,.23,I,14)
    rng.setstate(state)

def thumb(palm):
    # The abductor bears against the handle from the far side of the V.
    # Pin the proximal link in two ears, swivel the end shoe over the
    # curling index, and keep the elastic pad independent of the steel.
    k=Kit('Fist_Thenar',palm)
    abductor(k)
    k.box('iron',(-22,-16,14),(17,13.3,23),2.1,3.43,rz(24))
    k.box('ox',(-23,-20,15),(13,11,22.5),1.7,3,rz(32))
    axle=V((-20,-24,16))
    k.cyl('gun',axle,10.7,17,1.2,ry(90),24)
    for s in (-1,1):
        q=ry(90*s)
        p=axle+X*8.12*s
        k.ring('mill',p,10.88,6.06,2.36,.56,q,24)
        k.ring('oil',p+X*s*1.25,8.24,6.03,1.21,.39,q,20)
        screw(k,p+X*s*1.3,q,5.52,'steel',grade=1)
    k.done()
    # Force taken by the soft pad across a broad arc of the overgrip.
    k=Kit('Fist_ThumbLiner',palm)
    k.ring('grip',(0,0,43.5),21.9,GR,24.7,.64,I,28,(-113,45))
    k.ring('blued',(0,0,43),22,20.27,21,.59,I,19,(-111,41))
    k.ring('mill',(0,0,53.6),19.8,15.4,5.2,.86,I,18,(-68.6,11))
    k.ring('black',(0,0,54),20.2,GR,6.1,.63,I,19,(-68,12))
    conform(k)
    pad=k.done()
    cushion(pad,2,-1.43*Y,44)
    k=Kit('Fist_Thumb',palm,axle)
    hinge=V((-7,-29.2,40.2))
    link=ry(-61)
    k.rod('mill',axle,hinge,6.67)
    k.box('blued',(-13.7,-27.6,28.6),(29,12.4,16.7),2.38,4,link)
    k.box('red',(-14.1,-31.2,28.8),(26.5,11.6,18.9),2.82,4,link)
    k.box('ox',(-14.5,-36.54,29.6),(16.4,2.38,9),.92,2.1,link)
    k.box('mill',(-14.5,-37.75,29.6),(10.6,.88,3.3),.29,.7,link)
    k.cyl('blued',hinge,8.62,15.2,1.1,rx(90),24)
    k.ring('turn',hinge-7.6*Y,7.45,4.96,2.18,.36,rx(90),24)
    screw(k,hinge-8.71*Y,rx(90),4.75,'iron',grade=1)
    # Long rolled upper face and rounded nose extending over the index.
    tail=[(-15,-31),(-14,-24),(-9,-20),(7,-20),(12,-23),
          (12,-30),(5,-35),(-9,-35)]
    shape=[(-16,-31),(-14,-24),(-9,-19.52),(9,-19.52),(15,-23),
           (16,-29),(11,-34),(5,-37),(-9,-37)]
    k.plate('iron',(0,0,45.12),[(-15,-31),(-14,-24),(-9,-20),(3.2,-20),
             (5.4,-23),(5.4,-30),(3,-35),(-9,-35)],9.7,1.49)
    k.plate('gun',(0,0,50.66),shape,4.12,1.26)
    k.plate('turn',(0,0,52.39),tail,1.54,.47)
    k.plate('ivory',(0,0,56),shape,6.41,2.24,run=1.1)
    k.ring('iron',(-7,-28,59.19),4.09,2.82,.86,.18,n=22)
    screw(k,(-7,-28,59.34),I,2.77,'mill',grade=1)
    # Replacement cap has a primer patch near the corner and a nick in the lip.
    torn_patch(k,'putty',(7,-30,59.29),rz(26),[(-5,-3),(3,-3),(5,0),(3,3),(-2,2)],.86,.47)
    trail(k,'steel',(8,-29,59.42),I,8.21,.96,25,.65)
    torn_patch(k,'ox',(-1,-28.3,59.41),rz(-26),[(-1.21,-5),(1.8,-6),(1.64,5),(-1.3,6)],1.2,.23)
    k.ring('turn',hinge-8.4*Y,7.64,6.13,1.24,.22,rx(90),20)
    # All hard parts turn on their pin. At 43 mm the pressure stroke
    # produces 1.43 mm travel normal to the pad, falling to zero at root.
    k.v=[tuple(V(v)-axle/MM) for v in k.v]
    body=k.done()
    for f,val in squeeze_keys(2):
        body.rotation_quaternion=rx(-3.05*val)
        body.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(body)

# Free tool. Three nested fingers and one broad opposing thumb, all cream.
# The lead knuckle opens before take-off. The outer finger closes last.
CLAW_SHAPE=((1,-35,57,43),(2,0,62,45),(0,35,52,41),(3,14,53,39))
CLAW_OPEN=((1,.28),(114,.39),(144,.45),(165,.71),(179,.17),(187,.33),(202,.5),
    (220,.76),(229,.05),(239,.29),(259,.32),(277,.29),(285,.1),(299,.3),
    (321,.85),(343,1.),(363,.91),(385,.76),(408,.49),(425,.01),
    (500,.09),(506,.21),(547,.36),(560,.24),(585,.56),(598,.94),
    (610,.89),(616,.6),(629,.85),(651,.74),(675,.44),(688,.31),(703,.12),(720,.28))
CLAW_ROLL=((1,-7),(138,-5),(159,-18),(181,5),(204,-6),(223,-8),(238,6),
    (278,-10),(303,-7),(321,24),(345,53),(365,59),(386,44),(407,4),
    (425,-13),(503,-7),(523,6),(554,2),(590,-9),(602,-13),(615,-6),
    (636,13),(655,9),(677,-12),(703,2),(716,4),(720,3))
def claw():
    hub=bind('Claw_Roll','HAND_L')
    for f,t in action_times():
        hub.rotation_quaternion=rx(B.track(CLAW_ROLL,t)[0])
        hub.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(hub)
    k=Kit('Claw_Base',hub)
    # Cup bored to match the wrist ball. The drive shaft can roll inside
    # the silver ferrule without the back face sweeping through the ball.
    bowl=[(sqrt(18.72**2-z*z),z) for z in (18.7,18.5,18,17,16,15,14,13,12,11,10,9,8)]
    k.lathe('gun',(-PALM,0,0),[(21,8,.5),(23,10,1),(23,53,.6),(20,56),(1,56)]+bowl,
            ry(90),36,ring=True)
    k.ring('steel',(-59,0,0),25,22,11,1.21,ry(90),36)
    k.ring('oil',(-52,0,0),25.4,21,2,.33,ry(90))
    k.ring('brass',(-49,0,0),24.5,21,1.62,.26,ry(90))
    k.box('iron',(-10,0,0),(60,107,63),6,14)
    k.plate('gun',(-9,0,0),[(-33,-24),(-20,-36),(13,-36),(28,-18),(32,17),(21,33),(-21,34),(-32,19)],103,4,XZ,5)
    k.box('ox',(-15,0,27),(61,116,26),4,12)
    k.box('red',(-12,0,37),(55,108,18),3,8,run=4)
    k.box('gun',(-10,0,46),(36,60,1.4),.5,6)
    for j in range(5):k.box('iron',(-10,11*j-22,47),(30,5.8,3.1),.65,1.2)
    for y in [-42,42]:
        screw(k,(-13,y,46),I,4,'iron')
        k.rod('gun',(-29,y,-22),(13,y,-27),9)
    k.box('red',(-14,-10,-29),(53,91,16),3.2,8)
    k.box('black',(22,-4,1),(7.4,85,29),2,1)
    for y in (-30,-18,-6,6,18,30):
        k.box('grip',(26,y,1),(3,8,23),1,1.1)
    for i in (-1,1):
        k.box('ox',(-6,i*53,1),(45,8,43),2,3)
        k.cyl('oil',(-6,i*57,1),16,3,.5,rx(90),22)
        k.cyl('iron',(-6,i*59,1),13,6,1,rx(90),22)
        screw(k,(-6,i*62,1),rx(-90*i),7,'steel',grade=1)
    for rank,(id,y,L,D) in enumerate(CLAW_SHAPE):
        opp=rank==N_CLAW_DIGITS-1;a=-1 if opp else 1
        x=15 if opp else 22
        z=35*a
        k.box('gun',(x-7,y,z),(24,33 if opp else 29,26),3.4,4)
        for j in [-1,1]:
            k.cyl('steel',(x,y+j*(16 if opp else 14),z),14,4,1.22,rx(90),20)
            stop(k,(x,y+j*(18 if opp else 16),z),rx(-90*j),5)
        talon(hub,rank,id,L,D,(x,y,z),a)
    k.done()
def talon(hub,rank,id,L,D,p,s):
    name='Claw_'+('Thumb' if s<0 else 'Finger'+str(rank+1))
    root=bind(name+'_Curl',hub,p=p)
    tip=bind(name+'_Second',root,p=(L,0,0))
    k=Kit(name+'_Link',root)
    breadth=25.7 if s<0 else 22
    k.cyl('iron',O,14,breadth+1,1.33,rx(90),20)
    k.box('gun',(L*.5,0,0),(L,breadth-6,16),2.4,6)
    k.box('ivory',(L*.5+.26,0,s*1.8),(L-12,breadth,21),3.2,5,run=1.2)
    for i in (-1,1):
        k.cyl('iron',(L,(breadth/2-2)*i,0),11.7,5,1,rx(90),20)
        k.cyl('steel',(L,(breadth/2+1)*i,0),7.8,2.4,.46,rx(90),20)
        stop(k,(L,(breadth/2+2.2)*i,0),rx(-90*i),4.3,'gun')
    k.box('black',(L*.5,0,-s*9.8),(L-24,breadth-4,4),1,3)
    k.box('iron',(L*.5,0,s*12.3),(L*.35,5,1.28),.52,1.6)
    for end in (-1,1):
        stop(k,(L*.5+end*(L*.5-12),0,s*12.24),rx(90*(1-s)),2.17,'gun')
    k.done()
    k=Kit(name+'_Bite',tip)
    k.cyl('gun',O,10.2,breadth-9,1.1,rx(90),22)
    k.plate('ivory',O,[(2,-7*s),(10,-11*s),(D-9,-11*s),(D,-7*s),
                       (D,4*s),(D-11,10*s),(8,10*s),(2,6*s)],breadth-2,2.14,XZ,1.5)
    if rank==2:
        torn_patch(k,'putty',(D*.54,0,10.1),I,[(-8,7),(-10,3),(-7,-6),(4,-7),(8,-4),(9,5),(4,6)],.87,.71)
        trail(k,'iron',(D*.5,2,10.25),I,12,.54,24)
    k.box('black',(D-17,0,-s*10.54),(24,breadth-5,5),1.3,2.15)
    for j in range(4):
        k.box('grip',(D-26+6*j,0,-s*13.28),(3.4,breadth-6,2.2),.6,.6)
    stop(k,(D-19,0,10*s),rx(90*(1-s)),2.94,'iron')
    k.done()
    for f,t in action_times():
        u=B.track(CLAW_OPEN,t-.009*id)[0]
        v=B.track(CLAW_OPEN,t-.009*id-.026)[0]
        yaw=(rank-1)*(2.3+3.7*u) if s==1 else -7+1.4*u
        a=-8.7-26*u+(.85*id if s==1 else -3)
        b=30.-17.7*v+(1.7*id if s==1 else 5)
        root.rotation_quaternion=rz(yaw)@ry(s*a)
        tip.rotation_quaternion=ry(s*b)
        root.keyframe_insert('rotation_quaternion',frame=f)
        tip.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(root);B.linear(tip)

def shared_poses():
    """Preserve all lead knots. Sample the overlap of smash and replay on
    a common story-time grid too, including compression and recoil. These
    samples affect only local joints. The rig and the racket are untouched."""
    table=B.rig_poses(B.RED)
    if B.SHOT in ('S5','S6'):
        samples=set(table)
        for j in range(-44,46):
            t=B.SMASH+j/REPLAY_RATE
            f=B.local(B.SHOT,t)
            if 0<f<B.N+1 and all(abs(u-f)>.011 for u in samples):
                table[f]=B.pose(B.RED,t)
    return dict(sorted(table.items()))

def action_times():
    for f in poses:yield f,B.now(f)

def build():
    global C,M,rng,poses,lag
    C=B.collection('ARMS');M={};rng=random.Random(SEED)
    poses=shared_poses()
    paints()
    lag=trailing_motion()
    for side,s in SIDES:
        axle(side,s)
        pauldron(side,s)
        upper_arm(side,s)
        elbow(side,s)
        forearm(side,s)
        wrist(side,s)
    fist()
    claw()
    poses=None;lag=None
