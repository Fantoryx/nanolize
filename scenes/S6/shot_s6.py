"""S6. Follow the edge down to the wood, come back with the board."""
import math
from math import sin, cos, radians, degrees, hypot, sqrt, asin, atan
import numpy as np
import bpy
from mathutils import Vector
import base as B
import filmlook


def spline(rows):
    """Continuous velocity and acceleration across the marks, including the turn."""
    marks = np.asarray(rows, dtype=float)
    t, values = marks[:, 0], marks[:, 1:]
    gaps = np.diff(t)
    slopes = np.diff(values,axis=0) / gaps[:,None]
    a, b = np.eye(len(t)), np.zeros_like(values)
    for i in range(1, len(t)-1):
        u,v = gaps[i-1:i+1]
        a[i,i-1:i+2] = u,2*(u+v),v
        b[i] = 6*(slopes[i]-slopes[i-1])
    acc = np.linalg.solve(a,b)
    def at(f):
        i = max(0,min(len(t)-2,int(t.searchsorted(f))-1))
        h = gaps[i]
        v = (f - t[i])/h
        u = 1-v
        return u*values[i]+v*values[i+1] + h*h/6 * (
            (u*u*u-u)*acc[i]+(v*v*v-v)*acc[i+1])
    return at


def ramp(x, start, end):
    u = max(0., min(1.,(x-start)/(end-start)))
    return u*u*u*(10. + u*(6.*u - 15.))


def frame_on(z,theta,r,lens,u,v,height):
    """Set a mark in frame without roll. Return azimuth, pitch and axial depth."""
    dx = (u-.5)*36/lens
    dy = (.5-v)*20.25/lens
    dz = height-z
    depth = hypot(r,dz)/sqrt(1+dx*dx+dy*dy)
    b = -180-theta-degrees(asin(dx*depth/r))
    p = degrees(asin(dz/(depth*sqrt(1+dy*dy)))-atan(dy))
    return b,p,depth


def boundary(f):
    """Read the common rail in the local keyframe coordinates."""
    g=B.gf(f)
    x,y,z,_,_,l,d,a=B.camera_at(g)
    X,Y,Z=B.CUT
    u,v,depth=B.project(g,(X,Y,Z+.046))
    return (f,hypot(x-X,y-Y),degrees(math.atan2(X-x,y-Y)),z,l,u,v,d-depth,a)

# Preserve the iris track independently of the camera marks.
_stop = spline([
    *[(f,boundary(f)[-1]) for f in (5,6,7)],
    ( 11,  7.0),     ( 15,  7.6),     ( 23,  8.8),     ( 31,  9.7),
    ( 44, 10.3),     ( 56, 10.6),     ( 67, 10.9),     ( 79, 10.6),
    ( 89, 10.1),     ( 98,  9.7),     (104,  9.4),     (112,  9.1),
    (119,  8.6),     (123,  7.5),     (125,  6.9),
    *[(f,boundary(f)[-1]) for f in (128,129,130)],
])

# Camera arc from north toward west around the board. At each mark specify
# radius, angle, height, horizontal gate lens, the image coordinates of the
# middle of the pear, focus trim (m), and stop.
_move = spline([
    boundary(5),boundary(6),boundary(7),
    ( 11, 0.712, 13.0, 1.058, 43.3, 0.490, 0.572, -0.014,  7.0),
    ( 15, 0.706, 14.5, 1.108, 44.4, 0.485, 0.612, -0.011,  7.6),
    ( 23, 0.672, 21.5, 1.215, 46.6, 0.476, 0.672, -0.010,  8.8),
    ( 34, 0.620, 33.5, 1.283, 48.6, 0.480, 0.700, -0.006,  9.8),
    ( 44, 0.587, 41.5, 1.322, 49.5, 0.500, 0.692, -0.005, 10.3),
    ( 56, 0.570, 46.0, 1.355, 49.5, 0.506, 0.700, -0.008, 10.6),
    ( 67, 0.568, 47.0, 1.375, 49.0, 0.498, 0.690, -0.002, 10.9),
    ( 79, 0.595, 47.5, 1.400, 48.7, 0.484, 0.630, -0.004, 10.6),
    ( 89, 0.640, 47.5, 1.423, 48.4, 0.476, 0.562, -0.007, 10.1),
    (100, 0.685, 47.0, 1.425, 48.0, 0.462, 0.540, 0.006,  9.7),
    (109, 0.712, 45.5, 1.382, 48.0, 0.452, 0.530, 0.017,  9.2),
    (116, 0.730, 42.8, 1.290, 48.0, 0.450, 0.535, 0.017,  8.9),
    (122, 0.742, 39.7, 1.187, 47.3, 0.456, 0.561, 0.011,  7.7),
    boundary(128),boundary(129),boundary(130),
])

# Shared 336|337 tilt, starting at the outgoing shutter handle of S5.
_IN = (
    (-2.089, -0.919, 1.033, -184.44, 12.22, 41.90),
    (-2.094, -0.904, 1.016, -185.25, 10.50, 41.98),
    (-2.099, -0.895, 1.005, -186.00, 8.81, 42.06),
    (-2.105, -0.891, 1.001, -186.72, 7.13, 42.14),
    (-2.110, -0.892, 1.002, -187.39, 5.46, 42.21),
    (-2.116, -0.897, 1.007, -188.03, 3.78, 42.29),
    (-2.121, -0.907, 1.014, -188.64, 2.08, 42.37),
    (-2.126, -0.921, 1.022, -189.23, 0.34, 42.45),
    (-2.132, -0.938, 1.030, -189.80, -1.47, 42.66),
    (-2.137, -0.958, 1.038, -190.35, -3.30, 42.88),
    (-2.143, -0.981, 1.047, -190.90, -5.11, 43.09),
    (-2.149, -1.005, 1.057, -191.45, -6.87, 43.30),
    (-2.156, -1.030, 1.068, -192.01, -8.51, 43.57),
    (-2.163, -1.055, 1.081, -192.58, -10.05, 43.85),
    (-2.170, -1.078, 1.094, -193.20, -11.45, 44.12),
    (-2.178, -1.097, 1.108, -193.87, -12.71, 44.40),
)


def rail(f):
    if 0 <= f <= 15:
        # The iris is locked throughout. Only change the framing and focus.
        old = _delivered(f)
        focus = (1.15, 1.15, 1.15, 1.15, 1.075, 1., .965, .93,
                 .905, .88, .84, .80)
        if f<12:
            d = focus[f]
        else:
            d = .80 + (_delivered(15)[6]-.80)*(f-11)/4.
        return (*_IN[f],d,old[-1])
    return _delivered(f)


def _delivered(f):
    if f<=7 or f>=128:
        return B.camera_at(B.gf(f))
    r,theta,z,l,u,v,trim,stop=_move(f)
    X,Y,Z=B.CUT
    x=X-r*sin(radians(theta))
    y=Y+r*cos(radians(theta))
    b,p,d=frame_on(z,theta,r,l,u,v,Z+.046)
    return (x,y,z,b,p,l,d+trim,float(_stop(f)[0]))


def apply():
    import shot_s6_castpear, shot_s6_castblue
    shot_s6_castpear.apply()
    s=bpy.context.scene
    cam=s.camera
    data=cam.data
    samples=s.cycles.samples
    filmlook.quality(s,'close',threshold=.025)
    s.cycles.samples=samples
    filmlook.motion_blur(s,shutter=.5)
    for f in range(0,128):
        x,y,z,b,p,l,d,a=rail(f)
        cam.location=x,y,z
        cam.rotation_euler=(radians(p+90),0,radians(-b))
        data.lens=l
        data.dof.focus_distance=d
        focus=filmlook.dof(cam,'close',fstop=a)
        if f in (29,45,67,81,91,116):
            print('S6', f, focus)
        for prop in ('location','rotation_euler'):
            cam.keyframe_insert(prop,frame=f)
        for prop in ('lens','dof.focus_distance','dof.aperture_fstop'):
            data.keyframe_insert(prop,frame=f)
    B.linear(cam)
    B.linear(data)
    s.frame_set(s.frame_current)
    tighten(s)
    import shot_s6_hold, shot_s6_pottery, shot_s6_evening, shot_s6_crumbs
    shot_s6_hold.apply()
    fingertips()
    shot_s6_pottery.apply()
    shot_s6_evening.apply()
    shot_s6_crumbs.apply()
    lighting(s)
    s.frame_set(s.frame_current)
    shot_s6_castblue.apply()
    import shot_s6_descent, shot_s6_shade
    shot_s6_descent.apply()
    shot_s6_shade.apply(s)
    shot_s6_evening.sea_air(s)

def seat_pad_faces(press):
    """Check the centres of the polygons as well as their vertices.

    Between two vertices seated on the new, rounder neck, a broad face
    in the thumb web could still cross the peel. Re-evaluate the same
    displacement on the projected faces. Blender averages the result
    back over incident faces, so each corner shares the correction.
    """
    tree=press.node_group
    make=tree.nodes.new
    link=tree.links.new
    proj=next(n for n in tree.nodes if n.type=='SET_POSITION')
    out=next(n for n in tree.nodes if n.type=='GROUP_OUTPUT')
    delta=proj.inputs['Offset'].links[0].from_socket
    selection=proj.inputs['Selection'].links[0].from_socket
    near=make('GeometryNodeSwitch')
    near.input_type='VECTOR'
    near.location=(930,180)
    link(selection,near.inputs[0])
    link(delta,near.inputs['True'])
    sample=make('GeometryNodeFieldOnDomain')
    sample.data_type='FLOAT_VECTOR'
    sample.domain='FACE'
    sample.location=(1160,180)
    link(near.outputs[0],sample.inputs[0])
    scale=make('ShaderNodeVectorMath')
    scale.operation='SCALE'
    scale.location=(1360,180)
    link(sample.outputs[0],scale.inputs[0])
    scale.inputs['Scale'].default_value=2.55
    reseat=make('GeometryNodeSetPosition')
    reseat.location=(1560,630)
    reseat.label='Round the pad between contact points'
    link(proj.outputs[0],reseat.inputs['Geometry'])
    link(selection,reseat.inputs['Selection'])
    link(scale.outputs[0],reseat.inputs['Offset'])
    # The large shoulder only meets the hand on the way to the board.
    when=make('GeometryNodeInputSceneTime')
    when.location=(1360,980)
    early=make('ShaderNodeMath')
    early.operation='LESS_THAN'
    early.location=(1560,980)
    link(when.outputs['Frame'],early.inputs[0])
    early.inputs[1].default_value=17.5
    route=make('GeometryNodeSwitch')
    route.input_type='GEOMETRY'
    route.location=(1780,760)
    link(early.outputs[0],route.inputs[0])
    link(proj.outputs[0],route.inputs['False'])
    link(reseat.outputs[0],route.inputs['True'])
    out.location=(1980,760)
    link(route.outputs[0],out.inputs[0])


def fingertips():
    """Seat the four pads and thumb on the new profile. Angles in the
    local joint bases, fitted to the subdivided surface before pad compression.
    The existing pressure modifier also keeps the short nails off the skin.
    """
    import craft
    from mathutils import Quaternion
    skin = bpy.data.objects.get('TEAL_Lucia.body')
    if not skin or not bpy.data.objects.get('FRUIT_Core_C'):
        return
    arm = skin.find_armature()
    if not arm:
        return
    curves = {(c.data_path, c.array_index): c for c in craft.curves(arm)}
    press = skin.modifiers.get('SET_pad_contact_FRUIT_Cheek_A')
    if press:
        # The widened neck beds deeper into the thumb web between samples.
        # Include that patch in the existing projection to the actual skin.
        for node in press.node_group.nodes:
            if node.type != 'MATH':
                continue
            if node.operation == 'LESS_THAN' and abs(node.inputs[1].default_value-.005)<1e-7:
                node.inputs[1].default_value = .0086
            elif node.operation == 'GREATER_THAN':
                node.inputs[1].default_value = 0.
        seat_pad_faces(press)
    # Rotation vectors in degrees as the palm rolls over the belly. The
    # little and ring fingers open, while the index closes onto the waist.
    cup = [
        (1, .82,.12,-.80, 3.14,.38,-.94, .39,.06,-.09, -1.73,-.06,-.16, -3.57,.42,-1.01),
        (5, 1.20,.11,-.97, 3.13,.49,-1.11, .61,.10,-.15, -1.63,-.04,-.14, -3.13,.39,-.90),
        (10,1.80,.17,-1.47, 3.14,.60,-1.26, .71,.11,-.16, -1.58,-.04,-.12, -2.72,.35,-.68),
        (13,1.92,.20,-1.62, 3.06,.60,-1.22, .71,.10,-.13, -1.54,-.03,-.14, -2.67,.36,-.73),
        (15,1.92,.20,-1.62, 3.06,.60,-1.22, .71,.10,-.13, -1.54,-.03,-.14, -2.67,.36,-.73),
        (16,2.01,.21,-1.70, 3.06,.60,-1.22, .71,.10,-.13, -1.54,-.03,-.14, -2.67,.36,-.73)]
    # The wrist follows Bezier arcs while the pear travels on chords. Pad
    # residuals measured each quarter frame, projected onto each joint's
    # closing axis. Two cubic coefficients per interval, both vanish at
    # the frame marks. The wrist itself keeps its original interpolation.
    close = [(.75,.08,-.66),(.93,.16,-.34),(.96,.16,-.22),(.995,.032,.08),(.96,-.12,.25)]
    residual = [
        (0, (2.16,-3.08,-3.82,-3.54,-2.30), (-1.06,.64,.91,1.15,1.10)),
        (1, (-.36,1.27,1.61,1.33,.46), (.14,-.47,-.57,-.45,-.25)),
        (2, (-.30,-.51,-.50,-.10,.04), (-.04,.09,.11,.10,.03)),
        (3, (-.04,.35,.32,.30,-.36), (.03,.07,.04,.00,-.07)),
        (4, (-.83,-.78,-.43,.31,.93), (-.15,-.24,-.14,.00,.28)),
        (5, (2.38,3.96,3.25,1.19,-3.13), (.81,1.06,.89,.28,-.88)),
        (6, (-3.26,-3.71,-2.12,.71,4.95), (-.10,.54,.43,.22,-.15)),
        (7, (3.71,3.54,2.57,.25,-4.28), (-.06,-.06,-.05,.00,.01)),
        (8, (-4.70,-5.19,-2.45,1.37,7.30), (-.72,-.93,-.47,.18,1.31)),
        (9, (4.75,5.20,4.28,.81,-5.52), (-1.44,-1.45,-1.43,-.19,1.46)),
        (10, (-1.92,-1.97,-.86,.43,2.33), (.35,.44,.26,-.02,-.49)),
        (11, (.30,.21,.25,.05,-.55), (-.02,-.09,-.10,-.05,.02)),
        (12, (-.93,-.54,-.06,.43,.85), (-.15,-.04,.03,.10,.18))]
    for digit in range(1,6):
        bone = arm.pose.bones.get('finger%d-%d.L' % (digit, 2 if digit==1 else 1))
        if not bone or bone.rotation_mode != 'QUATERNION':
            continue
        path = bone.path_from_id("rotation_quaternion")
        rot = [curves.get((path,i)) for i in range(4)]
        if not all(rot):
            continue
        for pts in zip(*(c.keyframe_points for c in rot)):
            f = pts[0].co.x
            if f < 19:
                delta = Vector(B.at(cup,f)[3*digit-3:3*digit])*ramp(f,19,16)
            else:
                continue
            if delta.length < .0001:
                continue
            q = Quaternion(tuple(k.co.y for k in pts))
            q = q @ Quaternion(delta.normalized(), radians(delta.length))
            for k,val in zip(pts,q):
                k.co.y = val
        for c in rot:
            c.update()
        axis = Vector(close[digit-1]).normalized()
        knots = {round(group[0].co.x): group for group in zip(*(c.keyframe_points for c in rot))}
        for f,mid,tilt in residual:
            if f not in knots or f+1 not in knots:
                continue
            # Hermite tangents of 4t(1-t)(mid + 4(t-.5)tilt), expressed
            # as the two quaternion Bezier handles of the existing segment.
            qa,qb = [Quaternion(tuple(p.co.y for p in knots[k])) for k in (f,f+1)]
            u,v = mid[digit-1], tilt[digit-1]
            left = qa @ Quaternion(axis, radians((u-2*v)*4/3))
            right = qb @ Quaternion(axis, radians((u+2*v)*4/3))
            for i,(l,r) in enumerate(zip(knots[f],knots[f+1])):
                l.handle_right_type = r.handle_left_type = 'FREE'
                l.handle_right = f+1/3, left[i] + (qb[i]-qa[i])/3
                r.handle_left = f+2/3, right[i] - (qb[i]-qa[i])/3
        for c in rot:
            c.update()


def tighten(scene):
    """Small additional closing action. Transfer the index and thumb load onto
    the brass and press the three other fingers against the walnut. Measure
    on the actual outer skin in case the performance has changed.
    """
    import craft
    import finish
    skin = bpy.data.objects.get('TEAL_Lucia.body')
    handle = bpy.data.objects.get('FRUIT_Handle_and_ferrule')
    if not (skin and handle and skin.type=='MESH' and handle.type=='MESH'):
        return
    arm=skin.find_armature()
    if not arm or not hasattr(finish,'pads'):
        return
    curves={ (c.data_path,c.array_index):c for c in craft.curves(arm) }
    seated=any('Shaft_pressure' in mod.name for mod in skin.modifiers)
    if seated:
        print('S6 TEAL seats its own fingers on the handle')
    else:
        seat_grip(scene,skin,handle,arm,curves)


def seat_grip(scene,skin,handle,arm,curves):
    """For sets without the hand package's own pressure correction."""
    from mathutils import Quaternion
    from mathutils.bvhtree import BVHTree
    import finish
    bones=arm.pose.bones
    start=scene.frame_current
    scene.frame_set(67)
    dg=bpy.context.evaluated_depsgraph_get()
    hand=skin.evaluated_get(dg)
    prop=handle.evaluated_get(dg)
    surface=BVHTree.FromObject(handle,dg)
    to_local=prop.matrix_world.inverted()
    m=np.array(to_local@hand.matrix_world)
    p=np.empty((len(hand.data.vertices),3),np.float32)
    hand.data.vertices.foreach_get("co",p.ravel())
    pos=p@m[:3,:3].T + m[:3,3]
    t=to_local@arm.matrix_world
    for finger in range(1,6):
        base=bones.get('finger%d-1.R'%finger)
        tip=bones.get('finger%d-3.R'%finger)
        if not base or not tip or base.rotation_mode!='QUATERNION':
            continue
        end=t@tip.tail
        # The tip moves on a short arc as the grip tightens at the knuckle.
        patch=pos[np.sum((pos-np.array(end))**2,axis=1)<.014**2]
        if not len(patch):
            continue
        pad=[]
        for v in patch:
            hit,n,_,d=surface.find_nearest(v)
            pad.append((d if (v-hit)@n>0 else -d,Vector(v),n))
        gap,v,n=min(pad,key=lambda k:k[0])
        if gap<.0003 or gap>.005:continue
        local=t@base.matrix
        axis=(v-local.translation).cross(-n)
        if axis.length<.024:continue
        angle=min(radians(6.2),(gap+.00072)/axis.length)
        axis=local.to_quaternion().inverted()@axis.normalized()
        path=base.path_from_id("rotation_quaternion")
        rot=[curves.get((path,i)) for i in range(4)]
        if not all(rot):continue
        for pts in zip(*(c.keyframe_points for c in rot)):
            f=pts[0].co.x
            if not 7<f<104:continue
            influence=ramp(f,7,23)*ramp(f,104,97)
            q=Quaternion(tuple(k.co.y for k in pts))@Quaternion(axis,angle*influence)
            for k,val in zip(pts,q):
                k.co.y=val
        for c in rot:c.update()
        print('S6 digit',finger, 'gap mm', round(gap*1000,2), 'additional flexion',round(degrees(angle),2))
    finish.pads((skin.name,'TEAL_Short_nails'),(handle.name,))
    scene.frame_set(start)


def cue(ob,prop,on):
    """Feather a lighting trim in and out inside the shared handles."""
    off=getattr(ob,prop)
    for f in (*range(7,29),*range(112,129)):
        k=ramp(f,7,28)*ramp(f,128,112)
        setattr(ob,prop,off+(on-off)*k)
        ob.keyframe_insert(prop,frame=f)


def lighting(scene):
    cue(scene.view_settings,'exposure',scene.view_settings.exposure-.52)

    def panel(name,xyz,wh,rgb,power,shine=False,targets=(),opening=False):
        # Keep specular returns on the relevant surfaces.
        if targets:
            receivers=[o for o in scene.objects if o.type=='MESH' and o.name.startswith(targets)]
            if not receivers:
                return
        d=bpy.data.lights.new('S6_'+name,'AREA')
        o=bpy.data.objects.new(d.name,d)
        scene.collection.objects.link(o)
        o.location=xyz
        o.rotation_euler=(Vector((-2.,-1.79,.91))-o.location).to_track_quat('-Z','Y').to_euler()
        d.shape='RECTANGLE'
        d.size,d.size_y=wh
        d.color=rgb
        d.energy=0.
        d.cycles.max_bounces=0 if shine else 1
        if shine:o.visible_diffuse=False
        o.visible_volume_scatter=False
        if targets:
            c=bpy.data.collections.new(o.name+'_glints')
            for obj in receivers:c.objects.link(obj)
            o.light_linking.receiver_collection=c
        if opening:
            # She clears the pale coping as she turns the knife.
            for f in range(0,27):
                d.energy=power*B.ease(f,26,12)
                d.keyframe_insert('energy',frame=f)
            B.linear(d)
        else:
            cue(d,'energy',power)

    # Narrow, broken returns from the white upper storeys across the alley.
    panel('Coping',(-1.75,-2.267,1.248),(.29,.086),(.735,.811,1.),1.9,True)
    panel('Hone',(-1.921,-1.875,.891),(.05,.021),(1.,.887,.702),.050,True,
          ('FRUIT_Blade','FRUIT_Juice','FRUIT_Moisture'))
    panel('Facade',(-2.287,-2.428,1.42),(.595,.90),(1.,.733,.55),1.32)
    panel('Balcony',(-1.413,-1.877,1.263),(.42,.102),(.91,.96,1.),2.1,True,
          ('FRUIT_Moisture','FRUIT_Juice','FRUIT_Cheek','FRUIT_Core'))
    panel('Window',(-1.333,-2.035,1.529),(.52,.136),(1.,.86,.68),8.6,True,
          ('FRUIT_Blade','FRUIT_Handle','FRUIT_Juice','FRUIT_Moisture','FRUIT_Pip','FRUIT_Pedicel'))
    panel('Rake',(-1.72,-2.167,1.02),(.28,.083),(1.,.75,.27),.48,False,
          ('FRUIT_Cheek','FRUIT_Core','FRUIT_Pedicel','FRUIT_Calyx','FRUIT_Pip','FRUIT_Blade'))
    panel('Plaster',(-2.38,-1.81,1.34),(.48,.33),(1.,.91,.71),3.25,False,
          ('FRUIT_Disc','FRUIT_Cheek','FRUIT_Wedge','DOORS_',
           'TEAL_Lucia.toigo_shift_dress','TEAL_Piping','TEAL_Flutter'))
    # A patch of gold rim throwing a low light across the fingertips.
    panel('Rolled edge',(-2.116,-1.706,.884),(.074,.046),(1.,.68,.31),.23,False,
          ('TEAL_Lucia.body','TEAL_Short_nails'))
    # A short return on the single film of juice as each cheek turns up.
    panel('Sill',(-1.76,-1.995,1.168),(.155,.026),(1.,.94,.84),1.06,True,
          ('FRUIT_Cheek',))
    # The sunny face of the low wall opposite the hand. The fingers
    # screen the west sun until they open around the standing fruit.
    panel('Parapet',(-1.60,-1.40,1.38),(.41,.26),(1.,.87,.51),6.15,False,
          ('FRUIT_Cheek','FRUIT_Core','FRUIT_Pedicel','FRUIT_Calyx','FRUIT_Blade'),
          opening=True)
