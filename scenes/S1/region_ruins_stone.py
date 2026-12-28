"""Shared tools for the cemetery. All lengths in metres, angles in radians.
Use point instances even for dressing blocks. The prototype child stays hidden.
"""
from os import environ as _film_env
from math import atan2, pi, cos, sin, ceil
from mathutils import Vector, Euler
from mathutils.bvhtree import BVHTree
from random import Random
from pathlib import Path
import bpy
import assets, supplied
import base

ASHLAR, MASONRY, FIELD, SPALL, PLATE, FLAKE = range(6)
VARIANTS = (19, 38, 32, 21, 24, 16)
PLATE_FRACTION = .235
SEED = 619657
CORE_SEED_OFFSET = 1187
BEDDING_SEED_OFFSET = 713
PREFIX = 'RUINS_'


def chalk_fallback():
    m = bpy.data.materials.new('RUINS_Chalk')
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes.new, nt.links.new
    bs = nt.nodes.get('Principled BSDF')
    tc = n('ShaderNodeNewGeometry')
    bed = n('ShaderNodeVectorMath')
    bed.operation = 'MULTIPLY'
    bed.inputs[1].default_value = (1., 1., 2.35)
    l(tc.outputs['Position'], bed.inputs[0])
    fine = n('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 6.5
    fine.inputs['Roughness'].default_value = .71
    fine.inputs['Detail'].default_value = 5
    l(bed.outputs[0], fine.inputs[0])
    col = n('ShaderNodeValToRGB')
    for a, b, c in zip(col.color_ramp.elements, [.27, .68], [(.125, .088, .065), (.67, .55, .4)]):
        a.position, a.color = b, (*c, 1)
    l(fine.outputs[0], col.inputs[0])
    l(col.outputs[0], bs.inputs['Base Color'])
    l(fine.outputs[0], bs.inputs['Roughness'])
    bump = n('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .035
    l(fine.outputs[0], bump.inputs['Height'])
    l(bump.outputs[0], bs.inputs['Normal'])
    return m


def patina():
    def rock(name):
        return assets.pbr('RUINS_Chalk', name, scale_m=1.8, variation=.17,
                          rough_add=.18, relief_mm=62, bump_strength=.88)
    if (Path(_film_env["FILM_ROOT"])/'assets/supply/RUINS.json').is_file():
        return supplied.take('RUINS', rock, chalk_fallback)
    return chalk_fallback()


def arrange(tree):
    """Put a shader's longest dependency paths on horizontal rows.

    Blender hasn't computed node dimensions in a background build. Reserve
    the heights of the major types explicitly. Inputs sharing a destination
    follow its socket order, with albedo above roughness and bump.
    """
    heights = {'TEX_IMAGE':352, 'TEX_NOISE':447, 'BSDF_PRINCIPLED':696,
             'NEW_GEOMETRY':379, 'MAPPING':430, 'MAP_RANGE':322,
             'VALTORGB':322, 'TEX_COORD':316, 'OBJECT_INFO':241}
    columns = {}
    def place(n, depth):
        if n in columns and columns[n] >= depth:
            return
        columns[n] = depth
        for socket in n.inputs:
            for link in socket.links:
                place(link.from_node, depth+1)
    place(next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
    y = {}
    for n in tree.nodes:
        n.select = False
    for n, x in columns.items():
        n.location = (330*(1-x), y.get(x, 0))
        y[x] = n.location.y-heights.get(n.type, 220)-57


def tint(mat, rgb, variable=False, dressed=False):
    nt = mat.node_tree
    n, l = nt.nodes.new, nt.links.new
    bs = next(node for node in nt.nodes if node.type == 'BSDF_PRINCIPLED')
    c = bs.inputs['Base Color']
    im = c.links[0].from_socket
    if dressed:
        skim = n('ShaderNodeMixRGB')
        skim.name = 'RUINS_Old dressing'
        skim.inputs[0].default_value = .248
        l(im, skim.inputs[1])
        skim.inputs[2].default_value = (.416, .335, .257, 1.)
        im = skim.outputs[0]
    mix = n('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.
    l(im, mix.inputs[1])
    if variable:
        oi = n('ShaderNodeObjectInfo')
        drift = n('ShaderNodeValToRGB')
        drift.name = 'RUINS_Bed colours'
        ramp = drift.color_ramp
        ramp.elements[0].color = (.51, .47, .51, 1)
        ramp.elements[1].color = (1.34, 1.38, 1.44, 1)
        ramp.elements.new(.39).color = (.817, .74, .67, 1)
        ramp.elements.new(.845).color = (1.033, 1.014, .98, 1)
        ramp.elements.new(.969).color = (1.146, 1.119, 1.12, 1)
        if dressed:
            # More homogeneous limestone on the tall, finely dressed facings.
            for e, colour in zip(ramp.elements, ((.752, .694, .619), (.891, .833, .768),
                                               (.963, .93, .879), (.997, .995, 1.027),
                                               (1.077, 1.076, 1.107))):
                e.color = (*colour, 1.)
        l(oi.outputs['Random'], drift.inputs['Fac'])
        mul = n('ShaderNodeMixRGB')
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.
        l(drift.outputs[0], mul.inputs[1])
        mul.inputs[2].default_value = (*rgb, 1)
        # The block dress and its position in the structure are independent.
        # Attribute on the source point persists on Geometry Nodes instances.
        bed = n('ShaderNodeAttribute')
        bed.attribute_type = 'INSTANCER'
        bed.attribute_name = 'RUINS_stain'
        vary = n('ShaderNodeMath')
        vary.operation = 'ADD'
        l(bed.outputs['Fac'], vary.inputs[0])
        wear = n('ShaderNodeAttribute')
        wear.attribute_name = 'RUINS_wear'
        keep = n('ShaderNodeMath')
        keep.operation = 'ADD'
        keep.inputs[1].default_value = 1.
        l(wear.outputs['Fac'], keep.inputs[0])
        l(keep.outputs[0], vary.inputs[1])
        scale = n('ShaderNodeVectorMath')
        scale.operation = 'SCALE'
        l(mul.outputs[0], scale.inputs[0])
        l(vary.outputs[0], scale.inputs['Scale'])
        l(scale.outputs[0], mix.inputs[2])
    else:
        skin = n('ShaderNodeAttribute')
        skin.attribute_name = 'RUINS_patina'
        k = n('ShaderNodeMath')
        k.operation = 'ADD'
        k.inputs[1].default_value = 1.
        l(skin.outputs['Fac'], k.inputs[0])
        tint = n('ShaderNodeVectorMath')
        tint.operation = 'SCALE'
        tint.inputs[0].default_value = rgb
        l(k.outputs[0], tint.inputs['Scale'])
        l(tint.outputs[0], mix.inputs[2])
    # Worn beds of different hardness, with warm wind-polished areas and
    # chalk exposed in small fractures. The material stays fixed in the rock.
    geo = n('ShaderNodeNewGeometry')
    layers = n('ShaderNodeVectorMath')
    layers.operation = 'MULTIPLY'
    l(geo.outputs['Position'], layers.inputs[0])
    layers.inputs[1].default_value = (2.18, 2.18, 6.9) if variable else (3.1, 3.1, 1.1)
    grain = n('ShaderNodeTexNoise')
    grain.name = 'RUINS_Mineral deposits'
    if dressed:
        layers.inputs[1].default_value = (1.65, 1.65, .46)
        grain.name = 'RUINS_Runoff on tombs'
    grain.inputs['Scale'].default_value = 1.36 if dressed else 2.2
    grain.inputs['Detail'].default_value = 2.6
    grain.inputs['Roughness'].default_value = .65
    l(layers.outputs[0], grain.inputs['Vector'])
    ramp = n('ShaderNodeValToRGB')
    ramp.name = 'RUINS_Shell beds'
    r = ramp.color_ramp
    r.elements[0].position = .30
    r.elements[0].color = (.37, .4, .44, 1)
    r.elements[1].position = .708
    r.elements[1].color = (1.84, 1.91, 2.13, 1)
    r.elements.new(.43).color = (.821, .745, .679, 1)
    r.elements.new(.574).color = (1.14, 1.09, 1.026, 1)
    l(grain.outputs['Fac'], ramp.inputs[0])
    x = n('ShaderNodeVectorMath')
    x.operation = 'MULTIPLY'
    l(mix.outputs[0], x.inputs[0])
    # The grain is exposed unevenly. Large dressed stones still have
    # patches of wind-polished face. Fine sand damps the gravel pattern.
    var = n('ShaderNodeMixRGB')
    var.name = 'RUINS_Exposed veins'
    var.inputs[1].default_value = (1, 1, 1, 1)
    l(ramp.outputs[0], var.inputs[2])
    drift = n('ShaderNodeMapRange')
    if variable:
        l(oi.outputs['Random'], drift.inputs[0])
        drift.inputs[3].default_value = .634 if dressed else .935
        drift.inputs[4].default_value = .36
    else:
        l(skin.outputs['Fac'], drift.inputs[0])
        drift.inputs[2].default_value = 1.65
        drift.inputs[3].default_value = .69
        drift.inputs[4].default_value = .09
    l(drift.outputs['Result'], var.inputs[0])
    l(var.outputs[0], x.inputs[1])
    clamp = n('ShaderNodeVectorMath')
    clamp.operation = 'MINIMUM'
    clamp.inputs[1].default_value = (.835, .83, .817)
    l(x.outputs[0], clamp.inputs[0])
    surface = clamp.outputs[0]
    if dressed:
        # Brown mineral crust crosses the old bed joints below the lip.
        # Broad stains break into finer vertical threads on one flank,
        # interrupted where the surface of a stone has flaked away.
        plane = n('ShaderNodeVectorMath')
        plane.operation = 'MULTIPLY'
        l(geo.outputs['Position'], plane.inputs[0])
        plane.inputs[1].default_value = (.39, .39, .11)
        crust = n('ShaderNodeTexNoise')
        crust.name = 'RUINS_Streaks below the coping'
        crust.inputs['Scale'].default_value = 1.
        crust.inputs['Detail'].default_value = 4.25
        crust.inputs['Roughness'].default_value = .58
        l(plane.outputs[0], crust.inputs['Vector'])
        wash = n('ShaderNodeMath')
        wash.operation = 'MULTIPLY_ADD'
        l(grain.outputs['Fac'], wash.inputs[0])
        wash.inputs[1].default_value = .31
        l(crust.outputs['Fac'], wash.inputs[2])
        dried = n('ShaderNodeMapRange')
        dried.interpolation_type = 'SMOOTHSTEP'
        l(wash.outputs[0], dried.inputs[0])
        dried.inputs[1].default_value = .721
        dried.inputs[2].default_value = .864
        rind = n('ShaderNodeMixRGB')
        rind.blend_type = 'MULTIPLY'
        l(dried.outputs['Result'], rind.inputs[0])
        l(surface, rind.inputs[1])
        rind.inputs[2].default_value = (.46,.405,.378,1.)
        surface = rind.outputs[0]
    if variable:
        # Chalk blown across the terraces sticks to the exposed crowns
        # and collects in patches beside the uprights. Use the real normal
        # after placement, so a tipped flake sheds dust on the steep face.
        film = n('ShaderNodeAttribute')
        film.attribute_type = 'INSTANCER'
        film.attribute_name = 'RUINS_lime'
        slope = n('ShaderNodeSeparateXYZ')
        l(geo.outputs['True Normal'], slope.inputs[0])
        trap = n('ShaderNodeMapRange')
        trap.interpolation_type = 'SMOOTHSTEP'
        trap.inputs[1].default_value = .28
        trap.inputs[2].default_value = .95
        l(slope.outputs[2], trap.inputs[0])
        amount = n('ShaderNodeMath')
        amount.operation = 'MULTIPLY'
        l(trap.outputs['Result'], amount.inputs[0])
        l(film.outputs['Fac'], amount.inputs[1])
        powder = n('ShaderNodeMixRGB')
        powder.name = 'RUINS_Limestone flour'
        powder.inputs[0].default_value = .175
        powder.inputs[1].default_value = (.598, .455, .314, 1.)
        l(ramp.outputs[0], powder.inputs[2])
        dust = n('ShaderNodeMixRGB')
        dust.name = 'RUINS_Sheltered beds'
        l(amount.outputs[0], dust.inputs[0])
        l(surface, dust.inputs[1])
        l(powder.outputs[0], dust.inputs[2])
        surface = dust.outputs[0]
    else:
        # An uneven mantle of drift sand in the lee of the lower stones.
        # It fills the interstices first, burying dark pebbles and softening
        # the relief of the gravel, then merges with the dry ground.
        boundary = n('ShaderNodeAttribute')
        boundary.attribute_name = 'RUINS_silt'
        wind = n('ShaderNodeMapRange')
        l(boundary.outputs['Fac'], wind.inputs[0])
        wind.inputs[3].default_value = .0
        wind.inputs[4].default_value = .865
        drift = n('ShaderNodeMixRGB')
        drift.name = 'RUINS_Drift at the foot'
        l(wind.outputs['Result'], drift.inputs[0])
        l(surface, drift.inputs[1])
        fines = n('ShaderNodeMixRGB')
        fines.blend_type = 'MULTIPLY'
        fines.inputs[0].default_value = .204
        fines.inputs[1].default_value = (.282, .175, .105, 1.)
        l(ramp.outputs[0], fines.inputs[2])
        l(fines.outputs[0], drift.inputs[2])
        for bp in list(nt.nodes):
            if bp.type == 'BUMP':
                squash = n('ShaderNodeMapRange')
                squash.inputs[3].default_value = bp.inputs['Strength'].default_value
                squash.inputs[4].default_value = .19
                l(boundary.outputs['Fac'], squash.inputs[0])
                l(squash.outputs['Result'], bp.inputs['Strength'])
        surface = drift.outputs[0]
    l(surface, c)
    bs.inputs['Specular IOR Level'].default_value = .24
    mat.diffuse_color = (*[min(.87, x*y) for x, y in zip(rgb, (.39, .32, .255))], 1)
    arrange(nt)
    return mat


def surfaces():
    before = set(bpy.data.images)
    skin = patina()
    pale = skin.copy()
    pale.name = 'RUINS_Rind'
    gravel = assets.pbr('RUINS_Core', 'rocky_trail', scale_m=2., variation=.26,
                        rough_add=.135, ao=.55, relief_mm=144, bump_strength=.81)
    for img in set(bpy.data.images)-before:
        path = Path(img.filepath)
        img.name = 'RUINS_'+path.parent.name+'_'+path.name
    return (tint(skin, (.746, .69, .637), True), tint(pale, (.652, .58, .527), True, True),
            tint(gravel, (.667, .678, .773)))


class Mesh:
    def __init__(self):
        self.v = []
        self.f = []
        self.m = []
    def verts(self, coords):
        n = len(self.v)
        self.v.extend(coords)
        return list(range(n, len(self.v)))
    def face(self, idx, mi=0):
        self.f.append(tuple(idx))
        self.m.append(mi)
    def connect(self, a, b, mi=0, loop=True):
        for k in range(0 if loop else 1, len(a)):
            self.face((a[k-1], a[k], b[k], b[k-1]), mi)
    def emit(self, title, collection, materials, origin=(0, 0, 0)):
        name = PREFIX+title
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for mat in materials:
            me.materials.append(mat)
        if hasattr(self, 'patina'):
            a = me.attributes.new('RUINS_patina', 'FLOAT', 'POINT')
            a.data.foreach_set('value', self.patina+[0.]*(len(self.v)-len(self.patina)))
        if hasattr(self, 'silt'):
            a = me.attributes.new('RUINS_silt', 'FLOAT', 'POINT')
            a.data.foreach_set('value', self.silt+[0.]*(len(self.v)-len(self.silt)))
        if self.f:
            me.polygons.foreach_set('material_index', self.m)
            if hasattr(self, 'smooth_bulk'):
                me.polygons.foreach_set('use_smooth', [j == 2 for j in self.m])
        if hasattr(self, 'weather'):
            a = me.attributes.new('RUINS_wear', 'FLOAT', 'POINT')
            a.data.foreach_set('value', self.weather)
            # A cut shared by two planes can land on opposite sides of
            # the vertex hash tolerance. Weld only the unit stone library.
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1.e-5)
            bm.to_mesh(me)
            bm.free()
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        ob.location = origin
        return ob


def _crop(hull, n, d):
    """Keep the halfspace n.p <= d. Save the resulting facet as a new face."""
    output = []
    cut = {}
    for f in hull:
        clip = []
        p = f[-1]
        prev = p.dot(n)-d
        for q in f:
            now = q.dot(n)-d
            if (now > 0) != (prev > 0):
                v = p.lerp(q, prev/(prev-now))
                clip.append(v)
                cut[tuple(round(c, 5) for c in v)] = v
            if now <= 0:
                clip.append(q)
            p, prev = q, now
        if len(clip) > 2:
            output.append(clip)
    if len(cut) >= 3:
        ring = list(cut.values())
        m = sum(ring, Vector())/len(ring)
        u = n.orthogonal().normalized()
        v = n.cross(u).normalized()
        ring.sort(key=lambda p:atan2((p-m).dot(v), (p-m).dot(u)))
        output.append(ring)
    return output


def fragment(kind, rng):
    """Split a rough cuboid along tilted beds, then knock chips off its edges.

    This gives separate large planar breaks, the partial survival of sharp
    edges, and smaller cups. Real units are applied by the point cloud.
    """
    v = Mesh()
    U = rng.uniform
    skew, cut, damage = ((.016, .042, .093), (.048, .074, .183),
                     (.19, .14, .26), (.29, .22, .37), (.047, .071, .198))[kind]
    cut *= U(.47, 1.52)
    damage *= U(.55, 1.61)
    h = []
    for axis in range(3):
        for side in (-1, 1):
            ring = []
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = Vector()
                p[axis] = .7*side
                p[(axis+1)%3] = .7*i
                p[(axis+2)%3] = .7*j*side
                ring.append(p)
            h.append(ring)
    # The six cuts of the mason's chisel.
    for axis in range(3):
        for side in (-1, 1):
            p = Vector([U(-skew, skew) for i in range(3)])
            p[axis] = side
            h = _crop(h, p, .5)
    # Loss of mortar and undercutting at the exposed arrises.
    for axis in range(3):
        for i, j in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            p = Vector([U(-.16, .16) for k in range(3)])
            p[(axis+1)%3] = i*U(.55, 1.25)
            p[(axis+2)%3] = j*U(.62, 1.3)
            w = max(v.dot(p) for face in h for v in face)
            h = _crop(h, p, w-cut*U(.32, 1.65))
    for i in range(rng.randint(3, 8)):
        n = Vector([rng.choice((-1, 1))*U(.52, 1.42) for k in range(3)])
        w = max(v.dot(n) for face in h for v in face)
        h = _crop(h, n, w-damage*U(.28, 1.1))
    # Some stones have parted along a vein. The two halves still register,
    # but the crack opens at the top. Flake the newly revealed edges.
    if kind in (ASHLAR, MASONRY) and rng.random() < .176:
        p = Vector((1, U(-.38, .4), U(-.37, .41)))
        d = U(-.23, .26)
        a = _crop(h, p, d-.012)
        b = _crop(h, -p, -d-.012)
        for side, frag in ((1, a), (-1, b)):
            for axis in (Vector((0, -1, 0)), Vector((0, 0, 1))):
                n = p*side+axis
                w = max(v.dot(n) for face in frag for v in face)
                frag[:] = _crop(frag, n, w-U(.024, .092))
        h = a+b
    if kind == PLATE:
        # A bedding seam that opens at exposed edges. A thinner splintered
        # layer remains bonded over the central part of the lower block.
        p = Vector((U(-.18, .18), U(-.186, .077), 1.))
        d = U(-.056, .243)
        bottom, top = _crop(h, p, d+.017), _crop(h, -p, -d+.014)
        alpha = U(-1.74, 1.9)
        cleavage = Vector((sin(alpha), -cos(alpha), U(-.41, .35)))
        extent = max(v.dot(cleavage) for face in top for v in face)
        top = _crop(top, cleavage, extent-U(.12, .35))
        for f, sgn in ((bottom, 1.), (top, -1.)):
            for x, y in ((0., -1.), (1., 0.), (0., 1.), (-1., 0.)):
                q = Vector((x, y, 0.))+p*sgn*U(.62, 1.34)
                end = max(v.dot(q) for face in f for v in face)
                f[:] = _crop(f, q, end-U(.064, .146))
        h = bottom+top
    # Refit to unit size after the chipping, preserving bevel proportions.
    hi = Vector([max(p[i] for f in h for p in f) for i in range(3)])
    lo = Vector([min(p[i] for f in h for p in f) for i in range(3)])
    table = {}
    for f in h:
        idx = []
        for p in f:
            k = tuple(round(x, 5) for x in p)
            if k not in table:
                table[k] = len(v.v)
                v.v.append(tuple(((p[i]-lo[i])/(hi[i]-lo[i])-.5) for i in range(3)))
            if table[k] not in idx:
                idx.append(table[k])
        if len(idx) < 3:
            continue
        # Patches and small scoops in the otherwise flat bed or outer face.
        normal = (f[1]-f[0]).cross(f[-1]-f[0]).normalized()
        if (kind in (ASHLAR, MASONRY, PLATE) and len(idx) >= 4 and
                (normal.z > .92 or normal.y < -.9) and rng.random() < .68):
            ring = [Vector(v.v[j]) for j in idx]
            centre = sum(ring, Vector())/len(ring)
            # A small cup near a weaker corner. Keep some of the shallow,
            # shell-like flakes almost flush with the parent bed.
            centre = centre.lerp(rng.choice(ring), U(.16, .79))
            amp = U(.13, .56)
            collar = v.verts([centre.lerp(a, amp*U(.55, 1.32)) for a in ring])
            v.connect(idx, collar)
            recess = v.verts([centre.lerp(Vector(v.v[j]), U(.42, .92))-normal*U(.007, .063) for j in collar])
            v.connect(collar, recess)
            v.face(recess)
        else:
            v.face(idx)
    v.weather = []
    for x, y, z in v.v:
        # Weathering is strongest on upper arrises, with remnants of crust
        # along the lower bed. Colour follows the individual stone as it falls.
        outward = max(abs(x), abs(y))
        v.weather.append(min(.23, max(-.24, .29*z+.48*(outward-.34)+U(-.074, .059))))
    return v


def weather_edges(m, kind, number):
    """Fret exposed lips at two scales, keeping all the faces seamed.

    Split the shared edges first. A continuous field eats into both sides
    of each split, strongest in weak bands and close to the arrises. The
    same treatment on newly fallen flakes leaves their sharp breaks.
    """
    from mathutils.noise import noise
    if kind == SPALL:
        return
    rng = Random(SEED+1291*kind+number)
    u = rng.uniform
    phase = Vector((u(-16,16), u(-16,16), u(-16,16)))
    worn = u(.42, 1.27)
    if kind == ASHLAR:
        worn *= .73
    elif kind == FIELD:
        worn *= 1.22
    pts = [Vector(p) for p in m.v]
    cuts = {}
    for ring in m.f:
        for a, b in zip(ring, ring[1:]+ring[:1]):
            if a >= b or (a,b) in cuts:
                continue
            p, q = pts[a], pts[b]
            length = (p-q).length
            mid = p.lerp(q,.5)
            if length < .27 or (mid.z < -.24 and mid.y > -.33):
                continue
            if sorted(map(abs,mid))[1] < .306:
                continue
            n = 1 + int(length > .52) + int(length > .71 and worn > .71)
            cuts[a,b] = tuple(range(len(pts), len(pts)+n))
            for j in range(n):
                k = (j+u(.73,1.27))/(n+1)
                pts.append(p.lerp(q,k))
                m.weather.append(m.weather[a]*(1.-k)+m.weather[b]*k)
    faces = []
    for ring in m.f:
        new = []
        for a,b in zip(ring,ring[1:]+ring[:1]):
            new.append(a)
            if a < b:
                new.extend(cuts.get((a,b), ()))
            else:
                new.extend(reversed(cuts.get((b,a), ())))
        faces.append(tuple(new))
    m.f = faces
    # nummulitic limestone has a crumbling skin on a harder core
    for i,p in enumerate(pts):
        edge = base.ease((sorted(map(abs,p))[1]-.213)/.245)
        spot = p*3.64+phase
        cavity = noise(spot)+.53*noise(spot*2.47)
        spall = worn*(.21+.79*edge)*base.ease((cavity+.22)*1.82)
        if spall > 0.:
            # Short, differently weathered beds on the same exposed face.
            loss = Vector([.108*p.x, .107*p.y, .187*p.z])
            p -= loss*spall
            m.weather[i] += .146*spall
    m.v = pts


def bed_flake(rng):
    """Thin scales struck off a face. One long split, a jagged weathered rim."""
    m = Mesh()
    u = rng.uniform
    sides = rng.randrange(6,12)
    outline = []
    # Leave one sector open so the closing edge is a clean shear.
    arc = u(3.99,5.39)
    for k in range(sides):
        alpha = (k+u(-.17,.18))*arc/(sides-1)
        rad = u(.34,.57)
        outline.append((rad*cos(alpha),rad*sin(alpha),u(-.115,.128)))
    points = []
    m.weather = []
    for j, (r,z,shade) in enumerate(((.69,-.48,-.21),(1.,.07,.073),(.8,.45,.17))):
        ring = []
        for x,y,a in outline:
            edge = r*u(.86,1.1)
            ring.append((x*edge, y*edge, z+a+u(-.085,.084)))
            m.weather.append(shade+u(-.11,.09))
        points.append(m.verts(ring))
        if j:
            m.connect(points[j-1],points[j])
    m.face(points[0][::-1])
    m.face(points[-1])
    return m


def stone_kit(mats, root):
    """Collection Info reads children in name order. Keep leading zeroes."""
    lib = bpy.data.collections.new('RUINS_Courses')
    root.children.link(lib)
    lib.hide_render = True
    lib.hide_viewport = True
    rng = Random(SEED)
    for kind, n in enumerate(VARIANTS):
        for i in range(n):
            if kind == FLAKE:
                m = bed_flake(rng)
            else:
                m = fragment(kind, rng)
                weather_edges(m, kind, i)
            m.emit('Face_%d_%03d'%(kind, i), lib, [mats[int(kind == ASHLAR)]], base.STEP[:3])
    ng = bpy.data.node_groups.new('RUINS_Lay masonry', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, l = ng.nodes.new, ng.links.new
    gi, go = n('NodeGroupInput'), n('NodeGroupOutput')
    gi.location = (-530, 250)
    go.location = (260, 260)
    inst, info = n('GeometryNodeInstanceOnPoints'), n('GeometryNodeCollectionInfo')
    inst.location = (0, 250)
    info.location = (-305, 67)
    info.inputs['Collection'].default_value = lib
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True
    l(gi.outputs[0], inst.inputs['Points'])
    l(info.outputs[0], inst.inputs['Instance'])
    sockets = (('index', 'Instance Index', 'INT'),
               ('attitude', 'Rotation', 'FLOAT_VECTOR'),
               ('size', 'Scale', 'FLOAT_VECTOR'))
    for i, (name, socket, dtype) in enumerate(sockets):
        attr = n('GeometryNodeInputNamedAttribute')
        attr.location = (-579, -223*i)
        attr.data_type = dtype
        attr.inputs['Name'].default_value = PREFIX+name
        l(attr.outputs['Attribute'], inst.inputs[socket])
    l(inst.outputs[0], go.inputs[0])
    for node in ng.nodes:
        node.select = False
    return ng, [([v.co.copy() for v in o.data.vertices], triangles(o.data))
               for o in sorted(lib.objects, key=lambda o:o.name)]


def triangles(mesh):
    """Use the same diagonals the renderer uses on a folded bed of rubble."""
    mesh.calc_loop_triangles()
    return [t.vertices[:] for t in mesh.loop_triangles]


class Works:
    def __init__(self):
        self.collection = bpy.data.collections.new('RUINS')
        bpy.context.scene.collection.children.link(self.collection)
        self.materials = surfaces()
        self.group, self.shapes = stone_kit(self.materials, self.collection)


def settle(s):
    """Lower unseated blocks vertically, in order, at build time only.

    The chipped shapes differ from their laying rectangles. A joint can be
    lost at both edges and a piece can be left behind when a lower block is
    stripped. Check complete hulls against the core and lower neighbours.
    Ray support under the lowest vertices sets the fall in an unfilled joint.
    """
    from mathutils import Matrix
    from collections import defaultdict
    grid = defaultdict(list)
    under = BVHTree.FromPolygons(s.v, s.triangles, all_triangles=True)
    shapes = s.work.shapes
    n = len(s.xyz)
    for i in sorted(range(n), key=lambda j:s.xyz[j][2]):
        x, y, z = s.xyz[i]
        # Loose stones pressed into the actual fill need no course test.
        w, d, h = s.size[3*i:3*i+3]
        p = under.ray_cast((x, y, 20.), (0., 0., -1.))[0]
        ground = s.z(x, y)
        floor = max(p.z, ground) if p is not None else ground
        if z+.96*max(w, d, h) < floor:
            continue
        if max(w, d) < .43 and z <= floor and z+max(w, d, h) < s.h:
            continue
        v, f = shapes[s.index[i]]
        m = Matrix.Translation((x, y, z)) @ Euler(s.rot[3*i:3*i+3]).to_matrix().to_4x4() @ Matrix.Diagonal((w, d, h, 1))
        pts = [m @ q for q in v]
        high = max(q.z for q in pts)
        if high > s.h:
            dz = high-s.h
            for q in pts:
                q.z -= dz
            z -= dz
            high -= dz
            s.xyz[i] = (x, y, z)
        low = min(q.z for q in pts)
        left, right = min(q.x for q in pts), max(q.x for q in pts)
        bottom, top = min(q.y for q in pts), max(q.y for q in pts)
        cells = [(u, v) for u in range(int(left+64), int(right+64)+1)
                     for v in range(int(bottom+64), int(top+64)+1)]
        def make():
            return BVHTree.FromPolygons(pts, f, all_triangles=True)
        tree = make()
        if low > ground and z > floor and not tree.overlap(under):
            near = {}
            supported = False
            for cell in cells:
                for k, l, r, b, t, mx, q in grid[cell]:
                    if (k in near or l > right or r < left or b > top or t < bottom or
                        s.xyz[k][2] > z-.07*h):continue
                    if mx > low and tree.overlap(q):
                        supported = True
                        break
                    near[k] = q
                if supported:
                    break
            if not supported:
                # A few mm of purchase. Avoid catching on the top of a
                # neighbouring block where the two cases narrowly miss.
                drop = low-ground
                for q in pts:
                    if q.z > z:
                        continue
                    for candidate in (under, *near.values()):
                        a = candidate.ray_cast(q, (0., 0., -1.), drop+.04)[0]
                        if a is not None:
                            drop = min(drop, max(0, q.z-a.z))
                dz = drop+.022
                for q in pts:
                    q.z -= dz
                high -= dz
                z -= dz
                s.xyz[i] = (x, y, z)
                tree = make()
        entry = (i, left, right, bottom, top, high, tree)
        for cell in cells:
            grid[cell].append(entry)


class Site(Mesh):
    """One local seat. Store compacted rubble as a mesh and the stones as
    point attributes. The random streams for the core, loose stone and
    bedding splits are independent."""
    def __init__(self, work, name, seat, seed):
        super().__init__()
        self.name = name
        self.origin = seat[:3]
        self.w, self.d, self.h = seat[3:]
        self.work = work
        self.rng = Random(seed)
        self.core_rng = Random(seed+CORE_SEED_OFFSET)
        self.bedding_rng = Random(seed+BEDDING_SEED_OFFSET)
        self.U = self.rng.uniform
        self.xyz, self.rot, self.size, self.index = [], [], [], []
        self.stain, self.lime = [], []

    def z(self, x, y):
        a, b, h = self.origin
        # Foundation pads have a level shoulder. Beyond it the surveyed
        # slope carries an eroded surface. Sink the toes into the bank,
        # especially where the upper enclosure drops away to the twins.
        outside = max(abs(x)-.5*self.w, abs(y)-.5*self.d)
        z = base.desert_z(x+a, y+b)-h
        if outside <= .74:
            return z
        bury = .438*base.ease((outside-.74)/3.14)
        if self.name == 'Court_01':
            west = 2.46*base.ease((-x-11.78)/4.22)
            south = 1.84*base.ease((-y-8.86)/3.34)
            bury = max(bury, west, south)+.157*base.ease((-y-8.74)/.43)
        elif self.name == 'Court_02':
            bury = max(bury, 1.12*base.ease((-x-7.82)/3.85),
                       1.95*base.ease((y-6.86)/3.78),
                       .68*base.ease((-y-6.68)/3.27))
        elif self.name == 'Court_03':
            bury *= 1.48
        elif self.name == 'Step':
            bury += .446*base.ease((x-16.52)/3.13)
        elif self.name == 'Shrine':
            bury += .131*base.ease((-y-20.39)/.57)
        elif self.name == 'Mastaba_04' and x > 6.74 and abs(y) < 20.3:
            # The approach to the east chapel is much shallower than
            # the slope by the courts. Sand starts below its level sill.
            fall = .366*base.ease((x-6.87)/4.95)
            cut = base.ease((-y-1.6)*.21)*base.ease((y+22.73)*.18)
            bury = .009+fall*(.13+.87*cut)
        return z-bury

    def stone(self, x, y, z, w, d, h, yaw=0, kind=MASONRY, rx=0, ry=0, stain=0):
        self.stain.append(stain)
        self.lime.append(0.)
        self.xyz.append((x, y, z))
        self.size.extend((w, d, h))
        self.rot.extend((rx, ry, yaw))
        index = sum(VARIANTS[:kind])+self.rng.randrange(VARIANTS[kind])
        if kind == MASONRY and w > .53 and h > .289 and self.bedding_rng.random() < PLATE_FRACTION:
            index = sum(VARIANTS[:PLATE])+self.bedding_rng.randrange(VARIANTS[PLATE])
        self.index.append(index)

    def chip(self, x, y, z, w, fall=0., kind=None, stain=0.):
        U = self.U
        d, h = U(.53, .91)*w, U(.25, .76)*w
        if kind is None:
            kind = SPALL if w < .24 else FIELD
        self.stone(x, y, z+h*U(-.12, .25), w, d, h, U(-pi, pi), kind, U(-.42, .42), U(-.38, .38)+fall, stain)

    def trim(self):
        """Omit unused vertices of the below-grade grid outside the rubble."""
        keys = sorted({v for face in self.f for v in face})
        remap = {i:k for k, i in enumerate(keys)}
        self.f = [tuple(remap[i] for i in face) for face in self.f]
        for key in ('v', 'silt', 'patina'):
            data = getattr(self, key)
            setattr(self, key, [data[i] for i in keys])

    def separate_patterns(self):
        """Avoid the same chipped profile twice along neighbouring beds.

        Only reselect within the same bank. Keep sizes, locations and the
        placement seed unchanged. Seat the new hulls in the normal pass.
        """
        from mathutils.kdtree import KDTree
        broad = [i for i in range(len(self.index)) if self.size[3*i] > .51]
        kd = KDTree(len(broad))
        for i in broad:
            kd.insert(self.xyz[i], i)
        kd.balance()
        for i in broad:
            x = self.index[i]
            nearby = {self.index[j] for _, j, _ in kd.find_range(self.xyz[i], 1.49)
                      if j < i and abs(self.rot[3*j+2]-self.rot[3*i+2]) < .46}
            if x in nearby:
                start = 0
                for count in VARIANTS:
                    if x < start+count:
                        break
                    start += count
                for k in range(count):
                    other = start+(x-start+k+11*i+1)%count
                    if other not in nearby:
                        self.index[i] = other
                        break

    def top_surface(self, keep):
        """The built stone and core together, for dressing after settling."""
        from mathutils import Matrix
        points, faces = list(self.v), list(self.triangles)
        for i,(x,y,z) in enumerate(self.xyz):
            w,d,h = self.size[3*i:3*i+3]
            if not keep(x,y,z,w,d,h):
                continue
            vertices, ids = self.work.shapes[self.index[i]]
            rot = Euler(self.rot[3*i:3*i+3]).to_matrix()
            mat = rot @ Matrix.Diagonal((w,d,h))
            start = len(points)
            pts = Vector((x,y,z))
            points.extend(mat@p+pts for p in vertices)
            faces.extend(tuple(start+j for j in ring) for ring in ids)
        return BVHTree.FromPolygons(points, faces, all_triangles=True)

    def finish(self, dress=None):
        self.trim()
        core = self.emit(self.name+'_Fill', self.work.collection, self.work.materials, self.origin)
        self.triangles = triangles(core.data)
        self.separate_patterns()
        settle(self)
        if dress:
            dress(self)
        if self.xyz:
            p = Mesh()
            p.verts(self.xyz)
            ob = p.emit(self.name+'_Stones', self.work.collection, [], self.origin)
            attributes = [('size', 'FLOAT_VECTOR', self.size),
                          ('attitude', 'FLOAT_VECTOR', self.rot),
                          ('index', 'INT', self.index),
                          ('stain', 'FLOAT', self.stain),
                          ('lime', 'FLOAT', self.lime)]
            for name, kind, values in attributes:
                a = ob.data.attributes.new(PREFIX+name, kind, 'POINT')
                a.data.foreach_set('value' if kind != 'FLOAT_VECTOR' else 'vector', values)
            ob.modifiers.new('RUINS_Masonry', 'NODES').node_group = self.work.group


class Deposit:
    """A compacted breccia fill or a drift of fines.

    Break the edge into the actual ground. When placing a loose fragment,
    sample this *mesh*, not its generating function, especially at a lip.
    """
    def __init__(self, s, bb, spacing, fn):
        x0, y0, x1, y1 = bb
        nx, ny = ceil((x1-x0)/spacing), ceil((y1-y0)/spacing)
        U = s.core_rng.uniform
        vs, ts, marks, visible, silt = [], [], [], [], []
        s.smooth_bulk = True
        for j in range(ny+1):
            for i in range(nx+1):
                x = x0+(x1-x0)*i/nx
                y = y0+(y1-y0)*j/ny
                if 0 < i < nx:
                    x += U(-.23, .23)*spacing
                if 0 < j < ny:
                    y += U(-.23, .23)*spacing
                z, tone = fn(x, y)
                floor = s.z(x, y)
                if i in (0, nx) or j in (0, ny):
                    z = min(z, floor-.31)
                visible.append(z > floor-.012)
                # Sink the fringe into the coarse underlay.
                thickness = .41+.148*tone
                silt.append(base.ease(1.-max(0., z-floor)/thickness))
                z -= .31*base.ease((floor-z-.075)/.23)
                vs.append((x, y, z))
                marks.append(tone)
        n = len(s.v)
        s.v.extend(vs)
        if not hasattr(s, 'patina'):
            s.patina = []
        s.patina.extend([0.]*(n-len(s.patina)))
        s.patina.extend(marks)
        if not hasattr(s, 'silt'):
            s.silt = []
        s.silt.extend([0.]*(n-len(s.silt)))
        s.silt.extend(silt)
        for j in range(ny):
            for i in range(nx):
                a = (nx+1)*j+i
                t = (a, a+1, a+nx+2, a+nx+1)
                if any(visible[k] for k in t):
                    s.face([n+k for k in t], 2)
                    ts.append(t)
        self.surface = BVHTree.FromPolygons(vs, ts)
        self.s = s

    def hit(self, x, y, floor=None):
        p, n, _, _ = self.surface.ray_cast((x, y, 24.), (0., 0., -1.))
        if floor is None:
            floor = self.s.z(x, y)
        if p is not None and p[2] >= floor:
            return p[2], n
        return floor, Vector((0, 0, 1))

    def shed(self, x, y, w, stain=0., kind=None, bank=1.):
        """Tumbled limestone. Rest long flakes across the local incline."""
        s = self.s
        U = s.U
        floor = s.z(x, y)
        z, n = self.hit(x, y, floor)
        if z <= floor+.016:
            # Fragments beyond the rubble apron still see the grade of
            # the surveyed desert, especially on the drop below the court.
            k = .31*w+.042
            n = Vector((s.z(x-k, y)-s.z(x+k, y), s.z(x, y-k)-s.z(x, y+k), 2*k)).normalized()
        d = w*U(.42, .98)
        h = d*U(.34, .94)
        if kind is None:
            kind = FIELD if w > .245 else SPALL
        yaw = U(-pi, pi)
        c, a = cos(yaw), sin(yaw)
        slope = .75*bank
        ry = slope*atan2(c*n.x+a*n.y, n.z)+U(-.32, .29)
        rx = slope*atan2(a*n.x-c*n.y, n.z)+U(-.3, .35)
        # Cut into the rough lip at a steep bank. The abraded pieces
        # are lodged in the slope, exposing only the more durable ridges.
        if n.z < .84 and z < floor+.09:
            z -= w*(.84-n.z)*.24
        s.stone(x, y, z+U(-.08, .25)*h, w, d, h, yaw, kind, rx, ry, stain)
