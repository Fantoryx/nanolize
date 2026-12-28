"""Receding inundation. X east, Y north. All sites are the base survey in metres.

BANKS contains dry ground, its skirt underwater, mud and low vegetation only.
Fixed contact geometry is separate from the moving shoots. All scattering is
deterministic and has a single level of detail over the whole flight.
For shoreline placement see STANDS, FRINGES, TOES and STALK_PILES. PLOTS
and BASINS locate the near beds. The far ground uses B.FLOOD_PLOTS and
B.SILT_BARS directly. N_* are the survey counts. See check_plan() below.
To adjust motion, plant_nodes controls the travelling breeze. TIP_FLEX
and nod_leaves handle the independent bending in the original plants.
"""
from os import environ as _film_env
import math
import os
from functools import lru_cache
from math import pi, sin, cos, atan2, hypot, radians, sqrt, exp, floor, tau
from random import Random
from mathutils import Vector
import numpy as np
import bpy
import base as B
from base import mix, clamp, ease, bank_z, island_edges, island_z, WATER_Z as W

SEED_PLAIN, SEED_FAR, SEED_REED, SEED_THICKET = 3804, 634, 986, 156
SEED_PLOT, SEED_SNAGS, SEED_PATH, SEED_STRAW = 1186, 917, 1232, 947
N_FIELDS, N_BARS, N_WASH = 96, 192, 7
N_PLOTS, N_REEDS, N_SHRUBS, N_SEDGE, N_TOES = 16, 34, 18, 7, 5
N_TUSSOCK, N_FORK = 10, 122
N_REED_GAPS, N_CUTS, N_PATH_GAPS, N_STRAW = 9, 12, 4, 11
N_ROOTS, N_SNAPS, N_STRAYS, N_LIPS = 8, 6, 8, 9
SNAPPED_STANDS = (1, 5, 7, 14, 21, 28)
WIND_START, WIND_FULL = 404, 440
GUST_RISE, GUST_PEAK, GUST_FALL, GUST_END = 464, 491, 550, 588

# Only a tiny fraction of the samples are near houses or a worn path.
# Spatial filters avoid repeatedly walking the full survey for each point.
# B.house_clear remains the arbiter on every candidate site.
bank_x=lru_cache(4096)(B.bank_x)
YARDS=tuple((min(x-w/2-1 for x,y,w,d,*_ in a),max(x+w/2+1 for x,y,w,d,*_ in a),
             min(y-d/2-1 for x,y,w,d,*_ in a),max(y+d/2+1 for x,y,w,d,*_ in a))
            for a in B.HOUSES.values())

def yard_clear(x,y,extra=0):
    if abs(x-B.MINARET[0])<=4+extra and abs(y-B.MINARET[1])<=4+extra:
        return B.house_clear(x,y,extra)
    for a,b,c,d in YARDS:
        if a-extra<=x<=b+extra and c-extra<=y<=d+extra:
            return B.house_clear(x,y,extra)
    return True

@lru_cache(256)
def close_sections(y):
    indices=[i for i,(a,b) in enumerate(zip(B.EDGE_PATH,B.EDGE_PATH[1:]))
             if min(a[1],b[1])-3<=y<=max(a[1],b[1])+3]
    if not indices:return None
    points=B.EDGE_PATH[indices[0]:indices[-1]+2]
    xs=[p[0] for p in points]
    return min(xs)-2.1,max(xs)+2.1,points

def path_margin(x,y):
    """Distance to the path inside the 2 m planting exclusion check."""
    row=close_sections(floor(y))
    if row and row[0]<=x<=row[1]:
        return B.path_distance(x,y,row[2])
    return 1.e5

# Shared geometry and material helpers

PFX='BANKS_'
ATTR=PFX+'albedo'
SILT=(.16,.102,.061)
DUST=(.35,.228,.136)
SOD=(.089,.112,.033)
CANES=(.119,.202,.065)
FERN=(.055,.111,.032)
STRAW=(.343,.215,.097)
BARK=(.105,.066,.035)
PLUME=(.485,.333,.175)
def mul(a,k):return (a[0]*k,a[1]*k,a[2]*k)
def tint(a,b,t):return (mix(a[0],b[0],t),mix(a[1],b[1],t),mix(a[2],b[2],t))

def obj(name,me):
    o=bpy.data.objects.new(PFX+name,me)
    C.objects.link(o)
    return o

class Patch:
    """Point colours carry the broad planting, leaf gradients and wear."""
    def __init__(self):
        self.v=[]
        self.f=[]
        self.c=[]
        self.blades=[]
    def pt(self,p,c):
        self.v.append(tuple(p))
        self.c.append((*c,1))
        return len(self.v)-1
    def strip(self,a,b,closed=False):
        for j in range(0 if closed else 1,len(a)):
            self.f.append((a[j-1],a[j],b[j],b[j-1]))
    def tube(self,ps,radii,c,n=4):
        points=list(map(Vector,ps))
        tangent=(points[-1]-points[0]).normalized()
        u=tangent.orthogonal().normalized()
        v=tangent.cross(u)
        normal=[cos(tau*i/n)*u+sin(tau*i/n)*v for i in range(n)]
        last=None
        for p,r in zip(points,radii):
            ring=[self.pt(p+r*d,c) for d in normal]
            if last:self.strip(last,ring,True)
            last=ring
    def blob(self,r,p,rx,ry,rz,c,n=7):
        x,y,z=p
        q=r.random()*tau
        a=self.pt((x,y,z-rz),mul(c,.56))
        b=self.pt((x+.14*rx,y,z+rz),c)
        prev=None
        for h,s in ((-.45,.83),(.34,1.)):
            ring=[]
            for j in range(n):
                t=tau*j/n+q
                w=r.uniform(.75,1.16)*s
                pt=(x+rx*w*cos(t),y+ry*w*sin(t),z+rz*(h+r.uniform(-.23,.25)))
                ring.append(self.pt(pt,mul(c,r.uniform(.63,1.27))))
            if prev:
                self.strip(prev,ring,True)
                for j in range(n):self.f.append((ring[j-1],ring[j],b))
            else:
                for j in range(n):self.f.append((ring[j],ring[j-1],a))
            prev=ring
    def emit(self,name,mat='soil',smooth=True):
        me=bpy.data.meshes.new(PFX+name)
        me.from_pydata(self.v,[],self.f)
        me.materials.append(MAT[mat])
        attr=me.color_attributes.new(name=ATTR,type='FLOAT_COLOR',domain='POINT')
        attr.data.foreach_set('color',np.asarray(self.c,'f').ravel())
        if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(self.f),bool))
        me.update()
        if name in {'West_bank','Island_B','Island_I','Island_C','Undercuts','Sown_ridges','Island_stubble','Landing','Root_crowns','Cove_track','Parcel_lips'}:
            from mathutils.bvhtree import BVHTree
            # Match Cycles' actual triangulation of the non-planar wet slopes.
            tag='A' if name=='West_bank' else name[-1] if name.startswith('Island_') and len(name)==8 else name
            me.calc_loop_triangles()
            faces=np.empty((len(me.loop_triangles),3),'i')
            me.loop_triangles.foreach_get('vertices',faces.ravel())
            GROUND[tag]=BVHTree.FromPolygons(self.v,faces.tolist(),all_triangles=True)
        return obj(name,me)

def node(tree,typ,x,y,**kwargs):
    n=tree.nodes.new(typ)
    n.location=(x,y)
    for k,v in kwargs.items():setattr(n,k,v)
    return n
def put(nt,socket,val):
    if isinstance(val,bpy.types.NodeSocket):nt.links.new(val,socket)
    else:socket.default_value=val
def calc(nt,op,a,b,x=0,y=0,limit=False):
    n=node(nt,'ShaderNodeMath',x,y,operation=op,use_clamp=limit)
    put(nt,n.inputs[0],a)
    put(nt,n.inputs[1],b)
    return n.outputs[0]
def blend(nt,a,b,f,x,y,mode='MIX'):
    n=node(nt,'ShaderNodeMixRGB',x,y,blend_type=mode)
    for i,v in enumerate((f,a,b)):put(nt,n.inputs[i],v)
    return n.outputs[0]
def noise(nt,p,s,detail,x,y):
    n=node(nt,'ShaderNodeTexNoise',x,y)
    put(nt,n.inputs[0],p)
    n.inputs['Scale'].default_value=s
    n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=.66
    return n.outputs[0]

def material(name,kind):
    ma=bpy.data.materials.new(PFX+name)
    ma.use_nodes=True
    nt=ma.node_tree
    nt.nodes.clear()
    out=node(nt,'ShaderNodeOutputMaterial',1200,100)
    bs=node(nt,'ShaderNodeBsdfPrincipled',740,100)
    geo=node(nt,'ShaderNodeNewGeometry',-1400,320)
    p=geo.outputs['Position']
    attr=node(nt,'ShaderNodeVertexColor',-950,740,layer_name=ATTR).outputs[0]
    col=attr
    rough=.78
    bs.inputs['Specular IOR Level'].default_value=.27
    shader=bs.outputs[0]
    if kind=='far':
        d=noise(nt,p,.079,3.6,-650,185)
        col=blend(nt,col,remap(nt,d,.23,.78,.54,1.34,-335,330),1,-80,430,'MULTIPLY')
    elif kind=='soil':
        geo.location=(-2510,325)
        attr.node.location=(-1680,1220)
        col,rough=levee(nt,bs,col,p)
    elif kind=='leaves':
        oi=node(nt,'ShaderNodeObjectInfo',-540,220)
        f=calc(nt,'ADD',.73,calc(nt,'MULTIPLY',oi.outputs['Random'],.64,-290,240),-70,240)
        col=blend(nt,col,f,1,250,410,'MULTIPLY')
        rough=remap(nt,oi.outputs['Random'],.04,.91,.7,.48,220,-148)
        tr=node(nt,'ShaderNodeBsdfTranslucent',730,370)
        put(nt,tr.inputs[0],col)
        m=node(nt,'ShaderNodeMixShader',1010,230)
        m.inputs[0].default_value=.255
        put(nt,m.inputs[1],shader)
        put(nt,m.inputs[2],tr.outputs[0])
        shader=m.outputs[0]
    put(nt,bs.inputs['Base Color'],col)
    put(nt,bs.inputs['Roughness'],rough)
    put(nt,out.inputs[0],shader)
    return ma


# Wet soil and photographed flood debris
# -------------------------------------------------------------------------

def measured_mud():
    # Read two channels only. Macro wear, the waterline and matting are separate.
    import assets, supplied
    def load_maps(set_name):
        pics=[]
        for key in ('color','disp'):
            pic=bpy.data.images.load(assets.path(set_name,key),check_existing=False)
            pic.name=PFX+'Flood_debris_'+key
            pic.colorspace_settings.name='sRGB' if key=='color' else 'Non-Color'
            pics.append(pic)
        return pics[0],pics[1],assets.info(set_name)['size_m']
    def eroded_silt():
        return None
    if os.path.isfile(os.path.expanduser((_film_env["FILM_ROOT"] + "/assets/supply/BANKS.json"))) and os.environ.get('C2V_ASSETS_ALLOWED')=='1':
        return supplied.take('BANKS',load_maps,eroded_silt)
    return eroded_silt()

def remap(nt,v,a,b,c,d,x,y):
    n=node(nt,'ShaderNodeMapRange',x,y)
    for i,val in enumerate((v,a,b,c,d)):put(nt,n.inputs[i],val)
    return n.outputs[0]

def vec(nt,op,a,b,x,y):
    n=node(nt,'ShaderNodeVectorMath',x,y,operation=op)
    put(nt,n.inputs[0],a)
    put(nt,n.inputs['Scale' if op=='SCALE' else 1],b)
    return n.outputs[0]

def levee(nt,bs,attr,p):
    # Damp zones depend on height above the river. Below the splash line water
    # occupies pores, darkening the bank. Patches of silt keep their rough skin.
    coarse=noise(nt,p,.38,5,-2200,760)
    grain=noise(nt,p,6.2,4.1,-2200,410)
    clay=noise(nt,p,22,2.3,-2200,70)
    sep=node(nt,'ShaderNodeSeparateXYZ',-2050,-480)
    put(nt,sep.inputs[0],p)
    h=calc(nt,'SUBTRACT',sep.outputs[2],W,-1810,-440)
    g=calc(nt,'ADD',coarse,grain,-1880,690)
    relief=calc(nt,'ADD',grain,clay,-1810,230)
    tint1=remap(nt,g,.61,1.4,.47,1.61,-1610,1060)
    col=blend(nt,attr,tint1,1,-1370,940,'MULTIPLY')
    dry=calc(nt,'ADD',h,remap(nt,g,.64,1.37,-.135,.135,-1550,-110),-1330,-240)
    wet=remap(nt,dry,.055,.385,1,0,-1120,-60)
    tide=remap(nt,dry,.36,.58,.68,0,-1120,-375)
    col=blend(nt,col,(.61,.52,.46,1),tide,-790,1080,'MULTIPLY')
    col=blend(nt,col,(.226,.218,.236,1),wet,-410,950,'MULTIPLY')
    rough1=remap(nt,relief,.53,1.41,.63,.91,-850,-550)
    wetgloss=calc(nt,'MULTIPLY',wet,remap(nt,clay,.14,.9,.531,.31,-810,-150),-500,-220)
    rough=calc(nt,'MAXIMUM',.174,calc(nt,'SUBTRACT',rough1,wetgloss,-215,-345),47,-328)
    maps=measured_mud()
    if maps:
        rgb,height,m=maps
        # At source size 1.3 m the pebbles are mostly two or three pixels.
        # Distort coordinates slightly and mix the grit with uncovered clay.
        bend=node(nt,'ShaderNodeTexNoise',-2180,-790)
        put(nt,bend.inputs['Vector'],p)
        bend.inputs['Scale'].default_value=.7
        bend.inputs['Detail'].default_value=2.8
        offset=vec(nt,'SCALE',bend.outputs[1],.41,-1860,-850)
        uv=vec(nt,'SCALE',vec(nt,'ADD',p,offset,-1620,-780),1/m,-1410,-840)
        def projected(img,y):
            n=node(nt,'ShaderNodeTexImage',-1150,y,projection='BOX',projection_blend=.25,image=img)
            put(nt,n.inputs[0],uv)
            return n.outputs[0]
        grit=vec(nt,'SCALE',projected(rgb,-930),8.,-600,-885)
        grit=vec(nt,'MINIMUM',grit,(2.4,2.4,2.4),-340,-850)
        strength=remap(nt,coarse,.25,.72,.48,.125,-245,520)
        col=blend(nt,col,grit,strength,110,725,'MULTIPLY')
        chips=calc(nt,'MULTIPLY',projected(height,-1300),1.7,-530,-1275)
        relief=calc(nt,'ADD',relief,chips,65,-650)
    bump=node(nt,'ShaderNodeBump',450,-400)
    bump.inputs['Strength'].default_value=.57
    bump.inputs['Distance'].default_value=.022
    put(nt,bump.inputs['Height'],relief)
    put(nt,bs.inputs['Normal'],bump.outputs[0])
    return col,rough


# Survey cross sections, house pads, palm seats and underwater skirts
# -------------------------------------------------------------------------

# Mud across the path below a dry wall, two wet hollows, hoof churn by the landing.
TRACK_BREAKS=((-259,1.05),(-298,.94),(-321,1.17),(-352,1.31))

def track(y):
    if y<B.EDGE_PATH[-1][1] or y>B.EDGE_PATH[0][1]:return None
    for (x0,y0),(x1,y1) in zip(B.EDGE_PATH,B.EDGE_PATH[1:]):
        if y1<=y<=y0:
            c=mix(x0,x1,(y0-y)/(y0-y1))
            return c,hypot((x1-x0)/(y1-y0),1.)
    return None

# Shortcuts eroded into the turf. Coordinates are metres. An arm branches
# across the threshing ground, one reaches the plots and one the water.
WALKS=(
    ((125.,-301.9),(134.,-300.65),(144.7,-300.04),(155.3,-299.56),(161.2,-299.9),
     (165.,-299.25),(169.,-297.0)),
    ((155.,-299.8),(157.9,-294.),(160.,-290.),(163.,-286.4),(164.,-285.3)),
    ((164.,-278.),(168.,-284.),(171.1,-288.6),(177.6,-289.5),(181.9,-293.4),(184.7,-301.5)),
    ((166.4,-292.6),(171.2,-296.4),(174.9,-301.2),(177.6,-305.7)),
    ((168.,-329.6),(163.8,-333.5),(155.6,-335.3),(146.8,-334.9),(139.6,-336.6)),
    ((165.,-258.),(168.4,-261.7),(170.2,-267.5),(171.,-269.2)))
RUNS=[(min(a for a,b in t)-3,max(a for a,b in t)+3,min(b for a,b in t)-3,max(b for a,b in t)+3,t)
      for t in WALKS]

def cross_trail(x,y):
    return min((B.path_distance(x,y,t) for a,b,c,d,t in RUNS if a<x<b and c<y<d), default=99.)

def passage(y):
    # The tread meanders inside the surveyed ribbon. At the worn switchback
    # east of the two palms people cut the corner. Guard the narrow cove.
    gain=ease((y+310)/9)*ease((-y-223)/7)
    drift=(.264*sin(.327*y+.41)+.12*cos(.728*y)+.091*sin(.94*y)
           +.74*exp(-((y+282)*.46)**2)-.32*exp(-((y+305)*.54)**2))
    return drift*gain

def trail(x,y):
    if not -372.6<y<-222.5:return 0
    d=path_margin(x-passage(y),y)
    if d>1.98:return 0
    t=ease((1.31-d+.15*sin(x*3.55-y*2.5)+.11*cos(1.6*y)+.16*cos(.41*y))/.77)
    for yc,width in TRACK_BREAKS:
        if abs(y-yc)<2*width:
            t*=1-.98*ease((1.37*width-abs(y-yc+sin(4.7*x)*.26+.22*(x-track(y)[0])))/.79)
    return t

def trodden(x,y,c,grain):
    other=cross_trail(x,y)
    w=.68+.13*sin(.77*x+y*.41)+.18*cos(1.28*y-.65*x)
    c=tint(c,tint((.192,.128,.073),(.38,.275,.163),grain),
           .76*ease((w+.67-other)/1.11))
    # The footprints churn the earth through a narrow central band. Plants
    # disappear before the path itself gets pale from wear.
    d=path_margin(x-passage(y),y)
    if d>2.:return c
    wheel=ease((.76+.14*cos(1.82*y)-d)/.68)
    s=trail(x,y)
    damp=ease((1.74-d)/.82)*(1-s)
    c=tint(c,tint((.079,.044,.029),SILT,grain),damp*.89)
    track_dust=tint((.204,.121,.079),(.322,.231,.148),grain)
    return tint(c,mul(track_dust,1+wheel*.33),s)

def soil_colour(k,x,y,z):
    h=z-W
    if h<0:return tint(SILT,(.32,.238,.107),ease(-h))
    g=.5+.19*sin(x*.83+y*.52)+.22*cos(x*.26-y*.23)+.16*sin(y*1.8-x*1.2)
    if k in ("B","C") or (k=="A" and (y<-500 or y>-180)):
        g=.47+.155*sin(x*.116+y*.103)+.133*cos(x*.137-y*.17)+.077*g
    verge=tint((.03,.085,.023),(.188,.205,.051),clamp(g))
    c=tint(SILT,verge,clamp(.3+g*.9)*ease(h/.32))
    if k=='A':
        seam=x-B.seam_x(y)
        # Windblown sand and silt alternate along the outer edge. The roots
        # of thorn scrub stop the first tongues of sand at different heights.
        arid=bank_x(y)-x
        edge=8.1+3.32*cos(y*.27)+2.11*sin(.67*y)+2.3*g
        margin=min(edge,(bank_x(y)-B.seam_x(y))*.84)
        sand=(.488,.325,.177)
        aridity=ease((margin-seam)/max(.5,margin))*ease(arid/2)
        till=mul(tint(SILT,DUST,g),.76+.37*g)
        c=tint(tint(c,till,.64*ease(1.-seam/13)),sand,aridity)
        if abs(seam)<.03:c=tint(c,sand,.66)
        if -341<y<-296 and x>122:
            bare=ease((22-abs(y+318))/6)*ease((x-122)/4)
            wet_tan=(.127,.073,.046)
            upper=tint((.218,.12,.064),(.315,.214,.104),g)
            band=(1+.19*sin(7*h+.97*sin(y*1.4))+.21*cos(3.7*h+.73*y))
            wall=tint(wet_tan,mul(upper,band),ease((h-.37)/2.09))
            c=tint(c,tint(wall,DUST,ease((h-2.7)/1.19)),.92*bare)
        if -396<y<-340 and x>124:
            # Hoof-polished runs by the shallows interrupt the dark spine of sod.
            u=bank_x(y)-x
            scar=min(abs(y-y0-.32*u-.65*sin(.49*x)) for y0 in (-389,-385,-369,-362))
            scuff=ease((1.26-scar)/1.03)*ease((13-u)/4)
            c=tint(c,tint(SILT,DUST,g*.6),scuff*.83)
            c=tilled_ground(x,y,c)
        if -303<y<-266 and x>128:c=tilled_ground(x,y,c)
        if -377<y<-223:
            c=trodden(x,y,c,clamp(g))
        if -335<y<-319 and 161<x<168:
            # Old cut behind the walking shelf. Thin vertical runnels expose
            # a dark ferruginous clay layer at the foot of the compacted pad.
            strength=ease((6.3-abs(y+327))/2.1)*ease((x-163.7)/1.53)*ease((167.17-x)/.83)
            wash=clamp(.56+.23*sin(3.71*y+.42*h)+.22*cos(7.43*y-h*.91))
            bed=tint((.087,.046,.028),(.312,.187,.108),wash)
            c=tint(c,bed,strength*ease((h-1.7)/.56))
        if -396<y<-341 and x>148:
            c=tint(c,verge,.081*ease((h-.07)/.57))
    elif k=='I':
        # Humus and the frond litter left by palms interrupt the bare silt.
        patch=ease(.57+.33*cos(y*1.67+x*1.31)+.41*sin(2.85*x-.43*y))
        c=tint(c,tint((.082,.051,.032),(.185,.152,.092),patch),.68)
    else:
        a,b,_=B.VILLAGE_B if k=='B' else B.VILLAGE_C
        c=tint(c,DUST,ease((36-abs(x-a))/8)*ease((31-abs(y-b))/7)*ease(h/1.5))
        if k=='B':
            # A second cleared yard at the west approach to the island village.
            c=tint(c,tint(DUST,SILT,g*.49),ease((14-abs(x-369))/5)*ease((8-abs(y+502))/3))
    return mul(c,.7+.55*g)

def seats(k):
    """Insert the *actual* root and foundation coordinates into their own section."""
    out={}
    for group,x,y,z,h in B.PALM_SITES:
        owner={'village':'C','egret':'B','islet':'I','flats':None}.get(group,'A')
        if owner==k:out.setdefault(y,{})[x]=z
    for x,y,*_ in B.HOUSES.get(k,()):
        out.setdefault(y,{})[x]=B.land_z(x,y)
    if k=='B':
        x,y,z=B.MINARET
        out.setdefault(y,{})[x]=z
    return out

def stitch(g,last,row):
    """Zip a survey interval. One edge might have extra shore/pad vertices."""
    p,q=0,0
    while p+1<len(last) or q+1<len(row):
        a=last[p][0]
        b=row[q][0]
        da=last[p+1][1] if p+1<len(last) else 2.
        db=row[q+1][1] if q+1<len(row) else 2.
        if abs(da-db)<1e-5 or (
                da<1 and db<1 and abs(da-db)<.43*min(da-last[p][1],db-row[q][1])):
            g.f.append((a,last[p+1][0],row[q+1][0],b))
            p+=1
            q+=1
        elif da<db:
            g.f.append((a,last[p+1][0],b))
            p+=1
        else:
            g.f.append((a,row[q+1][0],b))
            q+=1

def stations(k):
    """Root seats, integer land seam and the denser erosion windows."""
    if k=='A':
        ys=set(B.SEAM_YS)
        windows=((-336,-306,6),(-408,-241,3),(-384,-338,6),(-308,-275,6))
    elif k=='I':
        ys=set()
        windows=((-261,-241,7),)
    elif k=='B':
        ys=set(range(-570,-249))
        windows=((-400,-340,5),(-337,-270,2))
    else:
        ys=set(range(-275,-124))
        windows=()
    for a,b,n in windows:ys.update(j/n for j in range(a*n,b*n+1))
    if k!='A':
        lo,hi=B.ISLANDS[k][0][0],B.ISLANDS[k][-1][0]
        ys.update(lo-d for d in (1,4,8))
        ys.update(hi+d for d in (0,1,4,8))
    return ys

def slices(k,y):
    if k=='A':
        a,b=B.seam_x(y),bank_x(y)
        if int(y)!=y:
            # Linear interpolation between common surveyed vertices. A skirt
            # below this edge seals the interface even when seen from below.
            a=mix(B.seam_x(floor(y)),B.seam_x(floor(y)+1),y-floor(y))
        fine=-415<y<-225
        n=max(2,int((b-a-5)/2.42)) if fine else (5 if -870<y<-180 else 2)
        if -394<y<-340:n=max(n,int((b-a-5)/1.24))
        w=min(6,b-a-.4)
        xs=[mix(a,b-w,j/n) for j in range(n)]
        if fine:
            xs.extend(b-w*t for t in (1,.85,.7,.56,.42,.31,.22,.14,.072,.027,0))
            xs.extend((b+.45,b+2.65,b+8))
            if -334<=y<=-303:xs.extend(x for x in range(125,179) if a<x<b-5.95)
            if -332.5<y<-321.5:
                xs.extend((166.31,166.36,166.41,166.49,166.58,166.69,166.85))
            u=track(y)
            if u:
                center,scale=u
                ts=(-1.67,-1.26,-1.1,-.92,-.59,0,.64,.91,1.13,1.31,1.57) if -337<y<-305 else (-1.39,-.96,-.58,0,.58,.96,1.39)
                for t in ts:
                    x=center+scale*t
                    if a+.08<x<b:xs.append(x)
        else:
            xs.extend(b-w*t for t in (1,.53,0))
            xs.extend((b+2,b+8))
        return a,b,sorted(set(xs))
    a,b=island_edges(k,y)
    w=min(7,(b-a)*.46)
    n=6 if k!='I' else 5
    if k=='B' and -408<y<-270:
        edge_d=(0,.035,.083,.13,.21,.36,.54,.76,1.)
    elif k=='I':edge_d=(0,.057,.126,.22,.39,.56,.73,1.)
    else:edge_d=(0,.22,.53,1.)
    xs=[a-8,a-2.1]+[a+w*t for t in edge_d]
    xs.extend(mix(a+w,b-w,i/n) for i in range(1,n))
    xs.extend((b-w,b-.6*w,b-.25*w,b,b+2,b+8))
    return a,b,sorted(set(xs))

def cross_sections(k):
    r=Random(SEED_PLAIN+ord(k))
    g=Patch()
    mainland=k=='A'
    roots=seats(k)
    prev=None
    for y in sorted(stations(k)|set(roots)):
        a,b,xs=slices(k,y)
        pads=list(footprint_sections(k,y))
        if pads:
            # Narrow shoulders terminate at the path and at planted seats.
            xs.extend(u for left,right,z in pads for u in (left-.61,left,right,right+.61)
                      if a+.09<u<b-.31 and not any(abs(w-u)<.044 for w in xs))
            xs=sorted(set(xs))
        shoulder=towpath_section(y) if mainland else None
        if y in roots:
            for u in roots[y]:
                xs=[x for x in xs if abs(x-u)>.032 or x==a or x==b or x in roots[y]]
                if u not in xs:xs.append(u)
            xs.sort()
        row=[]
        for i,x in enumerate(xs):
            z=bank_z(x,y) if mainland else island_z(k,x,y)
            if i==0 and mainland:
                z=mix(B.seam_z(floor(y)),B.seam_z(floor(y)+1),y-floor(y)) if int(y)!=y else B.seam_z(y)
            elif not i or i==len(xs)-1:z=W-2.7
            elif x in roots.get(y,{}):z=roots[y][x]
            elif z>W and yard_clear(x,y,.2):
                mask=ease((x-a)/2) if mainland else 1.
                undulate=.048*sin(2.1*x-1.41*y)+.052*cos(x*1.77+y*2.52)+r.uniform(-.041,.041)
                if shoulder:
                    z=bench(shoulder,x,y,z)
                    # Striping and scouring in the scarps above the wet toe.
                    h=z-W
                    east=bank_x(y)-x
                    if east<5.52 and abs((x-shoulder[0])/shoulder[1])>1.12:
                        exposure=ease((5.52-east)/1.74)*ease(h/.52)
                        pore=sin(12*h+3*sin(.76*y))*.084+.054*cos(y*6.71-h)
                        z+=exposure*(pore+.102*sin(y*2.6-x*.6))
                    else:undulate*=.33
                z+=undulate*mask*ease((z-W)/.37)
            elif z<W and k!='A' and (y<=B.ISLANDS[k][0][0]-8 or y>=B.ISLANDS[k][-1][0]+8):
                z=W-2.7
            if pads and x not in roots.get(y,{}):
                for left,right,plane in pads:
                    if left-.061<=x<=right+.061:
                        z=plane
                        break
            # The last bench stands well above a river path cut into
            # desiccated alluvium. Keep the top pad and walking lane level,
            # erode only the narrow shoulder between them.
            cut=mainland and -331.87<y<-322.13 and 166.29<x<166.98 and shoulder
            if cut:
                foot=shoulder[2]
                talus=max(.38,min(.71,shoulder[0]-167.08))
                t=clamp((x-166.285)/talus)
                worn=sin(y*3.83+x*.8)*.097+cos(y*7.06)*.108+.063*sin(61*x+y*1.7)
                drop=ease(t+.25*t*(1-t)+worn*sin(pi*t))
                z=mix(W+4,foot+.011+.073*abs(cos(y*7.96)),drop)
            c=mul(soil_colour(k,x,y,z),r.uniform(.79,1.18) if k in ("A","I") else r.uniform(.93,1.07))
            if cut:
                h=z-W
                layers=.49+.21*sin(h*11.39+.66*cos(y*1.37))+.24*cos(h*5.87+.31*y)
                streak=clamp(.53+.22*sin(y*7.61+2*h)+.29*cos(y*2.22+h))
                band=tint((.067,.039,.024),(.227,.139,.094),layers)
                c=tint(c,mul(band,.51+.89*streak),.33+.67*sin(pi*t))
            u=(x-xs[0])/(xs[-1]-xs[0])
            row.append((g.pt((x,y,z),c),u))
        if prev:
            stitch(g,prev,row)
        if mainland:
            # Duplicate the top edge of the buried skirt. Sharing normals
            # with a vertical face would print a dark seam into the surface.
            upper=g.pt(g.v[row[0][0]],SILT)
            lower=g.pt((a,y,W-2.69),SILT)
            if prev:g.f.append((bottom,top,upper,lower))
            top,bottom=upper,lower
        prev=row
    g.emit('West_bank' if mainland else 'Island_'+k)

def support(k,x,y):
    # Query the actually tessellated slope rather than approximate it where the
    # foreshore steepens. These trees are discarded before leaving build().
    p=GROUND[k.upper()].ray_cast((x,y,W+6),(0,0,-1),12)[0]
    if p is not None:return p.z
    return bank_z(x,y) if k=='A' else island_z(k.upper(),x,y)


def towpath_section(y):
    """Local cut and fill around the walking route. Keep the surveyed spine,
    soften abrupt slopes along it and bench the tread 2 m wide with a small
    fall toward the water. The walls and palm roots have separate seats."""
    if not -336.5<y<-307.:return
    cx,stretch=track(y)
    centre=bank_z(cx,y)
    a=sum(bank_z(track(y+off)[0],y+off) for off in (-1.35,-.7,.7,1.35))*.25
    blend=ease(min(y+336.5,-307-y)*.4)
    return (cx,stretch,mix(centre,a,.61),blend)

def bench(section,x,y,z):
    if not section:return z
    cx,stretch,h,k=section
    d=(x-cx)/stretch
    if abs(d)>1.56 or bank_x(y)-x<.48:return z
    grade=h-.044*d+.015*cos(x*2.5+y*4.6)-.034*exp(-((d-.93)/.16)**2)
    return mix(z,grade,ease((1.55-abs(d))/.65)*k)

def footprint_sections(k,y):
    """Foundation width includes the plan rotation, a metre of masonry
    shoulder and a small tolerance for the triangulation at the corners.
    Sample both edges of every pad to keep the surveyed walls level."""
    for a,b,w,d,h,deg in B.HOUSES.get(k,()):
        if abs(y-b)>7.52:continue
        ca,sa=abs(cos(radians(deg))),abs(sin(radians(deg)))
        half=.5*(d*ca+w*sa)
        if abs(y-b)>half+1.39:continue
        wide=.5*(w*ca+d*sa)+1.23
        yield a-wide,a+wide,B.land_z(a,b)
    if k=='B':
        a,b,z=B.MINARET
        if abs(y-b)<5.2:yield a-4.81,a+4.81,z


# Flooded holdings, bars and distant banks
# -------------------------------------------------------------------------

# Cut fields on the inundation. Width and depth in the survey describe the
# broad outline. The .8 w x .8 d platform is exactly level, including all palms.
TILTH=((.069,.103,.029),(.161,.148,.044),(.067,.135,.033),(.114,.15,.042),
       (.113,.071,.039),(.074,.103,.033),(.157,.169,.056),(.168,.121,.059))

def coordinates(row):
    x,y,z,w,d,a=row
    s,c=sin(radians(a)),cos(radians(a))
    def pos(u,v,h):
        return x+u*c-v*s,y+v*c+u*s,h
    return pos

def holdings(g,r,pos,w,d,z,c,near):
    # Local rotation follows the cut levee. Vary the crop from wet stubble to
    # young green winter beds. The intervening strip is a damp footpath.
    n=r.randint(2,4) if near else 1
    m=r.randint(2,5) if near else r.randint(1,3)
    def divisions(l,n):
        a=[-.4*l]
        for j in range(1,n):
            t=.8*l/n*(j+r.uniform(-.27,.27))-.4*l
            a.extend((t-r.uniform(.37,.77),t+r.uniform(.41,.81)))
        return a+[.4*l]
    us=divisions(w,n)
    vs=divisions(d,m)
    for u,(a,b) in enumerate(zip(us,us[1:])):
        for v,(p,q) in enumerate(zip(vs,vs[1:])):
            if u%2 or v%2:color=tint(SILT,DUST,r.random()*.25)
            else:color=tint(c,r.choice(TILTH),r.uniform(.2,.88))
            g.f.append(tuple(g.pt(pos(x,y,z),mul(color,r.uniform(.72,1.22)))
                      for x,y in ((a,p),(b,p),(b,q),(a,q))))

def flood_plots(shoots):
    g=Patch()
    for i,row in enumerate(B.FLOOD_PLOTS):
        x,y,z,w,d,a=row
        pos=coordinates(row)
        r=Random(SEED_FAR+593*i)
        close=hypot(x-220,y+295)<1230
        near=hypot(x-220,y+295)<1720
        color=r.choice(TILTH)
        holdings(g,r,pos,w,d,z,color,near)
        # The ebb has opened a string of little coves into the former
        # rectilinear field edge, sometimes drowning an entire corner.
        corners=((-w,-d),(w,-d),(w,d),(-w,d))
        ring=[[],[],[],[]]
        c0=r.randrange(4)
        for side,(p,q) in enumerate(zip(corners,corners[1:]+corners[:1])):
            size=w if side in (0,2) else d
            count=max(5,min(20,int(size/(9 if close else 16 if near else 29))))
            th=radians(a)+side*pi/2
            mixed=r.uniform(.018,.097)
            for j in range(count):
                t=j/count
                u=.4*mix(p[0],q[0],t)
                v=.4*mix(p[1],q[1],t)
                b=r.uniform(.022,.13)
                l=r.uniform(.022,.095)
                backwater=ease((.31-abs(t-.5))/.26)*r.random()**1.7
                if i<N_WASH and ((side==c0 and t<.24) or ((side+1)%4==c0 and t>.78)):
                    backwater=1.
                exposed=1.+b+mixed
                toe=exposed+l
                z1=mix(z,W-.42,clamp(r.uniform(.05,.83)+backwater))
                z2=W-r.uniform(.072,.44)
                verts=((1,z,color),(exposed,z1,tint(color,SILT,r.uniform(.18,.74))),
                       (toe,min(z1-.035,z2),SILT),(toe+.083,W-2.63,SILT))
                for curve,(radius,h,shade) in zip(ring,verts):
                    curve.append(g.pt(pos(u*radius,v*radius,h),mul(shade,r.uniform(.62,1.19))))
                if z1>W and r.random()<(.79 if close else .44):
                    n=r.randrange(2,6)
                    for _ in range(n):
                        # The dark band sits IN the ledge rather than hovering
                        # above the ragged slopes beyond the planted core.
                        t0=clamp(t+r.uniform(-.096,.096))
                        inset=r.uniform(.918,.995)
                        U=.4*mix(p[0],q[0],t0)*inset
                        V=.4*mix(p[1],q[1],t0)*inset
                        shoots.plant(r,'Swale',pos(U,V,z-.23),r.uniform(.36,1.07),
                                     r.uniform(.47,1.34),.027,angle=r.gauss(th,.19))
        for j in range(3):g.strip(ring[j+1],ring[j],True)
        if close:
            # Sheltered rows inside the cultivated heart, not on every plot.
            for _ in range(r.randint(0,5)):
                u=r.uniform(-.34,.34)*w
                v0=r.uniform(-.3,.25)*d
                for j in range(r.randint(3,10)):
                    v=v0+j*r.uniform(2.5,4.8)
                    if v<.385*d:
                        shoots.plant(r,'Swale',pos(u+r.uniform(-1,1),v,z-.21),r.uniform(.41,.74),
                                     r.uniform(.31,.73),.017,radians(a+90))
    g.emit('Alluvial_plots','far',False)

def silt_bars(shoots):
    g=Patch()
    for i,row in enumerate(B.SILT_BARS):
        r=Random(SEED_FAR+1993+i*1333)
        ebb=Random(SEED_FAR+137*i)
        x,y,z,w,d,a=row
        pos=coordinates(row)
        close=hypot(x-218,y+300)<1590
        count=35 if close else 11
        drift=r.uniform(-.138,.138)
        style=r.choice(TILTH)
        prev=None
        skin=[]
        thick=.35
        grad=r.uniform(-.55,.55)
        for j in range(count+1):
            t=j/count
            k=t*2-1
            # Narrow nose, eroded flank, widening into a trailing hook.
            v=d*k*.496
            u=w*(drift*(k*k-.41)+.052*sin(t*7.1+2*i)+.04*sin(12.7*t+i))
            thick=mix(thick,r.uniform(.12,.52),.63)
            ry=max(.026,min(.445,thick*(.014+1-k*k)**(.35+.13*grad)*(1+k*grad)))
            top=mix(W-.32,z+min(.08,r.uniform(-.21,.17)),ease((1-abs(k))*4.6))
            A=w*ry*r.uniform(.49,1.075)
            D=w*ry*r.uniform(.48,1.11)
            # Low water has left pale exposed silt at the battered ends.
            # On the shoulder, a broken line of stranded seed coats runs
            # along the old waterline and fades toward the mud.
            dry=ease((abs(k)-.26)/.53)
            straw=clamp(.34+.39*sin(t*18.71+i)+.37*cos(i-t*37.2))
            fringe=tint(style,(.318,.252,.133),.38*straw+.48*dry)
            margin=tint(SILT,(.294,.176,.081),.52*dry)
            seq=((-A-3,W-2.63,SILT),(-A,W-r.uniform(.01,.31),margin),
                 (-r.uniform(.29,.88)*A,mix(W,top,r.uniform(.41,1.12)),tint(fringe,margin,r.random()*.34)),
                 (0,top,tint(style,fringe,.5)),(.69*D,mix(W,top,r.uniform(.32,1.1)),tint(fringe,SILT,r.uniform(.1,.46))),
                 (D,W-r.uniform(.025,.42),margin),(D+3,W-2.63,SILT))
            band=[g.pt(pos(u+offset,v,h),mul(c,r.uniform(.72,1.28))) for offset,h,c in seq]
            # Keep all heights, exposed edges and planting. Far downriver
            # only, join faces below the water on the burial skirts.
            if prev:g.strip(prev if close else prev[1:-1],band if close else band[1:-1])
            if not close:
                skin.append(band)
                if j and (j%5==0 or j==count):
                    for col in (0,5):
                        strip=[b[col] for b in reversed(skin)]+[b[col+1] for b in skin]
                        g.f.append(tuple(strip))
                    skin=[band]
            prev=band
            if close and top>W+.11:
                # Thin islandward ranks of individual reed blades, among
                # the large matted swales. Leave the washed ends bare.
                for offset,level,_ in seq[2:5:2]:
                    if ebb.random()<.31+.27*dry:continue
                    size=ebb.uniform(.54,.97)
                    shoots.plant(ebb,'Verge',pos(u+offset,v,level-.158),size,
                                 size*(.91-.52*dry-.29*straw),.035,ebb.gauss(radians(a+90),.34))
            if top>W+.065 and r.random()<(.88 if close else .55):
                many=r.randint(2,7) if close else r.randint(1,3)
                for _ in range(many):
                    jitter=r.uniform(-.48*A,.61*D)
                    c=mix(top,W,.87*abs(jitter)/(A if jitter<0 else D))-.28
                    shoots.plant(r,'Swale',pos(u+jitter,v+r.uniform(-2.3,2.3),c),
                                 r.uniform(.56,1.27),r.uniform(.61,1.63)*(1.-.37*dry-.19*straw)*
                                 (.38+(.78+.26*sin(t*17+i))*ease(min(t,1-t)*3.7)),
                                 .032,r.gauss(radians(a+90),.54))
    g.emit('Silt_bars','far',False)

# Narrow secondary deposits in the south channel. A double arc of reed and
# mud marks former edges of each shoal. At flood stage most of the spine
# is submerged. Preserve the wide water lanes between the two main braids.
# (x, y, length, bend at middle, drift end-to-end, full width, height, cover)
OUTWASH=(
    (159,-853,111,-7,18,13,.19,.54), (182,-803,73,7,12,7,.09,.23),
    (186,-933,168,21,4,14,.23,.21), (226,-994,91,4,-13,5,.146,.15),
    (207,-1274,238,-22,-21,15,.16,.52), (263,-1444,123,16,-18,19,.27,.75),
    (364,-826,147,-17,29,22,.18,.32), (332,-831,73,-11,28,9,.128,.23),
    (391,-924,249,14,12,22,.24,.69), (433,-934,212,12,-24,8,.093,.21),
    (421,-1123,163,-26,23,9,.14,.25), (297,-1238,213,17,-38,22,.17,.63),
    (366,-1314,92,14,31,14,.156,.23), (327,-1481,243,-14,8,18,.22,.66),
    (451,-946,157,-17,16,13,.183,.58), (461,-1060,83,6,-11,5,.12,.32),
    (566,-886,182,15,17,21,.204,.44), (580,-748,83,8,-12,7,.151,.27))

def sand_threads(shoots):
    g=Patch()
    def spill(seed,route,length,width,level,cover):
        r=Random(SEED_FAR+6941+seed)
        n=round(max(14,length/5.4))
        prev=None
        holes=[(r.uniform(.15,.84),r.uniform(.047,.17)) for _ in range(r.randint(1,3))]
        phase=r.uniform(-pi,pi)
        for j in range(n+1):
            t=j/n
            x,y=route(t)
            x0,y0=route(t-.023)
            x1,y1=route(t+.023)
            a=atan2(y1-y0,x1-x0)
            u,v=sin(a),-cos(a)
            m=ease(min(t,1-t)*6.1)
            erode=max(ease((1-abs(t-h)/k)) for h,k in holes)
            size=.67+.29*sin(t*10+phase)+r.uniform(-.18,.26)
            root=width*size*(.91-.63*t)*(.18+.82*sqrt(m))
            h=level*(.91+.34*cos(t*13+phase)+r.uniform(-.44,.59))
            h=h*m-.35*(1-m)-.19*erode
            x+=u*r.uniform(-.103,.104)*width
            y+=v*r.uniform(-.103,.104)*width
            # Very little slope at the waterline. The two steeper sides
            # beyond that break die below the actual channel bed.
            shade=tint((.254,.182,.093),(.099,.098,.047),cover*size)
            q=r.uniform(.59,1.43)
            seq=((-1.22,-2.67,SILT),(-.78,min(-.081,h-.08),SILT),
                 (0,h,shade),(q,min(-.064,h-.09),SILT),(q+.41,-2.65,SILT))
            band=[g.pt((x+u*d*root,y+v*d*root,W+z),mul(c,r.uniform(.78,1.12))) for d,z,c in seq]
            if prev:g.strip(prev,band)
            prev=band
            growth=cover*(.83+.52*cos(20*t+.13*x))
            if h<.076 or growth<r.uniform(.23,.83):continue
            for k in range(r.randint(1,4)):
                shift=r.uniform(-.4,.4)*root
                pos=(x+shift*u+r.gauss(0,.43),y+shift*v+r.gauss(0,.43),W+h-.27)
                # Empty rooted tufts out front, deeper clustered swales behind.
                empty=r.random()<.29
                shoots.plant(r,'Verge' if empty else 'Swale',pos,r.uniform(.42,.94),
                             r.uniform(.24,.68)*(.41+growth),.039,angle=r.gauss(a,.29))
    for i,(x,y,length,bend,drift,width,h,cover) in enumerate(OUTWASH):
        def route(t):
            return (x+drift*(t-.5)+4*bend*t*(1-t),y+length*(t-.5))
        spill(i,route,length,width,h,cover)
    # Lower lips along the desert side. Preserve the surveyed edge, running
    # the back of each deposit beneath it before it parts as a small channel.
    for i,(cy,l,w,d) in enumerate(((-587,70,9.,4.),(-665,83,11.,7.5),(-759,139,16.,13.),
                                 (-848,115,14.,19.),(-992,198,14.,12.),(-1184,128,18.,25.))):
        def route(t):
            y=cy+l*(t-.5)
            return bank_x(y)-3+d*sin(pi*t)+t*w*.45,y
        spill(i+28,route,l,w,.19,.42+.13*(i%3))
    # A few partly submerged levees curl back around the eastern field
    # corners. Their lower ends are washed away by the return flow.
    for index in (4,20,31,44,48,55,56,64,81,93,94):
        row=B.FLOOD_PLOTS[index]
        pos=coordinates(row)
        w,d=row[3:5]
        def route(t):
            return pos(-w*(.41+.155*sin(pi*t)),d*(.78*t-.52),0.)[:2]
        spill(index+50,route,d*.77,w*.115,.176,.54)
    g.emit('Ebb_threads','far')


def drowned_fields(shoots):
    flood_plots(shoots)
    silt_bars(shoots)
    sand_threads(shoots)

def west_reaches(shoots):
    """Wind-streaked southern arm behind the lanner profile. No trees here."""
    r=Random(SEED_FAR+379)
    for _ in range(418):
        cy=r.triangular(-4610,-466,-575)
        length=r.uniform(12,73)
        inland=r.choice((r.uniform(.07,.32),r.uniform(.42,.91)))
        for j in range(r.randint(4,14)):
            y=cy+r.uniform(-.53,.53)*length
            x=mix(bank_x(y),B.seam_x(y),max(.044,min(.89,r.gauss(inland,.09))))
            z=support('A',x,y)
            a=atan2(2.,bank_x(y+1)-bank_x(y-1))
            xy=min((bank_x(y)-B.seam_x(y))/15,r.uniform(.54,1.36))
            if x<B.seam_x(y)+2.1 or z<W+.31:continue
            shoots.plant(r,'Verge' if y>-710 else 'Swale',(x,y,z-.27),xy,r.uniform(.54,1.3),.021,a+r.uniform(-.28,.28))
    for cy,span in ((-510,51),(-599,74),(-673,47),(-745,78)):
        for _ in range(420):
            x,y,z=edge('A',r.uniform(cy-span/2,cy+span/2),r.uniform(-.13,7.5))
            if x<B.seam_x(y)+1.75:continue
            strength=clamp(.49+.31*sin(y*.29)+.23*sin(x*.46))
            shoots.plant(r,'Scrub',(x,y,z-.096),r.uniform(.47,1.4),
                         .35+r.uniform(.42,1.4)*strength,.059)


def arid_edge(shoots):
    """Very low thorn, desiccated weeds and loose calcareous lumps on the
    windward margin of the cultivation. Keep the village yards entirely open."""
    r=Random(SEED_FAR+963)
    for j in range(287):
        y0=r.triangular(-482,-223,-307)
        s=r.uniform(.63,3.17)
        incursion=3.5+2.2*cos(y0*.27)+1.11*sin(.67*y0)
        x0=r.uniform(.95,8.89)+incursion
        kind=r.choice(('Stubble','Turf','Straw','Shale','Shale','Flake','Scrub','Shrub'))
        if incursion>5 and r.random()<.44:kind='Shale'
        if x0<3 and kind=='Shrub':kind='Turf'
        for i in range(r.randint(4,20)):
            y=y0+r.gauss(0,s)
            a=B.seam_x(y)
            x=a+x0+r.gauss(0,.21*s+.69)
            if (x<a+1.35 or x>bank_x(y)-2.4 or path_margin(x,y)<1.5 or
                not yard_clear(x,y,2.37)):continue
            if a>143 and x0>5.1 and kind=='Shrub':continue
            size=r.uniform(.47,1.42)
            if kind=='Scrub':size*=.64
            t=r.uniform(.32,1.05) if kind=='Shrub' else r.uniform(.58,1.39)
            wind=.047 if kind in ('Scrub','Shrub','Turf') else 0.
            shoots.plant(r,kind,(x,y,support('A',x,y)-.038),size*1.07,size*t,wind)

def north_reaches(shoots):
    """The narrow sliver of green visible during the dive. Leave interruptions
    in the dark waterline along livestock routes and sandy shallows."""
    r=Random(SEED_FAR+977)
    for i in range(263):
        cy=r.triangular(-235,414,-124)
        size=r.uniform(.43,1.34)
        humid=r.uniform(.04,.64)
        for j in range(r.randint(3,13)):
            y=cy+r.gauss(0,4.)
            w=bank_x(y)-B.seam_x(y)
            x=bank_x(y)-max(.6,w*r.gauss(humid,.097))
            if x<B.seam_x(y)+1.9 or path_margin(x,y)<1.61:continue
            z=support('A',x,y)
            if z<W+.12:continue
            name='Verge' if w>14 and y>-65 and x>B.seam_x(y)+6 else 'Scrub'
            side=size*(.84+.31*cos(y*.51))
            q=.57+.24*cos(y*.24)+.41*sin(x*.38-y*.27)
            if q<.17:continue
            shoots.plant(r,name,(x,y,z-.14),side,clamp(q)*size,.043,r.gauss(1.57,.23))


# Geometry Nodes placement and anchored leaf animation
# -------------------------------------------------------------------------

# Soft tissue motion in plant space. The stems and wooden perches are held
# steady. Two modes flex the blades and gently cup their ends. Each variety
# has a different response to the breeze passing through the GN point field.
TIP_FLEX={'Switch':.107,'Lodged':.086,'Seedbed':.125,'Offset':.123,'Plume':.093,'Osier':.096,'Sedge':.084,'Reed':.102,'Rush':.047,'Broken':.062,'Shrub':.062,
          'Salix':.161,'Fodder':.176,'Clover':.128,'Turf':.085}

def nod_leaves(o,g,species,seed):
    if species not in TIP_FLEX or not g.blades:return
    r=Random(seed)
    v=np.asarray(g.v,'f')
    o.shape_key_add(name=PFX+'Rest',from_mix=False)
    key=o.data.shape_keys
    key.name=o.name+'_Flex'
    origins=v.copy()
    axes=np.zeros_like(v)
    tilt=np.zeros((len(v),2),'f')
    for i,j,a in g.blades:
        origins[i:j]=(v[i]+v[i+1])*.5
        axes[i:j]=(sin(a),-cos(a),0)
        q=r.random()*tau
        # Cupping is strongest in the last third of the lamina.
        weight=TIP_FLEX[species]*r.uniform(.76,1.26)
        tilt[i:j]=np.array([cos(q)*weight,sin(q)*weight])*np.linspace(0,1,j-i)[:,None]
    arm=v-origins
    flex=np.cross(axes,arm)
    for k in range(2):
        leaf=o.shape_key_add(name=PFX+'Flutter_%d'%k,from_mix=False)
        leaf.slider_min=-1.
        disp=flex*tilt[:,k,None]
        leaf.data.foreach_set('co',(v+disp).ravel())
        # Slightly underdamped response to turbulent changes in pressure.
        value=rate=0.
        drag=r.uniform(.63,.8)
        spring=r.uniform(.37,.72)
        for f in range(402,705,2):
            rate=drag*rate-spring*value+r.gauss(0,.25)
            value+=rate
            envelope=ease((f-WIND_START)/32)*(.69+.31*ease((f-466)/26)*ease((589-f)/29))
            leaf.value=math.tanh(value)*envelope
            leaf.keyframe_insert('value',frame=f)
    key.animation_data.action.name=o.name+'_Rippling'

def plant_nodes():
    """One GN network, one plant per original. Root pivots stay at survey points.
    Two moving bands of turbulence travel down the river. The slower one leans
    whole stands together, the other catches just the soft outer shoots.
    """
    t=bpy.data.node_groups.new(PFX+'North_wind','GeometryNodeTree')
    for name,kind,io in [('Geometry','Geometry','INPUT'),('Shoot','Object','INPUT'),('Geometry','Geometry','OUTPUT')]:
        t.interface.new_socket(name=name,in_out=io,socket_type='NodeSocket'+kind)
    gi=node(t,'NodeGroupInput',-850,690)
    go=node(t,'NodeGroupOutput',1400,450)
    info=node(t,'GeometryNodeObjectInfo',490,810)
    put(t,info.inputs['Object'],gi.outputs['Shoot'])
    info.inputs['As Instance'].default_value=True
    def a(name,top):
        nd=node(t,'GeometryNodeInputNamedAttribute',60,top,data_type='FLOAT_VECTOR')
        nd.inputs['Name'].default_value=PFX+name
        return nd.outputs['Attribute']
    pos=node(t,'GeometryNodeInputPosition',-1460,-190)
    time=node(t,'GeometryNodeInputSceneTime',-1460,250)
    drift=node(t,'ShaderNodeCombineXYZ',-1060,-20)
    put(t,drift.inputs[1],calc(t,'MULTIPLY',time.outputs['Seconds'],-B.WIND[1],-1280,0))
    air=node(t,'ShaderNodeVectorMath',-860,-60,operation='ADD')
    put(t,air.inputs[0],pos.outputs[0])
    put(t,air.inputs[1],drift.outputs[0])
    wind=noise(t,air.outputs[0],.145,2.35,-650,-40)
    rustle=noise(t,air.outputs[0],.538,1.55,-650,-400)
    # Head and tail of the strongest patch straddle the first launch.
    env=node(t,'ShaderNodeMapRange',-1180,440,interpolation_type='SMOOTHSTEP')
    put(t,env.inputs[0],time.outputs['Frame'])
    env.inputs[1].default_value=WIND_START
    env.inputs[2].default_value=WIND_FULL
    attack=remap(t,time.outputs['Frame'],GUST_RISE,GUST_PEAK,0,1,-890,-610)
    release=remap(t,time.outputs['Frame'],GUST_FALL,GUST_END,1,0,-890,-940)
    attack.node.interpolation_type=release.node.interpolation_type='SMOOTHSTEP'
    peak=calc(t,'MULTIPLY',attack,release,-665,-870)
    amount=calc(t,'ADD',.86,calc(t,'MULTIPLY',peak,.38,-440,-850),-235,-800)
    wind_speed=calc(t,'MULTIPLY',env.outputs[0],amount,0,-665)
    x=calc(t,'MULTIPLY',calc(t,'SUBTRACT',wind,.257,-370,-60),2.49,-170,-60)
    y=calc(t,'SUBTRACT',rustle,.5,-370,-380)
    x=calc(t,'ADD',x,calc(t,'MULTIPLY',y,.58,-170,-330),10,-100)
    x=calc(t,'MULTIPLY',x,wind_speed,210,-140)
    y=calc(t,'MULTIPLY',calc(t,'MULTIPLY',y,1.32,5,-375),wind_speed,210,-350)
    lean=node(t,'ShaderNodeCombineXYZ',410,-80)
    put(t,lean.inputs[0],x)
    put(t,lean.inputs[1],y)
    flex=node(t,'ShaderNodeVectorMath',600,110,operation='MULTIPLY')
    put(t,flex.inputs[0],lean.outputs[0])
    put(t,flex.inputs[1],a('compliance',145))
    # Release of a willow spray after a bird lifts. Departure, strength
    # and direction belong to its nearest perch. The static timber does
    # not participate. A short deflection and a much smaller recoil damp
    # away in half a second. No response in the open river or the crops.
    timing=node(t,'ShaderNodeSeparateXYZ',360,-1040)
    put(t,timing.inputs[0],a('launch',-1050))
    since=calc(t,'SUBTRACT',time.outputs['Frame'],timing.outputs[0],557,-1040)
    def movement(lo,hi,x,y):
        v=remap(t,since,lo,hi,0,1,x,y)
        v.node.interpolation_type='SMOOTHSTEP'
        return v
    push=movement(.4,2.7,761,-831)
    rebound=movement(2.7,6.5,761,-1131)
    rest=movement(6.5,12.,761,-1426)
    first=calc(t,'SUBTRACT',push,rebound,970,-820)
    second=calc(t,'SUBTRACT',rebound,rest,970,-1083)
    kick=calc(t,'SUBTRACT',first,calc(t,'MULTIPLY',second,.32,1152,-1057),1341,-834)
    vector=node(t,'ShaderNodeCombineXYZ',730,-541)
    put(t,vector.inputs[0],timing.outputs[1])
    put(t,vector.inputs[1],timing.outputs[2])
    release=vec(t,'SCALE',vector.outputs[0],kick,1550,-501)
    offset=vec(t,'ADD',flex.outputs[0],release,1740,100)
    inst_pos=2130
    rot=node(t,'FunctionNodeRotateRotation',1920,300,rotation_space='GLOBAL')
    put(t,rot.inputs[0],a('posture',510))
    put(t,rot.inputs[1],offset)
    inst=node(t,'GeometryNodeInstanceOnPoints',inst_pos,420)
    go.location=(2400,480)
    put(t,inst.inputs['Points'],gi.outputs[0])
    put(t,inst.inputs['Instance'],info.outputs['Geometry'])
    put(t,inst.inputs['Rotation'],rot.outputs[0])
    put(t,inst.inputs['Scale'],a('size',333))
    put(t,go.inputs[0],inst.outputs[0])
    return t

def departure_response(pts,species):
    signals=np.zeros((len(pts),3),'f')
    amp={'Osier':.197,'Salix':.164,'Shrub':.068,'Rush':.083,'Reed':.095,'Sedge':.131}.get(species,0)
    if not amp:return signals
    feet=np.asarray(B.ROOST_FEET)
    for i,(p,_,_,_) in enumerate(pts):
        x,y,z=p
        if not (266<x<292 and -395<y<-343):continue
        distance=feet-(x,y,z)
        # Falloff about the horizontal position of the perch, not along the
        # line of sight. The woody fork itself is a different static mesh.
        d2=distance[:,0]**2+distance[:,1]**2
        closest=d2.argmin()
        r2=float(d2[closest])
        if r2>1.38:continue
        frame,_,v,*_=B.ROOST[closest]
        size=amp*ease(1-r2/1.38)
        if species=='Shrub':size*=.74
        direction=atan2(v[1],v[0])+.36*sin(42.32*x+31.2*y)
        signals[i]=(frame+.57*sqrt(r2),size*sin(direction),-size*cos(direction))
    return signals


class Shoots:
    """A variant bank. Invisible originals remain in BANKS for polygon counts."""
    def __init__(self):
        self.src={}
        self.points={}
    def add(self,name,variants,mat='leaf',smooth=False):
        self.src[name]=[]
        for i,g in enumerate(variants):
            o=g.emit('Source_'+name+'_%02d'%i,mat,smooth)
            nod_leaves(o,g,name,SEED_REED+789*len(self.points))
            o.hide_render=True
            o.hide_set(True)
            self.src[name].append(o)
            self.points[o]=[]
    def plant(self,r,name,p,xy=1,h=1,wind=.12,angle=None,variant=None,lean=0):
        o=self.src[name][variant] if variant is not None else r.choice(self.src[name])
        rot=(lean,0,r.uniform(-pi,pi) if angle is None else angle)
        self.points[o].append((tuple(p),rot,(xy,xy*r.uniform(.88,1.1),h),(wind,wind,0)))
    def finish(self):
        t=plant_nodes()
        total=0
        for o,pts in self.points.items():
            if not pts:continue
            total+=len(pts)
            name=o.name.replace(PFX+'Source_','')
            me=bpy.data.meshes.new(PFX+name)
            me.from_pydata([v[0] for v in pts],[],[])
            for j,tag in enumerate(['posture','size','compliance'],1):
                attr=me.attributes.new(PFX+tag,'FLOAT_VECTOR','POINT')
                attr.data.foreach_set('vector',np.asarray([v[j] for v in pts],'f').ravel())
            attr=me.attributes.new(PFX+'launch','FLOAT_VECTOR','POINT')
            signal=departure_response(pts,name.split('_')[0])
            attr.data.foreach_set('vector',signal.ravel())
            point=obj(name,me)
            md=point.modifiers.new(PFX+'Moving_canopy','NODES')
            md.node_group=t
            md[t.interface.items_tree['Shoot'].identifier]=o
        print('BANKS shoots',total)


# Plant geometry in local metres
# -------------------------------------------------------------------------

def blade(g,p,a,length,width,height,drop,c,steps=3,twist=0):
    """A tapered blade on a parabolic stem, folded towards its tip."""
    x,y,z=p
    start=len(g.v)
    ca,sa=cos(a),sin(a)
    last=None
    for i in range(steps+1):
        t=i/steps
        b=.5*width*(.48+.73*sin(t*pi))*(1-t**4)
        u=x+ca*t*length
        v=y+sa*t*length
        h=z+height*t-drop*t*t
        color=mul(c,.58+.53*t)
        if i<steps:
            rot=.3+t*twist
            q=cos(rot)*b
            w=sin(rot)*b
            row=[g.pt((u+sa*q,v-ca*q,h+w),color),g.pt((u-sa*q,v+ca*q,h-w),color)]
            if last:g.strip(last,row)
            last=row
        else:g.f.append((*last,g.pt((u,v,h),color)))
    g.blades.append((start,len(g.v),a))

def sedge(r):
    g=Patch()
    a0=r.random()*tau
    base=tint((.062,.127,.038),CANES,r.random())
    for _ in range(55):
        a=a0+r.gauss(.2,1.43)
        c=tint(base,STRAW,r.random()**3)
        h=r.uniform(.45,1.19)
        blade(g,(r.uniform(-.17,.17),r.uniform(-.17,.17),-.112),a,r.uniform(.18,.57),r.uniform(.017,.042),
              h,h*r.uniform(.012,.56),mul(c,r.uniform(.65,1.37)),4,r.uniform(-1.31,1.42))
    return g

def panicle(r,g,root,h,dirx):
    # October inflorescences are open sprays, with spaces between the glumes.
    x,y,z=root
    c=tint((.381,.244,.126),(.651,.556,.377),r.random())
    for i in range(16):
        a=i*2.4
        t=.73*i/16
        start=(x+dirx*t*h,y-h*.44*t*t,z+t*h*.82)
        end=(x+h*(dirx*(t+.31)+.166*cos(a)*(1.18-t)),
             y+h*(.116*sin(a)-.47*(t+.28)**2),
             z+h*(.79*t+r.uniform(.25,.48)))
        # Two little triangular scales, sharing a rachis.
        width=r.uniform(.009,.021)
        d=mul(c,r.uniform(.63,1.11))
        q=Vector(start).lerp(Vector(end),.44)
        side=Vector((width*cos(a),width*sin(a),-.002))
        u=g.pt(start,mul(d,.69))
        v=g.pt(q+side,d)
        w=g.pt(end,mul(d,1.22))
        m=g.pt(q-side,d)
        g.f.append((u,v,w,m))
    g.tube((root,(x+dirx*.5*h,y-.11*h,z+.41*h),(x+dirx*h,y-.44*h,z+.82*h)),
           (.0065,.005,.002),c,3)

def reed(r,age=0,snap=False):
    g=Patch()
    tall=r.uniform(1.96,2.47)
    # In each rhizome a dark centre, a loose rim of sprawling growth and
    # previous years' brittle, no longer upright stems lodged in the skirt.
    for j in range(13):
        phi=tau*r.random()
        radius=.405*sqrt(r.random())
        x,y=radius*cos(phi),radius*sin(phi)
        h=tall*r.uniform(.67,1.18)*(1-.45*radius)
        dx,dy=x*.67+r.uniform(-.23,.25),y*.42+r.uniform(-.34,.11)
        dead=r.random()<age
        if snap:
            h*=r.uniform(.37,.61)
            dy-=r.uniform(.28,.74)
        c=tint((.071,.146,.039),(.161,.214,.058),r.random())
        if dead:c=tint(STRAW,(.483,.346,.162),r.random())
        stem=tint(c,STRAW,.42 if not dead else .69)
        def p(t):return x+t*t*dx,y+t*t*dy,h*t-.17
        g.tube([p(t) for t in (0,.41,.77,1)],[.014,.012,.008,.005],mul(stem,.93),3)
        a=r.uniform(0,tau)
        count=r.randint(8,12) if not dead else r.randint(4,8)
        for i in range(count):
            a+=r.uniform(2.72,3.59)
            t=.18+.79*(i+r.random()*.54)/count
            up=t*r.uniform(.14,.31)
            old=clamp(.57+.8*age-t+.16*r.random())
            color=mul(tint(c,STRAW,old),r.uniform(.7,1.27)*(.5+.63*t))
            reach=r.uniform(.154,.43)*(1-.35*t)
            rise=up+r.uniform(.046,.34)
            blade(g,p(t),a,reach,r.uniform(.023,.055),rise,
                  rise*.37+old*r.uniform(.15,.52)+r.uniform(-.029,.172),color,4,r.uniform(-1.48,1.14))
        if snap:
            # The fibres on the side away from the break still hold.
            blade(g,p(.986),r.uniform(-2.3,-1.1),r.uniform(.11,.22),.031,.017,.39,mul(STRAW,1.23))
        elif r.random()<.157+.39*age:
            panicle(r,g,p(1.),r.uniform(.212,.394),r.uniform(-.28,.28))
        for _ in range(2 if dead else 1):
            length=r.uniform(.135,.54)
            blade(g,p(r.uniform(.12,.37)),phi+r.uniform(-1.06,1.06),
                  length,r.uniform(.01,.031),r.uniform(.09,.51),r.uniform(.35,.69),
                  mul(STRAW,r.uniform(.48,1.42)),4,r.uniform(-1.44,.66))
    return g

def rush(r):
    """Mature Typha. An occasional dark spike above long ribbon leaves."""
    g=Patch()
    h=r.uniform(1.34,2.03)
    for j in range(39):
        a=r.uniform(0,tau)
        w=sqrt(r.random())
        x,y=cos(a)*w*.21,sin(a)*w*.19
        c=tint((.051,.133,.044),(.184,.236,.072),r.random())
        if j%9==0:c=STRAW
        blade(g,(x,y,-.12),a,r.uniform(.09,.59),r.uniform(.028,.048),
              h*r.uniform(.73,1.24),h*(.086+w**3*.49),mul(c,r.uniform(.61,1.19)),5,r.uniform(-.98,1.1))
    for j in range(r.randint(1,4)):
        x,y=r.uniform(-.26,.26),r.uniform(-.25,.25)
        a,b=x+r.uniform(-.14,.21),y+r.uniform(-.25,.07)
        z=h*r.uniform(.84,1.24)
        g.tube(((x,y,-.16),(a,b,z+.11)),(.013,.007),CANES,4)
        g.tube(((a,b,z-.21),(a,b,z-.18),(a,b,z-.016),(a,b,z)),
               (.012,.028,.027,.013),tint((.064,.021,.006),BARK,r.random()),6)
    return g

def leaf_pair(g,r,p,a,span,c,count=7):
    """A terminal shoot of narrow, silvery willow leaves."""
    x,y,z=p
    tilt=r.uniform(-.21,.83)
    dx,dy=span*cos(a),span*sin(a)
    q=(x+dx,y+dy,z+span*tilt)
    g.tube((p,q),(.0065,.0019),mul(c,.57),3)
    for j in range(count):
        t=(j+.24)/count
        pp=(x+t*dx,y+t*dy,z+t*span*tilt)
        phi=a+(-1)**j*r.uniform(.53,1.38)
        color=mul(c,r.uniform(.71,1.23)*(.81+.22*t))
        length=r.uniform(.079,.168)
        blade(g,pp,phi,length,r.uniform(.027,.051),r.uniform(.053,.17),r.uniform(.055,.19),
              color,3,r.uniform(-1.94,1.29))

def bush(r):
    g=Patch()
    shade=tint((.049,.101,.03),(.129,.183,.063),r.random())
    shine=tint((.089,.167,.061),(.178,.224,.086),r.random())
    h=r.uniform(.63,.86)
    for i in range(10):
        phi=i*2.4+r.random()*.39
        a=.74*sqrt(r.random())
        x,y=a*cos(phi),a*sin(phi)
        z=h*r.uniform(.79,1.13)-.39*a*a
        root=(x*.18,y*.18,-.126)
        mid=(x*.52,y*.52,z*.68)
        crown=(x,y,z)
        g.tube((root,mid,crown),(.036,.019,.008),BARK,4)
        # Dark inner leaves break up the silhouette without a solid core.
        for _ in range(2):
            u=phi+r.uniform(-2,2.2)
            leaf_pair(g,r,mid,u,.24,mul(shade,.68))
        for j in range(5):
            t=phi+tau*j/5
            tip=(x+.173*cos(t),y+.173*sin(t),z+r.uniform(-.18,.21))
            c=tint(shade,shine,r.random()**1.47)
            g.tube((crown,tip),(.013,.008),BARK,3)
            leaf_pair(g,r,tip,t,r.uniform(.127,.257),c,8)
            for _ in range(5):
                blade(g,crown,t+r.uniform(-.97,1.06),r.uniform(.148,.274),
                      r.uniform(.034,.069),r.uniform(.04,.31),.115,mul(shade,r.uniform(.68,1.11)),2,r.uniform(-1.3,1.45))
    # Keep all willow varieties in the same 1 m planting envelope in Z.
    s=1./max(z for x,y,z in g.v)
    g.v=[(x*.83,y*.83,z*s) for x,y,z in g.v]
    return g

def spray(r):
    g=Patch()
    c=tint((.085,.156,.045),(.166,.199,.073),r.random())
    a=r.random()*tau
    for i in range(6):
        q=a+i*2.4
        dx,dy=.13*cos(q),.13*sin(q)
        tip=(dx,dy,r.uniform(.062,.226))
        g.tube(((0,0,0),tip),(.013,.006),BARK,3)
        leaf_pair(g,r,tip,q,.227,c,10)
    return g

# There is a little fodder retained on the high point and low, new green
# clover on the margin of the retreating flood. Plant leaves in distichous pairs.
# Winter flush on the high silt. Young clover and fodder differ in both
# hue and the way the exposed ends of the leaves bleach.
STAGES=((.098,.217,.046),(.069,.164,.039),(.154,.278,.06),(.204,.317,.087))
def flag_leaf(g,r,p,a,length,width,rise,fall,c):
    """Rolled leaf. A crease at the midrib and a turn at the heavy tip."""
    x,y,z=p
    start=len(g.v)
    sweep=r.uniform(-.46,.43)
    bank=r.uniform(-.6,.6)
    spin=r.uniform(-1.18,1.21)
    last=None
    for i in range(6):
        t=i*.2
        f=a+sweep*t
        w=width*.5*(.48+sin(t*pi)*.73)*(1-.58*t**3)
        b=bank+spin*t
        u=x+length*cos(f)*t
        v=y+length*sin(f)*t
        h=z+t*rise-t*t*fall
        if i<5:
            ring=[]
            for j in (-1,0,1):
                q=(u-j*w*sin(f)*cos(b),v+j*w*cos(f)*cos(b),h+j*w*sin(b)+abs(j)*w*(.36-.41*t))
                # A pale rib and a light-struck shoulder on the exposed side.
                edge=(1.29 if not j else 1.09 if j==1 else .89)
                ring.append(g.pt(q,mul(c,(.51+.74*t)*edge)))
            if last:g.strip(last,ring)
            last=ring
        else:
            pt=g.pt((u,v,h),mul(c,1.11))
            g.f.append((last[0],last[1],pt))
            g.f.append((last[1],last[2],pt))
    g.blades.append((start,len(g.v),a))

def fodder(r,c):
    g=Patch()
    for j in range(4):
        x,y=r.uniform(-.14,.14),r.uniform(-.17,.17)
        h=r.uniform(.795,1.18)
        u,v=r.uniform(-.12,.14),r.uniform(-.15,.11)
        a=r.random()*tau
        def stem(t):return x+t*t*u,y+t*t*v,t*h-.092
        g.tube([stem(t) for t in (0,.42,.81,1.01)],(.023,.018,.013,.008),mul(c,.76),4)
        n=r.randint(9,12)
        for k in range(n):
            t=.14+.83*k/n
            a+=r.uniform(2.68,3.58)
            # The turned-over old leaves catch light below the young crown.
            old=1-t
            leaf=tint(c,(.435,.291,.114),clamp(r.random()**1.52*old**2*1.52))
            leaf=mul(leaf,r.uniform(.72,1.21)*(.52+.81*t))
            flag_leaf(g,r,stem(t),a,r.uniform(.193,.475)*(1.24-.42*t),
                      r.uniform(.061,.106),r.uniform(.28,.52),.51*old+r.uniform(.056,.37),leaf)
    return g

def clover(r,c):
    g=Patch()
    for j in range(34):
        a=r.random()*tau
        w=.29*sqrt(r.random())
        x,y=w*cos(a),w*sin(a)
        h=r.uniform(.157,.37)-.42*w*w
        tone=mul(c,r.uniform(.62,1.55))
        g.tube(((x,y,-.06),(x+.036,y,h)),(.009,.005),tone,3)
        for k in range(3):
            a+=2.094
            blade(g,(x+.036,y,h-.006),a,r.uniform(.064,.117),r.uniform(.072,.093),
                  r.uniform(.08,.18),.105,mul(tone,r.uniform(.83,1.13)),2)
    return g

def nursery():
    r=Random(SEED_REED)
    shoots=Shoots()
    shoots.add('Sedge',[sedge(r) for _ in range(7)])
    shoots.add('Reed',[reed(r,age) for age in (.027,.14,.28,.54) for _ in range(3)],smooth=True)
    shoots.add('Rush',[rush(r) for _ in range(6)],smooth=True)
    shoots.add('Broken',[reed(r,.37,True) for _ in range(3)])
    shoots.add('Shrub',[bush(r) for _ in range(8)],smooth=True)
    shoots.add('Salix',[spray(r) for _ in range(6)],smooth=True)
    shoots.add('Fodder',[fodder(r,c) for c in STAGES for i in range(3)],smooth=True)
    shoots.add('Clover',[clover(r,c) for c in STAGES for i in range(2)])
    add_shore_plants(shoots)
    channel_plants(shoots)
    shoots.add('Osier',[osier(r,i) for i in range(9)],smooth=True)
    return shoots


def wrack(r):
    """Stalks caught at a falling water mark, long pale fibres over dark rot."""
    g=Patch()
    for _ in range(45):
        x,y=r.uniform(-.46,.17),r.uniform(-.22,.22)
        z=r.uniform(.005,.19)*max(.23,1-abs(y*3.1))
        a=r.gauss(.03,.47)
        length=r.uniform(.39,.91)
        c=tint(STRAW,DUST,r.random()*.64)
        c=mul(c,(.56+z*3.71)*r.uniform(.57,1.36))
        blade(g,(x,y,z*.41-.015),a,length,r.uniform(.013,.044),r.uniform(.07,.4),r.uniform(.22,.43),c)
        if r.random()<.39:
            g.tube([(x,y,z*.41-.042),(x+.31*length*cos(a),y+.31*length*sin(a),z),
                    (x+length*cos(a),y+length*sin(a),z*.45-.034)],
                   (.011,.009,.006),mul(c,.83),3)
    return g

def turf(r):
    g=Patch()
    mass=tint((.056,.107,.031),(.167,.211,.067),r.random())
    for _ in range(53):
        a=r.random()*tau
        d=.31*sqrt(r.random())
        c=tint(mass,STRAW,r.random()**5)
        u,v=d*cos(a),d*sin(a)
        h=r.uniform(.22,.59)*(.52+.55*(1-d*3))
        blade(g,(u,v,-.063),a+r.gauss(.2,1.4),r.uniform(.044,.23),r.uniform(.014,.054),h,h*r.uniform(.03,.48),c,2)
    return g

def fragments(r):
    g=Patch()
    n=r.randint(4,12)
    for i in range(n):
        size=.17*(i+1)**-.69
        c=tint((.13,.084,.057),DUST,r.random())
        g.blob(r,(r.gauss(0,.17),r.gauss(0,.12),-.04),size,size*r.uniform(.46,1.4),size*.71,c,5)
    return g

def add_shore_plants(s):
    r=Random(SEED_SNAGS)
    s.add('Straw',[wrack(r) for _ in range(6)])
    s.add('Turf',[turf(r) for _ in range(8)])
    s.add('Shale',[fragments(r) for _ in range(5)],'soil',False)


def berm(r,variant):
    """Reed colonies along the back channels. Each stool has a dense
    skirt, scattered tall growing blades and an old rust-brown lining."""
    g=Patch()
    c=[(.076,.119,.036),(.118,.141,.029),(.042,.084,.023),(.193,.162,.055)][variant%4]
    for j in range(9):
        a=r.random()*tau
        d=r.uniform(.11,.99)
        x=d*cos(a)*1.21
        y=d*sin(a)*.68
        h=r.uniform(.46,1.19)*(1-.43*d)
        # Mounded core kept well below the sprawling dry sheath.
        g.blob(r,(x,y,h*.18-.05),r.uniform(.18,.36),r.uniform(.19,.32),h*.42,mul(c,r.uniform(.36,.69)),5)
        for i in range(15):
            phi=i*2.4+a+r.uniform(-.39,.42)
            dry=i%4==0
            dist=r.uniform(.09,.32)
            hue=tint(c,STRAW,r.uniform(.26,.85)) if dry else c
            col=mul(hue,r.uniform(.62,1.41))
            z=(r.uniform(.53,1.35)*h+.18)*(.73 if dry else 1.)
            drop=z*r.uniform(.47,1.17) if dry else z*r.uniform(.07,.52)
            start=(x+dist*cos(phi),y+dist*sin(phi),-.034)
            blade(g,start,phi,r.uniform(.13,.54),r.uniform(.037,.11),z,drop,col,3,r.uniform(-.79,1.24))
    return g

def coarse_reed(r,n):
    """A ribbon of taller wild grasses on the mainland. Linked into runs
    at the cliff and scattered along the wetter gaps north of the spit."""
    g=Patch()
    c=[(.041,.107,.028),(.149,.176,.047),(.074,.12,.026),(.116,.143,.025)][n%4]
    for j in range(9):
        x=r.uniform(-4.96,4.96)
        y=r.uniform(-1.45,1.45)
        w=r.uniform(.58,1.31)
        h=r.uniform(.77,2.17)*(1-.046*abs(x))
        g.blob(r,(x,y,h*.14),w,w*.79,h*.58,mul(c,.71),6)
        for k in range(23):
            phi=tau*r.random()
            d=w*sqrt(r.random())
            x0=x+d*cos(phi)
            y0=y+d*sin(phi)
            tone=tint(c,(.39,.26,.09),r.random()**3)
            tilt=r.uniform(.4,.95)
            z=h*r.uniform(.71,1.39)
            blade(g,(x0,y0,-.072),phi,tilt*z*.76,r.uniform(.091,.141),z+.36,
                  z*tilt*.6,mul(tone,r.uniform(.62,1.46)),3,r.uniform(-1.2,1.09))
    return g

def far_seedlings(r,n):
    # 6–15 metres of rushes crowded into a drowned furrow. Each point is a
    # little group, not a tree-sized reed. Variation in height is in metres.
    g=Patch()
    base=((.112,.128,.047),FERN,(.178,.151,.068),(.121,.159,.067),(.114,.105,.038))[n%5]
    for i in range(9):
        x=r.uniform(-5,5)
        y=r.uniform(-1.41,1.41)
        h=r.uniform(.54,1.93)*(1-.111*abs(x))
        c=mul(base,r.uniform(.61,1.41))
        g.blob(r,(x,y,.18),r.uniform(1.16,2.14),r.uniform(.72,1.74),h+.49,c,4)
    # The submerged fraction of the largest swale stays inside the river bed.
    g.v=[(x,y,z if z>0 else z*.32) for x,y,z in g.v]
    return g

def channel_plants(shoots):
    r=Random(SEED_PLAIN+123)
    shoots.add('Scrub',[berm(r,i) for i in range(8)],smooth=True)
    shoots.add('Verge',[coarse_reed(r,i) for i in range(8)],smooth=True)
    shoots.add('Swale',[far_seedlings(r,i) for i in range(10)],'far',True)


def osier(r,i):
    """Weathered secondary growth on the outer willow stools. Some switches
    snapped by successive landings. Local X points out along the older limb."""
    g=Patch()
    wood=tint((.094,.067,.046),(.29,.217,.14),r.random()**2)
    live=i%3!=0
    for j in range(r.randint(2,5)):
        dense=j<2
        phi=(.84 if dense else 1.38)*r.uniform(-1,1)
        d=r.uniform(.24,.409)
        x,y,z=d*cos(phi),d*sin(phi),r.uniform(-.12,.156)
        knee=(x*.49,y*.44,z*.6+.03)
        tip=(x,y,z)
        g.tube(((0.,0.,0.),knee,tip),(.009,.006,.003),wood,3)
        for m in range(r.randint(2,4)):
            a=phi+(-1)**m*r.uniform(.49,1.39)
            t=r.random()
            bud=tuple(mix(u,v,t) for u,v in zip(knee,tip))
            b=(bud[0]+r.uniform(.048,.15)*cos(a),bud[1]+r.uniform(.048,.15)*sin(a),
               bud[2]+r.uniform(-.067,.084))
            g.tube((bud,b),(.004,.0012),mul(wood,1.11),3)
            if live and r.random()<.64:
                c=tint((.08,.11,.03),(.22,.24,.091),r.random())
                for k in range(r.randint(3,7)):
                    blade(g,b,a+r.gauss(.03,.69),r.uniform(.067,.143),r.uniform(.014,.042),
                          r.uniform(.05,.14),r.uniform(.058,.15),mul(c,r.uniform(.74,1.33)),3)
    return g

def open_plume(r,g,root,phi,span):
    """A ripe panicle breaking into loose tufts. The light outer scales sit
    along a nodding tapered axis, with a darker, spent core near its base."""
    u,v=cos(phi),sin(phi)
    bend=r.uniform(.53,1.48)
    tone=tint((.563,.354,.139),(.787,.647,.426),r.random()**.68)
    def p(t):
        w=span*t
        return (root[0]+u*w*(.57+.32*t),root[1]+v*w*(.57+.32*t),root[2]+w*(.94-.49*bend*t))
    g.tube([p(t) for t in (0,.45,.74,1.)],(.006,.004,.003,.0019),mul(PLUME,.67),3)
    # Fuzzy, heavier towards the base. Several dry split tips project free
    # of the dense part of the plume.
    for j in range(35):
        t=.81*(j+r.random())/35.
        a=2.4*j
        piece=r.uniform(.19,.44)*(1-t*.61)
        q=Vector(p(t+piece))
        radius=span*(1.-t)*r.uniform(.096,.23)
        q+=Vector((-sin(phi)*cos(a),cos(phi)*cos(a),sin(a)))*radius
        mid=Vector(p(t)).lerp(q,.62)
        mid.z+=.009
        d=mul(tone,r.uniform(.64,1.14))
        w=r.uniform(.006,.016)
        width=Vector((v*w,-u*w,.76*w*sin(a+.45)))
        g.f.append((g.pt(p(t),mul(d,.52+.36*t)),g.pt(mid+width,d),
                    g.pt(q,mul(d,1.18)),g.pt(mid-width,d)))

def tassels(r):
    g=Patch()
    scale=r.uniform(1.46,2.04)
    q=r.uniform(-.52,.22)
    for j in range(6):
        a=j*2.4
        x,y=.192*cos(a),.17*sin(a)
        height=scale*r.uniform(.48,1.23)
        reach=r.uniform(.11,.57)
        phi=r.gauss(-pi*.5+q,.53)
        tx=reach*cos(phi)+x*.91
        ty=reach*sin(phi)+y*.91
        c=tint((.153,.195,.069),(.458,.326,.141),r.uniform(.12,.91))
        def p(t):return (x+t*t*tx,y+t*t*ty,t*height-.152)
        g.tube([p(t) for t in (0,.42,.72,.89,1.)],(.013,.011,.009,.006,.005),mul(c,.77),3)
        for k in range(7):
            t=.127+k*.112
            a+=r.uniform(2.71,3.53)
            leaf=mul(tint(STRAW,c,t),r.uniform(.6,1.39))
            blade(g,p(t),a,r.uniform(.17,.43),r.uniform(.024,.058),
                  .34*t+r.uniform(.04,.31),r.uniform(.14,.41)+(.12 if t<.46 else 0.),
                  leaf,4,r.uniform(-1.51,1.41))
        if r.random()<.89:open_plume(r,g,p(1.),phi,r.uniform(.268,.442))
    return g

def reed_skirt(r,idx):
    """Brittle material held in the live stool. A kink above the water,
    then a tangled canopy dragged over by the retreating flood. Half of
    the stems carry only split blades. The rest have shed everything."""
    g=Patch()
    root=tint((.141,.071,.031),(.29,.183,.068),r.random())
    sand=tint((.332,.203,.077),(.659,.486,.275),r.uniform(.06,.94))
    strength=.56+.48*(idx%3)/2.
    for j in range(21):
        x,y=r.uniform(-.23,.12),r.uniform(-.296,.268)
        a=r.gauss(-.09,.53)
        d=r.uniform(.51,1.27)*strength
        knee=r.uniform(.32,.81)
        reach=r.uniform(.08,.47)
        hang=r.uniform(.18,.76)
        c=mul(sand,r.uniform(.49,1.24))
        ca,sa=cos(a),sin(a)
        heel=(x,y,-.155)
        bend=(x+d*.17*ca,y+d*.17*sa,knee)
        tip=(x+d*.68*ca,y+d*.68*sa,knee+reach*.73-.24*hang)
        if j%3==0:
            g.tube((heel,bend,tip),(.014,.011,.007),tint(root,c,.59),3)
        else:
            # Some bare vertical culms reach up beyond the lodged tips.
            blade(g,heel,a,d*.16,r.uniform(.016,.032),knee+.16,.004,root,2)
        blade(g,bend,a,d*.83,r.uniform(.015,.044),reach,hang,c,3,r.uniform(-1.13,1.48))
        if j%2:
            blade(g,bend,a+r.gauss(.1,.76),d*.68,r.uniform(.022,.057),reach*.64,
                  hang*1.46,mul(c,r.uniform(.58,1.17)),3,r.uniform(-1.2,.89))
        if j%3==0:
            blade(g,tip,a+r.uniform(-.56,.57),.34*d,.031,.13,hang*.61,c,3)
    return g


def fall_line(shoots):
    r=Random(SEED_STRAW+738)
    shoots.add('Lodged',[reed_skirt(r,i) for i in range(8)])
    # Four windows on the return, the palm spit and A's shallow reach.
    # These patches grow from the existing stands. Keep the trampled gaps.
    for index in (2,4,5,6,7,8,10,11,13,14,15,16,17,20,21,22,23,24,25,27):
        k,y0,span,w,h=STANDS[index]
        for i in range(4 if k in ('I','i') else 3):
            a=y0+span*r.uniform(-.43,.43)
            dry=r.uniform(.61,1.22)
            golden=r.random()>.26
            spread=r.uniform(.29,1.22)
            n=r.randint(8,22)
            if k=='A':
                outward=-atan2(bank_x(a+.5)-bank_x(a-.5),1)
            else:
                ix=0 if k.isupper() else 1
                dx=island_edges(k.upper(),a+.5)[ix]-island_edges(k.upper(),a-.5)[ix]
                outward=(pi if ix==0 else 0)-atan2(dx,1)
            for j in range(n):
                y=r.gauss(a,spread)
                if any(s==k and abs(q-y)<.81 for s,q in CLEARINGS):continue
                if k=='B' and -399<y<-344:continue
                d=r.gauss(.18,.29)
                if k in ('I','i'):
                    if not -260.5<y<-241.5:continue
                    d=max(d,.68 if k=='I' else .12)
                x,y,z=edge(k,y,d)
                if z<W-.21 or z>W+.61:continue
                if k=='A' and (path_margin(x,y)<1.53 or not yard_clear(x,y,1.1)):continue
                choice=r.uniform(.0,1.)
                name='Lodged'
                if choice<.22:name='Sedge'
                elif choice<.33:name='Plume' if golden and d>.1 else 'Rush'
                elif choice<.43:name='Broken'
                size=r.uniform(.68,1.18)
                tall=clamp(1.16-abs(y-a)*.22)*dry*h
                if name in ('Lodged','Sedge'):tall*=1.26
                # Plumes nod downwind. Dry material tends to hang out over
                # the water along the local normal. Some is buried in silt.
                yaw=r.gauss(outward,.47) if name=='Lodged' else r.gauss(.07,.64)
                flex={'Lodged':.071,'Sedge':.134,'Plume':.211,'Rush':.137,'Broken':.124}[name]
                shoots.plant(r,name,(x,y,z-.022),size,tall*r.uniform(.71,1.19),flex,angle=yaw)
        # A few shoots well ahead of the main clump. Do not extend the
        # little island into the sunward clear water, or grow into the roost.
        if k!='A':continue
        for _ in range(9):
            y=y0+span*r.uniform(-.42,.4)
            if any(s==k and abs(q-y)<.83 for s,q in CLEARINGS):continue
            x,y,z=edge(k,y,-r.uniform(.24,.84))
            if z<W-.38 or path_margin(x,y)<1.55:continue
            shoots.plant(r,r.choice(('Rush','Sedge','Sedge','Broken')),(x,y,z-.013),
                         r.uniform(.24,.56),r.uniform(.48,1.16)*h,.137,r.gauss(0,.33))
    # Fractures at the old level. Cast-off clods sit just above the water
    # and fallen straw hangs in the clefts. Keep all the larger cuts open.
    for cy,width,up,cuts in TOES:
        for _ in range(21):
            q=r.uniform(-.92,.93)
            if min(abs(q-a) for a in cuts)<.17:continue
            y=cy+width*q
            x=bank_x(y)-r.uniform(-.03,.56)
            hit=GROUND['Undercuts'].ray_cast((x,y,W+1),(0,0,-1),1.12)[0]
            if hit is None:continue
            z=hit.z
            if z<W+.18:continue
            name=r.choice(('Lodged','Flake','Turf','Straw','Sedge','Sedge'))
            size=r.uniform(.38,.93)
            angle=-atan2(bank_x(y+.5)-bank_x(y-.5),1)
            shoots.plant(r,name,(x,y,z-.047),size,size*r.uniform(.48,.96),
                         0 if name in ('Flake','Straw') else .066,angle=r.gauss(angle,.37))
    # A well trodden opening looking into the date grove. It is the clear
    # space between two stands of reeds, with torn ends in the flood litter.
    for _ in range(125):
        cy=r.uniform(-283.1,-262.8)
        dist=r.uniform(2.11,13.)
        tx=bank_x(cy)-dist
        size=r.uniform(.59,1.64)
        succ=r.choice(('Turf','Stubble','Sedge','Lodged','Straw','Shale','Scrub','Clover'))
        for _ in range(r.randint(2,9)):
            x=tx+r.gauss(0,.64)
            y=cy+r.gauss(0,.75)
            margin=bank_x(y)-x
            if not .31<margin<14 or path_margin(x,y)<2.1:continue
            if abs(y+271.23+.54*(x-190))<.91 and succ!='Stubble':continue
            s=size*r.uniform(.48,1.34)
            if succ in ('Sedge','Scrub','Lodged'):s*=.67
            z=support('A',x,y)
            shoots.plant(r,succ,(x,y,z-.028),s,s*r.uniform(.56,1.21),
                         0 if succ in ('Shale','Straw','Stubble') else .068,r.gauss(.21,.89))


def silver_reeds(shoots):
    """Patches mature at different times. Pick out just a few bright tufts
    against the darker reed stands and the palms on the edge of the islet."""
    r=Random(SEED_REED+411)
    shoots.add('Plume',[tassels(r) for _ in range(6)],smooth=True)
    # Existing reed groups and their heights define the planting envelope.
    for i in (3,5,6,7,8,9,10,11,14,16,20,21,22,23,25,26,27,32):
        k,cy,span,width,h=STANDS[i]
        for j in range(r.randint(1,3)):
            y0=cy+span*r.uniform(-.37,.37)
            for _ in range(r.randint(4,9)):
                y=y0+r.gauss(0,.59)
                if any(s==k and abs(q-y)<.79 for s,q in CLEARINGS):continue
                d=r.uniform(.09,min(1.56,width))
                x,y,z=edge(k,y,d)
                if z<W-.1:continue
                v=h*r.uniform(.58,1.35)
                shoots.plant(r,'Plume',(x,y,z-.068),r.uniform(.73,1.16),v,r.uniform(.134,.206),r.gauss(0,.67))
    # Low gloss on exposed silt between the palm shade and the water glare.
    for j in range(174):
        x,y,z=edge('I',B.ISLET[1]+r.uniform(-3.33,3.59),r.uniform(.02,3.36))
        kind=r.choice(('Straw','Turf','Turf','Sedge','Stubble'))
        shoots.plant(r,kind,(x,y,z-.021),r.uniform(.36,.93),r.uniform(.16,.74),
                     .039 if kind in ('Turf','Sedge') else 0,r.uniform(.96,1.99))


# Siting along the two channels, the spit and the palm islet
# -------------------------------------------------------------------------

# Site, Y, length along the current, inland depth, reed height factor.
# A is the mainland. Lower case denotes the east bank of an island.
STANDS=(
 ('A',-464,18,1.5,.79),('A',-449,11,3.6,1.16),('A',-433,14,2.8,.95),
 ('A',-420,7,1.3,.66),('A',-400,10,2.6,.86),('A',-384,7,1.7,.62),
 ('A',-374,6,1.4,.74),('A',-366,5,1.65,.71),('A',-359,8,2.35,.87),
 ('A',-351,4,1.55,.56),('A',-344,8,2.2,.84),('A',-335,5,1.,.65),
 ('A',-309,4,1.1,.61),('A',-299,7,3,.92),('A',-291,8,3.8,1.04),
 ('A',-279,13,2.8,1.12),('A',-266,8,2.6,.78),('A',-255,8,1.9,.74),
 ('A',-237,11,1.1,.85),('A',-201,15,1.5,.93),
 ('I',-254,8,5,1.15),('i',-255,10,5,.8),('I',-246,5,4,.86),
 ('B',-339,8,3.6,.71),('B',-320,19,4.2,1.06),('B',-297,11,3.1,.9),
 ('B',-278,14,2,.79),('B',-400,14,3,.59),('B',-429,26,3.1,1.01),
 ('B',-476,21,3.4,.8),('B',-512,11,4.1,.85),
 ('C',-253,12,4.6,1.02),('C',-225,25,5,.75),('C',-185,39,3,.89))
CLEARINGS=(('A',-461),('A',-434),('A',-400),('A',-367),('A',-355.8),('A',-290.5),('A',-274),('I',-254),('B',-321))
FRINGES=(('A',-390,-337),('A',-309,-274),('A',-274,-231),
         ('B',-405,-341),('B',-335,-270),('C',-263,-201),('I',-259,-243))

def edge(k,y,d):
    if k=='A':
        x=bank_x(y)-d
        return x,y,support(k,x,y)
    left,right=island_edges(k.upper(),y)
    x=left+d if k.isupper() else right-d
    return x,y,support(k,x,y)

def reed_beds(shoots):
    r=Random(SEED_REED+4)
    for i,(k,cy,size,width,h) in enumerate(STANDS):
        density=2.89 if k in ('A','I','i') else 1.73
        n=int(density*size*width)
        for j in range(n):
            t=r.uniform(-1,1)
            y=cy+t*size*.5
            profile=.5+.29*sin(y*1.36)+.21*cos(y*2.8+i)
            d=width*r.random()*sqrt(1-t*t)-r.uniform(0,.41)
            d+=.13*sin(4.2*y)+.14*cos(2.6*y)
            if k=='I':d=max(.11,d)  # no splash into the sun lane
            if any(k==s and abs(b-y)<.79 for s,b in CLEARINGS) and r.random()<.94:continue
            x,y,z=edge(k,y,d)
            if k=='A' and (path_margin(x,y)<1.46 or not yard_clear(x,y,.47)):continue
            if k!='A' and B.island_inset(k.upper(),x,y)<-.36:continue
            scale=h*r.uniform(.72,1.16)*(1-.38*t*t)*(.72+.29*ease(d))*(.76+.435*profile)
            variant=r.randrange(3)
            # Runs at the point are bright new reed. Overwintered heads are
            # most numerous on the exposed, island side of the channel.
            age=clamp(.37+sin(y*.86)*.28+r.uniform(-.19,.17)+.21*cos(d*1.61+y))
            if k=='A' and -393<y<-340:age*=.61
            if k in ('I','i'):age=.92*age+.07
            rush=r.random()<.085+.28*(d<.56)
            shoots.plant(r,'Rush' if rush else 'Reed',(x,y,z-.018),r.uniform(.77,1.17),scale,r.uniform(.13,.219),
                         angle=r.gauss(.0,.6),variant=None if rush else variant+3*min(3,int(age*4)))
            if d<.65 and r.random()<.32:
                shoots.plant(r,'Straw',(x,y,z+.022),r.uniform(.53,1.11),r.uniform(.68,1.12),.012,r.uniform(1,1.8))
    for k,y in (STANDS[i][:2] for i in SNAPPED_STANDS):
        for _ in range(5):
            p=edge(k,y+r.uniform(-.48,.48),r.uniform(.05,.81))
            shoots.plant(r,'Broken',p,1.26,1,.048,angle=r.uniform(-.41,.41))
    for k,a,b in FRINGES:
        for i in range(int((b-a)*7)):
            y=r.uniform(a,b)
            d=r.uniform(-.25,1.25)
            x,y,z=edge(k,y,d)
            if k=='B' and a<-360 and (d<.1 or min(abs(yy-y) for _,yy,_ in B.ROOST_FEET[:10])<.75):continue
            if r.random()>.63+.25*sin(y*1.31)+.17*cos(y*3):continue
            h=r.uniform(.26,.88)*(.66+.41*ease(d))
            shoots.plant(r,'Sedge',(x,y,z-.03),h*1.28,h,.106)

CLUMPS=(
 ('A',143,-445,7,13,2.2),('A',158,-400,7,10,1.45),
 ('A',143,-380,11,5,1.6),('A',140,-361,8,13,2.1),
 ('A',166,-340,7,4,1.1),('A',147,-283,8,9,1.75),
 ('A',185,-292,14,7,1.61),('A',205,-287,9,10,2.3),
 ('A',178,-264,8,11,1.39),('A',166,-252,5,9,1.11),
 ('I',251,-251,7,7,1.45),('B',301,-364,13,24,1.82),
 ('B',327,-304,14,21,2.35),('B',346,-444,11,22,2.36),
 ('B',395,-396,13,28,2.07),('B',370,-512,8,11,1.36),
 ('C',408,-232,17,9,1.8),('C',396,-185,12,22,2.3))
def understory(shoots):
    r=Random(SEED_THICKET)
    for k,x,y,w,l,h in CLUMPS:
        for _ in range(int(w*l*.61)):
            d=sqrt(r.random())
            a=r.random()*tau
            u=x+cos(a)*d*w
            v=y+sin(a)*d*l
            if k=='A':
                if u>=bank_x(v)-1.2 or u<B.seam_x(v)+1.2 or path_margin(u,v)<2:continue
            elif B.island_inset(k,u,v)<1.2:continue
            if not yard_clear(u,v,1.2):continue
            z=support(k,u,v)
            scale=h*(1-.58*d**3)*r.uniform(.43,1.25)
            shoots.plant(r,'Shrub',(u,v,z-.08),.66+scale*.43,scale,.052)

# Growth below the palms
# -------------------------------------------------------------------------

def basal_leaf(r,age):
    """One leaf of a low offset, from the heel of the stool. The long
    cantilever of the outside fronds returns almost to the soil. Individual
    pinnae catch different slivers of sun as the rib rolls over."""
    g=Patch()
    live=age<2
    if age==0:
        reach,up,fall=r.uniform(.48,1.02),r.uniform(2.43,2.89),r.uniform(.38,.84)
        tone=tint((.112,.212,.103),(.239,.287,.158),r.random())
    elif age==1:
        reach,up,fall=r.uniform(1.25,1.85),r.uniform(2.88,3.55),r.uniform(1.88,2.35)
        tone=tint((.114,.163,.039),(.263,.28,.086),r.random())
    else:
        reach=r.uniform(1.04,1.87)
        up=r.uniform(2.26,3.03)
        fall=up-r.uniform(.26,.52)
        tone=tint((.249,.126,.046),(.59,.409,.194),r.random())
    bow=r.uniform(-.29,.31)
    rib=tint(tone,(.351,.258,.077),.45)
    def p(t):
        return (reach*(1.34-.34*t)*t,bow*t*t,-.132+t*(up-t*fall))
    g.tube([p(i/9) for i in range(10)],
           [.042*(1-i/10)**1.22+.003 for i in range(10)],rib,4)
    # Short, sharp basal teeth, alternating clusters of long blades and
    # gathering folded tips. Leave holes in the outer dry leaf.
    phi=r.uniform(-1.48,1.65)
    for j in range(47):
        if not live and r.random()<.28:continue
        t=.14+.85*(j+r.random()*.77)/47
        width=r.uniform(.029,.061)
        side=(-1)**j
        spread=.79+.42*sin(2.4*t+phi)
        ang=side*r.uniform(.66,1.12)*spread
        base=.31+.69*ease((t-.16)*5)
        length=r.uniform(.31,.493)*base*(1.26-.82*t*t)
        rise=r.uniform(.056,.24)+.09*(1-t)
        down=r.uniform(.038,.16)+t*t*fall*.086
        if not live:
            length*=r.uniform(.49,1.04)
            down+=.167
        c=mul(tone,r.uniform(.63,1.21)*(.58+.63*t))
        blade(g,p(t),ang,length,width,rise,down,c,3,side*r.uniform(-1.41,.96))
    return g

def basal_growth(shoots):
    """Open patches beneath the mature date grove. Irregular tufts rooted
    beside old stools, no trunks or upper crowns. Keep yard and path clear."""
    r=Random(SEED_THICKET+9463)
    shoots.add('Offset',[basal_leaf(r,j//4) for j in range(12)],smooth=True)
    groups=0
    for i,(tag,x0,y0,z0,h) in enumerate(B.PALM_SITES):
        if tag not in ('spit','point','cove','bluff','banks') or not -475<y0<-228:continue
        if r.random()>(.58 if tag in ('point','spit') else .46):continue
        g=Random(4373+i)
        a0=g.uniform(-pi,pi)
        for b in range(1+int(g.random()<.39)):
            a=a0+1.92*b
            distance=g.uniform(.36,1.24) if not b else g.uniform(1.24,2.31)
            x=x0+distance*cos(a)
            y=y0+distance*sin(a)
            sz=g.uniform(.62,1.19)*(1-.28*b)
            if not (B.seam_x(y)+2.25<x<bank_x(y)-2 or tag=='spit' and x<bank_x(y)-1.2):continue
            if path_margin(x,y)<1.24+1.84*sz or not yard_clear(x,y,1.68*sz):continue
            z=support('A',x,y)
            if z<W+.28 or abs(z-z0)>.45:continue
            groups+=1
            count=g.randint(16,30)
            # Low and tumbled in some places, upright where well watered.
            up=g.uniform(.83,1.26)
            for j in range(count):
                age=int(j>count*.28)+int(j>count*.71)
                angle=a+j*2.39996+g.uniform(-.27,.27)
                f=sz*g.uniform(.71,1.09)
                pos=(x+.06*cos(angle),y+.06*sin(angle),z-.031)
                shoots.plant(g,'Offset',pos,f,f*up,g.uniform(.032,.075),angle,
                             age*4+g.randrange(4),g.uniform(-.093,.097))
            for j in range(g.randint(7,18)):
                t=g.uniform(-pi,pi)
                d=g.uniform(.29,1.81)*sz
                u,v=x+d*cos(t),y+d*sin(t)
                if path_margin(u,v)<1.21:continue
                name=g.choice(('Straw','Straw','Turf','Scrub','Stubble','Sedge'))
                size=sz*g.uniform(.52,1.18)
                shoots.plant(g,name,(u,v,support('A',u,v)-.031),size,size*.8,
                             .061 if name in ('Turf','Scrub','Sedge') else 0,angle=t)
    print('BANKS understory tufts',groups)


def brush_tip(r,index):
    """Airy margin of the brush. Each tapering spray is a cluster of
    small leaves on a reddish switch, grey on top and shaded below."""
    g=Patch()
    green=((.062,.106,.048),(.107,.149,.073),(.083,.147,.054),(.159,.174,.081))[index]
    wood=tint((.091,.041,.023),(.168,.123,.054),r.random())
    for i in range(6):
        a=i*2.4+r.gauss(0,.27)
        d=r.uniform(.19,.73)
        x,y=d*cos(a),d*sin(a)
        h=(1.27-.72*d)*r.uniform(.74,1.12)
        stem=((.09*x,.09*y,-.095),(.38*x,.39*y,h*.53),
              (.81*x,.81*y,h*.94),(x,y,h))
        g.tube(stem,(.015,.011,.007,.0021),wood,3)
        for j in range(4):
            p=Vector(stem[1+j//2]).lerp(Vector(stem[2+j//2]),r.uniform(.06,.36)+.5*(j%2))
            yaw=a+(-1)**j*r.uniform(.32,1.59)
            span=r.uniform(.11,.214)
            q=p+Vector((cos(yaw)*span,sin(yaw)*span,r.uniform(-.07,.19)))
            g.tube((p,q),(.006,.002),mul(wood,1.34),3)
            c=mul(green,r.uniform(.72,1.27)*(.62+.63*p.z))
            for k in range(6):
                v=p.lerp(q,(k+r.random())/6)
                phi=yaw+(-1)**k*r.uniform(.18,1.07)
                side=tint(c,(.302,.312,.198),r.random()**4*.44)
                blade(g,v,phi,r.uniform(.091,.247),r.uniform(.023,.062),
                      r.uniform(.13,.25),r.uniform(.042,.318),side,2,r.uniform(-1.53,.89))
    return g


def brush_skirts(shoots):
    """Growth under the old dates on the high ground, patchy where there
    is grazing. Leave the long walk into the village and the beds open."""
    r=Random(SEED_THICKET+9573)
    shoots.add('Switch',[brush_tip(r,j) for j in range(4)],smooth=True)
    # Centre, long and short radius, aspect and high point of a patch.
    for a,b,w,d,phi,h in (
            (149,-394.1,6.4,2.7,.38,2.63), (161.2,-390.8,3.9,1.93,.83,2.38),
            (143,-387.45,6.8,2.51,-.42,2.82), (151.7,-382.8,2.5,1.17,.33,1.32),
            (141.6,-377.5,8.4,2.39,1.72,2.38), (146.2,-374.2,4.07,1.83,.27,1.82),
            (132,-382.7,3.4,2.6,1.46,2.12), (140,-362,5.4,2.1,-.38,2.47),
            (153.91,-358.41,4.38,2.13,1.24,2.41)):
        for _ in range(round(w*d*1.2)):
            t=r.uniform(-pi,pi)
            rho=sqrt(r.random())
            u,v=w*rho*cos(t),d*rho*sin(t)
            x=a+u*cos(phi)-v*sin(phi)
            y=b+v*cos(phi)+u*sin(phi)
            if x<B.seam_x(y)+1.81 or x>bank_x(y)-3.4 or path_margin(x,y)<2.39:continue
            if not yard_clear(x,y,1.9):continue
            if any(abs((x-xx)*c+(y-yy)*s)<hx+.55 and abs((y-yy)*c-(x-xx)*s)<hy+.55
                   for xx,yy,hx,hy,s,c in BEDS):continue
            z=support('A',x,y)
            size=h*(1.-.56*rho**3)*r.uniform(.66,1.12)
            if r.random()<.78:
                shoots.plant(r,'Shrub',(x,y,z-.085),.82+.37*size,size,.043)
            for k in range(r.randint(2,5)):
                xx=x+r.gauss(0,.39)
                yy=y+r.gauss(0,.46)
                if path_margin(xx,yy)<2.13:continue
                q=size*r.uniform(.52,1.18)
                shoots.plant(r,'Switch',(xx,yy,support('A',xx,yy)-.057),
                             r.uniform(.75,1.33),q,.071,lean=r.gauss(.11,.16))


def grove_floor(shoots):
    # Date-grove edges seed pockets of grass, old skirt fragments and broad
    # arching leaves. Most of the ground under the heaviest shade stays clear.
    r=Random(SEED_THICKET+31)
    for group,u,v,z,h in B.PALM_SITES:
        if group=='flats':continue
        k={'egret':'B','village':'C','islet':'I'}.get(group,'A')
        if group=='banks' and v<-660:continue
        rich=group in ('spit','point','islet','banks')
        a=r.uniform(0,tau)
        for _ in range(r.randint(20,47) if rich else r.randint(5,18)):
            alpha=a+r.gauss(0,1.42)
            dist=min(4.,r.expovariate(.75)+.41)
            x=u+cos(alpha)*dist
            y=v+sin(alpha)*dist
            if k=='A':
                if not B.seam_x(y)+.61<x<bank_x(y)-.37 or path_margin(x,y)<1.52:continue
            elif B.island_inset(k,x,y)<.77:continue
            if not yard_clear(x,y,.79):continue
            height=support(k,x,y)
            m=r.random()
            kind='Turf'
            if m<.135:kind='Straw'
            elif m<.31:kind='Sedge'
            elif m<.389 and rich:kind='Shrub'
            elif m<.444:kind='Shale'
            size=r.triangular(.44,1.57,.82)
            shoots.plant(r,kind,(x,y,height-.038),size,size*r.uniform(.68,1.16),
                         .041 if kind not in ('Shale','Straw') else 0)

def islet(shoots):
    """Stranded mats around the little palm island. Keep the west side dry
    right to the survey margin, with flags leaning down-channel."""
    r=Random(SEED_REED+21)
    for cy,span in ((-261,5.4),(-241,-4.83)):
        for j in range(248):
            t=r.random()
            y=cy+span*t
            a,b=island_edges('I',y)
            x=r.uniform(a+.02,b)
            d=B.island_inset('I',x,y)
            z=support('I',x,y)
            name=r.choice(('Turf','Sedge','Sedge','Rush'))
            if d>.7 and y<-257 and r.random()<.14:name='Reed'
            h=r.uniform(.43,1.1)*(.53+.37*ease(d))
            shoots.plant(r,name,(x,y,z-.014),r.uniform(.52,1.12),h,.116,angle=r.gauss(0,.5))
    # Emergent, isolated clusters against the glint, on the shallow south lip.
    for _ in range(46):
        y=r.uniform(-260.9,-257.7)
        x=253+(y+261)*r.uniform(-1.4,.51)
        z=support('I',x,y)
        shoots.plant(r,'Sedge',(x,y,z-.018),.97,r.uniform(.59,1.31),.115)
    for _ in range(44):
        x,y,z=edge('I',r.uniform(-254,-249),r.uniform(.63,1.63))
        shoots.plant(r,r.choice(('Rush','Turf','Sedge')),(x,y,z-.026),.94,r.uniform(.49,.88),.158)

def second_channel(shoots):
    """A broken silhouette down either side of B and C. The south tip of C
    and the north end of B face the light on either side of the sail."""
    r=Random(SEED_REED+55)
    for k in ('B','C'):
        lo=B.ISLANDS[k][0][0]
        hi=B.ISLANDS[k][-1][0]
        for side in (k,k.lower()):
            # Nested patches separated by dark bites of water and muddy toes.
            for _ in range(int((hi-lo)*.61)):
                cy=r.uniform(lo+.3,hi-.3)
                if side=='B' and -399<cy<-341:continue
                size=r.uniform(1.6,8.1)
                avg=r.uniform(.7,1.42)
                inland=r.uniform(.33,4.6)
                for j in range(round(size*1.5)):
                    y=r.gauss(cy,size*.64)
                    if y<lo or y>hi:continue
                    if side=='B' and -399<y<-341:continue
                    d=r.gauss(inland,1.45)
                    x,y,z=edge(side,y,d)
                    if B.island_inset(k,x,y)<-.3 or not yard_clear(x,y,1.67):continue
                    scale=avg*r.uniform(.55,1.34)
                    name='Scrub' if d>.51 else 'Rush'
                    if k=='B' and y>-289:scale*=.69
                    shoots.plant(r,name,(x,y,z-.063),r.uniform(.43,1.41),scale,.079)
            for _ in range(int((hi-lo)*1.65)):
                y=r.uniform(lo,hi)
                if side=='B' and -399<y<-341:continue
                x,y,z=edge(side,y,r.uniform(.1,.86))
                if B.island_inset(k,x,y)<0:continue
                shoots.plant(r,'Sedge',(x,y,z-.025),1.23,r.uniform(.37,.81),.083)
        # A loose, feathered fan across the otherwise bare island tips.
        for y0,step in ((lo,1),(hi,-1)):
            n=438 if (k=='B')==(step<0) else 151
            for j in range(n):
                y=y0+step*(.16+12*r.random()**1.33)
                x=r.uniform(*island_edges(k,y))
                z=support(k,x,y)
                scale=r.uniform(.25,1.28)
                name=r.choice(('Scrub','Rush','Turf','Sedge','Sedge'))
                if k=='B' and y>-263:scale*=.67
                shoots.plant(r,name,(x,y,z-.063),scale*1.27,scale,.072)
    # Cut turf curving back behind the roost. Clear ground between the trees
    # and bare bird-supporting forks lets the white backs stand out.
    for j in range(372):
        y=r.uniform(-396,-341)
        d=r.uniform(7.5,16.3)
        x,y,z=edge('B',y,d)
        if not yard_clear(x,y,1):continue
        shoots.plant(r,r.choice(('Scrub','Turf','Sedge','Rush')),(x,y,z-.027),
                     r.uniform(.82,1.49),r.uniform(.49,.92),.071)


def seat_ground(shoots):
    """Last rooting pass after the strand and the beds are meshed. Bury
    every tuft at the lower of the intended position and the real substrate.
    The first branches grow above grade and are supported by the fork mesh.
    """
    views=[B.glitter_hit(f) for f in range(435,479)]
    rise=B.SUN_DIR[2]/B.SUN_DIR[0]
    slide=B.SUN_DIR[1]/B.SUN_DIR[0]
    gouges=[y+half*q for y,half,_,cuts in TOES for q in cuts]
    for source,pts in shoots.points.items():
        kind=source.name.split('_')[2]
        if kind in ('Salix','Osier','Swale'):continue
        top=max(v.co.z for v in source.data.vertices)
        buried={'Fodder':.057,'Clover':.045,'Turf':.04,'Sedge':.06,'Shrub':.085}.get(kind,.0)
        for j,((x,y,z),angle,(sx,sy,h),flex) in enumerate(pts):
            k='A' if x<=bank_x(y)+8.1 else ('I' if x<265 else 'B' if y<-275 or x<385 else 'C')
            if k=='B' and y>-275:
                if B.island_inset('C',x,y)>B.island_inset('B',x,y):k='C'
            dry=support(k,x,y)
            if z>dry:
                for owner in ('Undercuts','Sown_ridges','Island_stubble','Root_crowns','Landing','Cove_track','Parcel_lips'):
                    hit=GROUND[owner].ray_cast((x,y,W+6),(0,0,-1),10)[0]
                    if hit:dry=max(dry,hit.z)
                z=min(z,dry+min(.029,buried*h))
            # Thin the windward shoulder where the old reed bed is lodged.
            # Keep the central point against the light irregular in silhouette.
            if k=='I' and kind in ('Reed','Rush','Sedge','Plume','Lodged'):
                tuck=ease((2.-abs(y+258.2+.47*cos(1.7*x)))/1.33)
                h*=1.-.48*tuck*ease((253.-x)/3)
            if k=='B' and 267<x<292 and -396<y<-343 and kind=='Shrub':
                # Age variation in the willow crowns. Lower some growth to
                # expose the paler switches underneath. All forks stay fixed.
                age=clamp(.22+.66*sin(.93*y+.41*x)+.44*cos(1.74*x+.73*y))
                d=x-island_edges('B',y)[0]
                cut=ease((4.46-d)/2.97)
                h*=(1-.219*age)*(1.-(.12+.13*age)*cut)
            if k=='A' and kind=='Fodder' and y<-340:
                # Patches of poorer growth on the high end of the furrows,
                # with the oldest green stalks leaning under their own weight.
                age=ease(.14+.48*sin(1.09*x-.32*y)+.48*cos(.81*y+.7*x))
                h*=1.-.36*age
                angle=(angle[0]+.19*age,angle[1],angle[2])
            if (k=='A' and -394<y<-321 and x>bank_x(y)-1.16 and
                    kind in ('Reed','Rush','Sedge','Turf','Lodged','Scrub','Plume')):
                # Slippage takes the grasses from the face of a fresh gouge.
                # Leave the groundcover above it, the torn ends at the sides
                # and a scattering of new shoots level with the water.
                out=x-bank_x(y)
                span=min(abs(y+.17*out-yy) for yy in gouges)
                fall=ease((1.06-span)/.81)*ease((1.16+out)/.94)
                h*=1.-.76*fall
                sx*=1.-.53*fall
                sy*=1.-.53*fall
            if k=='I' and x<248:
                # Keep the centre of the sun's image clear along the west
                # edge. Growth on that margin is naturally shorter in water.
                for ax,ay,_ in views:
                    if abs(y-ay-slide*(x-ax))>1.72:continue
                    slope=W+rise*(x-.93-ax)-.085
                    h=min(h,max(.18,(slope-z)/top))
            pts[j]=((x,y,z),angle,(sx,sy,h),flex)


def palm_litter(g,r,k,x,y,a,length):
    """One shed frond. The old petiole follows the slope, with splintered
    tips and rumpled leaflets at the sides, caught at uneven heights."""
    ux,uy=cos(a),sin(a)
    bias=r.uniform(-.48,.48)
    grade=r.uniform(.048,.137)
    def point(t):
        d=bias*t*t
        u=x+ux*length*t-uy*d
        v=y+uy*length*t+ux*d
        return Vector((u,v,support(k,u,v)+.026+grade*sin(pi*t)**2))
    ps=[point(j/10) for j in range(11)]
    col=tint((.215,.129,.057),(.427,.283,.115),r.random())
    g.tube(ps,[.048*(1-i/11)**1.16+.006 for i in range(11)],mul(col,1.18),5)
    for j in range(54):
        if r.random()<.22:continue
        t=.11+j/60.
        m=int(10*t)
        p=ps[m].lerp(ps[m+1],10*t-m)
        phi=a+(-1)**j*r.uniform(.43,1.46)
        reach=r.uniform(.18,.43)*(.56+.39*sin(pi*t))
        if r.random()<.22:reach*=.32
        u=p.x+reach*cos(phi)
        v=p.y+reach*sin(phi)
        fall=max(-.12,p.z-support(k,u,v)+r.uniform(-.073,.054))
        c=mul(col,r.uniform(.47,1.23))
        rise=r.uniform(.02,.172)
        blade(g,p,phi,reach,r.uniform(.024,.045),rise,rise+fall,c,3,r.uniform(-1.06,2.36))

def floor_litter():
    """Scattered fallen fronds around some of the older date palms."""
    r=Random(SEED_SNAGS+685)
    g=Patch()
    for group,x,y,z,h in B.PALM_SITES:
        is_shore=group=='egret' and x<311
        if not is_shore and group not in ('point','spit','islet','cove'):continue
        k='B' if is_shore else 'I' if group=='islet' else 'A'
        if not is_shore and group!='islet' and r.random()<.69:continue
        for j in range(12):
            a=r.uniform(-pi,pi)
            if is_shore:a+=pi
            u=x+cos(a)*.83
            v=y+sin(a)*.83
            angle=a+r.uniform(-1.63,1.63)
            length=r.uniform(1.61,3.14)
            def clear(t):
                xx=u+cos(angle)*t*length
                yy=v+sin(angle)*t*length
                if not yard_clear(xx,yy,.65):return False
                if k=='A':
                    if xx<B.seam_x(yy)+1 or xx>bank_x(yy)-1 or path_margin(xx,yy)<1.72:return False
                elif B.island_inset(k,xx,yy)<2.:return False
                if k=='B' and xx<287:return False
                return abs(support(k,xx,yy)-z)<.34
            if all(clear(t/4) for t in range(5)):
                palm_litter(g,r,k,u,v,angle,length)
                break
    if g.f:g.emit('Shed_fronds','leaf',True)


# Steady branch and tussock contacts, live willow growth and launch clearance
# -------------------------------------------------------------------------

def tussock(g,r,i,x,y,z):
    """A trampled stool of rushes with a bare crown above the water. Fall
    sharply away in the outward direction of the first stride."""
    vx,vy,_=B.ROOST[i][2]
    phi=atan2(vy,vx)
    n=15
    prev=None
    for radius,dz,c in ((.26,-.33,SILT),(.241,-.175,SILT),(.176,-.077,BARK),(.107,0,SOD)):
        ring=[]
        for j in range(n):
            a=tau*j/n
            q=a+phi
            d=radius*(1-.31*max(cos(a),0))*r.uniform(.89,1.14)
            h=z+dz+(r.uniform(-.022,.019) if dz else 0)
            ring.append(g.pt((x+d*cos(q),y+d*sin(q),h),mul(c,r.uniform(.67,1.21))))
        if prev:g.strip(prev,ring,True)
        prev=ring
    g.f.append(tuple(prev))
    for j in range(17):
        a=phi+r.uniform(.91,tau-.91)
        p=(x+.119*cos(a),y+.119*sin(a),z-.057)
        c=tint(STRAW,SOD,r.random())
        blade(g,p,a,r.uniform(.126,.228),r.uniform(.012,.035),
              r.uniform(.091,.241),r.uniform(.092,.32),c,4,r.uniform(-.6,.61))
        q=(x+.225*cos(a),y+.225*sin(a),z-.145)
        g.tube((p,q,(q[0]+.04*cos(a),q[1]+.029*sin(a),W-.036)),(.016,.009,.004),mul(BARK,1.31),3)

def perch(g,r,i,x,y,z,shoots):
    """The upper facet carries both sets of toes across a live spray. The
    branches hook to one side instead of stopping at each contact."""
    vx,vy,_=B.ROOST[i][2]
    t=atan2(vy,vx)+r.uniform(-.29,.29)
    u,v=cos(t),sin(t)
    tw=Random(SEED_THICKET+719*i)
    w=tint((.183,.134,.089),mul(BARK,.63),r.uniform(.08,.92))
    if tw.random()<.26:w=tint(w,(.121,.103,.084),tw.random())
    # Flat facets, with the two upper corners exactly on the foot plane.
    prev=None
    side=r.choice((-1,1))
    for s,radius in ((-.094,.015),(-.057,.016),(.066,.018),(.091,.018)):
        ring=[]
        for j in range(6):
            theta=tau*j/6+pi/6
            d=radius*sin(theta)
            h=radius*(cos(theta)-cos(pi/6))
            ring.append(g.pt((x-s*v+d*u,y+s*u+d*v,z+h),mul(w,r.uniform(.63,1.32))))
        if prev:g.strip(prev,ring,True)
        prev=ring
    root=(x+r.uniform(.25,.59),y+r.uniform(-.43,.43))
    zz=support('B',*root)
    p=(*root,zz-.156)
    knee=(root[0]+r.uniform(-.24,.13),root[1]+r.uniform(-.28,.22),mix(zz,z,.31))
    # Alternate the age and direction of the main limb. Most stools carry
    # just one strong arch that grows through the perch towards the light.
    side_bough=r.uniform(.073,.26)
    fork=(x+r.uniform(.09,.32),y+side*u*side_bough,z-r.uniform(.204,.43))
    knuckle=(x-.086*v*side,y+.086*u*side,z-.016)
    q=(x+.086*v*side,y-.086*u*side,z-.014)
    g.tube((p,knee,fork),(.059,.046,.025),mul(w,.79),6)
    back=Vector(knuckle)-Vector((x,y,z))
    nearby=tw.choice((.72,1.1,1.6,2.6))
    turn=Vector((x,y,z))+back*nearby+Vector((tw.uniform(.01,.112),tw.uniform(-.054,.05),-tw.uniform(.037,.15)))
    mid=Vector(fork).lerp(turn,tw.uniform(.51,.76))
    mid+=Vector((tw.uniform(-.091,.086),tw.uniform(-.11,.11),-.046))
    g.tube((fork,mid,turn,knuckle),(.025,.021,.019,.015),w,5)
    # A broken secondary stem, back across the crown, with a tangle of
    # short lateral shoots. No braces between adjacent foot contacts.
    delta=tw.choice((-1.,1.))
    elbow=Vector(fork)+Vector((tw.uniform(-.067,.184),delta*tw.uniform(.093,.21),tw.uniform(-.11,.032)))
    growth=elbow+Vector((tw.uniform(.089,.26),delta*tw.uniform(.045,.22),tw.uniform(-.062,.113)))
    g.tube((fork,elbow,growth),(.017,.011,.006),mul(w,.84),4)
    shoots.plant(tw,'Salix',elbow,.86,tw.uniform(.43,.84),.083)
    shoots.plant(tw,'Osier',growth,tw.uniform(.88,1.15),tw.uniform(.62,1.21),.06,
                 angle=tw.uniform(.53,2.61)*delta)
    shoots.plant(tw,'Osier',mid,tw.uniform(.63,1.07),tw.uniform(.46,.97),.059,
                 angle=tw.uniform(1.02,5.18))
    # Lighter growth points outward from the worn branch, below the breast.
    # A few spent tips reach above the line on the far side of the fork.
    length=tw.uniform(.143,.265)
    b=(x+length*v*side+.023,y-length*u*side,z-tw.uniform(.026,.115))
    c=(b[0]+tw.uniform(-.028,.21),b[1]-u*side*tw.uniform(.021,.18),b[2]+tw.uniform(-.094,.034))
    e=(c[0]+tw.uniform(.013,.157),c[1]+tw.uniform(-.144,.136),c[2]+tw.uniform(-.157,.077))
    g.tube((q,b,c,e),(.016,.011,.008,.0029),mul(w,1.11),4)
    phi=atan2(-u*side,v*side)
    shoots.plant(tw,'Osier',c,tw.uniform(.51,1.14),tw.uniform(.32,.86),.067,angle=phi+tw.gauss(0,.63))
    if tw.random()<.68:
        f=(c[0]+tw.uniform(.12,.21),c[1]+tw.uniform(-.15,.238),c[2]-tw.uniform(.088,.19))
        g.tube((c,f),(.007,.002),mul(w,1.25),3)
        shoots.plant(tw,'Salix',f,tw.uniform(.44,.73),tw.uniform(.39,.85),.096)
    if tw.random()<.72:
        g.tube((mid,elbow),(.009,.005),mul(w,.82),3)
        shoots.plant(tw,'Salix',mid,.62,tw.uniform(.45,.81),.083)
    return p,knee,fork

def roost(shoots):
    bark=Patch()
    foot=Patch()
    r=Random(SEED_THICKET+3)
    for i,(x,y,z) in enumerate(B.ROOST_FEET):
        if i<N_TUSSOCK:
            tussock(foot,r,i,x,y,z)
            for j in range(6):
                # Leave an opening toward the channel, low until the first fork.
                a=r.uniform(-1.25,1.17)
                shoots.plant(r,'Sedge',(x+.215*cos(a),y+.215*sin(a),W+.055),.34,.164,.059)
            continue
        root,knee,fork=perch(bark,r,i,x,y,z,shoots)
        shoots.plant(r,'Shrub',root,r.uniform(.57,.96),max(.34,z-root[2]-.083),.035)
        for _ in range(2):
            a=r.uniform(-2,2)
            w=r.uniform(.16,.37)
            p=(knee[0]+w*cos(a),knee[1]+w*sin(a),mix(knee[2],fork[2],.64))
            bark.tube((knee,p),(.021,.009),mul(BARK,1.47),4)
            shoots.plant(r,'Salix',p,.73,r.uniform(.62,.94),.101)
    for _ in range(280):
        y=r.uniform(*B.ROOST_STRIP[:2])
        d=r.uniform(1.37,9.)
        x,y,z=edge('B',y,d)
        h=(B.roost_z(x,y)-z-.18)*r.uniform(.57,1.09)
        shoots.plant(r,'Shrub',(x,y,z-.04),r.uniform(.58,1.11),h,.046)
    bark.emit('Willow_forks','wood')
    foot.emit('Root_crowns')


def launch_windows(shoots):
    """Fit the live thicket around the surveyed outward motions. A low
    ceiling at every first stride also protects the ring sites. Size the
    growing shoots here, once. Nothing disappears during the shot."""
    x0=min(x for x,y,z in B.ROOST_FEET)-4
    x1=max(x for x,y,z in B.ROOST_FEET)+4
    y0,y1=B.ROOST_STRIP[0]-4,B.ROOST_STRIP[1]+4
    unit=.09375
    nx=int((x1-x0)/unit)+2
    ny=int((y1-y0)/unit)+2
    cap=np.full((nx,ny),99.,np.float32)
    a,b=np.mgrid[-6:7,-6:7]
    d=np.hypot(a,b)*unit
    for i,(frame,_,*_) in enumerate(B.ROOST):
        for j in range(25):
            x,y,z=B.egret_pos(i,frame+j*.5)
            ix=round((x-x0)/unit)
            iy=round((y-y0)/unit)
            if not (6<=ix<nx-6 and 6<=iy<ny-6):continue
            window=cap[ix-6:ix+7,iy-6:iy+7]
            clearance=z-(.277 if i<N_TUSSOCK else .241)
            radius=.506 if j<6 else .581
            if i<N_TUSSOCK and j>=4:
                np.minimum(window,np.where(d<.205,W-.02,99),out=window)
            np.minimum(window,np.where(d<radius,clearance,99),out=window)
    for source,pts in shoots.points.items():
        me=source.data
        pts0=None
        keep=[]
        for point in pts:
            p,rot,scale,flex=point
            if not (x0+1<p[0]<x1-1 and y0+1<p[1]<y1-1):
                keep.append(point)
                continue
            if pts0 is None:
                v=np.empty(3*len(me.vertices),'f')
                me.vertices.foreach_get('co',v)
                pts0=v.reshape((-1,3)).T
            vx,vy,vz=pts0
            xx=vx*scale[0]
            yy=vy*scale[1]
            c,s=cos(rot[2]),sin(rot[2])
            ix=np.rint((p[0]-x0+xx*c-yy*s)/unit).astype(np.int32)
            iy=np.rint((p[1]-y0+xx*s+yy*c)/unit).astype(np.int32)
            roof=cap[ix.clip(0,nx-1),iy.clip(0,ny-1)]
            room=(roof-p[2])/np.maximum(.02,vz)
            h=min(scale[2],float(room.min()))
            if h<.086:continue
            keep.append((p,rot,(*scale[:2],h),flex))
        shoots.points[source]=keep


def toe_cover(shoots):
    """Cattle paths between willow stools, caught grey stalks and little
    reed runners out ahead of the higher covered strip."""
    r=Random(SEED_THICKET+41)
    for j in range(251):
        y0=r.uniform(B.ROOST_STRIP[0]-2,B.ROOST_STRIP[1]+1.3)
        mean=r.triangular(-.29,3.16,.56)
        group=r.choice(('Sedge','Sedge','Rush','Turf','Straw','Turf','Shale'))
        size=r.uniform(.39,.81)
        for k in range(r.randint(3,12)):
            y=y0+r.gauss(0,.44)
            d=r.gauss(mean,.27)
            x,y,z=edge('B',y,d)
            if z<W-.114:continue
            near=min(hypot(x-a,y-b) for a,b,_ in B.ROOST_FEET[:10])
            if near<.27:continue
            h=size*r.uniform(.54,1.34)
            if group=='Rush':h*=.56
            a=r.uniform(1.03,2.47) if group=='Straw' else r.uniform(0,tau)
            shoots.plant(r,group,(x,y,z-.012),size*1.17,h,.061 if group not in ('Straw','Shale') else 0,angle=a)
    for x,y,z in B.ROOST_FEET[:10]:
        for j in range(r.randint(4,8)):
            a=r.uniform(-1.21,1.27)
            d=r.uniform(.22,.46)
            q=(x+d*cos(a),y+d*sin(a),W+r.uniform(-.056,.017))
            shoots.plant(r,r.choice(('Turf','Sedge','Straw')),q,.49,r.uniform(.26,.51),.042)


def reed_spill(shoots):
    """Low outside bend at the root of the spur. The gathered stubble at
    the last flood line is brighter than the live reed behind the water."""
    r=Random(SEED_STRAW+37)
    end=B.ROOST_STRIP[1]
    for i in range(137):
        y0=r.uniform(end-3.73,end+4.24)
        inner=r.triangular(.16,6.37,2.1)
        k=r.choice(('Sedge','Sedge','Flake','Turf','Sedge','Straw','Turf','Stubble'))
        if inner>2.6 and r.random()<.27:k='Shrub'
        normal=atan2(1,B.island_edges('B',y0+.5)[0]-B.island_edges('B',y0-.5)[0])
        for j in range(r.randint(3,11)):
            y=y0+r.gauss(0,.29)
            d=inner+r.gauss(0,.36)
            p=edge('B',y,d)
            if p[2]<W-.062:continue
            s=r.uniform(.38,.89)
            # A little open silt in the lee of the first stool.
            loss=ease((3.55-hypot((p[0]-289)*.83,(y-end-1.33)*1.5))/2.27)
            if loss>.38 and j%4!=0:continue
            h=s*(.89+r.uniform(-.24,.44))*(1-.69*loss)
            if k in ('Sedge','Shrub'):h*=.8
            shoots.plant(r,k,p,s*1.31,h,.07 if k in ('Sedge','Turf','Shrub') else 0,
                         angle=r.gauss(normal,.53))
    # Golden sprawling reed mixes in with green live growth at the wet margin.
    # Short enough to clear the running birds and the first wing strokes.
    for i in range(23):
        y0=r.uniform(end-44,end-1)
        sz=r.uniform(.47,.88)
        for j in range(r.randint(3,10)):
            y=y0+r.gauss(0,.45)
            x,y,z=edge('B',y,r.uniform(-.03,1.65))
            if min(hypot(x-u,y-v) for u,v,_ in B.ROOST_FEET[:10])<.64:continue
            shoots.plant(r,'Reed',(x,y,z-.062),r.uniform(.69,1.26),sz*r.uniform(.48,.89),.139,
                         angle=r.gauss(-1.07,.71),variant=r.randrange(7,12))


def roost_fringe(shoots):
    """Old outward-folded sheaths between the live willow stools. A few
    taller tassels catch the backlight at the north shoulder of the spur."""
    r=Random(SEED_REED+3103)
    for cy,span,scale in ((-382.6,1.7,.81),(-375.7,.76,.95),(-369.6,.49,.77),
                         (-363.7,.61,.69),(-358.2,.43,.65),(-355.8,.32,.55),
                         (-353.1,.68,.93),(-349.9,.85,.97),(-346.1,1.35,1.08),
                         (-343.6,.72,1),(-340.,1.67,1.28)):
        density=r.randint(6,11)
        for j in range(round((1+span)*density)):
            y=r.gauss(cy,span*.57)
            d=r.triangular(-.13,1.51,.16)
            x,y,z=edge('B',y,d)
            if z<W-.093 or min(hypot(x-u,y-v) for u,v,_ in B.ROOST_FEET[:10])<.83:continue
            normal=pi-atan2(island_edges('B',y+.5)[0]-island_edges('B',y-.5)[0],1)
            age=r.uniform(.56,1.23)
            size=age*scale
            name='Lodged'
            if j%5==0:name='Plume' if cy>-350 else 'Sedge'
            h=size*(.86 if name=='Plume' else 1)
            yaw=r.gauss(normal,.48) if name=='Lodged' else r.gauss(-.1,.42)
            shoots.plant(r,name,(x,y,z-.027),age,h,.07 if name=='Lodged' else .143,angle=yaw)


# Sowing, headlands, surface wear and stubble
# -------------------------------------------------------------------------

# Each row describes a small separate ridge-and-furrow holding.
PLOTS=(
 (159.2,-350,11,17,5,.88),(171,-350,11,13,5,.86),(183,-351,11,11,5,.82),
 (160,-367,10,15,5,1.13),(173,-366,13,15,5,1.03),(186,-365.5,11,15,5,1.45),
 (195,-361.5,5,11,5,.79),(162,-380,14,8,7,.67),(179,-378,13,7,7,.62),
 (136,-346,16,12,5,.69),(151,-293,17,10,-8,.79),(176,-279,12,17,-8,.93),
 (319,-326,14,24,-14,1.),(336,-337,17,21,-14,1.2),(327,-369,20,25,-14,.74),
 (356,-399,25,23,-9,.62))
ROOT_PLAN=[(x,y) for t,x,y,_,_ in B.PALM_SITES if x<380]
# Rows belonging to a holding run parallel. The front three lots turn
# together on the point. Angles measured relative to the *sides of the bed*.
ROW_SKEW=(14,14,12,47,53,53,48,10,11,12,7,-3,1,1,1,-12)
STAGE=(1,0,3,1,2,2,0,3,1,1,0,2,1,2,0,3)
SHORT={0,3,7,8,10}

def farms(shoots):
    g=Patch()
    missing=set()
    for i,(x,y,w,d,deg,h) in enumerate(PLOTS):
        r=Random(SEED_PLOT+11*i)
        rough=Random(SEED_PLOT+349*i)
        island='A' if i<12 else 'B'
        s,c=sin(radians(deg)),cos(radians(deg))
        sa,ca=sin(radians(ROW_SKEW[i])),cos(radians(ROW_SKEW[i]))
        row=radians(deg+ROW_SKEW[i])
        dx,dy=cos(row),sin(row)
        ca=abs(ca)
        span=w*ca+d*abs(sa)
        reach=d*ca+w*abs(sa)
        kind='Clover' if i in SHORT else 'Fodder'
        pitch=(.645 if i in SHORT else 1.12) if island=='A' else 1.32
        stride=(.53 if island=='A' else .72)
        gap_col=int((span/pitch)*r.uniform(.38,.64))
        broken=r.uniform(-.15,.15)*reach
        nc=int(span/pitch)
        for col in range(nc+1):
            offset=(col-nc*.5)*pitch+r.uniform(-.046,.046)
            strength=r.uniform(.68,1.15)
            prev=None
            for j in range(1,int(reach/stride)+1):
                v=-.5*reach+j*stride+r.uniform(-.092,.092)
                u=offset+.18*sin(.24*v+offset*.23)+r.uniform(-.046,.046)
                du=u*ca-v*sa
                dv=u*sa+v*ca
                margin=min(w*.5-abs(du),d*.5-abs(dv))
                a=x+du*c-dv*s
                b=y+du*s+dv*c
                if (margin<r.uniform(-.053,.35) or
                    island=='A' and (a>bank_x(b)-3.5 or path_margin(a,b)<1.81) or
                    not yard_clear(a,b,.86)):
                    prev=None
                    continue
                z=support(island,a,b)
                # Keep a worn basin around the trunk. Avoid a perfect circle.
                if any((u-a)**2+(v-b)**2<.65 for u,v in ROOT_PLAN):
                    prev=None
                    continue
                torn=(col==gap_col and i<N_CUTS and abs(v-broken)<1.94)
                if torn:missing.add(i)
                lift=r.uniform(.096,.162)*(.42 if torn else 1)
                ring=[]
                for f,k,t in ((-.47,-.098,.61),(0,lift,.93),(.47,-.098,.7)):
                    ring.append(g.pt((a+f*pitch*dx,b+f*pitch*dy,z+k),mul(SILT,t*r.uniform(.69,1.22))))
                if prev:g.strip(prev,ring)
                prev=ring
                if torn:
                    if r.random()<.84:shoots.plant(r,'Straw',(a,b,z+.051),.46,.51,0)
                    continue
                if r.random() < .034+.08*(margin<.56):continue
                # Lodged areas lose some height as well as showing more straw.
                vigour=clamp(.61+.21*cos(a*1.29+b*.73)+.35*sin(.47*b-.2*a))
                saturation=STAGE[i]
                if r.random()<.17:saturation=(saturation+r.choice((-1,1)))%4
                if island=='A':
                    # Pockets ripen together along a furrow. Short bleached
                    # edges and dark, newly flooded corners break the block
                    # colour, with occasional shoots of the original hue.
                    patch=.58*sin(.85*u+.35*v+1.32*i)+.5*cos(.77*v-.21*u)+.18*sin(1.64*u+v)
                    if patch>.62:saturation=3 if margin<1.72 or i in SHORT else 0
                    if patch<-.66:saturation=0 if i in SHORT else 1
                xy=r.uniform(.95,1.23) if i not in (4,5,6) else r.uniform(.9,1.17)
                ht=h*(.76+.34*vigour)*strength*r.uniform(.88,1.19)
                if i in SHORT:
                    var=2*saturation+r.randrange(2)
                    xy*=1.22
                    ht*=1.45
                else:
                    var=3*saturation+r.randrange(3)
                    ht*=1.13
                if margin<.38:ht*=r.uniform(.48,.95)
                if i in (4,5,6) and margin>.3 and r.random()<.16:
                    shoots.plant(r,'Turf',(a+.42*dx,b+.42*dy,z-.02),.58,.5,.05)
                wind=r.uniform(.107,.208)
                jitter=r.uniform(-.062,.062)
                lean=.028
                if island=='A':
                    # Grazed projections on the low side. Short growth and
                    # fallen haulms reveal the earthen ridges underneath.
                    hem=.46+.41*cos(.77*a+.31*b)+.29*sin(.61*b-.54*a)
                    loss=ease((hem+.58-margin)/1.14)
                    wet_corner=(abs(du)/w+abs(dv)/d)
                    loss=max(loss,ease((wet_corner-.765)/.24))
                    fall=ease(.52*sin(.45*a+.74*b)+.54*cos(.86*a-.29*b)-.06)
                    ht*=1.-.61*loss
                    ht*=1.-.36*fall
                    lean+=rough.uniform(-.12,.128)+fall*.41+loss*.13
                    xy*=1.-.26*loss
                    if loss>.57 and rough.random()<.44:
                        shoots.plant(rough,'Straw',(a,b,z+.014),rough.uniform(.46,.87),
                                     rough.uniform(.61,1.31),.02,angle=row+1.57+rough.gauss(0,.45))
                    if loss>.78 and rough.random()<.61:continue
                shoots.plant(r,kind,(a+jitter,b,z+lift-.04),
                             xy,ht,wind,variant=var,lean=lean)
        if i<N_STRAYS:
            a=x-.37*w
            b=y+r.uniform(-.3,.3)*d
            shoots.plant(r,'Shrub',(a,b,support('A',a,b)),.68,h*1.02,.05)
    print('BANKS disrupted rows',len(missing),sorted(missing))
    g.emit('Sown_ridges')


# Shallow basins behind the natural river levee. What survives the inundation
# on the high end is thicker than along the wet tail. Clumps in the smaller
# cells are individually planted only on Reed Point and the near side of B.
BASINS=(('B',334.7,-272.8,25,19,7,3),
        ('B',351.7,-301.8,26,35,7,4),
        ('B',367.8,-347,29,47,9,4),
        ('B',361,-377,31,11,7,2),
        ('B',306,-388,26,16,13,3),
        ('B',382,-427,27,48,8,3),
        ('B',392,-472,48,24,8,3),
        ('C',416,-239,42,12,-8,4),
        ('C',446,-216,12,43,-3,2),
        ('C',414,-159,38,16,-3,3))
def basins(shoots):
    r=Random(SEED_PLOT+427)
    g=Patch()
    for i,(k,x,y,w,d,deg,n) in enumerate(BASINS):
        s,c=sin(radians(deg)),cos(radians(deg))
        def uv(u,v):return x+u*c-v*s,y+u*s+v*c
        roots=[(u,v) for tag,u,v,_,_ in B.PALM_SITES if tag in ('egret','village')
               and hypot(u-x,v-y)<.5*hypot(w,d)+2]
        limits=[-.5*w]+[w*((j+r.uniform(-.23,.23))/n-.5) for j in range(1,n)]+[.5*w]
        for j,(a,b) in enumerate(zip(limits,limits[1:])):
            age=r.random()
            shade=r.choice(TILTH) if age>.38 else (.061,.142,.022)
            h=r.uniform(.14,.29)
            prev=None
            cuts=round(d/1.72)
            for l in range(cuts+1):
                t=l/cuts
                v=(t-.5)*d
                du=.27*sin(v*.41)
                row=[]
                # The two higher tracks are ridges formed by drawing soil out of
                # the lateral cut. Tiny broad leaf groups interrupt the crest.
                for u,z,co in ((a,-.16,SILT),(a+.48,h,DUST),(a+.85,h*.89,shade),
                             (mix(a,b,.38),h,shade),(mix(a,b,.76),h,shade),
                             (b-.33,h*.74,shade),(b,-.12,SILT)):
                    xx,yy=uv(u+du+r.uniform(-.11,.11),v+r.uniform(-.155,.155))
                    z0=support(k,xx,yy)
                    if B.island_inset(k,xx,yy)<3 or not yard_clear(xx,yy,1):
                        z=-.23
                    if not l or l==cuts:z=-.11
                    # Individual basins taper back into the grade under trunks.
                    if any(hypot(xx-u,yy-v)<max(2.35,(b-a)*.51) for u,v in roots):
                        z=-.14
                    size=r.uniform(.34,1.12)
                    if z>0 and r.random()<.47:
                        shoots.plant(r,r.choice(('Turf','Clover','Sedge')),(xx,yy,z0+z-.053),size*1.33,size,.064)
                    row.append(g.pt((xx,yy,z0+z+r.uniform(-.032,.028)),mul(co,r.uniform(.63,1.25))))
                if prev:g.strip(prev,row)
                prev=row
    g.emit('Island_stubble','far')


def tilled_ground(x,y,c):
    """Bare soil in tilled plots. Mossy margins and the darker scars where
    the unlined head channels cut through the levee."""
    edge=1.e3
    for a,b,hx,hy,s,cs in BEDS:
        dx=x-a
        dy=y-b
        d=max(abs(dx*cs+dy*s)-hx,abs(dy*cs-dx*s)-hy)
        edge=min(edge,d)
    mottled=.66+.15*cos(1.3*x+y*2.17)+.19*sin(.67*y+x*.53)
    dirt=mul(tint(SILT,(.095,.047,.03),mottled),.84+.32*mottled)
    return tint(c,dirt,ease((1.76-edge-.73*mottled)/1.93)*.97)

BEDS=tuple((x,y,w*.5,d*.5,sin(radians(angle)),cos(radians(angle))) for x,y,w,d,angle,_ in PLOTS[:12])

def headlands(shoots):
    """Hand-raised low banks around the small basins. Worn or breached
    lengths, trampled spill from reaping and clover escaping the stands."""
    g=Patch()
    for i,(x,y,hx,hy,s,c) in enumerate(BEDS):
        r=Random(SEED_PLOT+4279+i)
        def pos(u,v):
            a=x+u*c-v*s
            b=y+v*c+u*s
            return a,b,support('A',a,b)
        short=i in SHORT
        sides=[(hx,hy,1),(hy,hx,1),(hx,hy,-1),(hy,hx,-1)]
        for side,(length,offset,sign) in enumerate(sides):
            # Local x is along the rim, local y is out of the sown bed.
            if side in (1,3):
                uv=lambda u,v:(sign*(offset+v),sign*u)
            else:
                uv=lambda u,v:(-sign*u,sign*(offset+v))
            skip=side==(1 if i in (1,2,3,4,6,10) else 2)
            gap=r.uniform(-.86,.86)*length
            size=r.uniform(.56,1.28) if skip else .32
            scale=r.uniform(.068,.163)
            w=r.uniform(.53,.91)
            phi=tau*r.random()
            n=round(length*5.5)
            prev=None
            for j in range(n+1):
                u=(2*j/n-1)*length
                v=.077+.083*sin(1.09*u+phi)+.10*sin(.58*u)+r.uniform(-.049,.037)
                a,b,z=pos(*uv(u,v))
                if (a>bank_x(b)-1.8 or a<B.seam_x(b)+1 or path_margin(a,b)<1.73 or
                      not yard_clear(a,b,.85) or
                      any(abs(a-p)<.88 and abs(b-q)<.88 for p,q in ROOT_PLAN)):
                    prev=None
                    continue
                fade=ease((abs(u-gap)-size)/1.1)*ease(min(j,n-j)*.43)
                strength=.63+.22*sin(.85*u+phi)+.27*cos(u*4.62)
                color=tint(SILT,SOD,r.uniform(.07,.84)*strength)
                h=scale*fade*(.57+strength*.69)*r.uniform(.71,1.35)
                if fade<.19 and h<.018:
                    prev=None
                else:
                    row=[]
                    for s0,dh,light in ((-.53,-.103,.67),(-.185,h*.86,1.05),(.13,h,1.17),(.62,-.095,.74)):
                        xx,yy,zz=pos(*uv(u,v+w*s0+r.uniform(-.036,.037)))
                        row.append(g.pt((xx,yy,zz+dh),mul(color,light*r.uniform(.71,1.31))))
                    if prev:g.strip(prev,row)
                    prev=row
                if r.random()<.47*fade:continue
                t=u
                for k in range(r.randint(1,3)):
                    t+=r.uniform(-.21,.17)
                    d=r.uniform(-.16,.74)
                    xx,yy,zz=pos(*uv(t,v+d))
                    if path_margin(xx,yy)<1.32 or xx>bank_x(yy)-1:continue
                    name=r.choices(('Straw','Shale','Turf','Clover','Sedge'),(8,13,47,22 if short else 4,3))[0]
                    sc=r.uniform(.33,1.09)
                    up=sc*(.47 if name=='Sedge' else r.uniform(.48,.96))
                    shoots.plant(r,name,(xx,yy,zz+max(0,h*(1.-abs(d)*4))-.018),sc,up,
                                 0 if name in ('Shale','Straw') else .06)
    g.emit('Parcel_lips')

def stubble(r):
    """Cropped back to the base. A few lodged blades mixed among the cut ends."""
    g=Patch()
    hue=tint((.36,.274,.136),(.174,.144,.036),r.random())
    for j in range(26):
        a=tau*r.random()
        d=.41*sqrt(r.random())
        x,y=d*cos(a),d*sin(a)
        h=r.uniform(.078,.21)*(1-.53*d)
        c=mul(hue,r.uniform(.57,1.21))
        k=.38 if j%6 else 1.89
        tip=(x+k*h*cos(a),y+k*h*sin(a),h)
        g.tube(((x,y,-.049),tip),(.016,.01),c,3)
        if j%2:blade(g,(x,y,.026),a+.3,h*1.29,r.uniform(.018,.035),h*.92,h*r.uniform(.6,1.37),c,2)
    return g

def grazing(shoots):
    """Stubble in the turnout by Reed Point, well nibbled grass with a few
    coarse tufts left uncut. Bare channels lead through the pasture to water."""
    r=Random(SEED_PLOT+7145)
    shoots.add('Stubble',[stubble(r) for _ in range(5)])
    # (x,y) from the reed point and the grove. Half-widths are metres.
    rx,ry,_=B.REED_POINT
    gx,gy,_=B.GROVE
    cells=((rx-45,ry-26,16,12),(rx-53,ry-14,12,6),(rx-11,ry-3,8,12),
           (rx-24,ry-13,6,5),(rx-21,ry+7,14,9),(gx-18,gy+23,12,14))
    for cx,cy,dx,dy in cells:
        for j in range(round(dx*dy*.44)):
            x=r.uniform(cx-dx,cx+dx)
            y=r.uniform(cy-dy,cy+dy)
            if x>=bank_x(y)-2.3 or x<=B.seam_x(y)+1:continue
            if path_margin(x,y)<1.83 or not yard_clear(x,y,1):continue
            if any(abs((x-a)*c+(y-b)*s)<u and abs((y-b)*c-(x-a)*s)<v for a,b,u,v,s,c in BEDS):continue
            cover=.52+.28*sin(x*.49-y*.43)+.21*cos(x*.96+.44*y)
            if cover<.34:continue
            angle=.94*sin(.31*x+.27*y)
            species=r.choice(('Stubble','Turf','Turf','Turf','Shrub','Shale','Sedge','Straw'))
            if species=='Shrub' and (x>166 or y>-360):species='Stubble'
            span=r.uniform(.53,1.48)
            length=r.randint(4,21) if species not in ('Shrub','Straw') else r.randint(1,5)
            for k in range(length):
                t=r.uniform(-1.,1.)*span
                u=x+t*cos(angle)+r.gauss(0,.29)
                v=y+t*sin(angle)+r.gauss(0,.38)
                if path_margin(u,v)<1.28 or u>=bank_x(v)-.63 or u<B.seam_x(v)+.5:continue
                z=support('A',u,v)
                size=r.uniform(.6,1.41)
                factor={'Shrub':.81,'Turf':.86,'Stubble':1.09,'Shale':.87,'Sedge':.46,'Straw':1.08}[species]
                shoots.plant(r,species,(u,v,z-.023),size,size*factor*(.31+.87*cover),
                             .064 if species in ('Turf','Shrub','Sedge') else 0,angle=r.gauss(angle,.62))


def volunteers(shoots):
    """Drifts of regrowth outside rows and low areas grazed by buffalo.
    Colonies stop at the edge of mud, with a few stray runners beyond."""
    r=Random(SEED_PLOT+497)
    for i,(x,y,hx,hy,s,c) in enumerate(BEDS):
        if i in (9,10):continue
        for j in range(17):
            side=r.choice((-1,1))
            w=r.uniform(-1.12,1.14)
            across=r.uniform(.31,1.63)
            stream=r.gauss(.33,.29)
            if j%3:
                u,v=side*(hx+stream),w*hy
            else:u,v=hx*w,side*(hy+stream)
            growth=r.choice(('Clover','Clover','Turf','Stubble','Turf','Sedge','Straw','Fodder'))
            if j%6==0:growth='Clover'
            if growth=='Fodder' and i in SHORT:growth='Stubble'
            vigour=r.uniform(.56,1.31)
            for l in range(r.randint(5,19)):
                d=r.gauss(0,across)
                uv=r.gauss(0,.38)
                a,b=(u+uv,v+d) if j%3 else (u+d,v+uv)
                xx=x+a*c-b*s
                yy=y+a*s+b*c
                if xx>bank_x(yy)-1.51 or xx<B.seam_x(yy)+2.12 or path_margin(xx,yy)<1.68:continue
                if not yard_clear(xx,yy,1.1) or cross_trail(xx,yy)<.7:continue
                z=support('A',xx,yy)
                if z<W+.18:continue
                size=r.uniform(.52,1.22)*vigour
                if growth=='Fodder':size*=.66
                h=size*r.uniform(.52,1.11)
                var=None
                if growth=='Clover':
                    var=2*r.choice((STAGE[i],STAGE[i],2,3))+r.randrange(2)
                if growth=='Sedge':h*=.63
                shoots.plant(r,growth,(xx,yy,z-.013),size,h,
                             .124 if growth not in ('Straw','Stubble') else 0,
                             variant=var,lean=r.gauss(.04,.21))
    # Green tongues at the outer end of the point. The sparse channels
    # in between are left as hoof-worn bare mud.
    for j in range(94):
        y0=r.uniform(-393,-345)
        d0=r.triangular(1.22,9.,4.)
        h=r.uniform(.8,1.53)
        age=r.choice((0,2,2,3))
        for _ in range(r.randint(7,24)):
            y=r.gauss(y0,.86)
            d=r.gauss(d0,.75)
            if min(abs(y-yy-.32*d-.65*sin(.49*(bank_x(y)-d))) for yy in (-389,-385,-369,-362))<.94:continue
            x,y,z=edge('A',y,d)
            if z<W+.23:continue
            if any(abs((x-a)*c+(y-b)*s)<u and abs((y-b)*c-(x-a)*s)<v for a,b,u,v,s,c in BEDS):continue
            size=r.uniform(.72,1.23)
            shoots.plant(r,'Clover',(x,y,z-.021),size,size*h,.128,variant=age*2+r.randrange(2))


def seedbed(r,index):
    """Young plants in a short row at the high end of a flood basin."""
    g=Patch()
    hue=((.078,.183,.021),(.043,.084,.02),(.147,.189,.026),(.253,.177,.054))[index%4]
    for j in range(11):
        v=(j-5)*.147+r.uniform(-.063,.073)
        x=r.uniform(-.124,.124)
        h=r.uniform(.41,.75)
        c=mul(hue,r.uniform(.42,1.16))
        for k in range(6):
            a=k*2.4+r.uniform(.04,1.51)
            height=r.uniform(.38,1.17)*h
            start=(x+.065*cos(a),v+.081*sin(a),-.085)
            blade(g,start,a,r.uniform(.11,.33),r.uniform(.05,.093),
                  height+.12,height*r.uniform(.12,.68),c,2,r.uniform(-1.4,1.4))
    return g

def basin_rows(shoots):
    """Plant to the evaluated silt crest and allow narrow fallow strips to
    survive. Local Y runs along the long rake marks in the nearest plots."""
    r=Random(SEED_PLOT+152)
    shoots.add('Seedbed',[seedbed(r,i) for i in range(8)])
    for i,(k,x,y,w,d,deg,n) in enumerate(BASINS):
        s,c=sin(radians(deg)),cos(radians(deg))
        count=round(w/.97)
        mix1=r.randrange(3)
        planted=r.uniform(.48,.86)
        for j in range(count):
            grade=r.uniform(.44,1.23)
            if r.random()<.11:continue
            age=(mix1+int(2.71*j/count))%4
            seed=age+r.randrange(2)*4
            for row in range(int(d/1.68)):
                u=w*((j+r.uniform(.41,.59))/count-.5)
                v=-.5*d+1.68*(row+r.uniform(.39,.61))
                u+=.27*sin(v*.41)
                a=x+u*c-v*s
                b=y+v*c+u*s
                height,_,_,_=GROUND['Island_stubble'].ray_cast((a,b,W+6),(0,0,-1),9)
                if not height or height.z<support(k,a,b)+.046:continue
                if not yard_clear(a,b,.74):continue
                density=clamp(.72+.51*sin(.48*u-.13*v)+.23*cos(.59*v))
                if density*planted<r.uniform(.03,.73):continue
                scale=grade*(.55+.74*density)
                shoots.plant(r,'Seedbed',(a,b,height.z-.047),r.uniform(.85,1.19),scale,.092,
                             angle=radians(deg)+r.uniform(-.17,.14),variant=seed)
    # The wilder higher banks between the basins. Nothing on the yards or
    # on the low finger where the egrets rest.
    for _ in range(108):
        y=r.uniform(-498,-258)
        a,b=island_edges('B',y)
        x=r.uniform(a+11,b-6)
        density=r.choice(('Turf','Scrub','Verge','Verge','Sedge'))
        for j in range(10):
            p=x+r.gauss(0,1.35)
            q=y+r.gauss(0,4.23)
            if B.island_inset('B',p,q)<9 or p<306:continue
            if not yard_clear(p,q,3.2):continue
            if q<-484 and p<384:continue
            hit=GROUND['Island_stubble'].ray_cast((p,q,W+6),(0,0,-1),9)[0]
            if hit:continue
            shoots.plant(r,density,(p,q,support('B',p,q)-.064),r.uniform(.39,.96),
                         r.uniform(.34,.68),.059,angle=1.68+r.uniform(-.26,.18))


# Cut banks, flood marks, footpath and landing
# -------------------------------------------------------------------------

# Leading tips of erased banks. Each lobe has its own salt line and one or
# two scallops where the top mat of sedge has been left hanging above the mud.
TOES=((-388.9,4.15,.401,(-.51,.39)),(-379.55,4.26,.468,(-.54,.24)),
      (-370.2,3.86,.528,(-.22,.55)),(-363.5,2.31,.38,(.28,)),(-326.2,3.41,.51,(-.49,.32)))
STALK_PILES=(('A',-389.4,2.78),('A',-385.2,1.85),('A',-379.6,3.31),('A',-367,2.86),
             ('A',-361,2.31),('A',-348,3.39),('A',-308,.76),('A',-283.7,1.32),
             ('B',-346.6,1.53),('B',-380.6,1.12),('I',-252,.83))

def cut_banks(shoots):
    r=Random(SEED_SNAGS)
    mud=Patch()
    root=Patch()
    slip=Patch()
    clay=Random(SEED_SNAGS+701)
    for index,(y0,half,height,gouges) in enumerate(TOES):
        prev=None
        lip=[]
        n=round(half*18)
        for j in range(n+1):
            t=j*2/n-1
            y=y0+t*half
            x=bank_x(y)
            scallop=sum(ease(1-abs(t-q)/.25) for q in gouges)
            depth=.1+.083*sin(y*6)+.072*cos(y*2.97)+r.uniform(-.064,.064)-.22*scallop
            shape=clamp((1-abs(t))*4)
            h=height*shape*(.89+.13*sin(3*y)+.12*cos(9.52*y)+r.uniform(-.1,.1))
            # The active edge flares back out below the overhanging root mat.
            # The flood stain follows a single old river level, cut off
            # locally by low slumps. Chalky on dry flats, dark under the lip.
            mark=max(0,min(.223+.014*sin(y*3.9)+.007*sin(y*8.3),h*.54))
            rime=tint((.224,.138,.075),(.672,.548,.367),clay.random()**.74)
            cross=((-1.8,-.1,SILT),(-1.31,h*.73,SOD),(-.49,h*1.04,SOD),
                   (-.15,h*1.09,(.093,.125,.03)),(depth,h*.94,SOD),
                   (depth-.038,h*.777,(.121,.067,.041)),
                   (depth-.24*scallop-.12,mix(mark,h,.25),(.096,.061,.043)),
                   (depth-.27*scallop-.089,mark,rime),
                   (depth-.23*scallop-.075,mark*(.746+.127*cos(y*3.63)),(.087,.054,.039)),
                   (depth-.05,mark*.24,mul(SILT,.63)),(depth+.16,-.043,SILT),(.46,-.31,SILT))
            row=[mud.pt((x+u,y,W+v+r.uniform(-.021,.021)),mul(c,r.uniform(.64,1.28))) for u,v,c in cross]
            if prev:mud.strip(prev,row)
            prev=row
            lip.append((x+depth,y,W+h,scallop))
            if h>.17 and clay.random()<.73:
                # Blocks cleaved along the natural wetter laminations.
                size=clay.uniform(.045,.126)
                a=x+depth+size*.51
                tint0=tint((.089,.054,.035),SILT,clay.random())
                slip.blob(clay,(a,y,W-.019),size*1.52,size*1.17,
                          size*clay.uniform(.67,1.57),mul(tint0,clay.uniform(.61,1.45)),6)
            for _ in range(r.randint(0,4)):
                u=r.uniform(.03,.56)
                z=max(support('A',x-u,y),W+h-.024)
                scale=r.uniform(.28,.72)
                shoots.plant(r,'Turf',(x-u,y,z),scale*1.23,scale,.098)
            if r.random()<.28:
                shoots.plant(r,'Shale',(x+.25,y,W-.073),r.uniform(.3,1.34),r.uniform(.53,1.85),0)
        # The broken fibres share the same point as the surviving top mat.
        for q in gouges:
            if index==0 and q<0:continue
            anchor=int((q+1)*n/2)
            for _ in range(29):
                x,y,z,_=lip[anchor+r.randint(-3,3)]
                p=(x-r.uniform(.042,.093),y+r.uniform(-.019,.019),z-.043)
                a=(x+r.uniform(.039,.153),y+r.uniform(-.08,.08),z-r.uniform(.058,.148))
                b=(a[0]+r.uniform(-.092,.126),a[1]+r.uniform(-.147,.164),a[2]-r.uniform(.107,.314))
                w=r.uniform(.009,.032)
                colour=tint(BARK,(.409,.271,.125),r.random()*.91)
                root.tube((p,a,b),(w,w*.72,.0025),colour,3)
                if clay.random()<.68:
                    tip=(b[0]+clay.uniform(-.11,.14),b[1]+clay.uniform(-.15,.09),b[2]-clay.uniform(.03,.184))
                    root.tube((a,tip),(.009,.002),mul(colour,1.37),3)
    mud.emit('Undercuts')
    root.emit('Dangling_roots','wood')
    slip.emit('Clay_falls','soil',False)

def lodged_straw(shoots):
    r=Random(SEED_STRAW)
    for k,cy,d in STALK_PILES:
        a=atan2(1,bank_x(cy+.5)-bank_x(cy-.5)) if k=='A' else pi*.5
        for j in range(r.randrange(12,23)):
            x,y,z=edge(k,cy+r.gauss(0,.54),d+r.gauss(0,.24))
            alpha=r.uniform(.62,1.5)
            shoots.plant(r,'Straw',(x,y,z+.007),alpha,alpha*1.26,.009,angle=r.gauss(a,.35))

def strand(shoots):
    cut_banks(shoots)
    lodged_straw(shoots)
    footpath(shoots)
    landing(shoots)
    pasture(shoots)
    flood_landing(shoots)


def landing(shoots):
    """The east corner of A. An eroded diagonal flight, cut straight in the
    soft bank. Tread depth changes with the slope of the village mound."""
    r=Random(SEED_PATH)
    g=Patch()
    for i in range(1,19):
        # Invert the surveyed near-cubic grade to get uneven tread depths.
        h=.075+3.8*i/19
        u=1-h/4
        y0=-312.28-6.82*u
        yc=y0+r.uniform(-.17,.17)
        width=2.7-.6*sin(u*pi)+r.uniform(-.14,.23)
        zs=h+W
        prev=None
        for j in range(10):
            t=j/9
            y=yc+width*(t-.5)
            # Ramp contour endpoints. The riser dies back into the slope.
            a,b=0.,6.4
            for _ in range(12):
                mid=.5*(a+b)
                if support('A',bank_x(y)-mid,y)>zs:b=mid
                else:a=mid
            x=bank_x(y)-a
            fall=ease(min(1-t,t)*5)
            throw=fall*r.uniform(.113,.241)
            top=zs+.058*cos(t*6.25)+r.uniform(-.023,.024)-.12*(1-fall)
            c=tint((.411,.271,.155),(.191,.132,.064),u*.46+.33*r.random())
            row=[g.pt((x+offset,y,top+dz),mul(c,r.uniform(.81,1.21)*f)) for offset,dz,f in
                ((-.36,-.17,.97),(-.067,.021,1.13),(throw-.044,.0,1.05),(throw,-.038,.83),
                 (throw-.034,-.217,.69),(throw+.051,-.38,.75))]
            if prev:g.strip(prev,row)
            prev=row
        for side in (-1,1):
            if r.random()<.23:continue
            y=yc+side*width*r.uniform(.65,1.2)
            x,y,z=edge('A',y,a)
            shoots.plant(r,'Shale',(x,y,z-.025),r.uniform(.73,1.62),r.uniform(.83,1.67),0)
    # Trampled wet apron with a few flood-washed lumps on its shoulders.
    for _ in range(124):
        y=r.uniform(-325,-307)
        if -321<y<-317:continue
        d=r.triangular(-.42,4.5,.79)
        x,y,z=edge('A',y,d)
        if path_margin(x,y)<1.2:continue
        name=r.choice(('Shale','Shale','Sedge','Turf','Straw'))
        size=r.uniform(.48,1.39)
        shoots.plant(r,name,(x,y,z-.032),size,size,.073 if name in ('Sedge','Turf') else 0)
    g.emit('Landing')

def footpath(shoots):
    """Scuffed verge on either side of the 2 m walking route. Earth colour in
    the bank itself makes a continuous path even when grazing at the shore."""
    r=Random(SEED_PATH+1)
    g=Patch()
    for (x0,y0),(x1,y1) in zip(B.EDGE_PATH,B.EDGE_PATH[1:]):
        length=hypot(x1-x0,y1-y0)
        tx=(x1-x0)/length
        ty=(y1-y0)/length
        for side in (1,-1):
            prev=None
            n=int(length*2.65)+1
            for j in range(n+1):
                t=j/n
                d=r.uniform(.87,1.38)+.132*cos(.41*mix(y0,y1,t))
                y=mix(y0,y1,t)+tx*d*side
                x=mix(x0,x1,t)-ty*d*side+passage(y)
                if x<=B.seam_x(y)+.55 or x>=bank_x(y)-.68 or not yard_clear(x,y,.32):
                    prev=None
                    continue
                z=support('A',x,y)
                c=tint(SILT,DUST,r.uniform(.04,.49))
                if cross_trail(x,y)<1.32 or trail(x+ty*.8*side,y-tx*.8*side)<.38:
                    prev=None
                    c=tint(c,BARK,.66)
                ring=[]
                for u,h in ((-.31,-.048),(-.134,.018),(.08,r.uniform(.034,.12)),(.48,-.12)):
                    a,b=x-ty*side*u,y+tx*side*u
                    ring.append(g.pt((a,b,support('A',a,b)+h),mul(c,r.uniform(.71,1.12))))
                if side>0:ring.reverse()
                if prev:g.strip(prev,ring)
                prev=ring
                if r.random()<.32:
                    shoots.plant(r,'Shale',(x,y,z-.038),r.uniform(.32,.76),r.uniform(.34,.87),0)
                if r.random()<.49+.22*sin(1.24*y):
                    name=r.choice(('Turf','Turf','Straw','Sedge'))
                    d=r.uniform(.27,.72)
                    a,b=x-ty*side*d,y+tx*side*d
                    if path_margin(a,b)<1.16 or not yard_clear(a,b,.5):continue
                    size=r.uniform(.43,1.28)
                    shoots.plant(r,name,(a,b,support('A',a,b)),size,size*.85,.06,atan2(ty,tx)+r.uniform(-.4,.47))
    g.emit('Cove_track')

def gleanings(shoots):
    """Stubble, dry chips and weeds on the lane shoulders. Separate loose
    patches in the headland. The cow paths interrupt both soil and turf."""
    r=Random(SEED_PATH+3661)
    for _ in range(221):
        cy=r.uniform(-304,-241)
        k=r.choice((-1,1))
        far=r.triangular(1.24,3.38,1.63)
        vol=r.uniform(.62,1.39)
        kind=r.choices(('Turf','Shale','Flake','Stubble','Straw','Sedge','Scrub'),
                       (4,3,2,4,5,1,1))[0]
        for j in range(r.randint(3,13)):
            y=cy+r.gauss(0,.96)
            t=track(y)
            if not t:continue
            q=r.gauss(far,.28)
            x=t[0]+t[1]*k*q+passage(y)
            if x<B.seam_x(y)+.72 or x>bank_x(y)-1.2 or not yard_clear(x,y,.72):continue
            if path_margin(x,y)<1.08 or cross_trail(x,y)<.92:continue
            angle=k*.19+atan2(-1,track(y-1)[0]-t[0])+r.gauss(0,.29)
            z=support('A',x,y)
            size=r.uniform(.46,1.24)*vol
            if kind=='Scrub':size*=.64
            h=size*r.uniform(.47,1.24)
            shoots.plant(r,kind,(x,y,z-.03),size,h,.066 if kind in ('Sedge','Scrub','Turf') else 0,angle)
    # Stumps and matting collect under cut furrows and in the lee of the
    # palm grove. Keep the path and the apron under the doors exposed.
    for x0,y0,w,d,stubble in (
        (161,-295,3.2,4.9,.63),(151,-300.1,9.,2.,.65),(132.3,-299.4,8.,3.4,.43),
        (174.4,-294.8,6.,7.7,.41),(182.2,-295.1,5.1,6.4,.17),(160.6,-279.,2.,7.4,.21),
        (168.1,-271.2,3.,9.,.53),(160.4,-266.4,3.,7.,.26),(173.2,-252.,4.6,8.,.18),
        (147.7,-335.,10.,2.5,.31),(161.9,-335.8,6.,4.1,.62)):
        for j in range(round(w*d*.72)):
            shade=r.uniform(.68,1.52)
            tx=x0+r.uniform(-w,w)
            ty=y0+r.uniform(-d,d)
            dry=r.random()<stubble
            name=r.choice(('Stubble','Stubble','Straw','Flake','Shale') if dry else
                          ('Turf','Turf','Clover','Clover','Sedge','Scrub','Shrub','Seedbed'))
            for _ in range(r.randint(6,23)):
                x=tx+r.gauss(0,.48)
                y=ty+r.gauss(0,.93)
                if x<=B.seam_x(y)+.72 or x>bank_x(y)-.64 or not yard_clear(x,y,.79):continue
                if path_margin(x,y)<1.39 or cross_trail(x,y)<.8:continue
                if abs(y+301.6)<.96 and not dry:continue
                z=support('A',x,y)
                if z<W+.11:continue
                size=r.uniform(.45,1.16)*shade
                if name in ('Shrub','Scrub'):size*=.62
                h=size*r.uniform(.56,1.23)
                shoots.plant(r,name,(x,y,z-.026),size,h,.062 if not dry else 0,angle=r.gauss(.14,.63))
    # Reaping waste cast to one side where the hands leave the fields.
    for x,y,a in ((160.7,-291,.1),(170.1,-294,-1.13),(174.4,-289.1,.17),
                  (162.2,-280.2,-1.39),(148.5,-299.2,.06),(152.4,-335.8,-.12)):
        for j in range(r.randint(17,33)):
            off=r.uniform(-1.35,1.34)
            u=x+off*cos(a)+r.gauss(0,.32)
            v=y+off*sin(a)+r.gauss(0,.31)
            if path_margin(u,v)<1.23 or cross_trail(u,v)<.66 or not yard_clear(u,v,.75):continue
            z=support('A',u,v)
            shoots.plant(r,'Straw',(u,v,z+.021),r.uniform(.91,1.67),
                         r.uniform(1.3,2.7)*(1-.35*abs(off)),0,r.gauss(a,.36))


def pasture(shoots):
    """Uneven stubble on grazed turf. Low tussocks find the moisture line
    behind the cut, dying back where animals enter the water."""
    r=Random(SEED_PATH+29)
    patches=(('A',-380,13,10,1.15),('A',-369,12,5,.84),('A',-390,7,13,.67),
             ('A',-349,8,4,.68),('A',-289,15,9,.96),('A',-272,12,8,.86),
             ('A',-252,15,6,.7),('B',-368,23,1.36,.47),('I',-251,9,7,.65))
    for k,cy,half,width,h in patches:
        for j in range(int(half*width*19)):
            y=cy+r.uniform(-half,half)
            d=width*r.random()
            if k=='B' and (d<.29 or min(abs(q-y) for _,q,_ in B.ROOST_FEET[:10])<.73):continue
            x,y,z=edge(k,y,d)
            if k=='A' and (x<=B.seam_x(y)+.4 or path_margin(x,y)<1.23):continue
            if z<W-.13:continue
            q=.56+.14*sin(1.33*x+.7*y)+.25*sin(.53*x-.76*y)+.11*cos(y*2.5-x*3.)
            if q<r.uniform(.0,.94):continue
            a=h*r.uniform(.59,1.28)
            name='Turf'
            if d<1.1 and r.random()<.12:name='Straw'
            if r.random()<.024:name='Shale'
            shoots.plant(r,name,(x,y,z-.028),a*1.22,a*(.33+.76*q),.061 if name=='Turf' else 0)


def silt_blisters(r):
    """Sun-dried plates sheared off the steep cut."""
    g=Patch()
    for j in range(r.randint(2,7)):
        s=r.uniform(.076,.237)
        x,y=r.gauss(0,.13),r.gauss(0,.11)
        c=tint((.119,.079,.047),(.275,.169,.095),r.random())
        g.blob(r,(x,y,-.044),s,s*r.uniform(.76,1.64),s*r.uniform(.63,.99),c,6)
    return g

def broken_shelf(shoots):
    """Dry, crumbly shelf under the last yard of A. Exposed clay falls in
    plates and collects on the toe. The lip carries a few stranded root mats."""
    r=Random(SEED_SNAGS+452)
    bank=Patch()
    for j in range(71):
        y=r.uniform(-331.4,-322.8)
        x=166.28+r.gauss(.069,.074)
        z=support('A',x,y)
        if z<W+2.1:continue
        # At the heel of the erosion cut the steep gradient prevents shrubs
        # taking root. The little eruptions of exposed material are irregular.
        strength=.66+.31*sin(1.49*y)+.17*cos(y*4.26)
        scale=strength*r.uniform(.42,1.23)
        if r.random()<.71:
            shoots.plant(r,'Flake',(x,y,z-.061),scale*1.4,scale,0,angle=r.gauss(1.56,.36))
        if z>W+3.74:
            name=r.choices(('Straw','Turf','Stubble','Scrub'),(5,3,3,1))[0]
            shoots.plant(r,name,(x,y,z-.041),scale,scale*1.17,.021 if name!='Straw' else 0,angle=r.gauss(.22,.71))
        # Bed of small clods directly under this point. The walking line
        # between the old yard and the water stays clear.
        for _ in range(r.randint(1,4)):
            u=x+r.uniform(.07,.61)
            v=y+r.gauss(0,.16)
            if path_margin(u,v)<.97:continue
            h=support('A',u,v)
            shoots.plant(r,r.choice(('Flake','Shale','Shale','Straw')),(u,v,h-.058),
                         scale,scale*r.uniform(.7,1.42),0)
    for cy in (-331.3,-330.67,-328.8,-326.44,-325.3,-323.2):
        for j in range(14):
            y=cy+r.gauss(0,.21)
            x=r.uniform(166.24,166.32)
            z=support('A',x,y)
            a=Vector((x-.079,y,z-.023))
            knee=a+Vector((r.uniform(.12,.28),r.gauss(0,.069),r.uniform(-.061,.061)))
            end=knee+Vector((r.uniform(.015,.18),r.gauss(0,.17),-r.uniform(.29,.86)))
            color=tint(BARK,STRAW,r.uniform(.07,.89))
            bank.tube((a,knee,end),(.019,.013,.002),color,3)
            blade(bank,knee,r.uniform(-2.13,2.15),r.uniform(.13,.52),r.uniform(.026,.053),
                  r.uniform(-.08,.28),r.uniform(.3,1.1),color,3)
    bank.emit('Silt_lip','wood')
    # Matting high on either side of the cut tread. At the river, floods
    # spill debris across the toe. Stop short of the entrance and steps.
    for y0,depth,reach,height in ((-329.4,1.08,2.8,1.1),(-321.9,1.66,1.39,.83),
                               (-316.,1.05,1.53,.96),(-310.,2.47,1.92,1.12),
                               (-305.,1.68,3.23,1.08),(-337.,1.45,1.76,1.21)):
        for _ in range(10):
            y1=r.uniform(y0-reach,y0+reach)
            d=r.gauss(depth,.48)
            name=r.choices(('Rush','Scrub','Shrub','Plume','Turf','Straw','Stubble'),
                           (2,6,3,1,3,5,2))[0]
            for k in range(r.randint(3,11)):
                y=r.gauss(y1,.38)
                x,y,z=edge('A',y,r.gauss(d,.37))
                if abs(y-(-319.13+1.24*(bank_x(y)-x)))<1.5 or z<W-.09:continue
                if path_margin(x,y)<1.24 or not yard_clear(x,y,.86):continue
                size=r.uniform(.61,1.21)
                # Fragments and very short regrowth below the steep edge.
                up=size*height*r.uniform(.51,1.33)
                if name=='Rush':up*=.63
                shoots.plant(r,name,(x,y,z-.046),size,up,
                             0 if name in ('Straw','Stubble') else .073,angle=r.gauss(1.47,.54))


def flood_landing(shoots):
    """The mouth of the landing is kept bare. On either side the old cut
    breaks off in plates and knobs. Straw lies against the last recession
    lines, sheltered by isolated patches of surviving roots."""
    r=Random(SEED_PATH+174)
    shoots.add('Flake',[silt_blisters(r) for j in range(7)],'soil',False)
    def worn(y,d):
        x=bank_x(y)-d
        a=path_margin(x,y)
        if a<1.45 or not yard_clear(x,y,.36):return
        if abs(y-(-319.13+1.24*d))<1.58+.16*cos(y*2.6):return
        return x,y,support('A',x,y)
    for j in range(132):
        cy=r.uniform(-336,-303.3)
        d0=r.triangular(.18,5.91,2.2)
        reach=r.uniform(.3,1.24)
        n=r.randint(2,8)
        for k in range(n):
            y=cy+r.uniform(-reach,reach)
            d=d0+r.gauss(0,.2)
            p=worn(y,d)
            if not p:continue
            x,y,z=p
            size=r.uniform(.51,1.53)
            name=r.choice(('Flake','Flake','Shale','Flake','Stubble','Turf','Straw'))
            if z<W+.39 and name=='Stubble':name='Straw'
            shoots.plant(r,name,(x,y,z-.051),size,size*r.uniform(.71,1.45),
                         .051 if name=='Turf' else 0,angle=r.gauss(1.57,.38))
    for cy,diameter in ((-333,3),(-327,2.1),(-323.1,3.2),(-315.1,1.61),(-312.6,1.33),(-304,3.11)):
        for j in range(82):
            y=r.gauss(cy,diameter*.44)
            d=r.triangular(-.22,1.73,.63)
            p=worn(y,d)
            if not p:continue
            name=r.choices(('Straw','Flake','Turf','Rush','Sedge'),(16,4,18,2,17))[0]
            size=r.uniform(.45,1.43)
            factor=r.uniform(.43,1.11)
            shoots.plant(r,name,p,size,size*factor,.09 if name in ('Sedge','Turf','Rush') else 0,
                         angle=r.gauss(1.57,.34))
    # Low, discontinuous clumps rooted in the scoured sides of the landing.
    for cy,d0,radius in ((-332,1.2,1.75),(-324.2,1.83,2.17),(-311.6,2.34,1.74),(-306,4.1,2.51)):
        for j in range(21):
            p=worn(r.gauss(cy,radius*.59),r.gauss(d0,.62))
            if not p:continue
            h=r.uniform(.43,1.09)
            shoots.plant(r,'Shrub',p,h*.92,h,.046)


# Assembly
# -------------------------------------------------------------------------

def check_plan():
    # Report mismatched tallies on an edited survey without blocking assembly.
    spec = ((B.FLOOD_PLOTS, N_FIELDS), (B.SILT_BARS, N_BARS),
            (B.ROOST_FEET, N_TUSSOCK + N_FORK), (PLOTS, N_PLOTS),
            (STANDS, N_REEDS), (CLUMPS, N_SHRUBS), (FRINGES, N_SEDGE),
            (TOES, N_TOES), (CLEARINGS, N_REED_GAPS), (TRACK_BREAKS, N_PATH_GAPS),
            (STALK_PILES, N_STRAW), (SNAPPED_STANDS, N_SNAPS))
    for values, expected in spec:
        if len(values) != expected:
            print('BANKS site count changed', expected, 'to', len(values))
    cuts = sum(len(site[-1]) for site in TOES)
    if cuts != N_LIPS or cuts - 1 != N_ROOTS:
        print('BANKS check the exposed roots at the cut banks')


def build():
    """Build once, inside the world established by base.build_base()."""
    global C,MAT,GROUND
    check_plan()
    GROUND={}
    C=bpy.data.collections.new('BANKS')
    bpy.context.scene.collection.children.link(C)
    MAT=dict(far=material('Far_tilth','far'),soil=material('Levee','soil'),wood=material('Bark','wood'),leaf=material('Fronds','leaves'))
    for k in ('A','B','C','I'):cross_sections(k)

    # Freeze the ground before distributing section-dependent shoots.
    shoots=nursery()
    drowned_fields(shoots)
    reed_beds(shoots)
    islet(shoots)
    second_channel(shoots)
    understory(shoots)
    grove_floor(shoots)
    roost(shoots)
    toe_cover(shoots)
    farms(shoots)
    headlands(shoots)
    grazing(shoots)
    basins(shoots)
    basin_rows(shoots)
    west_reaches(shoots)
    north_reaches(shoots)
    strand(shoots)
    arid_edge(shoots)
    reed_spill(shoots)
    floor_litter()
    silver_reeds(shoots)
    basal_growth(shoots)
    gleanings(shoots)
    volunteers(shoots)
    broken_shelf(shoots)
    fall_line(shoots)
    brush_skirts(shoots)
    roost_fringe(shoots)
    # Keep contact meshes fixed while wind passes through the plants.
    seat_ground(shoots)
    launch_windows(shoots)
    GROUND.clear()
    shoots.finish()
