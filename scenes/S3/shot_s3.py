"""S3 • Five strokes in one breath. Only the S3 instance is rebuilt."""
import importlib
import json
import math
from pathlib import Path
import sys
import types

import bpy
from mathutils import Vector, Euler, Quaternion

import base as B
import filmlook
import shot_s3_stage as stage
import shot_s3_gait as gait
import shot_s3_wear_red
import shot_s3_wear_teal


def choreography():
    """Make a shot-local copy. Resolve the drag shots from the new strike
    table *before* baking any pistons, hands, strings, loose parts or dust."""
    src = Path(B.__file__)
    text = stage.patched(src.read_text(encoding='utf-8'))
    local = types.ModuleType('base')
    local.__file__ = str(src)
    exec(compile(text,str(src),'exec'),local.__dict__)
    gait.install(local)
    gait.regulate(local)
    gait.sightlines(local)
    return local


def _drop(name):
    col = bpy.data.collections.get(name)
    if col:
        for ob in list(col.all_objects):
            bpy.data.objects.remove(ob,do_unlink=True)
        for c in list(col.children_recursive):
            bpy.data.collections.remove(c)
        bpy.data.collections.remove(col)


def pocket(part):
    """Let the two nearest mains seat against the 18.2 mm dome.
    The central cross stays tangent at full indentation."""
    original = part.pocket_weight

    def load(y,z):
        # This package works in millimetres. Spread the dish through
        # the central grid square, falling off before the next crossing.
        r = math.hypot(y, z-part.BED)
        relief = .22*B.ramp(r,0.,3.9)*(1.-B.ramp(r,5.,9.))
        return min(1., original(y,z) + relief/(B.DENT*1000))

    part.pocket_weight = load


def restage():
    global B
    B = choreography()
    here = Path(B.__file__).parent
    for name in list(sys.modules):
        if name.startswith('region_') or name in ('finish','surface','motion','look'):
            del sys.modules[name]
    sys.modules['base'] = B
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.build_base()
    for package in json.loads((here/'regions.json').read_text()):
        key = package['id'].upper()
        if key=='GRIP':
            # The pads ride the original slides, nearer the end stops.
            # Keep the feather mould and its compression in model units.
            B.JAW_CLOSED, B.JAW_TRAVEL = .0427, .0038
        part = importlib.import_module('region_'+key.lower())
        if key=='ARMS':
            # Keep the ivory claw turned in as it comes out of shadow.
            # Open the palm into the ready stance as the knees compress.
            part.CLAW_ROLL = ((1,-7),(110,-36),(130,-53),(141,-42),
                              (153,-20))+part.CLAW_ROLL[2:]
        if key=='JADE':
            # Plant the boot as the body turns.
            part.KICK_STOP = ((1,0),(720,0))
        if key=='RACKET':
            pocket(part)
        part.build()
        if key=='GRIP':
            B.JAW_CLOSED, B.JAW_TRAVEL = .0305, .0038/1.4
        _drop('PROXY_'+key)
    for name,call in (('finish','finish'),('surface','apply'),('motion','apply'),('look','apply')):
        if (here/(name+'.py')).is_file():
            getattr(importlib.import_module(name),call)()
    B.setup_shot('S3')


def path(f):
    x,y,z,pan,tilt,lens,focus = stage.view(110+f)
    return Vector((x,y,z)), Euler((math.radians(90+tilt),0.,-math.radians(pan)),'XYZ').to_quaternion(),lens,focus


def dolly(sc):
    cam = sc.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    data.dof.focus_object = None
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.lens,data.dof.focus_distance = path(1)[-2:]
    filmlook.dof(cam,'wide',fstop=5.3)
    poses = []
    for i in range(2*(B.N+1)+1):
        f = i*.5
        eye,rotation,data.lens,data.dof.focus_distance = path(f)
        poses.append((f,eye,rotation))
        data.keyframe_insert('lens',frame=f)
        data.dof.keyframe_insert('focus_distance',frame=f)
    B.keyposes(cam,poses)
    B.linear(data)
    sc.frame_set(1)


def fittings():
    # One constant enlargement about the cork tip, for every mesh and
    # every frame. Seat the offered shuttle on the clamp by moving its
    # mount, keeping the pad and feather deformations in their own units.
    bird = bpy.data.objects['RIG_BIRD_COM']
    for part in bird.children:
        part.location = 1.4*part.location + (.4*B.COM)*B.Z
        part.scale *= 1.4
    frames = {f for f,t in B.strike_frames() if f<=39}
    frames.update(i*.5 for i in range(79))
    for f in B._times(frames):
        p,q = B.shuttle(B.now(f))
        seat = .4*(B.PINCH+B.COM)*(1.-B.ramp(f,34,39))
        bird.location = p - (q@B.Z)*seat
        bird.keyframe_insert('location',frame=f)
    B.linear(bird)
    # This last returning shoe lands toe first. Its safety spring
    # normally lifts the forefoot clear of an incoming heel strike.
    for ob in bpy.data.objects:
        if ob.name.startswith('JADE_LegR.') and ob.type=='MESH' and ob.data.shape_keys:
            spring = ob.data.shape_keys.key_blocks.get('Instep spring')
            if spring:
                import craft
                for curve in craft.curves(ob.data.shape_keys):
                    if curve.data_path == spring.path_from_id('value'):
                        for pt in curve.keyframe_points:
                            if pt.co.x > 137:
                                pt.co.y = 0.
                        curve.update()
    # Match the antenna angle of the portrait at the cut.
    hinge = bpy.data.objects['TEAL_Hinge']
    axle = hinge.rotation_quaternion @ B.Y
    for f,t in B.frames():
        hinge.delta_rotation_quaternion = Quaternion(axle,math.radians(B.curve(t,(110,31),(126,0))))
        hinge.keyframe_insert('delta_rotation_quaternion',frame=f)
    B.linear(hinge)
    colors = {'9E87C5':'7FAFA8', '9670EC':'5FB8B0',
              'C23BFA':'5FB8B0','BF5DFF':'5FB8B0','7D7FFC':'5FB8B0'}
    def rgb(code):
        return tuple(((v/255+.055)/1.055)**2.4 for v in bytes.fromhex(code))
    mat = bpy.data.materials['TEAL_Meniscus']
    for node in mat.node_tree.nodes:
        if node.type=='VALTORGB':
            for stop in node.color_ramp.elements:
                for old,new in colors.items():
                    if max(abs(a-b) for a,b in zip(stop.color,rgb(old)))<.0002:
                        stop.color = (*rgb(new),1.)
                        break


def trim(name, gain):
    o = bpy.data.objects.get('LOOK_' + name)
    if o and o.type == 'LIGHT':
        o.data.energy *= gain


def card(name, at, toward, size, watts, color, parts):
    # Narrow reflections of the frosted roof and return from the west wall.
    name = 'S3_' + name
    lamp = bpy.data.lights.new(name, 'AREA')
    obj = bpy.data.objects.new(name, lamp)
    B.collection('S3_Lights').objects.link(obj)
    lamp.energy, lamp.color = watts, color
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.spread = math.radians(115.)
    lamp.cycles.max_bounces = 1
    obj.location = at
    obj.rotation_euler = (Vector(toward)-Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    obj.visible_volume_scatter = name == 'S3_Dust'
    # Flag the returns to the performers, keeping the sun pattern stationary.
    receivers = bpy.data.collections.new(name + '_receivers')
    for part in parts:
        c = bpy.data.collections.get(part)
        if c:
            receivers.children.link(c)
    obj.light_linking.receiver_collection = receivers
    return obj


def split_return(lamp, parts, gain, color=None):
    """Keep the same source and flags, with a separate level on these parts."""
    special = lamp.copy()
    special.data = lamp.data.copy()
    special.name = lamp.name + '_for_' + parts[0]
    lamp.users_collection[0].objects.link(special)
    special.data.energy *= gain
    if color is not None:
        special.data.color = color

    receivers = bpy.data.collections.new(special.name + '_receivers')
    for part in parts:
        receivers.children.link(bpy.data.collections[part])
    special.light_linking.receiver_collection = receivers

    rest = lamp.light_linking.receiver_collection
    if rest is None:
        rest = bpy.data.collections.new(lamp.name + '_flag')
        for collection in receivers.children:
            rest.children.link(collection)
        for child in rest.collection_children:
            child.light_linking.link_state = 'EXCLUDE'
        lamp.light_linking.receiver_collection = rest
    else:
        # West already has a list of players and the net.
        for collection in receivers.children:
            rest.children.unlink(collection)


def lighting(sc):
    # Active bodies and rim against a dark bay, with warm light from high right.
    trim('Sun', 1.24)
    trim('North_return', .54)
    trim('Gallery_return', 1.31)
    trim('Stair_return', .96)
    trim('East_return', .92)
    trim('High_return', .84)
    sc.view_settings.exposure += .065
    players = ('RED','CORE','ARMS','TEAL','JADE','GRIP','RACKET')
    transom = card('Transom', (3.4,4.25,6.5), (-.74,-.05,1.18),
         (4.7,.93), 712., (1.,.796,.59), players+('BIRD',))
    card('West', (-5.9,-.91,2.68), (-1.,.5,1.2),
         (2.15,3.15), 156., (.74,.876,1.), players+('NET',)).visible_glossy = False
    glint = card('Feather', (.1,-3.83,4.9), (.15,0.,2.05),
         (5.4,2.16), 410., (1.,.962,.868), ('BIRD',))
    for obj in sc.objects:
        if obj.name.startswith(('NET_Upright', 'NET_Fairlead', 'NET_Socket', 'NET_Split bush')):
            glint.light_linking.receiver_collection.objects.link(obj)
        if obj.name.startswith(('NET_Squares','NET_Interlocks','NET_Lace','NET_Frayed hems')):
            transom.light_linking.receiver_collection.objects.link(obj)
    # Limit the backlight to TEAL's lead foot. The drifting flecks
    # elsewhere should only pick up the real strips of sunlight.
    dust = card('Dust', (4.65,3.93,3.78), (2.17,.26,.12),
         (2.25,.72), 1020., (1.,.851,.63), ('LIFE',))
    dust.data.spread = math.radians(43.)

    # Keep the light in the metal. Flag the broad reflected sources
    # off the playing surface so the boot shadows survive the glare.
    # Leave the blue rake from the north in the old varnish.
    flag = bpy.data.collections.new('S3_Floor_flag')
    flag.children.link(bpy.data.collections['FLOOR'])
    flag.collection_children[0].light_linking.link_state = 'EXCLUDE'
    for side in ('Stair', 'Opal', 'East', 'High'):
        sc.objects['LOOK_' + side + '_return'].light_linking.receiver_collection = flag

    # The weathered red enamel needs a neutral return. Keep the blue
    # reflections on the other player, strings, net and varnished court.
    for name in ('LOOK_North_return', 'S3_West'):
        split_return(sc.objects[name], ('RED', 'ARMS', 'CORE'), 1.10, (1., 1., 1.))

    # Let the columns and benches fall back behind the sunlit court.
    for name in ('LOOK_Gallery_return', 'LOOK_End_return'):
        split_return(sc.objects[name], ('HALL', 'BAY'), .10)

    # Keep the low dust over the boards. Thinning the air uniformly
    # loses the light on the wood before the upper bays are dim enough.
    haze = bpy.data.materials['FILM_haze_0']
    haze.cycles.homogeneous_volume = False
    nt = haze.node_tree
    scatter = next(n for n in nt.nodes if n.type == 'VOLUME_SCATTER')
    scatter.inputs['Color'].default_value = (.88, .96, .98, 1.)
    point = nt.nodes.new('ShaderNodeNewGeometry')
    axis = nt.nodes.new('ShaderNodeSeparateXYZ')
    density = nt.nodes.new('ShaderNodeMapRange')
    point.location, axis.location, density.location = (-940, 0), (-740, 0), (-550, 0)
    density.label = 'Court dust by height (m)'
    density.interpolation_type = 'SMOOTHSTEP'
    density.clamp = True
    density.inputs['From Min'].default_value = 1.10
    density.inputs['From Max'].default_value = 1.75
    density.inputs['To Min'].default_value = .0108
    density.inputs['To Max'].default_value = .00775
    nt.links.new(point.outputs['Position'], axis.inputs[0])
    nt.links.new(axis.outputs['Z'], density.inputs['Value'])
    nt.links.new(density.outputs[0], scatter.inputs['Density'])

    # A fleck flashed by the sun still has to read smaller and fainter
    # than a white skirt. Retain the distribution of individual values.
    for name in ('LIFE_Floating lint', 'MOTION_Cotton fly'):
        mat = bpy.data.materials.get(name)
        if not (mat and mat.use_nodes):
            continue
        for n in mat.node_tree.nodes:
            if n.type not in ('MIX_RGB','BSDF_DIFFUSE','BSDF_TRANSLUCENT'):
                continue
            for socket in n.inputs:
                if socket.type == 'RGBA' and not socket.is_linked:
                    col = socket.default_value
                    col[:3] = tuple(.45*v for v in col[:3])


def swing_samples(sc):
    """Resolve the few milliseconds of pocketing within the 15.6 ms exposure.
    Follow the same curved path on both sides of the hand-to-grip joint."""
    moving = [o for o in sc.objects if o.name.startswith('RACKET_')]
    for name in ('RIG_RED_HAND_R', 'RIG_TEAL_HAND_L'):
        hand = sc.objects.get(name)
        if hand:
            moving.extend(hand.children_recursive)
    for obj in moving:
        if obj.type in ('MESH', 'CURVE'):
            obj.cycles.motion_steps = max(obj.cycles.motion_steps, 3)


def apply():
    restage()
    sc = bpy.context.scene
    dolly(sc)
    fittings()
    swing_samples(sc)
    shot_s3_wear_red.apply()
    shot_s3_wear_teal.apply()
    lighting(sc)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.029)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, shutter=.375)
    sc.render.compositor_device = 'CPU'
