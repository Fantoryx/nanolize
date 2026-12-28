"""The fixed pieces of the roof, in metres. Only three frayed ends move.

All geometry is in world coordinates. Z is the walking surface. The clay ring
is concentric with B.TREE, with fill and flowers left to LIFE and TREE.

Editing
  * Grid addresses and wall stations below fix the repairs in the same place
    through the year. The many tile and coping pieces share one mesh per trade.
  * paving_marks(), rain_tracks() and float_marks() pack three linear masks
    into the scene. Channels are documented beside those functions.
  * The ROOF_firing point colour records the local fired or unpainted tone.
    ROOF_age has three fields, named at the start of each material function.
  * Tile lot, mold shape and scan registration use separate random streams.
    For the ring, edit PROFILE from foot to rim to inside surface.
"""
import math
import random
from math import sin, cos, pi, sqrt, hypot, exp, ceil
from pathlib import Path

import bpy
import numpy as np
import base as B
import assets
import supplied


# Stable streams. Per-piece keys are integers independent of build order.
SEED = 421905
COPING_SEED = SEED + 1
RING_SEED = SEED + 2
IRON_SEED = SEED + 4
GRIT_SEED = SEED + 5
SPLIT_SEED = SEED + 6
CRAZE_SEED = SEED + 7
LIME_SEED = SEED + 8
BLOCK_SEED = SEED + 52
PATINA_SEED = SEED + 210
CAP_JOINT_SEED = SEED + 470
STONE_SEED = SEED + 500
POINTING_SEED = SEED + 580
DRIP_SEED = SEED + 803
RIVULET_SEED = SEED + 825
BRUSH_SEED = SEED + 1039
TILE_SEED = SEED + 5214
LOT_STRIDE, SCAN_STRIDE, BLOCK_STRIDE = 851, 310, 45

PFX = 'ROOF_'
X0, X1, Y0, Y1 = B.ROOF
Z = B.FLOOR
PITCH, GAP = B.TILE, B.GROUT
NC, NR = ceil((X1-X0)/PITCH), ceil((Y1-Y0)/PITCH)
H, T = B.WALL_H, B.WALL_T
CAP, CL, LIP = B.CAP_H, B.CAP_L, B.CAP_LIP
R, TW, RH = B.RING_R, B.RING_T, B.RING_H

# Paving. Grid coordinates are zero based from the south west. Spall values
# count corners counterclockwise from the lower left of each full tile.
# Leave clearance below the dipped centre. At the action marks keep the
# entire relief under 2 mm from joint bed to highest tile corner.
MORTAR_TOP = -.00136
PATCH_A = {(27, 12), (27, 13), (28, 12), (28, 13), (29, 12), (29, 13), (29, 14), (28, 14)}
PATCH_B = {(12, 14), (13, 14), (13, 15), (14, 14), (14, 15)}
FISSURES = ((25, 15), (20, 14), (14, 12), (27, 10), (24, 14), (19, 9), (27, 16), (7, 12))
SPALLS = {(24, 15): 2, (22, 14): 3, (23, 15): 0, (28, 15): 3, (11, 12): 1, (13, 13): 1}
GRATES = ((27, 0), (35, 15))
DRAIN_D = .119
DRAIN_BARS = 20
SCREWS_PER_GRATE = 2
AGGREGATE = 32
GRIT_JOINTS = ((20, 14), (12, 13), (23, 15), (25, 15), (24, 16), (27, 1), (35, 15), (11, 12))
POT_MARKS = ((5.42, -.78, .137), (5.66, -1.18, .172), (-.24, -4.68, .155))
WALK_RANGES = ((X0+.8, -.85), (.37, X1-.4))
DUST_PPM = 160
NORTH_ROWS = 9

# The walls are walked counterclockwise. Their frames are corner, tangent,
# length. RUNS uses joint numbers, FIXINGS and CRAZE use metres along and up.
WALLS = {
    'S': ((X0, Y0), (1, 0), X1-X0), 'E': ((X1, Y0), (0, 1), Y1-Y0),
    'N': ((X1, Y1), (-1, 0), X1-X0), 'W': ((X0, Y1), (0, -1), Y1-Y0),
}
RUNS = {
    'S': (1, 3, 4, 6, 8, 9, 10, 11, 14, 16), 'E': (1, 2, 4, 6, 7, 9, 12),
    'N': (4, 14), 'W': (3, 7, 10, 12),
}
FIXINGS = (
    ('S', 3.13, .379), ('S', 3.29, .373), ('S', 9.68, .43), ('E', 1.13, .39),
    ('E', 5.77, .73), ('E', 5.89, .73), ('W', 9.55, .85),
)
BROKEN_CAPS = (('S', 3), ('S', 8), ('S', 10), ('E', 5), ('W', 10))
CRAZE = (('S', 9.25, .64), ('E', 7.03, .46), ('W', 5.23, .53))
TOOLED_JOINTS = range(6, 13)
# Incomplete limewash from maintenance along the return and by the drain.
FRESHENED = (('E', .879, 1.43, .371, .75), ('E', 6.22, 1.10, .29, .53))
COVE = .033
ROUND_NOSE = .014
TURN_STEPS = 4
PPM = 256
BAND = 288
MAP_W, MAP_H = PPM*16, BAND*len(WALLS)

# Ring. Block 0 starts on the east side. Angles increase toward north.
# Chip positions are fractions measured along a block, at the outer rim.
RING_N = 12
RING_START = math.radians(1)
STEP = 2*pi/RING_N
REPOINT = (3, 4)  # both sides of the replacement
ODD_BLOCK = 3
LIP_CHIPS = {2: .40, 4: .92, 7: .50}
TIDE = (0, 2, 4, 7)
DETAILED_BLOCKS = (1, 2, 3, 4, 6, 7)
MOLD_STEPS = 55, 23
# Small flats pressed to the wall-top gauge. Centres are the five contact
# marks used by LIFE for the blossom resting on the rim in A.
BEARINGS = ((.03410, .86837), (-.63440, .57532), (-.02253, .82442),
            (.76534, .32133), (.57910, .63015))


def linear(hexstr):
    def tr(v):
        v = v/255
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    return tuple(tr(int(hexstr[j:j+2], 16)) for j in (0, 2, 4))

def lerp(a, b, t):
    return tuple(x*(1-t)+y*t for x, y in zip(a, b))

def times(a, k):
    return tuple(x*k for x in a)

def clamp(x):
    return min(1, max(0, x))

def bell(x):
    return exp(-x*x)


class Batch:
    """Accumulate one mesh per trade. Cross section vertices keep the same order."""
    def __init__(self):
        self.v = []
        self.f = []
        self.mi = []
        self.smooth = []
        self.pigment = []
        self.aux = []
        self.uv = []
        self.extra = {}

    def pt(self, p, c=(1, 1, 1), data=(0, 0, 0), uv=(0, 0)):
        self.v.append(p)
        self.pigment.append((*c, 1.0))
        self.aux.append(data)
        self.uv.append(uv)
        return len(self.v)-1

    def face(self, f, m=0, smooth=False):
        self.f.append(tuple(f))
        self.mi.append(m)
        self.smooth.append(smooth)

    def sides(self, lo, hi, m=0, smooth=False):
        """CCW plan outlines stitched from bottom to top."""
        for i in range(len(lo)):
            j = (i+1)%len(lo)
            self.face([lo[i], lo[j], hi[j], hi[i]], m, smooth)

    def sweep(self, rows, m=0, smooth=False, ends=True):
        """Sweep a clockwise section viewed looking along the run."""
        for a, b in zip(rows, rows[1:]):
            for i in range(len(a)):
                j = (i+1)%len(a)
                self.face([a[i], b[i], b[j], a[j]], m, smooth)
        if ends:
            self.face(rows[0], m)
            self.face(reversed(rows[-1]), m)

    def box(self, bounds, c=(1, 1, 1), m=0, transform=None):
        x0, x1, y0, y1, z0, z1 = bounds
        a = []
        for z in (z0, z1):
            a.append([self.pt(transform(x, y, z) if transform else (x, y, z+Z), c)
                      for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
        self.face(reversed(a[0]), m)
        self.face(a[1], m)
        self.sides(*a, m)

    def emit(self, name, mats, uv=False, bevel=0.):
        name = PFX+name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for mat in mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', np.asarray(self.mi, dtype='i'))
        mesh.polygons.foreach_set('use_smooth', np.asarray(self.smooth, dtype='?'))
        for key, typ, field, arr in [('firing', 'FLOAT_COLOR', 'color', self.pigment), ('age', 'FLOAT_VECTOR', 'vector', self.aux)]:
            attr = mesh.attributes.new(PFX+key, typ, 'POINT')
            attr.data.foreach_set(field, np.asarray(arr, dtype='f').ravel())
        for key, arr in self.extra.items():
            attr = mesh.attributes.new(PFX+key, 'FLOAT', 'POINT')
            attr.data.foreach_set('value', np.asarray(arr, dtype='f'))
        if uv:
            ind = np.empty(len(mesh.loops), dtype='i')
            mesh.loops.foreach_get('vertex_index', ind)
            uv_layer = mesh.uv_layers.new(name=PFX+'scan')
            uv_layer.data.foreach_set('uv', np.asarray(self.uv, dtype='f')[ind].ravel())
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        bpy.data.collections['ROOF'].objects.link(ob)
        if bevel:
            mod = ob.modifiers.new(PFX+'soft edge', 'BEVEL')
            mod.width = bevel
            mod.segments = 2
            mod.harden_normals = True
        return ob


class Surface:
    """Small socket helpers for the roof shaders. Positions are in metres."""
    def __init__(self, name):
        self.mat = bpy.data.materials.new(PFX+name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.bs = next(n for n in self.nt.nodes if n.type == 'BSDF_PRINCIPLED')
        coords = self.node('TexCoord')
        self.pos = coords.outputs['Object']
        self.uv = coords.outputs['UV']
        self.clay = self.attr('firing').outputs[0]
        self.age = self.split(self.attr('age').outputs[1])

    def attr(self, name):
        n = self.node('Attribute')
        n.attribute_name = PFX+name
        return n

    def node(self, kind, *args, **kw):
        n = self.nt.nodes.new('ShaderNode'+kind)
        for k, v in kw.items(): setattr(n, k, v)
        for i, a in enumerate(args): self.set(n.inputs[i], a)
        return n

    def set(self, dst, val):
        if val is None: return
        if isinstance(val, bpy.types.NodeSocket):
            self.nt.links.new(val, dst)
        elif isinstance(val, (tuple, list)) and len(val) == 3 and dst.type == 'RGBA':
            dst.default_value = (*val, 1.)
        elif dst.type == 'RGBA' and isinstance(val, (float, int)):
            dst.default_value = (val, val, val, 1.)
        else: dst.default_value = val

    def split(self, v): return tuple(self.node('SeparateXYZ', v).outputs)
    def math(self, op, *args): return self.node('Math', *args, operation=op).outputs[0]
    def add(self, a, b): return self.math('ADD', a, b)
    def mul(self, a, b): return self.math('MULTIPLY', a, b)
    def sub(self, a, b): return self.math('SUBTRACT', a, b)
    def mad(self, a, b, c): return self.math('MULTIPLY_ADD', a, b, c)
    def ramp(self, f, l, h, a=0., b=1.): return self.node('MapRange', f, l, h, a, b, clamp=True).outputs[0]
    def mix(self, f, a, b, kind='MIX'):
        return self.node('MixRGB', f, a, b, blend_type=kind).outputs[0]
    def scale(self, col, k): return self.mix(1., col, k, 'MULTIPLY')
    def vec(self, op, a, b): return self.node('VectorMath', a, b, operation=op).outputs[0]

    def noise(self, scale, detail=3, p=None, rough=.6):
        n = self.node('TexNoise')
        for k, v in [('Vector', self.pos if p is None else p), ('Scale', scale), ('Detail', detail), ('Roughness', rough)]:
            self.set(n.inputs[k], v)
        return n.outputs['Fac']

    def bump(self, height, distance, strength=.55, norm=None):
        n = self.node('Bump', invert=distance < 0.)
        distance = abs(distance)
        for k, v in [('Height', height), ('Distance', distance), ('Strength', strength), ('Normal', norm)]:
            self.set(n.inputs[k], v)
        return n.outputs[0]

    def image(self, asset, key, coords=None, clip=False):
        path = assets.path(asset, key)
        if path not in self._pics:
            # Own our datablocks even when another package uses the same scan.
            img = bpy.data.images.load(path, check_existing=False)
            img.name = PFX+asset+'_'+key
            img.colorspace_settings.name = 'sRGB' if key == 'color' else 'Non-Color'
            self._pics[path] = img
        n = self.node('TexImage', self.uv if coords is None else coords)
        n.image = self._pics[path]
        if clip: n.extension = 'CLIP'
        return n.outputs['Color']

    _pics = {}

    def finish(self, col, rough=.8, norm=None, metal=0.):
        for k, v in [('Base Color', col), ('Roughness', rough), ('Normal', norm), ('Metallic', metal)]:
            self.set(self.bs.inputs[k], v)
        # Arrange the graph in dependency order.
        out = next(n for n in self.nt.nodes if n.type == 'OUTPUT_MATERIAL')
        depth = {out: 0}
        incoming = {n: [] for n in self.nt.nodes}
        for n in incoming: n.select = False
        for link in self.nt.links:
            incoming[link.to_node].append(link.from_node)

        def visit(n):
            for prev in incoming[n]:
                if depth.get(prev, -1) <= depth[n]:
                    depth[prev] = depth[n]+1
                    visit(prev)
        visit(out)
        top = {}
        for n, d in depth.items():
            n.location = (-285*d, top.get(d, 0))
            top[d] = n.location.y-110-max(140, 24*len(n.inputs))
        for n in list(self.nt.nodes):
            if n not in depth: self.nt.nodes.remove(n)
        return self.mat


def basic(name, rough=.8, metal=0):
    s = Surface(name)
    n = s.noise(22)
    f = s.noise(480, 1)
    col = s.scale(s.clay, s.ramp(n, .28, .72, .72, 1.23))
    return s.finish(col, s.ramp(f, .24, .77, rough-.12, rough+.10), s.bump(f, .001), metal)


def grid(i, j):
    x, y = B.TILE_ORIGIN
    return x+PITCH*i, y+PITCH*j


def recession(x,y):
    # Water has weathered out softer pointing in the open apron. All vertices
    # of the bedding over and around the action marks stay at the high level.
    east = clamp((x-1.85)/.71)
    # In D two guests step back from their seats towards the north.
    # Include their later marks plus a tile's width for bed interpolation.
    west = max(clamp((-x-6.72)/.59)*clamp((y-.41)/.59),
               clamp((-x-1.75)/.74)*clamp((y-1.89)/.59))
    return max(east,west)


def deck(marks):
    a = Batch()
    a.box((X0-T, X1+T, Y0-T, Y1+T, -.32, -.026), linear('91877D'))
    a.emit('slab', [basic('aggregate')])
    a = Batch()
    # One continuous bed, dipping unevenly at the intersections. The two
    # grates interrupt its outline. Close the notches down to the slab.
    xs = sorted([grid(i,0)[0] for i in range(NC)]+[X1-DRAIN_D,X1])
    ys = sorted([grid(0,j)[1] for j in range(NR)]+[Y0+DRAIN_D,Y1])
    ids, border = {}, {}
    rng = random.Random(GRIT_SEED+38)
    def vertex(i,j):
        if (i,j) not in ids:
            x,y = xs[i],ys[j]
            drop = recession(x,y)*rng.uniform(.0003,.0037)
            ids[i,j] = a.pt((x,y,Z+MORTAR_TOP-drop),linear('8A8580'),(drop*250,0,0))
        return ids[i,j]
    for j in range(len(ys)-1):
        for i in range(len(xs)-1):
            if (i,j) in ((GRATES[0][0],0),(NC,GRATES[1][1]+1)): continue
            face = [vertex(i,j),vertex(i+1,j),vertex(i+1,j+1),vertex(i,j+1)]
            a.face(face)
            for x,y in zip(face,face[1:]+face[:1]):
                if border.pop((y,x),None) is None: border[x,y] = True
    links = dict(border.keys())
    hi = [next(iter(links))]
    for _ in range(len(links)-1): hi.append(links[hi[-1]])
    lo = [a.pt((*a.v[k][:2],Z-.026),linear('8A8580')) for k in hi]
    a.sides(lo,hi)
    a.face(reversed(lo))
    a.emit('joints', [joint_mat(marks)])


def screw(a, p, x, y, phi):
    """Recessed drive across a slotted, raised countersunk head."""
    def point(u, v, h):
        return p(x+u*cos(phi)-v*sin(phi), y+u*sin(phi)+v*cos(phi), h)
    rim = linear('968F7E')
    slot = linear('4A4032')
    # Shared diameter chords at .8 mm either side of the slot centre.
    high = .00059
    rows = []
    for r, z in ((.0061, -.003), (.007, .00025), (.0063, high)):
        alpha = math.asin(.0008/r)
        ts = [base+alpha+(pi-2*alpha)*i/8 for base in (0, pi) for i in range(9)]
        rows.append([a.pt(point(r*cos(t), r*sin(t), z), rim) for t in ts])
    for b, c in zip(rows, rows[1:]): a.sides(b, c, 0, True)
    a.face(reversed(rows[0]))
    top = rows[-1]
    a.face(top[:9])
    a.face(top[9:])
    mouth = [top[i] for i in (0, 8, 9, 17)]
    floor = [a.pt(point(u, v, .00007), slot) for u, v in
           ((.0059, .0008), (-.0059, .0008), (-.0059, -.0008), (.0059, -.0008))]
    a.sides(mouth, floor)
    a.face(floor)


def ironwork():
    s = Surface('blackened iron')
    mottled = s.noise(44, 4)
    pitted = s.noise(401, 2)
    oxide = s.ramp(s.add(mottled, s.mad(pitted, .5, -.25)), .536, .726)
    col = s.mix(oxide, s.clay, linear('85462C'))
    rough = s.add(s.ramp(pitted, .17, .78, .41, .67), s.mul(oxide, .17))
    return s.finish(col, rough, s.bump(pitted, .001), s.mad(oxide, -.48, .73))


def grates():
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    a = Batch()
    b = Batch()
    wells = Batch()
    rng = random.Random(IRON_SEED)
    for i, j in GRATES:
        x, y = grid(i, j)
        if j == 0:
            def p(u, v, h): return (x+u, Y0+v, Z+h)
        else:
            def p(u, v, h): return (X1-v, y+u, Z+h)
        wells.box((0, PITCH, 0, DRAIN_D, -.026, -.021), linear('322519'), transform=p)
        # Each cast plate has a row of rounded through-slots.
        lo, hi = .003, PITCH-.003
        slots = []
        pitch = (PITCH-.060)/DRAIN_BARS
        for k in range(DRAIN_BARS):
            mid = .03+(k+.5)*pitch
            bottom = .028+(.00027 if k%2 else -.00027)+rng.uniform(-.00016, .00016)
            top = DRAIN_D-.019+(.00027 if k%2 else -.00027)+rng.uniform(-.00016, .00016)
            slots.append((mid, bottom, top))
        # The slot mouths flare by 0.72 mm, and the outside rim is broken
        # by the same amount. Give these edges a section before tessellating.
        # Otherwise the thin triangles between neighbouring apertures reduce
        # the width of a whole-plate bevel almost to zero.
        def casting(inset):
            rect = [(lo+inset, .001+inset), (hi-inset, .001+inset),
                  (hi-inset, DRAIN_D-.001-inset), (lo+inset, DRAIN_D-.001-inset)]
            outlines = [rect]
            r = .00435+inset
            for mid, bottom, top in slots:
                joint = [(mid+r*cos(n*pi/3), v+r*sin(n*pi/3))
                       for v, first in ((bottom, 3), (top, 0)) for n in range(first, first+4)]
                outlines.append(list(reversed(joint)))
            return outlines
        def close(outlines, ids, bottom=False):
            triangles = tessellate_polygon([[Vector((u, v, 0.)) for u, v in perim] for perim in outlines])
            for f in triangles:
                a.face([ids[k] for k in (reversed(f) if bottom else f)])
        vertical, lip = casting(0), casting(.00072)
        low_ids = []
        top_ids = []
        for low, mouth in zip(vertical, lip):
            iron = times(linear('544C43'), rng.uniform(.77, 1.12))
            edge = lerp(iron, linear('998671'), rng.uniform(.18, .61))
            base = [a.pt(p(u, v, -.0158), iron) for u, v in low]
            shoulders = [a.pt(p(u, v, -.00101), edge) for u, v in low]
            high = [a.pt(p(u, v, -.00029), iron) for u, v in mouth]
            a.sides(base, shoulders, 0, len(low) > 4)
            a.sides(shoulders, high)
            low_ids.extend(base)
            top_ids.extend(high)
        close(vertical, low_ids, True)
        close(lip, top_ids)
        for k in range(SCREWS_PER_GRATE):
            screw(b, p, (.016, PITCH-.016)[k], .063, rng.random()*pi)
    wells.emit('sump', [basic('silt')])
    a.emit('scuppers', [ironwork()])
    b.emit('drain screws', [basic('oxide', .48, .77)], bevel=.00013)


def aggregate():
    """Coarse shell and pozzolana showing through the cement in the joints."""
    a = Batch()
    rng = random.Random(GRIT_SEED)
    anchors = GRIT_JOINTS
    occupied = []
    for n in range(AGGREGATE):
        i, j = anchors[n%len(anchors)]
        for trial in range(50):
            x, y = grid(i, j)
            along = rng.choice((0, 1))
            if along: x += rng.uniform(-.15, .27)
            else: y += rng.uniform(-.19, .26)
            if all(hypot(x-u, y-v) > .015 for u, v in occupied) and hypot(x, y) > R:
                break
        if n < len(SPALLS):
            # Sandy mortar and a little of the old break lie in the hollow.
            (i, j), corner = list(SPALLS.items())[n]
            sx, sy = ((1, 1), (-1, 1), (-1, -1), (1, -1))[corner]
            u, v = grid(i, j)
            x = u+PITCH*(sx < 0)+sx*.0091
            y = v+PITCH*(sy < 0)+sy*.0089
        occupied.append((x, y))
        size = rng.uniform(.0026, .0065)
        color = linear(rng.choice(('706356', 'D2C5AC', 'A8937E', '58483B', 'BDAE98')))
        pts = [(cos(k*pi/4)*size*rng.uniform(.78, 1.12),
              sin(k*pi/4)*rng.uniform(.0015, .003)) for k in range(8)]
        if n < len(SPALLS):
            pts = [(u*1.24, v*1.73) for u, v in pts]
            color = linear(('CE8C67', '9D653D', 'B17856')[n%3])
        if not along: pts = [(-v, u) for u, v in pts]
        low, high = ([[a.pt((x+u*f, y+v*f, Z+z+rng.uniform(-.00025, .00025)), color) for u, v in pts]
                   for f, z in ((1, -.0062), (.66, -.0006))])
        a.sides(low, high)
        a.face(high)
        a.face(reversed(low))
    a.emit('embedded chips', [basic('shell and pozzolana')])


def stress_rows(p0, p1, rng, width, depth):
    """A fracture in the plane, with local normal scaled by its half width."""
    def split(q, r, d):
        if not d: return [q]
        u, v = lerp(q, r, .5)
        f = rng.uniform(-.12, .12)
        m = (u-(r[1]-q[1])*f, v+(r[0]-q[0])*f)
        return split(q, m, d-1)+split(m, r, d-1)
    points = split(p0, p1, depth)+[p1]
    rows = []
    for k, (x, y) in enumerate(points):
        start, end = points[max(0, k-1)], points[min(len(points)-1, k+1)]
        dx, dy = end[0]-start[0], end[1]-start[1]
        w = width*(1-.85*(k/(len(points)-1))**2)*rng.uniform(.38, .72)/max(1e-5, hypot(dx, dy))
        rows.append((x, y, dy*w, -dx*w))
    return rows


def stress_path(a, p0, p1, transform, rng, width, depth):
    prev = None
    for x, y, dx, dy in stress_rows(p0, p1, rng, width, depth):
        cur = [a.pt(transform(x+dx*t, y+dy*t), linear('645040')) for t in (1, -1)]
        if prev:
            a.face((prev[0], cur[0], cur[1], prev[1]))
        prev = cur


def cracks():
    rng = random.Random(SPLIT_SEED)
    splits = {}
    for n, ij in enumerate(FISSURES):
        start = (.020, rng.uniform(.18, .35))
        end = (rng.uniform(.22, .397), rng.uniform(.04, .32))
        if n%2 == 0:
            start, end = (start[1], start[0]), (end[1], end[0])
        if n == 0: start, end = (.019, .391), (.335, .087)
        if n == 4: start, end = (.252, .400), (.078, .26)
        width = rng.uniform(.00112, .00225)
        main = stress_rows(start, end, rng, width, 5)
        branch = main[rng.randrange(len(main)//3, len(main)*2//3)][:2]
        x, y = lerp(branch, end, .36)
        v = rng.choice([-.51, .51])
        tip = x+(y-branch[1])*v, y-(x-branch[0])*v
        splits[ij] = (main, stress_rows(branch, tip, rng, width*.55, 3))
    return splits


def fractured_top(a, perimeter, origin, surface, pt, split, pressure):
    """Cut a shallow branching V into the clay itself.

    Triangulate just this tile, with both banks and the centreline constrained.
    The banks meet the surrounding face on shared edges. Crossing constraints
    at the fork are resolved by the triangulation, then matched in depth.
    """
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    x0, y0 = origin
    rim = [Vector((a.v[j][0]-x0, a.v[j][1]-y0)) for j in perimeter]
    plan = rim+[Vector((PITCH*.5, PITCH*.5))]
    edges = []
    centre = []
    for rows in split:
        last = None
        for i, (x, y, dx, dy) in enumerate(rows):
            x, y = (min(PITCH-.022, max(.022, q)) for q in (x, y))
            k = len(plan)
            plan.extend(Vector((x+dx*t, y+dy*t)) for t in (-1.95, 0, 1.95))
            centre.append((x, y, 1.95*hypot(dx, dy), 0 if i in (0, len(rows)-1) else 1))
            if last is not None:
                edges.extend((last+t, k+t) for t in range(3))
            last = k
    points, _, faces, source, _, _ = delaunay_2d_cdt(
        plan, edges, [list(range(len(rim)))], 1, .000025)
    # Measure distance to nearby sections in tile space. Paring back the
    # central edge stops just short of both ends of each split.
    grooves = np.asarray(centre)
    coords = np.asarray(points)
    dx = coords[:, None, 0]-grooves[None, :, 0]
    dy = coords[:, None, 1]-grooves[None, :, 1]
    distance = np.hypot(dx, dy)/grooves[None, :, 2]
    amount = np.maximum(0., 1.-distance)*grooves[None, :, 3]
    cut = amount.max(axis=1)
    depth = (amount*np.minimum(.00127, .57*grooves[None, :, 2])).max(axis=1)
    ids = []
    for k, (u, v) in enumerate(points):
        existing = next((perimeter[j] for j in source[k] if j < len(rim)), None)
        if existing is None:
            edge = -4*(1.-max(abs(2*u/PITCH-1.), abs(2*v/PITCH-1.)))
            x, y = u+x0, v+y0
            top = max(surface(x, y)-depth[k], Z+MORTAR_TOP+.00008)
            existing = pt(x, y, top, edge)
            if cut[k] > 0: pressure[existing] = cut[k]
        ids.append(existing)
    for f in faces:
        a.face(ids[j] for j in f)


def check_edges(rng):
    """Uneven shrinkage of fresh plaster creates a few neighbouring cells.
    Intersect perpendicular bisectors only where the two seeds are nearest.
    Keep the centre connected and let the outer cracks die away."""
    seeds = []
    for trial in range(180):
        x, y = rng.uniform(-.99, .99), rng.uniform(-.99, .99)
        if x*x+y*y > 1.24: continue
        if any(hypot(x-u, y-v) < .226 for u, v in seeds): continue
        seeds.append((x, y))
        if len(seeds) >= 18: break
    for i, (x, y) in enumerate(seeds[:-1]):
        for j in range(i+1, len(seeds)):
            u, v = seeds[j]
            mx, my = .5*(x+u), .5*(y+v)
            dist = hypot(u-x, v-y)
            dx, dy = (y-v)/dist, (u-x)/dist
            mid = -dx*mx-dy*my
            # Clip to a broken oval patch of failing undercoat.
            radius = rng.uniform(.76, 1.1)
            disc = mid*mid-mx*mx-my*my+radius*radius
            if disc <= 0: continue
            lo, hi = mid-sqrt(disc), mid+sqrt(disc)
            for k, (a, b) in enumerate(seeds):
                if k in (i, j): continue
                den = (a-x)*dx+(b-y)*dy
                rhs = .5*((a-mx)**2+(b-my)**2-(x-mx)**2-(y-my)**2)
                if den > 0: hi = min(hi, rhs/den)
                elif den < 0: lo = max(lo, rhs/den)
                if hi <= lo: break
            if hi-lo < .09: continue
            outer = hypot(mx+dx*(lo+hi)*.5, my+dy*(lo+hi)*.5)
            if outer > .77 and rng.random() < .52: continue
            yield [(mx+dx*t, my+dy*t) for t in (lo, hi)], outer


def lime_cracks():
    a = Batch()
    rng = random.Random(CRAZE_SEED)
    for w, u, h in CRAZE:
        p = local(w)
        rx, ry = rng.uniform(.119, .171), rng.uniform(.147, .205)
        def located(pt):
            return (u+pt[0]*rx+pt[1]*.032, h+pt[1]*ry)
        for (a0, a1), outer in check_edges(rng):
            p0, p1 = located(a0), located(a1)
            if hypot(*a0) > hypot(*a1): p0, p1 = p1, p0
            span = hypot(p1[0]-p0[0], p1[1]-p0[1])
            width = rng.uniform(.00115, .00232)*max(.42, 1.-.54*outer)
            stress_path(a, p0, p1, lambda x, z:p(x, .000071, z), rng, width,
                        3 if span > .052 else 2)
    a.emit('old lime checks', [basic('powder in hairlines')])


# Most tiles were laid together. Each batch spans several rows
# with warmer and cooler zones. Sand and rose sometimes meet
# on a single tile. Values below are neutral-daylight sRGB.
SAND = linear('A8998A')
ROSE = linear('B87C70')
PEACH = linear('D2A088')
SALMON = linear('C98A78')


def lot(i, j, rng):
    if (i, j) in PATCH_A: col = lerp(SAND, PEACH, rng.uniform(.035, .24))
    elif (i, j) in PATCH_B: col = lerp(linear('A7634F'), ROSE, rng.uniform(.02, .29))
    else:
        # Warm kiln centre and pale, dustier edges of the run.
        rr = clamp(.39+.32*sin(i*.62+j*.22)+.15*cos(j*1.13-i*.32)+rng.uniform(-.29, .29))
        col = lerp(lerp(ROSE, SALMON, clamp(2*rr)), PEACH, clamp(1.84*rr-.66))
        cool = clamp(.41*cos(i*.48-j*.52)+.28*sin(j*.81+i*.34)+rng.uniform(-.26, .38))
        col = lerp(col, SAND, cool)
    return times(col, rng.uniform(.81, 1.06))


# Old irrigation marks. First two channels hold deposited silt
# and pale evaporation crust, the last holds rubbed areas. All are anchored in
# metres, so the tile and mortar see the same mark across their shared edge.
def paving_marks():
    ppm = DUST_PPM
    width, height = round((X1-X0)*ppm), round((Y1-Y0)*ppm)
    image = np.zeros((height, width, 4), 'f')
    image[:, :, 3] = 1.
    rng = np.random.default_rng(PATINA_SEED)
    def patch(cx, cy, rx, ry):
        u = (cx-X0)*ppm
        v = (cy-Y0)*ppm
        i0 = max(0, int(u-rx*ppm))
        i1 = min(width, int(u+rx*ppm)+1)
        j0 = max(0, int(v-ry*ppm))
        j1 = min(height, int(v+ry*ppm)+1)
        x = (np.arange(i0, i1)[None, :]+.5-u)/ppm
        y = (np.arange(j0, j1)[:, None]+.5-v)/ppm
        return image[j0:j1, i0:i1, :], x, y
    def dab(x, y, rx, ry, strength, channel=0):
        a, u, v = patch(x, y, 2.4*rx, 2.4*ry)
        a[:, :, channel] += strength*np.exp(-((u/rx)**2+(v/ry)**2))
    # Irrigation finds the lower edges of the vertical joints.
    a, x, y = patch(*B.TREE[:2], R+.7, R+.7)
    angle = np.arctan2(y, x)
    r = np.hypot(x, y)-R
    creek = np.exp(-((np.sin((angle-RING_START)*RING_N/2)/.34)**2))
    dr = r+.014*np.sin(angle*19)+.007*np.sin(angle*45)
    a[:, :, 0] += .75*np.exp(-((r+.034)/.078)**2)+creek*.46*np.exp(-(dr/.245)**2)
    a[:, :, 1] += (.15+.59*creek)*np.exp(-((dr-.103)/.054)**2)
    for k in range(RING_N):
        x, y, _ = polar(R+.068, RING_START+k*STEP, 0)
        for _ in range(rng.integers(7, 17)):
            dab(x+rng.normal()*.132, y+rng.normal()*.121,
                rng.uniform(.014, .065), rng.uniform(.016, .061), rng.uniform(.071, .43), rng.integers(2))
    # Sediment beneath the weeping joints and at the two low outlets.
    for side, indices in RUNS.items():
        p = local(side)
        br = coping_breaks(side)
        for k in indices:
            x, y, _ = p(br[k], .023, 0)
            dab(x, y, .185, .195, rng.uniform(.29, .74))
            for _ in range(11):
                px, py, _ = p(br[k]+rng.uniform(-.20, .20), rng.uniform(.01, .22), 0)
                dab(px, py, rng.uniform(.027, .095), rng.uniform(.012, .085), rng.uniform(.12, .51), rng.integers(2))
    # The foot of the wall is sheltered. The sheltered grit continues along
    # the lower pointing and then thins into individual fans and salt crusts.
    runoff = np.random.default_rng(PATINA_SEED+23)
    for side, (_,_,length) in WALLS.items():
        p = local(side)
        def strip(u,v,long,across,amt,channel=0):
            x,y,_ = p(u,v,0)
            rx,ry = (long,across) if side in 'SN' else (across,long)
            dab(x,y,rx,ry,amt,channel)
        for x0 in np.arange(.02,length,.116):
            spread = runoff.uniform(.056,.219)
            strip(x0,.011,.107,spread,runoff.uniform(.37,.84))
            for _ in range(runoff.integers(2,7)):
                station = np.clip(x0+runoff.normal()*.071,0.,length)
                strip(station,spread*runoff.uniform(.16,1.5),
                      runoff.uniform(.006,.047),runoff.uniform(.006,.083),
                      runoff.uniform(.28,.84),int(runoff.random()<.22))
        # The north and west runs are measured backwards around the parapet.
        for k in range(1,ceil(length/PITCH)):
            x0 = k*PITCH if side in 'SE' else length-k*PITCH
            reach = runoff.uniform(.145,.75)
            strip(x0, .016, runoff.uniform(.021,.061),reach,runoff.uniform(.55,1.1))
            strip(x0+.012, .55*reach,.074,reach*.37,runoff.uniform(.16,.6))
            for _ in range(8):
                station = np.clip(x0+runoff.normal()*.062,0.,length)
                strip(station,reach*runoff.uniform(.32,1.02),
                      runoff.uniform(.007,.039),runoff.uniform(.006,.036),
                      runoff.uniform(.19,.88),int(runoff.random()<.3))
    # Eroded tongues of dirt spill out into the paving where water collects
    # on either side of the terrace.
    for w,station,radius in (('W',5.02,.56),('W',6.14,.60),('W',5.82,.25),
                             ('E',7.16,.54),('E',6.03,.27),('E',3.44,.32)):
        p = local(w)
        for _ in range(48):
            angle = runoff.uniform(-1.3,1.3)
            r = radius*runoff.random()**.75
            x,y,_ = p(station+r*sin(angle),r*cos(angle),0)
            dab(x,y,runoff.uniform(.009,.087),runoff.uniform(.006,.059),
                runoff.uniform(.12,.85),int(runoff.random()<.13))
        x,y,_ = p(station,.03,0)
        dab(x,y,radius*.76,radius*.55,.58)
    # The unprotected end by the west beds is particularly friable. Dark
    # lines follow the joints well beyond the immediate patch of damp.
    grit = np.random.default_rng(GRIT_SEED)
    for j, reach in ((14, 1.17), (16, .65), (17, .91), (18, .46)):
        x, y = grid(0,j)
        dab(x+.11,y,reach,.047,.87)
        for _ in range(62):
            u = grit.random()**1.82
            dab(x+reach*u, y+grit.normal()*(.024+.149*(1-u)),
                grit.uniform(.011,.105),grit.uniform(.012,.061),
                grit.uniform(.34,.86),int(grit.random()<.13))
    # The hard-fired shoulders sometimes shed a narrow flake. Grit catches
    # in the hollows where two joints meet, with limescale just outside.
    for j in range(1,NR-NORTH_ROWS):
        for i in range(1,NC):
            if runoff.random()>.53: continue
            x,y = grid(i,j)
            f = runoff.uniform(.12,.78)
            dab(x,y,runoff.uniform(.013,.043),runoff.uniform(.012,.042),f)
            along = runoff.uniform(.035,.14)
            dab(x+runoff.normal()*.039,y,along,.012,f*.60)
            dab(x,y+runoff.normal()*.033,.014,.68*along,f*.85)
            if runoff.random()<.26:
                dab(x+.022,y-.007,.026,.041,f*.8,1)
    for i, j in GRATES:
        u, v = grid(i, j)
        x, y = (u+PITCH*.5, v+.062) if j == 0 else (X1-.062, v+PITCH*.5)
        dab(x, y, .56, .49, .73)
        for _ in range(45):
            px = min(X1, max(X0, x+rng.normal()*.256))
            py = min(Y1, max(Y0, y+rng.normal()*.232))
            dab(px, py, rng.uniform(.018, .11), rng.uniform(.022, .074), rng.uniform(.064, .49), rng.integers(2))
    # Deepest discolouration at open corners in the grout. The heat of
    # the clay dries the tiles before the porous beds below them.
    for (i, j), k in SPALLS.items():
        u, v = grid(i, j)
        x, y = u+(PITCH if k in (1, 2) else 0.), v+(PITCH if k in (2, 3) else 0.)
        dab(x, y, .047, .046, .86)
        dab(x-.004, y, .104, .019, .30)
        dab(x, y+.012, .012, .076, .36)
        dab(x-.014, y+.017, .023, .014, .31, 1)
    # Embedded silt picks out the banks of old fractures beyond the very
    # thin line of the split. Broken, longest near the loaded edge, fading
    # as the stress tails off. Keep this wash clear of the sound tiles.
    grit = np.random.default_rng(SPLIT_SEED+19)
    for (i,j), paths in cracks().items():
        x, y = grid(i,j)
        for k, path in enumerate(paths):
            for j0, (u,v,dx,dy) in enumerate(path):
                amount = 1.-(j0/(len(path)-1))**2
                dab(x+u, y+v, .0065, .0065, grit.uniform(.29,.67)*amount/(k+1))
                if grit.random() < .25:
                    side = grit.choice((-1.,1.))
                    dab(x+u+6*dx*side,y+v+6*dy*side,.012,.010,
                        grit.uniform(.19,.50)*amount/(k+1),int(grit.random()<.41))
    # Small broken arcs left behind by saucers on a once-used parapet run.
    for cx, cy, radius in POT_MARKS:
        a, x, y = patch(cx, cy, radius+.09, radius+.09)
        r = np.hypot(x, y)-radius
        angle = np.arctan2(y, x)
        uneven = np.interp(angle, np.linspace(-pi, pi, 31), rng.uniform(.08, .81, 31))
        a[:, :, 0] += uneven*(np.exp(-(r/.015)**2)+.3*np.exp(-(r/.051)**2))
        a[:, :, 1] += .61*uneven*np.exp(-((r-.017)/.012)**2)
    # Dried splash marks and scuffed patches straddle the grout. Most of
    # each path is only a shift in roughness. Near that axis the dragged
    # grit creates a few short aligned marks on the fired surface.
    for x, y in [(2.14, 1.22), (-4.33, .48), (-1.3, -.24), (3.5, -1.81), (-3.74, -2.42),
                 (2.53,1.64), (-3.19,.22),(-5.74,.64), (4.39,2.15)]:
        for _ in range(12):
            dab(x+rng.normal()*.16, y+rng.normal()*.09,
                rng.uniform(.011, .13), rng.uniform(.011, .063), rng.uniform(.11, .49))
        for _ in range(27):
            dab(x+rng.normal()*.235,y+rng.normal()*.15,
                rng.uniform(.004,.023),rng.uniform(.005,.017),rng.uniform(.41,.96))
    for n, (xmin, xmax) in enumerate(WALK_RANGES):
        for i in range(57):
            x = rng.uniform(xmin, xmax)
            y = path_y(n, x)+rng.normal()*.19
            shear = (path_y(n, x+.1)-path_y(n, x-.1))*5+rng.normal()*.13
            for j in range(rng.integers(1, 5)):
                length = rng.uniform(.037, .124)
                span = rng.uniform(.004, .027)
                a, u, v = patch(x+rng.normal()*.06, y+rng.normal()*.024, length*2, .17)
                rubbed = np.exp(-((u/length)**2+((v-shear*u)/span)**2))
                a[:, :, 2] += rubbed*rng.uniform(.24, 1.19)
    for channel in [0, 1, 2]:
        a = image[:, :, channel]
        a *= np.minimum(1., np.maximum(0., 1.+.19*rng.standard_normal(a.shape, dtype='f')))
    np.clip(image, 0, 1, out=image)
    im = bpy.data.images.new(PFX+'old silt', width=width, height=height, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(image.ravel())
    im.update()
    im.pack()
    return im


def flooring(s, marks):
    pos = s.vec('ADD', s.pos, (-X0, -Y0, 0))
    coord = s.vec('MULTIPLY', pos, (1/(X1-X0), 1/(Y1-Y0), 0))
    n = s.node('TexImage', coord)
    n.image = marks
    n.extension = 'EXTEND'
    return s.split(n.outputs['Color'])


def tile_mat(marks, scan=None):
    s = Surface('unglazed cotto')
    edge, wear, dirt = s.age
    mid = s.noise(6.9, 4)
    clay = s.noise(1.87, 4)
    fleck = s.noise(212, 2)
    dust = s.noise(57, 3)
    silt, salt, scuff = flooring(s, marks)
    # Broad rose and grey lots intersect the irregular, lightly rubbed walkways.
    col = s.scale(s.clay, (.874,.843,.744))
    col = s.scale(col, s.ramp(mid, .28, .72, .63, 1.24))
    col = s.scale(col, s.ramp(clay, .262, .695, .73, 1.10))
    sheen = s.ramp(mid, .28, .72, .68, .9)
    norm = None
    if scan:
        # 9 x 9 kiln squares over 2.08 m. No photographed grout.
        # Use the iron variation and fired pits as detail over our batch colours.
        red, green, _ = s.split(s.image(scan, 'color'))
        fired = s.ramp(red, .019, .146, .333, 1.65)
        ochre = s.ramp(s.sub(red, green), .031, .077, .37, 0.)
        col = s.mix(ochre, col, linear('BC8C6C'))
        col = s.scale(col, fired)
        sheen = s.add(s.mul(s.image(scan, 'rough'), .68), s.mul(sheen, .36))
        norm = s.bump(s.image(scan, 'disp'), .0032, .65)
    # A trace of older lime, on the edges and on the ground near the walls.
    p = s.vec('MULTIPLY', s.pos, (.435, .435, .435))
    p = s.vec('ADD', p, s.vec('MULTIPLY', s.uv, (.67, .64, 1)))
    old = s.image('worn_mossy_plasterwall', 'color', p)
    patina = s.ramp(old, .094, .295, 1., 0.)
    along = s.ramp(edge, -.88, -.02, 0, 1.)
    patina = s.mul(patina, s.add(.29, s.mul(along, .36)))
    col = s.mix(patina, col, linear('704429'))
    kiln = s.ramp(s.add(clay, s.mad(mid, .495, -.247)), .387, .233)
    col = s.mix(s.mul(kiln, .28), col, linear('8C4931'))
    rubbed = s.mul(scuff, s.ramp(fleck, .29, .63, .44, 1.))
    col = s.mix(s.mul(rubbed, .67), col, linear('9E6440'))
    walked = s.mul(wear, s.ramp(mid, .28, .67, .39, 1.31))
    col = s.mix(walked, col, linear('E4B799'))
    # Grit settles on the edges. High spots in the scraped clay catch more light.
    wet = s.mul(dirt, s.ramp(mid, .34, .68, .90, .23))
    reveal = s.ramp(s.add(edge, s.mad(dust, 1.46, -.73)), -.253, .587)
    grime = s.mul(reveal, s.ramp(dust, .25, .75, .91, .573))
    col = s.scale(col, s.mad(grime, -1, 1))
    col = s.scale(col, s.mad(wet, -.58, 1.))
    # Brightly scraped shoulders in the paths. The grit left in recessed
    # parts is darker than the spots subsequently rubbed by bare soles.
    glint = s.math('ABSOLUTE',s.add(edge,s.mad(dust,.642,-.257)))
    glint = s.ramp(glint,.153,.032,0,.56)
    col = s.mix(s.mul(glint, s.ramp(mid, .365, .601,.06,1)), col, linear('EFB88A'))
    residue = s.mul(s.ramp(fleck, .43, .70), s.mul(reveal, .17))
    col = s.mix(residue, col, linear('CBA188'))
    # Dark iron inclusions, pale quartz and patches of grit. In the walks
    # these wear through the darker slip. Leave smooth patches between.
    fines = s.noise(62,2,s.vec('MULTIPLY',s.uv,(5.9,5.9,1)))
    speck = s.add(s.add(s.mul(fines,.47),s.mul(dust,.53)),s.mad(mid,.25,-.125))
    pores = s.ramp(speck,.393,.31,0,.85)
    light = s.ramp(speck,.598,.699,0,.67)
    col = s.mix(pores,col,linear('522C19'))
    col = s.mix(light,col,linear('E9C596'))
    # Small knots of gravel in the clay interrupt the slip. The larger
    # chalk pieces survive the depth of field in the open apron.
    ballast = s.noise(76,2,rough=.42)
    ballast = s.add(ballast, s.mad(fleck,.33,-.165))
    sand = s.ramp(ballast,.655,.758,0,.67)
    ash = s.ramp(ballast,.336,.245,0,.77)
    col = s.mix(ash,col,linear('583522'))
    col = s.mix(sand,col,linear('EED7AE'))
    grit = s.add(s.mad(fleck,.73,-.365),dust)
    col = s.scale(col,s.ramp(grit,.308,.709,.63,1.28))
    silt = s.mul(silt, s.ramp(dust, .32, .67, 1.35, .51))
    salt = s.mul(salt, s.ramp(old, .10, .38, 1., .31))
    col = s.mix(silt, col, linear('362A22'))
    col = s.mix(salt, col, linear('D2BC98'))
    split = s.attr('fracture').outputs['Fac']
    coal = s.ramp(s.add(split, s.mad(fleck, .24, -.12)), .119, .54)
    col = s.mix(coal, col, linear('30190F'))
    sheen = s.sub(sheen, s.add(s.mul(walked,.71), s.mul(wet, .1)))
    sheen = s.sub(sheen, s.mul(rubbed, .108))
    norm = s.bump(mid, .0039, .77, norm)
    norm = s.bump(s.sub(sand,ash),.0031,.64,norm)
    norm = s.bump(s.sub(light,pores),.0027,.73,norm)
    norm = s.bump(patina, -.0022, .67, norm)
    norm = s.bump(silt, .0024, .66, norm)
    return s.finish(col, sheen, s.bump(fleck, .00082, .58, norm))


def joint_mat(marks):
    s = Surface('sand joint')
    depth = s.age[0]
    sand = s.noise(249, 2)
    old = s.noise(6, 4)
    loose = s.noise(41, 3)
    agglomerate = s.add(s.mul(sand, .46), s.mul(loose, .54))
    silt, salt, scuff = flooring(s, marks)
    col = s.mix(s.ramp(agglomerate, .29, .68), linear('352B24'), linear('867C6D'))
    col = s.scale(col, s.ramp(old, .25, .7, .32, 1.38))
    col = s.scale(col, s.mad(depth,-.49,1))
    col = s.mix(silt, col, linear('382C24'))
    # Dust settles below the grit in the joint. A few grains remain
    # brighter than the surface, especially in an open spall.
    heads = s.ramp(sand, .590, .748)
    pores = s.ramp(sand, .414, .255)
    col = s.mix(s.mul(pores, .76), col, linear('30251F'))
    col = s.mix(s.mul(heads, s.mad(silt, .14, .19)), col, linear('D2BD9B'))
    col = s.scale(col, s.mad(scuff, -.19, 1))
    col = s.mix(s.mul(salt, .49), col, linear('C6BBA5'))
    return s.finish(col, s.ramp(loose, .25, .75, .77, .9), s.bump(agglomerate, .00345, .68))


def registrations():
    """Separate recognisable pits from the same part of the floor scan.

    The 9 by 9 photographic grid is cropped well inside each unit. Keep
    matching sources apart by two pitches or more, five for matching turns.
    A walk through the 81 samples in steps of 31 visits every one.
    """
    chosen = {}
    for row in range(NR):
        for col in range(NC):
            rng = random.Random(SEED+SCAN_STRIDE*col+row)
            index = rng.randrange(9)+9*rng.randrange(9)
            turn = rng.randrange(4)
            avoid = set()
            for j in range(max(0, row-5), row+1):
                for i in range(max(0, col-5), min(NC, col+6)):
                    if (i, j) not in chosen: continue
                    other, angle = chosen[(i, j)]
                    if turn == angle or max(abs(col-i), row-j) <= 2:
                        avoid.add(other)
            while index in avoid:
                index = (index+31)%81
            chosen[(col, row)] = (index, turn)
    return chosen


def tile_uv(index, turn):
    i, j = index%9, index//9
    def uv(u, v):
        a, b = u-.5, v-.5
        for k in range(turn):
            a, b = -b, a
        return ((i+.5+a*.855)/9, (j+.5+b*.855)/9)
    return uv


def path_y(n, x):
    if n == 0: return -.65+.18*x+.26*np.cos(x*.83)
    return 1.43-.18*x-.15*np.sin(2*x)


def paving_wear(batch):
    """Compute continuous bands across the whole floor after cutting the tiles."""
    x, y = np.asarray(batch.v, dtype='f8').T[:2]
    # Two ways around the trunk from opposite sides of the terrace.
    a = .284*np.exp(-((y-path_y(0, x))/.56)**2)*np.clip(.24-x, 0., 1.)
    b = .312*np.exp(-((y-path_y(1, x))/.46)**2)*np.clip(x+1.6, 0., 1.)
    radius = np.hypot(x-B.TREE[0], y-B.TREE[1])
    margin = np.minimum.reduce((x-X0, X1-x, y-Y0, Y1-y))
    seep = .94*np.exp(-((radius-(R-.016))/.126)**2)
    splashed = .67*np.exp(-(margin/.241)**2)

    batch.aux = np.asarray(batch.aux, dtype='f')
    batch.aux[:, 1] = np.maximum(a, b)
    batch.aux[:, 2] = np.maximum(seep, splashed)


def tile_perimeter(rng, w, d, hero, chip, segments):
    """Rounded or spalled plan corners with irregular intermediate shoulders."""
    pitch = GAP*.5
    r = rng.uniform(.006, .0233)
    for k, (x, y) in enumerate(((pitch, pitch), (w-pitch, pitch),
                              (w-pitch, d-pitch), (pitch, d-pitch))):
        tx, ty = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
        def q(u, v, dev=.00084):
            return x+u*tx-v*ty+rng.uniform(-dev, dev), y+u*ty+v*tx+rng.uniform(-dev, dev)
        if k == chip:
            f = rng.uniform(.033, .063)
            # Radial order about the tile centre is preserved through
            # the three little ledges left by a lost flake.
            for u, v in [(0, .95), (.113, .92), (.268, .887), (.242, .71),
                        (.44, .598), (.651, .483), (.666, .302), (.887, .153),
                        (1.034, .169), (1.21, 0)]:
                yield q(u*f, v*f, .00054)
        else:
            cr = r*rng.uniform(.81, 1.64)
            yield q(0, cr)
            if hero: yield q(cr*.273, cr*.316, .00109)
            yield q(cr, 0)
        length = (w if not k%2 else d)-GAP
        for l in range(1, segments):
            along = length*(l+rng.uniform(-.24, .24))/segments
            if chip == k: along = max(.086,along)
            if chip == (k+1)%4: along = min(length-.071,along)
            yield q(along, 0, rng.uniform(.001, .00292))


def tile(a, i, j, rng, registration, split, pressure):
    x, y = grid(i, j)
    w, d = min(PITCH, X1-x), min(PITCH, Y1-y)
    if (i, j) in GRATES:
        if j == 0:
            d -= DRAIN_D
            y += DRAIN_D
        else: w -= DRAIN_D
    u0, v0 = x+w*.5, y+d*.5
    chip = SPALLS.get((i, j))
    hero = (hypot(u0, v0) < 2.75 or (i, j) in FISSURES or chip is not None or
          -4.2 < u0 < -1.2 and -2.8 < v0 < .42)
    col = lot(i, j, random.Random(SEED+LOT_STRIDE*i+j))
    uv = tile_uv(*registration)
    yaw = rng.uniform(-.0054, .0054)
    ax, ay = rng.uniform(-.00128, .00128), rng.uniform(-.00128, .00128)
    h = rng.uniform(-.00032, .00018)
    sx, sy = rng.uniform(-.00077, .00077), rng.uniform(-.00077, .00077)
    cup = rng.uniform(.000145, .00057)
    # The heavily rubbed stands around the tree run flatter than the
    # untouched paving towards the parapets. Use the same support gauge as
    # the settled blossoms, including the small clearance for thickness.
    landing = max(clamp((3.23-hypot(u0,v0))/.63),
                  clamp((3.30-hypot(u0+.62,v0-1.53))/.63))
    def surface(x, y):
        # A slight dish in the centre. Limit the high corners to 0.6 mm.
        u, v = x-u0, y-v0
        high = .64*(h+sx*u+sy*v+cup*max(abs(2*u/w), abs(2*v/d)))
        return Z+high+landing*(.000124+.000049*math.tanh(4300*(high-.0001))-high)
    def pt(x, y, z, e):
        mixed = col
        if chip is not None:
            distance = hypot(x-xbreak, y-ybreak)
            mixed = lerp(col, linear('E78F4A'), .89*bell(distance/.051))
            # Some russet clay is visible in the floor of the break, and
            # old dust is still packed into its two shoulder ledges.
            if distance < .063 and e > .23:
                exposed = bell(distance/.053)
                core = linear('823E23' if e > .78 else 'FAB473')
                mixed = lerp(mixed, core, exposed)
        return a.pt((x, y, z), mixed, (e, 0., 0.), uv((x-u0)/PITCH+.5, (y-v0)/PITCH+.5))
    if chip is not None:
        xbreak = x+(w if chip in (1, 2) else 0.)
        ybreak = y+(d if chip in (2, 3) else 0.)
    rings = [[], [], [], []] if hero else [[], [], []]
    radius = rng.uniform(.0032, .009)
    depth = recession(u0,v0)
    # Profile detail stays fixed in world space. In the far north run the
    # shoulder can go directly from rounded corner to rounded corner.
    segments = 3 if -3.4 < y < 2 and -6.1 < x < 4.0 else 2
    if j >= NR-NORTH_ROWS: segments = 1
    if hero: segments = 6
    for u, v in tile_perimeter(rng, w, d, hero, chip, segments):
        xx = x+min(w-.001,max(.001,u+ax-yaw*(v-.5*d)))
        yy = y+min(d-.001,max(.001,v+ay+yaw*(u-.5*w)))
        dz = surface(xx, yy)
        bevel = radius*rng.uniform(.38, 1.91)
        bevel -= landing*max(0,bevel-.0053)
        if chip is not None:
            bevel *= 1+.68*bell(hypot(xx-xbreak, yy-ybreak)/.056)
        dx, dy = bevel*(u0-xx)*2/w, bevel*(v0-yy)*2/d
        rings[0].append(pt(xx, yy, Z-.021, 1.1))
        rings[1].append(pt(xx, yy, Z+rng.uniform(-.00199, -.00111)-depth*.002, 1.))
        if hero:
            rings[2].append(pt(xx+dx*.23, yy+dy*.23, dz-.00064, .43))
        rings[-1].append(pt(xx+dx, yy+dy, dz, 0))
    a.face(reversed(rings[0]))
    for b, c in zip(rings, rings[1:]): a.sides(b, c)
    if split is not None:
        fractured_top(a, rings[-1], (x, y), surface, pt, split, pressure)
    else:
        center = pt(u0, v0, surface(u0, v0), -4)
        for k, q in enumerate(rings[-1]):
            a.face((rings[-1][k-1], q, center))


def paving(marks):
    a = Batch()
    splits = cracks()
    pressure = {}
    sources = registrations()
    for j in range(NR):
        for i in range(NC):
            tile(a, i, j, random.Random(TILE_SEED+i*NR+j), sources[(i, j)], splits.get((i, j)), pressure)
    paving_wear(a)
    a.extra['fracture'] = [pressure.get(k, 0.) for k in range(len(a.v))]
    receipt = Path.home()/'work/supply/ROOF.json'
    def handmade():
        return tile_mat(marks)
    mat = supplied.take('ROOF', lambda scan:tile_mat(marks, scan), handmade) if receipt.exists() else handmade()
    a.emit('cotto', [mat], uv=True)


# Each wall's plan frame: origin, tangent, length. The room lies on the left.
def local(w):
    (ox, oy), (tx, ty), length = WALLS[w]
    def world(u, v, z):
        return (ox+u*tx-v*ty, oy+u*ty+v*tx, Z+z)
    return world

def coping_breaks(w):
    lo = LIP if w in 'SN' else -T-LIP
    end = WALLS[w][2]-lo
    marks = [lo+i*CL for i in range(ceil((end-lo)/CL))]+[end]
    # The mason began at the sea corner, so the cut piece of the south
    # run lies in the west. This keeps the joint clear of the first plant.
    if w == 'S': return [lo+end-x for x in reversed(marks)]
    return marks


# The marks here are the cumulative result of seasons of rain. Bake narrow,
# meandering rivulets into one small non-colour mask, at 3.9 mm / sample. Its
# coordinates follow distance along each of the four walls, including the ends.
# R = grit on the path of the water. G = washed areas. B = old lime loss
# above 64/255, and recent brushwork where it dips below that grey.
def wall_uv(w, x, z):
    return ((x+.5)*PPM/MAP_W, (('SENW'.index(w)*BAND)+(z+.0625)*PPM)/MAP_H)


def rain_tracks():
    mask = np.zeros((MAP_H, MAP_W, 4), 'f')
    mask[:, :, 3] = 1
    rng = np.random.default_rng(DRIP_SEED)
    def portion(w, x, width):
        u, v = wall_uv(w, x, 0.)
        start = round(v*MAP_H-.0625*PPM)
        xc = round(u*MAP_W)
        r = round(width*PPM)
        lo, hi = max(0, xc-r), min(MAP_W, xc+r+1)
        field = mask[start:start+BAND, lo:hi, :]
        s = (np.arange(lo, hi)[None, :]+.5-u*MAP_W)/PPM
        z = (np.arange(BAND)[:, None]+.5)/PPM-.0625
        return field, s, z
    def wander(n):
        y = rng.normal(size=n)
        return np.interp(np.arange(BAND), np.linspace(0, BAND-1, n), y)[:, None]
    def deposit(w, x, strength, length, profile):
        # Old open joints have a longer plume. A hairline leak may fork and
        # leave most of its mark where water hesitates on the lower plaster.
        course = np.random.default_rng(RIVULET_SEED+profile)
        cut = course.uniform(.65, 1.65)
        a, s, z = portion(w, x, .245)
        d = np.maximum(0., H-CAP-z)
        turn = .009*wander(10)+.003*wander(36)+.0013*wander(102)
        path = (s-turn*cut*np.minimum(d*6, 1.))/course.uniform(.61, 1.48)
        path += course.uniform(-.063, .075)*d
        flow = np.maximum(0, 1.-d/length)
        body = (.037+.044*flow)*np.clip(1+.26*wander(21), .6, 1.4)
        halo = np.exp(-(path/body)**2)*flow**.67
        f = .21*halo
        # The drip can fork where a rough aggregate grain obstructs it.
        for k in range(rng.integers(7, 17)):
            wid = rng.uniform(.003, .022)*np.clip(1.+.29*wander(17), .44, 1.86)
            offset = rng.normal()*rng.uniform(.006, .035)
            branch = path-offset*(.4+.6*np.minimum(1, d*33))
            branch = branch-.0025*wander(69)-rng.normal()*.028*d
            peak = np.exp(-(branch/wid)**2)
            stopped = np.clip(1.-d/(length*rng.uniform(.18, 1.04)), 0, 1)**rng.uniform(.27, 1.26)
            f += rng.uniform(.15, .37)*peak*stopped
        filament = rng.uniform(.003, .009)
        f += .46*np.exp(-(path/filament)**2)*np.clip(1.-d/(length*.83), 0, 1)**.53
        if profile%3:
            delta = course.uniform(-.018, .012)
            f *= np.clip(.85+.28*np.cos(d*course.uniform(25., 54.)), .56, 1.3)
            neck = course.uniform(.009, .029)
            halt = course.uniform(.31, .74)*length
            bulge = np.exp(-((path-delta)/neck)**2-((d-halt)/(.024+neck))**2)
            f += course.uniform(.19, .6)*bulge
        grit = 1.-np.exp(-f*strength)
        grit *= np.clip(1+.13*rng.normal(size=grit.shape), .61, 1.3)
        a[:, :, 0] += grit
        a[:, :, 1] += halo*.72
        # A heavy leak may disturb the lower coat, below the fine drips.
        a[:, :, 2] += np.exp(-((s+rng.uniform(-.1, .1))/.18)**2-((z-.08)/.23)**2)*strength*.81
    for side, indices in RUNS.items():
        br = coping_breaks(side)
        for k in indices:
            length = rng.uniform(.22, .78)
            strength = rng.uniform(.53, 1.69)
            if (side, k) in (('S', 3), ('S', 9), ('E', 6)):
                strength, length = 1.41, .57
            if (side, k) == ('S', 8):
                strength, length = .56, .213
            # The joint above the watering can is drier than its neighbours.
            if (side, k) == ('E', 4):
                strength, length = .48, .238
            deposit(side, br[k], strength, length, 20*'SENW'.index(side)+k)
    # Water and dirt wicking into the finish at the foot. It comes and goes
    # along the terrace, with gaps of cleaner lime in between.
    for side, (_, _, length) in WALLS.items():
        for k in range(14):
            a, s, z = portion(side, rng.uniform(.07, length-.07), .52)
            q = np.exp(-((s+.006*wander(24))/rng.uniform(.056, .24))**2)
            rise = rng.uniform(.09, .46)
            a[:, :, 2] += q*np.clip(1.-z/rise, 0, 1)**.73*rng.uniform(.65, 1.6)
        for k in range(8):
            a, s, z = portion(side, rng.uniform(.06, length-.06), .085)
            a[:, :, 2] += np.exp(-(s/.024)**2-((z-.12)/.27)**2)*.82
    # Lift the top coat around the dry crazed patches, and under the
    # old anchors where the rust has bled out into the porous plaster.
    for side, s0, z0 in CRAZE:
        a, s, z = portion(side, s0, .245)
        seep = np.exp(-((s+.006*wander(42))/.130)**2-((z-z0)/.185)**2)
        a[:, :, 1] += seep*.75
        a[:, :, 2] += seep*.412
    for side, s0, z0 in FIXINGS:
        a, s, z = portion(side, s0, .1)
        band = np.maximum(0, z0-z)
        drip = np.exp(-((s+.002*wander(42))/(.007+.018*band))**2)
        trace = drip*np.exp(-(band/rng.uniform(.059, .19))**2)*np.clip((z0+.005-z)*270, 0, 1)
        a[:, :, 0] += rng.uniform(.23, .53)*trace
        a[:, :, 1] += trace+.6*np.exp(-(s/.022)**2-((z-z0)/.026)**2)
        a[:, :, 2] += .58*np.exp(-(s/.035)**2-((z-z0)/.061)**2)
    # The trowelled returns in each inside corner have no vertical seam.
    # Bring the masks from the two wall strips to the same damp grey here.
    for side, (_, _, length) in WALLS.items():
        for x in (0., length):
            a, s, z = portion(side, x, .21)
            turn = np.clip((.16-np.abs(s))/.113, 0., 1.)
            a[:, :, :3] *= 1.-turn[:, :, None]
            a[:, :, 2] += turn*np.exp(-((z-.015)/.26)**2)*.72
    # Two areas of limewash applied with a broad brush. Allow older stains
    # to reappear between strokes and along the drying edge.
    restore = np.random.default_rng(BRUSH_SEED)
    mask[:, :, 2] = np.minimum(1., mask[:, :, 2])*(191/255)+64/255
    for side, station, span, height, amount in FRESHENED:
        a, s, z = portion(side, station, span*.90)
        layer = np.zeros_like(a[:, :, 2])
        for k in range(round(height/.06)):
            sign = 1. if k%2 == 0 else -1.
            length = span*restore.uniform(.37, .58)
            x = s+span*restore.uniform(-.13, .09)
            t = sign*x/length
            slope = restore.uniform(-.079, .065)
            bristle = restore.normal(size=(BAND, 1))
            edge = 1.-abs(t)+bristle*.039
            stroke = np.clip(edge*6., 0., 1.)
            side_edge = restore.uniform(.05, .073)
            rise = .051+.06*k + slope*x + .021*t*t + .005*np.cos(t*11.+k)
            across = np.clip((side_edge-abs(z-rise))/.026, 0., 1.)
            load = np.clip(.97+.13*bristle-.08*(t+1.), .46, 1.)
            layer = np.maximum(layer, stroke*across*load)
        fade = np.clip((z-.015)*16, 0, 1)*amount*layer
        a[:, :, 2] *= 1.-fade
        a[:, :, 1] *= 1.-fade
    np.clip(mask, 0, 1, out=mask)
    im = bpy.data.images.new(PFX+'runoff', width=MAP_W, height=MAP_H, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(mask.ravel())
    im.update()
    im.pack()
    return im


def float_marks():
    """Marks from floating out small batches, on the same strips as the leaks.

    R is relief. A stroke flattens the previous coat and leaves a ridge along
    its trailing edge. G is skim coverage, B the coarser plaster showing
    through a broken skim. All three soften under subsequent passes.
    """
    rng = np.random.default_rng(LIME_SEED+79)
    out = np.zeros((MAP_H,MAP_W,4), 'f')
    out[:,:,0] = .5
    out[:,:,3] = 1
    def field(w, x, z, rx, rz):
        u,v = wall_uv(w, x, z)
        u,v = u*MAP_W,v*MAP_H
        k = 'SENW'.index(w)*BAND
        a,b = max(0,int(u-rx*PPM)),min(MAP_W,ceil(u+rx*PPM))
        c,d = max(k,int(v-rz*PPM)),min(k+BAND,ceil(v+rz*PPM))
        return (out[c:d,a:b,:], (np.arange(a,b)[None,:]+.5-u)/PPM,
                (np.arange(c,d)[:,None]+.5-v)/PPM)

    def chatter(u, scale):
        return np.interp(np.arange(u.shape[1]), np.linspace(0,u.size-1,scale),
                         rng.standard_normal(scale))[None,:]
    # A few runs of the mason's float per arm's reach, from slightly
    # different angles. Strokes overlap. Later lime fills the shallows.
    for w in 'SEW':
        length = WALLS[w][2]
        for _ in range(round(length*13.3)):
            x,z = rng.uniform(.06,length-.06),rng.uniform(.115,.94)
            tilt = rng.normal()*.21
            for j in range(rng.integers(2,6)):
                cx = np.clip(x+rng.normal()*.088,0,length)
                cz = np.clip(z+rng.normal()*.047,.075,.954)
                span = rng.uniform(.060,.233)
                slope = np.clip(tilt+rng.normal()*.139,-.53,.53)
                a,u,h = field(w,cx,cz,span,.155+span*abs(slope))
                t = u/span
                sweep = (slope*u + rng.uniform(-.033,.036)*t*t +
                         .002*chatter(u,12) + .0015*chatter(u,45))
                width = rng.uniform(.006,.017)
                d = (h-sweep)/width
                end = np.clip(2.0-2.0*t*t,0.,1.)*np.clip(.79+.23*chatter(u,14),.08,1.)
                blade = end*np.exp(-((d-1.5)/2.12)**2)
                ridge = np.exp(-(d*1.44)**2)-.49*np.exp(-((d+.82)*1.65)**2)
                scratches = np.exp(-((d-1.22)*2.54)**2)+.58*np.exp(-((d-1.88)*2.48)**2)
                # The sea side has had a second coat in two stretches. It
                # softened the old ridges but left the aggregate exposed.
                weight = 1.
                if w == 'S':
                    weight -= .42*bell((cx-coping_breaks(w)[7])/.91)
                    weight -= .24*bell((cx-coping_breaks(w)[2])/.71)
                a[:,:,0] += (end*(ridge-.24*scratches)*rng.uniform(.105,.425)*weight
                           - (a[:,:,0]-.5)*blade*.73)
                a[:,:,1] += (rng.uniform(.29,.94)-a[:,:,1])*blade
        # Small gaps in each hand load, undercut pocks and the occasional
        # bigger hollow left by a piece of aggregate coming out of wet lime.
        for _ in range(round(length*18)):
            x,z = rng.uniform(.03,length-.03),rng.uniform(.085,.947)
            for j in range(rng.integers(3,15)):
                cx = np.clip(x+rng.normal()*.049,0,length)
                cz = np.clip(z+rng.normal()*.032,.013,.948)
                rx = .0021+.010*rng.random()**2
                rz = rx*rng.uniform(.31,1.22)
                a,u,h = field(w,cx,cz,rx*2.1,rz*2.1)
                dist = (u/rx)**2+((h+u*rng.normal()*.20)/rz)**2
                pit = np.exp(-dist)*rng.uniform(.3,1.)
                a[:,:,0] += -.31*pit+.084*np.exp(-((dist-1.2)*1.6)**2)
                a[:,:,2] = np.maximum(a[:,:,2],pit)
    np.clip(out,0,1,out=out)
    im = bpy.data.images.new(PFX+'float and stipple', width=MAP_W, height=MAP_H, alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(out.ravel())
    im.update()
    im.pack()
    return im


def lime_mat():
    s = Surface('limewash')
    z = s.sub(s.split(s.pos)[2], Z)
    axis = s.vec('DOT_PRODUCT', s.pos, (1, 1, 0)).node.outputs[1]
    coord = s.node('CombineXYZ', axis, z, 0).outputs[0]
    thick = s.noise(2.6, 5)
    etched = s.noise(30, 4)
    # The clouding of a second coat, whitewashing over the mineral bloom.
    first = s.vec('MULTIPLY', coord, (.52, .52, .52))
    coat = s.image('painted_plaster_wall', 'color', first)
    lime = s.ramp(coat, .16, .59, .71, 1.24)
    col = s.scale(s.clay, lime)
    col = s.scale(col, s.ramp(thick, .23, .74, .91, 1.11))
    mask = s.node('TexImage', s.uv)
    mask.image = rain_tracks()
    grit, halo, lost = s.split(mask.outputs['Color'])
    # Trowel edges wander across the finer grain of the wall, breaking up
    # the old ridges without shifting the registration of the runoff.
    offset = s.node('CombineXYZ', s.mad(etched,.002,-.001),
                    s.mad(etched,.0052,-.0026),0).outputs[0]
    skim = s.node('TexImage', s.vec('ADD',s.uv,offset))
    skim.image = float_marks()
    lift, spread, holes = s.split(skim.outputs['Color'])
    # On an older stretch the same lime was pushed over the old aggregate,
    # leaving little groups of coarse ridges. A tight coat buries most of it.
    raised = s.ramp(etched, .532, .64)
    grain = s.mul(raised, s.ramp(thick,.43,.63,.12,.88))
    grain = s.mul(grain,s.mad(spread,-.95,1))
    col = s.scale(col, s.ramp(spread,.0,.76,.982,1.069))
    col = s.scale(col, s.ramp(lift,.285,.715,.861,1.139))
    col = s.scale(col, s.mad(grain,-.311,1))
    col = s.mix(s.ramp(holes,.091,.75,0,.41),col,linear('887259'))
    # The wall foot is almost dry in the middles of the long runs, wrecked in
    # the corners and below several joints. Break the repeat in two dimensions.
    # Skew the scan over the four walls. Drift its height along the run
    # so the same dark island never repeats at regular centres on the toe.
    drift = s.noise(.816, 3)
    du = s.add(s.mad(thick, .18, axis), s.mul(z, .16))
    dv = s.add(s.mad(axis, -.21, z), s.mad(drift, .64, s.mul(etched, .018)))
    bent = s.node('CombineXYZ', du, dv, 0).outputs[0]
    damage = s.image('worn_mossy_plasterwall', 'color', s.vec('MULTIPLY', bent, (.63, .69, 1)))
    moss = s.ramp(damage, .247, .093)
    foot = s.ramp(s.mad(thick, -.37, z), .10, -.168, .0, .49)
    new_lime = s.ramp(lost, 64/255, .003)
    lost = s.mad(lost, 255/191, -64/191)
    lost = s.add(s.mul(foot, s.mad(new_lime, -.95, 1.)), s.mul(lost, .91))
    loss = s.ramp(s.add(s.mul(moss, .88), s.mul(lost, .77)), .754, 1.68)
    col = s.mix(loss, col, linear('69624E'))
    dusty = s.mul(s.ramp(loss, .23, .62), s.ramp(etched, .46, .26))
    col = s.mix(s.mul(dusty, .47), col, linear('988970'))
    toe = s.add(z,s.add(s.mad(thick,.42,-.21),s.mad(etched,.067,-.0335)))
    col = s.scale(col, s.ramp(toe, -.018, .152, .65, 1.))
    col = s.mix(s.mul(new_lime, .31), col, s.scale(linear('DAD2BF'), lime))
    # Repeated trickles of calcite stain the plaster and leave grit. Lighter
    # streaks can be seen where the rain has scoured the darker surface clean.
    stain = s.mul(grit, s.ramp(etched, .25, .74, 1.38, .64))
    col = s.mix(s.mul(halo, .32), col, linear('B08D71'))
    col = s.mix(s.ramp(stain,.058,.85,0,.77), col, linear('514D46'))
    shadow = s.mul(moss, s.ramp(z, H-.19, H-.04, 0, .59))
    col = s.mix(shadow, col, linear('837465'))
    # Soot in islands of the high coat that dried first.
    stipple = s.ramp(s.add(etched, s.mad(thick, .38, -.19)), .637, .771)
    col = s.scale(col, s.mad(stipple, -.19, 1.))
    norm = s.bump(lift, .009, .76)
    norm = s.bump(grain, .0046, .65, norm)
    norm = s.bump(lime, .0038, .72, norm)
    norm = s.bump(loss, -.0049, .67, norm)
    norm = s.bump(stipple, -.00177, .66, norm)
    norm = s.bump(s.noise(238, 2), .00148, .62, norm)
    return s.finish(col, s.ramp(thick, .26, .74, .77, .92), norm)


def fixing(a, p, w, u, h, border, rng):
    """Make the recess from the chipped outer rim back into the masonry."""
    n = 16
    r = rng.uniform(.0045, .007)
    angles = [pi*.75-2*pi*k/n for k in range(n)]
    rows = []
    for rad, v, col in ((3.4, 0., 'C9C4B8'), (2.12, -.0008, 'B3A389'),
                       (1.41, -.0031, 'AE9278'), (1, -.0065, '8A6D56'), (.88, -.019, '5F4938')):
        c = linear(col)
        row = []
        for t in angles:
            f = rng.uniform(.84, 1.16)
            x, z = u+cos(t)*rad*r*f, h+sin(t)*rad*r*f
            row.append(a.pt(p(x, v, z), c, uv=wall_uv(w, x, z)))
        rows.append(row)
    for k in range(4):
        hole = [rows[0][(k*4+q)%16] for q in range(4, -1, -1)]
        a.face([border[k], border[(k+1)%4], *hole])
    for low, high in zip(rows, rows[1:]): a.sides(low, high)
    a.face(rows[-1])


def return_corner(x, v, length):
    """Miter each quarter turn on its bisector, from either direction.
    Outside, just knock the sharpness off the cement. Inside the workman
    turns a larger radius and carries the raised skirting all the way round."""
    d = min(x, length-x)
    if d > COVE: return x, v
    theta = (1.-d/COVE)*pi/4
    if v < 0.:
        u = -T+ROUND_NOSE*(1.-sin(theta))
        v = -T+ROUND_NOSE*(1.-cos(theta))
    else:
        u = COVE-(COVE-v)*sin(theta)
        v = COVE-(COVE-v)*cos(theta)
    return (u if x < .5*length else length-u), v


def walls():
    a = Batch()
    rng = random.Random(LIME_SEED)
    scoured = random.Random(LIME_SEED+99)
    for w, (_, _, length) in WALLS.items():
        p = local(w)
        # Raised, limewashed fillet protects the junction with the paving.
        sk = .013
        profile = [(-T, -.018), (-T, H-CAP-.005), (0, H-CAP-.005),
                 (0, .105), (sk*.76, .098), (sk, .094)]
        # The fillet of hydraulic lime has worn down to isolated humps with
        # crumbled noses. Keep clear of the bed feet and the drain.
        bars = {'W': ((4.33, .135), (4.89,.29), (5.25,.103), (5.78,.125), (6.02,.085)),
                'E': ((3.44,.13), (5.56,.23), (6.05,.095), (7.12,.28), (7.84,.10))}.get(w, ())
        profile += [(sk, .020), (sk, .003), (sk, -.018)] if bars else [(sk, -.018)]
        holes = [(u, h) for side, u, h in FIXINGS if side == w]
        stations = [k*COVE/TURN_STEPS for k in range(TURN_STEPS+1)]
        stations += [length-x for x in stations]
        for u, h in holes: stations.extend([u-.041, u+.041])
        for k in range(1, round(length/.20)):
            x = k*.20
            if all(abs(x-u) > .069 for u, h in holes):
                stations.append(x)
        gaps = [(v, .071 if k%2 else .17) for k, v in enumerate(coping_breaks(w))
              if k in RUNS[w] and k%3 == 1 and all(abs(v-u) > .32 for u, h in holes)]
        if w == 'E': gaps.append((6.458, .114))
        for u, r in gaps:
            for k in range(-5, 6):
                x = u+r*k*.20
                if COVE+.02 < x < length-COVE-.02 and all(abs(x-v) > .006 for v in stations): stations.append(x)
        for u, r in bars:
            for x in np.arange(u-1.4*r, u+1.4*r, .019):
                if all(abs(x-v) > .008 for v in stations) and all(abs(x-v)>.042 for v,h in holes):
                    stations.append(float(x))
        stations.sort()
        rows = []
        for i, x in enumerate(stations):
            row = []
            d = min(x, length-x)
            dev = rng.uniform(-.0027, .0027)*clamp((d-COVE)/.08)
            broken = max((bell((x-u)/r*1.64) for u, r in gaps), default=0.)
            broken = clamp(broken*rng.uniform(.65, 1.37))*clamp((d-COVE)/.08)
            ridge = max((bell((x-u)/r) for u,r in bars), default=0.)
            if w == 'W': ridge *= clamp((6.18-x)/.08)
            if w == 'E': ridge *= clamp((abs(x-6.51)-.24)/.099)
            spread = ridge*scoured.uniform(.029,.107)
            thick = ridge*scoured.uniform(.48,1.16)
            for k, (v, z) in enumerate(profile):
                color = linear('C9C4B8' if v <= 0 else 'C3BDAD')
                if k in (3, 4, 5): z += dev-.013*broken
                if k >= 4:
                    # West beds come right up to x=X0, leave them a clean seat.
                    if w == 'W': v *= 1.-.975*clamp((d-COVE)/.11)*clamp((x-5.97)/.17)
                    v *= (1-.6*broken)
                    if k == 5: color = lerp(color, linear('84755D'), broken*.67)
                    if k >= 6 and bars:
                        v += spread*(.027,.59,1.28)[k-6]
                        z += thick*(.035,.011,0)[k-6]
                        if k == 7:
                            stain = scoured.choice(('645039','837051','574732','322A22','9F9172'))
                        else: stain = '63523F' if k == 6 else '372C22'
                        color = lerp(color, linear(stain), clamp(thick*2.37))
                x1, v1 = return_corner(x, v, length)
                row.append(a.pt(p(x1, v1, z), color, uv=wall_uv(w, x, z)))
            rows.append(row)
        a.face(rows[0])
        a.face(reversed(rows[-1]))
        for i, (left, right) in enumerate(zip(rows, rows[1:])):
            slot = next(((u, h) for u, h in holes if stations[i] < u < stations[i+1]), None)
            for k in range(len(profile)):
                j = (k+1)%len(profile)
                border = [left[k], right[k], right[j], left[j]]
                if k == 2 and slot:
                    fixing(a, p, w, *slot, border, rng)
                else: a.face(border)
    a.emit('parapets', [lime_mat()], uv=True)


def limestone():
    s = Surface('limestone coping')
    # A fine horizontal bedding and a few much larger solution pits along
    # those beds. The arrises go pale where chipped, then dark near a joint.
    seam, bevel, flake = s.age
    dust = s.noise(11, 4)
    grains = s.noise(187, 2)
    bedding = s.vec('MULTIPLY', s.pos, (.67, .67, 2.62))
    pore = s.noise(64, 2, bedding)
    # Travertine009 records a 1.2 m cut. Use only its bedding pattern.
    # The waxy finish of the polished sample is gone after years of rain.
    slab = s.image('acg_travertine009', 'color')
    veins = s.ramp(slab, .412, .821, .733, 1.248)
    pits = s.ramp(s.add(pore, s.mad(grains, .52, -.26)), .38, .25)
    pits = s.mul(pits, s.ramp(slab, .48, .69, 1., .31))
    filth = s.ramp(s.add(seam, s.mad(dust, .9, -.45)), .04, 1)
    col = s.scale(s.clay, s.ramp(dust, .36, .61, .89, 1.084))
    col = s.scale(col, veins)
    col = s.scale(col, s.ramp(grains, .26, .69, .73, 1.22))
    col = s.mix(s.mul(bevel, .18), col, linear('E6DECD'))
    col = s.mix(s.mul(filth, .416), col, linear('6A5C4C'))
    # Grey solution channels on the top interrupt its rim of reflected sky.
    crust = s.mul(s.ramp(seam,.33,1.1),s.ramp(dust,.265,.554,.24,.90))
    col = s.mix(crust,col,linear('716151'))
    col = s.mix(s.mul(flake, .63), col, linear('AA927A'))
    col = s.mix(s.mul(pits, .80), col, linear('463A2E'))
    norm = s.bump(veins, .0027, .61)
    norm = s.bump(s.sub(1, pits), .004, .74, norm)
    norm = s.bump(grains, .0019, .56, norm)
    return s.finish(col, s.ramp(dust, .26, .70, .62, .87), norm)



def bedding_mortar():
    s = Surface('bedding mortar')
    grit = s.noise(241, 2)
    pebble = s.noise(109, 3)
    crust = s.ramp(s.add(pebble, s.mad(grit, .5, -.25)), .59, .69)
    pits = s.ramp(grit, .374, .256)
    col = s.scale(s.clay, s.ramp(grit, .25, .75, .61, 1.14))
    col = s.mix(s.mul(crust, .71), col, linear('DDCFAB'))
    col = s.mix(s.mul(pits, .82), col, linear('34291D'))
    return s.finish(col, .89, s.bump(s.sub(crust, pits), .0022, .73))


def cap_joint(bed, p, x, front, top, tone, index):
    """Rake back and tool the cement between the seven sea-facing lengths
    at child height. The tiny lip holds grit until it wears through."""
    rng = random.Random(CAP_JOINT_SEED+index)
    rows = []
    low = H-CAP+.00016
    for u in (-.0067, -.0035, -.0009, .0028, .0067):
        z = top-.0026*bell(u/.003)
        v = front-.00198*bell((u+.0009)/.0035)
        profile = ((-T-LIP+.006, low), (-T-LIP+.006, z-.0043), (-T+.006, z-.0014),
                 (-T+.079, z), (-.069, z), (-.021, z), (v-.005, z), (v, z-.003),
                 (v+.0004, z-.014), (v, low+.014), (v, low))
        row = []
        for k, (y, h) in enumerate(profile):
            if 1 <= k <= 9:
                if k > 5: y += rng.uniform(-.0013, .0013)
                h += rng.uniform(-.0012, .0012)
            c = times(tone, rng.uniform(.74, 1.22))
            row.append(bed.pt(p(x+u, y, h), c))
        rows.append(row)
    bed.sweep(rows)


def coping():
    b = Batch()
    bed = Batch()
    rng = random.Random(COPING_SEED)
    for w, (_, _, length) in WALLS.items():
        p = local(w)
        lo = 0 if w in 'SN' else -T
        low = H-CAP
        bed.box((lo, length-lo, -T+.001, -.002, low-.005, low+.0012), linear('9B8F7B'), transform=p)
        br = coping_breaks(w)
        # The east and west caps pass the end of the long runs. A short
        # return of lime between their edge and each sawn end closes the
        # bed, just below the tops and recessed behind the drip.
        if w in 'SN':
            for x in (br[0], br[-1]):
                bed.box((x-.0061, x+.0061, -T-LIP+.003, LIP-.006,
                         low+.001, H-.0067), linear('9D8D79'), transform=p)
        for k, x in enumerate(br[1:-1], 1):
            tone = linear('726458' if k in RUNS[w] else 'A49780')
            front = LIP-rng.uniform(.002, .006)
            height = H-rng.uniform(.004, .011)
            if w == 'S' and k in TOOLED_JOINTS:
                cap_joint(bed, p, x, front, height, tone, k)
            else:
                bed.box((x-.0067, x+.0067, -T-LIP+.006, front, low+.00003, height), tone, transform=p)
        for i, (x, y) in enumerate(zip(br, br[1:])):
            stone = random.Random(STONE_SEED+20*'SENW'.index(w)+i)
            du, dv = stone.uniform(.033, .196), stone.uniform(.07, .51)
            col = times(linear('D1C8B9'), rng.uniform(.845, 1.103))
            hl, hr = H+rng.uniform(-.0038, .0032), H+rng.uniform(-.0038, .0032)
            cut = (w, i) in BROKEN_CAPS
            chip = rng.uniform(.16, .74)
            # Two clean cuts set between full lengths. Their joints obey the
            # same pitch as the drainage mask at the top of the stucco.
            left = x+(rng.uniform(.003, .0057) if i > 0 else .0021)
            right = y-(rng.uniform(.003, .0057) if i < len(br)-2 else .0021)
            count = 10 if w in 'SE' else 4
            sections = [0, .004]+[(k+rng.uniform(-.22, .22))/count for k in range(1, count)]+[.996, 1]
            if w=='S' and i < 12 or w=='E' and 3<=i<=9:
                sections += [.017, .034, .969, .987]
                sections.sort()
            wear = random.Random(STONE_SEED+516+20*'SENW'.index(w)+i)
            bl,brad = wear.uniform(.002,.010),wear.uniform(.002,.009)
            # Leaking ends are more rounded. Dissolution also eats into the
            # lower edge in a few places along the overhang.
            runout = wear.uniform(.15,.82)
            erosion = wear.uniform(.0012,.0051)
            if (w,i)==('S',10): chip=.267
            extent = rng.uniform(.037, .094)
            if cut:
                sections = sorted(sections+[chip+extent*k/6 for k in range(-6, 7)])
            rows = []
            for t in sections:
                s = left+(right-left)*t
                arris = bell((min(t, 1-t))/.0025)
                # A broken strip of the inside edge, through the vertical face.
                f = 0.
                if cut and abs(t-chip) < extent:
                    f = rng.uniform(.64, 1.11)*(1-(abs(t-chip)/extent)**1.76)
                gouge = f*rng.uniform(.017, .030)
                seam = max(bell((s-x)/.040), bell((y-s)/.040))
                if (i in RUNS[w] and t < .5) or (i+1 in RUNS[w] and t > .5):
                    seam *= 1.54
                else: seam *= .64
                rounding = bl*bell(t/.023)+brad*bell((1-t)/.026)
                loss = erosion*bell((t-runout)/.12)*wear.uniform(.43,1.34)
                inner = LIP-rng.uniform(.00002, .0018)-arris*.002-.22*rounding-.25*loss
                outer = -T-LIP+arris*.002
                high = hl*(1-t)+hr*t+rng.uniform(-.0011, .0011)-arris*.0016
                base = low+arris*.0012
                # A few millimetres of the exposed nosing have gone at the
                # ends. Leave the bed at its surveyed level beneath the slab.
                recess = rounding+wear.uniform(.00025,.0022)
                front = high-recess*.50
                foot = base+loss+.39*rounding
                prof = [(outer+.004, base, 0),
                      (outer, base+.003, 0), (outer, high-.007, 0),
                      (outer+.004, high-.0038, 1),
                      (inner-.044, high-.00039, 0),
                      (inner-.007-gouge-recess*.73, front, 1),
                      (inner-.002-gouge*.68-recess*.39, front-.0016-gouge*.27, 1),
                      (inner, max(foot+.006,front-.006-gouge-recess*.61), 1),
                      (inner, foot+.003, .4), (inner-.0025-.38*loss, foot, .3),
                      (inner-.007, base, 0), (inner-.009, base+.002, 0),
                      (inner-.011, base, 0)]
                row = []
                for j, (v, z, e) in enumerate(prof):
                    station = s+arris*stone.uniform(-.00092, .00092)
                    edge = seam*stone.uniform(.85, 1.08)
                    coords = (du+(station-x)/1.2, dv+(v+T+z-low)/1.2)
                    row.append(b.pt(p(station, v, z), col, (edge, e, f if j in (5, 6, 7) else 0), coords))
                rows.append(row)
            b.sweep(rows)
    b.emit('copings', [limestone()], uv=True)
    bed.emit('bedding', [bedding_mortar()])


def polar(r, a, z):
    return (B.TREE[0]+r*cos(a), B.TREE[1]+r*sin(a), Z+z)


def register_top(r, a, height, nz, joint=False):
    if nz < .56 or height < RH-.028:
        return height
    x, y = r*cos(a), r*sin(a)
    d2 = min((x-u)**2+(y-v)**2 for u, v in BEARINGS)
    if d2 >= .0036:
        return height
    k = clamp((.060-sqrt(d2))/.039)*clamp((nz-.56)/.306)
    target = RH+(.00003 if joint else .00013)
    return height+(target-height)*k*k*(3-2*k)


# The blocks are pressed around a curved mould. Dimensions in metres in from
# outermost radius, and up from the floor. The first ledge is the foot, the
# second a drip under a rolled lip. The soil is just below the inner bullnose.
PROFILE = (
 (.140, -.0014), (.019, -.0014), (.013, .002), (.010, .007), (.010, .031),
 (.012, .036), (.019, .042), (.026, .046), (.027, .051), (.026, .058),
 (.025, .084), (.024, .125), (.022, .171), (.021, .209), (.020, .264),
 (.020, .312), (.019, .356), (.018, .402), (.018, .424),
 (.019, .431), (.022, .434), (.022, .438), (.019, .441), (.012, .443), (.008, .445), (.004, .449),
 (.001, .464), (.000, .483), (.000, .503), (.0005, .511), (.001, .517), (.0017, .523),
 (.003, .527), (.0045, .531), (.007, .535), (.010, .538), (.013, .541), (.017, .544), (.021, .546),
 (.026, .548), (.031, .549), (.038, .5495), (.045, .550), (.064, .550), (.092, .549),
 (.111, .548), (.125, .545), (.133, .540), (.138, .532),
 (.140, .522), (.140, .506), (.140, .435), (.140, .04))
def mould():
    profile = [(R-dr*TW/.14, z*RH/.55) for dr, z in PROFILE]
    points = []
    length = 0.
    for k, (r, z) in enumerate(profile):
        left, right = profile[k-1], profile[(k+1)%len(profile)]
        if k: length += hypot(r-left[0], z-left[1])
        def tangent(a, b):
            u, v = b[0]-a[0], b[1]-a[1]
            d = hypot(u, v)
            return u/d, v/d
        nx, ny = lerp(tangent(left, (r, z)), tangent((r, z), right), .5)
        d = max(.001, hypot(nx, ny))
        points.append((r, z, ny/d, -nx/d, length))
    return points


def fired_clay():
    s = Surface('cotto fatto a mano')
    seams, chip, tide = s.age
    x, y, z = s.split(s.pos)
    x, y, z = s.sub(x, B.TREE[0]), s.sub(y, B.TREE[1]), s.sub(z, Z)
    baked = s.image('red_plaster_weathered', 'color')
    drag = s.image('red_plaster_weathered', 'disp')
    col = s.scale(s.clay, s.ramp(baked, .075, .281, .5, 1.58))
    down = s.vec('MULTIPLY', s.pos, (1, 1, .41))
    coarse = s.noise(8.4, 5, down)
    saltgrain = s.noise(39, 4, rough=.73)
    grain = s.noise(420, 2, rough=.74)
    vertical = s.noise(27, 4, down)
    # Drawing wet clay along the mould leaves grooves. Top and body are
    # rubbed in different directions. The mould's underside traps grime.
    rubbed = s.noise(31, 3, s.vec('MULTIPLY', s.uv, (1.3, 7.8, .7)), .59)
    col = s.scale(col, s.ramp(rubbed, .26, .7, .765, 1.165))
    under = s.math('ABSOLUTE', s.sub(z, RH-.113))
    col = s.scale(col, s.ramp(under, .001, .018, .58, 1.))
    # Tides of old irrigation, with a dry evaporating boundary above darker clay.
    height = s.add(z, s.add(s.mad(coarse, .28, -.14), s.mad(saltgrain, .081, -.0405)))
    damp = s.ramp(height, .205, .025)
    dark = s.scale(col, (.37, .45, .43))
    col = s.mix(damp, col, dark)
    col = s.mix(s.mul(damp, s.ramp(vertical, .54, .66)), col, linear('514233'))
    # Salts wick up the joints and dry in patches. Use a second, independent
    # map of crumbling plaster as a resist to break up the four tide lines.
    mineral = s.image('worn_mossy_plasterwall', 'color',
                    s.vec('MULTIPLY', s.uv, (1.6, 1.34, 1)))
    bare = s.ramp(mineral, .38, .07)
    level = s.math('ABSOLUTE', s.sub(height, tide))
    band = s.ramp(level, .037, .001)
    salt = s.add(s.mul(coarse, .52), s.add(s.mul(vertical, .22), s.mul(saltgrain, .26)))
    salt = s.add(salt, s.mad(grain, .18, -.09))
    salt = s.add(salt, s.add(s.mul(band, .084), s.mul(seams, .073)))
    salt = s.add(salt, s.mad(bare, .143, -.06))
    salt = s.add(salt, s.mul(s.ramp(z, .14, .33), .012))
    bloom = s.ramp(salt, .59, .717, 0, .88)
    # A thinner edge dries last when the irrigation has crept up the wall.
    # Each of the four old water levels has a dry rim and a darker stain
    # just below it. Where the clay is less porous the rim dies away.
    capillary = s.add(z, s.add(s.mad(coarse, .161, -.0805), s.mad(saltgrain, .054, -.027)))
    current = s.sub(s.add(capillary, s.mad(grain, .019, -.0095)), tide)
    boundary = s.math('ABSOLUTE', current)
    seep = s.ramp(s.add(bare, s.mul(vertical, .94)), .47, 1.137, 0, .85)
    rim = s.mul(seep, s.ramp(boundary, .0153, .0037))
    below = s.mul(s.ramp(current, -.001, -.016), s.ramp(current, -.074, -.009))
    col = s.scale(col, s.mad(s.mul(below, seep), -.36, 1.))
    bloom = s.math('MAXIMUM', bloom, s.mul(rim, s.ramp(grain, .34, .69, .11, .684)))
    bloom = s.mul(bloom, s.ramp(z, RH, RH-.04, .54, 1.))
    # Earth and lime caught in the small channels under the lip. Long, thin
    # traces only where an old overflow has come across the outer shoulder.
    wash = s.attr('wick').outputs['Fac']
    warp = s.noise(81, 3, s.vec('MULTIPLY', s.pos, (1, 1, .25)))
    lace = s.add(s.mul(wash, s.ramp(vertical, .23, .66, .4, 1.36)),
                 s.add(s.mad(warp, .52, -.26), s.mad(grain, .4, -.2)))
    damp_run = s.ramp(lace, .21, .81)
    col = s.scale(col, s.mad(damp_run, -.32, 1.))
    halo = s.ramp(s.math('ABSOLUTE', s.sub(lace, .40)), .152, .023)
    residue = s.mul(s.mul(halo, s.ramp(saltgrain, .46, .63, .11, .81)), s.ramp(wash, .08, .5))
    bloom = s.math('MAXIMUM', bloom, residue)
    chalk = s.scale(linear('DAC7B2'), s.ramp(grain, .22, .74, .59, 1.16))
    col = s.mix(bloom, col, chalk)
    # Moist mineral line just above the earth on the inside of the ring.
    radius = s.vec('LENGTH', s.node('CombineXYZ', x, y, 0).outputs[0], None).node.outputs[1]
    inside = s.ramp(radius, R-TW+.035, R-TW+.002)
    toe = s.mul(inside, s.ramp(s.mad(saltgrain, .052, z), B.SOIL_Z-Z+.059, B.SOIL_Z-Z+.023))
    col = s.mix(toe, col, linear('47352A'))
    # Grog, pinholes and pale fragments of aggregate in the burnt surfaces.
    cells = s.node('TexVoronoi')
    s.set(cells.inputs['Vector'], s.pos)
    s.set(cells.inputs['Scale'], 84.)
    distance = cells.outputs['Distance']
    pits = s.ramp(s.add(distance, s.mad(grain, .265, -.1325)), .205, .080)
    pits = s.mul(pits, s.ramp(saltgrain, .32, .55, .09, .97))
    # Abraded areas lose the fine inclusions first. Leave quieter patches
    # between the clumps of coarse grog on the outside of the roll.
    pits = s.mul(pits, s.ramp(coarse,.348,.516,.22,1.07))
    sand = s.mul(pits, s.ramp(s.split(cells.outputs['Color'])[0], .774, .835))
    # Under a knocked-off flake, the less oxidized heart still shows the
    # coarser particles. Small pits in the new break catch dark grit.
    fresh = s.ramp(s.add(chip,s.mad(grain,.41,-.205)), .141, .36, 0, .88)
    fresh = s.mul(fresh, s.ramp(chip,.044,.129))
    shards = s.add(s.mul(saltgrain, .65), s.mul(grain, .35))
    stone = s.ramp(shards, .36, .65, .38, 1.33)
    core = s.mix(s.ramp(saltgrain,.466,.582),linear('CD734B'),linear('F4AE76'))
    col = s.mix(fresh, col, s.scale(core, stone))
    pits = s.mul(pits, s.mad(chip, -.12, 1.))
    col = s.scale(col, s.ramp(grain, .23, .64, .68, 1.15))
    col = s.mix(s.mul(pits, .79), col, linear('4A2D1E'))
    col = s.mix(s.mul(sand, .86), col, linear('EBCDAA'))
    # Wash from the pointing trowel has bonded to the grog in places.
    near = s.attr('pointing').outputs['Fac']
    wiped = s.add(near, s.add(s.mad(grain, .79, -.395), s.mad(saltgrain, 1.38, -.69)))
    wiped = s.mul(s.ramp(wiped, .37, .82, 0, .96), s.ramp(near, .04, .30))
    grit = s.scale(linear('B6A48B'), s.ramp(grain, .24, .65, .27, 1.34))
    col = s.mix(wiped, col, grit)
    # A matte, porous body and slightly burnished top.
    polish = s.mul(s.ramp(z, RH-.064, RH-.010), s.ramp(coarse, .37, .58, .028, .14))
    rough = s.sub(s.ramp(vertical, .31, .70, .605, .84), polish)
    # Bare porous clay scatters more diffusely where the slip has burnt off.
    # Leave the grazing glint on the rubbed parts of the roll.
    slip = s.ramp(s.split(s.clay)[0], .16, .412)
    s.set(s.bs.inputs['Specular IOR Level'],s.mad(slip,.254,.218))
    rough = s.add(rough,s.mad(slip,-.086,.086))
    rough = s.add(rough, s.mul(bloom, .14))
    # Fresh break in the lip scatters light through its coarser interior.
    rough = s.add(rough, s.mul(chip, .245))
    norm = s.bump(drag, .0045, .75)
    norm = s.bump(s.mul(chip, shards), .0041, .79, norm)
    norm = s.bump(rubbed, .00133, .55, norm)
    norm = s.bump(wiped, .0024, .71, norm)
    norm = s.bump(bloom, .0018, .68, norm)
    norm = s.bump(grain, .0011, .64, norm)
    norm = s.bump(s.sub(sand, pits), .0023, .65, norm)
    return s.finish(col, rough, norm)


def radial_mortar():
    s = Surface('pumice and lime')
    edge, groove, fresh = s.age
    z = s.sub(s.split(s.pos)[2], Z)
    f = s.noise(41, 4)
    grains = s.noise(239, 3)
    holes = s.ramp(grains, .404, .301)
    col = s.scale(s.clay, s.ramp(f, .24, .73, .56, 1.36))
    col = s.scale(col, s.ramp(z, .013, .52, .48, 1))
    soot = s.add(s.mul(edge, .28), s.mul(groove, .24))
    col = s.scale(col, s.mad(soot, -1., 1.))
    scour = s.mul(s.ramp(f, .52, .675), fresh)
    col = s.mix(s.mul(scour, .49), col, linear('D3C4AB'))
    col = s.scale(col, s.ramp(grains, .22, .71, .52, 1.35))
    col = s.mix(s.mul(holes, .7), col, linear('51382C'))
    norm = s.bump(grains, .0025, .77, s.bump(f, .0022))
    return s.finish(col, .84, s.bump(holes, -.0016, .55, norm))


def fractured_edge(i, t, r, z, angle, rng):
    """Intersect the rolled corner with an oblique, broken plane."""
    if i not in LIP_CHIPS or z < RH-.082 or r < R-.080: return 0.
    along = (t-LIP_CHIPS[i])*angle*R
    axial, depth, nx = {2: (.035, .031, .77), 4: (.027, .027, .51), 7: (.021, .022, .70)}[i]
    nz = sqrt(1-nx*nx)
    transverse = (r-R)*nx+(z-RH)*nz
    skew = (1.08 if along < 0 else .79)
    raw = depth+transverse-.017*abs(along/axial)**1.53*skew
    # A secondary fracture axis cuts a step into the break on the near rim.
    # The stepped plane rejoins the feathered edge on the outer face.
    across = (r-R)*nz-(z-RH)*nx
    if i == 2:
        ledge = min(.0027+.39*(along+.026),.0041-.57*(along-.021))
        raw = min(depth+transverse+.053*along,
                  raw*.52+.48*(ledge+.17*across))
        ridge = .0049*clamp(1-abs(across+.44*along-.012)/.007)
        nick = .0071*bell((along-.016)/.016)*bell((across-.028)/.019)
        raw += nick-ridge
        raw -= .0024*clamp((across-.78*along-.007)/.008)
    elif i == 4:
        # The blow beside the joint prised out a flat, tapering flake.
        # Two short planes arrest it on the left and along the shoulder.
        u = along+.54*across
        raw = min(depth+transverse+.20*along,
                  .71*(u+.023), .42*(.030-u), .36*(.019-across))
        raw -= .0039*bell((across-.44*along+.007)/.004)
    return max(0., raw+rng.uniform(-.0017, .0017))


def feather(z, i, flank):
    """Wash of lime left by pointing. Returns a width on the face in m."""
    r = 1. if i in REPOINT else .38
    h = .60 if flank < 0 else 1.
    lower = bell((z-.12)/.049)
    ledge = bell((z-.431)/.036)
    run = bell((z-.321)/.051)
    foot = bell((z-.041)/.056)
    cap = bell((z-.508-.015*flank)/.028)
    return (.009+.031*ledge+.024*lower+.024*run+.008*foot+.02*cap)*h*r


def irrigation(i, t, z, r):
    if i not in (1, 2, 3, 4) or z < .112:
        return 0.
    # Pour points measured along individual blocks. A spreading shoulder,
    # forked drop paths and little uninterrupted runoff below the drip bead.
    u = t*R*STEP
    start, end = {1: (.435, .34), 2: (.193, .23), 3: (.084, .14), 4: (.361, .29)}[i]
    d = u-start-.006*sin(26*z+i)-.005*cos(39*z+i)
    # The old pour curled around the raised parts of the shoulder. Fade
    # the twin track before reaching the earth side of the rim.
    across = clamp((R-r-.009)/.099)*clamp((z-.49)/.045)
    d += across*(.029*cos(i*3)+.014*sin(4.7*across+i))
    head = bell(d/.047)*clamp((z-.435)/.076)
    run = bell(d/.014)*clamp((z-end)/.080)+.67*bell((d+.025)/.007)*clamp((z-end-.155)/.078)
    return clamp(head*.39+run*(.89-.64*across))*clamp((r-R+.14)/.045)*(1.-.73*across)


def slant(i, z, flank):
    """Wear confined to the exposed vertical arrises of the old joint."""
    if i == ODD_BLOCK and flank > 0:
        return .0039*bell((z-.355)/.039)+.0017*bell((z-.193)/.075)
    if i not in REPOINT or not (.053 < z < .417): return 0.
    return .0053*bell((z-.31)/.030) if flank > 0 else .0033*bell((z-.12)/.044)


def exposed_tow(mortar, centre):
    """A few ends of dry fibre caught in the old lime on the soil side.
    Bend each centreline segment about the previous one so a gust cannot
    pull the roots across the pointing or increase the length of the fibre.
    The frays are part of the existing mortar mesh."""
    from mathutils import Vector, Matrix
    deltas = {}
    for offset, radius, tone, guide in (
        (.31,.00058,'B58A4E',[(0,0,-2),(-2,0,19),(-14,3,14),(-23,9,14)]),
        (0.,.00065,'D0A564',[(0,0,-3),(0,-1,18),(-15,-4,29),(-30,-11,17)]),
        (-.16,.00036,'BAA675',[(0,0,-2),(0,-2,11),(-4,-7,16),(-14,-9,20)]),
    ):
        origin = Vector(mortar.v[centre[45]])
        origin = origin.lerp(Vector(mortar.v[centre[44 if offset>0 else 46]]),abs(offset))
        p, q, r, s = (Vector(t)*.001 for t in guide)
        prev = p
        a = b = origin+p
        last = None
        for j in range(16):
            t = j/15.
            u = 1.-t
            v = p*u**3+3*q*t*u*u+3*r*t*t*u+s*t**3
            tangent = ((q-p)*u*u+2*(r-q)*u*t+(s-r)*t*t).normalized()
            flex = clamp((t-.16)*2.55)
            a = a+Matrix.Rotation(-.208*flex,3,'Y')@(v-prev)
            b = b+Matrix.Rotation(.142*flex,3,'Z')@(v-prev)
            prev = v
            axis = Vector((0,1,.11)).cross(tangent).normalized()
            across = tangent.cross(axis)
            thick = radius*(1.-.93*t**2.6)
            c = lerp(linear('4F3827'), linear(tone), clamp(t*2.4))
            ring = []
            for side in range(5):
                phi = side*2*pi/5+t*1.9
                tip = origin+v+thick*(axis*cos(phi)+across*sin(phi)*.66)
                k = mortar.pt(tuple(tip), c)
                ring.append(k)
                deltas[k] = (a-(origin+v), b-(origin+v))
            if last is None: mortar.face(reversed(ring), 1)
            else: mortar.sides(last, ring, 1, True)
            last = ring
        mortar.face(last, 1)
    return deltas


def animate_tow(ob, deltas):
    ob.shape_key_add(name=PFX+'at rest')
    key = ob.data.shape_keys
    key.name = PFX+'fray'
    # A continuous irregular breeze from the east. Two responses with a
    # slight lag at the tips. The film clock includes both shutter handles.
    rng = random.Random(POINTING_SEED+141)
    pulse = []
    g = -24
    while g < 741:
        pulse.append((g, rng.uniform(-.45, 1.), rng.uniform(-1.,1.)))
        g += rng.choice((3,4,6,7,9,11))
    for i, label in enumerate(('drift','twist')):
        flex = ob.shape_key_add(name=PFX+label, from_mix=False)
        flex.slider_min = -1.
        for k, delta in deltas.items(): flex.data[k].co += delta[i]
        for f, g in B.frames():
            flex.value = B.at(pulse, g-i*1.56)[i]
            flex.keyframe_insert('value', frame=f)
        flex.value = 0.
    key.animation_data.action.name = PFX+'east wind'
    B.linear(key)


def point_planter(clay, ends, joints, form):
    """Bridge the irregular angular limits of each pair of neighbours.
    Edges buried in clay, a slightly cupped, weathered centre. At two
    joints the new pointing comes forward and laps over the rolled lip."""
    grout = Batch()
    for i, (left, _) in enumerate(joints[:-1]):
        fresh = i in REPOINT
        mortar = linear('B19E8A' if fresh else '897362')
        rng = random.Random(POINTING_SEED+i)
        p = rng.random()*pi*2
        depth = .00135 if fresh else rng.uniform(.0039, .0067)
        rows = []
        # Last row of previous block and first of next. Use their actual
        # positions to preserve the variation in width left by the mould.
        bounds = []
        for low, high in zip(ends[i-1][1], ends[i][0]):
            def theta(q):
                x, y, _ = clay.v[q]
                a = math.atan2(y-B.TREE[1], x-B.TREE[0])
                return left+(a-left+pi)%(2*pi)-pi
            bounds.append((theta(low), theta(high)))
        arris = (-.94, -.58, -.32, 0, .32, .58, .94) if fresh else (-.79, -.4, 0, .39, .77)
        for t in arris:
            row = []
            for k, (r, z, nr, nz, arc) in enumerate(form):
                u, v = bounds[k]
                a = (u+v)*.5+t*(v-u)+rng.uniform(-.00039, .00039)
                # Edge fillet tucks into the joint. The bottom of the trough
                # shows pits and coarse aggregate where water has run.
                tuck = clamp((abs(t)-.54)/.31)
                trough = bell((t+.05)/.298)
                q = depth+.00165*trough+rng.uniform(-.001, .001)+.00115*sin(arc*62+p)
                if fresh:
                    q -= .0024*bell((z-.431)/.025)+.00163*bell((z-.12)/.045)
                    q += tuck*.0039
                else:
                    q += tuck*.001+.0027*bell((z-.195-.13*cos(i))/.037)
                    # A remnant of old pointing on the paler block catches
                    # light between two stretches of deeply eroded cement.
                    if i == ODD_BLOCK and nr > .28:
                        q -= .0034*bell((z-.355)/.069)
                # Keep the mortar bed down on the tiles and close the
                # joints against the earth, right up to the fill line.
                rr = r-nr*q
                if r <= R-TW+.00005 and z <= B.SOIL_Z-Z+.008: rr = R-TW-.00008
                zz = z-nz*q*clamp((z-.002)/.012)
                if i == 3:
                    zz = register_top(rr, a, zz, nz, True)-tuck*.0017*max(0, nz)
                row.append(grout.pt(polar(rr, a, max(-.0014, zz)), mortar,
                                    (tuck, trough, 1 if fresh else 0)))
            rows.append(row)
        grout.sweep(rows, smooth=True)
        if i == 2:
            fray = exposed_tow(grout, rows[len(rows)//2])
    ob = grout.emit('planter joints', [radial_mortar(), basic('tow', .8)])
    animate_tow(ob, fray)


def planter():
    clay = Batch()
    clay.extra['pointing'] = []
    clay.extra['wick'] = []
    ends = []
    rng = random.Random(RING_SEED)
    form = mould()
    # Each seam has one centre and gap shared by both arrises and the grout.
    joints = [(RING_START+i*STEP+rng.uniform(-.003, .003), rng.uniform(.0085, .014))
            for i in range(RING_N)]
    joints.append((joints[0][0]+2*pi, joints[0][1]))
    for i, ((left, l_gap), (right, r_gap)) in enumerate(zip(joints, joints[1:])):
        rng = random.Random(BLOCK_SEED+BLOCK_STRIDE*i)
        ease = right-left
        p = rng.random()*pi*2
        tint = linear('C67E63') if i == ODD_BLOCK else lerp(linear('A55540'), linear('C77450'), rng.uniform(.16, .86))
        col = times(tint, rng.uniform(.88, 1.09))
        settlement = rng.uniform(-.0029, .0018)
        shoulder = rng.uniform(-.0016, .0003)
        tide = rng.uniform(.098, .331) if i in TIDE else -.16
        rows = []
        # Sample densely in the rounded turns at the joint and in the chips.
        steps = MOLD_STEPS[0] if i in DETAILED_BLOCKS else MOLD_STEPS[1]
        ts = [0, .004, .012, .023]+[k/steps for k in range(2, steps-1)]+[.977, .988, .996, 1]
        if i == 0:
            ts = sorted(ts+[(19+k*.5)/steps for k in (-9, -7, -5, -3, -1)])
        if i in LIP_CHIPS:
            center = LIP_CHIPS[i]
            step, half = (.0041, 17) if i == 2 else (.0065, 10)
            local = [center+k*step for k in range(-half, half+1)]
            ts = sorted([t for t in ts if all(abs(t-u) > .004 for u in local)]+local)
        for t in ts:
            dist = min(t, 1-t)*ease*R
            bevel = .00435*max(0., 1.-dist/.008)**2
            edge = bell(dist/.042)
            flank = 1 if t < .5 else -1
            joint = (i if t < .5 else (i+1)%RING_N)
            row = []
            for k, (r, z, nr, nz, arc) in enumerate(form):
                # The joint is wider at the exposed outside.
                axis = left+ease*t+(.5*l_gap*(1-t)-.5*r_gap*t)/R
                a = axis+.0018*edge*(.68*sin(arc*58+p)+.32*sin(arc*131-p))
                a += edge*rng.uniform(-.00067, .00067)
                if dist < .10 and nr > .28:
                    a += flank*slant(joint, z, flank)*bell(dist/.026)/R
                thickness = (.00078*sin(t*7+p+z*11)+.00037*sin(t*19+z*36-p))
                thickness += rng.uniform(-.00029, .00029)-bevel*rng.uniform(.71, 1.30)
                # The upper arris lost some of its roundness under a wooden
                # rib. Small thumb hollows interrupt the glancing highlight.
                if z > .46:
                    curve = .00082*sin(t*27+p)+.00044*sin(t*57+z*83-p)
                    drag = .0024*bell((t-.48-.19*cos(i))/.089)*bell((r-R+.017)/.019)
                    thickness += (curve-drag)*clamp((z-.46)/.060)
                # Three discrete spalls, cut into the silhouette of the lip.
                cut = fractured_edge(i, t, r, z, ease, rng)
                thickness -= cut
                zz = z+settlement*max(0, z/RH)+nz*thickness
                rr = r+nr*thickness+shoulder*max(0, nr)
                zz = register_top(rr, a, zz, nz)
                if z < 0: zz = z
                # The inside registers against the soil cylinder. Do not
                # let the irregular bevel or kiln shrinkage open a gap here.
                if r <= R-TW+.001:
                    rr = R-TW-.00001
                    a = axis
                age = (edge, min(1, cut*95.), tide)
                uv = (i*.341+t*.30, arc*.72+.38*sin(i*6))
                if dist < .093:
                    width = feather(z, joint, flank)
                    width *= 1.+.37*sin(arc*79+joint)+.24*sin(arc*223+joint*2.7)
                    dust = bell(dist/width)*(.98 if joint in REPOINT else .64)
                else: dust = 0.
                clay.extra['pointing'].append(dust)
                clay.extra['wick'].append(irrigation(i, t, z, r))
                fired = col
                if i == 0:
                    # Flame flashing on the exposed shoulder of one kiln
                    # load. This stays put on the east arc all year.
                    dark = bell((t-.453+.074*cos(26*z))/.392)*clamp((z-.23)/.21)
                    fired = lerp(col, linear('723423'), dark*.89)
                row.append(clay.pt(polar(rr, a, zz), fired, age, uv))
            rows.append(row)
        clay.sweep(rows, smooth=True)
        ends.append((rows[0], rows[-1]))
    clay.emit('planter', [fired_clay()], uv=True)
    point_planter(clay, ends, joints, form)


def build():
    Surface._pics.clear()
    B.collection('ROOF')
    marks = paving_marks()
    deck(marks)
    paving(marks)
    aggregate()
    grates()
    walls()
    lime_cracks()
    coping()
    planter()
    Surface._pics.clear()
