"""The court's mended net. All dimensions in metres, in set space.

The hanging parts are sewn together in their rest pose, then deformed through
one pin-ended lattice. Its absolute keys are baked in story seconds, including
the approach and release of the two footfall waves. Additional local shape
keys carry the loose yarns and the slipped keeper. See build() for assembly.

The camera end is s=-1 (negative Y). Tape runs along Y. Its two faces look
toward RED (-X) and TEAL (+X). Binding.at(y,drop,face,lift) samples the exact
cloth, including puckers, for mounting details. fit_square_panel returns
a grid indexed [row][column] running down from the binding and then away
from the camera. Supply the same cage to Part.finish for anything sewn on.
"""
import os
import math
from math import cos, sin, pi, tau, exp
from random import Random

import bpy
from mathutils import Vector as V
import numpy as np
import base as B

SEED = 48319
SIDES = (-1, 1)
POST_R = .020
FLANGE_R = .100
ANCHORS = 4                 # per post
COLLAR_H = .400
EYE_H = B.NET_H - .067
Y_END = B.POST_Y - POST_R - .002
EDGE_WIDTH = .018
Y_LOOM = Y_END - EDGE_WIDTH + .0015
# The .76 m drop includes the folded header. Pitch measured along the cord.
# Include the extra length of the arc. Use the same profile as the shuttle.
ARC_STATIONS = np.linspace(-Y_LOOM,Y_LOOM,257)
ARC_LENGTH = np.hypot(np.diff(ARC_STATIONS),np.diff([B.net_z(y) for y in ARC_STATIONS])).sum()
COLUMNS = round(float(ARC_LENGTH)/B.MESH_PITCH)
ROWS = round((B.MESH_DROP-B.BAND) / B.MESH_PITCH)
# Triangular yarn sections have an average projected diameter of 1.65r.
# The split nylon braids have flattened under load. Their wide sides
# still span about 1.2 mm, the narrow edge of a warp is only 0.8 mm.
WARP_R = .00076
WEFT_R = .000703
CROSS_OFFSET = .000309
FOOT_RADII = (.00103,.00183)
TAPE_STEPS = COLUMNS*3
STITCHES = 822              # each run
FOLDS = (-2.898,-2.515,-2.455,-1.923,-1.74,-1.085,-.886,-.162,.06,.083,.786,
         1.167,1.394,1.826,2.241,2.682,2.759,2.966)
SECTION = ((0.,0.),(.001,.0028),(.0037,.0042),(.006,.0035),(.009,.00186),
           (.011,.0011),(.014,.00235),(.031,.00142),(.051,.00133),(.068,.00232),
           (.071,.00108),(.075,.0025),(.079,.00224),(B.BAND,.00115))
FRAYS = ((-2.97,.037,12),(-2.54,.067,9),(-1.72,.092,7),(-.83,.063,28),
         (-.325,.041,18),(.19,.093,14),(.786,.14,28),(1.207,.026,41),
         (1.75,.106,17),(2.22,.088,12),(2.886,.12,33))
TIE_DROP = (.055, .208, .383, .569, .747)
# Tears and repairs use (column,row). A join ends at its third index.
TEARS = ((100,25), (228,31))
JOIN = ((177,20,36),(250,3,7))
DARNING = ((76,5),(177,20),(249,3),(254,4))
STITCH_DROP = (.011, .071)
PATCH_CENTRE = 1.13
SMUDGES = (-2.17,-.408,.961)
BENT = ((-1,1),(-1,3),(1,0))
YARN_CURL = (0.,.0049,-.005,0.,.0051,0.)
LOOSE = len(YARN_CURL)
PIN_GRID = (2,63,13)
# Rest tension divided by suspended mass per metre is g times the
# catenary parameter. The two lighter foot cords carry much less load.
AIR_HZ = 192
START_AIR = -4.
WIND_SEED = SEED+103
FOOT_SPEED = 2.48
IMPULSES = ((B.TOUCHDOWN, 'R', .45), (B.TOUCH2, 'L', 1.))


X,Y,Z = B.X,B.Y,B.Z


def rgb(h):
    return tuple(((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6
                 for c in bytes.fromhex(h)) + (1.,)


def material(name, colour, rough=.7, metal=0., fuzz=0.):
    m = bpy.data.materials.new('NET_'+name)
    m.diffuse_color = rgb(colour)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = rgb(colour)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Sheen Weight'].default_value = fuzz
    return m


def materials():
    return dict(
        oxide=steel(),
        cut=aged('Spanner marks','675e50','d7cbb0',(.16,.19,1.54),.223,.90),
        iron=aged('Blued iron','191c20','70604c',(.23,.23,1.58),.45,.71),
        zinc=aged('Burnished zinc','4c504e','bdb8a8',(.16,.16,.50),.38,.76),
        scale=aged('Pocked collar','48261f','9d704b',(.21,.21,.50),.63,.35),
        bronze=aged('Oxidised brass','463c28','b39867',(.13,.16,.46),.49,.65),
        cap=aged('Rubber','1d1c1b','554e43',(.1,.095,.087),.65),
        cable=aged('Serving','231d1a','584e42',(.08,.072,1.54),.58,0,.022),
        haul=aged('Tanned haul rope','513c30','a18762',(.08,.072,1.54),.71,0,.026),
        belting=aged('Belting','211d1c','5b5246',(.05,.09,.76),.71,0,.055),
        faded=aged('Chafed webbing','45372d','9d885e',(.09,.075,.78),.76,0,.047),
        under=aged('Fold reverse','453123','896c4a',(.024,6.06,.52),.83,0,.016),
        mesh=nylon(False),
        weft=nylon(True),
        splice=aged('Sun struck nylon','412c21','946d4c',(.09,.7,.3),.58,0.,.042),
        join=material('Mushroom thread','95826b',.68,0,.12),
        blackened=material('Soiled stitch','554631',.62,0,.062),
        bottom=aged('Faded plait','47352c','927557',(.047,6.05,.41),.64,0,.05),
        frap=aged('Spun hemp','281f18','55433a',(.047,6.05,.41),.67,0,.012),
        darn=aged('Bootlace blue','26355c','516698',(.015,.72,.36),.62,0,.06),
        selvage=material('Selvage','4b3829',.8,0,.045),
        linen=duck_material(),
        flax=aged('Linen darn','82694e','c1aa81',(.032,.17,.19),.80,0,.07),
    )


class Part:
    """Indexed strips and swept sections, batched by physical assembly."""
    def __init__(self, label):
        self.label = 'NET_'+label
        self.v, self.f, self.slots, self.indices, self.smooth = [],[],[],[],[]

    def face(self, indices, mat, smooth=True):
        self.f.append(indices)
        if mat not in self.slots:
            self.slots.append(mat)
        self.indices.append(self.slots.index(mat))
        self.smooth.append(smooth)

    def strip(self, rings, mat, cyclic=True, caps=False, smooth=True):
        n = len(rings[0])
        offset = len(self.v)
        for i,ring in enumerate(rings):
            self.v.extend(ring)
            if not i: continue
            k = offset+(i-1)*n
            for j in range(n if cyclic else n-1):
                jj = (j+1)%n
                self.face((k+j,k+jj,k+n+jj,k+n+j),mat,smooth)
        if caps:
            self.face(tuple(reversed(range(offset,offset+n))),mat,False)
            self.face(tuple(range(len(self.v)-n,len(self.v))),mat,False)

    def lathe(self, o, section, mat, n=28, phase=0., axis=Z, caps=True, smooth=True, wear=()):
        o = V(o)
        u = (Y if abs(axis.y)<.9 else Z).cross(axis).normalized()
        v = axis.cross(u)
        rim = [u*cos(phase+tau*i/n)+v*sin(phase+tau*i/n) for i in range(n)]
        index = len(self.f)
        self.strip([[o+axis*z+rad*a for a in rim] for z,rad in section],mat,caps=caps,smooth=smooth)
        # Wrench flats and spindles. Only the contacted bevel loses its finish.
        for ring,finish in wear:
            if finish not in self.slots: self.slots.append(finish)
            begin = index + ring*n
            self.indices[begin:begin+n] = [self.slots.index(finish)]*n

    def tube(self, path, radius, mat, n=6, guide=X, phase=0., caps=False, taper=0., depth=1.):
        p = [V(co) for co in path]
        spokes = [(radius*cos(phase+tau*i/n),radius*sin(phase+tau*i/n)) for i in range(n)]
        rings = []
        a = guide
        for i,c in enumerate(p):
            d = (p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
            b = d.cross(a)
            if b.length_squared<1.e-8:
                b = d.orthogonal()
            b.normalize()
            a = b.cross(d)
            if depth != 1.:
                # Compression perpendicular to the net. Hitches are
                # modelled separately, where the braid is gathered.
                ring = []
                for u,v in spokes:
                    q = a*u+b*v
                    q.x *= depth
                    ring.append(c+q)
                rings.append(ring)
            elif taper:
                tip = 1.-taper*(i/(len(p)-1))**2
                rings.append([c+tip*(a*u+b*v) for u,v in spokes])
            else:
                rings.append([c+a*u+b*v for u,v in spokes])
        self.strip(rings,mat,caps=caps)

    def finish(self, cage=None):
        me = bpy.data.meshes.new(self.label)
        me.from_pydata(self.v,[],self.f)
        for m in self.slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', np.asarray(self.indices,dtype='i'))
        me.polygons.foreach_set('use_smooth', np.asarray(self.smooth,dtype='?'))
        me.update()
        ob = bpy.data.objects.new(self.label,me)
        B.collection('NET').objects.link(ob)
        if cage is not None:
            mod = ob.modifiers.new('NET_Pin to eyes','LATTICE')
            mod.object = cage
        return ob


def flange(m,s):
    p = Part('Socket '+str(s))
    o = V((0,s*B.POST_Y,B.FLOOR_Z))
    p.lathe(o,[(0,.096),(.0017,.098),(.0032,.098)],m['cap'],40)
    p.lathe(o,[(.002,.097),(.003,FLANGE_R),(.010,FLANGE_R),(.013,.098),
               (.014,.095),(.014,.059),(.015,.052),(.019,.045),(.036,.032),
               (.044,.030),(.069,.030),(.072,.028)],m['oxide'],48)
    p.lathe(o,[(.07,.029),(.071,.031),(.076,.031),(.078,.028)],m['iron'])
    # Thickness of the weld bead varies around the socket.
    p.tube([o+V((.0301*cos(a),.0301*sin(a),.047+.0006*sin(14*a)))
            for a in np.linspace(0,tau,49)],.00162,m['scale'],5,guide=Z)
    for i in range(ANCHORS):
        a = tau*(i+.45)/ANCHORS+s*.063
        foot = o+V((.076*cos(a),.076*sin(a),.014))
        washer(p,m,foot,a,(s,i) in BENT)
        p.lathe(foot,[(.003,.008),(.0038,.010),(.0096,.010),(.011,.008)],m['iron'],
                6,phase=a*2.5,smooth=False,wear=((2,m['cut']),) if (s,i) in BENT else ())
        p.lathe(foot,[(.011,.005),(.014,.005),(.0147,.004)],m['oxide'],12)
        p.lathe(foot,[(.012,.0052),(.01265,.0052)],m['zinc'],12)
    age_steel(p.finish(),s)


def washer(p,m,o,a,bent):
    n = 18
    rings = []
    for z,r in ((0,.012),(.0006,.013),(.0028,.013),(.0034,.012),(.0034,.006),(.001,.006)):
        ring = []
        for i in range(n):
            th = tau*i/n
            lift = .0045*max(0,cos(th-a))**3*max(0,(r-.009)/.004) if bent else 0
            ring.append(o+V((r*cos(th),r*sin(th),z+lift)))
        rings.append(ring)
    first = len(p.f)
    p.strip(rings,m['scale'])
    if bent:
        if m['zinc'] not in p.slots: p.slots.append(m['zinc'])
        for i in range(n):
            if cos(tau*i/n-a)>.48:
                p.indices[first+2*n+i] = p.slots.index(m['zinc'])


def post(m,s):
    o = V((0,s*B.POST_Y,B.FLOOR_Z))
    p = Part('Upright '+str(s))
    # Fine rings where the finish was scraped by the bindings and hook.
    zs = [.394,.417,.423,.453,.484,.502,.512,.535,.59,.65,.69,.73,.75,1.504,B.NET_H-.023]
    if s<0: zs.extend((.851,.895,.948,1.031,1.042,1.053,1.148,1.166,1.178))
    for i in range(len(TIE_DROP)):
        zs.extend(tie_z(s,i)+h for h in (-.04,-.017,-.011,0.,.011,.016,.046))
    zs.extend(np.linspace(1.19,1.49,18))
    section = [(z,POST_R) for z in sorted(set(zs)) if z<=B.NET_H-.023]
    p.lathe(o,section,m['oxide'],36)
    p.lathe(o,[(.075,.025),(.081,.025),(.083,.023),(.104,.023),(.176,.023),
               (.273,.023),(.342,.023),(.365,.023),(.385,.023),(.394,.023)],m['oxide'],32)
    p.lathe(o,[(.079,.025),(.081,.026),(.082,.025)],m['zinc'],32,wear=((1,m['cut']),))
    p.lathe(o,[(.416,.020),(.418,.022),(.419,.020)],m['iron'],32)
    age_steel(p.finish(),s)
    collar(m,s,o)
    hook(m,s,o)


def collar(m,s,o):
    """Clamping split in the sleeve facing a mechanic on the sideline."""
    p = Part('Split bush '+str(s))
    c = o+Z*COLLAR_H
    a = -.91 if s<0 else -2.22
    u,v = V((cos(a),sin(a),0)),V((-sin(a),cos(a),0))
    section = [(-.017,.023),(-.017,.027),(-.015,.029),(-.009,.029),
               (.009,.029),(.014,.029),(.016,.027),(.016,.020)]
    arc = [u*cos(t)+v*sin(t) for t in np.linspace(.087,tau-.087,32)]
    rings = [[c+Z*z+r*q for q in arc] for z,r in section]
    p.strip(rings,m['oxide'],cyclic=False)
    for j in (0,-1):
        ring = [j%len(arc)+i*len(arc) for i in range(len(section))]
        p.face(ring if j==0 else ring[::-1],m['scale'],False)
    for sign in SIDES:
        t = c+.032*u+sign*.004*v
        p.lathe(t,[(-.002,.010),(-.001,.011),(.006,.011),(.007,.0095)],m['iron'],16,axis=sign*v)
    a = c+.034*u
    p.lathe(a,[(-.020,.004),(.017,.004)],m['zinc'],12,axis=v)
    for sign in SIDES:
        p.lathe(a,[(.011,.006),(.012,.007),(.016,.007),(.0168,.0057)],
                m['scale'] if sign==s else m['iron'],6,axis=sign*v,smooth=False,wear=((2,m['cut']),))
    age_steel(p.finish(),s)


def cheeks(p, m, h, s):
    """Split end plug. Leave the rope and the sides of the pulley clear.

    The inward cut also keeps the folded duck clear of the replacement
    plug, which has a much broader lip than the original casting.
    """
    if s<0:
        skirt = [(-.025,.0215),(-.023,.0215),(-.021,.0219),(-.018,.0219)]
        profile = [(-.019,.023),(-.018,.0235),(-.005,.0235),(.0002,.020),
                   (.002,.018),(.0029,.016)]
        mat = m['cap']
    else:
        skirt = [(-.022,.021),(-.021,.02175),(-.018,.02175)]
        profile = [(-.019,.0225),(-.014,.0225),(-.003,.020),(.001,.017),
                   (.0017,.015)]
        mat = m['zinc']
    p.lathe(h,skirt,mat,28)
    gap = .0086
    for sign in SIDES:
        court = []
        for z,r in profile:
            tilt = math.acos(gap/r)
            court.append([h+V((sign*r*cos(a),sign*r*sin(a),z))
                          for a in np.linspace(-tilt,tilt,14)])
        start = len(p.v)
        p.strip(court,mat,cyclic=False,caps=True)
        for j in range(1,len(court)):
            i = start + 14*(j-1)
            p.face((i+13,i,i+14,i+27),mat,False)
    # The pin passes through both cheeks. Its locking nuts sit outside.
    axis = h-Z*.006
    p.lathe(axis,[(-.025,.0032),(.025,.0032)],m['iron'],12,axis=X)
    hub = profile[1][1] if s<0 else .0205
    for sign in SIDES:
        p.lathe(axis+X*hub*sign,[(-.001,.0045),(.0011,.0047),(.002,.0039)],
                m['iron' if s<0 else 'bronze'],8,axis=X*sign,smooth=False,wear=((1,m['cut']),))
    p.lathe(axis,[(-.008,.011),(-.006,.011),(-.004,.0106),(-.0027,.0081),
                  (0,.007),(.0027,.0081),(.004,.0106),(.006,.011),(.008,.011)],
            m['bronze'],24,axis=X)


def hook(m,s,o):
    p = Part('Fairlead '+str(s))
    h = o+Z*B.NET_H
    p.lathe(h,[(-.047,.020),(-.045,.022),(-.022,.022),(-.021,.020)],m['oxide'],32)
    p.lathe(h,[(-.040,.022),(-.039,.0225),(-.036,.0225),(-.035,.022)],m['bronze'],32)
    cheeks(p,m,h,s)
    # The downhaul passes through a bolted and slightly upturned eye.
    eye = V((.004,s*(B.POST_Y+.036),EYE_H))
    hoop = [eye+.011*cos(a)*X+.014*sin(a)*V((0,s*.78,.626)) for a in np.linspace(0,tau,29)]
    p.tube(hoop,.0033,m['oxide'],8,guide=Z)
    p.lathe(eye+V((0,-s*.014,-.008)),[(-.004,.006),(.004,.006),(.007,.003)],
            m['scale'],14,axis=Y*s)
    p.lathe(eye+V((0,-s*.014,-.008)),[(-.003,.008),(.001,.007)],m['iron'],6,axis=Y*s,smooth=False)
    age_steel(p.finish(),s)


def tie_z(s,k):
    offset = ((0.,.012,-.020,.009,0.) if s<0 else (.002,-.011,-.006,-.016,0.))[k]
    return B.NET_H - TIE_DROP[k] + offset


def straps(m,s,history):
    """The ends overlap on the face of the tube. Third near binding has slid."""
    p = Part('Lashings '+str(s))
    rng = Random(SEED+7*s)
    for k in range(len(TIE_DROP)):
        z = tie_z(s,k)
        slipped = s<0 and k==2
        slip = .019 if slipped else rng.uniform(-.004,.004)
        tilt = .007 if slipped else rng.uniform(-.0026,.0026)
        half = rng.uniform(.0072,.0101)*((1.28,1.09,1.13,1.,1.24)[k])
        textile = m['faded' if slipped or (s>0 and k==4) else 'belting']
        def around(a,lift=0.):
            dx,dy = sin(a),s*cos(a)
            n = V((dx,dy,0))
            at = V((0,s*B.POST_Y,z-slip+tilt*dx))
            return (at+float(.02115+lift)*n,n)
        run = [around(a) for a in np.linspace(-2.29,2.29,20)]
        def tuck(x,d):
            return (V((x*.003,s*(Y_END-d),z)),X*x)
        path = [tuck(-1,.017),tuck(-1,.012)]+run+[tuck(1,.012),tuck(1,.017)]
        hem = []
        for i,(c,n) in enumerate(path):
            h = half+rng.uniform(-.00032,.00032)
            hem.append([c+n*t+Z*b for t,b in ((-.00095,-h),(.00068,-h),
                (.0012,-h*.9),(.0012,h*.9),(.00065,h),(-.00095,h))])
        if s<0: hem = [r[::-1] for r in hem]
        p.strip(hem,textile,caps=True)
        # Short tongue and the rivet of the snap closure.
        start = rng.choice((-.48,.38,-.60))
        if slipped: start = -.39
        tail = []
        for t in np.linspace(0.,1.,8):
            a = start + 1.13*t*(1 if start>0 else -1)
            c,n = around(a,.00152+(.007 if slipped else .0018)*t**4)
            c.z -= (.012 if slipped else .002)*t**3
            h = float(half*(1-.12*t**6))
            tail.append([c-h*Z,c+.0017*n-h*Z,c+.0017*n+h*Z,c+h*Z])
        if start*s<0: tail = [r[::-1] for r in tail]
        p.strip(tail,textile,caps=True)
        if slipped:
            # This tongue escaped the keeper. Follow the strap around
            # the pipe, let it lose its curl, then hang from the last fold.
            loose_keeper(m,c,n,h,history)
        c,n = around(start*1.6,.00286)
        p.lathe(c,[(-.001,.0048),(.0004,.0053),(.0016,.0046),(.002,.0027)],
                m['bronze' if k in (1,4) else 'iron'],12,axis=n,
                wear=((1,m['cut']),) if k in (0,2,3) else ())
        p.lathe(c,[(.002,.002),(.00214,.0018)],m['cap'],8,axis=n)
        if k in (0,2,4):
            for sign in SIDES:
                tic = []
                for a in np.linspace(-2.21,2.21,18):
                    q,d = around(a,.00117)
                    tic.append(q+Z*(half*.75*sign+.00036*sin(5*a+k)))
                p.tube(tic,.00056,m['frap' if k!=2 else 'join'],3)
    p.finish()


def loose_keeper(m,root,normal,half,history):
    """Skived webbing, pale where the black finish has rubbed off.
    This short tail folds down along the OUTSIDE of the near post."""
    p = Part('Slipped tongue')
    # The previous 8 stations of this strap end on the outboard side.
    # Local width turns from vertical to nearly horizontal across the fold.
    rings = []
    path = []
    for t in np.linspace(0,1,23):
        tip = root+V((-.016*(1-exp(-t*5))-.009*t,
                      -.011*sin(pi*t)-.011*t, -.069*t**1.56))
        width = half*(1.+.041*sin(8*t)-.13*t**5)
        tangent = V((-.080*exp(-t*5)-.009,-pi*.011*cos(pi*t)-.011,-.10764*t**.56)).normalized()
        across = V((-sin(t*pi*.64),-.3*sin(t*pi),cos(t*pi*.61)))
        out = tangent.cross(across).normalized()
        across = out.cross(tangent).normalized()
        # Keep the top buried in the return, even after a strong gust.
        fit = B.ramp(t,0.,.21)
        out = normal.lerp(out,fit).normalized()
        across = Z.lerp(across,fit).normalized()
        rings.append([tip+across*u+out*d for u,d in (
            (-width,0),(-width,.00125),(-width*.89,.00172),
            (width*.86,.00172),(width,.00125),(width,0))])
        path.append((tip,across,out))
    p.strip(rings,m['faded'],caps=True)
    for j in (0,3):
        p.tube([r[j] for r in rings],.00059,m['frap'],4)
    mid,w,n = path[16]
    # Tarnished eyelet, with a recess at its centre.
    for sign in SIDES:
        c = mid+n*.00085
        p.lathe(c,[(.00052,.0049),(.00127,.0049),(.00161,.0042),(.00184,.0026),
                   (.00101,.0025)],m['bronze'],14,axis=n*sign,caps=False,
                wear=((1,m['cut']),(2,m['zinc'])))
        p.lathe(c,[(.00087,.00255),(.0011,.00255)],m['cap'],12,axis=n*sign)
    tip,w,n = path[-1]
    rng = Random(SEED+210)
    for j in range(12):
        a = tip+w*rng.uniform(-.0058,.0058)+n*.0008
        p.tube([a,a-Z*.003+n*rng.uniform(0.,.001),
                a-Z*rng.uniform(.004,.009)+w*rng.uniform(-.003,.003)],
                rng.uniform(.00025,.00069),m['frap' if j%3 else 'join'],3,taper=.72)
    # Hinge about the actual seam at the root. Its slow free swing stays
    # away from the barrel even during the near landing.
    groups = [(0,len(p.v),root,-Y,.071)]
    free_threads(p.finish(),groups,history,True)


def edge_gap(s,z):
    tz = [tie_z(s,k) for k in range(len(TIE_DROP))]
    for i,(a,b) in enumerate(zip(tz,tz[1:])):
        if b<z<a: return (.0067+.0022*sin(7*i+s))*sin(pi*(a-z)/(a-b))
    return 0.


def binding(m,s,cage):
    p = Part('Bow '+str(s))
    rings = []
    for k in range(81):
        z = B.NET_H-.024-(B.MESH_DROP-.021)*k/80
        y = s*(Y_END-EDGE_WIDTH/2-edge_gap(s,z))
        rings.append([(x,y+b,z) for x,b in [(-.002,-.007),(-.002,.007),(-.001,.009),
                    (.001,.009),(.002,.007),(.002,-.007),(.001,-.009),(-.001,-.009)]])
    p.strip(rings,m['belting'],caps=True)
    p.finish(cage)


class Surface:
    """Small shader helpers. Socket inputs may be constants or links."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        b = self.tree.nodes.get('Principled BSDF')
        self.b = b.inputs
        b.location = (700,100)
        self.tree.nodes.get('Material Output').location = (1040,100)
        self.row = {}

    def node(self, what, title, col):
        n = self.tree.nodes.new('ShaderNode'+what)
        n.label = title
        n.location = (col*240+380, 420-self.row.get(col,0)*360)
        self.row[col] = self.row.get(col,0)+1
        return n

    def put(self, socket, value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        else:
            socket.default_value = value

    def attr(self, name, output='Fac'):
        n = self.node('Attribute',name,-7)
        n.attribute_name = 'NET_'+name
        return n.outputs[output]

    def noise(self, v, freq, detail, title, col=-5, rough=.63):
        n = self.node('TexNoise',title,col)
        for inp,val in (('Vector',v),('Scale',freq),('Detail',detail),('Roughness',rough)):
            self.put(n.inputs[inp],val)
        return n.outputs['Fac']

    def mul(self, v, scale, col=-6):
        n = self.node('VectorMath','Grain direction',col)
        n.operation = 'MULTIPLY'
        self.put(n.inputs[0],v)
        self.put(n.inputs[1],scale)
        return n.outputs[0]

    def math(self, op, a, b, col=-3, c=None, clamp=False):
        n = self.node('Math',op.title(),col)
        n.operation = op
        n.use_clamp = clamp
        self.put(n.inputs[0],a)
        self.put(n.inputs[1],b)
        if c is not None: self.put(n.inputs[2],c)
        return n.outputs[0]

    def remap(self, x, scale, offset, col, clamp=False):
        return self.math('MULTIPLY_ADD',x,scale,col,c=offset,clamp=clamp)

    def ramp(self, f, stops, title='Patina', col=0):
        n = self.node('ValToRGB',title,col)
        self.put(n.inputs[0],f)
        r = n.color_ramp
        r.elements.remove(r.elements[-1])
        for i,(x,h) in enumerate(stops):
            el = r.elements.new(x) if i else r.elements[0]
            el.position,el.color = x,rgb(h)
        return n.outputs[0]

    def bump(self, height, strength, depth):
        n = self.node('Bump','Tooth',0)
        self.put(n.inputs['Height'],height)
        self.put(n.inputs['Strength'],strength)
        self.put(n.inputs['Distance'],depth)
        self.put(self.b['Normal'],n.outputs['Normal'])


def base_steel(scan=None):
    """A sparse photographed layer on the original dark enamel.

    The eye, ties, collars and foot seat leave stronger marks than the
    background scan. The two wear masks below are in set coordinates.
    """
    mat = material('Flaked barrel','443c35',.5,.6)
    g = Surface(mat)
    pos = g.node('TexCoord','In metres',-8).outputs['Object']
    corrosion = g.attr('Runoff')
    rub = g.attr('Rub')
    pocks = g.noise(pos,122,3.5,'Pits')
    scratch = g.noise(g.mul(pos,(2.,2.,.47)),52.,4.,'Drawn oxide')
    rag = g.noise(pos,15.,4.,'Spalled edges')
    porous = g.math('ADD',g.remap(pocks,.74,-.37,-5),g.remap(scratch,.75,-.375,-5),-4)
    pits = g.math('ADD',g.remap(rag,.67,-.335,-4),porous,-3)
    height = pocks
    if scan:
        import assets
        # 1.0 m set. Use the actual photographs for nicks in the finish
        # and creases underneath. Keep our own subdued colour and rust.
        off = g.node('VectorMath','Worn side faces out',-7)
        off.operation = 'ADD'
        g.put(off.inputs[0],pos)
        g.put(off.inputs[1],(.179,.206,.335))
        for code,cs in (('color','sRGB'),('disp','Non-Color')):
            im = bpy.data.images.load(assets.path(scan,code),check_existing=False)
            im.name = 'NET_'+scan+'_'+code
            im.colorspace_settings.name = cs
            n = g.node('TexImage',scan+' '+code,-6)
            n.image = im
            n.projection = 'BOX'
            n.projection_blend = .12
            g.put(n.inputs[0],off.outputs[0])
            if code=='color':
                split = g.node('SeparateColor','Red oxide',-5)
                g.put(split.inputs[0],n.outputs[0])
                stain = g.math('SUBTRACT',split.outputs[0],split.outputs[1],-4)
                pits = g.math('ADD',pits,g.remap(stain,4.,.028,-3),-2)
            else:
                height = g.math('ADD',pocks,g.remap(n.outputs[0],1.54,-.48,-4),-3)
    spread = g.math('ADD',pits,corrosion,-2)
    bare = g.math('SUBTRACT',spread,rub,-1,clamp=True)
    g.put(g.b['Base Color'],g.ramp(bare,((0,'c4bdb3'),(.055,'928975'),(.18,'534c43'),
        (.35,'343031'),(.43,'553422'),(.49,'73412a'),(.59,'98613c'),(.7,'764127'),
        (.82,'5b311f'),(1.,'361d17')),'Nickel to coke and iron oxide'))
    g.put(g.b['Metallic'],g.remap(bare,-1.4,.87,0,True))
    g.put(g.b['Roughness'],g.remap(bare,.675,.239,0,True))
    g.bump(height,.42,.00082)
    return mat


def steel():
    import supplied
    from pathlib import Path
    if (Path(os.environ['FILM_ROOT'])/'assets/supply/NET.json').is_file():
        return supplied.take('NET',base_steel,base_steel)
    return base_steel()


def age_steel(ob,s):
    """Drip fans originate under the fairlead, fretting around each tie."""
    x,y,z = np.asarray([v.co[:] for v in ob.data.vertices]).T
    y = y*s-B.POST_Y
    r = np.hypot(x,y)
    rub = np.zeros_like(x)
    wet = np.full_like(x,.313)
    # Original hand-height bright places around the tube.
    rub += .12*np.exp(-((z-.88)/.12)**2)*(.57+.34*np.cos(9.*z+172*x))
    for k in range(len(TIE_DROP)):
        h = z-tie_z(s,k)
        wet += .13*np.exp(-((h+.012)/.030)**2)
        rub += .284*np.exp(-((np.abs(h)-.013)/.005)**2)
    below = EYE_H-z
    fan = np.clip((.34-below)/.34,0,1)*np.clip(below*70,0,1)
    for cx,w in ((.006,.0035),(.013,.0022),(-.005,.0032)):
        line = x-cx*(1+below*2.)+.0012*np.cos(46*z+500*cx)
        wet += .26*fan*np.exp(-(line/(w*1.3))**2)*np.clip((y+.008)*91,0,1)
    wet += .064*fan
    wet += .12*np.exp(-((z-COLLAR_H+.019)/.038)**2)
    wet += .19*np.exp(-(z/.113)**2)
    # Spalled edges at the sleeve, lip and toe-kicked base. Preserve
    # enamel on the protected sides of the steel instead of rim-lighting it.
    smear = np.clip(.62+.43*np.cos(130*x+z)+.15*np.sin(17*y+14*z),0.,1.)
    rub += .515*smear*np.clip((r-.089)/.009,0,1)*np.clip(z/.011,0,1)
    rub += .328*smear*np.exp(-((z-.414)/.0032)**2)*np.clip((r-.022)/.006,0,1)
    rub += .391*smear*np.exp(-((z-.386)/.0021)**2)*np.clip((r-.022)/.006,0,1)
    if s<0:
        rub += .313*smear*np.exp(-((z-tie_z(s,2)+.014)/.024)**2)
        # The third tie has walked down the tube. A lighter ring remains
        # in the exposed paint, with a short scrape toward its new seat.
        h = z-tie_z(s,2)
        rub += .32*np.exp(-((h-.019+.24*x)/.011)**4)
        rub += .24*np.exp(-(h/.03)**2)*np.exp(-((x+.011)/.0038)**2)
        # The sliding joint used to sit higher. Spalled paint follows
        # the travel of the collar and the old head of the screw.
        rub += .28*smear*np.exp(-((z-.51+.26*x)/.009)**2)
        rub += .31*np.exp(-((x-.012)/.0035)**2)*np.exp(-((z-.46)/.055)**2)
        rub += .22*np.exp(-((x+.014)/.007)**2)*np.exp(-((z-.90)/.067)**2)
    # Bare spots where the coating has worn off the fairlead.
    rub += .207*np.clip((y-.027)/.01,0,1)*np.exp(-((z-EYE_H)/.009)**2)
    point_data(ob,'Runoff',wet)
    point_data(ob,'Rub',rub)


def aged(name, dark, light, size, rough, metal=0., fuzz=0.):
    mat = material(name,dark,rough,metal,fuzz)
    g = Surface(mat)
    co = g.node('TexCoord','Rest',-7).outputs['Generated']
    co = g.mul(co,size)
    pat = g.noise(co,69.,4,'Oxidation' if metal else 'Slub')
    fleck = g.noise(co,397.,2.4,'Scuff')
    val = g.math('ADD',pat,g.remap(fleck,.83,-.415,-4),-3)
    g.put(g.b['Base Color'],g.ramp(val,((.28,dark),(.72,light)),'Tarnish',-1))
    g.put(g.b['Roughness'],g.remap(val,-.47,rough+.235,-1,True))
    g.bump(fleck,.37,.0006 if metal else .00042)
    return mat


def nylon(horizontal):
    """Dull brown warp and slightly redder monofilament across it."""
    m = material('Weft' if horizontal else 'Warp','302522',.59,0,.022)
    g = Surface(m)
    along = g.node('NewGeometry','Fibre batch',-6).outputs['Random Per Island']
    p = g.node('TexCoord','Cord at rest',-7).outputs['Generated']
    size = g.mul(p,(.04,2*Y_LOOM,B.MESH_DROP+B.SAG))
    fleck = g.noise(size,420.,1.,'Nap')
    faded = g.noise(size,19.,2.,'Sun bleach')
    a = g.math('ADD',g.remap(along,.46,-.23,-4),g.remap(fleck,.76,-.38,-4),-3)
    age = g.math('ADD',a,faded,-2)
    stops = ((.14,'1c1716'),(.55,'312420'),(.86,'4b3129')) if horizontal else (
             (.14,'171516'),(.55,'2a2220'),(.86,'49382f'))
    g.put(g.b['Base Color'],g.ramp(age,stops,'Oxidation in the dye',0))
    g.put(g.b['Roughness'],g.remap(age,.22,.526,-1,True))
    g.put(g.b['Specular IOR Level'],.185 if horizontal else .345)
    g.bump(fleck,.36,.00028)
    return m


def linen_crossing(g,v):
    """Barely raised ridges of coarse duck. The runs wander out of phase."""
    relief = []
    for axis, gauge, offset in (('X', .00091, .8),('Y', .00123,1.41)):
        wave = g.node('TexWave','Weft' if axis=='Y' else 'Warp',-6)
        wave.wave_type = 'BANDS'
        wave.bands_direction = axis
        for inp,val in (('Vector',v),('Scale',.1*pi/gauge),('Distortion',3.42),
                        ('Detail',2.),('Detail Scale',.13),('Phase Offset',offset)):
            g.put(wave.inputs[inp],val)
        relief.append(g.remap(wave.outputs['Fac'],2.,-1.,-5))
    return g.math('MULTIPLY',*relief,-4)


def duck_material():
    mat = material('Folded duck','b29a6a',.77,0,.105)
    g = Surface(mat)
    v = g.attr('Grain','Vector')
    worn = g.attr('Bleach')
    weave = linen_crossing(g,v)
    stains = g.noise(g.mul(v,(1.,.93,1.)),34,5,'Rain spatter')
    fluff = g.noise(g.mul(v,(.42,1.5,1.)),565,2,'Warp slubs')
    grit = g.noise(v,850,1.2,'Nap')
    fleck = g.math('ADD',g.remap(stains,1.11,-.555,-4),g.remap(fluff,.68,-.34,-4),-3)
    broken = g.math('ADD',fleck,g.remap(weave,.079,0.,-3),-2)
    tone = g.math('ADD',worn,broken,-1)
    g.put(g.b['Base Color'],g.ramp(tone,
          ((.04,'231c17'),(.21,'433329'),(.40,'705338'),(.55,'89683f'),(.69,'a18258'),
           (.84,'b6996c'),(.97,'d5bd90')),'Mildew, grease and exposed flax'))
    g.put(g.b['Roughness'],g.remap(tone,.26,.555,-1,True))
    g.put(g.b['Specular IOR Level'],g.remap(worn,.155,.06,0,True))
    g.put(g.b['Sheen Weight'],g.remap(worn,.085,.011,-1,True))
    g.put(g.b['Sheen Tint'],rgb('bda47f'))
    raised = g.math('ADD',grit,fluff,-3)
    height = g.math('ADD',raised,g.remap(weave,.23,0.,-3),-2)
    g.bump(height,.34,.00041)
    return mat


def point_data(ob,name,values):
    data = np.asarray(values,dtype='f')
    vec = len(data.shape)==2
    attr = ob.data.attributes.new('NET_'+name,'FLOAT_VECTOR' if vec else 'FLOAT','POINT')
    attr.data.foreach_set('vector' if vec else 'value',data.ravel())


def noise_1(y, size, rng):
    """Correlated noise along a strip of cloth at a scale in metres."""
    n = int(6.6/size)
    return np.interp(y,np.linspace(-3.3,3.3,n),rng.standard_normal(n))


def rubbed(y,h,side):
    """Tarnished hand grease wraps from heel of palm, over the cord, to fingertips."""
    oil = np.zeros_like(y)
    rng = np.random.default_rng(SEED+41)
    for j,mark in enumerate(SMUDGES):
        face = (-1,1,-1)[j]
        a = (y-mark)*(-1 if j==1 else 1)
        b = h-.029
        # The smear beside the sewn patch is from holding the split shut.
        if j==2: a = a*.61
        elif j==0: a = a*.74
        else: a = a*.66
        angle = (-.46,.25,.29)[j]
        n = np.random.default_rng(SEED+728+j)
        v = b-a*angle+.003*noise_1(y,.019,n)
        u = a+b*angle+.0047*noise_1(h+side*.07,.023,n)
        palm = np.exp(-((u/.060)**2+(v/.043)**2)**1.2)
        thumb = np.exp(-(((u-.056)/.021)**2+((v-.011)/.033)**2))
        fingers = np.zeros_like(y)
        for i in range(4):
            xc = -.036+i*.024+rng.uniform(-.003,.003)
            hh = (.036,.058,.054,.049)[i]
            x = u-xc-.15*v-3.*v*xc
            gap = np.exp(-((v+.013-xc*.13)/.0068)**2)
            fingers += (.94-.48*gap)*np.exp(-((x/.0093)**2+((v+.019)/hh)**4))
            fingers += .33*np.exp(-((x/.0093)**2+((v+.019-hh)/.009)**2))
        # Fingers mark four separate dark streaks. The palm on the
        # opposite face also leaves the gap under the thumb joint clean.
        amt = np.where(side==face,.59*fingers+.19*palm,.51*palm+.43*thumb)
        if j==2:
            rub = np.exp(-(a/.090)**4)
            # The rolled cord got dirty too, especially alongside the patch.
            crown = .194*np.exp(-(h/.007)**2)
            amt += np.where(side>0,.209+crown,.043)*rub
        # Oil skips raised yarn, spreads underneath the rolled seam
        # and works out on the wettest fingertip.
        blot = noise_1(y+.71*h,.017,n)+noise_1(y-.42*h,.024,n)
        ink = np.clip(.90+.107*blot,.56,1.16)
        ink *= 1.-.19*np.exp(-((h-.017)/.0045)**2)
        oil += amt*ink*(.91,1.042,.88)[j]
    return oil


def patina(y,h,side):
    # Water has soaked into permanent folds and leached a few spots.
    rng = np.random.default_rng(SEED)
    y = y+.0012*side
    salt = noise_1(y,.24,rng)*.083 + noise_1(y+h*.12,.064,rng)*.044
    salt += noise_1(y+.17*h,.013,rng)*.028
    dark = np.zeros_like(y)
    for j,place in enumerate(FOLDS):
        rel = y-place+(.19*sin(j*3.7))*(h-.04)
        width = rng.uniform(.008,.032)
        dark += rng.uniform(.065,.22)*np.exp(-(rel/width)**2)
        dark += .095*np.exp(-((rel+.005)/.0045)**2)
    # Water wicked up from the tucked edge. A broken tide mark follows
    # the line at which it dried and climbs at the corners and the patch.
    tide = .062+.007*noise_1(y,.104,rng)+.003*noise_1(y,.017,rng)
    tide -= .021*np.exp(-((np.abs(y)-2.98)/.18)**2)
    tide -= .013*np.exp(-((y-PATCH_CENTRE)/.15)**2)
    reach = np.clip(.5+.26*noise_1(y,.21,rng),.05,1.)
    dark += reach*(.156*np.exp(-((h-tide)/.0063)**2)+.173*np.clip((h-tide)*82.,0,1))
    # Two lockstitch grooves accumulate dirt underneath the threads.
    dark += .205*np.exp(-((h-.079)/.0047)**2)
    dark += .183*np.exp(-((h-.071)/.0024)**2)
    dark += .213*np.exp(-((h-.011)/.0026)**2)
    dark -= .092*np.exp(-(h/.004)**2)
    dark += .235*np.exp(-((Y_END-np.abs(y))/.126)**2)
    # Handling the cord leaves a broad run of engine grease and a few
    # rubbed areas under the heel of a hand or beside the clamp.
    for y0,width,amount in ((-2.33,.24,.15),(-1.315,.18,.133),(-.396,.136,.13),
                            (.564,.27,.12),(.949,.168,.174),(2.64,.192,.112)):
        drag = (y-y0+h*.49)/width
        dark += amount*np.exp(-(drag**4+((h-.007)/.024)**2))
    dark += rubbed(y,h,side)
    return np.clip(.646+salt-dark,.011,.98)


def cloth_form(y,h,side,r):
    # Top follows net_z. The fold underneath puckers between the two seams.
    rng = np.random.default_rng(SEED+3)
    u = h/B.BAND
    anchor = np.clip((Y_END-np.abs(y))/.094,0.,1.)
    lean = .23*np.sin(7*y)+.22*np.cos(5.7*y)
    v = y+lean*h
    folds = np.zeros_like(y)
    for j,place in enumerate(FOLDS):
        dist = (y-place+(.19*sin(j*3.7))*(h-.04))/.016
        folds += (-1)**j*np.exp(-dist**2)*.003
    roll = .001*noise_1(y,.156,rng)+.00044*noise_1(y,.061,rng)
    pucker = noise_1(v,.050,rng)*.00143 + noise_1(v,.019,rng)*.00086
    pucker += np.sin(108*v+u*2.4)*.00057 + .003*np.sin(17*v)*np.cos(30*v)
    x = r*side+anchor*(roll+u*(pucker+folds)+np.sin(u*pi)*.0016*np.sin(23*y))
    x += side*np.sin(pi*u)*(.00054+.00044*noise_1(v,.026,rng))
    hem = noise_1(y,.053,rng)*.00102+noise_1(y,.007,rng)*.00059
    hem += .00064*np.sin(173*y)*np.sin(50*y)
    z = np.array([B.net_z(a) for a in y])-h+anchor*u*hem
    return np.stack((x,y,z),axis=1)


class Binding:
    """Section of the folded header and a sampler to keep stitches on it."""
    def __init__(self):
        self.ys = np.linspace(-Y_END,Y_END,TAPE_STEPS+1)
        self.hs = np.array([h for h,r in SECTION])
        rings = SECTION+SECTION[-1:0:-1]
        h,r = np.tile(rings,(len(self.ys),1)).T
        y = np.repeat(self.ys,len(rings))
        side = np.tile([1.]*len(SECTION)+[-1.]*(len(SECTION)-1),len(self.ys))
        self.skin = cloth_form(y,h,side,r).reshape((len(self.ys),len(rings),3))
        self.grain = np.stack((y,h,.0035*side),axis=1)
        self.fade = patina(y,h,side)

    def thread(self,y,s,row,m):
        # Pick up the oil and grime underneath each stitch.
        i = round((y+Y_END)*TAPE_STEPS/(2*Y_END))
        j = 5 if row==0 else 10
        value = self.fade[i*self.skin.shape[1]+(j*s)%self.skin.shape[1]]
        if value<.25: return m['blackened']
        return m['join' if row==0 and value>.37 else 'selvage']

    def at(self,y,h,s,lift=0.):
        # Interpolate the same pleats and folds sampled by the geometry.
        t = max(0.,min(TAPE_STEPS,(y+Y_END)*TAPE_STEPS/(2.*Y_END)))
        i = min(TAPE_STEPS-1,int(t))
        u = t-i
        j = min(len(SECTION)-2,max(0,int(np.searchsorted(self.hs,h))-1))
        v = (h-self.hs[j])/(self.hs[j+1]-self.hs[j])
        a,b = j*s,(j+1)*s
        sh = self.skin
        p = (1-u)*((1-v)*sh[i,a]+v*sh[i,b])+u*((1-v)*sh[i+1,a]+v*sh[i+1,b])
        return V(p)+X*(lift*s)


def tape(m,cage,cloth):
    p = Part('Tape')
    p.strip(cloth.skin.tolist(),m['linen'],caps=True)
    ob = p.finish(cage)
    point_data(ob,'Grain',cloth.grain)
    point_data(ob,'Bleach',cloth.fade)
    p = Part('Tension cable')
    p.tube([cloth.at(y,0.,1)-Z*.0037 for y in np.linspace(-Y_END,Y_END,COLUMNS//2+2)],
           .0021,m['cable'],5)
    p.finish(cage)


def corner_tabs(m,cage,cloth):
    """Reinforce the pull of the uppermost strap on the two tape ends.
    The paired tabs share one clinch rivet and pinch the folded header.
    """
    p = Part('Corner tabs')
    for end in SIDES:
        drop = B.net_z(end*(Y_END-.014))-tie_z(end,0)
        for side in SIDES:
            def pt(u,v,lift):
                d = .010+.059*u
                h = drop-.006*u+.0117*v*(1.-.17*u**3)
                return cloth.at(end*(Y_END-d),h,side,lift)
            rings = []
            for i in range(13):
                u = i/12
                top = .00242+.00031*sin(u*7+end)
                rings.append([pt(u,v,x) for v,x in (
                    (-1.,-.00015),(-1.,top-.00065),(-.89,top),(.9,top),
                    (1.,top-.00065),(1.,-.00015))])
            p.strip(rings if end*side<0 else rings[::-1],
                    m['belting' if end<0 else 'frap'],caps=True)
            c = pt(.732,0,.00215)
            p.lathe(c,[(-.0013,.0084),(.0005,.0086),(.0017,.0075),
                       (.002,.0053),(.0013,.0041)],m['bronze'],18,
                    axis=X*side,wear=((1,m['zinc']),))
            p.lathe(c,[(.00063,.0049),(.00195,.0045),(.00283,.0025)],
                    m['iron' if side<0 else 'scale'],12,axis=X*side)
            for sign in SIDES:
                p.tube([pt(u,sign*.722,.00253) for u in (.05,.25,.45,.603)],
                        .00051,m['join'],3)
    p.finish(cage)


def turbulence(rng,rows,cols,sy,sx):
    """Separable irregularity in the knit on two length scales."""
    yp,xp = max(2,int(rows/sy)+1),max(2,int(cols/sx)+1)
    a = rng.standard_normal((yp,xp))
    def interp(row,n):
        return np.interp(np.linspace(0,len(row)-1,n),np.arange(len(row)),row)
    return np.array([interp(v,rows) for v in np.array([interp(row,cols) for row in a]).T]).T


def fit_square_panel(cloth):
    """Fit the open weave to the sewn header, retaining cord lengths.

    Use a static distance-constraint solve. The end bindings and the whole
    cable edge stay put. The thicker pair along the foot pulls straight.
    Broken yarns carry no load. This runs only at assembly, in metres.
    """
    rng = np.random.default_rng(SEED+84)
    h,w = ROWS+1,COLUMNS+1
    v,a = np.mgrid[:h,:w]
    frac = v/ROWS
    unit = 2*a/COLUMNS-1
    y = Y_LOOM*(unit+.0126*unit*(1-unit*unit))
    taper = 1.-np.exp(-np.maximum(0,Y_LOOM-np.abs(y))/.156)
    hem = B.BAND-.002
    z = np.array([B.net_z(f) for f in y[0]])[None,:]-hem-(B.MESH_DROP-hem)*frac
    # Pinch and bow between the five bindings. Warp twitches with each course.
    for j in range(h):
        y[j,:w//2] += edge_gap(-1,z[j,0])*(1.-taper[j,:w//2])
        y[j,w//2:] -= edge_gap(1,z[j,-1])*(1.-taper[j,w//2:])
    ripple = turbulence(rng,h,w,13,25)*.0062+turbulence(rng,h,w,7,6)*.00155
    x = frac*taper*ripple
    y += (.0024*turbulence(rng,h,w,4,12)+.0005*rng.standard_normal((h,w)))*taper
    y += .0022*taper*np.sin(v*.78+turbulence(rng,h,w,34,17))
    z += taper*(.0035*turbulence(rng,h,w,8,22)+.00052*rng.standard_normal((h,w))-.002*frac)
    # Persistent pleats from being folded up damp. The bottom draw-cord
    # pulls most of them out. Loops under the blue whippings are shorter,
    # and gather a few adjacent courses toward the repaired knot.
    envelope = taper*np.sin(pi*frac)**.8
    for j,y0 in enumerate(FOLDS):
        v0 = y-y0+rng.uniform(-.14,.14)*(frac-.35)+.021*np.sin((frac+.14*j)*8.)
        slope = v0/rng.uniform(.070,.148)
        pleat = slope*np.exp(-.5*slope**2)*(-1)**j
        x += rng.uniform(.0018,.0046)*envelope*pleat
        z += rng.uniform(.001,.004)*envelope*pleat
    for i,k in DARNING:
        dy,dz = a-i,v-k
        reach = np.exp(-.5*((dy/4.)**2+(dz/3.1)**2))*taper
        y -= reach*(dy*.0021+.0014*dz)
        z += reach*(dz*.002-.0011*dy)
        x += reach*.0025
    # Taut courses resist a narrow transverse fold. Ease the lateral
    # deflections over several squares before tying on the perimeter.
    for _ in range(8):
        x[:,1:-1] = .25*(x[:,:-2]+2.*x[:,1:-1]+x[:,2:])
    p = np.stack((x,y,z),axis=2)
    for i,yy in enumerate(y[0]):
        t = .5*(cloth.at(yy,hem,-1)+cloth.at(yy,hem,1))
        p[0,i] = t
    # Ease into the cross-section of the header.
    p[:,:,0] += np.exp(-frac*9.)*p[0,:,0]
    p[0,:,0] *= .5
    # At a break the surviving cords bend away from the missing junction.
    free = np.ones((h,w),bool)
    for cy,cz in TEARS:
        spread = .0081*np.exp(-.116*((a-cy)**2+(v-cz)**2))
        p[:,:,1] += (a-cy+.31*(v-cz))*spread
        p[:,:,2] -= (v-cz+.25*(a-cy))*spread
        for k in range(cz-3,cz+3):
            for i in range(cy-2,cy+4):
                if split(i,k): free[k,i] = False
    # The rest solve runs once, at build time.
    spans = []
    for axis in (0,1):
        rows = (slice(None,-1),slice(None)) if axis==0 else (slice(None),slice(None,-1))
        cols = (slice(1,None),slice(None)) if axis==0 else (slice(None),slice(1,None))
        tied = free[rows] & free[cols]
        gauge = B.MESH_PITCH if axis else (B.MESH_DROP-hem)/ROWS
        rest = gauge*(1.+.028*rng.standard_normal(tied.shape))
        if axis: rest[-2:] = B.MESH_PITCH
        spans.append((rows,cols,tied,rest))
    # Offset gravity and prestress with a soft bend toward the sewn folds.
    initial = p.copy()
    move = np.zeros_like(p)
    play = np.s_[1:,1:-1]
    for iteration in range(32):
        move.fill(0.)
        for rows,cols,tied,rest in spans:
            d = p[cols]-p[rows]
            sd = np.sqrt(np.sum(d*d,axis=2))
            force = d*(tied*(1-rest/np.maximum(sd,.001)))[:,:,None]
            move[rows] += force
            move[cols] -= force
        # Flexural stiffness of the twinned bottom edge.
        move[-2:,1:-1] += .33*(p[-2:,:-2]+p[-2:,2:]-2.*p[-2:,1:-1])
        move[play] -= .24*(p[play]-initial[play])
        move[:,:,2] -= .000095
        p[play] += move[play]*.322
    return [[V(pt) for pt in line] for line in p]


def split(i,k):
    """A horizontal notch on one side and a short vertical tear on the other."""
    a,b = TEARS
    return ((k==a[1] and a[0]-1<=i<=a[0]+1) or
            (k==a[1]+1 and a[0]<=i<=a[0]+1) or
            (i==b[0] and b[1]-2<=k<=b[1]) or
            (i==b[0]+1 and b[1]-1<=k<=b[1]))


def mesh_knots(grid,m,cage):
    """One folded tab closing each tiny hitch on alternating faces."""
    p = Part('Interlocks')
    rng = Random(SEED+188)
    for k in range(1,ROWS):
        for i,c in enumerate(grid[k]):
            if split(i,k): continue
            other = (-1)**(i+k)
            slope = rng.uniform(-.26,.24)
            h = rng.uniform(.00087,.00133)
            outward = X*(other*.00115)
            edge = (Y+Z*slope)*(-h*other)
            span = (Z-Y*slope)*.00124
            j = len(p.v)
            p.v.extend((c+span,c+outward+edge,c-span,c+outward-edge))
            p.face((j,j+1,j+2,j+3),m['weft' if other>0 else 'mesh'])
    p.finish(cage)


def tie_in(grid,m,cage,cloth):
    # Return through the folded edge at each warp. Not perfectly parallel.
    p = Part('Hitch')
    rng = Random(SEED+249)
    for i,c in enumerate(grid[0][1:-1],1):
        y = c.y
        t = rng.uniform(.0016,.0032)
        h = rng.uniform(.074,.077)
        p.tube([cloth.at(y-t,h,-1,-.0003),c+V((-.0025,-t*.31,-.003)),
               c+V((0,.00045,-.005)),c+V((.0025,.52*t,-.003)),cloth.at(y+t,h,1,-.0003)],
               .00054,m['mesh'],3,guide=Y)
    p.finish(cage)


def run_yarn(p,m,points,radius,phase,column,row):
    """Lay one uninterrupted length. Index the replacement from the warp,
    even if a break splits the length into two pieces on the same course.
    """
    if len(points)<2: return
    start = len(p.f)
    p.tube(points,radius,m['mesh' if row is None else 'weft'],3,phase=phase,
           depth=.652 if row is None else .81)
    seam,first,last = JOIN[0]
    if row is None or not first<=row<=last: return
    weft = Random(SEED+row+463)
    a,b = seam-weft.randint(10,25),seam+weft.randint(4,12)
    left = max(0,a-column)
    right = min(len(points)-1,b-column)
    if right<=left: return
    if m['splice'] not in p.slots:
        p.slots.append(m['splice'])
    slot = p.slots.index(m['splice'])
    p.indices[start+3*left:start+3*right] = [slot]*(3*(right-left))


def panel(m,cage,cloth):
    grid = fit_square_panel(cloth)
    p = Part('Squares')
    rng = Random(SEED+60)
    for vert in (True,False):
        lines = list(zip(*grid)) if vert else grid
        for idx,line in enumerate(lines):
            if not vert and idx in (0,ROWS-1,ROWS): continue
            thread = []
            r = (WARP_R if vert else WEFT_R)*rng.uniform(.90,1.105)
            row = None if vert else idx
            origin = 0
            phase = rng.uniform(0,pi)
            for j,c in enumerate(line):
                i,k = (idx,j) if vert else (j,idx)
                if split(i,k):
                    run_yarn(p,m,thread,r,phase,origin,row)
                    origin = j+1
                    thread = []
                    continue
                swing = (-1)**(j+idx) * (CROSS_OFFSET if vert else -CROSS_OFFSET)
                thread.append(c+X*swing)
            run_yarn(p,m,thread,r,phase,origin,row)
    p.finish(cage)
    mesh_knots(grid,m,cage)
    tie_in(grid,m,cage,cloth)
    p = Part('Footropes')
    for k,r in enumerate(FOOT_RADII,ROWS-1):
        p.tube(grid[k],r,m['bottom' if k==ROWS else 'frap'],5)
    # The dark lower tape wraps over the last few mm of the warp,
    # just above the light tracer. Skewed, with a loose lip at the split.
    rings = []
    for i,(a,b) in enumerate(zip(grid[-1],grid[-2])):
        raised = .0024*exp(-((i-TEARS[1][0])/4.2)**2)
        fold = (b-a).normalized()
        w = .0096+raised+rng.uniform(-.00065,.00065)
        rings.append([a+fold*h+X*d for h,d in (
            (.001,.00149), (w-.0011,.00134+raised), (w,0.),
            (w-.0011,-.00127), (.001,-.00151))])
    p.strip([ring[::-1] for ring in rings],m['frap'],cyclic=False)
    p.finish(cage)
    return grid


def pulled_ends(m,grid,cage,history):
    groups = []
    p = Part('Unravelling')
    rng = Random(SEED+89)
    frizz = Random(SEED+91)
    a,b = TEARS
    i0,k0 = a
    i1,k1 = b
    roots = [(i0,k0-1),(i0+2,k0),(i0-2,k0),(i1-1,k1-1),(i1+2,k1),(i1,k1-3)]
    # The loose ends curl around the sound row below the tear. Alternate
    # sides so each strand can swing through its full arc without threading
    # through a neighbour.
    for n in range(LOOSE):
        i,k = roots[n]
        a = grid[k][i]
        u,v = TEARS[n//3]
        c = grid[v][u]
        span = rng.uniform(.31,.59)
        length = (.027,.016,.042,.018,.031,.038)[n]
        path = [a.lerp(c,min(span,t)) +
                V((.0037*sin(t*7)+YARN_CURL[n]*B.ramp(t,.14,.73),
                   .0016*sin(t*11)-.002*sin(t*(n+3)), -length*t*t))
                for t in np.linspace(0,1,9)]
        path = ease_path(path,2)
        start = len(p.v)
        p.tube(path,.00075,m['mesh' if n%2 else 'splice'],4,taper=.16)
        for j in range(4):
            tip = V((rng.uniform(-.003,.003),rng.uniform(-.004,.004),rng.uniform(-.009,-.001)))
            curve = V((frizz.uniform(-.001,.001),frizz.uniform(-.001,.001),-.00077))
            p.tube([path[-2],path[-1],path[-1]+.55*tip+curve,path[-1]+tip],
                    frizz.uniform(.00023,.00041),m['join' if j%3 else 'weft'],3,taper=.77)
        groups.append((start,len(p.v),a,-Y,max(.013,(a-path[-1]).length)))
    free_threads(p.finish(cage),groups,history,False)


def repairs(m,grid,cage,history):
    """Cobalt whipping and a narrow zigzag of lighter joining cord by the foot."""
    p = Part('Lace')
    groups = []
    for a,(i,k) in enumerate(DARNING):
        c = grid[k][i]
        offset = (-1)**a
        path = [grid[k-1][i],c+Z*.006]
        path += [c+V((.002*sin(t),.002*cos(t),.005-t*.00047)) for t in np.linspace(0,tau*3.5,36)]
        path += [c+V((.004,.007*offset,-.006)),grid[k][i+offset]]
        for u in np.linspace(0,tau*2.4,22):
            path.append(grid[k][i+offset]+V((.0019*cos(u),(u*.00048-.003)*offset,.0019*sin(u))))
        fall = (.028,.029,.014,.022)[a]
        path += [path[-1]+V((.003,.005*offset,-.008)),
                 path[-1]+V((.005,.001*offset,-fall*.60)),
                 path[-1]+V((.003,-.004*offset,-fall))]
        last_wrap = len(p.v)+5*(len(path)-3)
        p.tube(path,(.00133,.00119,.00107,.00125)[a],m['darn'],5,caps=True)
        groups.append((last_wrap,len(p.v),path[-4],-Y,fall))
    # Bleached old linen wound around a few holes stopped from running
    # further by the nearest of the four blue knots. Each section follows
    # the actual distorted squares and passes over and under the junctions.
    i,k = DARNING[0]
    for di,dv,du,dz,num in ((0,0,0,1,7),(0,0,1,0,7),(0,4,1,0,3),
                            (3,0,0,1,4),(-2,3,1,0,2),(5,-2,0,1,3)):
        path = []
        for j in range(num+1):
            point = grid[k+dv+dz*j][i+di+du*j]
            edge = (Z if du else Y)*(.00149*(-1)**j)
            path.extend((point+edge,point+X*.00192*(-1)**j,point-edge))
        p.tube(path,.00091,m['splice' if num==7 else 'frap'],4)
    for i,start,end in JOIN:
        path = []
        for k in range(start,end+1):
            c = grid[k][i]
            sign = (-1)**k
            # The joining line wraps through each course in turn.
            path.extend([c+V((sign*.00198,-.0013,.0041)),
                         c+V((sign*.00273,.00194,.0008)),
                         c+V((sign*.0002,.0027,-.0013)),
                         c+V((-.00259*sign,.00132,-.0029)),
                         c+V((-.00186*sign,-.00123,-.0047))])
        p.tube(path,.00129 if i==JOIN[0][0] else .00096,m['join'],5,caps=True)
        for tip in [path[-1],path[0]]:
            p.tube([tip+V((.0019*sin(t),.0019*cos(t),.0016-.00029*t))
                    for t in np.linspace(0,2*tau,17)],.0009,m['join'],4)
    free_threads(p.finish(cage),groups,history,True)
    pulled_ends(m,grid,cage,history)


def seams(m,cage,cloth):
    """Two straight-stitch runs that pass through both layers of duck."""
    p = Part('Stitching')
    rng = Random(SEED+17)
    for row,h in enumerate(STITCH_DROP):
        for i in range(STITCHES):
            y = (i+.56)/STITCHES * (2*Y_END-.018)-Y_END+.009
            if rng.random()<.013: continue
            ht = h+.0005*sin(24*y)+rng.gauss(0,.00024)
            for s in SIDES:
                at = cloth.at
                a = at(y-.00291,ht,s,-.00017)
                b = at(y+.00291,ht+.00004,s,-.00017)
                c = at(y,ht,s,.00113)
                p.strip([[v+Z*(s*.00073),v-Z*(s*.00073)] for v in (a,c,b)],
                        cloth.thread(y,s,row,m),cyclic=False)
    p.finish(cage)


def reface(m,cage,cloth):
    """A bias-cut piece slipped over a split, whip-stitched on RED's side."""
    p = Part('Pieced seam')
    rng = Random(SEED+24)
    def patch(a,b,lift=0.):
        y = PATCH_CENTRE+.077*a-.004*b+.0012*sin(10*b+2*a)
        h = .039+.036*b+.002*a+.001*sin(6*a+b)
        curl = .006*exp(-((a-.99)**2+(b-1)**2)*14.)
        return cloth.at(y,h,-1,.00121+curl+.00055*cos(9*a+5*b)+lift)
    u,v = 26,16
    rows = [[patch(2*i/u-1,2*j/v-1) for j in range(v+1)] for i in range(u+1)]
    # Face the fabric toward the player on this side of the court.
    p.strip([r[::-1] for r in rows],m['flax'],cyclic=False)
    border = rows[0]+[r[-1] for r in rows[1:]]+rows[-1][-2::-1]+[r[0] for r in rows[-2::-1]]
    p.tube(border,.00078,m['selvage'],4)
    for edge in SIDES:
        for j in range(10):
            b = (j+.5)/5-1
            a = edge*rng.uniform(.85,.93)
            if edge==1 and b>.67: continue
            path = [patch(a,b,-.0014),patch(a,b,.001),patch(edge,b+.046,.0014),
                    patch(1.055*edge,b+.066,-.0027)]
            p.tube(path,.00065,m['darn' if edge<0 and j in (3,4,5,6,7) else 'join'],4)
    for edge in SIDES:
        for i in range(19):
            a = (i+.43)/9.5-1
            if edge>0 and a>.78: continue
            path = [patch(a,edge*.85,-.0016),patch(a,edge*.87,.00063),
                    patch(a+.044,edge*.89,.00068),patch(a+.048,edge*.9,-.0016)]
            p.tube(path,.00055,m['join'],3)
    # Hand overcasting passes all the way through. The reverse shows
    # a run of crooked locking stitches, one length of old shoe thread,
    # and a pair of short ends at the torn corner.
    for edge in SIDES:
        for j in range(9):
            h = .006+.0076*j
            if j==8 and edge==1: continue
            a = PATCH_CENTRE+edge*.074-.004*(h-.04)/.036
            b = a+edge*rng.uniform(.004,.009)
            path = [cloth.at(a,h,1,-.001),cloth.at(a,h,1,.0016),
                    cloth.at(b,h+.003,1,.0012),cloth.at(b,h+.004,1,-.0006)]
            p.tube(path,.00076,m['darn' if edge<0 and j in range(3,7) else 'join'],4)
    for s in SIDES:
        a = PATCH_CENTRE+.075
        place = cloth.at(a,.066,s,.001)
        p.tube([place,place+V((.003*s,.005,-.002)),place+V((.003*s,.005,-.005)),
               place+V((.005*s,.0003,-.008)),place+V((.005*s,.001,-.017))],
               .00079,m['join'],4,taper=.56)
    p.finish(cage)


def frays(m,cage,cloth,history):
    """Nicks in the folded edges. Short staples stand up. Long ones curl."""
    rng = Random(SEED+245)
    p = Part('Frayed hems')
    groups = []
    for centre,w,n in FRAYS:
        s = rng.choice(SIDES)
        bias = rng.uniform(-.006,.007)
        for i in range(n):
            y = rng.uniform(centre-w,centre+w)
            side = s if rng.random()<.72 else -s
            high = rng.random()<.15
            h = rng.uniform(.001,.0055) if high else rng.uniform(.076,.080)
            root = cloth.at(y,h,side,-.0002)
            length = rng.uniform(.003,.014)*(.59 if high else 1.)
            travel = V((side*rng.uniform(.001,.005),bias+rng.uniform(-.006,.006),
                        length if high else -length))
            arc = V((side*rng.uniform(.0007,.004),rng.uniform(-.004,.003),rng.uniform(-.002,.002)))
            # The top is handled frequently. Short flattened nap here,
            # longer uncombed tufts along the lower folded edge.
            if high:
                travel *= .55
                arc *= .64
            end = root+travel
            back = V((side*rng.uniform(-.003,.0014),rng.uniform(-.002,.002),
                      rng.uniform(-.002,.0001) if high else rng.uniform(-.0006,.003)))
            mat = m[rng.choice(('join','selvage','flax','flax'))]
            pts = [root,root+travel*.32+arc*.73,root+travel*.72+arc,end+back]
            p.tube(pts,rng.uniform(.00019,.00048),mat,3,taper=.64)
        if n>=25:
            a = centre-rng.uniform(.008,.024)
            b = centre+rng.uniform(.012,.022)
            path = []
            drop = rng.uniform(.014,.029)
            bend = rng.uniform(-.35,.47)
            for j in range(15):
                f = j/14
                c = cloth.at(a+(b-a)*f,.077,s,-.00018)
                # Hang below the chord between the snags.
                path.append(c+V((.005*s,.003*sin(8*f),-drop*(1+bend*(2*f-1))))*sin(f*pi))
            start = len(p.v)
            p.tube(path,.00074,m['flax'],4)
            groups.append((start,len(p.v),path[0],(path[0]-path[-1]).normalized(),drop))
    # Two places where the turn-under has actually come open, exposing
    # the lighter reverse of the cloth. Follow the exact pleat, then curl
    # away from it and let the longest unpicked yarn whip independently.
    for s,y0,span in ((-1,-2.469,.094),(1,-1.029,.129)):
        sites = np.linspace(-1,1,26)
        def nick(a):
            y = y0+span*.5*a
            # Only a thin sliver of the fold remains. Break it at a split
            # and keep the exposed warp bound by two surviving threads.
            pinch = 1.-.81*exp(-((a+.102)/.125)**2)
            lift = .00039+.0035*(1-a*a)*pinch
            drop = (.0027+.0019*sin(5.3*a)+.0013*cos(21*a))*(1-a*a)*pinch
            rim = cloth.at(y,.079,s,lift)-Z*drop
            return [cloth.at(y,.0747,s,-.00056),cloth.at(y,.077,s,lift*.88),
                    rim+X*s*.00059, rim-Z*.00081, cloth.at(y,.078,s,-.0002)]
        rolls = [nick(a) for a in sites]
        for chunk in (rolls[:12],rolls[13:]):
            p.strip(chunk if s>0 else chunk[::-1],m['under'],cyclic=False,caps=True)
        for a,b,depth in ((4,15,.007),(10,21,.012)):
            path = []
            for j in range(a,b+1):
                t = (j-a)/(b-a)
                path.append(rolls[j][3]+V((s*.0027,0,-depth))*sin(t*pi))
            p.tube(path,.00058,m['join' if a==4 else 'frap'],4)
        for i in range(2,23):
            if i==12: continue
            root = rolls[i][3]
            length = rng.uniform(.005,.021)*(1.-sites[i]**2)
            sag = root+V((s*.002,rng.uniform(-.004,.008),-length))
            p.tube([root,root.lerp(sag,.45)+V((s*.003,.002,0.)),sag,
                    sag+V((.001,rng.uniform(-.005,.005),-.001))],
                   rng.uniform(.00024,.00059),m[rng.choice(('selvage','flax','join'))],3,taper=.8)
        start = len(p.v)
        root = rolls[10][3]
        path = [root,root+V((s*.004,.006,-.006)),root+V((s*.008,.006,-.013)),
                root+V((s*.009,.002,-.020)),root+V((s*.010,.004,-.032)),
                root+V((s*.009,.011,-.038))]
        p.tube(ease_path(path,2),.00081,m['join'],4,taper=.38)
        for j in range(3):
            tip = path[-1]+V((s*.002,rng.uniform(-.001,.005),rng.uniform(-.007,-.002)))
            p.tube([path[-2].lerp(path[-1],.8),path[-1],tip],.0003,m['flax'],3,taper=.7)
        groups.append((start,len(p.v),root,-Y,.039))
    free_threads(p.finish(cage),groups,history,True)


def ease_path(pts, steps=4):
    # Through the points, with a soft departure from either contact.
    out = []
    for i in range(len(pts)-1):
        a,b,c,d = pts[max(0,i-1)],pts[i],pts[i+1],pts[min(i+2,len(pts)-1)]
        u,v = (c-a)*.5,(d-b)*.5
        span = (c-b).length
        u *= min(1.,1.25*span/max(.00001,u.length))
        v *= min(1.,1.25*span/max(.00001,v.length))
        for k in range(steps):
            t=k/steps
            out.append(b.lerp(c,t*t*(3.-2.*t))+u*(t*(1-t)**2)-v*(t*t*(1-t)))
    return out+[pts[-1]]


def cable_tail(m,s):
    """Down the outer face. Thimble, crimp ferrule, small belaying cleat."""
    p = Part('Downhaul '+str(s))
    o = V((0,s*B.POST_Y,B.FLOOR_Z))
    def pt(x,y,z): return o+V((x,s*y,z))
    def top(x,y,z): return pt(x,y,z+B.NET_H)
    # From the hem over a low pulley, through a fairlead to the cleat.
    q = [top(0,-.0235,-.0102)]
    q.extend(top(0,.0096*sin(t),-.006+.0096*cos(t)) for t in np.linspace(-.59,.261,15))
    reach = [top(.001,.022,-.002),top(.003,.029,-.005),top(.004,.034,-.012),top(.004,.036,-.025),
          pt(.004,.036,EYE_H),pt(.004,.036,1.40),pt(.006,.044,1.29),
          pt(.007,.041,1.06),pt(.008,.039,.775),pt(.006,.039,.49),pt(.011,.035,.26),
          pt(.0125,.031,.175)]
    # The entry and exit tangents must meet the wheel exactly. A spline
    # here would double back on itself between the widely spaced points.
    run = q+ease_path(reach,3)
    first = len(p.f)
    p.tube(run,.00258,m['cable'],8)
    # The wire ends at the crimp. A weathered plait, lighter where the
    # operator has drawn it through gloved hands, runs down to the cleat.
    p.slots.append(m['haul'])
    for i,a in enumerate(run[:-1]):
        if a.z<=EYE_H-.034:
            p.indices[first+i*8:first+i*8+8] = [p.slots.index(m['haul'])]*8
    def seat(z):
        for a,b in zip(run,run[1:]):
            if a.z>=z>=b.z:
                return a.lerp(b,(a.z-z)/(a.z-b.z)),(a-b).normalized()
    # Two seized ends. One is a replacement with a blued thimble and
    # brass keeper. The other has been stopped with bitumen and twine.
    c,ax = seat(1.394 if s<0 else 1.414)
    p.lathe(c,[(-.021,.0037),(-.020,.0048),(-.012,.0048),(-.010,.0056),
               (.009,.0056),(.010,.0052),(.015,.0052),(.016,.0036)],
            m['iron' if s<0 else 'bronze'],14,axis=ax,wear=((4,m['zinc']),))
    path = []
    for a in np.linspace(0,5*tau,46):
        path.append(c+.0057*(cos(a)*X+sin(a)*Y)+ax*(-.0085+.00052*a))
    p.tube(path,.00107,m['frap' if s>0 else 'join'],4)
    if s<0:
        # The short cut end is tucked against the serving.
        p.tube([c+V((.004,0,-.005)),c+V((.006,-.004,-.017)),
                c+V((.010,-.006,-.038)),c+V((.010,-.009,-.047))],
               .00204,m['haul'],6,caps=True,taper=.21)
    c,ax = seat(.226 if s<0 else .250)
    p.lathe(c,[(-.013,.0026),(-.012,.0041),(-.006,.0041),(-.004,.0035),
              (.003,.0035),(.004,.0041),(.011,.0041),(.012,.0027)],
             m['bronze' if s<0 else 'cap'],12,axis=ax,wear=((2,m['scale']),))
    # One swaged sleeve at the cable splice on each side.
    p.lathe(pt(.004,.036,EYE_H-.045),[(0,.0038),(.001,.005),(.006,.005),(.0065,.0042),
              (.007,.005),(.018,.005),(.0186,.0042),(.019,.005),(.023,.005),(.024,.004)],
              m['iron'],10,wear=((3,m['zinc']),(6,m['zinc'])))
    p.lathe(pt(.004,.036,EYE_H-.049),[(0,.0034),(.004,.0039)],m['cap'],12)
    # Stud under the cleat and a worn horn either side.
    p.lathe(pt(0,.022,.143),[(-.002,.013),(.003,.013),(.005,.008),(.012,.007)],
            m['iron'],16,axis=Y*s)
    horn = [pt(0,.045,.113),pt(0,.037,.126),pt(0,.034,.14),pt(0,.034,.15),
            pt(0,.038,.165),pt(0,.046,.177)]
    p.tube(ease_path(horn),.00513,m['oxide'],10,caps=True)
    for i in (0,-1):
        az = (horn[i]-horn[i-1 if i else 1]).normalized()
        p.lathe(horn[i], [(-.004,.0051),(-.002,.0056),(0,.0055),(.001,.0047),(.0017,.003)],
                m['scale'],12,axis=az)
    # Figure-eight around the two horns. The return strand crosses on top.
    path = [pt(.0125,.031,.175),pt(.012,.030,.164),pt(.007,.0298,.157),
            pt(0,.02736,.157),pt(-.007,.0301,.156),pt(-.008,.038,.154),
            pt(0,.043,.1425),pt(.008,.038,.132),pt(.007,.031,.129),
            pt(0,.0282,.128),pt(-.007,.031,.126),pt(-.008,.038,.126),
            pt(-.004,.046,.133),pt(.001,.050,.144),pt(.007,.046,.154),
            pt(.008,.039,.164),pt(.005,.032,.166),pt(-.002,.030,.166),
            pt(-.008,.034,.166),pt(-.011,.042,.158),pt(-.014,.044,.139),
            pt(-.014,.041,.116),pt(-.011,.040,.083),pt(.001,.043,.059),
            pt(.004,.052,.029),pt(.009,.058,.019),pt(.013,.062,.0166)]
    # Both tails lie on the flat annulus, clear of the studs and bent washers.
    if s<0:
        path += [pt(x,y,.01658) for x,y in ((.019,.071),(.030,.078),(.044,.080),
                 (.058,.072),(.067,.061),(.071,.047),(.069,.037),(.062,.029))]
    else:
        path += [pt(x,y,.01658) for x,y in ((.016,.072),(.010,.080),
                  (-.007,.085),(-.017,.090))]
    p.tube(ease_path(path),.00258,m['haul'],8,caps=True)
    direction = (path[-1]-path[-2]).normalized()
    p.lathe(path[-1],[(-.008,.00256),(-.007,.00276),(-.001,.00276),(0,.0026)],
            m['cap'],9,axis=direction)
    age_steel(p.finish(),s)


def air_load(t,y):
    """Pressure from the far side, in gusts with different travel times."""
    rng = np.random.default_rng(WIND_SEED)
    pressure = np.zeros((len(t),len(y)))
    for strength,duration,lag in ((.119,.745,.144),(.043,.243,.34),(.014,.117,-.19)):
        at = t[:,None]+lag*y[None,:]
        gust = noise_1((at-8.)*.172,duration*.172,rng)
        # One pass of temporal smoothing prevents sharp corners in the force.
        w = np.hanning(max(3,int(AIR_HZ*duration*.66)))
        w /= np.sum(w)
        blur = np.stack([np.convolve(col,w,mode='same') for col in gust.T],axis=1)
        pressure += strength*blur
    return pressure


def impact_load(t,y,scale=1.):
    # Toward TEAL, with a short rebound. Neither crossing is an impulse.
    boot = np.zeros((len(t),len(y)))
    for cue,side,strength in IMPULSES:
        at = B.T(cue)
        x0,y0,_ = B.footmark(B.RED,side,at)
        u = np.maximum(0.,t-at-.016*abs(x0))
        width = .293+.059*abs(x0)
        jet = np.exp(-.5*((y-y0)/width)**2)
        shove = np.where(u<.066,np.sin(pi*u/.066)**2,0.)
        pull = np.where((u>.055)&(u<.187),.48*np.sin(pi*(u-.055)/.132)**2,0.)
        boot += scale*strength*(shove-pull)[:,None]*jet
    return boot


def cable_solution():
    """Integrate one continuous performance on a fixed story-time grid.

    Rows of the field are sway at top and hem, vertical cable travel,
    then transverse travel at half depth. The middle of the mesh lags
    under the load and recovers faster than the heavier foot binding.
    Results are sampled once at assembly and stored in the blend as shapes.
    """
    n = PIN_GRID[1]
    step = 1./AIR_HZ
    times = np.arange(START_AIR,B.T(B.SHOTS['S7'][1])+.20,step)
    y = np.linspace(-B.POST_Y,B.POST_Y,n)
    dy = y[1]-y[0]
    v = np.zeros((4,n))
    u = np.zeros_like(v)
    hist = np.empty((len(times),4,n))
    air = air_load(times,y)
    kick = impact_load(times,y)
    force = np.stack((1.08*air+10.4*kick, .79*air+5.6*kick,
                      .176*air+7.5*kick, 1.29*air+7.4*kick),axis=1)
    # The acceleration reaches the tape through the panel.
    shift = int(.054*AIR_HZ)
    force[shift:,0] = force[:-shift,0]
    force[shift:,2] = force[:-shift,2]
    force[shift//2:,3] = force[:-(shift//2),3]
    tension = B.G*dy**2/(2.*(B.net_z(dy)-B.net_z(0.)))
    c2 = np.array((tension, FOOT_SPEED**2, tension, 3.24**2))[:,None]
    decay = np.array((3.2,3.7,4.35,4.8))[:,None]
    # Leave two dead cells at each end so even B-spline support at the
    # sewn selvedge contributes zero displacement from movable cells.
    active = slice(3,-3)
    for i,f in enumerate(force):
        curve = (u[:,2:-4]+u[:,4:-2]-2.*u[:,active])/(dy*dy)
        a = c2*curve - decay*v[:,active]+f[:,active]
        a[1] += 12.7*(u[0,active]-u[1,active])+8.2*(u[3,active]-u[1,active])
        a[3] += 42.*(u[0,active]+u[1,active]-2.*u[3,active])
        v[:,active] += step*a
        u[:,active] += step*v[:,active]
        hist[i] = u
    return hist


def displacement(t,hist):
    idx = (t-START_AIR)*AIR_HZ
    i = int(idx)
    return hist[i]+(idx-i)*(hist[i+1]-hist[i])


def sample_times():
    handles = list(B.frames())
    for f,t in B.frames():
        if f<=B.N and -.05<t-B.T(B.TOUCH2)<1.16:
            handles.extend((f+dt,B.now(f+dt)) for dt in (.25,.50,.75))
    return sorted(handles)


def free_thread_angles(groups,hist,top):
    """Small damped pendulums carried by the moving net. In story seconds.

    The long plucks caught on both ends swing from their chord. Broken yarn
    pivots at its last knot. The lightest pieces are most exposed to the air.
    """
    y = np.array([pivot.y for start,end,pivot,axis,length in groups])
    length = np.array([l for _,_,_,_,l in groups])
    t = START_AIR+np.arange(len(hist))/AIR_HZ
    iy = np.rint((y/B.POST_Y+1.)*(PIN_GRID[1]-1)*.5).astype(int)
    accel = np.gradient(np.gradient(hist[:,0 if top else 1,iy],axis=0),axis=0)*AIR_HZ**2
    shove = impact_load(t,y)
    wind = air_load(t,y)
    drive = wind*(5.7 if top else 3.1)+1.94*shove-accel*.48
    fall = B.G/length
    drag = np.sqrt(fall)*(.84 if top else .61)
    angle = np.zeros_like(y)
    velocity = angle.copy()
    result = np.zeros_like(drive)
    for i,force in enumerate(drive):
        velocity += (force/length-angle*fall-drag*velocity)/AIR_HZ
        angle += velocity/AIR_HZ
        result[i] = angle
    return .28*np.tanh(result/.28)


def free_threads(ob,groups,hist,top):
    """Rotate just the loose spans. Two deltas keep the length intact."""
    basis = ob.shape_key_add(name='NET_Rest')
    keys = ob.data.shape_keys
    keys.name = ob.name+' swing'
    angles = free_thread_angles(groups,hist,top)
    times = sample_times()
    samples = np.stack([displacement(t,angles) for f,t in times])
    for i,(start,end,origin,axis,length) in enumerate(groups):
        along = ob.shape_key_add(name='NET_Tangent %d'%i,from_mix=False)
        back = ob.shape_key_add(name='NET_Return %d'%i,from_mix=False)
        along.slider_min = -1.
        for j in range(start,end):
            p = basis.data[j].co
            radius = p-origin
            # Rodrigues rotation in the plane perpendicular to the hinge.
            side = axis.cross(radius)
            along.data[j].co = p+side
            back.data[j].co = p+axis.cross(side)
        for (f,t),a in zip(times,samples[:,i]):
            along.value = sin(a)
            back.value = 1.-cos(a)
            along.keyframe_insert(data_path='value',frame=f)
            back.keyframe_insert(data_path='value',frame=f)
    B.linear(keys)
    keys.animation_data.action.name = ob.name+' lag'


def breathe(history):
    """Baked lattice sampled in set space. Zero weight at both standards."""
    nx,ny,nz = PIN_GRID
    la = bpy.data.lattices.new('NET_Tension')
    la.points_u,la.points_v,la.points_w = PIN_GRID
    ob = bpy.data.objects.new('NET_Tension',la)
    B.collection('NET').objects.link(ob)
    ob.location = (0,0,.96)
    dx,dy,dz = (.14,2*B.POST_Y/(ny-1),.123)
    ob.scale = (dx,dy,dz)
    ob.display_type = 'WIRE'
    basis = ob.shape_key_add(name='NET_Rest')
    basis.interpolation = 'KEY_LINEAR'
    keys = la.shape_keys
    keys.name = 'NET_Air'
    keys.use_relative = False
    rest = np.empty(len(la.points)*3,dtype='f')
    basis.data.foreach_get('co',rest)
    rest = rest.reshape((nz,ny,nx,3))
    y = np.linspace(-B.POST_Y,B.POST_Y,ny)
    top = np.array([B.net_z(a) for a in y])[None,:,None]
    z = .96+rest[:,:,:,2]*dz
    d = np.clip((top-z-B.BAND)/(B.MESH_DROP-B.BAND),0,1)
    for frame,t in sample_times():
        shape = ob.shape_key_add(name='NET_Story %06.2f'%frame,from_mix=False)
        shape.interpolation = 'KEY_LINEAR'
        co = rest.copy()
        high,low,up,middle = displacement(t,history)[:,:,None]
        bow = middle-.5*(high+low)
        co[:,:,:,0] += (high+(low-high)*d+4*d*(1.-d)*bow)/dx
        # To second order, a displaced hanging span lifts by the integral
        # of its squared slope divided by two. This keeps the foot cord
        # from stretching when the ribbon above recoils.
        slope = low-high+4.*bow
        lift = d*(slope**2-8.*slope*bow*d+(64./3.)*(bow*d)**2)
        co[:,:,:,2] += (up+lift/(2.*(B.MESH_DROP-B.BAND)))/dz
        shape.data.foreach_set('co',co.ravel())
        keys.eval_time = shape.frame
        keys.keyframe_insert(data_path='eval_time',frame=frame)
    B.linear(keys)
    keys.animation_data.action.name = 'NET_Story seconds'
    return ob


def build():
    B.collection('NET')
    m = materials()
    history = cable_solution()
    cage = breathe(history)
    for s in SIDES:
        flange(m,s)
        post(m,s)
        straps(m,s,history)
        binding(m,s,cage)
        cable_tail(m,s)
    cloth = Binding()
    tape(m,cage,cloth)
    corner_tabs(m,cage,cloth)
    grid = panel(m,cage,cloth)
    repairs(m,grid,cage,history)
    seams(m,cage,cloth)
    reface(m,cage,cloth)
    frays(m,cage,cloth,history)
