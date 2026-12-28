"""A fine printed day dress. The starting pattern is the CC0 Toigo shift.
The yoke, gathers, raised bindings, flutter sleeves and print belong to Lucia.
Local space: x left, -y forward. All lengths in m.
"""
import math,random
from math import cos,sin,pi,sqrt,exp,radians as rad
import numpy as np
import bpy
from mathutils import Vector as V,Matrix, kdtree
import base as B

SEED=21672
BUTTONS=6
SPRIG_TILE=.214
SPRIG_SIZE=.030
PREFIX='TEAL_'
TAU=2*pi
WAIST=1.032
# Press of the inner bicep on the soft bodice through the underarm.
# Separate from the general pull of the reaching hand.
PRESS=[(236,.11),(252,.18),(256,.69),(260,.84),(263,.46),(266,.38),
       (271,.51),(275,.49),(283,0.),(326,0.),(343,.13),(350,.48),
       (353,.44),(360,.13),(383,.11),(396,.21),(402,.16),
       (424,.17),(430,.44),(435,.24),(441,.59),(445,.43),(450,.75),
       (458,.93),(461,1.),(465,.58),(470,.24),(479,.17),(490,.15),
       (510,.07),(527,.0),(555,.14)]
BIAS=[(236,.06),(256,.07),(265,.38),(275,.21),(284,.89),(295,1),(317,.9),(326,.72),(340,.08),(352,.24),(438,.03),(468,.1),(486,.18),(505,.05)]
def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
def ramp(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3-2*t)
def simple(name,tint,rough=.65,sheen=.11):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=rgb(tint)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Sheen Weight'].default_value=sheen
    m.diffuse_color=rgb(tint)
    return m

def sprig_print():
    # A block repeat with alternately facing branches and somewhat worn pigment.
    dim=1024
    k=dim/SPRIG_TILE
    canvas=np.zeros((dim,dim),np.float32)
    rnd=random.Random(SEED)
    u=rnd.uniform
    for i in range(5):
        for j in range(5):
            angle=rad(u(-60,60)+(180 if (i+2*j)%3==0 else 0))
            c=cos(angle);s=sin(angle)
            ox=round(dim*((j+.5*(i%2)+u(-.2,.2))/5))
            oy=round(dim*((i+u(-.16,.16))/5))
            d=np.arange(-101,102)
            x,y=np.meshgrid(d/k,d/k)
            xx,yy=c*x+s*y,c*y-s*x
            xx+=.00018*np.sin(850*yy+i)+.0001*np.sin(3100*xx)
            length=SPRIG_SIZE*u(.78,1.1)
            bend=u(-.16,.16)
            def stem(y):return bend*(y+.008)**2/.023 + .00035*np.sin((y+.005)*230)
            base=-length*.48
            top=length*.24
            def ink(d):return np.clip(.5-d*k,0.,1.)
            stamp=.73*ink(abs(xx-stem(yy))-(.00042-.013*yy))*ink(np.maximum(base-yy,yy-top))
            for h in range(7):
                t=.10+h*.146
                if h==6:t=1
                origin=base+(top-base)*t
                a=rad(u(38,67)*(1 if h%2 else -1)) if h<6 else bend
                ll=u(.007,.0105)*(1.06-.15*t)
                w=u(.00105,.00225)
                X=xx-stem(origin);Y=yy-origin
                l=(cos(a)*Y+sin(a)*X)/ll
                v=cos(a)*X-sin(a)*Y
                v+=u(-1,1)*.0011*(4*l*(1-l))
                dist=abs(v)-w*np.clip(4*l*(1-l),0.,1.)**.84
                leaf=ink(np.maximum(dist,np.maximum(-l,l-1)*ll))*(u(.70,.97)+.1*np.tanh(v/.0003))
                leaf*=1-.38*ink(abs(v)+np.maximum(l-.77,0)*ll-.00016)
                stamp=np.maximum(stamp,leaf)
            take=np.ix_((oy+d)%dim,(ox+d)%dim)
            canvas[take]=np.maximum(canvas[take],stamp)
    img=bpy.data.images.new(PREFIX+'Serigraph',width=dim,height=dim,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((dim,dim,4),np.float32)
    rgba[:,:,:3]=canvas[:,:,None]
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img

def challis():
    mat=simple('Sea_glass_print','2F6670',.81,.092)
    tree=mat.node_tree
    n,l=tree.nodes,tree.links
    p=n.get('Principled BSDF')
    def node(t):return n.new('ShaderNode'+t)
    uv=node('UVMap');uv.uv_map='hk_metric'
    img=node('TexImage');img.image=sprig_print();img.interpolation='Linear'
    def scale(coord,x):
        m=node('VectorMath');m.operation='SCALE'
        l.new(coord,m.inputs[0]);m.inputs['Scale'].default_value=x
        return m.outputs[0]
    def grain(freq):
        t=node('TexNoise');t.inputs['Scale'].default_value=freq
        t.inputs['Detail'].default_value=3.5
        l.new(uv.outputs[0],t.inputs[0])
        return t.outputs['Fac']
    l.new(scale(uv.outputs[0],1/SPRIG_TILE),img.inputs[0])
    def mix(a,b,fac,kind='MIX'):
        m=node('MixRGB');m.blend_type=kind
        for sock,value in zip(m.inputs,[fac,a,b]):
            if hasattr(value,'is_linked'):l.new(value,sock)
            else:sock.default_value=value
        return m.outputs[0]
    p.inputs['Specular IOR Level'].default_value=.244
    g=grain(710)
    col=mix(rgb('2C636F'),rgb('5E9AA0'),img.outputs[0])
    col=mix(col,grain(28),.52,'OVERLAY')
    col=mix(col,g,.46,'OVERLAY')
    l.new(col,p.inputs['Base Color'])
    threads=[]
    for axis in 'XY':
        w=node('TexWave');w.bands_direction=axis
        w.inputs['Scale'].default_value=760 if axis=='X' else 675
        w.inputs['Distortion'].default_value=.72
        w.inputs['Detail Scale'].default_value=155
        l.new(uv.outputs[0],w.inputs[0])
        threads.append(w.outputs['Fac'])
    height=mix(mix(mix(*threads,.5),g,.55),grain(190),.28)
    b=node('Bump');b.inputs['Distance'].default_value=.00046;b.inputs['Strength'].default_value=.57
    l.new(height,b.inputs['Height']);l.new(b.outputs[0],p.inputs['Normal'])
    # Soft backlight showing through a crushed single layer.
    trans=node('BsdfTranslucent');l.new(col,trans.inputs[0])
    comb=node('MixShader');comb.inputs[0].default_value=.13
    l.new(p.outputs[0],comb.inputs[1]);l.new(trans.outputs[0],comb.inputs[2])
    l.new(comb.outputs[0],n.get('Material Output').inputs['Surface'])
    return mat

def groups(src,i):
    return {src.vertex_groups[x.group].name:x.weight for x in src.data.vertices[i].groups if x.weight>.0001}

class Detail:
    """Small sewn pieces with the same bone influences as their anchor on the pattern."""
    def __init__(self,arm,coll,name,mats):
        self.arm=arm
        self.coll=coll
        self.name=PREFIX+name
        self.mats=mats
        self.pts=[];self.infl=[];self.faces=[];self.mi=[];self.uv=[]
    def point(self,p,wt,uv=(0,0)):
        self.pts.append(tuple(p));self.infl.append(wt);self.uv.append(uv)
        return len(self.pts)-1
    def strip(self,prev,row,m=0,close=True,rev=False):
        for j in range(0 if close else 1,len(row)):
            f=(prev[j-1],prev[j],row[j],row[j-1])
            self.faces.append(f[::-1] if rev else f)
            self.mi.append(m)
    def cord(self,path,r,m=0,cyclic=False,sides=6):
        rows=[]
        for i,(p,w) in enumerate(path):
            a=path[i-1 if cyclic else max(0,i-1)][0]
            b=path[(i+1)%len(path) if cyclic else min(i+1,len(path)-1)][0]
            t=(V(b)-V(a)).normalized()
            if not i:N=t.orthogonal().normalized()
            else:N=(N-t*t.dot(N)).normalized()
            M=t.cross(N)
            row=[]
            for j in range(sides):
                u=TAU*j/sides
                row.append(self.point(V(p)+(cos(u)*N+sin(u)*M)*r,w))
            rows.append(row)
        for i in range(0 if cyclic else 1,len(rows)):
            self.strip(rows[i-1],rows[i],m)
    def done(self,sub=0,uv=False):
        m=bpy.data.meshes.new(self.name);m.from_pydata(self.pts,[],self.faces);m.update()
        o=bpy.data.objects.new(self.name,m);self.coll.objects.link(o)
        for mat in self.mats:m.materials.append(mat)
        for f,idx in zip(m.polygons,self.mi):f.use_smooth=True;f.material_index=idx
        if uv:
            layer=m.uv_layers.new(name='hk_metric')
            for p in m.polygons:
                us=[self.uv[i][0] for i in p.vertices]
                for idx,i in zip(p.loop_indices,p.vertices):
                    u,v=self.uv[i]
                    if max(us)-min(us)>.21 and u<.14:u+=.48
                    layer.uv[idx].vector=(u,v)
        gs={}
        for i,wts in enumerate(self.infl):
            for k,w in wts.items():
                if k not in gs:gs[k]=o.vertex_groups.new(name=k)
                gs[k].add([i],w,'REPLACE')
        o.parent=self.arm
        md=o.modifiers.new('Cut_on_bias','ARMATURE');md.object=self.arm
        if sub:
            md=o.modifiers.new('Laundered','SUBSURF')
            md.levels=0;md.render_levels=sub
        return o

def boundary(co,mesh):
    from collections import Counter
    edges=Counter(e for p in mesh.polygons for e in p.edge_keys)
    nbr={}
    for (a,b),k in edges.items():
        if k==1:
            nbr.setdefault(a,[]).append(b);nbr.setdefault(b,[]).append(a)
    seen=set()
    loops={}
    for i in sorted(nbr):
        if i in seen:continue
        loop=[]
        while i not in seen:
            loop.append(i);seen.add(i)
            i=next((j for j in nbr[i] if j not in seen),i)
        center=co[loop].mean(0)
        kind='L' if center[0]>.12 else 'R' if center[0]<-.12 else 'hem' if center[2]<.7 else 'neck'
        loops[kind]=loop
    return loops

def fit(dress):
    # Gather into the waist, lower the neck to a slightly stretched V.
    m=dress.data
    co=np.asarray([v.co[:] for v in m.vertices])
    loops=boundary(co,m)
    reach=[];swing=[];press=[]
    for i,(x,y,z) in enumerate(co):
        t=math.atan2(x,-y-.034)
        a=abs(x)
        # below the waist, fuller than the pattern with varying pinches
        d=WAIST-z
        skirt=ramp(-.003,.043,d)
        width=ramp(.05,.54,d)
        wind=ramp(.045,.53,d)
        w=t*15+.46*sin(4*t+.5)+.82*sin(t*7+1)+.5*sin(35*d+6*t)*exp(-12*max(0,d))
        folds=.56*sin(w+.65*sin(d*9+t*4))+.35*sin(19*t-2*d)+.19*sin(26*t+.25-6*d)
        gather=(.010+.015*width)*folds*skirt+.005*skirt*(.4+.6*sin(23*t+17*d))*exp(-7*max(0,d))
        slack=.004*sin(5*t+13*z)+.003*sin(3*t-9*z)
        # high-frequency folds compressed into the waist. Keep the middle placket smooth.
        ruche=ramp(1.016,1.059,z)*ramp(1.226,1.075,z)*ramp(.009,.073,a)
        ripple=.0071*ruche*(sin(138*z+2.3*cos(4*t+z*9)+t)+.63*sin(93*z-8*t))
        # soft ridges at the shoulder
        top=ramp(1.21,1.36,z)*ramp(.045,.103,a)
        crinkle=.0036*top*(sin(170*x+64*y)+.64*sin(151*x-83*z))
        crinkle+=.0056*ramp(.034,.087,a)*ramp(1.215,1.37,z)
        disp=slack*.67+gather+ripple+crinkle+width*.058+skirt*.013
        x+=sin(t)*disp;y-=cos(t)*disp
        z-=.076*width+wind*.007*sin(7*t+.3)
        if y<-.05 and z>1.15:
            v=ramp(1.15,1.312,z)*ramp(.097,.0,a)
            dz=.028*exp(-a*37)*v
            z-=dz
            y-=dz*.66+.003*ramp(1.23,1.318,z)*ramp(.094,.060,a)
        if y<-.085 and z>1.038:
            # Slight draw at alternate buttons, including the first
            # fastening above the waist. Tension varies along the tape.
            y+=sum(d*exp(-((z-k-.078*x)/.011)**2-(x/.025)**2)
                   for k,d in ((1.095,.0021),(1.188,.0028),(1.278,.0023)))
        # Slack across the high waist and folds radiating from the sleeve.
        # The centre front bridges the bust instead of tracing the two cups.
        front=ramp(-.068,-.126,y)
        drape=front*ramp(1.004,1.139,z)*ramp(1.324,1.239,z)
        y-=drape*(.009*ramp(.087,.012,a)+.006*ramp(1.255,1.148,z))
        taut=ramp(1.091,1.193,z)*ramp(1.381,1.284,z)*ramp(.015,.092,a)
        fan=173*(z-.74*a)+1.12*sin(48*a+11*z)+sin(20*z+2*t)+.5*sin(9*t)
        bias=taut*(.0045*sin(fan)+.0023*sin(1.56*fan+t*3))
        y-=front*(bias+.003*taut)
        y-=.0032*ruche*front*(.71+sin(193*z+11*t+.45*sin(t*6)))
        r=ramp(-.085,.119,x)*ramp(.94,1.2,z)*ramp(1.414,1.285,z)
        tension=r*(sin(136*(z-x*.68)+2*sin(t*5))+.4*sin(280*(z-x*.56)))
        z+=.0017*sin(9*x+4*z)*ramp(.93,1.18,z)
        z+=.0056*exp(-((x+.113)/.036)**2-((y+.026)/.044)**2-((z-1.411)/.032)**2)
        # Release extra fullness over the raised left knee in the turn.
        x+=.024*wind*ramp(.1,.21,x)*ramp(.08,-.009,y)
        co[i]=x,y,z
        # Ease the side seam in under the upper arm. The displaced
        # fabric forms a short diagonal ridge toward the button stand.
        area=ramp(.070,.132,x)*ramp(1.35,1.25,z)*ramp(1.104,1.197,z)
        compressed=area*exp(-((y+.131)/.066)**2-((z-1.221)/.077)**2)
        compressed+=.59*area*exp(-((y+.074)/.041)**2-((z-1.242)/.053)**2)
        compressed+=.56*area*exp(-((y+.043)/.032)**2-((z-1.248)/.033)**2)
        pleat=area*sin(147*z-53*y)*exp(-((y+.165)/.031)**2)
        press.append((-.0191*compressed+.0034*pleat,.009*compressed-.0047*pleat,.0027*compressed))
        reach.append((.0015*tension,-.0038*cos(t)*tension,.014*r+.0017*tension))
        swing.append(((-y-.03)*.18*wind+.036*wind,x*.18*wind+.008*wind,.009*sin(3*t)*wind))
    m.vertices.foreach_set('co',co.astype(np.float32).ravel())
    m.update()
    # use cloth coordinates continuous down CF and around sides
    layer=m.uv_layers.get('hk_metric')
    for poly in m.polygons:
        angles=[math.atan2(co[i,0],-co[i,1]-.038) for i in poly.vertices]
        for idx,i,t in zip(poly.loop_indices,poly.vertices,angles):
            x,y,z=co[i]
            if max(angles)-min(angles)>pi and t<0:t+=TAU
            u=t*(.147+.038*ramp(1.08,.85,z)+.048*ramp(.82,.42,z))
            if abs(x)<.129 and z>1.1 and y<-.034:
                v=ramp(.063,.128,abs(x))
                u=(1-v)*x+v*u
            layer.uv[idx].vector=(u,z+.01*sin(5*t+z))
    dress.shape_key_add(name='Basis')
    for name,shape,track in [
      ('Bias_pull',reach,BIAS),
      ('Underarm',press,PRESS),
      ('Hem_lag',swing,[(236,0),(262,.12),(275,-.08),(285,.12),(298,-.1),(321,.04),(345,-.39),(358,.18),(382,-.06),(401,.03),(427,-.06),(446,.13),(455,-.21),(471,-.84),(484,.43),(499,-.21),(521,.17),(540,-.09),(578,.09),(616,-.05),(658,.06),(706,-.08),(721,0)])]:
        k=dress.shape_key_add(name=name);k.slider_min=-1
        k.data.foreach_set('co',(co+np.asarray(shape)).astype(np.float32).ravel())
        for f,g in B.frames():
            k.value=B.at(track,g)[0];k.keyframe_insert('value',frame=f)
    return co,loops

def inherit_drape(ob,dress,co):
    src=dress.data.shape_keys
    tree=kdtree.KDTree(len(co))
    for i,p in enumerate(co):tree.insert(p,i)
    tree.balance()
    ob.shape_key_add(name='Basis')
    sk=src.key_blocks
    maps=[]
    for v in ob.data.vertices:
        L=tree.find_n(v.co,4);wt=[1/(.000022+r*r) for _,_,r in L]
        maps.append([(i,w/sum(wt)) for (_,i,r),w in zip(L,wt)])
    for key in list(sk)[1:]:
        k=ob.shape_key_add(name=key.name);k.slider_min=-1
        final=[]
        for v,mp in zip(ob.data.vertices,maps):
            dc=sum([(key.data[i].co-sk[0].data[i].co)*w for i,w in mp],V((0,0,0)))
            final.extend(v.co+dc)
        k.data.foreach_set('co',final)
    ob.data.shape_keys.animation_data_create().action=src.animation_data.action

def polish(mat,variation):
    """Subtle swirls of end grain exposed inside the shallow dished face."""
    tree=mat.node_tree
    make=tree.nodes.new;link=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    tex=make('ShaderNodeTexCoord')
    vec=make('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(12.,4.,4.2)
    link(tex.outputs['Generated'],vec.inputs[0])
    grain=make('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=20.
    grain.inputs['Detail'].default_value=3
    grain.inputs['Distortion'].default_value=.88
    link(vec.outputs[0],grain.inputs['Vector'])
    m=make('ShaderNodeMapRange')
    m.inputs['From Min'].default_value=.28
    m.inputs['From Max'].default_value=.73
    m.inputs['To Min'].default_value=1.-variation
    m.inputs['To Max'].default_value=1.+variation
    link(grain.outputs[0],m.inputs['Value'])
    col=make('ShaderNodeMixRGB');col.blend_type='MULTIPLY'
    col.inputs[0].default_value=1.
    col.inputs[1].default_value=p.inputs['Base Color'].default_value
    link(m.outputs[0],col.inputs[2])
    link(col.outputs[0],p.inputs['Base Color'])
    bump=make('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.27
    bump.inputs['Distance'].default_value=.000061
    link(grain.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    p.inputs['Coat Weight'].default_value=.18
    p.inputs['Coat Roughness'].default_value=.24

def topstitch(detail,row,rnd,slot):
    """The thread puckers where it passes through the folded tape."""
    # Place by distance, not vertex number. A stitch passes through the
    # surface at both ends and carries tension over the intervening span.
    steps=np.cumsum([0.]+[(a[0]-b[0]).length for a,b in zip(row,row[1:])])
    n=round(steps[-1]/.00332)
    def sample(t):
        j=max(0,min(len(steps)-2,np.searchsorted(steps,t)-1))
        r=(t-steps[j])/max(1e-6,steps[j+1]-steps[j])
        a,w=row[j];b,x=row[j+1]
        return a.lerp(b,r),{key:w.get(key,0.)*(1-r)+x.get(key,0.)*r for key in set(w)|set(x)}
    for i in range(n):
        a,b,m=(sample((i+j)*steps[-1]/n) for j in (.07,.94,.47))
        u=(b[0]-a[0]).normalized()
        normal=V((0.,-u.z,u.y)).normalized()
        slip=V((rnd.uniform(-.00023,.00023),0,0))
        thread=[(p+slip+normal*d,w) for (p,w),d in zip((a,m,b),(-.00009,.00039,-.00013))]
        detail.cord(thread,.000219,slot,False,4)

def fittings(arm,coll,dress,co,loops,pipe,stitch,waistband):
    button=simple('Polished_olivewood','906446',.34,.0)
    dark=simple('Replaced_button','622F21',.42,.0)
    polish(button,.416)
    polish(dark,.34)
    thread=simple('Faded_topstitch','668B88',.63,.29)
    cavity=simple('Buttonhole','291912',.85,.0)
    detail=Detail(arm,coll,'Piping_and_buttons',[pipe,stitch,button,dark,cavity,waistband,thread])
    W=lambda i:groups(dress,i)
    neck=loops['neck']
    path=[(V(co[i])+V((0,-.0004,.0002)),W(i)) for i in neck]
    detail.cord(path,.0027,0,True,9)
    path2=[]
    for p,w in path:
        near=p.y<-.04
        dr=V((p.x*1.5,p.y+.04,.0 if abs(p.x)>.09 else -.24)).normalized()
        path2.append((p+dr*.0031,w))
    detail.cord(path2,.00058,1,True,5)
    # Keep the placket covered from all viewing angles.
    l=[i for i,(x,y,z) in enumerate(co) if abs(x)<.005 and y<-.068 and WAIST-.024<z<1.301]
    l.sort(key=lambda i:co[i,2])
    l=[i for j,i in enumerate(l) if j==0 or co[i,2]-co[l[j-1],2]>.0012]
    def placket(z):
        above=next((j for j,k in enumerate(l) if co[k,2]>=z),len(l)-1)
        a,b=l[max(0,above-1)],l[above]
        r=max(0,min(1.,(z-co[a,2])/max(.0001,co[b,2]-co[a,2])))
        v=V(co[a]).lerp(V(co[b]),r)
        v.x+=.0016*sin(49*z)
        v.y-=.0045
        v.z=z
        tangent=(V(co[b])-V(co[a])).normalized()
        w={k:W(a).get(k,0.)*(1.-r)+W(b).get(k,0.)*r for k in set(W(a))|set(W(b))}
        return v,w,tangent
    edges=[[],[],[],[]]
    prev=None
    for i in range(65):
        pt,w,_=placket(WAIST+(.262*i/64))
        row=[]
        for j,x in enumerate([-.011,-.009,.009,.011]):
            p=pt+V((x,.0012*(abs(x)/.011)**4,.0003*sin(x*93)))
            row.append(detail.point(p,w))
            edges[j].append((p,w))
        if prev:detail.strip(prev,row,5,False)
        prev=row
    for j,path in enumerate(edges):
        if j in (0,3):
            detail.cord(path,.000973,0,False,5)
        else:
            topstitch(detail,path,random.Random(SEED+150+j),6)
    rnd=random.Random(SEED+62)
    for b in range(BUTTONS):
        z=1.046+b*.0465+rnd.uniform(-.0018,.0018)
        p,w,t=placket(z)
        X=V((1,0,0));N=X.cross(t).normalized()
        t=N.cross(X)
        p+=N*.0009+X*rnd.uniform(-.001,.0012)
        R=rnd.uniform(.0056,.0063)
        prev=None
        for r,y in [(.001,.0),(.92,.0),(1,.0009),(1,.0029),(.92,.0036),(.72,.0038),(.64,.0028),(.001,.0025)]:
            row=[]
            for j in range(20):
                a=TAU*j/20
                row.append(detail.point(p+X*(R*cos(a)*r)+t*(R*sin(a)*r)+N*y,w))
            if prev:detail.strip(prev,row,2 if b>0 else 3)
            prev=row
        ang=rnd.uniform(0,pi)
        line=cos(ang)*X+sin(ang)*t
        for sign in [-1,1]:
            C=p+N*.00275+line*(sign*.00158)
            detail.cord([(C-N*.0003,w),(C+N*.00026,w)],.00099,4,False,8)
            detail.cord([(C+N*.00026,w),(C+N*.00035,w)],.00085,4,False,8)
        detail.cord([(p+N*(.00312+.00085*sin(pi*k/4))+line*(k-2)*.00080,w) for k in range(5)],.00043,1)
    # Sash sits just below the placket. Sample around the actual pattern.
    band=[i for i,(x,y,z) in enumerate(co) if abs(z-WAIST)<.016]
    ang=lambda i:math.atan2(co[i,0],-co[i,1]-.035)
    upper=[];lower=[]
    for j in range(92):
        t=TAU*j/92-pi
        L=sorted(band,key=lambda i:abs(math.remainder(ang(i)-t,TAU))+.5*abs(co[i,2]-WAIST))[:4]
        r=np.mean([math.hypot(co[i,0],co[i,1]+.035) for i in L])+.0063
        pt=V((sin(t)*r,-cos(t)*r-.035,WAIST+.002*sin(3*t)))
        w=W(L[0])
        upper.append((pt+V((0,0,.007)),w))
        lower.append((pt-V((0,0,.007)),w))
    detail.strip([detail.point(p,w) for p,w in lower],[detail.point(p,w) for p,w in upper],5)
    detail.cord(lower,.0018,0,True)
    detail.cord(upper,.0018,0,True)
    hem=loops['hem']
    detail.cord([(V(co[i]),W(i)) for i in hem],.002,5,True)
    for j in range(4):
        p=V(co[hem[j]]);q=V(co[hem[(j+1)%len(hem)]])
        for k in range(3):
            t=(k+.5)/3
            t0=p.lerp(q,t)
            d=(q-p).normalized()
            detail.cord([(t0-.002*d-V((0,0,.0015)),W(hem[j])),(t0+.002*d+V((0,0,.0032)),W(hem[j]))],.00054,1,False,4)
    ob=detail.done()
    inherit_drape(ob,dress,co)

def sleeve(arm,coll,dress,co,opening,side,cloth,pipe,stitch,load):
    # Short bell sleeve on bias. The edge can hang down from either side of
    # the arm. All response to gravity is keyed here, in the neutral pattern.
    sd=1 if side=='L' else -1
    start=arm.data.bones['upperarm01.'+side].head_local
    axis=(arm.data.bones['lowerarm01.'+side].head_local-start).normalized()
    X=V((axis.z*-sd,0,axis.x*sd)).normalized()
    Y=V((0,-1,0))
    s=Detail(arm,coll,'Flutter_'+side,[cloth,pipe,stitch])
    paths=[[],[],[]]
    offsets=[]
    row0=None
    divisions=15
    crease_count=4
    # Use a denser bias cut on the raised side. Sample a continuous
    # spline through the opening, with matching interpolated weights.
    block=dress.data.shape_keys.key_blocks
    ring=[]
    count=100 if sd==1 else 60
    for j in range(count):
        h=j*len(opening)/count
        b=int(h)
        f=h-b
        ix=[opening[(b+k)%len(opening)] for k in (-1,0,1,2)]
        factors=((-f+2*f*f-f**3)*.5,1+(-5*f*f+3*f**3)*.5,
                 (f+4*f*f-3*f**3)*.5,(-f*f+f**3)*.5)
        a=sum((V(co[i])*w for i,w in zip(ix,factors)),V((0.,0.,0.)))
        w={}
        for i,y in zip(ix[1:3],(1-f,f)):
            for name,n in groups(dress,i).items():
                w[name]=w.get(name,0.)+y*n
        def echo(key):
            return sum(((block[key].data[i].co-block[0].data[i].co)*weight
                        for i,weight in zip(ix,factors)),V((0.,0.,0.)))
        ring.append((a,w,echo('Bias_pull'),echo('Underarm')))

    for k in range(divisions+1):
        u=k/divisions
        row=[]
        for j,(a,weight,slide0,dent0) in enumerate(ring):
            C=a-start
            t=math.atan2(C.dot(Y),C.dot(X))
            outward=(1.+cos(t))*.5
            D=X*cos(t)+Y*sin(t)
            tangent=-X*sin(t)+Y*cos(t)
            v=TAU*j/count
            drift=sin(4*t+u*4+sd)
            wave=sin(7*t+sd+.49*drift+.89*sin(t*3+sd)+.69*sin(u*4-t)+.4*sin(2*t+u*2))
            # Unevenly ironed folds. Each fold has a broader lit face
            # and a narrower return whose valley branches into the seam.
            wave=.93*wave-.28*wave**2+.07
            pinchline=16*t+.95*sin(3*t+u*1.78)+2.67*u+sd
            valley=(.5+.5*sin(pinchline))**4
            taper=sin(pi*u)**.63
            tuck=(.0027-.0104*valley+.0026*cos(24*t-3*u+.3*sin(11*t)))*taper
            tuck+=.0023*sin(12*t+u*8)*sin(pi*u)

            breathe=.51+.53*ramp(.19,.85,u)
            ruffle=.0145*wave+.0044*sin(12*t-u*2+.34)+.0038*sin(5*t+u)
            # Narrow radial tucks on the gathered seam, opening into long folds.
            pinch=ramp(0,.16,u)*ramp(.84,.09,u)
            gather=.0059*pinch*(sin(15*t+3*u+sd)+.76*sin(18*t-2*u))
            R=.064+.020*u+.007*sin(pi*u)+(ruffle*breathe+gather)*(.81+.22*outward)+tuck
            depth=.084+.054*outward+.006*drift+.006*sin(5*v+.39)+.007*sin(3*t+1.3)
            Z=(1-u)*C.dot(axis)+u*depth
            shape=ramp(0,.62,u)
            g=a.lerp(start+D*R+axis*Z,shape)
            g+=axis*((Z-C.dot(axis))*(1-shape))
            g+=D*(.006*sin(t*8+6*u)*sin(pi*u))
            g+=tangent*(.0082*sin(5*t+u*2.6)*ramp(.28,1,u))
            # Four diagonal stress wrinkles under the reaching shoulder.
            pressure=sin(crease_count*TAU*u+1.7*sin(2*t+.7)+2*t+.78*sin(5*t-3*u))
            compression=.0037*pressure*sin(pi*u)**.66*(.79+.27*sin(t*6+u))
            g+=D*compression*.42
            if sd==1:
                # Let the lower front edge of the flutter turn back on
                # itself as the arm comes across the chest.
                turn=exp(-((g.x-.177)/.042)**2-((g.y+.098)/.029)**2-((g.z-1.253)/.044)**2)
                g+=V((.017,-.010,.006))*turn*ramp(0,.38,u)
                inset=exp(-((g.x-.159)/.024)**2-((g.y+.050)/.024)**2-((g.z-1.249)/.026)**2)
                g+=V((-.001,.002,-.006))*inset*ramp(.01,.19,u)
            w=weight
            influence=ramp(.075,.76,u)
            w={b:x*(1-influence) for b,x in w.items()}
            bone='upperarm01.'+side
            w[bone]=w.get(bone,0)+influence
            row.append(s.point(g,w,(.48*j/count,Z+.004*sin(t*7+3*u))))
            # Project gravity into a sliding component and the part resisted
            # by the upper arm. A small transverse flick trails the turn.
            fold=.005*sin(9*t+u*4)+.003*cos(6*t+sd-5*u)
            slide=(-axis*(.014+.006*outward)+D*(fold-.006))*u+D*compression*1.27
            flick=V((0,-.011,.012*sin(t*5+13*g[0])))*u**2+tangent*(.0061*u*sin(6*t+u))
            # The loose front billow rolls down at the bound edge.
            # Leave the seam and the compressed side on the biceps fixed.
            free=ramp(.141,.224,j/count)*ramp(.39,.26,j/count)*ramp(.41,1,u) if sd>0 else 0.
            slide-=D*(.0037*free)
            flick+=tangent*(.0039*free)
            down=[]
            for direction in (V((1,0,0)),V((0,1,0)),V((0,0,1))):
                fall=direction-axis*(direction.dot(axis)*.66)
                # The light free hem sags more than the sleeve head.
                fall*=(.03+.005*wave)*u**1.67
                fall+=direction*(.0117*free)
                fall-=D*(direction.dot(axis)*(.011+.003*wave)*u)
                # Crests soften at the upper side of a raised arm.
                fall+=D*(direction.dot(D)*max(0.,R-.082)*.49*u*u)
                down.append(fall)
            # Match the tug along the bodice seam through the seam allowance.
            seam=slide0*ramp(.54,.0,u)
            dent=dent0*ramp(.54,.0,u)
            # The inner edge collapses for a moment between the arm
            # and the side seam as the waiting palm turns upward.
            gather=exp(-((g.x-.160)/.022)**2-((g.y+.056)/.033)**2-((g.z-1.248)/.029)**2)
            tuck=V((-.0083,-.001,-.0044))*gather*ramp(0,.214,u)
            modes=(slide,flick,*down,seam,dent,tuck)
            offsets.append(modes)
            if k in (0,divisions-1,divisions):
                paths[{0:0,divisions-1:1,divisions:2}[k]].append((g,w,modes))
        if row0:s.strip(row0,row,0,True,rev=(sd==1))
        row0=row
    for i,path in enumerate(paths):
        n=4 if i==0 else 3
        s.cord([(p,w) for p,w,v in path],(.00168,.00043,.00129)[i],2 if i==1 else 1,True,n)
        offsets.extend([v for p,w,v in path for _ in range(n)])
    o=s.done(sub=1,uv=True)
    o.shape_key_add(name='Basis')
    slide=[(236,.03),(255,.11),(265,.27),(274,.16),(284,.76),(291,.88),(303,1),
          (319,.78),(330,.56),(345,.29),(368,.31),(395,.26),(420,.24),(452,.18),(482,.09),(510,.13),(525,.25),(540,.08)]
    flutter=[(236,.08),(254,-.12),(260,-.79),(266,.44),(273,-.18),(280,-.85),(286,.91),(293,-.31),(301,.4),(310,-.23),
            (318,.71),(324,-.43),(337,.93),(347,-.52),(356,.23),(366,-.22),(383,.17),(392,-.47),(403,.16),(418,-.24),(437,.23),
            (463,-.44),(476,.58),(488,-.32),(502,.16),(527,-.43),(541,.13),(566,0)]
    for mode,name in enumerate(('Slide','Flick','Hang_X','Hang_Y','Hang_Z','Bias_pull','Underarm','Tuck')):
        if mode==7 and sd<0:continue
        key=o.shape_key_add(name=name);key.slider_min=-1
        arr=np.asarray(s.pts)+np.array([ds[mode] for ds in offsets])
        key.data.foreach_set('co',np.ascontiguousarray(arr,np.float32).ravel())
        for f,g in B.frames():
            if mode<2:
                a=B.at((slide,flutter)[mode],g if sd==1 else g-4)[0]*(1 if sd==1 else .54)
            elif mode==5:a=B.at(BIAS,g)[0]
            elif mode==6:a=B.at(PRESS,g)[0]
            elif mode==7:a=B.ease(g,266,271)-B.ease(g,275,280)
            else:a=load[side][f][mode-2]
            key.value=a
            key.keyframe_insert('value',frame=f)

def make(arm,coll,parts,load):
    dress=parts['toigo_shift_dress']
    cotton=challis()
    dress.data.materials.clear();dress.data.materials.append(cotton)
    piping=simple('Petrol_bias','173943',.68)
    stitch=simple('Blue_silk','749397',.46)
    placket=simple('Button_stand','285865')
    # Extend the pattern's existing body mask under the new cap sleeves.
    body=parts['body']
    mask=body.vertex_groups['Delete.toigo_shift_dress']
    under=[]
    for v in body.data.vertices:
        x,y,z=v.co
        x=abs(x)
        if z>1.208 and x>.115 and x<.263 and (x-.164)*.68-(z-1.346)*.73<.067:
            under.append(v.index)
    mask.add(under,1.,'REPLACE')
    # Give the bound neckline an unbroken bed of skin at the shoulder.
    mask.remove([v.index for v in body.data.vertices
                 if (abs(v.co.x)<.141 and 1.344<v.co.z<1.478)
                 or (abs(v.co.x)<.102 and 1.270<v.co.z<1.371)])
    co,loops=fit(dress)
    fittings(arm,coll,dress,co,loops,piping,stitch,placket)
    for side in 'LR':
        sleeve(arm,coll,dress,co,loops[side],side,cotton,piping,stitch,load)
