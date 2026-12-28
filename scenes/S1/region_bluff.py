"""BLUFF • Outcrop in the quarry, field of view S1.

The front of the old quarry runs along base.SCARP, facing north. The
river face looks east. Heights in the head study are measured up from
base.HEAD. All distances use metres. Each family is one mesh. Colour is
linear, carried by vertices in BLUFF_Marl and modulated by the material.

Start with HEAD_RINGS and CAP_PLAN to change the silhouette. RIVER is the
survey of the cliff edge. CHAMBERS and HOUSES describe the western step.
Positions of rubble below the openings and at the river come from ray
tests against the final surfaces, so build the supports first. No drivers
or animation are required.
"""
from os import environ as _film_env
from math import sin, cos, pi, exp, floor
from pathlib import Path
from random import Random
from mathutils import noise
from mathutils.bvhtree import BVHTree
import bpy
import base

# Scatter streams are local. The house layouts and debris can be edited independently.
SEED = 95713
WALL_SEED = SEED + 4
PLATE_SEED = SEED + 70
BANK_SEED = SEED + 34
QUARRY_SEED = SEED + 6
JAMB_SEED = SEED + 120
ROOF_SEED = SEED + 14
FILL_SEED = SEED + 42
DRIFT_SEED = SEED + 48
SCREE_SEED = SEED + 77
STONE_TEXTURE_SEED = 32

# Sampling densities and piece counts. Counts in the survey tables below
# come from the individual sites.
HX, HY, HZ = base.HEAD
LIP_W, LIP_E = base.SCARP
Y_MIN, Y_MAX = -539.9, -408.2
HEAD_SIDES = 96
HEAD_PITCH = .23
SHOULDER_SIDES = 100
RIVER_RANGES = ((Y_MIN, -526, 31), (-526, -461, 279), (-461, Y_MAX, 132))
BANK_INTERVALS = 323
QUARRY_INTERVALS = 812
DRIFT_INTERVALS = 522
N_BEDS = 7
N_CHUNKS = 65
N_CHIP_CLUSTERS = 29
N_CLUSTER_CHIPS = 6
N_TOE_PLATES = 14
N_BANK_CHIPS = 586  # trial sites, reject where the toe is buried
N_QUARRY_CHIPS = 379
N_DOOR_DEBRIS = 6
N_DOOR_CHIPS = 14
ROOF_SPALLS = (17, 14, 9, 23)
WORKED_JAMBS = (0, 2, 3, 5, 6, 8, 10, 11)
TOE_PATCHES = ((-524, -20), (-511, -22.1), (-504, -20.8), (-492, -20.3))
# Last little falls at the high-water mark. Northing, spread, number
# of plates and the largest plausible width along the toe in metres.
FOOT_FALLS = ((-516.2, 4.2, 12, 1.86), (-505.2, 2.9, 8, 1.56),
              (-497.1, 4.9, 17, 2.18), (-489.4, 3.1, 16, 2.37),
              (-480.3, 2.54, 9, 1.17), (-472.8, 4.73, 16, 2.27),
              (-463.7, 4.1, 9, 1.92))

# x, width, depth to the lintel, depth to the threshold from local rim
CHAMBERS = (
    (-211, 1.95, 3.6, 6.8), (-202, 1.45, 4.1, 6.9), (-195, 2.15, 3.8, 6.7),
    (-147, 1.8, 4.1, 7.45), (-117, 1.5, 3.3, 6.4), (-107, 1.95, 3.5, 6.8),
    (-96, 2.35, 3.4, 6.95), (-57, 1.9, 4.3, 7.0), (-11, 1.6, 4.2, 7.2),
    (2, 2.05, 3.95, 7.25), (30, 1.7, 3.6, 6.6), (39, 2.2, 3.5, 6.45))
CHOKED = (2, 5, 9)
# x, setback, length along quarry, breadth, height, missing coping locations
HOUSES = ((-195, 7.8, 14.6, 8.8, 2.13, ((4, 7),)),
          (-106, 4.6, 8.5, 4.8, 1.38, ((0, 3),)),
          (-82, 13.6, 15.1, 10.3, 3.14, ((1, 3), (7, 9))),
          (-57, 5.5, 10.7, 6.8, 1.75, ((5, 7),)))
FAULTS = ((-172, .63), (-89, -.52), (-20, .42), (57, -.61), (77, .33))
SLUMPS = ((-230, 11), (-183, 12), (-134, 7), (-74, 16), (-31, 11),
          (17.8, 11.75), (65, 11.8), (80, 7), (91, 4))
# Additional talus thickness, skew and reach of the debris apron.
FANS = ((.83, -.77, .38), (2.88, .52, 1.55), (1.53, -.8, .61),
        (3.96, .37, 2.16), (2.04, .52, 1.11), (5.38, -1.07, 2.59),
        (2.9, .27, 1.68), (1.16, .82, .38), (1.9, -.74, .72))
# Centre at the mouth, lean, depth and width of each wash.
WASHES = ((-179, -.32, .99, 1.25), (-78, .56, 1.21, 1.67),
          (16, -.63, .88, 1.61), (67, .42, .79, 1.27))
# Slump centres where rubble is exposed. Index, number of clasts, mean breadth.
CLASTS = ((1, 16, .78), (3, 33, .81), (5, 59, .89), (6, 26, .71))
# (Y, Z, lean, depth) at partings in the bedding
SPLITS = ((-520, -11, .22, .92), (-506, -8, .03, 2.03), (-499, -16, -.15, 1.13),
          (-490, -6, .18, 1.66), (-484, -11, .07, 1), (-464, -11, .19, 1.7), (-441, -10, -.13, 1.41))
CAVES = ((-515, 2), (-497, 4), (-475, 3))
# (Y, start height, length, half-width) of the iron washes
RUNNELS = ((-519, -4, 14, .87), (-506, -3.8, 17, 1.39), (-503.3, -5.5, 7.1, .72),
           (-501.4, -6.4, 5.6, .51), (-491, -2.7, 10.4, 1.7), (-486, -12, 9, 1),
           (-474, -7.2, 8, 1.02), (-450, -5.3, 6, 1.5), (-434, -5, 12, .94))

# Linear mineral and sediment colours, warm white to oxidised brown.
ROCK = (.48, .337, .203)
DUST = (.51, .344, .18)
CHALK = (.586, .461, .309)
CRUST = (.33, .202, .112)
BED = ((.495, .362, .229), (.395, .258, .138), (.532, .399, .257),
       (.476, .33, .202), (.365, .24, .139), (.505, .367, .22), (.433, .317, .215))
lerp, ease = base.mix, base.ease


def blend(a, b, t):
    return tuple(lerp(u, v, t) for u, v in zip(a, b))


def tint(c, f):
    return (c[0]*f, c[1]*f, c[2]*f)


def n(x, y, z=4.89):
    return noise.noise((x, y, z), noise_basis='PERLIN_NEW')


def spot(x, r):
    return max(0, 1-abs(x/r))**2


def plain(name):
    mat = bpy.data.materials.new('BLUFF_'+name)
    mat.use_nodes = True
    return mat


def surface(mat, strength=0.):
    tree = mat.node_tree
    link = tree.links.new
    shader = next(v for v in tree.nodes if v.type == 'BSDF_PRINCIPLED')
    shader.location = (2320, 240)
    shader.inputs['Specular IOR Level'].default_value = .22
    next(v for v in tree.nodes if v.type == 'OUTPUT_MATERIAL').location = (2610, 240)
    def node(t, x, y):
        v = tree.nodes.new('ShaderNode'+t)
        v.location = (x, y)
        return v
    col = node('VertexColor', 1250, 680)
    col.layer_name = 'BLUFF_Marl'
    inter = node('MixRGB', 1720, 515)
    inter.blend_type = 'MULTIPLY'
    link(col.outputs[0], inter.inputs[1])
    if strength:
        # On flat ledges an accumulation of pale silt fills the pits. Leave
        # the inclined and vertical faces free to expose the fractured grain.
        geo = node('NewGeometry', 870, -530)
        z = node('SeparateXYZ', 1080, -530)
        link(geo.outputs['Normal'], z.inputs[0])
        dust = node('MapRange', 1260, -315)
        for i, v in enumerate((.58, .97, strength, .105)):
            dust.inputs[1+i].default_value = v
        link(z.outputs['Z'], dust.inputs[0])
        link(dust.outputs[0], inter.inputs[0])
        relief = next(v for v in tree.nodes if v.type == 'BUMP')
        relief.location = (1690, 30)
        relief_amount = node('Math', 1490, -214)
        relief_amount.operation = 'MULTIPLY'
        relief_amount.inputs[1].default_value = relief.inputs['Strength'].default_value/strength
        link(dust.outputs[0], relief_amount.inputs[0])
        link(relief_amount.outputs[0], relief.inputs['Strength'])
        link(shader.inputs[0].links[0].from_socket, inter.inputs[2])
    else:
        tc = node('NewGeometry', 50, 0)
        mottling = node('TexNoise', 400, 300)
        link(tc.outputs[0], mottling.inputs[0])
        mottling.inputs['Scale'].default_value = 1.24
        mottling.inputs['Detail'].default_value = 4
        mottling.inputs['Roughness'].default_value = .69
        bp = node('Bump', 1360, 0)
        bp.inputs['Distance'].default_value = .062
        bp.inputs['Strength'].default_value = .75
        link(mottling.outputs[0], bp.inputs['Height'])
        link(bp.outputs[0], shader.inputs['Normal'])
        for to, low, high in ((inter.inputs[2], .70, 1.25), (shader.inputs['Roughness'], .94, .68)):
            mr = node('MapRange', 910, 500 if low == .70 else 50)
            for k, v in enumerate((.26, .74, low, high)):
                mr.inputs[k+1].default_value = v
            link(mottling.outputs[0], mr.inputs[0])
            link(mr.outputs[0], to)
        inter.inputs[0].default_value = 1.
    # Keep even the whitest fresh chips below perfect reflection. The
    # lower half of the response stays linear on the old brown surfaces.
    roll = node('RGBCurve', 1940, 660)
    roll.label = 'Chalk reflectance'
    roll.mapping.extend = 'HORIZONTAL'
    curve = roll.mapping.curves[3]
    curve.points[-1].location = (1, .865)
    for p in ((.38, .38), (.56, .56), (.68, .678), (.87, .812), (.97, .861)):
        curve.points.new(*p)
    roll.mapping.update()
    link(inter.outputs[0], roll.inputs['Color'])
    link(roll.outputs['Color'], shader.inputs['Base Color'])
    return mat


def paint_limestone():
    return surface(plain('Pitted_chalk'))


def sediment(name):
    import assets
    loaded = set(bpy.data.images)
    # Keep some of the native iron and manganese colour on the open
    # faces. Restrict long scale shifts to avoid mottling the whole cliff.
    mat = assets.pbr('BLUFF_Nummulitic_limestone', name, seed=STONE_TEXTURE_SEED, break_tiling=.93,
                   scale_m=3.05, value=4.91, saturation=.051, ao=.45, variation=.16,
                   rough_add=.091, bump_strength=.88, relief_mm=118)
    # The photographed joint shouldn't print as another regular course
    # across the face. Cross it with the natural beds on both projections.
    mp = next(node for node in mat.node_tree.nodes if node.type == 'MAPPING')
    mp.inputs['Rotation'].default_value = (.34, .221, .053)
    for im in set(bpy.data.images)-loaded:
        im.name = 'BLUFF_'+name+'_'+im.name
    return surface(mat, .82)


class Stone:
    """One mesh per family. Rows and free pieces share a colour attribute."""
    def __init__(self):
        self.v, self.f, self.c, self.smooth = [], [], [], []

    def point(self, p, c):
        self.v.append(p)
        self.c.extend((*c, 1.))
        return len(self.v)-1

    def face(self, indices, smooth=False):
        self.f.append(indices)
        self.smooth.append(smooth)

    def band(self, a, b, wrap=False, reverse=False, smooth=False):
        for i in range(0 if wrap else 1, len(a)):
            q = (a[i-1], b[i-1], b[i], a[i])
            self.face(q[::-1] if reverse else q, smooth)

    def finish(self, name, mat, sharp=None):
        name = 'BLUFF_'+name
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        att = me.color_attributes.new(name='BLUFF_Marl', type='FLOAT_COLOR', domain='POINT')
        att.data.foreach_set('color', self.c)
        me.polygons.foreach_set('use_smooth', self.smooth)
        if sharp:
            me.set_sharp_from_angle(angle=sharp)
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.data.collections['BLUFF'].objects.link(ob)
        return ob

# Contours running from due east, over the north cheek, to due west.
# Heights, west and east limits, halfbreadth, proportion of the flared cap,
# darkness of the eroded bed. The first sample sets the tangent at the
# root. The actual profile starts on the survey pin, inside the shoulder.
HEAD_RINGS = (
    (-2.8, -4.87, 4.63, 4.08, 0, .85), (0, -4.75, 4.79, 4.34, 0, 1),
    (.55, -4.86, 4.65, 4.18, 0, 1.09), (1.24, -4.45, 4.41, 4.12, 0, .97),
    (1.49, -4.29, 4.16, 3.90, 0, .8), (1.63, -4.30, 4.21, 3.87, 0, .85),
    (1.88, -4.34, 4.36, 4.08, 0, 1.08), (2.39, -4.04, 4.1, 3.83, 0, 1),
    (3.12, -3.89, 3.61, 3.65, 0, .9), (3.51, -3.66, 3.21, 3.35, 0, .77),
    (3.73, -3.83, 3.58, 3.62, 0, .92), (4.44, -3.82, 3.45, 3.46, 0, 1.07),
    (4.95, -3.97, 3.01, 3.65, 0, .98), (5.26, -3.63, 2.77, 3.36, .1, .78),
    (5.55, -3.77, 2.82, 3.48, .13, 1), (5.9, -3.98, 2.84, 3.49, .16, .99),
    (6.65, -3.87, 2.36, 3.27, .18, .98), (7.14, -3.61, 2.11, 3.01, .19, .87),
    (7.36, -3.72, 2.13, 2.95, .24, .95), (7.85, -3.54, 1.98, 2.79, .26, .82),
    (8.24, -3.55, 1.87, 2.73, .29, .73), (8.52, -3.42, 1.96, 2.66, .31, .57),
    (8.74, -3.46, 2.12, 2.71, .35, .74), (9.22, -3.47, 2.41, 2.92, .43, .68),
    (9.42, -3.51, 2.86, 3.07, .57, .62), (9.58, -3.54, 4.13, 3.16, .8, .77),
    (9.81, -3.74, 4.67, 3.32, .97, .94), (10.18, -3.96, 4.78, 3.42, 1, .97),
    (10.53, -4.61, 4.62, 4.21, 1, .96), (10.76, -5.01, 4.76, 4.57, 1, 1.07),
    (11.44, -4.98, 4.67, 4.51, 1, .99), (12.43, -4.53, 4.45, 4.31, 1, 1),
    (13.14, -4.09, 4.54, 4.01, 1, .97), (13.82, -3.72, 4.12, 3.8, 1, .89),
    (14.1, -3.5, 4.17, 3.69, 1, .91), (14.51, -3.25, 4.63, 3.6, 1, 1),
    (15.36, -2.69, 4.47, 3.26, 1, 1.01), (15.91, -2.1, 4.38, 3.04, 1, .99),
    (16.35, -1.54, 4.25, 2.96, .97, 1.01), (16.63, -.93, 3.87, 2.72, .88, 1.1),
    (16.8, -.53, 2.86, 2.18, .41, .95),
    (16.87, .17, 2.31, 1.24, .24, .86), (16.94, .96, 1.45, .29, 0, .84))
# A broad plane at the eastern end and a triangular fracture on the north.
# Cross-section below follows x fractions and y/r, east to west.
CAP_PLAN = ((1, 0), (.998, .237), (.981, .399), (.935, .487), (.81, .559), (.718, .575),
          (.662, .603), (.646, .734), (.621, .962), (.56, 1), (.426, .98),
          (.258, .927), (.101, .869), (.022, .738), (.005, .381), (0, 0))


def head(mat):
    """One eroded shell, from a broad plug through a soft throat to a hard cap."""
    s = Stone()
    section = base._profile(HEAD_RINGS)
    samples = (i*HEAD_PITCH for i in range(1, floor(base.HEAD_SIZE[2]/HEAD_PITCH)+1))
    levels = [a[0] for a in HEAD_RINGS if a[0] >= 0]
    levels.extend(k for k in samples if min(abs(h[0]-k) for h in HEAD_RINGS) > .112)
    levels.sort()
    prev = None
    for h in levels:
        row = []
        a, b, r, m, k = section(h)
        for i in range(HEAD_SIDES):
            t = min(i, HEAD_SIDES-i)*(30./HEAD_SIDES)
            side = 1 if i <= HEAD_SIDES/2 else -1
            j = min(14, int(t))
            u, v = blend(CAP_PLAN[j], CAP_PLAN[j+1], t-j)
            # The overhang thins and crumbles away up to the crown.
            w = ease((h-6)/4)*ease((17-h)/3)
            # One exposed plate on the northern cheek. On the far side
            # the same stratum has shed its corner lower down.
            v -= .057*ease((h-11.5)/4)*spot(t-8.6, 2.35)
            v += .093*ease((h-13.45)/2)*spot(t-6, 2.31)
            U, V = blend((.5+.5*cos(pi*t/15),sin(pi*t/15)), (u, v), m)
            x = lerp(a, b, U)
            y = V*r*side
            z = h+(.229-.43*U)*w
            # Laminae fall gently towards the southeast.
            z += .027*y-.038*x
            neck = ease((h-.7)/2.3)*ease((10-h)/1.85)
            # A persistent joint slopes under the north cheek. Erosion follows
            # its western lip down through the ledges and into the shoulder.
            joint = x+.235*(h-5)+1.39+.34*n(.62*x, .53*y, .36*h)
            foot = neck*ease((7.25-h)/3.2)
            z += neck*(.06*y-.035*x+.19*n(x*.39, y*.27, h*.312))
            z += .11*n(x*.52, y*.51, h*.26)+.041*n(x*1.9, y*1.9, h*.7)
            hard = ease((h-8.74)/1.74)
            crown = ease((h-14)/2.7)
            # Detached chunks on either edge of the old cap.
            flute = max(0, 1-abs(n(x*.82, y*.97, h*.32)) * 4)
            gouge = .72*ease(1-abs(t-2.51+.26*(h-14))/1.43)*ease((h-14.2)/1.6)*(1 if side > 0 else .15)
            gouge += .93*ease(1-abs(t-9.8)/1.83)*spot(h-10.91, 1.71)*(.85 if side > 0 else 1)
            z -= (.79*gouge+.16*flute)*crown
            z += crown*(.06*x-.054*y)
            # Bedding in the denser rock is close and weathered in small patches.
            skin = n(x*.467, y*.591, h*.65)
            score = n(.31*x, .36*y, 3.1*(h-.125*x+.025*y))
            # Two sandy lenses in the denser cap. The weaker
            # parting daylights obliquely above the overhanging rear lip.
            rill = ease(1-abs(h-.19*x+.105*skin-13.31)/.245)*ease((t-5)/4)
            flaw = ease(1-abs(h+.035*x+.078*skin-10.71)/.186)*ease((8-t)/4)
            cleft = ease(1-abs(t-6.24+.112*(h-12)+.29*skin)/1.06)*ease((16.75-h)/1.8)
            loss = max(0, .57*n(x*1.25, y*1.33, h*1.12)-.14)
            # The east plane has been planed off by exposure. Preserve
            # broad faces between fractures instead of scalloping every bed.
            f = .125*skin+.053*score+.076*n(x*2.5, y*2.5, h*2.6)
            f *= 1-hard*.51
            f -= (.066*flute+.161*rill+.081*flaw+gouge+loss+.365*cleft)*hard
            # A spalled corner crosses the inclined seam. The upper hard
            # beds are worn back to a nearly planar slab towards the east.
            spall = ease(1-abs(t-3.4-.33*(h-13.4)+.17*skin)/1.72)
            spall *= ease((h-11.9)/1.24)*ease((14.9-h)/.54) if side>0 else 0.
            f -= .54*spall
            # Old joint cutting diagonally across the top, with a missing
            # sliver just short of the back corner. Continue the cleavage
            # on the underside as a short notch in silhouette.
            split = ease(1-abs(x+1.52-.31*y-.46*(h-14)+.21*skin)/.51)
            split *= ease((h-11.75)/2.59)*ease((y-.25)/2)
            notch = ease(1-abs(h-12.38+.087*y+.12*skin)/.4)*ease((-x-2.8)/1.35)
            f -= .47*split+.42*notch
            z -= .37*split
            f += .079*n(x*.65, y*.73, h*.19)
            flute_base = spot(joint, .99)*ease(y*.77)+.81*spot(y-.6+.13*h, 1.04)*ease(x*.87)
            # The harder basal crust protects buttresses from wind.
            buttress = 1.13*ease((-x+1.42)/3.62)
            buttress += .54*spot(joint-1.73, 2.15)*ease(y*.68)-.15
            sapping = neck*(.54*flute_base+.42*spot(y-1.68-.1*h, 1.44)*ease(x/2))
            weathered = neck*n(x*.38, y*.35, .192*h)
            f += foot*buttress+.4*weathered-.99*sapping
            rib = ease(1-abs(h-.088*x+.06*y-6.33+.13*skin)/.42)*neck
            f -= .24*rib*ease((y+1.9)/3.6)
            # A wedge of harder limestone bridges two of the beds on the
            # north side, left standing where the throat has scaled away.
            butt = ease((y-1.16)/1.2)*ease(1-abs(x+.48-.19*(h-6))/1.46)
            f += .85*butt*ease((10.71-h)/1.1)*ease((h-2.84)/2.15)
            f += neck*.33*ease((y+.74)/2.36)*ease((9.9-h)/3.47)
            taper = ease((16.99-h)/.57)
            x += (f*cos(pi*t/15)+.059*n(x, y*.65, h*.17))*taper
            y += (f*sin(pi*t/15)*side+.067*n(x*.76, y*.48, h*.23+23))*taper
            planed = hard*ease((h-9.85)/.74)*ease((16.1-h)/.87)*ease((7.9-t)/3.6)
            x += planed*(4.48-b)*(.74-.41*ease((y+1.27)/2.62)) + .09*planed*skin
            # The exposed eastern end lies along a shallow oblique joint.
            # Most of it has fallen away up high, with one ledge left.
            east = hard*ease((7.62-t)/3.42)
            arris = ease((h-13.76)/.48)*ease((15.33-h)/.69)
            x += east*(.203*arris-.136*(h-11.3))
            x += .11*neck*ease((x+.17)/1.7)
            c = blend((.536, .404, .258), (.305, .182, .101), hard)
            patina = .21*skin+.112*score-.4*rill-.21*flaw-.46*cleft*hard-.3*spall
            # Cross-bedding appears on the broken ends of the upper block.
            upper = hard*ease((t-5.2)/4)
            lamina = n(x*.072, 1.46*(z-x*.25+y*.044+.062*skin), 1.9)
            patina += .67*upper*lamina
            patina -= hard*(flute*.11+loss*.33)
            patina += .25*weathered-.48*sapping-.061*neck
            patina -= .53*split+.29*notch+.26*rib
            patina -= .23*hard*cleft*ease((13.78-h)/1.56)
            c = blend(c, (.396, .294, .217), .59*neck*ease((3.25-x)/3.7))
            c = blend(c, (.37, .245, .138), .47*ease((h-5.8)/2)*ease((9.8-h)/.9))
            c = blend(c, CHALK, .72*min(1, gouge+loss))
            c = tint(c, k*max(.21,1+patina))
            z = lerp(h, z, ease(h/.91))
            row.append(s.point((x, y, z),c))
        if prev:
            s.band(prev, row, True, True, True)
        else:
            s.face(row[::-1])
        prev = row
    s.face(prev)
    # Exact surveyed dimensions for the finished eroded shell, including chips.
    mn = list(map(min, zip(*s.v)))
    mx = list(map(max, zip(*s.v)))
    def place(x, y, z):
        return (base.HEAD_SIZE[0]*((x-mn[0])/(mx[0]-mn[0])-.5),
                base.HEAD_SIZE[1]*((y-mn[1])/(mx[1]-mn[1])-.5),
                base.HEAD_SIZE[2]*z/mx[2])
    s.v = [place(*p) for p in s.v]
    # Keep the origin on the survey pin for inspection and downstream edits.
    ob = s.finish('Head', mat, sharp=.78)
    ob.location = base.HEAD


def spur(mat):
    """Scalloped foot of the spur. A lower lip survives mostly in the west."""
    s = Stone()
    prev = None
    for z, extent, k in ((-10.5, 1.32, .65), (-7.7, 1.21, .81), (-6.31, 1.18, .93),
                       (-5.05, 1.04, .74), (-4.6, 1.11, .92), (-2.6, 1.12, 1.05),
                       (-2.15, 1.02, .79), (-.18, .97, .98), (.55, .99, 1),
                       (1.21, .96, 1.12), (1.45, .87, .84), (1.81, .81, .68),
                       (1.98, .819, .85), (2.32, .848, 1.03), (2.64, .79, 1),
                       (2.92, .71, 1.03), (3.39, .593, .9), (3.92, .49, .96),
                       (4.78, .42, .95), (4.95, .29, .91)):
        row = []
        for i in range(SHOULDER_SIDES):
            a = 2*pi*i/SHOULDER_SIDES
            x = cos(a)*(7.1 if cos(a) > 0 else 9.3)
            y = sin(a)*(6.68 if sin(a) > 0 else 6.37)
            channel = spot(x+2.34-.37*z+.36*n(z, y), 1.1)
            shelf = extent+.054*n(x*.42, y*.42, z*1.81)+.071*n(x*.36, y*.36, z*.3)
            shelf -= .174*channel
            shelf += .145*n(x*.183, y*.187, z*.194)*ease((4.8-z)/2.7)
            shelf -= .112*spot(y-1.55, 2.21)*ease(x/3)
            shelf -= .113*ease(y/3)*ease((x-2)/4)
            u = x*shelf-.3+.31*n(x*.615, y*.73, z*.46)
            v = y*shelf-.57+.32*n(.835*x, y*.77, z*.38)+.6*ease(-z/6)
            height = z-.046*v-.057*u+.44*n(x*.29, y*.29, z*.41)+.168*n(x, y, z)
            height += .22*n(x*.39, y*.36, z*.72)
            c = tint(ROCK, k*(1+.39*n(x, y, z)-.47*channel))
            row.append(s.point((HX+u, HY+v, HZ+height),c))
        if prev:
            s.band(prev, row, True, True, True)
        else:
            s.face(row[::-1])
        prev = row
    s.face(prev)
    s.finish('Shoulder', mat, sharp=.69)

# Sections of the river-side spur, y, top front x, height, toe x.
# The river has breached the soft upper members on either side of the
# stony point. The shelves sink back into desert_z across the gullies.
RIVER = base._profile((
    (Y_MIN, 63, -4.4, 89), (-535, 73, -3.7, 99), (-529, 84, -3, 104),
    (-524, 89, -2.2, 106), (-515, 101, -2.52, 109), (-510, 104.4, -2.25, 111),
    (-505, 103, -2.99, 111), (-499, 107.5, -1.74, 113), (-496, 108.3, -1.55, 113),
    (-490, 106.4, -3.94, 114), (-483, 110.9, -3.56, 115), (-481, 111.3, -3.81, 116),
    (-473, 106, -5.14, 116), (-466, 109.1, -5.33, 118),
    (-457, 103, -7.12, 119), (-451, 99, -6.48, 116), (-443, 101, -4.76, 116.5),
    (-435, 97, -4.71, 115), (-429, 91, -3.87, 116.5), (-419, 87, -2.05, 111),
    (Y_MAX, 67, -2, 95)))
# Relative depth through the exposure, projection in m and weathering.
# Adjacent beds share a contact, but their response to weathering differs.
# The middle hard bank and the lower reef each need five extra stations.
BREAKS = (0, .103, .25, .323, .536, .619, .836, 1)
EXPOSURES = (
    # Short top crust with a shallow hollow under the lower rim.
    ((0,-.72,.95),(.12,.15,1.04),(.23,.45,1.13),(.53,.51,1.01),
     (.72,.64,1.06),(.86,.53,.97),(.925,.24,.79),(.97,-.35,.74)),
    # Decomposed buff limestone. A sandy slope leads to hard pale plates.
    ((0,-.55,.82),(.16,-.61,.88),(.34,-.41,.99),(.52,-.11,1.02),
     (.63,.17,1.1),(.7,.07,.93),(.75,-.3,.78),(.91,.07,.96)),
    ((0,.45,1.03),(.092,.92,1.08),(.21,1.17,1.12),(.33,1.03,.95),
     (.46,.87,.83),(.59,.99,1.03),(.84,1.07,1.01),(.94,.82,.9)),
    # Larger blocks with a parting just above the base.
    ((0,-.31,.77),(.056,-.18,.88),(.13,.05,.98),(.22,.24,1.06),
     (.31,.28,1),(.46,.36,1),(.57,.43,1.04),(.66,.35,.94),
     (.71,.13,.79),(.76,.6,1.1),(.83,.89,1.07),(.92,.74,.94),(.96,.38,.85)),
    # A dark, very friable seam. Scoured through in three places.
    ((0,-.42,.75),(.09,-.68,.77),(.21,-.85,.8),(.46,-.86,.9),
     (.62,-.69,.88),(.75,-.51,.93),(.86,-.18,.97),(.94,.08,1.01)),
    # Massive unit with a narrow middle ledge, buried towards the north.
    ((0,.5,1),(.05,.83,1.06),(.17,.76,.99),(.3,.52,.98),(.41,.42,.96),
     (.465,.17,.83),(.51,.08,.79),(.55,.71,1.1),(.65,.81,1.01),
     (.73,.66,.93),(.82,.58,1),(.89,.33,.98),(.956,.06,.97)),
    ((0,-.15,.93),(.097,.07,.99),(.2,.18,1.04),(.32,-.08,.89),
     (.53,.26,1),(.745,.69,1.04),(.89,.75,.97),(.957,.49,.91)))


def flake(u, v, seed):
    """Distance to the fracture edge. Same offset inside one detached flake."""
    dist, pt = noise.voronoi((u, v, seed))
    return ease(1-(dist[1]-dist[0])/.16), n(*pt[0])


def stain_and_crack(y, z):
    # Mineral wash starts at the joints but can be interrupted by a hard bed.
    notch = rust = 0.
    for f, h, angle, depth in SPLITS:
        if abs(y-f) < 5:
            f += angle*(z-h)+.53*n(y*.31, z*.57)
            notch = max(notch, depth*ease(1-abs(y-f)/(.75+depth*.29))*ease((12-abs(z-h))/5))
    for f, h, run, w in RUNNELS:
        if abs(y-f) < 4 and h-run < z < h:
            t = (h-z)/run
            f += .55*n(f, z*.26)+.33*n(f*.15, z*.91)
            deposit = ease(t*6)*ease(2.15*(1-t))*(.82+.53*n(y*.6, z*.63))
            branch = ease(1-abs(y-f-w*(.26+1.03*t))/(.39*w))
            veil = ease(1-abs(y-f)/(w*(.93+.5*t)))
            rust = max(rust, min(1, deposit*(veil+.64*branch)))
    return rust, notch


def river_cliff(mat, sand):
    """Loft beds from south to north and compress their toes inside the seam."""
    s = Stone()
    rng = Random(WALL_SEED)
    last = None
    # Tight spacing around the bank directly below the head, looser in sand.
    ys = [lerp(start, end, (i+rng.uniform(-.21, .21)*(i > 0))/count) for start, end, count in
        RIVER_RANGES for i in range(count)]+[Y_MAX]
    for y in ys:
        peak, high, toe = RIVER(y)
        fade = ease((y-Y_MIN)/10)*ease((Y_MAX-y)/17)
        # Wider debris bench on the north side. Allow dry slopes to cut
        # through the bedding beyond the deepest part of the quarry.
        front = ease((y+528)/11)*ease((-415-y)/12)
        erosion = 1.48*ease((y+457)/7)
        peak += front*(2.42+.44*erosion)-4.6*(1-fade)
        toe += front*(3.92+1.35*erosion)-6*(1-fade)
        relief = 2.5*n(y*.087, 5.3)+1.51*n(y*.248, 2.34)
        top = high+.67*n(y*.185, 6.7)+.34*n(y*.59, 5.8)
        # Track one dipping bed across multiple spurs. Its surface is
        # visible intermittently because the gullies interrupt the lip.
        dip = .048*(y-HY)-.054*(peak-107)
        dip = max(-2.4,min(1.62,dip))
        throw = .39*ease((y+506.35)/.63)-.64*ease((y+484.47)/.74)
        deep = -.34+.56*n(y*.066, 16.49)
        friable = ease(.58+1.37*n(y*.125, 45.4))
        row = []
        def put(x, z, c):
            if len(row) == 3:
                x = max(x, s.v[row[-1]][0]+.13)
            outer = min(base.seam_x(y)-.27, 123.70)
            if x > outer-1.62:
                x = outer-1.62*exp(-(x+1.62-outer)/1.62)
            row.append(s.point((x, y, z),c))
        inner = peak-10
        put(inner, min(top-1.4, base.desert_z(inner, y)-1.18), DUST)
        put(peak-6, top-.69+.62*n(y*.21, 3.5), DUST)
        put(peak-2.64+.54*relief, top-.28+.46*n(y*.26, 8.1), ROCK)
        for b,profile in enumerate(EXPOSURES):
            prominence = .84+.67*n(y*.101, b*1.27)+.31*n(y*.38, b*5.7)
            spall = ease(.63+1.18*n(y*.077, b*2.35))
            under = sum(ease(1-abs(y-p)/7.5) for p, j in CAVES if j == b)
            for q, offset, k in profile:
                d = lerp(BREAKS[b], BREAKS[b+1], q)
                # The top is sculpted by exposure. Below it the planes
                # run relatively straight. Ease the toe into alluvium.
                contact = (1-d)*ease(d/.29)
                z = lerp(top,-26.82,d)+contact*(.61*(-3.1-top)+dip+throw+deep)
                z += .52*n(y*.042, 7*d)+.19*n(y*.34, 6*d)+.128*n(y*.81, 9*d)
                z += q*.084*n(y*1.39, d*8)+rng.uniform(-.044,.044)
                if len(row) > 3:
                    z = min(z, s.v[row[-1]][2]-.038)
                x = lerp(peak, toe, d)
                # Upper beds disappear to the south. Lower ones continue across.
                x += ease((-510-y)/14)*3.72*ease(3.8*d)
                x += erosion*ease(d/.2)*ease((.93-d)/.22)
                x += relief*(1-.68*d)+1.21*n(y*.104, z*.141)
                x += spall*(.55*n(y*.43, z*.62)+.33*n(y*1.26, z*1.75))
                # Joint faces step on two scales. A soft member beneath the
                # resistant seam is deeply washed out in three places.
                edge, plate = flake(.19*y+.062*n(z, y*.31)+.034*z, (z-dip)*.33, 3.85)
                detail, slab = flake(.77*y, z*1.34+.17*n(z*.45, y), 8.5)
                x += offset*prominence+under*(1.1-2.63*ease((q-.49)/.47))
                x += plate*(.61+.52*friable)-edge*.35+(slab*.46-detail*.24)*(.23+spall)
                x -= .76*ease((n(y*.257, z*.19)+.08)*2)*ease((z+21)/3)*ease((-z-2)/4)
                stain, fracture = stain_and_crack(y, z)
                # Small buttresses preserve the exposure through two former
                # breaches where the grade rises under the shelf face.
                x += ease((z+24)/4)*ease((-z-11)/4)*(
                    1.41*ease(1-abs(y+490.1)/6.5)+
                    1.95*ease(1-abs(y+473.6)/6.8))
                # A short rib of the middle bed projects into the sand
                # gully above the palms, then retreats at the foot.
                x += 1.49*ease(1-abs(y+455.83)/5.6)*ease((z+16.45)/3)*ease((-z-6.61)/3)
                x -= 1.81*ease((-z-16)/6)*ease((-494-y)/8)
                x -= fracture
                # Selective erosion along the weaker streaks in the thick beds.
                vein = n(.28*y, 3.36*(z-.054*y), 15.82)
                thin = ease(1.13*n(.251*y, z*.136)+.53)
                crack = thin*ease(1-abs(vein+.176)/.238)
                x -= crack*(.067+.267*spall)
                # Pale on broken arrises. Patina accumulates on old surfaces
                # and at the bottom, replacing the chalk with a grey tone.
                c = blend(BED[b], (.248, .193, .144), .71*ease((-z-14)/10))
                c = blend(c, (.25, .097, .039), stain)
                # The flood leaves dull silt in pockets in the low reef.
                wet = ease((-z-23.23+.68*n(y*.31,z*.76))/2.61)
                c = blend(c, (.148,.122,.096), .71*wet)
                c = blend(c, CHALK, .57*max(0, (slab+plate)*.72))
                patina = .31*n(y*.117, z*.31)+.19*n(y*.46, z*1.34)-.23*fracture
                patina += .23*plate-.28*edge-.21*detail
                patina += .24*vein-.37*crack
                put(x, z, tint(c, .906*k*max(.29, 1+patina)))
        put(toe-2, -27.85, DUST)
        if last:
            s.band(last, row, reverse=True, smooth=True)
        last = row
    s.finish('River_shelves', mat, sharp=.64)

    bank_failures(s, mat)
    river_foot(s, sand, mat)


def shard(s, rng, centre, dims, yaw, tilt, stone, sides=6):
    """Sub-angular plate of chipped bedrock. Colour breaks at the fresh cut."""
    x, y, z = centre
    a, b, h = (v*.5 for v in dims)
    ax, ay = cos(yaw), sin(yaw)
    end = []
    for j in range(sides):
        phi = 2*pi*(j+rng.uniform(-.2, .2))/sides
        r = rng.uniform(.77, 1.21)
        end.append((a*cos(phi)*r, b*sin(phi)*r))
    old = None
    dx, dy = rng.uniform(-.2, .2)*a, rng.uniform(-.15, .15)*b
    cross = rng.uniform(-.13, .13)
    for lev, f, k in ((-1, .88, .63), (.23, 1, .95), (1, .69, 1.16)):
        row = []
        for u, v in end:
            sx = u*(f+rng.uniform(-.13, .12))+dx*lev
            sy = v*(f+rng.uniform(-.125, .12))+dy*lev
            dz = h*(lev+rng.uniform(-.28, .23))+tilt*sx+cross*sy
            row.append(s.point((x+ax*sx-ay*sy, y+ay*sx+ax*sy, z+dz),tint(stone, k)))
        if old:
            s.band(old, row, True, True)
        else:
            s.face(row[::-1])
        old = row
    s.face(old)


def bank_failures(wall, mat):
    """Where vertical joints reach daylight, thin resistant lips survive.
    The seat of every projecting plate comes from the finished wall."""
    rng = Random(PLATE_SEED)
    s = Stone()
    bvh = BVHTree.FromPolygons(wall.v, wall.f)
    def attach(y, z, size, tilt, shade):
        here = bvh.ray_cast((140, y, z), (-1, 0, 0))[0]
        if not here or here.z < base.desert_z(here.x, y)-.24:
            return
        if here.x+size*.57 > min(base.seam_x(y)-.27, 123.67):
            return
        width = size*rng.uniform(.77, 1.05)
        depth = size*rng.uniform(.6, 1.15)
        height = size*rng.uniform(.26, .71)
        shard(s, rng, (here.x-.09*depth, y, z), (depth, width, height),
              rng.uniform(-.33, .27), tilt, tint(shade, rng.uniform(.59, .93)), 7)
    for j, (cy, cz, lean, depth) in enumerate(SPLITS):
        for part in (-1, 1):
            height = cz+rng.uniform(-2.3, 1.5)
            for tier in range(3+(j%3)):
                span = rng.uniform(2.25, 6.55)
                offset = .45
                while offset < span:
                    length = rng.uniform(.57, 2.42)
                    y = cy+part*(offset+.36*length)+lean*(height-cz)
                    z = height+.061*(y-cy)+rng.uniform(-.16, .16)
                    attach(y, z, length, rng.uniform(-.27, .13), BED[(j+tier)%N_BEDS])
                    offset += length*rng.uniform(.61, 1.12)
                height -= rng.uniform(.41, 1.02)
    save_rnd = rng.getstate()
    for cy, cz in TOE_PATCHES:
        for j in range(N_TOE_PLATES):
            y = cy+rng.uniform(-4.2, 3.34)
            attach(y, cz+rng.uniform(-1.8, .59), rng.uniform(.59, 2.13),
                   rng.uniform(-.28, .21), BED[6])
    rng.setstate(save_rnd)
    for j in range(N_CHIP_CLUSTERS):
        cy = rng.uniform(-522, -433)
        cz = RIVER(cy)[1]-rng.uniform(.25, 17.62)
        for k in range(N_CLUSTER_CHIPS):
            size = rng.uniform(.28, 1.44)
            attach(cy+rng.uniform(-3.2, 3.2), cz+rng.uniform(-.63, .74), size,
                   rng.uniform(-.2, .08), rng.choice(BED))
    # Three exposed ends of the upper ledge, long axis parallel to its
    # edge. Make a few thin, angular breaks above the shadow of the joint.
    for cy, spread, count in ((-514.8,3.69,9),(-500.6,4.4,14),(-485.7,2.4,7)):
        for i in range(count):
            y = cy+rng.triangular(-spread,spread,0.)
            z = RIVER(y)[1]-rng.uniform(.14,1.81)
            seat = bvh.ray_cast((140,y,z),(-1,0,0))[0]
            if not seat or seat.z < base.desert_z(seat.x,y)-.05:
                continue
            l = rng.uniform(.77,2.11)
            c = tint(rng.choice((BED[0], BED[3], CHALK)),rng.uniform(.69,.99))
            shard(s,rng,(seat.x-.13*l,y,seat.z),(l,l*rng.uniform(.47,.86),l*rng.uniform(.24,.48)),
                  rng.uniform(1.06,1.81),rng.uniform(-.21,.13),c,6)
    s.finish('Broken_lips', mat)


def river_foot(wall, sand, mat):
    """Seep-stained rock at the foot of the cliff, grading into the sand.
    The rock toe is narrowest under the head, broader under the palms."""
    s = Stone()
    prev = None
    for i in range(BANK_INTERVALS+1):
        y = lerp(-539.5, -418.5, i/BANK_INTERVALS)
        cut = min(123.62, base.seam_x(y)-.188)
        weight = ease((y+539.5)/9.5)*ease((-418.5-y)/11)
        debris = sum(ease(1-abs(y-f)/5.17) for f, _, _, _ in SPLITS)
        broader = ease((y+480)/19)
        south = ease((-y-521)/14)
        run = (5.36+2.53*debris+7.1*broader+3.83*south+.98*n(y*.15, 7.8))
        row = []
        for j, u in enumerate((0, .046, .096, .179, .294, .45, .623, .807, 1)):
            dx = u*run
            x = cut-dx
            grade = base.desert_z(x, y)
            skirt = ease((.96-u)/.37)*weight
            front = .34+.62*n(y*.62, 2.74)+.75*n(y*.16, 7.47)
            # Toward the north the buttress recedes from the bank. Reveal
            # sandy tongues between its fans as they turn into the dunes.
            north = ease((y+458)/19)
            front += north*(1.35+2.14*n(y*.147, 8.46)+1.25*n(y*.41, 6.37))
            gravel = skirt*ease((dx-front)/(.54+.69*north))
            grit = n(y*.51, dx*.91)
            width = 1.16+1.39*debris+1.21*n(y*.23, dx*.33)+.83*grit
            width += north*(1.14*n(y*.23, dx*.47)+.83*grit-.26)
            # Follow the sections at x. The plate is fully buried on all
            # edges and tapers out into dry sand above the last flood.
            z = grade-.43+width*gravel*ease((-grade-12)/4)
            z = max(z, base.seam_z(y)-.41+(.59+.19*debris+.18*grit)*dx*gravel)
            z = min(z, -14.23) if grade < -14.23 else grade-.45
            drape = ease((z+25.7)/4.7+.28*n(y, .5*dx))
            c = blend((.152, .119, .083), (.407, .293, .186), drape)
            c = blend(c, DUST, north*.55*(1-.71*debris))
            speckle = .22*n(y*1.23, dx*1.15)+.36*grit-.22*debris
            row.append(s.point((x, y, z),tint(c, 1+speckle)))
        if prev:
            s.band(prev, row, smooth=True)
        prev = row
    s.finish('Flood_foot', sand, sharp=.81)
    wash_gravel(wall, s, mat)


def wash_gravel(wall, drift, mat):
    """Wedged clasts occupy the narrow space below projecting beds.
    Test for exposed seats before drawing each plate."""
    rng = Random(BANK_SEED)
    face = BVHTree.FromPolygons(wall.v, wall.f)
    bench = BVHTree.FromPolygons(drift.v, drift.f)
    chips = Stone()
    for i in range(N_BANK_CHIPS):
        cy = rng.choice(SPLITS)[0] if i%4 else rng.choice((-533, -526, -513, -473, -446, -436))
        y = cy+rng.uniform(-5.68, 5.35)
        limit = min(base.seam_x(y)-.22, 123.75)
        south = ease((-y-521)/14)
        north = ease((y+485)/23)
        size = rng.uniform(.21, .89) if rng.random() < .82 else rng.uniform(.81, 1.95)
        width = 1.37+3.24*south+8.86*north
        x = limit-.74*size-(rng.random()**1.7)*width
        grade = base.desert_z(x, y)
        pos = bench.ray_cast((x, y, 5), (0, 0, -1))[0]
        z = max(grade, pos.z if pos else -28)
        lip = face.ray_cast((x, y, 5), (0, 0, -1))[0]
        if lip and lip.z > z+.45:
            continue
        if z > -14 or x+size > base.seam_x(y)-.24:
            continue
        wi = rng.uniform(.57, 1.28)
        height = rng.uniform(.45, .91)
        shade = blend((.235, .17, .119), rng.choice(BED), ease((z+26)/6))
        c = tint(shade, rng.uniform(.61, 1.21))
        shard(chips, rng, (x, y, z+.09*size), (size, wi*size, height*size),
              rng.uniform(-pi, pi), rng.uniform(-.58, .34), c, 5)
    chips.finish('Fluvial_breccia', mat)
    high_water(face, bench, mat)


def high_water(face, bench, mat):
    """Broken plates in separate pockets where there is room between
    the steep rock and the last wet sand. The longest axes follow the
    scarp. Seat the uphill edge of each stone, even on the steep fans."""
    pieces = Stone()
    rng = Random(BANK_SEED+29)
    for north, radius, count, width in FOOT_FALLS:
        for i in range(count):
            y = north + rng.triangular(-radius,radius,0.)
            outer = min(base.seam_x(y)-.28, 123.77)
            l = width * (.23+.77*rng.random()**1.56)
            w = l*rng.uniform(.42,.82)
            h = l*rng.uniform(.36,.86)
            x = outer-.63*w-rng.random()**1.37*2.36
            z = base.desert_z(x,y)
            for rock in (face,bench):
                hit = rock.ray_cast((x,y,5),(0,0,-1))[0]
                if hit:
                    z = max(z,hit.z)
            if z > -21.62:
                continue
            c = blend((.16,.118,.088),rng.choice(BED),.77*ease((z+26.66)/4.23))
            # Outside corners are checked against the live curved seam,
            # not just the x at the stone centre.
            stone = Stone()
            shard(stone,rng,(x,y,z+.12*h),(l,w,h),rng.uniform(.91,1.68),
                  rng.uniform(-.36,.29),tint(c,rng.uniform(.61,1.24)),5)
            if any(a > min(base.seam_x(b)-.19,123.84) for a,b,_ in stone.v):
                continue
            start = len(pieces.v)
            pieces.v.extend(stone.v)
            pieces.c.extend(stone.c)
            for face_ids in stone.f:
                pieces.face(tuple(v+start for v in face_ids))
    pieces.finish('High_water_plates',mat)

# Depth stations, projection from the survey line, patina.
QUARRY_PROFILE = ((-.1, -4, .94), (-.25, 1.2, 1), (-.18, 4.58, 1.01),
    (.124, 4.94, .98), (.61, 5.01, 1.03), (1.14, 4.92, 1), (1.36, 4.7, .82),
    (1.6, 4.53, .74), (1.94, 4.96, .93), (2.52, 5.26, 1.06),
    (2.87, 5.27, .98), (3.05, 5, .82), (3.25, 5.12, .99),
    (3.56, 5.56, 1), (4.36, 5.74, 1.1), (4.79, 5.63, .98),
    (5.03, 5.4, .82), (5.34, 5.67, .91), (6.21, 6.02, 1), (6.78, 6.03, 1),
    (7.18, 5.94, .92), (7.48, 6.21, .89), (8.27, 6.61, .91), (10.25, 7.3, .85))


def datum(x):
    return base.desert_z(x, base.scarp_y(x))

# Each court takes its line from the local quarry datum. Near a doorway
# the face has been scabbled back, the ground between keeps natural beds.
COURTS = ((-202, 15, .87), (-147, 7, .58), (-107, 15, .93),
        (-57, 8.6, .64), (-3, 14.5, .85), (34, 11.6, .86))


def scarp(mat):
    """Dress the surveyed step and leave open bays for the chamber reveals."""
    s = Stone()
    rng = Random(QUARRY_SEED)
    prev = None
    xs = [lerp(LIP_W[0]-16, LIP_E[0]+10, (i+rng.uniform(-.23, .23))/QUARRY_INTERVALS)
        for i in range(QUARRY_INTERVALS+1)]
    for x, w, _, _ in CHAMBERS:
        xs = [u for u in xs if abs(x-u) > w/2+.28]
        xs.extend((x-w/2, x+w/2))
    for x in sorted(xs):
        y0 = base.scarp_y(x)
        z0 = datum(min(x, HX))
        row = []
        center, width, lintel, floor = min(CHAMBERS, key=lambda door:abs(door[0]-x))
        cut = ease(1-(abs(center-x)-width/2-.34)/1.61)
        gap = abs(x-center-width/2) < .001
        root, breadth, clean = min(COURTS, key=lambda court:abs(court[0]-x))
        flat = clean*ease((breadth-abs(x-root))/3.8)
        wt = ease((x+263)/48)
        slump = sum(ease(1-abs(x-p)/r)*FANS[i][0] for i, (p, r) in enumerate(SLUMPS))
        fault = sum(ease((x-p+.37)/.74)*v for p, v in FAULTS)
        bulge = .82+1.47*n(x*.059, 13.72)+.63*n(x*.111, 24.6)-.46*slump
        lean = .09+n(x*.064, 45.41)*.39
        sag = ease((slump-.92)/1.22)
        # Quarry scars are broad. Dense shattering is confined to collapse
        # margins and runs of transverse joints. A crust extends above many
        # of the cut bays and disappears entirely in others.
        broken = ease(.36+1.23*n(x*.048, 3.64)+.29*slump)
        lip = ease(.47+1.31*n(x*.073, 1.06))
        chisels = .28*ease(1-7.9*abs(n(x*.345, 19.2)))+.22*n(x*.65, 22.03)
        exposed = ease(.57+1.43*n(x*.029, 8.49))
        rim = (.42+.67*lip)*n(x*.041, 4.32)
        slope = .46*n(x*.051, 22.46)
        dust = ease(.44+1.76*n(x*.069, 14.21))*ease(.48+.71*slump)
        for j, (d, out, k) in enumerate(QUARRY_PROFILE):
            # Fit breaks to the lintel and threshold. Uneven beds cross the
            # squared-off courts, the lowest one runs under the sand fill.
            if j < 13:
                aligned = d*lintel/3.56
            elif j <= 19:
                aligned = lerp(lintel, floor, (d-3.56)/(6.78-3.56))
            else:
                aligned = lerp(floor, 10.25, (d-6.78)/(10.25-6.78))
            chisel = cut*ease((d-.5)/2.56)
            u = lerp(d, aligned, chisel)
            bed = (0 if d < 1.35 else 1 if d < 1.8 else 2 if d < 3.21 else
                 3 if d < 5.1 else 4 if d < 5.37 else 5 if d < 7 else 6)
            # A fault cuts through several beds, minor spalls stop at the
            # nearest seam. On the rim a lost block takes the whole edge.
            crack = sum(ease(1-abs(x-p+.33*v*d+.25*n(x*.35,d*.46))/1.36) for p,v in FAULTS)
            edge, plate = flake(.13*x+.033*d, d*.346, 19.1)
            chip, block = flake(.69*x, d*1.14, 31.46)
            z = z0-u+fault+.32*n(x*.079, d*.26)+.15*n(x*.64, d*.5)
            z += plate*.18-.069*chip+rim*ease((5.56-d)/5)+slope*(d-2.91)*.42
            z -= (slump*.87+.83*crack)*ease((5.5-d)/5.8)
            if j == 0:
                z = z0-1.85
            if j > 1:
                # At oblique sun the eastern returns, worn flutes and new
                # chips do most of the work. Preserve areas of big quiet rock.
                # Several harder layers disappear laterally in the soft
                # marl. At dressed bays, a flatter hacked plane replaces
                # the projecting edges. Vary the ledge by bed, not by face.
                ledge = ease(.44+1.48*n(x*.065,1.025*bed,3.56))
                ledge *= 1-.65*flat
                q = lerp(4.62+.246*d,out,.19+.86*ledge)+bulge+lean*(d-4)
                q += .61*n(x*.173, d*.23)+.28*broken*n(x*.61, d*.84)-1.69*crack
                q += (.55+.45*broken)*plate-.23*edge+.46*n(x*.38,d*.51)
                q += (.29+.84*broken)*(.46*block-.24*chip-chisels)
                q += (lip-.47)*ease((2.15-d)/.95)
                q = lerp(q, 6.59+.083*(u-4)-.18*edge+.18*plate+.16*n(x*.35,d*.59),
                         flat*ease((d+.18)/(1.38+lip*1.83)))
                q = lerp(q, 6.56+.072*(u-4)+.094*n(x, d), chisel)
            else:
                q = out-.61*slump if j else out
            # In collapsed bays a strip of the weaker upper bed remains
            # behind the fallen blocks. Its friable face blends into the fan.
            if j == 1:
                q = lerp(q, 2.24+.32*n(x*.42, 3.42), sag)
                z = lerp(z, z0+.018+.44*n(x*.49, 2.9), sag)
            elif j > 1:
                talus = 4.36+.32*d+.39*n(x*.47, d*.93)+.29*n(x*.18, d*.23)
                q = lerp(q, talus, sag*.86*ease((5-d)/2.6))
            z = lerp(z, z0-u, chisel)
            if j >= 4:
                z = min(z, s.v[row[-1]][2]+(1-wt)*9.44-.038)
            weather = .22*n(x*.137, d*.29)+.135*n(x*.817, d*.33)+rng.uniform(-.076,.076)
            weather += .14*plate-.16*edge+.12*block-.33*crack-.14*chip
            pale = .16+.39*flat+.22*exposed
            c = blend(BED[bed], CHALK, pale)
            c = blend(c, DUST, max(sag*.78*ease((5-d)/2.6),dust*ease((d-4.1)/3.5)))
            c = tint(c, lerp(k,1,.29+.54*flat)*max(.33, 1+weather))
            row.append(s.point((x, y0+q, z-(1-wt)*9.44),c))
        if x > HX+6:
            # The quarry wall returns beneath the eastern terraces.
            sink = ease((x-HX-6)/3.4)*8.05
            for idx in row:
                xx, yy, zz = s.v[idx]
                s.v[idx] = (xx, yy, zz-sink)
        if prev:
            for j in range(1, len(row)):
                if gap and 14 <= j <= 19:
                    continue
                s.face((prev[j-1], row[j-1], row[j], prev[j]), True)
            if gap:
                chamber(s, prev, row)
        prev = row
    s.finish('Quarry_and_chambers', mat, sharp=.69)
    underpin(s,mat)


def chamber(s, prev, row):
    """Splayed portals. A torn arris at the rim catches the morning sun
    on only one reveal. The other sinks in the shade of the inner passage."""
    loop = prev[13:20]+row[19:12:-1]
    cx = .5*(s.v[prev[13]][0]+s.v[row[13]][0])
    rough = ease(.59+1.03*n(cx*.053, 7.49))
    fall = .22*n(cx*.13,4.17)
    for i,idx in enumerate(loop):
        a,b,c = s.v[idx]
        side = -1 if i<7 else 1
        h = min(i,13-i)/6
        damage = n(a*.77,c*.69)
        flare = .048+.14*h+.076*rough+(.1+.16*rough)*damage
        s.v[idx]=(a+side*max(.024,min(.225,flare)), b-.063*rough, c+fall*side*(1-h))
    old = loop
    for depth, k in ((.22,1.1), (.79,.85), (2.17,.45)):
        new = []
        for i,idx in enumerate(loop):
            a, b, c = s.v[idx]
            h = min(i,13-i)/6
            side = -1 if i<7 else 1
            a -= side*(.13+.18*h+.041*n(a,c))*ease(depth/.32)
            c -= .12*ease(1-h*6)*ease(depth/.31)
            new.append(s.point((a,b-depth,c),tint(CRUST,k)))
        s.band(old, new, True)
        old = new
    s.face(old[::-1])


def block(s, rng, centre, dimensions, angle, c, rough=.08, tilt=0):
    x, y, z = centre
    w, l, h = dimensions
    ax, ay = cos(angle), sin(angle)
    old = None
    # Large foundations do not lose a metre at each edge just because
    # the core is built in a single piece. Limit their arrises in metres.
    weathering = min(1, 2.16/max(w, l)) if max(w, l) > 4 else 1
    corners = [rng.uniform(.05, .18)+rng.uniform(-.31, .64)*rough for j in range(4)]
    for level, scale, k in ((-.5, .91, .77), (-.28, 1, .95), (.34, .982, 1), (.5, .91, 1.05)):
        row = []
        scale = 1-(1-scale)*weathering
        for j, (a, b) in enumerate(((1, 1),(-1, 1),(-1, -1),(1, -1))):
            r = weathering*max(.082, min(.261, corners[j]))
            jitter = min(.60*rough*weathering, .36*r)
            pts = ((a*.5, b*(.5-r)), (a*(.5-r),b*.5))
            for u, v in (pts if j%2 == 0 else pts[::-1]):
                dx = w*scale*(u+rng.uniform(-jitter, jitter))
                dy = l*scale*(v+rng.uniform(-jitter, jitter))
                dz = h*(level+rng.uniform(-.53, .53)*rough)+tilt*dx
                row.append(s.point((x+dx*ax-dy*ay, y+dx*ay+dy*ax, z+dz),tint(c, k)))
        if old:
            s.band(old, row, True, True)
        else:
            s.face(row[::-1])
        old = row
    s.face(old)


def underpin(wall, mat):
    """Two remnants of small repair masonry against the weathered lower
    beds between openings. Missing upper stones expose the large ribs
    again. Each course returns into the face that carries it."""
    rng = Random(SEED+19)
    bvh = BVHTree.FromPolygons(wall.v,wall.f)
    stone = Stone()
    # First western end, level below the lip, then lengths in each bond.
    ledges = ((31.18,8.57,((1.21,1.67,1.04,1.76,1.15),
                          (1.82,1.21,1.39,1.04,1.34),
                          (.94,1.42,1.87,1.54,.92),
                          (1.71,1.37,1.23,1.61),
                          (1.09,1.37,1.23))),
              (-105.58,8.84,((1.23,1.35,1.85,1.2,1.49),
                             (1.92,1.22,1.05,1.32,1.47),
                             (1.45,1.07,1.48,1.79),
                             (1.86,1.43))))
    for start,d,runs in ledges:
        z = datum(start)-d
        for j,sizes in enumerate(runs):
            x = start+.077*j
            h = (.86,.72,.61,.68,.54)[j]
            for i,w in enumerate(sizes):
                a = x+.5*w
                y = base.scarp_y(a)
                pos = bvh.ray_cast((a,y+17,z+.5*h),(0,-1,0))[0]
                if pos:
                    gap = .07*j
                    front = y+7.87-gap+rng.uniform(-.058,.081)
                    depth = max(.78,front-pos.y+.55)
                    c = blend(CRUST,CHALK,rng.uniform(.12,.87))
                    lean = rng.uniform(-.037,.027)
                    if i==len(sizes)-1 and j==len(runs)-1:
                        lean = -.19
                    block(stone,rng,(a,front-.5*depth,z+h*.48),(w*1.009,depth,h+.042),
                          rng.uniform(-.234,-.156),c,.067,tilt=lean)
                x += w
            z += h
    stone.finish('Limestone_repairs',mat)


def jambs(mat):
    """A handful of worked jambs. Other mouths stay cut in the parent rock."""
    s = Stone()
    rng = Random(JAMB_SEED)
    for j in WORKED_JAMBS:
        x, w, top, bottom = CHAMBERS[j]
        z = datum(x)
        thickness = rng.uniform(.31, .68)
        trim = .43 if j in (2, 6, 8) else .29
        for side in (-1, 1):
            nblocks = rng.choice((2, 3, 4))
            rise = (bottom-top+.27)/nblocks
            for i in range(nblocks):
                if j in (2, 5, 8, 11) and side == 1 and i == 0:
                    continue
                if j == 5 and side == -1:
                    continue
                width = thickness*rng.uniform(.91, 1.17)
                a = x+side*(w+width-.13)*.5
                d = top+rise*(i+.5)
                y = base.scarp_y(a)+6.54+.072*(d-4)
                shift = .18*i/(nblocks-1) if j in (3,8,11) else .036*i
                a += side*shift
                c = blend(CRUST, CHALK, rng.uniform(.26, .82))
                block(s, rng, (a, y+.42*shift, z-d), (width, .59+trim, rise+.041),
                      -.19+shift, c, .065, tilt=side*shift*.73)
        if j not in (5, 11):
            m = rng.uniform(.43, .76)
            a = x-.097
            y = base.scarp_y(x)+6.55+.072*(top-4)
            block(s, rng, (a, y, z-top+m*.43), (w+thickness*2.4, 1.09, m), -.19,
                  tint(ROCK, rng.uniform(.83, 1.15)), .068,
                  tilt = rng.uniform(-.03,.038)+(.068 if j in (3,10) else 0.))
    s.finish('Lintels_and_returns', mat)


def roof_fill(s, loc, h, width, depth, rng):
    """Broken limestone fill in the core. Fine sand collects on the lee side."""
    nx, ny = round(1.31*width), round(1.31*depth)
    prev = None
    for i in range(nx+1):
        row = []
        for j in range(ny+1):
            u = (i+rng.uniform(-.23, .23))/nx-.5
            v = (j+rng.uniform(-.23, .23))/ny-.5
            dx = u*(width-1.39)-.24
            dy = v*(depth-1.41)-.24
            x, y, z = loc(dx, dy, h+.05)
            if i in (0, nx) or j in (0, ny):
                dz = -.31
            else:
                dz = .133+.26*n(x*.51, y*.51)+.13*n(x*1.44, y*1.71)
                dz += .076*ease(-v*3)+.048*n(x*.22, y*.75)
            c = blend((.295, .201, .133), (.572, .424, .282), ease(.59+1.15*n(x*.82, y*.76)-.54*v))
            row.append(s.point((x, y, z+dz),c))
        if prev:
            s.band(prev, row, smooth=True)
        prev = row


def roofs(mat, sand):
    """Four low remnants. The surviving parapet stones dictate the bond.
    The outer course is still visible on the north and east returns."""
    rng = Random(ROOF_SEED)
    dust = Random(FILL_SEED)
    fill = Stone()
    s = Stone()
    for house, (x, back, w, l, h, loss) in enumerate(HOUSES):
        y = base.scarp_y(x)-back
        z = base.desert_z(x, y)-.31
        a = -.19+(.064, -.201, -.024, .08)[house]
        def loc(dx, dy, dz):
            return x+dx*cos(a)-dy*sin(a), y+dy*cos(a)+dx*sin(a), z+dz
        levels = round((h+.15)/.77)
        step = (h+.05)/levels
        for level in range(levels):
            shrink = .29*level
            height = step*(level+.5)
            length = w-shrink
            depth = l-shrink
            block(s, rng, loc(-.3, -.3, height), (length-.5, depth-.5, step+.07), a,
                  tint(CRUST, rng.uniform(.74, .95)), rough = .012)
            for edge in (0, 1):
                span = (length if edge == 0 else depth-.68)
                m = 0
                while m < span-.03:
                    size = rng.uniform(1.01, 2.16)
                    if m+size > span-.76:
                        size = span-m
                    u = m+size*.5-span*.5
                    if edge == 0:
                        pos = loc(u, depth*.5-.32, height)
                    else:
                        pos = loc(length*.5-.32, u-.34, height)
                    m += size
                    c = tint(rng.choice((ROCK, ROCK, BED[3], CHALK)), rng.uniform(.64, .91))
                    block(s, rng, pos, (size-.008, .78, step+.038), a+edge*pi/2,
                          c, rough = .042, tilt = rng.uniform(-.035, .034))
        roof_fill(fill, loc, h, length, depth, dust)
        # Blocks removed from the parapet leave short, irregular runs.
        for edge, d in enumerate((w, l, w, l)):
            rot = a+edge*pi/2
            length = d-.28*(levels-1)-(1.31 if edge%2 else 0)
            divisions = max(2, round(length/1.49))
            for j in range(divisions):
                if edge == 0 and any(lo <= j < hi for lo, hi in loss):
                    continue
                u = length*((j+.5)/divisions-.5)
                v = ((l if edge%2 == 0 else w)-.27*(levels-1))/2-.29
                off = ((u, v), (-v, u), (-u, -v), (v, -u))[edge]
                height = (.65, .31, .52, .42)[house]*rng.uniform(.77, 1.26)
                block(s, rng, loc(*off, h+.05+.43*height),
                      (length/divisions-.045, .73, height), rot+rng.uniform(-.061, .061),
                      tint(ROCK, rng.uniform(.56, 1.14)), rough = .062, tilt = rng.uniform(-.098, .115))
        # Loose capstones washed against the outer corners. The leeward
        # side retains more of the pale debris around two of the ruins.
        for i in range(ROOF_SPALLS[house]):
            size = rng.uniform(.29, 1.56)
            u = rng.choice((-1, 1))*(.5*w+rng.uniform(-.4, 2.3))
            v = rng.uniform(.25, .67)*l
            xx, yy, _ = loc(u, v, 0)
            zz = base.desert_z(xx, yy)
            shard(s, rng, (xx, yy, zz+.06*size), (size, size*.8, size*.65),
                  rng.uniform(-1.6, 1.6), rng.uniform(-.24, .29), tint(BED[2], rng.uniform(.37, .89)))
    s.finish('Broken_coping', mat)
    fill.finish('Roof_fill', sand)


def cover(x, d):
    """Depth of fill, exposed wash and percentage of grey chips in a section."""
    h = 1.21+.98*n(.057*x, .087*d)+.62*n(.266*x, .205*d)
    gravel = .21
    spill = 0.
    for i, (p, r) in enumerate(SLUMPS):
        a, lean, length = FANS[i]
        # Ease across the moving centre of the fan. An abrupt switch of
        # flank widths cuts a straight ridge down the sloping apron.
        across = ease(.5+(x-p-lean*.36*(d-6))/r)
        r *= 1+lean*lerp(.36, -.34, across)
        plume = ease(1-abs(x-p-lean*.36*(d-6))/(r+.29*d))
        gravel += plume*.39
        spill += length*ease(1-abs(x-p-lean*(d-6)+1.69*n(.19*x, .31*d))/(.82*r+.25*d))
        h += plume*a
    for j in CHOKED:
        a, w, lintel, step = CHAMBERS[j]
        lean = .81 if j == 2 else -1.08 if j == 9 else -.48
        pile = ease(1-abs(x-a+lean*.74+.34*n(d*.4, a))/(5.85+.42*d))
        h = lerp(h, 9.14-.5*(lintel+step)+.24*n(a,.38*d), pile)
        gravel += pile*.56
    wash = 0.
    for a, lean, depth, radius in WASHES:
        if abs(x-a) > 14:
            continue
        channel = a+lean*(d-6)+1.91*n(a+.19, .26*d)
        off = abs(x-channel)/(radius+.185*d)
        cut = depth*ease((18.7-d)/7.9)*(.96+.54*n(x*.24, d*.59))
        wash += cut*ease(1-off)
        gravel += .33*cut*ease(1-abs(off-.75)/.42)
    h -= 1.26*wash
    # Envelopes of both the dry sand wedge and a longer, flatter wind tail.
    tail = .69+.71*n(.059*x, .2*d)
    depth = max(0, d-5.96)
    run = h-.46*depth
    apron = max(0,run)*ease(run+.38)+tail*ease(1-depth/12.45)
    spread = spill*ease(depth/5.97)*ease((13.1-depth)/6.31)
    apron += .85*spread*max(.15,1-wash)
    # The eastern court interrupts the scree below the largest collapse.
    edge = ease((x-23.5)/6)*ease((37-x)/6)
    apron = lerp(apron, min(apron, 1.93-.15*depth), edge*ease((10-depth)/4))
    # At the last portal the eastern jamb has lost its footing. The dune
    # against the fallen stone laps over only one side of the sill.
    east, width, _, step = CHAMBERS[-1]
    if abs(x-east) < 7:
        bank = ease(1-abs(x-east-width*.62-.24*depth)/4.97)
        sand = 9-step+1.58-.49*max(0, depth-.45)
        apron += bank*max(0,sand-apron)*ease((d-4.51)/1.52)
        gravel += .34*bank*ease((11.8-d)/4)
    return apron-.22, wash, base.clamp(gravel-.038*depth+.28*spread+.36*n(x*.34, d*.41))


def talus(sand, rock):
    """Aprons under the western faces. Any free perimeter lies inside the grade."""
    s = Stone()
    rng = Random(DRIFT_SEED)
    prev = None
    for i in range(DRIFT_INTERVALS+1):
        x = lerp(LIP_W[0]-8, LIP_E[0]+1, (i+rng.uniform(-.22, .22))/DRIFT_INTERVALS)
        y0 = base.scarp_y(x)
        floor = datum(x)-9
        row = []
        for j, d in enumerate((2.5, 4.96, 5.94, 6.6, 7.37, 8.49, 9.63, 11.28, 13.76, 16.07, 19.44)):
            d += .15*n(x*.58, d*.6)
            height, wash, debris = cover(x, d)
            c = blend(DUST, (.224, .171, .124), base.clamp(.04+debris+.32*n(x*.31, .44*d)))
            c = blend(c, (.598, .449, .298), base.clamp(wash))
            z = floor+height+.239*n(x*.89, d*.87)-.55*(j == 10)
            if j == 0:
                z = min(floor-.86, z-.75)
            z -= ease((x-HX+3.62)/4.1)*3.05
            row.append(s.point((x, y0+d, z),tint(c, 1+.26*n(x*.54, d*.52))))
        if prev:
            s.band(prev, row, smooth=True)
        prev = row
    s.finish('Drifts', sand)
    fallen(BVHTree.FromPolygons(s.v, s.f), rock)


def fallen(drift, mat):
    """Large fallen plates, choked doorways and finer waste at the quarry toe."""
    rng = Random(SCREE_SEED)
    s = Stone()
    def place(x, d, width, h, lean, c, solid=True):
        y = base.scarp_y(x)+d
        here = drift.ray_cast((x, y, 14), (0, 0, -1))[0]
        z = max(base.desert_z(x, y), here.z if here else -24)
        size = (width, width*rng.uniform(.47, .93), h)
        az = rng.uniform(-1.58, 1.49)
        if solid:
            block(s, rng, (x, y, z+.11*h), size, az, c, .138, lean)
        else:
            shard(s, rng, (x, y, z-.056*h), size, az, lean, c, rng.choice((5, 6)))
    for i in range(N_CHUNKS):
        j = i%len(SLUMPS)
        p, r = SLUMPS[j]
        x = p+r*rng.uniform(-.72, .85)
        depth = 6.38+5.36*rng.random()**1.92
        size = rng.uniform(1.11, 3.09)
        c = tint(rng.choice(BED), rng.uniform(.52, 1.09))
        place(x, depth, size, rng.uniform(.5, .86)*size, rng.uniform(-.35, .48), c)
    for j in CHOKED:
        x, w, _, _ = CHAMBERS[j]
        for i in range(N_DOOR_DEBRIS):
            size = rng.uniform(.67, 1.54)
            place(x+rng.uniform(-1.31, 1.57), rng.uniform(6.42, 7.46), size, .67*size,
                  rng.uniform(-.42, .39), tint(ROCK, rng.uniform(.44, .97)), False)
    for i in range(N_QUARRY_CHIPS):
        p, r = rng.choice(SLUMPS)
        x = p+r*rng.uniform(-1.15, 1.21)
        d = rng.uniform(6.45, 16.91)
        size = .32+1.21*(rng.random()**1.45)
        place(x, d, size, size*rng.uniform(.35, .88), rng.uniform(-.6, .67),
              tint(rng.choice(BED), rng.uniform(.39, 1.07)), False)
    for j in sorted(CHOKED):
        x, w, lintel, step = CHAMBERS[j]
        lean = .81 if j == 2 else -1.08 if j == 9 else -.48
        place(x-.92*lean, 7.52, 2.03, .82, .31*lean, tint(ROCK, .88))
        for k in range(N_DOOR_CHIPS):
            size = rng.uniform(.36, 1.23)
            place(x+rng.uniform(-3.34, 2.87), rng.uniform(6.77, 10.9), size, .67*size,
                  rng.uniform(-.42, .39), tint(ROCK, rng.uniform(.5, 1.08)), False)
    # Several of the avalanche fans expose a second pocket of rubble.
    # The larger clasts remain near the source of the wash.
    for j, count, mean in CLASTS:
        p, r = SLUMPS[j]
        for k in range(count):
            d = 6.35+rng.random()**1.59*6.7
            x = p+rng.triangular(-.73*r, .81*r, 0)+FANS[j][1]*(d-6.35)*.65
            size = rng.triangular(.31*mean, 2.01*mean, mean)*(.98+.25*(9-d)/4)
            h = rng.uniform(.36, .85)*size
            place(x, d, size, h, rng.uniform(-.71, .51),
                  tint(rng.choice(BED), rng.uniform(.43, .98)), False)
    # Debris from the open end of the repair, just beyond the last
    # jamb. Place it after the scatter so the rest of the fans hold.
    east = CHAMBERS[-1][0]
    place(east+.76, 7.29, 1.76, 1.14, .55, tint(BED[3], .87))
    place(east+2.47, 7.97, 1.52, 1.09, -.26, tint(ROCK, .77))
    for i in range(9):
        d = rng.uniform(7.46, 10.98)
        size = rng.uniform(.42, 1.04)
        place(east+rng.uniform(-.37, 3.51), d, size, .72*size,
              rng.uniform(-.47, .52), tint(BED[3], rng.uniform(.51, 1.13)), False)
    s.finish('Scree', mat)


def build():
    """Build the fixed bluff once, inside its own collection."""
    coll = bpy.data.collections.new('BLUFF')
    bpy.context.scene.collection.children.link(coll)
    if (Path(_film_env["FILM_ROOT"])/'assets/supply/BLUFF.json').is_file():
        import supplied
        rock = supplied.take('BLUFF', sediment, paint_limestone)
    else:
        rock = paint_limestone()
    sand = surface(plain('Wadi_drift'))
    head(rock)
    spur(rock)
    river_cliff(rock, sand)
    scarp(rock)
    jambs(rock)
    roofs(rock, sand)
    talus(sand, rock)
