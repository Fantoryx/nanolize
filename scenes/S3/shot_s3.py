"""S3. From the two stems to the men at the two edges of the door."""
import math
import bpy
import numpy as np
from mathutils import Vector, Quaternion, Matrix, Euler
from closeup import contact
import base as B
import shot_s3_noon as noon
import craft, filmlook, tremble


def _spline(rows):
    """Natural cubic through a set of camera marks, in local frame time."""
    data = np.array(rows, dtype=float)
    t = data[:, 0]
    y = data[:, 1:]
    h = np.diff(t)
    velocity = np.diff(y,axis=0) / h[:,None]
    a = np.eye(len(t))
    rhs = np.zeros_like(y)
    for i in range(1,len(t)-1):
        a[i,i-1:i+2] = (h[i-1], 2*(h[i-1]+h[i]), h[i])
        rhs[i] = 6*(velocity[i]-velocity[i-1])
    acc = np.linalg.solve(a,rhs)

    def at(f):
        i = min(len(h)-1,max(0,int(np.searchsorted(t,f)-1)))
        v = (f-t[i])/h[i]
        u = 1-v
        return (u*y[i]+v*y[i+1]+h[i]**2/6 *
                ((u**3-u)*acc[i]+(v**3-v)*acc[i+1]))
    return at


# Location, compass and pitch, then focal length. The last six frames,
# including the shutter handles, belong to the shared move.
def _rail(f):
    return B.camera_at(B.gf(f))


# Quarter-frame handles on the linear shared curves.
def _shared(f):
    i = int(f)
    return tuple(a+(f-i)*(b-a) for a,b in zip(_rail(i),_rail(i+1)))


_entry = _spline([
    (6,*_rail(6)[:6]),
    (6.25,*_shared(6.25)[:6]),
    (8,2.402,-1.448,2.115,-58.10,4.04,41.00),
    (9,2.448,-1.408,2.094,-59.64,6.04,41.85),
    (11,2.450,-1.393,2.092,-60.32,7.15,42.65),
    (14,2.452,-1.379,2.097,-61.52,7.51,43.45),
    (17,2.461,-1.352,2.107,-64.66,7.48,44.18),
    (20,2.481,-1.301,2.120,-70.11,6.84,44.94),
    (23,2.503,-1.229,2.135,-77.65,5.69,45.86),
    (26,2.5248,-1.1506,2.1510,-85.7,4.177,46.48),
    (29,2.5479,-1.0856,2.1590,-93.2,2.381,46.9),
    (31,2.5640,-1.0458,2.1650,-97.6,.169,46.85),
    (33,2.5709,-1.0232,2.1540,-100,-2.280,46.1),
    (35,2.537,-1.0025,2.101,-101,-4.47,44.36),
    (37,2.418,-.976,2.005,-101.44,-6.24,41.44),
    (40,2.177,-.936,1.852,-102.16,-7.49,37.47),
    (44,1.901,-.888,1.715,-102.63,-7.87,33.23),
    (49,1.701,-.826,1.633,-103.51,-8.11,30.32),
    (54,1.564,-.753,1.597,-104.49,-8.24,29.25),
    (59,1.468,-.664,1.612,-105.66,-8.44,29.27),
    (65,1.404,-.571,1.663,-106.97,-9.52,30.67),
    (71,1.438,-.503,1.749,-108.08,-10.98,33.13),
    (78,1.627,-.454,1.873,-109.21,-12.99,35.83),
    (84,1.776,-.421,1.955,-110.26,-13.41,37.54),
    (87,1.801,-.381,1.960,-110.71,-13.39,38.10),
    (90,1.723,-.233,1.900,-111.55,-12.72,38.32),
    (93,1.340,.060,1.726,-114.77,-8.69,37.50),
    (94.75,*_shared(94.75)[:6]),
    (95,*_rail(95)[:6]),
    (96,*_rail(96)[:6]),
    (97,*_rail(97)[:6]),
])


# This rise replaces the pan up to the first mark on the fruit.
# Keep the old spline intact to match its derivatives at the join.
_rise = _spline([
    (-1,2.455,-1.348,1.886,-59.85,6.20,41.85),
    (0,2.455,-1.348,1.888,-59.85,6.20,41.85),
    (1,2.455,-1.349,1.890,-59.85,6.20,41.85),
    (2,2.455,-1.349,1.892,-59.85,6.20,41.85),
    (3,2.455,-1.353,1.905,-59.85,6.22,41.85),
    (4,2.454,-1.358,1.925,-59.85,6.26,41.85),
    (5,2.453,-1.364,1.948,-59.85,6.33,41.85),
    (6,2.452,-1.371,1.971,-59.85,6.43,41.90),
    (7,2.452,-1.376,1.993,-59.85,6.56,41.97),
    (8,2.451,-1.381,2.015,-59.87,6.71,42.08),
    (9,2.450,-1.385,2.035,-59.92,6.87,42.24),
    (10,2.450,-1.387,2.054,-60.03,7.03,42.44),
    (11,2.451,-1.387,2.070,-60.22,7.18,42.67),
    (12,2.451,-1.386,2.083,-60.52,7.31,42.92),
    (13,2.451,-1.383,2.092,-60.95,7.42,43.19),
    (13.75,*_entry(13.75)),  # first shutter sample at the original mark
    (14,*_entry(14)),(14.25,*_entry(14.25)),(14.5,*_entry(14.5)),
])


# Hold back on the stems, then come down and in toward the end rail.
_marks = _spline([
    (17,*_entry(17)),
    (17.25,*_entry(17.25)),
    (19.0, 2.490, -1.343, 2.107, -66.53, 7.98, 45.1),
    (21.0, 2.543, -1.349, 2.098, -67.42, 8.09, 46.0),
    (23.0, 2.603, -1.372, 2.090, -67.81, 8.12, 46.7),
    (25.0, 2.662, -1.401, 2.085, -68.08, 8.25, 47.1),
    # Let the small increase in focal length keep the blue rail out
    # of the lower corner until the crown of Salvo's head appears.
    (27.0, 2.720, -1.428, 2.081, -68.47, 8.52, 47.55),
    (29.0, 2.771, -1.449, 2.080, -69.12, 8.61, 48.28),
    (31.0, 2.791, -1.448, 2.089, -70.28, 7.15, 47.49),
    (33.0, 2.772, -1.427, 2.103, -72.09, 5.10, 46.06),
    (35.0, 2.733, -1.389, 2.107, -74.96, 3.50, 45.1),
    (37.0, 2.693, -1.338, 2.098, -78.8, 1.93, 44.1),
    (39.0, 2.589, -1.293, 2.071, -82.95, 0.29, 43.2),
    (41.0, 2.409, -1.264, 2.02, -86.78, -1.44, 42.2),
    (43.0, 2.173, -1.253, 1.944, -90.24, -3.2, 41.3),
    (45.0, 1.917, -1.254, 1.853, -93.3, -5.0, 40.5),
    (47.0, 1.684, -1.252, 1.764, -95.58, -6.61, 39.6),
    (49.0, 1.505, -1.235, 1.704, -96.58, -7.33, 38.8),
    (51.0, 1.386, -1.216, 1.664, -97.12, -7.42, 38.1),
    (54.0, 1.278, -1.195, 1.613, -97.9, -7.3, 37.2),
    (57.0, 1.184, -1.158, 1.589, -99.12, -7.02, 36.6),
    (60.0, 1.09, -1.111, 1.573, -100.72, -6.9, 36.2),
    (63.0, 1.033, -1.072, 1.542, -102.18, -6.49, 36.1),
    (66.0, 1.006, -1.044, 1.511, -103.82, -6.41, 36.0),
    (69.0, 1.006, -1.001, 1.49, -105.77, -6.67, 36.0),
    (72.0, 1.025, -0.922, 1.488, -108.17, -7.3, 36.0),
    (75.0, 1.054, -0.829, 1.494, -110.38, -8.05, 36.0),
    (78.0, 1.084, -0.747, 1.497, -111.76, -8.71, 36.1),
    (81.0, 1.127, -0.657, 1.508, -112.99, -9.41, 36.3),
    (84.0, 1.198, -0.539, 1.539, -114.73, -10.28, 36.6),
    (87.0, 1.299, -0.357, 1.593, -115.54, -10.48, 37.0),
    (89.0, 1.382, -0.187, 1.639, -114.99, -9.9, 37.3),
    (91.0, 1.398, -0.023, 1.674, -114.74, -8.9, 37.5),
    (93.0, 1.272, 0.102, 1.679, -115.81, -7.48, 37.4),
    (94.0, 1.148, 0.143, 1.667, -117.0, -6.65, 37.1),
    (94.75,*_shared(94.75)[:6]),
    (95,*_rail(95)[:6]),
    (96,*_rail(96)[:6]),
])


def _fruit_focus(f,b,p,x,y,z):
    # Optical depth to the fronts of the pears. Balance blur in dioptres,
    # then favour the swelling pear on the right as the shot widens.
    forward = B.heading(b)*math.cos(math.radians(p))
    forward.z = math.sin(math.radians(p))
    depths = []
    for i in (0,1):
        centre,height = B.green_pear(i,B.gf(f))
        if f>17.25:
            new,length=noon.pair(i,f)
            t=B.ease(f,17.25,19.)
            centre=centre.lerp(new,t)
            height+=t*(length-height)
        depths.append((centre - Vector((x,y,z))).dot(forward) - height*.205)
    w = .532-.135*B.ease(f,17.25,24)
    return 1/(w/depths[0] + (1.-w)/depths[1])


# Keep the axial distance near the grips, biased towards the near edge
# of the door as the distance from the shoes to the far stile opens up.
_focus = _spline([
    (39.75,4.8),(40,4.8),(42,4.65),(45,4.3),(47,4.1),
    (50,3.90),(54,3.75),(60,3.60),(66,3.50),
    (72,3.45),(72.25,3.45),(77.75,3.45),(78,3.45),
    (81,3.55),(87,3.80),(89,3.95),(91,4.0),
    (94.75,_shared(94.75)[6]),(95,_rail(95)[6]), (96,_rail(96)[6])
])
_iris = [
    (6,3.30),(7,3.6),(9,6.1),(14,6.35),(23,7.15),(30,8.1),
    (35,7.15),(41,4.55),(48,4.05),(57,4.15),(69,4.7),
    (80,5.6),(87,5.75),(92,4.68),(94.75,_shared(94.75)[7]),(95,_rail(95)[7]),(96,_rail(96)[7])
]


def path(f):
    if f>=94.75:
        return _shared(f)
    x,y,z,b,p,l = _rise(f) if f<14 else _entry(f) if f<=17.25 else _marks(f)
    if f < 36:
        d = _fruit_focus(f,b,p,x,y,z)
        # Let the eye leave the near fruit with the tilt.
        # A continuous focus turn is roughly linear in inverse metres.
        u = B.ease(f,33,36)
        d = 1. / ((1.-u)/d + u/4.8)
    elif f <= 40:
        d = 4.8
    elif 72 <= f <= 78:
        d = 3.45
    else:
        d = _focus(f)[0]
    a = _shared(f)[7] if f<7 else B.at(_iris,f)[0]
    return (x,y,z,b,p,l,float(d),a)


def _camera(scene):
    c = scene.camera
    for n in range(-4,380):
        f = n/4.
        x,y,z,b,p,l,d,a = path(f)
        c.location = (x,y,z)
        c.rotation_euler = (math.radians(90+p),0,math.radians(-b))
        c.data.lens = l
        c.data.dof.focus_distance = d
        for prop in ('location','rotation_euler'):
            c.keyframe_insert(prop, frame=f)
        for prop in ('lens','dof.focus_distance'):
            c.data.keyframe_insert(prop, frame=f)
        if n>=25:
            filmlook.dof(c,'medium' if a<4. else 'wide', fstop=a)
            c.data.keyframe_insert('dof.aperture_fstop',frame=f)
    B.linear(c)
    B.linear(c.data)
    scene.frame_set(1)
    # Calibrate the handheld pass to its original lens: the new frame
    # one lens must not rescale the drift of the rest of the take.
    c.data.lens=_rail(1)[5]
    tremble.bake(c,100,seed=265,preset='handheld',peak_px=5.2,location=False,
                 envelope=lambda f:B.ease(f,9,32)*(1-B.ease(f,84,94)))
    scene.frame_set(1)


def _breeze(s):
    # In the reveal, the wind carries the pendulous shoot clear of
    # Sandro's head. Turn at its junction with the scaffold.
    obs=bpy.data.objects
    turn=[obs.get(k) for k in ('TREE_Whip','TREE_Stalk_2','TREE_Small_pear')]
    turn.extend(o for o in obs if o.name.startswith('TREE_Spur_leaf_2_'))
    if any(o is None or o.parent for o in turn):return
    root=Vector(B.LIMBS[2])
    p=bpy.data.objects.new("S3_Pendant",None)
    s.collection.objects.link(p)
    p.location=root
    for o in turn:
        o.parent=p
        o.matrix_parent_inverse=Matrix.Translation(-root)
    for f,angle in [(21,0.),(28,-.35),(31,-.19),(36,-1.70),(44,-1.37),
                    (47,-.84),(51,.25),(58,2.91),(63,4.22),(69,3.79),(76,2.17),(83,0.)]:
        p.rotation_euler.x=math.radians(angle)
        p.keyframe_insert('rotation_euler',index=0,frame=f)


def _cheeks():
    # Swell laterally, keeping the precise stalk and calyx sockets and
    # the different growth curves. The smaller pear stays narrow.
    for i in (0,1):
        o=bpy.data.objects.get('TREE_Growth_'+str(i))
        if not o or not o.data.shape_keys:continue
        k=o.shape_key_add(name='S3_Filling',from_mix=False)
        co=np.empty((len(k.data),3),dtype='f')
        k.data.foreach_get('co',co.ravel())
        z=co[:,2]
        def rise(v):
            v=v.clip(0,1)
            return v*v*(3-2*v)
        side=rise((z+.48)/.14)*rise((.46-z)/.27)
        # Leave the high neck of the sunlit one slender.
        gain=(.054*rise((.26-z)/.34) if i else -.091)
        co[:,:2]*=(1+side*gain)[:,None]
        k.data.foreach_set('co',co.ravel())
        for f,a in ([(14,0),(17,.28),(21,.94),(24,1.)] if i else
                    [(6,0),(10,.48),(15,.83),(21,1.)]):
            k.value=a
            k.keyframe_insert('value',frame=f)


def _shoot(sc):
    # A shade shoot at an old scar, backed by sun on the tile. Its leaves
    # share the pear's serrations, veins, shader and flexing midribs.
    parts=[bpy.data.objects.get('TREE_Spur_leaf_2_%02d'%i) for i in range(8)]
    if any(o is None or o.type!='MESH' for o in parts): return
    if not parts[1].data.materials or parts[1].data.materials[0] is None:return
    stem=bpy.data.curves.new('S3_Softwood','CURVE')
    stem.dimensions='3D'
    stem.bevel_depth=.003
    stem.bevel_resolution=2
    stem.resolution_u=4
    stem.use_fill_caps=True
    pts=[Vector(x) for x in [
        (-.087,-.249,1.055),(-.088,-.315,1.077),(-.105,-.342,1.096),
        (-.108,-.360,1.118),(-.119,-.37,1.139),(-.133,-.38,1.161),
        (-.134,-.382,1.193),(-.135,-.383,1.201)]]
    origin=pts[0]
    branch=bpy.data.objects.new('S3_Young_shoot',stem)
    sc.collection.objects.link(branch)
    branch.location=origin
    # Sprout from the bark with the time-lapse. The attachment is
    # 3 cm below the ridges, out of sight during the spring whip.
    for f,length in [(9,.024),(16,.26),(23,.84),(31,1.)]:
        branch.scale=(length,)*3
        branch.keyframe_insert('scale',frame=f)
    stem.materials.append(parts[1].data.materials[0])
    sp=stem.splines.new('BEZIER')
    sp.bezier_points.add(len(pts)-1)
    for i,(p,m) in enumerate(zip(sp.bezier_points,pts)):
        p.co=m-origin
        p.handle_left_type=p.handle_right_type='AUTO'
        p.radius=(1.1,.98,.75,.68,.59,.47,.36,.29)[i]
    for j,(i,yaw,pitch,roll,s) in enumerate([
         (1,-35,-19,23,.78),(2,-139,-33,-37,1.),(3,18,5,42,.95),
         (4,-71,4,34,.92),(5,138,13,-16,.84),(6,-30,34,-41,.76),
         (7,-115,71,10,.69),(7,-128,23,60,.72)]):
        o=bpy.data.objects.new('S3_Lamina_%02d'%j,parts[j].data)
        sc.collection.objects.link(o)
        o.parent=branch
        o.location=pts[i]-origin
        o.scale=(s,)*3
        o.rotation_euler=tuple(math.radians(v) for v in (roll,-pitch,yaw))
    for f,x,z in [(35,0,0),(42,1.2,.7),(47,-1.,1.4),(54,-2.2,-1.6),(58,2.1,.1),
                  (68,1.,2.),(73,2.6,1.7),(78,-1.2,-2.1),(84,-.5,.15),(90,1.8,.32),(96,0,0)]:
        branch.rotation_euler=(math.radians(x),0,math.radians(z))
        branch.keyframe_insert('rotation_euler',frame=f)


def _light(scene):
    # Noon breaks over the lime parapets. A narrow high window in the
    # shade above the fruit. White return along the side of the table.
    def area(name, origin,target,w,h,rgb,power,reflect=False):
        d=bpy.data.lights.new('S3_'+name,'AREA')
        o=bpy.data.objects.new(d.name,d)
        scene.collection.objects.link(o)
        o.location=origin
        o.rotation_euler=(Vector(target)-Vector(origin)).to_track_quat('-Z','Y').to_euler()
        d.shape='RECTANGLE'
        d.size,d.size_y=w,h
        d.color=rgb
        d.cycles.max_bounces=0 if reflect else 1
        o.visible_diffuse=not reflect
        for f,level in power:
            d.energy=level/3. if name in ('Bay_return','Upper_wall') else level
            d.keyframe_insert('energy',frame=f)
        return o
    area('Lime_wall',(2.05,-2.02,2.55),(1.88,-1.08,2.18),
         .37,.88,(1.,.89,.76),[(7,0),(10,6.6),(17,7.3),(25,6.7),(34,6.7),(44,0)])
    area('Pane',(2.42,-1.58,2.67),(1.88,-1.08,2.18),
         .25,.49,(.86,.95,1.),[(7,0),(11,6),(21,5.6),(32,6),(40,0)],True)
    bay=area('Bay_return',(-1.06,-1.78,1.97),(-2.28,-2.48,1.48),
         1.07,1.92,(.79,.94,1.),[(18,0),(31,6),(44,41),(64,38),(81,22),(88,11),(94,0)])
    upper=area('Upper_wall',(-4.34,-2.07,2.66),(-2.38,-1.03,1.5),
         1.13,1.55,(1.,.805,.61),[(22,0),(30,28),(44,194),(62,174),(82,94),(89,39),(94,0)])
    gleam=area('Shutter',(-.64,-1.76,3.8),(-1.91,-1.25,1.46),
         .41,1.23,(1.,.88,.73),[(27,0),(39,93),(46,120),(58,117),(68,49),(83,21),(94,0)],True)
    fitting=bpy.data.objects.get('DOORS_blue_furniture')
    if fitting:
        catch=bpy.data.collections.new('S3_Brass')
        catch.objects.link(fitting)
        gleam.light_linking.receiver_collection=catch
    # Flag both returns to the workers. Without the flag the large
    # reflector above the young man's cheek bleaches the old blue door.
    cast=[o for o in scene.objects if o.name.startswith(('CHECK_', 'BALD_'))
          and o.type in {'MESH','CURVES','CURVE'}]
    if cast:
        receive=bpy.data.collections.new('S3_Bounce')
        for o in cast:
            receive.objects.link(o)
        for o in (bay,upper):
            o.light_linking.receiver_collection=receive
    # Ease into the sun. Full summer colour as we dip to the trestle,
    # then let the next shot inherit the shared lighting on the bark.
    sky=scene.world
    bal=sky.node_tree.nodes.get('LOOK_C_balance') if sky and sky.use_nodes else None
    if bal:
        ctrl=bal.inputs[1]
        old=Vector(ctrl.default_value)
        for f,a in [(7,0.),(20,.47),(28,.63),(30,.66),(37,.20),(50,.21),(61,.21),(76,0.),(94,0.)]:
            ctrl.default_value=[v*(1.-a*k) for v,k in zip(old,(.706,.566,.376))]
            ctrl.keyframe_insert('default_value',frame=f)
    envelope=[(7,0.),(23,.14),(30,.31),(37,0.),(50,0.),(61,0.),(76,0.),(94,0.)]
    lights=bpy.data.objects
    for key,ev in [('LOOK_East_lime',.515),('LOOK_Sun',-.245),('LOOK_Lime',-1.1),
                   ('LOOK_North_cloud',-.82),('LOOK_Window',-.85)]:
        o=lights.get(key)
        if not o:continue
        d=o.data
        initial=d.exposure
        color=Vector(d.color)
        for f,scale in envelope:
            d.exposure=initial+ev*scale
            if key!='LOOK_Sun':
                d.exposure-=.24*B.ease(f,30,50)*(1-B.ease(f,61,76))
            d.keyframe_insert('exposure',frame=f)
            if key=='LOOK_Sun':
                d.color=color.lerp(Vector((1.,.920,.776)),scale)
                d.keyframe_insert('color',frame=f)
    orig=scene.view_settings.exposure
    # The longer hold on foliage changes how much bright sky is in
    # frame. Keep the same level at 20 and 25 and follow the clearing.
    for f,change in [(7,0.),(15,-.035),(17.25,-.0404),(20,-.110),(23,-.135),
                     (25,-.157),(27,-.081),(29,.014),(30,.035),(31,.042),
                     (34,-.015),(38,-.105),(51,-.17),(61,-.17),(76,.088),
                     (85,.068),(94,0.)]:
        scene.view_settings.exposure=orig+change
        scene.view_settings.keyframe_insert("exposure",frame=f)
    if scene.use_nodes:
        # Let the windows come through the haze as focus falls on the roof.
        for name,amount,times in [
            ('LOOK_Extinction',.71,[(7,0),(21,.72),(30,1),(39,0),(94,0)]),
            ('FILM_lens_fall',-.44,[(7,0),(23,.28),(30,.45),(38,None),(79,None),(94,0)])]:
            node=scene.node_tree.nodes.get(name)
            if node:
                v=node.inputs[1]
                initial=v.default_value
                for f,u in times:
                    v.default_value=-.15 if u is None else initial+(amount-initial)*u
                    v.keyframe_insert('default_value',frame=f)
        # Pull back the added grain in pale summer highlights.
        for name in ('gain','one'):
            gr=scene.node_tree.nodes.get('FILM_lens_noise_'+name)
            if not gr:continue
            inp=gr.inputs[2]
            before=inp.default_value[0]
            base=1. if name=='one' else 0.
            for f,k in [(7,1.),(22,.82),(87,.82),(94,1.)]:
                val=base+(before-base)*k
                inp.default_value=(val,val,val,1.)
                inp.keyframe_insert('default_value',frame=f)



# Rail space. X in from the edge, Y down the rail, Z through the wood
# from the fingers to the thumb. The first two palms are opposite the
# second pair. The two upper hands control the face throughout.
# Wrist in mm, three rotations, then thumb and finger joint angles.
# Fits use the vertices of these two skinned hands, including their
# respective load shapes. The last pose meets the existing press or the landing.
_HOLD = {
    'CL': [
        (38.0, -76.274, 82.0, 11.037, -15.243, 17.943, -49.883, 33.283, 56.038, -105.651, 11.047, 28.285, 0.364, 13.797, 5.561, -2.471, -0.511, 12.604, 4.445, 14.548, -5.48, 13.354, 6.394, 20.888, -17.29, 1.261, 3.93, 15.064),
        (56.0, -76.274, 82.0, 11.037, -15.243, 17.943, -49.883, 33.283, 56.038, -105.651, 11.047, 28.285, 0.364, 13.797, 5.561, -2.471, -0.511, 12.604, 4.445, 14.548, -5.48, 13.354, 6.394, 20.888, -17.29, 1.261, 3.93, 15.064),
        (62.0, -76.181, 81.0, 11.215, -15.832, 18.067, -50.025, 34.899, 55.719, -102.83, 11.849, 34.219, 0.566, 14.35, 5.762, -1.683, -0.091, 12.916, 4.504, 15.46, -5.15, 13.497, 6.434, 21.879, -17.197, 0.904, 3.875, 15.948),
        (65.0, -77.611, 77.0, 12.993, -15.96, 19.33, -46.926, 37.005, 54.736, -101.84, 13.969, 35.069, 1.975, 14.85, 5.846, -1.542, 1.25, 13.243, 4.573, 15.086, -4.22, 14.124, 6.641, 21.014, -16.204, 1.127, 3.874, 15.266),
        (67.0, -81.088, 68.0, 15.412, -15.029, 21.23, -40.19, 38.784, 50.588, -102.67, 13.098, 40.636, 3.799, 15.227, 5.928, -1.878, 3.013, 13.55, 4.648, 13.877, -2.456, 14.847, 6.824, 19.436, -13.87, 2.141, 3.887, 13.519),
        (68.0, -90.681, 56.0, 27.454, -12.559, 26.223, -29.029, 28.772, 44.49, -87.867, 9.978, 29.376, 4.303, 15.092, 5.853, -2.571, 4.157, 13.644, 4.686, 12.031, -1.062, 15.136, 6.89, 17.59, -13.061, 3.145, 4.099, 12.931),
        (70.0, -97.169, 28.0, 36.932, -4.909, 31.589, -8.234, 23.152, 39.319, -79.683, 6.893, 21.347, 5.472, 15.319, 5.873, -3.158, 6.889, 14.407, 4.848, 9.578, 3.343, 16.494, 7.164, 15.737, -4.606, 7.643, 5.148, 14.665),
        (72.0, -94.902, 2.0, 41.153, 4.114, 33.885, 12.794, 19.47, 35.456, -73.104, 6.346, 15.424, 4.6, 14.872, 5.769, -3.356, 7.814, 15.315, 5.028, 7.648, 6.334, 17.648, 7.414, 14.528, 1.94, 10.02, 5.96, 16.712),
        (73.5, -95.595, -19.0, 31.379, 3.124, 29.101, 16.9, 17.944, 28.027, -68.765, 4.162, 12.02, 2.337, 13.772, 5.449, -3.638, 5.277, 14.219, 4.744, 6.618, 3.972, 16.809, 7.13, 13.697, 0.844, 9.006, 5.65, 17.516),
        (75.0, -101.104, -27.0, 15.34, 2.69, 20.436, 18.764, 17.075, 29.958, -59.351, 4.148, 10.995, -3.837, 11.114, 4.664, -4.348, -0.855, 11.592, 4.041, 5.75, -1.268, 14.054, 6.237, 12.646, -2.992, 6.998, 4.895, 17.604),
        (76.5, -108.402, -35.0, -6.401, -2.09, 11.406, 18.844, 9.489, 25.13, -50.172, 3.2, 8.739, -5.506, 9.724, 4.077, -4.475, -4.588, 9.459, 3.315, 4.728, -4.892, 11.324, 5.104, 11.27, -6.292, 5.695, 4.064, 17.008),
        (78.0, -114.79, -34.0, -17.876, -5.521, 6.462, 13.939, -4.407, 15.571, -38.324, 2.338, 7.563, -5.878, 8.476, 3.451, -4.939, -6.613, 7.547, 2.543, 4.169, -7.042, 8.674, 3.815, 10.232, -9.495, 4.61, 3.199, 15.617),
        (79.5, -105.106, -22.0, -29.936, -7.288, 1.66, 9.984, -16.868, 5.305, -24.446, 1.089, 6.709, -6.125, 7.269, 2.917, -5.462, -8.035, 5.821, 1.795, 3.715, -8.072, 6.379, 2.568, 9.306, -10.842, 4.339, 2.506, 13.837),
        (81.0, -82.02, -10.0, -34.141, -4.393, -1.58, 4.918, -20.808, 2.928, -10.708, 1.416, 6.417, -10.692, 4.431, 1.878, -6.378, -11.416, 3.641, 0.984, 3.818, -10.078, 4.048, 1.396, 8.825, -12.575, 3.991, 1.875, 11.972),
        (83.0, -55.0, 0.0, -30.508, -0.89, -3.041, -0.003, -29.412, 7.166, 23.168, 2.945, 6.108, -18.073, 0.322, 0.455, 0.199, -16.142, 0.986, -0.057, 3.026, -13.632, 0.973, -0.165, 5.162, -17.349, 2.653, 0.847, 6.589),
    ],
    'CR': [
        (38.0, -93.048, 77.0, 31.631, -5.931, 25.978, -35.33, 16.795, 56.099, 23.221, -17.68, -9.863, -0.515, 11.826, 4.917, -6.673, -1.861, 14.963, 5.031, 9.057, -2.738, 12.519, 5.993, 16.087, -12.807, 4.238, 5.096, 15.09),
        (64.0, -93.048, 77.0, 31.631, -5.931, 25.978, -35.33, 16.795, 56.099, 23.221, -17.68, -9.863, -0.515, 11.826, 4.917, -6.673, -1.861, 14.963, 5.031, 9.057, -2.738, 12.519, 5.993, 16.087, -12.807, 4.238, 5.096, 15.09),
        (70.0, -94.851, 73.0, 34.68, -6.67, 26.661, -34.38, 21.579, 56.059, 18.903, -32.527, -9.933, -1.641, 12.508, 5.057, -6.424, -1.309, 13.158, 4.668, 9.77, -3.462, 12.232, 5.898, 16.799, -14.923, 3.269, 5.005, 15.483),
        (80.0, -96.44, 64.0, 36.577, -5.915, 27.933, -31.193, 22.597, 55.935, 18.364, -35.172, -9.76, -0.706, 12.921, 5.148, -6.448, 0.764, 11.9, 4.395, 9.467, -2.379, 12.785, 6.035, 16.302, -13.408, 3.764, 5.045, 15.184),
        (87.0, -95.542, 61.0, 32.98, -0.279, 27.463, -29.052, 24.044, 56.011, 13.868, -37.003, -9.8, -0.653, 12.64, 5.092, -6.366, -1.389, 17.226, 5.475, 9.275, -0.127, 13.867, 6.305, 16.019, -6.338, 5.808, 5.28, 14.222),
    ],
    'BL': [
        (38.0, -95.183, 25.0, 30.342, -0.365, 28.876, -15.97, 18.547, 17.936, -73.492, 2.625, 17.311, 4.676, 9.23, 4.504, -6.909, 4.377, 12.046, 4.395, 6.28, 2.392, 14.347, 6.419, 12.42, -2.653, 6.118, 4.552, 11.948),
        (49.0, -95.183, 25.0, 30.342, -0.365, 28.876, -15.97, 18.547, 17.936, -73.492, 2.625, 17.311, 4.676, 9.23, 4.504, -6.909, 4.377, 12.046, 4.395, 6.28, 2.392, 14.347, 6.419, 12.42, -2.653, 6.118, 4.552, 11.948),
        (57.0, -93.142, 32.0, 24.381, -1.552, 26.448, -20.974, 21.999, 16.767, -73.694, 3.362, 23.251, 4.303, 9.352, 4.548, -6.755, 4.024, 11.334, 4.259, 6.898, 1.829, 14.096, 6.334, 12.905, -3.086, 5.964, 4.534, 11.126),
        (65.0, -91.393, 46.0, 22.225, -4.289, 24.61, -26.511, 24.605, 18.292, -74.101, 5.835, 25.66, 2.836, 8.924, 4.462, -6.587, 1.836, 11.174, 4.228, 7.668, -0.749, 13.323, 6.162, 13.506, -6.656, 4.386, 4.089, 11.073),
        (71.0, -86.299, 62.0, 17.967, -7.065, 22.484, -33.984, 29.237, 19.805, -77.1, 7.768, 30.623, 2.377, 8.949, 4.492, -6.176, 0.646, 11.216, 4.239, 8.649, -2.41, 13.053, 6.114, 14.391, -8.885, 3.258, 3.834, 11.473),
        (75.0, -82.434, 68.0, 13.12, -7.809, 20.214, -36.879, 33.13, 23.768, -77.637, 10.079, 34.666, 1.798, 8.193, 4.343, -5.904, -0.343, 10.766, 4.137, 9.334, -3.345, 12.517, 6.016, 15.009, -9.597, 2.726, 3.703, 11.577),
        (80.0, -83.61, 66.0, 10.309, -6.018, 18.708, -35.037, 31.555, 23.903, -78.954, 8.313, 34.486, -0.098, 7.941, 4.267, -5.903, -1.714, 10.575, 4.084, 9.516, -4.111, 12.536, 6.016, 15.1, -9.15, 2.848, 3.65, 11.393),
        (87.0, -91.589, 48.0, 6.152, -5.25, 17.189, -26.562, 30.082, 18.237, -81.916, 6.814, 27.331, -0.444, 7.93, 4.251, -6.329, -2.019, 10.338, 4.047, 8.691, -4.016, 12.478, 5.987, 14.35, -8.292, 3.697, 3.897, 10.996),
    ],
    'BR': [
        (38.0, -95.441, 99.0, 25.903, -2.957, 27.151, -15.109, 21.245, 27.712, 62.903, 0.423, 3.33, 4.047, 11.37, 4.948, -7.573, 6.75, 7.298, 3.661, 5.568, 1.945, 13.601, 6.232, 11.561, -5.164, 7.437, 4.964, 10.892),
        (46.0, -95.441, 99.0, 25.903, -2.957, 27.151, -15.109, 21.245, 27.712, 62.903, 0.423, 3.33, 4.047, 11.37, 4.948, -7.573, 6.75, 7.298, 3.661, 5.568, 1.945, 13.601, 6.232, 11.561, -5.164, 7.437, 4.964, 10.892),
        (50.0, -94.04, 84.0, 25.096, -1.577, 27.162, -10.129, 21.222, 26.962, 62.933, 0.594, 3.31, 4.277, 11.51, 5.074, -7.605, 6.892, 8.078, 3.859, 5.245, 2.786, 14.029, 6.346, 11.357, -3.587, 8.275, 5.27, 11.114),
        (54.0, -98.575, 60.0, 25.912, 5.398, 26.812, -0.741, 16.186, 27.911, 64.437, 0.41, 2.034, 1.597, 10.342, 4.736, -8.155, 7.121, 5.859, 3.377, 4.539, 3.626, 14.071, 6.34, 11.034, -0.157, 9.306, 5.503, 11.957),
        (58.0, -99.129, 40.0, 22.401, 9.05, 24.909, 8.706, 15.339, 34.281, 65.929, -0.425, 0.703, 0.633, 8.218, 4.188, -8.52, 6.317, 5.473, 3.258, 3.635, 3.87, 14.074, 6.33, 10.528, 2.055, 9.878, 5.617, 13.105),
        (62.0, -100.88, 16.0, 23.792, 10.86, 24.561, 15.615, 13.754, 41.99, 68.466, -0.587, -0.475, -0.562, 6.225, 3.631, -8.739, 4.374, 6.322, 3.41, 2.919, 2.886, 13.838, 6.28, 10.008, 1.387, 9.584, 5.538, 14.109),
        (65.0, -102.797, 1.0, 23.339, 11.901, 23.294, 20.105, 12.442, 47.65, 70.13, -0.751, -1.244, -4.749, 7.351, 4.408, -8.899, 2.207, 6.235, 3.377, 2.42, 1.203, 13.372, 6.187, 9.607, -0.093, 9.034, 5.416, 14.85),
        (67.0, -96.276, -15.0, 17.086, 12.155, 20.836, 23.08, 14.834, 48.395, 68.885, -0.286, -0.539, -5.286, 7.362, 4.164, -9.165, 2.214, 5.216, 3.149, 1.88, 1.174, 13.349, 6.181, 9.323, 1.008, 9.231, 5.449, 15.305),
        (69.0, -89.168, -31.0, 1.461, 8.651, 14.397, 25.497, 20.344, 40.092, 66.136, 0.186, 1.992, -7.098, 7.199, 3.974, -9.13, -1.165, 5.344, 3.135, 1.196, -1.304, 12.243, 5.681, 8.716, -0.385, 8.686, 5.216, 15.669),
        (70.5, -97.971, -42.0, -12.698, -0.213, 10.461, 24.416, 11.888, 29.124, 60.472, 1.647, 3.291, -2.406, 8.411, 4.121, -8.538, -1.03, 6.339, 3.297, 0.665, -2.509, 11.937, 5.676, 8.189, -1.811, 8.289, 4.957, 15.556),
        (72.0, -94.475, -46.0, -21.09, -5.016, 7.831, 24.568, 0.11, 16.96, 53.675, 2.464, 4.242, -0.08, 8.908, 4.171, -8.112, -1.367, 7.103, 3.391, 0.223, -3.394, 11.576, 5.613, 7.708, -2.863, 8.092, 4.721, 15.309),
        (74.0, -90.944, -35.0, -26.371, -8.927, 5.975, 21.682, -13.355, 11.576, 44.863, 3.846, 4.978, 1.387, 9.226, 4.143, -8.039, -2.097, 7.829, 3.411, 0.074, -4.371, 10.852, 5.414, 7.462, -4.886, 7.728, 4.352, 14.86),
        (76.0, -74.429, -21.0, -26.047, -8.34, 5.138, 14.722, -15.191, 7.363, 32.341, 3.898, 5.339, -0.662, 8.248, 3.791, -8.984, -4.458, 7.999, 3.3, 0.58, -5.865, 9.96, 5.162, 7.745, -7.359, 7.461, 4.024, 14.001),
        (78.0, -68.448, -8.0, -26.545, -8.207, 3.779, 6.87, -16.581, -0.518, 21.06, 3.422, 5.611, -2.922, 7.039, 3.379, -10.035, -7.266, 7.938, 3.153, 1.357, -7.98, 9.01, 4.882, 8.275, -10.534, 6.814, 3.6, 12.996),
        (81.0, -56.0, 0.0, -25.88, -8.26, 2.3, -1.89, -18.06, -11.79, -6.31, 3.79, 6.35, -6.86, 5.34, 2.84, -8.61, -11.16, 7.79, 2.95, 2.64, -11.69, 7.56, 4.44, 8.41, -16.18, 5.66, 3.04, 9.76),
    ],
}


# Elbow guides in the same moving frame. They choose the plane of
# the hinge, without overriding shoulder motion or the fixed bone lengths.
_POLES={
    'CL': [
        (36, -1174.9, -590.6, -50.94),(45, -1173.14, -591.12, -44.56),(50, -1165.6, -593.1, -5.71),
        (56, -1165.42, -596.97, 15.23),(61, -1168.07, -581.19, -39.75),(65, -1183.32, -581.55, -74.51),
        (67, -1196.62, -576.81, -93.68),(69, -1286.22, -594.27, -191.32),(72, -1498.41, -718.5, -170.14),
        (74, -1558.85, -758.88, -78.96),(77, -1535.35, -788.19, 8.8),(80, -1517.34, -775.85, 30.23),
        (83, -1512.69, -732.01, 111.26),],
    'CR': [
        (36, -817.61, -672.14, 97.14),(45, -815.21, -667.84, 101.08),(51, -811.13, -656.24, 115.49),
        (57, -826.07, -675.81, 111.45),(64, -850.12, -702.22, 101.72),(68, -849.25, -693.34, 122.59),
        (71, -842.04, -688.07, 117.36),(75, -856.17, -706.25, 95.03),(78, -864.91, -704.54, 116.61),
        (83, -890.92, -706.82, 148.33),(87, -922.58, -712.14, 167.46),],
    'BR': [
        (36, -1359.41, 681.75, -155.66),(44, -1366.24, 679.93, -159.15),(50, -1414.45, 683.09, -156.9),
        (56, -1484.78, 692.29, -147.36),(62, -1561.12, 687.46, -140.32),(65, -1597.24, 689.98, -126.76),
        (68, -1640.03, 697.81, -66.06),(70, -1659.22, 702.96, -40.33),(73, -1632.56, 682.32, -80.97),
        (76, -1592.12, 689.23, -52.54),(79, -1548.01, 695.51, -33.95),(81, -1523.26, 693.23, -25.99),],
    'BL': [
        (36, -1052.86, 708.73, 99.26),(44, -1054.44, 709.41, 99.91),(50, -1056.34, 709.68, 102.21),
        (57, -1037.66, 697.93, 104.03),(65, -993.61, 671.87, 105.72),(69, -972.91, 647.4, 124.78),
        (74, -932.98, 614.12, 104.7),(78, -934.85, 638.53, 54.5),(81, -970.63, 678.28, -12.81),
        (84, -1003.39, 701.53, 13.92),(87, -1036.89, 718.28, 31.09),],
}


def _support(hk,rig,side,tag,arm,f,mats,prev,roll):
    # All calculations below use the blue door as the reference frame.
    check=tag[0]=='C'
    over=tag in ('CL','BR')
    sign=1 if check else -1
    station=1.50 if over else (1.10 if check else 1.2)
    last=_HOLD[tag][-1][0]
    keys=_HOLD[tag]
    v=list(B.at(keys,f))
    if tag=='CL':
        # As his palm settles on top, the middle two pads flatten.
        press=B.ease(f,81.5,83.5)*(1-B.ease(f,91,95))
        for ix,curl in [(11,.82),(15,4.9),(19,.54)]:
            v[ix]+=curl*press
    basis=Matrix(((0,1,0),(sign,0,0),(0,0,-1 if over else 1)))
    shoulder,upper,ut,lower,lt,wrist,*radii=mats
    hand=rig.hand[side]
    rest=Matrix([hand['f0'],hand['a0'],hand['pn0']])
    delta=(basis@Euler(tuple(map(math.radians,v[3:6]))).to_matrix()@rest).to_quaternion()
    goal=Vector((-station,-.4*sign,.04 if over else 0)) + basis@Vector(v[:3])*.001
    # Place the middle of the bearing pads on the grip mark. On the
    # high side Salvo rolls from his fingers onto the heel of his hand.
    if tag=='CR':goal.x-=.018
    if tag=='BR':goal.x-=.048*(1.-B.ease(f,56,73))
    if not over:
        release=B.ease(f,89,100)
        goal.y-=sign*release*.023
        goal.z-=release*.003
    S,E,W=upper.translation,lower.translation,wrist.translation
    lift=B.ease(f,last-3,last) if over else 0.
    # The wrist is the end of a two-link chain with two twist bones.
    # Solve for the elbow around the animated shoulder and bend the
    # plane of the hinge with it. Neither link is stretched.
    a,b=E-S,W-E
    d=(goal-S).length
    n=(goal-S).normalized()
    guide=Vector(B.at(_POLES[tag],f))*.001-S
    # Once the front thumbs relax after the bounce, draw back a little.
    pole=noon.elbow(tag,f,guide).lerp(a,lift)
    pole=(pole-n*pole.dot(n)).normalized()
    mid=(a.length_squared-b.length_squared+d*d)/(2*d)
    A=n*mid+pole*math.sqrt(max(0.,a.length_squared-mid**2))
    F=goal-S-A
    hinge=a.cross(b).normalized()
    out=A.cross(F).normalized()
    def turn(old,new):
        swing=old.rotation_difference(new)
        return (swing@hinge).rotation_difference(out)@swing
    U=turn(a,A)
    L=turn(b,F)
    # Share rotation down the forearm. Approach the exact split of the
    # existing rig during the last few frames so its release is untouched.
    r=rig.arms[side]
    fore=r['c0']-r['b0']
    hum=r['b0']-r['a0']
    source=hk._frame(fore,hum.cross(fore))
    dest=hk._frame(F,out)
    neutral=(dest@source.transposed()).to_quaternion()
    align=(delta@fore).rotation_difference(F)@delta
    diff=neutral.inverted()@align
    angle=2*math.atan2(Vector((diff.x,diff.y,diff.z)).dot(fore.normalized()),diff.w)
    angle=math.remainder(angle,2*math.pi)
    if roll is not None:angle=roll+math.remainder(angle-roll,2*math.pi)
    def twist(m,ratio):
        ori=neutral@Quaternion(fore.normalized(),angle*ratio)@rig.rest3[m].to_quaternion()
        return ori
    base=['shoulder01','upperarm01','upperarm02','lowerarm01','lowerarm02','wrist']
    if radii:base+=['BALD_radius%02d'%i for i in range(5)]
    names=[p+'.'+side for p in base]
    q=[m.to_quaternion() for m in mats]
    orig=[q[0],U@q[1],U@q[2],L@q[3],L@q[4],delta@rig.rest3[names[5]].to_quaternion()]
    orig.extend(L@p for p in q[6:])
    rot=orig[:]
    for j,ratio in enumerate([.46,1.,0.,.18,.43,.70,1.] if radii else [.46,1.]):
        i=j+3 if j<2 else j+4
        rot[i]=twist(names[i],ratio).slerp(orig[i],lift)
    # Account for the small kink at the split of the forearm.
    link=rig.head[names[4]]-rig.head[names[3]]
    aim=(rot[3]@(rig.rest3[names[3]].transposed()@link)+
         rot[4]@(rig.rest3[names[4]].transposed()@(fore-link))).rotation_difference(F)
    rot[3]=aim@rot[3]
    rot[4]=aim@rot[4]
    poses=hk._Pose(rig)
    hk._apply_fingers(poses,side,dict(thumb=v[6:11],index=v[11:15],middle=v[15:19],
                                      ring=v[19:23],pinky=v[23:27]))
    values=poses.q
    for j,name in enumerate(names[1:],1):
        parent=rot[j-1] if j<6 else rot[2]
        values[name]=(parent@rig.rel[name].to_quaternion()).inverted()@rot[j]
    for name,value in values.items():
        pb=arm.pose.bones[name]
        if name in prev and value.dot(prev[name])<0:value.negate()
        pb.rotation_quaternion=value
        pb.keyframe_insert('rotation_quaternion',frame=f)
        prev[name]=value
    return angle


def _carry(sc):
    objects=bpy.data.objects
    door=objects.get("DOORS_blue")
    if not door:return
    active={}
    for name in ('CHECK_Sandro','BALD_Salvo'):
        arm=objects.get(name)
        if arm is None or arm.type!='ARMATURE':continue
        import humankit as hk
        rig=hk._rig(arm)
        if name.startswith("CHECK"):_forearms(arm,rig)
        for side in 'LR':
            tag=name[0]+side
            parts=['shoulder01','upperarm01','upperarm02','lowerarm01','lowerarm02','wrist']
            if tag[0]=='B':parts+=['BALD_radius%02d'%i for i in range(5)]
            names=[p+'.'+side for p in parts]
            if all(n in arm.pose.bones for n in names):
                active[tag]=(arm,rig,names,{})
    if not active:return
    _sleeves()
    # Sample once before writing. The original channels are also the
    # handles for the later palm roll and the heel of the hand.
    for half in range(0,203):
        if half%2 and (half<102 or half>180):continue
        f=half*.5
        sc.frame_set(int(f),subframe=f-int(f))
        inv=door.matrix_world.inverted()
        for tag,(arm,rig,names,snaps) in active.items():
            if tag!="BR" or f<=_HOLD[tag][-1][0]:
                snaps[f]=([inv@contact.world((arm,n)) for n in names],
                          {p.name:p.rotation_quaternion.copy() for p in arm.pose.bones
                           if p.name.endswith('.'+tag[1]) and
                           (p.name.startswith('finger') or p.name in names)})
    for tag,(arm,rig,names,snaps) in active.items():
        roll=None
        end={"CL":95,"BR":81}.get(tag,101)
        snaps={f:s for f,s in snaps.items() if f<=end}
        prev=snaps[end][1]
        for f in reversed(list(snaps)):
            if f==end and end!=101:continue
            roll=_support(hk,rig,tag[1],tag,arm,f,snaps[f][0],prev,roll)
        paths={arm.pose.bones[k].path_from_id('rotation_quaternion') for k in prev}
        for fc in craft.curves(arm):
            if fc.data_path in paths:
                for key in fc.keyframe_points:
                    if key.co.x<end:key.interpolation='LINEAR'
    sc.frame_set(1)

def _forearms(arm,rig):
    # Restore volume above the pair of wrist creases. The short radial
    # taper of the scanned hand is pronounced when the forearm turns.
    ob=bpy.data.objects.get(arm.name+'.body')
    if not ob:return
    key=ob.shape_key_add(name='S3_Brace',from_mix=False)
    xyz=np.empty((len(key.data),3),dtype='f')
    key.data.foreach_get('co',xyz.ravel())
    for side in 'LR':
        u=rig.arms[side]
        W=np.array(u['c0'])
        vec=np.array((u['b0']-u['c0']).normalized())
        p=xyz-W
        d=p@vec
        lateral=p-d[:,None]*vec
        r=np.linalg.norm(lateral,axis=1)
        def bell(x):return np.exp(-(x**2))
        # Compression of the tendon underneath the bracing thumb.
        mass=.194*bell((d-.025)/.047)+.092*bell((d-.089)/.071)
        mass*=((.065-r)/.021).clip(0,1)*((d+.022)/.025).clip(0,1)
        xyz+=lateral*mass[:,None]
    key.data.foreach_set('co',xyz.ravel())
    key.value=1.


def _sleeves():
    # Slight drag toward the downstage seam. The folded rim and
    # topstitch come along with the same distortion.
    for name in ('CHECK_WorkHenley','CHECK_Topstitch'):
        part=bpy.data.objects.get(name)
        if not part or part.type!="MESH":continue
        if not part.data.shape_keys:part.shape_key_add(name='Basis')
        sk=part.shape_key_add(name='S3_Cuff',from_mix=False)
        for v in sk.data:
            # Take the flare out of the tail. The garment's final
            # proximity pass still has the last word over the pockets.
            tail=B.ease(v.co.y,.012,.135)*(1-B.ease(v.co.z,.903,1.095))
            v.co.y-=.026*tail
            sign=1 if v.co.x>0 else -1
            axis=Vector((sign*.171,.002,-.196)).normalized()
            origin=Vector((sign*.197,-.021,1.462))
            p=v.co-origin
            h=p.dot(axis)
            if abs(v.co.x)<.125 or h<-.085 or h>.203:continue
            radial=p-axis*h
            # Pull surplus fabric down along the armhole and through
            # two diagonal creases where the sleeve hangs from the cap.
            cap=(B.ease(abs(v.co.x),.125,.216)*B.ease(h,-.085,.003)
                 *(1-B.ease(h,.041,.132))*B.ease(radial.length,.035,.089))
            if cap:
                bias=h+.44*radial.y
                fold=.053*math.exp(-((bias-.034)/.014)**2)+.036*math.exp(-((bias-.084)/.013)**2)
                v.co-=cap*(radial*(.097+fold)+Vector((0.,0.,.006)))
            if abs(v.co.x)<.175 or h<.042:continue
            m=B.ease(h,.046,.165)*(1-B.ease(radial.length,.078,.115))
            if not m:continue
            phi=math.atan2(radial.y,radial.x*sign)
            weight=.082+.038*math.cos(phi*2+.8)+.042*math.sin(phi-.6)
            v.co+=(-radial*weight+axis*(.011+.003*math.cos(5*phi+.8)))*m
        for f,k in [(12,.84),(48,.96),(63,1.),(74,.71),(85,.58)]:
            sk.value=k
            sk.keyframe_insert('value',frame=f)


def _finish(sc):
    # Local corrective for the inside elbow. The linear armature tends
    # to make a notch on the compression side. Weight the smoothing
    # to the crook and shape the flexors separately in the rest pose.
    def fade(x,a,b):
        u=np.clip((x-a)/(b-a),0,1)
        return u*u*(3-2*u)
    def bell(x):return np.exp(-x*x)
    for name in ('CHECK_Sandro','BALD_Salvo'):
        arm=bpy.data.objects.get(name)
        body=bpy.data.objects.get(name+'.body')
        if not body or not arm or arm.type!='ARMATURE':continue
        import humankit as hk
        rig=hk._rig(arm)
        young=name.startswith('CHECK')
        mesh=body.data
        if not mesh.shape_keys:body.shape_key_add(name='Basis')
        key=body.shape_key_add(name='S3_Flex',from_mix=False)
        rest=np.empty((len(mesh.vertices),3),'f')
        key.data.foreach_get('co',rest.ravel())
        out=rest.copy()
        pliant=np.zeros(len(rest))
        tint=np.ones((len(rest),4),'f')
        for side in 'LR':
            a,b,c=(np.array(rig.arms[side][i+'0']) for i in 'abc')
            def unit(v):return v/np.linalg.norm(v)
            p=rest-b
            signed=unit(unit(c-b)-unit(a-b))
            inside=unit(unit(c-b)+unit(a-b))
            t=p@signed
            r=np.linalg.norm(p,axis=1)
            crux=p@inside
            m=fade(r,.105,.045)
            pliant+=m*(.38+.62*fade(crux,-.023,.016))
            l=unit(c-b)
            extent=p@l
            lat=p-extent[:,None]*l
            width=np.linalg.norm(lat,axis=1)
            sidevec=np.cross(inside,signed)
            x=lat@sidevec
            w=fade(width,.079,.049)*fade(extent,-.013,.058)*fade(extent,.214,.141)
            # Two long muscle bellies and the shorter one near the crease.
            scale=.094*bell((extent-.130)/.055)+.071*bell((extent+.68*x-.096)/.062)
            scale+=.078*bell((x-.009)/.026)*bell((extent-.155)/.064)
            out+=lat*(scale*w*(1. if young else .31))[:,None]
            if young:
                # Ulnar ridge and the flexor tendons entering the wrist.
                wrist=rest-c
                wt=wrist@l
                cross=wrist-wt[:,None]*l
                ext=fade(np.linalg.norm(cross,axis=1),.048,.032)*fade(wt,.009,-.012)
                bed=.098*bell((wt+.057)/.059)+.065*bell((wt+.021)/.026)*bell((x+.005)/.014)
                out+=cross*(bed*ext)[:,None]
            # Upper arm pressing out at the cuff.
            u=unit(a-b)
            h=p@u
            off=p-h[:,None]*u
            out+=off*(fade(np.linalg.norm(off,axis=1),.086,.061)*bell((h-.084)/.076)*(0. if young else .027))[:,None]
            out+=(p-t[:,None]*signed)*(.048*m)[:,None]
            # Slight reddening over the joints, tone down the hot palms
            # while retaining their pale creases and the nail beds.
            armflush=m*fade(crux,.018,-.038)
            hand=rig.hand[side]
            handxyz=rest-c
            reach=handxyz@np.array(hand['f0'])
            handmask=fade(np.linalg.norm(handxyz,axis=1),.224,.154)*fade(reach,-.072,.024)
            palm=fade(handxyz@np.array(hand['pn0']),-.026,.012)
            tint[:,:3]-=armflush[:,None]*[.033,.157,.127]
            shade=handmask*(.34+.66*palm)
            tint[:,:3]-=shade[:,None]*([.35,.43,.37] if young else [.17,.28,.27])
            tint[:,:3]-=w[:,None]*[.036,.082,.080]
        key.data.foreach_set('co',out.ravel())
        key.value=1.
        group=body.vertex_groups.new(name='S3_Crook')
        for idx in np.flatnonzero(pliant>.005):
            group.add([int(idx)],float(pliant[idx]),'REPLACE')
        mod=body.modifiers.new('S3_Soften','SMOOTH')
        mod.vertex_group=group.name
        mod.factor=.92
        mod.iterations=10 if young else 3
        body.modifiers.move(len(body.modifiers)-1,1)
        # Salvo's complexion and scattering belong to the shared cast pass.
        if not young: continue
        col=mesh.attributes.new('S3_Bearing','FLOAT_COLOR','POINT')
        col.data.foreach_set('color',tint.ravel())
        mat=mesh.materials[0]
        nt=mat.node_tree
        main=hk._principled(mat)
        base=main.inputs['Base Color']
        layer=nt.nodes.new('ShaderNodeAttribute')
        layer.attribute_name=col.name
        wash=nt.nodes.new('ShaderNodeMixRGB')
        wash.blend_type='MULTIPLY'
        wash.inputs[0].default_value=1.
        nt.links.new(base.links[0].from_socket,wash.inputs[1])
        nt.links.new(layer.outputs['Color'],wash.inputs[2])
        nt.links.new(wash.outputs[0],base)
        sss=main.inputs['Subsurface Weight']
        if sss.is_linked:
            n=sss.links[0].from_node
            if n.type=='MATH' and n.operation=='MULTIPLY' and abs(n.inputs[1].default_value-.89)<.0001:
                n.inputs[1].default_value=.768
        if young:
            eye=bpy.data.objects.get(name+'.eyes')
            if eye:
                cornea=hk._principled(eye.data.materials[1])
                cornea.inputs['Specular IOR Level'].default_value=.39

    # Between the shirtsleeve and the hem the cotton is stretched on
    # the diagonal by the raised arm. Relax it as the panel comes down.
    for name in ('CHECK_WorkHenley','CHECK_Topstitch','BALD_Salvo.male_casualsuit04'):
        cloth=bpy.data.objects.get(name)
        if not cloth or cloth.type!='MESH':continue
        checked=name.startswith("CHECK")
        if not cloth.data.shape_keys:cloth.shape_key_add(name="Basis")
        sk=cloth.shape_key_add(name="S3_Bias",from_mix=False)
        co=np.empty((len(sk.data),3),'f')
        sk.data.foreach_get('co',co.ravel())
        x,y,z=co.T
        radial=np.stack([x,y+.029,np.zeros(len(co))],axis=1)
        spread=np.linalg.norm(radial,axis=1)
        ang=np.arctan2(x,-y-.029)
        radial/=np.maximum(.08,spread)[:,None]
        sign=1. if checked else -1.
        m=fade(z,.986,1.085)*fade(z,1.39,1.26)*fade(spread,.248,.188)
        m*=fade(np.abs(ang),.12,.58)
        # Short curved lines of drag that converge at the side seam.
        def gather(h,angle,width,sig):
            q=(z-h-sign*angle*x+sig*.011*np.sin(13*ang+z*31))/width
            return bell(q+.83)-.75*bell(q-.44)
        relief=.0068*gather(1.125,.27,.018,.41)+.0042*gather(1.077,.45,.012,.36)
        relief+=.0039*gather(1.229,-.19,.016,.24)*bell((ang+sign*1.22)/1.07)
        relief+=.0052*gather(1.238,.37,.015,.31)*bell((ang-sign*.93)/1.25)
        co+=radial*(m*(relief+.0016))[:,None]
        co[:,2]+=.015*m*np.sin(ang)*sign
        sk.data.foreach_set('co',co.ravel())
        for f,k in [(33,.92),(48,1.),(59,.87),(68,.62),(76,.24),(86,.05),(91,.17)]:
            sk.value=k
            sk.keyframe_insert('value',frame=f)

        if not checked:
            # Round the hollows of the compressed red cotton where the
            # diagonal pull meets its bloused waist above the work hem.
            w=fade(z,1.005,1.067)*fade(z,1.25,1.16)*fade(spread,.255,.214)
            group=cloth.vertex_groups.new(name='S3_Waist')
            for idx in np.flatnonzero(w>.005):
                group.add([int(idx)],float(w[idx]),'REPLACE')
            mod=cloth.modifiers.new('S3_Gather','SMOOTH')
            mod.vertex_group=group.name
            mod.factor=.64
            mod.iterations=2
            cloth.modifiers.move(len(cloth.modifiers)-1,1)


def apply():
    s = bpy.context.scene
    samples = s.cycles.samples
    filmlook.quality(s,'wide',threshold=.025)
    s.cycles.samples = samples
    filmlook.motion_blur(s, shutter=.5)
    _camera(s)
    _cheeks()
    noon.set_dressing(s)
    noon.lower(s)
    _carry(s)
    _finish(s)
    import shot_s3_drape
    shot_s3_drape.adjust()
    _shoot(s)
    _breeze(s)
    _light(s)
    import shot_s3_summer, shot_s3_spurs, shot_s3_crown, shot_s3_hills, shot_s3_castbald
    shot_s3_summer.apply(s)
    shot_s3_spurs.apply(s)
    shot_s3_crown.apply(s)
    shot_s3_hills.apply(s)
    import shot_s3_focus
    shot_s3_focus.apply(s)
    shot_s3_castbald.apply()
    s.frame_set(1)
