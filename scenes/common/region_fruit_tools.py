"""Small modelling and shading tools for FRUIT. All dimensions in millimetres until mesh export."""
import bpy
from math import pi, tau, sin, cos
import numpy as np
import base as B

PREFIX = 'FRUIT_'

def link(name, data=None, parent=None):
    o = bpy.data.objects.new(PREFIX + name, data)
    bpy.data.collections['FRUIT'].objects.link(o)
    if parent: o.parent = parent
    if data is None: o.empty_display_size = .014
    return o

def rig(name, track):
    root = link(name)
    return B.bake(root, track)

def mm(p):
    return tuple(x * .001 for x in p)

class Shell:
    """Mesh in a common local coordinate frame. Supports ring lofts with per-course materials."""
    def __init__(self):
        self.v, self.f, self.mi = [], [], []

    def point(self, xyz):
        self.v.append(tuple(xyz))
        return len(self.v)-1

    def ring(self, coords):
        return [self.point(p) for p in coords]

    def face(self, f, m=0):
        self.f.append(tuple(f))
        self.mi.append(m)

    def span(self, a, b, m=0, closed=True):
        for i in range(0 if closed else 1, len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]), m)

    def lathe(self, profile, n=128, sample=None):
        # Entries are (radius,z,material of interval arriving here).
        last = None
        for i, (r,z,m) in enumerate(profile):
            row = self.ring((r*cos(t),r*sin(t),z) if sample is None else sample(t,r,z,i)
                            for t in (tau*j/n for j in range(n)))
            if last is None: self.face(row[::-1],m)
            else: self.span(last,row,m)
            last = row
        self.face(last,profile[-1][2])
        return self

    def mesh(self, name, materials, parent=None, smooth=True):
        me = bpy.data.meshes.new(PREFIX + name)
        me.from_pydata([mm(p) for p in self.v],[],self.f)
        if not isinstance(materials,(tuple,list)): materials = [materials]
        for m in materials: me.materials.append(m)
        if len(materials)>1: me.polygons.foreach_set('material_index',np.asarray(self.mi,dtype=np.int32))
        if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(self.f),dtype=np.bool_))
        me.update()
        return link(name,me,parent)

def rgb(x):
    if not isinstance(x,str): return x
    def lin(t):
        c=int(t,16)/255.
        return c/12.92 if c<.04045 else ((c+.055)/1.055)**2.4
    return tuple(lin(x[j:j+2]) for j in (0,2,4)) + (1.,)

def material(name, color, rough=.48, metallic=0):
    m = bpy.data.materials.new(PREFIX+name)
    m.diffuse_color = rgb(color)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = rgb(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    return m

def ellipsoid(name, parent, mat, centre, radii, n=24, rings=16, shape=None):
    b=Shell()
    def sample(t,r,z,i):
        p=(r*cos(t),r*sin(t),z)
        if shape: p=shape(*p)
        return tuple(a+d*x for a,d,x in zip(centre,radii,p))
    b.lathe([(sin(a),-cos(a),0) for a in (pi*(i+.12)/(rings+.24) for i in range(rings+1))],n,sample)
    return b.mesh(name,mat,parent)

def linear_scale(o,keys):
    for g,s in keys:
        o.scale=(s,s,s) if isinstance(s,(float,int)) else s
        o.keyframe_insert('scale',frame=B.lf(g))
    B.linear(o)

def sat(t):
    return min(max(t,0.),1.)

def smoothstep(lo,hi,x):
    t=sat((x-lo)/(hi-lo))
    return t*t*(3.-2.*t)

class Shader:
    """Build a readable left-to-right dependency graph. Object coordinates are in mm."""
    def __init__(self, name, color, rough=.48, metallic=0):
        self.m=material(name,color,rough,metallic)
        self.nt=self.m.node_tree
        self.p=self.nt.nodes.get('Principled BSDF')
        self.tc=self.node('TexCoord')
        self.xyz=self.vec('MULTIPLY', self.tc.outputs['Object'],(1000.,)*3)

    def node(self, kind, title=None):
        n=self.nt.nodes.new('ShaderNode'+kind)
        if title: n.name=n.label=title
        return n

    def put(self,s,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.nt.links.new(v,s)
        elif v is not None:
            s.default_value=rgb(v)
        return s

    def set(self, socket, v):
        return self.put(self.p.inputs[socket],v)

    def calc(self,op,a,b=None,c=None,clip=False):
        n=self.node('Math')
        n.operation=op
        n.use_clamp=clip
        for j,x in enumerate((a,b,c)): self.put(n.inputs[j],x)
        return n.outputs[0]

    def add(self,a,b): return self.calc('ADD',a,b)
    def sub(self,a,b): return self.calc('SUBTRACT',a,b)
    def mul(self,a,b): return self.calc('MULTIPLY',a,b)
    def mad(self,a,b,c,clip=False): return self.calc('MULTIPLY_ADD',a,b,c,clip)
    def ab(self,a): return self.calc('ABSOLUTE',a)

    def remap(self,x,a,b,start=0,end=1,mode='LINEAR'):
        n=self.node('MapRange')
        n.interpolation_type=mode
        n.clamp=True
        for i,y in enumerate((x,a,b,start,end)): self.put(n.inputs[i],y)
        return n.outputs[0]

    def vec(self,op,a,b=None):
        n=self.node('VectorMath')
        n.operation=op
        self.put(n.inputs[0],a)
        self.put(n.inputs[1],b)
        return n.outputs[1 if op in ('DOT_PRODUCT','DISTANCE','LENGTH') else 0]

    def sep(self,v=None):
        n=self.node('SeparateXYZ')
        self.put(n.inputs[0],v if v is not None else self.xyz)
        return tuple(n.outputs)

    def pack(self,x,y,z):
        n=self.node('CombineXYZ')
        for i,v in enumerate((x,y,z)): self.put(n.inputs[i],v)
        return n.outputs[0]

    def mix(self,a,b,f,mode='MIX'):
        n=self.node('MixRGB')
        n.blend_type=mode
        for j,v in enumerate((f,a,b)): self.put(n.inputs[j],v)
        return n.outputs[0]

    def noise(self,size,detail=3,rough=.55,v=None,dist=0,title=None,channel=0):
        n=self.node('TexNoise',title)
        self.put(n.inputs['Vector'],self.xyz if v is None else v)
        for k,x in [('Scale',1/size),('Detail',detail),('Roughness',rough),('Distortion',dist)]:
            self.put(n.inputs[k],x)
        return n.outputs[channel]

    def ramp(self,fac,stops,kind='LINEAR',title=None):
        n=self.node('ValToRGB',title)
        self.put(n.inputs[0],fac)
        r=n.color_ramp
        r.interpolation=kind
        r.elements.remove(r.elements[1])
        for i,(t,c) in enumerate(stops):
            e=r.elements.new(t) if i else r.elements[0]
            e.position=t
            e.color=rgb(c)
        return n.outputs[0]

    def bump(self,height,mm=.12,strength=.7,normal=None,coat=False):
        n=self.node('Bump')
        for k,v in [('Height',height),('Distance',mm*.001),('Strength',strength),('Normal',normal)]:
            self.put(n.inputs[k],v)
        self.set('Normal',n.outputs[0])
        if coat: self.set('Coat Normal',n.outputs[0])
        return n.outputs[0]

    def attr(self,name):
        n=self.node('Attribute')
        n.attribute_name=name
        return n.outputs['Fac']

    def finish(self):
        # Walking socket.links once per input is quadratic on complex materials.
        parents={}
        for edge in self.nt.links:
            parents.setdefault(edge.to_node,[]).append(edge.from_node)
        levels={}
        def place(n,lev):
            if n in levels and levels[n]>=lev: return
            levels[n]=lev
            for p in parents.get(n,[]):place(p,lev+1)
        place(self.nt.nodes.get('Material Output'),0)
        y={}
        for n,d in levels.items():
            n.location=(300-d*302,y.get(d,440))
            y[d]=n.location.y-(480 if n.type in ('TEX_NOISE','TEX_VORONOI','TEX_IMAGE','TEX_COORD') else 335)
        return self.m

def board_at_shutter(g):
    """Exactly sample the board's baked per-frame position and quaternion at a shutter time.
    Interpolate the key values just as Blender does before quaternion normalization.
    """
    from mathutils import Quaternion
    f=int(g)
    u=g-f
    a=B.board(f)
    if u==0.:return a
    b=B.board(f+1)
    p,q=a.to_quaternion(),b.to_quaternion()
    if p.dot(q)<0:q.negate()
    rot=Quaternion(tuple((1.-u)*x+u*y for x,y in zip(p,q))).normalized()
    m=rot.to_matrix().to_4x4()
    m.translation=a.translation.lerp(b.translation,u)
    return m
