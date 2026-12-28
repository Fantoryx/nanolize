"""Pyrus on a masonry terrace. One skeleton, four seasons.
Coordinates in metres, absolute film frames throughout. Origin of each
blade at its petiole. Geometry Nodes only instance the small repeated parts.
All woody bends, fruit and close blades bake into the file.

Canopy geometry
    • trunk() holds the wipe-safe band. Keep the centres from B.trunk.
    • framework / TRACERY are perennial. BANKS and INNER are the two
      groups of subsidiary flowering and leafy wood seen behind the action.
    • tune canopy placement in shoots, spur_banks and pendant. The
      modifiers on Foliage and Blossom depend on their hidden libraries.
    • pair() and whip() give each leaf by height above the abscission
      point, azimuth, elevation in radians, and relative size. Its ID
      is 10*shoot + leaf, shoots 0 and 1 at PAIR, 2 on the hook.
    • Joint motion comes from base.pear/green_pear via B.spur and
      joint(). Only C builds fruit. Never add a D stalk here.
    • Main costs are evaluated triangles in A and source faces in C.
      Check both before spending polygons. No handlers or Python drivers.
"""
import random
from math import pi, tau, sqrt, sin, cos, atan2, exp, radians
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Euler, Quaternion
import base as B
import assets, supplied

GRAIN = 'acg_bark001'
SEED = 84177
LATERALS, SPRAYS, BARE = 19, 92, 6
LEAF_VARIANTS, FLOWER_CLOSE = 12, 3
BANK_TIPS, BANK_NODES = 5, 6
CURL_DEGREES, CURL_RADIUS = 200, .100
BLOOMS, BUDS, SPENT, FLOWERS = 820, 36, 7, 6
LEAVES_A, LEAVES_SUMMER = 2200, 4700
SPUR_N, PAIR_N = 8, 14
SIDE_BLOOMS=1100   # subsidiary corymbs on the same bearing wood
LICHENS, SCARS = 9, 3
LICHEN_FRILLS = 148
NIBBLED = (2,3,6,10,15)
BRONZED = (0,2,3,5,11,12,13,15,20,21,23,27)
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
P = 'TREE_'
M = {}
def rng(i=0): return random.Random(SEED+i)
def polar(a,z=0): return V((cos(a), sin(a), z))
def unit(v): return V(v).normalized()
def rgba(hex):
    if not isinstance(hex,str): return hex
    return (*B._rgb(hex),1)
def at(points,t):
    x = min(1,max(t,0))*(len(points)-1)
    i = min(int(x),len(points)-2)
    return points[i]*(i+1-x)+points[i+1]*(x-i)
def smooth(points,n=4):
    path = list(map(V,points))
    out = []
    for j,(b,c) in enumerate(zip(path,path[1:])):
        a = path[j-1] if j else b*2-c
        d = path[j+2] if j+2<len(path) else c*2-b
        for i in range(n):
            t=i/n
            out.append(b+(c-b)*(t*t*(3-2*t)) + ((c-a)*(1-t)-(d-b)*t)*(.5*t*(1-t)))
    return out+[path[-1]]
def basis(d,up=Z):
    d=unit(d)
    if abs(d.dot(up))>.98: up=Y
    a=unit(up.cross(d))
    return a,d.cross(a)
def obj(name,mesh=None,coll=None):
    o=bpy.data.objects.new(P+name,mesh)
    (C if coll is None else coll).objects.link(o)
    return o
def attr(mesh,name,vals,kind='FLOAT'):
    a=mesh.attributes.new(name,kind,'POINT')
    vector = kind=='FLOAT_VECTOR'
    a.data.foreach_set('vector' if vector else 'value',np.array(vals,dtype='i' if kind=='INT' else 'f').ravel())
    return a

class Draw:
    """Surface batches. Tubes parallel-transport their axes around bends."""
    def __init__(self):
        self.v=[]; self.f=[]; self.mat=[]; self.uv=[]; self.slots=[]
    def use(self,m):
        if m not in self.slots: self.slots.append(m)
        self.mi=self.slots.index(m)
    def face(self,inds,uv=None):
        self.f.append(inds); self.mat.append(self.mi)
        if uv: self.uv.extend(uv)
        else: self.uv.extend([(0,0)]*len(inds))
    def bridge(self,i,j,k,u=0,v=0,w=1,h=1):
        for m in range(k):
            n=(m+1)%k
            lo=u+w*m/k; hi=u+w*(m+1)/k
            self.face((i+m,i+n,j+n,j+m),((lo,v),(hi,v),(hi,v+h),(lo,v+h)))
    def tube(self,points,radii,m,k=7,grain=0,cap=True,seed=0):
        self.use(m)
        pts=list(map(V,points))
        if isinstance(radii,(int,float)): radii=[radii]*2
        a,b=basis(pts[1]-pts[0])
        offset=len(self.v); y=seed*.1139
        r=max(radii)
        rep=max(1,round(tau*r/.6))
        for i,p in enumerate(pts):
            t=i/(len(pts)-1)
            d=unit(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)])
            b=unit(d.cross(a)); a=b.cross(d)
            rad=at(radii,t)
            for n in range(k):
                u=tau*n/k
                s=1+grain*(.45*sin(5*u+seed+t*6)+.4*sin(3*u-seed-t*3)+.38*cos(u*8+t*18+seed*7))
                self.v.append(p+(a*cos(u)+b*sin(u))*rad*s)
            if i:
                h=(p-pts[i-1]).length/max(.24,min(.85,2*tau*r))
                self.bridge(offset+(i-1)*k,offset+i*k,k,seed*.723,y,rep,h)
                y+=h
        if cap:
            if cap!='tip': self.face(list(reversed(range(offset,offset+k))))
            self.face(list(range(len(self.v)-k,len(self.v))))
    def corolla(self,first,points):
        # Coordinates on a petal go from the claw to its lip and from
        # side to side. A flower may share a mesh with sepals and stalks.
        if not hasattr(self,'petals'): self.petals=[]
        self.petals.extend([(0.,0.,0.)]*(first-len(self.petals)))
        self.petals.extend([(u,w,0.) for u,w in points])
    def nut(self,p,r,h,axis,m,k=6):
        a=unit(axis)*h
        self.tube([p-a,p-a*.48,p+a*.23,p+a*.83,p+a],[r*.31,r*.92,r,r*.5,r*.09],m,k)
    def emit(self,name,coll=None):
        me=bpy.data.meshes.new(P+name)
        me.from_pydata(self.v,[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',np.array(self.mat,dtype='i'))
        me.polygons.foreach_set('use_smooth',np.ones(len(self.f),dtype=bool))
        uv=me.uv_layers.new(name=P+'cambium')
        uv.data.foreach_set('uv',np.array(self.uv,dtype='f').ravel())
        if hasattr(self,'petals'):
            attr(me,P+'cup',self.petals+[(0.,0.,0.)]*(len(self.v)-len(self.petals)),'FLOAT_VECTOR')
        if hasattr(self,'tip'):attr(me,P+'tip',self.tip)
        if 'Twig' in self.slots:attr(me,P+'rind',self.v,'FLOAT_VECTOR')
        me.update()
        return obj(name,me,coll)

# -------- shader utilities
def setin(nt,s,v):
    if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,s)
    else: s.default_value=rgba(v)
def sn(m,k,**kwargs):
    n=m.node_tree.nodes.new('ShaderNode'+k)
    for key,v in kwargs.items(): setin(m.node_tree,n.inputs[key.replace('_',' ')],v)
    return n
def mathn(m,op,a,b=0):
    n=sn(m,'Math');n.operation=op
    for i,v in enumerate((a,b)): setin(m.node_tree,n.inputs[i],v)
    return n.outputs[0]
def noise(m,co,size,detail=3,rough=.58):
    return sn(m,'TexNoise',Vector=co,Scale=size,Detail=detail,Roughness=rough).outputs[0]
def remap(m,x,a,b,c=0,d=1):
    return sn(m,'MapRange',Value=x,From_Min=a,From_Max=b,To_Min=c,To_Max=d).outputs[0]
def mix(m,f,a,b,mode='MIX'):
    n=sn(m,'MixRGB',Fac=f,Color1=a,Color2=b)
    n.blend_type=mode
    return n.outputs[0]
def ramp(m,x,stops):
    n=sn(m,'ValToRGB',Fac=x)
    r=n.color_ramp
    r.elements.remove(r.elements[1])
    for i,(t,c) in enumerate(stops):
        e=r.elements.new(t) if i else r.elements[0]
        e.position=t; e.color=rgba(c)
    return n.outputs[0]
def base_mat(name,col,rough=.6,trans=0):
    m=M[name]=bpy.data.materials.new(P+name)
    m.use_nodes=True; m.diffuse_color=rgba(col)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=rgba(col)
    bs.inputs['Roughness'].default_value=rough
    if trans:
        tr=sn(m,'BsdfTranslucent',Color=col)
        blend=sn(m,'MixShader',Fac=trans)
        l=m.node_tree.links
        l.new(bs.outputs[0],blend.inputs[1]); l.new(tr.outputs[0],blend.inputs[2])
        l.new(blend.outputs[0],m.node_tree.nodes.get('Material Output').inputs[0])
    return m,bs
def shade(m,bs,col,rough=None,bump=None):
    nt=m.node_tree
    setin(nt,bs.inputs['Base Color'],col)
    if rough is not None: setin(nt,bs.inputs['Roughness'],rough)
    if bump is not None: setin(nt,bs.inputs['Normal'],bump)
def vec(m,op,a,b):
    n=sn(m,'VectorMath'); n.operation=op
    setin(m.node_tree,n.inputs[0],a)
    setin(m.node_tree,n.inputs['Scale' if op=='SCALE' else 1],b)
    return n.outputs['Value' if op in ('DISTANCE','DOT_PRODUCT') else 'Vector']
def cells(m,co,freq,feature='F1'):
    n=sn(m,'TexVoronoi'); n.feature=feature
    setin(m.node_tree,n.inputs['Vector'],co)
    n.inputs['Scale'].default_value=freq
    return n.outputs['Distance']
def bump(m,hgt,strength,distance,norm=None):
    n=sn(m,'Bump',Strength=strength,Distance=distance,Height=hgt)
    if norm: setin(m.node_tree,n.inputs['Normal'],norm)
    return n.outputs[0]
def attrib(m,name,kind='Fac'):
    n=sn(m,'Attribute')
    n.attribute_name=name
    return n.outputs[kind]
def key_socket(m,v,rows):
    for t,x in rows:
        v.default_value=x
        v.keyframe_insert(data_path='default_value',frame=B.lf(t))
    if m.node_tree.animation_data:
        m.node_tree.animation_data.action.name=m.name+'_summer'
    return v
def fruit_skin():
    # Coordinates in the living rind of each fruit. Its lenticels, cork
    # freckles and healed rubs expand, turn and swing with the same patch
    # of tissue throughout the time-lapse.
    m,bs=base_mat('Fruitlet','799D31',.356)
    uv=attrib(m,P+'cortex','Vector')
    x,y,z=sn(m,'SeparateXYZ',Vector=uv).outputs
    seed=sn(m,'ObjectInfo').outputs['Random']
    co=vec(m,'ADD',uv,vec(m,'SCALE',seed,3.62))
    second=attrib(m,P+'second')
    def add(a,b): return mathn(m,'ADD',a,b)
    def sub(a,b): return mathn(m,'SUBTRACT',a,b)
    def mul(a,b): return mathn(m,'MULTIPLY',a,b)
    def maximum(a,b): return mathn(m,'MAXIMUM',a,b)
    # Light breaks on the two shoulders at different stages of maturity.
    # Sun exposure is stored on the peel. A moving cast shadow changes
    # illumination alone, the bloom beneath takes much longer to ripen.
    mature=key_socket(m,sn(m,'Value').outputs[0],[(145,0),(151,.129),(155,.465),(161,.84),(168,1)])
    mature.node.label='Chlorophyll loss'
    season=add(.302,mul(sub(mature,.302),attrib(m,P+'ripening')))
    maturity=mul(season,sub(1,mul(.253,second)))
    south=add(mul(-.98,y),mul(second,add(mul(x,.441),mul(.14,y))))
    insolation=add(add(south,mul(.43,z)),mul(.085,x))
    n=noise(m,co,4.28,3.5,.52)
    mottles=noise(m,co,15.3,4,.524)
    texture=noise(m,co,51,3,.55)
    speck=noise(m,co,187,2,.51)
    cloud=add(mul(.557,n),add(mul(.257,mottles),mul(.186,texture)))
    solar=remap(m,add(insolation,mul(cloud,.56)),.142,.636)
    tint=add(sub(cloud,add(.029,mul(.026,second))),add(mul(.104,solar),mul(.123,z)))
    unripe=ramp(m,tint,[(.21,'254415'),(.382,'3F711A'),(.486,'548D23'),(.631,'8AA82B'),(.785,'B2BF45')])
    wax=ramp(m,tint,[(.241,'45761C'),(.368,'79A12B'),(.49,'A8BB39'),(.612,'D1CA49'),(.802,'F0D766')])
    col=mix(m,maturity,unripe,wax)
    # Occasional coppery veil at the outer edge of a sunward flank.
    # Interrupted by pale cuticle around the pores and by old cork.
    veil=add(add(insolation,mul(.59,cloud)),add(mul(texture,.343),mul(.255,maturity)))
    blush=mul(mul(remap(m,veil,.772,.977),remap(m,maturity,.048,.66)),sub(1,mul(second,.639)))
    col=mix(m,mul(.949,blush),col,mix(m,remap(m,cloud,.347,.617),'80291D','DD6833'))
    bloom=remap(m,add(mul(mottles,.56),mul(n,.44)),.34,.573,.784,1.052)
    # Cool, dense green remains on the shaded bottom of the fruit.
    heel=mul(remap(m,add(z,mul(.243,mottles)),.081,-.261),remap(m,cloud,.29,.64,.811,.389))
    col=mix(m,heel,col,mix(m,maturity,'39771A','77A329'))
    col=mix(m,.68,col,bloom,'MULTIPLY')
    # Cork spreads out from the hips around the dried flower and from
    # the tight stalk socket. Keep the lower cheeks green between them.
    dimple=maximum(remap(m,z,-.408,-.521),remap(m,z,.398,.51))
    dirt=add(add(mul(dimple,.487),mul(texture,.36)),add(mul(mottles,.34),mul(speck,.27)))
    cork=remap(m,dirt,.743,.971)
    col=mix(m,cork,col,mix(m,remap(m,texture,.29,.67),'613112','AF6931'))
    # Scattered lenticels, some cork-brown and some still cream-gold.
    # Their pale rings have an irregular width. Two scales, fine pores
    # in between larger grouped dots with tiny dark recessed centres.
    vector=vec(m,'MULTIPLY',co,(1.,1.,.874))
    dd=cells(m,vector,31.2)
    size=mul(sub(1,mul(.188,second)),remap(m,mottles,.29,.695,.073,.278))
    delta=sub(dd,size)
    rim=remap(m,delta,.069,-.018)
    small=remap(m,delta,-.01,-.111)
    ochre=remap(m,add(add(mul(.54,texture),mul(.46,n)),mul(.19,blush)),.428,.556)
    pores=mix(m,ochre,'583A18','FBE490')
    abundance=remap(m,add(n,mul(.24,texture)),.483,.721,.257,.863)
    pores=mix(m,mul(second,remap(m,cloud,.562,.339)),pores,'583219')
    col=mix(m,mul(rim,abundance),col,pores)
    core=mul(small,remap(m,speck,.496,.701))
    col=mix(m,core,col,'412612')
    dd2=cells(m,vec(m,'ADD',co,vec(m,'SCALE',sn(m,'TexNoise',Vector=co,Scale=22,Detail=2).outputs['Color'],.016)),56)
    fine=remap(m,dd2,.256,.122)
    col=mix(m,mul(fine,.742),col,mix(m,remap(m,mottles,.331,.582),'452813','E9D37E'))
    # Two or three weight-bearing scuffs, broken and rough at the centre.
    scar=attrib(m,P+'scuff')
    dmg=add(scar,add(mul(.42,speck),mul(.21,texture)))
    scratch=remap(m,dmg,.756,1.13)
    healed=remap(m,dmg,.543,.86)
    col=mix(m,mul(.57,healed),col,mix(m,texture,'85471A','B77E37'))
    col=mix(m,scratch,col,mix(m,remap(m,speck,.29,.74),'40200F','B66125'))
    patches=remap(m,add(mul(.309,mottles),mul(.691,texture)),.673,.766)
    col=mix(m,patches,col,'886332')
    col=mix(m,.682,col,remap(m,speck,.263,.729,.69,1.31),'MULTIPLY')
    sheen=add(mul(.63,n),mul(.37,mottles))
    rough=add(remap(m,sheen,.302,.694,.266,.451),add(mul(.173,cork),mul(.124,rim)))
    rough=add(rough,mul(.184,healed))
    undulation=bump(m,n,.54,.00083)
    grain=bump(m,mottles,.522,.000306,undulation)
    pits=sub(add(mul(speck,.61),mul(.357,rim)),mul(.46,core))
    normal=bump(m,sub(pits,mul(.531,scratch)),.55,.000123,grain)
    shade(m,bs,col,rough,normal)
    setin(m.node_tree,bs.inputs['Coat Normal'],normal)
    bs.inputs['Subsurface Weight'].default_value=.067
    bs.inputs['Subsurface Scale'].default_value=.000859
    setin(m.node_tree,bs.inputs['Coat Weight'],remap(m,add(maturity,cork),.1,1.,.248,.112))
    setin(m.node_tree,bs.inputs['Coat Roughness'],remap(m,sheen,.304,.626,.134,.283))
    for key,c1,c2 in [('Calyx','1F0F09','53311D'),('Dry','512917','B97638'),('Sepal','804628','DEAD6B')]:
        if key in M:
            c=M[key]; b=c.node_tree.nodes.get('Principled BSDF')
        else: c,b=base_mat(key,c1,.61)
        a=noise(c,sn(c,'TexCoord').outputs['Object'],652,3)
        # Frayed, buff margins around a dark russet cup.
        edge=attrib(c,P+'papery')
        pale=mathn(c,'MULTIPLY',edge,remap(c,a,.273,.626,.252,.916))
        tissue=mix(c,remap(c,a,.29,.68),c1,c2)
        shade(c,b,mix(c,pale,tissue,'D19B60'),.68,bump(c,a,.68,.000211))
        setin(c.node_tree,b.inputs['Sheen Weight'],mathn(c,'MULTIPLY',edge,.138))
        setin(c.node_tree,b.inputs['Sheen Tint'],'E5BC7F')

def trans_color(m,col,normal=None):
    tr=next(a for a in m.node_tree.nodes if a.type=='BSDF_TRANSLUCENT')
    setin(m.node_tree,tr.inputs['Color'],col)
    if normal: setin(m.node_tree,tr.inputs['Normal'],normal)

def blade_materials():
    young=B.STATE=='A'
    def spring(m,col):
        # The late leaves keep the lime colour at entry into the shot.
        # They darken gradually through the clearing. Same shade at T02.
        if B.STATE not in 'BC': return col
        f=.184
        if B.STATE=='C':
            f=key_socket(m,sn(m,'Value').outputs[0],[(144,.184),(155,.143),(167,.011),(170,0)])
            f.node.label='Juvenile colour'
        return mix(m,f,col,'87AC41')
    m,b=base_mat('Lamella','66913C',.48,.236)
    ran=sn(m,'ObjectInfo').outputs['Random']
    face=sn(m,'NewGeometry').outputs['Backfacing']
    axes=sn(m,'SeparateXYZ',Vector=sn(m,'TexCoord').outputs['UV'])
    u,v=axes.outputs[:2]
    side=mathn(m,'ABSOLUTE',mathn(m,'SUBTRACT',v,.5))
    rib=remap(m,side,.021,.0036)
    vein=mathn(m,'FRACT',mathn(m,'SUBTRACT',mathn(m,'MULTIPLY',u,7.62),mathn(m,'MULTIPLY',side,2.31)))
    vein=mathn(m,'MULTIPLY',remap(m,vein,.083,.023),remap(m,side,.5,.076))
    pattern=mathn(m,'ADD',rib,mathn(m,'MULTIPLY',vein,.49))
    tex=noise(m,sn(m,'TexCoord').outputs['Object'],94.,1.7)
    color=mix(m,ran,'41621E' if young else '294D20','92BE46' if young else '618E34')
    color=mix(m,mathn(m,'MULTIPLY',face,.388),spring(m,color),'9BBA62' if young else '91A968')
    color=mix(m,1,color,remap(m,tex,.18,.737,.665,1.19),'MULTIPLY')
    color=mix(m,mathn(m,'MULTIPLY',pattern,.613),color,'B0C55B')
    color=mix(m,mathn(m,'MULTIPLY',remap(m,u,.34,.016),.37),color,'92A740')
    norm=bump(m,tex,.43,.00043)
    shade(m,b,color,remap(m,ran,0,1,.318,.536),norm)
    trans_color(m,mix(m,.259,color,'9BC73D' if young else '8EA444'),norm)
    m,b=base_mat('Stipule','81913A',.46,.17)
    q=sn(m,'TexCoord').outputs['Object']
    fiber=noise(m,vec(m,'MULTIPLY',q,(.19,1,1)),668,3)
    age=remap(m,sn(m,'SeparateXYZ',Vector=q).outputs[0],.005,.022)
    color=mix(m,age,'75522B','7D9338')
    color=mix(m,remap(m,fiber,.41,.763,0,.46),color,'D3B76D')
    shade(m,b,color,rough=.48,bump=bump(m,fiber,.47,.000093))
    trans_color(m,color)
    base_mat('Midrib','BDCA71',.52,.18)
    base_mat('Rim','997336',.59,.16)
    m,b=base_mat('Cupped','537926',.399,.243)
    face=sn(m,'NewGeometry').outputs['Backfacing']
    ran=sn(m,'ObjectInfo').outputs['Random']
    uv=attrib(m,P+'lamina','Vector')
    axes=sn(m,'SeparateXYZ',Vector=uv)
    longitudinal,wing,scar=axes.outputs
    # Bind the finest network and freckles to rest coordinates.
    # Object position changes as a blade folds or shivers.
    scale=attrib(m,P+'cuticle','Vector')
    def add(a,b): return mathn(m,'ADD',a,b)
    def mul(a,b): return mathn(m,'MULTIPLY',a,b)
    def sub(a,b): return mathn(m,'SUBTRACT',a,b)
    def ab(a): return mathn(m,'ABSOLUTE',a)
    n=noise(m,scale,96,4,.56)
    micro=noise(m,scale,1320,2,.59)
    v=ab(wing)
    # Secondary ribs follow the two halves of a pointed oval. Stagger,
    # arch and fade as they approach the toothed edge.
    count=add(add(7.81,mul(ran,1.21)),mul(longitudinal,.75))
    off=noise(m,scale,41,1.4)
    offset=add(mul(n,.638),mul(off,.881))
    f=add(mul(longitudinal,count),offset)
    angle=add(.624,mul(longitudinal,.416))
    arc=add(angle,mul(v,remap(m,off,.289,.664,.59,1.347)))
    vein=add(sub(f,mul(v,arc)),mul(remap(m,wing,-.01,.01),.35))
    fade=mul(sub(1,mul(v,.875)),sub(1,mul(.557,longitudinal)))
    width=remap(m,n,.363,.617,.033,.056)
    branches=mul(remap(m,ab(sub(mathn(m,'FRACT',vein),.5)),width,.009),fade)
    forks=add(vein,mul(2.52,v))
    joining=remap(m,ab(sub(mathn(m,'FRACT',forks),.5)),.071,.009)
    branches=add(branches,mul(mul(.241,joining),mul(remap(m,v,.079,.43),fade)))
    branches=mul(branches,remap(m,n,.332,.641,.613,1.04))
    rim=remap(m,v,.946,1)
    # Fine anastomosing lines, cuticle and little copper pinpricks.
    lattice=cells(m,vec(m,'ADD',scale,vec(m,'SCALE',sn(m,'TexNoise',Vector=scale,Scale=376,Detail=3).outputs['Color'],.00083)),946,'DISTANCE_TO_EDGE')
    net=remap(m,lattice,.059,.003)
    mottle=add(mul(.59,ran),mul(.41,n))
    top=mix(m,remap(m,mottle,.19,.817),'4E8120' if young else '213F14','98BB38' if young else '618630')
    col=mix(m,mul(.62,face),spring(m,top),'97AC68' if not young else 'AAC86B')
    col=mix(m,.65,col,remap(m,n,.314,.724,.728,1.248),'MULTIPLY')
    col=mix(m,add(mul(.739,branches),add(mul(net,.104),mul(.147,rim))),col,'C6D170')
    edge=remap(m,add(scar,add(mul(.48,n),mul(micro,.266))),.844,1.17)
    col=mix(m,edge,col,mix(m,remap(m,micro,.27,.73),'673D1A','C38540'))
    holes=remap(m,add(mul(n,.32),mul(micro,.68)),.715,.779)
    col=mix(m,holes,col,'92613B')
    # Flecking follows the older dry lip. Some isolated copper rings
    # turn up on the face too, with a green-yellow halo.
    pepper=cells(m,vec(m,'ADD',scale,vec(m,'SCALE',sn(m,'TexNoise',Vector=scale,Scale=132,Detail=2).outputs['Color'],.00213)),163)
    grouping=remap(m,add(mul(.83,n),mul(.283,v)),.562,.714)
    dead=mul(grouping,remap(m,add(pepper,mul(micro,.197)),.254,.124))
    col=mix(m,mul(grouping,remap(m,pepper,.274,.116,0,.736)),col,'A6954E')
    col=mix(m,dead,col,'703D1F')
    # Isolated copper flecks on the outside margin. Broken, pale halos.
    tips=add(mul(.53,v),add(mul(.341,n),mul(.26,micro)))
    d=cells(m,scale,213)
    stain=remap(m,add(tips,mul(.31,remap(m,d,.285,.108))),1.107,1.268)
    col=mix(m,stain,col,mix(m,remap(m,d,.13,.182),'4D301F','C78645'))
    norm=bump(m,add(add(mul(.43,branches),mul(.31,net)),mul(.2,micro)),.58,.000113)
    norm=bump(m,n,.352,.000353,norm)
    rough=add(add(remap(m,n,.29,.69,.325,.5),mul(.116,face)),mul(.082,edge))
    shade(m,b,col,rough,norm)
    transmit=mix(m,mul(.69,edge),mix(m,.243,col,'A7C93D'),col)
    trans_color(m,transmit,norm)
    b.inputs['Coat Weight'].default_value=.074
    b.inputs['Coat Roughness'].default_value=.291
    setin(m.node_tree,b.inputs['Coat Normal'],norm)

def leaf_kinematics(o,points,uv,i,j,stem,L,rib):
    # New leaf blades open out from the midrib. Mature blades bow under
    # gusts, with a little time lag between the petiole and the tip.
    P0=np.array(points)
    t=np.clip((P0[:,0]-stem)/L,0,1)
    vt,sg,_=np.array(uv).T
    midline=np.array([rib(q) for q in vt])
    w=P0-midline
    def new_shape(name,xyz):
        k=o.shape_key_add(name=name)
        k.data.foreach_set('co',xyz.astype('f').ravel())
        return k
    base=o.shape_key_add(name='Open')
    base.id_data.name=o.name+'_flutter'
    if i<2 and B.STATE in 'BC':
        a=1.219*np.sign(sg)*(1-.194*vt)
        v=P0.copy()
        v[:,1]=midline[:,1]+w[:,1]*np.cos(a)-w[:,2]*np.sin(a)
        v[:,2]=midline[:,2]+w[:,2]*np.cos(a)+w[:,1]*np.sin(a)
        closed=new_shape('Furled',v)
        for f,g in B.frames():
            closed.value=(.386 if j in (1,2) or (i,j)==(1,0) else .979)*(1-opening(i,j,g))
            closed.keyframe_insert(data_path='value',frame=f)
    # Small deflections, proportional to the bending moment of a broad blade.
    v=P0.copy()
    v[:,2]+=L*t*t*.146+P0[:,1]*t*.245
    v[:,1]-=L*t*t*.028
    k=new_shape('Flex',v)
    k.slider_min=-1.31; k.slider_max=1.31
    R=rng(9919+311*i+23*j)
    g=-9; knots=[]
    while g<743:
        knots.append((g,R.uniform(-.48,.46)))
        g+=R.randint(3,10)
    for f,g in B.frames():
        impulse=B.at(knots,g)[0]
        if i<2:
            impulse+=.39*sin(g*1.78+j*1.15)*exp(-((g-155)/5.5)**2)
        elif g>B.PICK:
            dt=g-B.PICK
            impulse+=.914*sin(dt*(1.184+.03*j)-j*.27-.76)*exp(-dt*.148)
        k.value=impulse
        k.keyframe_insert(data_path='value',frame=f)
    B.linear(base.id_data)

def opening(i,j,g):
    phase=(6,-1,-8,0,4,2,2)[j%7]+i*2
    if i==0 and j==3: phase=2
    return B.ease(g+phase,150,165)

def close_leaf(i,j):
    # Alternating minute teeth, worn margin, midrib projecting on both faces.
    R=rng(511+29*i+89*j)
    d=Draw()
    L=R.uniform(.054,.076)
    width=L*R.uniform(.261,.342)
    stem=R.uniform(.018,.034)
    lean=R.uniform(-.19,.164)
    ridge=R.uniform(.074,.17)
    angle=R.uniform(-.52,.487)
    sweep=R.uniform(-.085,.115)
    fold=R.uniform(.19,.49)
    rolled=R.uniform(-.62,.86)
    if (i,j)==(1,0): rolled=-.97; angle=-.284; lean=-.161
    if (i,j)==(1,5):
        rolled=.165; angle=.24; fold=.284; ridge=.076; sweep=.042; lean=.037
    if (i,j)==(0,3): rolled=.849; angle=.268
    if (i,j)==(2,2):
        # The hooked spur carries this blade across the pale sky.
        # Let the point descend beyond the fuller, weathered shoulders.
        rolled=-.253; angle=.092; sweep=.038; fold=.272; lean=-.146
    N=78; K=18
    if B.STATE!='C' and i!=2: N=56; K=16
    if i<2 and (j in (2,4,6) or (i,j)==(0,5)): N=44; K=14
    # The secondary fruit above the blue door has a much smaller
    # projection than either spur viewed from within the canopy.
    remote=(B.STATE=='C' and i==2)
    if remote: N=34; K=10
    tip=V((stem,0,.0033))
    def rib(t):
        # Tip sweeps clear of the folded blade, almost straight on a
        # young leaf. The extension follows the fine pale central vein.
        end=t**6
        under=(i,j)==(2,2)
        return tip+L*V((t+(.106 if under else .059)*end,sweep*sin(pi*t)+end*.013*cos(j),
                        lean*t*t+ridge*sin(pi*t)+end*(-.028 if under else .009+.022*sin(j))))
    d.tube(smooth([(0,0,0),(.34*stem,.00062,.0033),(.73*stem,.00024,.00465),tip],4),
           [.00117,.00079,.000653,.000786],'Stipule',8,.046)
    d.nut(tip-X*.0011,.00082,.00206,X,'Stipule',7)
    d.use('Cupped')
    start=len(d.v)
    uv=[(0,0,0)]*start
    damaged=(i*10+j) in NIBBLED
    bronze=(i*10+j) in BRONZED
    hole=(R.randint(23,48),R.choice((4,6,12,13)))
    if K<18: hole=(round(hole[0]*N/78),round(hole[1]*K/18))
    gnaw=R.uniform(.414,.644)
    if (i,j)==(1,5): hole=(round(.684*N),5); gnaw=.391
    for row in range(N+1):
        t=row/N; cen=rib(t)
        rad=width*max(.003,sin(pi*t)**.68*(1.26-.497*t))
        rad*=1-B.ease(t,.71,.996)*(.463+.099*sin(3*j))
        twist=angle*t+.057*sin(4*pi*t+.42*j)
        bite=R.uniform(.00012,.000516)*(1 if row%2 else -.43)
        for k in range(K+1):
            v=2*k/K-1
            a=abs(v)
            turn=twist+rolled*v*t*t
            w=rad*v*(1+.04*sin(t*17+i+2*v)+.047*sin(4*t+j))
            if k in (0,K): w+=bite*v*sin(pi*t)**.52
            depth=rad*(a**.76*fold-a*a*.29+.009*sin(t*41-2*a)*a+.037*sin(18*t+v*2+j)*a*a+.023*cos(27*t-3*v+i+j)*a)
            du=rad*v*v*.104*sin(t*4)+.36*bite*a**9*sin(pi*t)**.51
            depth+=.0098*rad*a*cos(28*t-5*a+2*i+j)
            # A couple of shallow scallops in the outer margin.
            if (i,j) in ((1,5),(1,0),(0,3),(2,2)):
                g=t-(.251+.057*j)
                w-=rad*v*a**5*(.106*exp(-(g/.028)**2)+.046*exp(-((g-.072)/.019)**2))*(1 if v>0 else 0)
            scar=max(0,((t-.875)*9+.37*v)) if bronze else 0
            if (i,j)==(2,2):
                scar+=1.51*exp(-((t-.807)/.054)**2-((v+.938)/.19)**2)
                scar+=1.13*exp(-((t-.216)/.026)**2-((v-.699)/.092)**2)
                scar+=1.03*exp(-((t-.305)/.026)**2-((v-.742)/.083)**2)
            if damaged:
                h1=(row-hole[0])/2.7
                h2=(k-hole[1])/1.49
                d0=sqrt(h1*h1+h2*h2)
                if d0<1.9:
                    # Incomplete scab on the prominent east-facing hole.
                    burn=1.02+.241*cos(h1*3.51+h2*2.18)
                    if (i,j)==(1,0):
                        burn=1.107+.34*sin(h1*2.7-h2*1.62)+.16*cos(h1-h2*2.83)
                    scar=max(scar,burn*(1-min(1,d0/1.83)**2))
                    if d0<1.43:
                        du+=R.uniform(-.00025,.00027)
                        if abs(k-hole[1])<=1 and abs(row-hole[0])<=2:
                            a0=atan2((k-hole[1]),(row-hole[0])*.5)
                            dist=.0023*gnaw*(1+.163*cos(5*a0)+.067*sin(a0))
                            if (i,j)==(1,0):
                                dist*=.838+.207*cos(2*a0+.43)+.074*sin(3*a0-.67)
                            du+=cos(a0)*dist-(row-hole[0])*L/N
                            w+=sin(a0)*dist-(k-hole[1])*2*rad/K
            d.v.append(cen+V((du,w*cos(turn)-depth*sin(turn),w*sin(turn)+depth*cos(turn))))
            uv.append((t,v,scar))
            if k and row:
                if damaged and ((row-.5-hole[0])/2.18)**2+((k-.5-hole[1])/1.23)**2<1: continue
                end=len(d.v)-1
                d.face((end-K-2,end-1,end,end-K-1))
    segments=16 if remote else 40
    d.tube([rib(q/segments) for q in range(segments+1)],[.000434,.000311,.000234,.000171,.000119,.000024],
           'Midrib',6,.06)
    o=d.emit('Spur_leaf_%d_%02d'%(i,j))
    uv.extend([(0,0,0)]*(len(d.v)-len(uv)))
    attr(o.data,P+'lamina',uv,'FLOAT_VECTOR')
    attr(o.data,P+'cuticle',d.v,'FLOAT_VECTOR')
    leaf_kinematics(o,d.v,uv,i,j,stem,L,rib)
    return o

def petals():
    m,b=base_mat('Petal','FFFCF5',.51,.436)
    # Pearl white at the lip, a little yellow-green reflected up from
    # the disc in each throat. Fine low ridges radiate out from the claw.
    uv=attrib(m,P+'cup','Vector')
    u=sn(m,'SeparateXYZ',Vector=uv).outputs[0]
    p=vec(m,'MULTIPLY',uv,(1.63,6.05,1.))
    colour=sn(m,'ObjectInfo').outputs['Random']
    vein=noise(m,p,2.23,2)
    tint=mathn(m,'ADD',u,mathn(m,'MULTIPLY',vein,.23))
    lip=mix(m,colour,'F7F7EE','FFFCFA')
    throat=mix(m,colour,'C2B659','D8BF85')
    col=mix(m,remap(m,tint,.18,.51),throat,lip)
    norm=bump(m,vein,.61,.00018)
    shade(m,b,col,remap(m,vein,.28,.69,.41,.57),norm)
    trans_color(m,col,norm)

def palette():
    global RELIEF
    before=set(bpy.data.images)
    M['Bark']=assets.pbr(P+'Bark',GRAIN,mapping='uv',scale_m=.685,break_tiling=0,
                         value=.34,tint=(1.22,1.0,.88),saturation=.75,
                         bump_strength=.93,variation=.15,ao=.76)
    height=assets.image(assets.path(GRAIN,'disp'),'Non-Color')
    a=np.empty(len(height.pixels),np.float32)
    height.pixels.foreach_get(a)
    RELIEF=a.reshape(height.size[1],height.size[0],4)[:,:,0].copy()
    for img in set(bpy.data.images)-before: img.name=P+GRAIN+'_'+img.name
    if (Path.home()/'work/supply/TREE.json').exists():
        supplied.take('TREE',lambda name: blade_materials(),blade_materials)
    else: blade_materials()
    for name,c in [('Sapwood','947457'),('Heartwood','72523A'),('Splinter','48362B'),
                   ('Twig','634432'),('Bud','804831'),('Pore','C8AE7F'),
                   ('Pistil','CFCC76'),('Filament','E4DEB6'),('Anther','412023'),
                   ('Pink','CF7A74'),('Calyx','733F20'),('Dry','936232')]:
        base_mat(name,c)
    if B.STATE=='A': petals()
    woodskin()
    if B.STATE=='C': fruit_skin()

# -------- old trunk and three permanent limbs
def trunk_material():
    # Use the photographed crack walls and normals under the individual
    # tree's scars, lichens and the splash line at the foot of the trunk.
    m=M['Bark'].copy()
    m.name=P+'Grafted_stock'
    M['Stock']=m
    bs=m.node_tree.nodes['ASSET_bsdf']
    def source(s): return bs.inputs[s].links[0].from_socket
    def add(a,b): return mathn(m,'ADD',a,b)
    def mul(a,b): return mathn(m,'MULTIPLY',a,b)
    norm=source('Normal')
    col=source('Base Color')
    rough=source('Roughness')
    p=sn(m,'TexCoord').outputs['Object']
    z=sn(m,'SeparateXYZ',Vector=p).outputs['Z']
    n=noise(m,p,11,4)
    f=noise(m,p,59,4,.64)
    crust=noise(m,p,343,3,.61)
    # A separate projection beneath the graft keeps the grain from
    # stretching down the steep sides of the buttresses. Reuse both maps.
    tc=vec(m,'MULTIPLY',p,(2.61,2.61,1.37))
    def boxmap(key):
        im=sn(m,'TexImage',Vector=tc)
        im.image=m.node_tree.nodes['ASSET_'+key].image
        im.projection='BOX'
        im.projection_blend=.39
        return im.outputs['Color']
    root=remap(m,add(z,mul(n,.08)),.747,.604)
    bark=mix(m,1.,boxmap('color'),(.361,.296,.269,1),'MULTIPLY')
    col=mix(m,root,col,bark)
    g=bump(m,boxmap('disp'),.83,.0075)
    grain=vec(m,'ADD',vec(m,'SCALE',norm,mathn(m,'SUBTRACT',1,root)),vec(m,'SCALE',g,root))
    norm=sn(m,'VectorMath',Vector=grain)
    norm.operation='NORMALIZE'
    norm=norm.outputs[0]
    co=attrib(m,P+'crust')
    rot=attrib(m,P+'cavity')
    graft=attrib(m,P+'graft')
    range_1=remap(m,add(n,mul(.22,f)),.407,.743,.58,1.204)
    col=mix(m,.91,col,range_1,'MULTIPLY')
    # Sun-baked faces, reddish exposed cambium along a few scales.
    # Colour changes cross the longitudinal ridges and collect in the
    # same short fractures that break up the displaced outer surface.
    flags=sn(m,'SeparateXYZ',Vector=attrib(m,P+'plates','Vector'))
    age,split,lip=flags.outputs
    ash=remap(m,add(add(mul(.79,f),mul(.79,n)),mul(age,.45)),1.014,1.279)
    heat=remap(m,add(mul(age,.57),add(mul(f,.53),mul(n,.31))),.66,1.036)
    col=mix(m,mul(heat,.607),col,(1.92,.998,.671,1),'MULTIPLY')
    col=mix(m,mul(ash,.27),col,mix(m,f,'514C42','A7997D'))
    col=mix(m,mul(lip,.47),col,(1.44,1.34,1.19,1),'MULTIPLY')
    scar=remap(m,add(split,mul(f,.411)),.478,1.06)
    col=mix(m,scar,col,(.294,.221,.195,1),'MULTIPLY')
    rough=add(mul(rough,.962),mul(ash,.076))
    col=mix(m,rot,col,'110D09')
    # Callused line of union, broken ridges on the rootstock.
    healing=remap(m,add(graft,mul(f,.87)),.769,1.237)
    col=mix(m,mul(healing,.219),col,mix(m,crust,'482916','AC7C54'))
    norm=bump(m,mul(crust,healing),.77,.00076,norm)
    # Grey-green foliose patches. Only a small fraction of any one area
    # carries crust. Keep holes between rosettes and pale upturned rims.
    coverage=add(mul(co,.78),add(mul(f,.81),mul(crust,.38)))
    edge=remap(m,coverage,1.116,1.195)
    inside=remap(m,coverage,1.201,1.29)
    lobe=cells(m,vec(m,'ADD',p,vec(m,'SCALE',sn(m,'TexNoise',Vector=p,Scale=302,Detail=3).outputs['Color'],.00215)),291,'DISTANCE_TO_EDGE')
    dots=cells(m,p,205)
    scale=remap(m,lobe,.02,.135,.82,1.09)
    shield=mix(m,remap(m,add(f,mul(n,.26)),.43,.827),'6A6754','A6A383')
    shield=mix(m,1.,shield,scale,'MULTIPLY')
    shield=mix(m,remap(m,dots,.21,.08),shield,'66523A')
    bark=mix(m,inside,'B4AC91',shield)
    col=mix(m,edge,col,bark)
    rough=mix(m,edge,rough,(.917,)*4)
    norm=bump(m,mul(edge,add(scale,mul(.62,crust))),.58,.00147,norm)
    line=add(z,add(mul(f,.053),mul(n,.074)))
    dust=remap(m,line,.661,.568)
    col=mix(m,dust,col,(.51,.43,.35,1),'MULTIPLY')
    if B.STATE=='A':
        # Distances to three of LIFE's jets at soil contact, not the
        # airborne sheet. The outside ones splash the exposed north root.
        distance=vec(m,'DISTANCE',p,B.WATER_ZONE)
        for j in (9,6,0):
            lo,hi=0.,.42
            for step in range(13):
                t=(lo+hi)/2
                contact=B.jet(j,49,t)
                if contact.z>B.SOIL_Z: lo=t
                else: hi=t
            distance=mathn(m,'MINIMUM',distance,vec(m,'DISTANCE',p,contact))
        hit=key_socket(m,sn(m,'Value').outputs[0],[(42,0),(45,.127),(51,.63),(59,.87),(66,1)])
        hit.node.label='Splash front'
        near=remap(m,add(distance,mul(.052,f)),.204,.094)
        speckle=cells(m,vec(m,'ADD',p,vec(m,'SCALE',sn(m,'TexNoise',Vector=p,Scale=52,Detail=2).outputs['Color'],.006)),61)
        onset=add(mul(f,.873),add(mul(.61,crust),speckle))
        mark=remap(m,mathn(m,'SUBTRACT',onset,mul(.592,hit)),.679,.474)
        patch=remap(m,mathn(m,'SUBTRACT',add(distance,mul(.044,f)),mul(.115,hit)),.063,.022)
        wet=mul(near,mul(remap(m,hit,0,.182),mathn(m,'MAXIMUM',mark,patch)))
        col=mix(m,wet,col,(.369,.297,.274,1),'MULTIPLY')
        rough=mix(m,wet,rough,(.204,)*4)
        setin(m.node_tree,bs.inputs['Coat Weight'],mul(wet,.386))
        bs.inputs['Coat Roughness'].default_value=.136
    shade(m,bs,col,rough,norm)


def _bark_plates(angle,z):
    """The growth of the stock pulls old bark apart. Unequal islands of
    bark share a groove and have a slightly raised, sun-whitened lip."""
    u=angle*(31/tau)+.23*np.sin(z*13+3*angle)+.058*np.sin(z*72+9*angle)
    v=z*8.1+.128*np.sin(9*angle+z*9)+.057*np.sin(26*angle-z*21)
    # Voronoi distances on a cylinder. Distort the splits down to the
    # length of a chip. Keep both the age and location of each island.
    rg=np.random.default_rng(6289)
    fields=rg.uniform(.027,.973,(31,26,4))
    a=np.full(u.shape,10.)
    b=a.copy()
    age=np.zeros_like(a)
    side=np.zeros_like(a)
    cu=np.floor(u).astype(int)
    cv=np.floor(v).astype(int)
    for du in (-1,0,1):
        for dv in (-1,0,1):
            x,y=cu+du,cv+dv
            fx,fy,fa,fr=fields[x%31,y%26].transpose(2,0,1)
            d=np.hypot(x+fx-u,y+fy-v)
            age=np.where(d<a,fa,age)
            side=np.where(d<a,(v-y-fy)*(fr-.35),side)
            b=np.minimum(b,np.maximum(a,d))
            a=np.minimum(a,d)
    diff=b-a
    split=np.clip(1.-diff/.177,0,1)**1.4
    ramp=np.clip((z-.552)*7,0,1)
    lip=np.clip(1.-abs(diff-.192)/.149,0,1)*age
    delta=(.012*(age-.5)+.008*side+.0034*lip-.0107*split)*ramp
    return delta,np.stack((age,split,lip),axis=2).reshape(-1,3)

def _scales(stock,angle,zz,k):
    # Actual splinters slightly undercut the silhouette at the plates.
    # Build from the face they cover, key both ends back under that face.
    R=rng(10875)
    pts=np.asarray(stock.v).reshape(-1,k,3)
    d=Draw()
    d.use('Stock')
    chips=[]
    for j in range(100):
        if j<29:
            t=R.uniform(.699,1.211); z=R.uniform(.639,1.48)
        elif j<68:
            t=R.uniform(4.133,4.65); z=R.uniform(.702,2.19)
        else:
            t=R.uniform(0,tau); z=R.uniform(.673,2.108)
        h=np.argmin(abs(zz-z))
        c=int(np.argmin(abs(angle[h]-t)))
        # Pick an exposed lip rather than the trough between two ridges.
        center=V(B.trunk(zz[h])[0])
        c=max(range(c-2,c+3),key=lambda n:(V(pts[h,n%k])-center).length)
        length=R.randrange(4,10)*R.choice((-1,1,1))
        step=R.choice((-1,0,0,1))
        width=R.choice((1,1,2))
        cut=R.choice((0,1))
        tilt=R.uniform(-.003,.003)
        lift=R.uniform(.0042,.0116)
        age=R.uniform(.23,.96)
        start=len(d.v)
        for l,f in enumerate((0,.41,.77,.94,1.05)):
            row=h+round(length*f)
            for v in (-1,0,1):
                n=(c+v*width+round(f*step))%k
                a=row-(v*cut if l>=3 else 0)
                p=V(pts[a,n])
                dr=(-.004,.0028,lift*.91,lift*.79,-.007)[l]+v*tilt-.0026*v*v
                if l==4: dr-=.002
                p.z+=R.uniform(-.0024,.0024) if l!=4 else -.003
                if v:
                    mid=V(pts[a,(n-v*width)%k])
                    mid.z=p.z
                    p=p.lerp(mid,(.08,.12,.17,.46,.56)[l])
                center=V(B.trunk(p.z)[0])
                v0=p-center
                r=v0.length+dr
                if .903<p.z<1.797: r=max(.1991,min(.2334,r))
                p=center+v0.normalized()*r
                d.v.append(tuple(p))
                chips.append((age,.74 if l==4 else 0.,.71 if l==3 else .03))
                if v>-1 and l:
                    e=len(d.v)-1
                    face=(e-4,e-3,e,e-1)
                    ux=.76+angle[h,c%k]/pi
                    vy=zz[h]/1.366+f*.04
                    uv=((ux,vy-.01),(ux+.012,vy-.01),(ux+.012,vy),(ux,vy))
                    if length<0: face=face[::-1]; uv=uv[::-1]
                    d.face(face,uv)
        # Splinter sides fold under into the dark old bark.
        for off in (0,2):
            row=[start+off+i*3 for i in range(5)]
            for u in range(1,4):
                p=V(d.v[row[u]])
                v=p-V(B.trunk(p.z)[0])
                p-=v.normalized()*min(.016,max(0,v.length-.1992)) if .903<p.z<1.797 else v.normalized()*.016
                d.v.append(tuple(p))
                chips.append((.27,.92,0))
            q=len(d.v)-3
            base=[row[0],q,q+1,q+2,row[-1]]
            for l in range(4):
                face=tuple(dict.fromkeys((row[l],row[l+1],base[l+1],base[l])))
                d.face(face if (off==0)==(length>0) else face[::-1],
                       [(ux+.009*j,vy+.01*l) for j in range(len(face))])
    o=d.emit('Sloughing_bark')
    attr(o.data,P+'plates',chips,'FLOAT_VECTOR')

def trunk():
    trunk_material()
    d=Draw(); d.use('Stock')
    # One continuous skin over the buttresses. The root tongues break out
    # in separate smaller roots, crossing, dipping below the soil and back.
    k=240
    us=np.arange(k)/k
    zz=np.r_[np.linspace(B.SOIL_Z-.026,.679,53,endpoint=False),
             np.linspace(.679,1.82,153,endpoint=False),np.linspace(1.82,B.FORK_Z+.105,59)]
    rows=len(zz)
    t,z=np.meshgrid(tau*us,zz)
    ang=t+.066*np.sin(6*z+2*t)+.067*np.sin(3*z+t)+.018*np.cos(17*z+4*t)
    u=t/pi+.096+.034*np.sin(3*z+4*t)+.011*np.cos(z*9-t)+.003*np.sin(24*z+8*t)
    v=z/1.365+.076+.018*np.cos(t*3+z*4)+.01*np.sin(t*6+z*7)
    def gauss(a,w=1): return np.exp(-(a/w)**2)
    def local(az,w,cz,h):
        return np.hypot((2*np.sin((ang-az)/2))/w,(z-cz)/h)
    r=np.array([[B.trunk(w)[1]] for w in zz])
    r=np.clip(r,.211,.221)
    growth=.006*np.sin(4*ang+z*4.7)+.004*np.cos(6*ang-z*3.6)+.003*np.sin(9*t-z*7)
    r=r+growth+.005*np.sin(z*8.7+ang)*np.cos(t+.61)
    # Little shoulders rolling into the earth, broad at the surface.
    # They are short and rounded on a tree grown in a ring all its life.
    foots=[(.41,.071,.094),(.83,.057,.078),(1.567,.114,.137),(2.37,.091,.152),
           (2.658,.093,.105),(3.314,.106,.132),(4.15,.085,.102),(5.075,.078,.148),(5.794,.094,.126)]
    depth=np.clip((.747-z)/.249,0,1.0)
    butt=np.zeros_like(t)
    for j,(angle,length,width) in enumerate(foots):
        a=.717+.029*sin(j*71.43)
        d0=np.clip((a-z)/(a-.501-.007*cos(j*17.83)),0,1)
        curve=.061*np.cos((z-.493)*24+j)+.029*np.sin(z*57-j)
        dist=2*np.sin((ang-angle-curve)/2)
        exponent=3.49+.89*sin(j*2.34)
        swell=d0**exponent*(exponent+1-exponent*d0)
        butt+=length*gauss(dist,width*(2.09-.598*depth))*swell
        butt+=.008*gauss(dist-width*.786,width*.237)*swell
    graft_line=z-.633+.024*np.sin(t*2+.527)+.018*np.sin(t*5)+.004*np.sin(t*11-.67)
    graft=gauss(graft_line,.016)*(.558+.231*np.sin(t+1.24)+.147*np.sin(t*3+1.92))
    union=gauss(graft_line-.004,.057)*(.616+.374*np.sin(t*2-2.68))
    base=.033*union+.013*graft-.007*gauss(graft_line+.018,.007)*(.5+.42*np.cos(t*5-.31))
    r+=butt+base+depth**2*(.013+.011*np.sin(t*4))+.018*depth
    v-=(butt*.507+.316*base)/1.27
    u+=.01*np.sin(ang*7+z*15)*depth
    # The old pruning wounds have raised rims and real concave interiors.
    cavity=np.zeros_like(z)
    for a,cz,w,h in [(2.81,.824,.205,.083),(1.213,1.934,.24,.112)]:
        dist=local(a,w,cz,h)
        dist*=1+.05*np.sin(5*t+z*85)+.03*np.cos(t*39-z*30)
        r+=.029*gauss(dist-1,.39)-.061*gauss(dist,.723)
        cavity+=np.clip((.94-dist)*1.57,0,1)
        u-=.014*gauss(dist,.96)*np.sin(t-a)
    # Collar spreading out round the wood of the three scaffold branches.
    growth=np.clip((z-1.84)/.546,0,1)
    r+=growth**1.75*(.019+.026*np.sin(3*ang+.2)+.009*np.cos(7*t+z))
    r-=.117*np.clip((z-2.268)/.162,0,1)**2
    flare=gauss(local(3.226,.56,2.09,.182),1)
    r+=.031*flare
    hr,wr=RELIEF.shape
    iu=(u*wr).astype(int); iv=(v*hr).astype(int)
    sample=lambda x,y:RELIEF[(iv+y)%hr,(iu+x)%wr]
    tex=sample(0,0)*.4+.15*(sample(4,0)+sample(-4,0)+sample(0,4)+sample(0,-4))
    r+=(.026-.018*depth)*(tex-.687)+.0023*np.sin(17*t+13*z)*np.cos(5*t-23*z)
    offset,plates=_bark_plates(ang,z)
    r+=offset
    band=np.clip((z-.855)/.047,0,1)*np.clip((1.858-z)/.053,0,1)
    r+=band*(np.clip(r,.1995,.233)-r)
    x0,y0,_=np.array([B.trunk(float(z))[0] for z in zz]).T
    x=x0[:,None]+r*np.cos(ang)
    y=y0[:,None]+r*np.sin(ang)
    # The lichens stay on the same cambium, hidden in places by lodged dirt.
    blooms=[(1.566,.773,.188,.088),(2.572,1.385,.264,.111),(2.836,1.478,.225,.117),
            (2.175,1.786,.177,.095),(3.171,.976,.226,.127),(.959,1.248,.231,.13),
            (.093,1.73,.266,.17),(4.1,1.759,.289,.109),(5.997,.802,.332,.083)]
    assert len(blooms)==LICHENS
    moss=np.zeros_like(t)
    for i,(az,cz,w,h) in enumerate(blooms):
        for j in range(5):
            rad=local(az+w*.69*cos(j*3.53+i),w*.65,cz+.63*h*sin(j*1.83),h*.62)
            moss=np.maximum(moss,gauss(rad,1.06))
    d.v=list(zip(x.ravel(),y.ravel(),z.ravel()))
    for j in range(1,rows):
        for i in range(k):
            a=(j-1)*k+i; b=(j-1)*k+(i+1)%k
            s=2 if i==k-1 else 0
            uv=((u[j-1,i],v[j-1,i]),(u[j-1,b%k]+s,v[j-1,b%k]),
                (u[j,b%k]+s,v[j,b%k]),(u[j,i],v[j,i]))
            d.face((a,b,b+k,a+k),uv)
    d.face(list(range(k*(rows-1),k*rows)))
    trunk=d.emit('Bark_old_graft')
    attr(trunk.data,P+'plates',plates,'FLOAT_VECTOR')
    _scales(d,ang,zz,k)
    attr(trunk.data,P+'crust',moss.ravel())
    attr(trunk.data,P+'cavity',cavity.ravel())
    attr(trunk.data,P+'graft',graft.ravel())
    foliose(d,blooms[0],k)
    d=Draw()
    R=rng(11)
    for i,(a,length,w) in enumerate(foots):
        radial=polar(a+.057*cos(i));side=Z.cross(radial)
        p=radial*.237
        multi=0 if i in (0,1) else R.choice((1,1,2,2))
        for j in range(multi):
            L=R.uniform(.164,.293)-j*.043
            end=R.uniform(-.071,.12)
            h=R.uniform(.023,.036)
            start=p+side*R.uniform(-.029,.023)
            pts=[start+Z*.549]
            for m in range(1,10):
                t=m/9
                q=p+radial*(L*t)+side*(end*t+.025*cos(t*8+i*2+j)*sin(pi*t))
                height=B.SOIL_Z+.046*(1-t)**2-.019*t+.009*sin(14*t+i+j)
                pts.append(q+Z*(max(.483,height) if m<9 else .478))
            d.tube(smooth(pts,2),[.042,h*1.043,h*.876,h*.624,h*.37,.0021],
                   'Stock',11,.161,seed=17*i+j)
            for k in range(2):
                p0=pts[R.randint(3,6)]
                length=R.uniform(.062,.151)
                r=R.uniform(.006,.014)
                q=polar(a+R.uniform(.322,.916)*(-1 if k else 1))*length
                chain=[p0]+[p0+t*q+side*(.012*sin(13*t+k)) for t in (.19,.394,.56,.68,.853,1)]
                for idx,point in enumerate(chain[1:]):
                    point.z=B.SOIL_Z-.011+.017*(1-idx/6)+.007*sin(idx*1.52+i)
                chain[-1].z=.484
                d.tube(smooth(chain,2),[r*1.43,r,r*.931,r*.49,.0025],'Stock',7,.152,seed=14*i+k)
    for i in range(11):
        a=R.choice((1.47,1.83,2.21,2.83,3.3,4.51,5.93))+R.uniform(-.19,.18)
        start=polar(a)*R.uniform(.293,.392)+Z*.49
        forward=polar(a+R.uniform(-.24,.23))
        cross=Z.cross(forward)
        l=R.uniform(.069,.159); end=R.uniform(-.076,.12)
        thick=R.uniform(.0026,.0067)
        pts=[start]
        for j in range(1,11):
            t=j*.1
            bend=sin(t*pi)
            offset=end*t+.009*sin(t*10+i)*bend
            pt=start+forward*(t*l)+cross*offset+Z*(.012+.003*cos(j))*bend
            pts.append(pt)
        d.tube(smooth(pts,2),[thick,thick*.87,thick*.52,.0011],'Stock',6,.10,seed=58+i)
    for p in d.v: p.z=max(p.z,.471)
    d.emit('Buried_roots')

def foliose(stock,site,k):
    """Curled, grey-green edges of the patch that passes nearest the boy.
    Every little lobe grows from the actual, displaced plate beneath it.
    Positions are the same in all four states."""
    from mathutils.bvhtree import BVHTree
    m,b=base_mat('Shield_lichen','978E6F',.846)
    co=sn(m,'TexCoord').outputs['Object']
    age=noise(m,co,70,3)
    crust=noise(m,co,522,3,.624)
    disk=cells(m,co,369)
    lip=attrib(m,P+'rim')
    col=mix(m,remap(m,age,.285,.693),'6C6750','A6A383')
    col=mix(m,remap(m,disk,.239,.077),col,'504835')
    col=mix(m,.89,col,remap(m,crust,.314,.724,.61,1.314),'MULTIPLY')
    col=mix(m,lip,col,'C5BFA2')
    col=mix(m,sn(m,'NewGeometry').outputs['Backfacing'],col,'524A34')
    shade(m,b,col,.859,bump(m,crust,.814,.00119))
    # Ray queries on the small strip of wood between the graft and .90m.
    pts=np.array(stock.v).reshape(-1,k,3)
    z=pts[:,0,2]
    strip=pts[(z>=.611)&(z<.914),38:87,:].reshape(-1,3)
    tree=BVHTree.FromPolygons(strip,[(i,i+1,i+50,i+49) for i in range(len(strip)-49) if i%49!=48])
    az,cz,w,h=site
    R=rng(9056)
    d=Draw(); d.use('Shield_lichen')
    edge=[]
    for i in range(LICHEN_FRILLS):
        j=i%5
        lon=az+w*.69*cos(j*3.53)
        height=cz+.63*h*sin(j*1.83)
        a=R.uniform(0,tau)
        t=R.uniform(.163,1.073)
        theta=lon+w*t*cos(a)*.485
        z=height+h*t*sin(a)*.461
        radial=polar(theta)
        point,n,_,_=tree.ray_cast(V(B.trunk(z)[0])+radial*.332,-radial)
        if point is None: continue
        e=unit(Z.cross(n))
        v=n.cross(e)
        aa=a+R.uniform(-.75,.75)
        direction=e*cos(aa)+v*sin(aa)
        side=n.cross(direction)
        length=R.uniform(.00326,.008)
        width=R.uniform(.00161,.00362)
        lift=R.uniform(.00058,.00249)
        roll=R.uniform(-.0014,.0014)
        for j,(q,scale,up) in enumerate([(0,.294,-.00104),(.41,.746,.00047),(.86,1,lift*.75),(1,.766,lift)]):
            start=len(d.v)
            for u in (-1,-.326,.326,1):
                dz=up+(roll*u+.00062*u*u)*q+R.uniform(-.00046,.00046)
                r=length*(q-.164*u*u*q)+R.uniform(-.00068,.00058)
                if j<2 and u==-.326:
                    d.v.append(point+n*(-.00128 if j==0 else .00032))
                else:
                    d.v.append(point+direction*r+side*width*u*scale+n*dz)
                edge.append(.38*max(0,q-.743)*3.4)
            if j:
                for p in range(start,start+3):
                    d.face((p-4,p,p+1,p-3))
    o=d.emit('Foliose')
    attr(o.data,P+'rim',edge)

def new_wood():
    # On narrow laterals the plated bark gives way to smooth last-year
    # growth. Preserve the old plates on the stubs cut from heavy wood.
    m=M['Bark']
    b=m.node_tree.nodes['ASSET_bsdf']
    def src(k):return b.inputs[k].links[0].from_socket
    aged,normal=src('Base Color'),src('Normal')
    co=sn(m,'TexCoord').outputs['Object']
    young=attrib(m,P+'tip')
    clouds=noise(m,co,29,3)
    scales=noise(m,co,219,2)
    tone=mathn(m,'ADD',mathn(m,'MULTIPLY',clouds,.72),mathn(m,'MULTIPLY',scales,.28))
    color=ramp(m,tone,[(.26,'39231C'),(.407,'58372B'),(.618,'78543D'),(.74,'9B795D')])
    bark=mix(m,young,aged,color)
    layer=vec(m,'ADD',vec(m,'SCALE',normal,mathn(m,'SUBTRACT',1,young)),
              vec(m,'SCALE',bump(m,scales,.647,.00156),young))
    n=sn(m,'VectorMath',Vector=layer)
    n.operation='NORMALIZE'
    shade(m,b,bark,bump=n.outputs[0])
    m=M['Twig']
    b=m.node_tree.nodes.get('Principled BSDF')
    co=attrib(m,P+'rind','Vector')
    a=noise(m,co,8.2,2)
    b1=noise(m,co,147,2)
    color=mix(m,remap(m,a,.32,.69),'452920','81583A')
    bark=mix(m,.852,color,remap(m,b1,.27,.736,.6,1.426),'MULTIPLY')
    shade(m,b,bark,remap(m,b1,.29,.69,.46,.78),bump(m,b1,.62,.00061))

def rind(d,pts,prof,m,k,seed,collars=(),roughness=1.):
    """A tapering old limb with lenticular knots, growth ridges and relief
    sampled directly from the UVs of each bark plate."""
    d.use(m)
    r=rng(233+seed)
    length=sum((a-b).length for a,b in zip(pts,pts[1:]))
    knots=[(loc,r.uniform(.014,.065),r.uniform(.14,.32),r.random()*tau) for loc in collars]
    start=len(d.v)
    x,y=basis(pts[1]-pts[0])
    cross=np.arange(k)*tau/k
    dist=0
    high=max(prof)
    h,w=RELIEF.shape
    prev=None
    for j,p in enumerate(pts):
        t=j/(len(pts)-1)
        if j: dist+=(p-pts[j-1]).length
        axis=unit(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)])
        y=unit(axis.cross(x)); x=y.cross(axis)
        radius=at(prof,t)
        if not hasattr(d,'tip'): d.tip=[]
        d.tip.extend([B.ease(radius,.039,.008)]*k)
        a=cross+.063*np.cos(2*cross+seed+dist*6.7)+.043*np.sin(3*cross+dist*10)
        swell=.051*np.sin(2*a+dist*3.3)+.044*np.sin(a*5-dist*4+seed*9.3)
        swell+=.032*np.sin(4*a+dist*22)+.024*np.cos(7*a+dist*11.6+seed)
        swell+=.029*sin(dist*27+seed)+.04*sin(dist*12+seed*6)
        # Monotone angular unwrap. Follow the ridge through the bend
        # without pinching the bark to a line on the convex shoulder.
        u=(a*.69+cross*.31)/tau+.009*np.sin(2*a+dist*4.31)+.004*np.sin(a*3+dist*7.68+seed)+seed*.234
        u+=.013*sin(dist*3.21+seed*4.08)
        v=dist/max(.41,min(.876,high*8.713))+.011*np.cos(a*3+dist*4)+.013*np.sin(a*2-dist*4.7)+.971*seed
        for loc,spread,strength,phi in knots:
            width=spread*(.6+high*6.5)
            direction=np.cos(a-phi)
            knot=(t-loc)*length/width+.25*direction
            swell+=strength*(.74+.48*direction)*np.exp(-knot*knot)
            u+=.012*np.sin(a-phi)*np.exp(-.43*knot*knot)
        # The last, smooth growth retains much smaller pores.
        height=RELIEF[(v*h).astype(int)%h,(u*w).astype(int)%w]
        r0=radius*(1+roughness*swell)+min(radius*.207,.0137)*(height-.658)
        warp=.008*np.sin(a*4-dist*7.1)*min(1,radius/.081)
        xyz=np.array(p)+np.outer(r0*np.cos(a),x)+np.outer(r0*np.sin(a),y)+np.outer(warp,axis)
        d.v.extend(xyz)
        if j:
            base=start+k*(j-1)
            for q in range(k):
                q1=(q+1)%k
                a1=base+q; b1=base+q1
                shift=int(q1==0)
                d.face((a1,b1,b1+k,a1+k),(
                     (prev[0][q],prev[1][q]),(prev[0][q1]+shift,prev[1][q1]),
                     (u[q1]+shift,v[q1]),(u[q],v[q])))
        prev=u,v
    d.face(list(range(start+k*(len(pts)-1),len(d.v))))

def cutwood():
    m,bs=base_mat('Old_endgrain','96755A',.79)
    uv=sn(m,'TexCoord').outputs['UV']
    c=noise(m,uv,3.7,4)
    fine=noise(m,uv,36,4)
    center=(.485,.522,0)
    radial=vec(m,'DISTANCE',uv,center)
    r=mathn(m,'ADD',radial,mathn(m,'MULTIPLY',c,.115))
    lines=mathn(m,'FRACT',mathn(m,'MULTIPLY',r,17.57))
    a=ramp(m,remap(m,r,.079,.497),[(0,'573B24'),(.189,'977C60'),(.52,'987452'),
                                      (.74,'B5A179'),(.906,'856D4B'),(.988,'302213')])
    patina=mix(m,.94,a,remap(m,fine,.25,.77,.362,1.59),'MULTIPLY')
    rings=mix(m,.684,patina,remap(m,lines,.725,1,1,.28),'MULTIPLY')
    # A few coarse checks: a deep one into the heart, fine ones at the lip.
    xy=sn(m,'SeparateXYZ',Vector=vec(m,'SUBTRACT',uv,center))
    phi=mathn(m,'ARCTAN2',xy.outputs[1],xy.outputs[0])
    phi=mathn(m,'ADD',phi,mathn(m,'MULTIPLY',c,.281))
    phi=mathn(m,'ADD',phi,mathn(m,'MULTIPLY',fine,.119))
    checks=mathn(m,'FRACT',mathn(m,'MULTIPLY',phi,1.73))
    depth=remap(m,r,.418,.199,.21,.02)
    crack=remap(m,mathn(m,'SUBTRACT',checks,depth),-.082,.005,1,0)
    crack=mathn(m,'MULTIPLY',crack,remap(m,c,.317,.679,.12,.883))
    col=mix(m,crack,rings,'291A13')
    h=mathn(m,'SUBTRACT',mathn(m,'ADD',fine,mathn(m,'MULTIPLY',lines,.29)),crack)
    shade(m,bs,col,.76,bump(m,h,.734,.00137))

def old_cuts(arms):
    cutwood()
    d=Draw(); R=rng(736)
    for i,(arm,t,off,r) in enumerate([(1,.151,(-.216,.116,.061),.078),(0,.331,(.057,.163,.115),.051),
                     (2,.493,(-.112,.07,.11),.038),(2,.219,(-.178,.189,.13),.062)]):
        # Terminate each stub in an uneven torus of old bark turning
        # inwards over the rim. Each year's sapwood partly closes the wound.
        a=at(arms[arm],t); b=a+V(off); u=unit(b-a)
        x,y=basis(u); n=32
        d.use('Bark')
        swell=(.667,.781,.691,.721)[i]
        profile=[(1.72,-1),(1.35,-.67),(1.121,-.364),(1.11,-.257),(1.12,-.094),
                 (1.,0),(.9,.061),(swell,.099),(swell*.887,.048),(swell*.821,-.05)]
        start=len(d.v)
        for j,(w,h) in enumerate(profile):
            for k in range(n):
                phi=tau*k/n
                radial=cos(phi)*x+sin(phi)*y
                g=1+.096*sin(3*phi+i*2)+.051*cos(4*phi+j*.4)+R.uniform(-.032,.032)
                z=h+.021*sin(6*phi+i*8)+.034*cos(4*phi+j*.18)+R.uniform(-.022,.029)
                if i==3: z+=R.uniform(-.116,.11)
                axial=b+u*z*r if j>4 else a.lerp(b,1+h)-Z*(.03*sin(h*pi)**2)
                d.v.append(axial+r*w*g*radial)
            if j:
                d.bridge(start+n*(j-1),start+n*j,n,i*.172,j*.0763+i*.191,.84,.0763)
        d.use('Old_endgrain')
        center=b-u*r*.049
        prev=start+(len(profile)-1)*n
        def uv(ix):
            q=V(d.v[ix])-center
            return (.5+.53*q.dot(x)/(r*swell),.5+.53*q.dot(y)/(r*swell))
        for j in range(1,7):
            base=len(d.v)
            for k in range(n):
                p=V(d.v[prev+k])
                q=center.lerp(p,1-j/6.25)
                q-=u*r*(.11*(j/6)**.675+.019*R.random())
                d.v.append(q)
            for k in range(n):
                m=(k+1)%n
                inds=(prev+k if j==1 else base-n+k,prev+m if j==1 else base-n+m,base+m,base+k)
                d.face(inds,[uv(z) for z in inds])
        d.face(list(range(base,base+n)),[uv(z) for z in range(base,base+n)])
        for j in range(4+i):
            phi=R.random()*tau
            direction=x*cos(phi)+y*sin(phi)
            low=R.uniform(.12,.52)
            p=center+r*swell*direction*low-u*r*.119
            q=center+r*swell*direction*.936
            d.tube([p,(q+p)*.5+x*.0028-u*r*.017,q],[.000337,.00156,.00205],'Splinter',4)
        if i==SCARS:
            for j in range(15):
                phase=R.uniform(0,tau)
                nor=x*cos(phase)+y*sin(phase)
                p=center+nor*r*R.uniform(.24,.964)
                end=p+u*R.uniform(.011,.053)+nor*.0043
                d.tube([p-u*.017,p,end],[.0075,.0046,.00032],R.choice(['Splinter','Heartwood','Bark']),6,.18,seed=j)
    d.emit('Pruning_knuckle')

def framework():
    root=V(B.trunk(B.FORK_Z)[0])
    paths=[
    [root-Z*.123,(.048,-.076,2.42),(.357,.021,2.59),(.682,.078,2.628),(.96,.211,2.607),
      (1.21,.486,2.658),(1.55,.462,2.573),(1.89,.543,2.74),(2.063,.691,2.92),(2.46,.79,3.02),B.LIMBS[0]],
    [root-Z*.15,(-.103,-.086,2.56),(-.126,-.01,2.785),(-.188,-.18,3.076),(-.058,-.225,3.41),
     (-.07,-.335,3.694),(.121,-.37,4.008),(.287,-.103,4.324),B.LIMBS[1]],
    [root-Z*.105,(-.367,-.372,2.469),(-.56,-.625,2.61),(-.766,-.713,2.813),
     (-1.064,-.83,2.82),(-1.217,-1.201,2.982),(-1.44,-1.506,2.932),
     (-1.77,-1.724,3.01),(-1.906,-1.871,2.957),(-2.139,-2.067,2.849),B.LIMBS[2]]]
    prof=[[.145,.14,.105,.093,.077,.070,.048,.03,.017,.009],
          [.154,.14,.116,.103,.075,.059,.036,.016,.005],
          [.151,.134,.11,.091,.074,.056,.046,.028,.017,.0065]]
    d=Draw(); arms=[]
    for j,path in enumerate(paths):
        pts=smooth(path,14)
        arms.append(pts)
        rind(d,pts,prof[j],'Bark',54,15+j,[v[1] for v in TRACERY if v[0]==j])
    d.emit('Fork_three_scaffolds')
    old_cuts(arms)
    return arms

# from arm, fraction to endpoint, via elbow, to branch tip
TRACERY=[
(0,.18,(.586,.74,2.787),(.664,1.71,3.355)),
(0,.29,(.91,-.51,2.94),(1.63,-1.125,2.77)),
(0,.42,(1.12,.379,3.26),(1.47,.22,3.893)),
(0,.56,(1.486,.74,2.836),(1.683,1.424,2.608)),
(0,.69,(2.15,.06,2.98),(2.44,-.44,3.085)),
(0,.816,(2.084,.934,3.191),(2.211,1.112,3.433)),
(1,.2,(-.731,.298,3.188),(-1.54,.62,3.30)),
(1,.29,(-.27,-1.029,3.473),(-.835,-1.67,3.962)),
(1,.36,(.037,.494,3.416),(-.071,1.104,3.795)),
(1,.46,(.48,-.30,3.58),(1.057,-.71,3.905)),
(1,.527,(-.76,-.459,3.87),(-1.22,-.175,4.26)),
(1,.675,(.389,.23,3.977),(.792,.62,4.125)),
(1,.79,(-.26,-.51,4.328),(-.467,-.96,4.574)),
(2,.235,(-.839,-.964,3.251),(-1.127,-1.67,4.046)),
(2,.314,(-.992,-.023,2.99),(-1.14,.997,3.096)),
(2,.485,(-1.436,-1.026,3.32),(-1.755,-1.29,4.1)),
(2,.583,(-1.293,-1.731,3.456),(-1.478,-2.31,3.58)),
(2,.68,(-2.076,-1.228,3.125),(-2.352,-.752,3.596)),
(2,.81,(-2.089,-1.868,3.311),(-2.183,-2.15,3.319))]
def orchard(arms):
    d=Draw(); fans=[]
    R=rng(200)
    for i,(ix,t,p,q) in enumerate(TRACERY):
        a=at(arms[ix],t); b=V(p); c=V(q)
        joints=[a]
        for n in range(1,10):
            r=at([a,b,c],n/9)
            r+=V([R.uniform(-.037,.037),R.uniform(-.036,.036),R.uniform(-.031,.031)+.088*sin(pi*n/9)])
            joints.append(c if n==9 else r)
        pts=smooth(joints,4)
        r=.021+.045*(1-t)
        # A collar runs down the parent wood at the fork.
        rind(d,pts,[r*1.476,r*1.06,r*.846,r*.62,r*.43,r*.28,.0049],'Bark',21,74+i,
             (.064,.354,.58,.746),.89)
        fans.append(pts)
    d.emit('Orchard_laterals')
    d=Draw()
    for ix in range(BARE):
        i=ix*3
        a=at(fans[i],.374)
        q=polar(R.random()*tau,R.uniform(.51,.74))
        end=a+V((q.x*.22,q.y*.22,q.z))
        end.z=min(end.z,B.TREE_H-.082)
        d.tube(smooth([a,a.lerp(end,.28)+q*.046,a.lerp(end,.73)-q*.028,end],5),[.007,.005,.002,.001],'Twig',7)
    for i in range(3):
        a=at(fans[2+i*6],.38)
        u=polar(i*2)
        d.tube([a+u*(.035*sin(t*.24))+Z*(.037-.037*cos(t*.24)+.002*t) for t in range(19)],
               [.004,.001],'Twig',6)
    d.emit('Watershoots')
    assert len(fans)==LATERALS
    return fans

# -------- the orchard's seasonal surface
def shoots(fans,arms):
    R=rng(301); d=Draw(); sites=[]
    # One fan from each lateral tip and more from younger wood.
    count=BLOOMS+BUDS+SPENT-3
    allot=[count//SPRAYS+int(i<count%SPRAYS) for i in range(SPRAYS)]
    R.shuffle(allot)
    for j,n in enumerate(allot):
        i=j%len(fans)
        limb=fans[i]
        u=[1,.81,.654,.495,.34][j//len(fans)]-R.uniform(0,.066)
        if j>=SPRAYS-4:
            limb=arms[(0,0,1,2)[j-SPRAYS+4]]; u=[.999,.9,.992,.879][j-SPRAYS+4]
        if i==1 and u>.95: u=.774
        v=unit(at(limb,u)-at(limb,u-.13))
        yaw=atan2(v.y,v.x)+(.38 if u>.95 else (1 if (j+i//3)%2 else -1))*R.uniform(.72,1.8)
        a=at(limb,u)
        ex=R.uniform(.288,.513)
        slope=R.uniform(-.44,1.38)
        if i in (3,5,4) and u>.58: slope-=.53
        if i in (8,11,12,9): slope-=.48
        vec=unit(polar(yaw,slope)+v*.58)*ex
        end=a+vec
        end.z=max(2.27,min(B.TREE_H-.112,end.z))
        if end.xy.length>B.CROWN_W*.5+.054:
            end.xy=end.xy.normalized()*(B.CROWN_W*.5+R.uniform(-.12,.054))
        end.y=max(-2.612,min(end.y,2.573))
        side=polar(yaw+pi/2)
        c=R.uniform(-.11,.14); lift=R.uniform(-.032,.137)
        path=[a.lerp(end,t)+sin(pi*t)*(side*c+Z*lift)+side*R.uniform(-.022,.022) for t in np.linspace(0,1,8)]
        path[0]=a
        # Recent growth sweeps towards the light. Keep the small knees but
        # take the sawteeth out of very short internodes.
        path[1:-1]=[p.lerp((a+b)*.5,.29) for a,p,b in zip(path,path[1:],path[2:])]
        stem=smooth(path,2)
        d.tube(stem,[.0077,.0054,.0035,.0012],'Twig',6,cap='tip')
        ts=[R.uniform(.12,.29),R.uniform(.39,.55),R.uniform(.65,.78)]
        branches=[stem]
        for k,t in enumerate(ts):
            start=at(stem,t)
            out=polar(yaw+(-1)**(k+j)*R.uniform(.65,1.6),R.uniform(-.49,1.6))
            finish=start+out*R.uniform(.105,.226)
            finish.z=max(2.26,min(finish.z,B.TREE_H-.157))
            pts=[start.lerp(finish,m*.25)+sin(m*pi*.25)*(Z*.0198+side*.025*sin(m*.75-.72))
                 for m in range(5)]
            d.tube(pts,[.0039,.003,.002,.0012],'Twig',5,cap='tip')
            branches.append(pts)
        for k in range(n):
            chain=branches[k%4]
            t=(1 if k<4 else (R.uniform(.37,.62) if k<8 else R.uniform(.14,.319)))
            start=at(chain,t)
            bud=unit(polar(yaw+k*2.4+R.uniform(-.5,.5),R.uniform(-.224,1.5)))
            if k<4:
                # Terminal buds continue the parent shoot.
                axis=unit(chain[-1]-chain[-2])
                bud=unit(bud*.55+axis*.945)
            tip=start+bud*R.uniform(.024,.071)
            d.tube([start,start.lerp(tip,.54)+(.0031*Z+.0024*side),tip],
                   [.0029,.0022,.0016],'Twig',4,cap='tip')
            sites.append((tip,bud,yaw,j))
    d.emit('Fruiting_sprays')
    return sites

def flower_cluster(ix,kind='Open'):
    d=Draw()
    R=rng(703+ix*99)
    for j in range(5 if kind=='Outer' else 6+ix%2):
        a=j*2.39996+R.uniform(-.26,.25)
        width=R.uniform(.021,.033)*sqrt(j/5)
        p=polar(a)*width+Z*(.034+R.uniform(-.003,.003)-.56*width)
        z=unit(polar(a)*width*43+Z*R.uniform(.42,1.1))
        x,y=basis(z)
        if kind=='Outer':
            d.tube([V((0,0,0)),p+z*.0008],[.00075,.0023],'Stipule',3,cap=False)
            d.use('Petal')
            for k in range(5):
                yaw=a+tau*k/5
                ax=x*cos(yaw)+y*sin(yaw)
                side=ax.cross(z)*.0073
                q=p+ax*R.uniform(.014,.018)+z*R.uniform(.005,.012)
                v=len(d.v)
                d.v.extend([p,p.lerp(q,.54)-side*.943,p.lerp(q,.85)-side*.95+z*.00093,
                            q+z*.00056,p.lerp(q,.858)+side*.943-z*.00054,p.lerp(q,.49)+side*.89])
                d.face(list(range(v,v+6)))
                d.corolla(v,[(0,0),(.54,-1),(.85,-.95),(1,0),(.858,.94),(.49,.88)])
            d.use('Pistil')
            v=len(d.v)
            d.v.extend([p+z*.003+(x*cos(tau*l/6)+y*sin(tau*l/6))*.005 for l in range(6)])
            d.face(list(range(v,v+6)))
            d.use('Anther')
            for k in range(4):
                t=a+k*pi/2
                q=p+z*.006+(x*cos(t)+y*sin(t))*.0046
                v=len(d.v)
                d.v.extend([q-z*.001,q+x*.0014,q+y*.0015+z*.001])
                d.face((v,v+1,v+2))
            continue
        d.tube([V((0,0,0)),p-z*.0021,p+z*.001],[.00065,.0011,.0027],'Stipule',4,cap=False)
        if kind=='Bud':
            d.nut(p+z*.0041,.0047,.0061,z,'Pink',6)
            continue
        if kind=='Spent':
            d.nut(p+z*.0012,.0022,.0033,z,'Dry',4)
            continue
        size=R.uniform(.875,1.124)
        cup=R.uniform(.12,.55)+.15*(ix%3)
        d.use('Petal')
        for l in range(5):
            b=l*tau/5+a+R.uniform(-.072,.072)
            f=x*cos(b)+y*sin(b); s=z.cross(f)
            L=R.uniform(.014,.0176)*size
            w=R.uniform(.0056,.0075)*size
            slope=cup+R.uniform(-.13,.165)
            # Unequal, cupped, clawed petals with broad free ends.
            base=p+z*.001
            v=len(d.v)
            d.v.append(base)
            for t,wd in ((.46,.71),(.84,1)):
                for sign in (-1,0,1):
                    d.v.append(base+f*L*t+s*(sign*w*wd)+z*(L*t*t*slope+abs(sign)*.0014))
            d.v.append(base+f*(L*1.064)+z*(L*slope))
            d.corolla(v,[(0,0),(.46,-1),(.46,0),(.46,1),(.84,-1),(.84,0),(.84,1),(1,0)])
            for ind in [(0,2,1),(0,3,2),(1,2,5,4),(2,3,6,5),(4,5,7),(5,6,7)]:
                d.face([v+i for i in ind])
        d.use('Pistil')
        v=len(d.v)
        for k in range(7): d.v.append(p+(x*cos(tau*k/7)+y*sin(tau*k/7))*.0036+z*.0019)
        d.face(list(range(v,v+7)))
        for k in range(8):
            b=tau*k/8
            pt=p+(x*cos(b)+y*sin(b))*R.uniform(.0033,.0065)+z*R.uniform(.0047,.0079)
            d.use('Filament')
            v=len(d.v)
            d.v.extend([p+z*.002+x*.00045,p+z*.002-x*.00045,pt])
            d.face((v,v+1,v+2))
            d.use('Anther' if cup<.77 else 'Pink')
            v=len(d.v)
            d.v.extend([pt+x*.0011,pt-z*.00089-y*.00065,pt+y*.00087+z*.00036,pt-x*.00094])
            for q in ((0,1,2),(0,2,3)): d.face([v+i for i in q])
    return d

def leaf_shape(i):
    R=rng(500+i)
    d=Draw()
    L=R.uniform(.053,.078); w=R.uniform(.245,.343)*L
    stem=R.uniform(.019,.034)
    b=V((stem,0,.004))
    d.tube([(0,0,0),(.014,.001,.005),b],[.00072,.00057,.00038],'Stipule',4,cap=False)
    droop=R.uniform(-.15,.26)
    curl=R.uniform(-.15,.29)
    twist=R.uniform(-.89,1.05)
    d.use('Lamella')
    layer=len(d.v)
    detail=9 if B.STATE=='A' else 11
    for j in range(detail):
        t=j/(detail-1)
        h=w*max(.008,sin(pi*t)**.65*(1.28-.54*t))
        cen=b+V((L*t,L*.036*sin(pi*t),L*(droop*t*t+.095*sin(t*pi))))
        for s in (-1,0,1):
            d.v.append(cen+V((0,h*s*cos(t*twist),h*(s*sin(t*twist)+abs(s)*curl))))
        if j:
            k=layer+j*3
            for m in (0,1):
                q=k+m
                v=m*.5; u=(j-1)/(detail-1)
                d.face((q-3,q,q+1,q-2),((u,v),(t,v),(t,v+.5),(u,v+.5)))
    return d

def season_nodes(coll,name):
    ng=bpy.data.node_groups.new(P+name,'GeometryNodeTree')
    for direction in ['INPUT','OUTPUT']:
        ng.interface.new_socket('Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(typ,**props):
        n=ng.nodes.new(typ)
        for k,v in props.items(): setattr(n,k,v)
        return n
    def attach(i,x): setin(ng,i,x)
    def named(s,kind='FLOAT'):
        n=node('GeometryNodeInputNamedAttribute',data_type=kind)
        n.inputs['Name'].default_value=s
        return n.outputs[0]
    def calc(op,a,b):
        m=node('ShaderNodeMath',operation=op)
        attach(m.inputs[0],a);attach(m.inputs[1],b)
        return m.outputs[0]
    def vop(op,a,b):
        m=node('ShaderNodeVectorMath',operation=op)
        attach(m.inputs[0],a);attach(m.inputs['Scale' if op=='SCALE' else 1],b)
        return m.outputs[0]
    gi,go=node('NodeGroupInput'),node('NodeGroupOutput')
    inst=node('GeometryNodeInstanceOnPoints')
    src=node('GeometryNodeCollectionInfo')
    src.inputs['Collection'].default_value=coll
    for k in ['Separate Children','Reset Children']: src.inputs[k].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    attach(inst.inputs['Points'],gi.outputs[0]); attach(inst.inputs['Instance'],src.outputs[0])
    attach(inst.inputs['Instance Index'],named('species','INT'))
    # Vary short gusts continuously in space, on the same clock on both sides of every join.
    g=calc('ADD',node('GeometryNodeInputSceneTime').outputs['Frame'],B.START-1)
    wind=node('ShaderNodeTexNoise',noise_dimensions='4D')
    wind.inputs['Scale'].default_value=1.85
    wind.inputs['Detail'].default_value=1.15
    attach(wind.inputs['Vector'],node('GeometryNodeInputPosition').outputs[0])
    attach(wind.inputs['W'],calc('MULTIPLY',g,.063))
    impulse=vop('SUBTRACT',wind.outputs['Color'],(.5,.5,.5))
    a=node('ShaderNodeValue').outputs[0]
    a.default_value=.65
    if B.STATE=='C':
        a.node.label='Shimmer as the sky clears'
        for t,f in [(145,.65),(151,1.05),(153,1.91),(156,.88),(158,1.86),(161,1.16),(165,.65)]:
            a.default_value=f
            a.keyframe_insert(data_path='default_value',frame=B.lf(t))
    rot=vop('ADD',named('angle','FLOAT_VECTOR'),vop('SCALE',impulse,a))
    attach(inst.inputs['Rotation'],rot)
    size=named('radius')
    if B.STATE in 'BC':
        phase=calc('ADD',g,named('early'))
        u=node('ShaderNodeMapRange',interpolation_type='SMOOTHERSTEP')
        attach(u.inputs[0],phase)
        u.inputs[1].default_value=145; u.inputs[2].default_value=164
        start=named('initial')
        size=calc('MULTIPLY',size,calc('ADD',start,calc('MULTIPLY',calc('SUBTRACT',1,start),u.outputs[0])))
    attach(inst.inputs['Scale'],size)
    attach(go.inputs[0],inst.outputs[0])
    return ng

def instances(name,library,pts):
    c=bpy.data.collections.new(P+name+'_library')
    C.children.link(c)
    c.hide_viewport=True
    c.hide_render=True
    for i,d in enumerate(library):
        d.emit(name+'_bud%02d'%i,c)
    me=bpy.data.meshes.new(P+name)
    v,j,ang,s,initial,offset=zip(*pts)
    me.from_pydata(v,[],[])
    attr(me,'species',j,'INT')
    attr(me,'angle',ang,'FLOAT_VECTOR')
    attr(me,'radius',s)
    attr(me,'initial',initial); attr(me,'early',offset)
    o=obj(name,me)
    o.modifiers.new(P+name,'NODES').node_group=season_nodes(c,name)

# Fans of small bearing shoots underneath the open leaders. Most of these
# belong to the low left bank or the crown ridge seen over the boy.
BANKS = [
    (3,.854,(1.931,1.36,2.372)),(3,.723,(1.631,1.06,2.611)),
    (3,.581,(1.406,1.32,2.728)),(0,.754,(1.045,1.581,2.87)),
    (0,.685,(.87,1.097,2.907)),(4,.75,(2.526,.245,3.067)),
    (8,.674,(-.071,1.24,3.32)),(8,.551,(-.215,.857,3.31)),
    (8,.63,(.198,1.071,3.403)),(8,.581,(-.176,.457,3.475)),
    (10,.658,(-1.11,-.159,3.84)),(10,.592,(-.213,-.083,4.18)),
    (10,.465,(-.36,-.652,3.89)),(9,.427,(.466,.318,3.88)),
    (15,.976,(-1.772,-.912,4.29)),(15,.915,(-1.893,-1.024,4.241)),
    (15,.734,(-1.997,-1.21,3.867)),(17,.851,(-1.983,-.424,3.491)),
    (17,.926,(-2.484,-.531,3.271)),(14,.79,(-1.23,.704,3.232)),
    (4,.587,(1.634,-.507,3.083)),(6,.604,(-1.302,.647,3.432)),
    (9,.69,(.599,-.326,3.893)),(1,.785,(1.91,-.88,3.087)),
    (11,.397,(.151,.24,4.25)),(11,.567,(.456,.384,4.316)),
    (15,.823,(-2.128,-.91,4.13)),(6,.823,(-1.04,.339,3.46)),
    (3,.774,(1.582,1.39,2.449)),(3,.911,(1.655,1.52,2.47)),
    (17,.716,(-2.085,-1.24,3.293)),(16,.637,(-1.641,-2.01,3.398)),
    (0,.886,(.677,1.76,3.15)),(1,.683,(1.665,-.531,2.793)),
    (9,.778,(1.059,-.397,3.682)),(2,.491,(1.634,.24,3.21)),
    (19,.927,(.073,.097,4.577)),(19,.942,(.319,.29,4.485)),
    (3,.758,(1.839,1.529,2.327)),(18,.476,(-2.185,-1.944,2.98)),
    (12,.399,(-.32,-.652,4.415)),(6,.69,(-1.346,.24,3.271)),
]
def bearing_stem(d,p,q,axis,r0,r1):
    # Growth first travels with the bud, then curves out towards its
    # destination. Keep very short spurs simple (about 2 pixels at 4K).
    length=(q-p).length
    pts=[p,q]
    if length>.048:
        normal=unit(q-p)
        push=axis*.159-Z*.103+polar(3.66*p.x+5.24*p.z)*.068
        bow=push-normal*push.dot(normal)
        pts.insert(1,p.lerp(q,.466)+bow*(length*.818))
    d.tube(pts,[r0,r0*.488+r1*.512,r1],'Twig',3,cap=False)

def spur_banks(fans):
    d=Draw(); R=rng(137); buds=[]
    for i,(j,t,tip) in enumerate(BANKS):
        p=at(fans[j],t)
        q=V(tip)
        # A lateral fan arches above a smaller, pendant underlayer.
        h=p.lerp(q,.49)+polar(i*2.64,.75)*.085
        pts=smooth([p,h,q],3)
        d.tube(pts,[.009,.005,.00221],'Twig',5,cap=False)
        for v in range(BANK_TIPS):
            a=i*1.71+v*2.4+R.uniform(-.42,.42)
            joint=at(pts,(1,.943,.761,.61,.488)[v])
            th=unit(polar(a,R.uniform(-.925,1.4)))
            end=joint+th*R.uniform(.144,.343)
            end.z=min(end.z,B.TREE_H-.184)
            angle=polar(a-.43,1)*.034
            stem=[joint,joint.lerp(end,.35)+angle*.87,joint.lerp(end,.648)+angle,end]
            if v==0:
                # Return along the tangent before the little sideways fan.
                # A whole extension can turn but never hinge at one node.
                axis=unit(pts[-1]-pts[-2])
                reach=(end-joint).length
                stem[1]=joint+unit(th*.47+axis*.72+Z*.058)*(reach*.256)
                stem[2]=joint.lerp(end,.584)+axis*(.174*reach)+angle*.377
                stem=smooth(stem,2)
            d.tube(stem,[.00415,.00358,.00256,.0016],'Twig',4,cap=False)
            for k in range(BANK_NODES):
                node=at(stem,(1,.875,.818,.593,.546,.26)[k])
                nor=unit(polar(a+k*2.46+R.uniform(-.51,.51),R.uniform(-.54,1.63)))
                pt=node+nor*R.uniform(.035,.094)
                bearing_stem(d,node,pt,th,.00244,.00094)
                buds.append((pt,unit(nor+Z*R.uniform(.23,1.05))))
    d.emit('Bourse_shoots')
    return buds

def pendant(fans):
    """Fruit spurs weighing down the old northerly lateral. The arc comes
    forward across the sea for the first crane move, clear of the rail."""
    d=Draw()
    arm=smooth([at(fans[14],.913),(-1.15,1.107,3.094),(-1.336,1.336,3.041),
        (-1.476,1.468,2.951),(-1.571,1.525,2.816),(-1.632,1.579,2.763),
        (-1.724,1.714,2.712),(-1.786,1.773,2.61),(-1.824,1.836,2.472),
        (-1.866,1.974,2.326),(-1.907,2.011,2.221),(-1.919,2.067,2.176),
        (-1.875,2.088,2.103),(-1.835,2.054,2.03),(-1.801,2.117,1.967)],4)
    d.tube(arm,[.0136,.014,.0131,.012,.0099,.0068,.0051,.00324,.00166],'Whips',10,.104)
    side=smooth([at(arm,.744),(-1.961,2.013,2.233),(-2.053,2.048,2.204),
                 (-2.084,1.997,2.176),(-2.121,1.941,2.137)],4)
    d.tube(side,[.0053,.004,.0034,.003,.0019],'Whips',8,.075)
    a=smooth([at(arm,.477),(-1.743,1.842,2.637),(-1.725,1.898,2.561)],4)
    d.tube(a,[.0045,.0032,.00166],'Whips',7,.093)
    sites=[]
    for i,(path,t,shift) in enumerate([
        (arm,.932,(.025,.079,.013)),(arm,.968,(.041,-.002,-.01)),
        (arm,1,(.019,.008,-.017)),(arm,.904,(.068,-.04,.031)),
        (arm,.864,(-.012,.054,-.026)),(arm,.735,(.035,.045,.005)),
        (side,.84,(.009,.081,.012)),(side,1,(.018,.015,-.013)),
        (side,.911,(-.036,.025,-.033)),(side,.72,(-.083,.031,.022)),
        (a,.81,(-.033,.029,-.035)),(a,1,(.053,.013,.025))]):
        p=at(path,t)
        q=p+V(shift)
        normal=unit(V(shift)+V((-.016,.035,.004)))
        d.tube([p,p.lerp(q,.63)+Z*.006,q],[.00224,.0018,.00112],'Whips',6,.092)
        d.nut(p,.00287,.0041,normal,'Rim',6)
        sites.append((q,normal))
    o=d.emit('Pendant')
    attr(o.data,P+'rind',d.v,'FLOAT_VECTOR')
    attr(o.data,P+'weathered',[1.]*len(d.v))
    return sites

def close_corymb(i):
    """White flowers with green throats and a ring of wine-dark anthers.
    Each undulating petal has a narrow claw, a shallow cup and a broad lip."""
    R=rng(1530+i*37)
    d=Draw()
    for j in range(5+i%2):
        az=j*2.39996+R.uniform(-.17,.17)
        r=R.uniform(.021,.034)*sqrt(j/5.)
        p=polar(az)*r+Z*(.042+R.uniform(-.004,.005)-r*.63)
        z=unit(polar(az)*r*54+Z*R.uniform(.43,1.27))
        x,y=basis(z)
        d.tube([(0,0,0),p*.66-z*.0033,p-z*.0026,p+z*.0004],
               [.00079,.00062,.0011,.0031],'Stipule',5,cap=False)
        size=R.uniform(.89,1.131)
        cup=R.uniform(.132,.524)+(.31 if j==1 else 0)
        d.use('Petal')
        for k in range(5):
            b=az+k*tau/5+R.uniform(-.136,.137)
            axis=x*cos(b)+y*sin(b)
            side=z.cross(axis)
            L=size*R.uniform(.0132,.0161)
            w=size*R.uniform(.0064,.008)
            slope=cup+R.uniform(-.162,.198)
            c=R.uniform(.00063,.00312)
            twist=R.uniform(-.001,.0024)
            start=len(d.v)
            blade=[]
            for m,(t,hw) in enumerate(((0,.173),(.24,.441),(.52,.93),(.735,1),(.909,.722),(1,.172))):
                now=len(d.v)
                for s in (-1,-.31,.31,1):
                    blade.append((t,s))
                    d.v.append(p+axis*(L*(t+.047*(.5-abs(s))*t)+R.uniform(-.00051,.0004))
                        +side*(s*w*hw+twist*t*t)+z*(L*(slope*t*t+.086*t)+.00032+
                            (c*s*s+twist*s)*hw+R.uniform(-.00029,.00034)))
                if m:
                    for n in range(now,now+3):d.face((n-4,n,n+1,n-3))
            d.corolla(start,blade)
        d.nut(p+z*.00075,.00315,.00169,z,'Pistil',7)
        for k in range(15):
            b=tau*k/15+az
            v=x*cos(b)+y*sin(b)
            a=p+z*.001+v*.0014
            q=p+v*R.uniform(.0041,.0078)+z*R.uniform(.005,.0092)
            d.tube([a,q],[.000282,.000144],'Filament',3,cap=False)
            t=d.v
            s=v.cross(z)
            n=len(t)
            t.extend([q+z*.00011+v*.00056,q+s*.00116,q-z*.00073,
                      q-s*.00113,q+z*.00052-v*.00041])
            d.use('Pink' if cup>.66 else 'Anther')
            for f in ((0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)):
                d.face([h+n for h in f])
    return d

# A few descending spurs under the eastern bearing branch. The leaves
# catch the sun behind the pair as the camera looks through to the fork.
INNER=[
    (.356,(1.056,-.431,2.51),.254),
    (.51,(.752,-.584,2.585),.263),
    (.643,(1.153,-.529,2.419),.204),
    (.757,(1.38,-.782,2.602),.213),
    (.634,(.731,-.907,2.581),.183),
    (.854,(.98,-1.264,2.55),.236),
    (.841,(1.046,-1.448,2.516),.218),
    (.739,(.746,-1.266,2.49),.207)]
def underleaf(fans):
    R=rng(571); d=Draw()
    lower=[]
    for i,(t,end,span) in enumerate(INNER):
        start=at(fans[1],t)
        q=V(end)
        path=smooth([start,start.lerp(q,.396)+polar(i*2.29,.5)*.101,
                     start.lerp(q,.717)+polar(i*2.29+1.34,.35)*.083,q],3)
        d.tube(path,[.0083,.0064,.0041,.00256],'Twig',5,cap=False)
        for j in range(5):
            a=i*2.419+j*2.391+R.uniform(-.651,.41)
            p=at(path,(1,.838,.769,.68,.544)[j])
            tip=p+polar(a,R.uniform(-.571,.79))*R.uniform(.48,1.21)*span
            tip.z=max(2.351,tip.z)
            shoot=[p,p.lerp(tip,.673)+polar(a+.82,.73)*.043,tip]
            d.tube(shoot,[.0034,.00212,.0008],'Twig',4,cap=False)
            for k in range(7):
                pos=at(shoot,(1,.911,.862,.683,.61,.455,.311)[k])
                b=a+2.416*k+R.uniform(-.236,.237)
                # One to three folded leaves per bud at unequal stages.
                for h in range(2+(int(k<2 and i%2))):
                    az=b+h*2.38
                    e=R.uniform(-.75,.714)-.046*k
                    tilt=R.uniform(-1.11,.93)
                    sc=R.uniform(.863,1.39)
                    lower.append((pos,R.randrange(LEAF_VARIANTS),(tilt,-e,az%tau),sc,
                                  R.uniform(.62,.92) if h==0 else .106,R.uniform(-4,6)))
    d.emit('Hangers')
    return lower[::6] if B.STATE=='A' else lower

def canopy(sites,fans,arms):
    R=rng(619)
    R.shuffle(sites)
    companion=[]
    d=Draw(); r=rng(624)
    choices=[s for s in sites if s[3]%19 not in (1,12) and 2.4<s[0].z<4.73 and s[0].x<2.82]
    for j in range(SIDE_BLOOMS):
        p,direction,yaw,k=choices[j%len(choices)]
        side=polar(yaw+j*2.37+r.uniform(-.752,.752),r.uniform(-.96,.83))
        normal=unit(side+Z*r.uniform(.6,1.66))
        q=p+unit(side+direction*.15)*r.uniform(.042,.093)
        bearing_stem(d,p,q,direction,.00193,.00117)
        companion.append((q,normal))
    d.emit('Short_spurs')
    companion.extend(spur_banks(fans+[arms[1]]))
    # Each of the two growth shoots and the hook also bears one
    # terminal flower cluster in A. Count these three separately.
    assert len(sites)+3==BLOOMS+BUDS+SPENT
    sprays=pendant(fans)
    if B.STATE=='A':
        blossoms=[]
        for i,(p,d,a,j) in enumerate(sites):
            ix=FLOWERS if i<BUDS else FLOWERS+1 if i<BUDS+SPENT else R.randrange(FLOWERS)
            z=unit(d*.68+Z*R.uniform(.3,1.03))
            q=Z.rotation_difference(z)@Quaternion(Z,R.uniform(0,6.28))
            blossoms.append((p,ix,q.to_euler(),R.uniform(1.03,1.32),1,0))
        flowers=[flower_cluster(i) for i in range(FLOWERS)]+[flower_cluster(0,'Bud'),flower_cluster(2,'Spent')]
        # Multiple spurs often put up their flowers side by side. Keep the
        # flowering wood through summer, compacting it under leaf rosettes.
        flowers.extend([flower_cluster(i,'Outer') for i in range(FLOWERS)])
        for tip,normal in companion:
            q=Z.rotation_difference(normal)@Quaternion(Z,R.uniform(0,tau))
            blossoms.append((tip,R.randrange(FLOWERS)+FLOWERS+2,q.to_euler(),R.uniform(.996,1.364),1,0))
        first=len(flowers)
        flowers.extend(close_corymb(ix) for ix in range(FLOWER_CLOSE))
        for i,(p,d) in enumerate(sprays):
            a=Z.rotation_difference(d)@Quaternion(Z,R.uniform(0,tau))
            blossoms.append((p,first+i%FLOWER_CLOSE,a.to_euler(),R.uniform(1.038,1.29),1,0))
        instances('Blossom',flowers,blossoms)
    leaves=underleaf(fans)
    n=(LEAVES_A if B.STATE=='A' else LEAVES_SUMMER)-PAIR_N-SPUR_N-2*len(sprays)-len(leaves)
    for k in range(n):
        i=k%len(sites)
        p,d,az,j=sites[i]
        level=k//len(sites)
        if k>=len(sites) and B.STATE=='A':
            p,d=companion[(k-len(sites))*len(companion)//(n-len(sites))]
        elif k>=n-len(companion) and k>=len(sites): p,d=companion[k-n]
        a=az+level*2.39996+i*2.31+R.uniform(-.39,.39)
        e=R.uniform(-.68,.85) if B.STATE=='A' else R.uniform(-.96,.6)
        size=R.uniform(.71,1.23)*(1.138 if B.STATE=='A' else 1.137)
        angle=(R.uniform(-.86,.86),-e,a%tau)
        leaves.append((p,R.randrange(LEAF_VARIANTS),angle,size,R.uniform(.61,.89) if level<3 else .03,R.uniform(-5,5)))
    for p,d in sprays:
        for sign in (-1,1):
            az=atan2(d.y,d.x)+sign*R.uniform(.68,1.73)
            angle=(R.uniform(-.69,.76),R.uniform(-.72,1.244),az)
            leaves.append((p,R.randrange(LEAF_VARIANTS),angle,R.uniform(.762,1.11),.51,1))
    assert len(leaves)+PAIR_N+SPUR_N==(LEAVES_A if B.STATE=='A' else LEAVES_SUMMER)
    instances('Foliage',[leaf_shape(i) for i in range(LEAF_VARIANTS)],leaves)

# -------- two fruit shoots and the returning hook. Use one bend function for wood and attachments.
def woodskin():
    # Spots on last year's shoots bleach long before the wood beneath.
    m,b=base_mat('Whips','604232',.52)
    co=attrib(m,P+'rind','Vector')
    n=noise(m,co,42,4)
    micro=noise(m,co,919,2)
    a=noise(m,co,260,3)
    col=ramp(m,n,[(.22,'30241D'),(.38,'523C33'),(.5,'725744'),(.68,'8F7559'),(.77,'B0966B')])
    col=mix(m,.88,col,remap(m,a,.218,.766,.58,1.69),'MULTIPLY')
    dd=cells(m,vec(m,'MULTIPLY',co,(1,1,1.67)),508)
    pore=remap(m,mathn(m,'SUBTRACT',dd,remap(m,a,.32,.68,.076,.219)),.047,-.015)
    fib=noise(m,vec(m,'MULTIPLY',co,(1,1,.206)),486,3)
    blush=mathn(m,'MULTIPLY',remap(m,fib,.29,.667),remap(m,n,.17,.648,.56,.18))
    col=mix(m,blush,col,mix(m,a,'481F1A','7B4033'))
    col=mix(m,.82,col,remap(m,fib,.26,.702,.758,1.133),'MULTIPLY')
    bark=mix(m,pore,col,mix(m,remap(m,micro,.37,.63),'816249','E3C8A1'))
    norm=bump(m,a,.68,.000284,bump(m,fib,.61,.000192))
    norm=bump(m,mathn(m,'ADD',micro,pore),.55,.00012,norm)
    # The older, pendant lateral below the blossom has a dull dry surface.
    old=attrib(m,P+'weathered')
    rough=mathn(m,'ADD',remap(m,n,.25,.75,.39,.66),mathn(m,'MULTIPLY',old,.184))
    bark=mix(m,old,bark,remap(m,a,.32,.711,.576,1.067),'MULTIPLY')
    shade(m,b,bark,rough,norm)
    m,b=base_mat('Fruit_stalk','745B2D',.55)
    co=sn(m,'TexCoord').outputs['Object']
    grain=vec(m,'MULTIPLY',co,(1.,1.,.218))
    tex=noise(m,grain,936,3)
    hue=noise(m,co,146,3)
    fiber=ramp(m,tex,[(.24,'453016'),(.46,'82612E'),(.56,'A4873B'),(.741,'DBC06E')])
    dry=remap(m,hue,.356,.67)
    col=mix(m,dry,fiber,mix(m,tex,'472819','986237'))
    col=mix(m,.42,col,remap(m,hue,.31,.67,1.14,.633),'MULTIPLY')
    shade(m,b,col,remap(m,tex,.24,.688,.58,.381),bump(m,tex,.63,.000191))
    for name,h in [('Bud','594030'),('Pore','C7B18B'),('Rim','86705A')]:
        m=M[name]
        b=m.node_tree.nodes.get('Principled BSDF')
        co=sn(m,'TexCoord').outputs['Generated']
        n=noise(m,co,146,4)
        shade(m,b,mix(m,.8,h,remap(m,n,.28,.71,.45,1.56),'MULTIPLY'),.54,bump(m,n,.41,.00024))

def skew(v):
    x,y,z=v
    return np.array([[0,-z,y],[z,0,-x],[-y,x,0]])

class Compliance:
    """Linear elastic cantilever. Tip compliance in three directions.
    A force at the end rotates every bend, in proportion to the moment
    arm and inversely to local stiffness. Invert the 3x3 system once.
    The tip exactly follows B.spur. Each leaf root follows its own section.
    """
    def __init__(self,pts,radii):
        p=np.array(pts)
        # Map a force into rotation and translation at each ring.
        R=np.zeros((3,3)); T=np.zeros((3,3))
        offset=[]; rotation=[]
        for i,q in enumerate(p):
            offset.append(T-skew(q)@R)
            rotation.append(R.copy())
            if i+1==len(p): break
            dr=np.linalg.norm(p[i+1]-q)
            spread=B.ease(i,0,len(p)*.27)*B.ease(i,len(p)-1,len(p)*.68)
            dR=skew(p[-1]-q)*(spread*dr/(.58+(radii[i]/.005)**3.33))
            T+=skew(q)@dR
            R+=dR
        inv=np.linalg.inv(offset[-1])
        self.D=offset@inv
        self.O=rotation@inv
        self.pts=p

    def solve(self,track):
        """Rotate each *span* by the integrated deflection of the joint.
        Solve the finite-angle tip error iteratively. This keeps the actual
        segment lengths fixed even at maximum pull, while keeping the pick
        point identical to the fruit package's joint at every frame.
        """
        self.poses={}
        self.frames=list(B.frames())
        edges=np.diff(self.pts,axis=0)
        targets=np.array([track(g) for f,g in self.frames])
        moment=targets.copy()
        for repeat in range(26):
            omega=moment@self.O.reshape(-1,3).T
            omega=omega.reshape(len(moment),-1,3)
            theta=np.linalg.norm(omega,axis=-1)
            cross=np.zeros(theta.shape+(3,3))
            cross[:,:,0,1]=-omega[:,:,2]; cross[:,:,1,0]=omega[:,:,2]
            cross[:,:,0,2]=omega[:,:,1]; cross[:,:,2,0]=-omega[:,:,1]
            cross[:,:,1,2]=-omega[:,:,0]; cross[:,:,2,1]=omega[:,:,0]
            r=(np.eye(3)+np.sinc(theta/pi)[:,:,None,None]*cross+
                .5*(np.sinc(.5*theta/pi)**2)[:,:,None,None]*(cross@cross))
            deformed=np.einsum('fnij,nj->fni',r[:,1:],edges)
            shift=np.zeros(omega.shape)
            shift[:,1:]=np.cumsum(deformed-edges,axis=1)
            residual=targets-shift[:,-1]
            if np.max(np.abs(residual))<2e-9: break
            moment+=residual
        if np.max(np.abs(residual))>.000002:
            raise RuntimeError('TREE spur did not reach its target')
        self.states=np.concatenate([shift[:,:,:,None],r-np.eye(3)],axis=3)
        for (f,g),rot,pos in zip(self.frames,r,shift):
            self.poses[g]=(rot,pos)
    def pose(self,p,idx,g):
        rot,pos=self.poses[g]
        q=Matrix(rot[idx]).to_quaternion()
        return V(self.pts[idx]+pos[idx])+q@(p-V(self.pts[idx])),q
    def bake(self,o,d,indices):
        # Compress the sampled affine maps into a few blendshapes. Keep
        # submicron positional residuals with no data outside the .blend.
        modes=self.states.reshape(len(self.frames),-1)
        vals,weights=np.linalg.eigh(modes@modes.T)
        points=np.array(d.v)
        idx=np.array(indices)
        off=points-self.pts[idx]
        basis=o.shape_key_add(name='Rest')
        basis.id_data.name=o.name+'_bend'
        for mode in reversed(np.flatnonzero(vals>2e-14)):
            curve=weights[:,mode].copy()
            curve/=np.abs(curve).max()/.999
            coeff=(curve@modes/(curve@curve)).reshape(self.states.shape[1:])
            shift=coeff[idx,:,0]+np.einsum('nij,nj->ni',coeff[idx,:,1:],off)
            k=o.shape_key_add(name='bend_%02d'%(len(self.frames)-mode))
            k.slider_min=-1.
            k.data.foreach_set('co',(points+shift).astype('f').ravel())
            for (f,g),v in zip(self.frames,curve):
                k.value=float(v)
                k.keyframe_insert('value',frame=f)
        B.linear(basis.id_data)

def bract(d,p,normal,axis,scale,idx):
    # The imbricate scales left behind a lateral bud.
    p1=p+normal*.00116*scale-axis*.0012
    p2=p+normal*.00208*scale-axis*.00331*scale
    p3=p+normal*.00254*scale-axis*.00449*scale
    d.tube([p,p1,p2,p3],[.00122*scale,.00138*scale,.00083*scale,.000091],'Rim',7,.11)
    for j in (-1,1):
        side=axis.cross(normal)*(.00054*j)
        d.tube([p+side,p1+side,p2+side*.88+normal*.00029],[.00066,.00103,.00011],'Bud',5,.09)
    d.nut(p1+normal*.00116,.00033,.00077,axis.cross(normal),'Pore',5)

def leaf_pose(ob,p,bend,idx,i,j,a,e,s):
    r=rng(i*751+j*911)
    flick=r.uniform(.31,.62)
    ob.rotation_mode='QUATERNION'
    roll=r.uniform(.46,1.04) if sin(a)>0 else r.uniform(-1.11,-.5)
    if i==0 and j==0: roll=-.946
    if i==0 and j==3: roll=.428
    if i==1 and j==5: roll=-1.012
    if i==1 and j==1: roll=1.14
    if i==2 and j==1: roll=1.384
    if i==2 and j==2: roll=.671
    if i==2 and j==4: roll+=.432
    if i==2 and j==5: roll-=.246
    if i==2 and j==0: roll=-.704
    for f,g in B.frames():
        pos,q=bend.pose(p,idx,g)
        breeze=.112*sin(g*flick+a)+.052*cos(g*.23+j)
        shake=0
        if i==2 and g>B.PICK:
            dt=g-B.PICK
            shake=.903*sin(dt*(.96+.044*j)-j*.37)*exp(-dt*.16)
        if i<2 and B.STATE=='C':
            wave=B.clearing(g)-B.ease(g,145,166)
            # The two emerging blades on the east side catch the same
            # little gust. Each rolls a fraction later than its neighbour.
            phase=(2.16+.37*(j-1)) if i==1 and j in (1,3) else 2.16*j
            breeze+=.138*exp(-((g-155)/5)**2)*sin(g*1.74+phase+.41*i)+wave*.219
        tilt=roll+breeze+shake
        pitch=-e+breeze*.68+shake*.57
        yaw=a+breeze*.46-shake*.26
        size=s
        if B.STATE=='A': size*=.78 if i==2 else .635
        if B.STATE in 'BC':
            full=opening(i,j,g)
            shoot=(.198 if (i,j)==(0,0) else .471) if j in (0,1,2) else .195
            if i==2: shoot=.821
            size*=shoot+(1-shoot)*full
            pitch-=(.173 if i<2 else .404)*(1-full)
            tilt+=.24*(1-full)
        ob.location=pos
        ob.rotation_quaternion=q@Euler((tilt,pitch,yaw)).to_quaternion()
        ob.scale=(size,)*3
        for path in ('location','rotation_quaternion','scale'): ob.keyframe_insert(path,frame=f)
    B.linear(ob)

def scales(d,root,u,v,length,r):
    """Blunt axillary bud with old scale scars and a folded point."""
    w=unit(v*.832+u*.56)
    p=root+w*length
    d.tube([root,root+w*length*.31,p-w*.0016,p,p+w*r*1.38],
           [r*1.16,r*.91,r*1.012,r*.83,r*.146],'Whips',8,.179)
    for k in range(3):
        center=p-w*(length*(.148+k*.21))
        a,b=basis(w)
        d.use('Rim' if k==2 else 'Bud')
        start=len(d.v); n=8
        for j in range(n):
            h=j*tau/n
            side=a*cos(h)+b*sin(h)
            at=center+w*r*(.348*sin(h*2.1+k)+.116*cos(4*h-2*k))
            d.v.append(at+side*r*.972-w*r*.224)
            d.v.append(at+side*r*(1.16+.062*sin(h*3))+w*r*.155)
        for j in range(n):
            a=start+j*2; b=start+2*((j+1)%n)
            d.face((a,b,b+1,a+1))
    d.nut(p+v*r*.283+w*(.536*r),r*.637,r*.944,w,'Rim',6)
    d.nut(p+w*r*1.11,r*.351,r*.574,w,'Bud',6)

def abscission(d,p,axis,i):
    # The rough collar narrows into an abscission disc. No extra stem.
    x,y=basis(axis)
    r=.00204*(.96 if i==1 else 1.)
    center=p-axis*.0037
    for k in range(3):
        loc=center+axis*(k*.00132)
        d.use('Whips' if k==0 else 'Rim' if k==2 else 'Bud')
        n=14
        v=len(d.v)
        for j in range(n):
            h=tau*j/n
            out=x*cos(h)+y*sin(h)
            g=.047*sin(3*h+k*2)+.09*cos(4*h-2*i)
            a=loc+axis*(.00069*sin(h*2+.73*k)+.00017*sin(h*5))
            d.v.extend([a+out*r*(.97+g)-axis*.0014,
                        a+out*r*(1.139+g-.026*k),
                        a+out*r*(.981+g)-axis*.00014+axis*.00043])
        for j in range(n):
            for m in (0,1):
                a=v+j*3+m; b=v+3*((j+1)%n)+m
                d.face((a,b,b+1,a+1))
    d.tube([p-axis*.00274,p-axis*.00088,p-axis*.00017,p],
           [.00201,.00207,.00179,.00143],'Whips',12,.095)
    d.tube([p-axis*.00021,p+axis*.000058],[.00147,.00131],'Sapwood',14,.083)
    for az in (.2,2.47,4.89):
        v=unit(x*cos(az)+y*sin(az))
        a=p-axis*.0031+v*.00143
        b=a-axis*.00283+v*.00197
        d.tube([a,a.lerp(b,.58)+axis*.0006,b],[.00113,.00109,.000174],'Bud',6,.164)

def close_shoot(i,pts,radii,delta,leaves):
    R=rng(872+i)
    d=Draw()
    origin=V(pts[-1]); distal=unit(origin-pts[-2])
    m=len(pts)
    # Every growth node makes a modest knee in the twig, a plump bud on
    # one side and a crescent where a petiole once fell on the other.
    sites=[min(range(m),key=lambda k:abs(pts[k].z-origin.z-z)) for z,*_ in leaves]
    rings=[]
    for k,p in enumerate(pts):
        dist=min((p-pts[u]).length for u in sites)
        r=at(radii,k/(m-1))
        r*=1+.278*exp(-(dist/.0038)**2)+.116*exp(-((origin-p).length/.0057)**2)
        rings.append(r*(1+R.uniform(-.049,.048)))
    d.tube(pts,rings,'Whips',16,.061)
    indices=[k for k in range(m) for ix in range(16)]
    bend=Compliance(pts,rings)
    bend.solve(delta)
    for j,((_,a,e,s),idx) in enumerate(zip(leaves,sites)):
        tangent=unit(pts[idx+1]-pts[idx-1])
        normal=polar(a)
        normal=unit(normal-tangent*normal.dot(tangent))
        p=pts[idx]+normal*rings[idx]*.69
        bract(d,p+normal.cross(tangent)*.00055+tangent*.0015,normal,tangent,R.uniform(.71,1.15),idx)
        indices.extend([idx]*(len(d.v)-len(indices)))
        o=close_leaf(i,j)
        leaf_pose(o,p,bend,idx,i,j,a,e,s)
    # Rings of the previous year's scars above the terminal extension.
    for h,(offset,yaw) in enumerate(((.019 if i==2 else .023,1.003 if i==2 else 3.56),(.049,1.19),(.094,4.18),(.131,.37))):
        k=min(range(max(2,m//2),m-1),key=lambda n:abs((pts[n]-origin).length-offset))
        up=unit(pts[k-1]-pts[k+1])
        right=polar(yaw+2.39*i)
        out=unit(right-up*right.dot(up))
        scales(d,pts[k]+out*rings[k]*.689,up,out,
               R.uniform(.0047,.0088),R.uniform(.00114,.00179))
        indices.extend([k]*(len(d.v)-len(indices)))
    if i==2:
        # The upper part of the hook keeps a few blunted, dormant buds on
        # its outside, where the shoots above were pruned two years ago.
        for k,phi,reach in [(11,1.81,.0093),(22,3.1,.00637),(41,5.74,.00831),
                            (49,2.993,.00675),(64,.52,.00813),(79,2.25,.00725)]:
            up=unit(pts[k-1]-pts[k+1])
            x,y=basis(up)
            out=x*cos(phi)+y*sin(phi)
            scales(d,pts[k]+out*(rings[k]*.702),up,out,reach,.00246)
            indices.extend([k]*(len(d.v)-len(indices)))
    # Tiny raised cork pores along the lenticel rows, interrupted by bud scars.
    for k in range(1,m):
        u=unit(pts[k]-pts[k-1])
        x,y=basis(u)
        r=rings[k]
        n=round((pts[k]-pts[k-1]).length*(177 if i<2 else 128))
        for q in range(n):
            a=R.random()*tau
            normal=x*cos(a)+y*sin(a)
            t=R.uniform(.02,.98)
            r0=r*(1-t)+rings[k-1]*t
            center=pts[k].lerp(pts[k-1],t)+normal*r0*.987
            wid=R.uniform(.000096,.000272)
            d.nut(center,wid,wid*1.48,normal.cross(u),'Pore',4)
            indices.extend([k-int(t>.5)]*(len(d.v)-len(indices)))
    # Last swelling before the stalk. The small exposed cut is visible after the pick.
    abscission(d,origin,distal,i)
    indices.extend([m-1]*(len(d.v)-len(indices)))
    o=d.emit('Whip' if i==2 else 'Fruitwood_'+str(i))
    attr(o.data,P+'rind',d.v,'FLOAT_VECTOR')
    bend.bake(o,d,indices)
    if B.STATE=='A':
        def spray(f,idx,yaw,incline,twist,seed):
            gust=air_curve(4912+25*i+seed)
            def flower_pose(g):
                pos,q=bend.pose(pts[idx],idx,g)
                _,_,_,pitch,roll=B.at(gust,g)
                return (B.tr(pos) @ q.to_matrix().to_4x4() @ B.rot('Z',yaw)
                        @ B.rot('Y',incline+pitch) @ B.rot('X',roll+twist))
            B.bake(f,flower_pose)
        if i<2:
            spray(flower_cluster(i).emit('May_cluster'+str(i)),m-1,0,(-63,58)[i],0,0)
        else:
            # Small lateral blossom sprays nestle at the lower two leaf
            # scars. Only the king flower at the very end sets its fruit.
            f=close_corymb(i).emit('May_cluster2')
            f.scale=(1.21,)*3
            spray(f,m-1,51,112,6,0)
            for a,(ix,yaw,tilt,roll) in enumerate([(0,149,103,-14),(3,-22,51,16)]):
                f=flower_cluster(5-a*3).emit('Hook_flowers_'+str(a))
                f.scale=(1.124-a*.075,)*3
                spray(f,sites[ix],yaw,tilt,roll,19+a*37)

# Distant pear on the hook over the blue door, six centimetres in C.
HOOK_PROFILE=[(0,-.465),(.041,-.477),(.092,-.49),(.161,-.482),(.237,-.448),(.316,-.376),
  (.358,-.269),(.373,-.176),(.34,-.043),(.259,.109),(.181,.254),(.147,.362),
  (.112,.416),(.077,.465),(.039,.492),(.02,.482),(.0,.469)]

def sepal_star(d,i):
    # A dried pear eye has five collapsed leaflets, unequal and folded,
    # with the old stamens still visible in the pit between them.
    R=rng(923+i*33)
    d.nut(-Z*.473,.061,.029,Z,'Calyx',12)
    for j in range(5):
        v=polar(j*tau/5+i+R.uniform(-.12,.12))
        w=Z.cross(v)
        L=R.uniform(.071,.11)
        x=R.uniform(-.56,.25); y=R.uniform(-.33,.34)
        a=R.uniform(.16,.97)
        start=len(d.v)
        d.use(('Dry','Sepal','Calyx')[j%3])
        for r in range(8):
            t=r/7
            q=v*(.028+L*(t*.64+t*t*(.19+y)))+w*(x*t*t*L*.5) - Z*(.481+L*(t*a+.17*sin(t*pi)))
            wid=(.012+.018*sin(t*3.1))*max(.02,1-t**2)
            axis=w*cos(t*x*4)+Z*sin(t*x*4)
            for k in range(3):
                p=q+axis*(k-1)*wid-Z*((k%2)*.007+R.uniform(-.003,.003))
                d.v.append(p)
            if r:
                l=start+3*r
                for n in range(l,l+2): d.face((n-3,n-2,n+1,n))
    for j in range(19):
        v=polar(j*2.37)
        w=Z.cross(v)
        p=v*R.uniform(.006,.043)-Z*.487
        b=p+v*R.uniform(-.009,.011)-Z*R.uniform(.014,.046)
        d.tube([p,(p+b)*.5+w*R.uniform(-.009,.008),b],[.0038,.0026,.0017],R.choice(['Calyx','Dry']),4)
        if j%3==1: d.nut(b,.0036,.0048,-Z,'Dry',4)

def pear_marks(i,a,z):
    # Position measured as azimuth and height over the fruit. Marks stay
    # on the same portion of the shoulder as it expands.
    def contact(phi,cz,span,radius,slope):
        ang=sin((a-phi)/2)*2
        bend=ang-.019*sin(z*38)
        scar=z-cz-slope*ang-.00485*sin(21*ang+i)
        return exp(-((bend/span)**2+(scar/radius)**2))
    if i==0:
        return (.913*contact(.073,-.062,.232,.013,-.083)+.868*contact(.238,-.094,.068,.009,-.015)+
                1.122*contact(-.899,.077,.061,.019,.063)+.947*contact(-1.61,-.229,.12,.014,.095)+
                .623*contact(-.124,.331,.127,.023,.106))
    if i==1:
        return (.756*contact(.386,-.253,.106,.013,.093)+.47*contact(.541,-.223,.196,.012,.114)+
                .967*contact(.104,-.097,.064,.018,-.025)+.673*contact(.237,-.126,.031,.014,.026)+
                1.011*contact(1.142,.012,.047,.017,-.033)+.79*contact(.863,.284,.089,.013,-.038)+
                .67*contact(.87,.338,.32,.019,.059))
    return 1.14*contact(2.08,-.237,.295,.014,.04)

# Measured in lengths of the developing fruit, from flower end to stalk.
# Stouter buds fill first across the shoulder, then extend at the neck.
# Each row gives radius at maturity, June radius and meridional height.
FRUIT_AROUND=82
CURVES=(
 ((0,0,-.451),(.028,.036,-.46),(.056,.072,-.481),(.109,.123,-.495),
  (.171,.185,-.486),(.244,.265,-.446),(.314,.334,-.377),(.362,.386,-.293),
  (.38,.403,-.184),(.365,.397,-.086),(.32,.369,.013),(.237,.323,.116),
  (.184,.265,.213),(.162,.226,.306),(.138,.187,.378),(.108,.14,.446),
  (.078,.103,.481),(.050,.067,.497),(.022,.032,.493),(0,0,.463)),
 ((0,0,-.451),(.024,.038,-.46),(.067,.079,-.48),(.104,.121,-.49),
  (.164,.17,-.483),(.248,.262,-.451),(.319,.347,-.388),(.355,.399,-.304),
  (.374,.421,-.204),(.356,.416,-.097),(.315,.389,-.008),(.266,.352,.09),
  (.213,.294,.201),(.183,.251,.301),(.158,.211,.381),(.119,.157,.448),
  (.088,.114,.481),(.058,.088,.5),(.024,.038,.488),(0,0,.465)))
# The remains of the flower sit in the shallow depression between the
# five fleshy lobes, a little eccentric to the axis through the stalk.
EYE_ANGLE=(-.58,.68)
EYE_TILT=(.128,.183)
def _eye_offset(i):
    return polar(EYE_ANGLE[i])*(.024,.037)[i]-Z*.451

def _meridian(nodes,stages):
    # Cubic uniform B-spline gives a continuous curvature to reflections.
    p=[V(a) for a in nodes]
    pp=[p[0]]*2+p+[p[-1]]*2
    for a,b,c,d in zip(pp,pp[1:],pp[2:],pp[3:]):
        for j in range(stages):
            t=j/stages
            yield (a*(1-t)**3+b*(4-6*t*t+3*t**3)+c*(1+3*t+3*t*t-3*t**3)+d*t**3)/6
    yield p[-1]

def _juvenile(i,g):
    return 1-B.ease(g+(2 if i==0 else -1),145,168)

def _fruitlet(i):
    d=Draw()
    d.use('Fruitlet')
    n=FRUIT_AROUND
    young=[]
    texture=[]
    marks=[]
    eye=polar(EYE_ANGLE[i])
    side=Z.cross(eye)
    for l,(r,r0,z) in enumerate(_meridian(CURVES[i],4)):
        foot=B.ease(z,-.27,-.468)
        base=B.ease(z,-.18,-.50)
        throat=B.ease(z,.084,.422)
        stalk=B.ease(z,.315,.48)
        # Curve the two spines in opposite directions and leave a little
        # pinched lip at the stalk. The abscission point stays fixed.
        lean=side*((-.023,.027)[i]*sin(pi*(z+.47))+.012*sin(tau*(z-.05)+i))
        lean*=B.ease(z,-.453,-.308)*B.ease(z,.487,.343)
        bent=lean+eye*((.024,.037)[i]*foot+.017*sin(pi*(z+.456)))
        bent+=side*((.018,-.023)[i]*throat*B.ease(z,.497,.279))
        for k in range(n):
            phi=tau*k/n
            ridge=sin(5*phi+.85*i+.23*sin(3*phi+i)+1.4*z)
            hip=cos(2*phi-2.6*z+i*1.25)
            bulge=cos(3*phi+z*2.1+i*.7)
            groove=sin(phi-1.34+i)
            uneven=1.+.019*hip+.012*bulge+.014*groove
            uneven+=(.005+.047*base**2+.012*throat)*ridge
            uneven+=.016*throat*cos(3*phi+i+9*z)
            uneven+=.0028*cos(10*phi-3*z)*sin(25*z+2*phi+i)
            scuff=pear_marks(i,phi,z)
            u=polar(phi)
            x=u.dot(eye)
            height=.015*bulge+.011*hip-.008*groove
            height+=EYE_TILT[i]*x*foot*foot
            height-=.073*x*stalk*stalk
            height+=.024*(1-2*i)*sin(phi-EYE_ANGLE[i])*throat
            wrinkle=.0121*ridge*exp(-((z+.484)/.081)**2)*B.ease(r,0,.078)
            lip=.0069*(ridge+.71*bulge)*exp(-((z-.481)/.051)**2)*B.ease(r,0,.053)
            pit=.0019*scuff
            p=bent+Z*(z-wrinkle+lip)
            radial=u*(uneven-.004*scuff)
            d.v.append(p+radial*max(.00004,r)+Z*(r*height)-u*pit)
            young.append(p-lean*.35+radial*max(.00004,r0)+Z*(r0*height)-u*pit)
            texture.append((u.x*r,u.y*r,z))
            marks.append(scuff)
        if l: d.bridge(n*(l-1),n*l,n)
    d.face(list(reversed(range(n))))
    d.face(list(range(len(d.v)-n,len(d.v))))
    o=d.emit('Growth_'+str(i))
    attr(o.data,P+'cortex',texture,'FLOAT_VECTOR')
    attr(o.data,P+'scuff',marks)
    attr(o.data,P+'ripening',[1.]*len(d.v))
    attr(o.data,P+'second',[float(i)]*len(d.v))
    basis=o.shape_key_add(name='Filled')
    basis.id_data.name=o.name+'_growing'
    bud=o.shape_key_add(name='Round June fruit')
    bud.data.foreach_set('co',np.array(young,dtype='f').ravel())
    for f,g in B.frames():
        bud.value=_juvenile(i,g)
        bud.keyframe_insert('value',frame=f)
    B.linear(basis.id_data)
    return o

def _dried_eye(i):
    """An old flower dries in place. Its sepals are still 5 to 9 mm long
    when the ovary has doubled in size. Sewn into the eye in millimetres."""
    R=rng(2809+301*i)
    d=Draw()
    # Receptacle with a dark, crinkled throat.
    d.tube([Z*.83,-Z*.91,-Z*1.78,-Z*2.33,-Z*2.82,-Z*2.89],
           [1.18,2.44,2.77,2.69,1.82,1.55],'Calyx',19,.153)
    # Angle, radial extension, drop, amount of curl, twist and width.
    # The first pair of lobes bend back to the fruit, one is folded
    # across the empty cup, another catches the sun edge-on.
    sepals=(
        [(-1.96,6.37,4.28,2.57,-1.24,1.48),(-.73,3.69,4.95,1.24,.84,1.54),
         (.87,5.87,5.64,.58,.75,1.53),(2.03,3.63,4.03,1.33,-1.45,1.66),
         (3.22,2.92,5.19,1.71,1.73,1.57)],
        [(-.96,5.94,4.26,1.27,-1.56,1.72),(.27,4.19,3.38,2.10,1.15,1.45),
         (1.93,6.15,4.76,1.82,-1.13,1.72),(2.93,4.21,5.46,1.62,.66,1.35),
         (4.23,2.71,4.28,.88,-1.52,1.44)])[i]
    spans=[]
    for j,(a,r,h,curl,twist,width) in enumerate(sepals):
        v=polar(a)
        w=Z.cross(v)
        first=len(d.v)
        N=11; K=8
        spans.append((v,w,first))
        d.use(('Dry','Calyx','Sepal','Dry','Calyx')[(j+i)%5])
        # Long midvein with a revolute, torn margin. Close the underside.
        for l in range(N+1):
            t=l/N
            x=1.14+r*t**1.33+.32*sin(pi*t)
            down=1.57+h*t+curl*sin(t*pi)
            q=v*x+w*(twist*(t*t*1.16-.24*sin(5*t)))-Z*down
            across=w*cos(t*twist)+Z*sin(t*twist)
            out=Z*cos(t*twist)-w*sin(t*twist)
            W=width*(.79+.39*sin(t*pi))*max(.043,1-t**1.47)
            for k in range(K):
                u=cos(tau*k/K)
                fold=(abs(u)**1.3*.52-.16)*W
                tooth=R.uniform(-.12,.12)
                d.v.append(q+across*(u*W+tooth)+out*(fold+.164*sin(tau*k/K)+tooth))
            if l: d.bridge(first+K*(l-1),first+K*l,K)
        d.face(list(reversed(range(first,first+K))))
        d.face(list(range(len(d.v)-K,len(d.v))))
    # Remnants of styles and fine stamens, some with a blackened tip.
    for j in range(18):
        v=polar(j*2.399+R.uniform(-.12,.12))
        across=Z.cross(v)
        p=v*R.uniform(.36,1.81)-Z*2.29
        b=p+v*R.uniform(-.86,.64)-Z*R.uniform(1.18,2.94)
        q=p.lerp(b,.56)+across*R.uniform(-.32,.52)
        d.tube([p,q,b],[.256,.146,.079],R.choice(['Calyx','Dry']),5,.19)
        if j%2: d.nut(b,.209,.324,b-q,'Calyx',5)
    d.v=[v*(.001 if i==0 else .00087) for v in d.v]
    o=d.emit('Dry_eye_'+str(i))
    papery=[0.]*len(d.v)
    for j,(_,_,first) in enumerate(spans):
        for l in range(1,N+1):
            for k in range(K):
                outer=abs(cos(tau*k/K))**5
                papery[first+l*K+k]=min(1.,(.25+.83*outer)*B.ease(l/N,0.,.63)+.57*B.ease(l/N,.75,1))
    attr(o.data,P+'papery',papery)
    base=o.shape_key_add(name='After bloom')
    base.id_data.name=o.name+'_shrivel'
    curled=o.shape_key_add(name='Parchment')
    # The dry points of the old flower curl back toward the fruit.
    # Keep the heel of each sepal and the tiny stamens in the throat.
    for j,(v,w,first) in enumerate(spans):
        for l in range(1,N+1):
            t=l/N
            turn=(.37,.82,-.26,.57,.17)[(j+i)%5]*t*t
            for k in range(K):
                q=first+l*K+k
                curled.data[q].co=d.v[q]+V((0,0,turn*.00161))+w*(.00097*turn)-v*.00048*t*t
    for g,x in [(145,0),(150,.064),(159,.657),(167,.955),(171,1)]:
        curled.value=x
        curled.keyframe_insert(data_path='value',frame=B.lf(g+2*i))
    return o

def _pedicel(i,length):
    d=Draw()
    foot=-Z*length
    v=polar((.91,2.02,.89)[i])
    if i==0:
        pts=[Z*.00084,-Z*.0022-v*.00046,foot*.26-v*.00106,foot*.61-v*.00061,
             foot*.884+v*.00047,foot,foot-Z*.0026]
    elif i==1:
        pts=[Z*.00091,-Z*.0021+v*.00034,foot*.31+v*.00149,foot*.55+v*.00216,
             foot*.737+v*.00201,foot,foot-Z*.00272]
    else:
        pts=[Z*.00069,-Z*.0031+v*.00034,foot*.39+v*.00196,foot*.767+v*.0031,
             foot,foot-Z*.0032]
    scale=(1.167,1.011,1.)[i]
    radii=[1.34,1.53,1.29,1.23,1.31,1.25,1.27,1.39,1.73,1.96,1.45]
    d.tube(smooth(pts,4),[t*scale*.001 for t in radii],'Fruit_stalk',16,.078)
    d.nut(foot+Z*.00047,.00213*scale,.00159,Z,'Fruit_stalk',12)
    if i<2:
        # Rough calyx-like cork at the socket. A small ridge catches above
        # the flesh and breaks what would be a simple tube silhouette.
        R=rng(9430+i)
        for j in range(8):
            u=polar(j*tau/8+.32)
            tip=foot+u*(.0018*scale)+Z*R.uniform(.00092,.00154)
            d.tube([foot+u*(.0025*scale)-Z*.00073,tip,
                    tip-u*.00037+Z*R.uniform(.00021,.00083)],
                   [.00068,.00052,.00015],'Rim' if j%2 else 'Fruit_stalk',6,.15)
    # Cork collar and the crescent of a scar left by a shed bract.
    up=unit(pts[0]-pts[2])
    p=pts[1]+up*.00061
    d.tube([p+up*.00071,p,p-up*.00041],[.00136,.00176,.00139],'Rim',14,.112)
    side=polar(-.04 if i==0 else 1.07)
    d.nut(pts[2]+side*.00118,.00035,.00062,up,'Bud',6)
    return d.emit('Stalk_'+str(i))

def pear_body(i):
    if i<2: return _fruitlet(i)
    d=Draw(); d.use('Fruitlet')
    pts=smooth(HOOK_PROFILE,3)
    k=40
    marks=[]
    for j,(r,z) in enumerate(pts):
        for n in range(k):
            a=n*tau/k
            s=sin(5*a+i+z*.69)
            flank=cos(3*a-3.1*z+i*2)
            taper=B.ease(z,.0,.45)*B.ease(z,.50,.454)
            v=polar(a)
            wid=1+(.017+.031*B.ease(z,-.18,-.49))*s+.015*flank+.021*cos(a+z*3+i)
            wid+=.0062*sin(a*11+z*7+i)*cos(17*z-a*4)
            scuff=pear_marks(i,a,z)
            marks.append(scuff)
            radial=max(.00014,r)*wid*(1-.009*scuff)
            p=v*radial
            p.x-=.021*taper
            p.y+=.019*sin(pi*(z+.49))*(i-1)
            p.z=z-.012*(s+.49)*exp(-((z+.47)/.056)**2)*B.ease(r,0,.087)+.016*flank*r
            p.z+=.00275*sin(a*4+z*8)*cos(a*6-z*7)*B.ease(r,0,.04)
            d.v.append(p)
        if j: d.bridge(k*(j-1),k*j,k)
    d.face(list(reversed(range(k)))); d.face(list(range(len(d.v)-k,len(d.v))))
    sepal_star(d,i)
    o=d.emit('Small_pear')
    attr(o.data,P+'cortex',d.v,'FLOAT_VECTOR')
    attr(o.data,P+'scuff',marks+[0.]*(len(d.v)-len(marks)))
    attr(o.data,P+'ripening',[0.]*len(d.v))
    return o

def green_motion(i,g):
    if i==2:
        a,b,y=B.at([(137,1,2,0),(168,3,-1,4),(180,1,-3,7),(201,-4,3,-1),(219,2,1,-8),(238,-1,-1,-3)],g)
        q=Euler(tuple(radians(x) for x in (a,b,y))).to_quaternion()
        h=.060
        p=B.spur(g)-q@(Z*.0495)
    else:
        a,b,y=B.at([(136,-2,1,-5),(143,1,4,-3),(147,2,-1,2),(153,-2,-4,6),
                     (160,3,1,-4),(166,-2,4,2),(173,1,0,5),(181,-2,-2,0),(211,1,1,3),(234,0,-1,0)],g+3*i)
        q=Euler(tuple(radians(x) for x in (a+(-4,4)[i],b+(-7,6)[i],y+(14,-51)[i]))).to_quaternion()
        p,h=B.green_pear(i,g)
    return p,h,q

def joint(i,g):
    p,h,q=green_motion(i,g)
    return p+q@(Z*(.48*h+(.0213,.0168,.0207)[i]))

def _dew(pear,i):
    # Remnant beads under the shaded cheek shrink back into the waxy
    # bloom while the sky clears. Use points of the actual expanding
    # surface, even in the subframes of the shutter.
    if 'Dew' not in M:
        m,b=base_mat('Dew',(1.,1.,1.,1.),.036)
        b.inputs['IOR'].default_value=1.333
        b.inputs['Transmission Weight'].default_value=1.
    locs=((-1.362,-.297,.84,147,156),
          (1.317,-.404,1.49,150,158))
    sample=pear.data.shape_keys.key_blocks
    n=FRUIT_AROUND
    for j,(ang,z,r,start,end) in enumerate(locs):
        column=round(ang*n/tau)%n
        row=min(range(5,69),key=lambda l:abs(sample[0].data[l*n+column].co.z-z))
        ix=row*n+column
        def values(key):
            v=key.data
            x=v[ix].co
            side=v[row*n+(column+1)%n].co-v[row*n+(column-1)%n].co
            up=v[ix+n].co-v[ix-n].co
            return x,side.cross(up).normalized()
        mature,mature_n=values(sample[0])
        young,young_n=values(sample[1])
        d=Draw()
        d.use('Dew')
        # Spherical cap pinched at the contact line. Its local y-axis
        # points along the downslope of the fruit.
        for l in range(11):
            angle=2.04*(1-l/10)+.01
            width=sin(angle)*(1-.037*cos(angle*3))
            h=cos(angle)+.172
            for k in range(20):
                a=tau*k/20
                v=polar(a)
                v.x*=.991
                v.y*=1.078
                d.v.append(v*width+Y*(.163*h)+Z*h)
            if l: d.bridge((l-1)*20,l*20,20)
        d.face(list(range(19,-1,-1))); d.face(list(range(200,220)))
        o=d.emit('Dew_%i_%i'%(i,j))
        # At bead size approximate unattenuated light under the water.
        # The lighting rig deliberately does not trace refractive caustics.
        o.visible_shadow=False
        o.rotation_mode='QUATERNION'
        prev=None
        for f,g in B.frames():
            pos,h,q=green_motion(i,g)
            weight=_juvenile(i,g)
            normal=q@(mature_n.lerp(young_n,weight).normalized())
            side=unit(normal.cross(Z))
            down=normal.cross(side)
            rot=Matrix((side,down,normal)).transposed().to_quaternion()
            if prev and prev.dot(rot)<0: rot.negate()
            o.location=pos+q@(mature.lerp(young,weight)*h)
            o.rotation_quaternion=rot
            a=max(.0007,1.-B.ease(g,start,end))*r*.001
            o.scale=(a,a,a*(.64+.36*B.ease(end-g,0,12)))
            for path in ('location','scale','rotation_quaternion'):
                o.keyframe_insert(path,frame=f)
            prev=rot
        B.linear(o)

def pear(i):
    o=pear_body(i)
    a=_pedicel(i,(.0213,.0168,.0207)[i])
    pieces=[o,a]
    if i<2:
        sepals=_dried_eye(i)
        pieces.append(sepals)
        tilt=Quaternion(Z.cross(polar(EYE_ANGLE[i])),-EYE_TILT[i])
    for ob in pieces: ob.rotation_mode='QUATERNION'
    for f,g in B.frames():
        pos,h,q=green_motion(i,g)
        a.location=joint(i,g)
        o.location=pos
        o.scale=(h,)*3
        o.keyframe_insert('scale',frame=f)
        if i<2:
            sepals.location=pos+q@(_eye_offset(i)*h)
            sepals.rotation_quaternion=q@tilt
        o.rotation_quaternion=q
        a.rotation_quaternion=q
        for ob in pieces:
            for path in ('location','rotation_quaternion'): ob.keyframe_insert(path,frame=f)
    for ob in pieces: B.linear(ob)
    if i==0: _dew(o,i)

def air_curve(seed):
    """The buds still move on days when the pair carry no fruit."""
    r=rng(seed)
    g=-26; keys=[]
    while g<752:
        keys.append((g,r.uniform(-.009,.007),r.uniform(-.005,.006),r.uniform(-.0011,.0018),
                     r.uniform(-12,12),r.uniform(-8,8)))
        g+=r.randint(6,13)
    return keys

def pair(fans):
    for i,pp in enumerate(B.PAIR):
        p=V(pp)
        off=V(((-1)**i*.028,.008,.15))
        tip=joint(i,144)
        pts=smooth([fans[1][-1],fans[1][-1].lerp(p,.32)+V((.055,-.043+i*.12,.062)),
                    p+off*1.7,p+off,tip+V((-.007,.014 if i else -.002,.072)),
                    tip+V((-.006 if i else .003,.004 if i else .009,.039)),
                    tip+V((.001,-.001 if i else .003,.016)),tip],6)
        gust=air_curve(3781+i)
        def delta(g):
            free=1-B.ease(g,121,134)+B.ease(g,236,249)
            return joint(i,g)-tip+V(B.at(gust,g)[:3])*free
        leaves=[(.019,-1.78 if i==0 else 1.24,.128 if i==0 else -.19,.754),(.055,-1.34 if i==0 else 2.057,.16 if i==0 else .387,.861),
                (.162,.346,.131 if i==0 else .44,.81),(.042,.37 if i==0 else .881,-.99 if i==0 else -.084,.865 if i==0 else .786),(.132,2.933,.08,.77),
                (.157 if i==0 else .036,-1.94 if i==0 else -2.352,-.223 if i==0 else -.164,.685),(.205,1.957 if i==0 else 1.23,-.395,.82)]
        close_shoot(i,pts,[.0098,.0068,.0044,.0035,.00305,.00247,.0022,.00163],delta,leaves)
        if B.STATE=='C': pear(i)

def whip():
    p=V(B.HOOK); x=unit((-.855,.519,0))
    center=p+Z*.291+x*.08-Y*.015
    arc=[]
    for k in range(21):
        a=radians(78-CURL_DEGREES*k/20)
        b=x*(CURL_RADIUS+.008*sin(a*4+.21))*cos(a)+Z*(.098+.007*cos(a*3))*sin(a)
        arc.append(center+b+V((.016,.023,.005))*sin(a+2.1))
    line=[V(B.LIMBS[2]),p+V((.058,.141,.661)),p+V((.014,.106,.543)),
          p+V((.005,.038,.493)),p+V((-.025,.001,.426)),
          p+V((-.051,.002,.401)),p+V((-.073,.012,.39))]
    line+=arc+[p+V((-.012,-.009,.205)),p+V((.002,-.012,.198)),p+V((.008,-.007,.181)),
               p+V((.008,.007,.155)),p+V((.014,.008,.112)),
               p+V((.007,.001,.079)),p+V((.006,.004,.043)),p+V((-.0006,.002,.021)),p]
    pts=smooth(line,3)
    leaves=[(.057,3.354,.039,.867),(.089,2.41,.31,.95),(.116,-.214,-.235,.826),(.153,5.442,.407,.761),
            (.168,2.232,.803,.91),(.182,6.03,.676,.967),(.224,.761,.836,.868),(.317,3.28,-.68,.8)]
    close_shoot(2,pts,[.006,.0057,.005,.004,.00386,.00313,.00197],lambda g:B.spur(g)-p,leaves)
    if B.STATE=='C': pear(2)

def wind(arms,fans):
    """A pulse travels west from the sea-side branches. All meshes and the
    instance roots sample the same field. Growth wood stays fixed at the
    scaffold, flower clusters tremble, new leaves quiver on their petioles.
    """
    from mathutils.kdtree import KDTree
    anchors=[p for chain in arms+fans for p in chain]
    fixed=KDTree(len(anchors))
    for i,p in enumerate(anchors): fixed.insert(p,i)
    fixed.balance()
    curves=[]
    for i in range(5):
        R=rng(2012+i)
        g=-18
        knots=[]
        while g<746:
            knots.append((g,R.uniform(-1,.96)))
            g+=R.randint(6,15) if i<3 else R.randint(3,8)
        keys=[]
        for f,g in B.frames():
            v=B.at(knots,g)[0]
            if i in (1,3) and 146<g<165:
                v+=min(.49,max(-.49,(B.clearing(g)-B.ease(g,145,166))*3.49))
            keys.append((f,v))
        curves.append(keys)
    for name in ('Fruiting_sprays','Short_spurs','Bourse_shoots','Watershoots','Hangers','Pendant','Foliage','Blossom'):
        o=C.objects.get(P+name)
        if not o: continue
        verts=o.data.vertices
        p=np.empty((len(verts),3),np.float32)
        verts.foreach_get('co',p.ravel())
        w=np.array([B.ease(fixed.find(a)[2],.023,.339) for a in p])
        x,y,z=p.T
        u=1.23*x-.48*y+z*.711
        v=3.32*y-2.61*x+z*2.43
        basis=o.shape_key_add(name='Rest')
        basis.id_data.name=o.name+'_wind'
        fields=[(np.ones_like(u),(-.0089,.0015,.0009)),(np.cos(u),(-.0056,-.0013,.0041)),
                (np.sin(u),(-.0061,.003,-.0017)),(np.sin(v),(.003,-.00241,.0025)),
                (np.cos(v),(-.002,-.00272,.00205))]
        for j,(mask,vec) in enumerate(fields):
            key=o.shape_key_add(name='Breeze_'+str(j))
            key.slider_min=-1.5; key.slider_max=1.5
            key.data.foreach_set('co',(p+np.outer(w*mask,vec)).astype('f').ravel())
            for frame,value in curves[j]:
                key.value=value
                key.keyframe_insert(data_path='value',frame=frame)
        B.linear(basis.id_data)

def organise_graph(t):
    """Leave the editable shaders and instancers laid out upstream from
    their output. No application preference or active editor required."""
    consumers={n:[] for n in t.nodes}
    for link in t.links:
        consumers[link.from_node].append(link.to_node)
    # All graphs here are directed and acyclic.
    depths={}
    def rank(n):
        if n not in depths:
            depths[n]=max((1+rank(p) for p in consumers[n]),default=0)
        return depths[n]
    layers={}
    for n in t.nodes:
        layers.setdefault(rank(n),[]).append(n)
    for d,layer in sorted(layers.items()):
        def ordinate(n):
            return sum(p.location.y for p in consumers[n])/max(1,len(consumers[n]))
        layer.sort(key=ordinate,reverse=True)
        heights=[534 if n.type in ('TEX_IMAGE','TEX_NOISE','TEX_VORONOI','BSDF_PRINCIPLED','INSTANCE_ON_POINTS')
                 else 345 if n.type in ('MATH','MIX_RGB','VECT_MATH','VALTORGB','MAP_RANGE') else 297 for n in layer]
        y=sum(heights)*.5
        for n,height in zip(layer,heights):
            n.location=(450-334*d,y)
            n.select=False
            y-=height

def build():
    global C
    M.clear()
    C=B.collection('TREE')
    palette()
    trunk()
    new_wood()
    arms=framework()
    fans=orchard(arms)
    sites=shoots(fans,arms)
    canopy(sites,fans,arms)
    pair(fans)
    whip()
    wind(arms,fans)
    for m in M.values():
        organise_graph(m.node_tree)
    for label in ('Foliage','Blossom'):
        o=C.objects.get(P+label)
        if o: organise_graph(o.modifiers[0].node_group)
