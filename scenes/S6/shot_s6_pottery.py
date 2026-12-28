"""S6 glaze, blade and terracotta, applied after the surface pass."""
import bpy
from region_fruit_tools import rgb
from region_supper import Paint


def source(socket):
    return socket.links[0].from_socket


def recolour(node, codes):
    for stop, code in zip(node.color_ramp.elements, codes):
        stop.color = rgb(code)


def paving(mat):
    p = Paint(mat)
    p.t.nodes.remove(p.xyz.node)  # The paving already has texture coordinates.
    color = source(p.bs.inputs['Base Color'])
    roughness = p.add(source(p.bs.inputs['Roughness']), .12)
    p.set('Base Color', p.mix(.5, color, 'CDB8A6'))
    p.set('Roughness', p.math('MINIMUM', .95, roughness))
    p.bs.location.x += 580
    p.t.nodes['Material Output'].location.x += 580
    for i, j in [('Base Color', 0), ('Roughness', -280)]:
        node = source(p.bs.inputs[i]).node
        node.location = (p.bs.location.x-240, p.bs.location.y+j)
        node.label = 'Sun-bleached clay'
    roughness.node.location = (p.bs.location.x-460, p.bs.location.y-280)


def jug(ob):
    # Leave the original foot material on all the other dishes. The nick
    # at the base also exposes the same dark, iron-rich clay.
    foot = ob.data.materials[1].copy()
    foot.name = 'S6_Jug earthenware'
    biscuit = ('32252A', '443135', '5B4140')
    recolour(next(n for n in foot.node_tree.nodes if n.type == 'VALTORGB'), biscuit)
    ob.data.materials[1] = foot
    ob.data.materials[2] = foot

    # Work on the existing glaze shared by the body and handle. Retain
    # thrown ridges, worn lip, pores and the pooling close to the foot.
    p = Paint(ob.data.materials[0])
    nodes = p.t.nodes
    nodes['Vector Math'].inputs[1].default_value = (1.54, 1.54, 1.5)
    tint = nodes['Noise Texture']
    tint.inputs['Scale'].default_value = 13.75
    tint.inputs['Detail'].default_value = 4.2
    tint.inputs['Roughness'].default_value = .54
    tint.inputs['Distortion'].default_value = .42
    recolour(nodes['Color Ramp'], ('1C3F2D', '2F4B4B', '5E716C'))
    source(nodes['Color Ramp'].inputs[0]).node.inputs[0].default_value = .5
    # Use the colour of each Voronoi cell to vary the size of the iron
    # freckles independently of the broad variation in glaze thickness.
    stain = source(p.bs.inputs['Base Color']).node
    stain.inputs[2].default_value = rgb('43271A')
    specks = nodes['Voronoi Texture']
    specks.inputs['Scale'].default_value = 173
    variation = p.scale(specks.outputs['Color'], .15, .81, .096, -.102)
    radius = nodes['Map Range']
    p.wire(radius, 0, p.add(source(radius.inputs[0]), variation))
    radius.inputs[1].default_value = .16
    radius.inputs[2].default_value = .069
    nodes['Map Range.001'].inputs[3].default_value = .39
    # Suppress long vertical runs while keeping the kiln variation.
    nodes['Map Range.002'].inputs[4].default_value = .10

    # The dip stops about 20 mm above the table. A slightly deeper
    # green meniscus sits above a ragged line where the slip drained.
    z = nodes['Separate XYZ'].outputs[2]
    grit = nodes['Noise Texture.001'].outputs[0]
    tide = p.noise(31, 3.5, .61, dist=.57)
    h = p.add(z, p.add(p.ma(tide,.024,-.012), p.ma(grit,.005,-.0025)))
    bare = p.scale(h, .0206, .0196)
    bead = p.scale(h, .0258, .0224)
    clay = p.ramp(p.ma(p.noise(50,4,.57), .62, p.mul(grit,.38)),
                  *zip((.27, .50, .71), biscuit))
    glazed = p.mix(bead, stain.outputs[0], '162E21')
    p.set('Base Color', p.mix(bare, glazed, clay))
    rough = p.add(source(p.bs.inputs['Roughness']), .22)
    p.set('Roughness', p.ma(bare, p.math('SUBTRACT', .75, rough), rough))
    p.set('Coat Weight', p.ma(bare, -.05, .05))
    p.set('Coat Roughness', p.add(source(p.bs.inputs['Coat Roughness']), .085))
    p.finish()


def apply():
    patina()
    tile = bpy.data.objects.get('ROOF_cotto')
    if tile and tile.type == 'MESH' and tile.data.materials:
        paving(tile.data.materials[0])
    pot = bpy.data.objects.get('SUPPER_green_jug')
    if pot and pot.type == 'MESH' and len(pot.data.materials) >= 3:
        jug(pot)


def patina():
    """A dull face left by the stone, with a much finer polish on the back.
    Keep the existing oxide islands, fibres, and moving tracks of moisture.
    At the raking angle of cut two this spreads the reflection next to the stem.
    """
    from shot_s6_evening import node, tint
    for name, reflectance, dry, wet in (
            ('Carbon steel', .31, .214, .295),
            ('Hone', .54, .182, .255),
            ('Spine polish', .60, .112, .227)):
        mat = bpy.data.materials.get('FRUIT_'+name)
        if not mat:
            continue
        t = mat.node_tree
        bs = t.nodes['Principled BSDF']
        tint(t, (reflectance,)*3)
        for socket, k in [('Roughness', dry), ('Coat Roughness', wet)]:
            dst = bs.inputs[socket]
            if dst.is_linked:
                n = node(t, 'Math', 'Ground steel', bs.location.x-230,
                         bs.location.y-130, 'ADD')
                t.links.new(source(dst), n.inputs[0])
                n.inputs[1].default_value = k
                t.links.new(n.outputs[0], dst)
            else:
                dst.default_value += k
