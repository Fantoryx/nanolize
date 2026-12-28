"""LIFE | the child's repaired can and all the air and water around it.

Units are metres. All functions that describe motion take the global clock, even
the cloth, which continues across the five supper shots. Frames are converted
only where keys are written. No handlers, drivers, unbaked caches or lamps.
"""
import math
import random
from math import cos, sin, pi, sqrt, exp, radians as rad, atan2, hypot
import bpy
import numpy as np
from mathutils import Vector as V, Euler, noise as mn
import base as B
import assets, supplied, craft

SEED_LOAM = 17371
SEED_ENAMEL = 5247
SEED_PETALS = 62460
SEED_FAN = 4728
SEED_LINEN = 3375
SEED_WINGS = 3405
BARK, STONES, CLODS, N_GRIT, FIBRES = 116, 42, 428, 1576, 64
FALLEN, AIRBORNE, CURLS = 94, 34, 4
CURL_POSITIONS = (8,13,15,79)  # compost, two on the rim, and tile
HOLES, JETS, BEADS, CROWNS = 28, 10, 35, 5
CROWN_LIFE = 2.36
JET_STEPS = 8   # 4 shutter intervals at 24 fps and a 180 degree shutter
BEAD_STEPS = 8
BEAD_SIDES, BEAD_RINGS = 8, 6
ROSE_DEW = 18
FILLING_SPRAY = ((-.55,.019,6),(.153,.067,6),(.847,-.043,7),(-.43,-.037,6))
PIPE_DEW = ((.062,-.64),(.113,-1.13),(.155,-.28),(.167,-.35),(.202,-1.53))
SCALE_HOLES = (0,5,9,12,19)
PEGS = ((.04,.48,.955),(.06,.937),(.055,.918))
# Normalized start on the line, width spanned, drop, cotton and faded edges.
WASH = ((.064,.828,.60,'E9E6DC','DCD9D2'),(.491,.415,.452,'348079','63A29A'),
        (.714,.405,.449,'CC633A','D58964'))
RAD = B.CAN_D/2
HALF = B.CAN_H/2
R = B.RING_R - B.RING_T
TAU = 2*pi
ZERO = (0.,0.,0.)
X, Y, Z = (V(p) for p in [(1,0,0),(0,1,0),(0,0,1)])
PREFIX = 'LIFE_'
COLL = None

# Small mesh tools. Curves and lathed metal are sampled in real distances.
def obj(name, data=None, parent=None, loc=ZERO):
    ob = bpy.data.objects.new(PREFIX+name,data)
    COLL.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    return ob


def mesh(name, verts, faces, material=None, parent=None, smooth=True, ids=None, loc=ZERO):
    me = bpy.data.meshes.new(PREFIX+name)
    me.from_pydata(verts,[],faces)
    me.update()
    if material:
        for m in (material if isinstance(material,(tuple,list)) else [material]):
            me.materials.append(m)
    if ids is not None:
        me.polygons.foreach_set('material_index',np.array(ids,dtype=np.int32))
    if smooth:
        me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    return obj(name,me,parent,loc)


def loops(n, rows, close=True, start=0, caps=False):
    faces=[]
    for i in range(rows-1):
        k=start+n*i
        for j in range(n if close else n-1):
            a=k+j
            b=k+(j+1)%n
            faces.append((a,b,b+n,a+n))
    if caps:
        faces.extend([tuple(range(start+n-1,start-1,-1)), tuple(range(start+(rows-1)*n,start+rows*n))])
    return faces


def lathe(name, profile, mat, parent=None, origin=ZERO, axis=Z, n=48, caps=True, deform=None):
    # (radius,height) ordered from bottom to top about axis.
    rot=Z.rotation_difference(V(axis).normalized())
    p=V(origin)
    verts=[]
    for r,h in profile:
        for i in range(n):
            a=TAU*i/n
            co=deform(r,h,a) if deform else (r*cos(a),r*sin(a),h)
            verts.append(tuple(p + rot @ V(co)))
    ob=mesh(name,verts,loops(n,len(profile),caps=caps),mat,parent)
    if caps:
        for face in ob.data.polygons[-2:]: face.use_smooth=False
    return ob


def eased_path(pts,steps=4):
    q=list(map(V,pts))
    lines=[]
    for i,(p,b) in enumerate(zip(q,q[1:])):
        v=(b-q[max(0,i-1)])*.5
        w=(q[min(i+2,len(q)-1)]-p)*.5
        for j in range(steps):
            t=j/steps
            lines.append(p+(b-p)*t*t*(3-2*t)+(v*(1-t)-w*t)*t*(1-t))
    return lines+[q[-1]]


def tube(name, points, r, mat, parent=None, n=9, closed=False):
    path=list(map(V,points))
    pts=[]
    prev=None
    for i,p in enumerate(path):
        a=path[i-1] if i>0 or closed else p
        b=path[(i+1)%len(path)] if i<len(path)-1 or closed else p
        w=(b-a).normalized()
        if prev is None: prev=X if abs(w.x)<.8 else Z
        u=(prev-w*w.dot(prev)).normalized()
        v=w.cross(u)
        prev=u
        radius=r[i] if isinstance(r,(list,tuple)) else r
        for j in range(n):
            t=TAU*j/n
            pts.append(tuple(p+radius*(u*cos(t)+v*sin(t))))
    faces=loops(n,len(path)+(1 if closed else 0),caps=not closed)
    if closed: faces=[tuple(i%len(pts) for i in f) for f in faces]
    return mesh(name,pts,faces,mat,parent)


def ellipsoid(name, centre, dims, mat, parent=None, n=14, m=8, axis=Z):
    rx,ry,rz=dims
    return lathe(name,[(max(.001,sin(pi*j/m)), -rz*cos(pi*j/m)) for j in range(m+1)],
        mat,parent,centre,axis,n,True,lambda r,z,a:(r*rx*cos(a),r*ry*sin(a),z))


def solid(ob,thickness):
    m=ob.modifiers.new('LIFE_Thickness','SOLIDIFY')
    m.thickness=thickness
    m.offset=0
    return ob


def shapes(ob, samples, label):
    """Bake a fixed-topology mesh. samples yields (global frame, Nx3 coords)."""
    key=ob.shape_key_add(name='LIFE_Rest',from_mix=False)
    seq=ob.data.shape_keys
    seq.name=PREFIX+label
    seq.use_relative=False
    for i,(g,vs) in enumerate(samples):
        if i: key=ob.shape_key_add(name='LIFE_%06.2f'%g,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',np.ascontiguousarray(vs,dtype=np.float32).ravel())
        seq.eval_time=key.frame
        seq.keyframe_insert('eval_time',frame=B.lf(g))
    B.linear(seq)
    ob.cycles.use_deform_motion=True
    return ob


# Shading helpers. Hex colours in the art direction are sRGB.
def rgb(code):
    def lin(v): return v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4
    return tuple(lin(int(code[j:j+2],16)/255) for j in (0,2,4))+(1.,)


def mat(name, col, rough=.5, metal=0., coat=0.):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    m.diffuse_color=rgb(col)
    bs=craft.principled(m)
    bs.inputs['Base Color'].default_value=rgb(col)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.21
    return m


class Shader:
    def __init__(self,m):
        self.mat=m
        self.nt=m.node_tree
        self.bs=craft.principled(m)
        self.count=0

    def node(self,kind):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(-1800+225*(self.count%7),-340*(self.count//7))
        self.count+=1
        return n

    def set(self,sock,x):
        if isinstance(x,bpy.types.NodeSocket): self.nt.links.new(x,sock)
        elif sock.type=='RGBA' and isinstance(x,(float,int)): sock.default_value=(x,x,x,1)
        else: sock.default_value=rgb(x) if isinstance(x,str) else x

    def plug(self,input_name,x):
        self.set(self.bs.inputs[input_name],x)

    def calc(self,op,a,b):
        n=self.node('Math')
        n.operation=op
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        return n.outputs[0]

    def vec(self,op,a,b):
        n=self.node('VectorMath')
        n.operation=op
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        return n.outputs[1 if op in ('DISTANCE','DOT_PRODUCT') else 0]

    def mix(self,f,a,b,op='MIX'):
        n=self.node('MixRGB')
        n.blend_type=op
        for i,x in enumerate((f,a,b)): self.set(n.inputs[i],x)
        return n.outputs[0]

    def remap(self,x,a,b,low=0,high=1):
        n=self.node('MapRange')
        for i,s in enumerate((x,a,b,low,high)): self.set(n.inputs[i],s)
        return n.outputs[0]

    def noise(self,p,scale,detail=3,rough=.65):
        n=self.node('TexNoise')
        self.set(n.inputs['Vector'],p)
        self.set(n.inputs['Scale'],scale)
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]

    def bump(self,x,depth,strength=.5,base=None,coat=False):
        n=self.node('Bump')
        self.set(n.inputs['Height'],x)
        n.inputs['Strength'].default_value=strength
        n.inputs['Distance'].default_value=depth
        if base: self.set(n.inputs['Normal'],base)
        self.plug('Normal',n.outputs[0])
        if coat: self.plug('Coat Normal',n.outputs[0])
        return n.outputs[0]

    def ramp(self,f,pairs):
        n=self.node('ValToRGB')
        self.set(n.inputs[0],f)
        for i,(p,c) in enumerate(pairs):
            e=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(p)
            e.position=p
            e.color=rgb(c)
        return n.outputs[0]

    def animated(self,name,keys):
        n=self.node('Value')
        n.label=name
        for g,v in keys:
            n.outputs[0].default_value=v
            n.outputs[0].keyframe_insert('default_value',frame=B.lf(g))
        return n.outputs[0]


def fleck(name, colours, gloss, metal, freq, depth, anis=(1,1,1)):
    m=mat(name,colours[0],gloss,metal)
    s=Shader(m)
    p=s.vec('MULTIPLY',s.node('TexCoord').outputs['Object'],anis)
    t=s.noise(p,freq,4)
    f=s.remap(t,.29,.73)
    s.plug('Base Color',s.mix(f,*colours))
    s.plug('Roughness',s.remap(t,.24,.76,gloss+.12,gloss-.09))
    s.bump(s.noise(p,4*freq,2),depth,.42)
    return m


def thin(name,col,t=.3):
    m=mat(name,col,.73)
    s=Shader(m)
    s.plug('Sheen Weight',.14)
    tr=s.node('BsdfTranslucent')
    s.set(tr.inputs[0],col)
    n=s.node('MixShader')
    s.set(n.inputs[0],t)
    s.set(n.inputs[1],s.bs.outputs[0])
    s.set(n.inputs[2],tr.outputs[0])
    s.set(m.node_tree.nodes.get('Material Output').inputs['Surface'],n.outputs[0])
    return m


def fresh_water(ripples=False):
    m=mat('Rippled_water' if ripples else 'Spring_water','FAFDFF',.038)
    s=Shader(m)
    s.plug('IOR',1.333)
    s.plug('Transmission Weight',1.)
    if ripples:
        # Capillary wrinkles live below the spacing of the jet cross
        # sections. The water shimmers as they turn through the sun.
        ripple=s.node('TexNoise')
        ripple.noise_dimensions='4D'
        s.set(ripple.inputs['Vector'],s.node('NewGeometry').outputs['Position'])
        s.set(ripple.inputs['W'],s.animated('Ripple phase',[(32,.47),(79,11.84)]))
        B.linear(m.node_tree)
        s.set(ripple.inputs['Scale'],278.)
        s.set(ripple.inputs['Detail'],1.35)
        s.set(ripple.inputs['Roughness'],.53)
        # Smooth shoulders refract the sky. The wrinkled sections
        # throw the long reflection out of line.
        macro=s.noise(s.node('NewGeometry').outputs['Position'],84.,1.73,.62)
        strength=s.remap(macro,.30,.71,.00014,.00247)
        n=s.node('Bump')
        s.set(n.inputs['Height'],ripple.outputs[0])
        s.set(n.inputs['Distance'],strength)
        s.set(n.inputs['Strength'],.89)
        s.plug('Normal',n.outputs[0])
        s.plug('Roughness',s.remap(ripple.outputs[0],.34,.71,.014,.12))
    tr=s.node('BsdfTransparent')
    light=s.node('LightPath')
    n=s.node('MixShader')
    s.set(n.inputs[0],light.outputs['Is Shadow Ray'])
    s.set(n.inputs[1],s.bs.outputs[0])
    s.set(n.inputs[2],tr.outputs[0])
    s.set(m.node_tree.nodes.get('Material Output').inputs['Surface'],n.outputs[0])
    return m

# -------------------------------------------------------- The two-litre can
CHIPS = (
    # angle, height, radii, surface slope, pressure
    (-.357, .0387, .014, .0033, -.075, .70),   # base of the lifting handle
    ( .39,  .0366, .014, .0057, -.29, 1.03),   # over the bead
    (-.523,-.0561, .012, .0049,  .21, .96),   # step ding
    ( .648, .008, .0053, .0060, -.98, .71),   # second dent
    ( .025,-.0678, .016, .0031, -.14, .88),   # low scrape
    (-.123, .0714, .008, .0047, -.18, .83),    # beneath the hoop
)


def wear_map(ob):
    """Localise wear on the enamel. Width is a distance along the cylinder.
    The material fractures the thin ends and pits the centre of each scar."""
    values=[];burn=[]
    for v in ob.data.vertices:
        x,y,z=v.co
        a=atan2(y,x)
        most=0.
        for az,h,w,d,tilt,strength in CHIPS:
            u=((a-az+pi)%TAU-pi)*RAD
            b=z-h-u*tilt
            q=(u/w)**2+(b/d)**2
            if q<7: most=max(most,exp(-.78*q)*strength)
        values.append(most)
        t=rad(4)
        da=.0784*(a+.13)
        dz=z+.011
        d=max(abs(da*cos(t)+dz*sin(t)),abs(-da*sin(t)+dz*cos(t)))-.015
        burn.append(exp(-(d/.0046)**2))
    halo=ob.data.attributes.new('LIFE_heat','FLOAT','POINT')
    halo.data.foreach_set('value',np.asarray(burn,dtype='f'))
    field=ob.data.attributes.new('LIFE_impact','FLOAT','POINT')
    field.data.foreach_set('value',np.array(values,dtype='f'))


def scale_marks(s,p):
    """Thin calcium left when stray drops evaporate. Keep the same map
    orientation and offset from the shell to the foot, lid and spout."""
    before={im.as_pointer() for im in bpy.data.images}
    im=assets.image(assets.path('acg_surfaceimperfections013','opacity'),'Non-Color')
    if im.as_pointer() not in before: im.name='LIFE_Limescale'
    tex=s.node('TexImage')
    tex.image=im
    tex.projection='BOX'
    tex.projection_blend=.25
    uv=s.vec('ADD',s.vec('MULTIPLY',p,(3.,3.,3.)),(.38,.58,.62))
    s.set(tex.inputs[0],uv)
    return tex.outputs[0]


def enamel(name, exposure=0.):
    """Vitreous blue, iron scale and the narrow dark shelf of the undercoat."""
    m=mat(name,'2F6FB0',.26,.03,.55)
    s=Shader(m)
    p=s.node('TexCoord').outputs['Object']
    lime=scale_marks(s,p)
    z=s.node('SeparateXYZ')
    s.set(z.inputs[0],p)
    coarse=s.noise(p,35,3,.57)
    med=s.noise(p,194,4,.65)
    grit=s.noise(p,944,2,.56)
    grain=s.noise(p,79,3.7,.61)
    pitting=s.mix(.38,s.mix(.26,med,grit),grain)
    run=s.noise(s.vec('MULTIPLY',p,(1.,1.,.12)),205,3,.65)
    if exposure=='belly':
        height=z.outputs[2]
        ends=s.remap(s.calc('ABSOLUTE',height,0),.070,.080,0.,.17)
        bead=s.remap(s.calc('ABSOLUTE',s.calc('SUBTRACT',height,.038),0),.0042,.0002,0,.128)
        damage=s.node('Attribute')
        damage.attribute_name='LIFE_impact'
        edge=s.calc('ADD',s.calc('ADD',ends,bead),s.calc('MULTIPLY',damage.outputs['Fac'],.319))
        edge=s.calc('ADD',edge,s.remap(coarse,.19,.8,-.075,.063))
        heat=s.node('Attribute')
        heat.attribute_name='LIFE_heat'
        halo=heat.outputs['Fac']
        edge=s.calc('ADD',edge,s.calc('MULTIPLY',halo,.129))
    elif exposure=='base':
        height=z.outputs[2]
        heel=s.remap(height,-.0807,-.0846,.033,.21)
        seam=s.remap(height,-.0776,-.07396,.0,.193)
        edge=s.calc('ADD',s.calc('ADD',heel,seam),s.remap(grain,.26,.71,-.095,.104))
    elif exposure=='spout':
        # Wear follows the pipe. Its underside and the contact at the brace
        # catch the most chalk and chipped enamel.
        axis=(V(B.ROSE)-V(B.SPOUT)).normalized()
        q=s.vec('SUBTRACT',p,B.SPOUT)
        height=s.vec('DOT_PRODUCT',q,tuple(axis))
        rise=s.vec('DOT_PRODUCT',q,tuple(X.cross(axis)))
        near=s.remap(s.calc('ABSOLUTE',s.calc('SUBTRACT',height,.1736),0),.020,.002,.0,1.)
        scuff=s.calc('MULTIPLY',s.remap(rise,-.012,.012,.027,.147),near)
        underside=s.remap(rise,-.004,-.012,.00,.047)
        scuff=s.calc('ADD',scuff,underside)
        throat=s.remap(height,.051,.008,.006,.175)
        joint=s.remap(height,.192,.22,0.,.155)
        edge=s.calc('ADD',s.calc('ADD',scuff,throat),joint)
        edge=s.calc('ADD',edge,s.remap(run,.21,.75,-.014,.087))
        # A few more small fractures along the folded edge, where the
        # handle brace and the narrowing cone are repeatedly knocked.
        slope=s.calc('ADD',s.remap(height,.048,.22,.0063,.0041),rise)
        seam=s.remap(s.calc('ABSOLUTE',slope,0),.004,.0003,0.,1.)
        scratch=s.calc('MULTIPLY',seam,s.remap(grain,.405,.67,.002,.146))
        small=s.calc('MULTIPLY',s.remap(grit,.52,.764,0.,.137),
                     s.remap(near,0.,1.,.76,1.))
        edge=s.calc('ADD',edge,s.calc('ADD',scratch,small))
    else: edge=exposure
    pits=s.calc('ADD',s.calc('ADD',pitting,edge),s.remap(lime,.23,.85,0,.067))
    eaten=s.remap(pits,.669,.683)
    scale=s.remap(pits,.706,.759)
    dust=s.remap(pits,.604,.681)
    canvas=s.ramp(coarse,[(.12,'205289'),(.49,'2F6FB0'),(.82,'477FB7')])
    aging=s.calc('MULTIPLY',dust,s.remap(run,.21,.76,.04,.39))
    canvas=s.mix(aging,canvas,'987858')
    if exposure=='belly':
        stain=s.calc('MULTIPLY',halo,s.remap(med,.15,.83,.13,.59))
        canvas=s.mix(stain,canvas,'423A30')
    rust=s.ramp(s.mix(.28,med,grit),[(.28,'301D17'),(.43,'633524'),(.53,'99512A'),(.64,'C17E48')])
    base=s.mix(s.remap(med,.38,.74),'191824','433B32')
    # These are old scars. A thin, dark band of oxidised iron lies
    # between the glazed blue edge and the softer rust in the hollow.
    speckle=s.remap(grit,.48,.696,.027,.77)
    iron=s.mix(speckle,base,'594332')
    colour=s.mix(scale,s.mix(eaten,canvas,iron),rust)
    s.plug('Base Color',s.mix(s.remap(lime,.052,.73,0.,.315),colour,'C1A581'))
    s.plug('Roughness',s.mix(eaten,s.remap(coarse,.22,.71,.17,.32),s.remap(med,.25,.78,.40,.77)))
    s.plug('Metallic',s.calc('ADD',s.remap(pits,.66,.7,.04,.60),s.remap(pits,.70,.75,0.,-.39)))
    s.plug('Coat Weight',s.calc('MULTIPLY',s.remap(lime,.04,.56,1.,.32),s.remap(pits,.618,.694,.87,.0)))
    s.plug('Coat Roughness',s.remap(s.mix(.48,med,run),.29,.74,.047,.224))
    s.plug('Coat IOR',1.54)
    h=s.calc('SUBTRACT',s.calc('ADD',s.calc('MULTIPLY',grit,.12),s.calc('MULTIPLY',med,.3)),eaten)
    s.bump(s.calc('ADD',h,s.calc('MULTIPLY',.48,lime)),.00054,.72,coat=True)
    return m


def shell_rad(z,a):
    r=RAD-.00165
    # A hard ding above the base and a shallow thumb-shaped depression.
    r-=.0038*exp(-(((a+pi+.55)%TAU-pi)/.225)**2-((z+.056)/.012)**2)
    r-=.0023*exp(-(((a+pi-.683)%TAU-pi)/.182)**2-((z-.013)/.023)**2)
    r+=.00026*cos(2*a+.55)*cos(z*23)+.00009*sin(5*a+z*20)
    return r


def side_pos(a,z,offset=0):
    r=shell_rad(z,a)+offset
    return (r*cos(a),r*sin(a),z)


def foot(root):
    """Rolled double seam where the can is set down on stone. The bottom
    sheet is recessed, with only the rolled lip touching the ground."""
    paint=enamel('Footing','base')
    def crimp(r,z,a):
        wear=exp(-(((a+pi+.545)%TAU-pi)/.182)**2)
        r-=wear*(.00053+.00027*cos(a*26.+1.17))
        r+=.000064*cos(a*9.)
        return r*cos(a),r*sin(a),z
    lathe('Can_foot_crimp',[(.056,-.081),(.059,-.0813),(.061,-.0827),
        (.062,-.08285),(.063,-.0825),(.065,-.08135),(.071,-.0814),
        (.073,-.0818),(.0746,-.0831),(.0754,-.08465),(.0762,-HALF),
        (.0784,-HALF),(.0796,-.0845),(.07998,-.0836),(.07998,-.0822),
        (.0796,-.0811),(.07935,-.0802),(.07923,-.0756),(.07898,-.0749),
        (.07847,-.0744),(.07735,-.0736)],paint,root,n=76,deform=crimp)
    lathe('Can_chime',[(.07835,-.075),(.07921,-.0749),(.07917,-.0744),
        (.07879,-.07395),(.0782,-.0736)],paint,root,n=112,caps=False,deform=crimp)


def body(root,blue,rim,bronze,gold):
    # Rolled raised bead and two changes of gauge at the ends.
    profile=[(.076,-HALF+.002),(.07825,-.074)]
    profile.extend((RAD-.00165,-.072+i*.003) for i in range(36))
    profile+=list(zip([.07835,.07868,.07963,.0799,.07982,.07936,.07854,.07835],
                      [.034,.0352,.0367,.0378,.0385,.0396,.0412,.0423]))
    profile.extend([(.07835,k) for k in [.045,.05,.06,.071,.074,.077,.081]])
    shell=lathe('Can_cobalt',profile,blue,root,n=154,caps=False,
          deform=lambda r,z,a:side_pos(a,z,r-(RAD-.00165)))
    wear_map(shell)
    foot(root)
    lathe('Can_rolled_lip',[(.078,.0788),(.07945,.0794),(.0800,.0807),
        (.0800,.08225),(.0796,.0835),(.0787,.0846),(.0775,HALF),(.0761,.08468),
        (.0752,.08365),(.075,.082),(.0759,.0803)],rim,root,n=112,caps=False)
    # Dish closing the front, with an off-centre fill opening and rolled edge.
    rings=[(.077,.080,0),(.075,.0809,0),(.070,.0815,-.002),(.055,.082,-.013),
           (.039,.082,-.025),(.034,.0823,-.031),(.033,.0832,-.032),(.032,.084,-.032),
           (.031,.084,-.032),(.030,.0834,-.032),(.030,.080,-.032),(.030,.076,-.032)]
    vs=[(r*cos(TAU*i/88),y+r*sin(TAU*i/88),z) for r,z,y in rings for i in range(88)]
    mesh('Can_fill_shoulder',vs,loops(88,len(rings)),rim,root)
    inside=mat('Cistern_dark','192432',.61,.23)
    lathe('Can_internal_wall',[(.072,.080),(.072,-.080),(.005,-.080)],inside,root,n=72,caps=False)
    lathe('Can_fill_inside',[(.076,-.081),(.076,-.080)],inside,root,n=80)
    lathe('Can_lid_medallion',[(.021,.0815),(.022,.0826),(.022,.0835),(.021,.0841),
        (.0195,.0841),(.0185,.0837),(.016,.0842),(.014,.0844),(.002,.0847)],
        gold,root,(.009,.037,0),n=64)
    for sign in [-1,1]:
        ellipsoid('Can_cap_pin',(.009+sign*.017,.037,.084),(.00145,.00145,.00065),bronze,root,10,4)


def curved_patch(root,brass,solder):
    """A thin hand-cut square, soft soldered over an old pinhole. A little
    off true. Holes were punched two at a time and aren't quite in register."""
    rng=random.Random(SEED_ENAMEL)
    def patch(u,v,thick):
        t=rad(4)
        h=-.011+u*sin(t)+v*cos(t)
        a=-.13+(u*cos(t)-v*sin(t))/.0784
        return side_pos(a,h,thick)
    rows=17
    rivets=[(.0117,-.0119),(.011,.0122),(-.0116,-.0111),(-.0121,.0118)]
    pts=[];dist=[]
    for j in range(rows):
        for i in range(rows):
            u=(i/(rows-1)-.5)*.030
            v=(j/(rows-1)-.5)*.030
            rr=min(hypot(u-x,v-y) for x,y in rivets)
            r=.015-max(abs(u),abs(v))
            # A few hammer blows around the pins and at the edge of the seam.
            d=.00089+rng.uniform(-.000061,.000061)+.000105*cos(320*u+80*v)
            d-=.00045*exp(-(rr/.0021)**2)+.00023*exp(-(r/.0016)**2)
            d+=.00012*sin(v*398+u*32.)*cos(217*u)
            pts.append(patch(u,v,d))
            dist.append(min(rr,r*.83))
    section=mesh('Can_repair_square',pts,loops(rows,rows,False),brass,root)
    exposed=section.data.attributes.new('LIFE_repair','FLOAT','POINT')
    exposed.data.foreach_set('value',np.asarray(dist,dtype='f'))
    solid(section,.00066)
    weld=[];sizes=[]
    for side in range(4):
        for j in range(28):
            t=side*pi/2
            u=(j/28-.5)*.030
            v=-.0151+rng.uniform(-.00024,.00032)
            weld.append(patch(u*cos(t)-v*sin(t),v*cos(t)+u*sin(t),.00059))
            sizes.append((.00112 if side==0 else .00089)*rng.uniform(.67,1.36))
    tube('Can_solder',weld,sizes,solder,root,8,True)
    for u,v in rivets:
        p=patch(u,v,.001)
        axis=V(p[:2]+(0,)).normalized()
        lathe('Can_patch_rivet',[(.00113,-.00071),(.00166,.00003),(.00159,.00031),
          (.00125,.00071),(.00065,.0009)],brass,root,p,axis,12)
    # One run of excess tin at the bottom corner.
    drip=[patch(.008-t*.0004,-.015-t*.0023,.00029) for t in (0.,.2,.78,1.)]
    tube('Can_solder_run',drip,[.00082,.00091,.00056,.00023],solder,root,7)


def lift_bow(root,p,sign,blue,brass,bronze):
    """A bent double ear fixes either end of the top bar. Keep the central
    86 mm clear for the hand, even along the inside of the arch."""
    ax=X*sign
    c=p+ax*.053
    for leg in (-1,1):
        # The front ear is set slightly further forward than the rear one.
        a=.151+(.43 if leg>0 else -.364)
        n=ax*cos(a)+Y*sin(a)
        anchor=n*.0789+Z*.059
        b=anchor+.0047*n
        pts=[c+.0048*Y*leg,c+ax*.003+.011*Y*leg-.0012*Z,
             c+ax*.006+.0175*Y*leg-.005*Z,
             ax*.066+Y*(.012+.025*leg)+Z*.123,
             b+n*.00035+Z*.036,b+n*.00067+Z*.018,b]
        wire=eased_path(pts,5)
        tube('Can_bow',wire,.00318,brass,root,n=13)
        # Oxidised socket, rolled edge and small pressure head at the lug.
        lathe('Can_bow_tab',[(.0098,-.0031),(.01015,-.00035),(.00935,.0007),
            (.0088,.0014),(.0065,.00146)],blue,root,anchor,n,n=28)
        lathe('Can_bow_washer',[(.0067,.0013),(.00692,.00175),(.00635,.0025),
            (.0053,.00264),(.0053,.00385),(.005,.00402)],bronze,root,anchor,n,n=24)
        ellipsoid('Can_bow_boss',b+n*.00062,(.0048,.0048,.0039),brass,root,18,7,n)
        # Short ferrule below the bend, along the line of the wire.
        lathe('Can_bow_collar',[(.00346,.0031),(.00385,.0037),(.0039,.0063),
            (.00352,.00662)],bronze,root,b,Z,n=18,caps=False)
    ellipsoid('Can_bow_hub',c+ax*.0035,(.0058,.0058,.0028),brass,root,18,6,ax)
    tube('Can_pin_slot',[c+ax*.0059+d*(Y+.4*Z) for d in (-.0023,.0023)],.00044,bronze,root,6)


def oiled_wood():
    # Growth lines follow X. The middle of each turned grip has been
    # burnished by a succession of small hands. Dirt sits by the ferrules.
    m=mat('Oiled_olive','5A3A28',.41,.0,.085)
    s=Shader(m)
    p=s.node('TexCoord').outputs['Object']
    parts=s.node('SeparateXYZ')
    s.set(parts.inputs[0],p)
    along=s.calc('ABSOLUTE',parts.outputs['X'],0.)
    worn=s.remap(along,.039,.019)
    grain=s.noise(s.vec('MULTIPLY',p,(.067,.94,1.4)),285.,3.4,.58)
    pore=s.noise(s.vec('MULTIPLY',p,(.19,1.,1.9)),1088.,2)
    coat=s.mix(.33,grain,pore)
    timber=s.ramp(coat,[(.28,'2F1A10'),(.44,'58301B'),(.54,'794929'),
                        (.61,'976944'),(.76,'583423')])
    dark=s.mix(s.remap(pore,.34,.74,.12,.54),timber,'2A1B10')
    s.plug('Base Color',s.mix(worn,dark,timber))
    s.plug('Roughness',s.calc('SUBTRACT',s.remap(grain,.22,.77,.57,.36),s.calc('MULTIPLY',.135,worn)))
    s.plug('Coat Roughness',.27)
    s.bump(coat,.00019,.54)
    return m


def grip_profile(r,h,a,flat):
    x=r*cos(a)
    if flat:
        # A short flat under the rear grip, shoulders still at D22.
        x=min(x,.01107-.00075*B.ease(abs(h+.001),.025,.010))
    return x,r*sin(a),h


def handles(root,wood,brass,bronze,blue):
    for name,p in [('Lift',V(B.CAN_TOP)),('Tip',V(B.CAN_REAR))]:
        lathe('Can_'+name+'_turned',[ (.0062,-.047),(.009,-.0463),(.0104,-.044),
          (.0106,-.041),(.0105,-.040),(.0098,-.039),(.0104,-.038),(.0104,-.035),
          (.011,-.026),(.011,-.019),(.011,-.009),(.011,.011),(.011,.018),
          (.011,.025),(.0106,.037),(.0098,.038),(.0105,.039),
          (.0106,.043),(.0097,.045),(.008,.046),(.006,.047)],wood,root,p,X,n=28,
          deform=lambda r,h,a:grip_profile(r,h,a,name=='Tip'))
        for sign in (-1,1):
            ax=sign*X
            lathe('Can_grip_ferrule',[(.0088,.043),(.0098,.0435),(.0099,.044),
               (.0096,.047),(.0074,.0478),(.005,.048),(.0048,.0525),(.007,.053),
               (.007,.055),(.0058,.056),(.003,.0566)],brass,root,p,ax,n=24)
            c=p+ax*.052
            if name=='Lift':
                lift_bow(root,p,sign,blue,brass,bronze)
            else:
                pts=[(.043*sign,-.061,.056),(.050*sign,-.078,.054),
                     (.054*sign,-.117,.044),(.054*sign,-.130,.036),
                     (.053*sign,-.136,.026),c,(.052*sign,-.136,.006),
                     (.051*sign,-.129,-.007),(.051*sign,-.115,-.019),
                     (.048*sign,-.067,-.047),(.043*sign,-.061,-.048)]
                tube('Can_rear_loop',eased_path(pts),.0035,brass,root,14)
                for h in (-.046,.056):
                    ellipsoid('Can_rear_boss',(.047*sign,-.063,h),(.008,.008,.0034),
                              bronze,root,12,6,V((.6*sign,-.8,0)))


# Water has cleared two irregular ranks of the old punched screen.
# A restricted hole gives a narrower jet with a shorter intact length.
# Transverse offset, rise, effective bore radius, in mm.
OUTLETS=((-17.,-6.,1.78),(-13.1,8.,1.46),(-10.2,-14.7,1.24),(-6.,15.,1.68),
         (-2.8,-6.6,1.84),(1.1,6.35,1.68),(5.7,-15.4,1.46),(9.2,12.7,1.76),
         (13.5,-7.6,1.65),(17.,5.9,1.18))


def hole_xy():
    vents=[(x,y) for x,y,r in OUTLETS]
    vents+=[(4.9*i,0.) for i in range(-4,5)]
    vents+=[(-18.,5.9),(-6.,7.2),(8.,6.1),(1.,16.8),
            (-10.,-7.6),(5.5,-7.2),(-3.,-15.4),(12.6,-14.3),(-15.3,-12.)]
    assert len(vents)==HOLES
    return [(x*.001,y*.001) for x,y in vents]


def perforated_rose(root,brass,bright,bronze,scale):
    from mathutils.geometry import delaunay_2d_cdt
    axis=(V(B.ROSE)-V(B.SPOUT)).normalized()
    centre=V(B.ROSE)
    # -Z of this local face goes towards the inside of the pipe.
    # Slack in the folded joint, where the perforated screen has
    # been crimped all the way back around the edge of the bell.
    def worked(r,h,a):
        turn=(.00024*cos(2*a)+.00012*sin(5*a-.37)+.000043*cos(12*a))*B.ease(h,-.007,.013)
        knock=exp(-(((a+.78+pi)%TAU-pi)/.28)**2)
        turn-=knock*.00058*B.ease(h,.003,.013)
        r+=turn
        return r*cos(a),r*sin(a),h+(.00013*sin(a*6)-knock*.00043)*B.ease(h,.006,.018)
    lathe('Can_rose_socket',[(.010,-.025),(.01155,-.0249),(.0124,-.024),
        (.01245,-.0216),(.01125,-.0202),(.01127,-.0147),(.01227,-.0134),
        (.01242,-.012),(.0115,-.0101),(.0115,-.0075),(.01235,-.0055),
        (.0151,-.0028),(.0203,.0013),(.02262,.0037),(.02392,.0062),
        (.02443,.0082),(.02435,.0094),(.02348,.01056),(.02342,.01208),
        (.02448,.01302),(.02452,.0163),(.0235,.0175),(.022,.0178),
        (.021,.014),(.019,.01),(.011,.001)],brass,root,centre,axis,56,False,deform=worked)
    # A dark return of old solder separates two narrow polished edges.
    lathe('Can_rose_joint',[(.0233,.0097),(.0238,.01062),(.0239,.01172),(.02342,.01228)],
          bronze,root,centre,axis,44,False,deform=worked)
    lathe('Can_rose_double_roll',[(.024,.0127),(.02495,.0135),(.02527,.0148),
        (.02514,.0163),(.02534,.0179),(.02518,.01875),(.02435,.01984),
        (.02356,.02004),(.0229,.01964),(.02268,.01872),(.0228,.0175)],
        bright,root,centre,axis,60,False,deform=worked)
    # A dark gasket peeks out at the collar. The sleeve can come off to
    # clean the inside of the screen.
    gasket=mat('Old_fibre_washer','32271D',.55,.11)
    lathe('Can_rose_packing',[(.01035,-.0278),(.01134,-.02745),(.01162,-.0269),
          (.01172,-.0254),(.0113,-.0244)],gasket,root,centre,axis,38,False)
    lathe('Can_rose_socket_lip',[(.0116,-.0247),(.01258,-.02404),(.01264,-.0234),
          (.01242,-.02233)],bright,root,centre,axis,40,False)
    lathe('Can_rose_recess',[(.020,.012),(.022,.015)],bronze,root,centre,axis,48)
    pts=[]
    rings=[]
    for j,(u,v) in enumerate([(0.,0.)]+hole_xy()):
        r=.0234 if not j else OUTLETS[j-1][2]*.001+.00005 if j<=JETS else .00124
        n=64 if not j else 12
        rings.append(tuple(range(len(pts),len(pts)+n)))
        pts.extend(V((u+r*cos(TAU*i/n),v+r*sin(TAU*i/n))) for i in range(n))
    vs,_,fs,_,_,orig=delaunay_2d_cdt(pts,[],rings,0,1e-7)
    # u is X, v points up the face. X cross v points into the spout.
    vaxis=X.cross(axis)
    def face(u,v): return centre+.019*axis+u*X+v*vaxis
    ob=mesh('Can_rose_28_bores',[face(*p) for p in vs],
            [tuple(reversed(f)) for f,s in zip(fs,orig) if len(s)==1],brass,root,False)
    solid(ob,.00067)
    # Residue around the active perforations. Three of these weeps
    # also reach the outside of the crimp, dulling the warm highlight.
    for j in SCALE_HOLES:
        u,v=hole_xy()[j]
        tube('Can_rose_calcium',[face(u+.0015,v)+axis*.00033,
            face(u+.0011,v-.0014)+axis*.00033,face(u+.0001,v-.0027)+axis*.0003,
            face(u+.00035,v-.0042)+axis*.0002],[.00035,.00055,.0005,.00018],scale,root,6)


    # Visible edges of the lime left in the turned channels. Follow
    # the worked profile. The scoured parts in between still reflect.
    rng=random.Random(SEED_ENAMEL+128)
    spin=Z.rotation_difference(axis)
    for a0,length,h,r in [(-1.39,.56,.011,.02386),(-.29,.33,.011,.02383),
                          (.195,.81,.011,.02391),(.499,.47,.0135,.02484),
                          (1.13,.71,.011,.02408)]:
        path=[];size=[]
        for k in range(14):
            t=k/13
            a=a0+length*t
            path.append(centre+spin@V(worked(r+rng.uniform(-.00023,.00023),
                        h+.0002*sin(3*pi*t)+rng.uniform(-.00022,.00022),a)))
            size.append((.00016+.00054*sin(pi*t)**.43)*rng.uniform(.37,1.24))
        tube('Can_rose_bloom',path,size,scale,root,6)


SOCKET=((.023,.002),(.023,.009),(.022,.011),(.0205,.0125),(.018,.0135),(.016,.016))


def socket_weld(root,paint):
    # Locate the seam along the intersection of the oval boss with the
    # pressed wall. The join has been sweated a second time on the low side.
    rng=random.Random(SEED_ENAMEL+40)
    p=V(B.SPOUT)+Z*.009
    lathe('Can_socket',SOCKET,paint,root,p,Y,64,False,
        deform=lambda r,h,a:(r*cos(a),1.17*r*sin(a),h))
    path=[];radii=[]
    for i in range(120):
        a=TAU*i/120
        lo,hi=SOCKET[0][1],SOCKET[-1][1]
        for _ in range(11):
            h=(lo+hi)*.5
            r=next(r0+(r1-r0)*(h-h0)/(h1-h0)
                for (r0,h0),(r1,h1) in zip(SOCKET,SOCKET[1:]) if h0<=h<=h1)
            q=p+V((r*cos(a),h,1.17*r*sin(a)))
            if q.xy.length<shell_rad(q.z,atan2(q.y,q.x)): lo=h
            else: hi=h
        path.append(q+Y*.00023)
        radii.append(rng.uniform(.00051,.00113)*(.92-.26*sin(a)+.17*sin(a*7)))
    tube('Can_socket_seam',path,radii,paint,root,n=8,closed=True)


def stay_seam(root,paint):
    """Follow the pressed channel across the top of the tapered pipe.
    At the folded sides the solder turns down with the edge of the stay."""
    p=V(B.SPOUT)
    axis=(V(B.ROSE)-p).normalized()
    up=X.cross(axis)
    rng=random.Random(SEED_ENAMEL+34)
    path=[]
    size=[]
    for i in range(80):
        t=i*TAU/80
        x=.00675*math.copysign(abs(cos(t))**.39,cos(t))
        z=.06412+.00116*math.copysign(abs(sin(t))**.55,sin(t))
        z+=.00015*sin(8*t)+rng.uniform(-.00015,.00015)
        h=.172
        for j in range(4):
            r=.0151-.0046*(h-.046)/.163
            lift=sqrt(r*r-x*x)
            h=(z-p.z-up.z*lift)/axis.z
        path.append(p+axis*h+X*x+up*(lift+.00017))
        size.append((.00061+.00014*cos(t*5))*rng.uniform(.72,1.42))
    tube('Can_braze',path,size,paint,root,n=7,closed=True)


def rose_metal():
    """Water evaporates down the brass bell and leaves lime over the oxide.
    The turned outer lip is clear where it is rubbed to clean the holes."""
    m=mat('Spun_brass','C89B51',.24,.87)
    s=Shader(m)
    axis=(V(B.ROSE)-V(B.SPOUT)).normalized()
    p=s.vec('SUBTRACT',s.node('TexCoord').outputs['Object'],B.ROSE)
    length=s.vec('DOT_PRODUCT',p,tuple(axis))
    high=s.vec('DOT_PRODUCT',p,tuple(X.cross(axis)))
    n=s.noise(p,174,4,.69)
    pits=s.noise(p,758,2.5,.64)
    grain=s.noise(s.vec('ADD',s.vec('MULTIPLY',p,(.12,.12,.12)),
                              s.vec('MULTIPLY',(.47,.815,.302),length)),3300.,1.23)
    run=s.remap(high,.014,-.016,.0,.103)
    rim=s.remap(length,.0055,.012,0.,.112)
    recess=s.remap(length,-.010,-.016,.0,.054)
    rating=s.calc('ADD',s.calc('ADD',run,s.calc('ADD',rim,recess)),s.mix(.28,n,pits))
    oxide=s.remap(rating,.548,.733)
    scale=s.remap(rating,.73,.804)
    # Rain dries on the underside and at the turned grooves. The
    # socket and the lip go bright where fingers twist off the rose.
    brass=s.ramp(s.mix(.24,n,grain),[(.25,'90512B'),(.405,'C78339'),(.62,'F6C27A'),(.76,'FFDC97')])
    patina=s.ramp(s.mix(.18,pits,n),[(.27,'251D19'),(.51,'603C24'),(.606,'715331'),(.725,'598C7B')])
    stain=s.mix(oxide,brass,patina)
    waterline=s.calc('ABSOLUTE',s.calc('SUBTRACT',length,.0098),0.)
    salts=s.remap(waterline,.0041,.00015,0.,1.)
    pools=s.remap(high,.007,-.015,.05,1.)
    edge=s.calc('MULTIPLY',salts,s.remap(pits,.38,.72,.16,.94))
    verdigris=s.calc('MULTIPLY',s.calc('MAXIMUM',edge,scale),pools)
    rough=s.mix(oxide,s.remap(grain,.3,.65,.135,.31),s.remap(pits,.27,.78,.31,.56))
    s.plug('Base Color',s.mix(verdigris,stain,s.mix(n,'497569','DECCA6')))
    s.plug('Roughness',s.mix(verdigris,rough,.64))
    s.plug('Metallic',s.remap(rating,.6,.787,.94,.106))
    if B.STATE=='A':
        wash=s.remap(length,-.005,.015,0.,1.)
        wetted=s.remap(s.mix(.38,n,pools),.405,.686)
        s.plug('Coat Weight',s.calc('MULTIPLY',wash,wetted))
        s.plug('Coat Roughness',.058)
        s.plug('Coat IOR',1.333)
    s.bump(s.mix(.45,grain,s.mix(.52,scale,oxide)),.000168,.56)
    return m


def spout(root,rim,bronze,gold,brass,scale):
    p=V(B.SPOUT)
    axis=(V(B.ROSE)-p).normalized()
    blue=enamel('Spout','spout')
    lathe('Can_spout',[(.017,.0),(.017,.022),(.0161,.032),(.0151,.046),
        (.0105,.209),(.0109,.212),(.01075,.219),(.0099,.221),(.0097,.236)],blue,root,p,axis,44)
    # The pressed edges lap along the pipe, with a little scalloped
    # build-up of solder and paint visible at the less regular end.
    seam=[]; radius=[]
    rng=random.Random(SEED_ENAMEL+81)
    for i in range(57):
        t=i/56
        h=.042+.167*t
        r=.0151-.0046*(h-.046)/.163
        a=-.43+.015*cos(t*14)+.007*sin(t*64)
        n=X*cos(a)+X.cross(axis)*sin(a)
        seam.append(p+h*axis+n*(r-.00034))
        radius.append((.0006+.0003*(1-t)**3)*rng.uniform(.87,1.14))
    tube('Can_folded_spout',seam,radius,blue,root,7)
    socket_weld(root,enamel('Socket',.159))
    lathe('Can_pipe_crimp',[(.01075,.211),(.01135,.212),(.01135,.215),
        (.01092,.216)],brass,root,p,axis,32,False)
    pressed_stay(root,rim,brass)
    stay_seam(root,blue)
    perforated_rose(root,rose_metal(),gold,bronze,scale)


def brass_sheet():
    m=mat('Shim','BF9054',.3,.82)
    s=Shader(m)
    p=s.node('TexCoord').outputs['Object']
    grain=s.noise(s.vec('MULTIPLY',p,(1,1,.047)),1170,2)
    spots=s.noise(p,145,3)
    pits=s.noise(p,628,2)
    flux=s.node('Attribute')
    flux.attribute_name='LIFE_repair'
    edge=s.remap(flux.outputs['Fac'],.0002,.0047,1.,.0)
    tarnish=s.remap(s.mix(.19,s.mix(.22,spots,pits),edge),.38,.72)
    bronze=s.mix(tarnish,'D9AB63','63402A')
    green=s.calc('MULTIPLY',edge,s.remap(s.mix(.33,spots,pits),.525,.68,.0,.82))
    s.plug('Base Color',s.mix(green,bronze,'54756A'))
    s.plug('Metallic',s.remap(tarnish,0.,1.,.89,.48))
    s.plug('Roughness',s.calc('ADD',s.remap(grain,.26,.74,.115,.29),s.remap(tarnish,.04,.9,0,.225)))
    s.bump(s.mix(.56,spots,grain),.000076)
    return m


def abrasions(root,bronze,rust,scale):
    # Fine pressure scratches in the enamel. Buried ends, very narrow slivers
    # and an oxide tail beneath a damaged handle lug.
    rng=random.Random(SEED_ENAMEL+4)
    def nick(a,h,du,dz,width,mat,sag=0.):
        path=[];sizes=[]
        for i in range(13):
            t=i/12
            y=h+t*dz+sag*t*(1-t)
            path.append(side_pos(a+t*du/.0784,y,.000032+rng.uniform(-.000055,.000055)))
            sizes.append(width*(.18+.86*sin(t*pi)**.5)*rng.uniform(.51,1.19))
        tube('Can_hairline',path,sizes,mat,root,n=5)
    for row in [
        (-.478,-.054,.0185,.0054,.00036,rust,-.0063),
        (-.44,-.057,.0117,.0007,.00018,bronze,-.002),
        (-.518,-.0605,.0164,-.0002,.00025,bronze,-.0012),
        (.443,.0207,.017,-.0186,.00025,rust,-.008),
        (.484,.014,.012,-.013,.00017,bronze,-.005),
        (-.529,.016,.016,.0012,.00017,scale,.0019),
        (.337,.054,.00012,-.010,.00021,rust,.0004),
        (.308,.05,-.0016,-.007,.00016,rust),
        (.228,.032,.0181,-.0008,.00015,bronze,-.0013),
        (.632,-.047,.0037,-.014,.00021,bronze,.002),
        (.609,-.048,.0039,-.011,.00015,scale,.001),
        (-.756,-.010,.0058,-.009,.00023,scale,-.006),
    ]: nick(*row)


def pressed_stay(root,blue,brass):
    # Two flat legs folded into a little channel. The end curls down and is
    # hard-soldered to the pipe. Profile dimensions follow the sheet gauge.
    for sign in (-1,1):
        path=[(.014*sign,.076,.054),(.014*sign,.082,.054),
              (.013*sign,.091,.055),(.005*sign,.132,.059),(.00338*sign,.161,.0615),
              (.00338*sign,.196,.0652),(.00338*sign,.204,.0651),
              (.00338*sign,.213,.062),(.00338*sign,.219,.061)]
        prof=[(-.0033,-.0001),(-.00295,-.00112),(-.0022,-.00142),
              (.0022,-.00142),(.00295,-.00112),(.0033,-.0001),
              (.00305,.00118),(.0026,.00163),(-.0026,.00163),(-.00305,.00118)]
        vs=[]
        for a,b,c in eased_path(path):
            for x,z in prof:
                vs.append((a+x,b,c-z))
        stay=mesh('Can_folded_stay',vs,loops(len(prof),len(vs)//len(prof),caps=True),blue,root)
        ellipsoid('Can_stay_tab',(.014*sign,.0779,.054),(.0069,.009,.003),blue,root,17,8,Y)
        for h in [.049,.059]:
            ellipsoid('Can_stay_pin',(.014*sign,.0803,h),(.00153,.00153,.00096),brass,root,12,4,Y)


def inside_water(root,water):
    # Gravity stays vertical as the body pitches. Below the rear fill lip
    # even at the greatest pitch. Down by 5.3 mm over the pour (about 90 ml).
    n=44
    profile=[(.0704,-.078),(.0704,0),(.0692,0),(.065,0),(.054,0),(.026,0),(.001,0)]
    def points(g):
        down=B.axis(B.can(g).inverted(),Z)
        level=-.008-.0053*B.ease(g,34,69)
        v=[]
        for j,(r,z) in enumerate(profile):
            for k in range(n):
                a=TAU*k/n
                x,y=r*cos(a),r*sin(a)
                if j:
                    z=(level-x*down.x-y*down.y)/down.z
                    z+=.0017 if j==1 else .00046 if j==2 else 0.
                    z+=.0022*sin(k*TAU/n)*B.ease(g,31,35)*(1-B.ease(g,35,45))
                v.append((x,y,z))
        return v
    o=mesh('Can_contents',points(1),loops(n,len(profile),caps=True),water,root)
    shapes(o,((g,points(g)) for _,g in B.frames()),'Level')


def retained_water(root,water):
    """A fine spray from filling the can. These small drops cling to the
    enamel, spout and seams, so all can share one rigid mesh."""
    rng=random.Random(SEED_ENAMEL+11)
    vs=[];fs=[]
    def bead(point,radii,n,m,axis):
        p=V(point)
        turn=Z.rotation_difference(axis.normalized())
        faces=loops(n,m+1,start=len(vs),caps=True)
        rx,ry,rz=radii
        for j in range(m+1):
            phi=pi*j/m
            s=max(.001,sin(phi))
            for i in range(n):
                a=TAU*i/n
                vs.append(tuple(p+turn@V((rx*s*cos(a),ry*s*sin(a),-rz*cos(phi)))))
        fs.extend(faces)
    for centre,h,amt in FILLING_SPRAY:
        for i in range(amt):
            a=centre+rng.uniform(-.079,.079)
            z=h+rng.uniform(-.008,.010)
            r=rng.uniform(.00035,.00105)
            bead(side_pos(a,z,.00004),(r,r*1.15,r*.63),9,4,V((cos(a),sin(a),0)))
    axis=(V(B.ROSE)-V(B.SPOUT)).normalized()
    up=X.cross(axis)
    for _ in range(ROSE_DEW):
        a=rng.uniform(0.,TAU)
        n=X*cos(a)+up*sin(a)
        p=V(B.ROSE)+.017*axis+.02535*n
        r=rng.uniform(.00053,.00125)
        bead(p,(r,r*.97,r*.86),8,5,n)
    for i,(h,a) in enumerate(PIPE_DEW):
        n=X*cos(a)+up*sin(a)
        p=V(B.SPOUT)+h*axis+(.0151-.0046*(h-.046)/.163)*n
        r=(.00162,.00193,.00128,.00096,.0017)[i]
        bead(p+n*(.056*r),(r,r*1.12,r*.92),9,6,n)
    for h,a,r in [(.123,-1.04,.00081),(.185,-1.28,.00111),(.193,-1.34,.00077),
                  (.075,-.69,.001),(.064,-.91,.00081),(.147,.68,.00072)]:
        n=X*cos(a)+up*sin(a)
        p=V(B.SPOUT)+h*axis+(.0151-.0046*(h-.046)/.163)*n
        bead(p,(r,r*.91,r*.84),8,4,n)
    # Wet skirts at the bottom of the screen. Water bridges part of
    # the rolled rim and catches in the course of the old braze.
    for h,a,r in [(.016,-1.89,.00121),(.017,-1.31,.00141),(.018,-1.12,.00171),
                  (.016,-.83,.00132),(.016,.31,.00153),(.008,-.43,.0011)]:
        n=X*cos(a)+up*sin(a)
        p=V(B.ROSE)+h*axis+(.02524 if h>.011 else .02445)*n
        bead(p,(r,r*.98,r*.84),9,5,n)
    mesh('Can_filling_spray',vs,fs,water,root)


def running_drop(root,water):
    """One heavy bead from filling. It creeps below the pressed bead,
    releases when the boy tips the can and leaves a fine, continuous film.
    Integrate in (distance around the shell, height), using the moving
    can's projection of gravity. Contact holds again at a rough patch."""
    radius=RAD-.00165
    a=-.604
    u,h=radius*a,.0024
    length=0.
    path=[]
    times=np.arange(31.,69.001,.25)
    for g in times:
        down=B.axis(B.can(g).inverted(),-Z)
        du=down.y*cos(a)
        angle=atan2(du,-down.z)
        # The edges of the trail meander over imperfections in the paint.
        angle+=.34*mn.noise((u*110.,h*133.,.45))
        speed=.042*B.ease(g,32.,36.)*(1.-B.ease(g,44.,49.))
        speed+=.033*B.ease(g,56.,60.)*(1.-B.ease(g,61.,66.))
        speed*=1.+.23*mn.noise((3.74,7.9,g*.39))
        step=speed/(4*B.FPS)
        u+=step*sin(angle)
        h-=step*cos(angle)
        a=u/radius
        length+=step
        path.append((length,u,h,angle))
    d,x,y,theta=np.asarray(path).T
    # Interpolate by arclength so the trail stays where it was laid down.
    n,m=11,35
    def pose(i):
        extent=d[i]
        run=B.ease(extent,.0001,.0052)
        r=.00225-.00029*B.ease(extent,0.,.029)
        # Leading nose and tapered follower. Section sizes are relative
        # to the radius of the head, the underside is inside the enamel.
        alpha=np.linspace(.008,pi-.145,18)
        c=np.cos(alpha)
        offsets=extent+c*r*(1.+.31*run*(1.-c))
        s=np.sin(alpha)
        tail=np.linspace(offsets[-1]-.00003,-.0023,m)
        ds=np.r_[offsets,tail]
        taper=1.-np.linspace(0.,1.,m)**4
        film=taper*run*(1.+.387*np.cos(583*tail)+.129*np.sin(1477*tail))
        width=np.r_[r*(s+.043*run*(1.-c)),.00072*film]
        thick=np.r_[.85*r*s,.00024*film]
        xs=np.interp(ds,d,x);ys=np.interp(ds,d,y)
        direction=np.interp(ds,d,theta)
        out=[]
        for k,dt in enumerate(ds):
            off=dt-np.clip(dt,0.,extent)
            tangent=direction[k]
            if dt>extent:
                tangent=theta[i]
                # A static bead can turn with the change of gravity.
                xs[k]=x[i]
                ys[k]=y[i]
            for j in range(n):
                t=TAU*j/n
                cross=width[k]*sin(t)
                dx=off*sin(tangent)+cross*cos(tangent)
                dz=-off*cos(tangent)+cross*sin(tangent)
                out.append(side_pos((xs[k]+dx)/radius,ys[k]+dz,thick[k]*(cos(t)+.07)))
        return out
    pts=pose(0)
    ob=mesh('Can_running_bead',pts,loops(n,len(pts)//n,caps=True),water,root)
    shapes(ob,((times[i],pose(i)) for i in range(0,len(times),2)),'Wetted_enamel')
    ob.cycles.motion_steps=2


def watering_can():
    root=obj('Can')
    if B.STATE=='A':
        B.bake(root,B.can)
        # Use the shared pose also at the parcel launch times. Linear
        # interpolation over a whole frame during the fast tip otherwise
        # leaves a small gap at the screen while the shutter is open.
        prev=B.can(32).to_quaternion()
        for i in range(32*JET_STEPS,74*JET_STEPS):
            g=i/JET_STEPS
            if g.is_integer(): continue
            m=B.can(g)
            root.location=m.translation
            q=m.to_quaternion()
            if q.dot(prev)<0: q.negate()
            root.rotation_quaternion=q
            prev=q
            for attr in ('location','rotation_quaternion'):
                root.keyframe_insert(attr,frame=B.lf(g))
        B.linear(root)
    else: root.matrix_world=B.can(B.START)
    blue=enamel('Cobalt','belly')
    rim=enamel('Thinned_enamel',.108)
    brass=fleck('Patina',('805037','DFAA6B'),.26,.845,65,.000071)
    gold=fleck('Buffed_brass',('AD7842','EED39A'),.204,.91,135,.000055)
    bronze=fleck('Oxidised_brass',('39291C','AF7842'),.47,.78,100,.00018)
    solder=fleck('Pewter',('5A514C','CCCABE'),.379,.77,300,.00024)
    rust=fleck('Iron_rust',('3D2820','AB5529'),.69,.28,175,.0003)
    scale=fleck('Lime',('937E68','D7CBB3'),.68,.12,310,.0002)
    wood=oiled_wood()
    body(root,blue,rim,bronze,gold)
    curved_patch(root,brass_sheet(),solder)
    abrasions(root,bronze,rust,scale)
    handles(root,wood,brass,bronze,rim)
    spout(root,rim,bronze,gold,brass,scale)
    return root

# -------------------------------------------------------------- The loam
def procedural_loam():
    return fleck('Friable_loam',('261B14','76523D'),.84,0.,100,.004)


def compost(m):
    """Break up the 1 mm texels of the farm soil with fine potting material.
    Aggregate pigment and the very smallest bits of pumice are in the
    shader. Larger grains and mineral inclusions have their own geometry."""
    s=Shader(m)
    p=s.node('TexCoord').outputs['Object']
    original=s.bs.inputs['Base Color']
    col=original.links[0].from_socket if original.is_linked else tuple(original.default_value)
    normal=s.bs.inputs['Normal']
    n=normal.links[0].from_socket if normal.is_linked else None
    flecks=s.noise(p,363,2,.61)
    patches=s.noise(p,19,3,.63)
    # A fine matrix and ragged clots of compost. Pumice breaks
    # out from the lit sides, with some larger chips in geometry.
    crumbs=s.noise(p,123.,2.18,.58)
    amount=s.mix(.16,s.mix(.31,flecks,crumbs),patches)
    loam=s.mix(1.,col,s.remap(amount,.31,.68,.32,1.53),'MULTIPLY')
    pale=s.remap(amount,.625,.716)
    silica=s.ramp(flecks,[(.61,'8C6947'),(.77,'B39F7E'),(.85,'E1D6BC')])
    s.plug('Base Color',s.mix(pale,loam,silica))
    s.bump(s.mix(.45,flecks,crumbs),.00117,.88,base=n)


def absorption(m):
    """Even the bark flakes and perlite receive the same wet front. Darken
    first. Only saturated hollows take a clear coat of standing water."""
    s=Shader(m)
    p=s.node('NewGeometry').outputs['Position']
    def source(k):
        r=s.bs.inputs[k]
        return r.links[0].from_socket if r.is_linked else tuple(r.default_value) if r.type=='RGBA' else r.default_value
    col=source('Base Color')
    dull=source('Roughness')
    x=s.noise(p,48,4)
    y=s.noise(p,239,2)
    edge=s.calc('ADD',s.remap(x,.19,.8,-2.6,1.75),s.remap(y,.22,.76,-1.89,1.14))
    arrival=s.node('Attribute')
    arrival.attribute_name='LIFE_first_water'
    frame=s.animated('Soak clock',[(36,36),(40,40),(80,80),(85,85)])
    B.linear(m.node_tree)
    elapsed=s.calc('SUBTRACT',frame,arrival.outputs['Fac'])
    gain=s.calc('ADD',s.calc('MULTIPLY',edge,s.remap(elapsed,-.3,1.1,.1,1.)),elapsed)
    wet=s.remap(gain,-.08,1.63)
    full=s.remap(gain,.61,4.7)
    # Breaking up roughness and sheen separately avoids a flat silver patch.
    dark=s.mix(wet,col,(.302,.236,.181,1),'MULTIPLY')
    s.plug('Base Color',s.mix(full,dark,(.677,.652,.624,1),'MULTIPLY'))
    s.plug('Specular IOR Level',s.remap(wet,0.,1.,.39,.072))
    damp=s.mix(.48,x,y)
    s.plug('Roughness',s.mix(wet,dull,s.remap(damp,.34,.65,.48,.77)))
    relief=s.vec('DOT_PRODUCT',p,(0.,0.,1.))
    depression=s.remap(relief,B.SOIL_Z-.003,B.SOIL_Z+.0038,1.,.103)
    glint=s.calc('MULTIPLY',full,s.remap(s.mix(.33,x,y),.377,.43,.954,.009))
    s.plug('Coat Weight',s.calc('MULTIPLY',glint,depression))
    s.plug('Coat Roughness',s.remap(y,.29,.64,.023,.238))
    s.plug('Coat IOR',1.333)
    if s.bs.inputs['Normal'].is_linked: s.plug('Coat Normal',source('Normal'))
    return m


def soak(fan,height,soil,drips):
    """First arrival of the front as capillary spread from ballistic hits.
    A 1cm initial splash, then diffusion. The field is evaluated in seconds
    of movie time (24ths) in a strip around the surveyed WATER_ZONE."""
    hits=[]
    for j in range(JETS):
        g=fan.start[j]
        while g<fan.end[j]:
            when,p=fan.contact(j,g,height)
            hits.append((when,p.x,p.y))
            g+=.39 if g<40 or g>60 else 1.12
    for g,_,hit,p,v,_,_ in drips:
        _,q=contact(p,v,g,height)
        hits.append((hit,q.x,q.y))
    hits=np.array(hits,dtype='f')
    for ob in soil:
        # All grit is modelled in survey coordinates.
        me=ob.data
        vs=np.empty(len(me.vertices)*3,dtype='f')
        me.vertices.foreach_get('co',vs)
        x,y,z=vs.reshape(-1,3).T
        ix=np.flatnonzero(((x-B.WATER_ZONE[0])**2+(y-B.WATER_ZONE[1])**2)<.325**2)
        times=np.full(len(x),120.,dtype='f')
        for start in range(0,len(ix),512):
            ids=ix[start:start+512]
            d2=(x[ids,None]-hits[:,1])**2+(y[ids,None]-hits[:,2])**2
            t=hits[:,0]+np.maximum(0.,d2-.012**2)/.000153
            times[ids]=np.minimum(120,t.min(axis=1))+.4*np.clip((z[ids]-B.SOIL_Z)/.006,-.32,1.4)
        a=me.attributes.new('LIFE_first_water','FLOAT','POINT')
        a.data.foreach_set('value',times)


def loam():
    before={im.as_pointer() for im in bpy.data.images}
    def soil_pbr(tex):
        return assets.pbr('LIFE_Farm_loam',tex,mapping='uv',variation=.09,break_tiling=0.,
                scale_m=2.,per_object=False,ao=.86,bump_strength=.86,value=.92,saturation=.84)
    m=supplied.take('LIFE',soil_pbr,procedural_loam)
    heightmap=None
    for node in m.node_tree.nodes:
        if node.type!='TEX_IMAGE': continue
        im=node.image
        if im.as_pointer() not in before: im.name='LIFE_Loam_'+node.label
        if node.label.endswith('disp'):
            w,h=im.size
            a=np.empty(len(im.pixels),dtype=np.float32)
            im.pixels.foreach_get(a)
            heightmap=a.reshape(h,w,-1)[:,:,0].copy()
    def uv(x,y): return (.5+x/2,.5+y/2)
    def height(x,y):
        coarse=mn.noise(V((x*9.4,y*9.4,3.27)))
        small=mn.noise(V((x*56,y*56,2.86)))
        high=0.
        if heightmap is not None:
            a,b=uv(x,y)
            high=float(heightmap[int(h*b),int(w*a)])-.5
        return B.SOIL_Z+.010*coarse+.005*small+.028*high+.009*exp(-((hypot(x,y)-.27)/.085)**2)
    compost(m)
    if B.STATE=='A': absorption(m)
    n,k=236,79
    verts=[]; uvs=[]
    rng=random.Random(SEED_LOAM)
    for j in range(k):
        for i in range(n):
            r=R-.00023-j*(R-.16)/(k-1)
            if j: r+=rng.uniform(-.0028,.0028)
            a=TAU*(i+rng.uniform(-.29,.29))/n
            x,y=r*cos(a),r*sin(a)
            verts.append((x,y,height(x,y)))
            uvs.append(uv(x,y))
    faces=loops(n,k)
    faces.append(tuple(range(n*(k-1),n*k)))
    bed=mesh('Loam',verts,faces,m)
    uvmap=bed.data.uv_layers.new(name='LIFE_2m')
    uvmap.data.foreach_set('uv',np.array([uvs[i] for face in faces for i in face],dtype=np.float32).ravel())
    # Close the edge at the masonry. No plane inside the humus passes
    # through the bottoms of its little hollows.
    rim=[(x,y,.022) for x,y,z in verts[:n]]+verts[:n]
    mesh('Bed_skirt',rim,loops(n,2)+[tuple(range(n-1,-1,-1))],mat('Earth_edge','34231C',.89))
    return bed,collision_surface([bed])


def collision_surface(parts):
    """Static survey of the exact triangulated render surfaces."""
    from mathutils.bvhtree import BVHTree
    verts=[]
    triangles=[]
    for ob in parts:
        me=ob.data
        me.calc_loop_triangles()
        start=len(verts)
        verts.extend(v.co.copy() for v in me.vertices)
        triangles.extend((start+a,start+b,start+c) for a,b,c in (f.vertices for f in me.loop_triangles))
    tree=BVHTree.FromPolygons(verts,triangles,all_triangles=True)
    def ground(x,y):
        co=tree.ray_cast((x,y,B.SOIL_Z+.10),-Z,.21)[0]
        return co.z if co else B.SOIL_Z
    ground.tree=tree
    return ground


def litter(height):
    """Accumulate splinters in pockets. Scatter much smaller perlite chips
    and cinders sparingly, leaving a shallow well under the rose."""
    rng=random.Random(SEED_LOAM+2)
    u=rng.uniform
    bark=fleck('Shredded_bark',('281B18','916146'),.87,0.,160,.0016)
    grit=fleck('Gravel',('4B3F31','AA9480'),.74,0.,150,.0023)
    soil=fleck('Clods',('251C16','634531'),.84,0.,320,.0012)
    if B.STATE=='A':
        for m in (bark,grit,soil): absorption(m)
    out=[]
    for kind,count,m,n in [('Slivers',BARK,bark,6),('Stones',STONES,grit,7),('Clods',CLODS,soil,5)]:
        vs=[]; faces=[]
        for i in range(count):
            angle=u(0,TAU)
            radius=sqrt(u(.285**2,(R-.022)**2))
            x,y=radius*cos(angle),radius*sin(angle)
            if m==bark and i<29:
                x,y=rng.choice([(-.335,.432),(.228,.592)])
                x+=u(-.06,.06);y+=u(-.05,.05)
            h=height(x,y)-.001
            q=u(0,TAU)
            rx=u(.008,.021) if m==bark else u(.005,.013) if m==grit else u(.002,.008)
            ry=rx*(u(.2,.53) if m==bark else u(.51,.98))
            rz=ry*u(.55,1.36)
            outline=[(TAU*(k+u(-.22,.22))/n,u(.73,1.22)) for k in range(n)]
            faces.extend(loops(n,3,start=len(vs),caps=True))
            for z,factor in [(-.85,.66),(.19,1),(.88,u(.44,.75))]:
                for a,b in outline:
                    dx,dy=rx*b*factor*cos(a),ry*b*factor*sin(a)
                    vs.append((x+dx*cos(q)-dy*sin(q),y+dx*sin(q)+dy*cos(q),h+rz*z+u(-.26,.26)*rz))
        out.append(mesh(kind,vs,faces,m,smooth=(m==grit)))
    return out


def grit_fines(height):
    # Friable break-up around the organic matter. Perlite is sporadic, not a
    # covering of pale dots. A few shards have come off the edge of the pot.
    rng=random.Random(SEED_LOAM+3)
    rand=rng.uniform
    earth=fleck('Small_crumbs',('22180F','66452B'),.81,0.,375,.00058)
    stone=fleck('Scoria',('4F4C45','A59884'),.77,0.,280,.00049)
    clay=fleck('Pot_shard',('732E1A','D97C4D'),.82,0.,200,.00083)
    peat=fleck('Peat',('472B1F','A0784C'),.83,0.,174,.00041)
    perlite=fleck('Pumice',('807254','F3E5CC'),.77,0.,331,.00062)
    materials=[earth,stone,clay,peat,perlite]
    if B.STATE=='A':
        for m in materials: absorption(m)
    centres=[]
    for _ in range(46):
        a=rand(0,TAU)
        r=rand(.36,.72)
        centres.append((r*cos(a),r*sin(a)))
    # The last forkful was worked in around the shallow watering well.
    wx,wy,_=B.WATER_ZONE
    for _ in range(23):
        a=rand(0,TAU)
        r=rand(.065,.305)
        centres.append((wx+r*cos(a),wy+r*sin(a)))
    vertices=[];faces=[];ids=[]
    for i in range(N_GRIT):
        if i>=1396:
            # A loose crescent of grit survives the sweep of the rose,
            # caught in the hollows among the larger bark slivers.
            a=rand(.12,TAU-.39)
            r=rand(.075,.232)
            x,y=wx+r*cos(a),wy+r*sin(a)
            if hypot(x,y)<.321: x,y=wx+.08+abs(x-wx)*.5,y+.02
        elif i%3:
            cx,cy=rng.choice(centres)
            for _ in range(6):
                x,y=cx+rng.gauss(0,.039),cy+rng.gauss(0,.044)
                if .29<hypot(x,y)<R-.014: break
            else:
                a=rand(0,TAU)
                x,y=.6*cos(a),.6*sin(a)
        else:
            a=rand(0,TAU);r=sqrt(rand(.335**2,(R-.019)**2))
            x,y=r*cos(a),r*sin(a)
        kind=rng.choices([0,1,2,3,4],[.41,.16,.083,.155,.192])[0]
        if i>=1396:
            kind=rng.choices([0,1,2,3,4],[.32,.08,.145,.16,.295])[0]
        h=height(x,y)
        alpha=rand(0,TAU)
        rx=rand(.0012,.0038)*[1.21,1.04,1.59,2.38,.88][kind]
        ry=rx*rand(.54,.94)*[1.,1.,.79,.27,.86][kind]
        rz=ry*rand(.54,1.19)
        k=len(vertices)
        # Irregular split fragments with sloping facets, flat at one end.
        n=5 if kind!=3 else 4
        outline=[]
        for a in range(n):
            t=(a+rand(-.235,.235))*TAU/n
            dx,dy=rx*cos(t),ry*sin(t)
            outline.append((dx*cos(alpha)-dy*sin(alpha),dx*sin(alpha)+dy*cos(alpha)))
        flat=rand(.32,.92)
        lean=rand(-.35,.35)
        angle=rand(0.,TAU)
        for top in (False,True):
            for a,(dx,dy) in enumerate(outline):
                slope=.44*sin(a*TAU/n+angle)
                b=flat*rand(.83,1.13) if top else rand(.88,1.12)
                lift=(.74+slope+rand(-.11,.17)) if top else (-.56+slope*.28)
                x1=x+dx*b+(rx*lean if top else 0)
                y1=y+dy*b
                vertices.append((x1,y1,h+rz*lift))
        part=loops(n,2,start=k,caps=True)
        faces.extend(part)
        ids.extend([kind]*len(part))
    return mesh('Grit',vertices,faces,materials,None,False,ids)


def fibres(height):
    # Thin curved shreds from the fibrous compost, partly buried. Pin to the
    # loam at several places along each one. Expose pale broken ends.
    rng=random.Random(SEED_LOAM+11)
    rand=rng.uniform
    mid=fleck('Spent_fibres',('2D1C13','967148'),.86,.0,219,.00042)
    fresh=fleck('Broken_fibres',('6B3C20','CBA168'),.83,.0,145,.00032)
    if B.STATE=='A':
        absorption(mid)
        absorption(fresh)
    vertices=[];faces=[];ids=[]
    for i in range(FIBRES):
        if i<FIBRES//3:
            a=rand(0,TAU);r=rand(.11,.21)
            x,y=B.WATER_ZONE[0]+r*cos(a),B.WATER_ZONE[1]+r*sin(a)
        else:
            a=rand(0,TAU);r=rand(.327,.70)
            x,y=r*cos(a),r*sin(a)
        a=rand(0,TAU)
        u=V((cos(a),sin(a),0))
        v=Z.cross(u)
        c=V((x,y,0))
        w=rand(.00047,.00113)
        length=rand(.014,.05)
        bend=rand(-.009,.008)
        twist=rand(-.84,.84)
        kind=int(rng.random()>.67)
        k=len(vertices)
        for j in range(7):
            t=j/6
            p=c+u*length*(t-.5)+v*(bend*sin(t*pi)+rand(-.00078,.00078))
            p.z=height(p.x,p.y)+rand(-.00056,.0006)+sin(pi*t)*rand(.0001,.0015)
            r=w*(.08+.92*sin(pi*(.05+t*.92))**.44)
            b=twist*(t-.5)
            for dy,dz in ((-1.,-.02),(.18,-.46),(1.,.16),(-.24,.57)):
                vertices.append(tuple(p+v*r*dy+Z*r*(dz+b*dy)))
        part=loops(4,7,start=k,caps=True)
        faces.extend(part)
        ids.extend([kind]*len(part))
        if rng.random()<.41: ids[-1]=1
    return mesh('Spent_fibre',vertices,faces,[mid,fresh],smooth=False,ids=ids)


# ------------------------------------------------------ Ballistic spray
# Blade of water grows from the actual face of the tilted rose. An emission
# keeps its launch pose and pressure as the child's hands move above it.
# This small lookup samples the shared B.jet at eighth-frame launch times.
class Fan:
    """10 outlets share the tilt, pressure and motion of one watering can.
    Precompute the emitted parcels. The last attached one at a given instant
    is found from *its* launch time plus its own capillary breakup time.
    """
    def __init__(self):
        rng=random.Random(SEED_FAN)
        # The lowest holes start first and continue a little longer.
        self.start=[34.46+.26*(j%2)+.53*rng.random() for j in range(JETS)]
        self.end=[rng.uniform(65.1,68.3)-.82*(j%2) for j in range(JETS)]
        self.end[4]=68.52
        self.start[2]=34.49
        self.origin=[]
        self.velocity=[]
        self.length=[]
        self.width=[]
        self.limit=[]
        self.clock=np.arange(32.,75.01,.125)
        self.crests=[]
        # Compressed view across the fan. Minute yaw and pitch differences
        # stop all ten rows stacking on the silhouette of the nearest one.
        yaw=[-.026,.081,-.033,-.029,.024,.029,.025,-.037,-.016,-.058]
        pitch=[-.041,.038,-.012,.010,.042,-.028,-.037,.024,-.021,-.02]
        inertia=[(B.rose(g+.125)-B.rose(g-.125))*(4*B.FPS) for g in self.clock]
        for j in range(JETS):
            origins=[]; speeds=[]; lengths=[]; widths=[]
            k=(j-4.5)/4.5
            u,w,r_mm=OUTLETS[j]
            delta=V((u*.001-.017*k,0,w*.001-(.007 if j%2 else -.007)))
            for i,g in enumerate(self.clock):
                p=B.jet(j,g,0.)
                v=B.jet(j,g,1.)-p+4.905*Z
                m=B.can(g)@B.rot('X',35)
                p+=B.axis(m,delta)
                spill=B.ease(g,34.4,38.8)
                fade=B.ease(g,58.5,self.end[j])
                v*=.685+.315*spill-.095*fade
                jitter=V(tuple(mn.noise((g*.29,j*3.37,6.6+k*4.72)) for k in range(3)))
                pressure=mn.noise((g*.59,4.13,7.02))
                scatter=V((-.033*k+.048*jitter.x,yaw[j]-.069*k+.061*jitter.y,
                           pitch[j]-.062*k+.063*jitter.z))
                v*=1.+.026*pressure
                v+=B.axis(m,scatter)+inertia[i]*.9
                origins.append(tuple(p))
                speeds.append(tuple(v))
                # Rayleigh instability, fastest in the small, weak jets.
                length=4.16*(r_mm/1.62)**1.05+.38*jitter.z+.26*pressure
                length+=.196*sin(g*1.51+2*j)
                length*=.54+.46*spill
                lengths.append(max(.585,length*(1.-.818*fade)))
                r=.001*r_mm*(.984+.039*jitter.y+.027*pressure)
                r*=.58+.42*spill-.395*fade
                widths.append(r)
            self.origin.append(origins)
            self.velocity.append(speeds)
            self.length.append(lengths)
            self.width.append(widths)
            self.limit.append(np.maximum.accumulate(self.clock+lengths))
            # A list of emission times. Each swell travels down with the
            # flow and ends in a drop at that same place on the parabola.
            times=[self.start[j]+rng.uniform(.016,.092)]
            while times[-1]<self.end[j]:
                fade=B.ease(times[-1],57.,self.end[j])
                spacing=rng.triangular(.17,.52,.316)*(r_mm/1.6)**.59
                times.append(times[-1]+spacing*(1.+1.03*fade)*(35./BEADS))
            self.crests.append(np.array(times))
        self.origin=np.array(self.origin)
        self.velocity=np.array(self.velocity)
        self.length=np.array(self.length)
        self.width=np.array(self.width)

    def breakup(self,j,g):
        return np.interp(g,self.clock,self.length[j])

    def jet_radius(self,j,g):
        return np.interp(g,self.clock,self.width[j])

    def oldest(self,j,g):
        birth=np.interp(g,self.limit[j],self.clock)
        return g-max(self.start[j],birth)

    def launch(self,j,g):
        off=(np.clip(g,32.,75.)-32.)*8
        a=np.int32(off)
        b=np.minimum(a+1,len(self.origin[j])-1)
        part=(off-a)[...,None]
        return tuple(t[j,a]*(1-part)+t[j,b]*part for t in (self.origin,self.velocity))

    def points(self,j,g,age):
        p,v=self.launch(j,g-age)
        t=age[...,None]/B.FPS
        return p+v*t+np.array((0.,0.,-4.905))*t*t

    def packet_path(self,j,g):
        p,v=self.launch(j,np.array(g))
        return V(p),V(v)

    def contact(self,j,g,height):
        p,v=self.packet_path(j,g)
        return contact(p,v,g,height)


def contact(p,v,g,height):
    """Test short chords of a parabola against clods and loam. Start on
    descent so a splash can get clear of its source. Sub-millimetre sag
    even in the longest paths from the tops of the secondary splashes."""
    def crossing(z):
        return (v.z+sqrt(max(0.,v.z*v.z+19.62*(p.z-z))))/9.81
    if hasattr(height,'tree'):
        t0=max(0.,v.z/9.81,crossing(B.SOIL_Z+.042))
        t1=crossing(B.SOIL_Z-.049)
        step=(t1-t0)/18
        a=p+t0*v-Z*(4.905*t0*t0)
        for i in range(18):
            t=t0+step*(i+1)
            b=p+t*v-Z*(4.905*t*t)
            d=b-a
            if d.length>.000001:
                q,_,_,dist=height.tree.ray_cast(a,d.normalized(),d.length)
                if q is not None:
                    return g+B.FPS*(t0+step*(i+dist/d.length)),q
            a=b
    # For the flat survey and droplets beyond the brim.
    z=B.SOIL_Z
    for _ in range(4):
        t=max(0.,crossing(z))
        pt=p+v*t-Z*(4.905*t*t)
        z=height(pt.x,pt.y)
    return g+t*B.FPS,pt


def sleeves(fan,water):
    sections,res=109,9
    # More rings where necks narrow. Last three rings cap the end softly.
    frac=np.r_[np.linspace(0.,.985,sections-3),.992,.997,1.]
    phase=TAU*np.arange(res)[None,:,None]/res
    faces=[]
    for j in range(JETS):
        faces+=loops(res,sections,start=j*res*sections,caps=True)

    def pose(g):
        result=[]
        for j in range(JETS):
            a=max(0.,g-fan.end[j])
            b=fan.oldest(j,g)
            if a>=b:
                p=fan.points(j,g,np.array([a]))[0]
                result.append(np.tile(p,(sections*res,1)))
                continue
            age=a+(b-a)*frac
            launch=g-age
            xyz=fan.points(j,g,age)
            tangent=np.gradient(xyz,age,axis=0)
            velocity=np.linalg.norm(tangent,axis=1,keepdims=True)
            tangent/=np.maximum(1.e-10,velocity)
            u=np.cross(tangent,[1.,0.,0.])
            u/=np.maximum(1.e-8,np.linalg.norm(u,axis=1,keepdims=True))
            v=np.cross(tangent,u)
            # Free jet thins under gravity, then bulges between growing
            # necks. Two transverse waves disturb the specular line.
            thin=1./np.sqrt(np.maximum(1.,velocity[:,0]*B.FPS))
            mature=np.clip(age/fan.breakup(j,launch),0.,1.)
            crests=fan.crests[j]
            wake=TAU*np.interp(launch,crests,np.arange(len(crests)))
            ripple=TAU*(launch*4.74+.42*np.sin(launch*2.6+j)+j*.35)
            # A wound surface travelling with the water. Cross-sections
            # compress in one axis and recover between successive necks.
            sway=.5+.5*np.sin(wake*.29+j*2.67)
            bulge=.275*mature**.2+.618*mature**1.45
            pulse=1.+bulge*np.cos(wake)+.166*np.sin(ripple)*mature**.28
            pulse+=.067*np.sin(.44*wake+.61*j)
            radius=fan.jet_radius(j,launch)*thin*pulse
            radius[-5:]*=[.92,1.08,1.17,.85,.27]
            # Wet shoulder inside the screen, rounded pinch at the tail.
            radius[:3]*=[1.17,.89,.94] if a==0 else [.14,.76,.96]
            radius*=min(1.,(b-a)*6.)
            radius=np.clip(radius,.000005,.00276)
            shake=(.00076*mature**.7+.00126*mature**1.85)[:,None]
            centre=xyz+shake*(np.sin(.41*wake+j)[:,None]*u+
                              np.cos(.47*wake-j)[:,None]*v)
            centre+=.00061*mature[:,None]**.66*(np.sin(ripple*.66)[:,None]*u+
                                              np.cos(.71*ripple+.22*j)[:,None]*v)
            # Non-circular bores set up a slower twisting mode in
            # the falling columns. Stretch one axis of the section
            # and compress the other so the flux does not change.
            wobble=np.cos(.162*wake+.86*j+.53*np.cos(launch*2.61))
            wide=(.193+.172*sin(j*4.+2.))*wobble+.116+.075*sin(3.51*j+.36)
            dilation=np.exp(wide*np.sin(mature*pi)**.46)[:,None,None]
            ring=np.cos(phase)*u[:,None,:]*dilation+np.sin(phase)*v[:,None,:]/dilation
            squeeze=.282*mature**.21*(.47+.66*sway)
            r=radius[:,None,None]*(1.+squeeze[:,None,None]*
                np.cos(phase*2-wake[:,None,None]*.79)+.068*np.cos(3*phase+ripple[:,None,None]))
            result.append((centre[:,None,:]+ring*r).reshape(-1,3))
        return np.concatenate(result,axis=0)

    ob=mesh('Jets_10',pose(49).tolist(),faces,water)
    shapes(ob,((g,pose(g)) for g in np.arange(34.,71.01,1./JET_STEPS)),'Pulses')
    ob.cycles.motion_steps=3


def droplets(particles,material,label,g0,g1,res=7,rows=5):
    """Bake short independent flights in shared slots. An empty slot stays
    collapsed for several samples so no streak bridges two separate flights.
    Tuple: (emitted, born, dead, start position, velocity, radius, aspect)."""
    slots=[]
    for p in sorted(particles,key=lambda v:v[1]):
        slot=next((a for a in slots if a[-1][2]+1.12<p[1]),None)
        if slot is None:
            slot=[]
            slots.append(slot)
        slot.append(p)
    faces=[]
    for j in range(len(slots)): faces+=loops(res,rows,start=j*res*rows,caps=True)
    ring=TAU*np.arange(res)[None,:,None]/res
    phi=np.linspace(-1.47,1.47,rows)[:,None,None]
    u=(np.cos(ring)*np.cos(phi))[None,:,:,:]
    v=(np.sin(ring)*np.cos(phi))[None,:,:,:]
    w=np.sin(phi)[None,:,:,:]
    steps=BEAD_STEPS if label in ('Beads','Pinches') else 4
    samples=np.arange(g0,g1+.01,1./steps)
    pos=np.zeros((len(samples),len(slots),3))
    vel=np.zeros_like(pos)
    size=np.zeros_like(pos[:,:,0])
    stretch=np.ones_like(size)
    breadth=np.ones_like(size)
    neck=np.zeros_like(size)
    roll=np.zeros_like(size)
    lean=np.zeros_like(size)
    for j,slot in enumerate(slots):
        previous=0
        for launch,birth,death,p,d,r,asp in slot:
            i=max(0,int(math.floor((birth-g0)*steps)))
            k=min(len(samples),int(math.ceil((death-g0)*steps))+1)
            times=samples[i:k]
            t=(times-launch)[:,None]/B.FPS
            pos[i:k,j]=tuple(p)+t*tuple(d)-np.array((0,0,4.905))*t*t
            vel[i:k,j]=tuple(d)-np.array((0,0,9.81))*t
            dt=times-birth
            size[i:k,j]=r*np.minimum(np.clip(dt*4.9,0.,1.),np.clip((death-times)*8.,0.,1.))
            # A narrow trailing neck rounds off after separation. The
            # long and short axes oscillate in opposition at the capillary
            # frequency of the emitted volume (l=2 mode, SI units).
            free=np.maximum(0.,dt-.163)
            omega=min(10.,sqrt(8*.072/(1000.*asp*r**3))/B.FPS)
            response=np.cos(omega*free)*np.exp(-.84*free)
            ratio=np.log(asp)
            # Two modes survive detachment. Preserve volume while
            # the long remnants contract and the short ones flatten.
            phase=32.43*launch+17.89*asp
            bias=.335+.202*cos(phase)
            wave=(.23*ratio+.19)*response
            scale=np.exp(-bias*ratio*(1.-np.exp(-2.7*free))+wave-.086)
            neck[i:k,j]=(.39+.083*cos(phase))*np.exp(-2.68*free)
            roll[i:k,j]=.166*np.sin(phase+free*omega*.47)*np.exp(-.6*free)
            lean[i:k,j]=.136*np.cos(phase-free*omega)*np.exp(-.44*free)
            stretch[i:k,j]=asp*scale
            breadth[i:k,j]=1./np.sqrt(scale)
            pos[previous:i,j]=pos[i,j]
            pos[k:,j]=pos[k-1,j]
            previous=k
    def pts(i):
        forward=vel[i]/np.maximum(np.linalg.norm(vel[i],axis=1,keepdims=True),1e-9)
        a=np.cross(forward,[1.,0.,0.])
        a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9)
        b=np.cross(forward,a)
        tilt=roll[i,:,None]
        # The axis precesses as each bead rounds off.
        axis=forward*np.cos(tilt)+a*np.sin(tilt)
        right=a*np.cos(tilt)-forward*np.sin(tilt)
        side=np.exp(lean[i,:,None,None,None])
        across=u*right[:,None,None,:]*side+v*b[:,None,None,:]/side
        width=breadth[i,:,None,None,None]*(1.+w*neck[i,:,None,None,None])
        shell=across*width+w*(axis*stretch[i,:,None])[:,None,None,:]
        return (pos[i,:,None,None,:]+shell*size[i,:,None,None,None]).reshape(-1,3)
    ob=mesh(label,pts(len(samples)//2).tolist(),faces,material)
    shapes(ob,((g,pts(i)) for i,g in enumerate(samples)),label+'_flights')
    ob.cycles.motion_steps=3


def streams(fan,water,height):
    sleeves(fan,fresh_water(ripples=True))
    rng=random.Random(SEED_FAN+91)
    particles=[]; satellites=[]
    for j in range(JETS):
        chain=fan.crests[j]
        for i,g in enumerate(map(float,chain[:-1])):
            p,v=fan.packet_path(j,g)
            fade=B.ease(g,57.,fan.end[j])
            birth=g+float(fan.breakup(j,g))
            dt=float(chain[i+1])-g
            hit,pt=contact(p,v,g,height)
            # Account for the whole inter-crest volume, including the
            # filament that sometimes separates into one smaller droplet.
            volume=float(fan.jet_radius(j,g))**2*v.length*.75*dt/B.FPS
            if rng.random()<.42 and g+.48*dt<fan.end[j]:
                delay=g+.48*dt
                origin,d=fan.packet_path(j,delay)
                t=fan.breakup(j,delay)*rng.uniform(.82,1.)/B.FPS
                r=volume**(1./3.)*rng.uniform(.23,.56)
                volume-=r**3
                pos=origin+d*t-Z*(4.905*t*t)
                vel=d-Z*(9.81*t)+V((rng.uniform(-.165,.165),rng.uniform(-.155,.155),
                                        rng.uniform(-.16,.13)))
                split=delay+t*B.FPS
                impact,_=contact(pos,vel,split,height)
                if impact>split+.14:
                    satellites.append((split,split-.057,impact+.025,pos,vel,r,rng.uniform(.89,1.56)))
            aspect=rng.triangular(.95,3.55,1.28)*(1-.12*fade)
            r=(volume/aspect)**(1./3.)
            if hit>birth-.075:
                particles.append((g,birth-.176,hit+.042,p,v,r,aspect))
    droplets(particles,water,'Beads',34.,81.,BEAD_SIDES,BEAD_RINGS)
    # Lime and dents on three punched edges interrupt the stream.
    # Less than one percent of the outflow leaves as a fine side spray.
    rng=random.Random(SEED_FAN+363)
    rand=rng.uniform
    for j,mean,angle in [(1,.88,-.71),(6,.61,2.05),(9,1.19,1.83)]:
        g=fan.start[j]+rand(.11,.74)
        while g<fan.end[j]-.53:
            count=rng.choices((1,2,3),(.61,.29,.10))[0]
            direction=angle+rand(-.75,.75)
            for i in range(count):
                tick=g+i*rand(.037,.107)
                p,v=fan.packet_path(j,tick)
                t=direction+rand(-.41,.41)
                m=B.can(tick)@B.rot('X',35.)
                d=B.axis(m,V((cos(t),0,sin(t))))
                r=float(fan.jet_radius(j,tick))*rand(.38,.91)/(1.+i*.36)
                p+=d*r
                v=v*rand(.74,1.04)+d*rand(.061,.22)
                hit,q=contact(p,v,tick,height)
                satellites.append((tick,tick,hit+.025,p,v,r,rand(1.1,2.11)))
            g+=mean*rand(.53,1.82)
    droplets(satellites,water,'Pinches',34.,81.,6,5)
    return particles


# Offset from centre of the rose, release frame, radius, time accumulating.
# The longer-lived drops sit lower and grow in the half-second after the turn.
DRIPS=(
    # A little leakage catches in the folded rim even during the pour.
    # It falls directly under the spout, well short of the main throw.
    (-.0031,40.73,.00218,5.65),
    ( .0027,49.32,.00282,7.79),
    ( .0001,60.87,.00233,9.68),
    (-.0138,67.50,.00179,1.50),
    ( .0161,68.35,.00185,2.15),
    ( .0042,69.20,.00214,2.68),
    (-.0067,70.80,.00221,3.67),
    ( .0091,72.45,.00248,3.88),
)


def rim_point(g,x):
    """Bead in the rolled-over seam on the underside of the brass rose."""
    radius=.02514
    m=B.can(g)@B.tr(B.ROSE)@B.rot('X',35)
    return B.pt(m,(x,.01791,-sqrt(radius**2-x*x)))


def last_drops(water,height):
    # Keep one closed surface for each drop from the instant it forms at the
    # brass edge to impact. The shoulder yields last, contracting into a
    # nearly spherical drop on release. Tangential velocity carries over.
    n,m=12,14
    faces=loops(n,m+1,caps=True)
    profile=[(max(.01,sin(pi*i/m)),-cos(pi*i/m)) for i in range(m+1)]
    rim=[(cos(TAU*u/n),sin(TAU*u/n)) for u in range(n)]
    packets=[]
    for j,(x,release,r,grow) in enumerate(DRIPS):
        center=rim_point(release,x)-Z*(1.58*r)
        velocity=(rim_point(release+.05,x)-rim_point(release-.05,x))*(B.FPS*10)
        velocity+=B.axis(B.can(release),Y)*(.24 if release<62 else .155)-Z*.083
        impact,point=contact(center,velocity,release,height)
        packets.append((release,release,impact,center,velocity,r,1.24))
        def pose(g):
            dt=g-release
            t=max(0,dt)/B.FPS
            advance=B.ease(dt,-grow,-.28)
            neck=B.ease(dt,-1.24,0)*(1-B.ease(dt,.02,.46))
            size=r*sqrt(advance)*B.ease(g,impact+.11,impact-.13)
            if dt<0:
                anchor=rim_point(g,x)
                p=anchor-Z*size*(.68+.90*neck)
            else:
                p=center+velocity*t-Z*(4.905*t*t)
            a=1.+.22*advance+.36*neck
            if dt>0: a+=.19*sin(5.*dt)*exp(-.61*dt)
            points=[]
            for scale,h in profile:
                w=size*scale*(1.-neck*.63*max(h,0)**1.4)/sqrt(a)
                z=p.z+size*h*a
                points.extend((p.x+w*u,p.y+w*v,z) for u,v in rim)
            return points
        drop=mesh('Can_last_drop_%02d'%j,pose(release),faces,water)
        gs=np.arange(math.floor((release-grow)*8),math.ceil((impact+.18)*8)+1)/8
        shapes(drop,((g,pose(g)) for g in gs),'Lip_%02d'%j)
        drop.cycles.motion_steps=3
    return packets


# A crown is a little flaring membrane. The bead at its top separates into
# smaller ballistic droplets. Each event is taken from an actual impact.
def splash(packets,water,height):
    rng=random.Random(SEED_FAN+13)
    rand=rng.uniform
    impacts=[]
    for launch,birth,death,p,v,r,aspect in packets:
        hit,pt=contact(p,v,launch,height)
        incoming=v-Z*((hit-launch)*9.81/B.FPS)
        if r>=.00112:
            impacts.append((hit,pt,incoming,r,aspect))
    impacts.sort(key=lambda event:event[0])
    # Five zones of activity along the fan, staggered in time.
    bursts=[[] for i in range(CROWNS)]
    # A jet hitting bark sheds a few drops. In a low place the same
    # water can throw up a taller sheet after the soil saturates.
    ready=[39.75+rng.uniform(0.,1.39) for _ in bursts]
    droplets_out=[]
    for hit,p,v,r,asp in impacts:
        # Index by position across the spread. Impacts from one lane can
        # migrate as the can tips. The fast side raises the tallest fingers.
        across=(p-V(B.WATER_ZONE)).dot(V((.866,-.5,0)))
        i=min(CROWNS-1,max(0,int((across+.147)/.27*CROWNS)))
        direction=atan2(v.y,v.x)
        if hit>ready[i] and r>.00153 and hit<71:
            valley=B.ease(p.z,B.SOIL_Z+.006,B.SOIL_Z-.005)
            wet=B.ease(hit,39.6,45.)
            peak=min(1.24,max(.64,r*432))*(.63+.46*valley)*(.68+.32*wet)
            peak*=rand(.82,1.12)
            ready[i]=hit+rand(3.21,5.36)
            count=rng.randrange(3,7)
            offsets=sorted(rand(0,TAU) for _ in range(count))
            fingers=[(a,rand(.098,.247),rand(.56,1.33)) for a in offsets]
            bursts[i].append((hit,p,direction,peak,fingers,rand(.7,1.21)))
            tips=spray_profile(np.array(offsets),bursts[i][-1],height)
            for j,(az,width,height_frac) in enumerate(fingers):
                if rng.random()>.75: continue
                ray=V((cos(az),sin(az),0))
                release=hit+rand(.60,1.00)
                origin=V(rim_surface(tips,(release-hit)/tips[-1],.913,1.01)[j])
                speed=rand(.14,.51)
                d=ray*speed+Z*rand(.35,.98)*height_frac+V((v.x*.126,v.y*.126,0.))
                end,_=contact(origin,d,release,height)
                droplets_out.append((release,release,end,origin,d,rand(.00064,.00144),rand(1.07,1.65)))
        elif rng.random()<.205:
            # Some small impacts just throw secondary spray.
            a=rand(-pi,pi)
            vel=V((cos(a)*rand(.18,.78),sin(a)*rand(.18,.78),rand(.43,1.32)))
            end,_=contact(p,vel,hit,height)
            droplets_out.append((hit,hit,end,p,vel,rand(.00056,.00142),rand(.96,1.63)))
    droplets(droplets_out,water,'Scatter',38.,86.,7,5)
    splash_water=fresh_water()
    splash_water.name='LIFE_Suspended_silt'
    s=Shader(splash_water)
    s.plug('Base Color','FFF6F0')
    s.plug('Transmission Weight',.982)
    s.plug('Roughness',.064)
    for i,events in enumerate(bursts):
        if events: crown_shape(i,events,splash_water,height)
    return droplets_out


def spray_profile(angles,burst,height):
    birth,center,direction,peak,fingers,asym=burst
    finger=np.zeros_like(angles)
    for az,spread,size in fingers:
        dist=(angles-az+pi)%TAU-pi
        finger=np.maximum(finger,size*np.exp(-((dist/spread)**2)))
    lip=.41+.107*np.cos(angles-direction)+.128*np.sin(angles*3+birth)+finger*.652
    # Soil breaks the thin, low part of the splash into disconnected
    # tongues. Direction follows the impact momentum.
    gaps=np.maximum(0.,1.-1.6*finger)
    broken=.53+.61*np.cos(3*angles+birth*1.47)+.31*np.sin(8*angles-birth)
    lip=np.maximum(.016,lip-gaps*np.maximum(0.,broken)*.417)
    variation=1+.115*np.sin(5*angles+birth)+.064*finger+.078*np.cos(7*angles+birth)
    delay=.47*np.cos(angles*2+birth*5)+.14*np.sin(7*angles+birth)
    curl=np.cos(angles*4+birth*8.353)+.41*np.sin(9*angles-birth*2.562)
    dx=variation*np.cos(angles)
    dy=variation*np.sin(angles)
    tx,ty=center.x+.012*dx,center.y+.012*dy
    ground=np.asarray([height(float(x),float(y)) for x,y in zip(tx,ty)])
    base=np.minimum(ground,center.z+.0019)
    # The ground plane, local slope and the thrown sheet disagree.
    # A high grain splits the lip and a depression carries it out.
    lip*=np.clip(1.-(ground-center.z)*73,.27,1.19)
    # A patch of damp, high compost absorbs the foot of the sheet.
    # In pooled hollows a larger fraction of the impulse goes up.
    flood=B.ease(center.z,B.SOIL_Z+.0011,B.SOIL_Z-.0041)
    peak*=.61+.55*flood
    # Sample the same ground plane for the rebounding drops and the
    # curving rim. The downstream side of a sloping bed opens further.
    sx=height(center.x-.008,center.y)-height(center.x+.008,center.y)
    sy=height(center.x,center.y-.008)-height(center.x,center.y+.008)
    downhill=(np.clip(sx*66,-.77,.77),np.clip(sy*66,-.77,.77))
    duration=CROWN_LIFE*(.704+.296*flood)
    return birth,center,direction,peak,lip,dx,dy,base,asym,delay,curl,downhill,duration


def rim_surface(profile,t,dr,h):
    # The rim grows outwards while the bell rises and falls. Fingertips drift
    # outwards and the impact leans the entire membrane downstream.
    onset,p,az,size,lip,dx,dy,ground,asym,delay,curl,downhill,duration=profile
    t=t+delay*t*(1-t)
    life=(4*t*(1-t))**.87
    mag=size*(.40+.60*life)
    # Throw the lip outward, sheared in the direction of the
    # incident stream. Each sector begins and ends in the earth.
    radius=.0012+.0078*t+(.004+.0107*t)*mag*dr+.0044*life*(lip-.32)*h
    size*=.86+.14*cos(onset*5.83)
    shear=.0021*t+.0026*h*life*lip
    tip=h*h*life*curl*.0034
    # A grain deflects the skirt to the low side of the local hollow.
    sx,sy=downhill
    throw=h*life*.018
    x=p.x+cos(az)*shear+dx*radius*asym+dy*tip+sx*throw
    y=p.y+sin(az)*shear+dy*radius-dx*tip+sy*throw
    rise=.0176*lip*life*size*(1.+.13*curl+.32*(dx*sx+dy*sy))
    z=ground-.0014+life*.001+h*rise
    return np.stack([x,y,z],axis=1)


def crown_shape(index,events,water,height):
    n=75
    angles=np.linspace(0.,TAU,n,endpoint=False)
    # Turn the membrane over itself. Thicker, rounder leading edge.
    basis=[(.05,-.48),(.19,.04),(.31,.44),(.5,.69),(.76,.844),
           (.982,.912),(1.023,.981),(.95,1.032),(.851,1.02),
           (.759,.949),(.676,.875),(.439,.689),(.237,.419),(-.173,-.44)]
    faces=loops(n,len(basis))
    eprofile=[spray_profile(angles,burst,height) for burst in events]
    def positions(g):
        k=max([i for i,e in enumerate(eprofile) if e[0]<=g],default=0)
        t=(g-events[k][0])/eprofile[k][-1]
        if t<=0 or t>=1:
            p=events[k][1]
            return np.tile((p.x,p.y,p.z-.011),(n*len(basis),1))
        return np.concatenate([rim_surface(eprofile[k],t,dr,h) for dr,h in basis],axis=0)
    ob=mesh('Splash_crown_%02d'%index,positions(events[0][0]+.85).tolist(),faces,water)
    samples=[]
    for profile in eprofile:
        birth=profile[0]
        for phase in (0.,.078,.20,.32,.46,.615,.78,.895,1.001):
            g=birth+phase*profile[-1]
            samples.append((g,positions(g)))
    shapes(ob,samples,'Burst_%02d'%index)
    ob.cycles.motion_steps=3


def wet_hollows(packets,height):
    """Free surface in small depressions, below the crowns. Impact
    coordinates and elapsed time give each low patch its own fill and
    recession. Crowns and grains obscure much of the surface."""
    n,m=53,28
    u,v=np.meshgrid(np.linspace(-.145,.146,n),np.linspace(-.086,.077,m))
    u,v=u.ravel(),v.ravel()
    x=B.WATER_ZONE[0]+u*.8660254+v*.5
    y=B.WATER_ZONE[1]-u*.5+v*.8660254
    z=np.array([height(a,b) for a,b in zip(x,y)])
    edge=np.clip(np.maximum(abs(u/.137),abs(v/.074)),0.,1.)
    # No water above the edge of a well. A local high point protects
    # the drier ground on the far side.
    bank=np.maximum(0.,edge-.80)**2*.43
    level=np.minimum(z+.00112,B.SOIL_Z-.0046-.0014*np.cos(64*u+27*v))
    ceiling=np.minimum(level-bank,z+.00083+np.cos(v*147+2.43)*.00048)
    hits=[]
    for g,_,end,p,d,r,asp in packets:
        if r<.0013 or g>62: continue
        time=end-.042
        dt=(time-g)/B.FPS
        q=p+d*dt-Z*(4.905*dt*dt)
        hits.append((time,q.x,q.y,r))
    hits=np.array(sorted(hits))
    distances=np.hypot(x[:,None]-hits[:,1],y[:,None]-hits[:,2])
    here=hits[:,0]+(distances/.014)**2
    arrival=here.min(axis=1)
    influence=np.exp(-((distances/.021)**2))
    def pose(g):
        saturation=np.clip((g-arrival-1.4)/3.7,0.,1.)
        saturation=saturation*saturation*(3.-2.*saturation)
        waves=0.
        # Short-lived capillary waves meet at grains and cancel out.
        first,last=np.searchsorted(hits[:,0],[g-2.64,g])
        if first!=last:
            age=g-hits[first:last,0]
            radius=distances[:,first:last]
            phase=(radius-age*.0091)*526.
            lift=np.exp(-((phase/3.8)**2)-age*.87)
            waves=np.sum(-np.cos(phase)*lift*hits[first:last,3],axis=1)*.296
            waves=.00086*np.tanh(waves/.00086)
        sink=np.clip((g-60.)/19.,0.,1.)**1.3
        # Isolated early splashes are drunk by the ground. Only
        # repeated impacts within two centimetres can sustain a film.
        k=np.searchsorted(hits[:,0],g)
        dose=np.sum(influence[:,:k]*np.minimum(1.,(g-hits[:k,0])*1.5),axis=1)
        drain=.0041*np.exp(-dose*.267)
        h=ceiling+waves-(1.-saturation)*.014-.005*sink-drain
        return np.stack((x,y,h),axis=1)
    faces=loops(n,m,False)
    # The water is backed by the absorbing earth just under the skin.
    water=fresh_water()
    water.name='LIFE_Seeping_water'
    s=Shader(water)
    s.plug('Base Color','967658')
    s.plug('Transmission Weight',.882)
    shimmer=s.node('TexNoise')
    shimmer.noise_dimensions='4D'
    s.set(shimmer.inputs['Vector'],s.node('NewGeometry').outputs['Position'])
    s.set(shimmer.inputs['Scale'],302.)
    s.set(shimmer.inputs['Detail'],2.3)
    s.set(shimmer.inputs['W'],s.animated('Agitation',[(36,.43),(59,6.99),(79,8.53)]))
    s.plug('Roughness',s.remap(shimmer.outputs[0],.31,.69,.165,.365))
    s.bump(shimmer.outputs[0],.00165,.78)
    film=mesh('Hollows',pose(50).tolist(),faces,water)
    shapes(film,((g,pose(g)) for g in np.arange(39.,80.,.25)),'Wet_hollows')
    film.cycles.motion_steps=2


# ----------------------------------------------------------- Loose blossom
def pear_white(col):
    # The just-torn base grades to pale straw. Fine ridges radiate in the
    # direction of the petals' veins. Keep the outer edge bright in backlight.
    m=thin('Pyrus_cream',col,.39)
    s=Shader(m)
    attr=s.node('Attribute')
    attr.attribute_name='LIFE_corolla'
    tint=s.ramp(attr.outputs['Fac'],[(0,'C9BA69'),(.085,'E7DFAC'),(.28,col),(1,'FAF8F1')])
    s.plug('Base Color',tint)
    tr=next(n for n in m.node_tree.nodes if n.type=='BSDF_TRANSLUCENT')
    s.set(tr.inputs[0],tint)
    veins=s.node('Attribute')
    veins.attribute_name='LIFE_radii'
    fine=s.noise(s.vec('MULTIPLY',veins.outputs['Vector'],(8,1.75,.24)),3.4,2)
    s.bump(fine,.000029,.47)
    return m


def petal_geometry(rng,curl,m,n):
    wide=rng.uniform(.0051,.0067)
    length=rng.uniform(.012,.0155)
    camber=rng.uniform(.00055,.00127)
    skew=rng.uniform(-.0012,.0012)
    twist=rng.uniform(-.0016,.0016)
    notch=rng.uniform(.00007,.00084)
    pts=[];tone=[];uv=[]
    for j in range(m+1):
        v=.5-.5*cos(pi*j/m)
        width=.04+max(0,sin(pi*v))**.53*(.51+.79*v)
        for i in range(n+1):
            u=2*i/n-1
            x=wide*u*width*(1+.023*sin(22*v+u))+skew*(v*v-.25)
            y=length*(v-.5)-notch*exp(-u*u*9)*v**8+.00014*sin(8*u+4*v)*v
            z=camber*(.86*u*u*width+.53*(v*2.-1.)**2)+twist*u*(v-.45)
            z+=.00014*sin(9*u+7*v)+curl*.0029*(v**5+.22*u*u)
            pts.append((x,y,z))
            tone.append(v+.17*width*abs(u))
            uv.append((u*.5,v,z*500))
    zmin=min(x[2] for x in pts)
    return [V((x,y,z-zmin)) for x,y,z in pts],tone,uv


def petal_skin(ob,tone,uv):
    # Veins follow the petal as it curls. Static petals share this attribute.
    v=ob.data.attributes.new('LIFE_radii','FLOAT_VECTOR','POINT')
    v.data.foreach_set('vector',np.asarray(uv,dtype='f').ravel())
    a=ob.data.attributes.new('LIFE_corolla','FLOAT','POINT')
    a.data.foreach_set('value',np.array(tone,dtype='f'))
    return solid(ob,.000128)


def petal_shape(name,material,rng,curl,m=10,n=6):
    pts,tone,uv=petal_geometry(rng,curl,m,n)
    return petal_skin(mesh(name,pts,loops(n+1,m+1,False),material),tone,uv)


def settled(points,height,x,y,yaw):
    # On the clods, align to the local slope and then support on the highest
    # point under the petal, keeping the uneven curl along the edges.
    if hypot(x,y)>R:
        z=B.FLOOR if hypot(x,y)>B.RING_R else B.RING_H
        return V((x,y,z+.00026)),V((0,0,yaw))
    def slope(a):
        dx,dy=.005*cos(a),.005*sin(a)
        return max(-.41,min(.41,(height(x+dx,y+dy)-height(x-dx,y-dy))/.01))
    r=V((slope(yaw+.5*pi),-slope(yaw),yaw))
    rotation=Euler(r).to_matrix()
    z=max(height(x+p.x,y+p.y)-p.z for p in (rotation@v for v in points))
    return V((x,y,z+.00017)),r


def fallen_petals(mats,height):
    rng=random.Random(SEED_PETALS)
    u=rng.uniform
    groups=[(-.82,.98),(-1.67,1.74),(-.21,1.16),(-1.84,-.68),
            (1.23,.21),(.62,2.45),(-2.17,2.92),(-1.24,-1.58)]
    vs=[];fs=[];colors=[];veins=[];ids=[]
    # Catch a petal at the lip of a recessed mortar joint instead
    # of suspending its centre in mid-air over the groove.
    def lip(c,origin):
        d=(c-origin+B.TILE*.5)%B.TILE-B.TILE*.5
        if abs(d)<B.GROUT*.5+.003:
            return c-d+math.copysign(B.GROUT*.5+.006,d)
        return c
    for i in range(FALLEN):
        mat_index=rng.randrange(len(mats))
        curled=i in CURL_POSITIONS[:CURLS]
        m,n=(12,7) if curled else (8,4)
        curl=(1.64 if i==15 else .86 if i==13 else 1.13) if curled else 0.
        pts,tone,uv=petal_geometry(rng,curl,m,n)
        if i<13:
            a=u(0,TAU)
            r=u(.38,.72)
            x,y=r*cos(a),r*sin(a)
        elif i<18:
            a=u(.31,2.83)
            r=u(R+.03,B.RING_R-.03)
            if i==15: a+=.032  # back from the mortar at the quarter circle
            x,y=r*cos(a),r*sin(a)
        else:
            for _ in range(50):
                cx,cy=rng.choice(groups)
                sigma=u(.036,.46)
                x,y=cx+rng.gauss(0,sigma),cy+rng.gauss(0,sigma)
                if hypot(x,y)>.96 and hypot(x-.70,y-1.25)>.32: break
            x=lip(x,B.TILE_ORIGIN[0])
            y=lip(y,B.TILE_ORIGIN[1])
        yaw=u(0,TAU)
        if i==15: yaw=-1.53
        p,r=settled(pts,height,x,y,yaw)
        rot=Euler(r).to_matrix()
        faces=loops(n+1,m+1,False,start=len(vs))
        vs.extend(tuple(p+rot@v) for v in pts)
        fs.extend(faces)
        ids.extend([mat_index]*len(faces))
        colors.extend(tone)
        veins.extend(uv)
    return petal_skin(mesh('Fallen',vs,fs,mats,ids=ids),colors,veins)


# Choreographed in world space. First-frame xyz, initial phase, flutter
# rate, west drift, descent speed, azimuth. The last few settle on the soil
# or tiles at different times, some pass within a metre of the lens.
FLUTTER=(
  (-2.068, 2.799, 2.144,  -5.20, 8.91,0.154,0.520,-3.49),
  (-0.254, 1.148, 1.750, -15.41,10.21,0.185,0.410,-3.21),
  (-0.628, 0.852, 2.068,  -7.71, 5.39,0.247,0.565,-4.20),
  ( 0.939, 1.663, 1.633,  -8.85, 6.38,0.173,0.486,-1.72),
  (-0.192, 1.020, 1.971, -21.91,10.61,0.238,0.431,-2.56),
  ( 0.024, 0.968, 2.272, -16.24, 6.67,0.238,0.507,-2.81),
  ( 0.461, 1.026, 2.443, -18.73, 6.84,0.243,0.411,-4.59),
  ( 2.467, 0.303, 1.652, -10.66, 6.28,0.178,0.477, 1.03),
  (-1.506, 4.403, 1.944,  -3.15, 9.65,0.268,0.423, 0.95),
  ( 0.152, 1.312, 1.443, -12.84, 6.56,0.239,0.394,-2.89),
  ( 1.918, 0.389, 1.638,  -3.84, 4.55,0.265,0.354, 1.54),
  ( 1.621,-0.592, 2.250, -13.10, 6.80,0.188,0.545, 0.65),
  (-1.215, 4.184, 1.813,   0.65, 7.72,0.259,0.536, 0.64),
  ( 1.481, 1.071, 1.530, -12.20, 6.26,0.159,0.373,-4.12),
  ( 2.940,-0.392, 1.864, -10.25, 6.63,0.153,0.538,-1.17),
  (-0.092, 1.400, 1.664, -15.29, 9.29,0.177,0.466, 0.95),
  ( 0.544, 1.670, 2.075,   1.51, 4.51,0.164,0.400,-0.81),
  ( 2.388,-1.418, 2.679, -11.75, 8.46,0.282,0.474,-3.88),
  ( 0.737, 0.933, 1.958, -13.19, 8.84,0.203,0.364,-0.66),
  (-0.018, 1.246, 1.872,  -7.24, 4.83,0.284,0.381, 0.75),
  ( 1.364, 1.929, 0.994,  -1.90, 6.39,0.271,0.346, 1.77),
  ( 2.310, 1.626, 1.788, -12.26, 6.93,0.224,0.333, 0.85),
  ( 1.045, 1.531, 2.225, -12.21, 7.84,0.236,0.381,-0.55),
  ( 1.209, 1.545, 1.206,  -9.38, 5.75,0.224,0.387,-1.65),
  (-2.920, 3.946, 2.264,  -0.12, 7.91,0.227,0.508, 1.32),
  (-0.246, 0.725, 1.639,  -5.97, 7.73,0.198,0.398,-0.31),
  ( 1.868,-0.346, 2.061, -11.33, 5.72,0.215,0.378,-0.09),
  (-0.406, 3.835, 1.742,  -6.88, 7.89,0.222,0.516,-1.25),
  (-1.479, 1.375, 1.331,  -2.29, 9.81,0.159,0.349, 0.56),
  ( 1.659, 0.673, 1.458,  -4.63, 7.56,0.191,0.567, 0.86),
  ( 3.036, 0.745, 2.711, -19.48, 8.75,0.279,0.402,-4.21),
  ( 0.500, 0.947, 2.021, -13.22, 7.77,0.180,0.363,-4.23),
  ( 0.3404,0.5142,1.148,  -2.97, 9.12,0.155,0.446,-1.80),
  ( 0.376, 3.667, 1.560,  -6.67, 6.84,0.179,0.412,-0.37),
)


def water_on_petal(ob,spray,water,height,rest):
    """Only a direct hit will rock a settled petal. Test the descending
    ends of secondary drops against the folded corolla. The drop spreads
    into a flattened bead, weighing the struck edge down a little."""
    from mathutils.bvhtree import BVHTree
    p=ob.location.copy()
    angles=V(ob.rotation_euler)
    rot=Euler(angles).to_matrix()
    points=[v.co.copy() for v in ob.data.vertices]
    tree=BVHTree.FromPolygons([p+rot@v for v in points],
                             [tuple(f.vertices) for f in ob.data.polygons])
    for launch,_,end,origin,v,r,aspect in sorted(spray,key=lambda a:a[2]):
        if end<rest+1.: continue
        t=(end-launch)/B.FPS
        q=origin+v*t-Z*(4.905*t*t)
        if (q-p).length>.017: continue
        speed=v-Z*(9.81*t)
        d=speed.normalized()
        hit,n,_,_=tree.ray_cast(q-d*.020,d,.021)
        if hit is None: continue
        g=end-(q-hit).dot(d)*B.FPS/speed.length
        local=(hit-p)@rot
        axis=(n@rot).normalized()
        drop=ellipsoid('Pear_blossom_dew',ZERO,(r*1.24,r*1.41,r*.81),
                       water,ob,12,6,axis)
        drop.location=local+axis*r*.29
        for dt,w,h in [(-.14,.0,.0),(-.04,.73,1.15),(.11,1.22,.62),
                       (.32,.95,1.08),(.66,1.02,.97),(1.,1.,1.)]:
            drop.scale=(w,w,h)
            drop.keyframe_insert('scale',frame=B.lf(g+dt))
        B.linear(drop)
        tilt=V((-local.y,local.x,0)).normalized()
        for dt,swing in [(0.,0.),(.28,.162),(.64,.274),(1.34,.113),
                         (1.92,-.012),(2.75,.082),(3.3,.065),(4.15,.072)]:
            e=angles+tilt*swing
            m=Euler(e).to_matrix()
            pos=p+speed*.001*B.ease(dt,0.,1.29)
            pos.z=max(height(pos.x+a.x,pos.y+a.y)-a.z for a in (m@v for v in points))+.00017
            ob.rotation_euler=e
            ob.location=pos
            for attr in ('location','rotation_euler'): ob.keyframe_insert(attr,frame=B.lf(g+dt))
        break


def falling_petals(mats,height,spray,water):
    rng=random.Random(SEED_PETALS+2)
    for i,(x,y,z,phase,rate,drift,speed,yaw) in enumerate(FLUTTER[:AIRBORNE]):
        ob=petal_shape('Tumbling',rng.choice(mats),rng,rng.uniform(.04,.66))
        sign=rng.choice((-1,1))
        def offset(t):
            a=rate*t+phase
            return V((-drift*t+.045*sin(a),.046*cos(a*.84)+.03*sin(a*.38),
                      -speed*t+.015*cos(2*a)+.016*sin(.73*a)))
        start=V((x,y,z))-offset(0)
        def pose(g):
            t=(g-1)/B.FPS
            a=rate*t+phase
            return start+offset(t),V((.87*cos(a*.71),sign*(a*.74+.68*sin(a)),
                                      yaw+.76*t+.64*sin(a*.44)))
        end=None
        points=[v.co for v in ob.data.vertices]
        for _,g in B.frames():
            p,angles=pose(g)
            floor=height(p.x,p.y) if p.xy.length<R else B.FLOOR
            if p.z<floor+.00034:
                end=g
                stop,r=settled(points,height,p.x,p.y,angles.z)
                r.y+=TAU*round(angles.y/TAU)
                break
        for f,g in B.frames():
            p,angles=pose(g)
            if end:
                # Pick one unwrapped rest angle so a flip cannot jump a turn
                # at contact. A little skid dies out after two frames.
                k=B.ease(g,end-6,end)
                angles=angles.lerp(r,k)
                if g>=end:
                    d=g-end
                    skid=.0024*B.ease(d,0.,2.)
                    p,rest=settled(points,height,stop.x-skid,stop.y,r.z)
                    rest.y+=TAU*round((r.y-rest.y)/TAU)
                    angles=rest
                    p.z+=.00083*d*exp(-1.61*(d-1))
                elif g>end-2:
                    p.z=max(stop.z+.0011,p.z)
            ob.location=p
            ob.rotation_euler=angles
            for attr in ('location','rotation_euler'): ob.keyframe_insert(attr,frame=f)
            if end and g>=end+5: break
        if end and stop.xy.length<R: water_on_petal(ob,spray,water,height,end+5)
        B.linear(ob)


def caught_petal(root,water):
    # One side sticks where the boy splashed the can while filling it. Only
    # the outer lobe can lift, briefly caught in the air as the can turns.
    a=-.568
    h=.0115
    turn=rad(-135.)
    petal=petal_shape('Can_blossom',pear_white('E9E4CF'),random.Random(SEED_PETALS+32),.83,14,10)
    petal.parent=root
    base=[v.co.copy() for v in petal.data.vertices]
    def posed(g):
        gust=.63*mn.noise(V((g*.089,4.15,5.83)))
        lift=1.+gust+.84*B.ease(g,30.,34.)*B.ease(g,40.,34.)
        pts=[]
        for x,y,z in base:
            y-=.0014*exp(-(x/.00084)**2)*B.ease(y,.003,.006)
            u=.96*(x*cos(turn)-y*sin(turn))
            v=1.03*(x*sin(turn)+y*cos(turn))
            tip=B.ease(y+.4*x,-.0024,.007)
            d=.00015+(.08+.64*tip)*z+(.00021+.0012*lift)*tip**2
            pts.append(side_pos(a+u/.0784,h+v,d))
        return pts
    shapes(petal,((g,posed(g)) for g in range(-1,88,2)),'Damp_petal')
    for u,v,r in ((-.0047,.0039,.00132),(-.0034,.0048,.00085),(-.0062,.0051,.00056)):
        az=a+u/.0784
        normal=V((cos(az),sin(az),0))
        ellipsoid('Can_petal_drop',side_pos(az,h+v,.00006),(r,r*.87,r*.57),water,root,9,5,normal)


def petals(height,spray,water):
    mats=[pear_white(c) for c in ('F4F2EC','F4F2E3','F7F5EE','EBE9D9')]
    fallen_petals(mats,height)
    falling_petals(mats,height,spray,water)


# ----------------------------------------------------------- The small copper
# Positive angle is the recovery stroke. Groups of strokes are punctuated by
# glides, one while the little copper changes bank above the can.
STROKE=[
    (0,34),(1.1,71),(2.8,-14),(4.4,73),(6.05,-27),(7.86,72),
    (9.6,-11),(11.75,68),(13.1,-9),(15.,6),(16.19,72),(17.83,-25),
    (19.55,62),(21.31,-13),(22.8,66),(24.31,-22),(26.,63),(27.91,-20),
    (29.67,75),(31.,-23),(32.65,71),(34.41,-24),(36.2,78),(37.54,-14),
    (38.7,2),(40.,9),(41.,74),(42.74,-28),(44.55,58),(46.28,-19),
    (47.98,71),(49.56,-26),(51.14,74),(52.7,-18),(54.27,73),(55.72,-21),
    (57.36,75),(58.8,-25),(59.9,9),(61.14,4),(62.2,68),(63.81,-25),
    (65.46,76),(66.92,-21),(68.55,71),(70.13,-23),(71.89,59),(73.75,-9),
    (75.55,67),(77.,-24),(78.52,75),(80.15,-18),(81.8,58),(83.54,-21),(86.,63)]
FLIER_BANK=[(1,14,17),(20,5,24),(31,23,23),(37,41,26),(43,-22,14),
            (49,-34,21),(53,-7,34),(56,26,36),(58,21,50),(59,17,55),
            (61,46,48),(63,42,34),(67,17,31),(70,-23,33),(74,-32,43),(86,25,18)]


def wing_material():
    m=mat('Copper_scales','D55820',.64)
    s=Shader(m)
    c=s.node('Attribute')
    c.attribute_name='LIFE_scales'
    s.plug('Base Color',c.outputs['Color'])
    s.plug('Sheen Weight',.095)
    s.plug('Sheen Roughness',.53)
    trans=s.node('BsdfTranslucent')
    s.set(trans.inputs['Color'],c.outputs['Color'])
    blend=s.node('MixShader')
    s.set(blend.inputs[0],.34)
    s.set(blend.inputs[1],s.bs.outputs[0])
    s.set(blend.inputs[2],trans.outputs[0])
    s.set(m.node_tree.nodes.get('Material Output').inputs['Surface'],blend.outputs[0])
    return m


def wings(root,sign,fore,material):
    # Outline from the trailing edge to the costa in millimetres. Two
    # distinct, scalloped lobes, joined to the meso- and metathorax.
    hinge=obj(('Fore' if fore else 'Hind')+('_L' if sign<0 else '_R'),
            parent=root,loc=(sign*.00094,.0008,.00043))
    outline=([(0,4.1,-4.85),(.12,11.9,-5.07),(.22,15.9,-3.49),
              (.42,19.9,1.72),(.61,20.95,8.71),(.69,20.22,10.79),(.74,18.47,11.66),
              (.88,9.27,9.92),(1.,1.21,3.)] if fore else
             [(0,.9,-8.3),(.18,4.17,-11.95),(.38,10.38,-12.8),(.52,13.45,-11.1),
              (.75,15.79,-6.13),(.89,14.6,-.7),(1.,5.43,1.27)])
    nr,na=24,51
    points=[];tones=[]
    rng=random.Random(SEED_WINGS+2*sign+int(fore))
    for k in range(nr+1):
        r=.017+.983*k/nr
        for i in range(na+1):
            t=i/na
            x,y=B.at(outline,t)
            lobes=t*(8. if fore else 7.35)
            flute=cos(TAU*lobes)
            vein=((.5+.5*flute)**10)
            q=r*(1.-(.010 if fore else .032)*r**5*(1-flute))
            # Butterflies couple the two wings by overlap. The forewing
            # rides just above the leading edge of the hindwing throughout
            # a stroke. Camber and twist share one local chord there.
            ax=q*x
            chord=q*y+(1.2 if fore else -1.1)
            z=.38*sin(pi*ax/22)-.82*(ax/21.)**2+.019*chord+.064*flute*r
            z+=.20 if fore else -.20
            points.append((sign*ax*.001,chord*.001,z*.001))
            # Vein-bounded copper scales, ochre ocelli and a chestnut margin.
            dark=r<.198 or r>.917-.017*flute or i in (0,na)
            if fore:
                dark|=r>.999-.378*exp(-((t-.665)/.15)**2)
                ink=(r-.61+.045*flute)**2+((t-.31)*.83)**2<.005
                ink|=((r-.69)**2+((t-.47)*1.05)**2<.0022)
                ink|=((r-.78)**2+((t-.17)*1.07)**2<.0034)
                ink|=((r-.46)**2+((t-.74)*1.42)**2<.0023)
                dark|=ink
                buff=((t-.612)**2+((r-.816)*.8)**2<.0026) or ((t-.701)**2+(r-.846)**2<.0035)
            else:
                dark|=r<.40+.043*flute or (r>.77 and r<.926 and flute<-.53)
                buff=(.76<r<.815 and flute<-.56)
            if buff: c='FFE5AB'
            elif dark: c='3E231B' if r>.41 else '682F1C'
            elif r<.57: c='D34516'
            else: c='F16B22' if fore else 'DF5319'
            hue=rng.uniform(.90,1.07)*(1-vein*.29*r)
            tones.append((*[v*hue for v in rgb(c)[:3]],1.))
    faces=loops(na+1,nr+1,False)
    if sign>0: faces=[tuple(reversed(f)) for f in faces]
    ob=mesh('Copper_wing',points,faces,material,hinge)
    c=ob.data.color_attributes.new(name='LIFE_scales',type='FLOAT_COLOR',domain='POINT')
    c.data.foreach_set('color',np.asarray(tones,dtype='f').ravel())
    solid(ob,.00006)
    ob.cycles.use_deform_motion=True
    ob.cycles.motion_steps=3
    ob.shape_key_add(name='LIFE_Camber',from_mix=False)
    tip=ob.shape_key_add(name='LIFE_Twist',from_mix=False)
    tip.slider_min=-1
    seq=ob.data.shape_keys
    seq.name='LIFE_Wing_membrane'
    for j,(x,y,z) in enumerate(points):
        tip.data[j].co.z=z+.0023*(x/.021)**2*(.74-y/.015)
        if not fore: tip.data[j].co.z+=.00094*B.ease(y,-.0045,-.014)
    for k in range(-4,346):
        g=k*.25
        ang=B.at(STROKE,g)[0]
        rate=(B.at(STROKE,g+.08)[0]-B.at(STROKE,g-.08)[0])/.16
        # A compliant wing lags the hinge at the start of the downstroke.
        hinge.rotation_euler=(rad(.089*rate),-sign*rad(ang-sign*2),
                              rad(sign*(-.025*rate+2*cos(.71*g))))
        hinge.keyframe_insert('rotation_euler',frame=B.lf(g))
        tip.value=max(-1.,min(1.,-rate/72))
        tip.keyframe_insert('value',frame=B.lf(g))
    B.linear(seq)
    B.linear(hinge)
    return ob


def flier_pose(g):
    bank,pitch=B.at(FLIER_BANK,g)
    p=B.butterfly(g)
    # A fraction of a wing length of lift. Stay exactly on the beat mark.
    push=B.at(STROKE,g-.54)[0]
    lift=-.000069*(push-23)
    lift*=1.-B.ease(g,58.75,60.3)+B.ease(g,62.1,63.6)
    p+=V(B.at([(1,0.,0.,0.),(58.9,0.,0.,0.),(60.,0.,-.004,.005),
               (61.,0.,0.,0.),(62.06,0.,.009,-.009),(64.,0.,0.,0.)],g))
    p.z+=lift
    d=B.butterfly(g+2.5)-B.butterfly(g-1.93)
    az=math.degrees(atan2(-d.x,d.y))
    return B.tr(p)@B.rot('Z',az)@B.rot('X',pitch)@B.rot('Y',bank)


def butterfly():
    root=obj('Butterfly')
    dark=mat('Scale_black','382B24',.57)
    body_mat=fleck('Auburn_fur',('231D16','97512E'),.8,0.,972,.0002)
    membrane=wing_material()
    eye=mat('Compound_eye','251B17',.33)
    ellipsoid('Thorax',ZERO,(.0021,.00183,.00335),body_mat,root,14,7,Y)
    ellipsoid('Abdomen',(0,-.0059,-.00055),(.0013,.00145,.0051),body_mat,root,14,7,(0,1,.15))
    ellipsoid('Head',(0,.00343,.00019),(.0019,.00164,.00165),dark,root)
    for side in (-1,1):
        ellipsoid('Eye',(.00136*side,.00391,.00054),(.001,.00088,.00088),eye,root,10,5)
        p=[(side*x,y,z) for x,y,z in [(.00046,.0043,.0007),(.0012,.006,.00192),
             (.0038,.010,.0027),(.0042,.011,.0034),(.00423,.0115,.0038)]]
        tube('Antenna',p,[.00012,.00009,.00011,.00026,.00017],dark,root,6)
        for j in range(3):
            y=.0025-.0014*j
            tube('Leg',[(.0013*side,y,0),(.0026*side,y-.0015,-.0017),
                (.0033*side,y-.003,-.0033)],.000116,body_mat,root,5)
        for fore in (True,False):
            wings(root,side,fore,membrane)
    B.bake(root,flier_pose)


# ----------------------------------------------------------- Neighbours
P0,P1=map(V,B.LAUNDRY)
LINE=V((P1.x-P0.x,P1.y-P0.y,0))
SPAN=LINE.length
OUT=Z.cross(LINE).normalized()


def on_rope(t):
    return P0.lerp(P1,t)-Z*(.096*4*t*(1-t))


def linen(index,u0,width,drop,main,edge,stripe):
    """Cord is the pin boundary. Integrate the remaining length of each
    hanging warp vertically after allowing for billow and curls. The return
    folds back over the cord on the far side of the roof."""
    cols,rows=(58,27) if index==0 else (30,19)
    rng=random.Random(SEED_LINEN+index)
    clamp=PEGS[index]
    us=np.linspace(0,1,cols+1)
    for q in clamp: us[np.argmin(abs(us-q))]=q
    u=us[None,:]
    h=np.linspace(0,1,rows+1)[:,None]
    t=u0+u*width/SPAN
    line=np.array(P0)+t[:,:,None]*np.array(P1-P0)
    line[:,:,2]-=.096*4*t*(1-t)
    along=np.array(LINE.normalized())
    out=np.array(OUT)
    # Broken vertical creases interrupted by diagonals fanning from the clips.
    phi=rng.random()*TAU
    wrinkles=np.zeros((rows+1,cols+1))
    for n,a in enumerate([.015,.008,.0038]):
        k=width*(25+16*n)*rng.uniform(.91,1.15)
        r=k*u+phi+n*2.3+rng.uniform(-1.15,1.28)*h
        wrinkles+=a*np.sin(r+.56*np.sin(6*u+h*2.2+phi))
    gather=np.zeros_like(wrinkles)
    for j,q in enumerate(clamp):
        spread=(u-q)*width/(.041+h*.176)
        gather+=.009*np.sin(spread*(5.+.72*j)+.47*j)*np.exp(-.76*spread**2)
    bunched=(u**6, (1-u)**5, u**3)[index]
    ease=1.-np.exp(-4.8*h)
    folds=wrinkles*ease+.011*np.sin(67*u-1.55*h)*bunched*ease
    folds+=gather*(1-np.exp(-31*h))*np.exp(-2.6*h)
    # The fold does not have exactly the same amount of material over the
    # back all along the line. A longer return makes a shorter, lifted corner.
    free=.026+.008*np.cos(5*u+phi)+bunched*(.022,.035,.009)[index]
    extra=.026-free
    margin=np.minimum.reduce([np.abs(u-q) for q in clamp])
    sag=.012*np.minimum(1,margin*6)*np.sin(u*6.+phi)
    hem=drop+extra+sag
    def positions(g):
        breeze=mn.noise(V((.013*g,.555,.385)))
        pulse=mn.noise(V((.018*g-.09*index,1.23,index+.10)))
        bend=.103+.074*breeze+.049*pulse
        swell=.63*np.cos(.104*g+.81*index+2.45*u-2.6*h+phi)+.34*pulse
        side=.98-.21*np.cos(3.61*u+phi)-.29*index/2
        y=folds-bend*h**1.58*side-.059*h**2*swell
        y+=.014*h**2*np.sin(u*7.+phi-.175*g+1.61*h)
        x=-.38*bend*h**1.25+.017*h*np.sin(u*4.7+phi+.047*g-h)
        x-=.029*bunched*h**2.2*(.63+swell)
        ds=(hem/rows)**2
        dz=np.sqrt(np.maximum(ds*.19,ds-np.diff(x,axis=0)**2-np.diff(y,axis=0)**2))
        z=np.vstack([np.zeros(cols+1),-np.cumsum(dz,axis=0)])
        body=line+np.expand_dims(x,2)*along+np.expand_dims(y-.0052,2)*out
        body[:,:,2]+=z
        # The short loose return lies against the back of the same
        # moving fold. Sample it along the warp at the local rolled length.
        back=[]
        for fraction in (1.,.62,.28,0.):
            f=fraction*free*rows/hem
            i=np.floor(f).astype(int)
            j=np.arange(cols+1)[None,:]
            r=body[i,j,:]+(body[i+1,j,:]-body[i,j,:])*(f-i)[:,:,None]
            back.append(r+(.0107-.0042*fraction)*out)
        for away,depth in ((.0036,.0039),(0,.0053),(-.0036,.0039)):
            row=line+away*out
            row[:,:,2]+=depth
            back.append(row)
        return np.concatenate(back+[body],axis=0).reshape(-1,3)
    faces=loops(cols+1,rows+8,False)
    indices=[]
    for j in range(-7,rows):
        for i in range(cols):
            if index==0 and .50<=j/rows<.60: idx=2
            elif j in (-7,rows-1) or i in (0,cols-1): idx=1
            else: idx=0
            indices.append(idx)
    cloth=mesh(['Wash_Towel','Wash_Teal','Wash_Orange'][index],positions(B.START).tolist(),faces,[main,edge,stripe],ids=indices)
    shapes(cloth,((g,positions(g)) for g in range(B.START//4*4-4,B.END+9,4)),'Linen_%d'%index)
    solid(cloth,.0015)
    return cloth


def clothes_pin(j,i,t,wood,iron):
    peg=obj('Peg',loc=on_rope(t))
    # Jaw holds the cloth over the line. Axis of the spring follows
    # the local angle of the cord.
    slope=atan2(.384*(1-2*t)-P1.z+P0.z,SPAN)
    peg.rotation_euler=(rad(4.7*sin(4*i+j)),slope,atan2(LINE.y,LINE.x))
    profile=[(6.8,-13.),(13.,-13.),(13.2,2.),(11.1,16.),(14.3,50.),
             (8.1,50.),(2.8,20.),(4.8,17.),(4.1,14.),(2.,12.),
             (2.7,6.2),(5.6,4.1),(6.3,0.),(5.9,-5.3)]
    for side in (-1,1):
        verts=[(x,y*.001*side,z*.001) for x in (-.005,.005) for y,z in profile]
        faces=loops(len(profile),2,caps=True)
        if side<0: faces=[tuple(reversed(f)) for f in faces]
        jaw=mesh('Peg_jaw',verts,faces,wood,peg,smooth=False)
        craft.bevel(jaw,width=.00067)
    ring=[((a/18-1)*.0044,.004*cos(TAU*a/12),.016+.004*sin(TAU*a/12)) for a in range(37)]
    tube('Peg_pivot',ring,.00083,iron,peg,n=5)


def laundry():
    iron=fleck('Galvanised',('392D2A','73675C'),.61,.48,40,.001)
    rope=mat('Cord','968564',.86)
    coords=[on_rope(i/32) for i in range(33)]
    tube('Clothesline',coords,.004,rope,n=6)
    floor=B.NEIGHBOURS['laundry'][0][2]
    for a in (P0,P1):
        tube('Laundry_mast',[(a.x,a.y,floor),a+Z*.079],.0152,iron,n=14)
        ellipsoid('Mast_cap',a+Z*.076,(.0175,.0175,.009),iron,n=12,m=4)
        tube('Cord_turns',[a+.018*V((sin(.6*i),cos(.6*i),.037*i-.54)) for i in range(31)],.0045,rope,n=6)
    clips=[mat('Peg_ash','B59B75'),mat('Peg_coral','A4523C'),mat('Peg_ivory','C4C4A7'),mat('Peg_sage','477670')]
    stripe=thin('Green_border','3F8A5E',.18)
    for j,(start,width,drop,col,faded) in enumerate(WASH):
        linen(j,start,width,drop,thin('Cotton',col,.27),thin('Worn_hem',faded,.22),stripe)
        for i,t in enumerate(PEGS[j]):
            m=clips[([0,2,0],[3,0],[0,1])[j][i]]
            clothes_pin(j,i,start+width*t/SPAN,m,iron)


def build():
    global COLL
    COLL=B.collection('LIFE')
    bed,height=loam()
    soil=[bed,*litter(height),grit_fines(height),fibres(height)]
    laundry()
    if B.STATE in ('A','D'):
        root=watering_can()
    if B.STATE=='A':
        water=fresh_water()
        inside_water(root,water)
        retained_water(root,water)
        running_drop(root,water)
        caught_petal(root,water)
        fan=Fan()
        height=collision_surface(soil)
        drips=last_drops(water,height)
        soak(fan,height,soil,drips)
        packets=streams(fan,water,height)+drips
        splash_drops=splash(packets,water,height)
        wet_hollows(packets,height)
        petals(height,splash_drops,water)
        butterfly()
