"""BAY | the old visitors' side. All lengths in metres. Shoot from -Y.
Builds as a handful of static assemblies and one keyed, UV-printed pennant.

Geometry entry points are listed in build() at the foot of the file.
Shared dimensions and the shutter handles come from base. Assemblies keep
their own material/UV coordinates. World placements are applied by Batch.finish.
For a look change start at surfaces(), door_paint(), case_skin() or banner_print().
For motion use GUSTS and GUST_GAIN. The tears, hem and loose threads deform
together in flutter(), with no callbacks or driver code in the saved scene.
"""
import math, random, os
from math import sin, cos, pi, radians, exp
from mathutils import Vector as V, Matrix
import bpy
import numpy as np
import base as B
import assets, supplied

SEED = 8360
# Bank, row and slat index, all zero-based, front slat first.
REPAIRS = ((0,2,0),(1,3,0))
WARP = (0,1,0)

N_FRAMES = 4                # per bank
N_STEPS = 5
N_TABS = 8
N_LINKS = 3                # per short chain
N_SLOTS = 6                # per pressed louvre
N_SLATS = 3                # per seat
N_HINGES = 3                # per leaf
HINGE_Z = (.408,1.476,2.438)
LEAKS = ((-.885,.192,1.115),(.453,.117,.915))  # x, half-width and run

N_CASES = 5
# Metres from B.CRATES. Flat lids carry the stack, no supports between layers.
CASE_SIZE = (.533,.444,.302)
# Centre offsets x/y, stack level and azimuth in degrees.
CASE_POSES = ((-.325,-.057,0,5.8),(.340,.082,0,-14.9),
              (-.334,.027,1,170.4),(.314,-.022,1,7.8),
              (-.171,-.007,2,25.3))
CASE_COLOURS = ((73,73,54),(83,95,88),(79,87,78),(101,99,71),(65,81,63))

CLOTH_GRID = (116,198)
# Each split has its own bias across the warp (in units of its half-width).
TEARS = ((-.802,3.262,.038,.164,.53),(.793,1.94,.047,.037,-.47),
         (.157,4.103,.032,.079,-1.13))
# Gust centre in story seconds, duration scale, signed strength.
GUST_GAIN = .732
GUSTS = ((.84,.52,.80),(3.98,.48,-.74),(5.89,.34,.92),(7.87,.48,-.84),
         (10.19,.56,1.),(12.68,.39,-.94),(14.05,.42,1.07),(15.32,.34,-.56),
         (16.83,.52,1.),(18.53,.43,-.88))

BROOM_WIDTH = .556
TUFTS = (33,5)
BROOM_TURN = -12.

# The back clears TEAL at the service. Allow for all four splayed feet when
# changing the turn. The near corner has only 26 mm to spare at the boundary.
CHAIR = (7.74, 9.19, 0.)
CHAIR_TURN = -93
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
P = 'BAY_'
M = {}

# Pieces that share a fixed use / attachment are collected into a local mesh.
class Batch:
    def __init__(self,name):
        self.name = P + name
        self.v,self.f,self.m,self.s = [],[],[],[]
        self.mats = {}
    def face(self,inds,m,smooth=False):
        self.f.append(inds)
        self.m.append(self.mats.setdefault(m,len(self.mats)))
        self.s.append(smooth)
    def rings(self,rings,m,smooth=False,caps=True):
        # Join CCW rings viewed from the positive extrusion axis
        i = len(self.v)
        n = len(rings[0])
        for j,row in enumerate(rings):
            k = i + j*n
            self.v.extend(row)
            if j:
                for a in range(n):
                    b = (a+1)%n
                    self.face((k-n+a,k-n+b,k+b,k+a),m,smooth)
        if caps:
            self.face(tuple(range(i+n-1,i-1,-1)),m)
            self.face(tuple(range(k,k+n)),m)
    def box(self,c,d,m,rot=None):
        c = V(c)
        x,y,z = X*(d[0]/2),Y*(d[1]/2),Z*(d[2]/2)
        if rot is not None:
            x,y,z = rot@x,rot@y,rot@z
        self.rings([[c+h+l for l in (-x-y,x-y,x+y,-x+y)] for h in (-z,z)],m)
    def rail(self,a,b,w,h,m):
        v = V(b)-V(a)
        self.box((V(a)+V(b))/2,(w,h,v.length),m,v.to_track_quat('Z','Y'))
    def tube(self,path,r,m,n=10,smooth=True):
        path = list(map(V,path))
        rings = []
        u = None
        for j,c in enumerate(path):
            t = (path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            if u is None: u = Y if abs(t.y)<.91 else X
            v = t.cross(u).normalized()
            u = v.cross(t)
            a = r[j] if isinstance(r,(list,tuple)) else r
            rings.append([c+a*(u*cos(2*pi*i/n)+v*sin(2*pi*i/n)) for i in range(n)])
        self.rings(rings,m,smooth)
    def rod(self,a,b,r,m,n=10):
        self.tube([a,b],r,m,n)
    def finish(self,bevel=0,segments=1,c=(0,0,0),turn=0):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for key in self.mats: mesh.materials.append(M[key])
        mesh.polygons.foreach_set('material_index',self.m)
        mesh.polygons.foreach_set('use_smooth',self.s)
        mesh.update()
        ob = bpy.data.objects.new(self.name,mesh)
        B.collection('BAY').objects.link(ob)
        ob.location = c
        ob.rotation_euler.z = radians(turn)
        if bevel:
            mod = ob.modifiers.new(P+'edge','BEVEL')
            mod.width,mod.segments = bevel,segments
            mod.limit_method = 'ANGLE'
            mod.angle_limit = .72
            mod.harden_normals = True
        return ob

# Surface library
def rgb(h):
    def lin(x):
        v = x / 255.
        return v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4
    return tuple(lin(x) for x in bytes.fromhex(h)) + (1.,)

def surface(key,h,rough,metal=0):
    m = bpy.data.materials.new(P+key)
    M[key] = m
    m.use_nodes = True
    m.diffuse_color = rgb(h)
    s = m.node_tree.nodes.get('Principled BSDF')
    s.inputs['Base Color'].default_value = rgb(h)
    s.inputs['Metallic'].default_value = metal
    s.inputs['Roughness'].default_value = rough
    return m

def paint_grain():
    """Backup for the supplied finish, also used on the replacement timbers."""
    m=surface('Ash','645d53',.62)
    plank_nodes(m)
    chair_finish()
    return m

def peeling(name):
    """Use the single supplied patch as solid wood, its opacity as paint loss.
    A different strip of the image is cut for each board, with a slow drift of
    grain along its length to keep the same knot from falling on each end.
    """
    m=surface('Ash','655e56',.64)
    plank_nodes(m,name)
    chair_finish(name)
    return m

def plank_nodes(m,name=None,new=False):
    nt=m.node_tree
    s=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1800,70)
    tc=uv.outputs['UV']
    location=vec_node(nt,uv.outputs['Object'],(1.2,17,22),(.37,1.76,2.65))
    wood=noise(nt,location,7.1,3,(-1077,614))
    tone=ramp_node(nt,wood,.282,.718,.42,1.51,(-809,489))
    stock=mix(nt,1.,tuple(s.inputs['Base Color'].default_value),tone,'MULTIPLY',(-565,553))
    if name:
        def read(k,dy):
            i=nt.nodes.new('ShaderNodeTexImage')
            i.image=source_image(name,k)
            i.location=(-1173,dy)
            feed(nt,tc,i.inputs['Vector'])
            return i.outputs[0]
        coat=read('color',157)
        texture=read('disp',-383)
        gloss=read('rough',-796)
        stock=mix(nt,.48,stock,coat,'MIX',(-302,437))
        b=mix(nt,.62,texture,wood,xy=(-418,-637))
        r=ramp_node(nt,gloss,.25,.96,.31,.82,(-422,-1028))
    else:
        b=wood
        r=ramp_node(nt,wood,.27,.73,.45,.73,(-494,-768))
    if new:
        # The replacement stock is unpainted. A few raised strands lost
        # their varnish, cutting through a broad, lighter band of sapwood.
        coords=vec_node(nt,uv.outputs['Object'],(2.8,21,41),(.31,1.21,.021),(-1400,-690))
        sliver=noise(nt,coords,2.76,3,(-1031,-602))
        ash=ramp_node(nt,sliver,.315,.674,.49,1.41,(-681,-355))
        stock=mix(nt,1.,stock,ash,'MULTIPLY',(-232,697))
        b=mix(nt,.51,wood,sliver,xy=(-517,-652))
    # Per-vertex treatment where the grain opens and the screw has wept.
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=P+'Endgrain'
    attr.location=(-472,-144)
    # Surface lost to repeated cleaning, with islands of an older, chalkier
    # coat on sheltered parts of the arris. Use the cutout as a mask.
    if not new and name:
        flakes=read('opacity',-1353)
        patches=noise(nt,uv.outputs['Object'],5.7,3,(-1034,-1548))
        oxide=value(nt,'ADD',patches,value(nt,'MULTIPLY',flakes,.74,(-765,-1284)),
                    (-493,-1270))
        dry=ramp_node(nt,oxide,.814,1.19,.0,.75,(-256,-1307))
        stock=mix(nt,dry,stock,rgb('9e9781'),xy=(-144,666))
        r=mix(nt,dry,r,(.82,.82,.82,1),xy=(-109,-1059))
    stock=mix(nt,1.,stock,attr.outputs['Color'],'MULTIPLY',(-28,251))
    feed(nt,stock,s.inputs['Base Color'])
    feed(nt,r,s.inputs['Roughness'])
    relief(nt,s,b,.44 if new else .77,.57)
    s.location=(221,152)
    nt.nodes['Material Output'].location=(606,154)

def chair_finish(name=None):
    m=M['Pale']
    nt=m.node_tree
    s=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1790,-189)
    t=vec_node(nt,uv.outputs['Object'],(1.42,1.38,1.38),(.64,1.68,.48))
    # Long-direction peeling on stiles and ply, extra grime at the feet.
    def paint_layer(key,y):
        q=nt.nodes.new('ShaderNodeTexImage')
        q.image=source_image(name,key)
        q.location=(-1105,y)
        feed(nt,uv.outputs['UV'],q.inputs['Vector'])
        return q.outputs[0]
    n=noise(nt,t,11,4,(-1025,-539))
    if name:
        mask=paint_layer('opacity',150)
        coat=paint_layer('color',-180)
        old=mix(nt,.22,rgb('8e7051'),coat,xy=(-689,-479))
        b=mix(nt,.17,mask,n,xy=(-611,-229))
    else:
        old=rgb('604633')
        b=ramp_node(nt,n,.34,.46,0,1)
    fresh=mix(nt,1.,rgb('b6b19f'),ramp_node(nt,n,.25,.78,.83,1.18,
             (-798,436)),'MULTIPLY',(-569,392))
    z=nt.nodes.new('ShaderNodeSeparateXYZ')
    z.location=(-1279,655)
    feed(nt,uv.outputs['Object'],z.inputs[0])
    grime=ramp_node(nt,z.outputs[2],.014,.166,.24,1.,(-534,730))
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=P+'Lacquer'
    attr.location=(-507,-173)
    worn=value(nt,'MULTIPLY',b,attr.outputs['Fac'],(-318,-45))
    col=mix(nt,worn,old,fresh,xy=(-252,261))
    feed(nt,mix(nt,1.,col,grime,'MULTIPLY',(-50,387)),s.inputs['Base Color'])
    s.location=(182,117)
    nt.nodes['Material Output'].location=(513,193)
    relief(nt,s,b,.6,.51)
    feed(nt,ramp_node(nt,b,0,1,.74,.48,(-252,-90)),s.inputs['Roughness'])


def feed(nt,outlet,socket):
    if isinstance(outlet,bpy.types.NodeSocket):
        nt.links.new(outlet,socket)
    else:
        socket.default_value=outlet

def mix(nt,fac,u,v,op='MIX',xy=(-605,228)):
    n=nt.nodes.new('ShaderNodeMixRGB')
    n.blend_type=op
    n.location=xy
    for i,it in enumerate((fac,u,v)):feed(nt,it,n.inputs[i])
    return n.outputs[0]

def value(nt,op,u,v,xy=(-760,-168),clamp=False):
    n=nt.nodes.new('ShaderNodeMath')
    n.operation=op
    n.location=xy
    n.use_clamp=clamp
    feed(nt,u,n.inputs[0])
    feed(nt,v,n.inputs[1])
    return n.outputs[0]

def ramp_node(nt,fac,lo,hi,u,v,xy=(-410,-60)):
    n=nt.nodes.new('ShaderNodeMapRange')
    n.location=xy
    feed(nt,fac,n.inputs['Value'])
    for i,x in enumerate((lo,hi,u,v),1):n.inputs[i].default_value=x
    return n.outputs[0]

def noise(nt,vec,freq,detail=3,xy=(-1000,0)):
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.location=xy
    feed(nt,vec,n.inputs['Vector'])
    n.inputs['Scale'].default_value=freq
    n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=.66
    return n.outputs[0]

def relief(nt,s,height,mm=.55,strength=.42):
    b=nt.nodes.new('ShaderNodeBump')
    b.location=(-262,-317)
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=.001*mm
    feed(nt,height,b.inputs['Height'])
    feed(nt,b.outputs[0],s.inputs['Normal'])

def source_image(name,key):
    f=assets.path(name,key)
    im=assets.image(f,'sRGB' if key=='color' else 'Non-Color')
    if im.name==os.path.basename(f) or im.name.startswith(os.path.basename(f)+'.'):
        im.name=P+name+'_'+key
    return im

def box_map(nt,vec,im,y):
    n=nt.nodes.new('ShaderNodeTexImage')
    n.image=im
    n.projection='BOX'
    n.projection_blend=.18
    n.location=(-989,y)
    feed(nt,vec,n.inputs['Vector'])
    return n.outputs[0]

def vec_node(nt,src,scale=(1,1,1),add=(0,0,0),xy=(-1410,20)):
    n=nt.nodes.new('ShaderNodeMapping')
    n.location=xy
    n.inputs['Scale'].default_value=scale
    n.inputs['Location'].default_value=add
    feed(nt,src,n.inputs['Vector'])
    return n.outputs[0]

def paint_system(key,seed,scale=1.,rel=.43,scuff=.95,tide=.45):
    """Ancient alkyd. Small-area pits inherited from photographed tank paint.
    Rust around the hinges and abrasion of the door are authored separately.
    """
    m=M[key]
    nt=m.node_tree
    s=nt.nodes['Principled BSDF']
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    geo.location=(-1740,146)
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-1290,716)
    feed(nt,geo.outputs['Position'],sep.inputs[0])
    src=geo.outputs['Position']
    tc=nt.nodes.new('ShaderNodeTexCoord')
    tc.location=(-1790,-235)
    nv=vec_node(nt,tc.outputs['Object'],(1/scale,)*3,
                (seed*.473,seed*.179,seed*.831))
    # Cut the channel faces obliquely across the photograph. Long lengths
    # like the head jamb never repeat the same patch at one-metre intervals.
    if key in ('Iron','Kick'):
        nv.node.inputs['Rotation'].default_value=(
           .061,.237 if key=='Iron' else -.192,.087)
    photo=box_map(nt,nv,source_image('green_metal_rust','color'),-70)
    profile=box_map(nt,nv,source_image('green_metal_rust','disp'),-428)
    broad=noise(nt,src,3.5/scale,4,(-1045,329))
    rust=nt.nodes.new('ShaderNodeSeparateXYZ')
    rust.location=(-665,-183)
    feed(nt,photo,rust.inputs[0])
    spots=ramp_node(nt,rust.outputs[0],.058,.156,0.,scuff,(-385,-590))
    under=s.inputs['Base Color']
    dye=under.links[0].from_socket if under.is_linked else tuple(under.default_value)
    chalk=ramp_node(nt,broad,.27,.73,.83,1.187,(-742,500))

    if tide:
        ring=value(nt,'ADD',sep.outputs[2],value(nt,'MULTIPLY',broad,.23,(-827,853)),
                   (-636,858))
        salt=ramp_node(nt,ring,.165,.43,1.-tide,1.,(-384,783))
        chalk=value(nt,'MULTIPLY',chalk,salt,(-173,721))
    luma=ramp_node(nt,photo,.022,.096,.75,1.21,(-642,171))
    col=mix(nt,1.,dye,value(nt,'MULTIPLY',luma,chalk,(-381,360)),'MULTIPLY',(-133,414))
    col=mix(nt,spots,col,rgb('6A4229'),xy=(88,372))
    feed(nt,col,under)
    rough=s.inputs['Roughness']
    a=rough.default_value
    r=ramp_node(nt,profile,.22,.75,max(.15,a-.118),min(a+.148,.93),(-224,-860))
    feed(nt,mix(nt,spots,r,(.82,.82,.82,1.),xy=(83,-558)),rough)
    relief(nt,s,profile,rel,.57)
    s.location=(388,201)
    nt.nodes['Material Output'].location=(760,201)

def rub(layer,amount,colour):
    layer+=(np.array(colour,np.float32)-layer)*amount[...,None]

def mill_scale(shape):
    """Cut the blue primer and pitting from one sheet of corroded steel.
    Sample it once at paint-map resolution. No additional shader fetches,
    alpha cards, or large source image to ship with the finished set.
    """
    img=bpy.data.images.load(assets.path('rusty_metal_04','color'),check_existing=False)
    try:
        img.name=P+'Stamping_blank'
        img.colorspace_settings.name='Non-Color'
        h,w=shape
        img.scale(w,h)
        buf=np.empty((h,w,4),np.float32)
        img.pixels.foreach_get(buf.ravel())
        return buf[:,:,:3]
    finally:
        bpy.data.images.remove(img)


def door_paint():
    """One non-repeating colour sheet, in door coordinates. The foot marks,
    finger shine, leaks and ochre below the hinge match the ironwork.
    """
    rng=np.random.default_rng(SEED+19)
    w,d,h=B.DOOR_SIZE
    density=340
    shape=(round(h*density),round(w*density))
    def f(nx,ny=None):return field(rng,shape,nx,ny)
    x=(np.arange(shape[1],dtype=np.float32)[None,:]+.5)/density-w*.5
    z=(np.arange(shape[0],dtype=np.float32)[:,None]+.5)/density
    u=np.abs(x)
    old=f(4)*.71+f(11)*.32+f(25)*.22+f(48)*.22
    grain=f(115)*.47+f(324)*.36+rng.standard_normal(shape,dtype=np.float32)*.51
    creep=f(32,5)*.58+f(107,13)*.47+f(308,33)*.31
    fleck=f(14,27)*.44+f(55,122)*.33+grain*.68
    edge=np.minimum(np.minimum(u,w/2-u),np.minimum(z,h-z))
    # Old slate-green over a paler, bluer coat. The broad damaged areas
    # are different shapes from the individual scales in the substrate.
    sheet=mill_scale(shape)
    clean=clip((sheet[:,:,1]-.185)*3.1)
    pits=clip(.87-clean+.28*grain+.14*creep)
    chalk=.53*f(9,4)+.47*f(22,14)+.36*f(41,35)+.31*f(95,61)
    shade=old*.19+creep*.104+grain*.10+fleck*.103+chalk*.135+.053*np.sign(x)
    tone=np.clip(1+1.26*shade,.48,1.84)
    paint=tone[:,:,None]*np.array([56,64,62],np.float32)
    paint+=(clean-.39)[:,:,None]*np.array([12,23,28],np.float32)
    rub(paint,.68*clip(.28-.48*old-.29*chalk+.16*grain),(62,59,39))
    # Unworn islands of older primer, right of the traffic lane.
    bloom=clip(.48*old+.35*chalk+.32*clean+.24*grain-.32)
    rub(paint,bloom*.39,[105,114,108])
    # Worn edge of a shallow pressing. It accumulates
    # fine grit inboard of a network of small chips on the shoulder.
    a,b,c,e=PRESS
    rolled=np.minimum(np.minimum(u-a,b-u),np.minimum(z-c,e-z))
    nick=clip(1.1-abs(rolled-.009)*61+.32*fleck)
    # The outer shoulder below the left leak has dulled under the wash.
    dull=clip((-x-.91)*8.)*clip((z-1.45)*2.7)
    nick*=1.-dull*clip(.66+.33*creep)
    grime=clip(1.08-abs(rolled-.044)*24+.16*creep)
    rub(paint,grime*.68,(22,25,25))
    rub(paint,nick*clip(.41+.63*chalk+.27*grain),[108,110,97])
    rub(paint,nick*pits*clip(.47*chalk+.4*creep),[135,76,41])
    # Traffic and the lower shoulder: powder spots map to the same chips
    # in the roughness image. Strongest around the trolley-side leaf.
    lower=clip(1.46-z*1.34+.18*old)
    chip=clip(3.1*(.58*chalk+.66*pits+.38*grain+.45*lower-.98))
    rub(paint,chip*(.23+.59*lower),[118,113,95])
    rub(paint,chip*clip(2.25*(pits-.63))*(.2+.64*lower),[94,51,37])
    # Thin scrubbing at shoulder height, old grease halos left on both leaves.
    hands=np.exp(-((u-.149)/.147)**2-((z-1.22)/.42)**2)
    rub(paint,clip(hands*(.84+.36*old+.22*grain)),(37,35,34))
    rub(paint,clip(hands*clip(fleck+.72*old-.32)),(117,111,92))
    # Knuckles, rings and keys strike the side nearest each backplate.
    for cx,cz,wx,wz in ((.2,1.22,.045,.167),(-.209,1.157,.036,.117),(.156,.73,.087,.065)):
        swiped=clip(1.21-np.abs(x-cx+.009*old)/wx-abs(z-cz)/wz+.32*fleck+.29*grain)
        swiped*=clip(1.6-abs(z-cz)/wz)*clip(2.0-abs(x-cx)/wx)
        rub(paint,swiped,[144,126,95])
    seep=np.zeros_like(old)
    # Two dry leaks where the head rebate traps water above the leaves.
    for cx,span,down in LEAKS:
        dist=(x-cx+.009*fleck+.002*grain)/span
        flow=clip(1.48-(h-z)/down+.41*creep+.09*grain)
        mark=flow*clip(1.27-np.abs(dist)+.18*creep)
        rub(paint,mark*clip(.89+.34*creep),[22,22,19])
        # Fluctuating wash paths over the rolled edge. Dry deposits are
        # broken and tend toward one side, thinning away from the source.
        dissolved=.67*f(93,18)+.4*f(151,13)+.38*grain
        rim=clip(1.2-5.2*abs(abs(dist)-.91+.11*old)+.32*creep)
        rim*=1.-dull*clip(.7+.43*dissolved)
        rub(paint,rim*flow*clip(.58-.39*creep+.43*grain),[110,95,72])
        drift=.013*old+.007*creep+.002*grain+.016*clip(10*(2.48-z))
        for fraction,width,length in ((-.29,.011,.85),(-.195,.006,.61),(.43,.014,.43)):
            track=(x-cx-span*fraction+drift*.62)/width
            veins=clip(1.12-track**2+.48*dissolved)*clip((length-h+z)*5)
            rub(paint,veins*clip(.74+.46*dissolved)*flow,[130,105,71])
        seep+=mark
    # One strained hinge. Three gravity trails and small pinhole blooms.
    rust=np.exp(-((x+w/2-.133)/.12)**2-((z-HINGE_Z[2])/.145)**2)
    for offset,length,width in ((.098,1.173,.012),(.119,.57,.008),(.197,.70,.021)):
        down=HINGE_Z[2]-z
        wet=clip(1-down/length+.12*creep+.065*grain)*clip(24*down+.62)
        rust+=np.exp(-((x+w/2-offset+.005*fleck+.009*old+.004*creep)/width)**2)*wet
    rub(paint,clip(rust*(1.62+.55*grain)),[152,78,38])
    rub(paint,clip((rust+fleck*.51-1.31)*2),[53,34,26])
    rub(paint,clip(rust*1.58)*clip((pits+.4*creep-.87)*2),[180,111,57])
    # Along the lower seal: dirt carried by water, primer and rubbed nickel.
    worn=clip(1.12-edge*17+.32*grain+.26*fleck)
    rub(paint,worn*.72,(33,35,30))
    rub(paint,clip((worn-.66)*2.6+.28*fleck)*.67,(91,58,37))
    rub(paint,clip(1.-z*3.1+.21*old+.135*grain),[39,37,29])
    # Wear at the edge of the kick plate. The primer survives along part of
    # a ripped-up lip of topcoat, especially where the wet mops were parked.
    salt=clip(1.15-4.2*np.abs(z-.276)+.24*old+.054*grain-.18*creep)
    bubbling=clip(4.5*(salt+fleck*.44+.18*grain-1.04))
    border=clip(6.*(salt+.44*fleck+.16*grain-.87))-bubbling
    rub(paint,.50*clip(border)*salt,[29,30,26])
    rub(paint,bubbling*salt*.91,[104,68,42])
    rub(paint,bubbling*salt*clip(1.4*old+.05+grain*.39),[135,146,129])
    # Impact with a wheeled trolley removed a patch of brittle paint
    # and bowed the lower skin. Pale grey zinc under the curled lip.
    for cx,cz,sz,slope in ((.584,.633,.19,-.105),(-.931,.851,.061,.36)):
        q=x-cx
        damage=1.21-(q/sz)**2-abs((z-cz-q*slope+.004*grain)/(.27*sz))
        scale=damage+.28*chalk+.43*fleck+.23*pits
        rim=clip((scale-.12)*4.8)
        rub(paint,rim,[25,23,21])
        rub(paint,clip((scale-.29)*4.1),[141,140,122])
        rub(paint,clip((scale-.56)*4.9)*clip(.55+.56*pits),[107,63,36])
        rub(paint,clip(.89-(q/(sz*1.6))**2-abs(z-cz-.009-q*slope)*99+.31*grain),
            [162,155,135])
    # Rust from the metal pressed against the paint. Loose at two screws.
    for cx in (.34,.897,-.413,-1.19):
        wet=clip(.5+(.378-z)*9+.11*creep)
        root=np.exp(-((x-cx)/.087)**2-((z-.299)/.027)**2)*wet
        rub(paint,clip(root*(.84+.41*grain)),[85,55,32])

    kick=(z>.052)&(z<.30)&(u>.04)&(u<w/2-.046)
    metal=np.array([94.,98.,96.],np.float32)
    splits=clip(.58*grain+.41*old+.39*creep)
    paint[kick]=metal*tone[kick,None]*(1.-.32*splits[kick,None])
    rub(paint,clip(kick*(2.8*(fleck+.19*grain-1.04))),[102,71,49])
    # Rubber from shoe toes and a smear of old floor wax. The same heel
    # leaves a broken arc on the plate and on the softer paint above it.
    foot=np.zeros(shape,np.float32)
    for j in range(55):
        cx=rng.normal(.308,.197) if j<38 else rng.normal(-.441,.263)
        if abs(cx)<.04 or abs(cx)>1.31:continue
        cz=rng.uniform(.107,.351)
        angle=rng.normal(0,.42)
        zs=slice(max(0,int((cz-.20)*density)),int((cz+.20)*density))
        xs=slice(max(0,int((cx+w/2-.19)*density)),int((cx+w/2+.19)*density))
        dx=x[:,xs]-cx
        dz=z[zs]-cz
        a=(dx*cos(angle)-dz*sin(angle))/rng.uniform(.045,.092)
        b=(dz*cos(angle)+dx*sin(angle)+.002*grain[zs,xs])/rng.uniform(.028,.05)
        aa=a*a+b*b
        toe=clip(1.16-aa*.83+.14*grain[zs,xs])
        rim=clip(1.04-np.abs(.75-aa)*3+.28*grain[zs,xs])*clip(2.5*b+.21)
        wear=clip(.55*toe+rim)
        foot[zs,xs]+=wear*rng.uniform(.062,.29)
        col=((23,24,22),(141,132,109),(29,25,21),(31,32,27))[j%4]
        rub(paint[zs,xs],wear*rng.uniform(.25,.79),col)
    # The frequent scuffs are on the right, below the polished pull.
    for j in range(113):
        cx=rng.normal(.314,.215) if j<81 else rng.normal(-.36,.243)
        cz=rng.uniform(.073,.293)+rng.exponential(.033)
        if abs(cx)<.078 or abs(cx)>1.42 or cz>.63:continue
        length=rng.uniform(.026,.136)
        thick=rng.uniform(.0011,.0068)
        slope=rng.normal(-.134,.246)
        bow=rng.uniform(-.018,.021)
        if j%3==2:
            thick*=2.4
            length*=.71
        zs=slice(max(0,int((cz-.24)*density)),int((cz+.24)*density))
        xs=slice(max(0,int((cx+w/2-.23)*density)),int((cx+w/2+.23)*density))
        ax=(x[:,xs]-cx)/length
        dz=(z[zs]-cz-(x[:,xs]-cx)*slope+bow*ax**2)
        g=grain[zs,xs]
        scratch=clip(1.4-ax*ax-np.abs(dz/thick)+.49*g)*clip(.79+g*.34)
        col=((22,24,22),(31,28,22),(172,161,136),(149,145,121),(41,38,36))[j%5]
        rub(paint[zs,xs],scratch*rng.uniform(.27,.81),col)
        foot[zs,xs]+=scratch*.197

    # Colliding heels and the hard corners of the old cases have cut
    # through the painted band in a few spots, above the mop tide.
    # Keep wear local to the impact. Some strokes are long diagonal
    # scratches driven into metal, others lift brittle flakes in the paint.
    scars=((-.39,.356,.18,.27,.035),(.971,.268,.077,-.67,.012),
           (.202,.492,.034,-.85,.018),(-1.163,.178,.112,.19,.013),
           (.304,.216,.123,-.48,.029),(-.157,.137,.048,.09,.018))
    for j,(cx,cz,length,tilt,width) in enumerate(scars):
        xs=slice(max(0,int((cx+w/2-3*length)*density)),int((cx+w/2+3*length)*density))
        zs=slice(0,round(.86*density))
        d=x[:,xs]-cx
        g=grain[zs,xs]
        f0=fleck[zs,xs]
        p=pits[zs,xs]
        ridge=z[zs]-cz-d*tilt+.006*g+.008*f0
        trail=abs(d/length) if j in (1,3,5) else (d/length)**2
        groove=1.59-trail-abs(ridge)/(width*(1.+.33*old[zs,xs].clip(-1.,1.)))
        chipout=groove+.39*f0+.36*g+.33*p
        under=paint[zs,xs]
        rub(under,clip(chipout*3),[21,21,19])
        rim=clip(.81+.27*chalk[zs,xs]+.24*p)
        # The long bruise on the right plate has gone black with rubber;
        # exposed zinc remains on the lifted upper lip only.
        if j==4:rim*=clip(ridge*36+.48+.37*g)
        if j==5:rim*=.39
        rub(under,clip((chipout-.36)*3)*rim,[170,166,145])
        ox=clip((chipout-1.36)*4.) if j in (0,2,4) else clip((chipout-1.82)*2.)
        rub(under,ox,[94,62,45])
    # Elongated patches along the edge of the older kick plate. Two
    # brighter remnants of the original coat still adhere to the lip.
    prism=.7*f(17,34)+.62*f(109,61)+.66*f(239,216)
    for cx,cz,rx,rz in ((-.66,.323,.214,.091),(.556,.371,.156,.114)):
        line=1.1-((x-cx)/rx)**2-((z-cz)/rz)**2
        flare=clip(1.6*(line+.53*prism+.38*grain-.48))
        rub(paint,flare,[148,145,118])
        rub(paint,clip((flare-.49)*2)*pits,[84,57,40])
    rub(paint,clip(1.24-z*12+.19*grain)*.81,[25,24,21])
    s=print_sheet(M['Door'],bitmap('Visitor_entrance',paint/255.))
    # Oil-canning under the press, the ripples of the older rolled stock.
    # The large panels carry NO repeating bitmap.
    nt=M['Door'].node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1650,-50)
    p=uv.outputs['Object']
    bruise=noise(nt,vec_node(nt,p,(1,.8,.57)),5.6,3,(-988,-158))
    pock=noise(nt,p,86,3,(-988,-590))
    # Old steel catches a different width of highlight on exposed stock,
    # polished finger marks, rubber transfers, and the oxidised topcoat.
    wip=clip(hands*1.85+.136*grain-.06)
    rough=.553+.063*old+.052*grain+.14*clip(rust)+.086*bubbling-.194*wip
    rough+=.135*seep-.192*nick+.092*pits
    rough[kick]=.403+.29*clip(foot[kick])+.09*grain[kick]
    pits=.568+.036*grain-.256*bubbling*salt-.12*clip(foot)-.11*pits-.16*chip
    pits[kick]=.52-.13*clip(foot[kick])+.031*grain[kick]
    stock=.12+.32*wip+.29*kick-.113*clip(rust)-.12*bubbling*salt
    info=tex(M['Door'],bitmap('Alkyd_pits',np.stack((rough,pits,stock),axis=2)))
    info.node.location=(-1068,716)
    parts=nt.nodes.new('ShaderNodeSeparateXYZ')
    parts.location=(-702,592)
    feed(nt,info,parts.inputs[0])
    dent=value(nt,'ADD',bruise,value(nt,'MULTIPLY',pock,.17,(-768,-545)),(-547,-407))
    relief(nt,s,value(nt,'ADD',dent,value(nt,'MULTIPLY',parts.outputs[1],.61,(-520,-102)),
                   (-396,-311)),2.35,.59)
    feed(nt,parts.outputs[0],s.inputs['Roughness'])
    feed(nt,parts.outputs[2],s.inputs['Metallic'])
    s.inputs['Specular IOR Level'].default_value=.31

# The skin and the foot of the locker were in the path of old wash water.
# A small violet undercoat patch peeks through where the paint lifted.
def locker_finish():
    m=surface('Locker_skin','677070',.52,.16)
    w,d,h=B.LOCKER_SIZE
    shape=(720,400)
    x=(np.arange(shape[1],dtype=np.float32)[None,:]+.5)/shape[1]*w-w/2
    z=(np.arange(shape[0],dtype=np.float32)[:,None]+.5)/shape[0]*h
    rng=np.random.default_rng(SEED+29)
    def f(a,b=None):return field(rng,shape,a,b)
    speck=rng.standard_normal(shape,dtype=np.float32)
    cloud=.58*f(5)+.43*f(17)+.32*f(29)+.18*f(79)
    scale=.58*f(28)+.49*f(106)+.29*f(195)+.32*speck
    wash=.24*f(15,3)+.59*f(95,14)+.22*f(215,53)
    colours=np.array((110,117,120),np.float32)
    coat=colours*(1+.142*cloud+.12*scale+.114*wash+.09*speck+.072*np.sign(x))[...,None]
    front=np.abs(x)
    # Rolled hem, air vent, greasy hand recess. Surface abrasion follows the press.
    edge=np.minimum(.472-front,front-.026)
    dist=np.minimum(np.minimum(1.763-z,z-.106),edge)
    slat=np.minimum(np.abs(z-1.547)-.121,np.abs(z-1.54)-.127)
    slat=np.maximum(slat,np.abs(front-.25)-.16)
    rust=np.maximum(.0,1-86*np.minimum(dist,abs(slat)))+.42*scale
    rub(coat,clip(rust-.28)*.91,[59,48,40])
    rub(coat,clip(1-310*dist+.24*scale),[98,91,86])
    run=clip(1.12-(1.42-z)*3.01+.48*wash+.12*scale)*clip(6.3-39*np.abs(front-.25))
    rub(coat,run*clip(1.44-z)*clip(.75*wash+.16*scale),[69,46,37])
    rub(coat,clip(1.046-z*2.4+.157*wash+.094*scale),[42,39,35])
    touch=np.exp(-((front-.086)/.071)**2-((z-1.074)/.171)**2)
    rub(coat,clip(touch*(.85+.29*scale+.15*wash)),[57,53,49])
    # Faint glue shadow below one vent where the label was stripped off.
    tag=(abs(z-1.376)<.024)&(abs(x+.241)<.081)
    rub(coat,tag*clip(.41+.29*scale),[146,135,104])
    # Vertical flakes down the outboard stile by the top vent.
    scar=1.65-abs(x+.425+(z-1.573)*.176)*8.6-abs(z-1.682)*6.
    scar+=.19*scale+.19*cloud+.182*wash
    scar-=clip((z-1.724)*26)*.74
    scar-=.37*np.exp(-((x+.425)/.022)**2-((z-1.621)/.047)**2)
    violet=clip((scar-.34)*4.4)
    # Undercut and paler rim where the outer enamel broke off in flakes.
    seam=clip((scar-.19)*7.)-violet
    rub(coat,seam*clip(.82-.96*wash),[53,46,43])
    rub(coat,violet,[152,99,176])
    rub(coat,violet*clip(.49+.32*scale+.19*cloud),[184,149,181])
    rub(coat,violet*clip(.64*scale+.43*wash-.34),[74,64,60])
    rub(coat,(violet>0)*clip(.24*scale+.59*speck-.69),[122,116,103])
    # Water sat on the pressed lips, then traced a path through the primer.
    for j in range(N_SLOTS):
        dist=z-(h-.125-.047*j)
        width=clip((.161-np.abs(front-.25))*210)
        rub(coat,clip(.89-.55*scale)*width*clip(1-np.abs(dist+.01)*147),[124,122,113])
        rub(coat,clip(.81+.56*scale)*width*clip(1-np.abs(dist+.026)*246),[53,47,37])
    marks=clip((1.515-z)*21)*clip(1-(1.398-z)*4.7+.21*wash)
    rub(coat,marks*clip(.83-np.abs(x-.386+.002*scale)*39),[86,52,36])
    rub(coat,(marks*.76)*clip(.89-np.abs(x+.152+.003*scale)*81),[73,52,41])
    for cx,cz,scale_x in ((.142,.824,.066),(-.167,1.122,.052),(-.414,.481,.083)):
        g=1.33-((x-cx)/scale_x)**2-abs(z-cz-.343*(x-cx))/.043
        paint_loss=g+.49*wash+.33*speck
        rub(coat,clip(3.6*paint_loss),[159,146,127])
        rub(coat,clip(4.33*(paint_loss-.266)),[68,49,36])
    s=print_sheet(m,bitmap('Locker_patch',coat/255.))
    nt=m.node_tree
    texcoords=nt.nodes.new('ShaderNodeTexCoord')
    texcoords.location=(-1460,-144)
    var=noise(nt,texcoords.outputs['Object'],5.3,5,(-901,-273))
    relief(nt,s,var,1.2,.51)
    feed(nt,ramp_node(nt,var,.25,.75,.43,.69),s.inputs['Roughness'])

def fronts():
    """Boots have polished away the anti-skid lip in five different places."""
    shape=(N_STEPS*55,432)
    rng=np.random.default_rng(SEED+14)
    x=(np.arange(shape[1],dtype=np.float32)[None,:]+.5)/shape[1]
    z=(np.arange(shape[0],dtype=np.float32)[:,None]+.5)%55/55
    g=field(rng,shape,17,36)*.46+field(rng,shape,52,87)*.43
    g+=.41*field(rng,shape,96,128)+rng.standard_normal(shape,dtype=np.float32)*.36
    lip=clip((.255-abs(z-.86))*4+.29*g)
    p=np.array((84.,90.,87.),np.float32)*(1+.178*g)[...,None]
    rub(p,lip*.64,[103,102,94])
    # A trace of the original warning stripe remains where people never
    # trod. In the middle it is worn entirely through on two steps.
    rim=clip((.31-abs(z-.77))*9+.41*g)
    lost=clip(1.05-.54*g-3.25*abs(x-.52+.046*field(rng,shape,3,9)))
    layer=field(rng,shape,12,15)*.59+g*.45
    rub(p,rim*(1-lost)*clip(.5+.49*layer),[133,113,64])
    scuff=.88-1.76*abs(x-.54)-.57*abs(z-.75)
    flake=clip((scuff+.62*g-.811)*1.8)
    rub(p,flake,[44,45,43])
    rub(p,clip(1.9*(flake+g*.41-1.16)),[93,60,38])
    rub(p,clip((.082-abs(z-.981)+.032*g)*12),[113,109,101])
    print_sheet(surface('Tread','4a514f',.51,.35),bitmap('Five_steps',p/255.))


def surfaces():
    M.clear()
    for row in [
        ('Iron','313635',.59,.42), ('Oxide','663e2a',.71,.23),
        ('Dark','242928',.78,.12), ('Door','343b39',.56,.28),
        ('Kick','454643',.58,.41), ('Pull','939189',.32,.8),
        ('Enamel','656869',.48,.21),('Scutcheon','696b62',.43,.42),
        ('Renewed','928066',.57), ('Trestle','62635d',.61,.25), ('Case','4b5750',.61),
        ('Pale','bfb79f',.58), ('Ocre','91723f',.62),('Hair','544633',.83),
        ('Claret','6d302b',.89),('Border','542326',.86),('Ochre','977642',.79),
        ('Stitch','925d43',.84),('Darn','b48d6c',.82),
        ('Leather','79523c',.63),('Buff','958061',.80),
        ('Cane','66503d',.8),('Rush','433528',.76),
    ]: surface(*row)
    M['Ash'] = (supplied.take('BAY',peeling,paint_grain)
                if os.path.exists(os.path.join(os.environ['FILM_ROOT'], 'assets/supply/BAY.json')) else paint_grain())

    plank_nodes(M["Renewed"],new=True)
    # Webbing used to close a case after its last latch broke.
    strap=M['Buff'].node_tree
    weave=strap.nodes.new('ShaderNodeTexCoord')
    warp=vec_node(strap,weave.outputs['Object'],(4.5,1.,1.))
    fray=noise(strap,warp,42,3)
    bleach=ramp_node(strap,fray,.32,.73,0.,1.)
    web=strap.nodes['Principled BSDF']
    feed(strap,mix(strap,bleach,rgb('6b583c'),rgb('b9a680')),web.inputs['Base Color'])
    relief(strap,web,fray,.78,.61)
    door_paint()
    locker_finish()
    fronts()
    for key,seed,scale,rel,rust,dirt in (
        ('Kick',3.8,.614,.84,.66,.38),
        ('Iron',6.9,.86,.9,.44,.44),
        ('Trestle',4.52,1.22,1.14,.88,.39),
        ('Enamel',5.5,.71,.67,.93,.33),('Scutcheon',1.9,.51,.64,.86,.11),
        ('Pull',7.4,.42,.26,.18,.12),
        ('Oxide',8.0,.47,1.10,.85,.2),
        ('Case',10.4,.68,.58,.76,.39),
        ('Ocre',12.,.60,.56,.83,.12)):
        paint_system(key,seed,scale,rel,rust,dirt)

def pin(a,p,r,mat='Kick',axis=-Y,n=8):
    p=V(p)
    a.tube([p-axis*(r*.18),p+axis*(r*.19),p+axis*(r*.51),p+axis*(r*.61)],
           (r,r,.72*r,.32*r),mat,n)

def nut(a,p,r,mat='Kick',axis=-Y):
    p=V(p)
    a.rod(p-axis*.001,p+axis*(r*.21),r*1.28,'Iron')
    a.tube([p+axis*(r*k) for k in (.2,.79,.94)],(r,r,r*.86),mat,6,False)

def rebate_finish():
    """Three U-shaped bands of masonry patch, painted return and cladding.
    The map is continuous across the seam between the two mitres. Lighter
    flecks at the foot and waist are earlier coats of paint, not fittings.
    """
    width,height=3.76,2.98
    w,d,h=B.DOOR_SIZE
    shape=(760,960)
    rng=np.random.default_rng(SEED+307)
    x=((np.arange(shape[1],dtype=np.float32)[None,:]+.5)/shape[1]-.5)*width
    u=np.abs(x)
    z=(np.arange(shape[0],dtype=np.float32)[:,None]+.5)/shape[0]*height
    def f(nx,ny=None):return field(rng,shape,nx,ny)
    coarse=.54*f(7,5)+.55*f(23,16)+.33*f(46)
    grain=.51*f(80)+.45*f(171)+.45*f(369)+rng.standard_normal(shape,dtype=np.float32)*.25
    trace=.73*f(110,22)+.42*f(362,37)+.54*f(43,11)
    # Rough mortar where the assembly has been reset in the door pocket.
    masonry=np.maximum(z-h,u-w*.5)
    wall=clip((masonry-.15)*120)
    edge=clip((.191-masonry)*11)
    run=clip(.93*trace+.47*coarse+.27*grain)
    col=np.array([73,80,77],np.float32)
    paint=np.clip(1+.296*coarse+.21*grain+.154*trace,.41,1.84)[...,None]*col
    rub(paint,clip(wall*(.72+.26*coarse+.22*grain)),[42,46,41])
    rub(paint,clip(masonry*10-.74)*run*.62,[29,26,21])
    rub(paint,.96*edge*wall*clip((.29+.95*coarse+.63*grain+.45*trace)*1.2),[122,116,99])
    # The run at the cap seam has dried and collected rust again in patches.
    wet=clip(1.4-abs(z-h-.063)*1.46+.24*trace)
    wet*=clip(1.32-abs(u-w/2-.077)*9+.19*grain)
    rub(paint,wet*clip(.66+.39*trace+.21*grain),[31,33,29])
    rub(paint,wet*run,[119,65,42])
    # Chipped lip of the drip moulding and the outside arris of each upright.
    # The same two dirty joints feed the long leak marks on the pressed leaves.
    lip=np.minimum(abs(z-h-.091),abs(z-h-.017))
    lip=np.where((z<h)&(u>1.42),np.minimum(abs(u-w/2-.012),abs(u-w/2-.125)),lip)
    lips=clip(1.13-lip*56+.44*grain)
    pits=clip(.47*grain+.74*coarse+.36*trace+.18)
    rub(paint,lips*clip(.45+.59*grain),[27,24,20])
    rub(paint,lips*pits,[144,137,115])
    rub(paint,clip((pits-.39)*1.64)*clip(1.-lip*31+.18*trace)*run,[124,70,35])
    for cx,s,_ in LEAKS:
        area=clip(1.39-abs(x-cx)/s)*clip((z-h+.026)*15)
        rub(paint,area*clip(.52+.36*trace+.22*grain),[39,28,21])
        rub(paint,area*clip(.19+.61*trace+.41*grain),[140,89,54])
    # A broken scrape, from the corner of the trolley repeatedly dragged
    # through the right-hand opening. Lower impact clusters on either side.
    for cx,cz,rx,rz,skew in ((1.612,1.12,.022,.519,.049),(-1.55,.68,.084,.076,-.65),
              (1.599,.636,.101,.025,-.8),(1.721,.77,.049,.091,-.38),
              (1.542,.337,.063,.091,.37),(-1.622,.21,.041,.112,-.2),
              (-1.628,1.694,.027,.13,.21),(.71,2.803,.147,.017,.4)):
        dist=1.19-abs((x-cx-skew*(z-cz))/rx)-abs((z-cz)/rz)
        dent=dist+.39*grain+.31*coarse+.24*trace
        rub(paint,clip((dent-.04)*5.),[31,30,24])
        rub(paint,clip((dent-.26)*5.),[161,156,133])
        rub(paint,clip((dent-.65)*3.)*run,[107,62,34])
    rub(paint,clip(1.5-z*5.9+.37*grain+.28*coarse),[48,40,31])
    mat=surface('Door_casing','484c48',.54,.17)
    s=print_sheet(mat,bitmap('Threshold_enamel',paint/255.))
    nt=mat.node_tree
    coord=nt.nodes.new('ShaderNodeTexCoord')
    coord.location=(-1790,-184)
    stain=noise(nt,vec_node(nt,coord.outputs['Object'],(1.62,2.,1.)),18,4)
    relief(nt,s,stain,1.41,.59)
    feed(nt,ramp_node(nt,stain,.28,.68,.39,.79),s.inputs['Roughness'])
    return width,height

def drip_edge(a,z,y,span):
    """Perforated by the two joints over the stains, nipped in the middle.
    A thin upstand and a hem protect the top of the frame.
    """
    rng=random.Random(SEED+79)
    joint=[-span]+[p[0] for p in LEAKS]+[span]
    for j,(lo,hi) in enumerate(zip(joint,joint[1:])):
        # Roll a little radius on the contact edge.
        rings=[]
        for x in np.linspace(lo+.002,hi-.002,int((hi-lo)*23)+2):
            bruise=exp(-((x-.706)/.094)**2)
            sag=.006*((x-lo)*(hi-x))+.014*bruise
            sag+=rng.uniform(-.0016,.0016)
            lip=y-.09+.018*bruise+.003*sin(12*x)
            rings.append([(x,py,z+dz) for py,dz in
                          ((lip,.076+sag),(lip+.01,.077+sag),(lip+.012,.105+sag),
                           (y,.112),(y,.125),(lip+.004,.119+sag),(lip,.115+sag))])
        a.rings(rings,'Door_casing')


def portal():
    w,d,h=B.DOOR_SIZE
    y=-d/2
    a=Batch('Door_return')
    # The continuous 24 mm high HALL cove runs behind the ironwork.
    # Rebate the toe of the seal to leave 2 mm fitting clearance.
    rear=B.FAR-.162-B.DOOR[1]
    profile=((.0755,0),(rear,0),(rear,.026),(.3465,.026),
             (.3465,h+.12),(.0755,h+.12))
    a.rings([[(x,y0,z) for y0,z in profile] for x in (-w/2-.12,w/2+.12)],'Dark')
    width,height=rebate_finish()
    a.box((0,.043,h+.063),(w+.27,.273,.126),'Door_casing')
    drip_edge(a,h,y,w*.5+.155)
    # Thin concrete packing between the old wall and the metal liner.
    # It stops at 12.948 m, clear of the HALL backing and its skirting.
    a.box((0,.262,h+.166),(w+.608,.172,.113),'Door_casing')
    a.box((0,y-.016,h+.004),(w,.044,.029),'Dark')
    for s in (-1,1):
        a.box((s*(w/2+.067),.043,h/2),(.134,.274,h),'Door_casing')
        a.box((s*(w/2+.128),-.101,h/2),(.032,.019,h-.004),'Door_casing')
        a.box((s*(w/2+.201),.263,(h+.11)*.5+.088),(.204,.17,h+.11-.176),'Door_casing')
        a.box((s*(w/2+.142),.071,(h+.044)/2),(.022,.255,h+.044),'Dark')
        a.box((s*(w/2+.051),y-.048,.092),(.198,.037,.184),'Door_casing')
        for p in (-.055,.052):
            pin(a,(s*(w/2+.051)+p,y-.0665,.15),.011,'Kick' if s<0 else 'Scutcheon')
    ob=a.finish(.003,2,B.DOOR)
    imprint(ob,[(x/width+.5,z/height) for x,_,z in a.v])

def threshold():
    w,d,h=B.DOOR_SIZE
    a=Batch('Door_sill')
    # Recessed grip strips on a shallow bevelled sill.
    a.box((0,.0,.01),(w,.323,.02),'Kick')
    a.rings([[(x,y,z) for y,z in ((-.218,0),(-.159,0),(-.159,.02),(-.218,.002))]
             for x in (-w/2,w/2)],'Kick')
    for y in (-.129,-.071,-.054):a.box((0,y,.02),(w-.018,.009,.0027),'Dark')
    for i in range(9):pin(a,((i-4)*.331,-.097,.02),.006,axis=Z)
    a.finish(.00055,1,B.DOOR)

def hinge(a,bolts,s,i):
    w,d,h=B.DOOR_SIZE
    y=-d/2
    z=HINGE_Z[i]
    edge=w/2
    long=i==2
    gone=s<0 and long
    stock='Oxide' if gone else 'Trestle' if long else 'Kick'
    q=V((s*edge,y-.079,z))
    # Wide top straps take the moment of each heavy leaf. The metal is
    # forged down to a small lug with a separate anchor at its outer end.
    tail=.352 if long else .271
    radius=.084 if long else .067
    t=.027 if long else .023
    a.box((s*(edge+.058),y-.056,z),(.106,.024,.186 if long else .151),stock)
    def strap(depth):
        return [V((s*(edge-u),y-depth,z+s*v)) for u,v in
          [(.008,radius),(.182,radius),(tail-.034,.037),(tail,.023),
           (tail,-.023),(tail-.034,-.037),(.182,-radius),(.008,-radius)]]
    a.rings([strap(-.00065),strap(t)],stock)
    a.box((s*(edge-.039),y-.046,z),(.041,.052,.078),stock)
    a.rod(q-.126*Z,q+.126*Z,.020,'Dark',12)
    for j,(u,v) in enumerate(((-.11,-.046),(-.044,.044),(.046,.11))):
        a.rod(q+u*Z,q+v*Z,.034 if j!=1 else .035,stock if j!=1 else 'Kick',16)
    for delta in (-.118,-.045,.045,.118):
        a.rod(q+Z*(delta-.003),q+Z*(delta+.003),.036,'Oxide' if gone else 'Kick',14)
    # The hexagonal retaining nut and oil fitting catch the glancing light.
    bolts.tube([q+v*Z for v in (.12,.13,.134)],(.026,.026,.023),'Kick',6,False)
    bolts.rod(q+.133*Z,q+.143*Z,.007,'Iron',8)
    bolts.tube([q+v*Z for v in (.14,.146,.15)],(.005,.009,.007),stock,8)
    for dx in (-.163,-.076,.071):
        step=.052 if long else .039
        for z0 in (-step,step):
            nut(bolts,(s*(edge+dx),y-(.068 if dx>0 else t),z+z0),
                .015 if long else .012, 'Scutcheon' if gone and dx<0 else 'Enamel')
    nut(bolts,(s*(edge-tail+.038),y-t,z),.015,'Scutcheon')

def pull(a,bolts,s):
    w,d,h=B.DOOR_SIZE
    y=-d/2
    x=s*.139
    a.box((x,y-.006,1.22),(.109,.012,.787),'Scutcheon')
    # Oxidised posts and collars. A sleeve polished brighter on the right.
    mat='Pull' if s>0 else 'Enamel'
    z1,z2=.892,1.548
    t=y-.113
    for z in (z1,z2):
        for dz in (-.038,.038):
            for dx in (-.032,.032):
                pin(bolts,(x+dx,y-.012,z+dz),.006,'Iron')
        a.rod((x,y-.011,z),(x,y-.03,z),.039,'Iron',16)
        a.rod((x,y-.029,z),(x,t,z),.017,'Kick',12)
        a.rod((x,t,z-.031),(x,t,z+.031),.026,'Iron',14)
    a.rod((x,t,z1-.043),(x,t,z2+.043),.0175,'Kick',16)
    a.rod((x,t,z1+.038),(x,t,z2-.038),.019,mat,16)
    for z in (z1+.042,z2-.042):
        a.rod((x,t,z-.006),(x,t,z+.006),.0215,'Kick',14)
    if s>0:
        a.box((x,y-.006,.698),(.088,.012,.115),'Scutcheon')
        a.rod((x,y,.705),(x,y-.026,.705),.024,'Pull',14)
        a.box((x,y-.027,.704),(.008,.003,.024),'Dark')
        for z in (.654,.74):pin(bolts,(x,y-.012,z),.005,'Kick')

def impact_plate(s):
    """Boot height facing. Thin folded sheet buckles between the fixings."""
    w,d,h=B.DOOR_SIZE
    y=-d/2
    a=Batch('Door_kick_'+'LR'[int(s>0)])
    nu,nv=86,13
    for i in range(nv+1):
        z=.055+i/nv*.24
        for j in range(nu+1):
            x=.042+(w/2-.091)*j/nu
            dx=x-.453 if s>0 else x-.229
            bend=sin(21*x+3*z)*.0011+.006*exp(-((dx/.092)**2+((z-.151)/.061)**2))
            bend+=.003*exp(-(((x-.866)/.081)**2+((z-.21)/.101)**2))
            curl=(.004 if s>0 else .002)*exp(-1.14*(nu-j)-.91*i)
            a.v.append((s*x,y-.009+bend-curl,z))
            if i*j:
                k=len(a.v)-1
                face=(k-nu-2,k-nu-1,k,k-1)
                a.face(face if s>0 else face[::-1],'Door',True)
    front=len(a.v)
    border=(list(range(nu+1))+[nu+i*(nu+1) for i in range(1,nv+1)]
            +list(range(front-2,front-nu-2,-1))+[(nu+1)*i for i in range(nv-1,0,-1)])
    if s<0:border.reverse()
    for k in border:
        x,_,z=a.v[k]
        a.v.append((x,y+.001,z))
    for i,j in enumerate(border):
        k=(i+1)%len(border)
        a.face((border[k],j,front+i,front+k),'Kick')
    a.face(tuple(range(front+len(border)-1,front-1,-1)),'Iron')
    ob=a.finish(c=B.DOOR)
    imprint(ob,[(x/w+.5,z/h) for x,_,z in a.v])

# The rolling bead is in the die, so each leaf has the same profile.
# Keep flat margins for the straps, front hardware, and the boot plate.
PRESS = (.264,1.096,.393,2.498)

def door_leaf(s):
    """Shallow drawn skin with rolled shoulders, weather seals and a pair
    of concave bruises at different heights. Local Y is into the wall.
    """
    w,d,h=B.DOOR_SIZE
    a=Batch('Door_leaf_'+'LR'[int(s>0)])
    lo,hi,z0,z1=PRESS
    def sampling(l,r,begin,end,n):
        lip=[-.023,0.,.008,.029,.041,.063]
        back=[r-q for q in reversed(lip)]
        return [begin]+[l+q for q in lip]+list(np.linspace(l+.109,r-.109,n))+back+[end]
    cols=sorted(s*x for x in sampling(lo,hi,.0065,w*.5-.0065,18))
    heights=sampling(z0,z1,.0285,h-.0085,38)
    n=len(cols)
    for i,z in enumerate(heights):
        for j,x in enumerate(cols):
            u=abs(x)
            edge=min(u-lo,hi-u,z-z0,z1-z)
            t=max(0,min(1,edge/.041))
            spring=t*t*(3.-2*t)
            # Heat near the spot welds has drawn the stock into broad waves.
            shift=.014+.0028*sin(z*4.1+.83*s)*sin(5*x+z*.7)
            if s>0:
                shift+=.016*exp(-((x-.587)/.142)**2-((z-.697+.105*x)/.073)**2)
                shift-=.004*exp(-((x-.702)/.231)**2-((z-.594+.105*x)/.032)**2)
            else:
                shift+=.013*exp(-((x+.989)/.125)**2-((z-.87)/.127)**2)
            a.v.append((x,-.5*d+spring*shift,z))
            k=len(a.v)-1
            if i*j:a.face((k-n-1,k-n,k,k-1),'Door',True)
    # Solid return back to the hinge jamb. No coplanar cover behind the front.
    count=len(a.v)
    sides=(list(range(n))+list(range(2*n-1,count,n))+
           list(range(count-2,count-n-1,-1))+list(range(count-2*n,0,-n)))
    for j in sides:
        x,_,z=a.v[j]
        a.v.append((x,.5*d,z))
    for i,j in enumerate(sides):
        nxt=(i+1)%len(sides)
        a.face((sides[nxt],j,count+i,count+nxt),'Iron')
    a.face(tuple(range(count+len(sides)-1,count-1,-1)),'Iron')
    ob=a.finish(.0045,2,B.DOOR)
    imprint(ob,[(x/w+.5,z/h) for x,_,z in a.v])


def drop_bolt(a,bolts):
    """The left leaf is usually parked. The throw on the small bent handle
    clears the kick plate, and the bottom pin seats in the sill."""
    y=-B.DOOR_SIZE[1]*.5
    u=-.082
    axis=V((u,y-.042,0))
    a.rod(axis+.016*Z,axis+.499*Z,.012,'Scutcheon',10)
    a.rod(axis+.046*Z,axis+.213*Z,.0124,'Kick',10)
    for h in (.126,.382):
        p=axis+h*Z
        a.box(p+.027*Y,(.098,.036,.056),'Iron')
        a.rod(p-.035*Z,p+.035*Z,.024,'Kick',12)
        a.rod(p+.032*Z,p+.039*Z,.026,'Scutcheon',12)
        for side in (-1,1):
            nut(bolts,p+.036*side*X+.008*Y,.008,'Oxide' if h<.2 else 'Enamel')
    a.tube([axis+k*Z-t*X for k,t in ((.488,0),(.51,0),(.523,.005),
             (.529,.015),(.529,.119))],.012,'Kick',10)
    a.rod(axis+.529*Z-.118*X,axis+.529*Z-.036*X,.015,'Scutcheon',10)
    a.rod(axis+.521*Z-.102*X,axis+.496*Z-.102*X,.015,'Iron',10)
    a.box(axis+.49*Z-.102*X+.023*Y,(.038,.063,.022),'Kick')


def doors():
    portal()
    threshold()
    w,d,h=B.DOOR_SIZE
    y=-d/2
    rng=random.Random(SEED+3)
    a=Batch('Door_hardware')
    bolts=Batch('Door_fixings')
    drop_bolt(a,bolts)
    for s in (-1,1):
        door_leaf(s)
        impact_plate(s)
        pull(a,bolts,s)
        for i in range(N_HINGES): hinge(a,bolts,s,i)
        # Flush meeting stile with heat-darkened rivets. Slight wander in pitch.
        a.box((s*.03,y-.003,1.492),(.043,.0064,2.339),'Iron')
        a.box((s*w/4,y-.006,2.623),(w/2-.066,.012,.078),'Iron')
        for x in (.032,w/2-.047):
            for j in range(18):
                z=.348+j*.128+rng.uniform(-.006,.006)
                if x>1 and min(abs(z-zh) for zh in HINGE_Z)<.082:continue
                pin(bolts,(s*(x+rng.uniform(-.002,.002)),y-(.006 if x<1 else 0),z),
                    .0115,rng.choice(('Scutcheon','Kick','Iron','Enamel','Oxide')))
        for j in range(11):
            x=.081+j*.132
            pin(bolts,(s*x,y-.012,2.624),.011,'Scutcheon' if j not in (2,5,8) else 'Oxide')
            if j%2==0:
                for z in (.081,.268):
                    pin(bolts,(s*x,y-.0095,z),.010,'Kick' if j%4 else 'Enamel')
    a.finish(.0008,1,B.DOOR)
    bolts.finish(c=B.DOOR)

def colour_attribute(ob,name,values):
    data=ob.data.color_attributes.new(P+name,'FLOAT_COLOR','POINT')
    data.data.foreach_set('color',np.asarray(values,np.float32).ravel())

def plank(deck,uv,tones,rng,bank,row,index,ends,fix):
    """Mill a plank in transverse sections. A rolled nose, checks running
    in from either end and a sliver splitting away under a bowed seat.
    """
    a,b=ends
    y,z=B.ROWS[row]
    width=B.ROW_DEPTH/N_SLATS
    y+=(index-1)*width
    new=(bank,row,index) in REPAIRS
    mat='Renewed' if new else 'Ash'
    split=(bank,row,index)==WARP
    t=.076 if not index else .069
    r=width*.5-.003
    # Leave a sharper lower arris where the tongue meets the angle iron.
    # The last points run back in beneath the edge of the old split.
    cross=[(-r+.004,-t*.5),(r-.003,-t*.5),(r,-t*.5+.003),
           (r,t*.5-.004),(r-.004,t*.5),(.019,t*.5),(-r+.019,t*.5),
           (-r+.008,t*.5-.002),(-r+.002,t*.5-.006),(-r,t*.5-.013),
           (-r,t*.5-.024),(-r,-t*.5+.009),(-r+.001,-t*.5+.004)]
    if split:cross[11:11]=[(-r,.007),(-r+.001,.006),(-r,.005)]
    # Timbers finish just short of an end guard.
    a+=rng.uniform(.002,.006)
    b-=rng.uniform(.002,.008)
    vals=[a,a+.018,a+.067,b-.067,b-.018,b]
    for l in fix:
        vals.extend(l+e for e in (-.041,0,.043) if a+.074<l+e<b-.074)
    for x in np.linspace(a+.18,b-.132,47 if not index else 9):
        if all(abs(k-x)>.025 for k in vals):vals.append(float(x))
    if split:
        for x in np.linspace(b-1.164,b-.109,57):
            if all(abs(k-x)>.009 for k in vals):vals.append(float(x))
    vals.sort()
    phase=rng.uniform(-1.6,1.6)
    hue=rng.uniform(.87,1.18)
    # Deep in the recess, read a mass and a broken rim of wood at the
    # front of each tier. The back bank keeps less colour than the west.
    drift=((.73,.72,1.01,.64,.63),(.81,.55,.71,.96,.62))[bank][row]
    if new:hue=.944 if bank else 1.062
    roll=rng.uniform(-.0016,.001)
    grey=drift*(rng.uniform(.86,1.16) if not new else 1.034)
    rings=[]
    for x in vals:
        end=min(x-a,b-x)
        screw=min(abs(x-q) for q in fix)
        # The split runs along the grain at the edge which has sprung free.
        buckle=exp(-((x-b+.548)/.253)**2) if split else 0.
        fissure=buckle*(.91+.09*sin(21*x))
        bow=(.0031+.0024*sin(6*x+phase))*min(1,5*screw)
        wobble=rng.uniform(-.0009,.0009)+.0012*cos(x*4+phase)
        chip=rng.uniform(.003,.008) if rng.random()<.095 else rng.uniform(.0,.0016)
        # A separate little pocket of missing wood, just on the nose.
        bruise=exp(-((x-a-.229*(b-a)-.146*row)/.088)**2) if not index else 0.
        chip+=bruise*.009*(.71+.29*sin(54*x))
        if split:chip*=1.49
        if new:chip*=.22
        iron=exp(-screw/.042)
        k=(1-.56*exp(-end/.074)-.414*iron)*grey
        k*=1.-.56*bruise+.161*sin(13*x+phase)*sin(6.13*x+.62*row)
        if new:
            # Rust from the old clamp bled into the new wood.
            k*=1.-.19*exp(-screw/.077)-.23*exp(-((x-b+.62)/.061)**2)
        polish=.58+.26*sin(3.3*x+phase)+.24*cos(7*x)+rng.uniform(-.12,.061)
        ring=[]
        for j,(dy,dz) in enumerate(cross):
            front=.5-dy/width
            wear=chip if j in (6,7,8,9) else 0.
            d=dy+wobble+wear*.611
            cell=dz+roll*dy/.071-bow-wear+.0005*sin(7*x+j)
            cell+=buckle*front**1.72*(.039 if j<=11 else .031)
            if split and 11<=j<=13:
                cell+=buckle*.0008*sin(25*x)
                if j==12:d+=fissure*.035
            ring.append((x,y+d,z+cell))
            # The scan spans .762 m. Advance across the source at each
            # repeat along x, so no two repairs use the same knot or chip.
            uv.append((x/.792+phase,
                       (d+.009-dz*.92)/.762+.068*x+phase+sin(2.1*x+phase)*.038))
            # The sloping edge is smoother and paler under old coats of wax.
            q=k
            if j in (7,8,9):q*=1.+(.57 if new else .99)*polish
            if j==10:q*=1.+.21*polish
            # Remnants of a dark line of shellac, rubbed off at handholds.
            if j in (8,9,10,11) and not new:
                q*=.78+.40*polish+.18*cos(14*x+phase)
            if j==11 and not split:q*=.74
            if j in (0,len(cross)-1):q*=.67
            if j==len(cross)-2:q*=.79
            if j==12 and split:q*=1-.96*fissure
            # Drops from the bracket leave narrow dark trails through
            # the chalky top coat, seen in profile at the seat nose.
            if j>5 and not index and not new:
                q*=1.-.22*iron
                if j in (8,9,10):
                    q*=1.-min(1.,chip/.009)*.56
            tint=iron*1.07 if j>5 else iron*.14
            q=max(.028,q)
            tones.append((q*hue*(1+tint),q*(1-.36*tint),q*(1.96-hue)*(1-.61*tint),1))
        rings.append(ring)
    deck.rings(rings,mat)

def steel_frame(a,bolts,bank,i,x,rows):
    """Stepped, welded trestle. The first one stops below the locker pocket."""
    y0,z0=rows[0]
    yn,zn=rows[-1]
    legs=(0,len(rows)-1)
    # Pale webs of the original rakers, with the angle facing the aisle.
    # A replacement has never been painted.
    web='Kick' if (bank,i)==(1,2) else 'Trestle'
    a.rail((x,y0+.059,z0-.269),(x,yn+.196,zn-.145),.062,.099,web)
    side=-1 if bank else 1
    a.rail((x+side*.031,y0+.048,z0-.281),(x+side*.031,yn+.185,zn-.157),
           .014,.132,'Iron')
    for j,(y,z) in enumerate(rows):
        if j in legs:
            end=y+.10
            a.box((x,end,(z-.091)/2),(.068,.072,z-.091),web if j==0 else 'Iron')
            a.box((x,end,.014),(.155,.205,.028),'Kick' if (i+bank+j)%3==0 else web)
            a.box((x,end,.039),(.084,.086,.032),'Oxide' if not j else 'Iron')
            # Foot plate upstand and rolled strengthening rib of the front
            # upright. The support runs right down to the floor between bolts.
            if not j:
                a.box((x,end-.035,.159),(.017,.014,.238),'Kick')
                a.box((x,end-.036,.072),(.083,.014,.056),web)
            for s in (-1,1):
                nut(bolts,(x,end+.075*s,.028),.010,'Oxide' if (i+j)%3==2 else 'Kick',Z)
        else:
            a.box((x,y+.089,z-.18),(.047,.055,.204),web)
        a.rail((x,y-.175,z-.088),(x,y+.116,z-.251),.046,.041,
               web if (j+i+bank)%4 else 'Enamel')
        a.box((x,y,z-.0615),(.075,.415,.05),'Iron')
        a.box((x,y-.199,z-.071),(.085,.026,.076),
              'Oxide' if (i,j) in ((1,3),(2,0)) else 'Kick' if 2*i+j in (1,3,7,9) else web)
        for l in (-1,0,1):
            a.box((x,y+.137*l,z-.039),(.104,.082,.009),'Iron')
            bolts.rod((x,y+.137*l,z-.041),(x,y+.137*l,z+.036),.0042,'Iron',6)
            pin(bolts,(x,y+.137*l,z+(.037 if l==-1 else .034)),.009,
                'Kick' if (i+j+l)%3 else 'Oxide',Z)
        # Brace the lower channels against racking. Two pairs at the
        # wider spans, shorter single stays at the back and end frames.
        # They lean out to meet the angle behind the leading board.
        if (i==2 and j<3) or (i==1 and j<2):
            directions=(-1,1)
        elif i==0 and not j:
            directions=(1,)
        elif (i==3 and j in (0,2,4)) or (i==2 and j==4):
            directions=(-1,)
        else:
            directions=()
        for sign in directions:
            span=.205 if i==1 or j>1 else .284
            p=V((x+sign*.018,y+.073,z-.251))
            q=V((x+sign*span,y-.154,z-.075))
            tone='Trestle' if (j+bank+i)%4 else 'Kick'
            a.rail(p,q,.033,.048,tone)
            a.box(q,(.089,.038,.024),'Oxide' if (j+i)%4==2 else 'Iron')
            pin(bolts,q-.019*Y,.010,'Kick')
        # Dark gusset and fastener at the exposed end of each channel
        nut(bolts,(x,y-.212,z-.069),.012,'Oxide' if (i+j)%3 else 'Enamel')
    # Floor tie and the back stays of the steel sections
    a.box((x,(yn+y0)/2+.102,.088),(.045,yn-y0,.052),'Iron')
    a.rail((x,yn+.11,.521),(x,yn-.516,.098),.037,.04,'Kick')

def banks():
    for bank,(x0,x1) in enumerate(B.BLEACHERS):
        tag='AB'[bank]
        if not bank:x1=B.STAIR_X-B.STAIR_W/2-.015
        frames=[x0+.131+i*(x1-x0-.262)/(N_FRAMES-1) for i in range(N_FRAMES)]
        if not bank:frames[1]=B.RECESS_X+.187
        a=Batch('Stand_'+tag)
        bolts=Batch('Coach_bolts_'+tag)
        for i,x in enumerate(frames):
            rows=B.ROWS[:3] if not bank and i==0 else B.ROWS
            steel_frame(a,bolts,bank,i,x,rows)
        rng=random.Random(SEED+bank)
        for i,(y,z) in enumerate(B.ROWS):
            l=B.RECESS_X if i>=3 and bank==0 else x0
            fix=[x for x in frames if x>l]
            m=Batch('Seat_'+tag+str(i+1))
            uv=[]
            tints=[]
            for j in range(N_SLATS):
                if j==0 and (bank,i) in ((0,3),(1,0)):
                    # Staggered butt joint over an existing channel. Each cut
                    # has a different end grain. A coupling bridges the gap.
                    joint=fix[1]
                    plank(m,uv,tints,rng,bank,i,j,(l,joint-.004),fix)
                    plank(m,uv,tints,rng,bank,i,j,(joint+.004,x1),fix)
                    a.box((joint,y-.224,z),(.225,.013,.061),'Oxide' if bank else 'Kick')
                    a.box((joint,y-.153,z+.038),(.148,.139,.007),'Iron')
                    for k in (-1,1):
                        nut(bolts,(joint+k*.075,y-.230,z),.012,'Scutcheon')
                else:plank(m,uv,tints,rng,bank,i,j,(l,x1),fix)
            ob=m.finish()
            imprint(ob,uv)
            colour_attribute(ob,'Endgrain',tints)
            # A narrow unpainted heel on the front edge, recessed between supports
            for j,(left,right) in enumerate(zip(fix,fix[1:])):
                mid=(left+right)/2
                a.box((mid,y-.161,z-.057),(right-left-.071,.039,.035),
                      'Kick' if (i+2*j+bank)%5==1 else 'Iron')
            for j,x in enumerate(fix):
                # The small steel straps prevent checking at the ends.
                if j in (0,len(fix)-1) or (bank==0 and j==1 and i==2):
                    a.box((x,y-.224,z),(.048,.009,.077),'Kick')
                    a.box((x,y-.202,z+.035),(.048,.049,.009),'Kick')
                    a.box((x,y-.202,z-.036),(.048,.049,.009),'Kick')
                    for off in (-.021,.021):pin(bolts,(x,y-.228,z+off),.0075,'Oxide')
        # One shallow diagonal from the back feet keeps the frame from racking.
        for i,(l,r) in enumerate(zip(frames,frames[1:])):
            if i==0 and not bank:continue
            last_y,last_z=B.ROWS[-1]
            lo,hi=(l,r) if i%2 else (r,l)
            a.rail((lo,last_y+.113,.225),(hi,last_y+.113,last_z-.172),.027,.032,'Kick')
        a.finish(.002,1)
        bolts.finish()
    stair()

def stair():
    x,w=B.STAIR_X,B.STAIR_W
    y0,z0=B.ROWS[0]
    run=(B.ROWS[1][0]-y0)/2
    rise=(B.ROWS[1][1]-z0)/2
    yf=y0-run-.056
    a=Batch('Aisle')
    tie=Batch('Aisle_splices')
    lips=Batch('Tread_lips')
    uv=[]
    # Five half-rises, followed by a last step up to the third bench.
    for i in range(N_STEPS):
        y=yf+i*run
        z=(i+1)*rise
        last=.154 if i==N_STEPS-1 else 0.
        a.box((x,y+run/2+last/2,z-.013),(w-.072,run+last,.026),'Kick')
        lips.box((x,y+.011,z-.033),(w-.065,.023,.066),'Tread')
        uv.extend([((v[0]-x)/(w-.065)+.5,(i+.5+(v[2]-z+.033)/.069)/N_STEPS)
                   for v in lips.v[-8:]])
        a.box((x,y+.046,z-.052),(w-.089,.05,.032),'Iron')
        a.box((x,y+run+last-.013,z+.001),(w-.074,.027,.033),'Iron')
        # Non-slip tread inserts with the grit worn through in the middle.
        for j in range(4):
            a.box((x,y+.046+j*.039,z+.002),(.516,.021,.005),'Dark')
        for s in (-1,1):
            xx=x+s*(w/2-.073)
            a.box((xx,y+.084,z-.062),(.056,.154,.065),'Iron')
            nut(tie,(xx,y,z-.033),.0085,'Kick')
    ye=yf+N_STEPS*run
    imprint(lips.finish(.003,2),uv)
    for s in (-1,1):
        q=x+s*(w/2-.03)
        # Side channels. Mitred ends sit flat on the shoe plates.
        contour=[(yf-.04,.018),(yf+.085,.018),(ye+.133,N_STEPS*rise-.039),
                 (ye+.133,N_STEPS*rise+.008),(ye-.051,N_STEPS*rise+.008),
                 (yf-.04,.165)]
        a.rings([[(q+u,y,z) for y,z in contour] for u in (-.019,.019)],'Iron')
        a.box((q,yf+.032,.012),(.056,.22,.024),'Kick')
        a.box((q,ye-.069,(N_STEPS*rise-.084)/2),(.051,.059,N_STEPS*rise-.084),'Iron')
        a.box((q,ye-.069,.015),(.056,.22,.03),'Iron')
        a.box((q,(ye+yf)/2,.076),(.048,ye-yf-.121,.041),'Iron')
        for zz in (yf-.048,ye-.145):nut(tie,(q,zz,.025),.011,'Oxide',Z)
        for i in range(N_STEPS):
            z=rise*(i+1)
            y=yf+run*i
            a.rail((q,y+.018,z-.018),(q,y+.118,z-.123),.036,.032,'Kick')
    a.finish(.0022,1)
    tie.finish()
    handrail(q,yf,ye,N_STEPS*rise)

def handrail(q,f,b,height):
    m=Batch('Pipe_rail')
    # Forged return bends down into the channel at both ends.
    f+=.047
    b-=.048
    p=V((q,f,1.042))
    r=V((q,b,height+1.004))
    d=(r-p).normalized()
    a0=V((q,f,.094))
    a1=V((q,b,height-.082))
    path=[a0]
    for a,c,g in ((p-.065*Z,p,p+.067*d),(r-.163*d,r,r-.163*Z)):
        for j in range(9):
            t=j/8
            path.append(a*(1-t)**2+2*c*t*(1-t)+g*t*t)
    path.append(a1)
    m.tube(path,.022,'Enamel',16)
    # Grip burnish and a tubular knee rail.
    m.rod(p+.093*d,r-.178*d,.0226,'Scutcheon',14)
    m.rod(p-Z*.48,r-Z*.48,.0115,'Kick',10)
    for i,c in enumerate((a0,a1)):
        m.rod(c-.023*Z,c+.091*Z,.030,'Kick',14)
        m.rod(c+.085*Z,c+.096*Z,.036,'Iron',14)
        m.rod(c-.011*Z,c+.023*Z,.041,'Iron',14)
        nut(m,c+.063*Z-.028*Y,.007,'Kick')
        m.rod(c+.284*Z,c+.307*Z,.024,'Oxide' if i else 'Kick',14)
    m.finish()

def louvre(a,x,y,z,n=N_SLOTS):
    # Pressed hoods with a shadow gap. The cheeks taper into the sheet.
    # One slot near the top has been levered up at the left.
    width=.315
    for i in range(n):
        t=z-.047*i
        a.box((x,y+.009,t-.002),(width,.009,.035),'Dark')
        section=[]
        for sx,k in ((-.50,.003),(-.46,.97),(-.338,1),(-.245,1),(-.20,1),
                     (-.143,1),(.1,1),(.46,1),(.50,.003)):
            bend=.013*exp(-((sx+.245)/.089)**2) if i==1 and x<0 else 0.
            drop=.0016*sin(8*sx+i+6*x)+.0008*cos(9*sx+i)
            u=x+width*sx
            v=y-.019*k-.64*bend
            a0=t-.006+bend+drop
            section.append([(u,y+.002,t+.017),(u,v,a0),
                            (u,v,a0-.005),(u,y+.002,t+.01)])
        a.rings(section,'Locker_skin')
        a.box((x,y+.006,t-.028),(width,.016,.012),'Locker_skin')
    for dx in (-.163,.163):
        a.box((x+dx,y-.001,z-.119),(.013,.012,.28),'Locker_skin')

def broken_hasp(a,x,y,z):
    # A short bent staple and escutcheon. Bore actually through the metal.
    q=V((x,y,z))
    n=18
    start=len(a.v)
    for i in range(n):
        t=i*2*pi/n
        d=cos(t)*X+sin(t)*Z
        r=.0143+.0021*sin(6*t+.3)
        e=.0248/max(abs(cos(t)),abs(sin(t)))
        a.v.extend([q+r*d-.011*Y,q+e*d-.011*Y,q+e*d,q+r*d])
        p=start+i*4
        nextp=start+(i+1)%n*4
        for k in range(4):
            l=(k+1)%4
            a.face((p+k,p+l,nextp+l,nextp+k),'Pull' if k==0 and i<11 else 'Enamel' if i%5 else 'Oxide')
    a.box(q+.014*Y,(.052,.022,.054),'Dark')
    a.box(q+.026*Z+.007*Y,(.047,.034,.011),'Scutcheon')
    a.box(q-.025*Z+.007*Y,(.047,.034,.011),'Oxide')

def padlock(a,x,y,z):
    # The shackle is captive in the eye. Gravity draws it askew.
    c=V((x,y,z))
    a.box(c+.016*Y+.045*Z,(.039,.011,.051),'Kick')
    loop=[c+.044*Z+.01*Y-.029*Y*cos(t)+.009*Z*sin(t)
          for t in np.linspace(0,2*pi,14)]
    a.tube(loop,.004,'Iron',7)
    orient=Matrix.Rotation(.32,3,'Z')
    a.box(c,(.059,.031,.047),'Ochre',orient)
    a.box(c+.014*Z,(.061,.032,.009),'Oxide',orient)
    shackle=[c+orient@V((x,0,z)) for x,z in [(-.017,.019)]+
             [(-.017*cos(i*pi/10),.035+.017*sin(i*pi/10)) for i in range(11)]+[(.017,.016)]]
    a.tube(shackle,.004,'Enamel',8)

def locker():
    w,d,h=B.LOCKER_SIZE
    y=-d/2
    a=Batch('Locker')
    locks=Batch('Locker_latches')
    a.box((0,.023,h/2+.035),(w,d-.046,h-.07),'Iron')
    a.box((0,.017,.044),(w-.045,d-.054,.088),'Kick')
    a.box((0,0,h-.015),(w,d,.03),'Locker_skin')
    for u in (-w/2+.012,0,w/2-.012):
        a.box((u,y+.018,h/2+.028),(.023,.039,h-.077),'Kick')
    for side in (-1,1):
        x=side*w*.25
        # The two skins leave a continuous dark recess behind the louvres.
        a.box((x,y+.028,.937),(.464,.029,1.656),'Dark')
        a.box((x,y+.009,.776),(.448,.018,1.341),'Locker_skin')
        a.box((x,y+.009,1.730),(.448,.018,.068),'Locker_skin')
        for col in (-1,1):a.box((x+.191*col,y+.009,1.572),(.065,.018,.254),'Locker_skin')
        louvre(a,x,y,h-.125)
        for z in (.251,1.51):
            u=side*(w/2-.031)
            a.box((u,y-.003,z),(.034,.007,.124),'Iron')
            a.rod((u,y-.007,z-.058),(u,y-.007,z+.058),.009,'Kick')
        u=side*.086
        a.box((u,y-.005,1.108),(.064,.01,.172),'Kick')
        a.box((u,y-.011,1.115),(.047,.004,.088),'Dark')
        for z in (1.064,1.167):
            a.rod((u,y-.008,z),(u,y-.051,z),.009,'Kick')
        a.rod((u,y-.05,1.065),(u,y-.05,1.17),.01,'Locker_skin')
        for z in (1.043,1.183):pin(locks,(u,y-.011,z),.005,'Iron')
    ob=a.finish(.0017,1,B.LOCKER)
    imprint(ob,[(p[0]/w+.5,p[2]/h) for p in a.v])
    broken_hasp(locks,-.086,y-.022,.971)
    padlock(locks,.086,y-.023,.941)
    locks.finish(c=B.LOCKER)

def case_skin():
    # Five variations in a single atlas. Each has four cuts for the front,
    # hinges, short sides and lid. Hardware shadows belong on just one face.
    w,d,h=CASE_SIZE
    shape=(N_CASES*192,320*4)
    rng=np.random.default_rng(SEED+5)
    def f(a,b):return field(rng,shape,a*4,b)
    g=.6*f(13,41)+.37*f(36,79)+.21*f(57,210)
    fines=.53*f(89,231)+rng.standard_normal(shape,dtype=np.float32)*.52
    runs=.44*f(117,18)+.48*f(39,14)
    j=np.arange(shape[1],dtype=np.float32)[None,:]
    face=j//320
    x0=(j%320-159.5)/320*w
    x=np.abs(x0)
    k=np.arange(shape[0],dtype=np.float32)[:,None]
    z=(k%192+.5)/192*h
    col=np.repeat(np.array(CASE_COLOURS,np.float32),192,axis=0)
    coarse=.47*f(4,16)+.34*f(12,18)+.18*f(22,40)
    paint=col[:,None,:]*(1+.121*g+.094*fines+.102*runs+.16*coarse)[...,None]
    dist=np.minimum(np.minimum(z,h-z),.5*w-x)
    age=clip(1.15-dist/.022+.33*g+.53*fines)
    rub(paint,age*.74,[47,46,39])
    rub(paint,clip(2.4*(age+.41*fines+.37*coarse-1.1)),[145,130,97])
    # Corners with the plating worn away. Low tide on the two bottom boxes.
    plate=(face!=3)*clip(1.22-(.5*w-x)/.057+.26*fines)
    rub(paint,clip(plate+.16*runs-.04)*.62,[45,48,40])
    grime=(k<384)*clip(1.-z*15+.27*g+.14*runs)
    rub(paint,grime*.78,[38,37,30])
    # A lighter strip in the shadow of the rim and dark handling marks.
    handle=np.exp(-((x-.086)/.027)**2-((z-.118)/.042)**2)
    clasp=np.exp(-((x-.179)/.029)**2-((z-.207)/.072)**2)
    hinge=np.exp(-((x-.147)/.054)**2-((z-.21)/.071)**2)
    use=(clasp+.62*handle)*(face==0)+hinge*(face==1)
    rub(paint,clip(use*(.74+.32*runs+.16*fines)),[39,38,32])
    rub(paint,(face!=3)*clip(1.-abs(z-.236)/.014+.13*fines)*.78,[31,35,29])
    rub(paint,(face!=3)*clip(1.-abs(z-.272)/.018+.18*g)*.42,[104,112,96])
    # Tiny edge dings, concentrated at the meeting lips.
    rubbed=clip(.99-np.minimum(abs(z-.276),abs(z-.055))/.014+.57*fines+.17*g)
    rub(paint,clip(1.75*(rubbed+g*.42-.87)),[100,86,66])
    # The returning handle strikes a narrow crescent across the pressed
    # plate. Scuffed metal near the lower stops, greasy under the pivots.
    lip=z-.108-.012*(x/.091)**2+.0021*fines
    slot=(face==0)&(x<.111)&(z>.096)&(z<.184)
    rub(paint,slot*clip(.41+g*.24+fines*.08),[50,56,46])
    bloom=clip(1.39-abs(lip)*116+.31*fines+.16*runs)
    rub(paint,slot*bloom*clip(.64+.32*g),[114,96,70])
    rub(paint,slot*clip(1.-abs(z-.178)*173+.35*fines),[97,104,91])
    # Buckled corners and the chalky underlayer exposed where the
    # upper pair slid back and forth. Rounded edge of the pressed lid.
    shoulder=clip(1.28-abs(z-.292)*64+.23*fines)
    rub(paint,shoulder*clip(.49-.54*runs+.35*g),[143,144,124])
    bloom=clip(.75*coarse+.46*g+.31*fines+.26*runs+.83*age-.89)
    rub(paint,bloom,[131,118,92])
    rub(paint,clip((bloom-.56)*3.),[86,53,33])
    # A fresh zinc lid on the lowest right case.
    lid=(k>=192)&(k<384)&(z>.25)
    rub(paint,lid*clip(.63+.25*coarse+.24*runs),[131,131,114])
    # Hairline scratches where one box slid off the stack.
    spot=rng.uniform([-.214,.044],[.224,.295],(N_CASES,18,2))
    for i in range(N_CASES):
        for n,(cx,cz) in enumerate(spot[i]):
            xs=slice((n%4)*320,(n%4+1)*320)
            zs=slice(i*192,(i+1)*192)
            q=x0[:,xs]-cx
            scratch=clip(.96-(q/rng.uniform(.026,.118))**2
                         -abs(z[zs]-cz+q*rng.uniform(-.95,.77))/.0052+.28*fines[zs,xs])
            rub(paint[zs,xs],scratch,rng.choice(((33,37,32),(149,138,107),(121,79,56))))
    # A packing strip was peeled off the back of one. No lettering remains.
    v=z+.041*x0+.003*fines+.001*g
    label=(face==1)&(v>.062)&(v<.132)&(np.abs(x0+.028+.003*g)<.085)
    label[:384,:]=False
    label[576:,:]=False
    rub(paint,label*clip(.49+.19*fines+.24*g+.21*coarse),[131,120,93])
    m=surface('Case_facing','485650',.55,.23)
    nt=m.node_tree
    s=print_sheet(m,bitmap('Stored_equipment',paint/255.))
    v=nt.nodes.new('ShaderNodeTexCoord')
    v.location=(-1648,-262)
    scuff=noise(nt,vec_node(nt,v.outputs['Object'],(1.,1.2,8.5)),17,3,(-1004,-291))
    relief(nt,s,scuff,.8,.57)
    feed(nt,ramp_node(nt,scuff,.26,.70,.39,.81),s.inputs['Roughness'])

def clipped_box(a,c,d,r,m):
    w,h,t=(k/2 for k in d)
    poly=((-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
          (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r))
    a.rings([[V(c)+V((x,y,z)) for x,y in poly] for z in (-t,t)],m)

def crate_corners(a,fix,i):
    w,d,h=CASE_SIZE
    # Thin folded protectors on the rubbed vertical edges, clipped heel caps.
    for sx in (-1,1):
        for sy in (-1,1):
            x=sx*w*.5
            y=sy*d*.5
            metal=('Iron','Oxide','Scutcheon','Kick','Case')[(i+sx+sy)%5]
            section=[(-.045,.0045),(-.009,.0045),(.0045,-.009),(.0045,-.045),
                     (-.002,-.045),(-.002,-.012),(-.012,-.002),(-.045,-.002)]
            if sx*sy>0:section.reverse()
            a.rings([[(x+u*sx,y+v*sy,z) for u,v in section]
                     for z in (.016,.227)],metal)
            a.rings([[(x+u*sx,y+v*sy,z) for u,v in section]
                     for z in (.25,h-.005)],metal)
            for z in (.041,.194,.281):
                pin(fix,(x-.026*sx,y+sy*.0045,z),.0064,'Scutcheon' if (i+sy)%3 else 'Oxide',sy*Y,6)

def clasp(a,fix,i,s):
    # Draw catch, rubber isolator and a black over-centre lever.
    w,d,h=CASE_SIZE
    x=.179*s
    y=-d/2
    m='Scutcheon' if i in (0,2) else 'Iron'
    a.box((x,y-.004,.205),(.057,.01,.064),m)
    a.box((x,y-.005,.258),(.058,.012,.032),m)
    for dz in (.183,.264):
        for k in (-.019,.019):
            pin(fix,(x+k,y-(.009 if dz<.20 else .011),dz),.0047,'Kick',n=6)
    fix.rod((x-.025,y-.014,.205),(x+.025,y-.014,.205),.007,'Dark')
    loc=V((x,y-.019,.194))
    if i==3 and s>0:
        a.box(loc+V((0,-.004,.008)),(.023,.01,.052),m,Matrix.Rotation(-.73,3,'X'))
    else:
        a.box(loc,(.021,.01,.051),'Dark',Matrix.Rotation(-.09,3,'X'))
    path=[(x-.015,y-.015,.205),(x-.015,y-.02,.247),
          (x-.011,y-.02,.254),(x+.011,y-.02,.254),
          (x+.015,y-.02,.247),(x+.015,y-.015,.205)]
    if i==3 and s>0:
        # The toggle has been left hanging. The draw loop hangs from
        # the pivot, disengaged from the tongue on the lid.
        path=[(xv,yv-.008,.410-zv) for xv,yv,zv in path]
        path[0]=(x-.015,y-.015,.205)
        path[-1]=(x+.015,y-.015,.205)
    fix.tube(path,.0036,'Scutcheon' if i in (1,3) else 'Kick',6)

def carry_loop(a,fix,i):
    w,d,h=CASE_SIZE
    y=-d/2
    a.box((0,y-.003,.14),(.218,.008,.084),'Case_facing')
    for s in (-1,1):
        a.box((s*.083,y-.01,.15),(.039,.017,.039),'Iron')
        fix.rod((s*.063,y-.019,.148),(s*.104,y-.019,.148),.008,'Kick')
    mat='Oxide' if i==0 else 'Scutcheon'
    path=[(s*x,y+v,t) for s,x,v,t in
          ((-1,.085,-.02,.149),(-1,.085,-.031,.109),(-1,.074,-.032,.099),
           (1,.074,-.032,.099),(1,.085,-.031,.109),(1,.085,-.02,.149))]
    fix.tube(path,.005,mat,8)
    # Grips of the two oldest crates are bare. Creased leather wraps the rest.
    grip=('Leather','Scutcheon','Oxide','Leather','Leather')[i]
    point=V((0,y-.032,.099))
    if grip=='Leather':
        r=(.011,.013,.013,.011,.010,.013,.013,.011)
        pts=[point+X*t for t in (-.068,-.064,-.041,-.025,.021,.046,.063,.067)]
        fix.tube(pts,r,grip,10)
        for sign in (-1,1):
            for k in range(3):
                x=sign*(.035+.005*k)
                fix.rod(point+X*x,point+X*(x+.0018),.0137,'Rush',10)
    else:
        fix.tube([point+X*t for t in (-.069,-.059,.045,.068)],
                 (.009,.011,.010,.009),grip,9)
    for sign in (-1,1):
        fix.rod(point+X*.062*sign,point+X*.068*sign,.014,'Iron',10)
        for z in (.126,.171):pin(fix,(sign*.083,y-.007,z),.004,'Kick')

def case_uv(ob,i):
    # Project lid, ends and the less-handled back onto their own cuts. Never
    # let the orange shadow of a clasp stretch along the side of the box.
    w,d,h=CASE_SIZE
    mesh=ob.data
    uv=mesh.uv_layers.new(name=P+'Lay')
    data=np.zeros((len(mesh.loops),2),np.float32)
    for p in mesh.polygons:
        a,b,c=p.normal
        for j in p.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co
            if abs(c)>.63:
                u,v,face=x/w+.5,y/d+.5,3
            elif abs(a)>.63:
                u,v,face=y/d+.5,z/h,2
            else:
                u,v,face=x/w+.5,z/h,int(b>0.)
            data[j]=((face+.008+.984*u)/4,(i+.014+.972*v)/N_CASES)
    uv.data.foreach_set('uv',data.ravel())


def swages(fix,i):
    # Raised ribs pressed into the end sheets. Die radii and worn edges on
    # these shallow features matter in the grazing view towards the stack.
    w,d,h=CASE_SIZE
    for side in (-1,1):
        m='Iron' if i in (1,4) else 'Case'
        for lane in (-1,1):
            length=.148
            y=.085*lane
            q=V((side*w*.5,y,.135))
            rings=[]
            for x,r in ((-.002,.014),(.004,.011),(.007,.008),(.008,.005)):
                rings.append([q+V((side*x,side*r*cos(t),
                                  r*sin(t)+s*(length*.5-.014))) for s,offset in
                                   ((1,0),(-1,pi)) for t in
                                   [offset+pi*j/5 for j in range(6)]])
            fix.rings(rings,m)
        # A pair of riveted half-hinges peen over the end of the lid rail.
        for z in (.211,.259):
            for x in (-.024,.024):
                pin(fix,(side*.147+x,d/2+.008,z),.0051,'Kick',Y,6)
        # A narrow raised bead goes round the front carry recess.
        q=V((side*.122,-d*.5,.13))
        for s in (-1,1):
            pin(fix,q+.051*s*Z,.0054,'Oxide' if i==0 else 'Kick',-Y,6)
        fix.rod(q-.05*Z,q+.048*Z,.0035,'Case',8)

def case_strap(a,m):
    """A short webbing strap has replaced the broken left catch on No. 5.
    Screwed down behind the lid hinge, pulled up over the two battens and
    through a friction buckle on the front. Folded free end against the case.
    """
    w,d,h=CASE_SIZE
    x,y=-.171,-d/2
    q=V((x,y,0))
    keeper=q+.177*Z-.022*Y
    a.box(q+.156*Z-.008*Y,(.082,.015,.056),'Kick')
    a.box(q+.162*Z-.018*Y,(.041,.009,.057),'Buff')
    for s in (-1,1):
        pin(m,q+.028*X*s-.016*Y+.156*Z,.007,'Scutcheon')
        p=keeper+s*.026*X
        m.rod(p-.012*Z,p+.033*Z,.004,'Scutcheon',8)
    for i,t in enumerate((-.011,.009,.03)):
        p=keeper+t*Z
        m.rod(p-.026*X,p+.026*X,.0046,'Oxide' if i==0 else 'Scutcheon',8)
    # The warp is stretched against the battens, the cross section is
    # crowned where it folds and frazzled at the broken end.
    route=[(.235,.194),(.246,.236),(.236,.278),(.229,.296),(.219,.301),
           (.179,.304),(.13,.304),(.07,.304),(-.02,.304),(-.133,.304),(-.18,.304),
           (-.217,.30),(-.225,.293),(-.229,.25),(-.231,.22),(-.236,.206),
           (-.249,.195),(-.25,.185),(-.253,.159),(-.266,.136),(-.273,.102),
           (-.266,.078)]
    rings=[]
    for j,(v,z) in enumerate(route):
        t=j/(len(route)-1)
        v0,z0=route[max(0,j-1)]
        v2,z2=route[min(j+1,len(route)-1)]
        out=V((0,z2-z0,v0-v2)).normalized()
        c=V((x+.016*sin(3.25*t),v,z))
        curl=max(0.,(j-17)/4.)
        row=[]
        for side in (1,-1):
            for i in (-2,-1,0,1,2):
                u=side*.5*i
                k=.0024*side+.001*(1-u*u)+curl*.008*u
                tear=(.008*(u+.45*sin(9*u))) if j==len(route)-1 else 0
                row.append(c+u*.019*X+k*out-tear*Z)
        rings.append(row)
    m.rings([row[::-1] for row in rings],'Buff',True)
    for i,p in enumerate(rings[-1][:5]):
        if i==2:continue
        m.tube([p,p-.011*Z-.006*Y,p-.017*Z+.005*(i-2)*X],.0012,'Buff',5)
    a.box((x,.231,.197),(.074,.023,.035),'Kick')
    for s in (-1,1):pin(m,(x+.025*s,.242,.197),.006,'Enamel',Y)


def cases():
    case_skin()
    cx,cy,cz=B.CRATES
    w,d,h=CASE_SIZE
    for i,(dx,dy,level,turn) in enumerate(CASE_POSES):
        c=(cx+dx,cy+dy,cz+h*level)
        a=Batch('Crate_'+str(i+1))
        clipped_box(a,(0,0,.122),(w,d,.222),.012,'Case_facing')
        clipped_box(a,(0,0,.268),(w,d,.056),.014,'Case_facing')
        clipped_box(a,(0,0,.013),(w-.012,d-.014,.026),.016,'Iron')
        clipped_box(a,(0,0,.024),(w+.008,d+.007,.027),.012,'Case')
        clipped_box(a,(0,0,.235),(w-.008,d-.006,.011),.012,'Dark')
        clipped_box(a,(0,0,.248),(w+.006,d+.007,.013),.012,
                    ('Case','Scutcheon','Iron','Kick','Case')[i])
        for s in (-1,1):
            a.box((0,s*.154,h-.008),(w-.04,.046,.016),'Case')
            a.box((s*.147,d/2+.003,.235),(.089,.01,.078),'Iron')
            a.rod((s*.147-.037,d/2+.01,.236),(s*.147+.037,d/2+.01,.236),.011,'Kick')
        fix=Batch('Crate_catches_'+str(i+1))
        for s in (-1,1):
            if i==4 and s==-1:case_strap(a,fix)
            else:clasp(a,fix,i,s)
        crate_corners(a,fix,i)
        carry_loop(a,fix,i)
        swages(fix,i)
        ob=a.finish(.0019,1,c,turn)
        case_uv(ob,i)
        fix.finish(c=c,turn=turn)

def brush_head(c):
    w=BROOM_WIDTH
    a=Batch('Broom_stock')
    clipped_box(a,(0,0,.102),(w,.087,.044),.012,'Ocre')
    a.box((0,-.041,.092),(w-.016,.008,.011),'Leather')
    # Socket, two riveted ears and the remains of mustard lacquer on the block
    a.box((0,0,.127),(.108,.069,.008),'Kick')
    rng=random.Random(SEED+71)
    for s in (-1,1):
        nut(a,(s*.039,0,.130),.009,'Kick',Z)
        for _ in range(14):
            t=rng.random()
            x=s*(w/2-.013-t**3*.13)
            z=.093+.028*rng.random()
            a.box((x,-.0434,z),(.004+.021*rng.random(),.002,.006),
                  rng.choice(('Leather','Hair','Kick')))
    a.finish(.00064,1,c,BROOM_TURN)
    a=Batch('Broom_tufts')
    # Broomcorn develops a set where the broom has leaned on the pier.
    # A row of bent, uneven flyaways emerges from the fuller bundles.
    nx,ny=TUFTS
    hair=('Hair','Hair','Cane','Rush','Rush','Hair')
    for i in range(nx):
        for j in range(ny):
            u=(i/(nx-1)-.5)*2
            v=(j/(ny-1)-.5)*2
            x=(w*.5-.017)*u+rng.uniform(-.0013,.0014)
            y=.029*v+rng.uniform(-.001,.001)
            root=V((x,y,.083))
            sweep=.008+.008*sin(x*15)-.002*cos(3*u)
            wear=(.008+.005*u)*abs(u)**6
            end=V((x+.024*u**3-sweep+rng.uniform(-.007,.006),
                   y+.018*v-.006+rng.uniform(-.008,.008),
                   max(.0,wear+rng.uniform(-.003,.005))))
            bend=V((rng.uniform(-.0045,.004),rng.uniform(-.006,.003),0))
            rings=[]
            phase=rng.random()*pi
            for t,r in ((0,.0101),(.28,.010),(.73,.0089),(1,.0079)):
                center=end.lerp(root,t)+bend*sin(t*pi)
                center.x+=sweep*.36*sin(t*pi)
                rings.append([center+V((r*cos(phase+q*pi/3),r*sin(phase+q*pi/3),0))
                              for q in range(6)])
            a.rings(rings,rng.choice(hair))
            if j==0 or i in (0,nx-1):
                for n in range(5):
                    p=end+V((rng.uniform(-.012,.013),rng.uniform(-.017,.0),
                             rng.uniform(-.004,.008)))
                    p.z=max(.00079,p.z)
                    direction=V((.3*u,-1,0)).normalized()
                    path=[p,p.lerp(root,.2)+.55*bend+direction*rng.uniform(.002,.008),
                          p.lerp(root,.52)+bend,root]
                    thin=rng.uniform(.00056,.00121)
                    a.tube(path,(thin*.65,thin,thin,thin),rng.choice(hair),4)
    a.finish(c=c,turn=BROOM_TURN)

def broom():
    x=B.PIERS[1]
    c=V((x-.701,B.PLINTH_Y-.392,0.))
    brush_head(c)
    base=c+.125*Z
    tip=V((x-.468,B.PIER_Y-.01405,1.511))
    direction=(tip-base).normalized()
    a=Batch('Broom_handle')
    # Two areas of lost lacquer under the old handler's palms.
    # A stretch of brown heartwood and a faded section under the lower grip.
    for low,high,hue in ((0,.17,'Leather'),(.17,.51,'Ocre'),(.51,.67,'Cane'),
                         (.67,.685,'Leather'),(.685,.816,'Ocre'),(.816,1.,'Leather')):
        a.rod(base.lerp(tip,low),base.lerp(tip,high),.0145,hue,14)
    a.tube([base+p*direction for p in (0,.018,.073,.081,.094)],
           (.029,.026,.021,.021,.018),'Kick',14)
    for side in (-1,1):
        end=base+Matrix.Rotation(radians(BROOM_TURN),3,'Z')@(side*.167*X)
        a.rail(end,base+direction*.144,.009,.005,'Kick')
        a.rod(end-.005*Z,end+.005*Z,.011,'Iron')
        pin(a,end+.005*Z,.006,'Kick',Z)
    for k in (.118,.137):a.rod(base+direction*k,base+direction*(k+.012),.017,'Oxide')
    # The ferrule holds a worn rubber collar. Tape has unwound just enough
    # to see a line of lacquer between the last two turns.
    a.rod(tip-.317*direction,tip-.242*direction,.01485,'Leather',14)
    a.rod(tip-.215*direction,tip-.182*direction,.0152,'Iron',14)
    p=direction.cross(X).normalized()
    u=direction.cross(p).normalized()
    bands=[]
    for i in range(73):
        phi=i*pi/8
        radial=p*cos(phi)+u*sin(phi)
        width=.006+.0004*sin(phi*3)
        centre=tip+direction*(-.31+i*.0011+.0015*sin(phi))
        cross=[(.01432,-width),(.0164,-width),(.0164,width),(.01432,width)]
        bands.append([centre+radial*r+direction*z for r,z in cross[::-1]])
    a.rings(bands,'Rush')
    a.tube([tip+direction*k for k in (-.052,-.051,-.047,-.006,-.003,0)],
           (.0155,.0173,.0167,.0167,.0162,.0142),'Dark',14)
    a.finish()

def chair_post(side,rear,z):
    # Continuous uprights, slightly splayed feet and a rake to the back.
    low=max(0.,1-z/.424)
    return V((side*(.183+.017*low),
              .193+.019*low+.133*max(z-.424,0.) if rear else -.165-.017*low,z))

def chair_frame():
    a=Batch('Chair_stiles')
    for side in (-1,1):
        for rear in (0,1):
            rings=[]
            for z in ((0,.034,.119,.256,.382,.432,.58,.734,.829) if rear
                      else (0,.041,.137,.292,.373,.431)):
                q=chair_post(side,rear,z)
                thick=.015+.004*min(z/.35,1.)
                r=thick+.002
                points=[(-thick,-r),(thick,-r),(thick,r),(-thick,r)]
                rings.append([q+V((x,y,0)) for x,y in points])
            a.rings(rings,'Pale')
        # Side stretchers sag very slightly at the old glue joints.
        for z,d in ((.115,.03),(.407,.052)):
            rail=[]
            c=chair_post(side,0,z)
            b=chair_post(side,1,z)
            for j in range(9):
                t=j/8
                p=c.lerp(b,t)
                p.z+=(.009 if z<.2 else .002)*sin(pi*t)
                rail.append([p+V((x,0,u)) for x,u in
                            ((-.012,-d*.5),(-.012,d*.5),(.012,d*.5),(.012,-d*.5))])
            a.rings(rail,'Pale')
    for rear in (0,1):
        a.rail(chair_post(-1,rear,.407),chair_post(1,rear,.407),.024,.051,'Pale')
    ob=a.finish(.0025,2,CHAIR,CHAIR_TURN)
    imprint(ob,[(z/.75+.193,(x+.8*y)/.757) for x,y,z in a.v])
    tones=[]
    for x,y,z in a.v:
        scar=(.21 if z<.056 else .68 if z>.586 else .86)
        if abs(z-.25)<.069:scar*=.51
        if abs(y)<.144 and z<.21:scar=1.12
        tones.append((scar,scar,scar,1.))
    colour_attribute(ob,'Lacquer',tones)

def chair_shell():
    a=Batch('Chair_shell')
    nails=Batch('Chair_fixings')
    back=[]
    seat=[]
    for j in range(35):
        u=j/17-1
        x=.223*u
        y=.218+.022*(1-u*u)
        z=.863-.009*u*u-.017*abs(u)**21
        z-=.006*exp(-((u-.648)/.081)**2)+.0015*sin(17*u)
        bottom=.637+.009*abs(u)**13+.002*sin(6*u)
        bottom+=.009*exp(-((u+.759)/.052)**2)
        back.append([(x,y-.022+.126*(h-.75)+k,h) for k,h in
                     ((-.012,bottom),(.012,bottom),(.012,z),(-.012,z))])
        # Squared plywood pan with a pressed hollow and worn radiused nose.
        lip=-.224+.031*abs(u)**16
        rise=.435-.005*(1-u*u)
        seat.append([(x,y,rise+t+delta) for y,t,delta in
                     ((lip,0,.005),(.026,0,0.),(.171,0,.003),
                      (.171,.022,.003),(.026,.022,0.),(lip,.022,.005))])
    a.rings(back,'Pale')
    a.rings(seat,'Pale')
    for s in (-1,1):
        for h in (.669,.798):
            y=.1909+.126*(h-.75)
            nails.rod((s*.18,y+.002,h),(s*.18,y-.001,h),.010,'Oxide',10)
            pin(nails,(s*.18,y-.001,h),.0065,'Kick')
        for y in (-.159,.146):
            pin(nails,(s*.183,y,.457),.0055,'Oxide',Z)
    ob=a.finish(.0037,2,CHAIR,CHAIR_TURN)
    imprint(ob,[(z/.749-.12,(x+.23*y)/.86+.52) if z>.5 else
                (x/.736+.23,y/.76+.12) for x,y,z in a.v])
    # The ply is still white where the seat has been wiped for decades.
    # The top of the back, where it was carried, has gone to timber.
    finish=[]
    for x,y,z in a.v:
        if z>.60:
            k=1.48-.64*(z>.8)-.74*exp(-((x+.11)/.095)**2)*(z>.8)
            k-=.73*exp(-((x+.177)/.024)**2)*(z<.68)
        else:
            k=1.62 if z>.452 else .75
            k-=.36*(abs(x)>.20 or y<-.175)
        finish.append((k,k,k,1.))
    colour_attribute(ob,'Lacquer',finish)
    nails.finish(c=CHAIR,turn=CHAIR_TURN)

def brace_wire():
    a=Batch('Chair_splints')
    # Hairpins of baling wire take up the play at two worn mortises. They
    # cross under the seat. One pair of turns is pulled much tighter.
    mid=V((0,.015,.244))
    for i in range(2):
        s=2*i-1
        start=chair_post(s,0,.302-.104*i)
        end=chair_post(-s,1,.183+.106*i)
        axis=(end-start).normalized()
        side=axis.cross(Z).normalized()
        for q,dirn in ((start,1),(end,-1)):
            coil=[]
            for j in range(48):
                t=2*pi*j/16+.25*i
                x=cos(t)
                y=sin(t)
                r=.020/max(abs(x),abs(y))
                coil.append(q+V((r*x,r*y*1.106,.0027*t/pi)))
            a.tube(coil,.00244,'Iron',6)
            a.tube([coil[-1],coil[-1]+.018*side*dirn,
                    coil[-1]+.024*side*dirn-.025*Z],.0018,'Oxide',5)
        for sign in (-1,1):
            path=[]
            for j in range(65):
                t=j/64
                p=start.lerp(end,t)+Z*(.004-.006*sin(pi*t))
                # A slight kink where the loops bind, without passing through.
                p+=Z*(.0095*s*exp(-((t-.5)/.141)**2))
                angle=pi*18*t+.96*sin(t*7)
                p+=(cos(angle)*Z+side*sin(angle))*(.0023+.001*sin(pi*t))*sign
                path.append(p)
            a.tube(path,.00245,'Dark' if sign>0 else 'Scutcheon',6)
    loop=[]
    for j in range(35):
        t=j*pi/6
        loop.append(mid+V((.012*cos(t),-.008+.00051*j,.017*sin(t))))
    end=loop[-1]
    loop.extend([end+V((.015,.008,-.003)),end+V((.024,.009,.023)),
                 end+V((.021,.016,.056))])
    a.tube(loop,.00246,'Oxide',6)
    a.finish(c=CHAIR,turn=CHAIR_TURN)

def chair():
    chair_frame()
    chair_shell()
    brace_wire()

# Drawing on a bolt of cloth. Texels carry dye, abrasion and stitching in
# material coordinates, so even the bad registration bends with the folds.
def clip(a):
    return np.clip(a,0,1)

def field(rng,shape,nx,ny=None):
    """Value noise with separate horizontal and vertical scales."""
    h,w = shape
    ny = ny or round(nx*h/w)
    a = rng.standard_normal((ny+1,nx+1),dtype=np.float32)
    def step(n,N):
        t = np.arange(N,dtype=np.float32)*(n/N)
        i = t.astype(np.int32)
        t = (t-i).astype(np.float32)
        return i,t*t*(3-2*t)
    ix,u = step(nx,w)
    iy,v = step(ny,h)
    row = a[iy]*(1-v[:,None])+a[iy+1]*v[:,None]
    return row[:,ix]*(1-u)+row[:,ix+1]*u

def bitmap(label,a):
    h,w = a.shape[:2]
    im = bpy.data.images.new(P+label,w,h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    px = np.ones((h,w,4),np.float32)
    px[:,:,:3] = clip(a)
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im

def tex(m,im):
    nt=m.node_tree
    t=nt.nodes.new('ShaderNodeTexImage')
    t.image = im
    t.location = (-850,250)
    t.extension='EXTEND'
    return t.outputs[0]

def print_sheet(m,im):
    # Stored as bytes in display gamma for sufficient precision at low values
    nt=m.node_tree
    gamma=nt.nodes.new('ShaderNodeGamma')
    gamma.inputs['Gamma'].default_value=2.2
    gamma.location=(-485,250)
    nt.links.new(tex(m,im),gamma.inputs['Color'])
    s=nt.nodes.get('Principled BSDF')
    nt.links.new(gamma.outputs[0],s.inputs['Base Color'])
    return s

def imprint(ob,coords):
    mesh = ob.data
    layer = mesh.uv_layers.new(name=P+'Lay')
    index = np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',index)
    layer.data.foreach_set('uv',np.array(coords,dtype=np.float32)[index].ravel())

def silhouette(x,y,points):
    inside = np.zeros(x.shape,bool)
    ax,ay = points[-1]
    for bx,by in points:
        if by!=ay:
            inside ^= ((y>=ay)!=(y>=by)) & (x<ax+(bx-ax)*(y-ay)/(by-ay))
        ax,ay = bx,by
    return inside

def tulip(x,y):
    """The hall's own kit mark. Three vanes, cut barbs and a split stem."""
    # y positive up from the base of the mark
    side = np.abs(x)
    wing = [(.008,.225),(.083,.325),(.287,.437),(.432,.566),(.50,.66),
            (.49,.529),(.437,.468),(.482,.489),(.453,.398),(.307,.324),
            (.419,.351),(.345,.269),(.158,.178),(.072,.024),(.009,-.084)]
    vane = [(.0,.986),(.104,.781),(.102,.65),(.069,.58),(.119,.612),
            (.099,.427),(.012,.371),(.01,.696),(0,.773)]
    split = [(.129,.473),(.159,.66),(.279,.772),(.259,.627),
             (.208,.558),(.25,.58),(.216,.502),(.115,.422)]
    return (silhouette(side,y,wing) | silhouette(side,y,vane)
            | silhouette(side,y,split))

def fragments(x,y):
    # Four clipped glyphs and a dot, all with whole pieces long gone.
    def bar(x1,y1,x2,y2,w):
        dx,dy=x2-x1,y2-y1
        t=clip(((x-x1)*dx+(y-y1)*dy)/(dx*dx+dy*dy))
        return (np.abs(x-x1-t*dx)<w/2)&(np.abs(y-y1-t*dy)<w/2)
    g = ((np.abs(x+.379)<.021)&(np.abs(y)<.091)&(np.abs(np.abs(y)-.034)>.017))
    g |= (bar(-.235,-.073,-.235,.014,.037)|bar(-.234,.085,-.122,.085,.037)
          |bar(-.235,.01,-.148,.01,.031)|bar(-.164,-.077,-.124,-.077,.032))
    g |= bar(-.045,-.071,-.01,.031,.038)|bar(.014,.074,.03,.078,.037)
    g |= (np.abs(x-.153)+np.abs(y)<.041)
    g |= (bar(.297,.08,.39,.08,.038)|bar(.275,.059,.293,.018,.034)
          |bar(.331,-.004,.407,-.037,.033)|bar(.393,-.055,.363,-.079,.034)
          |bar(.323,-.077,.281,-.077,.035))
    return g

def banner_print():
    w = B.BANNER_W
    h = B.BANNER[2]-B.BANNER_TIP
    # Pixel pitch about 3 mm in the cloth, finer than every production camera.
    shape=(round(320*h),round(320*w))
    rng=np.random.default_rng(SEED+67)
    def f(a,b=None):return field(rng,shape,a,b)
    x=(np.arange(shape[1],dtype=np.float32)[None,:]+.5)/shape[1]*w-w/2
    d=(1-(np.arange(shape[0],dtype=np.float32)[:,None]+.5)/shape[0])*h
    cloud=f(5)*.7+f(12)*.46+f(31)*.34+f(65)*.23
    fibre=f(241,37)*.6+f(400,155)*.43+rng.standard_normal(shape,dtype=np.float32)*.7
    rag=f(121)*.50+f(225)*.31+fibre*.44+f(52)*.3
    # Dye oxidised at the bottom and faint acidic run-off in the valleys
    fade=clip((d-1.7)*.29+.24*cloud+.125*f(26,6)+.065*fibre)
    ox=np.array([84.,31.,34.],np.float32)
    cloth=ox+fade[:,:,None]*np.array([31.,23.,17.],np.float32)
    # Slightly different dye lots for the two lengths in the bolt. The old
    # joined selvages take up dust in a narrow stripe behind the left vane.
    join=x+.281+.001*fibre
    cloth *= (1+.065*cloud+.052*rag+.036*fibre+.061*f(62,4)-.091*(join<0))[:,:,None]
    cloth *= (1-.21*(abs(join)<.009)+.18*(abs(join+.012)<.005))[:,:,None]
    # A dull tide from storage along the bottom fold, bleached at the line
    # of evaporation. A matching spot above it where the cloth was folded.
    stain=f(15)*.029+f(38)*.015+.008*rag
    level=3.813+.113*np.sin(6*x+.7)+.102*x+stain
    rub(cloth,clip((d-level)*6)*clip(.33+.13*cloud+.115*rag),[60,40,35])
    rub(cloth,clip(1-abs(d-level)*24)*clip(.24+.11*cloud+.27*rag),[155,98,65])
    stain_top=clip(1.-((x+.67)/.41)**2-((d-3.437)/.19)**2+stain*5)
    rub(cloth,stain_top*clip(.23+.16*rag+.18*cloud),[62,40,34])
    # Sun-faded nap on the exposed folds and dried-up drip tracks.
    ridges=(np.exp(-((x-.14+.067*(d-2)+.006*rag)/.054)**2)
          +.8*np.exp(-((x+.65-.102*d+.006*rag)/.105)**2)
          +.6*np.exp(-((x-.85+.1*d/h)/.055)**2))
    nap=clip(ridges*(.84+cloud*.11+rag*.083)*clip((d-.12)*1.1))
    for q in (1.162,2.295,3.404):
        k=d-q+.024*x+.011*np.sin(5*x+q)+.0018*rag
        nap+=.81*clip(1-np.abs(k)/.021)*clip(.84+.43*cloud+.36*fibre)
    crease=x+.656-.316*d+.019*np.sin(2.9*d)
    cloth*=(1-.32*np.exp(-(crease/.060)**2-((d-1.52)/1.04)**2))[:,:,None]
    cloth+=nap[:,:,None]*np.array([26.,21.,19.],np.float32)
    a=x+.0035*rag+.002*cloud
    b=1.96-d+.004*fibre
    foil=tulip(a*1.116,b*1.051)
    lettering=fragments(a*1.09,2.79-d+.004*rag)
    for i in (-1,0,1):
        lettering |= (np.abs(a-i*.194)+np.abs((d-3.129)*.93)<.063)
    # Paint bridges the trough, but the old crest has cracked along the ridge
    crack=.94*np.exp(-((x-.132+.012*rag+.067*(d-2))/.027)**2)
    # Brittle print survived along the troughs and flaked at two fold lines.
    chips=clip(2.85*(f(55,76)*.48+rag*.51+cloud*.23-.56))
    erased_seam=clip(1.09-abs(d-1.162+.024*x+.012*rag)*26)
    erase=clip(.084+.23*cloud+.227*rag+.107*fibre+crack+.82*chips+.57*erased_seam)
    # Dried print left in the valleys. Some strokes have flaked off entirely.
    scald=clip(.76-.69*cloud-.34*rag)
    # The two remnants to the left sit in a dark pleat. A little
    # more old ochre persists there than on the sunward half of the inscription.
    remains=.47+.182*clip(-x*6.)*clip(9.*(3.056-d))
    gild=(.61*foil+remains*lettering*(1.-.21*scald))*(1-erase)
    cloth+=(np.array((179.,145.,86.),np.float32)-cloth)*gild[:,:,None]
    # Slightly narrower hem tape at the top. Two narrow rows of lock stitch.
    edge=np.minimum(np.minimum(w*.5-np.abs(x),d-.12),h-d-.626*np.abs(x)-.038*x)
    edge+=.0018*rag
    band=(edge<.068)
    binding=clip((.064-edge)*124)
    open_seam=clip(1.25-abs(x+.405)/.172)*clip((d-3.45)*4.2)
    cloth *= (1-.35*band+.23*(np.abs(edge-.064)<.006)
              -.25*(np.abs(edge-.076)<.004))[:,:,None]
    # A narrow selvedge woven in dull ochre has worn thin in patches.
    worn=clip(.57+.28*cloud-.21*rag-.5*open_seam)
    trim=clip(1.4-abs(edge-.048)*95)
    rub(cloth,worn*trim,[163,110,65])
    rub(cloth,binding*open_seam*clip(.48-.35*fibre+.16*cloud),[135,87,58])
    run = np.where(w/2-np.abs(x)<.06,d,x*1.18)
    stitch=((np.abs(edge-.01)<.0024)|(np.abs(edge-.044)<.0022))&((run%.014)<.009)
    cloth += (stitch*(37+rag*15))[:,:,None]
    for u,dep,rx,ry,shear in TEARS:
        rv=(d-dep)/ry
        radius = np.sqrt(((x-u)/rx-shear*rv)**2+rv**2)
        cloth *= (1-.25*clip(2.4+.31*rag-radius))[:,:,None]
        interrupted=clip(1.19-np.abs(radius-1.19)*3.2+.51*rag)
        rub(cloth,interrupted*clip(.48+.43*fibre+.17*rag-.18*rv),[154,98,74])
    m=M['Claret']
    s=print_sheet(m,bitmap('Block_print',cloth/255.))
    s.inputs['Sheen Weight'].default_value=.34
    s.inputs['Sheen Roughness'].default_value=.58
    s.inputs['Specular IOR Level'].default_value=.16
    s.inputs['Sheen Tint'].default_value=rgb('995946')
    nt=m.node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1570,-330)
    coords=vec_node(nt,uv.outputs['UV'],(w,h,1),xy=(-1290,-330))
    yarn=noise(nt,coords,410,1.5,(-960,-325))
    slub=noise(nt,vec_node(nt,coords,(2.5,.58,1),xy=(-1301,-534)),43.,2.,(-998,-644))
    relief(nt,s,mix(nt,.46,slub,yarn,xy=(-624,-405)),.85,.57)
    feed(nt,ramp_node(nt,slub,.32,.69,.69,.94,(-697,-681)),s.inputs['Roughness'])

def webbing():
    # The cotton loops have taken up rust and gritty dust from the rod.
    m=surface('Webbing','5b292a',.84)
    nt=m.node_tree
    s=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1740,-165)
    coords=vec_node(nt,uv.outputs['Object'],(2.18,1.6,.73),xy=(-1430,-165))
    age=noise(nt,coords,12,3,(-1026,207))
    thread=noise(nt,coords,226,2,(-1026,-246))
    t=ramp_node(nt,age,.28,.71,0,1,(-701,163))
    tint=mix(nt,t,rgb('431c1c'),rgb('783831'),xy=(-371,168))
    feed(nt,tint,s.inputs['Base Color'])
    relief(nt,s,thread,.59,.51)
    s.inputs['Sheen Weight'].default_value=.34
    s.inputs['Sheen Tint'].default_value=rgb('985a4f')

def hanging_iron(drape):
    # The chains return to bent cleats bolted into the front of the forks.
    w=B.BANNER_W
    a=Batch('Standard')
    length=w/2+.11
    a.rod((-length,0,0),(length,0,0),.024,'Iron',16)
    for side in (-1,1):
        a.rod((side*(length-.031),0,0),(side*(length+.008),0,0),.033,'Oxide',14)
        # Two thin ferrules hold the rolling, hollow ends of the pole.
        for dx in (.041,.057):
            xx=side*(length-dx)
            a.rod((xx-.006,0,0),(xx+.006,0,0),.029,'Kick',14)
        cap=side*(length-.016)
        a.rod((cap,0,-.038),(cap,0,.043),.009,'Kick',8)
        a.rod((cap,0,.041),(cap,0,.05),.014,'Iron',6)
        xc=side*(w-.146)*2/(N_TABS-1)
        c=xc*X
        a.rod(c-X*.018,c+X*.018,.032,'Kick',14)
        end=B.PIER_Y-B.BANNER[1]
        # Face-mounted angle, with the bolts sunk into the castings.
        a.box((xc,end*.5-.029,.127),(.078,end+.024,.015),'Iron')
        a.box((xc,end-.0165,.054),(.121,.033,.158),'Iron')
        for k in (-1,1):
            a.rod((xc+.031*k,end-.044,.02),(xc+.031*k,end,.02),.012,'Kick',7)
        for n in range(N_LINKS):
            axis = X if n%2 else Y
            # Interleaved oval links with circular crowns. The crown centres
            # of two adjacent links are 36 mm apart. Under load their 10 mm
            # stock touches where the two bends cross.
            link=[c+Z*(.036+.036*n+.0114*sgn+.0115*sin(t))
                    +axis*(.0115*cos(t))
                  for sgn,offset in ((1,0),(-1,pi))
                  for t in (offset+j*pi/8 for j in range(9))]
            link.append(link[0])
            a.tube(link,.00512,'Kick',8)

    a.finish(c=B.BANNER)
    # Eight loops nip the reinforced header. A little sideways drift on
    # the rod, puckering at the machine seams and a re-stitched outer tab.
    a=Batch('Tabs')
    for i in range(N_TABS):
        px=(i/(N_TABS-1)-.5)*(w-.146)
        shift=.019*sin(3.45*i-.416)
        z1=-.187-.008*cos(i*2.)-(.019 if i==1 else 0.)
        path = [(-.034,z1),(-.034,z1+.04),(-.035,-.126),(-.031,-.072)]
        # Inner radius follows the 48 mm bar below 4 mm of woven webbing.
        path.extend([(-.02655*cos(j*pi/12),.02624*sin(j*pi/12)) for j in range(13)])
        path += [(.006,-.09),(-.018,-.123),(-.021,z1+.012)]
        # Sewn ends follow the deformed cloth over the full width of the
        # loop. Curved transverse rings let the cloth pucker at the stitches.
        width=.058+.005*cos(i*1.3)
        def seam(x,d,gap):
            return V(drape(px+x,d))+gap*Y
        rows=[]
        for j,(y,z) in enumerate(path):
            y0,z0=path[max(0,j-1)]
            y1,z2=path[min(j+1,len(path)-1)]
            normal=V((0,z2-z0,y0-y1)).normalized()*.002
            f=max(.0,min(1.,(z+.148)/.137))
            cx=px+shift*f
            tuck=.002*sin(2.28*i+j*.21)*(.93-f)
            points=[]
            for sign in (-1,1):
                for lane in range(-4,5):
                    s=-lane*sign
                    u=width*(s/4)
                    if j<3:
                        p=seam(u,-z,-.00157+.002*sign)
                    elif j>=len(path)-2:
                        p=seam(u,-z,.00325-.002*sign)
                    else:
                        p=V((cx+u,y+tuck*s/4,z))+normal*sign
                    points.append(p)
            rows.append(points)
        a.rings(rows,'Webbing',True)
        for j in (0,1):
            pts=[seam(.0125*q,-z1-.008-j*.026,-.0038) for q in range(-4,5)]
            a.tube(pts,.00167,'Stitch',5)
        pts=[seam(.01*q,-z1-.021-q*.00325,-.00368) for q in range(-4,5)]
        a.tube(pts,.0016,'Stitch',5)
        if i==1:
            pts=[seam(.01*q,-z1-.021+q*.00325,-.00382) for q in range(-4,5)]
            a.tube(pts,.0016,'Darn',5)
    a.finish(c=B.BANNER)

def drape_pattern():
    """Return an interpolation table of positions in the hanging cloth.
    Weft follows a set of folds extending from the support points. Integrate
    the local tangent along each weft to spend material on depth, especially
    on the deep, narrow pleat that crosses the crest. UVs stay in pattern space.
    """
    w=B.BANNER_W
    h=B.BANNER[2]-B.BANNER_TIP
    nx,ny=368,548
    u=np.linspace(-w/2,w/2,nx+1)[None,:]
    d=np.linspace(.12,h,ny+1)[:,None]
    v=(d-.12)/(h-.12)
    edge=np.maximum(h-.626*np.abs(u)-.038*u-d,0)
    pitch=(w-.146)/(N_TABS-1)
    gap=np.cos(2*pi*u/pitch)
    gather=1-np.exp(-6*v)
    # A loose tab and shallower scallops along the doubled header.
    sag=(.008*(1+gap)+.021*np.exp(-((u+.598)/.127)**2))*np.exp(-2*v)*(1-v)+.025*v*u
    loose=np.exp(-((u+.423)/.286)**2)*np.exp(-4*edge)
    dog=np.exp(-((u-.968)/.093)**2)*np.exp(-edge*5)
    z=-d-sag-.055*loose*np.minimum(1,5*np.abs(u))-.012*v*np.abs(u)*np.sin(13*u+1.1)
    # The left bias tape has lengthened and developed small scallops.
    # The opposite corner is stiff, a permanent curl in the doubled cloth.
    fringe=np.exp(-edge*12)*np.minimum(1,7*np.abs(u))
    z+=.112*dog+fringe*(.011*np.sin(26*u+.7)+.006*np.sin(41*u))
    z-=.041*loose*np.minimum(1,6*np.abs(u))
    y=-.027+.013*gap*np.exp(-9*v)
    y+=gather*(
        -.124*np.exp(-((u-.14+.067*(d-2))/.089)**2)
        +.059*np.exp(-((u+.17-.032*d)/.128)**2)
        -.095*np.exp(-((u+.65-.102*d)/.167)**2)
        +.079*np.exp(-((u-.68+.14*v)/.14)**2)
        -.073*np.exp(-((u-.85+.1*v)/.089)**2)
        -.034*np.sin(10*u-.93*d+.42*np.sin(1.9*d+9*u))
        -.019*np.cos(26*u+2*d+.55*np.sin(2.2*d))
        -.016*np.cos(19*u-3.2*d)*np.exp(-2*v))
    # Pressed flat in a store cupboard before it was hung.
    for q in (1.162,2.295,3.404):
        k=d-q+.024*u+.011*np.sin(5*u+q)
        y+=.016*np.exp(-(k/.033)**2)*np.sin(4*u+2*q)
    # Diagonal pulls radiating away from a reattached hanger and from the
    # high right corner. A narrow furrow passes through the split crest.
    for foot,drift,sigma,weight,centre,duration in (
        (-.47,.174,.064,.039,1.91,1.61),(-.37,.163,.042,-.032,1.78,.89),
        (.76,.392,.105,-.062,3.58,.68),(.6,.422,.069,.041,3.41,.52),
        (-.926,-.293,.046,.033,3.74,.51),(-.47,-.584,.062,-.032,3.67,.48)):
        along=u-foot-drift*(d-centre)
        y+=weight*np.exp(-(along/sigma)**2-((d-centre)/duration)**2)*gather
    # Tapered crease and counter-crease where the upper tab twists.
    crease=u+.656-.316*d+.019*np.sin(2.9*d)
    y+=.058*gather*(np.exp(-(crease/.067)**2)-.47*np.exp(-((crease-.11)/.045)**2))*np.exp(-((d-1.43)/1.12)**2)
    y-=.125*loose+.165*dog+.066*np.exp(-((np.abs(u)-w/2)/.061)**2)*v
    y-=(.016+.006*np.cos(14*u))*np.exp(-edge*34)
    y+=fringe*(.019*np.sin(23*u)+.023*np.sin(15*u-.9))
    # Small puckers from re-stitching the left-hand binding.
    y+=.009*np.sin((u+d*.19)*68)*loose
    slope=np.diff(y,axis=1)*(nx/w)
    def from_centre(dx):
        a=np.cumsum(np.pad(dx,((0,0),(1,0))),axis=1)
        return a-a[:,nx//2,None]
    # A small amount of fullness left in the material below the band.
    dx=(w/nx)*(1+.027*gather)/np.sqrt(1+slope**2)
    x=from_centre(dx)+.016*v*np.sin(1.25*d)
    y=from_centre(slope*dx)+y[:,nx//2,None]
    p=np.stack((x,y,z),axis=-1)
    def drape(u,d):
        j=max(0,min(nx,(u/w+.5)*nx))
        i=max(0,min(ny,(d-.12)/(h-.12)*ny))
        a,b=min(ny-1,int(i)),min(nx-1,int(j))
        s,t=j-b,i-a
        return tuple((1-t)*((1-s)*p[a,b]+s*p[a,b+1])+
                     t*((1-s)*p[a+1,b]+s*p[a+1,b+1]))
    return drape

def breeze(t):
    """Finite gusts of the high draft, on the same clock through the replay.
    A slow main excursion, one weaker return and a wave through the free edge.
    """
    a=b=c=0.
    for start,span,push in GUSTS:
        f=(t-start)/span
        if abs(f)>5: continue
        def pulse(tau):return exp(-tau*tau)
        a += push*(pulse(f)-.72*pulse((f-1.86)*1.22)+.23*pulse((f-3.21)*1.6))
        b += push*(.74*pulse((f+.62)*1.15)-.81*pulse(f-1.12)+.29*pulse(f-2.7))
        c += push*(pulse((f-.64)*1.27)-.53*pulse((f-1.95)*1.59))
    return tuple(GUST_GAIN*q for q in (a,b,c))

def flutter(ob):
    sk=ob.shape_key_add(name=P+'Still')
    ks=ob.data.shape_keys
    ks.name=P+'Selvedge'
    height=B.BANNER[2]-B.BANNER_TIP
    data=np.empty(len(sk.data)*3,np.float32)
    sk.data.foreach_get('co',data)
    a=data.reshape(-1,3)
    u,y,z=a.T
    reach=clip((-z-.18)/(height-.18))**2
    h=np.zeros_like(u)
    keys=[]
    # A bias cut: only the bottom corners are free to lift and turn. The
    # small travelling crease changes the way light catches a much larger
    # area of the nap. The central tip stays on its 1--2 cm trajectory.
    bias=clip((-z-2.94)*1.12)**2*clip((abs(u)-.056)*8.2)
    lobe=bias*np.exp(-((u+.354)/.24)**2)
    curl=bias*np.exp(-((u-.63)/.218)**2)
    # These small deflections are modes of one sheet, including its ragged edge.
    for name,dx,dy,dz in (
        ('Drift',.014*reach,-.005*reach,.0011*u*reach),
        ('Return',.002*reach,.011*reach*(1-.46*u),.0009*reach),
        ('Twist',h,.008*reach*np.sin(5*u+z+4.45),.002*reach*np.sin(8*u)),
        ('Unpicked',-.002*lobe,.014*lobe*np.cos(19*(u+.354)-5*(z+4)),.008*lobe),
        ('Turn',.003*curl,-.017*curl*np.cos(18*(u-.63)+6*(z+3.8)),.009*curl)):
        key=ob.shape_key_add(name=P+name)
        key.slider_min=-1.5
        key.slider_max=1.5
        key.data.foreach_set('co',np.asarray(a+np.stack((dx,dy,dz),axis=-1),np.float32).ravel())
        keys.append(key)
    for f,t in B.frames():
        modes=breeze(t)+(breeze(t-.18)[2],breeze(t+.09)[1])
        for k,v in zip(keys,modes):
            k.value=v
            k.keyframe_insert('value',frame=f)
    ks.animation_data.action.name=P+'High_draft'
    B.linear(ks)

def banner():
    webbing()
    surface('Binding','7a4135',.87)
    drape=drape_pattern()
    hanging_iron(drape)
    banner_print()
    w=B.BANNER_W
    h=B.BANNER[2]-B.BANNER_TIP
    nx,ny=CLOTH_GRID
    a=Batch('Banner')
    uv=[]
    for i in range(ny+1):
        for j in range(nx+1):
            u = (j/nx-.5)*w
            depth=h-.626*abs(u)-.038*u
            d=.12+(depth-.12)*i/ny
            a.v.append(drape(u,d))
            uv.append((u/w+.5,1-d/h))
            if not i*j:continue
            k=len(a.v)-1
            inds=(k,k-nx-1,k-nx-2,k-1)
            cu=u-w/(2*nx)
            cd=d-(depth-.12)/(2*ny)
            if any(((cu-tx-.003*sin(cd*95))/rx-shear*(cd-td)/ry)**2+((cd-td)/ry)**2
                   <1+.14*sin(125*cd+54*cu) for tx,td,rx,ry,shear in TEARS): continue
            a.face(inds,'Claret',True)
    # A turned edge folded to the back. Return around each tear as well.
    boundary={}
    for face in a.f:
        for i,j in zip(face,face[1:]+face[:1]):
            if (j,i) in boundary:del boundary[j,i]
            else:boundary[i,j]=True
    cloth_count=len(a.f)
    # Pull the regular cut edges into long, ragged splits following the warp.
    # A few strands of weft survive in the larger holes.
    rng=random.Random(SEED+54)
    borders=set(k for pair in boundary for k in pair)
    torn=set()
    for j,(tx,td,rx,ry,shear) in enumerate(TEARS):
        for k in sorted(borders):
            u=(uv[k][0]-.5)*w
            d=(1-uv[k][1])*h
            rv=(d-td)/ry
            ru=(u-tx)/rx-shear*rv
            radius=math.hypot(ru,rv)
            if radius>2.32 or radius<.001:continue
            torn.add(k)
            # Taper along the warp. One torn edge has folded back, the
            # other retains short, pale strands just shy of the opening.
            q=rv/radius
            y=.62*q+.38*rv
            line=ru/radius
            pitch=.88-.26*abs(q)+rng.uniform(-.21,.16)
            nick=.19*sin(6.1*q+(.5 if line<0 else 1.6))
            u=tx+rx*(line*pitch+shear*y+nick)
            d=td+ry*y+rng.uniform(-.002,.002)
            px,py,pz=drape(u,d)
            turn=rng.uniform(.001,.008)
            if ru<0 and j==0:turn+=.008*abs(line)
            a.v[k]=(px,py-turn,pz)
            uv[k]=(u/w+.5,1-d/h)
        # Stubs of interrupted threads as well as the few which still bridge
        # the gap. Roots slightly behind the cloth, tips in front of it.
        for n in range((21,10,11)[j]):
            t=rng.uniform(-.84,.84)
            d=td+t*ry
            c=tx+shear*t*rx
            half=rx*(1-t*t)**.5
            full=n<(5,2,1)[j]
            s=rng.choice((-1,1))
            run=1.77*half
            slope=rng.uniform(-.006,.002)
            path=[]
            for i in range(6):
                f=i/5
                u=c+s*run*(1-(2. if full else .77)*f)
                depth=d+slope*f+.0035*sin(pi*f)
                x,y,z=drape(u,depth)
                p=(x,y+.0034-(.015*sin(pi*f) if full else .021*f),z)
                path.append(p)
            hue=rng.choice(('Border','Stitch','Stitch','Darn'))
            a.tube(path,rng.uniform(.00071,.00148),hue,4)

    # Frayed binding. A short strip has separated from the front of the
    # folded edge, still held by the bar tacks at the beginning and end.
    hem=ny*(nx+1)
    def hem_pos(f):
        k=hem+math.floor(f)
        return V(a.v[k]).lerp(V(a.v[k+1]),f%1)
    left=round(nx*.235)
    length=round(nx*.113)
    binding=[]
    for i in range(2*length+1):
        t=i/(2*length)
        root=hem_pos(left+i*.5)
        free=sin(pi*t)**1.05
        pull=.012*sin(13*t)
        p=root+V((.006*free,.001-.035*free,.009-free*(.069+pull)))
        axis=V((.38,-.91*sin(8*t),.81)).normalized()*(.012+.0016*sin(18*t))
        depth=Y*.0017
        binding.append([p+v for v in (depth-axis,depth+axis,-depth+axis,-depth-axis)])
    # The exposed reverse of the unpicked braid has paled in daylight.
    a.rings(binding,'Binding',True)
    # The two remaining tacks pierce both tape and cloth.
    for j in (0,length):
        root=hem_pos(left+j)
        a.tube([root+V((dx,dy,dz)) for dx,dy,dz in
                ((.0,.006,.007),(.0,-.006,.006),(.005,-.006,.013),(.005,.004,.013))],
               .0019,'Stitch',6)
    for i in (1,4,9,15,20,22):
        if i>=len(binding)-1:continue
        start=V(binding[i][3])
        colour=rng.choice(('Darn','Stitch','Border'))
        a.tube([start,start+V((.003,-.006,-.015)),start+V((-.007,-.004,-.028)),
                start+V((-.009,-.007,-rng.uniform(.037,.069)))],.0016,colour,5)
    # Loose ends of sewing thread retained on the original bias tape.
    for u0 in (-.415,-.401,.137):
        pt=V(a.v[ny*(nx+1)+round(nx*(u0/w+.5))])
        for length in (.061,.035,.022):
            path=[pt+V((length*i*.086,-.003-.006*sin(i*1.3),-length*i/4)) for i in range(5)]
            path.insert(0,pt+V((0,.002,0)))
            a.tube(path,.0012,'Border',4)
    uv.extend([(.5,.5)]*(len(a.v)-len(uv)))

    # The shell thickens from 1.2 to 4 mm at the turns of the hem.
    # A continuous closed strip follows each opening and the whole perimeter.
    back={}
    for k in range((nx+1)*(ny+1)):
        back[k]=len(a.v)
        x,y,z=a.v[k]
        a.v.append((x,y+(.004 if k in borders else .0012),z))
        uv.append(uv[k])
    for face in a.f[:cloth_count]:
        a.face(tuple(back[i] for i in reversed(face)),'Claret',True)
    for i,j in boundary:
        fibre=rng.choice(('Stitch','Border','Border')) if i in torn else 'Border'
        a.face((j,i,back[i],back[j]),fibre)
    # Remove the now unused grid points from the holes.
    used=sorted(set(i for f in a.f for i in f))
    reindex={j:i for i,j in enumerate(used)}
    a.f=[tuple(reindex[i] for i in f) for f in a.f]
    a.v=[a.v[i] for i in used]
    uv=[uv[i] for i in used]
    ob=a.finish(c=B.BANNER)
    ob['device']=B.EMBLEM
    ob['remnants']=B.BANNER_MARKS
    imprint(ob,uv)
    flutter(ob)

def build():
    surfaces()
    doors()
    banks()
    locker()
    cases()
    broom()
    chair()
    banner()
