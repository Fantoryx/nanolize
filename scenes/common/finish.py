"""Assembly fits between independent, replaceable packages. Build time only."""
from math import sqrt

import bpy
from mathutils import Vector


def _mesh(name):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'MESH' and ob.data and len(ob.data.vertices):
        return ob


def _bounds(ob, axis):
    values = [(ob.matrix_world @ Vector(v))[axis] for v in ob.bound_box]
    return min(values), max(values)


def _clerestory():
    # The far girder runs lengthwise *inside* the original ventilation wall.
    # Keep both roof bearings on the header and return the wall behind it.
    wall = _mesh('HALL_Upper_closure')
    vents = _mesh('HALL_Upper_returns')
    dogs = _mesh('HALL_Upper_dogs')
    beam = _mesh('HALL_Header')
    truss = _mesh('ROOF_Lattice_3')
    if not all((wall, vents, dogs, beam, truss)):
        return
    group = (wall, vents, dogs)
    if any(o.parent or o.animation_data or o.library for o in group):
        return
    y0, y1 = _bounds(truss, 1)
    a, b = _bounds(wall, 1)
    if a >= y1 or b <= y0:
        return
    front = min(_bounds(o, 1)[0] for o in group)
    # Reserve the projecting edge of the truss seats and a working gap.
    back = max([y1] + [_bounds(seat, 1)[1] for suffix in ('W', 'E')
                       if (seat := _mesh('ROOF_Bearing_3_' + suffix))])
    travel = back + .015 - front
    y = _bounds(beam, 1)[1]
    top = _bounds(beam, 2)[1]
    x0, x1 = _bounds(wall, 0)
    far = b + travel + .012
    if not (0 < travel < .45 and .01 < far-y < .5 and x1-x0 > 25
            and abs(_bounds(wall, 2)[0]-top) < .002 and wall.users_collection):
        return
    # A cast return from the back of the header carries the moved sill.
    # Leave the front face, fork seats, glazing and light path in place.
    mesh = bpy.data.meshes.new('HALL_Rear_ledge')
    mesh.from_pydata([(x, v, z) for z in (top-.17, top)
                      for x, v in ((x0,y), (x1,y), (x1,far), (x0,far))], [],
                     [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5),
                      (2,3,7,6), (3,0,4,7)])
    if beam.active_material:
        mesh.materials.append(beam.active_material)
    mesh.update()
    shelf = bpy.data.objects.new(mesh.name, mesh)
    wall.users_collection[0].objects.link(shelf)
    edge = shelf.modifiers.new('HALL_Arrises', 'BEVEL')
    edge.width = .003
    edge.segments = 2
    for ob in group:
        ob.location.y += travel


def _clamp():
    # BIRD flattens at the pinch. The two GRIP shoes were moulded to a
    # circular, unloaded skirt, so their corners cut into the outer webs.
    # Reface only the first rubber lands, keeping the grooves and curled
    # edges, the bonded back, jaw travel and keyed pad deflection.
    coupling = bpy.data.objects.get('GRIP_Clamp_coupling')
    if not (_mesh('BIRD_Flight feathers') and coupling):
        return
    # Both packages correct wrist interpolation error during the lift.
    # With both present the quick-change coupling already tracks the bird.
    # Applying the same residual again to the feather tips drives one side
    # 2.7 mm through the rubber between poses. Keep clamp and flare intact.
    if coupling.animation_data and coupling.animation_data.action:
        for name in ('BIRD_Flight feathers', 'BIRD_Quills and spines'):
            part = _mesh(name)
            if not part or not part.data.shape_keys or part.data.shape_keys.library:
                continue
            blocks = part.data.shape_keys.key_blocks
            for label in ('Pad positive', 'Pad negative', 'Skew', 'Pitch'):
                key = blocks.get('BIRD_' + label)
                if key:
                    key.mute = True
    for tag, sign in (('A', 1), ('B', -1)):
        pad = _mesh('GRIP_Clamp_pad' + tag)
        if not pad or not pad.parent or pad.parent.name != 'GRIP_Clamp_jaw' + tag:
            continue
        me = pad.data
        if me.library or me.users != 1 or me.get('assembly_fitted'):
            continue
        keys = list(me.shape_keys.key_blocks) if me.shape_keys else []
        if any(len(k.data) != len(me.vertices) for k in keys):
            continue
        # Verify the existing contact profile before adapting it.
        if not (-.0017 < min(sign*v.co.y for v in me.vertices) < -.0012
                and max(abs(v.co.x) for v in me.vertices) < .011):
            continue
        for v in me.vertices:
            x, y, z = v.co
            if y*sign > .00175 or z >= .00347:
                continue
            radius = .0305 + max(0., z) * (.002 / .0056)
            curve = sqrt(radius*radius - x*x) - .0305
            weight = min(1., (.00347-z) / .00217)
            dy = -sign * curve * weight
            v.co.y += dy
            for key in keys:
                key.data[v.index].co.y += dy
        me.update()
        me['assembly_fitted'] = True


def finish():
    bpy.context.view_layer.update()
    _clerestory()
    _clamp()
