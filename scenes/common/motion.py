"""Small currents on the roof and out in the bay.

Only keyed transforms and shape keys. Frame numbers in the choreography
are on the film clock. The two handles either side include the shutter.
"""
from math import sin, cos, pi, radians, atan2, exp, floor, tau
from random import Random
import bpy
from mathutils import Vector as V
import base as B


def _frames():
    for f in range(-1, 137):
        yield f, B.gf(f)


def _found(prefix):
    return next((o for o in bpy.context.scene.objects if o.name.startswith(prefix)
                 and o.type == 'MESH' and not o.hide_render), None)


def _free(o):
    return (o is not None and o.type == 'MESH' and not o.parent and not o.constraints
            and not o.animation_data and not o.data.animation_data
            and not o.data.shape_keys and o.data.users == 1 and not o.library
            and not o.data.library and not o.modifiers)


def _air(seed):
    # Smooth nonperiodic value noise in global frames, with the same
    # realisation even if the first requested sample is halfway through D.
    rng = Random(seed)
    samples = [rng.uniform(-1,1) for _ in range(607)]
    def value(frame, step):
        x = frame / step
        i = floor(x)
        s = x-i
        return samples[i%607] + (samples[(i+1)%607]-samples[i%607])*(s*s*(3-2*s))
    return value


def _link(name, data):
    c = bpy.data.collections.get('MOTION_air')
    if c is None:
        c = B.collection('MOTION_air')
    o = bpy.data.objects.new('MOTION_'+name, data)
    c.objects.link(o)
    return o


def _mat(name, rgb, rough=.62):
    m = bpy.data.materials.new('MOTION_'+name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb,1)
    p.inputs['Roughness'].default_value = rough
    return m


def _shape(o, name, coords, value):
    if not o.data.shape_keys:
        o.shape_key_add(name='Still')
    k = o.shape_key_add(name=name,from_mix=False)
    k.slider_min = -2.
    k.slider_max = 2.
    for pt, co in zip(k.data,coords):
        pt.co = co
    for f,g in _frames():
        k.value = value(g)
        k.keyframe_insert('value',frame=f)


class _Mesh:
    """Batch geometry with the same motion on one object."""
    def __init__(self):
        self.v, self.f, self.ids = [], [], []

    def face(self, indices, mat):
        self.f.append(tuple(indices))
        self.ids.append(mat)

    def panel(self, pts, mat):
        j = len(self.v)
        self.v.extend(pts)
        self.face(range(j,len(self.v)),mat)

    def strip(self, rows, mat, close=False, caps=False):
        n = len(rows[0])
        k = len(self.v)
        for i, row in enumerate(rows):
            first = len(self.v)
            self.v.extend(row)
            if i:
                for j in range(n if close else n-1):
                    a = first+j
                    b = first+(j+1)%n
                    self.face([a-n,b-n,b,a],mat)
        if caps:
            self.face(reversed(range(k,k+n)),mat)
            self.face(range(first,first+n),mat)

    def box(self, p, size, mat):
        x,y,z=p
        a,b,c=[t*.5 for t in size]
        self.strip([[(x-a,y-b,h),(x+a,y-b,h),(x+a,y+b,h),(x-a,y+b,h)]
                    for h in (z-c,z+c)],mat,True,True)

    def tube(self, path, radii, mat, n=6):
        rows=[]
        axis=None
        for i,p in enumerate(path):
            t=(V(path[min(i+1,len(path)-1)])-V(path[max(0,i-1)])).normalized()
            axis=(t.orthogonal() if axis is None else axis-axis.dot(t)*t).normalized()
            side=t.cross(axis)
            rows.append([V(p)+radii[i]*(axis*cos(tau*j/n)+side*sin(tau*j/n)) for j in range(n)])
        self.strip(rows,mat,True,True)

    def emit(self, name, mats, smooth=False):
        me=bpy.data.meshes.new('MOTION_'+name)
        me.from_pydata(self.v,[],self.f)
        for mat in mats:
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.ids)
        if smooth:
            me.polygons.foreach_set('use_smooth',[True]*len(self.ids))
        me.update()
        return _link(name,me)


def _wires():
    """Move just the free parabolas between service clamps, in local space."""
    o = _found('TOWN_service_wires')
    if not _free(o):
        return 0
    import region_town
    spans = getattr(region_town,'spans',None)
    if not spans:
        return 0
    count=0
    pts=[v.co.copy() for v in o.data.vertices]
    for i,(a,b,sag) in enumerate(spans()):
        line=b-a
        perp=V((-line.y,line.x,0)).normalized()
        delta=[]
        for p in pts:
            q=o.matrix_world@p-a
            t=q.xy.dot(line.xy)/line.xy.length_squared
            arch=4*t*(1-t)
            dist=(q-t*line+V((0,0,sag*line.length*arch))).length
            # Collars and the hanging drip loops are rigid at this scale.
            w=max(0,(arch-.17)/.83) if dist<.024 else 0
            delta.append(w*w*(.067*perp+V((0,0,.023))))
        if sum(d.length>.001 for d in delta)<36:
            continue
        inv=o.matrix_world.to_3x3().inverted()
        air=_air(418+i)
        _shape(o,'Span '+str(i),[p+inv@d for p,d in zip(pts,delta)],
               lambda g:.65*air(g+2*i,19.1+1.4*i)+.27*air(g-53,11.35))
        count+=1
    if count:
        B.linear(o.data.shape_keys)
    return int(count>0)


def _ferry():
    """A low passenger boat. Only the morning and overcast sea have room.
    Forward is +X. The wake travels with the hull while little groups
    of crests lift and subside.
    """
    if B.STATE not in ('A','B') or _found('TOWN_bay') is None:
        return 0
    morning=B.STATE=='A'
    x,y,heading,speed,at = (102.,-397.,-161.,9.2,1) if morning else (218.,-396.,23.,10.5,110)
    mats=[_mat('keel',(.018,.057,.076)),_mat('paint',(.67,.695,.68)),
          _mat('wheelhouse',(.018,.036,.047),.21),_mat('stack',(.36,.087,.038)),
          _mat('boottop',(.06,.205,.226)),_mat('spume',(.75,.80,.795)),
          _mat('wake',(.27,.42,.45))]
    m=_Mesh()
    # Swept foredeck, knuckle just above waterline, low stern platform.
    profile=[(-16,3,2.0),(-14,3.8,2.4),(-9,4.2,2.5),(5,4.2,2.6),
             (9.5,3.9,2.9),(13,2.8,3.25),(16,1.35,3.49),(18,.04,3.6)]
    for i,mat in enumerate([0,4,1]):
        rows=[]
        for px,w,z in profile:
            pts=[(px+min(1.,-px/14.)*2.6,w*.61,-1.4),(px-.92,w*.89,.72),
                 (px-.38,w,.99),(px,w,z)]
            rows.append(pts)
        for sign in (-1,1):
            m.strip([[(v[0],sign*v[1],v[2]) for v in (r[i],r[i+1])] for r in rows],mat)
    m.strip([[(px,-w,z),(px,w,z)] for px,w,z in profile],1)
    m.box((-2,0,3.76),(23,7.35,2.55),1)
    m.box((-2,0,3.96),(23.2,7.48,1.18),2)
    for j in range(12):
        m.box((-13.42+2.07*j,0,4.01),(.215,7.59,1.49),1)
    m.box((-1.85,0,5.1),(24.65,7.86,.29),1)
    m.box((1,0,5.51),(15,6.31,.63),1)
    m.box((4,0,6.08),(8.7,6.37,1.75),1)
    m.box((4.28,0,6.38),(8.5,6.48,.86),2)
    m.box((4,0,6.99),(9.9,6.97,.20),1)
    m.box((-6.8,0,6.15),(2.82,3.45,2.21),3)
    m.box((-6.8,0,7.38),(2.82,3.53,.49),0)
    m.tube([(1.1,0,7),(.47,0,10.6)],[.21,.095],1)
    m.box((.83,0,8.88),(1.19,2.4,.15),1)
    for s in (-1,1):
        for j in range(4):
            m.box((-12+1.97*j,s*3,5.65),(1.44,.83,.73),1)
        for xx in (3,6):
            m.box((xx,s*3.245,6.41),(.18,.09,1.11),1)
    o=m.emit('Crossing',mats)
    o.rotation_euler.z=radians(heading)
    travel=V((cos(radians(heading)),sin(radians(heading)),0))
    sea=V((x,y,B.SEA_Z-(x*x+(y-B.SEA_Y)**2)/12742000))
    for f in (-2,139):
        o.location=sea+travel*(speed*(B.gf(f)-at)/B.FPS)
        o.keyframe_insert('location',frame=f)
    B.linear(o)
    # A broken fan of prop wash and two finer shoulder waves.
    rng=Random(882)
    wash=_Mesh()
    for s in (-1,1):
        for j in range(125):
            r=rng.random()**1.43
            cx=14.7-r*68
            cy=s*(2.3+11*r+rng.uniform(-1.6,1.55))
            a=rng.uniform(1.,4.)*(1-.52*r)
            h=.06+.67*(1-r)**2*rng.uniform(.45,1.1)
            wash.panel([(cx-a,cy,.057),(cx,cy-.84,.054),(cx+a,cy,.05),
                        (cx-.29*a,cy+.37,h)],5 if rng.random()>.65*r else 6)
    for j in range(169):
        r=rng.random()
        cx=-14.-r*44
        cy=rng.uniform(-1,1)*(3.3+2.4*r)
        h=.08+rng.random()*.75*(1-r)**2
        wash.panel([(cx-3.3,cy,.04),(cx,cy-1.23,.06),(cx+3.32,cy,.061),
                    (cx,cy+1.1,h)],5 if rng.random()>r else 6)
    w=wash.emit('Bow wave',mats)
    w.parent=o
    for i in range(3):
        coords=[]
        for j,p in enumerate(wash.v):
            weight=1. if (j//4)%3==i else 0.
            coords.append((p[0]-weight*1.8,p[1],p[2]*(1+.75*weight)))
        gust=_air(914+i)
        _shape(w,'Foam '+str(i),coords,lambda g:gust(g+i*7,5.42+.36*i))
    B.linear(w.data.shape_keys)
    return 2



def _flight_mesh(mats):
    # Dimensions in metres. The mantle and long black tips are visible in
    # the bank. Wing chords narrow behind the wrist, trailing the body.
    m=_Mesh()
    def fuselage(profile,mat):
        m.strip([[(x,w*cos(a*tau/12),z+h*sin(a*tau/12)) for a in range(12)]
                 for x,w,h,z in profile],mat,True,True)
    fuselage([(-.19,.042,.031,.01),(-.085,.079,.065,.013),(.038,.083,.086,.004),
              (.116,.067,.076,.003),(.169,.039,.042,.034),(.215,.046,.048,.045),
              (.251,.033,.036,.05),(.261,.021,.018,.049)],0)
    fuselage([(.25,.018,.016,.045),(.304,.013,.014,.042),(.32,.004,.009,.033)],3)
    for side in (-1,1):
        m.strip([[(-.112,0,.03),(-.119,.047*side,.033)],
                 [(-.288,0,.026),(-.274,.113*side,.03)]],0)
        m.tube([(.233,.037*side,.059),(.235,.041*side,.059)],[.006,.005],2)
    before=len(m.v)
    for side in (-1,1):
        # Distance from breast, leading and trailing edges, height of ridge.
        wing=[(.041,.083,-.122,.033),(.13,.077,-.138,.057),(.22,.073,-.129,.097),
              (.332,.147,-.078,.108),(.393,.131,-.071,.079),
              (.512,.057,-.113,.043),(.578,-.023,-.135,.022),
              (.633,-.093,-.161,.008),(.697,-.191,-.2,-.018)]
        for j,(a,b) in enumerate(zip(wing,wing[1:])):
            rows=[]
            for y,front,back,z in (a,b):
                rows.append([(front+(back-front)*f,y*side,z+(front-back)*h)
                             for f,h in ((0,-.037),(.28,.058),(.62,.01),(1,-.19))])
            m.strip(rows,1 if j<5 else 2)
            # Individually splayed outer flight feathers with pale mirrors.
            if j>=4:
                y,F,E,z=a
                reach=.088 if j<7 else .069
                root=V((.5*(F+E),side*y,z))
                edge=V((E,side*y,z-.18*(F-E)))
                tip=edge+V((-.053,side*reach,-.034))
                outer=root+V((-.01,side*reach,-.015))
                m.panel([root,edge,tip,outer],2)
                if j>5:
                    m.panel([tip,outer.lerp(tip,.6),tip+V((-.014,.013*side,-.004))],0)
    o=m.emit('Bay gull',mats,True)
    return o,before


def _gull(mats, at, xyz, velocity, seed, bank, size):
    o,start=_flight_mesh(mats)
    o.scale=(size,)*3
    u=V(velocity)
    a=V(xyz)
    lateral=V((-u.y,u.x,0)).normalized()
    air=_air(seed)
    # Smooth lifting turn. A short group of beats, then a long coast.
    def flight(g):
        t=(g-at)/24
        s=(t+.37)/1.58
        return (a+u*t+lateral*(bank*3.8*(1-exp(-s*s)))+
                V((0,0,.86*(exp(-s*s)-1)+.23*air(g,39.))))
    def stroke(g):
        # Asymmetric upstroke, eased downstroke, with a slightly late hand.
        ng=g+seed
        clock=(ng+1.31*air(g+26,14.7))/(8.9+(seed%13)*.19)
        envelope=B.ease(air(g,28.5),-.27,.43)
        phase=clock-floor(clock)
        return (.84*envelope*B.at(((0,0),(.235,.87),(.51,-.28),(.68,-.94),(1,0)),phase)[0]
                +.075*air(g,8.43))
    for f,g in _frames():
        t=(g-at)/24
        s=(t+.37)/1.58
        v=flight(g+.5)-flight(g-.5)
        # Positive lateral acceleration is to the bird's left. Lower
        # the left wing so the lift vector points into the turn.
        roll=-atan2(bank*3.8*2*(1.-2*s*s)*exp(-s*s),9.81*1.58**2)
        o.location=flight(g)
        o.location.z-=.026*stroke(g-.42)
        o.rotation_euler=(roll+.072*air(g+4,13.9),-atan2(v.z,v.xy.length),atan2(v.y,v.x))
        o.keyframe_insert('location',frame=f)
        o.keyframe_insert('rotation_euler',frame=f)
    B.linear(o)
    # Shoulder lift, wrist flexion and shortening in projection. The
    # roots sit inside the breast and never translate with the wing tips.
    for i in range(3):
        coords=[]
        for j,vert in enumerate(o.data.vertices):
            p=vert.co.copy()
            if j>=start:
                y=abs(p.y)
                if i==0:
                    p.z+=.69*min(.285,max(0,y-.043))
                elif i==1:
                    wt=max(0,y-.328)
                    p.z+=wt*1.1
                    p.x-=wt*.087
                else:
                    p.y*=1.-.36*B.ease(y,.05,.68)
                    p.x-=.059*B.ease(y,.15,.63)
            coords.append(p)
        fn=(lambda g:stroke(g),lambda g:stroke(g-1.27),
            lambda g:stroke(g-.76)**2)[i]
        _shape(o,('Shoulder','Primaries','Fold')[i],coords,fn)
    B.linear(o.data.shape_keys)
    return o


# Flight paths are in the same survey as the rooftops, independent of lens
# and crop. The eastern crossing belongs to both sides of the spring pan.
_ROUTES={
    'A':[(42,(34,3.83,7.47),(6.8,-4.39,.49),213,.88,1.03),
         (43,(38,6.2,7.24),(6.92,-4.56,.37),266,.58,.94)],
    'B':[(136,(39,1.64,9.2),(-4.5,7.55,1.15),643,.89,1.)],
    'C':[(136,(39,1.64,9.2),(-4.5,7.55,1.15),643,.89,1.),
         (186,(-34,3.7,5.05),(-7.1,4.1,.16),296,-1.05,1.05)],
    'D':[(257,(-29,-34,11.96),(1.95,7.95,.21),945,.66,1.),
         (260,(-34,-37,11.08),(1.61,7.65,.55),193,.92,.95),
         (307,(2.6,-32,26.11),(-7.15,3.45,.32),744,-.84,1.03),
         (609,(-.5,-49,14.),(-6.57,3.1,-.98),414,.99,1.),
         (720,(6.2,-48.3,12.1),(6.98,-5.15,.15),351,.52,1.),
         (719,(12,-54.1,12.08),(7.21,-4.95,.09),625,.68,1.03)]
}


def _gulls():
    if _found('TOWN_bay') is None:
        return 0
    routes=_ROUTES.get(B.STATE,())
    if not routes:
        return 0
    mats=[_mat('breast',(.58,.58,.54)),_mat('mantle',(.18,.21,.235)),
          _mat('primaries',(.026,.029,.036)),_mat('bill',(.56,.272,.039))]
    for r in routes:
        _gull(mats,*r)
    return len(routes)



def _petals():
    """A handful caught in the downdraught outside the main fall.
    Use the actual scalloped corollas. Leave the animated falling petals,
    splash and the ones already caught on the can completely alone.
    """
    if B.STATE!='A':
        return 0
    source=[o for o in bpy.context.scene.objects if o.name.startswith('LIFE_Tumbling')
            and not o.hide_render and o.type=='MESH' and not o.data.shape_keys
            and not o.data.animation_data and len(o.data.vertices)>12]
    if not source:
        return 0
    # Specified as world positions at an instant in the descent, rate in
    # m/s, and phase. These fall outside the ring, clear of the boy.
    slips=[(1,(-2.297,5.074,2.193),.43,.14),
           (1,(-2.971,3.773,1.836),.41,1.45),
           (39,(-.765,1.558,.814),.39,.17),
           (44,(-.687,.959,.959),.351,-.86),
           (49,(-.14,1.583,.942),.397,2.13),
           (62,(-.458,.902,1.011),.342,-2.2)]
    n=min(len(slips),max(0,40-len(source)))
    for i,(at,p,rate,phase) in enumerate(slips[:n]):
        o=_link('Crosswind petal',source[i%len(source)].data)
        air=_air(999+i)
        for f,g in _frames():
            t=(g-at)/B.FPS
            roll=phase+t*(6.7+.51*i)+.39*air(g,8.3)
            flutter=.045*sin(roll)
            d=V((-.205*t+flutter,.033*cos(roll)+.028*air(g-27,12.5),
                 -rate*t-.012*cos(2*roll)+.02*air(g,13.6)))
            pt=V(p)+d
            # The opening pair fall out of view as the camera passes.
            # Settle the ones that reach the tiles in the extra handles.
            rest=B.ease(pt.z,.073,.003)
            o.location=pt
            o.location.z=max(.0007,pt.z)
            o.rotation_euler=((1-rest)*(.58+cos(roll)*.61),
                (1-rest)*(.55*sin(roll)+.37*air(g,7.)),phase+2.57*t+.24*air(g,12))
            o.keyframe_insert('location',frame=f)
            o.keyframe_insert('rotation_euler',frame=f)
            if pt.z<=.0007:
                break
        B.linear(o)
    return n


def _airlock():
    """An inlet bubble wobbles out of the bottle neck. The perimeter of
    the meniscus stays pinned to the inside of the glass.
    """
    if B.STATE!='B':
        return 0
    surface=_found('GARDEN_third_fill')
    bottle=_found('GARDEN_demijohn')
    if not _free(surface) or not bottle or not surface.data.materials:
        return 0
    verts=[v.co.copy() for v in surface.data.vertices]
    if not verts or not .113<min(p.z for p in verts)<.22:
        return 0
    level=min(p.z for p in verts)
    lo=V((-.08*level,-.045*level,level))
    pulse=110.
    def ring(g):
        d=max(0.,g-pulse)
        return exp(-d/4.63)*sin(d*1.39)
    coords=[p+V((0,0,.0031*B.ease((p-lo).xy.length,.034,.022))) for p in verts]
    _shape(surface,'Meniscus',coords,ring)
    B.linear(surface.data.shape_keys)
    mesh=_Mesh()
    # Normals into the air pocket, the denser medium is outside.
    mesh.strip([[(-sin(tau*i/16)*cos(a),cos(tau*i/16)*cos(a),sin(a))
                 for i in range(16)]
                for a in [1.566-j*3.132/10 for j in range(11)]],0,True,True)
    for j,(dx,dy,r,delay,duration) in enumerate([(.002,.0,.0068,0.,13.5),
                                               (-.004,.001,.0032,2.6,16.1)]):
        o=mesh.emit('Inlet air',list(surface.data.materials)[:1],True)
        for f,g in _frames():
            t=g-pulse-delay
            z=.017+(level-.017)*B.clamp(1+t/duration)
            pressure=B.ease(z,.017,.074)*B.ease(t,0,-1.16)
            s=.001+pressure*.999
            rxy=(1.+.093*cos(2*t))*r*s
            o.scale=(rxy,1.08*rxy,.73*r*s/(1.+.093*cos(2*t))**2)
            o.location=surface.location+V((-.08*z+dx+.006*sin(t*.77)*s*B.ease(z,.069,.104),
                                           -.045*z+dy,z-.43*r*s))
            o.keyframe_insert('scale',frame=f)
            o.keyframe_insert('location',frame=f)
        B.linear(o)
    return 3


def _condenser():
    """Free-turning blades behind the existing grille on the western wall."""
    if B.STATE not in ('C','D'):
        return 0
    block=_found('TOWN_steps_18')
    if not _free(block):
        return 0
    import region_town
    blocks=getattr(region_town,'BLOCKS',())
    if len(blocks)<=18 or not hasattr(region_town,'condenser'):
        return 0
    _,_,_,w,d,*_=blocks[18]
    p=V((.409*w-.109,-.5*d-.439,-.609))
    if not any((v.co-p).length<.08 for v in block.data.vertices):
        return 0
    m=_Mesh()
    for j in range(3):
        rows=[]
        for k in range(9):
            u=k/8
            r=.056+.143*u
            a=tau*j/3+.36*u*u
            width=.44*(1.-.52*u**5)
            rows.append([(r*cos(a+w*width),w*.003,r*sin(a+w*width)) for w in (-1.,0.,1.)])
        m.strip(rows,0)
    o=m.emit('Fan behind grille',[_mat('aluminium',(.183,.165,.154),.42)],True)
    o.parent=block
    o.location=p
    air=_air(397)
    for f,g in _frames():
        o.rotation_euler.y=.235*g+.16*air(g,13.)
        o.keyframe_insert('rotation_euler',index=1,frame=f)
    B.linear(o)
    return 1



def _wind(g):
    """Same broad gusts as the bed saplings, with local delays on tips."""
    t=(g+17.23)/18
    k=floor(t)
    a=Random(17407*761+k).uniform(-1,1)
    b=Random(17407*761+k+1).uniform(-1,1)
    return a+(b-a)*B.ease(t,k,k+1)


def _side_light():
    """Wind through two shoots on the roof with the turquoise tanks.
    At this angle the penumbra from that roof is already about 22 cm.
    Keep a gap through the sprays for the centre of the cutting board.
    No change to the sun, no projected textures or animated lamps.
    """
    if B.STATE!='D' or not _found('TOWN_turquoise_roof'):
        return 0
    (x,y,z),(w,d)=B.NEIGHBOURS['turquoise']
    foot=V((x+w*.5-.62,y-1.92,z))
    if d<5.:
        return 0
    rng=Random(477)
    m=_Mesh()
    # An open crook and a few fresh shoots over a terracotta tub.
    mats=[_mat('Clay',(.21,.089,.05)),_mat('Loam',(.058,.031,.01)),
          _mat('Bast',(.11,.085,.034)),_mat('Young wood',(.088,.12,.036)),
          _mat('Bay green',(.088,.155,.042)),_mat('Sun leaf',(.147,.217,.048)),
          _mat('Shadow green',(.046,.098,.028))]
    m.strip([[(r*cos(j*tau/24),r*sin(j*tau/24),h) for j in range(24)]
             for r,h in [(.135,.001),(.14,.018),(.199,.276),(.214,.28),(.214,.324),
                         (.207,.34),(.18,.34),(.18,.304)]],0,True,True)
    m.tube([(0,0,.302),(0,0,.318)],[.182,.18],1,24)
    m.tube([(.05,.04,.287),(.035,.017,.481),(-.05,.01,.73),
            (.015,-.046,.966),(-.041,-.115,1.32),(.014,-.073,1.711),
            (.094,-.105,1.935)],[.029,.028,.025,.022,.016,.012,.005],2,8)
    # Leaf roots shared with their petioles. Only tissue beyond that hinge
    # takes the faster part of the gust.
    axes=[]
    def shoot(start, mid, tip, count, length):
        a,b,c=V(start),V(mid),V(tip)
        path=[]
        for i in range(count+1):
            t=i/count
            q=a*(1.-t)**2+2*b*t*(1.-t)+c*t*t
            if i:
                q+=V((rng.uniform(-.017,.017),rng.uniform(-.022,.022),0))
            path.append(q)
        m.tube(path,[.009*(1-i/count)+.0017 for i in range(count+1)],3)
        for j,q in enumerate(path):
            if j==0 or (j<.48*count and j%2==0):
                continue
            for ang in (j*2.4,j*2.4+2.96):
                if rng.random()<.17:
                    continue
                elev=rng.uniform(-.8,.75)
                direction=V((cos(ang)*cos(elev),sin(ang)*cos(elev),sin(elev)))
                side=V((-sin(ang),cos(ang),rng.uniform(-1.45,1.5))).normalized()
                side=(side-side.dot(direction)*direction).normalized()
                normal=direction.cross(side)
                base=q+direction*.028+V((0,0,.019))
                m.tube([q,base],[.00183,.001],3,4)
                l=length*rng.uniform(.76,1.18)
                width=l*rng.uniform(.241,.37)
                rows=[]
                first=len(m.v)
                for i in range(8):
                    f=i/7
                    u=base+direction*(l*f)+V((0,0,l*(.43*f-.79*f*f)))
                    r=.0006+width*sin(pi*f)**.72*(1.25-.54*f)
                    rows.append([u+side*r*t+normal*(abs(t)*.25*r+.23*r*t*f)
                                 for t in (-1,0,1)])
                m.strip(rows,rng.choice((4,4,4,5,6)))
                axes.append((first,len(m.v),base,side,rng.randrange(3)))
    shoot((.014,-.073,1.711),(-.18,-.16,1.95),(-.117,-.05,2.22),7,.117)
    shoot((.094,-.105,1.935),(.183,-.055,2.08),(.152,.03,2.144),5,.12)
    shoot((-.041,-.115,1.32),(.01,.41,1.73),(.027,.569,2.134),11,.13)
    shoot((.015,-.046,.966),(-.116,.336,1.05),(-.14,.725,1.35),10,.114)
    shoot((-.05,.01,.73),(.15,.42,.78),(.14,.5,.89),6,.1)
    # Lower sprays are visible against the tank. Their shadows move lower
    # down the terrace, at the boy's end of the table.
    shoot((-.05,.01,.73),(-.12,.843,.915),(-.149,1.32,1.311),12,.101)
    shoot((.015,-.046,.966),(-.1,-.23,1.29),(-.084,-.307,1.43),8,.105)
    o=m.emit('Wind on the western terrace',mats,True)
    o.location=foot
    pts=[V(v) for v in m.v]
    air=_air(7653)
    coords=[]
    for p in pts:
        weight=B.ease(p.z,.39,2.30)**1.47
        w=max(weight,B.ease(p.y,.15,1.3)*.73)
        coords.append(p+w*V((-.124,.11,-.045*p.y-.018)))
    _shape(o,'Through gust',coords,lambda g:.94*_wind(g-5)+.25*air(g,12.8))
    for s in range(3):
        coords=pts.copy()
        for a,b,c,v,group in axes:
            if group==s:
                for i in range(a,b):
                    coords[i]=pts[i]+.47*v.cross(pts[i]-c)
        noise=_air(798+s)
        _shape(o,'Blade '+str(s),coords,lambda g:.61*noise(g,5.13+.65*s)+.53*air(g-s,11.3))
    B.linear(o.data.shape_keys)
    return 1



def _grass():
    """Small patches of volunteer foxtail in the loose top dressing. Each
    has its own bend, with lighter awns following the tips of the culms.
    """
    if B.STATE not in ('C','D'):
        return 0
    clumps=[('F1',-.14,-1.772,.271,4)]
    if B.STATE=='D':
        clumps+=[('S1',-1.045,-3.841,.396,5),('S1',-2.66,-3.739,.441,7),
                 ('S1',-3.623,-3.362,.284,4),('S2',-6.028,-3.475,.461,6),
                 ('S2',-7.202,-3.776,.501,4)]
    mats=None
    total=0
    for n,(bed,x,y,h,count) in enumerate(clumps):
        if not _found('GARDEN_'+bed+'_soil'):
            continue
        if not mats:
            mats=[_mat('Bent grass',(.152,.173,.049)),_mat('Glumes',(.39,.264,.104)),
                  _mat('Awns',(.55,.408,.185)),_mat('Sheath',(.27,.263,.088))]
            for mat in mats[1:]:
                tree=mat.node_tree
                p=tree.nodes.get('Principled BSDF')
                fib=tree.nodes.new('ShaderNodeBsdfTranslucent')
                fib.inputs[0].default_value=p.inputs['Base Color'].default_value
                mix=tree.nodes.new('ShaderNodeMixShader')
                mix.inputs[0].default_value=.38
                tree.links.new(p.outputs[0],mix.inputs[1])
                tree.links.new(fib.outputs[0],mix.inputs[2])
                tree.links.new(mix.outputs[0],tree.nodes.get('Material Output').inputs[0])
        rng=Random(7431+n)
        m=_Mesh()
        z=V((0,0,1))
        ranges=[]
        for j in range(count):
            first=len(m.v)
            length=h*rng.uniform(.65,1.06)
            theta=tau*(j+rng.uniform(-.3,.3))/count
            lean=V((cos(theta),sin(theta),0))
            start=lean*.024
            direction=V((-.104,0,0))+lean*rng.uniform(.09,.36)
            stalk=[start+length*(z*t+direction*t*t) for t in (i/10 for i in range(11))]
            m.tube(stalk,[.00165-.00089*j/10 for j in range(11)],3,5)
            for side in (1,-1):
                across=V((-lean.y,lean.x,0))
                rows=[]
                for i in range(13):
                    u=i/12
                    centre=(stalk[3+side]+length*(lean*side*.36*u**1.4
                             +z*(.58*u-.45*u**2.53)))
                    width=.0046*(1.-u**2.1)+.0001
                    rows.append([centre-across*width,centre-z*width*.51,centre+across*width])
                m.strip(rows,0 if j%3 else 3)
            # Stem bends into a heavy tapered head. Fine bristles catch the
            # low sun diffusely, without light sources in the material.
            tip=stalk[-1]
            axis=(stalk[-1]-stalk[-2]).normalized()
            side=axis.orthogonal().normalized()
            normal=axis.cross(side)
            head=rng.uniform(.045,.076)
            m.tube([tip+axis*head*t for t in (0,.19,.55,.83,1)],
                   [.0023,.0048,.0057,.0041,.001],1,6)
            for k in range(27):
                a=k*2.399
                t=(k+.3)/27
                q=tip+axis*head*t
                lateral=side*cos(a)+normal*sin(a)
                needle=(lateral*.38+axis).normalized()
                end=q+needle*rng.uniform(.012,.018)
                m.tube([q,end-lateral*.001,end],[.0009,.00192,.00053],
                       1 if k%3 else 2,4)
                m.panel([end+side*.0004,end-side*.0004,
                         end+needle*rng.uniform(.006,.021)],2)
            ranges.append((first,len(m.v),length,direction))
        o=m.emit('Edges of '+bed,mats,True)
        o.location=(x,y,B.BED_SOIL-.024)
        pts=[V(v) for v in m.v]
        for k in range(3):
            coords=pts.copy()
            for j,(start,end,length,lean) in enumerate(ranges):
                if k and k!=1+j%2:
                    continue
                d=V((-.126,.041,0)) if not k else V((.043,(-1)**j*.052,0))
                d.z=-lean.dot(d)
                for i in range(start,end):
                    u=max(0.,(pts[i].z-.05)/(length-.05))
                    w=u*u if u<1 else 1+2*(u-1)
                    coords[i]=pts[i]+d*length*w
            air=_air(601+n*11+k)
            _shape(o,'Breeze '+str(k),coords,
                lambda g:(_wind(g+4.4*x)+.28*air(g,10.3)) if k==0
                else .71*air(g,5.3+k*.75)+.27*_wind(g+4.4*x-k*3))
        B.linear(o.data.shape_keys)
        total+=1
    return total



def _blinds():
    """Canvas in the recessed loggias. Find the disconnected fabric panels
    within each joined building. Both rollers and the hems stay on the wall.
    """
    total=0
    for o in list(bpy.context.scene.objects):
        if not o.name.startswith('TOWN_steps_') or not _free(o):
            continue
        tags={i for i,m in enumerate(o.data.materials) if m and
              m.name.partition('.')[0] in {'TOWN_linen','TOWN_worn','TOWN_oat'}}
        if not tags:
            continue
        islands={}
        for poly in o.data.polygons:
            if poly.material_index in tags:
                for i in poly.vertices:
                    islands.setdefault(i,set()).update(poly.vertices)
        pts=[v.co.copy() for v in o.data.vertices]
        broad=[p.copy() for p in pts]
        quick=[p.copy() for p in pts]
        panel=0
        while islands:
            todo={min(islands)}
            take=set()
            while todo:
                i=todo.pop()
                take.add(i)
                todo.update(islands.pop(i,set())-take)
            if len(take)<20:
                continue
            x0=min(pts[i].x for i in take)
            x1=max(pts[i].x for i in take)
            z0=min(pts[i].z for i in take)
            z1=max(pts[i].z for i in take)
            if not (.4<x1-x0<2.4 and .29<z1-z0<2.3):
                continue
            for i in take:
                u=(pts[i].x-x0)/(x1-x0)
                v=(pts[i].z-z0)/(z1-z0)
                if .04<v<.96:
                    bow=sin(pi*u)*sin(pi*v)*(z1-z0)
                    broad[i].y-=bow*.072
                    quick[i].y+=bow*(u-.5)*.15*(-1 if panel%2 else 1)
            panel+=1
        if panel:
            air=_air(165+sum(map(ord,o.name)))
            _shape(o,'Catch',broad,lambda g:.38+.61*air(g,20.77))
            _shape(o,'Ripple',quick,lambda g:.75*air(g+193,8.54))
            B.linear(o.data.shape_keys)
            total+=1
    return total


def apply():
    """Make the set that is in the scene move."""
    for kind in (_wires,_blinds,_ferry,_gulls,_petals,_airlock,_condenser,_side_light,_grass):
        try:
            count=kind()
            print('MOTION %s %d objects'%(kind.__name__[1:],count))
        except Exception as exc:
            print('MOTION %s 0 objects, skipped (%s)'%(kind.__name__[1:],exc))
