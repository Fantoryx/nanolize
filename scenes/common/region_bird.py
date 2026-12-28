"""Five grams, sixteen vanes • BIRD

Manufacturing dimensions are in millimetres from the nose. Mesh.part
and response convert to metres about the permanent centre of mass.
All nine meshes are mounted on that same control. The common rig owns
the entire flight, the clock, jaw opening and resting orientation.

To tune the cut, start with Pen and vane. The lowest point registers
to the floor once for the whole match. Keep the quill and vane keys together
for any change in elasticity. Everything is baked at build.
"""
import os
import math
from math import cos, sin, pi, sqrt, exp, atan2, hypot
from pathlib import Path
from random import Random
import bpy
import numpy as np
from mathutils import Vector as V
import base as B

SEED = 663412
N = B.FEATHERS
TURN = 2*pi
STEP = TURN/N
R = B.CORK_R*1000
H = B.CORK_H*1000
L = B.SHUTTLE_LEN*1000
SKIRT = L-H
RIM = B.SKIRT_R*1000
TIES = [m*1000 for m in B.TIES]
PINCH = B.PINCH*1000
CLOSED = B.JAW_CLOSED*1000
COM = B.COM*1000
ROOT = 10.65
OPEN = B.flare(B.SMASH)-1.
CREASE = .265
CAP_STEPS = 128
CAP_RINGS = 39
CORE_STEPS = 15
SKIN = .58
DRILL_DEPTH = 12.30
# Index of the downturned point, relative to the manufactured cork seam.
FOOT = 10
REPLACEMENT = 3
SPLIT = 2
RUBBED = (1, 7)
TIE_OFF = 6
TWINE_STEPS = 26
TURNS = (41, 49)
RUN = 10
KINK = 0
NICKS = 3
BARBS = 124
SHAFT_SIDES = 20
SHAFT_STEPS = 41
SEAM_STEPS = 159
DRILL_STEPS = 6
BAND_STEPS = 168
GLUE_SIDES = 24
HITCH_STEPS = 34
KNOT_STEPS = 40
FRAY_FIBRES = 4
SERVICE_STEPS = 4
BARB_STATIONS = (0.,.105,.27,.495,.708,.881,.967,1.)
NICK_ROWS = (78,84,90)
SPLIT_ROWS = {92:.83,93:.66,94:.34,95:.19,96:.22,97:.27,98:.56,99:.79,100:.91}
P = 'BIRD_'
Z = V((0,0,1))
# Register this wing to the arrival roll once, identically in every shot.
_DOWN = B.shuttle(B.LAND+1.0)[1].inverted() @ (-Z)
ANGLE = atan2(_DOWN.y, _DOWN.x) - (FOOT-N)*STEP


def polar(a,r,z):
    return V((cos(a)*r,sin(a)*r,z))


def colour(s):
    def lin(v):
        return ((v+.055)/1.055)**2.4 if v>.04045 else v/12.92
    return tuple(lin(int(s[i:i+2],16)/255) for i in (0,2,4))+(1,)


def finish(name,col,rough,scatter=0.):
    m=bpy.data.materials.new(P+name)
    m.use_nodes=True
    nt=m.node_tree
    b=nt.nodes.get('Principled BSDF')
    m.diffuse_color=b.inputs['Base Color'].default_value=colour(col)
    b.inputs['Roughness'].default_value=rough
    b.inputs['IOR'].default_value=1.47
    if scatter:
        blend=nt.nodes.new('ShaderNodeMixShader')
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        tr.inputs['Color'].default_value=colour(col)
        blend.inputs[0].default_value=scatter
        tr.location=(30,-600)
        blend.location=(420,50)
        out=nt.nodes.get('Material Output')
        out.location=(650,50)
        nt.links.new(b.outputs[0],blend.inputs[1])
        nt.links.new(tr.outputs[0],blend.inputs[2])
        nt.links.new(blend.outputs[0],out.inputs[0])
    return m


def leather():
    def hide(source=None):
        s=Surface(finish('White kid','EAE6DA',.62))
        tex=s.node('TexCoord','Hide',-1980,250).outputs['Object']
        if source:
            import assets
            # Use a single 16-bit height scan. The set itself is
            # upholstery. The leather on the bird is fine skiver.
            img=assets.image(assets.path(source,'disp'),'Non-Color')
            img.name=P+'Kid grain'
            g=s.node('TexImage','Fine grain, 160 mm',-1500,-405)
            g.image=img
            g.projection='BOX'
            g.projection_blend=.33
            s.set(g,0,s.scaled(tex,(6.25,)*3,-1740,-210))
            grain=g.outputs[0]
            s.m['asset_set']=source
            s.m['asset_scale_m']=.16
        else:
            g=s.node('TexVoronoi','Pores',-1510,-430)
            g.feature='DISTANCE_TO_EDGE'
            s.set(g,'Scale',2720.)
            s.set(g,0,s.scaled(tex,(1.,1.,.74),-1720,-240))
            grain=s.remap(g.outputs[0],0.,.26,.37,.62,-1300,-390)
        data=s.data('Press',-1880,660)
        sep=s.node('SeparateXYZ','Scuff and edge dirt',-1640,690)
        s.set(sep,0,data)
        scuff,cuff,level=sep.outputs
        # The skiver is pressed over a dome. Its slightly elongated
        # pebbles open into creases around the shoulder. Keep the scan's
        # deeper punctures and variable nap inside those cells.
        cell=s.node('TexVoronoi','Raised pebble',-1660,-827)
        cell.feature='DISTANCE_TO_EDGE'
        s.set(cell,0,s.scaled(tex,(1.,1.,.716),-1860,-700))
        s.set(cell,'Scale',1880.)
        cell=s.remap(cell.outputs[0],.006,.285,.0,1.,-1380,-724)
        dot=s.noise(tex,2130.,1.,-1320,-47)
        brush=s.noise(s.scaled(tex,(1.,.48,1.6),-1650,342),960.,2.8,-1320,310)
        flakes=s.remap(brush,.34,.65,.163,.96,-1090,432)
        dirt=s.scalar('MULTIPLY_ADD',flakes,scuff,-860,535,cuff)
        dye=s.mix(dirt,colour('EADFCB'),colour('745B47'),-630,563)
        polished=s.remap(level,.69,.995,.044,.159,-1280,-986)
        relief=s.scalar('MULTIPLY_ADD',scuff,-.056,-1030,-950,polished)
        depth=s.scalar('MULTIPLY_ADD',cell,relief,-1090,-602,grain)
        grain_gain=s.remap(depth,.356,.624,.618,1.116,-1080,-85)
        tone=s.scalar('MULTIPLY',grain_gain,level,-821,309)
        skin=s.mix(1.,dye,tone,-393,467,'MULTIPLY')
        wrinkles=s.scalar('MULTIPLY_ADD',brush,.135,-829,-191,depth)
        pebbles=s.scalar('MULTIPLY_ADD',dot,.36,-614,-228,wrinkles)
        puncture=s.remap(grain,.201,.383,1.,0.,-795,-700)
        specks=s.scalar('MULTIPLY',puncture,puncture,-584,-665)
        s.tint(s.mix(specks,skin,colour('765E46'),-176,327))
        pits=s.scalar('MULTIPLY_ADD',specks,-.23,-380,-620,pebbles)
        s.bump(pits,.377,-330,-199)
        s.set(s.b,'Sheen Weight',.071)
        polish=s.remap(pebbles,.59,1.02,.812,.342,-563,40)
        s.set(s.b,'Roughness',s.scalar('MULTIPLY_ADD',scuff,-.142,-334,59,polish))
        return s.m

    if (Path(os.environ['FILM_ROOT'])/'assets/supply/BIRD.json').exists():
        import supplied
        return supplied.take('BIRD',hide,hide)
    return hide()


def tape():
    s=Surface(finish('Bottle green','306F4E',.255))
    tex=s.node('TexCoord','Tension',-1460,10).outputs['Object']
    data=s.data('Wrap',-1410,450)
    sep=s.node('SeparateXYZ','Rub and edge',-1150,470)
    s.set(sep,0,data)
    wear,edge,rule=sep.outputs
    tiny=s.noise(s.scaled(tex,(.6,.6,2.),-1200,-65),1930.,1.1,-986,-180)
    cloud=s.noise(tex,440.,2.,-970,160)
    rubber=s.mix(cloud,colour('092F21'),colour('3B7545'),-660,408)
    flake=s.remap(tiny,.43,.64,.13,1.39,-810,-152)
    press=s.scalar('MULTIPLY_ADD',wear,flake,-605,114,edge)
    nick=s.remap(press,.25,1.11,0.,.89,-429,173)
    # A foil line next to the cotton edge. It breaks up where the
    # shuttle has scuffed through the green film.
    intact=s.remap(tiny,.328,.56,.08,.97,-629,725)
    gilt=s.scalar('MULTIPLY',rule,intact,-384,722)
    tape=s.mix(gilt,rubber,colour('E8B964'),-209,522)
    s.tint(s.mix(nick,tape,colour('E7CD96'),-70,379))
    s.set(s.b,'Metallic',s.scalar('MULTIPLY',gilt,.37,-77,620))
    r=s.remap(cloud,.27,.73,.114,.248,-722,7)
    s.set(s.b,'Roughness',s.scalar('MULTIPLY_ADD',wear,.246,-300,20,r))
    rough=s.scalar('MULTIPLY_ADD',nick,-1.7,-553,-291,tiny)
    s.bump(rough,.024,-326,-275)
    s.set(s.b,'Coat Weight',.718)
    s.set(s.b,'Coat Roughness',.139)
    return s.m


# Small node helpers use millimetres in placement, linear light in the tree.
class Surface:
    def __init__(self,m):
        self.m=m
        self.nt=m.node_tree
        self.b=self.nt.nodes.get('Principled BSDF')
        self.tr=self.nt.nodes.get('Translucent BSDF')

    def node(self,kind,label,x,y):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.label=label
        n.location=(x,y)
        return n

    def set(self,n,k,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.nt.links.new(v,n.inputs[k])
        else:n.inputs[k].default_value=v

    def scalar(self,op,a,b,x,y,c=None):
        n=self.node('Math','',x,y)
        n.operation=op
        self.set(n,0,a)
        self.set(n,1,b)
        if c is not None:self.set(n,2,c)
        return n.outputs[0]

    def remap(self,v,lo,hi,a,b,x,y):
        n=self.node('MapRange','',x,y)
        for k,arg in enumerate((v,lo,hi,a,b)):self.set(n,k,arg)
        return n.outputs[0]

    def scaled(self,v,mul,x,y):
        n=self.node('VectorMath','',x,y)
        n.operation='MULTIPLY'
        self.set(n,0,v)
        self.set(n,1,mul)
        return n.outputs[0]

    def mix(self,fac,a,b,x,y,mode='MIX'):
        n=self.node('MixRGB','',x,y)
        n.blend_type=mode
        for k,arg in enumerate((fac,a,b)):self.set(n,k,arg)
        return n.outputs[0]

    def noise(self,coords,scale,detail,x,y):
        n=self.node('TexNoise','',x,y)
        self.set(n,'Scale',scale)
        self.set(n,'Detail',detail)
        self.set(n,'Vector',coords)
        return n.outputs[0]

    def data(self,field,x,y):
        n=self.node('Attribute',field,x,y)
        n.attribute_name=P+field
        return n.outputs['Vector']

    def bump(self,h,mm,x,y):
        n=self.node('Bump','',x,y)
        self.set(n,'Height',h)
        self.set(n,'Distance',mm*.001)
        self.set(self.b,'Normal',n.outputs[0])
        if self.tr:self.set(self.tr,'Normal',n.outputs[0])
        return n.outputs[0]

    def tint(self,col):
        self.set(self.b,'Base Color',col)
        if self.tr:self.set(self.tr,'Color',col)


def pennaceous():
    """A thin scatterer. No alpha cutouts. UVs follow the barbs right to their cut ends."""
    s=Surface(finish('Flight, thin keratin','F2F0E8',.435,.345))
    data=s.data('Pen',-1550,270)
    # X distance along a barb, Y attachment height on the rachis,
    # Z tone, with the one straw-coloured flight and worn ends.
    sep=s.node('SeparateXYZ','Root, shaft, patina',-1280,380)
    s.set(sep,0,data)
    shade=sep.outputs[2]
    along=s.scaled(data,(.049,1.575,.013),-1330,75)
    nap=s.noise(along,.85,2.,-1130,42)
    ribs=s.noise(along,2.52,1.1,-1130,-300)
    rough=s.remap(nap,.19,.81,.247,.539,-365,-125)
    s.set(s.b,'Roughness',rough)
    # The grooves run all the way to the die cut. Adjacent groups of
    # interlocked barbs catch the sky at slightly different angles.
    drift=s.scalar('MULTIPLY_ADD',nap,2.2,-951,-523,0.)
    phase=s.scalar('MULTIPLY_ADD',sep.outputs[1],19.2,-748,-525,drift)
    lines=s.scalar('SINE',phase,0.,-551,-545)
    grain=s.scalar('MULTIPLY_ADD',lines,.12,-550,-392,ribs)
    s.bump(grain,.093,-313,-375)
    arc=s.node('Tangent','Barb axis',-469,-723)
    arc.direction_type='UV_MAP'
    arc.uv_map=P+'Fibres'
    s.set(s.b,'Tangent',arc.outputs[0])
    s.set(s.b,'Anisotropic',.646)
    base=s.mix(shade,colour('FFF8E8'),colour('91744C'),-880,505)
    stripes=s.remap(nap,.23,.76,.62,1.166,-864,150)
    s.tint(s.mix(1.,base,stripes,-500,355,'MULTIPLY'))
    # The broad translucent areas are between the shafts. The
    # stacked inner ends are more opaque where the barbs emerge.
    bevel=s.remap(sep.outputs[0],.235,6.1,.08,.351,-893,715)
    light=s.scalar('MULTIPLY_ADD',nap,.208,-634,713,bevel)
    veil=s.scalar('MULTIPLY_ADD',shade,-.164,-387,707,light)
    s.set(s.nt.nodes.get('Mix Shader'),0,s.remap(veil,.02,.64,.057,.621,-92,675))
    s.set(s.b,'Sheen Weight',.117)
    s.set(s.b,'Sheen Roughness',.57)
    return s.m


def satin(name,col,rough,scatter,variation,grain,scale):
    s=Surface(finish(name,col,rough,scatter))
    tex=s.node('TexCoord','Surface',-1410,56).outputs['Object']
    coords=s.scaled(tex,scale,-1170,20)
    tooth=s.noise(coords,1430.,1.5,-930,30)
    gain=s.remap(tooth,.24,.76,1.-variation,1.+.28*variation,-700,324)
    s.tint(s.mix(1.,colour(col),gain,-406,305,'MULTIPLY'))
    s.set(s.b,'Roughness',s.remap(tooth,.16,.82,rough+.083,rough-.088,-595,15))
    s.bump(tooth,grain,-418,-218)
    return s.m


def keratin(name,col,rough,scatter):
    s=Surface(finish(name,col,rough,scatter))
    d=s.data('Reed',-1510,435)
    sep=s.node('SeparateXYZ','Flute, height, tone',-1270,595)
    s.set(sep,0,d)
    x,h,tone=sep.outputs
    reed=s.scaled(d,(1.7,.152,.2),-1310,60)
    tooth=s.noise(reed,1.53,1.7,-1040,-65)
    gain=s.remap(tooth,.245,.705,.67,1.115,-821,209)
    warm=s.mix(tone,colour(col),colour('604932'),-917,559)
    s.tint(s.mix(1.,warm,gain,-505,428,'MULTIPLY'))
    s.set(s.b,'Roughness',s.remap(tooth,.2,.79,rough+.124,rough-.088,-556,90))
    dry=s.remap(h,TIES[-1]+.75,TIES[-1]+4.2,.81,.184,-524,271)
    s.set(s.b,'Coat Weight',dry)
    s.set(s.b,'Coat Roughness',.119)
    s.bump(tooth,.057,-500,-280)
    return s.m


def linen():
    """Waxed fabric facing between the drilled seats, with an open weave."""
    s=Surface(finish('Tawny drill','875C39',.72))
    tex=s.node('TexCoord','Cotton',-1510,250).outputs['Object']
    warp=s.noise(s.scaled(tex,(1.,.128,.16),-1200,522),4700.,1.35,-1000,590)
    weft=s.noise(s.scaled(tex,(.095,1.,.11),-1200,199),3500.,1.35,-1000,211)
    tooth=s.scalar('MULTIPLY',warp,weft,-773,343)
    fleck=s.noise(tex,913.,2.,-905,-123)
    level=s.scalar('MULTIPLY_ADD',tooth,.96,-598,355,fleck)
    s.tint(s.mix(level,colour('473124'),colour('946640'),-390,388))
    s.bump(tooth,.137,-385,-63)
    return s.m


def clear_glue():
    v=satin('Shellac','F2BF75',.177,.128,.145,.042,(1.05,1.05,.9))
    b=v.node_tree.nodes.get('Principled BSDF')
    b.inputs['Transmission Weight'].default_value=.395
    b.inputs['Coat Weight'].default_value=.49
    b.inputs['Coat Roughness'].default_value=.111
    return v


def amber():
    # Thickened drop at the limit of a run. Colour depends on depth
    # through the resin, with a broken, hard highlight down the ridge.
    v=satin('Honeyed run','CB8D3A',.139,.113,.246,.037,(2.36,2.36,.95))
    b=v.node_tree.nodes.get('Principled BSDF')
    b.inputs['Transmission Weight'].default_value=.293
    b.inputs['Coat Weight'].default_value=.64
    b.inputs['Coat Roughness'].default_value=.127
    return v


def yarn_size():
    """Twisted cotton soaked in a drying size."""
    v=satin('Starch','E9D6B0',.165,.143,.225,.054,(1.68,1.68,1.))
    b=v.node_tree.nodes.get('Principled BSDF')
    b.inputs['Transmission Weight'].default_value=.129
    b.inputs['Coat Weight'].default_value=.61
    b.inputs['Coat Roughness'].default_value=.151
    return v


def materials():
    return dict(hide=leather(),band=tape(),
        edge=finish('Cotton piping','F3F0E0',.58),
        disk=linen(),
        hole=finish('Socket bore','553619',.71),
        shaft=keratin('Calamus','EAD8B1',.204,.194),
        spine=keratin('Rachis','C6B08A',.234,.093),
        glue=clear_glue(),pool=amber(),
        lacquer=yarn_size(),
        thread=satin('Laced cotton','FBF2E2',.197,.124,.183,.037,(1.8,1.8,2.8)),
        twist=satin('Unbleached ply','DBC397',.285,.085,.184,.034,(2.,2.,2.)),
        fly=satin('Flyaway cotton','FAF5E6',.55,.24,.192,.019,(1.4,1.4,1.7)),
        web=pennaceous(),
        tip=finish('Fringe','F0EEE1',.5,.44))


class Mesh:
    def __init__(self,field=None):
        self.field=field
        self.values=[]
        self.owner=[]
        self.hooks=[]
        self.feather=0
        self.v=[]
        self.f=[]
        self.mat=[]
        self.mats=[]

    def vert(self,p,value=None):
        self.owner.append(self.feather)
        if self.field:self.values.extend(value)
        self.v.append(tuple(p))
        return len(self.v)-1

    def face(self,indices,mat):
        if mat not in self.mats:
            self.mats.append(mat)
        self.mat.append(self.mats.index(mat))
        self.f.append(indices)

    def stitch(self,low,high,mat,closed=True):
        for j in range(0 if closed else 1,len(low)):
            self.face((low[j-1],low[j],high[j],high[j-1]),mat)

    def lathe(self,profile,mat,n=64,origin=(0,0,0),angle=0.,caps=True):
        prev=None
        for r,z in profile:
            row=[self.vert(V(origin)+polar(angle+TURN*j/n,r,z)) for j in range(n)]
            if prev is not None:
                self.stitch(prev,row,mat)
            elif caps:
                self.face(row[::-1],mat)
            prev=row
        if caps:self.face(row,mat)

    def cord(self,path,r,mat,n=8,loop=False):
        prev=axis=None
        for i,p in enumerate(path):
            after=path[(i+1)%len(path)] if loop or i+1<len(path) else p
            before=path[i-1] if i or loop else p
            d=(after-before).normalized()
            if axis is None:axis=Z if abs(d.z)<.9 else B.X
            side=d.cross(axis).normalized()
            axis=side.cross(d)
            radius=r[i] if isinstance(r,list) else r
            row=[self.vert(p+radius*(axis*cos(TURN*j/n)+side*sin(TURN*j/n))) for j in range(n)]
            if prev is not None:self.stitch(prev,row,mat)
            else:
                start=row
                if not loop:self.face(row[::-1],mat)
            prev=row
        if loop:self.stitch(row,start,mat)
        else:self.face(row,mat)

    def part(self,name,flex=False):
        name=P+name
        me=bpy.data.meshes.new(name)
        me.from_pydata([(x*.001,y*.001,(z-COM)*.001) for x,y,z in self.v],[],self.f)
        for m in self.mats:me.materials.append(m)
        me.polygons.foreach_set('material_index',self.mat)
        me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        if self.field:
            data=me.attributes.new(P+self.field,'FLOAT_VECTOR','POINT')
            data.data.foreach_set('vector',self.values)
        if self.field=='Pen':
            # True UV gradient of the fine reflections along each barb.
            indices=np.empty(len(me.loops),dtype=np.int32)
            me.loops.foreach_get('vertex_index',indices)
            uv=np.asarray(self.values,dtype=np.float32).reshape(-1,3)[indices,:2]/32.
            layer=me.uv_layers.new(name=P+'Fibres',do_init=False)
            layer.uv.foreach_set('vector',uv.ravel())
        me.update()
        obj=bpy.data.objects.new(name,me)
        B.collection('BIRD').objects.link(obj)
        B.attach(obj,'BIRD','COM')
        # Real-time strokes rotate through much of a turn during a shutter.
        if B.SHOT=='S3':obj.cycles.motion_steps=3
        if flex:response(obj,self)
        return obj


def mount_sampler(actor,part):
    """Read, never re-key, an existing control in the unparented shared rig."""
    try:
        ad=B.anchor(actor,part).animation_data
    except KeyError:
        # Isolated geometry tests may supply only the mass centre.
        return None
    if not ad or not ad.action:
        return None
    curves={(f.data_path,f.array_index):f
            for layer in ad.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle==ad.action_slot.handle
            for f in bag.fcurves}
    def sample(f):
        p=V([curves['location',j].evaluate(f) for j in range(3)])
        q=B.Q([curves['rotation_quaternion',j].evaluate(f) for j in range(4)])
        return p,q.normalized()
    return sample


def clamp_motion():
    """Slip of the actual pad plane relative to the signed Y pinch planes.

    The bird and hand controls use different subframe schedules. Even
    with the same analytical pinch point a fast lift can load the tip
    against one pad. Resolve those differences locally in the vanes.
    The last side slips out after the feed, before the cork is struck.
    """
    if B.now(0)>B.T(B.RELEASE):return []
    tool=mount_sampler(B.TEAL,'HAND_R')
    bird=mount_sampler('BIRD','COM')
    if not (tool and bird):return []
    release=B.local(B.SHOT,B.T(B.RELEASE))
    last=min(release,B.N+1)
    times={n/SERVICE_STEPS for n in range(SERVICE_STEPS*int(last)+1)}
    if 0<=release<=B.N:
        times.update(release+j/50 for j in range(1,29))
    def drift(f):
        p,q=bird(f)
        h,r=tool(f)
        # Project the transverse error at the midpoint of the pinch.
        relative=r.inverted()
        Y=(relative@q).to_matrix()[1]
        offset=(relative@(p-h)).y*1000
        return (-(offset+Y.z*PINCH)/Y.y,-Y.x/Y.y,-Y.z/Y.y)
    keys=[]
    for f in sorted(times):
        d,dx,dz=drift(min(f,release+.18))
        if f>release:
            # During withdrawal one jaw may graze the departing tip.
            # Its bend recovers over the next fifteen milliseconds.
            elast=1.-B.ramp(f,release+.18,release+.54)
            d*=elast
            dx*=elast
            dz*=elast
            positive,negative=min(0.,d),max(0.,d)
        else:positive=negative=d
        keys.append((f,positive,negative,dx,dz))
    return keys


def write_shape(key,points):
    # One array write keeps updates off the dependency graph until the
    # entire shape is ready. All calculations above this level are in mm.
    key.data.foreach_set('co',np.asarray(.001*points,dtype=np.float32).ravel())


def ease(x,low,high):
    u=np.clip((x-low)/(high-low),0.,1.)
    return u*u*(3.-2.*u)


def seat_tips(o,coords,motion):
    if not motion:return
    x,y,z=coords.T
    press=ease(np.abs(y),16.,26.8)*ease(z,19.,40.)
    levers=(y>=0.,y<0.,x,z-PINCH)
    for k,label in enumerate(('Pad positive','Pad negative','Skew','Pitch')):
        values=[a[1+k] for a in motion]
        bound=max(map(abs,values))
        if bound<(.0005 if k<2 else .00006):continue
        key=o.shape_key_add(name=P+label,from_mix=False)
        key.slider_min=-1.
        delta=coords.copy()
        delta[:,1]+=press*levers[k]*bound
        write_shape(key,delta)
        for f,value in zip((a[0] for a in motion),values):
            key.value=value/bound
            key.keyframe_insert('value',frame=f)


def spring_keys(flare):
    samples=dict(B.strike_frames())
    for t in B.CONTACT_TIMES:
        # Preserve the small secondary crest at 7 ms on the approach,
        # and bracket any trough displaced by Blender's .01 frame merge.
        for ms in (-7.,-4.75,-2.25,-1.75):
            f=B.local(B.SHOT,t+ms*.001)
            if 0.<f<B.N+1 and min(abs(f-x) for x in samples)>.0102:
                samples[f]=B.now(f)
    for f,t in sorted(samples.items()):
        flare.value=(B.flare(t)-1)/OPEN
        flare.keyframe_insert('value',frame=f)


def shape_spring(keys,flare):
    """Bake a Bezier segment for each cubic interval of the flare.
    Sample at both one-third points for the two handle heights. This
    retains the lobes of the vibration even between the strike keys.
    """
    path=flare.path_from_id('value')
    curves=[c for layer in keys.animation_data.action.layers for s in layer.strips
            for bag in s.channelbags for c in bag.fcurves if c.data_path==path]
    def target(f):return (B.flare(B.now(f))-1.)/OPEN
    for curve in curves:
        points=list(curve.keyframe_points)
        for left,right in zip(points,points[1:]):
            x,a=left.co
            y,b=right.co
            if a==b==0. and target((x+y)/2.)==0.:continue
            h=(y-x)/3.
            p=27*target(x+h)-8*a-b
            q=27*target(y-h)-8*b-a
            left.interpolation='BEZIER'
            left.handle_right_type='FREE'
            right.handle_left_type='FREE'
            left.handle_right=(x+h,(2*p-q)/18.)
            right.handle_left=(y-h,(2*q-p)/18.)
        curve.update()


def web_load(t):
    """Air load bends the *unlocked edges* of a few feathers as the
    shuttle tumbles. They first yield, then return past the rest shape.
    No extra motion is applied to the shafts, knots or their contacts.
    """
    def pulse(d):
        if d<=0. or d>=.126:return 0.
        # Free edge rolls open after acceleration and closes again.
        x=d/.012
        return x*exp(1.-x)*cos(d*51.-.39)*(1.-B.ramp(d,.09,.126))
    result=0.
    for ti in B.CONTACT_TIMES:
        if ti<=t<ti+.126:result+=pulse(t-ti)
    # Nose strikes the floor first. The lip catches the boards twice.
    # Shorter free response after each touch. Nothing persists at rest.
    if B.LAND<t<B.LAND+.373:
        a=t-B.LAND
        result+=.78*pulse(a)+.49*pulse(a-.217)+.23*pulse(a-.303)
        result*=1.-B.ramp(a,.347,.373)
    return result


def barb_spring(o,batch,coords):
    if B.SHOT not in ('S3','S5','S6'):return
    key=o.shape_key_add(name=P+'Loose barbs',from_mix=False)
    key.slider_min=-1.
    i=np.asarray(batch.owner)
    u=np.asarray(batch.values).reshape(-1,3)
    # X measures the running length along a barb. Y identifies the
    # group that has pulled away. Rock those ends about the rachis.
    x,y,z=coords.T
    local=u[:,1]-47*i
    cant=np.arctan2(y,x)
    tear=np.where(i==SPLIT,1.32*ease(local,48.,53.),0.)
    # The second softened edge has a crease tucked just under its
    # fringe. It cannot take the full excursion without folding back.
    ruffled=np.where(i==RUBBED[0],.97,np.where(i==RUBBED[1],.594,0.))
    thin=np.where(i==KINK,.76,0.)
    lift=-(tear+ruffled+thin)*ease(z,36.,49.)*ease(u[:,0],1.,5.)
    # Keep clear of the bearing quill and all its neighbouring barbs.
    lift*=1.-ease(abs(y),24.,29.)
    pts=coords+np.column_stack((np.cos(cant)*lift,np.sin(cant)*lift,-.27*lift))
    write_shape(key,pts)
    for f,t in B.strike_frames():
        key.value=web_load(t)
        key.keyframe_insert('value',frame=f)


def response(o,batch):
    """Anchor the lace. Open along each quill's radial direction.

    Bending a free length l by d*u² adds slope 2du/l at station u.
    Keep slant length by shortening the axial span by the integral of
    the slope change (including the stem's initial rake).
    """
    o.shape_key_add(name=P+'Free')
    keys=o.data.shape_keys
    keys.name=o.name+' flex'
    flare=o.shape_key_add(name=P+'Open')
    pads=o.shape_key_add(name=P+'Clamp')
    coords=np.asarray(batch.v,dtype=float)
    coords[:,2]-=COM
    x,y,z=coords.T
    u=np.clip((z+COM-H-TIES[-1])/(SKIRT-TIES[-1]),0.,1.)
    a=ANGLE+STEP*np.asarray(batch.owner)
    dr=RIM*OPEN*u*u
    shorten=dr*(.36+.134*u)
    spread=coords+np.column_stack((np.cos(a)*dr,np.sin(a)*dr,-shorten))
    # The caught end stays seated in the folded barbs up to full
    # extension. At the strike LIFE takes the loose piece away.
    for idx,root,u,station in batch.hooks:
        change=fragment_seat(station,1.)-fragment_seat(station,0.)
        delta=(1.-u)*(spread[root]-coords[root])+u*np.asarray(change)
        spread[idx]=coords[idx]+delta
    write_shape(flare,spread)
    spring_keys(flare)

    # Each pad seats on the high line of one sloping feather. Round
    # off the compressed web away from that narrow strip so whole faces
    # cannot lie coincident with the parallel jaws.
    pinch=coords.copy()
    # The pad's first axial land extends 1.30 mm above PINCH.
    # Seat the pressure ridge inside the land, clear of its rounded lip.
    distance=(x-2.03*np.sign(y))**2+(z-PINCH-.998)**2
    limit=CLOSED-.105*(1.-np.exp(-np.maximum(distance-.075,0.)/35.))
    delta=np.abs(y)-limit
    eased=CREASE*.25*np.maximum(0.,1-np.abs(delta)/CREASE)**2
    pinch[:,1]=np.sign(y)*(np.minimum(np.abs(y),limit)-eased)
    write_shape(pads,pinch)
    frames={f for f,t in B.frames()}
    if B.SHOT=='S3':
        frames.update(B.local(B.SHOT,B.T(B.RELEASE+i/50)) for i in range(24))
    for f in sorted(frames):
        pads.value=1-B.sat((B.jaws(B.now(f))*1000-CLOSED)/2.06)
        pads.keyframe_insert('value',frame=f)
    seat_tips(o,coords,clamp_motion())
    if batch.field=='Pen':barb_spring(o,batch,coords)
    B.linear(keys)
    shape_spring(keys,flare)
    keys.animation_data.action.name=o.name+' spring'


def scuff(a,z):
    """String polish across the nose and fine dirt trapped under the binding."""
    u=R*math.remainder(a-math.radians(-155.),TURN)
    v=z-7.05+.405*u
    rub=.864*exp(-((u/5.21)**2+(v/.83)**2))+.427*exp(-(((u-.8)/5.7)**2+((v-1.76)/1.27)**2))
    rub+=.21*exp(-(((u-.5)/6.3)**2+((v-1.65)/3.85)**2))
    # A few fragments from the same graze along the grain of the hide.
    rub+=.34*exp(-(((u-2.7)/1.36)**2+((v+1.83)/.54)**2))
    rub+=.51*exp(-(((u+4.6)/1.63)**2+((v-3.84)/.69)**2))
    rub+=.39*exp(-(((u-2.9+.28*v)/.57)**2+((v-.21)/2.24)**2))
    rub+=.66*exp(-(((u+1.46+.48*v)/.41)**2+((v-.36)/1.63)**2))
    rim=B.ramp(z,H-7.6,H-5.6)
    tone=1.-.296*(1.-B.ramp(z,2.3,8.1))-.096*B.ramp(z,H-10.,H-6.)
    return (rub,rim*(.408+.110*sin(13*a)+.061*cos(27*a)),tone)


def base_cap(m):
    a=Mesh('Press')
    # Include exact tangencies to the racket as well as both orientations
    # of the cork on the floor. The angles belong to the leather itself.
    angles={i*TURN/CAP_STEPS for i in range(CAP_STEPS)}
    latitudes={pi*.5*(i+1)/CAP_RINGS for i in range(CAP_RINGS)}
    directions=[_DOWN,B.shuttle(B.LAND)[1].inverted()@(-Z)]
    for i,t in enumerate(B.CONTACT_TIMES):
        _,q=B.shuttle(t)
        _,r,_=B.contact(i)
        directions.append(q.inverted()@(r@(-B.X)))
    for d in directions:
        angles.add(atan2(d.y,d.x)%TURN)
        latitudes.add(math.acos(-d.z))
    angles=sorted(angles)
    nose=a.vert((0,0,0),scuff(0.,0.))
    profile=[(R*sin(b), R*(1.-cos(b))) for b in sorted(latitudes)]
    profile.extend((R,z) for z in (R+.35,R+.94,R+1.8,R+3,R+4,R+4.8,R+5.5,H-5.88,H-5.5,H-5.08))
    # Leather is .58 mm thick, turned in under the green tape.
    profile.extend(((R-.054,H-4.79),(R-.18,H-4.69),(R-.48,H-4.7),(R-SKIN,H-4.81)))
    prev=None
    for r,z in profile:
        row=[]
        for t in angles:
            p=polar(t,r,z)
            if z>R:
                crease=(.51+.29*sin(t*18+.02*z)+.2*cos(t*51-.11*z))
                p+=polar(t,-.119*crease**2*B.ramp(z,R,H-5.),0.)
            row.append(a.vert(p,scuff(t,z)))
        if prev:a.stitch(prev,row,m['hide'])
        else:
            for j in range(len(angles)):a.face((nose,row[j],row[j-1]),m['hide'])
        prev=row
    # Turn the inner layer back down to the nose. Keep the curved
    # contact face dense and the concealed leather backing economical.
    rc=R-SKIN
    back=[(rc-.061,H-5.17),(rc-.05,H-6.03),(rc-.023,H-8.1),(rc,R)]
    for i in range(CORE_STEPS-1,0,-1):
        b=(pi*.5)*i/CORE_STEPS
        back.append((rc*sin(b),R-rc*cos(b)))
    for r,z in back:
        row=[a.vert(polar(t,r,z),scuff(t,z)) for t in angles]
        a.stitch(prev,row,m['hide'])
        prev=row
    inner=a.vert((0.,0.,SKIN),scuff(0.,SKIN))
    for j in range(len(angles)):
        a.face((inner,prev[j-1],prev[j]),m['hide'])
    a.part('Cork')


def collar(m):
    # A single length of tape with rolled edges and the end laid over
    # the start. Narrow grayed scuff near the edge of the overlap.
    a=Mesh('Wrap')
    seam=math.radians(198.)
    overlap=.178
    low=H-5.79
    profile=[(-.10,0.),(-.015,-.034),(.06,-.024),(.112,.03),(.133,.146),
             (.135,.37),(.137,.63),(.138,.86),(.14,1.24),(.14,1.81),(.135,2.6),
             (.154,3.37),(.193,3.89),(.207,4.146),(.215,4.235),(.218,4.674),
             (.203,4.769),(.158,5.11),(.153,5.36),(.124,5.586),
             (.07,5.69),(-.067,5.7),(-.115,5.64)]
    prev=None
    # Dense sampling at the overlapped end for the visible rubbed-off
    # patch and the short step in the tape.
    stations=sorted(set([i*TURN/BAND_STEPS for i in range(BAND_STEPS+1)]+
                        [TURN+overlap*i/9 for i in range(1,10)]+
                        [TURN-.04,TURN-.018,TURN-.007,TURN+.006]))
    for x in stations:
        row=[]
        for dr,h in profile:
            skew=.059*(h/5.7-.5)
            t=x+seam+skew
            u=R*math.remainder(t-math.radians(226.),TURN)
            v=h-1.31-.38*u
            nick=exp(-((u/1.66)**2+(v/.55)**2))+.48*exp(-((u/2.78)**2+((v-.63)/.33)**2))
            nick+=.79*exp(-(((u-2.52)/.44)**2+((v-.18)/.51)**2))
            raise_end=.284*B.ramp(x,TURN-.063,TURN-.004)
            wrinkle=.053*cos(11*t+h*.48)*sin(4*t+.27*h)+.026*sin(49*t+h*.618)
            wrinkle+=.029*sin(26*t-.469*h)*B.ramp(h,2.5,4.89)
            # Fine breadthwise ridges trapped in the adhesive just
            # before the overlap. These break up the long reflection.
            lap=R*(x-TURN)
            strain=lap+.168*h
            wrinkle+=.211*exp(-((strain+2.94)/.74)**2)*sin(1.12*h-1.13)
            wrinkle+=.121*exp(-((strain+1.72)/.549)**2)*cos(1.46*h+.25)
            # The film stretches down over a ridge at the lap. Keep
            # its tension highest at mid-height, away from both edges.
            curl=B.ramp(h,.33,1.33)*(1.-B.ramp(h,1.63,2.53))
            wrinkle+=curl*.271*exp(-((strain-1.04)/1.22)**2)
            wrinkle+=.092*exp(-((h-4.27)/.173)**2)*exp(-((lap+.7)/2.11)**2)
            wrinkle+=.048*exp(-((strain+.57)/.38)**2)*cos(2.14*h)
            wrinkle+=.068*exp(-((lap-1.45)/.64)**2)*sin(1.79*h-.65)
            r=R+dr+raise_end+wrinkle
            z=low+h+.05*sin(t*5)+.022*cos(t*9)+.10*x/TURN
            z+=.093*nick*B.ramp(1.6-h,0,1)
            lift=.115*B.ramp(x,TURN+overlap-.035,TURN+overlap)*(.12+.98*B.ramp(h,2.12,5.63))
            edge=.087*B.ramp(dr,.04,.14)*(1-B.ramp(h,0,.25))
            if x==stations[-1]:edge+=.474+.28*sin(h*1.25)
            rule=float(4.23<h<4.68)
            row.append(a.vert(polar(t,r+lift,z),(1.53*nick,edge,rule)))
        if prev:a.stitch(row,prev,m['band'])
        else:a.face(row,m['band'])
        prev=row
    a.face(prev[::-1],m['band'])
    a.part('Green tape, overlapped')
    b=Mesh()
    path=[]
    for j in range(SEAM_STEPS):
        t=j*TURN/SEAM_STEPS
        path.append(polar(t,R-.032+.017*sin(t*18),low-.121+.058*sin(t*5)+.029*cos(t*9)))
    b.cord(path,.146,m['edge'],n=8,loop=True)
    path=[]
    for j in range(SEAM_STEPS):
        t=j*TURN/SEAM_STEPS
        path.append(polar(t,R-.12+.038*sin(t*23),H-.012+.043*sin(t*5)+.024*cos(t*9)))
    b.cord(path,[.251+.027*sin(j*1.27)+.02*cos(j*.56) for j in range(SEAM_STEPS)],
           m['edge'],n=7,loop=True)
    b.part('Turned seam')


def sockets(m):
    """The cotton facing and solid cork under the skin form one volume.

    Share radial seams all the way around. Each drilled cell runs from
    the round bore to its four neighbours. The bores taper inward with
    the roots to leave a web of cork between them at the narrow end.
    """
    a=Mesh()
    start=ROOT-2.35
    end=R-.097
    steps=DRILL_STEPS
    n=steps*N
    theta=[ANGLE+STEP*(j/steps-.5) for j in range(n)]
    outer=[a.vert(polar(t,end,H-.031)) for t in theta]
    inner=[a.vert(polar(t,start,H-.043)) for t in theta]
    seams=[]
    for i in range(N):
        j=i*steps
        seam=[outer[j]]
        for k in range(1,steps):
            seam.append(a.vert(polar(theta[j],end+(start-end)*k/steps,H-.031)))
        seams.append(seam+[inner[j]])
    last=a.vert((0.,0.,H-.044))
    for i,pen in enumerate(PENS):
        left=i*steps
        right=left+steps
        row=outer[left:right]+seams[(i+1)%N][:-1]
        row.extend(inner[(right-k)%n] for k in range(steps))
        row.extend(seams[i][:0:-1])
        for j in range(steps):
            a.face((last,row[3*steps-j],row[3*steps-j-1]),m['disk'])
        t,r,_=pen.axis(0.)
        center=polar(t,r,0.)
        dirs=[]
        for k in row:
            p=V(a.v[k])-center
            p.z=0.
            dirs.append(p.normalized())
        for radius,depth,material in (
                (1.57,.041,'disk'),(1.49,.129,'disk'),(1.44,.27,'hole'),
                (1.409,.63,'hole'),(1.27,5.,'hole'),(1.08,10.86,'hole'),
                (1.041,DRILL_DEPTH-.18,'hole'),(.945,DRILL_DEPTH,'hole')):
            t,r,_=pen.axis(-depth)
            c=polar(t,r,H-depth)
            low=[a.vert(c+radius*d) for d in dirs]
            a.stitch(row,low,m[material])
            row=low
        a.face(row,m['hole'])

    # Cloth folds over the lip onto the cut, under the upper tape edge.
    prev=outer
    rc=R-SKIN
    cap=[(end+.021,H-.102),(end+.012,H-.25),(end,H-.48),
         (end,H-4.48),(end-.12,H-4.71),(rc+.034,H-5.02),
         (rc-.015,H-5.72),(rc-.013,R)]
    for i in range(CORE_STEPS-1,0,-1):
        b=(pi*.5)*i/CORE_STEPS
        cap.append(((rc-.013)*sin(b),R-(rc-.013)*cos(b)))
    for i,(r,z) in enumerate(cap):
        row=[a.vert(polar(t,r,z)) for t in theta]
        a.stitch(row,prev,m['disk' if i<3 else 'hole'])
        prev=row
    nose=a.vert((0.,0.,SKIN+.013))
    for j in range(n):
        a.face((nose,prev[j],prev[j-1]),m['hole'])
    a.part('Cotton deck and sockets')


def resin(m):
    """An uneven tide of amber glue on the cotton, hard run up one quill."""
    a=Mesh()
    rng=Random(SEED+241)
    for pen in PENS:
        head=rng.uniform(.46,1.89)
        width=rng.uniform(1.73,2.03)
        phi=rng.uniform(-pi,pi)
        puddle=rng.uniform(.10,.44)
        row=None
        # The narrow side of the bead lies against the flare of the quill.
        for k,(run,ramp) in enumerate(((-.248,.12),(-.066,.96),(.019,1.),
            (.146,.59),(.33,.32),(.62,.14),(.92,.0),(1.24,-.15))):
            nextrow=[]
            for j in range(GLUE_SIDES):
                b=TURN*j/GLUE_SIDES
                high=(.86+.30*sin(b+phi)+.23*sin(3*b-phi)+.091*sin(7*b+phi))
                h=run*head*high
                if k<2:h=min(h,-.17 if not k else -.085)
                t,r,w=pen.axis(h)
                fillet=min(2.12,max(1.33,width+puddle*cos(b+phi)-.15*cos(b)+.131*sin(b*3+phi)))
                rho=w*(1.-.064*cos(4*b)-.064*cos(8*b))
                u=r+(rho*(1-ramp)+fillet*ramp)*cos(b)
                v=(w*.91*(1-ramp)+fillet*ramp)*sin(b)
                p=polar(t,u,H+h)+polar(t+pi/2,v,0.)
                nextrow.append(a.vert(p))
            if row:a.stitch(row,nextrow,m['glue'])
            else:a.face(nextrow[::-1],m['glue'])
            row=nextrow
        a.face(row,m['glue'])
        if pen.i==RUN:
            strand=[]
            for h in (.18,.49,.87,1.32,1.9,2.38,3.2,4.15,4.74,5.12,5.39,5.63,5.77):
                t,r,w=pen.axis(h)
                ang=-.54+.054*h+.077*sin(h*1.9)
                slope=cos(ang)*w*(1-.064*cos(4*ang)-.064*cos(8*ang))
                c=polar(t,r+slope-.059,H+h)+polar(t+pi/2,.91*sin(ang)*w,0.)
                strand.append(c)
            a.cord(strand,[.55,.521,.447,.415,.38,.34,.305,.29,.424,.484,.465,.346,.113],
                   m['pool'],12)
    a.part('Glue menisci')


def thread_height(k,i):
    shift=Random(SEED+451*i+k*39).uniform(-.34,.31)
    if i==TIE_OFF and k:shift+=.52
    return TIES[k]+.222*sin(PENS[i].t*2+k)+shift


def anchor_thread(k,i):
    # The anchor of the twisted course on the outer face of the shaft.
    h=thread_height(k,i)
    t,r,w=PENS[i].axis(h)
    return polar(t,r+w+.412,H+h)


def course(a,k,m):
    centers=[anchor_thread(k,i) for i in range(N)]
    plies=[[],[]]
    coat=[]
    skin=[]
    count=TURNS[k]
    for i,cur in enumerate(centers):
        nxt=centers[(i+1)%N]
        d1=(nxt-centers[i-1])*.5
        d2=(centers[(i+2)%N]-cur)*.5
        for j in range(TWINE_STEPS):
            t=j/TWINE_STEPS
            f=(i+t)/N
            # Slightly flattened curve between lashings under tension.
            mid=cur.lerp(nxt,t)
            c=cur.lerp(nxt,B.smooth(t))+t*(1-t)*((1-t)*d1-t*d2)
            o=c.lerp(mid,.73)+Z*(.056+.09*cos(9*f+2*k))*sin(pi*t)
            n=V((o.x,o.y,0.)).normalized()
            phase=TURN*count*f+.31*sin(TURN*5*f)+k*.92
            # Glue smooths the twisting outline. Slightly starved between knots.
            coat.append(o)
            skin.append(.561+.186*cos(pi*t)**6+.087*sin(phase*.7)+.066*sin(f*TURN*17.))
            offset=.306*(n*cos(phase)+Z*sin(phase))
            for l in range(2):
                plies[l].append(o+(-1 if l else 1)*offset)
    for path,width,item in zip(plies,(.41,.371),('thread','twist')):
        a.cord(path,width,m[item],n=7,loop=True)
    a.cord(coat,skin,m['lacquer'],n=10,loop=True)


def wick(a,pen,h,k,m):
    # Resin trapped between the back of the hitch and the shaft.
    # Let it draw a little up the corners of each longitudinal flute.
    rng=Random(SEED+3313*pen.i+47*k)
    phase=rng.uniform(-pi,pi)
    rise=rng.uniform(.91,1.48)
    depth=rng.uniform(.097,.218)
    prev=None
    for dz,dw in ((-1.,-.26),(-.79,-.016),(-.41,.65),(0.,1.),(.41,.66),(.79,.036),(1.,-.26)):
        row=[]
        for j in range(SHAFT_SIDES):
            b=j*TURN/SHAFT_SIDES
            run=1.+.080*cos(b*4+phase)+.174*sin(b*3+phase)+.063*cos(7*b-phase)
            u=h+dz*rise*run
            t,r,w=pen.axis(u)
            d=depth*dw-.144*abs(dz)**10
            rad=(w*(1.-.064*cos(4*b)-.064*cos(8*b))+d)
            x=rad*cos(b)
            y=(w*.91+d)*sin(b)
            row.append(a.vert(polar(t,r+x,H+u)+polar(t+pi/2,y,0.)))
        if prev:a.stitch(prev,row,m['lacquer'])
        else:a.face(row[::-1],m['lacquer'])
        prev=row
    a.face(row,m['lacquer'])


def lashing(a,pen,k,m):
    """A hitch doubles behind each shaft then crosses the plies."""
    i=pen.i
    h=thread_height(k,i)
    skew=(k==1 and i==TIE_OFF)
    rng=Random(SEED+581*i+15*k)
    tilt=1.01 if skew else rng.uniform(-.43,.507)
    width=rng.uniform(.292,.390)
    path=[]
    for j in range(HITCH_STEPS):
        b=-1.01+TURN*j/25
        u=h+.348*cos(b*.5)+tilt*sin(b)+(.35 if skew else .12)*cos(b*1.42+.87)
        t,r,w=pen.axis(u)
        q=.897*B.smooth(cos(b)*2.5)*B.smooth(1.33-abs(u-h))
        dr=(w+.241+q)*cos(b)
        dy=(.91*w+.234)*sin(b)
        path.append(polar(t,r+dr,H+u)+polar(t+pi/2,dy,0))
    a.cord(path,width,m['thread'],n=7)
    # Irregular second pass over the whipping, laid across the course.
    # Exposed cotton at the crown. A darker strand dives under it.
    bridge=[]
    for j in range(13):
        k0=(j-6)/6.
        dz=(1.25+.16*sin(i))*k0
        cross=(.645+.37*cos(i*2.73))*(-k0 if i%4 else k0)
        b,r0,w0=pen.axis(h+dz)
        rise=1.41*sqrt(1.-abs(k0)**2.4)+.114*cos(3.6*k0+i)-.424
        x0=r0+w0+.335+rise-.566*cross**2
        bridge.append(polar(b,x0,H+h+dz)+polar(b+pi/2,cross,0))
    a.cord(bridge,width*.72,m['twist' if i%5 else 'thread'],n=6)
    # Small pool of varnish bridges the back of the whipping to the quill.
    t,r,w=pen.axis(h)
    ctr=polar(t,r+w+.21,H+h)
    size=rng.uniform(.997,1.24)
    a.lathe([(.21,-.83),(.78*size,-.57),(size,-.19),(size,.23),(.81*size,.58),(.24,.80)],
            m['lacquer'],10,ctr,t)
    wick(a,pen,h,k,m)
    if (i+k*3)%5==3:
        # Small runs of exposed fibres where the lacquer has cracked.
        # Stitch both ends back underneath the hitch.
        fibre=[]
        for j in range(12):
            u=j/11.
            run=.26+.69*sin(u*pi)
            ang=t+(-.102*u+.051)
            dz=.39*cos(pi*u+.61)+.92*sin(pi*u)+.101*sin(3*pi*u)
            fibre.append(polar(ang,r+w+run,H+h+dz))
        a.cord(fibre,.059,m['fly'],n=5)
    if skew:knot_tail(a,m,t,r,w,h)


def knot_tail(a,m,t,r,w,h):
    ctr=polar(t,r+w+.75,H+h)
    n=polar(t,1.,0.)
    y=polar(t+pi/2,1.,0.)
    def knot(x,d,z):return ctr+x*n+d*y+z*Z
    # Overhand knot and a short end, cut back and beginning to unravel.
    path=[]
    for j in range(KNOT_STEPS):
        x=j/(KNOT_STEPS-1)*TURN*1.65
        path.append(knot(.977*sin(x),.23*cos(x)-.31*x+.65,.92*cos(x)))
    a.cord(path,.359,m['thread'])
    # Laid up against the knot before the tail was trimmed. The cut
    # plies have come untwisted, one snagged on the other.
    end=Mesh()
    path=[knot(x,d,z) for x,d,z in [(-.49,-1.41,-.46),(.22,-1.85,-.89),
        (.94,-2.18,-1.14),(1.76,-2.55,-1.34),(2.31,-2.84,-1.78),
        (2.59,-3.01,-2.21),(2.89,-3.22,-2.85),(3.18,-3.34,-3.49),
        (3.65,-3.72,-4.34),(4.03,-4.29,-5.17),(4.15,-4.56,-5.76),
        (4.12,-4.65,-6.19)]]
    for sign in (1,-1):
        arc=[p+sign*.133*(n*cos(k*1.6)+y*sin(k*1.6)) for k,p in enumerate(path)]
        end.cord(arc,[.239,.226,.206,.204,.199,.205,.197,.174,.171,.155,.147,.119],
                 m['thread' if sign>0 else 'fly'],6)
    for i in range(FRAY_FIBRES):
        d=(i-(FRAY_FIBRES-1)*.5)*.56
        loose=[path[-2],path[-1]+d*n*.14,
               path[-1]+d*n*.49-.41*Z+d*y*.21,
               path[-1]+d*n*.84-(.96+abs(d))*Z+d*y*.69,
               path[-1]+d*n*(1.21 if i%2 else 1.42)-(3.46-i*.42+abs(d))*Z+1.17*d*y]
        end.cord(loose,[.118,.108,.093,.058,.024],m['fly'],5)
    tail_flex(end,n,y,ctr)


def tail_flex(batch,n,y,ctr):
    """The free end is soft. The knot and the two wraps stay fixed.
    Compute its response to the actual lift, clamp stop and stroke
    impulses in story seconds, then key the result in local time.
    """
    obj=batch.part('Unravelling end')
    obj.shape_key_add(name=P+'Tied')
    bend=obj.shape_key_add(name=P+'Trailing')
    bend.slider_min=-1.
    coords=np.asarray(batch.v,dtype=float)
    d=ctr.z-coords[:,2]
    coords[:,2]-=COM
    fall=np.minimum(1.,np.maximum(0.,(d-1.)/8.))**1.58
    coords+=fall[:,None]*np.asarray(1.85*n+1.03*y+1.24*Z)
    write_shape(bend,coords)

    # A damped cantilever with measured forcing from the clamp motion.
    # Integrate off line. Store only the resulting displacement.
    first=B.T(70)
    dt=1./240.
    drive=[]
    e=v=0.
    for k in range((B.RELEASE-70)*10+10):
        t=first+k*dt
        p0=B.held(t-dt)[0]
        p=B.held(t)[0]
        p1=B.held(t+dt)[0]
        g=(p1.z-2*p.z+p0.z)/dt**2 if t<B.T(B.RELEASE)-dt else 0.
        v+=dt*(-278.*e-11.5*v-15.1*g)
        e+=dt*v
        drive.append(e*(1.-B.ramp(t,B.T(B.RELEASE),B.T(B.RELEASE+.8))))
    def lag(t):
        ix=(t-first)/dt
        if 0.<=ix<len(drive)-1:
            j=int(ix)
            return B.mix(drive[j],drive[j+1],ix-j)
        return 0.
    for f,t in B.strike_frames():
        x=lag(t)
        for ti in (*B.CONTACT_TIMES,B.LAND):
            elapsed=t-ti
            if 0.<elapsed<.22:
                x+=1.14*sin(102.*elapsed)*exp(-23.*elapsed)
        bend.value=math.tanh(x)
        bend.keyframe_insert('value',frame=f)
    keys=obj.data.shape_keys
    keys.name=obj.name+' flex'
    keys.animation_data.action.name=obj.name+' flex'
    B.linear(keys)


def lacing(m):
    a=Mesh()
    for k in range(len(TIES)):
        course(a,k,m)
        for pen in PENS:lashing(a,pen,k,m)
    a.part('Two-ply lacing')


# All the barbs of a flight go back to one rachis. Its centreline is
# slightly curved. The chosen set of one wing always laps in +theta.
class Pen:
    def __init__(self,i):
        self.i=i
        rng=Random(SEED+719*i)
        self.t=ANGLE+i*STEP
        self.wiggle=rng.uniform(-.61,.76)
        self.root_skew=rng.uniform(-.17,.17)
        self.camber=rng.uniform(.0,.39)
        self.cant=rng.uniform(.179,.222)
        self.thick=rng.uniform(-.06,.07)
        self.golden=rng.uniform(.00,.139)+(.342 if i==REPLACEMENT else 0)
        self.end=SKIRT-(0 if i==FOOT else rng.uniform(.06,.96))
        self.soft=i in RUBBED
        self.slope=rng.uniform(1.09,1.33)
        self.trim=rng.uniform(.44,.59)
        self.rounding=rng.uniform(.11,.217)
        self.fold=rng.uniform(.105,.214)

    def axis(self,h):
        u=max(0.,h/SKIRT)
        r=ROOT+(RIM-.415-ROOT)*u
        # Small camber and common hand to the twist, not a straight cage.
        r+=self.camber*sin(pi*u)
        if self.i==FOOT:r+=.205*B.ramp(h,55.,60.)
        if h<0:r+=.351*h
        theta=self.t+(self.root_skew*(1-u)+self.wiggle*sin(pi*u)+.49*sin(TURN*u))/r
        w=1.28-.83*(u**1.32)-.106*B.ramp(u,.71,1.)+self.thick*(1-u)
        # Glued root is built up outside the top cloth. The drilled
        # spigot beneath it stays the same size. Taper to a white point.
        w+=.213*B.ramp(h,-.12,1.08)*(1.-B.ramp(h,9.,27.))
        w+=.065*B.ramp(h,22.,35.)*(1.-B.ramp(h,50.,60.))
        if h<0:w*=1.+.285*h/DRILL_DEPTH
        return theta,r,w

    def point(self,h,w,lift=0):
        t,r,_=self.axis(h)
        curl=self.cant*w-.0167*w*w
        # Slight spoon cup, rolled at the trimmed edge.
        curl+=.019*w*sin(h*.25+self.i)-.16*B.ramp(abs(w),5.,7.6)
        curl+=.073*(sin(h*.61+self.i*9)+.41*sin(h*1.61+self.i*6))*abs(w)*.14
        # Slightly worn, turned-back tips on two feathers.
        if self.soft:curl-=.63*B.ramp(h,53,60)
        r+=curl+lift
        return polar(t+w/r,r,H+h)

    def support(self,p):
        # Stay inside the ring and preserve a true supporting plane where
        # the rim touches. This is done once, in rest coordinates.
        X,Y,U=p
        ds=_DOWN.x*X+_DOWN.y*Y
        d0=hypot(_DOWN.x,_DOWN.y)*RIM+(L-U)*_DOWN.z
        q=min(1.,RIM/hypot(X,Y),d0/ds if ds>0 else 1.)
        return V((q*X,q*Y,min(L,U)))


PENS=tuple(Pen(i) for i in range(N))


def quills(m):
    a=Mesh('Reed')
    for pen in PENS:
        a.feather=pen.i
        prev=None
        # A short fillet leads into the clipped rounded spine.
        heights=[-DRILL_DEPTH+.083,-DRILL_DEPTH+.25,-9.4,-6.,-2.8,-.88,0.]
        heights.extend((pen.end-.28)*k/SHAFT_STEPS for k in range(1,SHAFT_STEPS+1))
        heights.extend((pen.end-.09,pen.end))
        for h in heights:
            t,r,w=pen.axis(h)
            q=w*(1.-.19*B.ramp(h,53,60))
            taper=1.
            if h==pen.end:
                q*=.67
                taper=.71
            elif h==pen.end-.09:
                q*=.91
                taper=.92
            row=[]
            for j in range(SHAFT_SIDES):
                b=TURN*j/SHAFT_SIDES
                # The two broad faces have faint longitudinal flutes.
                rad=w*(1-.064*cos(4*b)-.064*cos(8*b))
                rad*=taper
                p=polar(t,r+rad*cos(b),H+h)+polar(t+pi/2,q*.91*sin(b),0)
                if pen.i==FOOT and h==pen.end and j==0:p=polar(t,RIM,L)
                elif pen.soft:p-=polar(t,.63*B.ramp(h,53,60),0)
                tone=.61*pen.golden+.43*(cos(2*b)**8)+.43*(1.-B.ramp(h,.8,5.))
                # Semi-translucent horn has a dark seam where its pith thins.
                tone+=.251*B.ramp(cos(b+.27),.84,.99)*(1.-B.ramp(h,25.,49.))
                tone-=.16*(cos(2*b+.77)**12)*B.ramp(h,.7,2.)*(1.-B.ramp(h,30.,52.))
                tone+=.163*(1.-B.ramp(abs(h-11.),.54,1.96))+.16*(1.-B.ramp(abs(h-21.),.6,2.1))
                # Amber sizing has wicked into the sunken seam of the
                # quill. The scraped ridges either side stay pale.
                wet=1.-B.ramp(h,22.8,27.3)
                tone+=wet*(.075+.33*B.ramp(cos(b+.19),.683,.988))
                tone+=wet*(.061*sin(3.75*pen.i)+.097*cos(b*3.-.73))
                if pen.i==RUN:
                    tone+=.23*B.ramp(cos(b+.43),.30,.90)*(1.-B.ramp(h,4.7,6.2))
                row.append(a.vert(pen.support(p),(b*w+pen.i*10.,h,tone)))
            if prev:a.stitch(prev,row,m['shaft' if h<24.7 else 'spine'])
            else:a.face(row[::-1],m['shaft'])
            prev=row
        a.face(row,m['spine'])
    a.part('Quills and spines',True)


def filaments(a,pen,sign,prev,row,h,slope,width,tip,weight,m,rng,fray,gap):
    """One split-end per barb. Each root shares the web's free edge.
    Most of these are only visible together as roughness of the cut.
    A few long barbs remain in a crease where the flag has pulled away.
    """
    if width<.42 or (rng.random()>.71 and not (fray or tip or gap)):return
    pull=(rng.random()**5)*.454+.058
    bend=rng.uniform(-.068,.094)
    hook=rng.uniform(-.084,.092)
    if fray:
        pull+=rng.uniform(.13,.92)
        hook+=rng.uniform(-.235,.27)
        bend+=rng.uniform(-.16,.31)
    if gap:
        # Still-attached threads bridging part of the fork in the web.
        pull+=rng.uniform(.51,2.41)
        bend+=.18*sin(h*5.7)
        hook+=.16*sin(h*7.02)
    if fray:pull*=1.-.64*B.ramp(h,50.,54.)
    if tip:
        pull=1.81
        bend=1.16
        hook=.13
    narrow=rng.uniform(.39,.85)
    if gap:narrow*=.73
    if fray:narrow*=.68
    if not prev:return
    # Continue in the direction of the barbs, partly straightening out
    # the hooks of the cut. Both wall and fibre keep the same winding.
    edge=-1 if sign>0 else 0
    root=(row[edge],prev[edge]) if sign>0 else (prev[edge],row[edge])
    start,end=(V(a.v[j]) for j in root)
    t,r,_=pen.axis(h+width*(slope-.012*width))
    t+=sign*width/r
    normal=polar(t,1.,0.)
    side=polar(t+pi*.5,sign,0.)
    grad=slope-.024*width
    # Account for outward growth of the skirt and tilt of the vane.
    tangent=side+Z*grad+normal*(pen.cant*sign-.0136*width+.35*grad)
    tail=Z*hook+normal*bend
    # A shear at a nick can turn the cut edge nearly parallel to its
    # barb. End those rows cleanly instead of doubling the strip back.
    along=1 if sign<0 else -2
    middle=(start+end)*.5
    cross=end-start
    inner_point=(V(a.v[row[along]])+V(a.v[prev[along]]))*.5
    last_normal=cross.cross(middle-inner_point).normalized()
    pieces=[]
    for u in (.46,1.):
        reach=u*pull*tangent+u*u*tail
        taper=narrow*(1.-.739*u)
        outer=[]
        for w in (-1.,1.):
            p=start.lerp(end,.5+w*taper*.5)+reach
            outer.append(pen.support(p))
        center=(outer[0]+outer[1])*.5
        n=cross.cross(center-middle).normalized()
        if n.dot(last_normal)<-.64:return
        last_normal=n
        middle=center
        cross=outer[1]-outer[0]
        pieces.append(outer)
    vals=(width,h+pen.i*47+.4*sign,weight)
    inner=root
    for piece in pieces:
        outer=[a.vert(p,vals) for p in piece]
        a.stitch(inner,outer,m['tip'],False)
        inner=outer


def fragment_seat(j,opened):
    """Bond line under the loose fragment from LIFE. Its centre starts
    7 mm down from the lip, on the second 22.5 degree division. Only
    about 1 mm of its root is held. Coordinates relative to the nose.
    """
    lip=RIM*(1.+OPEN*opened)
    slope=(lip-11.)/SKIRT
    u=j*.023
    z=10.4*(u-.45)
    # Follow the curved stem at its underside. Strokes are built even
    # in isolation, so rely only on the shared dimensional interface.
    point=V((-.015,.86*sin(pi*u)-.69*u*u,z))
    tip=B.Q(B.Y,math.atan(slope)) @ (B.Q(B.X,.17) @ point)
    return B.Q(Z,STEP*SPLIT) @ (V((lip-7*slope+.19,0,L-7))+tip)


def snag(a,root,j,m,prior):
    # Adjacent folded strips left on the torn side of the split.
    # Each barb shares a root with the web. The ends meet LIFE's
    # fragment through the movement from 32.5 to 38.675 mm radius.
    start=V(a.v[root])
    end=fragment_seat(j,0.)
    rib=[root]
    for k in range(1,6):
        u=k*.2
        p=start.lerp(end,u)
        p+=sin(u*pi)*polar(STEP*SPLIT,.293-.027*j,-.146)
        p+=sin(u*pi)*polar(STEP*SPLIT+pi*.5,.187-.034*j,0.)
        value=a.values[root*3:root*3+3]
        value[0]+=u*2.964
        rib.append(a.vert(p,value))
        a.hooks.append((rib[-1],root,u,j))
    if prior:a.stitch(rib,prior,m['tip'],False)
    return rib


def vane(a,pen,sign,m,rng):
    # Each row follows a diverging barb from shaft to trimmed edge.
    # Changing pitch along the stem makes the fine lines fan subtly.
    hairs=Random(SEED+1201+pen.i*808+sign)
    start=rng.uniform(23.9,25.4)
    end=pen.end-rng.uniform(.008,.075)
    width=rng.uniform(7.69,8.51) if sign>0 else rng.uniform(6.84,7.53)
    crimp=rng.uniform(.83,1.38)
    fade=rng.uniform(.035,.11)
    prev=fold=None
    for j in range(BARBS):
        f=(j+.075)/(BARBS-.915)
        h=start+(end-start)*f
        slope=pen.slope-.18*f+.037*sign-(.423+.042*sin(pen.i))*(1-B.ramp(f,.0,.334))
        # Intersect a rounded full-width cut with the angled cut that
        # forms the chevron. The two halves do not quite match.
        shoulder=width*sqrt(1.-exp(-(h-start+.06)/4.25))
        # The die is blunted by the rachis, leaving a softer shoulder
        # where it goes through its centre.
        bevel=pen.trim-.093*sign
        bevel-=pen.rounding*B.ramp(h,end-4.2,end-.6)
        trim=(end-h)/(slope+bevel)
        full=max(.029,(shoulder+trim-hypot(shoulder-trim,2.58))*.5)
        rip=0.
        split=pen.i==SPLIT and sign<0
        if split:
            # The two edges lose a few barbs and curl apart along a fault.
            full*=SPLIT_ROWS.get(j,1.)
            rip=-1.14*exp(-abs(j-100)/4.6)+.632*exp(-abs(j-92)/3.)
        fray=pen.soft and (sign>0 if pen.i==7 else sign<0) and j>73 and j<119
        if fray:
            full*=rng.uniform(.86,1.)
            rip+=rng.uniform(-.086,.112)
            if j in (75,88,97):full*=.859
        if pen.i==NICKS and sign<0:
            for cut in NICK_ROWS:
                if j==cut:
                    full*=.52
                elif j==cut+1:
                    full*=.59
                    rip-=.26
                elif j==cut-1:
                    full*=.88
                    rip+=.24
        snare=pen.i==KINK and sign==-1 and j==103
        if snare:rip-=.91
        # The die cut is uneven where small groups of barbs have
        # separated. A long fold follows the original direction of growth.
        waviness=.018*sin(j*.43+pen.i)+.008*sin(j*.97+7*sign)+.008*sin(j*2.3)
        full*=1.+waviness+rng.uniform(-.013,.013)
        folded=exp(-abs(j-(51+(pen.i*17+sign*7)%50))/2.35)
        ripple=sin(j*.53+pen.i)*.028+cos(j*.33+sign)*.037
        rip+=folded*(.292 if sign>0 else -.267)
        # Small portion of one softened cut is rucked along a barb.
        # Its light and shade follow the edge as it turns.
        if pen.i==RUBBED[1] and sign>0 and j>69:
            full*=1.-.251*exp(-((j-72.8)/2.4)**2)
            rip+=.591*exp(-((j-74.5)/3.1)**2)
        row=[]
        tone=rng.uniform(-.05,.07)
        if full<.186:continue
        for u in BARB_STATIONS:
            # Bury the inner roots in the shaft on their own side.
            w=.026+(full-.026)*u
            z=h+w*(slope-.012*w)
            # Soft local bow, intermittent ripples, just a little cupping at the cut.
            offset=crimp*(.021*sin(j*.51)+.054*sin(j*.26)+.018*sin(j*2.16))*u
            offset+=rip*u*u+.056*u**7
            offset+=pen.fold*sin(.58*z+pen.i*1.57+sign)*u**3
            if pen.soft:offset+=.21*sin(j*.33+2.3)*B.ramp(h,46,55)*u*u
            dz=.025*B.ramp(f,.52,.88)*sin(pen.i+4.4*j)*u**8
            p=pen.point(z+dz*B.ramp(full,.35,1.),sign*w,offset*B.ramp(w,.2,1.37))
            weight=pen.golden+.213*(1.-B.ramp(w,.2,1.81))+tone+fade*u**7
            weight+=ripple+.305*folded*u+.057*sign+.156*(1.-B.ramp(z,27,46))
            # Darker fibres in the bite of the clamp and down by the
            # calamus. A little polishing near a fractured edge.
            weight+=.17*(1.-B.ramp(z,26,37))+.25*B.ramp(abs(p.y),30.,31.85)
            if split:weight+=.265*exp(-abs(j-95)*.17)*u
            if pen.soft:weight+=.208*B.ramp(z,51,60)
            # Only the last couple of millimetres pick up floor dust.
            # One worn edge runs along the strand, with loose clean
            # filaments still interrupting the deposit.
            if pen.i in (FOOT,FOOT-1,7,13) and z>53.:
                dirt=(.763 if pen.i==FOOT else .511)
                dirt*=.72+.28*cos(3.1*h+pen.i+.29*w)
                dirt*=B.ramp(z,54.9+.55*sign,59.6)
                weight+=dirt*(.23+.77*u**3)
            row.append(a.vert(pen.support(p),(w,h+pen.i*47+.4*sign,weight)))
        if sign<0:row.reverse()
        if prev:a.stitch(prev,row,m['web'],False)
        if split and 66<=j<=70:fold=snag(a,row[-3],j-66,m,fold)
        filaments(a,pen,sign,prev,row,h,slope,full,snare,weight,m,hairs,fray,split and j in SPLIT_ROWS)
        prev=row


def feathers(m):
    a=Mesh('Pen')
    rng=Random(SEED+23)
    for pen in PENS:
        a.feather=pen.i
        for sign in (-1,1):vane(a,pen,sign,m,rng)
    a.part('Flight feathers',True)


def build():
    """Mount the one shuttle. No changes to cameras, lights, controls or time."""
    m=materials()
    base_cap(m)
    collar(m)
    sockets(m)
    resin(m)
    lacing(m)
    quills(m)
    feathers(m)
