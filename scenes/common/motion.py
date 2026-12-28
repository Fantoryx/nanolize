"""Court 04 | secondary movement in the empty parts of the hall.
All dynamics and lighting curves are evaluated here, at assembly time.
World space, metres, base story seconds. No dependency on the active camera.
"""
import math
from random import Random

import bpy
import numpy as np
from mathutils import Vector as V

import base as B


def _still(o):
    if not o or o.library or o.animation_data or o.hide_render or o.constraints:
        return False
    if o.data and (o.data.library or o.data.animation_data or getattr(o.data, 'shape_keys', None)):
        return False
    return o.parent is None


def _filament(i, clock):
    # Defective contacts, not a repeated intensity cycle. The two scorched
    # fittings are less reliable. Give the filament thermal inertia both ways.
    rng = Random(20841 + i*17)
    dt = 1/120
    t = -2.
    hot = 1.
    change = -2.
    dips = (
        ((.71, 1.079, .23), (1.135, 1.174, .50), (11.306, 11.64, .49)),
        ((11.62, 12.01, .62),),
        ((2.06, 2.26, .51), (3.97, 4.14, .61), (15.07, 15.32, .67)),
        ((2.88, 2.953, .54), (3.08, 3.48, .14), (3.57, 3.62, .49), (15.91, 16.21, .25)),
    )[i]
    weak = i in (0,3)
    result = []
    # Warm up before story t=0. Always integrate from the same epoch.
    while t < clock[-1][1]+dt*2:
        if t >= change:
            change = t + rng.uniform(.06,.34)
            drive = rng.uniform(.88,1.16) if weak else rng.uniform(.93,1.09)
            if t > 4.8 and rng.random() < (.11 if weak else .04):
                drive *= rng.uniform(.37,.76)
        goal = drive
        for a,b,level in dips:
            if a <= t < b:
                goal *= level
        hot += (goal-hot)*(1-math.exp(-dt/(.078 if hot<goal else .094)))
        result.append(hot)
        t += dt
    return np.interp([(t+2)/dt for f,t in clock], np.arange(len(result)), result)


def _opals(clock):
    touched = 0
    for ob in bpy.context.scene.objects:
        if not (ob.name.startswith('HALL_Opal_') and ob.type=='MESH' and _still(ob)):
            continue
        slot = ob.name.split('.')[0].rsplit('_',1)[-1]
        if not slot.isdigit() or int(slot)>=4:
            continue
        for mat in ob.data.materials:
            if not mat or not mat.name.startswith('HALL_EMIT_Opal') or mat.library or mat.animation_data:
                continue
            tree = mat.node_tree
            if not tree or tree.animation_data or tree.library:
                continue
            for node in tree.nodes:
                if node.type not in ('BSDF_PRINCIPLED','EMISSION'):
                    continue
                strength = node.inputs.get('Emission Strength' if node.type=='BSDF_PRINCIPLED' else 'Strength')
                if strength is None or strength.is_linked or strength.default_value <= 0:
                    continue
                nominal = strength.default_value
                for (f,_),level in zip(clock,_filament(int(slot),clock)):
                    strength.default_value = nominal * level
                    strength.keyframe_insert('default_value',frame=f)
                B.linear(tree)
                touched += 1
                break
    return touched



def _bake(label, material, faces, states):
    """One constant-topology mesh. Absolute shapes work on either shutter edge."""
    name = 'MOTION_' + label
    if bpy.data.objects.get(name):
        return None
    ob = None
    for f,points in states:
        v = np.ascontiguousarray(points, dtype=np.float32).reshape((-1,3))
        if ob is None:
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(v.tolist(), [], faces)
            mesh.materials.append(material)
            mesh.update()
            ob = bpy.data.objects.new(name,mesh)
            B.collection('MOTION').objects.link(ob)
            block = ob.shape_key_add(name='Basis',from_mix=False)
            keys = mesh.shape_keys
            keys.name = name
            keys.use_relative = False
        else:
            block = ob.shape_key_add(name='Exposure %03d'%f,from_mix=False)
            block.data.foreach_set('co',v.ravel())
        block.interpolation='KEY_LINEAR'
        keys.eval_time = block.frame
        keys.keyframe_insert('eval_time',frame=f)
    if ob:
        B.linear(keys)
        keys.animation_data.action.name = name + ' | story time'
    return ob


def _cotton():
    # An unlit shred in the shade should all but disappear. No emission.
    m = bpy.data.materials.new('MOTION_Cotton fly')
    m.use_nodes = True
    nt = m.node_tree
    nodes = nt.nodes
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    front = nodes.new('ShaderNodeBsdfDiffuse')
    back = nodes.new('ShaderNodeBsdfTranslucent')
    mix = nodes.new('ShaderNodeMixShader')
    front.inputs['Color'].default_value = (.76,.665,.476,1.)
    front.inputs['Roughness'].default_value = .71
    back.inputs['Color'].default_value = (.93,.797,.58,1.)
    mix.inputs[0].default_value = .62
    front.location = (-520,115)
    back.location = (-520,-55)
    mix.location = (-210,110)
    nt.links.new(front.outputs[0],mix.inputs[1])
    nt.links.new(back.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    return m


# Small tufts at the edges of the open panes, separated by long bare patches.
# (epoch, loose fibre length in mm, centre of drift in world space)
_POCKETS = (
    (.72, 3.7,(-3.097,-1.032,1.848)), (.72, 2.2,(-3.400,-.934,1.862)),
    (.72, 2.8,(-3.535,-.969,1.710)), (.72, 4.1,(-3.064,-.529,1.801)),
    (.72, 2.7,(-3.454,-.273,1.903)), (.72, 1.7,(-3.404,-.448,1.943)),
    (3.1, 3.1,(2.737,1.388,1.572)), (3.1, 3.8,(2.865,1.243,1.751)),
    (3.1, 5.0,(3.349,1.210,1.850)), (3.1, 5.2,(2.595,1.19,1.630)),
    (3.1, 6.2,(3.563,1.931,1.794)), (3.1, 4.1,(2.924,.660,1.711)),
    (11.7, 5.7,(-2.518,-.484,1.453)), (11.7, 4.0,(-3.366,-.763,1.503)),
    (11.7, 3.5,(-3.220,-.301,2.026)), (11.7, 4.2,(-2.006,.400,1.364)),
    (11.7, 5.4,(-2.890,.535,1.697)), (11.7, 5.2,(-3.219,.416,2.023)),
    (13.35, 2.5,(-1.941,-.365,2.841)), (13.35, 2.9,(-.802,-.460,2.723)),
    (13.73, 4.6,(.089,.138,1.524)), (13.73, 5.0,(.942,1.235,1.311)),
    (13.73, 6.5,(3.449,.488,1.409)), (13.73, 4.9,(1.131,.885,.787)),
    (12.93, 9.2,(-4.102,-1.378,.869)), (12.93, 7.5,(-3.610,-1.150,1.559)),
    (12.93, 10.7,(-3.009,.803,.819)), (12.93, 9.4,(-4.108,-.719,2.204)),
    (12.93, 6.2,(-2.011,-.626,1.353)), (12.93, 9.5,(-.242,1.902,3.615)),
    (12.93, 8.3,(-3.206,-1.596,.515)), (12.93, 7.4,(-.789,-.557,.818)),
    (7.8, 7.2,(-1.166,-.313,2.470)), (7.8, 11.1,(-.262,1.336,3.518)),
    (7.8, 8.6,(1.480,-.892,1.630)), (7.8, 9.8,(.858,-1.156,.958)),
    (7.8, 7.5,(1.751,.614,2.437)), (7.8, 9.5,(-2.054,-1.356,1.255)),
    (7.8, 11.6,(2.614,1.042,2.884)), (7.8, 8.5,(3.694,.031,1.140)),
    (18., 9.2,(-2.366,-.037,.647)), (18., 8.9,(1.197,.264,1.514)),
    (18., 8.6,(-2.038,-.872,2.206)), (18., 9.9,(2.688,.486,1.288)),
    (18., 10.5,(.373,.758,2.130)), (18., 10.1,(1.549,1.581,1.946)),
)


def _wake(t):
    # Leading faces, trailing edges and the two ends of each string bed.
    pts = []
    for a in B.ACTORS:
        parts = B.pose(a,t)
        for name,off,radius in (
            ('HEAD',(.133,0,.083),.38), ('CHEST',(.109,0,.043),.54),
            ('HAND_R',(.04,0,0),.263), ('HAND_L',(.04,0,0),.263),
            ('GRIP',(0,0,B.BED+.107),.30), ('GRIP',(0,0,B.BED-.107),.26),
            ('SHIN_L',(0,0,-.13),.34), ('SHIN_R',(0,0,-.13),.34)):
            p,q = parts[name]
            pts.append((*tuple(p+q@V(off)),radius))
        if a==B.RED:
            torso = parts['CHEST']
    return np.array(pts),torso


def _stream(clock, origin, size, rng):
    """Integrate transport on a 48 Hz physical clock. A flutter carries on
    in the eddy after the paddle or the gripper has already gone past."""
    n = len(origin)
    dt = 1/48
    start = -3*dt
    end = clock[-1][1]+2*dt
    ticks = np.arange(start,end+dt,dt)
    drift = rng.uniform((-.034,-.023,-.027),(-.011,.016,-.012),(n,3))
    drift[:,2:] -= .0023*size
    # Threadlike flocks share the draught but take different paths.
    p = origin[:,2:] + (start-origin[:,0:1])*drift
    ang = rng.uniform(-math.pi,math.pi,(n,3))
    spin = rng.uniform(-2.74,2.74,(n,3))
    gust = rng.standard_normal((int(ticks[-1]*3)+6,n,3))
    carried = np.zeros_like(p)
    twist = np.zeros_like(p)
    prev,_ = _wake(start-dt)
    result = []
    for t in ticks:
        cur,(c,q) = _wake(t)
        surf = cur[:,:3] - prev[:,:3]
        # Distance to the swept centre line. The rapid smash can move well
        # over the width of the frame between two integration steps.
        d = p[None,:,:] - prev[:,None,:3]
        travel = np.sum(surf*surf,axis=1)[:,None]
        u = np.clip(np.einsum('ijk,ik->ij',d,surf)/(travel+1.e-14),0.,1.)
        d -= u[:,:,None]*surf[:,None,:]
        d2 = np.einsum('ijk,ijk->ij',d,d)
        i,j = np.where((d2 < cur[:,3:4]**2) & (travel>1.e-12))
        if len(i):
            arm = d[i,j]/cur[i,3:4]
            w = (1.-np.sum(arm*arm,axis=1,keepdims=True))**2
            roll = np.cross(surf[i],arm)
            # Accelerate in the wake and deflect out around the steel.
            forward = surf[i] + arm*np.sqrt(travel[i]) + .61*roll
            np.add.at(carried,j,.32*w*forward)
            np.add.at(twist,j,18*w*roll)
        k = (t-start)*3
        a = int(k)
        jet = gust[a]+(gust[a+1]-gust[a])*B.smooth(k-a)
        v = drift + .016*jet
        # Inflow to the opening on RED's chest, turning in the direction
        # of blade travel. Vanishes with the aperture when the doors shut.
        if t > B.T(277):
            axis = np.asarray(q@B.X)
            delta = p-np.asarray(c)
            x = delta@axis
            r = delta-x[:,None]*axis
            gain = B.ramp(t,B.T(277),B.T(289))*np.exp(-np.sum(r*r,axis=1)*7.)
            gain *= np.clip((x-.15)/.18,0,1)*np.clip((1.12-x)/.65,0,1)
            v += gain[:,None]*(-axis*.44-r*.85+.81*np.cross(axis,r))
        p += v*dt + carried*.20
        ang += (spin+.68*jet)*dt + twist*.20
        carried *= .8
        twist *= .8
        prev = cur
        result.append(np.column_stack((p,ang)))
    for f,t in clock:
        k = (t-start)/dt
        j = int(k)
        sample = result[j] + (result[j+1]-result[j])*(k-j)
        yield f,sample[:,:3],sample[:,3:]


def _transmission(points):
    # Extinguish under mullions. Geometry still shadows every shred.
    uv = (points[:,:2] + (B.ROOF_Z-points[:,2:3])*np.array(B.SUN_TO[:2])
          -np.array(B.SKYLIGHT[::2]))/B.PANE
    out = np.zeros(len(points))
    valid = np.all((uv>=0)&(uv<np.array(B.GRID)),axis=1)
    grid = uv[valid].astype(int)
    tr = np.array(B.PANES)[grid[:,1],grid[:,0]]
    width = .5 - np.max(np.abs(uv[valid]-grid-.5),axis=1)
    out[valid] = np.clip((tr-.09)*2.4,0,1)*np.clip((width-.008)*13,0,1)
    out *= np.clip((points[:,2]-.08)*5.,0,1)
    return out*out*(3.-2.*out)


def _lint(clock):
    if bpy.data.objects.get('MOTION_Spun lint'):
        return 0
    if not any(o.name.startswith('ROOF_Pane') and o.type=='MESH' for o in bpy.context.scene.objects):
        return 0
    rng = np.random.default_rng(13076)
    samples = []
    for t,s,c in _POCKETS:
        samples.append((t,s,*c))
        for k in range(rng.choice([0,1,1,2,3,6])):
            r = .016*s
            samples.append((t,s*rng.uniform(.32,.76),*(rng.normal(c,(r,r,r*.7)))))
    src = np.array(samples)
    n = len(src)
    size = src[:,1:2]
    # Two folded, splitting ribbons rather than points or flat sprites.
    proto = np.array([(-.10,-.05,-.57),(-.01,0,-.52),(-.21,.04,-.17),
                      (.09,.035,-.23),(-.19,-.08,.06),(.18,.01,.12),
                      (-.12,.035,.25),(.13,.08,.21),(-.13,.16,.41),
                      (-.086,.14,.49),(.10,.21,.51),(.112,.15,.43),
                      (.09,-.168,-.07),(-.017,-.16,.18)])
    strip = [(0,1,3,2),(2,3,5,4),(4,5,7,6),(6,7,9,8),(7,5,11,10),(3,12,13,6)]
    faces = [tuple(i*len(proto)+v for v in face) for i in range(n) for face in strip]
    proto = proto[None,:,:]*rng.uniform(.71,1.33,(n,len(proto),3))
    # Coarser picks of fluff open out into wider fans.
    broad=np.clip((size-3.)/4.,0,1)
    proto *= (size*(1.+.29*broad))[:,:,None]*.001
    proto[:,:,0:2] *= (1.+.57*broad)[:,:,None]
    proto[:,:,0] *= rng.uniform(.56,1.12,(n,1))
    def states():
        for f,p,theta in _stream(clock,src,size,rng):
            v = proto.copy()
            for j,(a,b) in enumerate(((0,2),(1,2),(0,1))):
                c,s = np.cos(theta[:,j:j+1]),np.sin(theta[:,j:j+1])
                x,y = v[:,:,a],v[:,:,b]
                v[:,:,a],v[:,:,b] = x*c-y*s,x*s+y*c
            factor = np.maximum(.001,_transmission(p))
            yield f,p[:,None,:]+v*factor[:,None,None]
    obj = _bake('Spun lint',_cotton(),faces,states())
    if obj:
        obj.visible_shadow = False
        obj['tufts'] = n
        return 1
    return 0



def _weave(label, base, dye):
    """Painted weave. The reverse of old athletic tape is much less opaque."""
    m = bpy.data.materials.new('MOTION_'+label)
    m.use_nodes = True
    nt=m.node_tree
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    nt.nodes.clear()
    out=node('OutputMaterial',350,0)
    shade=node('BsdfPrincipled',-155,0)
    shade.inputs['Roughness'].default_value=.78
    shade.inputs['Sheen Weight'].default_value=.165
    gauge=node('Attribute',-1140,0)
    gauge.attribute_name='MOTION_dye'
    cloth=node('MixRGB',-840,100)
    cloth.inputs[1].default_value=(*base,1)
    cloth.inputs[2].default_value=(*dye,1)
    ink=node('MixRGB',-490,40)
    ink.blend_type='MULTIPLY'
    ink.inputs[0].default_value=1.
    back=node('BsdfTranslucent',-150,194)
    mix=node('MixShader',115,150)
    mix.inputs[0].default_value=.205
    nt.links.new(gauge.outputs['Fac'],cloth.inputs[0])
    nt.links.new(cloth.outputs[0],ink.inputs[1])
    wear=node('Attribute',-840,-170)
    wear.attribute_name='MOTION_wear'
    nt.links.new(wear.outputs['Fac'],ink.inputs[2])
    nt.links.new(ink.outputs[0],shade.inputs['Base Color'])
    nt.links.new(ink.outputs[0],back.inputs[0])
    nt.links.new(shade.outputs[0],mix.inputs[1])
    nt.links.new(back.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    return m


def _draught(clock,length,near):
    # Forced, damped pendulum for the centre of mass, with shortening
    # response times towards the narrow, split edges. Pre-roll for 5 s.
    import sys
    gusts=getattr(sys.modules.get('region_bay'),'GUSTS',())
    seed=614 if near else 336
    rng=Random(seed)
    dt=1./144
    ticks=np.arange(-5,clock[-1][1]+.06,dt)
    angle=twist=curl=da=dtw=dc=0.
    breeze=eddy=wobble=0.
    history=[]
    steps=[(B.T(f), .16 if a==B.RED else .069)
           for f,a in dict.fromkeys((f,a) for f,a,s in B.DUST_EVENTS)]
    rate=math.sqrt(1.52*B.G/length)
    for t in ticks:
        breeze += dt*(-3.2*breeze)+.056*rng.gauss(0,1)
        eddy += dt*(-13*eddy)+.149*rng.gauss(0,1)
        wobble += dt*(-31*wobble)+.295*rng.gauss(0,1)
        wind=breeze
        for item in gusts:
            if len(item)==3:
                peak,span,magnitude=item
                u=(t-peak-(.23 if near else .07))/max(.01,span)
                wind += (.22 if near else .32)*magnitude*math.exp(-u*u)
        # Slab vibration travels to the fixing first. The draught follows.
        for when,force in steps:
            age=t-when
            if .009 < age < .009+dt:
                da+=force*rate*(.42 if near else .094)
            if near and .10 < age < .91:
                wind -= force*math.exp(-((age-.39)/.201)**2)
        da += dt*(rate*rate*(1.07*wind+.124*eddy-math.sin(angle))-.88*rate*da)
        dtw += dt*(2.35*rate**2*(1.21*wind+.42*eddy-twist)-1.64*rate*dtw)
        dc += dt*(8.6*rate**2*(.72*wobble+.46*eddy-curl)-2.9*rate*dc)
        angle+=dt*da
        twist+=dt*dtw
        curl+=dt*dc
        history.append((angle,twist,curl))
    return ticks,np.array(history)


def _streamer(clock, pin, radius, near):
    """A gauze repair tied around an existing vertical fixing. Keep
    the wrap on the pin and let the end flow away from the steel."""
    length,width = ((.173,.022) if near else (.595,.096))
    label = 'Downhaul binding' if near else 'West aisle tape'
    if bpy.data.objects.get('MOTION_'+label):
        return 0
    if near:
        mat = _weave(label,(.568,.465,.305),(.122,.168,.157))
    else:
        mat = _weave(label,(.801,.756,.639),(.472,.184,.098))
    ticks,history = _draught(clock,length,near)
    rng=np.random.default_rng(453 if near else 2152)
    rows,cols = 44,13
    along=np.linspace(0.,1.,rows)
    cross=np.linspace(-.5,.5,cols)[None,:]
    u=along[:,None]
    # Uneven torn hem. Leave two thin lengths of warp below the old ink.
    tear=rng.uniform(-.016,.015,(1,cols))
    tear[:,2]-=.083
    tear[:,8]-=.062
    end=1+tear+cross*.067
    strip=u+u**5*(end-1.)
    ripples=.10*np.sin(10*cross+3*u)+.063*np.cos(21*cross-7*u)
    loss=rng.uniform(.61,1.,(rows,cols))*(.92+.096*np.sin(51*strip+9*cross))
    loss*=.62+.38*np.minimum(1.,strip*4.)
    if near:
        pattern=np.clip(.2+np.sin((strip+cross*.076)*10.2-1.)*1.9,0,1.)
    else:
        pattern=np.clip(.24+np.sin((strip-cross*.142)*19.8+3.)*2.8,0,1.)
    pattern*=rng.uniform(.61,1.,(rows,cols))
    faces=[]
    for j in range(rows-1):
        for k in range(cols-1):
            idx=j*cols+k
            if (j>=rows-4 and k in (4,9)) or (k==0 and j in (20,21,22)):
                continue
            faces.append((idx,idx+cols,idx+cols+1,idx+1))
    n=rows*cols
    # A tight double turn around the fixture with an overlapping end.
    helix=[]
    for j in range(53):
        s=j/52
        a=-math.pi*.68+math.tau*1.17*s
        r=radius+(.00037 if near else .00072)+width*.034*s
        centre=np.array(pin)+(r*math.cos(a),r*math.sin(a),width*.11*(s-.61))
        for k in range(4):
            helix.append(centre + np.array((0.,0.,width*.37*(k/3-.5))))
            if j and k:
                i=n+j*4+k
                faces.append((i-5,i-1,i,i-4))
    val=np.r_[pattern.ravel(),np.full(len(helix),.51)]
    tone=np.r_[loss.ravel(),np.full(len(helix),.755)]
    centreline=np.asarray(pin)+[0,-radius-width*.021,0]
    row_lag=(.088 if near else .203)*along
    pitch=(.51 if near else -.35)
    def states():
        for f,t in clock:
            a,b,c=[np.interp(t-row_lag,ticks,x) for x in history.T]
            # Cotton is less mobile than the thin plastic left on the
            # balustrade. Ease into the travel limit as the tape twists.
            limit=.43 if near else .55
            drive=(.54 if near else .67)*a*(.41+along)
            # This tape has set in a crease towards the open stair. Keep the
            # hem west of the raised concrete shoe even in the return gust.
            if not near:
                drive -= .199
            slide=limit*np.tanh((drive+pitch*np.exp(-5*along)+.21*along**3*c)/limit)
            if not near:
                # Free to bend down the aisle. When the wind reverses the
                # outer edge straightens against its crease.
                slide=.104-.092*np.logaddexp(0.,(.104-slide)/.092)
            forward=.044+.042*(b+.65)**2+.76*np.exp(-17*along)
            tangent=np.stack((np.sin(slide),-forward,-np.cos(slide)),axis=1)
            tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
            mid=centreline+(np.cumsum(tangent,axis=0)-tangent)*(length/(rows-1))
            twist=.17+.48*np.sin(4.2*along-.8)+b*(1.6*along+.30)+.86*along**2*c
            side=np.stack((np.cos(twist),np.sin(twist),np.zeros(rows)),axis=1)
            normal=np.cross(tangent,side)
            normal/=np.linalg.norm(normal,axis=1,keepdims=True)
            side=np.cross(normal,tangent)
            pinch=.30+.7*(1-np.exp(-14*u))
            lift=pinch*(ripples+.22*c[:,None]*cross**2*u**3)
            verts=mid[:,None,:]+width*((cross*pinch)[:,:,None]*side[:,None,:]
                      +lift[:,:,None]*normal[:,None,:])+length*(strip-u)[:,:,None]*tangent[:,None,:]
            yield f,np.vstack((verts.reshape(-1,3),helix))
    obj=_bake(label,mat,faces,states())
    if obj is None:
        return 0
    mesh=obj.data
    attr=mesh.attributes.new('MOTION_dye','FLOAT','POINT')
    attr.data.foreach_set('value',val.astype('f'))
    attr=mesh.attributes.new('MOTION_wear','FLOAT','POINT')
    attr.data.foreach_set('value',tone.astype('f'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    mesh.update()
    return 1


def _aisle(clock):
    rail=bpy.data.objects.get('BAY_Pipe_rail')
    if not _still(rail) or rail.type!='MESH':
        return 0
    # Infer the centre of the upright from its actual first straight run.
    pts=[rail.matrix_world@v.co for v in rail.data.vertices]
    pts=[v for v in pts if .966<v.z<.988 and v.y<B.ROWS[0][0]-.17]
    if len(pts)<6:
        return 0
    centre=sum(pts,V())/len(pts)
    radius=sum((p-centre).xy.length for p in pts)/len(pts)
    if not (.019<radius<.026 and abs(centre.x-(B.STAIR_X+.30))<.065):
        return 0
    return _streamer(clock,(centre.x,centre.y,.917),radius,False)


def _binding(clock):
    part=bpy.data.objects.get('NET_Downhaul -1')
    if not _still(part) or part.type!='MESH':
        return 0
    pin=V((.004,-B.POST_Y-.036,B.NET_H-.102))
    # Tie to the ferrule, never to the deforming net lattice or the tape.
    if sum((part.matrix_world@v.co-pin).length<.008 for v in part.data.vertices)<8:
        return 0
    return _streamer(clock,tuple(pin),.005,True)



def _sling_wave(clock,length,east):
    """Long drop on a lifting belt. Gravity resists the lateral draught.
    The heavy eye at the foot gets there before the strap untwists."""
    r=Random(905 if east else 724)
    dt=.01
    ticks=np.arange(-12,clock[-1][1]+.08,dt)
    w=math.sqrt(1.27*B.G/length)
    y=z=v=spin=gust=eddy=0.
    samples=[]
    for t in ticks:
        gust+=-gust*dt*.94+.15*r.gauss(0,1)
        eddy+=-eddy*dt*2.3+.21*r.gauss(0,1)
        v+=dt*(.134*gust-w*w*y-.41*w*v)
        spin+=dt*(.59*eddy-1.78*z-.72*spin)
        y+=dt*v
        z+=dt*spin
        samples.append((y,z))
    samples=np.array(samples)
    for f,t in clock:
        swing,turn=(np.interp(t,ticks,s) for s in samples.T)
        yield f,.245*math.tanh(swing/.215),turn


def _sling(clock,east):
    # Two disused lifting belts by opposite end walls, clear of the court.
    # One on the bottom flange of a raised beam, one on the low purlin.
    beam=bpy.data.objects.get('ROOF_Purlins')
    wall=bpy.data.objects.get('HALL_End_wall_'+('Umber' if east else 'Cold'))
    if not _still(beam) or not _still(wall) or beam.type!='MESH':
        return 0
    label='East lift eye' if east else 'West lift eye'
    if bpy.data.objects.get('MOTION_'+label):
        return 0
    x,y,h,foot,width=((B.SKYLIGHT[1]+.96,8.61,B.ROOF_Z-.138,1.025,.046)
                      if east else (-12.1,-.28,B.HIGH_Z-.14,1.095,.054))
    # Verify the roof flange.
    good,hit,_,_=beam.ray_cast(V((x,y,h-.24)),V((0,0,1)),distance=.27)
    if not good or abs(hit.z-h)>.02:
        return 0
    h=hit.z+.001
    length=h-foot
    # Material coordinates are distance from support, width and thickness.
    coords=[]
    faces=[]
    dye=[]
    wear=[]
    def tape(path,span,thick,ink,faded):
        for j,(s,d,e) in enumerate(path):
            i=len(coords)
            for a,b in ((-.50,-.35),(-.44,-.5),(.44,-.5),(.50,-.35),
                        (.50,.35),(.44,.5),(-.44,.5),(-.50,.35)):
                coords.append((s,d+a*span,e+b*thick))
                dye.append(ink)
                wear.append(faded*(.82 if abs(a)>.47 else 1.))
            if j:
                for k in range(8):
                    l=(k+1)%8
                    faces.append((i-8+k,i-8+l,i+l,i+k))
            if j==0:faces.append(tuple(range(i+7,i-1,-1)))
        faces.append(tuple(range(i,i+8)))
    # Crosshead, plain web, a double keeper, doubled-back eye at its end.
    tape([(0,0,0),(.089,0,0)],width*1.93,.076,.89,.75)
    tape([(s,0,0) for s in np.linspace(.072,length-.255,70)],width,.005,.97,.85)
    tape([(length-s,0,0) for s in (.375,.287,.256)],width*1.42,.026,.79,.56)
    for dist in (.350,.307):
        tape([(length-dist,0,0),(length-dist+.018,0,0)],width*1.51,.031,.31,.79)
    eye=[]
    for a in np.linspace(-math.pi,math.pi,37):
        eye.append((length-.136+.136*math.cos(a),.009*math.sin(a),
                    .062*math.sin(a)*(.51+.49*math.cos(a))))
    tape(eye,width*.88,.007,.72,.92)
    tape(eye[14:23],width*1.03,.014,.17,.81)
    s,u,v=np.array(coords).T
    relative=s/length
    orient=.47 if east else -.62
    def states():
        for f,dy,rotation in _sling_wave(clock,length,east):
            phi=orient+relative*(rotation*1.4+.72*np.sin(relative*5.2))
            centre_y=y+dy*relative+.012*np.sin(relative*10.5)*relative
            cx=x+.027*relative*rotation
            yield f,np.stack((cx+u*np.sin(phi)+v*np.cos(phi),
                              centre_y+u*np.cos(phi)-v*np.sin(phi),
                              h-s+.5*dy**2*relative/length),axis=1)
    mat=_weave(label,(.466,.379,.256),(.055,.047,.041))
    obj=_bake(label,mat,faces,states())
    if not obj:
        return 0
    for key,values in (('dye',dye),('wear',wear)):
        att=obj.data.attributes.new('MOTION_'+key,'FLOAT','POINT')
        att.data.foreach_set('value',np.asarray(values,dtype='f'))
    obj.data.update()
    return 1



def apply():
    """Make the set that is in the scene move."""
    for name,fn in (
        ('opal diffusers',_opals),
        ('spun lint',_lint),
        ('old aisle tape',_aisle),
        ('loose downhaul wrap',_binding),
        ('west hoist',lambda c: _sling(c,False)),
        ('east hoist',lambda c: _sling(c,True)),
    ):
        try:
            count = fn(tuple(B.frames()))
            print(f"MOTION {name}: {count} object{'s' if count!=1 else ''}")
        except Exception as exc:
            print(f'MOTION {name}: 0 objects ({exc})')
