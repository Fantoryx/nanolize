"""S7 | Still a pair. One rising pull from the turned turret to the salute."""
import math

import bpy
import numpy as np
from mathutils import Vector

import base as B
import filmlook
import tremble
import shot_s7_stage as stage
import shot_s7_wear_red
import shot_s7_wear_teal
from shot_s7_marks import DOLLY


def _ease(f, a, b):
    x = min(1., max(0., (f-a)/(b-a)))
    return x*x*x*(10. + x*(-15. + 6.*x))


def _spline(rows):
    """Fit a natural cubic to each surveyed dolly channel."""
    a = np.array(rows)
    f, y = a[:,0], a[:,1:]
    h = np.diff(f)
    m = np.eye(len(a))
    rhs = np.zeros_like(y)
    for i in range(1, len(a)-1):
        left, right = h[i-1], h[i]
        m[i, i-1:i+2] = (left, 2*(left+right), right)
        rhs[i] = 6*((y[i+1]-y[i])/right-(y[i]-y[i-1])/left)
    k = np.linalg.solve(m,rhs)
    def sample(t):
        i = min(len(f)-2, max(0, np.searchsorted(f,t)-1))
        u = (t-f[i])/h[i]
        v = 1-u
        return v*y[i]+u*y[i+1] + ((v**3-v)*k[i]+(u**3-u)*k[i+1])*(h[i]**2/6)
    return sample


_rail = _spline(DOLLY)


def _camera(f):
    """Pull past the net post and finish with the rims over its low point."""
    x,y,z,pan,tilt,mm = _rail(652+f)
    eye = Vector((x,y,z))
    axis = B.rot(-pan,0,tilt) @ B.Y
    rotation = axis.to_track_quat('-Z','Y')
    travel = _ease(f, 3.5, 29.5)
    # Start between the amber windows and the near fingers, then split
    # the faces and both string beds. Ease into the stop curve.
    focus_mark = Vector((-2.21 + 2.17*travel, -.48+.19*travel, 1.79-.23*travel))
    focus = (focus_mark-eye).dot(axis)
    return eye, rotation, mm, focus, 8. - 3.95*travel


def _dolly(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    data.dof.focus_object = None
    keys = []
    for i in range(69*4+1):
        f = i/4
        p, q, mm, focus, stop = _camera(f)
        keys.append((f, p, q))
        data.lens = mm
        data.dof.focus_distance = focus
        zone = filmlook.dof(cam, 'medium', fstop=stop)
        data.keyframe_insert('lens', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
        data.dof.keyframe_insert('aperture_fstop', frame=f)
        if f in (1, 17, 34, 51, 68):
            print('S7 gate', f, tuple(round(a, 3) for a in p), round(mm, 1), zone)
    B.keyposes(cam, keys)
    B.linear(data)
    scene.frame_set(1)
    tremble.bake(cam, frames=68, seed=7103, preset='ground', peak_px=2.7,
                 envelope=lambda f: .13 + .87*(_ease(f, 3, 16)-_ease(f, 23, 38)))


def _stock():
    """Apply the two shared wide-shot colour corrections in linear light."""
    def colour(hexcode):
        def linear(x):
            x /= 255.
            return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
        return (*map(linear, bytes.fromhex(hexcode)),1.)
    m = bpy.data.materials.get('TEAL_Meniscus')
    if m:
        changes = {colour(s):colour(t) for s,t in
                   [('9E87C5','7FAFA8'),('9670EC','5FB8B0'),('C23BFA','5FB8B0'),
                    ('BF5DFF','5FB8B0'),('7D7FFC','5FB8B0')]}
        for node in m.node_tree.nodes:
            if node.type == 'VALTORGB':
                for stop in node.color_ramp.elements:
                    for old,new in changes.items():
                        if max(abs(a-b) for a,b in zip(stop.color,old))<.0001:
                            stop.color = new
                            break
    for name in ('LIFE_Floating lint','MOTION_Cotton fly'):
        m = bpy.data.materials.get(name)
        if not m:
            continue
        for node in m.node_tree.nodes:
            if node.type in ('MIX_RGB','BSDF_DIFFUSE','BSDF_TRANSLUCENT'):
                for socket in node.inputs:
                    if socket.type == 'RGBA' and not socket.is_linked:
                        c = socket.default_value
                        c[:3] = [x*.45 for x in c[:3]]


def _return(name, source, mark, width, height, power, colour, spread, smoke=False):
    data = bpy.data.lights.new('S7_'+name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = width, height
    data.energy = power
    data.spread = math.radians(spread)
    data.color = colour
    data.cycles.max_bounces = 1
    lamp = bpy.data.objects.new(data.name, data)
    lamp.location = source
    ray = Vector(mark) - Vector(source)
    lamp.rotation_euler = ray.to_track_quat('-Z', 'Y').to_euler()
    lamp.visible_volume_scatter = smoke
    B.collection('S7').objects.link(lamp)
    return lamp


def _flag(lamp, *names, air=False):
    """Flag each return down to its subjects without relighting the set."""
    receivers = bpy.data.collections.new(lamp.name + '_receivers')
    for name in names:
        group = bpy.data.collections.get(name)
        if group:
            receivers.children.link(group)
    if air:
        for obj in bpy.context.scene.objects:
            if obj.name.startswith('FILM_haze'):
                receivers.objects.link(obj)
    if receivers.children or receivers.objects:
        lamp.light_linking.receiver_collection = receivers
    else:
        lamp.data.energy = 0.


_RED = ('RED', 'ARMS', 'CORE')


def _copy_light(lamp, suffix, scale):
    copy = lamp.copy()
    copy.data = lamp.data.copy()
    copy.name = copy.data.name = lamp.name + suffix
    copy.data.energy *= scale
    lamp.users_collection[0].objects.link(copy)
    return copy


def _neutral_return(lamp, grey):
    """Keep the blue return on the set and give RED the same source in white."""
    white = _copy_light(lamp, '_RED', 1.20)
    white.data.color = (grey,) * 3
    _flag(white, *_RED)

    receivers = lamp.light_linking.receiver_collection
    if receivers is None and white.light_linking.receiver_collection:
        receivers = white.light_linking.receiver_collection.copy()
        receivers.name = lamp.name + '_exclude_RED'
        for child in receivers.collection_children:
            child.light_linking.link_state = 'EXCLUDE'
        lamp.light_linking.receiver_collection = receivers
    elif receivers:
        for name in _RED:
            if name in receivers.children:
                receivers.children.unlink(receivers.children[name])
    return white


def _light(scene):
    # Keep the direction of the sun and the shadow of each roof bar.
    # Snatch a warmer glint off the ovals as they rise into the skylight.
    machines = ('ARMS', 'CORE', 'GRIP', 'JADE', 'RED', 'TEAL', 'RACKET')
    glass = _return('Glass', (2.39, 2.36, 5.10), (-.54, -.32, 1.76),
                    1.61, .49, 361., (1., .786, .537), 55.)
    # Keep this hard reflection off both visors at the instant of touch.
    _flag(glass, 'CORE', 'ARMS', 'JADE', 'GRIP', 'RACKET')
    rail = _return('Rail', (-2.45, 2.9, 3.23), (-1.83, -.21, 1.64),
                   1.89, .33, 107., (.76, .76, .76), 38., smoke=True)
    _flag(rail, 'LIFE', 'RED', 'ARMS', 'CORE', 'RACKET')
    # Split the high waiting hand and the low, horizontal string bed.
    floor = _return('Floor', (-.38, -4.06, .40), (-.37, -.36, 1.39),
                    2.05, .31, 49., (.585, .811, 1.), 32.)
    _flag(floor, *machines)
    side = _return('Catwalk', (-4., .93, 3.95), (.67, -.31, 1.65),
                   1.60, .86, 106., (1., .856, .69), 29.)
    _flag(side, 'TEAL', 'JADE', 'GRIP', 'RACKET')
    silver = _return('Clerestory', (3.85, 3.12, 3.74), (1.28, -.26, 1.43),
                     2.64, .34, 95., (.608, .884, 1.), 53.)
    _flag(silver, 'TEAL', 'JADE', 'GRIP')

    # A cleaner pane over the court. Its light catches air behind the rims.
    aim = Vector((.567, 1.51, 1.65))
    pane = _return('Pane', aim + 10*Vector(B.SUN_TO), aim,
                   1.71, 1.51, 222., (1., .744, .491), 5.95, smoke=True)
    _flag(pane, 'LIFE', air=True)

    for name, factor in (('Sun', 1.205), ('North_return', .649),
                         ('High_return', .557), ('Gallery_return', .82),
                         ('Stair_return', .38)):
        lamp = bpy.data.objects.get('LOOK_'+name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= factor
            if name == 'North_return':
                lamp.data.color = (.38, .697, 1.)
                _neutral_return(lamp, .65)
    bounce = _neutral_return(floor, .78)
    # The low strip crosses both eye windows as he turns through frame 10.
    # Let the amber through and keep the white strip off the glass.
    group = bounce.light_linking.receiver_collection
    guard = bpy.data.objects.get('ARMS_Pauldron_R')
    if group:
        for part in (guard, bpy.data.objects.get('RED_Face_Grilles')):
            if part:
                group.objects.link(part)
        for entry in group.collection_objects:
            entry.light_linking.link_state = 'EXCLUDE'
    # Keep full floor bounce on the shell as he leaves the sun. When it
    # rolls square to the reflection, flag down just that plate by a stop.
    if group and guard:
        dim = _copy_light(bounce, '_Guard', 1.)
        patch = bpy.data.collections.new(dim.name + '_receivers')
        patch.objects.link(guard)
        dim.light_linking.receiver_collection = patch
        for f, scale in ((25, 1.), (34, .5)):
            dim.data.energy = scale * bounce.data.energy
            dim.data.keyframe_insert('energy', frame=f)

    # The near edge of the roof light catches RED as he looks back. He
    # leaves that patch in the pull-back, without changing the shaft in air.
    edge = _return('Roof_edge', (-1.44, -5.03, 3.85), (-2.36, -.79, 1.39),
                   .80, .48, 23., glass.data.color, 35.)
    _flag(edge, *_RED)
    if not edge.light_linking.receiver_collection:
        return
    # As the guard turns into the main sun, ease the overlap, then fade.
    for f, power in ((1, 23.), (9, 14.), (13, 14.), (19, 13.), (21, 10.4), (25, 0.)):
        edge.data.energy = power
        edge.data.keyframe_insert('energy', frame=f)


def _print(scene):
    scene.view_settings.exposure += .031
    if not scene.use_nodes:
        return
    # Reuse the CPU lens pass. Less veiling light in the toe and slightly
    # more grain, with the same neutral gain and the same film stock.
    nodes = scene.node_tree.nodes
    toe = nodes.get('LOOK_Toe')
    if toe:
        toe.inputs[2].default_value = (.0016, .0044, .0076, 1.)
    gain = nodes.get('FILM_lens_noise_gain')
    offset = nodes.get('FILM_lens_noise_one')
    if gain and offset:
        strength = 1.45 * gain.inputs[2].default_value[0]
        gain.inputs[2].default_value = (strength,)*3 + (1.,)
        offset.inputs[2].default_value = (1. - strength*.5,)*3 + (1.,)


def apply():
    global B
    B = stage.rebuild(B)
    scene = bpy.context.scene
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.026)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, .5)
    _dolly(scene)
    _stock()
    shot_s7_wear_red.apply()
    shot_s7_wear_teal.apply()
    _light(scene)
    _print(scene)
    scene.frame_set(1)
