"""Replaceable finishes for TEAL's castings and her two spring leaves.

Only apply() is public. Material choices are local to their owners, in particular
the blackened parts inside the instrument share stock with the external joints.
All dimensions of the patterns and of the sheet stock below are in millimetres.
"""
import math
import re
import bpy
import numpy as np

_MARK = 'TEAL_foundry'
_STOCK = 'TEAL_strip_stock'
_MM = .001
_SECTION = 32


def _name(item):
    return re.sub(r'(?:\.\d{3})+$', '', item.name)


def _color(code):
    def linear(n):
        x = int(code[n:n+2], 16) / 255.
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055)**2.4
    return linear(0), linear(2), linear(4), 1.


class _Nodes:
    def __init__(self, tree):
        self.tree = tree
        self.heights = {}

    def node(self, kind, label='', **settings):
        n = self.tree.nodes.new(kind)
        n.label = label
        for k, v in settings.items():
            setattr(n, k, v)
        return n

    def wire(self, n, i, src):
        dst = n.inputs[i]
        if isinstance(src, bpy.types.NodeSocket):
            self.tree.links.new(src, dst)
        else:
            dst.default_value = _color(src) if isinstance(src, str) and dst.type == 'RGBA' else src
        return n

    def place(self, n, column):
        y = self.heights.get(column, 0)
        n.location = (column * 226, y)
        self.heights[column] = y - (390 if n.type in ('TEX_NOISE','TEX_IMAGE','VALTORGB') else 262)

    def layout(self):
        depth = {n: 0 for n in self.tree.nodes}
        for n in self.tree.nodes:
            depth[n] = max((depth[l.from_node] + 1 for i in n.inputs for l in i.links), default=0)
            self.place(n, depth[n])

    def op(self, mode, a, b=None, c=None):
        n = self.node('ShaderNodeMath', operation=mode)
        for i, val in enumerate((a, b, c)):
            if val is not None:
                self.wire(n, i, val)
        return n.outputs[0]

    def vec(self, mode, a, b=None):
        n = self.node('ShaderNodeVectorMath', operation=mode)
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 'Scale' if mode == 'SCALE' else 1, b)
        return n.outputs['Value' if mode in ('DOT_PRODUCT','LENGTH','DISTANCE') else 'Vector']

    def xyz(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, val in enumerate((x, y, z)):
            self.wire(n, i, val)
        return n.outputs[0]

    def split(self, v):
        return tuple(self.wire(self.node('ShaderNodeSeparateXYZ'), 0, v).outputs)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def add(self, a, b):
        return self.op('ADD', a, b)

    def mad(self, a, b, c):
        return self.op('MULTIPLY_ADD', a, b, c)

    def span(self, f, lo, hi, start=0., end=1., smooth=False):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR', clamp=True)
        for i, val in enumerate((f, lo, hi, start, end)):
            self.wire(n, i, val)
        return n.outputs[0]


def _end_mesh(wide, material):
    """Flat resonator. First section mates with the last swept section."""
    # z at centre, half width, half thickness, shear at the cut
    stages = ([(167, 10.8, 1.55, 0), (185, 10.65, 1.55, 0), (199, 10.3, 1.55, 0),
               (212.8, 9.9, 1.55, -7.16), (213.39, 9.7, 1.39, -7.16),
               (213.83, 9.28, .92, -7.16)] if wide else
              [(167, 5.4, 1.32, 0), (177, 5.4, 1.32, 0), (218.4, 5.08, 1.32, 1.42),
               (219.06, 4.92, 1.22, 1.42), (219.54, 4.52, .72, 1.42)])
    v, faces, stock = [], [], []
    c, s = math.cos(math.radians(25)), math.sin(math.radians(25))
    N = _SECTION
    for i, (z, hw, ht, slope) in enumerate(stages):
        for j in range(N):
            angle = (j+.5)*math.tau/N
            a, b = math.cos(angle), math.sin(angle)
            x = math.copysign(hw-.62,a) + .62*a
            y = math.copysign(ht-.62,b) + .62*b
            h = z + slope*x/hw
            v.append(((x*c+y*s)*_MM, (y*c-x*s)*_MM, (h-167)*_MM))
            stock.append((x*_MM,y*_MM,h*_MM))
            if i:
                k, p = (i-1)*N + j, (i-1)*N + (j+1)%N
                faces.append((k,p,p+N,k+N))
    faces.append(tuple(range(len(v)-N,len(v))))
    mesh = bpy.data.meshes.new('TEAL_Sheared blade')
    mesh.from_pydata(v, [], faces)
    mesh.materials.append(material)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.attributes.new(_STOCK,'FLOAT_VECTOR','POINT').data.foreach_set('vector', np.asarray(stock,'f').ravel())
    mesh.update()
    mesh.set_sharp_from_angle(angle=math.radians(50))
    return mesh


def _blade(wire, wide, material):
    """Sweep the existing keyed points. Transport the width vector by the
    same minimal rotation from +Z as the original rigid receiver. This keeps
    the rolled edges in register all the way through a spring return.
    """
    wire.data.bevel_depth = 0.
    tree = bpy.data.node_groups.new('TEAL_Spring strip', 'GeometryNodeTree')
    for direction in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket(name='Geometry', in_out=direction, socket_type='NodeSocketGeometry')
    g = _Nodes(tree)
    def remember(geo, name, field, typ='FLOAT_VECTOR'):
        node = g.node('GeometryNodeStoreNamedAttribute', name, data_type=typ, domain='POINT')
        g.wire(node,'Geometry',geo)
        g.wire(node,'Name',name)
        g.wire(node,'Value',field)
        attr = g.node('GeometryNodeInputNamedAttribute',name,data_type=typ)
        g.wire(attr,'Name',name)
        return node.outputs[0], attr.outputs['Attribute']

    path = g.node('NodeGroupInput').outputs[0]
    pos = g.node('GeometryNodeInputPosition').outputs[0]
    tangent = g.node('GeometryNodeInputTangent').outputs[0]
    index = g.node('GeometryNodeInputIndex').outputs[0]
    path, ctr = remember(path, 'bending axis', pos)
    path, axis = remember(path, 'spring tangent', tangent)
    path, station = remember(path, 'strip station', index, 'FLOAT')
    circle = g.node('GeometryNodeCurvePrimitiveCircle', 'Section samples')
    g.wire(circle, 'Resolution',_SECTION)
    g.wire(circle, 'Radius',1.)
    profile, xy = remember(circle.outputs[0], 'rounding', pos)
    sweep = g.node('GeometryNodeCurveToMesh')
    g.wire(sweep,'Curve',path)
    g.wire(sweep,'Profile Curve',profile)
    mesh = sweep.outputs[0]
    # Radial samples half a division off the corners. The dies roll a
    # constant .62 radius regardless of the width at that station.
    a,b = math.cos(math.pi/_SECTION), math.sin(math.pi/_SECTION)
    def section(orient, half):
        val = g.vec('DOT_PRODUCT',xy,orient)
        d = g.op('SIGN',val)
        return g.mad(.00062,g.op('SUBTRACT',val,d),g.mul(d,half))
    t = g.span(station,0,13,1,0)
    half = g.mad(g.mul(t,t), -.0068 if wide else -.0019, .0108 if wide else .0054)
    x = section((a,-b,0.),half)
    y = section((b,a,0.),.00155 if wide else .00132)
    rest = g.xyz(x,y,g.mul(.167/16,station))
    mesh,_ = remember(mesh,_STOCK,rest)
    c,s = math.cos(math.radians(25)), math.sin(math.radians(25))
    flat = g.vec('ADD',g.vec('SCALE',(c,-s,0),x),g.vec('SCALE',(s,c,0),y))
    bisector = g.vec('NORMALIZE',g.vec('ADD',axis,(0.,0.,1.)))
    v = g.vec('SUBTRACT',flat,g.vec('SCALE',bisector,g.mul(2.,g.vec('DOT_PRODUCT',flat,bisector))))
    place = g.node('GeometryNodeSetPosition', 'Form leaf around spring axis')
    g.wire(place,'Geometry',mesh)
    g.wire(place,'Position',g.vec('ADD',ctr,v))
    smooth = g.node('GeometryNodeSetShadeSmooth')
    g.wire(smooth,'Geometry',place.outputs[0])
    shade = g.node('GeometryNodeSetMaterial')
    g.wire(shade,'Geometry',smooth.outputs[0])
    g.wire(shade,'Material',material)
    g.wire(g.node('NodeGroupOutput'),'Geometry',shade.outputs[0])
    g.layout()
    wire.modifiers.new('TEAL_Tempered strip','NODES').node_group = tree


def _casting(retainer, material):
    """Dress the face in the three open spans between the bayonets.
    The rolled edges stop above the inner lip and short of the light pipe.
    """
    verts, faces = [], []
    # Profile of the flanges and the recessed back. The old retaining
    # ring seats under it, with relief for the narrow wire and raised
    # burrs around the land at r = 84.
    section = [(119.55,86.9),(120.80,87.5),(121.23,87.42),(121.54,87.16),
               (121.68,86.74),(121.68,72.94),(121.57,72.58),(121.25,72.31),
               (120.85,72.27),(120.27,72.43),(120.52,73.05),(120.86,73.60),
               (121.04,74.28),(121.16,75.25),(121.16,82.33),(121.29,82.66),
               (121.29,85.42),(121.19,85.54),(120.98,85.68),(120.67,85.83),
               (120.09,86.06)]
    for start, stop in [(12.,79.55),(132.,193.),(245.,319.58)]:
        # A short bevel on each sheared end
        count = len(section)
        a0 = len(verts)
        angles = [start,start+.14,start+.37,*np.linspace(start+.62,stop-.62,84),
                  stop-.37,stop-.14,stop]
        for j,deg in enumerate(angles):
            t = math.radians(deg)
            k = min(j,len(angles)-1-j)
            turn = (.298,.102,.027,0)[min(3,k)]
            for i,(x,r) in enumerate(section):
                p = len(verts)
                verts.append(((x-(turn if 1<=i<=8 else 0.))*_MM,r*math.cos(t)*_MM,r*math.sin(t)*_MM))
                if j:
                    q = p-1 if i else p+count-1
                    faces.append((q-count,q,p,p-count))
        faces.extend([tuple(range(a0,a0+count)), tuple(range(len(verts)-1,len(verts)-count-1,-1))])
    mesh = bpy.data.meshes.new('TEAL_Cast rim')
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(material)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.update()
    mesh.set_sharp_from_angle(angle=math.radians(50))
    o = bpy.data.objects.new('TEAL_Lens_Cast rim',mesh)
    retainer.users_collection[0].objects.link(o)
    o.parent = retainer
    o[_MARK] = True


class _Stamp:
    """Lay out broad damage on a flat blank or a developed surface.
    R is depth of paint loss, G is ingrained dirt, B is fine scoring.
    The packed fields are sampled in manufacturing coordinates.
    """
    def __init__(self, name, bounds, rate, seed):
        self.name, self.bounds = name, bounds
        x, y, w, h = bounds
        self.rng = np.random.default_rng(seed)
        self.width, self.height = round(rate*w),round(rate*h)
        self.u = x+(np.arange(self.width,dtype='f')[None,:]+.5)/rate
        self.v = y+(np.arange(self.height,dtype='f')[:,None]+.5)/rate
        self.r,self.g,self.b = np.zeros((3,self.height,self.width),'f')
        self.flake = self.grain(4.2)*.095+self.grain(1.8)*.071+self.grain(.62)*.060+self.grain(.22)*.048
        self.smudge = self.grain(7.)*.16+self.grain(1.8)*.14+self.grain(.57)*.085

    def grain(self, size):
        x,y,w,h = self.bounds
        def plane(uv):
            u = uv/size+1
            i = u.astype(np.int32)
            a = u-i.astype('f')
            return i, a*a*(3-2*a)
        i,a = plane(self.u-x)
        j,b = plane(self.v-y)
        t = self.rng.standard_normal((int(h/size)+4,int(w/size)+4),dtype='f')
        # Separate the interpolations to keep the build light.
        q = (1.-a)*t[:,i[0]] + a*t[:,i[0]+1]
        return (1.-b)*q[j[:,0]]+b*q[j[:,0]+1]

    def dab(self, target, x,y, rx,ry, value=1., skew=0., power=2.):
        u = (self.u-x) / rx
        v = (self.v-y) / ry
        if skew:
            u = u-v*skew
        loss = value*(1.-.50*(np.abs(u)**power+np.abs(v)**power))
        np.maximum(target,loss,out=target)

    def drag(self, x,y, dx,dy, count, width, extent, length=.6, relief=1.):
        """Several skips of a burr in the same direction of travel."""
        n = math.hypot(dx,dy)
        u,v = dx/n,dy/n
        for _ in range(count):
            f = self.rng.uniform(0.,1.)
            off = self.rng.normal() * extent
            a,b = x+f*dx-v*off,y+f*dy+u*off
            r = self.rng.uniform(.28,1.) * width
            l = self.rng.uniform(.05,length)*n
            tilt = self.rng.normal()*.043
            lo,hi = np.searchsorted(self.u[0], (a-l-1,a+l+1))
            j,k = np.searchsorted(self.v[:,0], (b-l-1,b+l+1))
            if lo>=hi or j>=k:
                continue
            p,q = self.u[:,lo:hi]-a,self.v[j:k]-b
            along,side = u*p+v*q,v*p-u*q
            d = (along/l)**2 + ((side+tilt*along)/r)**2
            s = self.b[j:k,lo:hi]
            np.maximum(s,(1.-d)*relief*self.rng.uniform(.43,1.),out=s)

    def pack(self):
        data = np.ones((self.height,self.width,4),'f')
        data[:,:,0] = self.r
        data[:,:,1] = self.g
        data[:,:,2] = self.b
        np.clip(data,0.,1.,out=data)
        im = bpy.data.images.new('TEAL_'+self.name, width=self.width, height=self.height, alpha=False)
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(data.ravel())
        im.pack()
        return im,self.bounds


def _clip(i):
    # Axes u along the tongue, v out from the glass. Bolt at (-12,1.8).
    t = _Stamp(('Latch','Service','Keeper')[i]+' pitting',(-40,-20,80,40),11,439+i)
    x,y = t.u,t.v
    bolt = np.hypot(x+12,y-1.8)
    key = np.hypot(np.maximum(0.,abs(x-19)-7),y+1)
    # Measure wear only over actual plate exposed outside the screw and slot.
    edges = [(-37,14),(-35,-6),(-27,-13),(16,-13),(36,-9),(36,3),(26,5),(21,16),(-16,17)]
    if i==1:
        edges = [(-36,14),(-35,-6),(-28,-13),(17,-13),(34,-8),(34,4),(25,8),(19,17),(-14,17),(-21,10)]
    inside = np.zeros(t.r.shape,dtype=bool)
    dist = np.minimum(abs(bolt-8.25),abs(key-3.2))
    for (a,b),(c,d) in zip(edges,edges[1:]+edges[:1]):
        u,v = c-a,d-b
        q = np.clip(((x-a)*u+(y-b)*v)/(u*u+v*v),0,1)
        dist = np.minimum(dist,np.hypot(x-a-u*q,y-b-v*q))
        if v:
            inside ^= ((b>y)!=(d>y)) & (x<a+u*(y-b)/v)
    inside &= (bolt>8.25)&(key>3.2)
    t.g[:] = np.exp(-dist/3.)*.76
    t.dab(t.g,-10,-4,9,11,.65,-.25)
    t.dab(t.g,10,-4,10,7,.45,.6)
    t.g *= 1.+t.smudge*2
    t.g += t.smudge*.48
    if i==0:
        # A rusty washer, vertical splits in the aged ivory, water at the key.
        for dab in [(-4,2,6,14,1.05,.48), (1,4,9,8,.93,.28),
                    (8,1,6,4,.88,-.2),(-7,-6,6,3,.8,.42),
                    (-1,13,5,5,.87,-.15),(-26,14,3,2,.72),(-31,-6,3,5,.76)]:
            t.dab(t.r,*dab)
        t.drag(-23,12,14,-20,10,.26,2)
        t.drag(6,12,19,1,12,.16,1.)
    elif i==1:
        # Three separate relatively fresh blooms on the replacement clip.
        a = math.radians(219)
        for u,v,w,h in [(-66,-46,5,4),(-52,-52,4.1,4),(-67,-67,4.1,4.3)]:
            t.dab(t.r,math.sin(a)*u-math.cos(a)*v,math.cos(a)*u+math.sin(a)*v-82,w,h,1.05,.26)
        t.drag(-33,5,20,-6,13,.22,1.2)
        t.drag(22,-11,8,12,7,.14,2.)
    else:
        for dab in [(3,-1,16.5,13,1.08,-.09), (12,8,9,8,.97,.08),
                    (-4,-8,9,8,.92,-.31), (6,13,5,6,.88,.55),
                    (-9,9,4,5,.73), (17,-6,6,6,.87,.1)]:
            t.dab(t.r,*dab,power=2.5)
        t.drag(-11,-2,24,10,15,.25,2.1)
        t.drag(20,8,10,-4,5,.31,1.6)
    spread = [.252,.106,.455][i]
    loss = np.maximum(t.r,np.exp(-dist/1.25)*.38)
    loss += t.flake*1.32 + t.smudge*.32
    # A thin shell of paint lifts above corroded metal. Add a few
    # breakaways on its margin, leaving the sound paint quiet.
    margin = np.clip(1.-abs(loss-.51)*2.6,0,1)
    loss += margin*(t.grain(1.08)*.11+t.grain(.29)*.069)
    limit = np.quantile(loss[inside],1.-spread)
    t.r[:] = (loss-limit)*.75+.50
    return t.pack()


def _faceplate():
    t = _Stamp('Brow',(-115,-115,230,230),5,921)
    for hit in [(58,101,3.4,5),(53,103,1.6,2.1),(-55,103,5,2.6),(88,55,2.3,3.7),
                (105,25,2.4,5.1),(107,-12,4.1,2.9),(60,-102,2.7,4),
                (-66,-82,3,4),(-94,43,2.3,3.4),(-25,-108,6,1.7)]:
        t.dab(t.r,*hit)
    for hit in [(101,28,1.3,4.8,.88,-1.42),(100,-10,3.9,1.1,.89,-1.5),
                (101,-11,2.2,.91,.85,-1.43),(104,-6,1.1,1.36,.91,-.22),
                (90,52.5,1.9,3.2,.76,-1.08),(-52,101,1.5,2,.84,.6)]:
        t.dab(t.r,*hit)
    for a in (-76,76):
        for b in (-60,60):
            t.dab(t.g,a,b,11,11,1.)
            # Thrown out from under the flange, then pulled down. The
            # bottom sockets drain inwards along the fold in the pressing.
            direction = 1 if a>0 else -1
            slope = .38 if b>0 else -.53
            amount = (1.08 if b>0 else .93) if a>0 else .85
            t.dab(t.g,a+direction*10*slope,b-11,7.3,14.,1.2*amount,-1.84*direction*slope)
            t.dab(t.g,a+direction*(19*slope-2.4),b-19,3.,14.,1.02*amount,-4.52*direction*slope)
            t.dab(t.g,a+direction*(15*slope+5.),b-14,1.51,9.,.83,-5.83*direction*slope)
            t.dab(t.r,a+4,b+5,2,3,.79)
            t.dab(t.g,a+direction*(7*slope+3.2),b-8,2.3,11,1.,-4.45*direction*slope)
            t.dab(t.g,a+direction*(26*slope-3.),b-26,.94,6.6,.87,-6.*direction*slope)
            t.dab(t.g,a+direction*(26*slope-3.),b-25,5.2,7,.23)
    t.drag(66,92,8,-18,9,.26,.91)
    t.drag(100,28,2,-7,10,.31,1.4)
    t.drag(95,-7,12,-5,10,.33,1.26)
    t.drag(94,-29,-1,22,9,.25,1.5)
    t.drag(68,-56,-9,-36,11,.29,1.8)
    t.drag(-38,-108,36,1,11,.24,2.4)
    t.r = t.r*.79+t.flake*1.11
    t.g *= 1+t.smudge*.96+t.flake*.56
    return t.pack()


def _cover():
    # The flat lid behind the brow. A tool has skipped along the outer
    # shoulder. A few light cuts trail away from the gouge toward the rear.
    t = _Stamp('Cover skid',(-50,-64,88,128),8,632)
    for hit in [(18,58,6,3.2,1.,-.78), (9,57,6.7,1.1,.89,-1.4),
                (-8,55.6,3.2,1.43,.74,-.44),(-30,38,3.2,1.2,.78),
                (26,-52,2,4,.93),(-36,-24,3.,2.2,.91)]:
        t.dab(t.r,*hit)
    for x,y in [(21,59),(5,54),(-14,51),(-18,53)]:
        t.drag(x,y,-19,-3.2,6,.31,1.9)
    t.drag(-27,38,16,2.,6,.3,.78)
    t.drag(24,-52,-10,18,6,.19,1.14)
    t.dab(t.g,-38,4,12,34,.42,.36)
    t.dab(t.g,31,-5,6,31,.53,-.26)
    t.g += t.smudge*.41
    t.r += t.flake*1.05
    return t.pack()


def _inlet():
    # On the pressed inlet, the dark halo comes from dust clinging to oil
    # that works out of the folded vent. It drains into the low corner.
    t = _Stamp('Vent lip',(-40,-76,80,152),9,661)
    outline = [(-21,24),(-15,30),(15,30),(22,23),(22,11),
               (6,-17),(-10,-32),(-18,-29),(-21,-20)]
    distance = np.full_like(t.g,100.)
    for (x,y),(x1,y1) in zip(outline,outline[1:]+outline[:1]):
        a,b = x1-x,y1-y
        along = np.clip(((t.u-x)*a+(t.v-y)*b)/(a*a+b*b),0.,1.)
        distance = np.minimum(distance,np.hypot(t.u-x-a*along,t.v-y-b*along))
    t.g[:] = .94*np.exp(-distance/3.3)
    for run in [(-10,-33,8,7,1.),(-8,-42,3,12,.79,-.48),
                (-13,-37,2,9,.76,.19),(19,28,6,9,.54,.32)]:
        t.dab(t.g,*run)
    t.g *= 1+t.smudge*1.74
    for chip in [(29,23,3.8,5.1),(28,14,1.76,2.3,.83), (30,3,4.5,3.2),
                 (23.8,1,2.,.75,.88,.37),(-31,63,2.7,3.4),
                 (-6,62.3,1.66,4.2,.85,-1.01), (3,-41,3.9,3.2,.83,.72)]:
        t.dab(t.r,*chip)
    t.r += t.flake*1.14
    t.drag(29,6,-8,-4,9,.18,2.46)
    t.drag(30,24,-10,-4.1,7,.23,1.71)
    t.drag(-31,64,11,-3,6,.22,.61)
    return t.pack()


def _back():
    # Developed across the two adjoining faces of the rear cover.
    t = _Stamp('Side scrape',(-122,-32,54,132),8,38)
    for hit in [(-98,38,14.8,36,1.,-.02),(-103,57,9,18,1.,.52),(-92,22,7,14,.94,-.24),
                (-106,11,5,16,.75,.18),(-90,67,5,11,.88,-.23),(-102,80,2.7,4.2,.75)]:
        t.dab(t.r,*hit)
    for x,y in [(-96,6),(-96,34),(-112,53),(-83,-12)]:
        t.dab(t.g,x,y,10,11,.81)
    t.r += t.flake*.96+t.smudge*.27
    t.g += t.smudge*1.49+.31
    for x,y in [(-108,18),(-101,49),(-89,12),(-110,56),(-94,30)]:
        t.drag(x,y,7,22,16,.55,2.1)
    t.drag(-116,69,33,-5,17,.24,1.1)
    # A pair of deep creases catches inground dirt above the larger ding.
    for x,y,dx,dy in [(-106,68,8,16),(-99,74,6,13),(-97,61,4,21)]:
        t.drag(x,y,dx,dy,4,.39,.7)
    return t.pack()


def _arm():
    # Wrap the scar around the pressed shoulder so it crosses the lid seam.
    t = _Stamp('Skid',(-118,58,178,170),6,708)
    for hit in [(-35,135,31,34,1.,.37),(-61,126,18,25,.92,.22),
                (-16,154,21,24,.89,-.26),(-23,125,14,17,1.,-.36),
                (-33,103,16,9,.75,.6),(-52,180,13,15,.76,.47),
                (-31,193,19,7,.75,.32),(-5,114,8,8,.8,.46)]:
        t.dab(t.r,*hit,power=2.4)
    t.r += .82*t.flake+.65*t.smudge+t.grain(12)*.16-.147
    # Directional gouges survive through the bare primer.
    for x,y in [(-44,116),(-55,137),(-63,101),(-24,94),(-29,150),(-7,128)]:
        t.drag(x,y,6,41,13,.5,2.56)
    t.drag(-84,92,37,6,8,.3,2.)
    t.g[:] = .33+t.smudge*1.95+t.grain(22.)*.25
    for x,y in [(-12,126),(14,170),(-81,125),(-81,174)]:
        t.dab(t.g,x,y,5,7,.93)
    # A second, diagonal skid climbs over the return of the access lid.
    t.drag(-53.,152.,29.,-26.,10,.32,1.65,length=.72)
    t.drag(-34.,185.,35.,-31.,9,.21,2.3)
    t.dab(t.g,-49.,151.,4.,10.,.92,-1.56)
    return t.pack()


def _cheek():
    # Outside of the moving shoe only. The two pull pins have pushed
    # rust out from under the washers and streaked it along the recess.
    t = _Stamp('Clamp cheek',(-44,-7,54,32),16,162)
    for x,z in [(-4.1,3.),(-36.7,13.3)]:
        r = np.hypot(t.u-x,t.v-z)
        t.g[:] = np.maximum(t.g,np.exp(-abs(r-4.32)/1.6))
        t.r[:] = np.maximum(t.r,np.exp(-abs(r-4.28)/.99)*.71)
    for hit in [(-.8,.1,3.,1.56,1.,.69),(-3.,-2.,4.2,.77,.86,.76),
                (-6.,6.81,2.5,1.6,.79,.69),(-32.,11.8,1.88,2.6,.83,-.12),
                (-23.,2.9,4.2,.91,.82,-.5),(-39.,20.,2.6,3.5,.91,.15)]:
        t.dab(t.r,*hit)
    t.dab(t.g,-15.,5.,9.,5.,.79,-.91)
    t.dab(t.g,-6.,3.,6.8,6.1,.64,.19)
    t.dab(t.g,-36.,9.,6.,4.,.86,-.68)
    t.r += t.flake*1.16 + t.smudge*.26
    t.g *= 1+t.smudge*1.7
    t.drag(-4.,8.,7.,-1.7,7,.18,.68)
    t.drag(-15.,.1,-14.,5.,11,.19,.42)
    t.drag(-31.,15.,-4.,3.5,8,.19,.42)
    return t.pack()


def _stock_marks(wide):
    # Marks on the unrolled strip. A long burnish down each side, shorter
    # scratches where the painted end has caught against a hard surface.
    t = _Stamp('Baked enamel' if wide else 'Tinned edge',(-12,-2,24,226),13,977 if wide else 590)
    x,z = t.u,t.v
    taper = np.clip(1-z/(167*13/16),0,1)**2
    hw = 10.8-6.8*taper if wide else 5.4-1.9*taper
    width = hw - np.maximum(0,z-181)*(.025 if wide else .008)
    rim = np.abs(x)-width
    t.g[:] = .073 + .66*np.clip(1-z/61.,0,1) + .12*t.smudge
    t.g += np.maximum(0.,rim+2.1)*(.14+.39*t.smudge)
    t.r[:] = .82+.57*rim+t.flake*.88+t.smudge*.52
    if wide:
        # Scraped back to tin in one direction across the warning mark.
        for loss in [(-9.9,185.,4.9,7.2,1.,.39),(-5.5,188.,2.1,3.3,.84,.33),
                     (9.1,172.6,4.5,6.5,.99,.18),(6.6,181.,2.5,2.2,.88,-.16),(6.5,206.,3.9,10.,.94,-.92),
                     (9.2,93.,3.1,10.,.86,-.36),(-7.,68.,1.7,4.,.82,-.72),
                     (8.6,136.,1.8,2.7,.84,-.2),(-8.8,149.,1.12,9.6,.8,.45)]:
            t.dab(t.r,*loss,power=2.65)
        t.dab(t.g,4.7,98.,2.3,43.,.42,.5)
        t.dab(t.g,-8.6,152.,4.9,13.,.57,.06)
        t.dab(t.g,-6.7,211.,2.6,12.,.68,.12)
        t.dab(t.g,-1.,27.,3.,29.,.83,-.56)
        t.drag(-9.,183.,18.,10.,11,.28,1.33)
        t.drag(4.,139.,2.,52.,9,.25,1.12)
    else:
        for loss in [(-4.3,201.,1.9,5.7,.93,.46),(-4.7,208.,2.3,4.6,.89,.39),
                     (4.3,185.,3.2,6.7,.99,-.56),(-4.,217.,1.9,2.6,.88,-.6),
                     (4.,103.,1.3,12.,.84,.66)]:
            t.dab(t.r,*loss)
        t.dab(t.g,1.,87.,2.,39.,.47,.37)
        t.drag(2.,175.,-1.,41.,13,.26,1.1)
    t.drag(-2.2,81.,.45,52.,14,.22,1.1)
    t.r += .78*t.flake+.17*t.smudge
    t.g *= 1. + .87*t.smudge
    return t.pack()


def _foundry():
    """Pores in the mould, some undercut into deeper craters. The other
    two channels carry the larger corrosion and oil darkening around the seat.
    """
    t = _Stamp('Pitted casting',(-94,-94,188,188),7,510)
    radius = np.hypot(t.u,t.v)
    for hit in [(40,70,24,12,.93,-.74),(60,54,11,17,.84,-.27),(63,44,8,16,.71,-.43),
                (-34,-73,18,14,1.11,-.43),(-19,-80,12,9,.93),(-80,4,8,13,.57)]:
        t.dab(t.r,*hit)
    t.r += t.flake*1.2 + t.smudge*.9 - .18
    t.g[:] = .23+t.smudge*1.19+t.grain(20)*.16+t.flake*.43
    t.g += np.exp(-abs(radius-72)/2.64)*.69 + np.exp(-abs(radius-87)/1.83)*.57
    t.g += .21*np.clip((-t.v-12)/59,0,1)
    for x,y in [(-77,11),(-70,31),(37,-73),(55,54),(-24,-79),(77,34)]:
        t.drag(x,y,-y*.22,x*.22,14,.24,2.,relief=.7)
    # Isolated blowholes left by the sand mould and colonies of smaller
    # pits where moisture has crept in at the two worst scabs.
    for k in range(1530):
        if k<1150:
            a,r = t.rng.uniform(0,math.tau), t.rng.uniform(72,88)
        else:
            a = t.rng.normal(math.radians((56,44,246,259)[k%4]),.076)
            r = t.rng.normal(78 if k%3 else 84,2.1)
        x,y = r*math.cos(a),r*math.sin(a)
        size = .17 + t.rng.random()**3 * (1.08 if k<1150 else .71)
        w,h = size*t.rng.uniform(.62,1.31,2)
        i,j = np.searchsorted(t.u[0],(x-w,x+w))
        m,l = np.searchsorted(t.v[:,0],(y-h,y+h))
        d = ((t.u[:,i:j]-x)/w)**2 + ((t.v[m:l]-y)/h)**2
        dab = np.clip(1.-d+t.flake[m:l,i:j]*1.65,0.,1.) * t.rng.uniform(.56,1.27)
        q = t.b[m:l,i:j]
        np.maximum(dab,q,out=q)
    return t.pack()


class _Finish(_Nodes):
    def __init__(self, label, source='', edge=''):
        m = self.mat = bpy.data.materials.new('TEAL_Field '+label)
        m.use_nodes = True
        super().__init__(m.node_tree)
        self.tree.nodes.clear()
        m[_MARK] = True
        self.source = source
        self.pt = (self.attr(source,'Vector') if source else
                   self.node('ShaderNodeTexCoord','Casting coordinates').outputs['Object'])
        self.mm = self.vec('SCALE',self.pt,1000.)
        self.x,self.y,self.z = self.split(self.mm)
        self.edge = self.attr(edge) if edge else 0.
        self.field = self.noise(27,4,.59,'Handling')
        self.cut = self.noise(185,5,.66,'Chipping')
        self.grain = self.noise(1150,2,.61,'Surface tooth')
        self.scrape = None

    def attr(self, name, output='Fac'):
        return self.node('ShaderNodeAttribute',name,attribute_name=name).outputs[output]

    def noise(self, scale, detail, roughness, label):
        n = self.node('ShaderNodeTexNoise',label)
        for k,v in [('Vector',self.pt),('Scale',scale),('Detail',detail),('Roughness',roughness)]:
            self.wire(n,k,v)
        return n.outputs[0]

    def assign(self, color, roughness, metallic, relief, distance, coat=0., spec=.32):
        p = self.node('ShaderNodeBsdfPrincipled')
        for k,v in [('Base Color',color),('Roughness',roughness),('Metallic',metallic),
                    ('Coat Weight',coat),('Coat Roughness',.49),('Specular IOR Level',spec)]:
            self.wire(p,k,v)
        bump = self.node('ShaderNodeBump','Local relief')
        self.wire(bump,'Strength',.72)
        self.wire(bump,'Distance',distance*_MM)
        self.wire(bump,'Height',relief)
        self.wire(p,'Normal',bump.outputs[0])
        self.wire(self.node('ShaderNodeOutputMaterial'),'Surface',p.outputs[0])
        self.layout()
        return self.mat

    def blend(self, k, a, b, operation='MIX'):
        n = self.node('ShaderNodeMixRGB',blend_type=operation)
        for i,v in enumerate((k,a,b)):
            self.wire(n,i,v)
        return n.outputs[0]

    def palette(self, field, rows):
        n = self.node('ShaderNodeValToRGB')
        self.wire(n,0,field)
        r = n.color_ramp
        r.elements.remove(r.elements[1])
        for j,(t,h) in enumerate(rows):
            p = r.elements.new(t) if j else r.elements[0]
            p.position = t
            p.color = _color(h)
        return n.outputs[0]

    def weighted(self, *values, bias=0.):
        y = bias
        for f,weight in values:
            y = self.mad(f,weight,y)
        return y

    def maximum(self, *args):
        vals = list(args)
        while len(vals)>1:
            vals = [self.op('MAXIMUM',u,v) for u,v in zip(vals[::2],vals[1::2])] + (vals[-1:] if len(vals)%2 else [])
        return vals[0]

    def times(self, *args):
        val = args[0]
        for f in args[1:]:
            val = self.mul(val,f)
        return val

    def spot(self, x,y,z, w,h,d):
        diff = self.vec('SUBTRACT',self.mm,(x,y,z))
        scaled = self.vec('MULTIPLY',diff,(1/w,1/h,1/d))
        return self.span(self.vec('LENGTH',scaled),0,1.32,1.,0.,True)

    def seats(self, places):
        points = self.xyz(self.x,self.op('ABSOLUTE',self.y),self.z)
        return self.maximum(*(self.span(self.vec('DISTANCE',points,(u,v,w)),r*.55,r*1.35,1.,0.)
                              for u,v,w,r in places))

    def read(self, stamp, u,v):
        image,(x,y,w,h) = stamp
        n = self.node('ShaderNodeTexImage',image.name,image=image,extension='CLIP')
        uv = self.xyz(self.mad(u,1/w,-x/w),self.mad(v,1/h,-y/h),0.)
        self.wire(n,'Vector',uv)
        sep = self.node('ShaderNodeSeparateColor')
        self.wire(sep,0,n.outputs[0])
        a,b,self.scrape = sep.outputs[:3]
        return a,b

    def hairlines(self):
        image = bpy.data.images.get('TEAL_Abrasion')
        if image and not self.scrape:
            n = self.node('ShaderNodeTexImage','Ground steel',image=image)
            if self.source:
                # Project from rest axes on parts with flex. A box blend
                # would re-weight the projections as the surface bends.
                coord = self.xyz(self.vec('DOT_PRODUCT',self.pt,(5.6,1.7,3.1)),
                                 self.vec('DOT_PRODUCT',self.pt,(-.6,5.6,-4.1)),0.)
            else:
                n.projection = 'BOX'
                n.projection_blend = .15
                coord = self.vec('SCALE',self.pt,5.6)
            self.wire(n,'Vector',coord)
            self.scrape = self.span(n.outputs[0],.035,.52)
        return self.scrape or 0.

    def rust(self):
        # Brown-black at the lip, dry red oxide between embedded grit.
        vari = self.weighted((self.cut,.81),(self.grain,.59),(self.field,.61),bias=-.53)
        return self.palette(vari,[(.23,'120C09'),(.39,'28110D'),(.52,'411C10'),
                                  (.66,'672B16'),(.76,'885332'),(.86,'B89474')])

    def pressings(self, panel):
        # Catch the corners of the stamping first. Keep quiet expanses of
        # colour between the scars. The same fall abrades both layers at
        # the return of a lid, or both halves of a side cover.
        side = self.xyz(self.x,self.op('ABSOLUTE',self.y),self.z)
        seed = self.node('ShaderNodeObjectInfo').outputs['Random']
        hit = 0.
        # centres and effective radii on the stock, in mm
        places = {
            'Thorax': [(102,88,70,36,61,37),(117,36,-27,32,61,56),(58,133,-8,48,29,39),(-33,147,40,44,26,39)],
            'Dorsal': [(-112,153,61,28,26,38),(-188,153,-14,35,22,51),(-191,150,71,26,24,34),(-210,68,14,23,39,62)],
            'Hatch': [(37,61,-139,35,22,46),(-30,60,-211,34,21,53)],
            'Femur': [(68,17,-193,29,24,48),(-43,27,-136,34,34,48)],
            'Fork': [(23,57,-330,25,36,51)],
            'PelvicYoke': [(65,56,39,47,39,36),(-33,71,-22,33,28,28)],
            'Shin': [(61,23,-145,27,26,53),(7,48,-168,31,25,32),(-26,47,-96,25,28,21)],
            'Shoe': [(116,32,68,45,37,35),(-100,33,51,44,22,23)],
            'Forearm': [(-27,35,148,36,27,38),(18,28,168,22,32,31)],
            'Upper': [(-47,20,-129,27,39,36)]
        }.get(panel,[])
        if places:
            hits = []
            for x,y,z,w,h,d in places:
                delta = self.vec('SUBTRACT',side,(x,y,z))
                v = self.vec('MULTIPLY',delta,(1/w,1/h,1/d))
                hits.append(self.span(self.vec('LENGTH',v),.07,1.25,1.,0.,True))
            hit = self.maximum(*hits)
        offset = {'Fork':-1.115,'Hip':-.912,'DriveSeats':-.978,'Dorsal':-.934,
                  'Upper':-.944,'Shin':-1.008,'Shoe':-.918,'Thorax':-.920,
                  'PelvicYoke':-.897,'Forearm':-.93,'Femur':-.925}.get(panel,-.947 if places else -.884)
        value = self.weighted((self.field,2.37),(self.edge,.116),(seed,.055),(hit,.38),bias=offset)
        if panel=='Dorsal':
            # The centre of the curved shield is less exposed than its
            # shoulder and corners. Some of the white chevron survives here.
            inset = self.vec('MULTIPLY',self.vec('SUBTRACT',side,(-147.,157.,53.)),(.029,.064,.021))
            value = self.mad(self.span(self.vec('LENGTH',inset),.1,1.39),.23,self.add(value,-.23))
        return value

    def paint(self, color, area='shell', stamp=None, clip=None, panel=''):
        fray = self.weighted((self.cut,.76),(self.grain,.53),bias=-.645)
        dirt = damage = 0.
        cream = area in ('ivory','back','shoe plate','guard') or clip==0
        if clip is not None:
            theta = math.radians((106,219,346)[clip])
            u = self.vec('DOT_PRODUCT',self.mm,(0,math.sin(theta),-math.cos(theta)))
            v = self.vec('DOT_PRODUCT',self.mm,(0,math.cos(theta),math.sin(theta)))
            damage,dirt = self.read(stamp,u,self.add(v,-82.))
            taper = self.span(self.x,122.,129.,.14,1.)
            damage = self.mul(damage,taper)
            dirt = self.mul(dirt,taper)
        if area=='front':
            taper = self.span(self.x,51.5,43.,0.,1.)
            damage,dirt = self.read(stamp,self.mad(taper,1.8,self.y),self.mad(taper,-.94,self.z))
            damage = self.mul(damage,self.span(self.x,45.2,51.5,.1,1.))
        if area=='cover':
            fold = self.span(self.z,102.,90.,0.,12.)
            damage,dirt = self.read(stamp,self.mad(fold,-.4,self.x),self.add(self.y,fold))
        if area=='side':
            dirt = self.maximum(self.spot(2,103,8,29,12,37),self.spot(8,102,-25,13,7,23))
            dirt = self.mul(dirt,self.span(self.field,.32,.64,.46,1.65))
            damage = self.maximum(self.spot(-23,109,28,5,8,6),self.spot(-22,109,4,5,6,4),
                                  self.spot(28,98,64,4,7,6),self.spot(35,83,73,5,9,4),
                                  self.spot(-35,84,39,6,10,8),self.spot(7,102,-40,6,8,4))
        if area=='inlet':
            u = self.weighted((self.x,-.971),(self.y,.239),bias=-19.777)
            depth = self.weighted((self.x,.239),(self.y,.971),bias=-97.085)
            fold = self.span(depth,3.7,-2.,0.,5.7)
            damage,dirt = self.read(stamp,self.mad(fold,-.27,u),self.weighted((self.z,1.),(fold,.93),bias=-2.))
        if area in ('back','rail'):
            damage,dirt = self.read(stamp,self.x,self.z)
            damage = self.mul(damage,self.span(self.y,48,68))
        if area=='arm':
            theta = self.op('ARCTAN2',self.add(self.x,6.),self.y)
            damage,dirt = self.read(stamp,self.mul(theta,45.),self.z)
        if area=='shoe plate':
            damage,dirt = self.read(stamp,self.x,self.z)
            dirt = self.mul(dirt,.69)
        if area in ('lid','bridge'):
            # Chipped down to iron where the washers are tightened against
            # the enamel. A small trail of dirt below the drive cover.
            if area=='lid':
                seats = self.seats([(-56.5,17.7,26.4,3.4),(-43.7,17.7,26.4,3.97),
                                   (-40,9,26.,2.42),(-58.6,11.,26.,3.1)])
            else:
                seats = self.seats([(-54.5,8.45,27.,3.75),(-48.5,8.1,27.,3.8),(-52,13.4,26.,2.7)])
            dirt = self.span(seats,.24,.97,0.,.65)
            damage = self.weighted((seats,.63),(self.cut,1.17),(self.field,.64),bias=-.988)
        if area=='guard':
            lip = self.span(self.z,74.,84.)
            damage = self.weighted((lip,.56),(self.cut,.92),(self.field,1.37),bias=-1.20)
            dirt = self.weighted((lip,.37),(self.field,.66),bias=-.20)
        if area=='bearing':
            # Grease carried out from under the edge of the cuff.
            seat = self.maximum(self.span(self.op('ABSOLUTE',self.add(self.z,-26.3)),.5,4.,1.,0.),
                                self.span(self.op('ABSOLUTE',self.add(self.z,-50.9)),.2,3.,1.,0.))
            dirt = self.span(self.weighted((seat,.51),(self.cut,.66),(self.field,.47)),.41,1.28,.12,.67)
            damage = self.weighted((seat,.14),(self.field,.91),(self.cut,.72),bias=-.768)
        if area=='joint':
            damage = self.weighted((self.field,1.3),(self.edge,.13),bias=-.45)
        if area in ('plate','shin','boot'):
            self.field.node.inputs['Scale'].default_value = {'Dorsal':17.,'Shin':17.5,'Upper':16.}.get(panel,14.5)
            self.field.node.inputs['Detail'].default_value = 3.8
            self.field.node.inputs['Roughness'].default_value = .535
            damage = self.pressings(panel)
        scratch = self.hairlines()
        tone = self.span(self.field,.25,.76,.84,1.11)
        base = self.blend(1.,color,tone,'MULTIPLY')
        if cream:
            grime = self.span(self.weighted((self.field,.8),(self.cut,.25)),.37,.68,.03,.54)
            base = self.blend(grime,base,'573F2D')
        if area=='front':
            grease = self.span(dirt,.026,.94)
        elif area=='arm':
            grease = self.times(dirt,self.mad(self.span(damage,.14,.45),.74,.071))
        else:
            grease = dirt
        greased = self.blend(grease,base,'0D0906' if area=='front' else '171311')
        # Hairline of exposed metal on the pressed front edge.
        edge = self.mul(self.edge,self.span(self.cut,.22,.64,.34,.92))
        polished = self.maximum(edge,self.mul(scratch,.27 if area in ('side','shell') else .68))
        if area in ('lid','bridge','tip'):
            polished = self.mul(polished,.32)
        col = self.blend(polished,greased,'AAA293' if area in ('front','side','inlet') else '938775')
        scabbing = self.weighted((fray,1.32),(self.field,.52),(self.edge,.318),(scratch,.18),bias=-.339)
        if area in ('front','side','cover','inlet'):
            # Break out at the edge, sparing the protected return behind it.
            damage = self.weighted((damage,.87),(self.field,.62),(fray,1.51),bias=-.334)
            exposed = self.maximum(scabbing,damage)
        else:
            exposed = self.maximum(scabbing,self.mad(fray,.78,damage))
        lip = .26 if area=='arm' else (.384 if area in ('plate','shin','boot') else .32)
        undercut = self.span(exposed,lip,.46)
        scar = self.span(exposed,.465,.535)
        col = self.blend(undercut,col,'1D140E')
        rock = self.rust()
        rough = self.span(self.weighted((self.field,.6),(self.cut,.67)),.34,.89,.43,.58)
        m = self.mad(polished,.39,.105)
        if clip is not None:
            scale = self.span(self.weighted((self.grain,.66),(self.cut,.56)),.756,.813)
            scale = self.mul(scale,self.span(self.field,.33,.61,.14,1.))
            iron = self.blend(scale,self.blend(.32,rock,'3D190F'),'C2A584')
            loss = self.blend(self.span(exposed,.4,.65),'2D140D',iron)
        elif area in ('back','rail'):
            # A single impact spanning the rail and the pale sloping cover.
            dents = self.maximum(self.spot(-97,77,48,7.5,16,9.4),
                                 self.spot(-104,69,60,5.3,13,7.),
                                 self.spot(-94,84,19,6.5,18,9.))
            metal = self.palette(self.weighted((self.field,.4),(self.cut,.63),(dents,-.24)),
                                 [(.24,'272425'),(.43,'49474A'),(.55,'6D7077'),(.70,'93969B')])
            metal = self.blend(scratch,metal,'B3B7B3')
            bare = self.span(exposed,.61,.669)
            loss = self.blend(bare,self.blend(.18,rock,'6B321D'),metal)
            m = self.mad(bare,.41,self.mul(.49,m))
            rough = self.mad(bare,-.105,rough)
        elif area in ('arm','plate','shin','boot'):
            primer = self.blend(self.span(self.field,.27,.73,.09,.47),'BAA67F','645039')
            primer = self.blend(self.mul(dirt,.66),primer,'4A3524')
            primer = self.blend(self.span(self.cut,.58,.72,0.,.41),primer,'49352A')
            pale = self.span(exposed,.47,.56)
            loss = self.blend(pale,rock,primer)
            deep = self.weighted((exposed,.67),(self.cut,.47),(scratch,.54))
            if area=='arm':
                through = self.span(deep,.979,1.037)
                loss = self.blend(through,loss,'776F64')
            else:
                # In the deepest part of a slide the primer has also gone,
                # leaving steel polished to grey instead of buff paint.
                start = .657 if panel in ('Dorsal','Forearm','Hatch','DriveSeats','Shin') else .726
                through = self.mul(scar,self.span(deep,start,start+.086))
                metal = self.blend(self.span(self.cut,.31,.7),'595756','8A908F')
                loss = self.blend(through,loss,metal)
                rough = self.mad(through,-.129,rough)
            m = self.mad(through,.48,m)
            rough = self.mad(scar,.146,rough)
        else:
            loss = rock
        col = self.blend(scar,col,loss)
        if area in ('lid','bridge','tip'):
            m = self.mul(m,.27)
        if area=='shoe plate':
            # Iron with a worn ivory skin, warmer than the blue-black spine.
            col = self.blend(self.mul(scar,.29),col,'753219')
        if area in ('shin','boot'):
            level = self.span(self.z,-78,-195) if area=='shin' else self.span(self.z,98,44)
            mud = self.span(self.weighted((level,.53),(self.field,.87),(self.cut,.39)),.84,1.12,0.,.96)
            clay = self.blend(self.span(self.cut,.33,.66),'564633','99896F')
            col = self.blend(mud,col,clay)
            m = self.mul(m,self.mad(mud,-.96,1.))
            rough = self.mad(mud,.25,rough)
        cream_bias = .078 if cream else .03
        if area=='arm':
            cream_bias = .088
            m = self.mul(m,.23)
        rough = self.weighted((rough,1.),(undercut,.075),(dirt,-.105 if area=='front' else .064),
                              (polished,-.049),bias=cream_bias)
        raised = self.mul(self.grain,self.mad(scar,.86,.142))
        relief = self.weighted((raised,1.),(self.cut,.21),(undercut,-.46),(scar,-.29),
                               (scratch,-.34),(dirt,.089))
        if area in ('arm','guard'):
            # The enamel here has been dulled by abrasive dust. Even in
            # grazing light a large sweep of bare primer should stay visible.
            return self.assign(col,rough,m,relief,.35,.009,.145)
        if panel=='Dorsal':
            rim = self.span(self.z,115.,139.)
            rough = self.mad(rim,.159,rough)
            m = self.mul(m,self.mad(rim,-.75,1.))
            return self.assign(col,rough,m,relief,.35,.006,.113)
        if panel=='Thorax':
            # A scuffed, dull ridge just beneath the collar.
            rim = self.span(self.z,82.,110.)
            rough = self.mad(rim,.142,rough)
            m = self.mul(m,self.mad(rim,-.58,1.))
            return self.assign(col,rough,m,relief,.34,.011,.18)
        if area=='inside':
            # The matte navy of the exhaust cowls and internal panels.
            return self.assign(col,self.add(rough,.235),self.mul(m,.11),relief,.28,0.,.046)
        if area=='bearing':
            return self.assign(col,self.add(rough,.18),self.mul(m,.42),relief,.328,0.,.091)
        if clip is not None:
            # Puffed underfilm next to an open chip, dry salt on the oxide.
            relief = self.weighted((relief,1.),(undercut,.54),(scar,-.45),(scale,.58))
            shoulder = self.span(self.x,129.52,129.13)
            rough = self.weighted((rough,1.),(shoulder,.181),(scar,.064))
            m = self.mul(m,self.mad(shoulder,-.84,1.))
            # Ground edges hold dirt in the file marks, particularly on
            # the cream keeper, while the thin turned corner shines through.
            grey = self.span(self.cut,.37,.62,.146,.58)
            col = self.blend(self.mul(shoulder,grey),col,'32251D')
            spec = self.mad(shoulder,-.12,.169)
            return self.assign(col,rough,m,relief,.368,.006,spec)
        if area in ('lid','bridge','tip','shoe plate'):
            return self.assign(col,self.add(rough,.085),m,relief,.33,.008,.116)
        if area in ('rail','back'):
            dent = self.mul(scar,self.weighted((self.cut,2.4),(self.field,3.8),(dents,-11.4),bias=-3.1))
            relief = self.add(relief,dent)
            if area=='back':
                # Grey metal ground coarsely along the return of the shell.
                dull = self.span(self.z,34.,54.)
                m = self.mul(m,self.mad(dull,-.58,1.))
                rough = self.mad(dull,.165,rough)
                shaded = self.mad(dull,-.29,1.)
                col = self.blend(1.,col,shaded,'MULTIPLY')
                return self.assign(col,rough,m,relief,.34,0.,.078)
            # The ridge along the upper return of the rail has been abraded
            # in the same scrape. Keep the burnish down on its side face.
            top = self.span(self.mad(self.x,.32,self.z),15.8,18.37)
            m = self.mul(m,self.mad(top,-.72,1.))
            rough = self.mad(top,.19,rough)
            col = self.blend(1.,col,self.mad(top,-.30,1.),'MULTIPLY')
            coat = self.mad(top,-.022,.024)
            spec = self.mad(top,-.18,.255)
            return self.assign(col,rough,m,relief,.32,coat,spec)
        # The broad top and diagonal returns are scoured. Keep the rolled
        # bead brighter than the stock, with a dull surface behind it.
        if area in ('cover','front','side','inlet'):
            bank = self.span(self.z,93.,101.) if area=='cover' else (
                self.span(self.x,51.4,49.7) if area=='front' else self.span(self.z,40.,69.))
            dull = self.mul(bank,self.mad(self.edge,-.44,1.))
            rough = self.mad(dull,.217,rough)
            m = self.mul(m,self.mad(dull,-.83,1.))
            spec = self.mad(dull,-.204,.255)
            coat = self.mad(dull,-.023,.024)
            relief = self.mad(self.mul(bank,self.grain),.24,relief)
            return self.assign(col,rough,m,relief,.32,coat,spec)
        return self.assign(col,rough,m,relief,.32,.024,.255)

    def blade(self, wide):
        # x and z measure width and distance from the ferrule on the
        # spring blank. Both sides and the rigid end use the same stock.
        flake, dirt = self.read(_stock_marks(wide),self.x,self.z)
        k = self.weighted((self.field,.56),(self.cut,.77),(self.grain,.29),bias=-.81)
        worn = self.span(self.mad(k,1.12,flake),.42,.57)
        length = self.weighted((self.z,1.),(self.x,.21),(k,6.3))
        if wide:
            enamel = self.blend(self.span(self.field,.3,.66),'735636','846A48')
            band = self.span(self.op('ABSOLUTE',self.add(length,-185.)),12.43,11.76)
            enamel = self.blend(band,enamel,'914000')
            bare = self.blend(self.span(flake,.48,.77),'51351A','291D16')
            met = self.weighted((worn,.146),(band,-.011),bias=.022)
        else:
            tip = self.span(length,179.,180.)
            enamel = self.blend(tip,'514E47','086750')
            bare = self.blend(self.span(flake,.48,.77),'594D40','1B1A17')
            met = self.mad(self.mul(tip,self.add(1.,self.mul(worn,-1.))),-.419,.449)
        color = self.blend(dirt,enamel,'22150B')
        color = self.blend(worn,color,bare)
        color = self.blend(self.mul(self.scrape,.54),color,'8B8074')
        rough = self.weighted((self.cut,.31),(dirt,.083),(self.scrape,-.173),bias=.618)
        relief = self.weighted((self.grain,.34),(worn,-.74),(self.scrape,-.52))
        return self.assign(color,rough,met,relief,.24,0.,.049)

    def cast_face(self, stamp):
        rust, oil = self.read(stamp,self.y,self.z)
        pore = self.scrape
        dust = self.weighted((self.grain,.87),(self.cut,1.04),(self.field,.82),bias=-.88)
        sand = self.palette(dust,[(.18,'151412'),(.39,'292723'),(.55,'393735'),
                                  (.71,'55504B'),(.89,'766A5D')])
        oil = self.mad(oil,.9,.045)
        base = self.blend(oil,sand,'15110F')
        d = self.weighted((rust,1.),(self.cut,.61),(self.grain,.53),bias=-.57)
        bloom = self.span(d,.25,.56)
        base = self.blend(self.mul(bloom,.87),base,'37170E')
        scab = self.span(d,.455,.574)
        oxide = self.blend(self.span(self.grain,.605,.73),self.rust(),'975736')
        color = self.blend(scab,base,oxide)
        shoulder = self.span(pore,.04,.35)
        color = self.blend(self.mul(.47,shoulder),color,'746350')
        color = self.blend(self.span(pore,.24,.70),color,'110C09')
        metal = self.weighted((scab,-.4),(oil,-.18),(shoulder,.14),bias=.53)
        rough = self.weighted((dust,.155),(scab,.23),(oil,-.08),bias=.486)
        height = self.weighted((self.grain,.27),(self.cut,.32),(scab,.22),(pore,-1.14),(oil,-.09))
        return self.assign(color,rough,metal,height,.76,0.,.205)

    def gasket(self, boot=False):
        silt = self.span(self.weighted((self.field,.84),(self.cut,.4)),.52,.88,.07,.71)
        color = self.blend(silt,'131313','3B3227')
        rough = self.span(self.cut,.25,.76,.75,.87)
        tooth = self.weighted((self.grain,.72),(self.cut,.66))
        if boot:
            return self.assign(color,self.add(rough,-.073),0.,tooth,.154,0.,.138)
        return self.assign(color,rough,0.,tooth,.144,0.,.067)

    def iron(self, color, rough, metallic, area='steel'):
        abr = self.hairlines()
        fine = self.weighted((self.cut,.57),(self.grain,.46))
        roll = self.weighted((fine,.48),(self.field,.63))
        k = self.span(roll,.38,.73,.39,1.2)
        base = self.blend(1.,color,k,'MULTIPLY')
        grease = self.span(roll,.51,.689,.02,.79)
        touched = self.weighted((abr,.29),(self.edge,.39))
        if area=='fastener':
            rub = self.mul(self.attr('TEAL_filed'),self.span(self.cut,.39,.53,.23,1.))
            touched = self.weighted((self.span(fine,.585,.69),.3),(rub,.69),(abr,.31))
        base = self.blend(grease,base,'281E18')
        base = self.blend(touched,base,'938979')
        scab = self.span(self.weighted((self.field,.85),(fine,.67)),.87,.935)
        roughness = self.mad(fine,.33,rough-.165)
        if area=='fastener':
            # Distinguish the little peened key from the three spots of
            # oxide on the replacement plate.
            pin = self.spot(130.1,-67.78,-52.96,2.,4.,4.)
            punch = self.spot(130.15,-67.78,-52.96,1.,.91,.91)
            base = self.blend(self.mul(pin,.73),base,'7C776D')
            base = self.blend(self.span(punch,.21,.35),base,'181412')
            scab = self.mul(scab,self.mad(pin,-.97,1.))
            # Leave the raised burrs on the driver slot a lighter steel.
            crown = self.spot(135.,-57.57,-62.06,.93,9.,9.)
            base = self.blend(self.mul(crown,.33),base,'7C7062')
            scab = self.mul(scab,self.mad(crown,-.42,1.))
        if area=='barrel':
            # Cast shoulders flanking the light guide. Dirt gathers at
            # both seams. The lamp itself keeps its own original finish.
            ridge = self.maximum(*(self.span(self.op('ABSOLUTE',self.add(self.x,-x)),.44,3.1,1.,0.)
                                   for x in (85.,94.,100.,111.,115.)))
            grime = self.weighted((ridge,.45),(roll,.91),bias=-.19)
            base = self.blend(grime,base,'161311')
            scab = self.span(self.weighted((self.field,.84),(fine,.75),(ridge,.061)),.984,1.07)
            roughness = self.weighted((fine,.27),(ridge,.085),bias=.59)
            metallic = .194
        if area=='hub':
            # Offset to the thrust side of the lower disc.
            bloom = self.maximum(self.spot(57,9,42,11,15,9),self.spot(57,19,51,9,6,10),
                                  self.spot(56,-8,39,9,11,5))
            scab = self.maximum(scab,self.span(self.weighted((bloom,.55),(fine,1.28),(self.field,.51)),1.158,1.29))
            upper = self.span(self.op('ABSOLUTE',self.y),28.1,30.)
            lower = self.mul(self.span(self.op('ABSOLUTE',self.add(self.x,-28.)),25.8,28.7),
                             self.span(self.z,84.,72.))
            a = self.vec('LENGTH',self.xyz(0.,self.y,self.add(self.z,-59.)))
            b = self.vec('LENGTH',self.xyz(self.add(self.x,22.),0.,self.add(self.z,-97.)))
            # The two motor housings are perpendicular to one another.
            radius = self.weighted((self.mul(a,lower),1.),(self.mul(b,upper),1.))
            end = self.maximum(upper,lower)
            groove = self.maximum(*(self.span(self.op('ABSOLUTE',self.add(radius,-r)),.35,1.61,1.,0.)
                                    for r in (6.1,14.,17.25,23.65)))
            oil = self.times(groove,end,self.span(self.cut,.35,.6,.46,.88))
            hub = self.times(upper,self.span(b,18.,16.))
            base = self.blend(self.mul(hub,.56),base,'81796E')
            # A narrow bare track under the washer on each scuffed face.
            line = self.span(self.op('ABSOLUTE',self.add(radius,-22.85)),.4,1.18,.72,0.)
            base = self.blend(self.mul(line,self.span(roll,.457,.72,.05,.67)),base,'A39785')
            base = self.blend(oil,base,'180F0A')
            roughness = self.mad(oil,-.137,roughness)
        if area=='stud':
            rubbed = self.maximum(self.span(self.x,60.13,60.69),self.span(self.y,32.05,32.65))
            # The lower pins are dull and oily with a few clean lands.
            rub = self.span(roll,.39,.65,.91,.16)
            wear = self.times(rubbed,rub,self.span(self.z,71.,98.,.45,1.))
            base = self.blend(wear,base,'948879')
            roughness = self.mad(wear,-.14,roughness)
            scab = self.mul(scab,self.mad(wear,-.75,1.))
        if area in ('socket','graduated','swivel'):
            # Dirt wiped around the tracks by the moving index ring, and
            # dark oil left in the grooves. The three parts do not share
            # an origin, so measure each from its own machined faces.
            if area=='socket':
                seams = (128.4,133.3,138.2,146.05,149.6)
                tracks = self.maximum(*(self.span(self.op('ABSOLUTE',self.add(self.z,-i)),.28,1.76,1.,0.)
                                        for i in seams))
                foot = self.span(self.z,129.,126.4)
                radius = self.vec('LENGTH',self.xyz(self.x,self.y,0.))
                tracks = self.mul(self.maximum(tracks,foot),self.span(radius,71.,74.,1.,0.))
                top = self.span(self.z,145.,151.)
            elif area=='graduated':
                tracks = self.span(self.op('ABSOLUTE',self.add(self.z,8.9)),1.9,3.3)
                top = 0.
            else:
                tracks = self.maximum(*(self.span(self.op('ABSOLUTE',self.add(self.z,-i)),.29,1.38,1.,0.)
                                        for i in (3.2,8.2,14.1,17.3)))
                top = self.span(self.z,12.,21.,0.,.54)
            grime = self.span(self.weighted((tracks,.58),(self.field,.49),(fine,.58)),.63,1.16,0.,.91)
            oil = self.maximum(self.mul(tracks,.34),grime)
            base = self.blend(oil,base,'1B120A')
            base = self.blend(self.mad(top,.29,.075),base,'43382E')
            roughness = self.weighted((roughness,1.),(top,.18),(oil,-.17),bias=.057)
            scab = self.mul(scab,self.mad(oil,-.74,1.))
            metallic *= .85
        if area=='wrist':
            channel = self.maximum(*(self.span(self.op('ABSOLUTE',self.add(self.z,-z)),.3,2.55,1.,0.)
                                     for z in (27,36.6,45.55,61.)))
            base = self.blend(self.mad(channel,.49,.4),base,'211712')
            roughness = self.mad(fine,.15,self.add(roughness,.088))
            patches = self.maximum(self.spot(-23,14,44,7,9,5),self.spot(-28,-6,39,5,7,4),
                                   self.spot(-13,22,31,6,6,3))
            scab = self.maximum(scab,self.span(self.weighted((channel,.12),(fine,.81),(self.field,.57),
                                                             (patches,.35)),.85,.944))
            metallic *= .57
        if area in ('jaw','carriage'):
            if area=='jaw':
                places = [(-36.7,15.5,13.3,5.36),(-4.1,15.3,3,5.1),(-11,13,9,4.),(-34,7,7,5.),
                          (-29,11,18,4.),(3.8,12,-2.6,3.),(-23,15,5.,2.8),(-19,15,11.7,3.3),
                          (-39.,8.,22.,4.4),(-44.,11.,24.,3.7),(-58.,6.,24.,3.9)]
                # On the two outboard bolt heads keep a visible burnished
                # facet instead of carrying the dark stain over the socket.
                cap = self.span(self.op('ABSOLUTE',self.y),16.4,18.)
                base = self.blend(self.mul(cap,.28),base,'918477')
            else:
                places = [(-55.,19.8,24.4,3.4),(-43.,18.7,24.1,3.2),(-49,22.3,16,5.6),
                          (-41,19,9,4.3),(-60,21,22,5.),(-39.,14.5,21.8,3.8),
                          (-43,65.,24.2,3.7),(-59,66,13.2,3.8),(-52.,69.,12.8,3.9)]
            seams = self.seats(places)
            if area=='carriage':
                seams = self.maximum(seams,self.spot(-38,7.,8.4,4.,8.,2.6),self.spot(-36.,-13.,20.,3.,6.,2.))
            stain = self.span(self.weighted((seams,.4),(fine,.83),(self.cut,.36),(self.field,.48)),1.052,1.16)
            if area=='jaw':
                stain = self.mul(stain,self.mad(cap,-.99,1.))
            scab = self.maximum(scab,stain)
            metallic *= .78
            roughness = self.mad(seams,.061,self.add(roughness,.088))
        oxide = self.rust()
        if area=='hub':
            oxide = self.blend(.21,oxide,'8C351A')
        if area in ('jaw','carriage','wrist'):
            oxide = self.blend(.24,oxide,'77351B')
        color = self.blend(scab,base,oxide)
        metal = self.weighted((grease,-.31),(scab,-.38),(touched,.12),bias=metallic)
        roughness = self.weighted((grease,.086),(scab,.19),(touched,-.092),bias=roughness)
        pits = self.span(fine,.449,.346)
        height = self.weighted((self.grain,.30),(self.cut,.32),(scab,.63),(pits,-.56),(abr,-.34))
        color = self.blend(self.mul(pits,.79),color,'23190E')
        if area in ('socket','graduated','swivel'):
            height = self.mad(oil,.24,height)
            metal = self.mul(metal,self.mad(top,-.63,1.))
            return self.assign(color,roughness,metal,height,.265,0.,.154)
        if area=='barrel':
            return self.assign(color,roughness,metal,height,.376,0.,.085)
        if area=='fastener':
            return self.assign(color,roughness,metal,height,.212,0.,.172)
        if area in ('jaw','carriage','wrist'):
            return self.assign(color,roughness,metal,height,.292,0.,.118)
        return self.assign(color,roughness,metal,height,.215,0.,.267)


# Colour, satin roughness and remaining metallic response of exposed parts.
_HEAD_STEEL = {
    'Manganese': ('58514A',.56,.43), 'Black lacquer': ('40392F',.59,.26),
    'Stainless': ('817B70',.51,.58), 'Brushed steel': ('685E52',.54,.51),
    'Oxidised steel': ('655B4E',.53,.50), 'Spanner marks': ('65584C',.57,.57),
    'Drawn nickel': ('827D73',.54,.58), 'Turned land': ('776F63',.54,.61),
    'Graphited bronze': ('77523B',.54,.54),
}
_BODY_STEEL = {
    'iron': ('585248',.53,.42), 'case': ('706C63',.51,.52),
    'temper': ('897E72',.48,.59), 'nickel': ('888176',.47,.58),
    'chrome': ('9C958A',.435,.69), 'black': ('302D29',.59,.13),
}
_ARM_STEEL = {
    'case': ('5C554B',.57,.4), 'cr': ('766F66',.52,.61),
    'bright': ('908574',.49,.59), 'satin': ('877D6E',.53,.53),
}
_HEAD_PAINT = {'Sea green':'04695F', 'Underwing':'144C58', 'Bone':'776749'}
_ARM_PAINT = {'enamel':'0E8B7D', 'lacquer':'0D8276', 'ivory':'A69674', 'deep':'175365', 'mint':'37A994'}
_BODY_PAINT = {'lagoon':'118D80','jade':'188D81','tide':'449E90','petrol':'165562',
               'navy':'203E51','cowl':'1A5061','ivory':'A99A7D','chalk':'B1A183'}


def _register(obj):
    if _name(obj) in ('TEAL_Lens_Fixings','TEAL_Lens_Replacement','TEAL_Casing screws','TEAL_Captive'):
        if not obj.data.attributes.get('TEAL_filed'):
            flats = [float(.28<abs(p.normal.x)<.955) for p in obj.data.polygons]
            obj.data.attributes.new('TEAL_filed','FLOAT','FACE').data.foreach_set('value',flats)
    if obj.name.startswith('JADE_') and obj.data.attributes.get('JADE_stock'):
        return 'JADE_stock'
    if obj.data.shape_keys:
        if not obj.data.attributes.get('TEAL_tool_stock'):
            v = np.empty(3*len(obj.data.vertices),'f')
            obj.data.vertices.foreach_get('co',v)
            obj.data.attributes.new('TEAL_tool_stock','FLOAT_VECTOR','POINT').data.foreach_set('vector',v)
        return 'TEAL_tool_stock'
    return ''


def _outside(obj, replacements, jaw):
    # Keep the inside of the shoe tray, the pressure faces and all the lapped
    # lands on the original stock, even where it also occurs on an outer cheek.
    # On the optical cell stop outside the bronze seat.
    mesh = obj.data
    indices = {}
    for slot,material in replacements.items():
        indices[slot] = len(mesh.materials)
        mesh.materials.append(material)
    for p in mesh.polygons:
        i = p.material_index
        if i not in indices:
            continue
        outside = abs(p.center.y)>.00555 if jaw else math.hypot(p.center.y,p.center.z)>.06855
        if outside:
            p.material_index = indices[i]


def apply():
    """Dress all available castings once, after assembly and pose."""
    seen, maps = {}, {}
    def stock(key, build):
        if key not in seen:
            seen[key] = build()
        return seen[key]

    def stamp(key):
        if key not in maps:
            if isinstance(key,int):
                maps[key] = _clip(key)
            else:
                maps[key] = {'front':_faceplate,'arm':_arm,'back':_back,'cover':_cover,
                             'inlet':_inlet,'shoe plate':_cheek}[key]()
        return maps[key]

    targets = [o for o in bpy.data.objects if o.name.startswith(('TEAL_','GRIP_','JADE_'))
               and not o.get(_MARK) and o.type in ('MESH','CURVE')]
    for obj in targets:
        part = _name(obj)[5:]
        family = obj.name[:4]
        if family=='TEAL':
            if part in ('Whip Near','Whip Far','Receiver Bone','Receiver Green'):
                wide = part in ('Whip Near','Receiver Bone')
                blade = stock(('spring',wide),lambda:_Finish('Cream leaf' if wide else 'Steel leaf',_STOCK).blade(wide))
                if part.startswith('Whip'):
                    _blade(obj,wide,blade)
                else:
                    obj.data = _end_mesh(wide,blade)
                obj[_MARK] = True
                continue
            if part.startswith('Lens_') and part not in (
                    'Lens_Bayonet 0','Lens_Bayonet 1','Lens_Bayonet 2','Lens_Retainer',
                    'Lens_Keyways','Lens_Fixings','Lens_Replacement','Lens_Mouth','Lens_Touch','Lens_Barrel'):
                continue
        elif family=='GRIP':
            if part.startswith(('Clamp_pad','Palm','OuterDigit','RepairedDigit','Index','Thumb','Gaiter')):
                continue
        elif part.endswith(('.Sole','.Tread')):
            continue
        if obj.type!='MESH':
            continue
        source = _register(obj)
        edge = {'TEAL':'TEAL_bevel','GRIP':'GRIP_wear','JADE':'JADE_edge'}[family]
        def paint(code,role,clip=None):
            panel = part.rsplit('.',1)[-1].split('_')[0] if role in ('plate','shin','boot') else ''
            def create():
                mask = stamp(clip) if clip is not None else (
                    stamp('back' if role=='rail' else role) if role in (
                        'front','back','rail','arm','cover','inlet','shoe plate') else None)
                return _Finish(role+' '+code,source,edge).paint(code,role,mask,clip,panel)
            return stock(('coat',source,edge,code,role,clip,panel),create)
        def iron(data,role='steel'):
            return stock(('iron',source,edge,*data,role),
                         lambda:_Finish(role+' '+data[0],source,edge).iron(*data,area=role))

        rim = part in ('Lens_Retainer','Lens_Keyways','Lens_Mouth','Lens_Barrel')
        if part=='Lens_Retainer':
            _casting(obj,stock('rim',lambda:_Finish('Mould sand').cast_face(_foundry())))
        replacements = {}
        for idx,slot in enumerate(obj.material_slots):
            if not slot.material or slot.material.get(_MARK):
                continue
            name = _name(slot.material)
            if 'EMIT' in name or not name.startswith(family+'_'):
                continue
            key = name[5:]
            mat = None
            if family=='TEAL':
                if key in ('First clip','Serviced clip','Keeper'):
                    i = ('First clip','Serviced clip','Keeper').index(key)
                    mat = paint(('A08F72','21927C','0C826A')[i],'dog',i)
                elif key in _HEAD_PAINT:
                    area = {'Escutcheon':'front','Cheek':'side','Inlet':'side',
                            'Balance rail':'rail','Chassis':'joint'}.get(part,'shell')
                    if part=='Cowl' and key=='Sea green':
                        area = 'cover'
                    if part=='Inlet' and obj.data.vertices[0].co.y>0:
                        area = 'inlet'
                    if key=='Bone':
                        area = 'back' if part=='Slipper' else 'ivory'
                    mat = paint('108873' if area=='joint' and key=='Sea green' else _HEAD_PAINT[key],area)
                elif rim and key in ('Blued iron','Ferrous','Turned land','Brushed steel','Black lacquer','Manganese'):
                    mat = iron(('39322D',.71,.194),'barrel')
                elif key=='Rubbed elastomer' and part in ('Flexure','Terminals'):
                    mat = stock('boot',lambda:_Finish('Rubber boot').gasket(True))
                elif key=='Rubbed elastomer' and part=='Lens_Keyways':
                    mat = stock('seal',lambda:_Finish('Dust seal').gasket())
                elif key in _HEAD_STEEL:
                    data = _HEAD_STEEL[key]
                    area = 'steel'
                    if part in ('Lens_Fixings','Lens_Replacement','Casing screws','Captive') or part.startswith('Lens_Bayonet'):
                        area = 'fastener'
                        data = ('39332E',.587,.44) if key not in ('Black lacquer','Manganese') else data
                    if part=='Servo':
                        area = 'hub'
                    elif part=='Captive':
                        area = 'stud'
                        data = ('5D5449',.546,.60)
                    elif part=='Yaw':
                        area = 'swivel'
                    mat = iron(data,area)
            elif family=='GRIP':
                jaw = part.startswith('Clamp_jaw')
                carriage = part=='Clamp_carriage'
                if key in _ARM_PAINT:
                    if key=='ivory':
                        area = 'shoe plate' if jaw else ('guard' if part=='Forearm_R' else 'ivory')
                    elif part=='Forearm_R' and key in ('lacquer','enamel'):
                        area = 'arm'
                    elif part in ('Cuff_R','Cuff_L','Clamp_pitch') and key=='deep':
                        area = 'bearing'
                    elif part.startswith(('Forearm','Upper','Elbow')) and key!='deep':
                        area = 'plate'
                    elif jaw and key=='mint':
                        area = 'tip'
                    elif (jaw or carriage) and key=='enamel':
                        area = 'lid' if carriage else 'bridge'
                    else:
                        area = 'shell'
                    code = {'arm':'04736B' if key=='lacquer' else '05796D',
                            'tip':'079E85','guard':'89795E'}.get(area,_ARM_PAINT[key])
                    mat = paint(code,area)
                elif carriage and key=='seal':
                    mat = stock('seal',lambda:_Finish('Dust seal').gasket())
                elif key in _ARM_STEEL:
                    area = 'jaw' if jaw else ('carriage' if carriage else 'steel')
                    if part in ('Cuff_R','Cuff_L','Clamp_pitch'):
                        area = 'wrist'
                    mat = iron(_ARM_STEEL[key],area)
            else:
                if key in _BODY_PAINT:
                    area = 'plate'
                    if key in ('ivory','chalk'):
                        # These thin warning bars are ink on the cowling.
                        # Use the same damage field across the exposed stock.
                        area = 'plate' if part=='Dorsal' else 'ivory'
                    elif key in ('navy','cowl'):
                        area = 'inside'
                    elif part.endswith(('.Shoe','.FootJoint')):
                        area = 'boot'
                    elif part.endswith(('.Shin','.Extractor')):
                        area = 'shin'
                    elif part.startswith(('Belt','Cervical','Neck')) or '.Link' in part:
                        area = 'joint'
                    mat = paint(_BODY_PAINT[key],area)
                elif key in _BODY_STEEL:
                    area = {'CervicalSocket':'socket','CervicalIndex':'graduated'}.get(part,'steel')
                    mat = iron(_BODY_STEEL[key],area)
            if mat:
                replacements[idx] = mat
        if replacements:
            if part.startswith('Clamp_jaw') or part in ('Lens_Retainer','Lens_Barrel'):
                _outside(obj,replacements,part.startswith('Clamp_jaw'))
            else:
                for i,m in replacements.items():
                    slot = obj.material_slots[i]
                    slot.link = 'OBJECT'
                    slot.material = m
            obj[_MARK] = True
