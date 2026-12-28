"""Upstream at first light. The 11 m trader and four boatmen.
Local X across to starboard (camera side), Y toward stem, Z from water.
The root follows base.boat_point and heels around its local Y axis.
Geometry is batched by work and movement.

Geometry and motion
  hullpt and sheer define the boat. Deck surfaces are at .644, .520, .805.
  field lays out the canvas, laps and repairs in warp/weft coordinates.
  lateen turns cloth and spars together about HITCH. The two endpoints
  of each moving_line are fixed in hull and yard coordinates respectively.
  gesture(0) drives both tiller and the helmsman's elbow poses. Grip
  locations are distances from HANDLE. Change them in REIS_GRIPS.
  crew_marks starts from the four contracted standing and sitting marks.
  All curves and shape interpolation are baked by build().
"""
from os import environ as _film_env
import bpy, base, math, os, random
from mathutils import Vector as V, Matrix as M
from math import sin, cos, pi, sqrt, exp, radians
import numpy as np

SEED = 186517
L, B = base.BOAT_LENGTH, base.BOAT_BEAM
FREE, DRAFT = base.FREEBOARD, base.DRAFT
MAST, YARD, PEAK = base.MAST_H, base.YARD_LENGTH, base.PEAK_H
MAST_Y = 1.22
N_PLANKS, N_CLOTHS, N_LASHINGS = 9, 9, 28
PEG_T=(.028,.061,.096,.165,.226,.287,.345,.403,.489,.537,.595,.651,.713,.779,.844,.908,.953,.984)
BOARD_EDGES=(0,.117,.222,.341,.439,.546,.643,.763,.877,1)
BREAKS=((.36,.69),(.288,.62),(.334,.748),(.257,.591),(.421,.819))
SCRAPES=((.966,7,.031),(.058,8,.021),(.891,6,.015))
THWARTS = (-3.07,-1.95,-1.219,-.285,1.25,3.33)
# patch centre (along the foot, height fraction), width and drop in m, skew
MENDS = ((.117,.53,.41,.16,-.01),(.274,.54,1.19,.388,-.043),(.536,.17,.341,.493,.055),
         (.576,.803,.58,.966,-.034),(.85,.677,.62,1.39,-.009),(.913,.131,.44,.595,-.022))
WORN = ((-3.63,.27),(.08,.41),(4.33,.38))
CAULK = ((-3.82,6,.38),(-1.54,5,.31),(1.71,6,.58),(4.19,7,.47))
MEND_WEIGHT=(.39,.63,.81,.725,.57,.434)
SPLICES=((1,.36),(3,.78),(6,1.67),(7,3.217),(8,.554)) # short cross seams in individual strips
RAIL_CLOTH_Y=-1.605
RAIL_CLOTH_W=.696
# (centre x, centre y, bottom, filled length, width, height, yaw)
SACKS=((.614,.175,.891,.94,.548,.34,-4),(.612,.727,.891,1.003,.591,.385,178),
       (.622,.42,1.206,.892,.61,.49,35),(-.284,-2.733,.891,1.19,.53,.268,173),
       (-.268,-2.236,.891,.91,.44,.308,-12),(-.295,-2.39,1.110,.796,.407,.262,155))
LASHINGS=((.336,-.217,1.12),(.902,-.203,1.117),(-.296,-3.09,-1.88))
# centre x,y, sole z, radius, height, handle rotation
JARS=((.746,-2.65,.52,.211,.665,38),(1.014,-2.277,.52,.159,.57,-21),
      (-.421,3.649,.805,.162,.557,62),(.038,4.039,.805,.203,.664,-41))
COILS=((-.42,-4.81,.648,.212,17),(.521,3.661,.804,.144,-7),(-.87,1.25,.846,.154,-5))
BOW,STERN = L/2,-L/2
HANDLE, BLADE = V(base.OAR_HANDLE), V(base.OAR_BLADE)
SHAFT = (BLADE-HANDLE).normalized()
PIN = HANDLE + SHAFT*1.31
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
TAU=pi*2
REIS_GRIPS=(.420,.101) # right, left • distances along oar
PIN_ARC=radians(1.10)
CLOTHES=("Ivory","Coffee","Ochre","Indigo")
FLESH=("Skin","Umber","Red earth","Skin")
N_CREW=len(base.CREW_STATIONS)
N_MENDS,N_SACKS,N_THWARTS=len(MENDS),len(SACKS),len(THWARTS)
N_JARS,N_LASHES,N_COILS=len(JARS),len(LASHINGS),len(COILS)
MAST_STEPS=(1.896,2.292,2.739,3.131,3.52,4.001)
N_SCARF_BINDINGS=6
D={}

# Mesh construction and animation

def clamp(t): return min(1.,max(0.,t))

def ease(t): return base.ease(t)

def unit(v): return V(v).normalized()

def interp(a,b,t): return (1-t)*a+t*b

def wheel(n): return [TAU*i/n for i in range(n)]

def xy(a): return X*cos(a)+Y*sin(a)

def perpendicular(z,up=Z):
    x = up.cross(z)
    if x.length < .001: x=X.cross(z)
    return x.normalized()

def obj(tag,data=None,parent=None,location=(0,0,0)):
    ob=bpy.data.objects.new('SAIL_'+tag,data)
    col.objects.link(ob)
    if parent is not None: ob.parent=parent
    ob.location=location
    if not data: ob.empty_display_size=.12
    return ob

class Mesh:
    """All paths and cross sections expressed in one material space."""
    def __init__(self):
        self.p=[]; self.faces=[]; self.mats=[]; self.ids=[]; self.smooth=[]; self.uv=[]
    def pt(self,p,u=0,v=0):
        k=len(self.p); self.p.append(tuple(p)); self.uv.append((u,v))
        return k
    def face(self,idx,mat,sm=True):
        if mat not in self.mats: self.mats.append(mat)
        self.faces.append(tuple(idx)); self.ids.append(self.mats.index(mat)); self.smooth.append(sm)
    def link(self,a,b,m,sm=True,loop=True):
        for i in range(0 if loop else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m,sm)
    def rings(self,sections,m,sm=True,cap=True):
        ring=None
        for i,row in enumerate(sections):
            new=[self.pt(p) for p in row]
            if ring: self.link(ring,new,m,sm)
            elif cap: self.face(new[::-1],m,False)
            ring=new
        if cap: self.face(ring,m,False)
    def line(self,pts,r,m,n=8,closed=False,sm=True):
        pts=[V(p) for p in pts]
        rs=[r]*len(pts) if type(r) in (int,float) else r
        rows=[]
        for i,p in enumerate(pts):
            a=pts[i-1] if (i or closed) else p
            b=pts[(i+1)%len(pts)] if i+1<len(pts) or closed else p
            z=(b-a).normalized()
            if i==0: x=perpendicular(z)
            else: x=(x-z*x.dot(z)).normalized()
            y=z.cross(x)
            rows.append([p+(cos(t)*x+sin(t)*y)*rs[i] for t in wheel(n)])
        if closed: rows.append(rows[0])
        self.rings(rows,m,sm,not closed)
    def rod(self,a,b,r,m,n=10): self.line([a,b],r,m,n)
    def ball(self,c,s,m,nu=12,nv=8,mat=None):
        c=V(c)
        ring=[]
        for i in range(nv+1):
            t=pi*((i+.02)/(nv+.04)-.5)
            row=[]
            for a in wheel(nu):
                q=V((s[0]*cos(t)*cos(a),s[1]*cos(t)*sin(a),s[2]*sin(t)))
                row.append(c+(mat@q if mat else q))
            ring.append(row)
        self.rings(ring,m)
    def box(self,c,s,m,rot=None):
        c=V(c)
        corners=[]
        for z in (-.5,.5):
            row=[]
            for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
                v=V((x*s[0]*.5,y*s[1]*.5,z*s[2]))
                row.append(c+(rot@v if rot else v))
            corners.append(row)
        self.rings(corners,m,False)
    def grain(self,direction,offset=0,bias=0,up=Z):
        # Project the wood map's long axis along the sawn face. The two
        # oblique components keep narrow end edges from streaking.
        a=unit(direction)
        b=perpendicular(a,up)
        c=a.cross(b)
        for i in range(offset,len(self.p)):
            p=V(self.p[i])
            self.uv[i]=((p.dot(c)+p.dot(b)*.67)/.52+bias,p.dot(a)/.837+1.42*bias)
    def emit(self,tag,parent=None,loc=(0,0,0),bevel=0,uv=False):
        data=bpy.data.meshes.new('SAIL_'+tag)
        data.from_pydata(self.p,[],self.faces)
        for m in self.mats: data.materials.append(D[m])
        data.polygons.foreach_set("material_index",np.array(self.ids,dtype='i'))
        data.polygons.foreach_set("use_smooth",np.array(self.smooth,dtype=bool))
        if uv:
            layer=data.uv_layers.new(name='SAIL_Selvedge')
            ix=np.empty(len(data.loops),dtype='i')
            data.loops.foreach_get('vertex_index',ix)
            layer.data.foreach_set('uv',np.asarray(self.uv,dtype='f')[ix].ravel())
        data.update()
        ob=obj(tag,data,parent or root,loc)
        if bevel:
            mod=ob.modifiers.new("SAIL_Eased arris",'BEVEL')
            mod.width=bevel; mod.segments=2; mod.harden_normals=True
            mod.limit_method='ANGLE'; mod.angle_limit=.45
        return ob

def shape(ob,label,deltas,keys):
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis',from_mix=False)
        ob.data.shape_keys.name=ob.name+'_Cut'
    k=ob.shape_key_add(name=label,from_mix=False)
    k.slider_min=-2; k.slider_max=2
    arr=np.empty(len(k.data)*3,'f')
    k.data.foreach_get('co',arr)
    k.data.foreach_set('co',arr+np.array(deltas,'f').ravel())
    for f,v in keys:
        k.value=v
        k.keyframe_insert(data_path='value',frame=f)

def material(name,color,rough=.68,thin=0):
    m=bpy.data.materials.new("SAIL_"+name)
    D[name]=m; m.use_nodes=True
    m.diffuse_color=(*color,1)
    tree=m.node_tree; nodes=tree.nodes; wire=tree.links.new
    p=nodes['Principled BSDF']; out=nodes['Material Output']
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    if thin:
        t=nodes.new("ShaderNodeBsdfTranslucent"); t.location=(0,430)
        t.inputs['Color'].default_value=(*color,1)
        mix=nodes.new('ShaderNodeMixShader'); mix.location=(340,250)
        out.location=(580,250); mix.inputs[0].default_value=thin
        wire(p.outputs[0],mix.inputs[1]); wire(t.outputs[0],mix.inputs[2]); wire(mix.outputs[0],out.inputs['Surface'])
    return m

def palette():
    for n,c in [('Pitch',(.023,.014,.009)),('Walnut',(.142,.068,.029)),('Deck',(.244,.147,.077)),
                ('Tar',(.065,.031,.016)),('Bark',(.098,.044,.019)),('Honey',(.355,.191,.08)),
                ('Hemp',(.261,.15,.071)),('Flax',(.49,.36,.192)),
                ('Rope',(.119,.063,.027)),('Clay',(.393,.131,.044)),('Sack',(.541,.397,.222)),
                ('Ivory',(.835,.792,.702)),('Bone',(.535,.452,.313)),('Coffee',(.191,.067,.032)),
                ('Ochre',(.302,.145,.049)),('Indigo',(.024,.055,.095)),('Skin',(.242,.087,.037)),
                ('Brow',(.02,.012,.008))]: material(n,c)
    material('Ferrule',(.372,.196,.059),.373).node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.713
    material('Polish',(.524,.301,.124),.218)
    material('Palm',(.308,.121,.054),.348)
    material('Reis girdle',(.191,.115,.059),.874)
    material('Twill',(.51,.351,.181),.867)
    material('Nail',(.456,.223,.135),.42)
    material("Umber",(.146,.053,.027),.51)
    material("Red earth",(.306,.126,.059),.54)
    material("Felt",(.087,.036,.026),.87)
    material("Kohl",(.009,.005,.003),.53)
    material("Lids",(.146,.102,.072),.56)
    material("Midnight",(.012,.024,.039),.84)
    material("Fawn",(.426,.245,.098),.75)
    material("Dust",(.471,.413,.347),.85)
    material("Khaki",(.292,.236,.143),.72)
    material("Apricot",(.42,.113,.031),.58)
    material("Leather",(.102,.046,.019),.47)
    material("Madder",(.279,.046,.021),.82,.082)
    material("Unbleached",(.598,.421,.249),.85,.121)
    material("Russet",(.129,.026,.018),.91,.109)
    material("Limewash",(.573,.439,.249),.731)
    material("Straw",(.398,.289,.159),.81)
    material("Stripes",(.242,.065,.022),.78)
    material("Basket",(.187,.085,.038),.83)
    material("Pot",(.243,.076,.025),.633)
    material("Slip",(.534,.258,.099),.645)
    material("Rim",(.423,.176,.065),.624)
    material("Hem light",(.79,.695,.546),.78,.28)
    # A very thin film of sweat catches the sky along forearm and brow.
    for k in ('Skin','Palm','Umber','Red earth'):
        bsdf=D[k].node_tree.nodes['Principled BSDF']
        bsdf.inputs['Coat Weight'].default_value=.145
        bsdf.inputs['Coat Roughness'].default_value=.292
    cotton()
    woodfinish()
    patina()
    muslin()

# Small shader wiring helpers. The cloth uses its loft coordinates, so the
# stains, repairs, folds and stitches follow all deformations.
class Nodes:
    def __init__(self,m):
        self.t=m.node_tree
        self.p=self.t.nodes['Principled BSDF']
        self.location={}
    def add(self,kind,x=-5,label=None):
        n=self.t.nodes.new("ShaderNode"+kind)
        if label:n.label=label
        n.location=(216*x,self.location.get(x,410))
        self.location[x]=n.location.y-260
        return n
    def put(self,sock,v):
        if isinstance(v,(int,float,list,tuple,np.float32,np.float64)): sock.default_value=v
        else:self.t.links.new(v,sock)
    def math(self,op,*args,x=-3,clip=False):
        n=self.add('Math',x); n.operation=op; n.use_clamp=clip
        for i,a in enumerate(args): self.put(n.inputs[i],a)
        return n.outputs[0]
    def linear(self,a,m,b,x=-3,clip=False): return self.math('MULTIPLY_ADD',a,m,b,x=x,clip=clip)
    def mask(self,a,lo,hi,x=-3):
        return self.linear(a,1/(hi-lo),lo/(lo-hi),x,True)
    def vec(self,a,op,b,x=-6):
        n=self.add('VectorMath',x); n.operation=op
        self.put(n.inputs[0],a); self.put(n.inputs[1],b)
        return n.outputs[0]
    def attr(self,name,x=-10):
        n=self.add('Attribute',x);n.attribute_name='SAIL_'+name
        return n.outputs['Fac']
    def mix(self,a,b,f,x=-2,op='MIX'):
        n=self.add('MixRGB',x);n.blend_type=op
        for i,v in enumerate((f,a,b)): self.put(n.inputs[i],v)
        return n.outputs[0]
    def noise(self,vec,scale,detail=2.6,distort=.0,x=-5):
        n=self.add('TexNoise',x)
        for k,v in [('Vector',vec),('Scale',scale),('Detail',detail),('Distortion',distort)]:
            self.put(n.inputs[k],v)
        return n.outputs[0]
    def bump(self,h,dist,strength=.4,x=-1):
        n=self.add('Bump',x)
        for k,v in [('Height',h),('Distance',dist),('Strength',strength)]: self.put(n.inputs[k],v)
        self.put(self.p.inputs['Normal'],n.outputs[0])
        return n.outputs[0]

def point_data(ob,key,arr):
    a=ob.data.attributes.new('SAIL_'+key,'FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(arr,'f').ravel())

def woodfinish():
    # Library grain runs up the photograph, i.e. in V along each board.
    # Only scan data are borrowed. Tar, wetting, runs and rubs are local.
    def paint_grain():
        return None
    def load_grain(name):
        import assets
        maps=[]
        for key,space in (('color','sRGB'),('rough','Non-Color'),('disp','Non-Color')):
            path=assets.path(name,key)
            known=set(bpy.data.images)
            im=assets.image(path,space)
            if im not in known: im.name='SAIL_Sawn timber '+key
            maps.append(im)
        return maps
    grain=None
    if os.path.isfile((_film_env["FILM_ROOT"] + "/assets/supply/SAIL.json")):
        import supplied
        grain=supplied.take('SAIL',load_grain,paint_grain)
    for role,c1,c2 in (
        ('Ash blade',(.174,.081,.022,1),(.667,.478,.221,1)),
        ('Strakes',(.032,.016,.011,1),(.303,.176,.081,1)),
        ('Rubbing band',(.398,.26,.143,1),(.81,.698,.497,1)),
        ('Gunwale',(.028,.015,.01,1),(.25,.133,.061,1)),
        ('Worn teak',(.188,.093,.038,1),(.578,.363,.195,1))):
        m=material(role,c2[:3])
        s=Nodes(m)
        tc=s.add('TexCoord',-17)
        local=tc.outputs['Object']
        uv=tc.outputs['UV']
        # weak distortion in coordinates, with an offset for every plank
        cut=s.noise(uv,.96,2,.023,-16)
        uv=s.vec(uv,'ADD',s.vec(cut,'MULTIPLY',(.057,.082,0),-15),-14)
        islands=s.add('NewGeometry',-13).outputs['Random Per Island']
        slow=s.noise(local,1.61,4,.13,-15)
        cracks=s.noise(s.vec(uv,'MULTIPLY',(7,1.21,1),-13),8,3,.31,-12)
        d=s.math
        if grain:
            # Pair the same scan with a reversed section at a second
            # stretch. Long irregular runs of each grain break up the
            # otherwise repeated adze marks. All three channels agree.
            other=s.vec(uv,'MULTIPLY',(-.927,-.681,0),-14)
            other=s.vec(other,'ADD',(.27,.81,0),-13)
            runs=s.noise(s.vec(local,'MULTIPLY',(1.84,1.,1.47),-15),1.797,2.71,.238,-14)
            period=s.mask(runs,.354,.62,-13)
            maps=[]
            for image in grain:
                node=s.add('TexImage',-13)
                node.image=image
                s.put(node.inputs[0],uv)
                twin=s.add('TexImage',-12)
                twin.image=image
                s.put(twin.inputs[0],other)
                maps.append(s.mix(node.outputs[0],twin.outputs[0],period,-11))
            g=s.linear(maps[0],2.64,-.014,-11)
            relief=d('ADD',maps[2],s.linear(cracks,.31,.015,-11),x=-10)
            rough=s.linear(maps[1],.61,.156,-11)
        else:
            g=s.linear(cracks,1.93,-.54,-11)
            relief=cracks
            rough=s.linear(cut,.53,.33,-11)
        g=d('ADD',g,s.linear(slow,.44,-.22,-11),x=-10)
        g=d('ADD',g,s.linear(islands,.256,-.13,-10),x=-9)
        g=d('ADD',g,s.linear(cracks,.316,-.165,-9),x=-8,clip=True)
        surface=s.mix(c1,c2,g,-7)
        spatter=s.noise(local,22,3,.56,-10)
        if role=='Rubbing band':
            rub=s.attr('Chafe')
            wear=d('ADD',s.linear(spatter,1.17,-.71,-9),rub,x=-8)
            wear=d('ADD',wear,s.linear(cracks,1.19,-.68,-8),x=-6)
            worn=s.mask(wear,.23,.495,-5)
            surface=s.mix(surface,(.079,.032,.014,1),worn,-4)
            rough=d('ADD',rough,s.linear(worn,-.21,0,-4),x=-3)
            relief=d('ADD',relief,s.linear(worn,-.5,0,-4),x=-3)
        if role in ('Strakes','Ash blade'):
            var=s.add('SeparateXYZ',-14); s.put(var.inputs[0],local)
            # Abraded bitumen wears through to pale wood on just a few
            # boards. Flat concentrated grain and deep older seams show
            # across the faster pass. Scuffs run along the boat, and are
            # strongest in the shoulder and the bow.
            side=s.vec(local,'MULTIPLY',(.58,.87,7.93),-13)
            scuff=s.noise(side,3.23,4.26,.384,-12)
            rash=d('ADD',scuff,s.linear(slow,.44,-.21,-11),x=-10)
            rash=d('ADD',rash,s.linear(spatter,.348,-.174,-10),x=-9)
            rash=d('ADD',rash,s.linear(islands,.315,-.144,-9),x=-8)
            exposed=s.mask(rash,.625,.764,-7)
            rubbed=s.mix((.236,.14,.067,1),(.687,.473,.243,1),g,-7)
            surface=s.mix(surface,rubbed,exposed,-6)
            relief=d('ADD',relief,s.linear(exposed,-.244,0,-6),x=-5)
            # Uneven damp wood beneath a thin, olive water stain.
            damp=d('ADD',var.outputs['Z'],s.linear(spatter,.129,-.0645,-12),x=-11)
            damp=d('ADD',damp,s.linear(slow,.195,-.0975,-10),x=-9)
            wet=s.mask(damp,.263,.076,-8)
            weed=s.mask(damp,.143,.059,-8)
            fugue=s.mask(d('ADD',slow,s.linear(spatter,1.5,-.75,-8),x=-7),.216,.744,-6)
            surface=s.mix(surface,(.018,.013,.009,1),s.linear(wet,.77,.0,-6),-5)
            moss=s.mix((.018,.017,.009,1),(.197,.183,.064,1),fugue,-5)
            wear=s.attr('In use',-7)
            patina=d('MULTIPLY',s.linear(wear,-.51,.685,-6),weed,x=-5)
            surface=s.mix(surface,moss,patina,-4)
            rough=d('ADD',rough,s.linear(wet,-.413,0,-5),x=-4)
            # tar drains down from the rail, rather than soiling the
            # whole board. The soaked belt catches an irregular highlight.
            runs=s.noise(s.vec(local,'MULTIPLY',(1,2.6,.36),-9),8.8,3,.17,-8)
            stain=d('MULTIPLY',s.mask(runs,.6,.79,-7),s.mask(var.outputs['Z'],.29,.75,-7),x=-6)
            surface=s.mix(surface,(.016,.009,.005,1),stain,-3)
            rough=d('ADD',rough,s.linear(stain,-.245,0,-4),x=-3)
            # Damp wood under the splash marks carries a broken film.
            s.put(s.p.inputs['Coat Weight'],s.linear(wet,.46,.0,-2))
            s.put(s.p.inputs['Coat Roughness'],s.linear(spatter,.3,.077,-2))
            s.put(s.p.inputs['Coat IOR'],1.34)
        rough=d('ADD',rough,s.linear(cracks,.35,-.165,-3),x=-2)
        s.put(s.p.inputs['Base Color'],surface)
        s.put(s.p.inputs['Roughness'],s.mask(rough,-.11,1.01,-1))
        normal=s.bump(relief,.009 if role=='Strakes' else .006,.47)
        if role in ('Strakes','Ash blade'):
            s.put(s.p.inputs['Coat Normal'],normal)

def patina():
    # Held, freshly tarred and untreated timber give different reflections.
    # These smaller props take fibres and dust from local coordinates.
    for k,m in D.items():
        if k in ('Ash blade','Strip cotton','Strakes','Rubbing band','Gunwale','Worn teak'):continue
        s=Nodes(m)
        tc=s.add('TexCoord',-10)
        xyz=tc.outputs['Object']
        islands=s.add('NewGeometry',-8).outputs['Random Per Island']
        c=tuple(s.p.inputs['Base Color'].default_value)
        if k in ('Bark','Deck','Honey','Tar','Walnut','Pitch','Polish'):
            wood=(5,5,.57) if k=='Walnut' else (5,.55,5)
            vec=s.vec(xyz,'MULTIPLY',wood,-8)
            g=s.noise(vec,6.1,3,.56,-7)
            blot=s.noise(xyz,1.78,3,.57,-8)
            pal=.81; depth=.0045
        elif k in ('Brow','Kohl','Umber','Skin','Red earth','Felt','Palm','Nail'):
            g=s.noise(xyz,71,3.3,.073,-7)
            blot=s.noise(xyz,18,3.6,.076,-7)
            pal=.38;depth=.0009
        elif k in ('Bone','Ivory','Indigo','Midnight','Coffee','Fawn','Khaki','Ochre','Dust'):
            fixed=tc.outputs['Generated']
            g=s.noise(fixed,68,3.2,.17,-7)
            blot=s.noise(fixed,5.9,4.1,.52,-7)
            pal=.185;depth=.0018
            s.put(s.p.inputs['Sheen Weight'],.186 if k!='Indigo' else .129)
            s.put(s.p.inputs['Sheen Roughness'],.714)
            if k=='Ivory': depth=.0011
        else:
            g=s.noise(xyz,59,3,.26,-7)
            blot=s.noise(xyz,6.27,4.9,.37,-7)
            pal=.375;depth=.0021
            if k!='Clay':
                s.put(s.p.inputs['Sheen Weight'],.11)
                s.put(s.p.inputs['Sheen Roughness'],.66)
        br=s.math('ADD',s.linear(g,1.14,-.53,-6),s.linear(blot,1.02,-.04,-6),x=-5)
        br=s.math('ADD',br,s.linear(islands,.29,-.16,-5),x=-4,clip=True)
        col=s.mix(tuple(v*(1-pal) for v in c[:3])+(1,),tuple(v*(1+pal*.93) for v in c[:3])+(1,),br)
        s.put(s.p.inputs['Base Color'],col)
        s.put(s.p.inputs['Roughness'],s.linear(g,.39,s.p.inputs['Roughness'].default_value-.191))
        s.bump(g,depth,.38)


# Canvas shader

def muslin():
    # Light scatters through the front and back fabric layers at the
    # loose sleeves, lower folds and in the head wrap. Tightly gathered
    # cloth takes less light than a sun-bleached single layer.
    s=Nodes(D['Ivory'])
    t=s.add('BsdfTranslucent',1)
    mix=s.add('MixShader',2)
    s.put(t.inputs['Color'],(.948,.873,.739,1))
    s.put(t.inputs['Normal'],s.p.inputs['Normal'].links[0].from_socket)
    s.put(mix.inputs[1],s.p.outputs[0])
    s.put(mix.inputs[2],t.outputs[0])
    s.put(mix.inputs[0],s.linear(s.attr('Loft',-2),.358,.098))
    s.put(s.t.nodes['Material Output'].inputs['Surface'],mix.outputs[0])
    s.t.nodes['Material Output'].location=(850,290)
    s.put(s.p.inputs['Sheen Weight'],.87)
    s.put(s.p.inputs['Sheen Roughness'],.29)
    s.put(s.p.inputs['Sheen Tint'],(.94,.855,.805,1))

def cotton():
    # Single sheet. Lap and patch doubles vary transmission instead of
    # stacking coincident cloth. Distances in metres, positive inside patch.
    m=material('Strip cotton',(.8,.69,.48),.81,.50)
    s=Nodes(m); p=s.p
    uv=s.add('TexCoord',-14).outputs['UV']
    grunge=s.noise(uv,2.1,5.2,.26,-13)
    stain=s.noise(uv,.65,3.8,.56,-13)
    nap=s.noise(s.vec(uv,'MULTIPLY',(2,.53,1),-13),28.4,2,.5,-12)
    slub=s.noise(s.vec(uv,'MULTIPLY',(1,4.8,1),-13),7.8,3,.29,-12)
    size=s.math
    # Cross-stitching with slight distortion on the pair of parallel rows.
    sel=s.add('SeparateXYZ',-12); s.put(sel.inputs[0],uv)
    tt=size('ADD',s.linear(sel.outputs['Y'],355,0,-11),s.linear(grunge,13,0,-11),x=-10)
    needle=s.mask(size('SINE',tt,x=-9),-.45,.04,-8)
    seam=s.attr('Lap',-12)
    patch=s.attr('Double',-12)
    dirt=s.attr('Dust',-12)
    dye=s.attr('Dye',-12)
    turn=s.attr('Tab',-12)
    fading=s.attr('Weight',-12)
    cross=s.attr('Cross',-12)
    draw=s.attr('Crease',-12)
    slit=s.mask(s.attr('Slit',-12),.041,.001,-11)
    # The lighter short seams, corner doublers and hem.
    tab=s.mask(turn,-.013,.004,-10)
    cross=s.mask(cross,.022,.007,-10)
    turn_in=s.mask(size('ABSOLUTE',s.linear(turn,1,-.012,-10),x=-9),.027,.011,-8)
    doubling=size('ADD',s.linear(tab,.51,0,-9),s.linear(cross,.59,0,-9),x=-8)
    hems=size('ADD',doubling,s.linear(turn_in,.16,0,-7),x=-6)

    thread=size('MAXIMUM',s.mask(size('ABSOLUTE',s.linear(seam,1,-.0115,-10),x=-9),.0045,.001,-8),
                s.mask(size('ABSOLUTE',s.linear(patch,1,-.01,-10),x=-9),.006,.001,-8),x=-7)
    sewn=size('MULTIPLY',thread,needle,x=-6)
    lap=s.mask(size('ADD',seam,s.linear(nap,.011,-.0055,-11),x=-9),.019,.012,-8)
    mend=s.mask(size('ADD',patch,s.linear(nap,.012,-.006,-11),x=-9),-.003,.003,-8)
    roll=s.mask(size('ABSOLUTE',s.linear(patch,1,-.012,-10),x=-8),.022,.016,-7)
    layer=size('ADD',s.linear(lap,.77,0,-7),size('MULTIPLY',mend,fading,x=-7),x=-6)
    layer=size('ADD',layer,hems,x=-5)
    layer=size('ADD',layer,s.linear(roll,.251,0,-6),x=-5)
    layer=size('ADD',layer,s.linear(slit,-.334,0,-6),x=-5)
    depth=size('ADD',layer,s.linear(sewn,.35,0,-5),x=-4,clip=True)
    wash=size('ADD',s.linear(stain,.31,-.14,-9),s.linear(grunge,.39,-.195,-9),x=-8)
    wash=size('ADD',wash,s.linear(slub,.19,-.095,-8),x=-7)
    wash=size('ADD',wash,s.linear(nap,.21,-.105,-7),x=-6)
    shade=size('ADD',wash,dye,x=-5)
    shade=size('ADD',shade,s.linear(dirt,-.72,0,-5),x=-4)
    shade=size('ADD',shade,s.linear(depth,-.53,0,-4),x=-3,clip=True)
    color=s.mix((.381,.261,.128,1),(.851,.774,.636,1),shade,-2)
    s.put(p.inputs['Base Color'],color)
    s.put(p.inputs['Sheen Weight'],.125)
    s.put(p.inputs['Roughness'],s.linear(grunge,.26,.635,-1))
    thru=next(n for n in s.t.nodes if n.type=='BSDF_TRANSLUCENT')
    mixing=next(n for n in s.t.nodes if n.type=='MIX_SHADER')
    s.put(thru.inputs['Color'],color)
    s.put(mixing.inputs[0],s.linear(depth,-.384,.593,-1))
    # Very low relief in the cotton. Broad creasing comes from the cut.
    slant=s.vec(uv,'MULTIPLY',(.46,4.8,1),-8)
    wrinkle=s.noise(s.vec(slant,'ADD',s.vec(grunge,'MULTIPLY',(.05,.39,0),-7),-6),4.05,2.86,.48,-5)
    fine=size('MULTIPLY',draw,s.linear(wrinkle,1.46,-.72,-4),x=-3)
    relief=size('ADD',s.linear(slub,.33,0,-5),s.linear(nap,.21,0,-5),x=-4)
    relief=size('ADD',relief,s.linear(layer,.46,0,-4),x=-3)
    relief=size('ADD',relief,s.linear(sewn,.19,0,-3),x=-2)
    relief=size('ADD',relief,fine,x=-2)
    # Fine broken creases run away from the needle lines into the weft.
    # Low slopes leave the body of each cloth translucent and quiet.
    warp=s.vec(uv,'MULTIPLY',(1.1,5.65,1),-12)
    warp=s.vec(warp,'ADD',s.vec(grunge,'MULTIPLY',(.09,.51,.06),-11),-10)
    gather=s.noise(warp,3.7,2.4,.38,-9)
    glint=s.mask(gather,.475,.684,-8)
    edge=size('MULTIPLY',s.linear(glint,1.53,-.372,-7),s.linear(draw,.584,.027,-7),x=-6)
    falloff=s.linear(s.mask(stain,.366,.624,-7),.71,.24,-6)
    edge=size('MULTIPLY',edge,falloff,x=-5)
    relief=size('ADD',relief,edge,x=-1)
    s.put(thru.inputs['Normal'],s.bump(relief,.014,.566))


# Planking, rail, deck and seats

# The length coordinate t follows a plank from transom (0) to raked stem (1).
def beam(t):
    p=2*t-1
    return B/2*(1-.299*min(0,p)**2-.42*max(0,p)**2-.57*max(0,p)**3)

def sheer(t):
    p=2*t-1
    return FREE+.145*min(p,0)**2+.52*max(0,p)**2.65

def hullpt(t,h,side=1,offset=0):
    y=STERN+L*t + (.18*(1-t)-.89*t)*(1-h)
    z=interp(-DRAFT,sheer(t),h)
    w=beam(t)*(.41+.59*(1-(1-h)**3.15)) + offset
    return V((w*side,y,z))

def height(t,j):
    if j in (0,N_PLANKS):return j/N_PLANKS
    return BOARD_EDGES[j]+.0074*sin(j*4.3+t*7.54)+.003*sin(t*22+j)+.0007*sin(87*t+j*j)

def offsets(t,j):
    return .005*sin(t*5.1+j*2.73)+.0019*sin(t*21+j**2)+.0010*cos(t*68+j)

def at_height(y,z):
    # inverse rake. project the sole, thwarts and ribs against the inner
    # ceiling rather than the outside line at gunwale height
    t=clamp((y-STERN)/L)
    for k in range(4):
        h=(DRAFT+z)/(DRAFT+sheer(t))
        t=clamp(t+(y-hullpt(t,h).y)/L)
    return hullpt(t,h).x

def plank(m,t0,t1,j,s,number):
    samples=round((t1-t0)*72)
    prev=None
    bias=3.68*j+.313*number
    for k in range(samples+3):
        t=interp(t0,t1,clamp((k-1)/samples))
        t+=.0007 if k==1 else (-.0007 if k==samples+1 else 0)
        dz=.00064 if j else 0
        h,top=height(t,j)+dz,height(t,j+1)-.00064
        offset=offsets(t,j)-(.007 if k in (0,samples+2) else 0)
        ring=[]
        for q,d in ((h,-.056),(h,-.014),(h+.005,-.0025),(h+.011,0),
                    (top-.01,0),(top-.004,-.001),(top,-.012),(top,-.056)):
            u=q*(DRAFT+FREE)/.51+bias+d*.51+.041*sin(36*t+2*j)+.018*sin(86*t+6.3*j)
            v=(t*L)/(.68+.081*sin(j*3.7))+.25*sin(13*t+2*j)+bias*7
            ring.append(m.pt(hullpt(t,q,s,d+offset),u,v))
        if s>0:ring=ring[::-1]
        if prev is not None:m.link(prev,ring,'Strakes',False)
        else:m.face(ring[::-1],'Strakes',False)
        prev=ring
    m.face(ring,'Strakes',False)

def rail(m,s,rub):
    prev=None
    width,depth,bias,ofst,mat=(.069,.084,.905,.019,'Rubbing band') if rub else (.139,.064,1.,-.022,'Gunwale')
    for i in range(158):
        t=i/157*(.9905 if rub else .995)
        pg=hullpt(t,1,s,ofst)
        pg.z-=(1-bias)*1.63
        pg.z+=.0034*sin(19*t)+.0031*cos(47*t+.198*s)+.0019*sin(113*t+s)
        wear=.0
        for y,r in WORN:
            dist=(pg.y-y)/r
            wear=max(wear,(.91+.127*cos(5*dist)+.1*sin(39*dist))*exp(-1.59*dist*dist))
        dmg=(.0148 if rub else .0051)*wear*abs(sin(i*3.5))
        ring=[]
        for k,(a,b) in enumerate(((-.50,.32),(-.4,.5),(.40,.50),(.5,.38),(.50,-.39),(.36,-.50),(-.5,-.5))):
            p=pg+X*(width*a*s)+Z*((depth-dmg)*b)
            if a>0:p.x+=s*(-dmg+.00135*sin(i*1.6+k))
            if s>0 and a>0 and t<.1:
                # The sweep crosses the gunwale obliquely just behind
                # the fork. Pare the overhang back on the outside only,
                # then feather the ends of the recess into the capping.
                notch=exp(-((pg.y+(5.12 if rub else 4.974))/.199)**4)
                p.x-=notch*(.027 if rub else .042)*min(1.,a*2.45)
            if t>.976:p.x*=1-.43*ease((t-.976)/.024)
            ring.append(m.pt(p,.17*a+.28*b+.066*cos(t*5)+s*.82,t*17+.21*sin(9*t)+bias))
        if s<0:ring=ring[::-1]
        if prev:m.link(prev,ring,mat,False)
        else:m.face(ring[::-1],mat,False)
        prev=ring
    m.face(ring,mat,False)

def pegs():
    m=Mesh()
    for s in (1,-1):
        for j,t in enumerate(PEG_T):
            p=hullpt(t,1,s,.049)-Z*(.151+.008*sin(31*t+3))
            # Dark aged treenails driven from outside. A few newly exposed.
            c=p+X*.013*s
            m.rod(p-X*.04*s,c,.0145,'Pitch' if j%4 else 'Honey',8)
            for h in (.622,.784):
                p=hullpt(t,h+.01*cos(t*11),s,offsets(t,5))
                m.rod(p-X*.014*s,p+X*.009*s,.012 if j%5 else .016,'Bark' if j%3 else 'Pitch',7)
    m.emit('Rail trunnels and pegs')

def paying():
    m=Mesh()
    rr=random.Random(SEED+241)
    for i,(y,j,length) in enumerate(CAULK):
        for k in range(2):
            pts=[]; rs=[]
            for n in range(25):
                h=n/24
                t=.5+(y+length*(h*2-1)*(.86 if k else 1))/L
                p=hullpt(t,height(t,j)+(k-.5)*.007+rr.uniform(-.002,.002),1,
                         max(offsets(t,j),offsets(t,j-1))+.0012)
                pts.append(p)
                rs.append(rr.uniform(.006,.017)*(.28+.72*sin(pi*h)**.63))
            m.line(pts,rs,'Pitch',6)
    for t,j,r in SCRAPES:
        for i in range(4):
            ht=height(t,j)+.012+i*.016+rr.uniform(.0,.005)
            params=[t+(a-5)*r*.2 for a in range(6)]
            pts=[hullpt(u,ht+.002*sin(57*u),1,.002+offsets(u,j)) for u in params]
            m.line(pts,[.001,.003,.003,.005,.0051,.001],'Honey' if i%2 else 'Walnut',5)
    # Fresh chafe scars run into the three oldest breaks in the rubbing
    # strake. They fan toward the exposed ends of the split wood.
    for j,(y,r) in enumerate(WORN):
        for k in range(3):
            pts=[]
            for h in range(9):
                v=h/8
                t=.5+(y+r*(v-.65)*(1.37+.161*k))/L
                p=hullpt(t,1,1,.052)
                p.z+=-.177+.013*k+.009*v+.0019*rr.uniform(-1,1)
                p.x+=.0026*cos(6*v)
                pts.append(p)
            m.line(pts,[.001,.002,.004,.006,.008,.007,.004,.002,.001],
                   'Bone' if k==2 else 'Bark',5)
    m.emit('New pitch and scraped ends')

def stem():
    timber=Mesh()
    prev=None
    for t in (0,.07,.24,.48,.72,.88,.96,1.):
        z=interp(-.634,1.53,t)
        bow_y=BOW-.89*(1-(z+DRAFT)/(sheer(1)+DRAFT))
        row=[]
        width=.06+.029*t
        for x,d in ((-1,-.146),(1,-.146),(1,.022),(.78,.042),(-.79,.042),(-1,.024)):
            p=(x*width,bow_y+d,z+.01*sin(x*4+t*6.24)*t*t)
            row.append(timber.pt(p,x*.078+d*2,z/.6))
        if prev:timber.link(prev,row,'Worn teak',False)
        else:timber.face(row[::-1],'Worn teak',False)
        prev=row
    timber.face(prev,'Gunwale',False)
    timber.emit('Stem • rubbed ash',uv=True,bevel=.0045)
    knee=Mesh()
    # triangular breast hook, stout transom cap, aft corner knees
    knee.rings([[(x,y,z) for x,y in ((-.274,5.001),(.274,5.001),(.056,5.45),(-.056,5.45))]
                for z in (1.28,1.352)],'Walnut',False)
    knee.box((0,-5.428,1.038),(2.042,.207,.112),'Deck')
    knee.box((0,-5.496,.993),(1.965,.087,.109),'Bark')
    for s in (1,-1):
        knee.rings([[(x*s,y,z) for x,y in ((.625,-5.387),(.944,-5.387),(.961,-5.049))]
                    for z in (.965,1.036)],'Walnut',False)
    knee.emit('Breast hook and knees',bevel=.008)
    nails=Mesh()
    for side in (-1,1):
        for x in (.911,.632):
            nails.rod((x*side,-5.417,1.061),(x*side,-5.417,1.098),.019,'Pitch')
        for h in (.364,.488,.593,.766,.918):
            p=hullpt(0,h,side)
            p.x-=.128*side
            nails.rod(p-Y*.024,p+Y*.018,.014,'Pitch',7)
    for j in range(1,N_PLANKS):
        p=hullpt(0,height(0,j))
        nails.line([(-p.x,p.y,p.z),(-.398,p.y-.002,p.z+.004),(.123,p.y-.002,p.z-.005),
                    (p.x,p.y,p.z)],.0054,'Pitch',6)
    nails.emit('Caulking at the transom')

def hull():
    m=Mesh(); trim=Mesh(); seal=Mesh()
    for s in [-1,1]:
        for j in range(N_PLANKS):
            b1,b2=BREAKS[(j+max(s,0)*2)%len(BREAKS)]
            for k,(a,b) in enumerate(((0,b1),(b1,b2),(b2,1))):
                plank(m,a,b,j,s,k)
        rail(trim,s,True);rail(trim,s,False)
        # Fine black seam backing also closes the butt joints.
        stations=[[seal.pt(hullpt(i/56,height(i/56,j),s,-.027)) for j in range(10)] for i in range(57)]
        for x,y in zip(stations,stations[1:]):seal.link(x,y,'Pitch',False,False)
    for j in range(N_PLANKS):
        a=hullpt(0,height(0,j)); b=hullpt(0,height(0,j+1))
        start=len(seal.p)
        seal.rings([[(-p.x,p.y,p.z),(p.x,p.y,p.z),(p.x,p.y+.076,p.z),(-p.x,p.y+.076,p.z)] for p in [a,b]],'Strakes',False)
        seal.grain(X,start,.267*j)
    seal.rings([[(s*hullpt(i/36,0).x,hullpt(i/36,0).y,z) for s,z in ((-1,-DRAFT+.05),(1,-DRAFT+.05),(1,-DRAFT),(-1,-DRAFT))]
                for i in range(37)],'Pitch',False)
    m.emit('Carvel planks • scarfed',uv=True)
    seal.emit('Stern boards and caulking',uv=True)
    ob=trim.emit('Sheer rails and fenders',uv=True)
    rub=[max(.91*exp(-1.63*((p[1]-y)/r)**2) for y,r in WORN) for p in trim.p]
    point_data(ob,'Chafe',rub)
    pegs()
    paying()
    stem()
    interior()

def interior():
    decks=Mesh(); ribs=Mesh()
    # Spiled fore and after decks, planks run fore and aft. The crew's
    # foot surfaces are 0.644 at the helm, .52 amidships and forward.
    for t0,t1,z in ((.011,.199,.644),(.199,.786,.52),(.786,.942,.805)):
        for j in range(11):
            sections=[]
            for i in range(12):
                y=interp(STERN,BOW,interp(t0,t1,i/11))
                b=at_height(y,z-.092)-.049
                x0=interp(-b,b,j/11)+.002
                x1=interp(-b,b,(j+1)/11)-.002
                sections.append([(x,y,q) for x,q in ((x0,z),(x1,z),(x1,z-.081),(x0,z-.081))])
            decks.rings(sections,'Deck' if (j+round(z*100))%3 else 'Bark',False)
    for j,y in enumerate(THWARTS):
        w=min(at_height(y+d,.74) for d in (-.152,.152))-.059
        decks.box((0,y,.795),(2*w,.259,.098),'Honey' if j!=3 else 'Deck')
        for s in [-1,1]:
            ribs.box((s*(w-.07),y,.642),(.116,.116,.264),'Walnut')
    for t in PEG_T[1:-1]:
        for s in (-1,1):
            p=hullpt(t,.856,s,-.088)
            q=hullpt(t,.973,s,-.088)
            a=hullpt(t,.668,s,-.092)
            rows=[]
            for c in (a,p,q):
                rows.append([c+X*x+Y*y for x,y in ((-.04,-.052),(.04,-.052),(.04,.052),(-.04,.052))])
            ribs.rings(rows,'Bark',False)
    deck=decks.emit('Soles and thwarts',bevel=.004)
    # Edges on the sole are only fractions of a pixel wide at the rail.
    deck.modifiers[0].segments=1
    ribs.emit('Grown frames')


# Lateen cutting plan and pressure

# Suspended from a halyard, the two spliced timbers overlap 2.5 m.
HEEL_Z=1.71
RUN=sqrt(YARD**2-(PEAK-HEEL_Z)**2)
RAKE=.24
AFT=V((-sin(RAKE),-cos(RAKE),0))
LEE=V((-cos(RAKE),sin(RAKE),0))
HEEL_Y=5.75
HEEL=V(((HEEL_Y-MAST_Y)*math.tan(RAKE)-.224,HEEL_Y,HEEL_Z))
SPAR=AFT*RUN+Z*(PEAK-HEEL_Z)
HITCH=HEEL+SPAR*((HEEL_Y-MAST_Y)/(-SPAR.y))
STATIONS=(0,.11,.224,.324,.449,.567,.664,.778,.89,1)
DYES=(.534,.84,.717,.891,.742,.884,.614,.816,.745)

def pole(u):
    return HEEL+u*SPAR+Z*(.055*sin(pi*u)) + LEE*(.065*u*u)

def yardhead(u):
    return pole(.028+.948*u)-Z*(.174+.017*sin(pi*u))+LEE*.127*ease((u-.37)/.21)

def foot(u):
    return HEEL+AFT*(RUN*(.079+.776*u))+Z*(1.29*u+.43*sin(pi*u)-.017)+LEE*.49*sin(pi*u)

def cord(me,a,b,r=.014,m='Hemp',sag=.025,n=14):
    a,b=V(a),V(b)
    down=V((-.06,.13,-1))*sag*(a-b).length
    me.line([interp(a,b,i/n)+down*(4*i/n*(1-i/n)) for i in range(n+1)],r,m,7)

def field(u,v):
    """Flat-cut gores. Luff drawn to ties, folded leech and camber.
    Return a position, three shape-key offsets, material coordinates and
    distances to the nearest lap and patch hems, for all u and v at once."""
    a=np.array(AFT); b=np.array(LEE); z=np.array(Z)
    c,s=np.cos,np.sin
    pu=.028+.948*u
    h=pu*(PEAK-HEEL_Z)+.055*s(pi*pu)-.174-.017*s(pi*u)
    low=1.29*u+.43*s(pi*u)-.017
    ht=h-low
    stretch=(v*ht+low)
    # each grommet leaves its own little scallop
    tie=(N_LASHINGS-1)*u
    pull=s(tie*pi)**2
    tuck=(.019+.011*s(62*u))*pull*np.exp(-7*(1-v)*ht)
    leech=np.maximum(0,s(pi*v))
    fly=np.maximum(0,s(pi*u))
    along=RUN*((1-v)*(.079+.776*u)+v*pu)-.84*u**4*leech**.83
    along+=.012*s(36*v+1.6*s(14*v))*u**18*leech**.44
    along+=.016*s(23*u+5*v)*s(pi*u)*s(pi*v)
    stretch-=tuck+.019*s(7*pi*u)**2*(1-v)**12*fly**.5
    x=10.25*u
    y=v*ht
    c_y=stretch.copy()
    # The warp, already sewn once, has been pulled off the straight.
    along+=leech*fly*(.013*s(4.6*stretch+3*u)+.005*c(7.2*stretch-18*u))
    along+=(.003*s(14*stretch+3*s(14*u))+.002*c(31*stretch-8*u))*leech
    stretch+=fly*leech*(.016*s(4.9*x-2*stretch)+.005*c(9*x+4*y))

    margin=(1-u)*10.25
    # slightly loose down low, full in the better air above the banks
    camber=fly**.78*leech**.91
    depth=(.49*fly*(1-v)+v*(.065*pu**2+.127*np.clip((u-.37)/.21,0,1)**2*
           (3-2*np.clip((u-.37)/.21,0,1)))) + (1.18-.14*v)*camber + .26*u**2*leech
    # The leech turns out, a slack roll diminishing from the lower corner.
    depth+=leech**.52*(-.273*u**8+.20*u**23)
    radius=np.sqrt(margin**2+y**2)
    ray=np.arctan2(margin,y+.01)
    curls=.059*s(24*ray-1.04*radius+.15*s(15*y))+.033*s(44*ray+radius)
    ripple=curls*np.exp(-.75*radius)*np.minimum(1,radius*3.2)
    ripple+=.068*u**9*leech**.35*s(19*v+.5+7*margin+1.18*s(2.3*y))
    ripple+=.035*u**10*leech**.45*s(8*y+margin*8.2)
    # tapered creases pulled diagonally away from the corner at the tack
    ray2=np.arctan2(y,x+.02)
    ripple+=.062*s(34*ray2+1.83*s(1.8*x))*(1-np.exp(-2*x))*np.exp(-x*.89)
    dist=np.minimum(v,1-v)*ht
    loose=(1-np.exp(-dist*3.7))
    # pressure bulge between two adjacent warp seams
    cloth=np.interp(u,STATIONS,range(N_CLOTHS+1))
    phase=cloth-np.floor(cloth)
    lap=np.abs(np.minimum(phase,1-phase))
    # The newly inserted end of a cloth overlaps along the weft.
    cross=np.full_like(x,1.)
    for no,joint in SPLICES:
        ax=(cloth-no)
        cross=np.minimum(cross,np.maximum(abs(c_y-joint-.17*ax-.014*s(3*x)),abs(ax-.5)-.493))
    # Doubled in a triangle at corners and bound down the edge.
    tab=np.maximum.reduce((.384-.407*x-y,.615-.858*margin-y,
                           .45-1.8*margin-(1-v)*ht))
    tab=np.maximum(tab,.048-np.minimum(y,(1-v)*ht))
    tab=np.maximum(tab,.07-margin)
    dye=np.interp(cloth,[a+v for a in range(N_CLOTHS) for v in (.062,.94)],
                  [v for a in DYES for v in (a-.03,a+.03)])
    slant=7.7*c_y+5.6*x+1.3*s(8*x-2*c_y)
    ripple+=.049*s(pi*phase)**.81*(.74+.35*s(4.8*c_y+1.9*x))
    ripple+=.006*(1-s(pi*phase)**.54)*s(15.9*c_y+2.35*x+s(9*x+2.83*y))
    ripple+=.018*s(slant)*s(2.25*c_y-.84*x)**2
    # a pucker travels out from each tie
    pin=(1-v)*ht
    ripple+=.033*np.exp(-pin*2.65)*s(TAU*tie-6*pin+.51*s(x*7.4))
    ripple+=.012*s(11.6*y-7*x+s(10*x))*np.exp(-y*.85)
    # bias-cut ripples run only a little way out of the loaded seam.
    crease=np.exp(-lap*6.51)
    patch=np.full_like(u,-8.)
    tone=patch.copy()
    tear=np.full_like(x,.2)
    stress=np.zeros_like(x)
    irreg=.005*s(18.3*y+.4*s(23*x))+.004*c(26.3*x+2*s(y*2))
    ripple+=.011*crease*s(17*stretch+5*lap+2.31*s(5.95*x+2*y)+.61*c(5*y+4.32*x))
    ripple+=.0155*s(29*pin-4*x+c(14*x))*np.exp(-pin*2.7)
    # A broad draw towards a pin in the belly of the yard.
    angle=np.arctan2(pin,(x-4.23))
    rads=np.hypot(x-4.23,pin)
    ripple+=.044*np.exp(-.82*rads)*s(16*angle+.18*rads)*np.minimum(1,rads*2.7)

    for i,(aa,bb,w,l,skew) in enumerate(MENDS):
        centre=foot(aa).z+(yardhead(aa).z-foot(aa).z)*bb-HEEL_Z
        dx=x-10.25*aa; dy=c_y-centre
        du=abs(dx+skew*dy+irreg)-w/2
        dv=abs(dy-skew*dx-.91*irreg)-l/2
        cutline=-np.maximum(du,dv)
        tone=np.where(cutline>patch,MEND_WEIGHT[i],tone)
        patch=np.maximum(patch,cutline)
        # A tear under two repairs takes the light through a single layer
        # again. It follows the old filling yarn, with one turned corner.
        if i in (1,4):
            if i==1:
                opening=np.maximum(np.abs(dy+.106*dx+.043+.021*s(13*dx)+.008*s(27*dx))-.007,
                                   np.abs(dx-.042)-.399)
            else:
                opening=np.maximum(np.abs(dx-.055-.19*dy+.037*s(8*dy)+.008*s(38*dy))-.011,
                                   np.abs(dy+.041)-.43)
            tear=np.minimum(tear,opening)
        # The corners draw out in the warp direction where a patch
        # has shrunk. Disturb the seam, leave the middle nearly flat.
        drag=np.exp(-3.83*np.abs(dv))*(1.-np.exp(-7*np.abs(dv)))
        fold=np.exp(-np.abs(du+.061*dv)*20.)-.61*np.exp(-np.abs(du+.061*dv-.054)*24.)
        ripple+=.078*drag*fold
        corner=np.sqrt(du*du+dv*dv)
        stress+=np.exp(-corner*5.1)
        # Tight creases at each corner. Diagonal tucks spread into
        # the field in the direction of pull but die away quite quickly.
        ridge=np.exp(-12.5*abs(du+.286*dv))
        ripple+=.032*s(29*(dy+dx)+3*aa)*np.exp(-6*corner)
        ripple+=.031*ridge*np.exp(-2.48*abs(dv))*s(24*du+6*dv)
        ripple-=.009*np.exp(-11*abs(cutline))
    # Several gather lines radiate from the reinforced corners. They
    # fade before reaching the wide clear panels in the middle.
    slack=np.sin(1.89*x-1.15*y)**2
    roll=np.sin(41*y-9*x+1.15*c(6*x)+2.55*s(3*y-.7*x))
    ripple+=.009*roll*slack*np.exp(-y*1.19)
    ripple+=.022*np.exp(-pin*1.16)*s(28*pin+8*x+2.1*s(4*x))*np.exp(-np.abs(x-4.1)*.747)
    crease+=np.exp(-3*pin)+np.exp(-2*y)+np.exp(-4.5*abs(patch))
    depth+=ripple*(.2+.8*loose)*np.minimum(1,(1-v)*ht*12)*np.clip(u*26,0,1)
    depth+=.005*np.exp(-(lap/.035)**2)*loose
    depth+=.007*np.exp(-abs(patch)*20)*loose
    # the free foot kinks where a previous reef has pulled a crease
    depth+=.022*np.exp(-y*6)*s(16*x)*fly
    pos=np.array(HEEL)+np.outer(along,a)+np.outer(stretch,z)+np.outer(depth,b)
    breath=np.outer(.104*camber,b)+np.outer(-.023*camber,z)
    kick=(.047*u**9*leech**.61+.016*fly*(1-v)**14)
    ph=18.8*v+1.13*s(7.34*v)+6*margin
    d1=np.outer(kick*s(ph),b)+np.outer(.34*kick*c(ph),a)
    d2=np.outer(kick*c(ph),b)+np.outer(-.34*kick*s(ph),a)
    dirt=.36*np.exp(-y*4.8)+.25*np.exp(-pin*6.6)
    dirt+=.19*np.exp(-margin*5)+.14*(1-v)**3
    along_lap=lap+.0019*s(46*c_y+.3*c(31*x))+.0039*c(5*x+1.3*c_y)
    attrs=dict(Lap=along_lap,Double=patch,Dust=dirt,Dye=dye,Weight=tone,
               Tab=tab,Cross=cross,Crease=crease+stress,Slit=tear)
    return pos,breath,d1,d2,np.stack((x,c_y),axis=-1),attrs

def wind_keys():
    # successive tops and troughs are unequal, like a breeze between islands
    breath=base.spline([(i,a) for i,a in enumerate((-.4,.72,-.8,1,-.65,.87,-.94,.79,
        -.81,.92,-.7,.76,-.96,1.,-.74,.69,-.95,.79,-.81,.91,-.88))])
    breathe=[(f,breath((f-13)/42+1)[0]) for f in range(-3,base.FRAMES+6,6)]
    # two quadrature modes make one travelling wave at the loose edge
    rr=random.Random(SEED+12)
    stream=base.spline([(i,rr.uniform(.37,1),rr.uniform(.55,1)) for i in range(58)])
    wave1=[]; wave2=[]; phase=0
    for f in range(-2,base.FRAMES+6,2):
        amp,rate=stream(f/13+1)
        phase+=1.23*rate
        wave1.append((f,amp*sin(phase))); wave2.append((f,amp*cos(phase)))
    return (breathe,wave1,wave2)

def deform(ob,modes):
    for k,a,keys in zip(('Draw','Leech up','Foot after'),modes,wind_keys()):
        shape(ob,k,a,keys)

def make_sail(parent):
    # extra rows at hems, spaced warps in the quieter field
    warp=[0,.008,.016,.023,.037,.069,.12,.185,.25,.315,.38,.44,.5,.56,.62,.69,.755,.82,.882,.936,.965,.978,.985,.993]
    us=np.array([interp(a,b,t) for a,b in zip(STATIONS,STATIONS[1:]) for t in warp]+[1.])
    vs=np.array([0.,.003]+[i/144 for i in range(1,144)]+[.997,1.])
    u,v=np.meshgrid(us,vs,indexing='ij')
    pts,br,da,db,uv,attrs=field(u.ravel(),v.ravel())
    me=Mesh()
    me.p=pts.tolist(); me.uv=uv.tolist()
    ids=np.arange(len(me.p)).reshape(u.shape).tolist()
    for i in range(1,len(ids)):me.link(ids[i],ids[i-1],'Strip cotton',loop=False)
    ob=me.emit('Lateen • hand pieced cotton',parent,-HITCH,uv=True)
    for key,values in attrs.items():
        point_data(ob,key,values)
    deform(ob,(br,da,db))
    # bolt rope shares exactly the same edge vertices and displacements
    border=Mesh(); ofs=[[],[],[]]
    for index in [[row[0] for row in ids],[row[-1] for row in ids],ids[-1],ids[0]]:
        border.line(pts[index],.017,'Flax',6)
        for vals,arr in zip(ofs,(br,da,db)):vals.extend(np.repeat(arr[index],6,axis=0))
    edge=border.emit('Tarred bolt rope',parent,-HITCH)
    deform(edge,ofs)


# Spars and working rig


def coil(me,c,axis,r,length,turns,m='Hemp',r2=None,wire=.01,n=10):
    z=unit(axis)
    x=perpendicular(z); y=z.cross(x)
    pts=[]
    for j in range(turns*n+1):
        f=j/(turns*n); t=f*TAU*turns
        pts.append(c+z*length*(f-.5)+x*(r*cos(t))+y*((r2 or r)*sin(t)))
    me.line(pts,wire,m,5)

def sway():
    rr=random.Random(SEED+27)
    keys=[]
    t=-69
    while t<base.FRAMES+76:
        keys.append((t,rr.uniform(.67,1)*(-1)**len(keys)))
        t+=rr.randint(29,54)
    crv=base.spline(keys)
    return [(f,crv(f)[0]) for f in range(-2,base.FRAMES+5,4)]
YAW=radians(1.56)

def lateen():
    turn=obj('Yard in the wind',None,root,HITCH)
    for f,w in sway():
        turn.rotation_euler.z=w*YAW
        turn.keyframe_insert('rotation_euler',index=2,frame=f)
    make_sail(turn)
    heel_knot(turn)
    rig=Mesh()
    spar=SPAR.normalized()
    for i in range(2):
        lo,hi=(.412,1.) if i else (0.,.579)
        first=len(rig.p)
        rig.line([pole(interp(lo,hi,j/36))+(LEE*.127 if i else V()) for j in range(37)],
                 [interp(.076,.033,j/36) if i else interp(.049,.079,j/36) for j in range(37)],
                 'Worn teak' if i else 'Gunwale',16)
        rig.grain(spar,first,.31*i)
    for i in range(N_LASHINGS):
        u=i/(N_LASHINGS-1)
        c=pole(.028+.948*u)
        over=.127*ease((u-.37)/.21)
        c+=LEE*over
        r=.057+.039*u if u<.59 else .12-.079*u
        low=yardhead(u)
        if .415<.028+.948*u<.575: r=.129
        # short robands spaced along the lateen yard
        across=spar.cross(LEE)
        if across.z<0:across.negate()
        run=[low-Z*.012]
        for a in np.linspace(-.22,pi+.22,8):
            run.append(c+LEE*(r+.008)*cos(a)+across*(min(.09,r)+.008)*sin(a))
        run.append(low+spar*.023)
        rig.line(run,.011,'Hemp',5)
        # Cross the ends twice over the doubled selvage. Small knuckles
        # still read where the timber is against the morning sky.
        for k in (-1,1):
            eye(rig,low+spar*(.011+k*.006),spar,.023,.0065,'Hemp')
        if i%4==1:
            rig.line([low+spar*.016-LEE*.02,low+spar*.042-LEE*.039-Z*.024,
                     low+spar*.034-LEE*.052-Z*.062],[.009,.009,.005],'Flax',5)
    for i in range(N_SCARF_BINDINGS):
        c=pole(.423+.028*i)+LEE*.064
        coil(rig,c,spar,.161,.097,4,'Rope',.106,.014)
    # Clew pendant, a short wisp of flax off the high end.
    cord(rig,pole(.991)+LEE*.126,pole(.989)+LEE*.24+Y*.07-Z*.32,.012,'Hemp',.058,8)
    rig.emit('Yard • lashed scarph and robands',turn,-HITCH,uv=True)

def moving_line(tag,fixed,end,r,m,sag):
    # Two orthogonal offsets reproduce pivot rotation exactly at keys.
    # Extra slack comes out as the two fittings draw apart.
    n=16; sides=6
    a,b=V(fixed),V(end); N=Z.cross(unit(b-a))
    dr=(N*.3-Z).normalized()
    me=Mesh()
    pts=[interp(a,b,i/n)+dr*(4*i/n*(1-i/n)*sag) for i in range(n+1)]
    me.line(pts,r,m,sides)
    ob=me.emit(tag)
    arm=b-HITCH
    for direction,k,fn in [(Z.cross(arm), 'Pay',sin),(V((arm.x,arm.y,0)),'Cant',lambda t:cos(t)-1.)]:
        delta=[direction*(i/n*YAW) for i in range(n+1) for j in range(sides)]
        shape(ob,k,delta,[(f,fn(v*YAW)/YAW) for f,v in sway()])
    curve=[]
    for f,v in sway():
        span=(HITCH+M.Rotation(YAW*v,3,'Z')@arm-a).length
        curve.append((f,max(-1.2,min(1.2,((b-a).length-span)/(.081+YAW*arm.length*.33)))))
    shape(ob,'Slack',[dr*(4*i/n*(1-i/n)*sag*.71) for i in range(n+1) for j in range(sides)],curve)
    return ob

TOP=V((0,MAST_Y,MAST-.14))
SHEET=V((.097,-5.471,1.081))
TACK=V((0,5.42,1.469))
LINE_HAND=V((.816,2.671,2.403))
LINE_BIT=V((.903,2.862,1.023))

def eye(m,c,normal,r,wire,mat):
    x=perpendicular(unit(normal))*r
    y=unit(normal).cross(x)
    m.line([c+x*cos(t)+y*sin(t) for t in wheel(15)],wire,mat,6,True)

def block(m,c,direction,r=.071):
    # Pair of oiled elm cheeks with the sheave let in. Wooden pin through.
    along=unit(direction)
    axle=unit(X*(1.0)-along*along.x)
    v=along.cross(axle)
    for j,s in enumerate([-1,1]):
        center=c+axle*r*s*.39
        m.rings([[center+r*(axle*x+(v*cos(t)+along*1.54*sin(t))*radius) for t in wheel(16)]
                 for x,radius in ((-.192,.762),(-.116,.919),(.14,.93),(.20,.75))],'Walnut')
    m.rod(c-axle*r*.286,c+axle*r*.286,.723*r,'Honey',14)
    m.rod(c-axle*r*.71,c+axle*r*.71,.179*r,'Pitch',9)
    m.line([c+(v*cos(t)+along*1.52*sin(t))*r for t in wheel(23)],.011,'Rope',6,True)
    eye(m,c+along*r*1.67,axle,.025,.008,'Flax')

def cleat(m,c,ang=90,rad=1):
    rot=M.Rotation(radians(ang),3,'Z')
    v=rot@X
    m.box(c-Z*.072,(.218*rad,.083,.053),'Walnut',rot)
    for s in [-1,1]:
        m.rod(c+v*(.046*s)-Z*.082,c+v*(.067*s)+Z*.025,.022,'Bark')
    m.line([c+v*(u*rad)+Z*z for u,z in [(-.168,.042),(-.109,.018),(-.067,.013),(.07,.013),(.122,.02),(.191,.039)]],
            [.014,.026,.031,.031,.022,.015],'Deck',10)
    for j in range(2):
        m.line([c+v*(.103*sin(t))+v.cross(Z)*(.052*sin(2*t))+Z*(-.014+.020*j+.024*cos(t))
                for t in wheel(27)],.012,'Hemp',6,True)

def fray(m,c,vec,material='Flax'):
    d=unit(vec)
    v=perpendicular(d)
    w=d.cross(v)
    rng=random.Random(SEED+9983+int(c.y*13))
    for i in range(9):
        t=rng.random()*TAU
        r=rng.uniform(.02,.053)
        n=v*cos(t)+w*sin(t)
        end=c+n*r+d*rng.uniform(.09,.207)-Z*r*.813
        pts=[]
        for j in range(10):
            a=j/9
            wave=a*8.71+t
            twist=(v*cos(wave)+w*sin(wave))*(.007+.003*a)
            pts.append(interp(c,end,a)+twist+n*(.008*(1-a))+.019*Y*sin(pi*a))
        m.line(pts,[.0047*(1-.82*(a/9)**1.7) for a in range(10)],material,5)

def heel_knot(turn):
    me=Mesh()
    spar=unit(SPAR)
    coil(me,pole(.019),spar,.053,.117,5,'Rope',wire=.014,n=12)
    # tapered iron-free beak and stopped fall
    me.rod(HEEL,HEEL+spar*.047,[.055,.065],'Bark',12)
    tie=pole(.016)
    eye(me,tie-Z*.064,spar,.069,.014,'Hemp')
    pts=[tie+Z*.044-X*.052,tie+X*.069,tie+X*.08-Z*.084,tie+X*.057-Z*.184,
         tie-X*.014-Z*.194,tie-X*.056-Z*.057,tie]
    me.line(pts,.014,'Hemp',7)
    tail=pts[3]+X*.041-Y*.031-Z*.086
    cord(me,pts[3],tail,.012,'Hemp',.067,6)
    fray(me,tail,-Z-Y*.4,'Hemp')
    # eye and short ties at the corners of the foot
    for i in (0,1):
        p=foot(i)
        eye(me,p+Z*.036,LEE,.042,.013,'Rope')
        me.rod(p-AFT*.033,p+AFT*.035,.029,'Hemp')
    # A doubled strop at the clew spaces the two parts of the sheet.
    eye(me,foot(1)-Z*.032,X,.063,.014,'Hemp')
    cord(me,foot(0),tie,.016,'Hemp',.067,10)
    coil(me,pole(.297),spar,.075,.092,5,'Rope',wire=.011)
    coil(me,pole(.366),spar,.073,.115,5,'Rope',wire=.013)
    block(me,pole(.296)-Z*.122-LEE*.036,unit(pole(.296)-LINE_HAND),.059)
    me.emit('Clew and yard heel',turn,-HITCH)

def pole_steps(m):
    m.line([(0,MAST_Y,z) for z in (.524,.941,.974,1.18,2.3,3.34,4.16,5.42,6.6,6.97,MAST)],
           [.134,.141,.133,.127,.12,.108,.104,.09,.071,.074,.061],'Gunwale',23)
    m.grain(Z)
    m.box((0,MAST_Y,.864),(.427,.38,.118),'Tar')
    for s in (-1,1):
        m.box((s*.18,MAST_Y,.937),(.091,.38,.093),'Bark')
        m.box((s*.127,MAST_Y+.196,.905),(.197,.062,.087),'Honey')
    for z,r,turns in [(1.025,.133,6),(1.438,.129,4),(4.36,.108,4),(6.469,.083,6),(6.83,.073,3)]:
        coil(m,V((0,MAST_Y,z)),Z,r+.007,.018*turns,turns,'Rope' if z>1.9 else 'Hemp',wire=.011)
    # Mortised footholds, staggered and wedged into the forward side.
    for i,z in enumerate(MAST_STEPS):
        u=i/(len(MAST_STEPS)-1)
        x=.063*(-1)**i
        y=MAST_Y+.065-.017*u
        m.rings([[(x+d,y+px,z+pz) for px,pz in ((-.019,-.124),(.131,-.027),(.137,.018),(-.019,.019))]
                 for d in (-.047,.047)],'Bark',False)
        m.rod((x-.06,y+.063,z-.037),(x+.058,y+.063,z-.037),.011,'Honey',7)
    # One turned head, grooved for the eye above the block.
    m.line([(0,MAST_Y,MAST+t) for t in (-.103,-.086,-.06,-.043,-.033,-.028,-.011,.0,.007)],
           [.072,.09,.091,.085,.1,.101,.099,.075,.032],'Bark',19)
    head=V((0,MAST_Y,MAST-.068))
    coil(m,head,Z,.098,.035,3,'Rope',wire=.008)
    eye(m,head+Y*.121,X,.058,.013,'Hemp')
    eye(m,head+Y*.12+X*.011,X,.052,.011,'Flax')

def running_rig():
    mast=Mesh(); l=Mesh(); fittings=Mesh()
    pole_steps(mast)
    # A fall up to the masthead, doubled down to the yard purchase.
    sling=HITCH+Z*.329-LEE*.008
    cap=TOP+Y*.173-Z*.076
    block(fittings,cap,Z,.081)
    block(fittings,sling,Z,.068)
    for sign in [-1,1]:
        cord(l,cap+Y*.049*sign,sling+Y*.046*sign,.014,'Rope',.015,11)
    seat=pole((HEEL_Y-MAST_Y)/(-SPAR.y))
    eye(l,seat,unit(SPAR),.089,.019,'Hemp')
    eye(l,seat+unit(SPAR)*.051,unit(SPAR),.09,.018,'Hemp')
    cord(l,sling-Z*.095,seat+Z*.074,.021,'Hemp',.042,8)
    eye(l,sling-Z*.112,X,.041,.012,'Rope')
    halyard_bitt=V((.302,MAST_Y,.926))
    cleat(fittings,halyard_bitt)
    cord(l,cap+X*.051,halyard_bitt,.017,'Hemp',.014)
    # Preventers to stem, fenders and belaying marks
    moving_line('Bow pendant',TACK,HEEL,.018,'Flax',.056)
    moving_line('Tack at stem',TACK,foot(0),.019,'Rope',.019)
    coil(fittings,V((0,5.442,1.418)),unit((0,.426,1)),.117,.078,4,'Rope',.116,.012,n=14)
    eye(fittings,TACK+Z*.02,X,.058,.015,'Hemp')
    cleat(fittings,SHEET+Z*.076,ang=29)
    moving_line('Quarter sheet',SHEET+Z*.076,foot(1)-Y*.056-Z*.051,.021,'Hemp',.072)
    moving_line('Sheet return',SHEET+X*.119+Y*.061+Z*.107,foot(1)+Y*.023-Z*.091,.014,'Rope',.107)
    sheet_bights(l)
    # Both shrouds get a short pre-tensioned lanyard at the covering board.
    for sign in [-1,1]:
        p=V((1.32,.023,.925)) if sign==1 else V((-1.251,-2.741,.965))
        direction=unit(TOP-p)
        end=p+direction*.361
        cord(l,TOP-Z*.352+X*sign*.083,end,.014,'Rope',.012)
        deadeyes(fittings,l,p,end,direction)
        coil(l,end+direction*.111,direction,.021,.066,5,'Flax',wire=.008,n=8)
        eye(l,p-Z*.01,X,.077,.012,'Rope')
    cleat(fittings,LINE_BIT,ang=79)
    fittings.box((LINE_BIT.x,LINE_BIT.y,.73),(.111,.119,.449),'Bark')
    cord(l,LINE_BIT,LINE_HAND,.014,'Hemp',.008)
    moving_line('Uphaul',LINE_HAND,pole(.296)-Z*.122-LEE*.036,.014,'Hemp',.032)
    # A chafed end over the rail. Rope turns where the bulwark supports it.
    tail=[LINE_BIT,LINE_BIT+Y*.14+X*.038,V((1.083,3.061,1.059)),
          V((1.166,3.056,1.051)),V((1.192,3.062,1.014)),V((1.193,3.092,.865)),V((1.20,3.094,.751))]
    l.line(tail,.014,'Hemp',8)
    fray(l,tail[-1],-Z,'Flax')
    mast.emit('Mainmast',uv=True)
    fittings.emit('Wooden sheaves and belaying points')
    l.emit('Standing and running lines')

def sheet_bights(m):
    # Gather the fall beside the cleat, leaving a slack turn over the
    # covering board. The lowest part is aft and below the taffrail.
    led=SHEET+V((.091,.004,.066))
    first=[led,led+V((.073,-.021,.022)),V((.311,-5.47,1.119)),
           V((.363,-5.432,1.108)),V((.395,-5.449,1.113))]
    for k in range(4*35+1):
        u=k/35
        t=TAU*u
        x=.582-(.194+.011*cos(t*3+.8*u))*cos(t)+.012*u
        y=-5.433-.096*sin(t+.072*u)+.012*cos(3*t-.57*u)
        z=1.11+.0271*u+.007*cos(2*t+.49*u)
        first.append(V((x,y,z)))
    first+=list(map(V,((.441,-5.494,1.224),(.452,-5.556,1.208),
                     (.473,-5.594,1.165),(.471,-5.603,1.095),
                     (.475,-5.599,1.019),(.506,-5.592,.962),
                     (.567,-5.585,.928),(.646,-5.579,.935),
                     (.707,-5.571,.983),(.744,-5.564,1.061),
                     (.759,-5.541,1.177),(.774,-5.502,1.214),
                     (.767,-5.427,1.199))))
    m.line(first,.015,'Hemp',6)
    for k in range(3):
        c=V((.573+.019*k,-5.511,1.156))
        m.line([c+Y*(.048*cos(t))+Z*(.062*sin(t)) for t in wheel(15)],.009,'Flax',5,True)

def deadeyes(wood,lanyard,p,end,u):
    # Paired round pieces with a taut lanyard reeved back and forth.
    # Staggered dark recesses for the three through-holes in each face.
    side=unit(u.cross(X))
    axle=unit(side.cross(u))
    bottom=p+u*.079
    for i,c in enumerate((bottom,end)):
        wood.line([c+axle*x for x in (-.033,-.029,-.021,-.009,0,.009,.021,.029,.033)],
                   [.05,.061,.063,.058,.054,.058,.063,.061,.05],'Deck',17)
        eye(lanyard,c,axle,.064,.0105,'Rope')
        for j in range(3):
            q=side*((j-1)*.029)+u*((-.013 if j==1 else .017)*(1-i*2))
            wood.rod(c+q-axle*.034,c+q+axle*.034,.012,'Pitch',10)
    for j in range(3):
        q=side*((j-1)*.029)
        d=(-.012 if j==1 else .018)
        first=bottom+q+u*d
        second=end+q-u*d
        lanyard.line([first-axle*.037,first+axle*.026,first+axle*.037+u*.009,
                      first+axle*.04+u*.02,second+axle*.04-u*.02,
                      second+axle*.037-u*.009,second+axle*.026,second-axle*.036],
                     .008,'Hemp',7)
        if j<2:
            d1=.018 if j==1 else -.012
            last=bottom+q+side*.029+u*d1
            lanyard.line([second-axle*.029,second-axle*.043-u*.02,
                          last-axle*.041+u*.02,last-axle*.031],.008,'Hemp',7)
    eye(lanyard,p+u*.018,side,.057,.012,'Rope')


# Stowage

# Load. Each short dunnage platform bears on two thwarts, leaving a
# walkway and the foot of the mast clear. Straps follow the loaded shape.
def dunnage():
    m=Mesh()
    for left,width,lo,hi in [(.012,1.146,THWARTS[3],THWARTS[4]),(-.97,1.32,THWARTS[0],THWARTS[1])]:
        n=7
        for j in range(n):
            x=left+(j+.5)*width/n
            if x<.244 and lo>-.5: x+=.046
            m.box((x,(lo+hi)*.5,.87),(width/n-.005,hi-lo+.138,.057),['Deck','Honey','Walnut'][j%3])
    for x,y,z,r,h,a in JARS:
        # chocks under the heels, a loose woven foot
        m.box((x,y,z+.026),(r*1.56,r*1.61,.049),'Walnut',M.Rotation(radians(a),3,'Z'))
    m.emit('Dunnage and chocks',bevel=.005)

def power(v,p):
    return math.copysign(abs(v)**p,v)

def sack(i):
    x,y,z,l,w,h,ang=SACKS[i]
    main=['Sack','Straw','Bone','Khaki','Sack','Sack'][i]
    cloth=Mesh()
    r=M.Rotation(radians(ang),3,'Z')
    # plenitude and flutes where the sacking has been seized round the neck
    compressed=i in (0,1,3,4)
    pinch=1 if compressed else .55
    start=V((x,y,z))
    def pnt(u,t,scale=1):
        fluted=ease((u-.74)/.259)
        radius=(max(.00001,1-abs(2*u-1)**4.5)**.354)*(1-.52*fluted)
        radius+=.122*fluted
        radius*=.971+.039*sin(3*t+.71*i+u*.6)+.032*sin(4*t-u*4+i)+.017*sin(11*u+i)
        radius+=(.038+.047*fluted)*sin(9*t+.47*i+sin(5*u))*fluted
        radius+=.018*sin(u*34+t*3+i)+.011*sin(u*57+4*t)
        # The material buckles towards the throat. Small radiating folds
        # survive the weight on top, fading away before mid-bag.
        gather=exp(-7.7*(1.-u))
        radius+=(.034*sin(6*t+5*u+i)+.041*cos(10*t-3*u))*gather
        radius+=.017*sin(t*4+u*52+1.45*cos(t*2-i))*exp(-4.9*u)
        radius*=scale
        b=w*.5*power(cos(t),.727)*radius
        height=power(sin(t),.643)*radius
        height=height*(1.15 if height<0 else 1.03)+.094*sin(u*4+i*.82)+.039*cos(t+i)
        # bottom flattens on a platform. The full top flattens beneath
        # another bag. The weight is carried in the middle.
        height=max(-1.044,min(1.036,height+.061*pinch*sin(pi*u)))
        if compressed:height=min(.97,height)
        c=(u-.5)*l+.015*cos(t*2+.4*i)+.021*sin(2*t+i)*exp(-u*10)
        p=start+r@V((c,b+.022*sin(pi*u*1.33+i),h*(.5+.5*height)))
        if i in (2,5):
            p.z-=.036*exp(-((p.y-y)/.122)**2)
            p.z+=.033*cos(i+1.2)*sin(pi*u*2)
        for px,lo,hi in LASHINGS:
            if lo<p.y<hi:
                a=p.x-px
                p.z-=.042*exp(-(a/.061)**2)*max(0.,height)
                p.z+=.012*sin(61*a+5*sin(3*t+i))*exp(-(a/.13)**2)*max(0.,height)
        return p
    angle_list=wheel(42)
    prev=None
    cuts=[0,.008,.02,.043,.092,.145,.185,.205,.224,.24,.257,.285,.322,.36,.403,
          .451,.506,.555,.614,.654,.67,.695,.714,.735,.756,.777,.806,.837,.86,.88,.895,.912,.93,.941,.96,.971,.98,.99,1.]
    for k,u in enumerate(cuts):
        row=[cloth.pt(pnt(u,t)) for t in angle_list]
        if prev:
            stripe=i in (1,2,3) and k in (8,10,21)
            band='Stripes' if i==2 else 'Straw'
            if i==3:band='Basket'
            cloth.link(prev,row,band if stripe else main)
        else:cloth.face(row[::-1],main)
        prev=row
    cloth.face(prev,main)
    for phi in (0,pi):
        cloth.line([pnt(u,phi,1.001) for u in cuts],.0045,'Flax',5)
    c=start+r@V((.5*l,0,h*.496))
    coil(cloth,c,r@X,.041,.046,3,'Rope',.036,.008,n=14)
    cloth.line([c+r@V(v) for v in [(.001,.032,.011),(.021,.039,.001),(.03,.067,-.043),
                 (.028,.083,-.103),(.032,.082,-.132)]],[.007,.008,.006,.005,.003],'Rope',6)
    cloud=[]
    for j in range(8):
        u=j/7
        row=[]
        for t in wheel(31):
            throat=.032+.029*u+.004*sin(t*6+u+i)
            rip=.011*u*sin(t*7+i-1.31*u+2*cos(3*t+u))+.007*u*cos(t*3-.6*i)
            reach=u*(.101+.018*sin(i+3*t)-.046*u*max(0,-sin(t)))
            bunch=V((reach+u*.009*sin(t*4),(.024*u*cos(i)+(throat+rip)*cos(t)+.013*u*sin(2*t+i)),
                    (throat+rip)*sin(t)*(1-.65*u)+.012*u*sin(4*t+i)-u*u*.086))
            row.append(c+r@bunch)
        cloud.append(row)
    cloth.rings(cloud,main,cap=False)
    cloth.line(cloud[-1],.0038,'Straw',5,closed=True)
    cloth.emit('Load %d • tied cotton'%i)
    return cloth.p

def hold_down(points):
    # Upper convex envelope over a slice, tied off under the dunnage.
    me=Mesh()
    for j,(x,a,b) in enumerate(LASHINGS):
        pts=[(p[1],p[2]) for p in points if abs(p[0]-x)<.037 and a<p[1]<b]
        pts=sorted([(a,.824),(b,.821)]+pts)
        hull=[]
        for y,z in pts:
            while len(hull)>1:
                u,v=hull[-1]; r,s=hull[-2]
                if (z-v)*(u-r)-(y-u)*(v-s)<0:break
                hull.pop()
            hull.append((y,z))
        # Roll the strap over bulges instead of a sharp chamfer.
        for k in range(2):
            smooth=[hull[0]]
            for one,two in zip(hull,hull[1:]):
                a0,b0=one
                a1,b1=two
                f=min(.25,.028/max(.0001,math.hypot(a1-a0,b1-b0)))
                smooth.extend([(interp(a0,a1,t),interp(b0,b1,t)) for t in (f,1-f)])
            hull=smooth+[hull[-1]]
        rows=[]
        for i,(y,z) in enumerate(hull):
            u,v=hull[max(i-1,0)]
            r,q=hull[min(i+1,len(hull)-1)]
            n=unit((0,v-q,r-u))
            c=V((x,y,z))+n*.003
            rows.append([c+X*dx+n*dz for dx,dz in [(-.025,-.005),(-.025,.005),(.026,.005),(.026,-.005)]])
        me.rings(rows,'Basket' if j==1 else 'Khaki',False)
        for offset in (-.016,.016):me.line([(r[1]+r[2])*.5+X*offset for r in rows],.003,'Honey',4)
    me.emit('Cargo lashing')

def jars():
    jugs=Mesh()
    for ind,(x,y,z,r,h,ang) in enumerate(JARS):
        p=V((x,y,z+.042))
        st=[(0,.46),(.029,.54),(.12,.63),(.23,.832),(.34,.956),(.456,1),
            (.551,.963),(.61,.915),(.65,.86),(.662,.848),(.71,.766),(.724,.726),
            (.766,.635),(.793,.519),(.846,.37),(.879,.314),(.947,.31),(.953,.382),
            (.965,.406),(.996,.392),(1,.318),(.969,.258),(.884,.262),(.76,.508),(.61,.82),(.24,.635)]
        main=['Pot','Clay','Rim','Clay'][ind]
        angles=wheel(28)
        prev=None
        for j,(u,q) in enumerate(st):
            row=[]
            for t in angles:
                zz=u*h+.002*sin(5*t+2*ind)
                radius=r*q*(1+.014*cos(t*2-ind)+.018*cos(t+5*u+ind))
                if j in (18,19,20,21) and ind in (0,3):
                    dent=exp(-((t-(.42 if not ind else 5.64))/.146)**2)
                    zz-=.027*dent; radius-=.009*dent
                row.append(jugs.pt(p+xy(t)*radius+Z*zz))
            if prev:
                mat=main
                if j in (9,11) and ind!=2:mat='Rim' if ind==0 else 'Slip'
                if j>21:mat='Pot'
                jugs.link(prev,row,mat)
            else:jugs.face(row[::-1],main)
            prev=row
        jugs.face(prev,'Bark')
        for sign in (-1,1):
            ax=xy(radians(ang))*sign
            handle=base.spline([(i,*v) for i,v in enumerate([
                (.24,.886,.024),(.43,.897,.019),(.67,.875,.016),
                (.82,.808,.016),(.83,.713,.018),(.73,.68,.027)])])
            radius=[]; pts=[]
            for k in range(16):
                d,ht,w=handle(k/3)
                radius.append(w)
                pts.append(p+ax*(r*d)+Z*(h*ht))
            jugs.line(pts,radius,main)
        coil(jugs,p+.052*Z,Z,.661*r,.052,3,'Hemp',wire=.012,n=16)
        if ind in (1,2):
            jugs.rod(p+Z*(.91*h),p+Z*(h+.025),[.043,.052],'Bark')
            if ind==2: stopper(jugs,p+Z*(h+.025),r)
        if ind==3: carrier(jugs,p,r,h,ang,st)
    jugs.emit('Water jars')

def rope_piles():
    m=Mesh()
    for k,(x,y,z,r,rot) in enumerate(COILS):
        # Loose coils cinched on the inside edge.
        c=V((x,y,z+.016))
        u=xy(radians(rot)); v=Z.cross(u)
        pts=[]
        loops=5 if k==0 else 4
        for j in range(loops*33+1):
            q=j/33; t=q*TAU
            rad=r*(.913+.079*cos(3*t+.46*q)+.051*cos(5*t+.57*k))
            a=rad*cos(t)+.008*q
            b=.74*rad*sin(t)+.018*sin(.6*q+.716*k)
            pts.append(c+u*a+v*b+Z*(.028*q+.005*sin(2*t+q)))
        m.line(pts,.017 if k==0 else .014,'Flax' if k==2 else 'Hemp',6)
        station=16
        grip=[pts[j*33+station] for j in range(loops)]
        center=interp(grip[0],grip[-1],.5)
        h=(grip[-1]-grip[0]).length*.5
        for j in range(3):
            offset=.014*(j-1)
            m.line([center+v*offset+u*(cos(t)*.026)+Z*(sin(t)*(h+.019)) for t in wheel(15)],
                   .0076,'Flax' if k!=2 else 'Rope',5,True)
        # The running ends fall onto the timber without cutting the corner
        # of a thwart. One loose tail actually hangs over its forward edge.
        if k==2:
            tail=[pts[-1],c+V((.261,-.044,.083)),c+V((.246,.047,.031)),
                  c+V((.247,.122,.002)),c+V((.232,.156,-.014)),c+V((.213,.17,-.049)),
                  c+V((.194,.176,-.212)),c+V((.16,.181,-.266))]
        else:
            turn=.16 if k==1 else -.205
            tail=[pts[-1],pts[-1]+v*turn*.31,c+u*r*1.26+v*turn*.68+Z*.011,
                  c+u*r*1.32+v*turn,c+u*r*1.03+v*(turn*1.49),c+u*.051+v*(turn*1.716)]
        m.line(tail,.014,'Hemp',7)
    m.emit('Spare line')

def cargo():
    dunnage()
    pts=[]
    for i in range(N_SACKS):pts.extend(sack(i))
    hold_down(pts)
    jars()
    rope_piles()
    rail_cloth()

def rail_cloth():
    """A folded wiping cloth drying across the working rail. Warp stripes
    continue unbroken around the timber. The loose weft lifts in small gusts."""
    # Cross section over gunwale at rail datum, supported above the
    # rubbing band. More vertices where the cloth turns the corner.
    def band(k):
        if k in (0,1,67,68,69,70,71):return 'Russet'
        if k in (5,20,25,41,44,61,65):return 'Limewash'
        if 9<=k<=14 or 30<=k<=36 or 50<=k<=57:return 'Unbleached'
        if k in (8,15,29,37,49,58):return 'Apricot'
        if k in (3,4,22,23,42,43,63,64):return 'Basket'
        return 'Madder'
    h=[(-.292,-.054),(-.266,-.051),(-.231,-.046),(-.192,-.036),
       (-.156,-.019),(-.128,.004),(-.116,.025),(-.104,.033),
       (-.086,.038),(-.068,.038),(-.033,.037),(-.003,.037),
       (.021,.035),(.043,.031),(.053,.025),(.058,.017),(.061,.007),
       (.062,-.018),(.062,-.063),(.066,-.084),(.067,-.116),(.066,-.14),
       (.065,-.167),(.062,-.196)]
    for t in range(1,17):h.append((.062+t*.001,-.196-.318*t/16))
    cloth=Mesh()
    prev=None
    fringe=random.Random(SEED+2801)
    for k in range(73):
        u=k/72
        a=u*2-1
        phase=TAU*u+.042*cos(23*u)
        warp=sin(4*phase+.4)+.46*cos(7*phase-.37)+.33*sin(8*phase+2.75)
        d=.5*RAIL_CLOTH_W*a+.009*sin(22*u)
        row=[]
        for j,(x,z) in enumerate(h):
            out=ease((j-11)/10)
            free=ease((j-21)/21)
            drop=ease((j-14)/10)
            folds=warp+.34*sin(4*phase-9*z)+.17*cos(8*phase-17*z)
            # Turn in at the top, rounded pressed creases down the side.
            y=RAIL_CLOTH_Y+d+.061*z+.019*cos(u*8+12*z)*drop-.026*free*a
            t=(y-STERN)/L
            p=hullpt(t,1)
            crown=.0034*sin(19*t)+.0031*cos(47*t+.198)+.0019*sin(113*t+1)
            p.z+=z+crown
            p.x+=x
            p.z+=(1-out)*(.008+.005*folds+.002*sin(11*phase+7*z))
            p.x+=out*(.011+.008*folds)+free*(.031+.027*folds+.023*sin(2*phase+6*z))
            p.z+=drop*(.016+.008*warp)+free*(.032*a+.014*sin(7.1*u+.6)+.011*cos(13*u))
            p.z+=.006*free**3*cos(13*phase)
            if 6<=j<=13:p.z=max(p.z,sheer(t)+crown+.0332)
            if j>13 and j<26:p.x=max(p.x,beam(t)+.059)
            if j<6:p.z=max(.849+max(0,(.85-p.z)*.38),p.z)
            row.append(cloth.pt(p))
        if prev:
            for j in range(1,len(row)):
                mat=band(k-1)
                if j==len(row)-2: mat='Straw' if mat=='Unbleached' else 'Russet'
                cloth.face([prev[j-1],prev[j],row[j],row[j-1]],mat)
        prev=row
        if k%2==0 and fringe.random()>.089:
            p=V(cloth.p[row[-1]])
            tip=p+V((fringe.uniform(-.013,.017),fringe.uniform(-.016,.022),fringe.uniform(-.063,-.022)))
            cloth.line([p,interp(p,tip,.32)-X*.006,tip],[.0043,.0035,.0012],band(k),4)
    ob=cloth.emit('Striped towel • over rail')
    pts=np.array(cloth.p)
    x,y,z=pts.T
    f=np.clip((.706-z)/.298,0,1)**2
    a=(y-RAIL_CLOTH_Y)*4.63
    lift=f*(.028+.023*np.sin(1.6*a+7*z))
    v1=np.stack((lift,.030*f,.12*lift),axis=1)
    v2=np.stack((.025*f*np.cos(a*3.83+5*z),.014*f*np.sin(a*3.9),.012*f*np.sin(7*z-a)),axis=1)
    shape(ob,'Loose selvage',v1,list(light_wind(6)))
    shape(ob,'Flute',v2,list(light_wind(7)))

def stopper(me,c,r):
    # A scrap drawn down around a wooden plug and caught with twine.
    rows=[]
    for i,(dz,q) in enumerate([(.003,.10),(.001,.32),(-.018,.41),(-.036,.445),
                                 (-.056,.42),(-.063,.393),(-.08,.489),(-.119,.579)]):
        pts=[]
        for t in wheel(32):
            a=q*r+(.004*sin(8*t-i*.24)+.009*cos(7*t+.317))*i/9
            pts.append(c+xy(t)*a+Z*(dz+.003*sin(17*t+i)+.017*sin(3*t-.69)*(i/7)**6))
        rows.append(pts[::-1])
    me.rings(rows,'Khaki',True,False)
    coil(me,c-.062*Z,Z,.066,.014,2,'Rope',wire=.0046,n=19)

def carrier(me,p,r,h,ang,profile):
    # The helix around each side interlocks to form a carrying net.
    # Stations interpolate the potter's profile, including the thumb dents.
    xp,fp=zip(*profile[:17])
    def woven(a,u,lift=.007):
        q=np.interp(u,xp,fp)
        rad=r*q*(1+.014*cos(2*a-3)+.018*cos(a+5*u+3))
        return p+Z*(h*u+.002*sin(5*a+6))+xy(a)*(rad+lift)
    turn=radians(ang)
    rates=[.082,.227,.405,.568,.727]
    for ring in (rates[0],rates[-1]):
        for j in (-1,1):
            me.line([woven(t,ring+.011*j,.008) for t in wheel(36)],.008,
                      'Hemp' if j<0 else 'Flax',6,True)
    for loop in range(6):
        for direction in (-1,1):
            pts=[]
            for j,(low,high) in enumerate(zip(rates,rates[1:])):
                for d in range(5):
                    u=d/5
                    t=(u+j)*direction*pi/6+turn+loop*pi/3
                    pts.append(woven(t,interp(low,high,u),.009+direction*.003*cos(TAU*u)))
                t=(j+1)*direction*pi/6+turn+loop*pi/3
                if direction<0 and j<3:
                    me.ball(woven(t,high,.008),(.010,.010,.013),'Hemp',6,4)
            pts.append(woven(t,rates[-1]))
            me.line(pts,.0063,'Hemp' if loop%2 else 'Flax',5)
    # Seize below the neck on the two sides clear of the handles.
    coil(me,p+Z*(.921*h),Z,.319*r,.024,2,'Rope',wire=.007,n=20)
    for s in (-1,1):
        t=turn+pi/2*s
        for j in (-1,1):
            me.line([woven(t+pi/6*j,rates[-1]),woven(t+.31*j,.789,.012),
                     woven(t+.16*j,.852,.019),woven(t,.911,.006)],.0075,'Hemp',6)


# Steering and gripping hands

# Steering oar. Fixed fork and gasket take the weight. The 3.51 m shaft
# and blade, gripping palms and fingers turn together over this bearing.
def gesture(i):
    seqs=[((445,-.38),(465,.33),(479,.08),(489,-.57),(494,-.32),
           (500,.94),(505,.74),(512,.25),(519,-.45),(530,.26)),
          ((440,.54),(471,-.64),(493,.56),(500,.41),(516,-.69),(539,.53)),
          ((441,-.61),(461,.44),(483,-.42),(503,.73),(522,.13),(543,-.66)),
          ((440,.54),(464,-.51),(485,.68),(499,-.55),(509,-.15),(521,.65),(545,-.38))]
    rr=random.Random(SEED+300+i)
    seq=[(f,rr.uniform(-.65,.65)) for f in range(-35,425,29)]+list(seqs[i])
    seq+=[(f,rr.uniform(-.67,.67)) for f in range(566,752,31)]
    spl=base.spline(seq)
    samples=range(-2,base.FRAMES+6,2)
    if i==0:
        samples=sorted(set(range(-2,base.FRAMES+6))|{k/2 for k in range(970,1051)})
    return [(f,max(-1,min(1,spl(f)[0]))) for f in samples]

def turn_sweep(p,t): return PIN+M.Rotation(t*PIN_ARC,3,'Z')@(V(p)-PIN)

def tiller():
    global rudder
    rudder=obj('Helm_In the rowlock',None,root,PIN)
    for f,t in gesture(0):
        rudder.rotation_euler.z=PIN_ARC*t
        rudder.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
    import craft
    for fc in craft.curves(rudder):
        for key in fc.keyframe_points:key.interpolation='LINEAR'
    mount=Mesh()
    # mortised transom crosspiece and two lashed cheek pieces
    mount.box((.872,PIN.y,1.019),(.813,.141,.089),'Gunwale')
    mount.box((1.021,PIN.y,.865),(.089,.137,.53),'Bark')
    # Chocks below the projecting end carry the lateral thrust.
    mount.rings([[(x,y,z) for x,z in ((.976,1.014),(1.254,1.014),(1.201,.968),(.976,.826))]
                 for y in (PIN.y-.046,PIN.y+.046)],'Gunwale',False)
    mount.box((.543,PIN.y,.828),(.123,.115,.411),'Bark')
    mount.grain(X)
    for sign in (-1,1):
        start=len(mount.p)
        tx=PIN.x+sign*.086
        mount.box((tx,PIN.y+.007,1.155),(.049,.126,.259),'Worn teak')
        mount.grain(Z,start,.27*sign)
    # Each side of the fork has a separate rope stop. The crown runs
    # over and clear of the moving shaft with a fall to bind the crosspiece.
    pin=PIN+Y*.046-Z*.0668
    mount.rod(pin-X*.126,pin+X*.126,.024,'Honey',16)
    for s in (-1,1):
        peg=pin+X*.127*s
        mount.rod(peg-X*.013,peg+X*.013,.016,'Tar')
    for x in (.528,.994):
        mount.rod((x,PIN.y,1.022),(x,PIN.y,1.071),.015,'Pitch',9)
    mount.emit('Helm_Fork and crossbeam',uv=True,bevel=.006)
    keeper=Mesh()
    for j in range(3):
        c=PIN+Y*((j-1)*.024)
        pts=[c+V((x,0,z)) for x,z in
             ((-.081,-.218),(-.104,-.2),(-.122,-.122),(-.12,.087),
              (-.106,.112),(-.069,.113),(0,.097),(.069,.112),(.101,.115),
              (.119,.097),(.12,-.124),(.121,-.183),(.103,-.21),(.059,-.219))]
        keeper.line(pts,.0105,'Hemp' if j else 'Rope',7,True)
    for s in (-1,1):
        x=PIN.x+s*.086
        c=V((x,PIN.y+.005,1.221))
        stop=[]
        for k in range(43):
            t=TAU*k/14
            # Flat across the insides of the fork so the blade can turn.
            dx=.014*s+.032*power(cos(t),.49)
            stop.append(c+V((dx,.073*power(sin(t),.456),.0435*(k/42-.5))))
        keeper.line(stop,.007,'Flax',6)
    # Frapped end of the rope stop, pulled round the near cleat.
    # The two short tails have different lengths and catch the sun.
    side=PIN+X*.124
    loop=[side+V((x,y,z)) for x,y,z in (
        (-.015,.048,.048),(.006,.074,.063),(.018,.092,.055),
        (.022,.09,.021),(.015,.066,.004),(.002,.03,.004),
        (.006,.016,.036),(.026,.038,.061),(.034,.076,.048),
        (.026,.091,.004),(.023,.083,-.067),(.022,.09,-.095),
        (.035,.116,-.161),(.034,.106,-.216),(.029,.088,-.294))]
    keeper.line(loop,.013,'Flax',8)
    keeper.line([side+V(q) for q in
        ((.013,.019,.026),(.02,.073,.044),(.032,.068,.006),
         (.023,.047,-.032),(.025,.036,-.108),(.025,.049,-.137))],
         [.011,.013,.013,.012,.009,.006],'Hemp',7)
    for strand in range(4):
        end=loop[-1]
        keeper.line([end+V((.004*strand,-.004*strand,0)),
                     end+V((.005*strand,.009-.007*strand,-.027)),
                     end+V((.006*strand,.021-.014*strand,-.062+.007*strand))],
                    [.005,.004,.002],'Flax',5)
    keeper.emit('Helm_Gasket')
    oar=Mesh()
    # Round the stop and lead into a single polished grip. No second
    # surface through the palms. A short band of raw timber before the
    # binding records the hand travelling down the loom in harder wind.
    oar.line([HANDLE+t*SHAFT for t in (-.013,-.009,-.002,.011,.026,.037,.044,.046,.545,.579,.61)],
             [.018,.028,.039,.043,.041,.034,.031,.030,.030,.031,.034],'Polish',20)
    oar.line([HANDLE+t*SHAFT for t in (.605,.635,.69,.79,1.3,1.51,2.57,3.08,3.54,4.31)],
             [.033,.035,.036,.045,.053,.05,.056,.052,.049,.034],'Worn teak',16)
    oar.line([HANDLE+t*SHAFT for t in (.58,.588,.593,.648,.656)],[.031,.034,.035,.037,.035],'Honey',16)
    oar.grain(SHAFT)
    # Two scars parallel to the loom at the bearing. The near end
    # remains tarred. The outer one is light, freshly stripped ash.
    across=unit(X-SHAFT*X.dot(SHAFT))
    upward=unit(SHAFT.cross(across))
    for k in range(2):
        pts=[]
        for h in range(16):
            u=h/15
            t=1.64+u*(.411+.114*k)
            angle=.24+.47*k+.041*sin(7*u+k)
            radius=.051+.004*u
            pts.append(HANDLE+SHAFT*t+radius*(across*cos(angle)+upward*sin(angle)))
        oar.line(pts,[.001+.0046*sin(pi*k/15)**.76 for k in range(16)],
                 'Honey' if not k else 'Bone',5)
    # Leather sacrificial sleeve, seam stitched on the upper face.
    along=unit(SHAFT.cross(X))
    oar.line([PIN+SHAFT*q for q in (-.13,-.124,.116,.123)],
             [.054,.058,.058,.054],'Leather',16)
    for j in range(11):
        c=PIN+SHAFT*(-.11+j*.021)+along*.058
        oar.rod(c-X*.012,c+X*.012+SHAFT*.006,.0026,'Flax',5)
    coil(oar,HANDLE+.705*SHAFT,SHAFT,.04,.088,6,'Flax',wire=.008)
    coil(oar,PIN+.22*SHAFT,SHAFT,.052,.095,6,'Rope',wire=.009)
    # The loom has a tarred lashing above the spade and an exposed
    # polished crown where it runs on the fork. Leave the wood in use
    # lighter than the tarred hull it has to read across.
    coil(oar,HANDLE+SHAFT*2.295,SHAFT,.056,.092,5,'Hemp',wire=.010,n=13)
    coil(oar,HANDLE+SHAFT*2.362,SHAFT,.057,.031,2,'Pitch',wire=.009,n=13)
    oar.emit('Helm_Worn steering oar',rudder,-PIN,uv=True)

    # Four feathered boards fastened to a tapered central spine. One
    # replaced strip and a brass shoe. Water level passes through BLADE.
    blade=Mesh()
    n=unit(X-SHAFT*SHAFT.x); up=unit(SHAFT.cross(n))
    # Distance along the loom, free edge, belly, thickness at the seam.
    sections=((-1.066,.032,-.026,.021),(-.998,.046,-.045,.025),
              (-.944,.068,-.086,.029),(-.898,.071,-.121,.032),
              (-.811,.111,-.186,.033),(-.762,.121,-.205,.033),
              (-.643,.136,-.229,.032),(-.627,.127,-.232,.031),
              (-.603,.138,-.236,.031),(-.548,.139,-.248,.031),
              (-.401,.147,-.263,.031),(-.31,.149,-.265,.03),
              (-.287,.141,-.267,.03),(-.257,.151,-.271,.03),
              (-.207,.151,-.277,.031),(.043,.163,-.301,.033),
              (.18,.163,-.306,.033),(.466,.152,-.302,.03),
              (.666,.139,-.296,.026),(.791,.115,-.267,.024),
              (.848,.09,-.203,.023),(.925,.011,-.131,.021))
    for j,(t0,t1) in enumerate(zip((0,.244,.497,.738),(.244,.497,.738,1))):
        start=len(blade.p)
        rows=[]
        for d,h,l,w in sections:
            center=BLADE+SHAFT*d
            a,b=interp(l,h,t0),interp(l,h,t1)
            w+=(.0014 if j==3 else .0007*cos(d*14+j))
            bevel=min(.006,(b-a)*.18)
            # n cross up points down the loom. Mitred rubs leave a
            # dark recessed line between individual boards.
            rows.append([center+up*z+n*x for x,z in
                         ((-w+.004,a),(w-.005,a),(w,a+bevel),(w,b-bevel),
                          (w-.007,b),(-w+.005,b),(-w,b-bevel),(-w,a+bevel))])
        blade.rings(rows,'Ash blade' if j==3 else 'Strakes',False)
        blade.grain(SHAFT,start,.315*j)
    # Wedges holding the blade through the banks of the through-bolts.
    # The outboard batten ends at a bevel, clear of the submerged edge.
    start=len(blade.p)
    rows=[]
    for p,d,w in ((-.82,.167,.025),(-.784,.195,.044),(-.738,.194,.046),
                  (-.678,.193,.041),(-.649,.177,.031)):
        center=BLADE+SHAFT*p
        rows.append([center+up*z+n*x for x,z in
                     ((.023,-d),(.043,-d),(.054,-d+.031),(.065,-.043),
                      (.066,.046),(.051,.081),(.038,.096),(.023,.096))])
    blade.rings(rows,'Worn teak',False)
    blade.grain(up,start,.412)
    for pos,z,span in ((-.735,-.123,.071),(-.735,.019,.078),(-.39,.009,.067),(.45,-.009,.068)):
        c=BLADE+SHAFT*pos+up*z
        blade.rod(c-n*.048,c+n*span,.0155,'Pitch',10)
        blade.rod(c+n*(span-.007),c+n*(span-.002),.022,'Leather',10)
    # Thin sacrificial plate along the hard upper shoulder. Stagger the
    # broken edge. Its outer end is stained darker as it enters the water.
    for i,(a,b) in enumerate(((3,7),(8,12),(13,15))):
        rows=[]
        for d,h,l,w in sections[a:b+1]:
            c=BLADE+SHAFT*d+up*h
            w+=.005
            rows.append([c+n*x+up*z for x,z in
                         ((-w,-.012),(w,-.024-.014*sin(d*34)),(w,.003),
                          (w-.008,.009),(-w+.006,.009),(-w,.004))])
        blade.rings(rows,'Ferrule' if i<2 else 'Pitch',False)
    paddle=blade.emit('Helm_Immersed blade',rudder,-PIN,uv=True)
    point_data(paddle,'In use',np.ones(len(blade.p)))

def grip_info(i,j):
    if i==0:
        p=HANDLE+SHAFT*REIS_GRIPS[j]
        axis=SHAFT
        toward=V((-.785,-.454,.44) if j else (.132,-.865,.455))
        radius=.030
    else:
        p=LINE_HAND
        axis=unit(LINE_BIT-LINE_HAND)
        toward=-Y-.94*Z
        radius=.014
    return p,axis,unit(toward),radius

def sweep_grip(j):
    """Power grip on the stave. Integrate the heel of the hand into a
    broad, bent palm, and lay each finger pad on its working radius. The
    wrist is the skin intersection with the solved forearm. Everything
    distally from here rides the rowlock, so contact survives subframes.
    """
    m=Mesh()
    c,axis,toward,r=grip_info(0,j)
    inside=unit(toward-axis*toward.dot(axis))
    forward=inside.cross(axis)
    across=axis if j else -axis
    wrist=c+toward*(r+.069)
    def radial(a): return inside*cos(a)+forward*sin(a)
    def seat(p):
        # The handle is a 60 mm cylinder. Allow 0.8 mm of flattening
        # against the wood, even on the undersides of the knuckles.
        q=across.dot(p-c)*across
        v=p-c-q
        if v.length<r-.0008: return c+q+unit(v)*(r-.0008)
        return p
    def tube(path,radii,part,n=10):
        dirs=[unit(path[min(k+1,len(path)-1)]-path[max(k-1,0)]) for k in range(len(path))]
        secs=[]
        for p,d,rad in zip(path,dirs,radii):
            u=unit(across-across.dot(d)*d)
            v=d.cross(u)
            secs.append([seat(p+rad*(u*cos(a)+v*sin(a))) for a in wheel(n)])
        m.rings(secs,part)
    # A flat heel with the root of the thumb fleshed out. The knuckles
    # arc around the shaft, with the fifth set lower than the first two.
    rows=[]
    for v,offset,width,height,bow in ((-.13,.044,.031,.026,0.),(.0,.04,.038,.031,0.),
                                      (.26,.032,.041,.028,.10),(.61,.024,.047,.023,.33),
                                      (.82,.019,.048,.019,.63),(1.,.013,.044,.014,.89)):
        palm=[]
        for a in wheel(16):
            k=cos(a)
            normal=radial(bow-.125*k*v)
            q=c+normal*(r+offset+height*power(sin(a),.81))+across*(k*width)
            v0=wrist+toward*(-v*.087)+across*(k*width)+inside*(height*sin(a))
            palm.append(seat(interp(v0,q,ease((v+.03)/.82))))
        rows.append(palm)
    # Reverse circular order as needed for the opposite hand.
    if (rows[0][1]-rows[0][0]).cross(rows[1][0]-rows[0][0]).dot(rows[0][0]-wrist)<0:
        rows=[row[::-1] for row in rows]
    m.rings(rows,'Palm')
    m.ball(wrist,(.031,.034,.032),'Palm',12,7)
    # MCP, PIP and DIP each have a broader turning point. Unequal rows
    # and slight fanning leave daylight between fingers seen edge-on.
    for digit,(span,rr,arc) in enumerate(((.032,.0108,1.87),(.010,.0114,2.09),(-.012,.0104,1.96),(-.032,.0096,1.50))):
        path=[]; radii=[]
        a0=.814+.093*digit
        for k,(u,mul) in enumerate(((-.13,1.25),(.006,1.36),(.125,1.22),(.34,1.06),(.413,1.1),
                                     (.486,1.14),(.606,1),(.716,.95),(.778,1.01),(.876,.94),
                                     (.951,.875),(1.,.735),(1.054,.412),(1.074,.18))):
            a=a0+arc*u
            center=radial(a)
            # Interface lands just inside the pad. Nail bed stays clear.
            h=r+rr*mul-(.00145 if u>.30 else .00056)
            if u>=.951: h+=.008*(u-.951)/.123
            path.append(c+center*h+across*(span+.0019*sin(4*u+digit*1.4)))
            radii.append(rr*mul)
        tube(path,radii,'Palm',9)
        a=a0+arc*.927
        n=radial(a)
        mat=M((across,n.cross(across),n)).transposed()
        m.ball(interp(path[9],path[10],.7)+n*(rr*.88),(.0069,.0068,.00147),'Nail',7,4,mat)
    # Thumb starts from the thenar mound. Its tip opposes the forefinger
    # on the other side of the oar. Leave a web between the two roots.
    data=((.26,.037,.018,.015),(.04,.041,.017,.023),(-.26,.049,.015,.021),
          (-.54,.054,.014,.017),(-.89,.055,.014,.015),(-1.19,.053,.013,.0143),
          (-1.46,.051,.011,.012),(-1.7,.044,.009,.011),(-1.91,.038,.009,.011),
          (-2.05,.035,.009,.007),(-2.13,.034,.009,.004))
    path=[c+radial(a)*(r+d)+across*b for a,b,d,h in data]
    tube(path,[h for a,b,d,h in data],'Palm',10)
    n=radial(-1.86)
    m.ball(path[8]+n*.0106,(.0073,.008,.0015),'Nail',8,4,M((across,n.cross(across),n)).transposed())
    m.emit('Helm_Grip.'+('L' if j else 'R'),rudder,-PIN)
    return wrist


def hand_on_shaft(i,j):
    """The palm and four bent fingers wind from the inboard side of the
    handle to its outboard face. Thumb comes around the other way."""
    if i==0:return sweep_grip(j)
    skin=FLESH[i]
    m=Mesh()
    c,axis,toward,r=grip_info(i,j)
    inside=unit(toward-axis*toward.dot(axis))
    high=inside.cross(axis)
    if high.x<0:high.negate()
    across=axis if j else -axis
    wrist=c+toward*(r+.069)
    m.ball(wrist,(.032,.033,.033),skin,13,8)
    m.line([wrist,c+inside*(r+.031),c+inside*(r+.012)+high*.007],
           [.032,.034,.031],skin,12)
    m.ball(c+inside*(r+.014)+high*.01,(.043,.023,.039),skin,12,8,M((axis,inside,high)).transposed())
    # index, middle, ring, little • small changes in roll leave gaps
    for digit,(span,rr,reach) in enumerate(((.029,.0106,1.),(.009,.011,1.06),(-.012,.0104,.98),(-.032,.0091,.84))):
        samples=[]
        for k in range(11):
            t=k/10
            a=.73+4.17*reach*t+.11*digit
            length=r+rr*(.98+.16*sin(t*9.6)**2)-.0008
            normal=inside*cos(a)+high*sin(a)
            samples.append(c+normal*length+across*(span+.0032*sin(4*t+digit*1.4)))
        m.line(samples,[rr*x for x in (1.23,1.29,1.1,1.1,1,1.1,.93,.89,.91,.8,.45)],skin,7)
    c+=across*.029
    m.ball(c+inside*(r+.012)-high*.017,(.021,.026,.024),skin,10,6)
    m.line([c+inside*(r+.012)-high*.012,c+inside*r-high*.028+across*.014,
            c+inside*.009-high*(r+.012)+across*.016,c-inside*.018-high*(r+.006)+across*.008,
            c-inside*(r+.002)-high*.019],[.021,.017,.014,.012,.007],skin,8)
    m.emit('Tender_Grip.R')
    return wrist


# Clothing, faces and performance

# Working crew at 1.65–1.76 m. Right and forward in each figure's frame.
def facing(angle):
    f=xy(radians(angle))
    return f.cross(Z),f

def oval(m,profile,mat,nu=20,theta=0,fn=None):
    def ring(z,rx,ry,y=0,x=0):
        return [(x+rx*cos(t+theta),y+ry*sin(t+theta),z) if fn is None
                else fn(t+theta,z,rx,ry,y,x) for t in wheel(nu)]
    m.rings([ring(*row) for row in profile],mat)

def visage(i):
    """Neck pivot origin, looking along +Y."""
    m=Mesh()
    skin=FLESH[i]
    beard=['Felt','Brow','Brow','Kohl'][i]
    widen=[.95,1.025,1.063,.978][i]
    def skull(theta,h,rx,ry,y,x):
        # Canthi set into cheek plane and brow ridge.
        f=sin(theta); b=cos(theta)
        t=rx*widen*b
        inset=exp(-((abs(t)-.031)/.018)**2-((h-.146)/.013)**2)
        return (t,y+ry*f-(.010*inset if f>0 else 0),h)
    oval(m,[(.026,.025,.025,.045),(.034,.043,.043,.043),(.054,.059,.068,.024),
            (.076,.067,.085,.005),(.094,.069,.092,-.001),(.108,.072,.094,-.003),(.121,.073,.094,-.005),
            (.133,.075,.097,-.006),(.139,.075,.095,-.006),(.144,.074,.094,-.006),
            (.15,.075,.097,-.006),(.157,.075,.099,-.006),
            (.168,.076,.102,-.006),(.193,.075,.098,-.009),(.219,.07,.088,-.009),
            (.247,.041,.051,-.007),(.255,.012,.014,-.01)],skin,32,fn=skull)
    nose=[1.08,.94,1,.91][i]
    oval(m,[(.095,.009,.009,.088),(.101,.019,.014,.095),(.108,.014,.018*nose,.099),
            (.115,.011,.017,.098),(.137,.008,.012,.09),(.159,.01,.009,.086)],skin,12)
    for s in (-1,1):
        m.ball((.014*s,.096,.102),(.009,.01,.007),skin,8,5)
        m.ball((.014*s,.105,.099),(.004,.004,.0025),'Brow',8,4)
        m.ball((.073*widen*s,-.008,.123),(.016,.018,.033),skin,9,6)
        m.ball((.084*widen*s,-.003,.124),(.005,.011,.018),'Umber',8,5)
        m.line([(.012*s,.09,.159),(.031*s,.086,.166),(.047*s,.075,.163),(.059*s,.059,.156)],
               [.0031,.005,.004,.0017],'Brow',6)
        eye=M.Rotation(-s*.332,3,'Z')
        # Narrow lids braced against the low sun. At shot size these
        # catch one short accent across the shadow of the socket.
        m.ball((.031*s,.075,.143),(.014,.006,.005),'Lids',10,5,eye)
        m.ball((.031*s,.081,.143),(.005,.002,.0043),'Kohl',9,5)
        m.line([(.018*s,.082,.141),(.024*s,.0825,.146),(.032*s,.081,.147),
                (.039*s,.078,.146),(.045*s,.073,.141)],
                [.001,.0027,.0028,.002,.0013],skin,6)
        m.line([(.019*s,.082,.141),(.031*s,.081,.139),(.043*s,.075,.142)],
                [.001,.002,.0015],skin,6)
    m.line([(-.024,.083,.073),(-.014,.089,.073),(0,.092,.072),(.019,.088,.073),(.023,.083,.074)],.0026,'Brow',5)
    m.line([(-.023,.083,.069),(0,.09,.068),(.021,.084,.069)],[.002,.005,.002],'Coffee',6)
    if i!=3:
        m.line([(-.032,.08,.069),(-.017,.092,.083),(0,.093,.086),(.022,.09,.081),(.031,.08,.072)],
               [.003,.009,.006,.009,.002],beard,7)
    if i in (0,2):
        long=.015 if i==0 else .033
        # Narrower through cheeks, full just under the chin.
        def chin(t,h,rx,ry,y,x):
            return (rx*cos(t),y+ry*sin(t),h+.031*(1-sin(t))+.002*sin(t*13))
        oval(m,[(.022-long,.028,.024,.051),(.037-long,.049,.05,.041),(.039,.059,.074,.021),
                (.055,.066,.074,.017),(.062,.066,.074,.013)],beard,18,fn=chin)
        for s in (-1,1):
            m.line([(.052*s,.039,.066),(.066*s,.02,.089),(.074*s,.009,.125),(.07*s,.003,.159)],
                    [.015,.014,.008,.009],beard,7)
    # Hairline higher in front.
    if i==1:
        # Small curls at temples and uneven taper above the nape.
        def hair(t,h,rx,ry,y,x):
            climb=clamp((.244-h)/.13)
            edge=.063*sin(t)+.009*cos(5*t+.21)+.007*sin(3*t)
            k=.0035*sin(t*16+h*92)*sin(t*6-h*31)+.002*sin(t*11+h*168)
            return ((rx+k)*cos(t),y+(ry+k)*sin(t),h+climb*edge+k)
        oval(m,[(.109,.069,.089,-.006),(.115,.074,.094,-.006),
                (.122,.081,.101,-.006),(.132,.083,.104,-.006),(.142,.081,.105,-.006),
                (.158,.084,.106,-.007),(.169,.085,.107,-.007),
                (.182,.086,.109,-.007),(.196,.084,.111,-.007),
                (.214,.079,.107,-.006),(.224,.077,.102,-.007),(.234,.073,.096,-.006),
                (.25,.058,.071,-.006),(.261,.038,.04,-.006),
                (.265,.023,.029,-.006)],beard,46,fn=hair)
    else: headcloth(m,i)
    return m

def captain_wrap(m):
    # A rounded skullcap showing above three broad, biased turns. Leave
    # a thin free edge to the wrap to light up over the shoulder.
    oval(m,[(.134,.069,.089,-.009),(.165,.083,.106,-.014),(.211,.084,.11,-.015),
            (.242,.081,.104,-.014),(.263,.068,.09,-.013),(.278,.038,.06,-.011),
            (.282,.019,.031,-.014)],'Bone',32,
         fn=lambda t,h,rx,ry,y,x:((rx+.003*sin(9*t+20*h))*cos(t),y+ry*sin(t),
                                  h+.038*sin(t)*clamp((.21-h)/.072)+.005*cos(t-.24)))
    # Each tucked edge runs into the next on the far temple.
    for j,(height,slope,thick,tilt) in enumerate(((.166,.025,.94,.039),(.196,-.041,1.02,.025),(.227,.028,.995,.012))):
        last=None
        for k,(dh,loft) in enumerate(((-.034,.74),(-.032,.94),(-.025,1.014),(-.019,1.028),
                                        (-.014,1.),(-.008,.985),(.001,1.024),(.009,1.02),(.021,.99),
                                        (.023,.957),(.026,.984),(.031,.961),(.038,.83))):
            ring=[]
            for t in wheel(34):
                h=height+dh+.009*sin(t*2+j*.96)+tilt*sin(t)+slope*cos(t-.38)
                h+=.004*cos(5*t+j+dh*37)
                b=(.0035*cos(7*t+j+dh*28)+.003*sin(4*t-j))+.009*exp(-((t-5.34)/.52)**2)
                rx=(.112*thick+b)*loft
                ry=(.129*thick+b)*loft
                z=h-.015*max(sin(t),0)**4*j/2
                ring.append(m.pt((rx*cos(t),-.016+ry*sin(t),z)))
            if last:
                m.link(last,ring,'Bone' if (j==0 and k<6 or k==5) else 'Ivory')
            last=ring
    # Tail passes under the binding at his ear, opens over the nape and
    # tips toward his right shoulder. Cloth flutters below the tucked end.
    m.loose_end=len(m.p)
    last=None
    for k in range(19):
        v=k/18
        w=.098+.071*v+.016*sin(v*pi)
        c=V((.063+.066*v,-.049+.019*sin(3.31*v)-.01*v,.166-.268*v))
        row=[]
        for a in range(17):
            u=a/16
            crease=.016*sin(10.38*u-.22*v+.31)+.006*sin(18*u+2*v)
            q=c+X*(.695*w*(u-.5))+Y*(crease+(.117+.023*v)*(u-.5))
            q.z-=.031*sin(pi*u+v)*v*v+.008*sin(v*8+u*3)
            row.append(m.pt(q))
        if last:m.link(last,row,'Hem light' if k!=17 else 'Bone',loop=False)
        last=row

def headcloth(m,i):
    # Wrapped unbleached cotton wound around a skullcap. One boatman has
    # a dyed cotton band. The ends are tucked differently on each.
    if i==0:
        captain_wrap(m)
        return
    a,b=('Fawn','Khaki') if i==2 else ('Dust','Bone')
    n=28
    scale=.90 if i==2 else .94
    oval(m,[(.13,.075,.101,-.009),(.176,.081,.104,-.013),(.219,.079,.105,-.014),
           (.24,.081,.101,-.014),
           (.258,.075,.094,-.015),(.274,.053,.064,-.016),(.277,.016,.022,-.018)],a,n,
         fn=lambda t,h,rx,ry,y,x:(rx*cos(t),y+ry*sin(t),h+max(.0,.191-h)*.78*sin(t)))
    # A biased turn about the brow. Small running pleats, tucked at nape.
    for j in range(5 if i!=2 else 3):
        slope=[-.029,.014,-.025,.023,.034][j]*(-.68)
        def fold(t,h,rx,ry,y,x):
            l=(.022*sin(t+.14*i)+slope*cos(t))*(1-.48*(j/4)**3)
            wob=.003*sin(7*t+2*j)+.0008*cos(9*t-4*j+51*h)
            return ((scale*rx+wob)*cos(t),-.009+(ry+wob)*sin(t),h+l+.005*sin(2*t+j+.22*i))
        h=.163+j*.019+(i==2)*.004
        profile=[(h-.019,.086,.097),(h-.012,.102,.122),(h-.009,.105,.124),
                 (h-.005,.104,.124), (h+.001,.101,.122),(h+.005,.102,.124),
                 (h+.013,.101,.122),(h+.022,.092,.107)]
        mat=b if j%3!=0 else a
        if i==2 and j==1: mat='Khaki'
        if i==3 and j in (1,2,4): mat='Ivory'
        oval(m,profile,mat,n,fn=fold)
    if i==3:
        m.loose_end=len(m.p)
        edge=None
        # Two lapped folds soften the profile against the light.
        for j in range(14):
            t=j/13
            c=V((.055+.064*t,-.078-.078*sin(pi*.86*t),.166-.237*t))
            strip=[]
            for k in range(11):
                u=k/10
                p=c+X*((u-.5)*(.087+.049*t))+Y*(.013*sin(12*u+4*t)+.009*cos(t*3+u*7)+.053*(u-.5))
                p.z-=.018*sin(pi*u+.67*t)*t*t
                strip.append(m.pt(p))
            if edge:m.link(edge,strip,'Hem light' if j!=12 else b,loop=False)
            edge=strip
        m.line([(.051,-.088,.148),(.082,-.104,.103),(.094,-.110,.058),
                (.093,-.114,.028),(.109,-.088,-.024)],[.028,.026,.024,.02,.011],b,10)

def head_pose(i,t,glance=(0.,0.)):
    pitch=radians([-4-6*t,-13+5*t,-9-9*t,16+5*t][i])
    yaw=radians([71-10*t,142+13*t,-40+9*t,66+10*t][i])
    roll=radians([-3+t*4,6,-7+3*t,4*t][i])
    yaw+=radians(glance[0]); pitch+=radians(glance[1])
    return M.Rotation(yaw-pi/2,3,'Z')@M.Rotation(pitch,3,'X')@M.Rotation(roll,3,'Y')

def crew_marks(i,t):
    """Ratios based on 1.72 m adult and 0.48 m seat depth. At a positive
    helm key his weight travels aft before the head turns."""
    x,y=base.CREW_STATIONS[i]
    if i==0:
        # Open his stance over the after foot. Pull aft with the body,
        # down through the near wrist. Let the far shoulder come forward.
        deck=V((x-.205,y-.301,.644))
        hip=deck+V((.011+.021*t,-.038-.021*t,.889-.023*t))
        sh=deck+V((.09+.035*t,-.022-.109*t,1.36-.064*t))
        angle=42-11*t
    elif i==3:
        deck=V((x-.063,y+.018,.52))
        hip=deck+V((0,.021*t,.936-.006*t))
        sh=deck+V((.025+.025*t,.066+.026*t,1.406+.012*t))
        angle=109-3*t
    else:
        angle=155+4*t if i==1 else -29-3*t
        deck=V((x,y+(-.216 if i==1 else .216),.844))
        r,f=facing(angle)
        hip=deck+Z*.112
        sh=hip+Z*(.461-t*.017)+f*(.16+t*.053)+r*.036*t
    r,f=facing(angle)
    neck=sh+Z*(.081 if i==3 else .051)+f*.047
    if i==3: neck-=Y*.046
    if i==0: neck+=Z*.033+Y*.014
    return deck,hip,sh,r,f,neck

def ankle(i,j,deck):
    s=1 if j==0 else -1
    if i==0: return deck+V((.137*s,-.284*s,0))
    return deck+V((.132*s,-.088*s,0))

def sole(m,pt,angle,skin):
    r,f=facing(angle)
    oval(m,[(0.,.047,.102,.049),(.012,.051,.117,.055),(.033,.047,.11,.047),(.065,.034,.052,.01),
            (.094,.032,.034,.0)],skin,10,fn=lambda a,h,rx,ry,y,x:pt+r*(rx*cos(a))+f*(y+ry*sin(a))+Z*h)
    for j in range(5):
        m.ball(pt+f*(.161-abs(.005*j))+r*(-.038+.018*j)+Z*.015,(.011,.021,.013),skin,6,4)

def thigh(i,j):
    # Feet under knees facing into the narrow space between the two seats.
    angle=-61 if i==2 else 128
    s=1 if j==0 else -1
    r,f=facing(angle)
    deck=crew_marks(i,0)[0]
    depth=.371+s*(.034 if i==2 else -.041)
    knee=deck+f*depth+r*(.176*s)+Z*(.118+s*.023)
    ankle=V((knee.x,knee.y,.52))+f*(.028*s)
    return ankle,knee

def sit(m,i,deck):
    # The folds descend together over both knees. In a section, the aft
    # hem climbs to the bench and the front turns over the kneecaps before
    # gathering back to the waist. Feet are independent and stay planted.
    angle=-61 if i==2 else 128
    side,face=facing(angle)
    skin=FLESH[i]
    for j in range(2):
        pt,knee=thigh(i,j)
        sole(m,pt,angle+(j*2-1)*16,skin)
        m.line([pt+Z*.059,pt+Z*.147,interp(pt,knee,.53)],[.033,.037,.049],skin,10)
    profile=[
    # back and front along seat, width, back and front height from seat
        (.274,.504,.263,-.198,-.204),(.272,.495,.261,-.183,-.193),
        (.274,.502,.263,-.144,-.164),(.267,.49,.257,-.106,-.118),
        (.245,.481,.254,-.051,-.067),(.231,.493,.257,-.018,-.014),
        (.212,.485,.262,.004,.018),(.184,.483,.264,.013,.036),
        (.115,.482,.263,.008,.061),(.054,.481,.262,-.001,.081),
        (-.065,.47,.26,-.002,.104),(-.138,.46,.258,-.004,.13),
        (-.162,.441,.251,.015,.163),(-.166,.42,.249,.057,.19),
        (-.168,.39,.246,.091,.206),(-.158,.37,.247,.119,.219),
        (-.151,.32,.244,.136,.212),(-.148,.281,.239,.165,.199),
        (-.142,.238,.216,.186,.196),(-.135,.184,.211,.201,.2),
        (-.123,.139,.18,.218,.226)]
    prev=None
    for j,(low,hi,width,rear,front) in enumerate(profile):
        row=[]
        for phi in wheel(38):
            ca=power(cos(phi),.74)
            sn=power(sin(phi),.588)
            q=sn*.5+.5
            arc=interp(low,hi,q)+(.033 if i==2 else -.036)*ca
            pleat=.013*sin(8*phi+.3*j+i)+.005*sin(phi*14+.8*j)
            rise=interp(rear,front,q)+.022*ca
            if j in range(8,13):
                rise=max(rise,-.005)
            if j in range(12,19):
                rise-=.054*exp(-(ca/.236)**2)*q
                rise+=.016*cos(3*phi+1.21*j+i)
            if j<7:rise+=.016*cos(3*phi-i)
            row.append(m.pt(deck+side*((width+pleat)*ca)+face*(arc+pleat*sn)+Z*rise))
        if prev:m.link(prev,row,CLOTHES[i] if j!=1 else ['','Felt','Fawn'][i])
        prev=row
    m.face(prev,CLOTHES[i])

def body(i,t,m):
    cloth=CLOTHES[i]; skin=FLESH[i]
    deck,hip,sh,r,f,neck=crew_marks(i,t)
    stand=i in (0,3)
    # Narrow pressed folds at waist and fuller at the hem. Cross-section
    # changes with weight shift rather than rotating a solid garment.
    if stand:
        for j in range(2):
            c=ankle(i,j,deck)
            sole(m,c,[38,68,0,94][i]+(j*2-1)*21,skin)
            m.line([c+Z*.051,c+Z*.107,c+Z*.165+f*.012,interp(c,deck,.28)+Z*.258+f*.029],[.035,.037,.041,.047],skin,11)
        v=ankle(i,0,deck)-deck
        v=v.normalized()
    row=[]
    if stand:
        for a in [0,.01,.04,.12,.19,.27,.34,.44,.50,.58,.63,.68,.73,.77,.795,.817,.835,.85,.86,.875,.891,.905,.918,.94,.962,.975,.99,1]:
            row.append((interp(deck+Z*.139,hip,a)+f*(.077*sin(pi*a)),
                        interp(.372 if not i else .31,.194,a),.204-.045*a,a))
    else:
        sit(m,i,deck)
    count=len(row)
    m.hem_start=len(m.p)
    nring=56 if i==0 else 36
    m.hem_end=m.hem_start+nring*count
    torso=[(.035,.203,.136),(.065,.196,.133),(.11,.187,.13),(.145,.182,.13),
        (.167,.181,.132),(.184,.177,.13),(.205,.17,.126),(.212,.174,.125),(.23,.17,.12),
        (.247,.184,.12),(.285,.188,.122),(.32,.204,.126),(.38,.217,.14),(.47,.219,.151),
        (.52,.226,.149),(.61,.23,.151),(.69,.226,.147),(.76,.232,.143),(.82,.241,.135),
        (.92,.251,.125),(.985,.248,.116),(1.04,.216,.106),(1.075,.169,.093),(1.11,.096,.077)]
    for a,w,h in torso:
        row.append((interp(hip,sh,a),w,h,a+1))
    rings=[]
    for j,(c,w,d,z) in enumerate(row):
        skirt=j<count and stand
        side=unit(interp(v,r,min(z*1.4,1))) if skirt else r
        front=Z.cross(side)
        section=[]
        for k,phi in enumerate(wheel(nring)):
            s=sin(phi); a=cos(phi)
            phase=phi+.187*sin(3*z+i+phi)+.084*sin(4*z+phi*3)
            wrinkle=.01*sin(9*phase+i)+.005*cos(14*phase-3*z)+.004*cos(5*phase-z*11)
            waist=exp(-((z-1.22)/.24)**2)
            if z>1:wrinkle*=1-.52*ease((z-1.32)/.85)
            if not stand and z<1:
                wrinkle+=.021*cos(7*phi-8*z)-.008*sin(phi+22*z)
            dz=(.013*sin(4*phi+i)+.036*sin(phi+i))*(1-z if z<1 else 0)
            dz+=.012*cos(3*phi+z*4)*waist+.014*cos(2*phi-12*z)*waist
            wrinkle+=.022*sin(32*z+1.4*a+1.1*sin(6*phi))*waist
            if z>1.7:
                dz+=.014*s+.012*a
                if i==0:dz-=a*.042*ease((z-1.6)/.42)
                if i==3:dz+=a*.057*ease((z-1.6)/.42)
            if z<.22 and stand:dz+=.029*a
            if .99<z<1.24 and not stand:dz+=.054*max(0,s)
            if i==0:
                # One knee bears his weight. Pull the long folds into a
                # gathered waist and push the cloth across that front knee.
                z0=min(1.,z)
                twist=phi+.152*sin(3*phi+z*2)+.29*(1-z0)+.096*t*z0
                pleat=.018*sin(7*twist+.3)+.009*sin(13*twist+z*.7)
                under=exp(-((z-.62)/.405)**2)
                wrinkle+=under*pleat
                if skirt:
                    # A pinched return between the knees. From the
                    # uphill side the same fold fans out at the hem.
                    bunch=phi-1.43+.72*(z-.57)-.115*t
                    ridge=exp(-((z-.58)/.39)**2)
                    wrinkle+=ridge*(.031*exp(-((bunch-.23)/.185)**2)
                                  -.064*exp(-(bunch/.214)**2)
                                  +.025*exp(-((bunch+.32)/.194)**2))
                    dz+=.025*ridge*cos(3*phi-3.25*z+t*.18)
                wrinkle+=.011*sin(8*twist+z*t)*exp(-((z-1.667)/.36)**2)
                wrinkle+=.014*exp(-((z-1.42)/.116)**2)*sin(23*z+3*a+2.7*s)
                dz+=.021*waist*(.6*s-a+.33*sin(phi*4))
                dz+=.024*exp(-((z-1.07)/.33)**2)*sin(phi-.39)
                wrinkle-=.021*exp(-((z-1.061)/.102)**2)
                wrinkle+=.011*exp(-((z-1.282)/.089)**2)
                dz-=.005*a*ease((z-1.67)/.38)
                if z>1.7:
                    # Round the shoulder from the collar into the seam.
                    dz-=.023*abs(a)**2*ease((z-1.72)/.29)
                    # Let the seam fall with the lowered, near shoulder.
                    dz-=.026*max(a,0)**3*ease((z-1.8)/.23)
                if z>1.0:
                    wrinkle*=.75
                if z>1.8:
                    wrinkle*=.62
                knee=.057*(.93-.15*t)*exp(-((z-.416)/.288)**2-((a+.784)/.53)**2)
                tuck=.015*exp(-((z-.852)/.166)**2)*sin(21*z-3*s+2*a)
                c0=c+Y*(knee+tuck)
            else:c0=c
            p=c0+Z*dz+side*((w+wrinkle)*a)+front*((d+wrinkle)*s)
            if i==0 and skirt and p.x>.855 and p.z<1.185:
                # A soft stop at the frames inside the rail. Compress
                # rather than allowing the moving pleats to pass through.
                u=(p.y-STERN)/L
                rib=max(exp(-((u-k)*L/.113)**4) for k in PEG_T[1:4])
                limit=beam(u)-.111-.053*rib+.258*ease((p.z-1.062)/.123)
                extra=p.x-limit
                p.x-=.5*(extra+sqrt(extra*extra+.00052))
            section.append(m.pt(p))
        if rings:
            band=cloth
            if (z>1.16 and z<1.275 and i in (1,3)):band=['Khaki','Felt',None,'Midnight'][i]
            if j==1 and stand:band=['Bone','Felt','Fawn','Midnight'][i]
            m.link(rings[-1],section,band)
        rings.append(section)
    m.face(rings[-1],cloth)
    if i==0:
        # Ease the shoulders into the yoke. The contour is relaxed
        # prior to attaching the placket to it, for each target pose.
        for h in list(range(10,23))+list(range(21,16,-1)):
            j=count+h
            for k,phi in enumerate(wheel(nring)):
                weight=.27+.38*cos(phi)**4
                middle=rings[j][k]
                prev=V(m.p[rings[j-1][k]])
                nxt=V(m.p[rings[j+1][k]])
                m.p[middle]=tuple(interp(V(m.p[middle]),(prev+nxt)*.5,weight))
        # The two legs block the raking light through the back of the
        # robe. Keep the silhouette of the knees inside its moving folds.
        for j,sign in enumerate((1,-1)):
            p=ankle(i,j,deck)
            calf=interp(p,deck,.28)+Z*.258+f*.029
            knee=interp(deck,hip,.55)+v*sign*.158+f*(.072-.018*sign+.014*t)
            upper=hip+r*.082*sign-Z*.032
            m.line([calf-Z*.042,calf,interp(calf,knee,.62),knee,interp(knee,upper,.35),
                    interp(knee,upper,.7),upper],
                   [.044,.048,.061,.061,.069,.074,.068],'Khaki',14)
        # One woven waist cloth folded back upon itself at the hip.
        # Follow the torso's cut at every pose, including the tucked end.
        girdle=[]
        for k,source in enumerate(rings[count-3:count+4]):
            edge=[]
            for n,phi in enumerate(wheel(nring)):
                u=k/6
                p=V(m.p[source[n]])
                out=r*cos(phi)+f*sin(phi)
                p+=out*(.004+.008*sin(pi*u)+.005*sin(3*phi+u*6+.31)**2)
                p+=Z*(.017*sin(phi+.43)+.008*sin(3*phi-2*u))
                edge.append(m.pt(p))
            if girdle:m.link(girdle[-1],edge,'Reis girdle' if k!=2 else 'Twill')
            girdle.append(edge)
        m.free_fold=len(m.p)
        hanging=[]
        for k in range(12):
            u=k/11
            row_end=[]
            for n in range(6):
                phi=(n-2)*.11-.46
                side=r*cos(phi)+f*sin(phi)
                p0=V(m.p[girdle[2][n-6]])
                p=p0+side*((.018+.013*sin(2.64*n+u))*sin(pi*u)+.048*u)
                p+=V((.075*u,.137*u**1.14,-.275*u-.017*cos(4*u+n*.51)))
                row_end.append(m.pt(p))
            if hanging:m.link(hanging[-1],row_end,'Twill' if k in (8,10) else 'Reis girdle',loop=False)
            hanging.append(row_end)
        # Vary the optical weight by how much air there is below the fold.
        m.loft={}
        for j,section in enumerate(rings):
            h=row[j][-1]
            for n,idx in enumerate(section):
                phi=n*TAU/nring
                loose=.31+.24*ease((1.02-h)/.29)+.14*cos(6*phi+2*h)
                if h<1.:
                    # Shadow the inside of a pleat and admit more sun
                    # where the fabric pulls taut across the shins.
                    loose+=.27*sin(8*phi+.46*sin(4*phi)-3.6*h)
                    loose+=.11*sin(13*phi+2*h)
                m.loft[idx]=clamp(loose-.16*exp(-((h-1.5)/.53)**2))
    m.line([sh-Z*.081,neck,neck+Z*.077],[.071,.06,.049] if i==0 else [.066,.054,.046],skin,14)
    m.line([sh+Z*.026+f*.023,sh+Z*.079+f*.034],[.092,.077],cloth,16)
    # The placket follows folds in the front. Deriving it from
    # the cloth itself keeps it from floating out when the body bends.
    trim=['Bone','Felt','Fawn','Midnight'][i]
    for sign in (-1,1):
        front=[]
        for k in range(16,24):
            w=(k-16)/7
            pts=rings[count+k]
            offset=sign*(.08+3.9*w**3)
            u=(9+offset)*nring/36
            l=math.floor(u)
            c=interp(V(m.p[pts[l]]),V(m.p[pts[l+1]]),u-l)
            front.append(c+f*.002)
        m.line(front,[.003,.003,.004,.005,.005,.005,.006,.006],trim,7)
    if i==0:
        # The standing collar rolls out over the two pressed edges
        # of the placket. Leave the centre open, lower at the throat.
        last=None
        for j,(h,rad) in enumerate(((-.033,.095),(-.018,.096),(-.012,.089),
                                    (.004,.083),(.017,.081),(.024,.084),
                                    (.031,.086),(.035,.083),(.034,.079),(.025,.076))):
            row=[]
            for k in range(36):
                u=k/35
                theta=pi*.5+.22+(TAU-.44)*u+.081*h
                a=cos(theta); b=sin(theta)
                swell=.007*cos(theta*4+.46)+.003*sin(theta*7+24*h)
                side=a*r+b*f
                exposed=(.51+.49*b)**4
                drape=(.009*sin(3*theta)-.041*exposed-.011*t*a)
                ctr=neck-f*.011
                p=ctr+Z*(h+drape)+side*(rad+swell+.027*exposed)
                row.append(m.pt(p))
            if last:m.link(last,row,'Hem light' if j in (5,6) else 'Ivory',loop=False)
            last=row
        # A raised folded seam follows the pull between the high
        # sleeve and the throat, anchored directly into the moving yoke.
        pts=[]
        for k,l in [(20,29),(21,30),(22,30),(23,31)]:
            pts.append(V(m.p[rings[count+k][l]])+Z*.002)
        m.line(pts,[.0055,.007,.006,.004],'Hem light',7)
    # A pressed yoke across the back of the robe.
    fold=[V(m.p[rings[count+18][k]])-f*.002 for k in range(round(nring*.556),round(nring*.971))]
    m.line(fold,.0021 if i==0 else .0035,cloth,5)
    return neck

def elbow_joint(a,b,hint,upper=.314,lower=.257):
    ax=unit(b-a)
    d=(b-a).length
    side=unit(hint-ax.dot(hint)*ax)
    along=(d*d+upper*upper-lower*lower)/2/d
    return a+ax*along+side*sqrt(max(.001,upper**2-along**2))

def sleeve(m,a,e,b,i,j,sh):
    skin=FLESH[i]; cloth=CLOTHES[i]
    ua=unit(e-a); fa=unit(b-e); bend=unit(ua+fa)
    r=unit(ua.cross(fa))
    rings=[]
    # Elbow eases through a bell sleeve, heavier at the low side.
    rolled=i in (0,3)
    length=(.353 if not j else .370) if i==0 else (.63 if rolled else .85)
    raised=i==3 and j==0
    flex=unit(fa-ua) if i==0 else None
    for q in range(42):
        t=interp(-.182 if raised else (-.152 if i==0 else -.114),1+length,q/41)
        if t<.81:
            c=interp(a,e,t); ax=ua
        elif t<1.19:
            u=(t-.81)/.38
            c=interp(interp(interp(a,e,.81),e,u),interp(e,interp(e,b,.19),u),u)
            ax=unit(interp(ua,fa,u))
        else:
            c=interp(e,b,t-1); ax=fa
        along=ax.cross(r)
        spread=.096-.026*t+.013*sin(pi*clamp(t))
        spread+=.014*ease((t-.801)/.281)
        if rolled:spread+=.012*exp(-((t-.902-length)/.061)**2)
        if i==0:
            # Wrinkles taper into the roll. The underside hangs free of
            # the elbow and falls into two thick, nested turns at the cuff.
            elbow=ease((t-.52)/.42)
            cuff=ease((t-1.10)/.18)
            spread+=.004*elbow-.009*cuff
            spread-=.011*exp(-((t-.589)/.39)**2)
            spread+=.007*exp(-((t-.228)/.162)**2)
            spread+=.008*exp(-((t-.04)/.24)**2)
            spread-=.008*exp(-((t-.94)/.151)**2)
            spread+=.006*sin(42*t+.7*j)*cuff
        if raised:
            # Scye reaches back to the shoulder seam on a lifted arm.
            c-=(a-sh)*.212*(1-ease((t+.153)/.484))
            c-=Y*.068*(1-ease((t+.153)/.483))
            c+=Z*.018*(1-ease((t+.14)/.465))
            spread+=.016*(1-ease((t+.117)/.376))
            spread*=.61+.39*ease((t+.18)/.169)
        elif t<.104:
            c-=(a-sh)*.259*(1-ease((t+.11)/.25))
            spread*=.62+.38*ease((t+.11)/.223)
        if i==0:
            c-=(a-sh)*.129*(1-ease((t+.14)/.36))
            c+=Z*.018*(1-ease((t+.15)/.59))
            spread*=.536+.464*ease((t+.15)/.357)
        sag=ax*ax.z-Z
        sag/=sqrt(sag.length_squared+.011)
        c+=sag*(.01+.009*t)*(.5+.5*sin(pi*t/(1+length)))
        ring=[]
        for phi in wheel(21):
            delta=.006*cos(phi*5-t*2.4)+.003*sin(phi*8+4*t)
            delta+=(.005+.0065*exp(-((t-1.)/.47)**2))*sin(23*t+2.56*cos(phi)+2.45*sin(2*phi))
            delta+=.004*sin(38*t+1.7*cos(phi)+.5*t)*exp(-((t-.92)/.286)**2)
            delta*=.37+.63*ease(t*4)
            if i==0:
                delta*=.615
                delta+=.011*exp(-((t-.57)/.34)**2)*sin(phi*6+t*6.2+.7*sin(4*t))
                delta+=.009*exp(-((t-.99)/.26)**2)*sin(17*t+cos(phi*3)-sin(phi))
            u=r*cos(phi)+along*sin(phi)
            if i==0:
                delta+=.008*cos(4*phi+3*t-.93*j)*(.6+.4*cos(t*4))
                delta+=.016*max(0,sag.dot(u))*elbow
                delta+=.008*exp(-((t-.385)/.22)**2)*sin(31*t+1.04*sin(phi*3))
                delta-=.005*exp(-((t-.648)/.087)**2)
                # Compression ridges on inside of bent elbow. Outside
                # draws straighter, with long creases toward the armpit.
                inside=clamp(.5+.53*u.dot(flex))
                delta+=.013*inside*sin(42*t+3.16*sin(phi+2*t))*exp(-((t-.895)/.214)**2)
                delta+=.008*cos(phi*4-4*t+.74)*exp(-((t-.345)/.38)**2)
            p=c+(spread+delta)*u+ax*(.004*cos(phi*3+2*t))
            ring.append(m.pt(p))
        if i==0:
            for n,idx in enumerate(ring):
                m.loft[idx]=clamp(.90-.54*cuff-.39*cos(n*TAU/21*5+q*.17))
        if q==0:m.face(ring[::-1],cloth)
        else:m.link(rings[-1],ring,(['Bone','Felt','Khaki','Midnight'][i] if q in (38,39,40) else cloth))
        rings.append(ring)
    m.face(rings[-1],cloth)
    if rolled:
        edge=[V(m.p[k]) for k in rings[-2]]
        m.line(edge,.006,cloth,5,True)
        if i==0:
            m.line([V(m.p[k]) for k in rings[-6]],.008,'Hem light',6,True)
            # The turned cuff overlaps the bulk of the elbow. Free,
            # flared hem beyond the pressed folds of its inner turn.
            last=None
            for v,delta in [(0.,-.003),(.18,.004),(.36,.008),(.7,.005),(1.,.009)]:
                roll=[]
                for k,phi in enumerate(wheel(21)):
                    lo=V(m.p[rings[-6][k]])
                    hi=V(m.p[rings[-2][k]])
                    normal=r*cos(phi)+fa.cross(r)*sin(phi)
                    roll.append(m.pt(interp(lo,hi,v)+normal*delta+fa*(v*v*(.006+.004*cos(5*phi)))))
                if last:m.link(last,roll,'Hem light' if v>.2 else 'Bone')
                last=roll
    if i==0:
        m.line([interp(e,b,t) for t in (.23,.29,.375,.53,.64,.835,.947,1.)],
               [.047,.055,.053,.048,.045,.036,.035,.032],'Palm',14)
    else:
        m.line([interp(e,b,.45),interp(e,b,.57),interp(e,b,.87),b],[.041,.036,.031,.034],skin,11)

def rested(m,fist,along,skin):
    p=fist
    m.ball(p,(.049,.054,.032),skin,10,6)
    side=along.cross(Z)
    for j in range(4):
        a=p+side*(j-1.5)*.019
        b=a+along*(.075-.006*abs(j-1))-Z*.014
        m.line([a,(a+b)*.5+Z*.006,b],[.014,.012,.007],skin,6)
    m.line([p+side*.026,p+side*.053+along*.024,p+side*.053+along*.047],[.018,.013,.01],skin,6)
    return p-along*.037

def on_knee(m,i,j,deck):
    # Pins in the frame of the fixed seat, measured against the folds on
    # top of each knee. Fingers drape across the crown to different depths.
    s=1-2*j
    side,along=facing(128 if i==1 else -61)
    skin=FLESH[i]
    depth,z,pitch,fall=[(.294,.252,-.23,.038),(.303,.221,.48,.004),
                        (.285,.261,.237,.024),(.28,.222,.371,.019)][2*(i-1)+j]
    p=deck+along*depth+side*(.137*s)+Z*z
    direction=unit(along+Z*pitch)
    n=side.cross(direction)
    basis=M((side,direction,n)).transposed()
    m.ball(p,(.047,.056,.031),skin,12,7,basis)
    m.ball(p+direction*.024,(.046,.042,.022),skin,10,6,basis)
    for k in range(4):
        a=p+side*(k-1.5)*.0197*s
        end=a+along*(.103-.009*abs(k-1.22))-Z*(fall+.008*k)
        middle=interp(a,end,.65)+Z*(.017+.003*k)
        m.line([a,a+direction*.042,middle,interp(middle,end,.66)+Z*.004,end],
               [.014,.012,.011,.009,.0065],skin,7)
    m.line([p-side*.019*s-direction*.021,p-side*.047*s+direction*.007,
            p-side*.057*s+direction*.026-Z*.005,
            p-side*.056*s+direction*.049-Z*.012],[.021,.017,.014,.01],skin,7)
    return p-direction*.038+Z*.006

def helm_arm(sh,r,side,t):
    shoulder=sh+r*(.189*side)-Z*(.033+.039*side)
    # Polar direction of the elbow bend. The near elbow is out beyond
    # the seam, the other lifts away from the descending grip.
    pole=V((1.,-.53+.28*t,-.14+.093*t)) if side>0 else V((-.46,.20,.297-.055*t))
    return shoulder,pole

def person(i,t,wrists):
    m=Mesh()
    body(i,t,m)
    skin=FLESH[i]
    deck,hip,sh,r,f,neck=crew_marks(i,t)
    for j,s in enumerate([1,-1]):
        a=sh+r*.189*s-Z*.024
        if i==0:
            a,hint=helm_arm(sh,r,s,t)
            wrist=turn_sweep(wrists[j],t)
        elif i==3 and not j:
            a+=Z*.061+Y*.099
            wrist=wrists[j]
            hint=Y*.81+X*.164-Z*.83
        elif i==3:
            a-=Z*.052
            p=hip-r*.204+f*.114+Z*.062
            wrist=rested(m,p,f,skin)
            hint=-f*.43-r*.31-Z*.47
        else:
            wrist=on_knee(m,i,j,deck)
            hint=-Z*1.4+r*.76*s-f*.56
        e=elbow_joint(a,wrist,hint,.321 if i in (0,3) else .291,.265 if i in (0,3) else .247)
        sleeve(m,a,e,wrist,i,j,sh)
    return m

# The man at the sweep checks the heel of the yard, then looks upstream
# as he braces. One seated deckhand answers his neighbour. The line tender
# follows the load with his eyes and settles back into the wind.
GLANCES=(
    ((454,-11,5),(475,2,3),(485,-3,-2),(492,-26,-15),(496,-17,-13),
     (500,3,4),(505,18,12),(510,13,6),(517,4,0),(539,-4,-3)),
    ((449,-8,-4),(475,4,4),(483,-6,6),(495,-24,7),(505,-28,0),(515,-7,-5),(523,4,-3),(545,1,3)),
    ((453,0,-2),(466,-12,2),(485,-1,-6),(499,3,5),(506,6,6),(514,-2,13),(534,-6,1)),
    ((450,-5,6),(470,2,8),(486,10,-6),(498,8,-10),(505,-2,6),(512,-12,14),(521,-7,6),(539,4,7)))

def light_wind(i):
    # Slight lift at the selvage of the robe and the loose turban tail.
    rng=random.Random(SEED+121*i)
    frame=-32
    while frame<base.FRAMES+28:
        yield frame,rng.uniform(-.78,1.0)
        frame+=rng.randint(5,14)

def crew():
    # Evaluate the folding sleeves at seven poses. Cubic interpolation of
    # all vertices keeps the elbow travelling in an arc through neutral.
    states=(-1.,-.81,-.5,0.,.5,.81,1.)
    curve=base.spline([(s,*[float(t==s) for t in states]) for s in states])
    for i in range(N_CREW):
        label=['Helm_Reis','Mate','Oarsman','Tender'][i]
        wrists=[hand_on_shaft(i,j) for j in range([2,0,0,1][i])]
        keys=gesture(i)
        me=person(i,0,wrists)
        ob=me.emit(label+' • galabeya')
        if i==0:
            point_data(ob,'Loft',[me.loft.get(k,.14) for k in range(len(me.p))])
        weights=[curve(t) for fr,t in keys]
        for k,(t,act) in enumerate(zip(states,['Brace','Lean','Shift','Rest','Look out','Reach','Forward'])):
            if not t:continue
            posed=person(i,t,wrists)
            blend=[(key[0],v[k]) for key,v in zip(keys,weights)]
            shape(ob,act,np.asarray(posed.p)-np.asarray(me.p),blend)
        if i==0:
            # Linear between dense samples of the same continuous
            # angular solution used for the oar. Bezier handles on
            # independent shape weights otherwise leave the wrist behind.
            import craft
            for fc in craft.curves(ob.data.shape_keys):
                for key in fc.keyframe_points:key.interpolation='LINEAR'
        portrait=visage(i)
        head=portrait.emit(label+' • head')
        if i==0:
            point_data(head,'Loft',[.406+.16*ease((p[2]-.21)/.06) for p in portrait.p])
        elif i==3:
            point_data(head,'Loft',[.66]*len(portrait.p))
        if hasattr(portrait,'loose_end'):
            breeze=list(light_wind(i))
            p=np.asarray(portrait.p)
            sway=np.zeros_like(p)
            start=portrait.loose_end
            y=p[start:,2]
            q=np.clip((.136-y)/.144,0,1)**1.6
            sway[start:,0]=q*(.021 if i==0 else .018)
            sway[start:,1]=q*((.032 if i==0 else .017)+.008*np.sin(35*y+i))
            sway[start:,2]=q*(.012 if i==0 else .005)
            shape(head,'Loose end',sway,breeze)
            # Let the low hem move a little without moving the feet.
            p=np.asarray(me.p)
            sway=np.zeros_like(p)
            z=p[:,2]-crew_marks(i,0)[0].z
            f=np.clip((.64-z)/.54,0,1)**2
            # select the skirt on topology, leaving all ankle points alone
            sl=slice(me.hem_start,me.hem_end)
            if i==0:
                # A standing knee interrupts the wind along the leeward
                # cloth. The free end of the girdle is less constrained.
                f=np.clip((.86-z)/.62,0,1)**1.45
                ends=slice(me.free_fold,me.free_fold+72)
                fall=np.repeat(np.linspace(0.,1.,12)**1.81,6)
                sway[ends,0]=fall*.018
                sway[ends,1]=fall*.041
                sway[ends,2]=fall*.008
            sway[sl,0]=f[sl]*(-.019+.009*np.sin(17*p[sl,1]+9*z[sl]))
            sway[sl,1]=f[sl]*(.036+.009*np.cos(15*p[sl,0]))
            sway[sl,2]=f[sl]*.009
            if i==0:
                free=np.clip((.92-p[sl,0])/.095,0,1)
                sway[sl]*=free[:,None]
            shape(ob,'Wind at hem',sway,[(f+3,t*.83) for f,t in breeze])
        glances=base.spline([(-50,0,0),(152,6,-3),(227,-3,-6),(318,3,5),(416,0,0),
                             *GLANCES[i],(572,3,6),(608,-3,2),(710,0,0)])
        for f,t in keys:
            head.location=crew_marks(i,t)[-1]
            head.rotation_euler=head_pose(i,t,glances(f)).to_euler()
            head.keyframe_insert('location',frame=f)
            head.keyframe_insert('rotation_euler',frame=f)


# Load response and scene entry point

def heel_to_load(hull):
    """Heel about the waterline from the same gusts that fill the canvas.
    The centre and bearing remain on the surveyed course. Integrate a small
    damped roll response, starting at equilibrium before the first exposure.
    The light air here only depresses the lee rail a few millimetres.
    """
    pressure=base.spline(wind_keys()[0])
    angle=rate=0.
    step=1/(base.FPS*3)
    omega=TAU/2.36
    for frame in range(-44,base.FRAMES+7):
        for j in range(3):
            draw=pressure(max(-3,frame+(j-2)/3))[0]
            rest=-radians(.262+.192*draw)
            if frame==-44: angle=rest
            tau=omega**2*(rest-angle)-1.08*omega*rate
            rate+=tau*step
            angle+=rate*step
        if frame>=-4 and frame%3==0:
            hull.rotation_euler.y=angle
            hull.keyframe_insert('rotation_euler',index=1,frame=frame)

def build():
    global col,root
    col=bpy.data.collections.new('SAIL')
    bpy.context.scene.collection.children.link(col)
    root=obj('Nile trader')
    root.rotation_euler.z=-radians(base.BOAT_AZ)
    for f in (0,base.FRAMES+1):
        root.location=base.boat_point(f)
        root.keyframe_insert(data_path='location',frame=f)
    for curve in root.animation_data.action.fcurves:
        for k in curve.keyframe_points: k.interpolation='LINEAR'
    heel_to_load(root)
    palette()
    hull()
    lateen()
    running_rig()
    cargo()
    tiller()
    crew()
