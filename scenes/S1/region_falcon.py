"""Two adult Falco biarmicus for S1.

All sculpture and joint calculations use millimetres, X starboard, Y forward,
Z dorsal. Only the pose and mesh interfaces convert to scene metres.

Edit flight timing in BEATS and pose(). Joint origins are in skeleton().
The leader and companion share an armature design, skin, maps and materials.
Each has its own object, pose and action. The head, arm, wrist, quills and tail
are computed as absolute transforms in a common rest basis, then baked once
into the file, including half-frame samples for the fastest motion.

Skin patches are collected by tract in sculpture(). All feathers are geometry.
barb_map() makes packed maps in feather-local UV coordinates for the fine
structure below a millimetre. Face sculpting and the orbital skin are separate
from the down on the head. On the wrist, the arm and remiges share a blend
zone to keep the alula, coverts and quills nested on recovery.
"""
from os import environ as _film_env
import bpy
from mathutils import Vector as V, Quaternion
from math import pi, tau, sin, cos, atan2, radians as rad, sqrt, exp, hypot, floor
import math, random, os
import numpy as np
import base
from base import ease, mix, clamp

# Per prototype. Remiges and covert counts are per half-wing.
SEED = 371016
PRIMARIES, SECONDARIES, TERTIALS, RECTRICES = 10, 12, 2, 12
ALULA_BLADES = 3
GREATER_ROW, LESSER_ROWS = 14, 7
MARGINAL_ROWS, MARGINALS_PER_ROW = 6, 51
SCAP_ROWS, SCAPS_PER_ROW = 10, 8
HEAD_ROWS, CHEST_ROWS = 28, 39
CROWN_FILAMENTS, CHIN_FILAMENTS, THROAT_FILAMENTS = 1940, 330, 2740
GORGET_PATCHES = 286
RUMP_ROWS, RUMP_PATCHES = 8, 19
AXILLARY_ROWS, AXILLARY_PATCHES = 3, 14
BARBS_PER_TUFT = 41
EDGE_BARBS = (12, 51)
VANE_MAP_SIZE = (304, 1496)
VARIANTS = 5
NAPE_TIPS = frozenset(((19,1),(20,-2),(21,3),(22,-3),(23,1),(24,-1)))
WIND_LIFT = ((3,5), (5,4), (7,6))
NICKED = (2,4,5,6,7,8,9)
ABRADED = (6,8,9)
SPAN, LENGTH, TAIL = (k*1000. for k in (base.SPAN,base.LENGTH,base.TAIL))
HEAD = V(base.HEAD_PIVOT)*1000
TBASE = HEAD.y+61-LENGTH+TAIL
AX, AY, AZ = (V(x) for x in ((1,0,0),(0,1,0),(0,0,1)))
ZERO=V((0,0,0))
SIDES=(-1,1)
PFX='FALCON_'

# (onset, stroke count, frames per stroke, angular amplitude).
# Consecutive full cycles in these two tables. No carrier in the glides.
BEATS=((21.6,1,5.4,49),(81,5,5.3,44),(209.7,1,5.34,23),
       (371.8,4,5.34,57),(450,6,5.32,40),(495,8,5.33,44),(635,14,5.35,43))
COMPANION_BEATS=((72,6,5.42,32),(437,9,5.2,45),(534,7,5.3,40),(594,6,5.48,36))


def lr(t): return 'R' if t>0 else 'L'
def flip(t,p): return V((p[0]*t,p[1],p[2]))
def times(c,k): return tuple(x*k for x in c)
def blend(a,b,t): return tuple(mix(x,y,t) for x,y in zip(a,b))
def smooth(a,b,x): return ease((x-a)/(b-a))
def pulse(f,a,b,c,d):return smooth(a,b,f)*smooth(d,c,f)
def gauss(x):return exp(-x*x)

def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))
def Rx(a):return Quaternion(AX,rad(a))
def Ry(a):return Quaternion(AY,rad(a))
def Rz(a):return Quaternion(AZ,rad(a))

def compass(angles):
    h,p,b=angles
    return Rz(-h)@Rx(p)@Ry(b)

def interp(nodes,x):
    if x<=nodes[0][0]:return nodes[0][1]
    for (a,u),(b,v) in zip(nodes,nodes[1:]):
        if x<=b:return mix(u,v,(x-a)/(b-a))
    return nodes[-1][1]
SLATE, EDGE, PRIM, UMBER, CREAM, BLACK, RUST, IVORY, GOLD=map(rgb,
 ('4b4a50','b19777','353339','49362e','e2cda7','261e1d','9f5935','ece1c4','e0af3b'))

def material(name,rough=.6,gloss=.25,sheen=.0):
    mat=bpy.data.materials.new(PFX+name)
    mat.use_nodes=True
    tree=mat.node_tree
    n=tree.nodes.new
    link=tree.links.new
    bs=tree.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Specular IOR Level'].default_value=gloss
    bs.inputs['Sheen Weight'].default_value=sheen
    node=n('ShaderNodeAttribute')
    node.attribute_name='Pigment'
    link(node.outputs['Color'],bs.inputs['Base Color'])
    return mat

# Packed maps in the file, computed at construction in feather UV space.
# R and G encode the dorsal and ventral pigment separately. B carries relief
# of barb bundles and the longitudinal ridge. No image files are read.

def barb_map(kind,seed,width,height):
    rng=np.random.default_rng(seed)
    def sat(x):return x.clip(0.,1.)
    def smooth(a,b,x):
        t=sat((x-a)/(b-a))
        return t*t*(3-2*t)
    def noise1(x,n):
        """Sample a random field by distance along a rachis."""
        x=x*n
        i=np.floor(x).astype(np.int32)
        d=x-i
        p=rng.standard_normal(n*4+4,dtype=np.float32)
        return p[i]+(p[i+1]-p[i])*d
    def cloud(x,y,xn,yn):
        x=x*xn;y=y*yn
        i=np.floor(x).astype(np.int32)
        j=np.floor(y).astype(np.int32)
        a=x-i;b=y-j
        p=rng.standard_normal((4*yn+4,4*xn+4),dtype=np.float32)
        return (p[j,i]*(1-a)+p[j,i+1]*a)*(1-b)+(p[j+1,i]*(1-a)+p[j+1,i+1]*a)*b
    prim=kind=='primary';tail=kind=='tail';small=kind=='down'
    # narrow outside vane, emargination and sweep toward the end
    u=np.linspace(-1.,1.,width,dtype=np.float32)[None,:]
    t=np.linspace(0.,1.,height,dtype=np.float32)[:,None]
    a=np.abs(u)
    d=a*(1-.25*np.sign(u)) if prim else a
    barb_count=480 if prim else 314 if not small else 93
    slope=(.199 if small else .116 if prim else .135)+rng.uniform(-.009,.009)
    b=t-slope*d*(.91+.25*d+.21*np.sin(t*5))*(1-.29*smooth(.81,1,t))
    b=b+.0032*cloud(u,t,4,17)+.0013*cloud(u,t,9,28)
    # Unevenly grouped barbs, and single pencil-fine splitting lines.
    grouped=noise1(b,barb_count//7)
    fine=noise1(b,barb_count)
    split=sat((-fine-.98)*1.5)*smooth(.3,1.0,a)
    serration=cloud(u,b,31,barb_count//3)
    fibre=.83*fine+.47*grouped+.41*serration
    off=noise1(t,10)*.005
    shaft=u+off
    ridge=np.exp(-np.square(shaft/(.019+.041*(1-t))))
    heightfield=.5+.185*fibre-.33*split+.38*ridge
    # Sun-bleached barb ends. Vary their reach with separation and abrasion.
    s=sat(.33*fibre+1.8*split)
    white=smooth(.957,.993,a+.074*s+.017*grouped)
    lip=smooth(.966 if small else .984,.997,t+.005*grouped+.014*split)
    rim=np.maximum(lip,white)
    field=cloud(u,t,6,18)
    if small:
        # Gain is decoded from 0..1 around a grey of 0.5.
        # Pigment lies in groups along the webs. The pale near edge is
        # interrupted where clumps part.
        shock=cloud(u,b,6,11)
        bleached=.34*cloud(u,b,8,22)+.51*shock+.16*grouped
        front=.443+.076*fibre+.036*field-.084*split+.089*ridge+.18*rim
        front+=.071*bleached+.037*np.sign(u)*smooth(.19,.68,t)
        front-=.12*np.exp(-np.square((shaft-.069)/.045))*smooth(.2,.71,t)
        front+=.028*cloud(u,t,22,29)+.027*serration
        back=.25+.11*field+.18*grouped+.3*rim
    else:
        # Pale bars curve at the shaft, break into islands on the outer vane,
        # and terminate before the dark terminal patch.
        index=seed-SEED
        count=8.3+.13*(index%2) if tail else rng.uniform(7.6,8.54) if prim else rng.uniform(6.12,6.59)
        taper=smooth(.955,.78,t)
        freq=t*count+rng.uniform(-.106,.142)-.185*d-.044*np.sign(u)
        freq+=.055*np.sin(13*t+5.01*u+.42*index)
        if tail:freq=t*count-.117*d-.019*np.sign(u)+.034*np.sin(t*18+u*6+index)
        freq=freq+.029*field+.018*grouped+.018*fine+.012*serration
        bars=.5+.5*np.cos(tau*freq)
        band=smooth(.35,.706,bars+.05*grouped+.052*field)
        light=band*smooth(.944,.85,t+.007*fine)
        under=light*(.82-.08*d)
        under*=1-.56*smooth(.6,1,u)
        if tail:
            fade=(.477+.051*field)
            if seed%3==0:fade=fade-.31*smooth(.22,.9,d)*np.exp(-np.square((t-.56)/.092))
            mark=light*fade
            under=light*.67
        else:
            fade=.54+.145*field+.063*grouped
            fade*=.37+.67*smooth(.073,.74,-u)
            fade*=smooth(-.13,.38,bars+.04*field-.39)
            mark=light*sat(fade)*(.81 if prim else .96)
            if prim:
                outer=smooth(.36,.82,np.array(index/9.))
                # smoky tips grow progressively darker towards the leading
                # vane. A narrow pale ladder runs beside each shaft.
                mark*=1-.68*outer*smooth(.53,.84,t)
                under*=1.-.67*outer*smooth(.52,.94,t)
                under*=1.-.65*smooth(-.26,.15,u+.05*grouped)
            else:
                under*=.97+.15*sat(field)
        rough=.049*fibre+.022*field-.097*split
        front=.21+.081*taper+.014*np.sign(u)+mark+rough
        front-=.046*smooth(-.07,.02,u)
        front+=.037*sat(1.4*field*smooth(.57,1,t))
        # Dark melanin along the shaft-to-leading edge of each web.
        pock=smooth(.29,.74,field+.39*grouped)
        saddle=smooth(-.22,.41,u+.054*grouped)
        back=.234-.05*d+.085*taper+under*(.83-.39*saddle+.16*pock)+rough
        back-=.082*pock*sat(t-.15)
        back+=.055*field
        back*=.956+.076*grouped+.11*field
        # The shaft is darker above and pale horn below.
        front=front*(1-.79*ridge)+(.555-.225*t)*ridge
        back=back*(1-.92*ridge)+(.92-.14*t)*ridge
        rimgain=.57*rim if tail else (.29+.073*grouped)*rim
        front=front+rimgain
        back=back+.33*rim
    return np.stack([sat(front),sat(back),sat(heightfield),np.ones_like(front)],axis=2).astype(np.float32)

def pack_map(name,buffer):
    h,w,_=buffer.shape
    im=bpy.data.images.new(PFX+name,width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(buffer.ravel())
    im.update()
    im.pack()
    return im

def field_material(mat,im,distance,vanes=False):
    tree=mat.node_tree
    n=tree.nodes.new
    L=tree.links.new
    bs=tree.nodes['Principled BSDF']
    def socket(a,v):
        if isinstance(v,(float,int)):a.default_value=v
        else:L(v,a)
    def op(typ,a,b):
        m=n('ShaderNodeMath')
        m.operation=typ
        socket(m.inputs[0],a)
        socket(m.inputs[1],b)
        return m.outputs[0]
    def ramp(a,cols):
        m=n('ShaderNodeValToRGB')
        cr=m.color_ramp
        cr.elements.remove(cr.elements[1])
        for j,(p,c) in enumerate(cols):
            e=cr.elements.new(p) if j else cr.elements[0]
            e.position=p;e.color=(*rgb(c),1)
        L(a,m.inputs[0])
        return m.outputs[0]
    def combine(a,b,fac,typ='MIX'):
        m=n('ShaderNodeMixRGB')
        m.blend_type=typ
        socket(m.inputs[0],fac)
        L(a,m.inputs[1]);L(b,m.inputs[2])
        return m.outputs[0]
    img=n('ShaderNodeTexImage');img.image=im;img.extension='EXTEND'
    channels=n('ShaderNodeSeparateXYZ')
    L(img.outputs[0],channels.inputs[0])
    f,g,r=channels.outputs
    vcol=bs.inputs['Base Color'].links[0].from_socket
    if vanes:
        upper=ramp(f,[(0.,'1b1819'),(.19,'312f35'),(.33,'505055'),(.54,'7c7772'),(.75,'ac9880'),(1.,'dbcfba')])
        lower=ramp(g,[(0.,'201b1c'),(.18,'45342e'),(.32,'745139'),(.62,'c9955c'),(.94,'f5e6cb'),(1.,'f1e5cb')])
        facing=n('ShaderNodeNewGeometry').outputs['Backfacing']
        colors=combine(upper,lower,facing)
        col=combine(vcol,colors,1.,'MULTIPLY')
    else:
        col=combine(vcol,op('MULTIPLY',f,2.08),1.,'MULTIPLY')
    L(col,bs.inputs['Base Color'])
    L(op('ADD',op('MULTIPLY',g,.23),.49),bs.inputs['Roughness'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=distance
    bump.inputs['Strength'].default_value=.64
    L(r,bump.inputs['Height']);L(bump.outputs['Normal'],bs.inputs['Normal'])
    if vanes:
        scatter=n('ShaderNodeBsdfTranslucent')
        L(col,scatter.inputs['Color'])
        m=n('ShaderNodeMixShader')
        L(op('ADD',op('MULTIPLY',g,.31),.101),m.inputs[0])
        L(bs.outputs[0],m.inputs[1]);L(scatter.outputs[0],m.inputs[2])
        L(m.outputs[0],tree.nodes['Material Output'].inputs[0])
    for i,node in enumerate(tree.nodes):
        node.location=(200*(i//4),-380*(i%4))
    return mat

def make_vanes():
    w,h=VANE_MAP_SIZE
    buf=np.empty((h*4,w*VARIANTS,4),np.float32)
    for j,kind in enumerate(('primary','primary','secondary','tail')):
        for i in range(VARIANTS):
            buf[j*h:(j+1)*h,i*w:(i+1)*w]=barb_map(kind,SEED+j*VARIANTS+i,w,h)
    im=pack_map('Split_vane',buf)
    return field_material(material('Remiges',.56,.22,.026),im,.000226,True)

def contour_mat():
    im=pack_map('Barbs',barb_map('down',SEED,416,512))
    return field_material(material('Contour',.64,.125,.047),im,.000158)

def micrograin(mat,distance,scale,amount=.25):
    # Fixed to the rest sculpture. Kernels are small relative to an orbit.
    tree=mat.node_tree
    n=tree.nodes.new
    link=tree.links.new
    bs=tree.nodes['Principled BSDF']
    coords=n('ShaderNodeTexCoord')
    grain=n('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=scale
    grain.inputs['Detail'].default_value=2.5
    grain.inputs['Roughness'].default_value=.52
    link(coords.outputs['Generated'],grain.inputs['Vector'])
    ramp=n('ShaderNodeValToRGB')
    a,b=ramp.color_ramp.elements
    a.position=.24
    a.color=(.43,.37,.29,1.)
    b.position=.68;b.color=(1.,.98,.94,1.)
    link(grain.outputs['Fac'],ramp.inputs[0])
    mul=n('ShaderNodeMixRGB')
    mul.blend_type='MULTIPLY';mul.inputs[0].default_value=amount
    link(bs.inputs['Base Color'].links[0].from_socket,mul.inputs[1])
    link(ramp.outputs[0],mul.inputs[2]);link(mul.outputs[0],bs.inputs['Base Color'])
    rough=n('ShaderNodeMapRange')
    rough.inputs[3].default_value=bs.inputs['Roughness'].default_value-.21
    rough.inputs[4].default_value=bs.inputs['Roughness'].default_value+.22
    link(grain.outputs['Fac'],rough.inputs[0]);link(rough.outputs[0],bs.inputs['Roughness'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=distance
    bump.inputs['Strength'].default_value=.71
    link(grain.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    return mat

def cornea():
    # A smoother, thicker tear sheet near the upper lid. Vary the strength
    # of the reflected sky with the surface film. All light is from the set.
    mat=material('Cornea',.096,.28)
    n=mat.node_tree.nodes.new
    link=mat.node_tree.links.new
    bs=mat.node_tree.nodes['Principled BSDF']
    uv=n('ShaderNodeTexCoord')
    v=n('ShaderNodeSeparateXYZ')
    link(uv.outputs['UV'],v.inputs[0])
    falloff=n('ShaderNodeValToRGB')
    ramp=falloff.color_ramp
    stops=[(.44,.076),(.50,.134),(.55,.51),(.608,1.),(.65,.69),(.72,.26)]
    ramp.elements.remove(ramp.elements[1])
    for k,(x,y) in enumerate(stops):
        e=ramp.elements.new(x) if k else ramp.elements[0]
        e.position=x
        e.color=(y,y,y,1.)
    link(v.outputs[1],falloff.inputs['Fac'])
    link(falloff.outputs['Color'],bs.inputs['Specular IOR Level'])
    # A thin wet meniscus follows the upper edge, catching oblique skylight.
    coat=n('ShaderNodeValToRGB')
    link(v.outputs[1],coat.inputs['Fac'])
    cr=coat.color_ramp
    cr.elements.remove(cr.elements[1])
    for k,(t,w) in enumerate(((.52,0.),(.596,1.),(.643,.56),(.718,.0))):
        elem=cr.elements.new(t) if k else cr.elements[0]
        elem.position=t
        elem.color=(w,w,w,1.)
    link(coat.outputs[0],bs.inputs['Coat Weight'])
    bs.inputs['Coat Roughness'].default_value=.064
    bs.inputs['Coat IOR'].default_value=1.61
    return mat

def membrane():
    mat=material('Third_Lid',.24,.38)
    nt=mat.node_tree
    m=nt.nodes.new('ShaderNodeMixShader')
    m.inputs[0].default_value=.58
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(nt.nodes['Principled BSDF'].outputs[0],m.inputs[1])
    nt.links.new(tr.outputs[0],m.inputs[2])
    nt.links.new(m.outputs[0],nt.nodes['Material Output'].inputs[0])
    return mat


def pigments():
    global MATS
    # Pack the procedural feather atlas from make_vanes() into the scene.
    if os.path.exists((_film_env["FILM_ROOT"] + "/assets/supply/FALCON.json")) and os.getenv('C2V_ASSETS_ALLOWED')=='1':
        import supplied
        vanes=supplied.take('FALCON',lambda item:make_vanes(),make_vanes)
    else:vanes=make_vanes()
    MATS={'shaft':material('Rachis',.63,.17,.024),
          'contour':contour_mat(),'down':material('Plumae',.67,.18,.045),'horn':micrograin(material('Keratin',.37,.276),.000145,102,.368),
          'skin':micrograin(material('Cere',.49,.27),.000175,116,.46),'eye':cornea(),
          'lid':membrane(),'vane':vanes}

class Skin:
    """Surface patches carry pigment, feather coordinates and joint weights."""
    def __init__(self,name):
        self.name=PFX+'Leader_'+name
        self.v=[];self.f=[];self.color=[];self.uv=[]
        self.mats=[];self.mi=[];self.groups={}
    def add(self,pos,col,w='body',uv=(.5,.5)):
        i=len(self.v)
        self.v.append(tuple(p*.001 for p in pos))
        self.color.append(col)
        self.uv.append(uv)
        if isinstance(w,str):w=((w,1),)
        for g,a in w:
            if a>0.0005:
                self.groups.setdefault(g,{}).setdefault(round(a*200),[]).append(i)
        return i
    def patch(self,rows,mat='down',rev=False,wrap=False):
        if mat not in self.mats:self.mats.append(mat)
        mi=self.mats.index(mat)
        for a,b in zip(rows,rows[1:]):
            for j in range(0 if wrap else 1,len(a)):
                face=(a[j-1],a[j],b[j],b[j-1])
                self.f.append(face[::-1] if rev else face);self.mi.append(mi)
    def finish(self,coll,rig):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.mats:mesh.materials.append(MATS[m])
        mesh.polygons.foreach_set('material_index',np.asarray(self.mi,dtype=np.int32))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(self.f),dtype=bool))
        c=mesh.color_attributes.new('Pigment','FLOAT_COLOR','POINT')
        rgba=np.ones((len(self.v),4),dtype=np.float32)
        rgba[:,:3]=self.color
        c.data.foreach_set('color',rgba.ravel())
        uv=mesh.uv_layers.new(name='Feather')
        vid=np.empty(len(mesh.loops),np.int32)
        mesh.loops.foreach_get('vertex_index',vid)
        uv.data.foreach_set('uv',np.asarray(self.uv,np.float32)[vid].ravel())
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        coll.objects.link(ob)
        ob.parent=rig
        for name,groups in self.groups.items():
            vg=ob.vertex_groups.new(name=name)
            for a,ids in groups.items():
                if a:vg.add(ids,a/200,'REPLACE')
        mod=ob.modifiers.new('Flight','ARMATURE')
        mod.object=rig
        return ob

def tube(m,points,radii,col,bone,mat='horn',n=7,up=AZ):
    rows=[]
    for j,p in enumerate(points):
        p=V(p)
        d=(V(points[min(j+1,len(points)-1)])-V(points[max(j-1,0)])).normalized()
        a=d.cross(up)
        if a.length<.01:a=d.cross(AX)
        a.normalize()
        b=d.cross(a)
        up=-b
        row=[]
        for i in range(n):
            t=tau*i/n
            c=col[j] if isinstance(col,list) else col
            w=bone[j] if isinstance(bone,list) else bone
            row.append(m.add(p+radii[j]*(a*cos(t)+b*sin(t)),c,w,(i/n,j/(len(points)-1))))
        rows.append(row)
    m.patch(rows,mat,wrap=True)

def ovoid(m,center,scale,col,bone,mat='down',n=16,k=10,axes=(AX,AY,AZ)):
    a,b,c=[v*r for v,r in zip(axes,scale)]
    rows=[]
    for j in range(k+1):
        row=[]
        t=pi*(j/k-.5)*.999
        for i in range(n):
            g=tau*i/n
            p=V(center)+c*sin(t)+(a*cos(g)+b*sin(g))*cos(t)
            row.append(m.add(p,col if not callable(col) else col(p),bone,(i/n,j/k)))
        rows.append(row)
    m.patch(rows,mat,wrap=True)

# Articulation. Each bone is expressed in the same orthonormal rest basis.
# Skinning blends the arm as it foreshortens. Each primary turns separately.
S=V((37,8,23)); E=V((112,-34,24)); W=V((211,37,23))
CARPAL=(V((196,70.8,24.6)), V((235,73.9,24.3)))

def skull_size(p):
    tip=HEAD+AY*61.
    return tip+(p-tip)*.924

HINGE=skull_size(HEAD+V((0,23,-12)))
TAILROOT=V((0,TBASE,-1))

def skeleton():
    pivots={'body':ZERO,'mantle':HEAD,'neck':HEAD,'skull':HEAD,'mandible':HINGE}
    for side in SIDES:
        k=lr(side)
        for name,p in [('Humerus',S),('Elbow',E),('Wrist',W),('Hand',W),
                       ('Alula',W),('Lid',HEAD),('Scap',S)]:
            pivots[k+name]=flip(side,p) if name!='Lid' else skull_size(lid_pivot(side))
        pivots[k+'Nape']=HEAD
        for i,p in enumerate(CARPAL):
            pivots[k+'Plume'+str(i)]=flip(side,p)
        for i in range(PRIMARIES):
            pivots[k+'P'+str(i)]=flip(side,W)
            pivots[k+'Quill'+str(i)]=flip(side,W)
        for i in range(RECTRICES//2):
            pivots[k+'T'+str(i)]=TAILROOT
    return pivots

def make_rig(coll):
    arm=bpy.data.armatures.new(PFX+'Lanner')
    rig=bpy.data.objects.new(PFX+'Leader_Flight',arm);coll.objects.link(rig)
    view=bpy.context.view_layer
    previous=view.objects.active
    view.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name,p in skeleton().items():
        b=arm.edit_bones.new(name)
        b.head=p*.001
        b.tail=b.head+AY*.027
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.rotation_mode='QUATERNION'
    rig.display_type='WIRE'
    view.objects.active=previous
    return rig

def two(a,b,t):
    return ((a,1-t),(b,t))

def wingskin(side,x,y=0):
    k=lr(side)
    if x<50:return two('body',k+'Humerus',smooth(20,50,x))
    if x<112:return two(k+'Humerus',k+'Elbow',smooth(52,112,x))
    if x<211:return two(k+'Elbow',k+'Wrist',smooth(112,211,x))
    return two(k+'Wrist',k+'Hand',smooth(211,283,x))

def flapping(f,hero=True):
    for start,n,period,amp in (BEATS if hero else COMPANION_BEATS):
        t=(f-start)/period
        if 0<t<n:
            phase=t*tau
            a=smooth(0,.23,t)*smooth(n,n-.2,t)
            return a,phase,amp*(1+.065*sin(phase*.23))
    return 0.,0.,0.

# Low-amplitude correlated noise for gusts and separate light tips. Sampled
# into F-curves, independent of time stepping or render order.
class Slipstream:
    def __init__(self):
        rng=random.Random(SEED+701)
        self.offsets=[[rng.gauss(0,.53) for j in range(1024)] for i in range(52)]
    def at(self,lane,t):
        a=int(floor(t))
        r=self.offsets[lane]
        return mix(r[a%1024],r[(a+1)%1024],ease(t-a))
air=Slipstream().at


def pose(f,hero):
    """Point and quaternion at each joint on the two independent world flights."""
    f=float(f)
    if hero:
        pos=V(base.leader_pos(f))
        h,p,b=base.leader_angles(f)
        stoop=pulse(f,146,174,193,210)
        tuck=pulse(f,151,171,184,200)
        skim=pulse(f,218,240,249,261)
        pull=pulse(f,248,264,277,298)
        meet=pulse(f,318,341,371,380)
        opening=pulse(f,-100,-1,29,42)
        draw_in=pulse(f,316,333,338,350)
        look=base.look_weight(f)
        head_h,head_p,head_b=base.leader_head(f)
        head_h-=28*meet*(1-look)
        head_p-=2.1*meet*(1-look)
        head_b-=(-2.29+3.88*smooth(361,371,f))*look
        # Open on the note and close as the air runs out.
        gape=pulse(f,37.8,39.6,61.4,67)*(.91+.13*air(46,f/4))
        gape+=pulse(f,655,657,674,679)*(.86+.16*air(46,f/5))
        p+=8*pull-1.15*meet-4*stoop
        h-=4.72*meet+6.8*stoop
        head_h-=(26.+4.*tuck)*stoop+5.7*pulse(f,113,125,131,144)
        head_p-=1.3*stoop
        head_b+=6.1*stoop
        b+=.46*meet-15.8*draw_in+2.1*stoop
        # Settle off the right shoulder, without overtaking the two framing marks.
        cr,cu,cf=(V(a) for a in base.camera_axes(f))
        pos+=meet*(-.038*cr+.024*cu-.029*cf)
        if look:
            ht=V(base.camera_pos(f))-pos-compass((h,p,b))@(HEAD*.001)
            current=math.degrees(atan2(ht.x,ht.y))
            # Only correct the terminal fix. The turn already has its velocity profile.
            head_h+=look**10*((current-head_h+180)%360-180)
            head_h+=look**8*(1.11-.95*smooth(365,369,f))
            # A tiny inclination, then a check upwards just before turning
            # forward again. Retain fixation through the lid sweep.
            attention=pulse(f,360,364,366,370)
            head_p-=(4.5-2.1*smooth(363,371,f)+.51*attention)*look
            head_b+=look*(2.56*attention-.54*air(38,f/3.56))

    else:
        pos=V(base.wingman_pos(f))
        h,p,b=base.wingman_angles(f)
        head_h,head_p,head_b=h,p*.68,b*.1
        stoop=pulse(f,90,109,137,155)
        skim=pull=look=gape=draw_in=0.
        meet=pulse(f,328,345,380,394)
        opening=pulse(f,-100,-1,23,54)
        # Keep the hand in a frame corner without exposing the shoulder.
        towards=pulse(f,340,361,376,389)
        skim_in=smooth(642,675,f)
        early=smooth(33,9,f)
        cr,cu,cf=(V(a) for a in base.camera_axes(f))
        pos+=cr*(.019*towards+.016*skim_in-.004*early)
        pos+=cu*(-.049*towards-.066*skim_in)
        pos+=cf*(.011*towards-.041*skim_in-.024*early)
        # Give the last barred tips clearance during the high outside beat.
        linger=pulse(f,380,387,388,396)
        pos+=cf*(.105*linger)-cr*(.045*linger)
        pos+=cu*(.031*pulse(f,334,342,343,347)-.01*pulse(f,30,37,41,53))
        pos+=cu*.007*pulse(f,638,645,647,653)
        h-=.5*towards+3.5*skim_in+1.3*early
        p+=1.6*early-2.5*skim_in
        b+=3.2*towards+5.2*skim_in-.8*early
    power,ph,amp=flapping(f,hero)
    pos.z-=.009*power*sin(ph-.45)
    # Inertia lags the humeri. Counter heave in the neck stabilises the gaze.
    p+=1.42*power*cos(ph-.28)
    b+=.53*air(41 if hero else 48,f/9)
    pos.z+=.003*air(40 if hero else 49,f/7)
    root=compass((h,p,b))
    headrot=root.inverted()@compass((head_h,head_p,head_b))
    hp=HEAD+V((-11.5*look-11*stoop,-6*(1-meet)-(4.1+4.2*look)*meet+6*stoop,-27*(1-meet)-31*stoop+2*pull+5*power*sin(ph-.4)+meet*(-26+9*look)))
    # Settle the mantle under the nape when the skull swings into profile.
    mantle=hp+V((10*look,-8*look,-21*look))
    data={'mantle':(mantle,Quaternion()),'neck':(hp,Quaternion()),'skull':(hp,headrot),
          'mandible':(hp+headrot@(HINGE-HEAD),headrot@Rx(-21*gape))}
    for side in SIDES:
        k=lr(side)
        blink=pulse(f-base.BLINK,-1.32,-.048,.097,1.51) if hero else 0.
        # Two groups of short, exposed nape tips follow the skull.
        # Side gusts move their ends just over a millimetre.
        breeze=air(50 if side>0 else 51,f/1.7+(0 if hero else 88))
        data[k+'Nape']=hp,headrot@Rx(-3.9*breeze*(1.-.58*stoop))
        data[k+'Lid']=(hp+headrot@(skull_size(lid_pivot(side))-HEAD-eyespace(side)[3]*4*(1-blink)),headrot@Rz(-side*blink*96))
        if hero:
            fan=base.glide_pose(f,side)[3]
            # The return stroke leads at the elbow. Use a held planform in glides.
            lift=4-13*stoop-5*skim+7*pull-(14.2 if side<0 else 3.4)*meet-5.1*draw_in
            wrist=-11+25*stoop+4*tuck-5*skim+8*pull+(-3 if side<0 else 2.5)*meet
            forward=-15*meet+13*stoop+2.6*tuck-4*skim+3*pull+4*draw_in
            bend=.06+.79*stoop+.09*tuck+.14*skim+.15*meet-.09*pull
            sweep=2+50*stoop+10*tuck+11*skim+19*meet-4*pull-6*draw_in
            if side>0:
                # A small lead in the outside wrist foreshortens the hand
                # behind the mantle at the eye contact mark.
                forward+=20.6*meet
                lift-=(6.64-1.17*smooth(367,373,f))*meet
                sweep-=5.25*meet
            asym=max(0.,side*b/50)
            lift+=2*asym
            sweep+=3*asym
            fan=clamp(fan+opening*.08+.1*power-.091*stoop-.159*meet)
            twist=-2+4*pull+6*stoop
        else:
            lift,wrist,forward=base.wingman_pose(f,side)
            forward+=58*stoop
            bend=.86*stoop
            sweep=56*stoop
            fan=.23
            twist=base.wingman_twist(f)
            end=smooth(623,649,f)
            twist-=52*end
            sweep+=1.5*end
            twist+=12*meet
            forward+=6*meet+7*pulse(f,20,35,41,60)+1.5*end
            lift+=2.4*pulse(f,18,32,39,54)-4.7*end
            forward+=14*pulse(f,374,384,389,405)
            forward+=2*towards+11.9*skim_in+4.5*early
            wrist+=17.6*towards+21.6*skim_in-1.65*early
            lift+=.2*towards-4*skim_in+1.36*early
            sweep+=-6.1*towards+2.5*skim_in-2.9*early
            twist+=3.6*towards+3.5*skim_in+6.3*early
            lift+=4.*pulse(f,341,344,345,351)
        lane=(0 if hero else 20)+(0 if side==-1 else 10)
        wash=air(lane+9,f/8.5)
        lift+=.78*wash
        wrist+=.83*air(lane+3,f/4.7)
        twist+=.76*air(lane+1,f/4)
        sweep+=.84*air(lane+5,f/6.4)
        fan=clamp(fan+.037*wash)
        recovery=power*max(cos(ph),0)
        stroke=power*amp*sin(ph+.28)
        trail=power*amp*(sin(ph-.39)-sin(ph+.28))
        lift+=stroke+power*3
        wrist+=trail-11*recovery
        bend+=.45*recovery
        forward-=7*recovery
        sweep+=22*recovery-4*power*sin(ph)
        twist-=power*13*cos(ph-.6)
        # Forearm folds towards the body, elbow travels back, hand sweeps aft.
        sh=flip(side,S)
        q0=Rz(side*forward)@Ry(-side*lift)
        el=sh+q0@flip(side,E-S+V((-27*bend,-24*bend,0)))
        wr=sh+q0@flip(side,W-S+V((-68*bend,17*bend,0)))
        q1=q0@Ry(-side*wrist)@Rx(twist)
        data[k+'Humerus']=sh,q0
        data[k+'Elbow']=el,q0@Rz(-side*bend*8)
        data[k+'Wrist']=wr,q0@Ry(-side*wrist*.33)@Rx(twist*.25)
        data[k+'Hand']=wr,q1@Rz(-side*sweep*.76)
        data[k+'Alula']=wr,q1@Rz(-side*(sweep*.78-5*pull))@Ry(-side*(8*pull+(4.6 if hero else -.6)*opening+1.22*air(lane,f/3.1)))
        data[k+'Scap']=sh,q0@Rx(-2*pull-1.5*power*sin(ph-.7)-.87*wash-.72*air(lane+7,f/1.7))
        # Loose filaments follow the weighted skin of the carpal joint.
        for i,pt in enumerate(CARPAL):
            pivot=flip(side,pt)
            a0,a1=wingskin(side,pt.x,pt.y)
            t=a1[1]
            pj,rj=data[a0[0]]
            pk,rk=data[a1[0]]
            p0=pj+rj@(pivot-(flip(side,E) if i==0 else flip(side,W)))
            p1=pk+rk@(pivot-flip(side,W))
            flex=air(lane+2+i,f/.97)*9.4
            drift=air(lane+7+i,f/1.34)*5.2
            data[k+'Plume'+str(i)]=p0.lerp(p1,t),rj.slerp(rk,t)@Ry(side*flex)@Rz(side*drift)
        for i in range(PRIMARIES):
            u=i/(PRIMARIES-1)
            # Outer primaries fan just a few degrees at reduced loading.
            spread=pull+.52*recovery+.43*opening+(.33 if hero else .35)*meet
            yaw=sweep*(.23+.77*u)-max(0,i-5)*.93*spread
            yaw+=.13*air(lane+i,f/1.48)
            cur=q1@Rz(-side*yaw)
            # Separate outer vanes at low speed. Elastic tips lag the wrist.
            flx=power*(7+7*u)*cos(ph-.53)-4*u
            flx+=(.28+.68*u)*air(lane+i,f/1.08)
            flx+=.59*air(lane+2,(f-.21*i)/1.56)
            tip=cur@Ry(side*flx)
            data[k+'P'+str(i)]=wr,cur
            span=flip(side,(48+127*u,-54,0))
            data[k+'Quill'+str(i)]=wr+cur@span-tip@span,tip
        for i in range(RECTRICES//2):
            a=(i+.5)/6
            roll=-b*.11-(5.2 if hero else 0)*meet+1.56*air(43 if hero else 47,f/5.3)
            tr=Rx(2.8-6.4*meet+5*pull+2*power*sin(ph-.75)+.28*air(lane+i,f/2.2))@Ry(roll)@Rz(side*a*(9+35*fan))
            data[k+'T'+str(i)]=TAILROOT,tr
    return pos,root,data

def animate(rig,hero):
    """Dense keys on independent channels, with extra samples during beats."""
    pivots=skeleton()
    times=[]
    for f in range(0,base.FRAMES+2):
        times.append(float(f))
        if flapping(f+.5,hero)[0] or 338<=f<=393:
            times.append(f+.5)
    tracks={}
    def key(path,q):
        v=tracks.setdefault(path,[])
        if len(q)==4 and v and sum(a*b for a,b in zip(q,v[-1]))<0:q=-q
        v.append(tuple(q))
    for f in times:
        pos,rot,body=pose(f,hero)
        key('location',pos)
        key('rotation_quaternion',rot)
        for name,(p,q) in body.items():
            path='pose.bones["'+name+'"].'
            key(path+'location',(p-pivots[name])*.001)
            key(path+'rotation_quaternion',q)
    action=bpy.data.actions.new(rig.name+'_Motion')
    co=np.empty((len(times),2),np.float32)
    co[:,0]=times
    for path,raw in tracks.items():
        for i,col in enumerate(np.asarray(raw).T):
            if abs(col).max()<1e-7 or (i==0 and len(raw[0])==4 and abs(col-1).max()<1e-7):continue
            fc=action.fcurves.new(path,index=i)
            pts=fc.keyframe_points
            pts.add(len(times))
            co[:,1]=col
            pts.foreach_set('co',co.ravel())
            if path=='location' and not hero:
                # The mount's translation has Blender auto handles with keys
                # from 0 through FRAMES+1. Match their end slopes in close
                # formation, including the fractional shutter at 1 and 696.
                for point in pts:
                    point.interpolation='BEZIER'
                    point.handle_left_type=point.handle_right_type='AUTO_CLAMPED'
            else:
                pts.foreach_set('interpolation',np.ones(len(times),dtype=np.int32))
            fc.update()
    rig.animation_data_create()
    rig.animation_data.action=action

# Section tables, rear to front. Position, half breadth, low and high ordinates.
BREAST=((-178,1,-2,2),(-159,18,-11,10),(-131,33,-19,20),
        (-105,41,-29,27),(-76,46,-41,34),(-46,51,-51,41),(-10,56,-57,49),
        (25,57,-54,57),(53,54,-45,66),(79,47.5,-33,78),(99,40,-19,84),
        (115,35,-6,86),(128,31,3,77),(140,23,14,67),(150,13,24,62),(156,3,39,53))
CRANIUM=((-52,.4,-2,2),(-50,10,-13,12),(-46,21,-21,19),(-36,33,-31,28),
         (-21,40,-36,33),(-7,40.6,-37,32.57),(8,39.2,-35.5,31.8),(19,34,-32,30.5),
         (27,28,-30,28),(34,21,-26,22),(39,14,-18,15),(42,3,-9,4))

def make_section(table):
    spline=base.spline(table)
    def sample(y,angle,height=0.):
        w,lo,hi=spline(max(table[0][0],min(y,table[-1][0])))
        return V(((w+height)*sin(angle),y,(lo+hi)*.5+((hi-lo)*.5+height)*cos(angle)))
    return sample
chest=make_section(BREAST)
crown=make_section(CRANIUM)

def chest_weights(p):
    x,y,z=p
    influence=smooth(6,124,y)
    hood=clamp((z-11*smooth(81,134,y)+10+.05*abs(x))/(91-.09*y))
    hood*=1.-.62*smooth(120,156,y)
    return (('body',1-influence),('neck',influence*(1-hood)),('mantle',influence*hood))

def face_tone(p):
    # black malar stripe runs down and back, a slim line to the nape.
    x,y,z=p
    x=abs(x)
    cap=smooth(15,21,z+.25*max(0,-y))*smooth(38,16,y)
    line=3.2+.179*(y-17)+1.22*sin(.079*y)
    width=3.54+8.12*gauss((y-23)/16)+.57*sin(.43*y)
    mask=gauss((z-line)/width)*smooth(-50,-28,y)
    orbit=gauss((y-24)/16.)*gauss((z-5)/14.)*smooth(10,22,x)
    mask=max(mask,1.82*orbit)
    cheekbone=26.2+.35*(z+5)+1.21*sin(.095*z)
    moustache=gauss((y-cheekbone)/(3.23+1.99*gauss((z+11)/19)))*smooth(8,-1,z)*smooth(-35,-26,z)*smooth(15,23,x)
    dark=max(smooth(.21,.68,mask),smooth(.24,.52,moustache))
    ivory=blend(IVORY,rgb('ba9267'),.32*smooth(19,-30,y))
    return blend(blend(ivory,RUST,cap),BLACK,dark)

def body_tone(p):
    x,y,z=p
    grey=blend(SLATE,rgb('a59f98'),smooth(-40,-154,y))
    cheek=smooth(25,98,y)
    nape=smooth(68,127,y)*smooth(53,87,z)
    shoulder=smooth(-6,14,z-4*sin(.09*y)-42*cheek)
    return blend(blend(blend(CREAM,IVORY,.39*cheek),grey,shoulder),rgb('784f3b'),nape)

def core(m,head):
    table,sample=(CRANIUM,crown) if head else (BREAST,chest)
    rows=[]
    for j in range(49):
        y=mix(table[0][0],table[-1][0],j/48)
        row=[]
        w='skull'
        for i in range(64):
            p=sample(y,i*tau/64)
            c=(face_tone if head else body_tone)(p)
            if not head:w=chest_weights(p)
            row.append(m.add(HEAD+p if head else p,times(c,.87),w,(i/64,j/48)))
        rows.append(row)
    m.patch(rows,wrap=True)

def eyespace(side):
    n=V((side*.681,.732,.045)).normalized()
    h=V((side*n.y,-abs(n.x),0)).normalized()
    up=h.cross(n)*side
    eye=HEAD+V((side*24.44,30.4,6.12))
    return eye,h,up,n

def lid_pivot(side):
    a,h,v,n=eyespace(side)
    return a-n*11.7

def eye(m,side):
    """A wet corneal dome, recessed under the supraorbital ledge.
    The aperture is raked. Its inside corner runs into bare yellow lores.
    The iris is round under it, displaced a little towards the bill."""
    o,x,z,n=eyespace(side)
    rng=random.Random(SEED+231*side)
    U=rng.uniform
    cols=64
    def disc(profile,mat):
        rows=[]
        for r,d,col in profile:
            row=[]
            for j in range(cols):
                theta=tau*j/cols
                a,b=cos(theta),sin(theta)
                inner=smooth(.22,.98,-a)
                outer=smooth(7.45,11.5,r)
                span=1+outer*(.18*inner-.048)
                h=r*a*span
                arch=1.-smooth(4.2,8.5,r)*(.127+.129*max(0,b))
                v=r*(arch*b+.236*a*smooth(4.,9.,r))
                v+=outer*(.56*sin(3*theta+.4)-.24*inner)
                dist=d+outer*(.149*sin(5*theta+side)+.29*inner)
                if mat=='eye':
                    # A spherical cornea even where the aperture narrows.
                    dist=4.02-.0465*(h*h+v*v)+.000032*(h*h+v*v)**2
                    rh=h+1.32
                    ir=hypot(rh,v+.21)
                    streak=.48+.24*sin(37*theta+side)+.11*cos(theta*19)+.18*sin(8*theta)
                    pupil=rgb('060509')
                    gold=blend(rgb('231413'),rgb('57341e'),streak)
                    iris=blend(gold,rgb('180f0e'),smooth(-2.5,5.1,v))
                    pigment=blend(pupil,iris,smooth(4.4,5.41,ir)*smooth(8.2,6.9,ir))
                elif mat=='skin':
                    tone=.67+.174*cos(1.78+theta)+.11*sin(3.*theta)
                    pigment=times(col,U(.77,1.23)*tone*(.76+.27*inner+.14*sin(5*theta)))
                else:pigment=col
                p=o+x*h+z*v+dist*n
                row.append(m.add(p,pigment,'skull',(.5+h/32,.5+v/32)))
            rows.append(row)
        m.patch(rows,mat,rev=side<0,wrap=True)

    disc([(r,0,None) for r in (.01,1.55,2.65,3.32,3.83,4.35,4.96,5.48,5.96,6.55,7.10,7.64,8.07,8.56,9.01,9.37,9.96)],'eye')
    # Moist dark margin and the irregular lower orbital ring.
    disc([(8.35,.29,rgb('100c0c')),(8.61,1.7,rgb('241713')),(8.94,1.75,rgb('4b2919')),
          (9.1,1.61,rgb('a2611d')),(9.4,1.62,rgb('e8af37')),(9.91,1.56,rgb('e2a326')),
          (10.52,1.21,rgb('e1b640')),(10.8,.94,rgb('b18745')),(11.3,.47,rgb('935820')),
          (11.97,-.1,rgb('39261b')),(13.4,-1.55,BLACK),(15.35,-5,BLACK)],'skin')
    # Brow starts low at the bridge of the bill and rises toward the temple.
    def shelf(t,v):
        u=mix(-14,16,t)
        h=4.06+2.46*sin(pi*t)+u*.308-2.05*(2*t-1)**4
        depth=2.54+.62*(1-t)-4.9*(2*t-1)**2
        return o+x*u+z*(h+v*11.7)+n*(depth+.68*sin(v*pi*1.78)-7.8*v*v)
    rows=[]
    for j in range(13):
        v=j/12
        row=[]
        for i in range(32):
            t=i/31
            p=shelf(t,v)
            tint=blend(rgb('211817'),BLACK,smooth(0,.48,v))
            tint=blend(tint,rgb('b98755'),smooth(.47,.96,v)*smooth(.01,.69,t))
            row.append(m.add(p,times(tint,U(.58,1.34)),'skull',(t,v)))
        rows.append(row)
    m.patch(rows,'contour',rev=side>0)
    for j in range(219):
        t=U(.021,.948)
        v=U(.019,.92)
        a=shelf(t,v)
        b=shelf(t+U(.03,.117),v-.034)+n*U(.23,.8)
        c=b+(b-a)*U(.51,1.04)-z*U(.03,.64)
        half=z*U(.066,.29)
        col=times(blend(BLACK,EDGE,smooth(.38,.89,v)*smooth(.09,.51,t)),U(.51,1.38))
        def rib(p,r):
            return [m.add(p-half*r,col,'skull'),m.add(p+half*r,col,'skull')]
        m.patch([rib(a,1),rib(b,.85),rib(c,.02)],rev=side<0)
    # A translucent nictitating membrane rotates around the embedded eyeball.
    pivot=lid_pivot(side)
    rows=[]
    for j in range(15):
        v=(j/14-.5)*1.48
        row=[]
        for i in range(18):
            u=-2.53+1.57*i/17+.15*sin(v*2.01)
            p=pivot+(n*cos(u)+x*sin(u))*16.18*cos(v)+z*15.44*sin(v)
            row.append(m.add(p,rgb('a8bfc9' if i==17 else '68828b'),lr(side)+'Lid'))
        rows.append(row)
    m.patch(rows,'lid',rev=side>0)


def bill(m):
    """Curved tomia, cheek commissure, culmen and hook. The nostrils are
    recessed directly in the cere surface, each around a small central peg."""
    rng=random.Random(SEED+71)
    U=rng.uniform
    # Station number, fore distance, half width at flare, shear edge, crown.
    top=((22,23,-9.8,3.4),(27,25.9,-8.1,5.4),(31,23.3,-7.6,8.2),
         (34,20.9,-8.1,10.9),(36.5,18.6,-8.65,11.8),(39.5,16.68,-8.6,11.73),
         (42,14.69,-8.13,10.94),(45,12.73,-7.62,10.1),(47,11.76,-7.48,9.37),
         (49,10.29,-8.15,8.65),(50.5,9.46,-9.46,7.9),(51.8,9.08,-11.01,7.24),
         (53,8.31,-9.64,6.49),(54.9,7.54,-9.22,5.05),(56.5,6.66,-10.38,3.08),
         (58.1,5.78,-12.4,.7),(59.3,4.44,-14.71,-1.95),(60.41,3.84,-17.35,-5.63),
         (61,2.71,-19.74,-10.24),(60.78,1.69,-21.48,-15.37),
         (59.64,.9,-22.41,-19.32),(58.36,.1,-22.94,-22.61))
    bottom=((23,16,-16,-10),(28,22.7,-17.53,-8.15),(32,21.6,-18.75,-7.92),
            (35,18.34,-18.59,-8.51),(38,15.84,-18.33,-8.88),
            (42,13.25,-17.5,-8.22),(45,11.37,-16.91,-7.74),
            (48,10,-16.44,-8.05),(50,8.75,-15.93,-9.49),(52,7.8,-15.1,-11.17),
            (54,6.64,-14.09,-9.72),(56.1,4.25,-13.68,-10.21),(57.5,.46,-12.4,-11.83))
    # Non-monotone last four rings curl back under the tip.
    def section(table):
        return base.spline([(i,*p) for i,p in enumerate(table)])
    upper=section(top)
    lower=section(bottom)
    def upper_pt(v,u):
        y,w,lo,hi=upper(v)
        # The wall steepens to a fine cutting edge. Flared yellow
        # commissures sweep out over the dark line of the gape.
        a,b=sin(u),cos(u)
        q=(.5+.5*b)**(1.5+.42*smooth(53,42,y))
        z=lo+(hi-lo)*q
        x=w*a*(1.-.175*max(0,b)**1.6)
        f=smooth(53,45,y)
        rise=smooth(.15,.8,-b)
        x*=1.-.035*rise*f
        # Bilateral nostrils with a puckered rim. Concentrate the pigment
        # in the deep end, leaving the raised rostral edge in the sun.
        dy=y-42.39
        dz=z-2.51-.16*dy
        r=hypot(dy/1.14,dz*1.12)
        amp=gauss((r-3.02)/.68)*.47-2.85*smooth(2.76,1.27,r)
        x+=amp*math.copysign(1.,x)
        p=V((x,y,z))
        cut=y-.169*z-.51*sin(.62*z)*smooth(6,-6,z)+.31*sin(7.3*u+1.)
        cere=blend(rgb('eabb3b'),rgb('d59925'),.55+.37*sin(u*4+v*.6))
        cere=blend(cere,rgb('ffe072'),.36*gauss((z+4.4)/2.6))
        tone=blend(rgb('b2b9bc'),rgb('7c90a0'),smooth(47.4,54.7,y))
        tone=blend(tone,rgb('434d59'),smooth(51.8,58.4,y+.34*z))
        tone=blend(tone,rgb('1c1c22'),smooth(55.25,61,y-.16*z))
        tone=blend(tone,rgb('adb6af'),.26*gauss((z+7.3)/.82)*smooth(58,53,y))
        # Warm wear along each side of the cutting edge. A few
        # short ridges trail back along the grain of the horn.
        pits=.23*sin(19*u+v*.21)+.11*sin(37*u-v*.49)+.18*sin(9*u+v*.26)
        weather=smooth(46,50,y)*smooth(61,55,y)*smooth(-9,0,z)
        tone=times(tone,1.+.33*pits*weather)
        tone=blend(cere,tone,smooth(45.32,48.17,cut))
        tone=blend(tone,rgb('c98422'),.65*gauss((r-2.56)/.61))
        tone=blend(tone,rgb('241615'),smooth(2.59,1.87,r))
        edge=smooth(-.38,-.77,b)*smooth(58.,54.,y)
        tone=blend(tone,rgb('251815'),edge)
        tone=times(tone,(1.-.23*max(0,b)**4)*U(.916,1.067))
        return p,tone
    rows=[]
    for k in range((len(top)-1)*6+1):
        v=k/6.
        row=[]
        for i in range(104):
            p,c=upper_pt(v,tau*i/104)
            row.append(m.add(p+HEAD,c,'skull',(i/104,v/len(top))))
        rows.append(row)
    m.patch(rows,'horn',wrap=True)
    rows=[]
    for k in range((len(bottom)-1)*3+1):
        y,w,lo,hi=lower(k/3.)
        row=[]
        for i in range(48):
            a=tau*i/48
            v=cos(a)
            p=V((w*sin(a),y,lo+(hi-lo)*(.5+.5*v)**.62))
            c=blend(rgb('dda32b'),rgb('99a59d'),smooth(33,42,y))
            c=blend(c,rgb('495663'),smooth(41,51,y))
            c=blend(c,rgb('24252c'),smooth(49,57,y))
            c=blend(c,rgb('291a17'),smooth(.08,.49,v))
            row.append(m.add(HEAD+p,times(c,U(.87,1.11)),'mandible',(i/48,k/36)))
        rows.append(row)
    m.patch(rows,'horn',wrap=True)

    for side in SIDES:
        # Mouth line turns upwards into the feathers underneath the eye.
        path=((7.2,55,-9.96),(9.1,51.8,-10.99),(10.,49.1,-8.62),
              (12.1,46,-7.98),(14.47,42,-8.66),(17.13,39,-9.08),
              (20.3,35,-8.92),(23.55,31.4,-8.73),(26.4,28.1,-9.54),
              (27.55,26,-10.8))
        def line(path,rads,cols):
            tube(m,[HEAD+flip(side,v) for v in path],rads,cols,'skull','skin',10)
        line(path,[.1,.25,.29,.48,.53,.62,.69,.72,.5,.09],rgb('261814'))
        lip=[(x+.12,y,z+.9) for x,y,z in path[3:]]
        line(lip,[.16,.48,.63,.92,1.12,.81,.12],
             [rgb(h) for h in ('b3ac75','c99949','d3a13b','dda535','e3b846','b38c50','69401f')])
        lip=[(x-1.29,y,z-.82) for x,y,z in path[4:]]
        line(lip,[.11,.32,.41,.61,.55,.09],rgb('ae8243'))
        # A short cone in each nostril.
        p=HEAD+V((side*10.45,42.64,2.51))
        n=V((side*.78,.57,.23)).normalized()
        tube(m,[p-n*.55,p+n*.82,p+n*1.52,p+n*1.93],[1.33,1.11,.73,.11],
             [rgb(h) for h in ('562a17','b27831','cd9232','ebb055')],'skull','skin',16)
        # Bristles at the transition from feathers to cere.
        for i in range(91):
            t=U(.054,1.37)
            v=U(2.89,4.45)
            p,_=upper_pt(v,t)
            a=V((p.x-1.71,p.y-2.1,p.z-.19))
            b=p+V((.7,.49,1.78))
            c=b+V((U(-2.03,.77),U(.8,4.2),U(-1.26,.87)))
            col=blend(BLACK,rgb('905227'),U(.0,.4))
            if i%6==2:col=blend(col,IVORY,U(.3,.91))
            line([a,b,c],[U(.09,.24),U(.06,.17),.008],col)

def feet(m):
    # Tarsus, three folded forward digits, a reversed hallux. Long scutes
    # carry across the dorsal side of each phalanx, broken at the joints.
    rng=random.Random(SEED+390)
    def segment(start,end,r0,r1,n,bone='body'):
        d=(end-start).normalized()
        a=d.cross(AX if abs(d.x)<.75 else AZ).normalized()
        b=d.cross(a)
        def ring(f,r,tint):
            row=[]
            for k in range(12):
                t=tau*k/12
                arch=a*cos(t)+b*sin(t)
                p=start.lerp(end,f)+r*arch
                c=times(tint,rng.uniform(.86,1.09)*(1-.16*max(0,-arch.z)))
                row.append(m.add(p,c,bone,(k/12,f)))
            return row
        rows=[]
        for j in range(n):
            f=j/n
            tint=blend(rgb('c58825'),rgb('f7bc3b'),rng.uniform(.17,.8))
            for v,r,c in ((0,.951,.52),(.19,1.043,.83),(.78,1.028,1.),(.98,.993,.81)):
                g=f+v/n
                rows.append(ring(g,mix(r0,r1,g)*r,times(tint,c)))
        m.patch(rows,'skin',wrap=True)
    def claws(path,size,worn=False):
        # Follow a smooth arc around the pad. The tip grows narrower
        # and turns back toward the foot. Horn wears along its outer ridge.
        dark=rgb('201b1a')
        buff=rgb('725f4c')
        shape=base.spline([(i,*p,r) for i,(p,r) in enumerate(zip(path,(2.57,2.21,1.52,.77,.052)))])
        rows=[]
        up=AX
        for k in range(21):
            t=k*.2
            x,y,z,r=shape(t)
            p=V((x,y,z))
            d=V(shape(min(t+.01,4.))[:3])-V(shape(max(t-.01,0.))[:3])
            d.normalize()
            b=d.cross(up).normalized()
            a=b.cross(d)
            up=a
            row=[]
            for i in range(12):
                u=i*tau/12.
                q=p+(a*(.82*cos(u))+b*sin(u))*size*r
                c=blend(dark,buff,.2+.49*gauss(t/.87)+.11*sin(u))
                if worn:c=blend(c,rgb('b5a58c'),gauss((i-6.3)/.78)*smooth(2.4,3.6,t))
                row.append(m.add(q,c,'body'))
            rows.append(row)
        m.patch(rows,'horn',wrap=True)
    for side in SIDES:
        def at(x,y,z):return flip(side,(x,y,z))
        knee=at(25,-69,-27); ankle=at(21,-86,-31);pad=at(18,-119,-29.5)
        segment(knee,ankle,6.7,5.8,6);segment(ankle,pad,5.9,4.42,13)
        ovoid(m,pad,(6.98,7.43,4.71),rgb('d2912e'),'body','skin')
        for j in range(4):
            if j!=3:
                x=10.5+j*6.25
                y=-140-((0,6,-1)[j])
                z=-27.8+j*.77
                p0=at(14+j*4.31,-116,-30.)
                p1=at(x,-125,-30.55)
                p2=at(x-.44,y+4,z)
                p3=at(x-1.3,y,z-1.55)
                path=[p3,at(x-1.6,y-3,z-2.4),at(x-2,y-4.9,z-4.64),
                      at(x-2.5,y-2.85,z-7.61),at(x-2.5,y+2.5,z-9.38)]
            else:
                p0=at(19,-119,-32);p1=at(23,-115,-35)
                p2=at(24,-108,-35.8);p3=at(24,-104,-36.7)
                path=[p3,at(24,-100,-37),at(24,-97,-39),at(24,-97.8,-41.31),at(24,-101.6,-43.5)]
            segment(p0,p1,3.38,3.08,6)
            segment(p1,p2,3.14,2.88,7)
            segment(p2,p3,3.07,2.55,3)
            for p in (p1,p2,p3):
                ovoid(m,p,(3.,3.06,3.13),rgb('d69929'),'body','skin',10,6)
            claws(path,1.14 if j==1 else 1.,side<0 and j==2)

# Aerodynamic surfaces. Strakes in mm from the shoulder centre.
LEAD=((0,66),(65,59),(118,52),(169,62),(213,72),(249,70),(285,58),(323,39),(363,18))
TRAIL=((0,-142),(96,-140),(165,-133),(215,-124),(266,-113),(310,-94),(356,-43))
DEPTH=((0,31),(53,24),(110,16),(170,13.4),(215,13),(257,10),(305,7),(360,.7))

def wing_z(x,y):
    return 15+11*sin(clamp((y+142)/192)*pi*.86)+5*clamp(y/64)-.034*max(0,x-238)

def width_z(x,y):
    lo,hi=interp(TRAIL,x),interp(LEAD,x)
    t=clamp((y-lo)/(hi-lo))
    return interp(DEPTH,x)*(t**1.6)*sqrt(max(0,1-t))*3.21

def patagium(m,side):
    rows=[]
    for i in range(48):
        x=mix(17,322,i/47)
        row=[]
        lo,hi=interp(TRAIL,x),interp(LEAD,x)
        for j in range(48):
            t=j*tau/48
            y=mix(lo*.265+hi*.735,hi,cos(t))
            z=wing_z(x,y)+(1 if sin(t)>0 else -1)*width_z(x,y)*smooth(-1,-.74,cos(t))*smooth(326,293,x)
            row.append(m.add(flip(side,(x,y,z)),SLATE if sin(t)>0 else CREAM,wingskin(side,x,y)))
        rows.append(row)
    m.patch(rows,'down',rev=side<0,wrap=True)

# The primary point is P9. Each tip has a separate span, chord and quill.
TIPS=((265,-117),(296,-112),(330,-109),(368,-106),(406,-104),
      (444,-99),(477,-92),(506,-80),(SPAN/2,-61),(510,-40))

def remex(m,side,j,kind,start,end,width):
    k=lr(side)
    prim=kind=='primary'
    tail=kind=='tail'
    long=tail or prim
    forward=V((end[0]-start[0],end[1]-start[1],0))
    span=forward.length
    across=AZ.cross(forward).normalized()
    root=V((*start,0))
    n=60 if long else 34
    steps=sorted([i/n for i in range(n)]+[.926,.949,.973,.992,.998,1.])
    # Little gaps converge on the shaft along the angle of a barb.
    notches=[]
    if (prim and j in NICKED) or (tail and j==2):
        t0=R.uniform(.672,.941)
        depth=R.uniform(.148,.391)*(.66 if j in (5,7) else 1)
        notches.append((t0,depth))
        dt=.0023+.0039*depth
        steps=sorted([a for a in steps if abs(a-t0)>dt]+[t0-dt,t0,t0+dt])
    slope=R.uniform(.32,.56)
    curve=R.uniform(2,6) if prim else R.uniform(-4,5)
    value=R.uniform(.82,1.21)
    tilt=R.uniform(-.24,.24)
    def weight(x,y,t):
        if prim:
            if j==0:
                return two(k+'Wrist',k+'P0',.66+.14*t)
            return two(k+'P'+str(j),k+'Quill'+str(j),smooth(.53,.98,t))
        if tail:return k+'T'+str(j)
        if j>=9:
            return two(k+'Wrist',k+'P0',.16*(j-8)*t)

        return wingskin(side,x,y)
    def surface(u,t):
        # The slot retreats along a slanting barb, keeping the quill continuous.
        station=t
        barb_slope=(1.17+tilt)*width/span
        slope_len=(slope if u>0 else 1-slope)*barb_slope
        if prim and j>=6:slope_len=(.25 if u>0 else .75)*barb_slope
        fade=smooth(.08,.38,t)
        gap=0.
        if u<0:
            for a,d in notches:
                gap+=d*gauss((station-a)/.00119)
            u*=1-gap*abs(u)**4
        # Spend a fraction of the remaining length and recompute
        # taper from that station so the vane cannot fold at the tip.
        skew=slope_len*fade*abs(u)
        t+=skew*(1-t)/(1.00001-t+skew)
        # narrowing of the outer leading vane and the subterminal emargination
        peak=.63 if prim else .8
        taper=1-(.13 if prim else .025)*((t-peak)/peak)**2
        taper*=.52+.48*smooth(0,.36,t)
        power=(7.2 if prim else 12)+.85*sin(2.7*j+side)
        taper*=max(.002,1-t**power)**(.47 if not prim else .58)
        # Worn feather margins, and a few lifted ends. The central
        # reinforcing shaft stays in place throughout.
        pock=.5+.5*sin(1.27*j+side)
        taper*=1.+abs(u)**5*(.019*sin(81*t+j*5.7)+.009*sin(172*t+side*13+j))
        if prim and j in ABRADED:
            taper*=1.-.141*abs(u)**4*smooth(.84,.99,t)*(.5+.5*sin(169*t+side*13+j))
        elif not (tail or prim):
            taper*=1.-.162*(u<0)*abs(u)**4*gauss((t-.924-.035*pock)/.014)
        width1=width*(slope if u>0 else 1-slope)
        if prim and j>=6:
            width1=width*(.25 if u>0 else .75)
            if u<0:width1*=1-(.33 if j>=8 else .16)*smooth(.62,.91,t)
        r=u*width1*taper
        p=root+forward*t+across*(r+curve*sin(t*pi))
        x,y=p.x,p.y
        z=wing_z(x,y) if not tail else -1.3-1.04*j-2.1*t+sin(t*pi)*2.1
        z+=.81*(1-u*u)*taper+.56*r/19
        if prim:
            z+=.67*(4.5-j)*(.37+.63*t)
            z-=.91*taper*(u<0)*(u*u)
            z+=.27*sin(t*27+j)*u**4*smooth(1.,.977,t)
            z+=(tilt*1.94*u*t+smooth(.86,.99,t)*u*u*.21*cos(t*51+j))*smooth(1.,.974,t)
            if j in ABRADED: # erosion of the outer half of the tip
                p.x-=side*.29*sin(t*78+j)*smooth(.83,.99,t)*u*smooth(1.,.984,t)
                z+=.39*cos(u*4+j)*smooth(.86,.978,t)*smooth(1.,.984,t)

        elif not tail:z+=.47*(6-j)*(.4+.6*t)
        p.z=z
        return flip(side,p),weight(x,y,t),t
    rows=[]
    for t in steps:
        row=[]
        for u in (-1,-.935,-.67,-.28,-.052,0,.06,.42,.8,.953,1):
            p,w,v=surface(u,t)
            map_x=j%VARIANTS
            map_y=3 if tail else j//VARIANTS if prim else 2
            field_u=u*(.14+.86*max(.002,1.-v**(7.2 if prim else 11.))**.4)
            uv=((map_x+.005+.99*(field_u+1)*.5)/VARIANTS,(map_y+.001+.998*v)/4)
            # Worn pale web survives on the leading edge even near
            # the tip where UVs are crowded back towards the shaft.
            edge=smooth(.902,.984,abs(u))*smooth(.41,.68,v)*smooth(1.,.987,v)
            white=edge*(.51+.176*sin(27.*v+side+6.98*j)+.11*sin(v*54+j))
            if u<0 or tail:white*=.33
            row.append(m.add(p,times((1.+white,1.+white*.8,1.+white*.62),value),w,uv))
        rows.append(row)
    m.patch(rows,'vane',rev=side>0)
    points=[];radii=[];weights=[]
    for l in range(31):
        t=.994*l/30
        p,w,_=surface(0,t)
        points.append(p);weights.append(w)
        radii.append(.063+.815*(1.-t)**.96)
    shaftcolors=[blend(rgb('958272'),rgb('5e564f'),smooth(1,28,i)) for i in range(31)]
    tube(m,points,radii,shaftcolors,weights,'shaft',n=7)

    # Soft, unzipped barb groups in grazing light. Each is attached to a
    # vane along the taper and has the same weights as the neighbouring web.
    if prim or tail:
        rng=random.Random(735+91*j+side+(1376 if prim else 0))
        for sign in (-1,1):
            for n in range(208 if prim else 58):
                t0=rng.uniform(.38,.995)
                w0=sign*rng.uniform(.88,.974)
                length=rng.uniform(.15,.88)
                if n%28==7:length+=rng.uniform(.79,1.61)
                if prim and j in ABRADED and t0>.84:length*=1.33
                a,wa,_=surface(w0,t0)
                t1=min(.999,t0+.014*(1-abs(w0)))
                b,wb,_=surface(sign,t1)
                d=(b-a).normalized()
                b+=d*length
                b.z+=rng.uniform(-.19,.24)
                cross=V((-d.y,d.x,0.))
                r=rng.uniform(.069,.161)
                tint=times(rgb('84786b' if (not tail and sign>0) else '655747'),rng.uniform(.35,1.22))
                m.patch([[m.add(a-r*cross,tint,wa),m.add(a+r*cross,tint,wa)],
                         [m.add(b-.04*r*cross,tint,wb),m.add(b+.04*r*cross,tint,wb)]],'down')

def flight_feathers(m,side):
    for j in range(TERTIALS):
        remex(m,side,j,'tertial',(59+j*12,-29),(32+14*j,-126-j*12),31)
    for j in range(SECONDARIES):
        x=65+16.77*j+R.uniform(-1.,1.)
        y=interp(TRAIL,x)+R.uniform(-2.,2.)
        remex(m,side,j,'secondary',(76+11.4*j,-29+3.8*j),(x,y),32+R.uniform(-2,3))
    for j in range(PRIMARIES):
        remex(m,side,j,'primary',(210+10.5*j,12+3*j),TIPS[j],40-1.1*j+R.uniform(-1,2))

def rectrices(m,side):
    for j in range(RECTRICES//2):
        remex(m,side,j,'tail',(1.2+j*1.9,TBASE),(j*2.8,TBASE-TAIL+.45*j*j),34.2-j*.64)

# Coverts extend over the flight feather bases. Both surfaces wrap at the wrist.

def covert_fringe(m, rows, joints, seed, kind, dorsal):
    """Sparse, loose bundles just at the lip of each contour feather.
    The order of the random stream is independent of the main feather tracts.
    At the leading edge use shorter, finer barbs than on the exposed web."""
    rng=random.Random(SEED+round(seed*451)+83*dorsal)
    U=rng.uniform
    small=kind in ('lesser','median','carpal')
    count=EDGE_BARBS[0 if small else 1]
    for i in range(count):
        y=rng.randrange(6,10) if not small else rng.randrange(8,10)
        x=0 if rng.random()<.5 else 8
        if i%4==0:
            y=10
            x=rng.randrange(1,8)
        x0=x+(1 if x<4 else -1)
        y0=y-1
        end=V(m.v[rows[y][x]])*1000.
        neighbor=V(m.v[rows[y][x0]])*1000.
        rear=V(m.v[rows[y0][x0]])*1000.
        # At the end use a tangent to the inner part of the vane.
        end=end.lerp(neighbor,U(.012,.29))
        tangent=(end-rear).normalized()
        if tangent.length<.9:continue
        d=tangent.cross(AZ).normalized()
        w=joints[y][x]
        hw=U(.092,.212)*(.84 if small else 1.)
        tip=U(.22,1.81)*(.69 if small else 1.)
        col=blend(m.color[rows[y][x]],m.color[rows[y0][x0]],U(.32,.78))
        col=times(col,U(.48,1.11))
        z=U(-.32,.67)*(1 if dorsal else -1)
        def pair(center,r):
            return [m.add(center+a*r*hw*d,col,w) for a in (-1,1)]
        a=end-tangent*U(.38,1.17)
        b=end+tangent*tip+AZ*z
        m.patch([pair(a,1),pair(end,.64),pair(b,.05)],'down',rev=not dorsal)

def covert(m,side,origin,tip,diameter,level,dorsal,kind='lesser',j=0):
    k=lr(side)
    a=V((*origin,0));d=V((*tip,0))-a
    across=AZ.cross(d).normalized()
    sign=1 if dorsal else -1
    is_alula=kind=='alula'
    value=R.uniform(.72,1.29)
    base_col=blend(rgb('52535a'),rgb('534034'),R.uniform(.004,.45))
    accent=sin(.21*origin[0]+.18*origin[1]+j*173.7)
    base_col=times(base_col,1.0+.11*accent)
    if kind=='primary':base_col=blend(base_col,PRIM,.32)
    for_under=R.uniform(.91,1.04)
    seed=1.e-3*sum((t*57.9)%127 for t in (*tip,*origin))+j*1.87+side*6
    ruff=.183*sin(seed*3.6)
    curl=.42*sin(seed*11.7)
    rows=[]
    joints=[]
    for t in (0,.18,.29,.39,.54,.68,.79,.86,.94,.98,1.):
        row=[]
        joint_row=[]
        for u in (-1,-.933,-.67,-.34,0,.33,.66,.933,1):
            order=7.88+.98*accent if kind!='alula' else 9.
            if kind in ('carpal','median'):order=6.2+1.6*accent
            cone=max(.004,1-t**order)**.485
            r=diameter*.5*(.71+.29*sin(pi*t))*cone
            # Blunt outer vane, softer inner vane. Individual edges have
            # short splits where groups of barbs have unzipped.
            r*=1.+abs(u)**5*(.029*sin(t*62.+seed)+.016*sin(t*32.9+seed*7))
            if j%12==3 and u<-.9:r*=1.-.107*gauss((t-.86)/.03)
            if dorsal and abs(u)>.87:
                # A split at the lip runs down to, but not through, a shaft.
                wear=sin(seed*28.34)
                reach=.789 if accent>.17 else .943
                near=1 if wear>.0 else -1
                if u*near>.86:
                    r*=1.-.185*abs(u)**4*gauss((t-reach)/.028)*abs(wear)
                r*=1.+.018*abs(u)*sin(t*32.+8.3*seed)
            taper=abs(u)*t**4*sqrt(max(0.,1-t**8))
            p=a+d*(t-.032*taper+.041*sin(seed+u*4)*taper+.04*accent*u*t*taper)
            p+=across*(r*u*(1+ruff*u)+.087*diameter*sin(pi*t))
            x,y=p.x,p.y
            z=wing_z(x,y)
            relief=.45*level+.98*t+.51*(1-u*u)*sqrt(max(.028,1-t**7))
            relief+=curl*u*(t-.68*t**5)+.156*sin(seed*4+t*3.2)*abs(u)
            if kind=='median':
                relief+=.69*t-.38
            if kind=='carpal':
                relief+=1.12*t-.46+.28*sin(j*1.44)
            if kind=='lesser':
                relief+=.42*t-1.24*smooth(225,282,x)+.38*abs(u)*sin(j*7)
            relief*=smooth(-135,-15,y)*smooth(418,289,x)
            if is_alula:relief+=1.18-.27*t
            if kind=='greater':
                z+=.38*(6-j)*t-.35*smooth(.67,1,t)
                relief-=.19
            if kind=='primary':
                z+=.4*(4.5-j)*t
                relief+=(.28+.59*smooth(2,7,j)*gauss((t-.67)/.31))*smooth(.31,.6,t)
            thickness=width_z(x,y)*smooth(-104,-12,y)*smooth(355,311,x)
            # Draw down the tips onto their own remiges. The compression
            # is greatest at the hinge where a folded panel changes angle.
            if kind=='primary':
                thickness*=1.-(.32 if dorsal else .189)*smooth(.41,1.,t)
                relief+=.59*smooth(.61,.985,t)
            elif kind=='greater':
                thickness*=1.-.29*smooth(.49,.99,t)
            elif is_alula:
                thickness*=1.-.017*t
            if is_alula:
                relief-=3.7*smooth(.37,.03,t)
            elif kind=='carpal':
                relief-=2.77*smooth(.48,0,t)
                relief-=.91*smooth(248,337,x)
            p.z=z+sign*(thickness+relief)
            if is_alula:
                alpha=smooth(.08,.93,t)
                alpha*=.951
                w=tuple((b,v*(1-alpha)) for b,v in wingskin(side,x,y))+((k+'Alula',alpha),)
            elif kind=='carpal':
                slot=smooth(.12,.94,t)*.78
                w=tuple((b,v*(1-slot)) for b,v in wingskin(side,x,y))
                w+=((k+'P'+str(j),slot),)
            elif kind=='primary':
                alpha=smooth(.24,.89,t)
                w=tuple((b,v*(1-alpha)) for b,v in wingskin(side,x,y))
                w+=((k+'P'+str(j),alpha*(.8 if j==0 else 1.)),(k+'Wrist',.2*alpha if j==0 else 0))
            else:
                w=wingskin(side,x,y)
                if kind=='greater' and j>10:
                    slot=(j-10)*.126*t
                    w=((k+'P0',slot),)+tuple((b,v*(1-slot)) for b,v in w)
            if dorsal:
                # A short, worn pale margin, interrupted at the free tips.
                trim=t+.016*sin(seed+u*5)+.008*sin(2.8*seed+u*10)
                rim=max(smooth(.91,1,trim),smooth(.855,.999,abs(u)))
                rim*=(.79 if kind=="carpal" else .96)+.157*accent
                rim*=.69 if kind=='primary' else .78 if kind=='greater' else .65
                rim*=.83+.287*sin(4.2*seed+t*10.+u*5.)
                rim*=.89+.189*sin(8.2*seed+u*8.7+t*5.)
                rim=clamp(rim)
                subterminal=1.-.19*gauss((t-.87)/.075)
                col=blend(times(base_col,subterminal),rgb('c3a985'),rim)
                col=times(col,1.-.14*u+.07*sin(t*15.+seed)*u)
                # Mottled ochre half-bars broken by the rachis. A few
                # weathered feathers have more extensively faded webs.
                faded=smooth(.43,.95,accent)
                fleck=.61+.17*abs(u)+.063*sin(5*seed)+.057*u
                dap=gauss((t-fleck)/(.067+.024*u))
                dap+=.68*gauss((t-fleck+.29)/.078)
                fade=(.093+.126*faded)*(.62-.49*u)
                col=blend(col,rgb('bdac98'),dap*fade*(.79 if kind=='lesser' else 1.))
                if kind in ('primary','greater','alula','carpal'):
                    col=blend(col,rgb('827265'),.11*gauss(u/.15))
                    # Broken interior bars on the larger coverts, fading
                    # almost completely at the leading edge and on the alula.
                    bar=.633+.11*abs(u)+.044*accent
                    band=max(gauss((t-bar)/.055),.76*gauss((t-bar+.29)/.054))
                    scale=.31 if kind=='greater' else .26 if kind=='primary' else .065
                    col=blend(col,rgb('a99981'),scale*band*(.58-.5*u))
            else:
                center=.854-.117*u*u+.019*sin(j*.68)+.056*u*sin(j*.67)
                band1=gauss((t-center)/(.084+.015*accent))
                band2=gauss((t-center+.31)/.092)
                if kind=='lesser':
                    band1=gauss((t-center)/(.103+.016*accent))
                    band2=.78*gauss((t-center+.315+.025*accent)/.086)
                patch=max(band1,band2)*gauss(u/(1.57+.18*accent))
                base_buff=blend(CREAM,IVORY,.43+.27*accent)
                base_buff=times(base_buff,1.08+.11*accent)
                col=blend(base_buff,rgb('2c211a'),clamp(for_under*smooth(.218,.562,patch)))
                if kind=='primary':
                    col=blend(col,UMBER,.19+.42*smooth(0,9,j)*smooth(.45,.93,t))
                if kind=='greater':
                    col=blend(col,rgb('5c422f'),.125)
            web=u*cone
            # Spread the outer barbs towards the rim, including the
            # longest coverts. Each tract exposes a different area.
            uv=(.5+.492*web,min(1.,t+.026*accent*t*(1.-t)))
            row.append(m.add(flip(side,p),times(col,value),w,uv))
            joint_row.append(w)
        rows.append(row)
        joints.append(joint_row)
    m.patch(rows,'contour',rev=dorsal==(side>0))
    covert_fringe(m,rows,joints,seed,kind,dorsal)
    if dorsal and kind in ('primary','greater','alula'):
        # Raise a tapering ridge on the larger coverts. Its pale, solid
        # medulla runs into the brown tip and fades under the barbules.
        points=[];radii=[];tints=[]
        for i,row in enumerate(rows):
            t=i/10.
            seat=.031+.251*smooth(.58,.16,t)
            if is_alula:seat+=.27*smooth(.68,.19,t)
            points.append(V(m.v[row[4]])*1000.-AZ*seat)
            radii.append((.073+.398*(1.-t)**1.15)*(.97+.113*accent))
            c=blend(rgb('a18e77'),rgb('5c5150'),smooth(.21,.98,t))
            tints.append(times(c,(.53+.173*t+.103*accent)*(.75 if is_alula else 1.)))
        tube(m,points,radii,tints,[row[4] for row in joints],'shaft',n=6)

def coverts(m,side):
    for dorsal in (True,False):
        for j in range(GREATER_ROW):
            x=47+14*j+R.uniform(-3,3)
            covert(m,side,(x*.8+28,12),(x,-84+20*j/13+R.uniform(-5,4)),R.uniform(24,29),2.3,dorsal,'greater',j)
        for j in range(PRIMARIES):
            x,y=TIPS[j]
            sx,sy=204+j*9,12+4*j
            reach=.448+.03*sin(.57*j+side)+.015*sin(j*8.85)
            covert(m,side,(sx,sy),(mix(sx,x,reach),mix(sy,y,reach+.031)),R.uniform(22,27.5),2.67,dorsal,'primary',j)
        for level in range(LESSER_ROWS):
            count=22+level
            for j in range(count):
                x=mix(37,272+level*3,j/(count-1))+R.uniform(-3,3)
                lead=interp(LEAD,x)
                y=mix(-47+smooth(200,300,x)*36,lead-9,level/(LESSER_ROWS-1))+R.uniform(-4,4)
                dy=min(lead-y-1,34-level*3)
                flare=smooth(141,287,x)
                dx=(x-124)*.039+R.uniform(-3,3)+11.3*flare
                dy*=1.-.32*flare
                y+=8.25*flare*flare*gauss(level/2)
                tier=3.9+.24*level+.26*sin(.68*j)
                covert(m,side,(x-dx,y+dy),(x+dx*.7,y),R.uniform(16,20.5)-.27*level,tier,dorsal,'lesser',j+14*level)
    for j in range(ALULA_BLADES):
        covert(m,side,(211,48+j*3),(276+j*10,31+j*9),18.42-j*.56,7.0,True,'alula',j)

def intermediate(m,side):
    # A staggered row runs over the greater coverts. It ends at the fold.
    # Two shorter fans ride over the bend of the hand. Each tip shares
    # part of the rotation of the primary it covers.
    rng=random.Random(SEED+127*side)
    U=rng.uniform
    state=R.getstate()
    for j in range(16):
        x=47+j*12.6+U(-3.1,3.1)
        y=-67+.068*x+U(-3,3)
        dx=U(-6,4)+(x-110)*.121
        covert(m,side,(x-dx,y+U(35,45)),(x,y),U(20.9,25.4),3.38,True,'median',j)
    for row in range(3):
        count=12+row
        for j in range(count):
            f=(j+U(-.25,.25))/(count-1)
            tx=217.+f*(119-13*row)-5*row+U(-3.2,3.1)
            ty=-43+f*(48-.5*row)+11.28*row+U(-4.53,4.53)+2.38*sin(6.04*f+row)
            sx=tx-19-31*f+row*4.2+U(-3,3)
            sy=min(ty+29-17*f+U(-2.8,2.8),interp(LEAD,sx)-14.)
            target=min(9,max(0,int(1.+f*8.2)))
            covert(m,side,(sx,sy),(tx,ty),U(16.3,21.63)-.72*row,
                   3.61+row*.61,True,'carpal',target)
    R.setstate(state)

def marginals(m,side):
    """Down and small marginal coverts which turn the leading edge."""
    rng=random.Random(SEED+14*side)
    U=rng.uniform
    for row in range(MARGINAL_ROWS):
        for j in range(MARGINALS_PER_ROW):
            x0=mix(32,291-9*abs(row-2),(j+U(-.41,.44))/(MARGINALS_PER_ROW-1))
            width=U(7.3,11.7)
            t0=mix(-1.36,1.3,row/(MARGINAL_ROWS-1))+U(-.15,.15)
            angle=U(.48,.88)
            offset=U(6.2,14.3)+.03*max(0.,x0-146)
            tint=blend(SLATE,rgb('6b5c52'),rng.uniform(0,.6))
            shade=U(.706,1.14)
            rows=[]
            for v in (0,.33,.56,.77,.94,.999):
                line=[]
                for u in (-1.,-.77,-.32,.33,.88,1.):
                    arc=t0+v*angle+u*width*.027*sqrt(1-v**3)
                    x=x0+v*offset-u*width*.51*sqrt(1.-v**4)
                    hi=interp(LEAD,x)
                    # arcs turn from underside to back
                    y=hi-.6-9.6*arc*arc
                    fade=smooth(311,256,x)
                    thickness=width_z(x,y)*(.75+.25*fade)
                    y+=3.4*fade*gauss(arc/.53)+1.19*v
                    z=wing_z(x,y)+(1 if arc>0 else -1)*(thickness+2.9*fade+v*1.1)*math.tanh(abs(arc)*2.9)
                    color=blend(blend(CREAM,tint,smooth(-1.06,.1,arc)),EDGE,.28*abs(u)**9+.21*v**12)
                    fleck=gauss((v-.65+.087*u*u-.052*sin(j+side))/.135)
                    color=blend(color,UMBER,smooth(-.1,-.98,arc)*fleck*.92)
                    w=wingskin(side,x,y)
                    line.append(m.add(flip(side,(x,y,z)),times(color,shade),w,((u+1)*.5,v)))
                rows.append(line)
            m.patch(rows,'contour',rev=side<0)

def axillaries(m,side):
    """Rows of axillary feathers that continue from the flanks up the arm."""
    rng=random.Random(SEED+136*side)
    U=rng.uniform
    for j in range(AXILLARY_ROWS):
        for i in range(AXILLARY_PATCHES):
            y0=52-7*i+U(-3,3)-2*j
            tint=times(CREAM,U(.75,1.1))
            pitch=U(-.11,.11)
            a0=U(.001,.046)+.101*j
            reach=U(.184,.382)
            width=U(11.3,16.8)
            length=U(18,33)
            rows=[]
            for t in (0,.26,.43,.61,.747,.826,.903,.958,.999):
                row=[]
                for u in (-1,-.87,-.54,0,.54,.87,1):
                    off=u*width*.5*sqrt(1-t**6)
                    y=y0+off-length*t
                    attach=clamp(a0+reach*t+.009*off)
                    # Tangents come off the keel and turn outward.
                    arc=1.97+.15*smooth(-38,53,y)-.335*attach+.082*cos(y*.044)
                    base_pt=chest(y,arc)
                    x=72+2.2*sin(.09*y)
                    outer=V((x,y,wing_z(x,y)-width_z(x,y)+2.2))
                    p=base_pt.lerp(outer,attach)
                    p.z-=(.12+pitch)*sin(pi*attach)+t*.62+.81*(1-u*u)
                    p.x-=2.7*(1-attach)+.37*(1-u*u)*t
                    alpha=.88*smooth(.03,.75,attach)
                    weight=two('body',lr(side)+'Humerus',alpha)
                    spot=gauss((t-.792+.158*u*u+pitch*u)/(.122+attach*.031))
                    tail=smooth(.13,.6,attach)*.74*gauss((t-.435)/.114)
                    dark=clamp((.64+.82*attach)*smooth(.18,.57,spot+tail))
                    dark*=smooth(61,23,y)*smooth(-82,-55,y)
                    col=blend(tint,rgb('352621'),dark)
                    row.append(m.add(flip(side,p),col,weight,((u+1)*.5,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=side<0)

def flyaways(m,side):
    """Four tufts between the wrist scales for the passage beside the lens."""
    rng=random.Random(SEED+83*side)
    U=rng.uniform
    for index,at in enumerate(CARPAL):
        for i in range(BARBS_PER_TUFT):
            colour=times(blend(SLATE,EDGE,U(.014,.68)),U(.61,1.1))
            bone=lr(side)+'Plume'+str(index)
            start=at+V((U(-3,1),U(-1,.5),U(-1.4,1.4)))
            extent=V((U(5.,15.2),U(-.25,3.6),U(-.11,4.)))
            hw=V((0,U(.09,.191),U(.08,.173)))
            rows=[]
            for t in (0,.38,.69,.92,1.):
                p=start+extent*t+V((0,2.6*sin(pi*.83*t),.62*sin(pi*t)))
                strip=hw*(1.-.94*t*t)
                rows.append([m.add(flip(side,p+s*strip),colour,bone) for s in (-1,1)])
            m.patch(rows,'down',rev=side<0)

def inner_coverts(m,side):
    """Long inner coverts bridge from the scapulars to the tertials.
    The rachis follows the arm and the curled lip can catch the wind."""
    rng=random.Random(SEED+7651*side)
    U=rng.uniform
    sc=lr(side)+'Scap'
    for line in range(3):
        for j in range(9):
            x0=32.3+j*7.15+U(-3.,3.)
            y0=-22.-9.5*line+U(-5.,4.)
            width=U(11.3,18.75)
            length=U(39.3,58.6)
            lift=U(.82,2.93)
            reach=U(-1.3,6.7)
            heel=U(.08,.24)
            edge=U(.23,.64)
            offset=U(.63,.75)
            shade=U(.73,1.15)
            tone=blend(SLATE,rgb('695d53'),U(.041,.49))
            rows=[]
            for t in (0,.17,.37,.49,.61,.68,.74,.82,.92,.98,.999):
                row=[]
                for u in (-1.,-.88,-.62,-.29,0,.21,.54,.89,1.):
                    taper=sqrt(1.-t**6)
                    x=x0+t*reach+.5*u*width*taper
                    y=y0-length*t+1.7*u*u*sin(3.05*t)
                    z=wing_z(x,y)+width_z(x,y)*(.946-.36*t**3)
                    z+=-1.95+lift*t+.86*(1.-u*u)+.32*u*sin(7.*t+j)
                    # The fold is transmitted to the free edge over its length.
                    w=smooth(.11,.96,t)*heel
                    bones=tuple((k,v*(1.-w)) for k,v in wingskin(side,x,y))+((sc,w),)
                    band=gauss((t-offset-.11*abs(u))/.076)
                    fade=max(smooth(.887,.997,abs(u)),smooth(.931,.998,t))
                    color=blend(tone,EDGE,fade*edge+band*.223)
                    row.append(m.add(flip(side,(x,y,z)),times(color,shade),bones,(.5+u*.496*taper,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=side>0)


def scapulars(m,side):
    """Shield the junction of back and humerus with long, folding scapulars."""
    rng=random.Random(SEED+99*side)
    U=rng.uniform
    curve=base.spline(BREAST)
    for j in range(SCAP_ROWS):
        for i in range(SCAPS_PER_ROW):
            y0=46-11.5*j+U(-3,3)
            x0=3+8.92*i+U(-3,3)
            length=U(27,57)
            width=U(14.2,22.1)
            if j>6:length*=1.21
            sweep=U(4,14)
            shade=U(.79,1.08)
            rows=[]
            for v in (0,.22,.44,.64,.79,.92,.975,1):
                row=[]
                for u in (-1,-.885,-.51,0,.54,.918,1):
                    x=x0+sweep*v+u*width*.5*sqrt(max(.008,1-v**6))
                    y=y0-length*v
                    wid,lo,hi=curve(y)
                    zc=(lo+hi)*.5+(hi-lo)*.5*sqrt(max(0.,1-(x/wid)**2))
                    zw=wing_z(x,y)+width_z(x,y)+2.6
                    # Return from the shoulder onto the narrower lumbar section. The
                    # inner vanes follow the actual breast profile here.
                    saddle=mix(zc,max(zc,zw),smooth(14,52,x))
                    low=smooth(-50,-110,y)*smooth(73,24,x)
                    z=saddle-1.89+3.41*v+.64*(1-u*u)-6.8*smooth(7,44,y)-low*.49
                    z-=2.1*smooth(46,72,x)*(1.-v)
                    lift=smooth(-11,-82,y)*smooth(38,59,x)*.35 if i>3 else 0.
                    if (j,i) in WIND_LIFT:
                        z+=v**2*(1.42+.52*side)
                        lift+=.44*v*v
                    w=((lr(side)+'Scap',lift),)+tuple((b,t*(1-lift)) for b,t in wingskin(side,x,y))
                    rim=.59*max(smooth(.85,1,abs(u)),smooth(.9,.993,v))
                    col=times(blend(SLATE,EDGE,rim),shade)
                    row.append(m.add(flip(side,(x,y,z)),col,w,((u+1)*.5,v)))
                rows.append(row)
            m.patch(rows,'contour',rev=side>0)


def tracts(m,head):
    """Contours are combed back over a curved breast or skull. Angular combing
    spirals slightly under the auricular patch instead of circling the head."""
    table,sample=(CRANIUM,crown) if head else (BREAST,chest)
    profile=base.spline(table)
    count,spacing=(HEAD_ROWS,3.8) if head else (CHEST_ROWS,8.72)
    rng=random.Random(SEED+(19 if head else 20))
    U=rng.uniform
    for j in range(count):
        y0=mix(40,-38,j/(count-1)) if head else mix(143,-143,j/(count-1))
        w,lo,hi=profile(y0)
        radius=(w+(hi-lo)*.5)*.5
        step=spacing if head else spacing*(1.-.37*smooth(44,123,y0))
        n=max(8,int(tau*radius/step))
        phase=rng.random()
        for i in range(n):
            y=y0+U(-.28,.28)*spacing
            theta=tau*(i+phase+U(-.25,.25))/n
            pt=sample(y,theta)
            x,_,z=pt
            side=1 if x>0 else -1
            if head:
                dst=hypot(y-27,(z-5)*.8)
                if dst<7.3 and abs(x)>14:continue
                length=U(7.4,11.8)*(1+.55*smooth(20,-14,y))
                if z<0:length*=1.19
                if z<-16 and y<12:lift_scale=1.22
                else:lift_scale=1.
                w=U(5.6,7.7)
                curve=(.15*gauss((y-8)/18)*gauss((z+18)/16)-.06*gauss((y+10)/27))*side
                slope=U(-.048,.048)+.122*side*sin(theta*side*.94) + curve
                slope+=.19*side*gauss((y-12)/20)*gauss((z-6)/14)
                # Some nape tips lift clear of the contour in flight.
                lift=U(.28,.87)*lift_scale
                loose=(j,i) in NAPE_TIPS or (j,i-n) in NAPE_TIPS
                height=U(1.4,3.4) if y<-17 and z>14 and i%13==1 else 2.17
                if loose:lift+=height
            else:
                length=U(20,31)
                w=U(13.8,18.2)
                slope=.20*sin(theta)+U(-.13,.13)
                lift=U(.82,1.81)
                if y>48:
                    factor=1-.39*smooth(48,98,y)
                    length*=factor
                    w*=factor
                    lift*=.56
            val=U(.70,1.14)
            edge_tone=U(.3,.68)
            streak=rng.random()
            k=U(-.19,.19)
            scallop=U(0.85,1.08)
            spot_y=U(.718,.853)
            spot_w=U(.32,.62)*(.62 if y>58 else 1.)
            spot_size=U(.72,1.)
            dither=U(-.045,.045)
            def at(u,t,fray=0):
                # A shingled tip emerges, twists and lifts out of the down.
                y1=y-length*(t-.23)+abs(u)*t*dither*length
                tip_width=(.86+.14*sin(t*pi))*max(.004,1-t**5.5)**.56
                a=theta+slope*t+u*tip_width*w/(2*radius)+k*.23*t*t
                oz=lift*((1.37*t-.38)+.28*(1-u*u))+.44*fray
                p=sample(y1,a,oz)
                if head:
                    if y1<-44:p.y-=max(0,-44-y1)*.48
                    near=V((p.x,p.y,p.z))
                    col=face_tone(pt.lerp(near,.53))
                    if z>12 and y<24:
                        # each streak follows the axis of a tiny cap feather
                        col=blend(col,UMBER,gauss(u/.224)*(.77 if streak<.44 else .24))
                    col=blend(col,IVORY,edge_tone*.15*smooth(.87,1.,abs(u)))
                    weight=two('skull',lr(side)+'Nape',.84*smooth(.21,.98,t)) if loose else 'skull'
                    return p+HEAD,times(col,val),weight
                color=body_tone(pt.lerp(p,.7))
                dark=smooth(-10,15,z-42*smooth(25,98,y))
                # Teardrops open from a narrow stem into broken subterminal bars.
                bar_weight=(.48+.52*smooth(97,31,y))*smooth(149,81,y)*smooth(-153,-99,y)
                dot=(gauss((u-k)/(spot_w*scallop))**1.94*gauss((t-spot_y)/.176))
                dot+=.42*gauss((u-k)/.14)*gauss((t-.5)/.25)
                # Tips broaden into interrupted transverse bars from the
                # sides of the crop back towards the leg feathers.
                flare=smooth(88.,33.,y)*smooth(-124.,-68.,y)
                match=gauss((t-.786+.084*u*u-k*.36*u)/(.091+.042*spot_size))
                patch=gauss((u-k)/(.59+.62*spot_w))
                spot=mix(smooth(.087,.31,dot),smooth(.19,.59,match*patch),flare*.88)
                spot*=min(1.,spot_size*1.31)*bar_weight
                if y>44:spot*=.91+.08*sin(8*y)
                if z<11 or (y>52 and z<42):
                    color=blend(color,rgb('281c19'),spot*(1-dark))
                else:
                    edge=max(smooth(.85,1,abs(u)),smooth(.88,1,t))
                    color=blend(color,EDGE,edge_tone*edge*dark)
                return p,times(color,val),chest_weights(p)
            rows=[]
            ts=(0,.42,.73,.92,.995) if head else (0,.28,.56,.72,.83,.927,.995)
            if not head and z<5 and -110<y<70:ts=(0,.28,.51,.66,.74,.807,.872,.936,.995)
            for t in ts:
                row=[]
                for u in (-1,-.68,-.26,0,.32,.72,1):
                    p,c,bone=at(u,t)
                    row.append(m.add(p,c,bone,(.5+.5*u,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=True)
            # Soft split tips and short escaping rictal fibres.
            for fuzz in range(6 if head else 5):
                u=U(-.83,.83)
                t0=U(.49,.77)
                p,c,w0=at(u,t0)
                q,d,w1=at(u+U(-.28,.28),.96,U(.81,2.3))
                off=q-p
                # Silky ventral down is combed flat, shortening the
                # exposed fibres where the wing is brushing past them.
                comb=1. if head else 1.-.77*smooth(105.,66.,y)*smooth(22.,0.,z)
                q+=off*U(.16,.72)*comb
                r=p.lerp(q,.61)
                r.z+=U(-.32,.32)
                half=V((cos(theta),0,-sin(theta)))*(U(.084,.27) if head else U(.14,.4)*(.29+.71*comb))
                c=times(c,U(.58,1.35))
                m.patch([[m.add(p-half,c,w0),m.add(p+half,c,w0)],
                         [m.add(r-half*.63,c,w1),m.add(r+half*.63,c,w1)],
                         [m.add(q-half*.04,d,w1),m.add(q+half*.04,d,w1)]],'down',rev=True)


def saddle(m):
    """Short interscapular feathers over the seam between the shoulders.
    Each tract is rooted on the spine, with a few wind-lifted tips."""
    rng=random.Random(SEED+283)
    U=rng.uniform
    table=base.spline(BREAST)
    for j in range(10):
        for i in range(7):
            front=34.-10.9*j+U(-2.32,2.32)
            reach=U(26.7,41.3)*(1.-.11*smooth(-36.,-72.,front))
            width=U(12.1,16.6)
            dx=(i-3.)*2.3+U(-3,3.)
            x0=(i-3.)*6.55+U(-2.09,2.09)
            lift=U(3.,5.)*(1.+.45*smooth(-1,-40,front))
            value=U(.79,1.21)
            cast=U(.018,.39)
            flare=U(.19,.58)
            shift=U(.092,.19)
            tinge=U(.11,.32)
            rows=[]
            for t in (0,.21,.39,.61,.74,.85,.93,.976,.998):
                row=[]
                for u in (-1,-.92,-.71,-.47,0,.36,.78,.921,1):
                    r=width*.5*sqrt(1.-t**5)
                    x=x0+t*dx+r*u
                    y=front-t*reach+.81*sin(u*6.+j)*t
                    w,lo,hi=table(y)
                    zc=(lo+hi)*.5+(hi-lo)*.5*sqrt(max(.001,1.-(x/w)**2))
                    z=zc-1.5+lift*t+.72*(1.-u*u)+.37*sin(i*4.92+u*1.51+t)
                    rim=max(smooth(.84,1,abs(u)),smooth(.89,1,t))
                    tone=blend(rgb('555458'),UMBER,cast)
                    tone=blend(tone,rgb('9e968c'),.7*smooth(-63,-107,y))
                    marks=gauss((t-.67-shift*abs(u))/.084)
                    c=blend(tone,rgb('baa688'),flare*rim+tinge*marks)
                    p=V((x,y,z))
                    row.append(m.add(p,times(c,value),chest_weights(p),(.5+u*r/width,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=True)


def uppertail(m):
    """Pale, barred rump overlapping the inner ends of the fanning rectrices.
    Each row overlaps the roots of the next and turns underneath to the vent."""
    rng=random.Random(SEED+1207)
    U=rng.uniform
    for j in range(RUMP_ROWS):
        y0=-64-10.8*j
        for i in range(RUMP_PATCHES):
            a0=tau*(i+U(-.21,.21)+.49*(j%2))/RUMP_PATCHES
            y=y0+U(-3,3)
            width=U(.23,.37)
            length=U(28.5,43)
            accent=U(.82,1.19)
            shift=U(-.04,.043)
            tremor=U(.02,.05)
            rows=[]
            for t in (0.,.35,.492,.586,.683,.756,.827,.921,.965,.997):
                row=[]
                for u in (-1,-.87,-.57,0,.48,.88,1):
                    a=a0+u*width*sqrt(1-t**6)+.05*t
                    b=y-length*t
                    dorsal=cos(a)>0
                    # Leave thin overlap at the seam with the prior feather row.
                    off=-1.14+4.8*t+1.2*(1-u*u)+.56*sin(5*a0+u)
                    crest=chest(max(-156,b),a,off)
                    if b<-156:crest.y=b
                    p=crest.copy()
                    open_tip=smooth(-90,-171,b)
                    p.x+=sin(a)*3.13*open_tip
                    p.z*=1.-.50*smooth(-142,-178,b)
                    p.z-=.29*open_tip
                    grey=blend(rgb('646064'),rgb('a29f9a'),open_tip*.83)
                    under=blend(CREAM,rgb('d7c6ad'),open_tip)
                    ground=blend(under,grey,smooth(-.36,.16,cos(a)))
                    band=.817+.032*sin(a*3.)-.124*u*u+shift+tremor*u
                    blot=max(gauss((t-band)/.07),.71*gauss((t-band+.345)/.08))
                    bar=smooth(.13,.75,blot)*(.84 if dorsal else .72)
                    color=blend(ground,rgb('302a29'),bar)
                    color=blend(color,rgb('e2cfb5'),.28*max(smooth(.81,1,abs(u)),smooth(.92,1,t)))
                    weight=.41*open_tip*t
                    side=lr(p.x)
                    bone=two('body',side+'T'+str(int(abs(sin(a0))*4)),weight)
                    row.append(m.add(p,times(color,accent),bone,(.5+.5*u,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=True)

def crop_streaks(m):
    """Short crop markings. They get larger, farther apart and darker
    below the shoulder. Each streak is on one curved, overlapping plume."""
    rng=random.Random(SEED+3211)
    U=rng.uniform
    for side in SIDES:
        for j in range(8):
            for i in range(14):
                y0=128-j*8.6+U(-2.7,2.7)
                arc=1.39+.107*i+U(-.048,.048)
                if y0>110 and arc<1.72:continue
                length=U(12.43,21.3)
                width=U(.081,.154)
                lean=U(.052,.16)
                lift=U(1.05,1.95)
                tilt=U(-.19,.19)
                shade=U(.8,1.09)
                stout=U(.36,.618)
                weight=U(.44,.91) if i%3 else U(.29,.61)
                if rng.random()<.23:weight*=.16
                if i%4==1 and j==3:weight=.98
                tone=blend(IVORY,rgb('d5bb94'),U(.14,.47))
                stem=U(.66,.81)
                rows=[]
                for t in (0,.21,.39,.51,.63,.74,.84,.93,.978,.999):
                    row=[]
                    for u in (-1.,-.79,-.49,-.18,.0,.21,.49,.75,1.):
                        a=side*(arc+lean*t+width*u*sqrt(1.-t**5))
                        y=y0-length*(t+.02*abs(u)*sin(j))
                        h=lift*(1.13*t-.35+.39*(1.-u*u))
                        p=chest(y,a,h)
                        # Dark line starts narrow and branches to the sides.
                        q=u+tilt*(t*1.9-.79)
                        pigment=gauss(q/stout)*gauss((t-stem)/.172)
                        pigment+=.58*gauss(q/.271)*gauss((t-.52)/.26)
                        pigment*=smooth(130,95,y0)*smooth(45,19,p.z)
                        mark=smooth(.065,.55,pigment)*weight
                        c=blend(tone,rgb('443433'),mark)
                        c=times(c,shade*(.90+.17*t-.12*abs(u)))
                        row.append(m.add(p,c,chest_weights(p),(.5+.5*u,t)))
                    rows.append(row)
                m.patch(rows,'contour',rev=side>0)


def supercilium(m):
    """Pencilled crown and a few disordered barb ends over the eyebrow."""
    rng=random.Random(SEED+7317)
    U=rng.uniform
    for side in SIDES:
        for j in range(425):
            y0=U(13.,39.)
            a=side*U(.012,1.054)
            pt=crown(y0,a)
            if pt.z<10.:continue
            hue=U(.15,.81)
            width=U(.004,.017)
            length=U(4.2,11.7)
            tilt=U(.005,.097)*side
            height=U(1.,2.07)
            if j%5==1:
                c=times(blend(rgb('70472d'),UMBER,hue),U(.52,1.23))
            else:
                base=blend(rgb('c57c42'),rgb('e0bf8c'),hue)
                c=times(blend(base,IVORY,smooth(19,38,y0)*.9),U(.76,1.23))
            rows=[]
            for t in (0,.36,.71,1.):
                row=[]
                for u in (-1.,1.):
                    arc=a+tilt*t+u*width*(1.-t*t*.92)
                    p=crown(y0-t*length,arc,height*(1.-(1.-t)**3)-.24)
                    row.append(m.add(HEAD+p,c,'skull'))
                rows.append(row)
            m.patch(rows,'down',rev=True)

def collar(m):
    """Soft down running under the corners of the gape into the throat.
    The longest tips drop away from the head and follow the neck on a turn."""
    rng=random.Random(SEED+812)
    U=rng.uniform
    for side in SIDES:
        # The cream throat widens below the corner of the bill. A few
        # charcoal lancets follow the malar stripe over its pale border.
        for j in range(7):
            for i in range(12):
                a=mix(1.79,3.17,(i+U(-.35,.35))/11)
                y=33.7-4.4*j+U(-1.8,1.66)-4.34*max(0.,2.57-a)
                pt=crown(y,side*a)
                if pt.z>-10.9:continue
                length=U(10.6,18.6)
                depth=U(1.26,2.85)+smooth(2.12,2.94,a)*U(.77,2.29)
                w=U(.079,.144)
                curve=U(.013,.094)
                reach=U(.57,.91)
                lift=U(.47,1.71)
                spot=U(.19,.56)
                dark=U(.09,.29)
                color=face_tone(pt)
                tone=U(.79,1.12)
                rows=[]
                for t in (0,.21,.47,.66,.78,.92,.998):
                    row=[]
                    for u in (-1.,-.68,-.15,.42,.79,1.):
                        arc=a+u*w*sqrt(1-t**4)+curve*t
                        p=crown(y-t*length*reach,side*arc,-.46+lift*(t*1.48+.23*(1-u*u)))
                        p.z-=depth*t*t
                        p.x-=side*3.8*t*t
                        # The blend is shallow so the filaments curve under,
                        # without sucking the centre of the jaw into the neck.
                        weight=two('skull','neck',.063*t*t)
                        c=blend(color,rgb('decdb0'),.47*smooth(.38,.98,t))
                        mark=gauss((u+.18)/spot)*smooth(.17,.51,t)*smooth(.97,.67,t)
                        c=times(c,(1.-dark*mark)*tone*(1.-.16*u*u))
                        row.append(m.add(HEAD+p,c,weight,((1+u)*.5,t)))
                    rows.append(row)
                m.patch(rows,'contour',rev=side>0)

def lores(m,side):
    """Tufts from the nasal bridge comb back over the brow."""
    rng=random.Random(SEED+80*side)
    U=rng.uniform
    # Taper toward the eye corner. Follow the double curve across the lid.
    o,x,z,n=eyespace(side)
    for i in range(420):
        u=U(-15.2,7.57)
        k=U(.03,1.)
        h=7.17+u*.28+8.6*k
        a=o+x*u+z*h+n*(1.79-5.68*k*k-5.*((u-2)/15)**2)
        b=o+x*(u+U(1.07,4.57))+z*(h+U(-.1,1.73))+n*(3.32-5.9*k*k-4.65*((u-1)/15)**2)
        c=b+(b-a)*U(.31,.91)+z*U(-.75,1.11)-n*.84
        w=z*U(.058,.195)+n*.055
        if (u<0 and k>.51+.012*u) or k>.79:
            col=blend(rgb('bd854e'),IVORY,U(.08,.57))
        else:col=blend(BLACK,UMBER,U(.03,.58))
        if i%8==2:col=blend(BLACK,UMBER,U(.3,.6))
        col=times(col,U(.53,1.04))
        m.patch([[m.add(p+w*s*r,col,'skull') for s in (-1,1)]
                 for p,r in ((a,1),(b,.79),(c,.04))],'down',rev=side<0)
    # Bridge between nostril and inner orbit, tapering into short rictal down.
    path=((13.5,42.,-4.8),(16.7,39.,-4.6),(19.8,36.,-4.4),
          (22.2,33.,-4.36),(24.7,30.3,-4.9),(27.7,27,-5.68))
    rows=[]
    for j in range(10):
        q=j/9
        row=[]
        for i,(X,Y,Z) in enumerate(path):
            P=V((X,Y,Z))+V((-1.33*q+.49*sin(q*pi),.11+.17*sin(pi*q),-3.6+6.8*q))
            p=HEAD+flip(side,P)
            c=blend(rgb('966120'),rgb('e9b044'),.49+.4*sin(5*q))
            c=blend(c,rgb('4d341d'),smooth(1.4,5.1,i))
            row.append(m.add(p,times(c,U(.64,1.07)),'skull'))
        rows.append(row)
    m.patch(rows,'skin',rev=side>0)
    for i in range(117):
        y=U(28.77,38.84)
        x=23.7-.92*(y-31)
        a=V((x-1.44,y,U(-10.82,-5.04)))
        b=a+V((2.16,0.,.86))
        c=b+V((-2.1,3.6,1.91))*U(.39,1.05)
        c.z+=U(-1.04,.4)
        w=AZ*U(.074,.209)
        col=times(blend(BLACK,rgb('b68957'),U(.02,.64)),U(.46,1.03))
        m.patch([[m.add(HEAD+flip(side,p+s*w*r),col,'skull') for s in (-1,1)]
                 for p,r in ((a,1),(b,.77),(c,.021))],'down',rev=side>0)

def throat(m):
    """Short down amongst the longer lanceolate feathers. Pigment dissolves
    into the underside of the malar line in the two turning poses."""
    rng=random.Random(SEED+190)
    U=rng.uniform
    for side in SIDES:
        for i in range(CHIN_FILAMENTS):
            y=U(6,31)
            a=U(2.08,pi)
            origin=crown(y,side*a)
            if origin.z>-13:continue
            dist=U(8,22)
            width=U(.18,1.46)
            rise=U(.54,1.6)
            lean=U(.27,.61)
            c=times(face_tone(origin),U(.67,1.26))
            # Throat tips trail down into the crop, rotating more slowly than
            # the cheek feathers at their roots.
            rows=[]
            for t in (0.,.39,.73,1.):
                row=[]
                for sign in (-1,1):
                    angle=a+width/32*sign*(1-.966*t*t)
                    p=crown(y-dist*t,side*angle,-.67+rise*sin(2.57*t))
                    p.z-=dist*t*t*lean
                    p.x-=side*2.23*t*t
                    tint=blend(c,IVORY,.32*t)
                    row.append(m.add(HEAD+p,tint,two('skull','neck',.117*t*t),((1+sign)*.5,t)))
                rows.append(row)
            m.patch(rows,'down',rev=side>0)


def filoplumes(m):
    rng=random.Random(SEED+124)
    U=rng.uniform
    for side in SIDES:
        for i in range(THROAT_FILAMENTS):
            y=U(43,145)
            a=U(1.01,3.14)
            root=chest(y,side*a)
            length=U(4.1,11.8)
            drift=U(-.014,.131)
            radius=U(.056,.217)
            h=U(.49,1.33)
            tone=body_tone(root)
            if i%13==3 and root.z<33:
                tone=blend(tone,UMBER,U(.38,.71))
            c=times(tone,U(.65,1.26))
            rows=[]
            for t in (0,.57,1.):
                angle=side*(a+drift*t)
                p=chest(y-length*t,angle,h*(.12+1.54*t-.48*t*t))
                v=V((side*cos(angle),0,-side*sin(angle)))*radius*(1.-.985*t*t)
                w=chest_weights(p)
                rows.append([m.add(p-v,c,w),m.add(p+v,c,w)])
            m.patch(rows,'down',rev=side>0)

def gorget(m):
    """Short lancet feathers following the throat into the flanks.
    The malar patch tapers to a point between these at each side."""
    rng=random.Random(SEED+54)
    U=rng.uniform
    for side in SIDES:
        for i in range(GORGET_PATCHES):
            # Tapered outer filaments combed into the mantle.
            a=U(1.09,3.14)
            y=U(-24,15)
            pt=crown(y,side*a)
            if pt.y>4 and pt.z>-8:continue
            color=times(face_tone(pt),U(.71,1.12))
            w=U(.025,.09)
            length=U(13,23)
            # tangent to the underside of the head
            d=V((side*sin(a)*.11,-.89,-.43))
            d.x+=side*U(-.11,.074)
            d.z+=U(-.14,.12)
            height=U(.69,2.32)
            fall=U(.72,1.31)
            rows=[]
            for t in (0,.39,.7,.91,1.):
                row=[]
                for u in (-1,0,1):
                    s=a+u*w*(1-.997*t**3)+.135*t
                    p=crown(y,side*s,-.42)
                    n=V((side*sin(s),0,cos(s)))
                    p+=d*(t*length)+height*sin(t*2.8)*n
                    p.x-=side*t*t*(1.57+fall)
                    p.z-=3.41*t*t
                    wgt=two('skull','neck',.069*t*t)
                    col=times(color,1.-.153*abs(u))
                    row.append(m.add(HEAD+p,col,wgt,(.5+u*.5,t)))
                rows.append(row)
            m.patch(rows,'contour',rev=side>0)

def whiskers(m):
    """Rictal and auricular tufts. The malar and postocular lines break into
    short individual shafts that curl into a pale whorl behind each cheek."""
    rng=random.Random(SEED+148)
    U=rng.uniform
    for side in SIDES:
        for i in range(CROWN_FILAMENTS):
            band=rng.random()
            if band<.5:
                y=U(-30,27)
                a=U(.16,1.32)
            elif band<.83:
                y=U(-33,19)
                a=U(1.18,2.69)
            else:
                y=U(22,39)
                a=U(.08,2.75)
            pt=crown(y,side*a)
            if hypot((y-27)*1.15,pt.z-5.3)<10.53 and abs(pt.x)>14:continue
            if y>28 and abs(pt.z+2)<13 and abs(pt.x)<14:continue
            height=U(.43,1.2)
            length=U(2.83,7.7) if y<22 else U(2,4)
            spiral=.081+.19*gauss((pt.z+5)/16)*gauss((y+8)/16)-.15*gauss((pt.z+23)/14)*gauss((y-5)/17)
            tilt=U(-.056,.097)+spiral
            normal=V((cos(a)*side,0,-sin(a)))
            w=normal*U(.055,.19)
            tint=times(face_tone(pt),U(.48,1.43))
            if pt.z>17 and y<14 and i%7==1:tint=times(UMBER,U(.48,.91))
            elif i%18==1:tint=blend(tint,IVORY,.39)
            rows=[]
            for t in (0,.53,1.):
                p=crown(y-t*length,side*(a+t*tilt),height*(.4+1.7*t-t*t))
                q=HEAD+p
                row=[m.add(q+w*s*(1.01-t*t),tint,'skull') for s in (-1,1)]
                rows.append(row)
            m.patch(rows,'down',rev=side>0)


def sculpture(coll,rig):
    objects=[]
    def skin(label,fn):
        m=Skin(label)
        fn(m)
        objects.append(m.finish(coll,rig))
    def face(m):
        core(m,True)
        for side in SIDES:eye(m,side)
        bill(m)
        tracts(m,True)
        gorget(m)
        throat(m)
        collar(m)
        for side in SIDES:lores(m,side)
        supercilium(m)
        whiskers(m)
        m.v=[tuple(skull_size(V(p)*1000)*.001) for p in m.v]
    def body(m):
        core(m,False)
        feet(m)
        tracts(m,False)
        saddle(m)
        uppertail(m)
        crop_streaks(m)
        filoplumes(m)
    skin('Face',face)
    skin('Breast',body)
    def tail(m):
        for side in SIDES:rectrices(m,side)
    skin('Fan',tail)
    for side in SIDES:
        k=lr(side)
        def arm(m):
            patagium(m,side)
            coverts(m,side)
            intermediate(m,side)
            marginals(m,side)
            scapulars(m,side)
            inner_coverts(m,side)
            flyaways(m,side)
            axillaries(m,side)
        skin(k+'_Covert',arm)
        skin(k+'_Remiges',lambda m:flight_feathers(m,side))
    return objects

def build():
    """Create two linked sculptures and their independent baked flights."""
    global R
    R=random.Random(SEED)
    coll=bpy.data.collections.new('FALCON')
    bpy.context.scene.collection.children.link(coll)
    pigments()
    leader=make_rig(coll)
    meshes=sculpture(coll,leader)
    wing=bpy.data.objects.new(PFX+'Wing_Flight',leader.data)
    coll.objects.link(wing)
    wing.rotation_mode='QUATERNION'
    for m in meshes:
        other=m.copy()
        other.name=m.name.replace('Leader','Wing')
        other.parent=wing
        other.modifiers['Flight'].object=wing
        coll.objects.link(other)
    animate(leader,True)
    animate(wing,False)
    print('Lanner skin - %d unique faces'%sum(len(m.data.polygons) for m in meshes))
