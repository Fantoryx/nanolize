"""Secondary motion for S1 • the air over the village.

The extra elements have their own origins and animation. Nothing in the
builder collections is reparented, retimed, hidden, or modified.
"""
import math
from math import cos, sin, tau
import random

import bpy
from mathutils import Vector, Matrix
import numpy as np
import base

_PREFIX = 'MOTION_'
_FPS = base.FPS
_END = base.FRAMES


def _present(stem):
    return any(o.type == 'MESH' and o.name.startswith(stem) and not o.hide_render
               for o in bpy.context.scene.objects)


def _mesh(col, label, vertices, faces):
    mesh = bpy.data.meshes.new(_PREFIX + label)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    col.objects.link(obj)
    return obj


def _curve(action, path, ix, t, v):
    fc = action.fcurves.new(path, index=ix)
    ks = fc.keyframe_points
    ks.add(len(t))
    ks.foreach_set('co', np.column_stack((t, v)).astype('f').ravel())
    ks.foreach_set('interpolation', np.ones(len(t), np.int32))
    fc.update()


def _move(o, times, positions, quats=None, scales=None):
    action = bpy.data.actions.new(o.name + ' path')
    if quats is not None:
        o.rotation_mode = 'QUATERNION'
    for prop, data in (('location', positions), ('rotation_quaternion', quats), ('scale', scales)):
        if data is None:
            continue
        for k, channel in enumerate(np.asarray(data).T):
            _curve(action, prop, k, times, channel)
    o.animation_data_create().action = action


# One little knot of rock doves, headed for the pigeon loft on house A5.
# It is seen at three points along the flight, always below or well to one
# side of the lanners. Right of course is local X. Beaks point along +Y.
_ROUTE = (
    (-42,55,4,149),(-16,54,-14,146),(1,48,-23,140.25),
    (20,38,-29.5,136.5),(49,31,-47,132),(90,50,-75,117),
    (145,81,-91,98),(185,108,-112,79),(222,122,-131,58),(268,140,-149,40),
    (302,149,-172,29),(324,156,-187,27),(348,168,-201,24),(373,172,-221,22),
    (411,161,-250,14),(456,138,-268,9),(511,131,-302,3),
    (550,156,-307,4),(601,187,-300,2),(645,200,-323,-4),
    (675,188,-341,-6.6),(696,176,-343,-8),(746,151,-324,-7))


def _dove_paths(number, rng):
    """Time separations along a bending line, broadening to either side.

    Choose offsets once, checking the entire trip. Lateral slip, changes
    of height and small variations in each bird's pace are independent.
    """
    t = np.arange(-8, _END+10, 2)
    path = base.spline(_ROUTE)
    tracks = []
    for j in range(number * 24):
        if len(tracks) == number:
            break
        dt = rng.uniform(-5.9, 5.2)
        x = rng.gauss(0, 1.42) - .175*dt
        z = rng.gauss(0, .76) + .04*dt
        if abs(x) > 7.5 or abs(z) > 3.4:
            continue
        shape = base.spline([(f, rng.uniform(-.62,.62),
                             rng.uniform(-.41,.41), rng.uniform(-.85,.85))
                             for f in range(-55, _END+75, 43)])
        delay = np.array([shape(f) for f in t])
        spine = np.array([path(f+dt+d) for f, d in zip(t, delay[:,2])])
        dx, dy = np.gradient(spine,axis=0)[:,:2].T
        right = np.column_stack((dy, -dx)) / np.hypot(dx, dy)[:,None]
        spine[:,:2] += right * (x + delay[:,0])[:,None]
        spine[:,2] += z + delay[:,1]
        if any(np.min(np.sum((p-spine)**2,axis=1)) < .98**2 for p in tracks):
            continue
        tracks.append(spine)
    return t, tracks


def _attitude(p):
    """Crab in the north wind. Bank towards the horizontal acceleration."""
    velocity = np.gradient(p,axis=0)*(_FPS/2)
    acc = np.gradient(velocity,axis=0)*(_FPS/2)
    quats = []
    for v, a in zip(velocity - np.array(base.WIND), acc):
        forward = Vector((v[0],v[1],v[2]*.78+.52)).normalized()
        lateral = Vector((v[1],-v[0],0)).normalized()
        bank = math.atan2(lateral.dot(Vector(a)), max(5,9.81+a[2]))
        right = lateral*cos(bank) - lateral.cross(forward)*sin(bank)
        q = Matrix((right,forward,right.cross(forward))).transposed().to_quaternion()
        if quats and q.dot(quats[-1]) < 0:
            q.negate()
        quats.append(q)
    return quats


def _rock_dove(phase=None):
    """Small closed body, barred coverts, cambered hand, separate tips and fan.
    These span just a few dozen pixels at their closest approach in 4K.
    """
    vv, ff, mm = [], [], []
    def put(v):
        vv.append(v)
        return len(vv)-1
    def face(v,m):
        ff.append(v)
        mm.append(m)
    def spindle(profile, n):
        prev = None
        for y,z,w,h,mat in profile:
            ring = [put((w*cos(tau*i/n),y,z+h*sin(tau*i/n))) for i in range(n)]
            if prev:
                for j in range(n):
                    face((prev[j-1],ring[j-1],ring[j],prev[j]),mat)
            else:
                face(ring,mat)
            prev = ring
        face(ring[::-1],mat)
    spindle([(-.123,.005,.012,.009,3),(-.087,0,.034,.022,3),
             (-.02,-.006,.045,.042,0),(.05,-.005,.049,.052,0),
             (.083,.008,.036,.047,1),(.096,.028,.025,.030,1),
             (.121,.043,.027,.026,1),(.14,.04,.020,.021,1),
             (.147,.035,.011,.009,1),(.17,.03,.002,.002,2)],10)
    for j in range(8):
        root = (j-3.5)*.006
        dx = (j-3.5)*.013
        yend = -.185 + 4*dx*dx
        prev = [put((root+k*.007,-.087,.005)) for k in (-1,1)]
        for u,m in ((.72,0),(.97,2),(1,3)):
            edge = [put((root*(1-u)+u*dx+k*.0075,-.087+u*(yend+.087),.005-.006*u)) for k in (-1,1)]
            face((prev[0],edge[0],edge[1],prev[1]),m)
            prev=edge

    # Upper arm leads the wrist. During recovery the hand folds back,
    # limiting the area it presents on the upstroke.
    if phase is None:
        shoulder, hand, recovery = .13, -.10, 0.
    else:
        shoulder = .28 + .99*cos(phase)
        hand = .11 + 1.18*cos(phase-.61)
        recovery = max(0.,-sin(phase))**1.35
    for side in (-1,1):
        def wing(x, y, z):
            a = min(x,.138)
            b = x-a
            sweep = b*.69*recovery
            b *= 1.-.36*recovery
            tip = min(1,b/.048)
            c = shoulder*(1.-tip)+hand*tip
            return put((side*(.022+a*cos(shoulder)+b*cos(hand)-z*sin(c)),
                        y-sweep,.012+a*sin(shoulder)+b*sin(hand)+z*cos(c)))
        prev = None
        # Primary bases, two dark bars, pale shoulder.
        for x,front,rear in ((0,.061,-.082),(.052,.066,-.093),
                    (.092,.074,-.096),(.103,.075,-.096),(.127,.072,-.10),
                    (.138,.069,-.096),(.168,.056,-.09),(.20,.028,-.075),
                    (.232,.008,-.06),(.258,-.019,-.047)):
            strip = [wing(x,front*(1-u)+rear*u,.008*sin(u*math.pi))
                     for u in (0.,.24,.74,1.)]
            for j in range(3):
                if prev:
                    q = (prev[j],prev[j+1],strip[j+1],strip[j])
                    m = 2 if x>.215 or (j!=0 and x in (.103,.138)) else 0
                    face(q[::side],m)
            prev = strip
        for j in range(8):
            u=j/7
            x=.29-.102*u**1.6
            y=-.04-.104*u
            prev=None
            for s,w in ((0,.017),(.54,.017),(.92,.011),(1,.002)):
                strip=[wing(.146+(x-.146)*s+k*w*u,
                            .021-.078*u+s*(y-.021+.078*u)+k*w*(1.-.6*u),
                            .002-.013*s*s+.003*u) for k in (-1,1)]
                if prev:
                    face((prev[0],strip[0],strip[1],prev[1])[::side],2)
                prev=strip
    return vv, ff, mm


def _dove_beats(obj, poses, rng):
    obj.shape_key_add(name='Set wings')
    obj.data.shape_keys.name=obj.name+' wings'
    # Flurries interspersed with long glides on the descent and shorter
    # pauses as the birds start their homeward turn.
    times = np.arange(-4, _END+5, .45)
    frequency = rng.uniform(5.8,6.65)
    noise = np.interp(times, np.arange(-20,_END+60,32),
                      [rng.uniform(-.28,.26) for _ in np.arange(-20,_END+60,32)])
    turns = rng.random() + np.cumsum((frequency + noise)*.45/_FPS)
    amount = np.zeros(len(times))
    f = rng.uniform(-43,-4)
    while f<_END+15:
        duration = rng.uniform(13,38) if f<400 else rng.uniform(23,59)
        strength = np.clip(np.minimum(times-f,f+duration-times)/3.6,0,1)
        amount = np.maximum(amount,strength*strength*(3-2*strength))
        f += duration + rng.uniform(8,38 if f<400 else 19)
    act = bpy.data.actions.new(obj.name+' beats')
    for j,v in enumerate(poses):
        key = obj.shape_key_add(name='Beat %02d'%j,from_mix=False)
        key.data.foreach_set('co',v)
        weight = amount*np.maximum(0,1-abs((turns-j/len(poses)+.5)%1-.5)*len(poses))
        keep = np.logical_or.reduce((weight>0,np.roll(weight,1)>0,np.roll(weight,-1)>0))
        _curve(act,key.path_from_id('value'),0,times[keep],weight[keep])
    obj.data.shape_keys.animation_data_create().action=act


def _doves(col):
    if not _present('VILLAGE_A5_Loft'):
        return 0
    rng = random.Random(182058)
    def plumage(tag,rgb):
        m=bpy.data.materials.new(_PREFIX+tag)
        m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*rgb,1)
        bs.inputs['Roughness'].default_value=.72
        bs.inputs['Specular IOR Level'].default_value=.26
        return m
    bars=plumage('Slaty bars',(.043,.041,.045))
    bib=plumage('Bottle neck',(.054,.071,.069))
    rump=plumage('Rump',(.415,.416,.373))
    colors=[plumage('Blue',(.102,.119,.136)), plumage('Check',(.063,.064,.081)),
            plumage('Dun',(.255,.182,.141)), plumage('Silver',(.355,.36,.358))]
    t,tracks=_dove_paths(11,rng)
    vv,ff,mm=_rock_dove()
    poses=[np.array(_rock_dove(i*tau/8)[0], 'f').ravel() for i in range(8)]
    for i,p in enumerate(tracks):
        obj=_mesh(col,'Loft %02d'%i,vv,ff)
        obj.scale=(rng.uniform(1.,1.12),)*3
        for m in [colors[(1,1,0,0,1,3,2,1)[i%8]],bib,bars,rump]:
            obj.data.materials.append(m)
        obj.data.polygons.foreach_set('material_index',mm)
        obj.data.polygons.foreach_set('use_smooth',[True]*len(mm))
        _move(obj,t,p,_attitude(p))
        _dove_beats(obj,poses,rng)
    return len(tracks)


def _aerosol(o, albedo, g, step):
    """Only the sun and sky light the particles, the fire is behind the wall."""
    import sky
    m=bpy.data.materials.new(o.name+' particles')
    m.use_nodes=True
    m.cycles.homogeneous_volume=False
    m.cycles.volume_step_rate=step
    nt=m.node_tree
    nt.nodes.clear()
    n=sky._T(nt,_PREFIX)
    out=n.new('ShaderNodeOutputMaterial')
    vol=n.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value=(*albedo,1.)
    vol.inputs['Anisotropy'].default_value=g
    n.link(vol.outputs['Volume'],out.inputs['Volume'])
    o.data.materials.append(m)
    return n,vol.inputs['Density']


def _time(n,seed,rate):
    import sky
    value=n.new('ShaderNodeValue',label='Advection').outputs[0]
    value.default_value=seed
    sky._ramp(value,'default_value',rate/_FPS)
    return value


def _hearth(col, address, x, y, height, drift, age, thickness, seed):
    """A rising thermal turns south as it clears the yard wall.

    Work in coordinates following the plume. Transport the billows up a
    curved, expanding streamtube. Give them an age as well, so each changes
    shape as it travels. The hull encloses only the space the smoke uses.
    """
    vv=[]
    ff=[]
    N=12
    for j in range(17):
        h=j/16
        width=.43+2.14*h+4.1*h*h
        for k in range(N):
            a=tau*k/N
            vv.append((2*width*cos(a),-drift*h*h+2*width*sin(a),height*h))
            if j:
                i=(j-1)*N+k
                l=(j-1)*N+(k+1)%N
                ff.append((i,l,l+N,i+N))
    ff += [tuple(reversed(range(N))),tuple(range(16*N,17*N))]
    o=_mesh(col,'Kitchen '+address,vv,ff)
    o.location=(x,y,base.land_z(x,y)+.28)
    n,out=_aerosol(o,(.72,.796,.867),-.06,1.9)
    pos=n.new('ShaderNodeTexCoord').outputs['Object']
    u,v,z=n.sep(pos)[:3]
    h=n.math('DIVIDE',z,height,clamp=True)
    h2=n.math('MULTIPLY',h,h)
    r=n.math('MULTIPLY_ADD',h2,4.1,n.math('MULTIPLY_ADD',h,2.14,.43))
    across=n.math('DIVIDE',u,r)
    down=n.math('DIVIDE',n.math('MULTIPLY_ADD',h2,drift,v),r)
    # Progress along the curve in seconds. The source end is the
    # fastest-rising, the broad dissipating end moves near the wind speed.
    a=n.math('MULTIPLY_ADD',age*.42,h2,n.math('MULTIPLY',age*.58,h))
    t=n.math('ADD',a,_time(n,seed,-1.))
    uvw=n.xyz(across,down,t)
    turbulence=n.noise(n.vmath('MULTIPLY',uvw,(.34,.34,.47)),1.,2.85,.55,
                        w=_time(n,-seed,.21),dims='4D')
    curl=n.vmath('SUBTRACT',turbulence.outputs['Color'],(.5,.5,.5))
    curls=n.vmath('SCALE',curl,scale=n.math('MULTIPLY_ADD',h,1.5,1.9))
    area=n.vmath('ADD',uvw,curls)
    radius=n.vmath('LENGTH',n.vmath('MULTIPLY',area,(1.,1.,0.)))
    unbent=n.vmath('LENGTH',n.xyz(across,down,0))
    mask=n.math('MULTIPLY',n.ramp(radius,.02,1.25,1.,0.),n.ramp(unbent,1.1,1.86,1.,0.))
    detail=n.noise(n.vmath('MULTIPLY',area,(1.,1.,.67)),1.18,3.4,.605)
    furrow=n.ramp(detail.outputs[0],.28,.66,.13,1.31)
    wisps=n.math('MULTIPLY',n.ramp(turbulence.outputs[0],.25,.69,.24,1.46),furrow)
    strength=n.math('MULTIPLY',n.ramp(z,0,.59),n.ramp(h,.14,.98,1.,0.))
    strength=n.math('MULTIPLY',strength,n.math('DIVIDE',thickness,r))
    n.link(n.math('MULTIPLY',n.math('MULTIPLY',mask,wisps),strength),out)
    return o


def _kitchens(col):
    # Recesses in the yards. Unequal fires, each with a clear rise before
    # the smoke spills downwind over the next roof.
    homes=(('A6',157.6,-321.62,22.,32.,15.6,1.22,17.1),
           ('A4',136.82,-319.8,14.,20.,10.8,.81,8.15),
           ('B0',382.71,-518.4,21.,31.,15.7,.91,45.2),
           ('C3',405.8,-201.0,17.,26.,12.9,.76,26.4))
    count=0
    for pad in homes:
        if _present('VILLAGE_'+pad[0]+'_Walls'):
            _hearth(col,*pad)
            count+=1
    return count


def _toe_marks(arm):
    """Sample the *built* walking action without changing frame. These bones
    are independent and aligned with Y in rest space. A planted pad travels
    with the terrain, then accelerates as it rolls off its toes.
    """
    if not arm.animation_data or not arm.animation_data.action:
        return
    ac=arm.animation_data.action
    channels={(c.data_path,c.array_index):c for c in ac.fcurves}
    dt=1/_FPS
    def track(prop):
        points=np.zeros((_END+1,3))
        for axis in range(3):
            fc=channels.get((prop,axis))
            if fc:
                points[:,axis]=[fc.evaluate(f) for f in range(_END+1)]
        return points
    centres=track('location')
    rot=np.array(arm.rotation_euler.to_matrix()).T
    for bone in arm.data.bones:
        name=bone.name
        pad=name.startswith('leg') and name.endswith('d')
        if not (pad or name.startswith('guide') and '.foot' in name):
            continue
        if bone.parent or (bone.y_axis - Vector((0,1,0))).length > .01:
            continue
        rel=track('pose.bones["'+name+'"].location')
        positions=(rel+np.array(bone.head_local))@rot+centres
        speed=np.linalg.norm(np.diff(positions[:,:2],axis=0),axis=1)/dt
        marks=np.where((speed[:-1]<.63)&(speed[1:]>=.63))[0]+1
        if len(marks)<4:
            continue
        taps=[]
        for f in marks:
            if taps and f-taps[-1][0] < (26 if pad else 17):
                continue
            x,y,z=positions[f]
            if abs(z-base.desert_z(x,y))<.29:
                taps.append((int(f),x,y))
        if len(taps)>3:
            # Carry in the previous stride so the trail exists on frame 1.
            t,x,y=taps[0]
            t1,x1,y1=taps[1]
            taps.insert(0,(2*t-t1,2*x-x1,2*y-y1))
            yield name,pad,taps


def _dust_lobe(col,rng,label,pad,taps):
    # A low puff of fine dust carried off the packed path into the lee.
    # Two lobes alternate for each foot. Both density and size die down
    # before the next contact. No visibility keys or live simulation.
    cube=[(x,y,z) for z in (-1,1) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    sides=[(0,3,2,1),(4,5,6,7)]+[(j,(j+1)%4,4+(j+1)%4,4+j) for j in range(4)]
    o=_mesh(col,'Scuff '+label,cube,sides)
    n,out=_aerosol(o,(.978,.844,.666),.22,1.4)
    p=n.new('ShaderNodeTexCoord').outputs['Object']
    dist=n.vmath('LENGTH',p)
    grain=n.noise(p,2.1,2.8,.56,w=_time(n,rng.uniform(-12,12),.54),dims='4D')
    edge=n.ramp(dist,.08,.99,1,0)
    body=n.math('MULTIPLY',edge,n.ramp(grain.outputs[0],.27,.72,.08,1.7))
    powder=n.new('ShaderNodeValue',label='Dust in suspension').outputs[0]
    n.link(n.math('MULTIPLY',body,powder),out)
    times,centres,scales,rho=[],[],[],[]
    for j,(f,x,y) in enumerate(taps):
        # The lee immediately over the ground is much slower than at sail height.
        life=rng.uniform(1.53,1.99) if pad else rng.uniform(1.08,1.51)
        if j+1<len(taps):
            life=min(life,(taps[j+1][0]-f-1)/_FPS)
        shear=rng.uniform(.31,.52)
        cross=rng.uniform(-.21,.23)
        load=rng.uniform(.63,1.31)*(1. if pad else .61)
        spread=rng.uniform(.84,1.22)*(1. if pad else .69)
        for q in (0,.025,.062,.12,.21,.32,.47,.63,.85,1.):
            t=q*life
            dx=x+cross*t
            dy=y+base.WIND[1]*shear*(t-.19*(1.-math.exp(-t/.19)))
            z=base.desert_z(dx,dy)
            size=spread*(.174+.65*q**.49+.392*q)
            u=base.ease(q/.071)
            centres.append((dx,dy,z+size*(.13+.35*sin(q*math.pi))))
            scales.append((size,size*(1.+.71*q),size*.72))
            times.append(f+t*_FPS)
            rho.append(4.1*u*load*(1.-q)**1.5/(.65+3.*q))
    _move(o,times,centres,scales=scales)
    # Keep the moving grain and the density envelope in the same action.
    act=powder.id_data.animation_data.action
    act.name=o.name+' settle'
    _curve(act,powder.path_from_id('default_value'),0,times,rho)


def _footfalls(col):
    rng=random.Random(1117)
    n=0
    for arm in list(bpy.context.scene.objects):
        if not (arm.type=='ARMATURE' and arm.name.startswith('LIFE_Caravan_Travellers')):
            continue
        if not _present('LIFE_Caravan_Travellers'):
            continue
        for name,pad,taps in _toe_marks(arm):
            for side in range(2):
                _dust_lobe(col,rng,name+' '+str(side),pad,taps[side::2])
                n+=1
    return n


def apply():
    """Make the set that is in the scene move."""
    if bpy.data.collections.get('MOTION'):
        return
    col=bpy.data.collections.new('MOTION')
    bpy.context.scene.collection.children.link(col)
    for label,fn in [('rock doves',_doves), ('cooking smoke',_kitchens), ('dust off the path',_footfalls)]:
        before=len(col.objects)
        try:
            n=fn(col)
            print('MOTION %s: %d objects'%(label,n))
        except Exception as exc:
            for obj in list(col.objects)[before:]:
                bpy.data.objects.remove(obj,do_unlink=True)
            print('MOTION %s: 0 objects (%s)'%(label,exc))
