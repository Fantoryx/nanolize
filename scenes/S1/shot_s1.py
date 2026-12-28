"""Water for the tree | S1, global 1–84, including handles for the bark pass."""
from math import atan2, cos, degrees, radians, sin
from mathutils import Vector as V, Quaternion
import craft
import bpy
import numpy as np
import base as B
import filmlook
import shot_s1_watering as watering
import shot_s1_morning as morning
import shot_s1_crown as crown
import shot_s1_castboy as castboy
import shot_s1_harbour as harbour


# The iris pull follows the scene clock, independent of the
# operator's approach. Keep its own knots and the extra depth on the pour.
_IRIS = ((1,5.60), (9,5.55), (21,5.14), (26,4.98), (31,4.84), (37,4.58),
         (42,4.49), (50,4.16), (55,3.74), (61,3.47), (66,3.53), (73,3.55),
         (78,B.camera_at(78)[7]))

# f    east   north  height   bearing   pitch   lens   focus
_MARKS = (
    ( 1, -3.850, 6.190, 2.400, 146.55,  -.90, 25.60, 6.740),
    ( 9, -3.360, 5.440, 2.135, 144.80, -2.72, 26.60, 5.900),
    (15, -3.002, 4.573, 1.882, 140.90, -4.52, 26.93, 5.027),
    (21, -2.758, 3.840, 1.690, 136.62, -5.73, 27.14, 4.335),
    (26, -2.512, 3.213, 1.543, 132.32, -6.64, 27.41, 3.742),
    (31, -2.245, 2.638, 1.385, 127.35, -7.21, 27.97, 3.180),
    (37, -1.969, 2.109, 1.159, 121.69, -6.33, 29.38, 2.668),
    (42, -1.775, 1.773, 0.954, 117.01, -1.37, 31.39, 2.362),
    (48, -1.584, 1.425, 0.774, 110.35,  3.96, 34.60, 2.100),
    (54, -1.413, 1.255, 0.757, 107.22,  5.23, 35.75, 1.902),
    (60, -1.197, 1.193, 0.809, 106.46,  6.55, 36.68, 1.687),
    (66, -1.062, 1.125, 0.853, 105.71,  6.96, 35.96, 1.546),
    (72, -1.083, 0.920, 0.950, 101.40,  4.09, 32.86, 1.536),
    (78, *B.camera_at(78)[:7]),
)


def _crane(marks, channels):
    """Cubic spline with a continuous acceleration through the composition marks."""
    table = np.asarray(marks)
    t, values = table[:, 0], table[:, 1:]
    h = np.diff(t)
    slopes = np.diff(values, axis=0) / h[:, None]
    a = np.zeros((len(t), len(t)))
    r = np.zeros_like(values)
    for i in range(1, len(t)-1):
        u,v = h[i-1], h[i]
        a[i,i-1:i+2] = u, 2*(u+v), v
        r[i] = 6*(slopes[i]-slopes[i-1])
    # Start in motion. At exit take up the tangent of the team rail.
    a[0,:2] = 2*h[0],h[0]
    r[0] = 6*(slopes[0]-np.array((.041,-.054,-.023,-.145,-.13,.098,-.068,-.019))[channels])
    a[-1,-2:] = h[-1],2*h[-1]
    end = (np.array(B.camera_at(78.01))-np.array(B.camera_at(77.99)))*50
    r[-1] = 6*(end[channels]-slopes[-1])
    q = np.linalg.solve(a,r)

    def pose(g):
        if g >= t[-1]:
            return np.array(B.camera_at(g))[channels]
        i = max(0,np.searchsorted(t,g)-1)
        u = (g-t[i])/h[i]
        v = 1-u
        result = (values[i]*v + values[i+1]*u +
                (h[i]**2/6)*((v**3-v)*q[i] + (u**3-u)*q[i+1]))
        return result
    return pose


_move = _crane(_MARKS, slice(0,7))
_stop = _crane(_IRIS, slice(7,8))


def rail(g):
    close = B.ease(g,25,38) - B.ease(g,65,78)
    x,y,z,b,p,l,d = _move(g)
    # Pass just under the near petal so its defocused image crosses
    # open sky above the tanks. Stay aimed at the same point on the boy.
    down = .030*max(0., 1.-((g-23.)/14.)**2)**3
    z -= down
    p += degrees(atan2(down,d))
    d -= .105*down
    return x,y,z,b,p,l,d+.014*close,_stop(g)[0]+.44*close


def _camera(cam):
    # Only replace keys to 77. Frame 78 onward includes the complete closing
    # shutter interval and the shared opening movement of the following shot.
    d = cam.data
    for g in range(-1,78):
        x, y, z, bearing, pitch, lens, focus, iris = rail(g)
        cam.location = x,y,z
        cam.rotation_euler = radians(90+pitch), 0, radians(-bearing)
        d.lens, d.dof.focus_distance = lens, focus
        filmlook.dof(cam, 'wide' if iris >= 4 else 'medium', fstop=iris)
        for k in ('location','rotation_euler'):
            cam.keyframe_insert(k,frame=g)
        for k in ('lens','dof.focus_distance','dof.aperture_fstop'):
            d.keyframe_insert(k,frame=g)
    B.linear(cam)
    B.linear(d)
    # Very slight operator drift during the descent. Leave both the
    # composition of the opening tree and the shared bark pass untouched.
    import tremble
    tremble.bake(cam, 84, seed=1831, preset='handheld', strength=.13,
                 envelope=lambda g: B.ease(g,9,27)-B.ease(g,63,77))
    # Avoid even the rounding error of an identity rotation at the join.
    for channel in _channels(cam,'delta_rotation_euler'):
        for key in channel.keyframe_points:
            if key.co.x <= 9 or key.co.x >= 77:
                key.co.y = 0.
        channel.update()


# The copper dips towards the water, then gains height into the crown.
COURSE = (
    ( 1, 2.965, 2.720, 2.100), (12, 2.550, 1.890, 1.910),
    (20, 1.980, 1.380, 1.760), (26, 1.610,  .950, 1.630),
    (31, 1.340,  .558, 1.500), (37,  .915,  .482, 1.420),
    (42,  .628,  .627, 1.270), (47,  .460,  .666, 1.171),
    (50,  .340,  .681, 1.141), (54,  .227,  .671, 1.178),
    (58,  .218,  .636, 1.202), (61,  .240,  .586, 1.220),
    (65,  .372,  .363, 1.386), (70,  .378,  .016, 1.629),
    (77,  .486, -.515, 1.935), (85,  .710, -.970, 2.141),
)


def position(g):
    p = V(B.at(COURSE, g))
    # A closer loop as it catches his eye, keeping the course above the spout.
    loop = B.ease(g,43,57)-B.ease(g,65,76)
    return p + V((-.236,.087,-.049))*loop


def _channels(obj, path):
    if not obj.animation_data or not obj.animation_data.action:
        return []
    return sorted((a for a in craft.curves(obj) if a.data_path == path),
                  key=lambda a: a.array_index)


def _flight():
    fly = bpy.data.objects.get('LIFE_Butterfly')
    if not fly:
        return
    loc = _channels(fly, 'location')
    ori = _channels(fly, 'rotation_quaternion')
    if len(loc) != 3 or len(ori) != 4:
        return

    def heading(path, g):
        v = path(g+2.5) - path(g-1.93)
        return atan2(-v.x, v.y)

    def pose(g):
        # Turn the articulated butterfly onto the new path. Keep the heave
        # and the individual wing strokes and tip it up as it banks past.
        p = V([a.evaluate(g) for a in loc])
        q = Quaternion([a.evaluate(g) for a in ori])
        yaw = Quaternion((0,0,1), heading(position,g) - heading(B.butterfly,g))
        lift = B.ease(g,35,41) - B.ease(g,43,50)
        cup = Quaternion((1,0,0), radians(22*lift))
        bank = Quaternion((0,1,0), radians(12*lift))
        m = (yaw @ q @ cup @ bank).to_matrix().to_4x4()
        m.translation = p + position(g) - B.butterfly(g)
        return m

    fly.scale = (2.,)*3
    B.bake(fly, pose)


def skyline(scene, low=(1.275,1.09,.945), high=(.739,.797,.598), lo=.019, hi=.208):
    if not scene.world or not scene.world.use_nodes:
        return
    tree = scene.world.node_tree
    def n(kind,name,x,y):
        o = tree.nodes.new('ShaderNode'+kind)
        o.name = o.label = 'S1_'+name
        o.location = x,y
        return o
    bg = tree.nodes.get('LOOK_Sky')
    sample = tree.nodes.get('LOOK_Direct_view')
    sky = tree.nodes.get('LOOK_Sky_direction')
    if not (bg and sample and sky and bg.inputs[0].is_linked):
        return
    # The aerial gradient is a viewing effect. Keep the HDRI illuminating
    # the roof and its specular reflections the same colour throughout.
    link = tree.links.new
    height = n('SeparateXYZ','Elevation',-450,905)
    link(sky.outputs['Generated'],height.inputs[0])
    ramp = n('MapRange','Sea_mist',-230,905)
    ramp.interpolation_type = 'SMOOTHSTEP'
    link(height.outputs[2],ramp.inputs[0])
    ramp.inputs[1].default_value = lo
    ramp.inputs[2].default_value = hi
    filt = n('MixRGB','Clear_above',5,915)
    filt.inputs[1].default_value = (*low,1.)
    filt.inputs[2].default_value = (*high,1.)
    link(ramp.outputs[0],filt.inputs[0])
    gain = n('MixRGB','Warm_line',320,532)
    gain.blend_type = 'MULTIPLY'
    link(sample.outputs['Is Camera Ray'],gain.inputs[0])
    link(bg.inputs[0].links[0].from_socket,gain.inputs[1])
    link(filt.outputs[0],gain.inputs[2])
    link(gain.outputs[0],bg.inputs[0])

GAIN = 2**(-.235)


def scale(name,gain,color=None):
    lamp = bpy.data.objects.get('LOOK_'+name)
    if lamp and lamp.type=='LIGHT':
        lamp.data.energy *= gain * GAIN
        if color is not None:
            lamp.data.color = color


def softbox(name, loc, target, size, watts, color, starts, spec=False):
    scene = bpy.context.scene
    surfaces = [o for o in scene.objects if o.name.startswith(starts)
                and o.type in {'MESH','CURVES','CURVE'}]
    if not surfaces:
        return
    name = 'S1_' + name
    coll = bpy.data.collections.new(name + '_receivers')
    for o in surfaces:
        coll.objects.link(o)
    data = bpy.data.lights.new(name, 'AREA')
    lamp = bpy.data.objects.new(name, data)
    scene.collection.objects.link(lamp)
    lamp.location = loc
    lamp.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z','Y').to_euler()
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy = watts * GAIN
    data.color = color
    data.cycles.max_bounces = 0
    lamp.visible_diffuse = not spec
    lamp.visible_volume_scatter = False
    lamp.light_linking.receiver_collection = coll
    return lamp


def _light(scene):
    # Set the shared rig before moving its sun and sky together.
    # Trim the roof rig together, then open the boy's side of the shadow.
    skyline(scene)
    sky = scene.world.node_tree.nodes.get('LOOK_Sky_print') if scene.world and scene.world.use_nodes else None
    if sky:
        # Reduce fill in the wall while keeping the same value on the sky.
        sky.inputs[1].default_value = .726
        sky.inputs[2].default_value *= .791 * GAIN
    if scene.use_nodes and scene.node_tree:
        haze = scene.node_tree.nodes.get('LOOK_Sea_air')
        horizon = scene.node_tree.nodes.get('LOOK_Horizon')
        if haze and horizon:
            haze.inputs[1].default_value = .118
            horizon.inputs[2].default_value = (.614,.74,.837,1.)
    scale('Laundry',1.0)
    scale('Glazing',1.0)
    scale('Sun',.976)
    scale('Lime',1.256,(.645,.854,1.))
    scale('Windward',.815,(1.,.785,.6))
    scale('Window',1.159)
    # Window returns. Limit them to the narrow moving areas that catch
    # them, particularly the line of light in the spray off the brass rose.
    softbox('Glazed_lime', (2.74,.47,2.53), (.64,1.16,1.10),
            (.76,1.32), 149., (1.,.823,.679),
            ('BOY_','LIFE_Can','LIFE_Copper','LIFE_Tumbling',
             'TREE_Bark_old','TREE_Sloughing','TREE_Foliose','TREE_Buried'))
    softbox('Catch', (-.91,-.39,1.85), (.54,1.08,1.12),
            (.76,1.04), 27., (.98,.971,1.), ('BOY_',))
    softbox('Panes', (2.43,-1.37,1.53), (.28,.48,.7),
            (.32,2.28), 109., (1.,.91,.79),
            ('LIFE_Beads','LIFE_Jets','LIFE_Scatter','LIFE_Splash'), spec=True)
    softbox('Thin_haze', (1.2,-2.89,6.91), (0,0,3.45),
            (4.35,3.45), 1099., (1.,.96,.89),
            ('TREE_Blossom','TREE_Hook_flowers','TREE_May','TREE_Foliage','LIFE_Tumbling'))
    # Rounded glint between the arms when the eyes are turned downwards.
    glint = softbox('Spray', (.693,.304,.884), (.48,.956,1.14),
                    (.209,.125), 4.6, (.96,.978,1.),
                    ('BOY_Luca.eyes','BOY_Luca.lower lacri'), spec=True)
    if glint:
        glint.data.shape = 'ELLIPSE'


def _grain(scene):
    # Keep the moving grain plate and its mean, with a finer grain in
    # daylight. Limit dispersion on dark bark against the sky.
    if not scene.use_nodes or not scene.node_tree:
        return
    nodes = scene.node_tree.nodes
    lens = nodes.get('FILM_lens_glass')
    if lens and lens.inputs.get('Dispersion'):
        lens.inputs['Dispersion'].default_value = .00055
    gain = nodes.get('FILM_lens_noise_gain')
    bias = nodes.get('FILM_lens_noise_one')
    if gain and bias:
        amp = gain.inputs[2].default_value[0] * .68
        gain.inputs[2].default_value = (amp,amp,amp,1.)
        offset = 1 - amp*.5
        bias.inputs[2].default_value = (offset,offset,offset,1.)


# Start coordinates, air velocity, precession, flutter rate, size.
NEAR = (
    ((-2.780,5.400,2.303),(-.247,.064,-.382), -.94,7.5,1.25),
    ((-3.406,5.193,2.229),(-.231,.018,-.452), 2.08,9.7,1.24),
    ((-2.194,3.308,1.96),(-.225,.046,-.364),-1.17,6.2,1.27),
    ((-.211,.656,1.392),(-.249,.063,-.363),1.81,8.8,1.27),
)


def _breeze(scene):
    # Give the nearest petals a small crosswind. Keep them clear of the
    # wrist, smile and jets. Check the paths in case LIFE is re-seeded.
    def steer(name, frame, where, offset):
        petal = scene.objects.get(name)
        if not petal:
            return
        loc = _channels(petal, 'location')
        if len(loc) != 3:
            return
        start = V([a.evaluate(frame) for a in loc])
        if (start - V(where)).length > .021:
            return
        for key in loc[1].keyframe_points:
            key.co.y += offset(key.co.x)
        loc[1].update()

    steer('LIFE_Tumbling.019', 61, (-.736,1.213,.890),
          lambda g: .055 * (B.ease(g,32,56) - B.ease(g,68,84)))
    steer('LIFE_Tumbling.001', 54, (-.615,1.149,.801),
          lambda g: -.19 * B.ease(g,14,44) - .11 * B.ease(g,41,54))
    steer('LIFE_Tumbling.001',42,(-.5165,.9181,1.0286),
          lambda g:-.354*B.ease(g,2,37))
    steer('MOTION_Crosswind petal.003',42,(-.7146,.9575,.9854),
          lambda g:-.201*B.ease(g,5,37))
    steer('MOTION_Crosswind petal.005',63,(-.5097,.9032,.9982),
          lambda g:-.143*B.ease(g,25,55))
    steer('LIFE_Tumbling.031',63,(.0866,.9685,1.0667),
          lambda g:.305*B.ease(g,6,51))
    steer('LIFE_Tumbling.005', 69, (-.652,.94,.841),
          lambda g: -.116 * B.ease(g,59,67))
    steer('LIFE_Tumbling.005',58,(-.5816,.9817,1.056),
          lambda g:.51*B.ease(g,6,49))
    steer('LIFE_Tumbling.004', 65, (-.819,1.053,.801),
          lambda g: -.124 * B.ease(g,39,60))
    steer('LIFE_Tumbling.021', 42, (1.90,1.66,1.22),
          lambda g: .33 * B.ease(g,3,37))
    steer('LIFE_Tumbling.025', 42, (-.56,.79,.91),
          lambda g: -.165 * B.ease(g,6,38))
    # Pass behind the ear in projection while the eyes lift, frames 53–58.
    steer('LIFE_Tumbling.018', 55, (.3247,.9538,1.1253),
          lambda g: .247 * B.ease(g,8,40))


def _drift(scene):
    # Extend the fall with a few of LIFE's cupped petals close to the lens.
    petals = sorted((o for o in scene.objects
                     if o.name.startswith('LIFE_Tumbling') and o.type == 'MESH'),
                    key=lambda o: o.name)
    if not petals:
        return
    for i,(p,v,phase,rate,size) in enumerate(NEAR):
        petal = petals[(7*i+3) % len(petals)].copy()
        petal.name = 'S1_Drift_%02d' % i
        petal.animation_data_clear()
        petal.parent = None
        petal.rotation_mode = 'XYZ'
        scene.collection.objects.link(petal)
        petal.scale = (size,)*3
        for g in range(-1,87):
            t = (g-1)/B.FPS
            a = phase+rate*t
            side = .029*sin(a)
            lean = cos(.73*a)
            petal.location = V(p) + V(v)*t + V((side,.026*lean,.012*sin(2*a)+.008*lean))
            petal.rotation_euler = (.95*lean+phase, (a+.65*sin(a))*(.72 if i%2 else -.64),
                                    phase+.59*t+.52*sin(.47*a))
            petal.keyframe_insert('location', frame=g)
            petal.keyframe_insert('rotation_euler', frame=g)
        B.linear(petal)
    softbox('Cotto_light', (-3.35,4.09,3.94), (-.9,2.08,1.12),
            (3.60,2.54), 1195., (1.,.946,.844), ('LIFE_Tumbling','S1_Drift'))


def _effort(scene):
    """The light in the bend of the arm and the small effort of pouring."""
    arm = scene.objects.get('BOY_Luca')
    if not arm:
        return
    from region_boy_cast import hk
    from region_boy_tools import shape, vertex_field, Graph
    from region_boy_skin import soft, packed, paint, cloud
    body = hk.parts(arm)['body']
    rig = hk._rig(arm)
    p = hk._np_co(body.data)*1000.
    normal = np.empty_like(p,'f')
    body.data.vertices.foreach_get('normal',normal.ravel())
    a = np.zeros_like(p)
    relief = np.zeros(len(p))
    def bell(x,r):
        return np.exp(-(x/r)**2)
    for j,side in enumerate('RL'):
        h = rig.hand[side]
        start = np.array(rig.arms[side]['b0'])*1000.
        axis = np.array(h['W0'])*1000.-start
        axis /= np.linalg.norm(axis)
        s = (p-start)@axis
        cross = (p-start)-s[:,None]*axis
        d = np.linalg.norm(cross,axis=1)
        u = cross@np.array(h['a0'])
        v = -cross@np.array(h['pn0'])
        area = soft((54.-d)/16.)*soft((s+42.)/39.)*soft((190.-s)/15.)
        face = soft((v+8.)/15.)
        keep = area>0
        # Project a different patch over each forearm. Fade over the
        # inside of the wrist, and before the heel of the hand.
        a[keep] = np.stack([.5*j+(s+56.)/528., (u+54.)/108.,
                            .54*area*(.16+.84*face)],axis=1)[keep]
        # The radius is full by the elbow and the ulna broadens at
        # the wrist. The tendons tighten when the can is heaviest.
        between = soft((s-9.)/20.)*soft((154.-s)/28.)
        ridge = bell(u-.18*(s-69.)+7.,9.)*bell(s-84.,51.)
        flex = 1.17*bell(u-18.,14.)*bell(s-64.,34.)
        hollow = .99*bell(u+.08*(s-63.),7.6)*bell(s-85.,52.)
        point = 1.57*bell(s+2,12.)*soft((v-4.)/16.)
        support = bell(s-137.,28.)*(1.58 if j else .82)
        relief += area*(point + between*(flex+support+face*(ridge-hollow)))
    tension = shape(body,'BOY_steadying the load',normal*relief[:,None]*.001)
    # Cheek tension above the jaw as he leans into the handles, easing
    # out under the first smile. The mouth and chin tip stay in place.
    x,y,z = p.T
    pad = bell(z-1130.,22.)*bell(abs(x)-39.,23.)*soft((-y-40.)/36.)
    pad *= soft((abs(x)-14.)/17.)
    cheeks = shape(body,'BOY_bracing',.001*pad[:,None]*
                   np.stack([np.sign(x)*2.88,np.zeros_like(x),-1.54*bell(z-1119.,11.)],1))
    for f,g in B.frames():
        tension.value = B.at([(1,.43),(26,.51),(36,1.),(45,.93),(61,.84),(74,.44)],g)[0]
        cheeks.value = .20*B.at([(1,.41),(28,.5),(38,1.),(49,.92),(55,.27),(61,0.)],g)[0]
        for key in (tension,cheeks):
            key.keyframe_insert('value',frame=f)
    vertex_field(body,'S1_forearm',a)
    # Store a single compact pigment map. Very small clusters of
    # sun freckles, cooler lines under the thinner skin at the wrist.
    rng = np.random.default_rng(1163)
    w,h = 1584,324
    freckles = np.zeros((h,w),'f')
    veins = np.zeros_like(freckles)
    y,x = np.mgrid[:h,:w]/3.
    for off in (0,264):
        for _ in range(50):
            cx,cy = rng.uniform(44,232)+off,rng.uniform(24,84)
            for _ in range(rng.integers(1,5)):
                r = rng.uniform(.63,2.96)
                paint(freckles,cx*3+rng.normal()*8,cy*3+rng.normal()*8,r,
                      amp=rng.uniform(.18,.91),h=r*rng.uniform(.69,1.37))
        q = x-off
        for i in (-1,1):
            v = rng.uniform(-5.,5.)+54.+i*(8.+(199.-q)*.047)
            v += cloud(rng,21,1,w)*3.+cloud(rng,48,1,w)*.95
            veins += bell(y-v,2.47)*bell(q-182.,47.)*.72
    flush = .5+.28*cloud(rng,40,h,w)+.24*cloud(rng,86,h,w)+.17*cloud(rng,213,h,w)
    im = packed('forearm in sun',[freckles,veins,flush])
    graph = Graph(body.data.materials[0])
    field = graph.attr('S1_forearm')
    tex = graph.node('TexImage')
    tex.image = im
    graph.put(tex.inputs['Vector'],field)
    mask = graph.xyz(field)[2]
    specks,blue,tan = graph.xyz(tex.outputs[0])
    base = graph.old('Base Color')
    dye = graph.ramp(tan,(.08,(.81,.60,.48)),(.48,(.987,.919,.868)),(.94,(1.11,1.105,1.12)))
    color = graph.mix(mask,base,dye,'MULTIPLY')
    color = graph.mix(graph.mul(mask,blue),color,(.72,.918,1.03),'MULTIPLY')
    color = graph.mix(graph.mul(mask,specks),color,(.43,.26,.16),'MULTIPLY')
    graph.set('Base Color',color)


def _outlets(fan):
    """Vary discharge and intact length by bore, in the moving rose frame."""
    flow = np.array([1.014, 1.156, .984, 1.112, 1.116, 1.125, .914, 1.255, .784, .972])
    intact = np.array([.845, .95, .79, .959, .769, .92, .784, .85, .72, .882])
    gain = np.array([B.ease(t,35,39)-B.ease(t,70,73) for t in fan.clock])
    carried = np.array([tuple((B.rose(t+.125)-B.rose(t-.125))*(3.6*B.FPS))
                        for t in fan.clock])
    # Deviations of the orifices above and below the middle of the rose.
    # Rotate the relative velocity about the transverse axis of the can.
    skew = np.radians([-2.7,-.8,1.3,5.4,-1.3,.4,-1.,2.4,-3.5,-2.7])
    cross = np.array(B.axis(B.can(42),(1,0,0)))
    for j in range(len(fan.velocity)):
        v = fan.velocity[j]
        v += ((flow[j]-1)*gain[:,None]) * (v-carried)
        rel = v-carried
        a = skew[j]*gain[:,None]
        v += np.sin(a)*np.cross(cross,rel)+(1.-np.cos(a))*np.cross(cross,np.cross(cross,rel))
        fan.width[j] *= 1.-(.121+max(0.,1.-flow[j])*.51)*gain
        fan.length[j] *= 1.+(intact[j]-1.)*gain
    # Narrow the fan in the moving frame of the rose. Keep the full
    # velocity of the spout itself, especially during the initial tip.
    relative = fan.velocity-carried
    transverse = (relative @ cross)[...,None]*cross
    forward = relative-transverse
    # The first surge as he tips the can dies out over the next quarter second.
    surge = np.array([B.ease(t,34.8,38.)-B.ease(t,38.,45.) for t in fan.clock])[:,None]
    mean = forward.mean(axis=0)
    fan.velocity = carried + .43*transverse + (.89+.14*surge)*mean + (.75+.28*surge)*(forward-mean)
    # The lower pressure delays breakup. Long filaments run between the
    # shorter outside ones, breaking into drops just clear of the loam.
    fan.length += (.46*gain)[None,:]
    vz = fan.velocity[:,:,2]
    fall = fan.origin[:,:,2] - (B.SOIL_Z+.009)
    flight = (vz+np.sqrt(vz*vz+19.62*fall))*(B.FPS/9.81)
    fan.length = np.minimum(fan.length,.84*flight)
    fan.limit = [np.maximum.accumulate(fan.clock+t) for t in fan.length]


def _pour(scene):
    # Re-use LIFE's own solver so each jet still meets its beads at the
    # pinch point. Survey the bed again for secondary spray and crown hits.
    import region_life as life
    names = ('Loam','Slivers','Stones','Clods','Grit','Spent_fibre')
    bed = [scene.objects.get('LIFE_'+name) for name in names]
    water = bpy.data.materials.get('LIFE_Spring_water')
    if not all(bed) or not water or not scene.objects.get('LIFE_Jets_10'):
        return
    height = life.collision_surface(bed)
    fan = life.Fan()
    watering.discharge(life,fan)
    _outlets(fan)
    originals = {o.name:o for o in life.COLL.objects}
    mats = set(bpy.data.materials)
    root = scene.objects['LIFE_Can']
    watering.move_can(root)
    watering.contents(root,life,water)
    earlier = life.DRIPS
    try:
        life.DRIPS = [(x,t+(2.6 if t>=67 else 0.),r,a) for x,t,r,a in earlier]
        drips = life.last_drops(water,height)
    finally:
        life.DRIPS = earlier
    for o in bed:
        old = o.data.attributes.get('LIFE_first_water')
        if old: o.data.attributes.remove(old)
    watering.centre_row(life,fan)
    count = life.JETS
    try:
        life.JETS = len(fan.start)
        life.soak(fan,height,bed,drips)
        hits = life.streams(fan,water,height)+drips
        watering.finish_streams(life,fan,water)
    finally:
        life.JETS = count
    life.splash(hits,water,height)
    life.wet_hollows(hits,height)
    # Transfer just the rebaked data. Keep existing object names, motion
    # blur settings, light links and all the set's material adjustments.
    for ob in list(life.COLL.objects):
        if ob.name in originals:
            continue
        original = originals.get(ob.name.rsplit('.',1)[0])
        if original is None:
            continue
        old = original.data
        ob.data.materials[0] = old.materials[0]
        original.data = ob.data
        bpy.data.objects.remove(ob,do_unlink=True)
        if not old.users:
            bpy.data.meshes.remove(old)
    for mat in set(bpy.data.materials)-mats:
        if not mat.users:
            bpy.data.materials.remove(mat)


def apply():
    castboy.apply()
    scene = bpy.context.scene
    _camera(scene.camera)
    old = B.CAN_PATH
    try:
        B.CAN_PATH = watering.POUR
        watering.performance(scene,position)
        _effort(scene)
        _pour(scene)
    finally:
        B.CAN_PATH = old
    _flight()
    crown.build(scene)
    morning.paving(scene)
    morning.enamel(scene)
    morning.wings(scene)
    _light(scene)
    _breeze(scene)
    _drift(scene)
    morning.light(scene,softbox)
    morning.coast(scene,softbox)
    harbour.build(scene,softbox)
    morning.reflections(scene,softbox)
    _grain(scene)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.0265)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(scene.frame_current)
