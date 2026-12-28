"""JADE | 70 kg left-handed court machine. TEAL controls from base, no handlers.
The dimensions below are shop dimensions (millimetres). Every part is batched
in the pivot frame in which it was made. Keep all boot parts under LegL / LegR.
"""
import math
from math import sin, cos, pi, radians, sqrt, atan2
import os, random
import bpy
from mathutils import Vector as V, Quaternion as Q
import base as B

T = B.TEAL
X, Y, Z = B.X, B.Y, B.Z
SEED = 58078
QUILLS = 6
BARS = 4
WAIST_LINKS = (                     # end, lower saddle, upper socket, sleeve & rod lengths, radius
    ('Rear', (-29,64,100),(-38,64,-142),111,116,12.3),
    ('Front',( 28,29,104),( 33,42,-142),100,101,12.3),
)                                 # two on each side
ANKLE_LINKS = (                    # label, side, sleeve & rod lengths
    ('A',-1,102,111),
    ('B', 1,102,102),
)
TREADS = 12
HEEL_SCREWS = 4                  # per boot
VENTS = 5                        # shutters in each lower leg
STAIN_CUTS = 3
RELIEF_RIBS = 6
CABLE_RATE = 168                   # story samples per second
LOOM_REPAIR_TIES = 4
LACE_PITCH = 6.0
KICK_STOP = ((208,0),(210,4),(213,15),(216,45),(218,58),(220,51),(222,23),(224,0))
LEGS = (('L', 1), ('R', -1))
TAU = pi*2
CHEST = V(B.CHEST_SIZE[T])*1000
PELVIS = V(B.PELVIS_SIZE[T])*1000
BOOT = V(B.BOOT_SIZE[T])*1000
THIGH = B.THIGH[T]*1000
SHIN = B.SHIN[T]*1000
AX = -B.ANKLE_BACK*1000
AZ = B.ANKLE[T]*1000
HIP = B.HIP[T]*1000
NECK_Z = B.NECK[T][2]*1000
SPINDLE = B.SHOULDER[T][2]*1000
M = {}

def rgba(h):
    def lin(x):
        x = int(x,16)/255
        return x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4
    return tuple(lin(h[i:i+2]) for i in (0,2,4))+(1.,)

def finish_maps():
    # CC0 scanned scratches supplied via the library receipt. A linear mask,
    # 0.45 m per copy. Place procedural scrapes in object space.
    global SCORES, DUST
    SCORES=DUST=None
    if os.environ.get('C2V_ASSETS_ALLOWED')=='1':
        import assets
        try:path=assets.path('acg_surfaceimperfections014','opacity')
        except (KeyError,FileNotFoundError):path=None
        if path and os.path.isfile(path):
            # CC0, ambientCG. Use only the uncoloured residue mask.
            DUST=bpy.data.images.load(path,check_existing=False)
            DUST.colorspace_settings.name='Non-Color'
            DUST.name='JADE_Residue'
    receipt=os.path.join(os.environ['FILM_ROOT'], 'assets/supply/JADE.json')
    if os.path.isfile(receipt) and os.environ.get('C2V_ASSETS_ALLOWED')=='1':
        import assets, supplied
        def get_mask(name):
            image=bpy.data.images.load(assets.path(name,'opacity'),check_existing=False)
            image.colorspace_settings.name='Non-Color'
            image.name='JADE_Hairlines'
            return image
        SCORES=supplied.take('JADE',get_mask,lambda:None)

def coated(name,h,rough,metal,wear=0):
    """Paint lacquer, broken primer, burnished substrate or the base material.
    Wear field is painted onto the manufactured profiles, in part-local space.
    """
    mat = bpy.data.materials.new('JADE_'+name)
    mat.diffuse_color = rgba(h)
    mat.use_nodes=True
    M[name]=mat
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.location=(1420,240)
    nt.nodes.get('Material Output').location=(1730,240)
    p.inputs['Base Color'].default_value=rgba(h)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal

    def node(kind,x,y,label):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        n.label=label
        return n
    def put(n,i,value):
        if isinstance(value,(int,float,tuple)):n.inputs[i].default_value=value
        else:nt.links.new(value,n.inputs[i])
    def ramp(f,x,y,rows,label):
        n=node('ValToRGB',x,y,label)
        put(n,0,f)
        a=n.color_ramp
        a.elements.remove(a.elements[1])
        for i,(t,vv) in enumerate(rows):
            e=a.elements.new(t) if i else a.elements[0]
            e.position=t
            e.color=rgba(vv) if isinstance(vv,str) else vv
        return n.outputs[0]
    def scale(a,s,x,y,c=0.,label=''):
        n=node('Math',x,y,label)
        n.operation='MULTIPLY_ADD'
        put(n,0,a);put(n,1,s);put(n,2,c)
        return n.outputs[0]
    def blend(f,a,b,x,y,label='',mode='MIX'):
        n=node('MixRGB',x,y,label)
        n.blend_type=mode
        put(n,0,f);put(n,1,a);put(n,2,b)
        return n.outputs[0]
    def remap(a,lo,hi,r0,r1,x,y,label):
        n=node('MapRange',x,y,label)
        for i,f in enumerate((a,lo,hi,r0,r1)):put(n,i,f)
        return n.outputs[0]
    def tint(gain):
        c=rgba(h)[:3]
        # Haze on old clearcoat whitens the high spots while the colour stays in recesses.
        veiling=.11 if wear else .024
        grey=sum(c)/3
        return tuple(min(.96,((1-veiling)*x+veiling*grey)*gain) for x in c)+(1.,)

    blank=node('Attribute',-2250,400,'Coordinates before bending at the instep')
    blank.attribute_name='JADE_stock'
    uv=blank.outputs['Vector']
    off=node('ObjectInfo',-2250,0,'Fixed per part').outputs['Random']
    shift=node('VectorMath',-2010,410,'')
    shift.operation='ADD'
    put(shift,0,uv);put(shift,1,off)
    pos=shift.outputs[0]
    def noise(sc,d,y,label,detail=.64):
        n=node('TexNoise',-1730,y,label)
        put(n,'Vector',pos);put(n,'Scale',sc)
        put(n,'Detail',d);put(n,'Roughness',detail)
        return n.outputs[0]
    gum=name in ('gum','buff','rubber')
    shiny=name in ('chrome','nickel','bronze','case','iron','copper','temper')
    hard=name in ('jade','tide','lagoon','petrol','navy')
    gross=noise(21 if wear else 29,5,610,'Fading')
    fine=noise(117 if not gum else 73,4,255,'Pitting',.69)
    grain=noise(685 if not gum else 412,2,-100,'Mill scale',.61)
    if SCORES and (shiny or wear):
        z=node('VectorMath',-1750,-490,'450 mm tile')
        z.operation='SCALE'
        put(z,0,pos);put(z,'Scale',1/.45)
        tex=node('TexImage',-1490,-520,'Hairline scores')
        tex.image=SCORES
        tex.projection='BOX'
        tex.projection_blend=.24
        put(tex,0,z.outputs[0])
        scrape=remap(tex.outputs[0],.075,.52,0.,1.,-1160,-545,'Scraped')
    else:
        vec=node('VectorMath',-1740,-490,'Dragged along the board')
        vec.operation='MULTIPLY'
        put(vec,0,pos);put(vec,1,(3.,31.,29.))
        n=node('TexNoise',-1490,-500,'Scoring')
        put(n,'Vector',vec.outputs[0]);put(n,'Scale',27.);put(n,'Detail',2.)
        scrape=remap(n.outputs[0],.58,.75,0.,.7,-1160,-535,'Scored')
    patina=blend(.35,gross,fine,-1390,460,'Undercoat')
    color=ramp(patina,-1100,660,[(.24,tint(.49)),(.51,tint(.985)),(.74,tint(1.44))],'Rub and bleach')
    polished=name=='chrome'
    high,low=(.235,.07) if polished else (rough+.177 if not hard else rough+.135,min(.85,max(.134,rough-.177)))
    rms=remap(patina,.3,.69,high,low,-1100,370,'Broken gloss')
    rms=scale(scrape,.195 if shiny and not polished else .105,-670,-330,rms,'Dry hairlines')
    micro=scale(scrape,-.42,-940,-550,grain,'Score depth')
    relief=scale(micro,.32,-450,-570,fine,'Grain')
    if DUST:
        tc=node('VectorMath',-1740,1170,'650 mm field')
        tc.operation='SCALE'
        put(tc,0,pos);put(tc,'Scale',1/.65)
        grit=node('TexImage',-1500,1250,'Dried residue')
        grit.image=DUST
        grit.projection='BOX'
        grit.projection_blend=.21
        put(grit,0,tc.outputs[0])
        powder=grit.outputs['Color']
    else:powder=grain
    load=node('Attribute',-1290,1660,'Below the waist')
    load.attribute_name='JADE_road'
    rescale=node('Math',-961,1570,'Keep the highest panels quiet')
    rescale.operation='MULTIPLY'
    put(rescale,0,load.outputs['Fac']);put(rescale,1,powder)
    powder=rescale.outputs[0]
    trap=node('Attribute',-1220,1300,'Dirt trap')
    trap.attribute_name='JADE_socket'
    cavity=scale(trap.outputs['Fac'],.92,-976,1270,powder,'Accumulation')
    film=remap(cavity,.23,.91,.0,.64 if not gum else .69,-721,1270,'Staining')
    rms=scale(powder,.054 if polished else .132 if shiny else .127,-565,935,rms,'Powder')
    rms=scale(film,-.12,-330,958,rms,'Oily seams')
    relief=scale(powder,.43 if not shiny else .25,1,-737,relief,'Specks')
    if name=='bronze':
        field=node('Attribute',-795,130,'Impact on ring')
        field.attribute_name='JADE_edge'
        cut=scale(field.outputs['Fac'],.29,-472,147,fine,'Bruising')
        transfer=remap(cut,.72,.86,.0,1.,-182,149,'Flattened rim')
        basal=ramp(cut,-256,394,[(.72,'512B1B'),(.81,'854624'),(.88,'F3BD72'),
                   (.91,'D1AB78'),(.97,'D8C292')],'Tarnish and exposed brass')
        color=blend(transfer,color,basal,110,579,'Fretting')
        rms=scale(transfer,.16,128,177,rms,'Scratches')
    if name=='chrome':
        # Drawn tubing. The film of lubricant is polished away on the stroke.
        line=node('VectorMath',-1880,-1100,'Axial wipe')
        line.operation='MULTIPLY'
        put(line,0,pos);put(line,1,(2.4,2.4,.074))
        grain2=node('TexNoise',-1565,-1110,'Plating')
        put(grain2,0,line.outputs[0])
        put(grain2,'Scale',232.)
        put(grain2,'Detail',2.)
        haze=remap(grain2.outputs['Fac'],.29,.69,-.026,.046,-1070,-1120,'Scraped polish')
        rms=scale(haze,1.,115,-291,rms,'Unbuffed grooves')
        relief=scale(haze,1.73,170,-1105,relief,'Axial scoring')
    if gum:
        # Court dirt is pressed into the sidewall below the bumper strip.
        xyz=node('SeparateXYZ',-1360,-870,'Height on moulded sidewall')
        put(xyz,0,uv)
        crust=blend(.53,patina,fine,-1090,-1260,'Packed grain')
        t=scale(xyz.outputs['Z'],-15.,-1070,-806,crust,'Caked grime')
        dust=remap(t,.155,.53,.015,.66,-805,-806,'Powdered rubber')
        color=blend(dust,color,rgba('432F22'),-344,561,'Abraded sidewall')
        rms=scale(dust,-.13,60,-93,rms,'Burnished gum')
        # Chalk gathers inside the mould flash. Small tears expose pale
        # fresh rubber along the dark base where the ridges meet the floor.
        flake=scale(grain,.36,-635,-1060,fine,'Torn surface')
        crumbs=remap(flake,.784,.917,.0,.69,-300,-1020,'Fresh wear')
        color=blend(crumbs,color,rgba('CBAB7E'),-26,725,'Broken crust')
        relief=scale(crumbs,-1.38,164,-888,relief,'Little cuts')
    if wear:
        field=node('Attribute',-1400,20,'Rolled edge')
        field.attribute_name='JADE_edge'
        # Scratches lift lacquer preferentially from lips and corners.
        mix=blend(.41,fine,gross,-1110,90,'Patchy adhesion')
        field1=scale(field.outputs['Fac'],.154*wear,-829,78,mix,'Knocks')
        edge=scale(scrape,.084,-640,30,field1,'Scored edge')
        spots=remap(powder,.23,.76,-.018,.077,-894,893,'Pocked')
        chipped=scale(spots,1.,-582,255,edge,'Sheared paint')
        window=remap(chipped,.625,.676,0.,1.,-433,143,'Bare patches')
        primer=ramp(chipped,-412,663,[(.61,'465659'),(.657,'514338'),(.696,'805133'),(.703,'716455'),
                             (.747,'A6A398'),(.789,'C3C7BD'),(.832,'8A9596')],'Oxide, primer, polished edge')
        color=blend(window,color,primer,60,526,'Loss')
        metallic=remap(chipped,.685,.733,metal,.82,0,171,'Cut to metal')
        put(p,'Metallic',metallic)
        cutrough=ramp(chipped,10,-135,[(.57,(.41,)*4),(.684,(.63,)*4),(.736,(.34,)*4),(.84,(.24,)*4)],'Flaked surface')
        rms=blend(window,rms,cutrough,359,-135,'')
        relief=scale(window,-.96,366,-517,relief,'Paint depth')
        # Leave a harder, clearer reflection on the crowns of the castings,
        # diffused again towards the lip where the topcoat is scuffed.
        coat=.075 if name=='cowl' else .42 if hard else .17
        cover=scale(window,-coat,624,-722,coat)
        put(p,'Coat Weight',cover)
        if hard:
            gloss=remap(patina,.29,.669,.436,.106,313,-1160,'Residual gloss')
            faded=scale(film,.31,562,-1184,gloss,'Greasy edges')
            put(p,'Coat Roughness',scale(powder,.128,788,-1089,faded,'Oxidised lacquer'))
        else:
            put(p,'Coat Roughness',.47 if name=='cowl' else .30)
    color=blend(scale(scrape,.25 if wear else .17,600,760),color,rgba('8F948A') if shiny else tint(1.55),890,499,'Abrasion')
    if wear or shiny:
        # Parts were replaced at different times. Per-island tint is
        # stable on the stock topology as the mechanism folds.
        batch=node('NewGeometry',-1490,1960,'Different batches').outputs['Random Per Island']
        value=remap(batch,0.,1.,.82,1.16,-1195,1960,'Exposure to sun')
        color=blend(1.,color,value,928,811,'Fading by panel','MULTIPLY')
        rms=scale(batch,.052,500,-388,rms,'Age')
    color=blend(film,color,rgba('241D18') if not gum else rgba('392715'),1162,510,'Ground in dirt')
    put(p,'Base Color',color)
    put(p,'Roughness',rms)
    bump=node('Bump',1000,-227,'Scored clearcoat' if wear else 'Surface tooth')
    put(bump,'Height',relief)
    put(bump,'Strength',.65 if wear else .54)
    put(bump,'Distance',.00028 if wear or gum else .000047 if polished else .000093)
    put(p,'Normal',bump.outputs[0])
    return mat

def materials():
    M.clear()
    finish_maps()
    teal,blue,cream,iron,_=B.PALETTE[T]
    coated('lagoon',teal,.328,.20,.86)
    coated('jade','349F8F',.336,.17,1.16)
    coated('tide','60B6A6',.357,.22,1.02)
    coated('petrol',blue,.342,.27,.94)
    coated('cowl',blue,.566,.16,.87)  # weathered top edges catch the skylight
    coated('navy','224358',.41,.26,.78)
    coated('ivory',cream,.46,.09,.93)
    coated('chalk','DBD5BD',.50,.08,.95)
    coated('black','202429',.59,.05)
    coated('iron',iron,.35,.72)
    coated('case','64737A',.32,.73)
    coated('temper','B3A893',.24,.8)
    coated('nickel','C7C3B8',.235,.83)
    coated('chrome','DADDD8',.178,.89)
    coated('bronze','C57C41',.31,.69)
    coated('copper','8F522B',.42,.68)
    coated('primer','784331',.62,.18)
    coated('ocher','E9A74B',.45,.22)
    coated('gum','BC8855',.59,.02)
    coated('rubber','705039',.70,.01)
    coated('buff','D4B98F',.62,.02)
    coated('vinyl','283338',.43,.06)
    coated('slate','485558',.50,.13)

def empty(name,parent,position=(0,0,0)):
    obj=bpy.data.objects.new('JADE_'+name,None)
    COL.objects.link(obj)
    obj.empty_display_type='PLAIN_AXES'
    obj.empty_display_size=.01
    if isinstance(parent,str):B.attach(obj,T,parent)
    else:obj.parent=parent
    obj.location=V(position)*.001
    return obj

def v(p):
    return V(p) if not isinstance(p,V) else p

def proj(x,y,d,k): # planar coordinates, depth. k is the positive axis normal
    return (x,y,d) if k==2 else ((x,d,y) if k==1 else (d,x,y))

class Part:
    """One moving part, any number of sections, profiles and materials."""
    def __init__(self,name,parent):
        self.name='JADE_'+name
        self.parent=parent
        self.v=[]; self.f=[]; self.mi=[]; self.sm=[]; self.w=[]
        self.slot={}
    def points(self,loop,age=0.):
        start=len(self.v)
        self.v.extend([(x*.001,y*.001,z*.001) for x,y,z in loop])
        self.w.extend(age if isinstance(age,list) else [age]*(len(self.v)-start))
        return list(range(start,len(self.v)))
    def face(self,f,mat,smooth=True):
        self.f.append(f)
        self.mi.append(self.slot.setdefault(mat,len(self.slot)))
        self.sm.append(smooth)
    def connect(self,a,b,m,smooth=True):
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m,smooth)
    def skin(self,loops,m,age=0.,caps=True,smooth=True,flip=False,closed=False):
        last=None
        for i,loop in enumerate(loops):
            ids=self.points(loop,age[i] if isinstance(age,(list,tuple)) else age)
            if flip:ids.reverse()
            if last is None:first=ids
            else:self.connect(last,ids,m[i-1] if isinstance(m,(list,tuple)) else m,smooth)
            last=ids
        if closed:self.connect(last,first,m[-1] if isinstance(m,(list,tuple)) else m,smooth)
        elif caps:
            self.face(first[::-1],m[0] if isinstance(m,(list,tuple)) else m,False)
            self.face(last,m[-1] if isinstance(m,(list,tuple)) else m,False)
    def revolve(self,org,axis,profile,m,n=28,closed=False,smooth=True,phase=0.):
        """(height,radius[,wear]) pairs in section order, starting at the foot."""
        a=v(axis).normalized()
        u=(Y if abs(a.y)<.7 else X).cross(a).normalized()
        b=a.cross(u)
        ring=[cos(i*TAU/n+phase)*u+sin(i*TAU/n+phase)*b for i in range(n)]
        loops=[]; age=[]
        for z,r,*w in profile:
            c=v(org)+a*z
            loops.append([c+d*r for d in ring])
            age.append(w[0] if w else .05)
        self.skin(loops,m,age,smooth=smooth,closed=closed)
    def pin(self,p,q,r,m,b=.6,n=24,r2=None):
        a=v(q)-v(p); L=a.length
        if r2 is None:r2=r
        b=min(b,.47*L,.38*r,.38*r2)
        pr=[(0,r-b,.6),(b,r,1),(L-b,r2,.94),(L,r2-b,.54)] if b else [(0,r),(L,r2)]
        if b and L>10*b and L>16:
            t=min(3*b,4.)/L
            pr[2:2]=[(L*t,r+t*(r2-r),.14),(L*(1-t),r2+t*(r-r2),.22)]
        self.revolve(p,a,pr,m,n,smooth=n>9)
    def washer(self,p,axis,r,inner,h,m,b=.5,n=28):
        b=min(b,h*.44,(r-inner)*.45)
        self.revolve(p,axis,[(0,r-b,.2),(b,r,.8),(h-b,r,1),(h,r-b,.96),
                              (h,inner+b,.65),(h-b,inner,.3),(b,inner),(0,inner+b)],m,n,closed=True)
    def ball(self,c,r,m,n=20,lat=12):
        self.revolve(c,Z,[(r*sin(i*pi/lat),r*cos(i*pi/lat)) for i in range(-lat//2+1,lat//2)],m,n)
    def panel(self,poly,k,d,e,m,b=1.6,rr=3.,age=1.,cut=None,knocks=()):
        """Cut a convex polygonal die with eased corners and rolled margins."""
        p=[V(a) for a in poly]
        if sum(a.x*c.y-c.x*a.y for a,c in zip(p,p[1:]+p[:1]))<0:p.reverse()
        lo,hi=sorted((d,e))
        b=min(b,(hi-lo)*.46)
        if cut is None:cut=V((0.,0.))
        else:cut=V(cut)
        rr=max(b*1.35,rr)
        corners=[]
        for i,j in enumerate(p):
            f=(j-p[i-1]).normalized(); g=(p[(i+1)%len(p)]-j).normalized()
            u=V((f.y,-f.x)); w=V((g.y,-g.x))
            ang=atan2(u.x*w.y-u.y*w.x,u.dot(w))
            bis=(u+w)/(1+u.dot(w))
            radius=min(rr, .42*min((p[i-1]-j).length,(p[(i+1)%len(p)]-j).length)/max(.01,abs(math.tan(ang/2))))
            if abs(ang)<.005:
                corners.append((j-u*rr,rr,u,bis,False))
                continue
            if ang<0:radius=-radius
            origin=j-bis*radius
            count=3 if radius>3.2 else 2
            for l in range(count+1):
                t=ang*l/count
                corners.append((origin,radius,V((u.x*cos(t)-u.y*sin(t),u.x*sin(t)+u.y*cos(t))),bis,l not in (0,count)))
        lip=min(2.6*b,(hi-lo)*.485)
        sections=[(lo,b,.24),(lo+.29*b,.29*b,1.),(lo+b,0,.71),
                  (lo+lip,0,.09),(hi-lip,0,.09),(hi-b,0,.71),
                  (hi-.29*b,.29*b,1.),(hi,b,.24)]
        # A little of the scuffed edge spills onto the flat face of the
        # larger castings. A separate loop keeps it out of the panel centre.
        if b>1.72 and rr>b+1 and min(abs(c[1]) for c in corners)>b+.9:
            inset=min(rr*.94,b+3.0,min(abs(c[1]) for c in corners)*.98)
            sections[0]=(lo,b,.64)
            sections[-1]=(hi,b,.64)
            sections=[(lo,inset,.09)]+sections+[(hi,inset,.09)]
        if b<=.01:sections=[(lo,0,.08),(hi,0,.08)]
        loops=[]; wear=[]
        for z,w,a in sections:
            loop=[]
            for c,r,n,bis,isround in corners:
                a0=min(w,.82*r) if r>0 else w
                u=c+n*(r-a0)-bis*(w-a0)+cut*((z-lo)/(hi-lo))
                loop.append(proj(u.x,u.y,z,k))
            loops.append(loop)
            wear.append([age*max(a,.82 if corner else 0) for _,_,_,_,corner in corners])
        if knocks:loops,wear=scar_edge(loops,wear,knocks,k,b)
        self.skin(loops,m,wear,flip=k==1)
    def box(self,c,d,m,b=1.4,r=2.,k=2,age=1):
        a,h=v(c),v(d)*.5
        i,j=((1,2),(0,2),(0,1))[k]
        self.panel([(a[i]+u*h[i],a[j]+w*h[j]) for u,w in ((-1,-1),(1,-1),(1,1),(-1,1))],
                   k,a[k]-h[k],a[k]+h[k],m,b,r,age)
    def hose(self,path,r,m,n=10,res=5):
        p=[v(t) for t in path]
        pts=[]
        for i in range(len(p)-1):
            a,b,c,d=p[max(0,i-1)],p[i],p[i+1],p[min(i+2,len(p)-1)]
            for j in range(res):
                t=j/res
                pts.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
        pts.append(p[-1])
        loops=[];last=None
        for i,c in enumerate(pts):
            axis=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if last is None:u=axis.orthogonal().normalized()
            else:u=(u-axis*u.dot(axis)).normalized()
            b=axis.cross(u)
            loops.append([c+r*(u*cos(j*TAU/n)+b*sin(j*TAU/n)) for j in range(n)])
            last=c
        self.skin(loops,m)
        return pts
    def bolt(self,p,axis,r=4.,m='nickel',chipped=False):
        """A retaining screw in a flared dark seat with a recessed hex socket."""
        p=v(p); a=v(axis).normalized()
        self.revolve(p,a,[(-.20*r,1.5*r),(.02*r,1.5*r),(.12*r,1.24*r),(.12*r,.99*r),
                         (.035*r,.97*r)],['black','primer' if chipped else 'iron','case','black'],14)
        self.revolve(p,a,[(0,r),(.22*r,r),(.34*r,.83*r),(.34*r,.5*r),(.29*r,.43*r)],m,14)
        self.pin(p+a*(r*.30),p+a*(r*.345),r*.48,'black',0,n=6)
        if chipped:spall(self,p,a,r)
    def tie(self,first,second,axis,rad1,rad2,width,m='case',gauge=.9):
        """Pressed channel wraps an unequal pair of cables, buckle on the high side."""
        axis=v(axis).normalized()
        c=v(first).lerp(v(second),.5)
        along=v(second)-v(first)
        along-=axis*along.dot(axis)
        u=along.normalized()
        w=axis.cross(u)
        distance=along.length*.5
        # Cross-section around the larger and smaller jackets.
        rings=[]
        e=width*.5
        for h,b in ((-e,0),(-e+.45,gauge),(e-.45,gauge),(e,0),(e-.5,-.32),(-e+.5,-.32)):
            row=[]
            for j,sg in ((0,1),(1,-1)):
                for k in range(9):
                    t=(k/8-.5+j)*pi
                    r=(rad1 if sg<0 else rad2)+b
                    row.append(c+h*axis+u*(sg*distance+r*cos(t))+w*r*sin(t))
            rings.append(row)
        self.skin(rings,m,closed=True)
        top=c+w*(rad1+.28) if w.z>0 else c-w*(rad1+.28)
        self.pin(top-axis*e,top+axis*e,1.29,'iron',.25,n=8)

    def inset_screw(self,p,axis,r=5,m='nickel',depth=1.6,angle=.32):
        """Retained socket screw inside a recessed, shouldered counterbore."""
        d=v(axis).normalized()
        org=v(p)
        self.revolve(org,d,[(-depth,1.48*r),(.16,1.48*r),(.45,1.28*r),
                        (.50,1.09*r),(.22,1.05*r),(.08,1.05*r),(.08,.96*r)],
                     ['iron','case','black','black','iron','black'],n=24)
        h=.43*r
        self.revolve(org,d,[(0,.96*r),(h-.58,.96*r),(h-.13,.88*r),
                     (h,.8*r),(h,.57*r),(h-.19,.53*r),(h-.35,.49*r)],m,n=24)
        self.revolve(org,d,[(h-.38,.56*r),(h-.02,.52*r),(h-.04,.425*r),(.32,.425*r)],
                     ['case',m,'black'],n=6,smooth=False,phase=angle)
        self.pin(org+d*(h-.36),org+d*(h-.28),.43*r,'black',0,6)

    def shoulder_relief(self):
        # The clamp arm folds across +X during the drop. Recess only the front
        # quadrant of the fixed right socket. The rear arc still meets the bridge.
        def fair(x,y,z):
            a,b,c=x*1000,-y*1000,z*1000
            if b<111 or a<-34:return (x,y,z)
            # Face the outboard flank off on a single plane just ahead
            # of the pivot. Ease the join at the rear of the bearing.
            k=.542*(a+29)
            recess=(.5*(k+sqrt(k*k+8.0)))*B.ramp(a,-34,-23)
            amount=recess*max(0.,(b-111)/99)
            return (x,y+amount*.001,z)
        self.v=[fair(*pt) for pt in self.v]
    def finish(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for mat in self.slot:mesh.materials.append(M[mat])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',self.sm)
        # Don't smear corner wear across the flat faces of the casting.
        gain=(1.32 if '.Shoe' in self.name or '.Shin' in self.name else
              (1.18 if 'LegL' in self.name else (1.04 if 'LegR' in self.name else .90)))
        ages=[self.w[i]*gain if smooth else .0 for face,smooth in zip(self.f,self.sm) for i in face]
        mesh.attributes.new('JADE_edge','FLOAT','CORNER').data.foreach_set('value',ages)
        # Rest-space metric positions follow the tread into the skid.
        import numpy as np
        mesh.attributes.new('JADE_stock','FLOAT_VECTOR','POINT').data.foreach_set(
            'vector',np.asarray(self.v,dtype=np.float32).ravel())
        level=(1.03 if 'Leg' in self.name else .87 if 'Pelvic' in self.name else
               .74 if 'Belt' in self.name or 'Dorsal' in self.name else .60)
        mesh.attributes.new('JADE_road','FLOAT','POINT').data.foreach_set(
            'value',np.full(len(self.v),level,dtype=np.float32))
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        COL.objects.link(obj)
        if isinstance(self.parent,str):B.attach(obj,T,self.parent)
        else:obj.parent=self.parent
        return obj

def spall(p,c,d,r):
    """Interrupted crescent of powder coat flaked off a service screw.
    Rust in the break and a narrow polished trace nearest the washer.
    """
    u=d.orthogonal().normalized(); v=d.cross(u)
    rng=random.Random(SEED+round(c.dot(V((1,2,7)))))
    for j,arc in enumerate((2.14,.76)):
        a0=rng.uniform(-1.2,1.2)+j*pi
        prev=None
        steps=22 if j==0 else 10
        height=rng.uniform(.38,.55) if not j else .24
        for i in range(steps+1):
            t=i/steps
            a=a0+arc*t
            vec=(u*cos(a)+v*sin(a))*r
            dr=(sin(t*pi)**.6*height)*rng.uniform(.43,1.19)
            row=p.points([c+d*.085+vec*w for w in (1.465,1.54+.35*dr,1.55+dr)])
            if prev:
                p.face([prev[0],prev[1],row[1],row[0]],'nickel' if i in (6,7,17) else 'case',False)
                p.face([prev[1],prev[2],row[2],row[1]],'primer' if i%5 else 'iron',False)
            prev=row

def scar_edge(loops,wear,knocks,k,b):
    """Bruise the rolled lip locally. (x,y,half-length,depth) in die coordinates.
    A dent pushes the lip in and removes enamel at its exposed shoulders.
    The inner flat is unchanged so it can still seat against its gasket.
    """
    n=len(loops)
    middle=loops[n//2]
    i0,i1=((1,2),(0,2),(0,1))[k]
    edges={}
    for j,p in enumerate(middle):
        a=V((p[i0],p[i1]))
        r=middle[(j+1)%len(middle)]
        d=V((r[i0],r[i1]))-a
        if d.length<9:continue
        edges[j]=(a,d)
    hits={}
    for x,y,w,damage in knocks:
        pt=V((x,y))
        vals=[]
        for j,(a,d) in edges.items():
            if d.length<=2.2*w:continue
            limit=w/d.length+.035
            u=min(1-limit,max(limit,(pt-a).dot(d)/d.length_squared))
            vals.append(((a+d*u-pt).length,j,u))
        if not vals:continue
        dist,j,u=min(vals)
        if dist>9 or j in hits:continue
        d=edges[j][1].normalized()
        normal=V(proj(-d.y,d.x,0,k))
        hits[j]=(u,w/edges[j][1].length,damage,normal)
    if not hits:return loops,wear
    output=[]; chipped=[]
    shape=((-1,0),(-.69,.07),(-.57,.21),(-.29,.51),(-.2,.83),
           (.06,1.),(.19,.68),(.38,.79),(.65,.16),(.78,.14),(1.,0))
    for r,row in enumerate(loops):
        co=[];age=[]
        f=abs(r/(n-1)-.5)*2
        gain=(1-f**8)*(.23+.97*f)
        for j,p in enumerate(row):
            co.append(p);age.append(wear[r][j])
            if j not in hits:continue
            t,w,depth,v=hits[j]
            for a,h in shape:
                c=V(p).lerp(V(row[(j+1)%len(row)]),t+w*(a+.065*gain))
                co.append(c+v*min(depth,.67*b)*h*gain)
                age.append(wear[r][j]+gain*1.34*h)
        output.append(co);chipped.append(age)
    return output,chipped

def residue():
    """Bake a 6 mm dirt-trap mask once in the rigid part, with no render-time
    ray node. Short blind grooves keep old oil even after exposed flats wear.
    Do not project muck across joints that move relative to each other.
    """
    from mathutils.bvhtree import BVHTree
    import numpy as np
    groups={}
    for obj in COL.objects:
        if obj.type!='MESH':continue
        frame=obj if obj.constraints else obj.parent
        groups.setdefault(frame,[]).append(obj.data)
    for group in groups.values():
        pool=[]; faces=[]
        for me in group:
            base=len(pool)
            a=np.empty((len(me.vertices),3),dtype=np.float32)
            me.vertices.foreach_get('co',a.ravel())
            pool.extend(a.tolist())
            tri=np.empty((len(me.loop_triangles),3),dtype=np.int32)
            me.loop_triangles.foreach_get('vertices',tri.ravel())
            faces.extend((tri+base).tolist())
        tree=BVHTree.FromPolygons(pool,faces,all_triangles=True)
        for me in group:
            coeff=[]
            for vert in me.vertices:
                n=vert.normal
                start=vert.co+n*.0001
                u=n.orthogonal().normalized()
                v=n.cross(u)
                center=n*.28
                c=0.
                for d in (center+u,center-u,center+v,center-v):
                    dist=tree.ray_cast(start,d,.006)[3]
                    if dist is not None:c+=(1-dist/.006)
                coeff.append(c*.25)
            me.attributes.new('JADE_socket','FLOAT','POINT').data.foreach_set('value',coeff)

def scar(p,origin,along,across,length,width,m='primer',seed=0):
    rng=random.Random(seed+SEED)
    pts=[]
    for i in range(11):
        t=i/10
        w=sin(.15+t*2.8)**.7*width
        a=v(origin)+v(along)*length*(t-.5)+v(across)*rng.uniform(-.22,.22)*width
        pts.append(p.points([a-v(across)*w*rng.uniform(.21,.62),a+v(across)*w*rng.uniform(.22,.62)]))
    for a,b in zip(pts,pts[1:]):
        p.face([a[0],b[0],b[1],a[1]],m,False)

def chassis():
    p=Part('Thorax','CHEST')
    depth,width,height=CHEST
    # Light pressed skeleton, stepped overlapping belly pans. Front tapers down to the belt.
    p.panel([(-79,-118),(63,-118),(94,-44),(87,66),(43,103),(-62,103),(-93,17)],1,-99,99,'iron',7,15)
    p.panel([(-74,-112),(42,-112),(81,-79),(92,-18),(74,48),(-51,54),(-85,10)],1,-122,122,'navy',7,14)
    # The dark fin pack behind the lower three radiator skirts leaves a
    # real gap between them. Folded returns shadow the seams in profile.
    p.panel([(-87,-11),(71,-11),(64,-104),(-71,-104)],1,-128,128,'black',3.6,7)
    for j in range(3):
        w=151-j*6
        z=-21-j*33
        x=77-j*7
        rim=[(-99+j*4,z-5),(-79,z), (x-8,z),(x,z-6),(x-5,z-19),(x-23,z-25),
             (-68,z-25),(-93+j*4,z-15)]
        p.panel(rim,1,-w,w,'petrol',3.2,5)
        for _,s in LEGS:
            p.panel([(-69,z-21),(x-27,z-21),(x-20,z-24),(-65,z-24)],1,s*(w-6),s*w,'navy',.72,1.3)
            for t in (-47,-36,-25):
                p.panel([(t,z-4),(t+4,z-4),(t+1,z-17),(t-3,z-17)],1,s*(w-.66),s*(w+.65),'iron',.46,1.5)
    p.panel([(-86,-103),(86,-103),(82,-127),(58,-146),(-58,-146),(-83,-130)],0,-65,67,'case',4,7)
    p.pin((0,0,-152),(0,0,-130),45,'iron',1.2,n=40)
    p.panel([(-147,60),(-116,95),(-58,116),(58,116),(116,95),(147,60),(125,-12),(73,-90),(0,-125),(-73,-90),(-125,-12)],0,67,101,'navy',6,12)
    p.panel([(-138,59),(-102,96),(-48,113),(48,113),(102,96),(138,59),(106,-10),(0,-54),(-106,-10)],0,91,depth*.5,'lagoon',5,11,.63,
            knocks=((27,113,5.2,.65),(-84,100,2.1,.49)))
    p.panel([(-101,-18),(0,-63),(101,-18),(60,-81),(0,-116),(-60,-81)],0,83,108,'jade',3,7)
    # Upper casting and collar seating
    p.panel([(-89,-108),(-57,-139),(32,-139),(75,-116),(83,-72),(83,72),(75,116),(32,139),(-57,139),(-89,108)],2,53,114,'petrol',7,13,.6)
    for side,s in LEGS:
        for y,z in [(111,57),(72,-8),(39,-82)]:
            p.inset_screw((120 if z>-60 else 108,y*s,z),X,4.4,angle=z*.027)
        # A pair of retaining catches bent around the top corners.
        p.panel([(76*s,78),(87*s,75),(99*s,87),(91*s,95),(77*s,99),(69*s,92)],0,115,121.2,'iron',1.2,3)
        p.panel([(80*s,81),(89*s,80),(94*s,88),(85*s,97),(75*s,94)],0,119,124.2,'case',1.,2.4)
        p.inset_screw((124.16,84*s,89),X,3.85,'nickel',angle=.15)
    # The second retaining clip has been opened with a flat blade.
    # Keep the shadow of the clip, a broken witness dab and small chips
    # from the same contact where the top bevel runs round the corner.
    chafe(p,(119.,66.,104.),(1,.28,.55),Y-.38*Z,24.,7.0,395,
          ('primer','case','nickel','primer','case'),25)
    chafe(p,(119.,89.,83.),(1,.22,.1),Y+.46*Z,25.,5.,397,
          ('case','iron','nickel','primer'),12)
    chafe(p,(124.4,88.3,90.1),X,Y+.43*Z,10.,2.6,201,
          ('ocher',),5)
    # Hairline cuts in the upper lacquer. The broad upper panel is deliberately quiet.
    chafe(p,(120.,-33.,85.),X,Y+.123*Z,38.,3.1,394,
          ('case','nickel','primer','case'),6)
    p.shoulder_relief()
    p.finish()

def collar():
    """Top of fixed collar at NECK. The 49.8 mm bore is reserved for TEAL."""
    p=Part('CervicalSocket','CHEST')
    z=NECK_Z
    # Compressed rubber gasket is visible in the 2 mm of clearance above the main shell.
    skirt=[(-81,-63),(-60,-89),(45,-89),(84,-52),(84,52),(45,89),(-60,89),(-81,63)]
    p.panel(skirt,2,z-42,z-33,'black',1,7)
    p.panel([(-84,-66),(-58,-94),(45,-94),(86,-52),(86,52),
             (47,94),(-57,94),(-84,65)],2,z-37.36,z-34.5,'vinyl',.8,7)
    # Two thin levelling shims are caught beneath the service side.
    for i in range(2):
        a=z-36.75+.85*i
        p.panel([(75,28),(87.3,29),(89,34),(88.6,50),(82,57),(72,55)],
                2,a,a+.84,'case' if i else 'copper',.25,1.7)
    plate=[(-86,-64),(-60,-96),(48,-96),(88,-52),(88,52),(48,96),(-60,96),(-86,64)]
    p.panel(plate,2,z-35,z-25,'lagoon',1.8,7,.72,
            knocks=((88,31,5.4,1.16),(25,96,4.1,.92),(88,-41,4.2,.71)))
    chafe(p,(87,33,z-29),X,Y+.06*Z,17,6.,251,
          ('primer','case','nickel','primer','primer'),26)
    chafe(p,(88,-37,z-27.6),X,Y-.27*Z,11,4.6,278,
          ('case','iron','primer','nickel'),9)
    chafe(p,(43,95,z-30),(.24,1.,0),X-.22*Z,16,6.,279,
          ('primer','iron','primer','nickel'),16)
    # Lathed collar with two lips, grease groove, brushed ring and rubber turntable seal.
    section=[(-26,72,'black'),(-25,74,'black'),(-23.5,74,'iron'),(-23,73,'iron'),
             (-23,69.5,'black'),(-22.5,69.5,'nickel'),(-21.4,71,'case'),(-18,71,'nickel'),
             (-17.5,70,'case'),(-17.5,64.5,'black'),(-16,64.5,'case'),(-15.2,66,'iron'),
             (-13.6,66,'case'),(-12.9,65.5,'iron'),(-12.9,61.42,'black'),(-4.9,61.42,'black'),
             (-4.9,63.1,'case'),(-4.3,63.6,'case'),(-3.4,63.6,'nickel'),(-1.4,63.6,'chrome'),
             (0,62.25,'nickel'),(0,57.1,'nickel'),(-1,56,'iron'),(-2,56,'black'),
             (-1.8,53,'vinyl'),(-.26,51.5,'black'),(-.26,49.8,'black'),(-26,49.8,'iron')]
    p.revolve((0,0,z),Z,[(a,b) for a,b,_ in section],[m for _,_,m in section],n=96,closed=True)
    p.pin((0,0,z-29),(0,0,z-25.4),49.6,'black',.5,n=48)
    for j in (0,2,3,4,5,7):
        a=TAU*(j+.5)/8
        c=V((81*cos(a),83*sin(a),z-25))
        p.inset_screw(c,Z,4.35,'case' if j in (2,4,5,7) else 'nickel',angle=j*1.53)
    # Keeper lug with worn torque-mark dabs. Allow the graduations to
    # pass behind it with space for the little retaining screws.
    p.panel([(70,6),(78,6),(82,13),(76,18),(69,18),(68,14),(68,8)],2,z-24,z-4,'case',1,2)
    p.inset_screw((74.6,12,z-4),Z,3.4)
    p.panel([(71,7),(80,8),(84,13),(82,19),(68,21),(64,16),(64,10)],2,z-26,z-21,'iron',.7,1.6)
    p.box((80.2,11,z-11),(1.5,3,6.1),'ocher',.42,1)
    p.box((78.35,11,z-3.75),(4.2,2.75,.5),'ocher',.2,.58)
    p.panel([(68.2,9.7),(71,12),(68.2,15),(66.7,10.5)],2,z-6.35,z-5.3,'ocher',.23,.45)
    p.finish()
    neck_scale()
    shoulder_leads()

def neck_scale():
    """An indexed yaw band inset into the fixed socket. All of it below
    the mounting plane and outside the space for the 49 mm neck stub.
    """
    p=Part('CervicalIndex','NECK')
    p.revolve((0,0,0),Z,[(-12.42,61.95),(-12.42,65.3),(-11.82,65.98),(-5.97,65.98),
              (-5.39,65.37),(-5.39,61.95)],
              ['black','case','iron','case','iron','iron'],n=128,closed=True)
    for j in range(6):
        a=TAU*j/6+.925 if j<5 else -.706
        d=V((cos(a),sin(a),0))
        p.inset_screw(d*65.95-Z*8.9,d,1.8,'case',depth=1.1,angle=.1+j*.73)
    # Fine paint-filled divisions on the moving ring. No letters or numbers.
    for i in range(-11,12):
        a=.155+i*.051
        d=V((cos(a),sin(a),0.))
        t=Z.cross(d)
        h=4.9 if i%4==0 else 2.18
        w=.57 if i%4==0 else .34
        high=66.09*d-6.45*Z
        low=high-Z*h
        p.face(p.points([low-w*t,low+w*t,high+w*t,high-w*t]),'ivory' if i else 'ocher',False)
    p.finish()

def cable_gland(p,guide,start,count):
    # A moulded relief at either end of the loop. Reduce the stock as
    # it leaves the gland. All lengths run along the actual guide curve.
    dist=[0.]
    for a,b in zip(guide,guide[1:]):
        dist.append(dist[-1]+(b-a).length)
    def at(t):
        i=next(i for i,d in enumerate(dist) if d>t)
        return guide[i-1].lerp(guide[i],(t-dist[i-1])/(dist[i]-dist[i-1]))
    for j in range(count):
        a=start+2.13*j
        d=(at(a+1.72)-at(a-.56)).normalized()
        p.washer(at(a+.62)-.62*d,d,4.52-j*.085,3.17,1.29,
                 'black' if j else 'case',.28,20)

def shoulder_leads():
    p=Part('NeckLoom','CHEST')
    for _,s in LEGS:
        # Short protected service loops returning to the collar from the shoulder buses.
        # Routed below the neck's yaw envelope.
        wires=[]
        for j in (0,1):
            x=32-j*11
            a=V((x,85*s,126))
            b=V((x-17,141*s,114))
            p.pin(a-4*Z,a+6*Z,5.9 if j==0 else 4.7,'iron',.55,12)
            if j==0:
                p.washer(a-.65*Z,Z,8.3,5.1,1.83,'black',.42,32)
                p.washer(a+Z,Z,7.9,5.,1.45,'nickel',.34,28)
                p.pin(a+2.1*Z,a+5.55*Z,6.86,'case',.57,6)
                p.washer(a+4.93*Z,Z,6.38,4.76,1.53,'copper' if s>0 else 'case',.27,24)
                # A single lacquer dab on the connector and its locknut.
                if s>0:
                    p.pin(a+X*6.52+2.19*Z,a+X*5.76+6.89*Z,.81,'ocher',.22,9)
                p.washer(b+2.*Z,Z,6.8,4.5,2.69,'nickel',.43,24)
                p.pin(b-1.7*Z,b+2*Z,7.64,'iron',.59,8)
            p.pin(a+5*Z,a+8*Z,5.2 if j==0 else 4.0,'nickel',.52,8)
            p.pin(b-5*Z,b+6*Z,5.5 if j==0 else 4.5,'case',.5,12)
            h=3.8*j-4 if s>0 else -2-j*3.2
            path=[a+6*Z,a+11.9*Z+Y*s*2.8,V((x-3,95*s,145.5+h)),
                  V((x-10+3*j,111*s,150+h)),V((x-16,129*s,144+h)),b+13*Z,b+4*Z]
            guide=p.hose(path,3.65 if j==0 else 2.32,'vinyl' if j==0 else ('ocher' if s>0 else 'copper'),16,10)
            wires.append(path)
            if not j:
                # Strain relief rings over the exposed jacket, ending before the bend.
                p.washer(a+7.5*Z+.27*Y*s,Z+.31*s*Y,4.75,3.12,2.7,'black',.25,16)
                p.washer(b+5*Z,Z-.04*s*Y,5.12,3.2,4,'vinyl',.42,16)
                cable_gland(p,guide,6.6,3)
                cable_gland(p,guide[::-1],5.6,RELIEF_RIBS)
        v0,v1=wires
        p.tie(v0[3],v1[3],v0[4]-v0[2],3.84,2.5,5.8,'case' if s>0 else 'black')
        if s>0:
            # Folded over the crimp so the cut end cannot catch a flexing lead.
            p.box(v0[3]+V((3.4,.12,.6)),(3.55,5.7,5.7),'iron',.84,1.)
            p.box(v0[3]+V((4.8,.14,.61)),(1.91,3.2,3.04),'case',.42,.68)
        # Blind stop under the loom passes through the upper tray.
        p.box((40,111*s,115),(35,15,4),'navy',1,5)
        p.inset_screw((45,111*s,117),Z,3.1,'nickel')
    o=p.finish()
    service_slack(o)

def shoulder_caps():
    p=Part('DriveSeats','CHEST')
    for _,s in LEGS:
        # Fixed end of the drive terminates at ±210 mm. GRIP owns the rotor.
        o=V((0,0,SPINDLE)); d=Y*s
        p.revolve(o,d,[(115,54),(116,64),(129,64),(130,66),
                   (134,69),(137,69),(138,65),(145,65),(146,68),(148,70),(155,70),
                   (156,67),(162,67),(163,63),(167,63),(170,65),(195,65),(196,62),(196,50),
                   (115,50)],['iron','case','black','case','case','black','iron','iron','case','nickel',
                       'iron','case','black','iron','case','iron','case','iron','iron','iron'],n=52,closed=True)
        p.revolve(o,d,[(164,69,.4),(164.9,71,.94),(166.5,71.5,.78),(169,71.5,.18),
                      (181,71.5,.17),(183,71.5,.86),(185,69.6,1.),(185,64),(164,64)],'petrol',52,closed=True)
        p.washer(o+185*d,d,66,49.6,7.6,'black',.85,48)
        p.washer(o+193*d,d,65,49.65,9,'case',1.2,52)
        p.washer(o+202.2*d,d,60,49.6,7.6,'nickel',1.3,48)
        # Pressed half-shell over socket and slim exposed aluminium lip.
        for j in range(6):
            a=(j+.18)*TAU/6
            n=V((cos(a),0,sin(a)))
            c=o+n*71.4+d*175
            p.inset_screw(c,n,4.6,'case',angle=j*.7)
        for a in (.52,.68,.84,1.00):
            n=V((cos(a),0,sin(a)))
            u=o+n*65.2
            p.pin(u+d*158,u+d*164.2,3.55,'case',.6,10)
        # Reinforcement under the breastplate, angled toward the bearing.
        p.panel([(47,27),(49,68),(63,90),(76,90),(88,65),(86,31),(67,0)],
                1,95*s,142*s,'navy',3.1,5)
        p.panel([(54,22),(56,62),(67,83),(77,82),(81,60),(77,20)],
                1,s*135,s*146,'case',2.4,4)
        for z in (33,65):
            p.bolt((68,146*s,z),s*Y,4.4,'case')
    p.shoulder_relief()
    p.finish()

def rear_plate():
    p=Part('Dorsal','CHEST')
    p.panel([(-136,-42),(-103,-80),(103,-80),(136,-42),(132,93),(95,134),(-95,134),(-132,93)],0,-195,-57,'navy',8,15)
    p.panel([(-126,-36),(-85,-74),(85,-74),(126,-36),(126,94),(87,137),(-87,137),(-126,94)],0,-202,-186,'case',3.5,8)
    p.panel([(-119,-30),(-83,-67),(83,-67),(119,-30),(119,91),(80,132),(-80,132),(-119,91)],0,-214,-201,'lagoon',2.8,6)
    # Top of the rear trunk enters view when the hips tip almost horizontal.
    # The cowl shields a shallow exhaust. Keep the rim below the aft neck arc.
    p.panel([(-188,-73),(-171,-87),(-126,-87),(-95,-62),(-95,62),(-126,87),
             (-171,87),(-188,73)],2,127,135.8,'case',2,8)
    p.panel([(-181,-69),(-165,-80),(-129,-80),(-102,-57),(-102,57),(-129,80),
             (-165,80),(-181,69)],2,135.1,137.4,'black',.71,6)
    for j in range(4):
        x=-174+j*18
        extent=72 if j in (1,2) else 57
        p.panel([(x,136),(x+1,141),(x+6,141),(x+15,135)],1,-extent,extent,'cowl',1,3)
        p.pin((x+1.3,-extent,140),(x+1.3,extent,140),1.42,'case',.36,n=9)
    for s in (-1,1):
        p.panel([(-181,135),(-181,141),(-169,144),(-112,144),(-103,139),(-103,135)],
                1,s*40,s*45,'petrol',1.3,3)
        p.inset_screw((-147,80*s,135.61),Z,3.6,'iron')
    # White warning ink worn on the rear apron. Cut off by the chamfers
    # at the foot and the top of the casting. Mask is sheared as one piece.
    for j in range(BARS):
        a=(j-1.5)*52
        poly=[(a-65,-50),(a-40,-50),(a+63,116),(a+38,116)]
        for y,z,k in [(-1,0,101),(1,0,101),(-1,-1,132),(1,1,185)]:
            dst=[]
            for pt,nxt in zip(poly,poly[1:]+poly[:1]):
                d=y*pt[0]+z*pt[1]-k
                e=y*nxt[0]+z*nxt[1]-k
                if d<=0:dst.append(pt)
                if (d<=0)!=(e<=0):
                    t=d/(d-e)
                    dst.append((pt[0]+t*(nxt[0]-pt[0]),pt[1]+t*(nxt[1]-pt[1])))
            poly=dst
        p.panel(poly,0,-214.24,-213.8,'chalk',.09,1.35)
    for i in range(STAIN_CUTS):
        scar(p,(-214.39,-14,61+i*4),Y-Z*.26,-Z,126-i*23,2.8 if i==1 else 1.2,'primer',i)
        scar(p,(-214.44,-14,61.2+i*4),Y-Z*.26,-Z,112-i*25,.76 if i==1 else .44,'case',i)
    for side,s in LEGS:
        # Dorsal cheeks stand proud of the central plate, with a pale flash on each.
        blade=[(-85,132),(-142,147),(-179,128),(-210,28),(-211,-44),(-181,-71),(-123,-62),(-76,29)]
        p.panel(blade,1,s*113,s*147,'cowl',4.4,9)
        p.panel([(-90,124),(-140,141),(-174,123),(-202,25),(-204,-38),(-185,-59),(-141,-48),(-95,32)],1,146*s,159*s,'jade',3.1,8,
                knocks=((-188,76,6.8,1.5),(-125,135,4.2,.84)) if s>0 else ((-200,29,5.5,1.),))
        p.panel([(-134,74),(-150,73),(-194,-33),(-177,-28)],1,158.9*s,159.34*s,'ivory',.11,1)
        for j in range(3):
            x=-142+13*j
            p.panel([(x,89),(x+5,88),(x+4,110),(x-1,111)],1,158.8*s,159.5*s,'black',.2,2.4)
        for x,z in [(-161,109),(-176,-41),(-117,47)]:p.bolt((x,s*159,z),Y*s,4.1,'iron')
        for z in [79,-22]:p.bolt((-214,s*106,z),-X,4.1,'case')
    p.finish()

def quills():
    # Two banks of rigid tapered vanes. Each has a pressed spine, exposed
    # ferrule and brass tip. Broad faces show mostly in profile.
    p=Part('Quills','CHEST')
    for side,s in LEGS:
        for j in range(QUILLS//2):
            a=V((-206,s*(81+j*14),-35+j*54))
            d=V((-1,s*(.14-.03*j),.175+.112*j)).normalized()
            u=d.cross(Z).normalized()
            b=d.cross(u)
            v= -b
            L=115+15*j+(5 if s==1 else 0)
            # Boss keyed to the panel. Flanged nut, isolator, brass crimp.
            p.revolve(a,d,[(1,13),(7,17.5),(11,17.5),(14,15),(16,14.6),
                    (16,12),(21,11.95),(22,11),(23,10.8),(26,10.5)],
                       ['iron','case','case','iron','iron','black','nickel','copper','bronze'],24)
            p.revolve(a,d,[(13,13.1),(14,15.6),(17,15.6),(18,13.3)],'iron',8,smooth=False,phase=.25)
            p.washer(a+d*19,d,12.7,9,1.7,'nickel',.41,n=18)
            # Clockwise viewed from the tail. The airfoil has two faceted
            # flanks, radiused ends and no infinitely thin edge.
            section=[(-1,0),(-.61,.84),(0,1),(.61,.84),(1,0),(.65,-.65),(0,-1),(-.65,-.65)]
            rings=[]; wear=[]
            for t,h,w,o,age in [(19,8.9,6.1,0,.1),(26,12.3,5.7,.4,.81),(30,12.3,5.6,.7,.28),
                             (L*.48,10.8,4.9,.73,.15),(L-23,6.1,3.6,2.2,.31),
                             (L-16,5.2,3.1,3.6,.64),(L-14,5.4,3.3,3.9,.88),(L-4,2.8,2,5.1,.39),
                             (L,1.5,1.38,6.2,.86)]:
                rings.append([a+d*t+u*(x*w)+v*(y*h+o) for x,y in section])
                wear.append([max(age,.69 if k in (2,6) else .03) for k in range(8)])
            p.skin(rings,['navy','petrol','navy','petrol','navy','iron','bronze','nickel'],wear)
    p.finish()

def pelvic_frame():
    p=Part('PelvicYoke','PELVIS')
    d,w,h=PELVIS
    p.panel([(-78,-47),(-57,-66),(43,-66),(77,-34),(86,21),(55,58),(-49,67),(-80,31)],1,-63,63,'iron',7,12)
    p.panel([(-61,-74),(45,-74),(68,-51),(68,51),(45,74),(-61,74)],2,46,h/2,'jade',5,12)
    # The four drives sit on an offset saddle so the swept sleeves clear each other.
    p.washer((0,0,63),Z,51,14,15,'iron',1.5,40)
    p.box((0,0,77),(92,120,16),'case',2,10)
    for s in (-1,1):
        p.pin((28,s*29,81),(28,s*29,97),19,'iron',2,n=24)
        p.pin((-29,s*64,70),(-29,s*64,93),20,'case',2,n=24)
        p.washer((28,s*29,93),Z,19.8,14.4,4,'case',.67,n=20)
        p.washer((-29,s*64,89),Z,21.2,14.8,4,'iron',.62,n=20)
        p.bolt((32,52*s,85.1),Z,3,'iron')
    p.panel([(-67,26),(-42,51),(42,51),(67,26),(55,-35),(0,-65),(-55,-35)],0,61,d/2,'jade',5,10)
    p.panel([(-57,24),(-39,47),(39,47),(57,24),(46,-31),(0,-54),(-46,-31)],0,93,d/2+3,'iron',1.1,6)
    p.panel([(-53,21),(-37,42),(37,42),(53,21),(42,-29),(0,-49),(-42,-29)],0,98,d/2+8,'ivory',2.2,6)
    chafe(p,(104,30,-30),(1,.12,-.24),Y+.43*Z,29,14,855,
          ('primer','case','slate','nickel','ivory'),18)
    chafe(p,(104,-33,33),(1,-.28,.19),Y-.23*Z,26,8,857,
          ('case','jade','primer','ivory'),12)
    for side,s in LEGS:
        # Ball centre is the hip control. The fixed cup ends one mm clear of its swept arc.
        p.revolve((0,0,0),Y*s,[(56,38),(58,44),(62,48),(66,48),(67,47),(67,43),
                    (72,43),(73,42),(74,40),(76,39),(HIP-50,37),(HIP-50,31.9),(HIP-52,28.8),
                    (HIP-54,25),(HIP-56,20.5),(HIP-58,14.1),(HIP-59,7.),(56,7.)],
                    ['iron','iron','petrol','petrol','iron','nickel','case','iron','case','case',
                     'black','black','black','black','black','black','case','case'],n=40,closed=True)
        p.bolt((104,s*38,17),X,4.2,'case')
        p.bolt((104,s*19,-30),X,3.8,'iron')
        p.panel([(-93,29),(-62,51),(-34,34),(-31,-27),(-70,-49),(-92,-29)],1,8*s,66*s,'petrol',3,8)
        p.panel([(-95,21),(-74,41),(-48,21),(-51,-29),(-72,-41),(-94,-28)],1,38*s,69*s,'jade',2.8,6)
        for x,z in ((-70,23),(-81,-23)):p.bolt((x,s*69,z),s*Y,4,'case')
        # The rear cassette is lifted out by the rolled lip.
        p.panel([(-48*s,-22),(-43*s,24),(-13*s,33),(-7*s,-31)],0,-101,-89,'case',2,5)
        p.bolt((-101,27*s,10),-X,5,'iron')
    p.finish()

def hip(side,s):
    p=Part('Leg'+side+'.Hip','THIGH_'+side)
    d=Y*s
    # Cross-roller output on a spherical carrier, oxidised fork outside the swept bore.
    p.ball((0,0,0),58,'case',36,22)
    p.revolve((0,0,0),d,[(25,48),(29,50),(34,50),(35,49),(36,46),(39,46),
               (40,50),(42,51),(47,51),(48,49.5),(49,49.5),(49.8,46),(49.8,38),(36,38)],
               ['iron','iron','case','iron','black','case','nickel','case','case','iron','nickel',
               'iron','case','iron'],n=48,closed=True)
    p.pin(d*41,d*55,38,'navy',1.6,n=36)
    p.washer(d*53,d,36,24,4.4,'case',.87,n=32)
    p.pin(d*54,d*60,23.8,'nickel',1.2,n=32)
    p.pin(d*59,d*61,18.4,'iron',.6,n=24)
    p.bolt(d*61,d,8.4,'case')
    for i in range(4):
        a=TAU*i/4+.22
        p.bolt(d*57.4+V((30*cos(a),0,30*sin(a))),d,3.75,'nickel' if i==3 else 'iron')
    p.panel([(-38,-27),(-18,-14),(28,-22),(38,-45),(31,-96),(-30,-98)],
            1,-30,30,'case',4.8,8)
    # Sacrificial tab at the outside of the ball. Catches the floor on a diving retrieval.
    p.panel([(-40,-44),(-18,-35),(19,-36),(39,-15),(52,-22),(54,-62),(36,-94),
             (-21,-82),(-40,-64)],1,20*s,49*s,'iron',3.2,6)
    p.panel([(-21,-49),(18,-41),(36,-28),(47,-31),(48,-63),(35,-82),(-18,-70)],
             1,s*45,s*56,'jade' if s>0 else 'petrol',2.1,5,
             knocks=((48,-58,6,1.7),(25,-79,3.1,1.3)) if s>0 else ())
    p.bolt((-9,s*56,-58),d,4,'case')
    p.bolt((38,s*56,-42),d,3.3,'case')
    if s==1:
        # Project the old slide direction into the operating attitude of this cover.
        p0,q=SAVE_ATTITUDE
        slide=q.inverted()@SLIDE
        slide.y=0
        u=slide.normalized()
        across=d.cross(u)
        rng=random.Random(SEED-23)
        for j in range(16):
            c=V((22,56.12+j*.018,-58))+across*rng.uniform(-11,10)+u*rng.uniform(-4,4)
            length=rng.uniform(12.,30.)
            scar(p,c,u,across,length,rng.uniform(.67,3.25),
                 rng.choice(('primer','iron','case','nickel')),j+412)
    p.finish()

def travel(side,k,weights,rolls):
    """Follow the evaluated hinges through the shutter. Between pose keys
    Blender interpolates quaternion components, then normalises. Resolve
    the two nested mounts separately, including the brief launch correction.
    """
    from bisect import bisect_right
    def trajectory(rows):
        times=[r[0] for r in rows]
        def at(f):
            i=bisect_right(times,f)-1
            a,p,q=rows[i]
            if f==a or i==len(rows)-1:
                return p,q
            b,r,s=rows[i+1]
            u=(f-a)/(b-a)
            if q.dot(s)<0:s=-s
            rot=Q(tuple(x+u*(y-x) for x,y in zip(q,s))).normalized()
            return p.lerp(r,u),rot
        return at
    def anchor(key):
        return trajectory([(f,*pose[key+'_'+side]) for f,pose in POSES.items()])
    foot=anchor('BOOT')
    leg=anchor('SHIN')
    swivel=trajectory(weights)
    tilt=trajectory(rolls)
    keys=sorted(set(POSES).union(r[0] for r in rolls))
    a=V((-26,37*k,156))*.001
    b=V((-18,46*k,6))*.001
    def length(f):
        p,q=leg(f)
        dp,dq=swivel(f)
        upper=p+q@(dp+dq@a)
        p,q=foot(f)
        dp,dq=tilt(f)
        lower=p+q@(dp+dq@b)
        return (upper-lower).length*1000.
    # 10 micrometres is below the compliance of the vinyl seats. Only
    # add a subframe when a linear key would miss that tolerance.
    result=[(keys[0],length(keys[0]))]
    def refine(x,hx,y,hy):
        mid=(x+y)*.5
        hm=length(mid)
        if y-x>.025 and abs(hm-.5*(hx+hy))>.01:
            refine(x,hx,mid,hm)
            refine(mid,hm,y,hy)
        else:
            result.append((y,hy))
    for f in keys[1:]:
        refine(*result[-1],f,length(f))
    return result

def spring(label,sleeve,lengths):
    """One preloaded return on the B actuator of each ankle. Its seats
    are on opposite links. Fixed wire gauge and turn count, slightly
    tighter end coils and ground bearing flats. Form a new helix at each
    limit rather than scaling the spring (which would stretch the wire).
    """
    wire=2.72
    wound=7.15
    seg=232
    def form(L):
        # Radius shrinks as pitch opens, to preserve the length of the wire.
        first=34.6
        last=L-35.2
        lead=first+1.87
        stroke=last-1.87-lead
        close=5.84
        b=wound*.5
        tail=.81
        turn=(stroke-2*tail*close)/(wound-2*tail)
        def shape(t):
            v=wound*t
            u=v if v<b else wound-v
            rise=close*min(u,tail)+turn*max(0,u-tail)
            slope=close if u<tail else turn
            return (lead+rise if v<b else lead+stroke-rise),slope
        rr=math.sqrt(15.83**2+(88.**2-stroke**2)/(TAU*wound)**2)
        loops=[]
        for j in range(seg+1):
            t=j/seg
            a=t*TAU*wound+.46
            h,pitch=shape(t)
            r=V((cos(a),sin(a),0))
            tan=(Z.cross(r)+(pitch/(TAU*rr))*Z).normalized()
            up=tan.cross(r)
            c=rr*r+h*Z
            rim=[]
            for i in range(12):
                phi=TAU*i/12
                pt=c+(r*cos(phi)+up*sin(phi))*wire
                pt.z=min(last,max(first,pt.z))
                rim.append(pt)
            loops.append(rim)
        return loops
    p=Part(label+'.Return',sleeve)
    lo,hi=122.,182.
    p.skin(form(lo),'temper')
    ob=p.finish()
    if max(x for _,x in lengths)-min(x for _,x in lengths)<1.e-4:
        for i,c in enumerate(pt for loop in form(lengths[0][1]) for pt in loop):
            ob.data.vertices[i].co=c*.001
        ob.data.update()
        return
    ob.shape_key_add(name='Compressed')
    data=ob.data.shape_keys
    data.name=ob.name+'.Pitch'
    free=ob.shape_key_add(name='Extended')
    for i,c in enumerate(pt for loop in form(hi) for pt in loop):
        free.data[i].co=c*.001
    for f,L in lengths:
        free.value=(L-lo)/(hi-lo)
        free.keyframe_insert('value',frame=f)
    B.linear(data)

def upper_seat(p):
    """The alloy spring retainer seats against the locking nuts."""
    p.revolve((0,0,0),Z,[(24.,11.),(24.6,13.),(27.3,13.8),(28.,13.),
               (28.,16.2),(29.7,18.9),(32.6,18.9),(33.,18.),(33.,10.),(24.,10.)],
              ['iron','nickel','case','black','petrol','petrol','nickel','case','black','black'],
              32,closed=True)
    p.washer((0,0,32.9),Z,18.55,11.95,1.7,'vinyl',.32,32)

def lower_seat(p):
    """Open, concentric cup. The inner lip clears the end of the sliding
    barrel at full compression, with a shoulder on the bottom eye."""
    p.revolve((0,0,0),Z,[(15,9.1),(16.8,12.04),(19.65,14.1),(21.5,14.7),
               (27.,14.7),(29.35,15.8),(30.14,18.9),(32.97,18.9),
               (33.66,18.),(33.66,13.2),(32.,12.95),(19.7,12.95),
               (18.56,10.35),(18.56,7.1),(15.,7.1)],
              ['case','nickel','case','petrol','case','nickel','case','nickel',
               'iron','black','black','iron','iron','case','case'],32,closed=True)
    p.washer((0,0,33.6),Z,18.64,13.24,1.6,'vinyl',.31,32)
    p.washer((0,0,24.6),Z,15.1,14.,1.65,'copper',.35,32)


def strut(label,from_control,base,to_control,end,L,D,r,lengths=None):
    """Fixed ball ends, bored sleeve, sliding rod, dirt seal.
    Spherical contact is at the pivot, the extension is never painted on.
    Nominal reach is L+D and the metal-to-metal stop is L+19 mm.
    The axial pieces start pointed into their working hemisphere. This
    avoids the 180-degree pole of Damped Track as the carriage twists.
    """
    belt=label.startswith('Belt')
    a=empty(label+'.socket',from_control,base)
    b=empty(label+'.eye',to_control,end)
    p=Part(label+'.sleeve',a)
    p.ball((0,0,0),r*1.47,'case',20,14)
    # The circular bore continues to within 15 mm of the spherical seat.
    p.revolve((0,0,0),Z,[(12,r*.94),(14,r*1.06),(18,r*1.06),(19,r*.98),
              (20.5,r*.98),(21,r*1.055),(24,r*1.055,.81),(25,r,.85),
              (29,r,.33),(L-27,r,.20),(L-24,r,.88),(L-22,r*.96,.8),
              (L-20,r*.96),(L-19,r*1.1),(L-15,r*1.1),(L-14,r),
              (L-11,r),(L-10,r*1.14),(L-5,r*1.14),(L-4,r*1.08),
              (L-4,r*.94),(L-2,r*.94),(L,r*.78),(L,r*.57),(L-4,r*.57),(14,r*.57)],
              ['case','iron','black','iron','case','nickel','case','petrol','petrol' if belt else 'case',
              'petrol','petrol','iron','iron','nickel','case','black','case','nickel','chrome',
              'case','iron','black','black','vinyl','iron','iron'],n=22,closed=True)
    if belt:
        # Two narrow brass limit bands. Anti-rotation flats are cut into the case.
        p.washer((0,0,L-30),Z,r*1.02,r*.95,2.3,'copper',.23,20)
        for j in range(3):
            a0=TAU*j/3+.38
            e=V((cos(a0),sin(a0),0))
            p.pin(e*r+Z*25,e*r+Z*(L-28),1.13,'iron',.33,8)
            p.bolt(e*r*1.05+Z*22,e,1.72,'case')
    elif lengths:
        upper_seat(p)
    else:
        p.washer((0,0,32),Z,r*1.08,r*.92,4.1,'iron',.45,22)
        for j in range(2):
            p.washer((0,0,L-29-j*8),Z,r*1.035,r*.95,2.3,'case' if j else 'nickel',.34,20)
    sleeve=p.finish()
    if not belt:sleeve.rotation_euler[1]=pi
    B.strut(sleeve,a,b)
    p=Part(label+'.plunger',b)
    p.ball((0,0,0),r*1.39,'nickel',20,14)
    p.pin((0,0,r*.8),(0,0,18.95),r*.86,'case',.72,n=8)
    p.revolve((0,0,0),Z,[(17,r*.52),(19.7,r*.55),(20.3,r*.55),
              (21,r*.55),(24,r*.55),(D-.7,r*.55),(D,r*.50)],
              ['iron','copper','case','nickel','chrome','case'],n=20)
    if lengths:
        lower_seat(p)
        spring(label,sleeve,lengths)
    rod=p.finish()
    if belt:rod.rotation_euler[1]=pi
    B.strut(rod,b,a)

def waist():
    for side,s in reversed(LEGS):
        def mirror(u):return (u[0],s*u[1],u[2])
        for end,lower,upper,sleeve,rod,radius in WAIST_LINKS:
            strut('Belt'+side+end,'PELVIS',mirror(lower),'CHEST',mirror(upper),
                  sleeve,rod,radius)

def rear_spreader(p,s):
    u=[(-32,-196),(-32,-130),(-19,-107),(17,-107),(24,-122),
       (24,-190),(11,-210),(-18,-210)]
    p.panel([(s*y,z) for y,z in u],0,-55,-46,'iron',2.1,6)
    u=[(-29,-194),(-29,-130),(-19,-111),(15,-111),(21,-123),(21,-191),
       (10,-206),(-18,-206)]
    p.panel([(s*y,z) for y,z in u],0,-59,-54,'petrol',1.4,5)
    # Bias the opening to one side to clear the lead harness.
    p.panel([(-21*s,-186),(-21*s,-129),(-14*s,-120),(5*s,-120),(8*s,-129),
             (8*s,-189),(3*s,-194),(-12*s,-194)],0,-59.7,-58.4,'iron',.43,3)
    for j in range(5):
        z=-126-14*j
        p.panel([(-18*s,z),(5*s,z-4),(5*s,z-9),(-18*s,z-5)],0,-61.2,-57,
                'slate' if j in (0,4) else 'case',.84,2)
    for a,b in ((12,-121),(11,-189),(-18,-199)):
        p.inset_screw((-59,s*a,b),-X,3.3,'case')
    # Rolled upper lip and a small spacer under the detachable power leads.
    p.panel([(-23,-103),(-15,-97),(17,-97),(26,-104),(19,-110),(-18,-110)],0,-56,-44,'case',1.8,3)
    p.pin((-56,0,-103),(-57,0,-103),4.1,'iron',.26,8)

def thigh(side,s):
    mount='THIGH_'+side
    p=Part('Leg'+side+'.Femur',mount)
    # A dark shear web with the weight kept high and a rounded knee end.
    p.panel([(-37,-61),(22,-50),(51,-84),(51,-267),(24,-336),(-28,-336),(-46,-221)],1,-36,36,'iron',6,10)
    p.panel([(-52,-103),(-1,-69),(41,-79),(60,-119),(62,-201),(44,-258),(-19,-281),(-53,-214)],1,-45,45,'navy',6.2,12)
    # Recess on the reverse of the thigh can. A heat spreader and shingled
    # stiffeners show when the rear leg turns broadside in the save.
    rear_spreader(p,s)
    # The front half of the fairing bows around the motor.
    sections=[(-255,10,23,30,10),(-253,10,27,33,12),(-242,11,37,40,14),
              (-215,17,49,48,14),(-186,18,55,51,21),(-165,18,56,52,22),
              (-125,18,53,51,19),(-97,13,49,47,16),(-86,10,44,42,16),
              (-82,10,40,38,13)]
    p.skin([[(x+dx,y,z) for dx,y in roll_profile(w,h,r)] for z,x,w,h,r in sections],
           'jade',[.3,.87,.41,.18,.1,.22,.08,.35,.85,.6])
    # Formed chafe strip along the forward crest.
    sections=[(-219,61,5,15,4),(-215,61,7,20,4),(-194,68,8,24,6),
              (-161,69,8,25,7),(-144,69,6,24,6),(-141,68,4,22,4)]
    p.skin([[(x+dx,y,z) for dx,y in roll_profile(w,h,r,4)] for z,x,w,h,r in sections],
           'lagoon',[.56,1,.22,.11,.84,.65])
    for k in (-1,1):
        p.bolt((76.45,15*k,-171),X,3.2,'case')
    if s==1:
        chafe(p,(67,29,-198),(.85,.33,-.34),Z+.37*Y,43,18,416,
              ('primer','iron','case','case','nickel','jade'),24)
    # Narrow reveal between the stepped lower shields, leading into the fork.
    h=-THIGH
    p.panel([(-11,h+73),(-17,h+147),(42,h+176),(52,h+130),(35,h+68)],1,-31.5,31.5,'iron',4.5,9)
    p.panel([(-37,-264),(34,-250),(52,-271),(39,-329),(-14,-344),(-38,-317)],1,-39,39,'petrol',4,9)
    for k in (-1,1):
        p.panel([(-39,-276),(-25,-258),(21,-274),(15,-294),(-29,-312)],1,k*37,k*42,'case',1.8,4)
        p.panel([(-30,-278),(-22,-267),(14,-278),(5,-289),(-23,-299)],1,k*41,k*42.7,'iron',.55,2)
        for i in range(3):
            x=-23+9*i
            p.panel([(x,-284),(x+4,-275),(x+7,-276),(x+3,-287)],1,k*42.6,k*43.05,
                    'ocher' if k==s and i<2 else 'case',.15,.6)
        p.bolt((-14,39*k,-322),Y*k,4.3,'case')
    for i in range(3):
        p.box((43,0,-272-17*i),(22,65,9),'iron',1.4)
    # Lower service cover on the medial side. Leaves broad areas of enamel between drives.
    p.panel([(-45,-109),(-3,-87),(34,-102),(50,-200),(21,-237),(-22,-214)],1,-44*s,-51*s,'iron',2.9,10)
    p.panel([(-37,-114),(-4,-94),(28,-109),(42,-194),(18,-228),(-16,-207)],1,-50*s,-56*s,'petrol',1.9,9)
    p.panel([(-28,-119),(11,-108),(24,-140),(9,-161),(-26,-152)],1,-55*s,-61*s,'case',1.75,5)
    p.washer((-3,-61*s,-133),-Y*s,18,9.8,4.4,'iron',1.35,n=24)
    p.pin((-3,-60*s,-133),(-3,-65.8*s,-133),9.7,'nickel',.7,8)
    p.bolt((-3,-65.8*s,-133),-Y*s,4,'case')
    for i in range(3):
        z=-177-i*10
        p.panel([(-5,z),(25,z+5),(26,z+1),(-4,z-4)],1,-55.8*s,-56.62*s,'iron',.22,1.4)
    p.bolt((17,-56*s,-209),-Y*s,4.1,'iron')
    p.finish()

    p=Part('Leg'+side+'.Hatch',mount)
    poly=[(-48,-105),(2,-81),(37,-92),(72,-175),(45,-238),(-14,-259),(-53,-197)]
    p.panel(poly,1,43*s,56*s,'iron',2.6,8)
    p.panel([(-44,-105),(4,-85),(34,-94),(69,-175),(43,-233),(-12,-254),(-49,-197)],1,54*s,59.5*s,'navy',1.65,6)
    p.panel([(-42,-110),(4,-89),(32,-99),(65,-174),(41,-230),(-9,-249),(-46,-196)],
            1,59*s,66*s,'tide' if s==1 else 'jade',2.6,6,
            knocks=((-37,-225,7.,1.28),(-45,-176,3.1,1.1),(51,-145,5.8,1.4),
                    (20,-241,4.6,1.38)) if s>0 else ((35,-224,5.,1.2),))
    # The hatch is captive. Retaining ears break the outer edge at the two corners.
    for x0,z0 in ((-38,-167),(43,-181)):
        p.panel([(x0-4,z0-9),(x0+3,z0-7),(x0+4,z0+10),(x0-3,z0+9)],
                1,s*65.6,s*67.4,'jade',.74,2)
    # Rubber under a raised sleeve. Upper and lower sides have different depth.
    p.panel([(-24,-150),(33,-133),(38,-148),(-18,-165)],1,65.6*s,67.1*s,'petrol',.55,3)
    p.panel([(-19,-153),(29,-139),(30,-145),(-15,-159)],1,67*s,67.74*s,'iron',.23,2)
    p.inset_screw((-9,66*s,-121),s*Y,8,'case',angle=.05)
    p.bolt((33,66*s,-204),s*Y,4.5,'case')
    p.bolt((-24,66*s,-191),s*Y,4.5,'case')
    if s==1:
        chafe(p,(42,65,-122),(.62,.84,.17),X*.41-Z,42,11.4,490,
              ('case','primer','iron','nickel','primer'),24)
        # Little clusters without a regular comb pitch, around the exposed flank.
        rng=random.Random(SEED+202)
        u=V((.89,0,-.46))
        for j in range(19):
            c=V((6+rng.uniform(-9,5),66.12+j*.009,-211+rng.uniform(-9,7)))
            scar(p,c,u,Y.cross(u),rng.uniform(6,39),rng.uniform(.41,1.8),
                 rng.choice(('case','nickel','primer','case')),j+5)
    p.finish()

def bruise_guard(p,start):
    """Soft brass smears and flattens on the high quadrant of the outside knee."""
    for j in range(start,len(p.v)):
        x,y,z=p.v[j]; rad=math.hypot(x,z)
        a=atan2(z,x)
        contact=(.88*math.exp(-((a-.53)/.212)**2)+.86*math.exp(-((a-.36)/.065)**2)
                 +.49*math.exp(-((a+.19)/.078)**2)+.61*math.exp(-((a-1.21)/.09)**2))
        m=contact*B.ramp(rad,.045,.053)*B.ramp(y,.057,.07)
        denom=1-.0023*m/rad
        p.v[j]=(x*denom,y-.00117*m,z*denom)
        p.w[j]=m*(1.75+.42*sin(j*3.52))

def rim_sector(p,c,s,angle,half,profile,m,n=12):
    """Clipped lathe section around the transverse axis. Close the ends
    flat so the deburred end of the cut shows in the specular.
    """
    rows=[]
    for j in range(n+1):
        a=angle+(2*j/n-1)*half
        d=V((sin(a),0,cos(a)))
        rows.append(p.points([c+d*r+Y*(s*y) for r,y in profile]))
    for a,b in zip(rows,rows[1:]):
        for j in range(len(profile)):
            f=(a[j-1],b[j-1],b[j],a[j])
            p.face(f if s==1 else f[::-1],m[j-1] if isinstance(m,list) else m)
    cap=m[0] if isinstance(m,list) else m
    p.face(rows[0] if s>0 else rows[0][::-1],cap,False)
    p.face(rows[-1][::-1] if s>0 else rows[-1],cap,False)

def knee_stack(p,s):
    """An open-backed band of heat fins between the fork cheeks. The thin
    copper visible in the shadow of the fins is on the insulated stator.
    """
    c=V((0,0,0))
    # Lip of the insulating liner. Chamfer both lips and leave the
    # unwound back sector bare, next to the folded thigh.
    rim_sector(p,c,s,1.15,1.058,
        [(52.5,-14),(53.75,-14),(54.15,-12.7),(54.15,12.7),(53.75,14),(52.5,14)],
        ['iron','case','black','case','iron','iron'],38)
    for k in (-1,1):
        y=k*12.
        rim_sector(p,c,s,1.136,1.041,
            [(53,y-1.46),(55.8,y-1.46),(56.45,y-.76),(56.45,y+.9),
             (55.75,y+1.46),(53,y+1.46)],
            ['iron','case','nickel','case','iron','iron'],38)
    for i in range(7):
        a=.26+.246*i
        # A fan of raked fins. Two short ones stop at the service cover.
        v=V((sin(a),0,cos(a)))
        r=58.55 if i>0 else 57.2
        rim_sector(p,c,s,a,.048,
                   [(54.,-11.8),(r-.87,-11.8),(r,-10.4),(r,10.4),(r-.87,11.8),(54.,11.8)],
                   ['iron','case','case' if i<4 else 'petrol','nickel','iron','iron'],4)
        if i<6:
            rim_sector(p,c,s,a+.128,.052,
                [(53.8,-8),(54.35,-7),(54.45,7),(53.8,8)],'copper',4)
    # The bottom band ends at a narrow rolled nose. Recess the centre
    # between the two screws to shed a hit without peeling the band.
    rim_sector(p,c,s,1.97,.183,
        [(53.,-12.1),(55.85,-12.1),(58.6,-9.2),(58.6,9.2),(55.85,12.1),(53.,12.1)],
        ['iron','petrol','jade','petrol','iron','iron'],9)
    d=V((sin(1.97),0,cos(1.97)))
    for k in (-1,1):
        p.bolt(d*58.55+Y*(k*5.45),d,2.35,'case')
    # Inner oil seal, flush land, then the circlip with its two free ends.
    p.revolve(c,s*Y,[(69.8,39.5),(70.,40.8),(71.5,41.17),(72.7,40.4),
                      (72.8,38.93),(71.6,38.5),(70.1,38.3),(69.,38.7)],
              ['black','iron','nickel','case','iron','iron','black','black'],56,closed=True)
    p.revolve(c,s*Y,[(70.,27.6),(73.,27.6),(74.5,26.5),(74.6,24.9),
                      (73.3,24.2),(72.3,24.2),(71.7,23.5),(70.,23.5)],
              ['iron','case','nickel','iron','black','black','iron','iron'],48,closed=True)

def knee_output(p,s):
    """Output of the drive. The captured nut, cover and index all follow
    the femur, while the six outer heads stay with the shin. The pocket in
    the fixed housing leaves a working gap for the turning steel collar.
    """
    c=-Z*THIGH
    d=Y*s
    p.revolve(c,d,[(65.,15.2),(73.,16.7),(73.9,20.75),(74.9,22.6),(76.1,22.6),
              (78.8,19.6),(79.3,17.),(79.3,13.3),(78.4,12.6),(77.,12.2)],
              ['iron','iron','case','nickel','nickel','case','iron','case','black'],44)
    p.pin(c+d*76.9,c+d*80.6,12.05,'copper' if s>0 else 'iron',1.,8)
    p.washer(c+d*80.,d,10.5,6.1,1.9,'nickel',.48,32)
    p.pin(c+d*80.,c+d*81.15,6.1,'black',.25,n=6)
    # One broad indicator tab keyed to the spindle. It travels above
    # the circlip with 1.3 mm clearance, inside the sacrificial rim.
    def tab(x,z):
        a=.83
        return x*cos(a)+z*sin(a),-THIGH-x*sin(a)+z*cos(a)
    p.panel([tab(x,z) for x,z in [(-11,14),(-10,26),(-6,34),(0,37),(7,33),(10,16)]],
            1,75.9*s,79.6*s,'case',1.05,2.4)
    p.panel([tab(x,z) for x,z in [(-7,20),(-6,30),(0,34.7),(5,30),(7,20)]],
            1,79.25*s,80.33*s,'ivory' if s>0 else 'petrol',.43,1.35,1.35)
    x,z=tab(0,23.7)
    p.bolt((x,s*80.3,z),d,3.1,'iron')
    for a in (2.,4.1):
        w=V((sin(a),0,cos(a)))
        p.bolt(c+d*79.24+w*16.,d,2.08,'iron')
    # Shallow stroke gauge on the housing. One broken paint mark so the
    # exposed edge is not a line of equal dots around the knee.
    x,z=tab(-3.,30.4)
    scar(p,(x,80.37*s,z),V((.7,0,-.56)),s*V((-.56,0,-.7)),5.,1.8,'case',92)

def fork_ribs(p,s):
    """Stamped stiffener carries the sweep of the cheek into the thigh.
    It fits between the fixed motor and the distal hatch at all flexions.
    """
    h=-THIGH
    d=Y*s
    p.panel([(2,h+57),(-5,h+89),(4,h+115),(32,h+133),(41,h+116),
             (34,h+66),(24,h+55)],1,45*s,50.1*s,'iron',1.7,5)
    p.panel([(9,h+57.8),(0,h+92),(6,h+108),(29,h+125),(35,h+115),
             (27,h+67),(22,h+57)],1,48.6*s,53.5*s,'petrol',1.54,4.2,
             knocks=((3,h+98,5,1),))
    p.panel([(9,h+83),(12,h+100),(25,h+110),(22,h+84),(17,h+77)],
             1,53.2*s,54.55*s,'case',.54,2.)
    p.panel([(12,h+86),(14,h+98),(22,h+105),(19,h+86)],
             1,54.3*s,55*s,'iron',.24,1.1)
    p.bolt((15,53.5*s,h+66),d,5.5,'nickel',s>0)
    # The machined edges extend only along the leading face.
    p.pin((32,48*s,h+77),(39,48*s,h+114),2.35,'nickel',.74,12)
    for j in range(2):
        p.pin((50-2*j,29*s,h+116-16*j),(50-2*j,-29*s,h+116-16*j),
              4.2,'case' if j else 'nickel',1.,n=14)


def knee(side,s):
    """Cross-roller motor, rotor flanges and fixed fork. Y is common to both links."""
    mount='SHIN_'+side
    d=Y*s
    p=Part('Leg'+side+'.Knee',mount)
    # Machined drums, two rubber expansion gaps under the side cheeks.
    p.revolve((0,0,0),d,[(-52,44),(-51,46),(-48,46),(-47,41),(-38,41),
                  (-34,39),(-31,39),(-29,50),(-27,51),(-24,51),(-23,48),(-20,48),
                  (-19,52),(-16,53),(16,53),(19,52),(20,48),(23,48),(24,51),(27,51),
                  (29,50),(31,39),(34,39),(38,41),(48,41),(48,47),(51,47),(53,44)],
                  ['case','case','case','iron','iron','black','case','case','nickel',
                   'case','black','case','navy','iron','navy','case','black','case','nickel',
                   'case','case','black','case','iron','case','nickel','case'],n=48)
    # Fluid-sealed spindle. Inboard cap can be seen on the rear knee in the master.
    p.washer(-d*49,-d,51,29,9,'iron',1.3,40)
    p.washer(-d*58,-d,47,33,2.5,'case',.48,40)
    p.pin(-d*54,-d*62,31,'navy',1.5,n=32)
    p.washer(-d*62,-d,23,16,2,'case',.45,n=28)
    p.bolt(-d*62,-d,9,'nickel')
    for i in range(4):
        a=TAU*i/4+.31
        p.bolt(-d*60.5+V((38.4*cos(a),0,38.4*sin(a))),-d,3.05,'iron')
    # External servo and chamfered, replaceable impact ring.
    rim='bronze' if s>0 else 'case'
    guard_start=len(p.v)
    p.revolve((0,0,0),d,[(47,44),(47,51.5),(48.3,54),(53,54),(53.5,52),
            (56,52),(57.6,55),(61.6,55),(62.5,54.2),(63.5,54.2),(64.2,55),
            (69,55),(71.6,52.6),(72,51),(72,45),(71.5,43.3),(70.6,42),(68,42),
            (68,40),(48,40)],['iron','case','nickel','iron','black',rim,rim,'copper' if s>0 else 'iron',
            'iron',rim,rim,rim,rim,rim,'nickel','iron','black','black','iron','iron'],n=112 if s>0 else 64,closed=True)
    if s>0:
        bruise_guard(p,guard_start)
    p.washer(d*49,d,40.8,17.45,21,'navy',1.5,n=44)
    p.washer(d*69,d,29,18,3,'iron',.75,36)
    knee_stack(p,s)
    for i in range(6):
        a=i*pi/3+.15
        c=V((34.8*cos(a),70*s,34.8*sin(a)))
        p.bolt(c,d,3.43,'nickel' if i!=3 else 'case')
    # Paired tool cut-outs, rotated away from the guard.
    for i in range(3):
        a=i*TAU/3+.14
        c=d*72.1+V((47.3*cos(a),0,47.3*sin(a)))
        p.pin(c-d*.6,c,2.35,'iron',.21,n=10)
    if s==1:
        chafe(p,(37.,64.,39.),(.75,.41,.72),X-Z,36.,10.,823,
              ('case','nickel','primer','copper','nickel','nickel'),16)
        for i in range(6):
            scar(p,(43.3-i*1.09,72.05+i*.012,19+i*2),-X*.53+Z*.85,
                 X*.85+Z*.53,9+i,1.6 if i==3 else .83,'nickel' if i%2 else 'case',i)
        # A hand-applied inspection stripe runs across one head and its rim.
        for x0,x1,y0 in ((28,30,70.23),(31,38,71.18),(39,41,70.7),(43.9,51,72.1)):
            p.pin((x0,y0,x0*.151),(x1,y0,x1*.151+.31),1.15,'ivory',.21,n=8)
    p.finish()

    p=Part('Leg'+side+'.Fork','THIGH_'+side)
    h=-THIGH
    # Twin ears seat in the two reduced-diameter intervals of the spindle.
    for k in (-1,1):
        p.washer((0,31*k,h),Y*k,51,41.5,15,'case',1.5,40)
        p.washer((0,45.2*k,h),Y*k,52,46.7,1.5,'nickel',.3,36)
        p.panel([(-13,h+46),(-10,h+106),(24,h+151),(48,h+121),
                 (37,h+53),(25,h+38)],1,31*k,46*k,'case',2.6,6)
        if k!=s:
            p.bolt((14,k*46,h+64),Y*k,5.4,'iron')
            p.pin((27,47*k,h+62),(33,47*k,h+100),2.1,'nickel',.5,n=8)
    fork_ribs(p,s)
    knee_output(p,s)
    p.finish()

def roll_profile(w,h,r,n=5):
    # Positive winding. Enter tangent to the lower long edge.
    pts=[]
    for j,(x,y) in enumerate(((w,-h),(w,h),(-w,h),(-w,-h))):
        for k in range(n+1):
            a=pi*.5*(j-1+k/n)
            pts.append((x-math.copysign(r,x)+r*cos(a),y-math.copysign(r,y)+r*sin(a)))
    return pts

def calf(side,s):
    p=Part('Leg'+side+'.Shin','SHIN_'+side)
    # The fixed tongue only enters the centre 50 mm of the motor, between the two ears.
    p.panel([(-21,-42),(27,-38),(46,-64),(55,-93),(37,-192),(-22,-205),(-38,-132)],1,-24,24,'case',4,10)
    # Cast shank under removable cooling fairings.
    p.panel([(-43,-102),(-12,-59),(33,-58),(61,-86),(58,-155),(35,-202),(-15,-197),(-48,-152)],1,-44,44,'iron',4.3,8)
    # Curved leading face. A stepped back edge leaves a dark joint below the kneecap.
    stations=[(-209,30,14,29,7),(-207,30,17,32,8),(-200,31,19,34,9),
              (-168,39,24,43,12),(-154,40,25,45,13),(-113,42,28,47,15),
              (-96,42,28,47,16),(-78,39,26,45,13),(-61,34,21,35,10),(-59,34,18,33,9)]
    p.skin([[(x+dx,y,z) for dx,y in roll_profile(w,h,r)] for z,x,w,h,r in stations],
           'petrol',[.2,1,.7,.15,.5,.14,.6,.15,.8,.88])
    # Narrow replaceable face shield with no sharp corners on the forward edge.
    stations=[(-194,39,12,26,6),(-191,39,15,28,7),(-177,46,15,30,7),
              (-148,52,17,34,12),(-95,55,19,37,14),(-80,51,18,32,12),
              (-70,47,17,28,8),(-68,47,15,26,7)]
    p.skin([[(x+dx,y,z) for dx,y in roll_profile(w,h,r)] for z,x,w,h,r in stations],
           'jade',[.45,1.,.28,.16,.12,.26,.9,.6])
    outer=[(-46,-93),(-10,-60),(22,-71),(41,-117),(45,-170),(10,-205),(-44,-162)]
    p.panel(outer,1,-49,49,'petrol',3.5,7)
    for k in (-1,1):
        p.panel([(-45,-96),(-14,-66),(20,-75),(36,-113),(42,-169),(10,-199),(-42,-162)],
                1,46*k,54*k,'jade' if k==s else 'petrol',2.3,7,
                knocks=((35,-116,7.2,1.5),(26,-183,4.3,1.2)) if k==s else ((33,-180,5.7,1.4),))
        p.bolt((30,54*k,-162),k*Y,3.65,'case',k==s)
        p.panel([(2,-183),(12,-193),(26,-177),(12,-179)],1,k*53.94,k*54.4,'ocher' if k==s else 'ivory',.16,1.)
    # Rear face of cover visible on the lifted leg. The stowed connector has no open pins.
    d=-Y*s
    p.panel([(-36,-109),(-13,-80),(14,-89),(22,-141),(-3,-163),(-30,-148)],1,-52*s,-57*s,'case',1.5,6)
    p.pin((-5,-56*s,-120),(-5,-61*s,-120),24,'black',1.2,n=26)
    p.washer((-5,-61*s,-120),d,20,13,4.3,'case',.85,22)
    p.pin((-5,-59*s,-120),(-5,-64*s,-120),12,'iron',1,n=8)
    p.pin((-5,-64*s,-120),(-5,-66*s,-120),7.5,'copper',.6,n=14)
    for x,z in ((-11,-89),(5,-148)):p.bolt((x,-57*s,z),d,3,'nickel')
    # Front nose carries a narrow dark sacrificial rubber skid.
    p.panel([(-17,-96),(17,-96),(19,-110),(15,-138),(-15,-138),(-19,-110)],0,68,73.6,'navy',1.,5.,.7)
    for j in (-1,1):
        p.bolt((73.7,11*j,-107),X,3.5,'case')
    if s>0:
        # The leading guard takes the first scrape. Preserve unbroken
        # enamel over the neighbouring raised area of the casting.
        chafe(p,(62,29,-95),(.91,.56,.16),Z-.25*Y,31,11,993,
              ('case','primer','iron','nickel','nickel','case'),20)
        chafe(p,(64,16,-144),(.88,.34,-.18),Z-.16*Y,32,14,994,
              ('slate','iron','case','primer','jade'),15)
    # Fixed portion of the azimuth race.
    p.pin((0,0,-170),(0,0,-SHIN+183),31,'iron',3,n=36)
    p.washer((0,0,-SHIN+181.4),Z,34,14,10,'nickel',1.3,n=40)
    # The load tube is dry only between the two travel limits. A narrow
    # brown witness ring is left where the lower seal stops.
    tube=[(15,13,'case'),(16,14.25,'case'),(39,14.42,'iron'),(44,14.52,'black'),
          (48,14.6,'copper'),(49.6,14.58,'case'),(50.12,14.57,'chrome'),
          (118.3,14.57,'nickel'),(119.2,14.68,'iron'),(121,14.76,'case'),
          (126,15.52,'case'),(SHIN-213,15.7,'iron'),(SHIN-210,15.17,'iron')]
    p.revolve(-Z*SHIN,Z,[(z,r) for z,r,_ in tube],[m for _,_,m in tube],n=40)
    # Wiper bellows and bright locking ring above the kingpin. The grooves
    # keep the radial scale readable even when the toe is in shadow.
    u=Z*(151-SHIN)
    p.revolve(u,Z,[(-31,16.2),(-30,17.9),(-27,18.7),(-25,16.6),(-23,16.6),
              (-21,18.8),(-17,18.8),(-15,16.6),(-13,16.6),(-11,18.8),
              (-7,18.8),(-5,16.6),(-3,16.6),(-1,19.0),(4,19.0),(5,18.2)],
              ['case','case','iron','black','vinyl','vinyl','vinyl','black','vinyl',
               'vinyl','vinyl','black','vinyl','iron','iron'],n=24)
    p.washer(u-30*Z,Z,18.6,15.8,3,'nickel',.48,26)
    u=Z*(47-SHIN)
    p.washer(u-Z*4,Z,15.32,13.6,2.9,'copper',.36,26)
    p.pin(u-Z*21,u-4*Z,17.35,'case',1.5,n=26,r2=15.72)
    p.washer(u-Z*23,Z,17.6,13.,4,'iron',.7,26)
    p.ball((0,0,-SHIN),24,'case',28,16)
    p.finish()
    vent(side,s)

def vent(side,s):
    p=Part('Leg'+side+'.Extractor','SHIN_'+side)
    # Sloped pressed lip winds back down into a real dark recess.
    rows=[(52,29,45,9),(55,33,48,11),(58,33,48,11),(61,32,47,11),(62,30,45,9),
          (62,24,38,6),(61,23,37,6),(59,22,36,5),(54.3,22,36,5),(52,22,36,5)]
    loops=[]
    for y,w,h,r in rows:
        loops.append([(-8+x-.045*z,y*s,-123+z) for x,z in roll_profile(w,h,r,4)])
    lip='ivory' if s==1 else 'case'
    p.skin(loops,['iron','case',lip,lip,lip,'nickel','iron','iron','black','black'],
           [.18,.70,.72,1.,.78,.58,.71,.64,.05,.1],caps=False,flip=s==1,closed=True)
    p.box((-8,54*s,-123),(50,1.8,77),'black',.6,4,1)
    for j in range(6):
        x=-24+j*6
        p.box((x,55*s,-123),(1.6,2.,69),'iron',.4,.5,1)
    for j in range(VENTS):
        z=-94-j*14.3
        # Jalousie blades cast their own shadows down into the grille.
        start=len(p.v)
        p.panel([(55*s,z+3.8),(64*s,z),(64*s,z-3.0),(55*s,z-.4)],0,
                -29.5+j*.4,12.5+j*.45,'case' if j<3 else 'slate',.6,1.3)
        p.pin((-28+j*.4,64*s,z-.35),(11+j*.45,64*s,z-.35),.82,
              'nickel' if j<3 else 'copper',.22,n=8)
        if j==3 and s==1:
            # A diagonal set in the soft louvre where a stray hit caught it.
            for i in range(start,len(p.v)):
                x,y,z0=p.v[i]
                d=B.ramp(y,.055,.064)*B.ramp(x,-.029,.012)
                p.v[i]=(x,y-.00165*d,z0-.00384*d)
    rng=random.Random(SEED+s*33)
    for j in range(13):
        x=rng.uniform(-24,10)
        scar(p,(x,s*(62.05+j*.004),-164+rng.uniform(-.9,.9)),Z,-s*X,
             rng.uniform(2,7),rng.uniform(.35,2.2),'primer' if j%4 else 'iron',j)
    # The edge below the vent holds a dark, dirt-caught patch, swept
    # back across the lip of the leading leg.
    chafe(p,(8.,61.*s,-164.),(-.1,s,-.24),X-.15*Z,22.,6.6,604+s,
          ('iron','case','primer','primer','black'),13)
    for x,z in [(-9,-81),(-1,-165)]:p.bolt((x,62*s,z),s*Y,2.65,'iron')
    p.finish()

def launch_inserts(side,ankle):
    """The split-step starts during S5 and is replayed in S6. A launch
    on an integer S5 frame can lie between two S6 keys. Cancel just the tiny
    premature motion of the boot anchor up to lift-off. Ends of the drives
    still follow their mounts and all existing transform keys are preserved.
    """
    label='BOOT_'+side
    inserts=[]
    for takeoff,landing,*_ in B.STEPS[T,side]:
        if takeoff==landing:continue
        t=B.T(takeoff)
        if not B.now(0)<t<B.now(B.N+1):continue
        f=B.local(B.SHOT,t)
        if min(abs(f-k) for k in POSES)<.0102:continue
        i=max(k for k in POSES if k<f)
        j=min(k for k in POSES if k>f)
        alpha=(f-i)/(j-i)
        p0,q0=POSES[i][label];p1,q1=POSES[j][label]
        ref=p0.lerp(p1,alpha)
        anchor=q0.slerp(q1,alpha)
        foot,rotation=B.pose(T,t)[label]
        loc=anchor.inverted()@(foot-ref+rotation@ankle)
        inserts.append((f,loc,anchor.inverted()@rotation))
    return inserts

def ankle_mounts(side):
    """Torque tube and twin electric jacks on a rotary race.
    The ankle centre, soles, and grounded poses all belong to the shared rig.
    The right shoe hits its mechanical flex stop once while free of the floor
    (S3 kick); the added pitch lives entirely about the prescribed ankle pin.
    """
    label='Leg'+side
    a=V((AX,0,AZ))
    plate=empty(label+'.FootRoll','BOOT_'+side,a)
    bed=empty(label+'.SoleFrame',plate,-a)
    swivel=empty(label+'.Azimuth','SHIN_'+side,(0,0,-SHIN))
    weights=[]
    rolls=[]
    for f,pose in POSES.items():
        t=B.now(f)
        angle=0 if side=='L' else B.curve(t,*KICK_STOP)
        pitch=Q(Y,radians(angle))
        foot=pose['BOOT_'+side][1]@pitch
        shank=pose['SHIN_'+side][1]
        # Parallel transport about the tilt axis: no twist load on the pair
        # of rod ends, even when the trailing hip turns fully out.
        sw=(foot@Z).rotation_difference(shank@Z)@foot
        weights.append((f,V((0,0,-SHIN*.001)),shank.inverted()@sw))
        rolls.append((f,a*.001,pitch))
    B.keyposes(swivel,weights)
    extra=launch_inserts(side,a*.001)
    rolls=sorted(rolls+extra,key=lambda row:row[0])
    if extra or any(q.angle>.00001 for _,_,q in rolls):
        B.keyposes(plate,rolls)
    return bed,swivel,travel(side,1,weights,rolls)

def ankle_links(side,bed,swivel,measured):
    p=Part('Leg'+side+'.Spider',swivel)
    p.washer((0,0,158),Z,33,15,21,'iron',2,n=44)
    p.washer((0,0,177),Z,34,15,4,'nickel',.6,n=44)
    p.panel([(-43,-45),(-16,-51),(14,-29),(24,0),(14,29),(-16,51),(-43,45)],2,157,176,'case',2.8,5)
    # The two jacks have unequal throw. The outstretched rear ankle
    # keeps at least 18 mm of the longer rod in its guide at full reach.
    for name,k,sleeve,rod in ANKLE_LINKS:
        p.bolt((-26,k*37,176),Z,6,'case')
        strut('Leg'+side+'.Link'+name,swivel,(-26,37*k,156),
              bed,(AX-18,46*k,AZ+6),sleeve,rod,10.8,measured if k==1 else None)
    p.finish()

# Run the cable oscillator on a uniform grid of story seconds, starting
# before each shot. The same part has the same state across a cut or replay.
def support_samples():
    i0=math.floor(min(B.now(f) for f in POSES)*CABLE_RATE)-101
    i1=math.ceil(max(B.now(f) for f in POSES)*CABLE_RATE)+2
    return {i:B.pose(T,i/CABLE_RATE) for i in range(i0-1,i1+2)}

def oscillator(parent,history,w,decay,limits,axes=(0,1)):
    dt=1./CABLE_RATE
    s=V((0.,0.,0.)); vel=V((0.,0.,0.))
    values={}
    for t in range(min(history)+1,max(history)):
        q=SUPPORTS[t][parent][1]
        acc=q.inverted()@((history[t+1]-history[t]*2+history[t-1])*(CABLE_RATE**2))
        # Two semi-implicit substeps per measured acceleration sample.
        for _ in range(2):
            vel-=((acc*.48)+(w*w)*s+(2*w*decay)*vel)*(.5*dt)
            s+=vel*(.5*dt)
        values[t]=tuple(math.tanh(s[axes[k]]/cap) for k,cap in enumerate(limits))
    return values

def service_slack(o):
    """Bounce in the two protected service loops, integrated in story
    seconds from their own mounting points. Neither gland moves. Force the
    crimp to follow the centre of its pair rather than stretching it.
    """
    o.shape_key_add(name='Laid up')
    data=o.data.shape_keys
    data.name=o.name+'.Service'
    for side,s in LEGS:
        c=V((.022,s*.111,.148))
        history={t:a+q@c for t,pose in SUPPORTS.items() for a,q in [pose['CHEST']]}
        w=TAU*(10.4 if s>0 else 11.7)
        values=oscillator('CHEST',history,w,.36,(.0028,.0019),axes=(0,2))
        for ax,(d,limit) in enumerate(((X,.0028),(Z,.0019))):
            # The preceding channel already holds its last sample. Build
            # from rest so the opposite loop is independent across cuts.
            key=o.shape_key_add(name=('Bow ' if ax==0 else 'Rise ')+side,from_mix=False)
            key.slider_min=-1
            for i,vert in enumerate(o.data.vertices):
                x,y,z=vert.co
                k=B.ramp(s*y,.091,.106)*(1.-B.ramp(s*y,.117,.135))*B.ramp(z,.129,.142)
                if k:key.data[i].co=vert.co+d*(limit*k)
            sample_cable(key,values,ax)
    B.linear(data)

def sample_cable(key,values,axis):
    for f in POSES:
        t=B.now(f)*CABLE_RATE
        k=math.floor(t)
        key.value=B.mix(values[k][axis],values[k+1][axis],t-k)
        key.keyframe_insert('value',frame=f)

def cable_give(o,parent,path,upper):
    """Small lag of a protected cable between fixed bands. Drive the first
    bending mode with the actual mount acceleration. Every value lives on a
    shape key. The repair rides with the harness and the clamps stay still.
    """
    # Span ends coincide with the inner faces of two saddle clips.
    i,j=(3,5) if upper else (2,4)
    c=path[i+1]*.001
    za=path[i].z*.001-.0057
    zb=path[j].z*.001+.0057
    history={t:a+q@c for t,pose in SUPPORTS.items() for a,q in [pose[parent]]}
    w=TAU*(12.5 if upper else 15.)
    decay=(.32 if upper else .39)
    limits=(.0036,.00255) if upper else (.00227,.0016)
    values=oscillator(parent,history,w,decay,limits)
    o.shape_key_add(name='Anchored')
    data=o.data.shape_keys
    data.name=o.name+'.Lag'
    coords=[(i,v.co.copy()) for i,v in enumerate(o.data.vertices) if zb<v.co.z<za]
    for axis,cap in enumerate(limits):
        key=o.shape_key_add(name=('Lead bend','Lateral bow')[axis],from_mix=False)
        key.slider_min=-1
        for i,c in coords:
            u=(c.z-zb)/(za-zb)
            disp=cap*(16*u*u*(1-u)*(1-u))
            key.data[i].co=c+disp*(X if axis==0 else Y)
        sample_cable(key,values,axis)
    B.linear(data)

def harness(side,s,upper):
    """Paired power/return run, strain reliefs and pressed saddles. The short
    heat repair and four waxed lacings are confined to the racket thigh."""
    parent=('THIGH_' if upper else 'SHIN_')+side
    p=Part('Leg'+side+('.Power' if upper else '.Encoder'),parent)
    path=[(-34,34,-40),(-47,40,-63),(-66,38,-98),(-70,36,-146),(-66,32,-207),
          (-55,36,-245),(-39,30,-275)] if upper else [(-15,18,-62),(-42,19,-80),
          (-59,16,-108),(-63,18,-137),(-56,16,-175),(-40,14,-190),(-19,11,-197)]
    path=[V((x,y*s,z)) for x,y,z in path]
    if upper and s>0:
        # Repair leaves the two conductors clear of the back of the servo
        # hatch. Outer sheath carries both back under the shoulder of the die.
        path[3]=V((-72,46,-146))
        path[4]=V((-68,41,-207))
    return_path=[q+Y*s*8.45+X*(1.5*cos(i*1.4)) for i,q in enumerate(path)]
    if upper and s>0:
        for n in (3,4):return_path[n]+=Y*1.53
    wire=p.hose(path,5.95,'vinyl',12)
    pilot=p.hose(return_path,2.36,'ocher' if upper else 'copper',10)
    for i in ((2,3,5) if upper else (2,4)):
        axis=(path[i+1]-path[i-1]).normalized()
        q=path[i]+Y*s*2
        p.tie(path[i],return_path[i],axis,6.15,2.5,6.4,'case' if i!=3 else 'iron')
        # A short cast standoff and a serrated nut on the dry side.
        p.pin(q+X*5,q+X*(36 if upper and i==5 else 27),3.5,'case',.5,n=8)
        p.pin(q+X*6,q+X*9,5.3,'iron',.6,n=8)
    # Three detachable shielded plugs per leg, and a moulded grommet on the calf.
    for i in ([0,-1] if upper else [0]):
        axis=(path[1]-path[0]).normalized() if i==0 else (path[-2]-path[-1]).normalized()
        q=path[i]+Y*(2*s)
        p.pin(q-axis*10,q+axis*10,11,'case',1.3,n=8)
        p.washer(q+axis*8,axis,11.2,6.4,6,'nickel',.6,n=16)
        p.washer(q+axis*14,axis,10.4,6.1,7,'black',.58,n=16)
        for j in range(2):
            p.washer(q+axis*(21+j*3),axis,9.6-j*.4,5.7,1.5,'iron',.32,n=16)
    if not upper:
        q=path[-1]+Y*(s*1.7)
        axis=(path[-2]-path[-1]).normalized()
        p.pin(q-axis*3,q+axis*14,12,'case',1.6,n=14)
        p.pin(q+axis*12,q+axis*19,10.5,'black',.8,n=14)
        p.washer(q+axis*19,axis,10.3,5.5,3.2,'nickel',.4,n=14)
    if upper and side=='L':
        # Shrunken sleeve and four closed waxed ties. Follow the same
        # centreline as the two leads, so no cuff stands off the insulation.
        def on(guide,u):
            i=15+int(u)
            return guide[i].lerp(guide[i+1],u-int(u))
        a,b=on(wire,.49),on(wire,3.46)
        p.hose([a,wire[16],wire[17],wire[18],b],7.38,'black',14,3)
        stitches=[]
        for i in range(LOOM_REPAIR_TIES):
            u=1.03+i*LACE_PITCH/11.2
            v0,v1=on(wire,u),on(pilot,u)
            d=(on(wire,u+.12)-on(wire,u-.12)).normalized()
            p.tie(v0,v1,d,7.49,2.55,2.34,'ivory',.88)
            stitches.append(v0+Y*4.41-X*6.51)
        p.hose(stitches,1.28,'ivory',8,3)
        p.ball(stitches[-1],1.93,'ivory',9,6)
    o=p.finish()
    cable_give(o,parent,path,upper)

def wear_toe(p,deck=False):
    """A sanded flat on the old braking shoe. Press the nose against a
    plane normal to the skid at the loaded pose. Thin features retain gauge.
    """
    direction=SLIDE_LOCAL
    for i,a in enumerate(p.v):
        if a[0]<.12: continue
        grade=B.ramp(a[2],.030,.071)
        limit=(.1428 if deck else .1372)+grade*.005
        depth=V(a).dot(direction)-limit
        if depth<=0:continue
        p.v[i]=tuple(V(a)-direction*(.78*depth))
        p.w[i]=max(p.w[i],B.ramp(depth,.0003,.0037)*1.34)

def rubbed_wall(p,side,s):
    """Rubbed gum on a curved bumper. Sample the mould surface under
    each mark in the undeformed shoe, then let the shoe flex as a unit.
    """
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(p.v,p.f)
    rng=random.Random(SEED+214*s)
    # A few slivers of pale fresh rubber exposed beside older black marks.
    for i in range(21 if side=='L' else 8):
        lead=side=='L' and i<15
        u=rng.uniform(75,102) if lead else rng.uniform(-121,-85)
        z=rng.uniform(18,24) if lead else rng.uniform(20.5,32)
        a=V((u,s*110,z))
        d=SLIDE_LOCAL-.061*Z if lead else X+.075*Z
        w=rng.uniform(.61,2.7)
        ll=rng.uniform(16,55) if lead else rng.uniform(7,24)
        across=d.cross(Y*s)
        tone=rng.choice(('rubber','rubber','buff','rubber','slate')) if lead else 'rubber'
        if i==2:
            w=3.5;ll=49;tone='slate'
        prev=None
        for j in range(22):
            t=j/21
            c=a+d*(ll*(t-.5))+across*rng.uniform(-.36,.36)
            pts=[]
            for k in (-1,1):
                b=c+k*across*w*(.08+sin(pi*t))**.65*rng.uniform(.24,.68)
                hit=tree.ray_cast(b*.001,-s*Y,.09)[0]
                if hit is None:break
                pts.append(hit*1000+s*Y*(.134+i*.009))
            if len(pts)<2:
                prev=None
                continue
            ids=p.points(pts)
            if prev and rng.random()>.12:
                p.face([prev[0],prev[1],ids[1],ids[0]],tone,False)
            prev=ids

def sole_width(x,k):
    """Rounded profile and pronounced instep hollow. k is positive outboard."""
    xo=abs(min(x,0))
    if x < -111:
        return 55.6*sqrt(max(.001,1-((xo-111)/39.)**2))
    if x > 94:
        return 59.6*sqrt(max(.001,1-((x-94)/56.)**2))
    return B.pchip(((-111,55.6),(-86,56.8),(-62,55.),(-20,51.5 if k>0 else 45.5),
                    (9,53.8 if k>0 else 48.),(60,59.),(94,59.6)),x)[0]

def rocker(x):
    # Cambered at the instep, rolled up at the toe.
    return B.pchip(((-150,5.3),(-128,0.),(-69,0.),(-25,6.4),(20,2.),
                    (49,0.),(101,0.),(129,2.4),(150,11.8)),x)[0]

def footprint(side,s,bed):
    """Two cured compounds. The chamfer at the outsole follows the relief
    between the lugs and the band of blown rubber above it has a softer edge.
    Keep the rubber that can shear between ground and carbon plate.
    """
    p=Part('Leg'+side+'.Sole',bed)
    half=BOOT.x*.5
    # Mould vents, flex points and arches. The two end lugs roll up at the corners.
    gaps=(-109,-71,-14,49,100)
    lengths=(7.,5.,7.,6.,5.)
    knots=[-149.92,-149,-147.5,-145,-141,-136,-130,-123,-118,-95,-84,-59,-48,-37,
           -26,0,12,23,35,61,74,85,111,116,124,131,137,142,146,148,149.6]
    for x in gaps:
        knots.extend([x+i for i in (-8,-5,-3.3,-2,-1,0,1,2,3.3,5,8)])
    knots=sorted(set(knots))
    def surface(rings,m,deck=False):
        loops=[]
        for z,under,falloff in rings:
            pts=[]
            for k in (-1,1):
                for x in knots[::(-k)]:
                    w=sole_width(x,k*s)
                    end=min(1,w/32)
                    nick=1.55 if s==k==1 and x>101 else 0
                    edge=w*(1-under/(BOOT.y/2))-nick*(.35+.65*end)
                    # Four of the walls left round. The fifth has a ragged gouge
                    # below the left toe, where the old wrap was pulled off.
                    zz=z+falloff*rocker(x)
                    xx=x*(1-under/half)
                    if not deck:
                        arch=math.exp(-((x+27.)/29.)**2)
                        toe=B.ramp(x,87,125)
                        heel=B.ramp(-x,67,122)
                        zz+=((2.1*heel+2.5*toe-3.2*arch)*B.ramp(z,13,24)*
                             (1-B.ramp(z,29,37)))
                        edge+=end*(heel*.64+toe*.42)*B.ramp(z,22,26)*(1-B.ramp(z,31,37))
                        for j,(at,width) in enumerate(zip(gaps,lengths)):
                            if abs(x-at)>8:continue
                            a=B.ramp(z,12,19)
                            c=1.-B.ramp(z,18,24)
                            # The top of each mould release is closed and radiused.
                            xx+=a*c*(-1.5 if j<3 else 1.1)
                            r=abs(x-at)/(1.-a*.33)
                            depth=(1.-B.ramp(r,.9,width))*(3.8 if j!=2 else 5.4)
                            edge-=c*depth
                            zz+=c*depth*.41
                        if k==s:
                            for at,amount,spread in ((116,1.16,9),(123,1.68,7),(-136,1.3,12)):
                                knock=(1.-B.ramp(abs(x-at),0.,spread))**1.35
                                edge-=amount*knock*B.ramp(z,12,16)*(1-B.ramp(z,22,25))
                                zz+=knock*amount*.6*(1-B.ramp(z,24,29))
                    pts.append((xx,k*max(.5,edge),zz))
            loops.append(pts)
        p.skin(loops,m)
    surface([(10,6,.98),(10.5,3.5,.98),(12.2,1.9,.91),(14,1.4,.87),(15,.3,.86),
             (17.5,.15,.81),(20.4,.40,.74),(21.3,.82,.7),(22.1,1.62,.66),
             (23.7,1.82,.62),(24.4,.92,.59),(25.5,.05,.57),(27.5,-.19,.53),
             (29.1,0,.49),(30.1,.82,.45),(30.8,1.25,.43),(31.7,.63,.41),
             (34,1.04,.33),(36.4,3,.24),(37,5,.2)],
            ['rubber','rubber','rubber','gum','gum','gum','gum','rubber','rubber',
             'rubber','buff','buff','buff','buff','gum','gum','buff','buff','gum'])
    surface([(36.6,4,.2),(37,2.6,.2),(38,2.,.2),(40,2,.18),(41.5,3.,.13),(42,6,.13)],
            ['black','iron','black','iron','case'],True)
    if side=='L':wear_toe(p,True)
    rubbed_wall(p,side,s)
    p.finish()


def tread(side,s,bed):
    """Twelve rubber blocks. The main channels cut through to the dark backing,
    the two sipes through each lug stop at 2.6 mm. All patches share Z=0.
    """
    p=Part('Leg'+side+'.Tread',bed)
    splits=[-146,-103,-62,-4,41,92,146]
    def scallop(i,t):
        lean=[4,-6,-9,-10,8,8,-10][i]
        return splits[i]+t*lean
    for k in (-1,1):
        for i in range(TREADS//2):
            rub=i in (0,5) and k==s
            def section(t,sidebevel,roundoff):
                # Bottom surface in x,z viewed from the side. Siping is
                # angled with a slight chevron to open at the outer edge.
                u=scallop(i,t)+2.52+roundoff
                v=scallop(i+1,t)-2.52-roundoff
                z0=(1.65 if i==2 else (.48 if i==3 else 0.))
                pts=[]; mats=[]
                def sample(x,z,material='gum',bottom=True):
                    w=sole_width(x,k*s)-3.47
                    bite=(.49 if rub else 1.)*B.ramp(t,.76,1.)*B.ramp(z,0.,2.)
                    y=k*(1.78+t*w-min(2.32,z*.87)*bite)
                    wear=3.72*B.ramp(abs(y),29,55)*B.ramp(abs(x),96,140) if rub else 0.
                    # Mildly rolled toe. The heel pad and forefoot remain flat.
                    z+=max(0,rocker(x)-(.38+2.5*B.ramp(138-abs(x),4,23)))
                    if bottom:z+=z0+wear+sidebevel
                    pts.append((x,y,z));mats.append(material)
                sample(u+.45,15.3,'rubber',False)
                sample(u,8.55,'rubber',False)
                sample(u,2)
                sample(u+.56,.48)
                sample(u+1.81,0)
                for h in (.32,.67):
                    p0=u+(v-u)*(h+.044*abs(2*t-1)+.023*sin(8.3*t))
                    relief=(2.6 if not rub else 2.07)+B.ramp(t,.72,1.)*(3.6 if not rub else 2.27)
                    sample(p0-1.9,0)
                    sample(p0-1.05,.17,'rubber')
                    sample(p0-.56,relief-.25,'rubber')
                    sample(p0-.38,relief,'rubber')
                    sample(p0+.33,relief,'rubber')
                    sample(p0+.54,relief-.21,'rubber')
                    sample(p0+1.05,.16)
                    sample(p0+1.9,0)
                sample(v-1.81,0)
                sample(v-.49,.46)
                sample(v,2)
                sample(v,8.55,'rubber',False)
                sample(v-.47,15.3,'rubber',False)
                return p.points(pts),mats
            prev=None
            for t,b,r in [(0,1.41,2.55),(.013,.47,.91),(.033,0,.14),(.085,0,0),
                    (.24,0,0),(.48,0,0),(.71,0,0),(.85,0,0),(.938,0,.1),
                    (.973,.40,.68),(.993,1.35,1.6),(1.,2.64 if rub else 2.,2.55)]:
                cur,m=section(t,b,r)
                if prev is None:p.face(cur if k>0 else cur[::-1],'rubber',False)
                else:
                    for j in range(len(cur)):
                        quad=(prev[j-1],prev[j],cur[j],cur[j-1])
                        p.face(quad if k<0 else quad[::-1],m[j-1])
                prev=cur
            p.face(cur[::-1] if k>0 else cur,'gum',False)
    p.finish()

def chafe(p,origin,out,along,length,width,seed,tones,passes=21):
    """A strip polished through successive paint layers. Trace real geometry
    so that the contact splits at a gasket, rolls around the lip and stops at
    the fillet. Frame is the worn component before it flexes.
    """
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(p.v,p.f)
    n=v(out).normalized()
    u=(v(along)-n*n.dot(v(along))).normalized()
    w=n.cross(u)
    rng=random.Random(seed+SEED)
    for j in range(passes):
        q=(rng.uniform(-1.,1.) if j else 0.)
        f=math.sqrt(1.-q*q)
        t0=rng.uniform(-.5,-.04)*f
        t1=rng.uniform(.0,.51)*f
        wide=rng.uniform(.65,2.3)*(.35+.86*f)
        if j==0:t0,t1,wide=-.38,.46,width*.43
        if j==1:t0,t1,wide=-.5,.33,width*.22
        gap=.075 if j<2 else .19
        prev=None
        m=tones[0] if j<2 else rng.choice(tones)
        d=rng.uniform(-.043,.043)
        step=max(6,round(length*(t1-t0)*.84))
        for i in range(step+1):
            t=i/step
            at=v(origin)+u*length*B.mix(t0,t1,t)+w*(q*width*.5+length*t*d+rng.uniform(-.65,.65))
            b=wide*(.04+sin(pi*t)**.47)
            row=[]
            for k in (-1,1):
                aim=at+w*k*b*rng.uniform(.18,.73)+n*27
                hit,normal,_,d0=tree.ray_cast(aim*.001,-n,.056)
                if hit is None or normal.dot(n)<.32:
                    row=[]
                    break
                row.append(hit*1000+n*(.135+.008*j))
            if not row or rng.random()<gap:
                prev=None
                continue
            ids=p.points(row)
            if prev and max((row[i]-old[i]).length for i in (0,1))<max(3.,b*.75):
                p.face([prev[0],ids[0],ids[1],prev[1]],m,False)
            prev=ids
            old=row

def toe_guard(p,s):
    """Formed runner around the outer leading edge with a replaceable
    strip and two dissimilar rivets. Use an unpainted lip at the worn nose.
    """
    # Mount the scuff plate on the sloping top face.
    start=len(p.v)
    outline=[(-20,-35),(-15,-42),(4,-42),(14,-28),(15,28),(7,42),(-18,42),
             (-21,32),(-16,22),(-16,-23)]
    p.panel(outline,2,-3.,1.4,'iron',1.1,4.)
    p.panel([(-18,-34),(-13,-40),(3,-40),(12,-27),(13,27),(6,40),(-15,40),
             (-18,33),(-14,22),(-14,-23)],2,.45,4.2,
             'jade' if s==1 else 'petrol',1.2,4,1.32,knocks=((13,12,6,1.05),))
    for k in (-1,1):
        p.bolt((-7,k*30.,4.2),Z,3.95,'case' if k==s else 'nickel',k==s)
    for k in (-1,1):
        p.panel([(3,k*23),(9,k*15),(9,k*6),(2,k*16)],2,4.1,4.55,'petrol',.16,1.)
    q=Q(Y,math.atan(3./29))
    for i in range(start,len(p.v)):
        p.v[i]=tuple(V((.100,0,.0775))+q@V(p.v[i]))
    if s>0:
        # Old dark primer, then a handful of newly bright drawn-out chips
        # in the direction of the 35 cm slide on the court.
        chafe(p,(122,15,68),(.75,.24,.84),SLIDE_LOCAL,36,31,141,
              ('primer','case','slate','nickel','nickel','iron'),32)
        chafe(p,(127,-19,65),(.84,-.19,.71),SLIDE_LOCAL,28,16,511,
              ('case','slate','case','iron','nickel'),14)
    else:
        chafe(p,(119,-24,69),(.69,-.37,.88),X,29,15,545,
              ('case','slate','case','iron','nickel'),10)

def sole_brace(p,s):
    """The two split cheeks of the instep leaf are clamped to the
    underside of the foot casting, with the forward eye free to slide.
    """
    k=s
    p.panel([(-28,49),(-16,42),(8,42),(14,46),(6,52),(-13,53)],
            1,k*42,k*52,'iron',1.35,2.9)
    p.panel([(-23,48),(-18,44),(3,44),(9,47),(4,51),(-15,51)],
            1,k*50,k*53,'case',.82,2.6)
    p.pin((-15,k*53.,47.4),(-15,k*54.,47.4),2.9,'nickel',.3,9)
    p.panel([(6,46),(14,43),(32,59),(36,66),(30,68),(25,65)],
            1,k*50,k*54,'petrol',1.45,3.)
    p.inset_screw((16,k*54.,50.7),k*Y,3.65,'nickel')
    # One strike on the heel has taken the paint through to primer.
    if s>0:
        chafe(p,(-108,53,55),(-.13,1,-.18),X+Z*.07,43,15,431,
              ('iron','slate','nickel','primer','primer','black'),20)


def boot(side,s,bed):
    name='Leg'+side
    # The rigid shoe has a spring deck, a tongue of dark ridged elastomer,
    # and separate bumpers at the heel, ball and toe.
    p=Part(name+'.Shoe',bed)
    p.panel([(-138,40),(-79,37),(-8,37),(21,37.3),(104,38),(134,45),(129,59),(78,64),(9,64),
             (-67,81),(-112,85),(-138,67)],1,-42,42,'black',4.3,8)
    # Rear driver housing
    p.panel([(-140,47),(-133,83),(-115,99),(-87,102),(-56,79),(-51,46),(-76,40),(-119,40)],1,-44.3,44.3,'petrol',5,7)
    p.panel([(-140,47),(-134,76),(-119,87),(-82,99),(-54,84),(-26,62),(-64,44),(-117,39)],
            1,-49.6,49.6,'navy',3.2,6)
    # Folded rib over the metatarsal, set slightly higher at the instep.
    p.panel([(-31,44),(-10,66),(25,74),(87,57),(98,38)],1,-43,43,'vinyl',3.,6)
    for j in range(5):
        x=8+j*10.6
        z=72-abs(x-19)*.23
        p.box((x,0,z),(7,72-j*4,7),'slate' if j in (1,4) else 'iron',1.6,2)
    # Hard toe block. More of the cooler primer shows through on the lead foot.
    p.panel([(45,40),(61,64),(76,73),(106,75),(132,62),(136,47),(119,40)],1,-49.5,49.5,'petrol',3.4,8)
    p.panel([(58,52),(64,73),(87,79),(116,76),(132,59),(129,52)],1,-46,46,
            'lagoon',4.3,8,1.15 if s>0 else .86)
    p.panel([(119,-46),(134,-38),(145,-18),(145,20),(135,40),(119,45),(110,28),(110,-28)],2,40,62,
            'navy',3,7,1.15 if s==1 else .88,
            knocks=((145,11,4.,1.04),(142,-24,4.9,1.6)) if s>0 else ((132,41,4.4,1.),))
    for y in (-11,0,11):
        p.box((144.7,y,52.5),(1.4,4,11),'black',.42,1.8,0)
    for k in (-1,1):
        # Replaceable heel cheeks, with a cored bevel and witness to the serviced side.
        p.panel([(-134,50),(-131,75),(-112,88),(-79,102),(-61,94),(-29,64),(-58,52),(-102,42)],
                1,43*k,54*k,'jade',2.6,5,1.14 if k==s else .89,
                knocks=((-115,45,5.1,1.54),(-132,58,4,1.36)) if k==s else ())
        tape=[(-116,65),(-87,84),(-78,74),(-105,56)]
        if k==s:
            tape=[(-115,66),(-107,70.3),(-104,69.5),(-104.6,72.1),(-95,79),
                  (-94,78),(-93,80),(-87,84),(-78,74),(-95,62.8),(-96,64),
                  (-99,61.4),(-105,57),(-109,60.1),(-109.1,62.5),(-112.8,63)]
        p.panel(tape,1,k*53.93,k*54.19,'ivory',.08,.48)
        if k==s:
            rng=random.Random(SEED+31*s)
            for j in range(6):
                scar(p,(-99+rng.uniform(-2,4),k*(54.24+j*.015),67+j*1.46),X+.14*Z,
                     -k*Z,6+rng.uniform(-2,7),rng.uniform(.56,1.43),'jade' if j%2==0 else 'case',j+48)
        for j in range(HEEL_SCREWS//2):
            x,z=((-122,69),(-67,66))[j]
            p.bolt((x,54*k,z),k*Y,4.2,'case' if j or s<0 else 'nickel',s==k and j==0)
        # A little air between the double spring leaves in the instep.
        for j in range(2):
            x=23*j
            p.panel([(-21+x,48),(9+x,67),(23+x,68),(2+x,48),(-8+x,43)],1,k*40,k*(51+j*2),'jade' if j==0 else 'case',1.8,3)
        p.panel([(46,42),(60,65),(88,75),(116,66),(122,51),(98,40)],1,k*45,k*55.6,'jade',2.5,6,1.08,
                knocks=((118,62,5.1,1.53),(104,43,4.15,1.55)) if s==k==1 else ((105,70,3.,.73),))
        # Non-lettered safety tab; a bite missing on the scoop-side.
        sticker=[(60,51),(69,66),(84,68),(94,64),(94,54),(89,51),(68,49)]
        if k==s==1:sticker=[(60,51),(69,66),(84,68),(91,65),(85,61),(89,58),(84,53),(88,51),(68,49)]
        p.panel(sticker,1,k*55.52,k*55.83,'ivory',.09,.5)
        p.panel([(69,56),(74,63),(80,63),(74,56)],1,k*55.8,k*55.96,'petrol',.05,.4)
        for j in range(3):
            x=96+j*6.4
            p.panel([(x,53),(x+3,53),(x+5,62-j),(x+2,62-j)],1,k*55.5,k*56.02,'iron',.19,.9)
        p.bolt((76,k*55.6,45),k*Y,2.5,'case')
    if side=='L':
        rng=random.Random(SEED+81)
        for j in range(19):
            # Traces stop at the broken edge of the replaceable forefoot pad.
            # The longitudinal direction is the skid in sole coordinates.
            tangent=SLIDE_LOCAL
            z=46+j*.68
            high=111+min(4.3,j*.67)-rng.uniform(.8,8)
            ll=min(rng.uniform(8,61),31+j)
            scar(p,(high-.5*ll,56.07+j*.013,z),X*abs(tangent.x)-Z*.058,-Z,ll,
                 rng.uniform(.34,1.76),rng.choice(('primer','iron','nickel','case','case')),j)
        for j in range(3):
            scar(p,(-92,54.39+j*.023,53.5+3*j),X+Z*.11,-Z,40-j*7,3-j*.72,'black',j)
    toe_guard(p,s)
    sole_brace(p,s)
    if side=='L':
        wear_toe(p)
    p.finish()
    ankle_cup(side,s,bed)

def ankle_cup(side,s,bed):
    p=Part('Leg'+side+'.FootJoint',bed)
    # Burnished split cup for the 48 mm ankle ball. The two dark bands
    # are seals, not painted stripes. Leave room for swivel on the kick.
    p.revolve((AX,0,AZ),Z,[(-46,27),(-43,31),(-25,31),(-23,32),
              (-21,33),(-17,33),(-16,30),(-15,30),(-14,31),(-11,31),
              (-9,29),(-9,24),(-9.7,23.1),(-13,21.15),(-16,19),(-19,15.82),
              (-22,11.7),(-24,6.6),(-25.,3.)],
              ['iron','case','iron','case','black','case','iron','nickel','nickel',
               'case','iron','black','iron','iron','iron','iron','black','black'],40)
    for k in (-1,1):
        # Two ball ends sit inside actual bored steel seats. Bias them
        # towards the middle of the open jack cone, measured on both legs.
        p.panel([(-73,66),(-71,80),(-57,89),(-32,88),(-10,77),(-10,61)],
                1,27*k,51.4*k,'iron',2.2,6.)
        p.panel([(-71,70),(-67,80),(-54,87),(-39,84),(-23,67),(-32,60),(-60,60)],
                1,49.5*k,55*k,'petrol',1.7,4.)
        tilt=.3 if s>0 else .55
        stem=V((tilt,.2,sqrt(1.-tilt**2-.04)))
        centre=V((AX-18,k*46,AZ+6))
        p.revolve(centre,stem,[(-23.,11.),(-22.,13.3),(-16.,14.2),(-12.,16.3),
                    (-10.,16.7),(-9.,17.6),(-6.3,18.1),(-5.8,17.45),
                    (-4.,17.45),(-3.2,18.95),(-.5,18.95),(1.1,17.3),(1.5,15.94),
                    (1.,15.6),(-2.,15.6),(-4.,15.2),(-7.,14.),(-10.,12.1),
                    (-12.,10.10),(-14.,6.95),(-15.5,2.9)],
                   ['black','case','iron','case','case','nickel','case',
                    'black','case','case','nickel','iron','black','black','iron',
                    'iron','iron','iron','black','black'],36)
        q=V((AX-22,54.5*k,AZ-25))
        p.washer(q,k*Y,13.7,6.8,4.,'case',.84,n=28)
        p.washer(q+3.85*k*Y,k*Y,12.,8.45,2.14,'nickel',.62,n=28)
        p.pin(q+Y*k*.16,q+Y*k*6.32,8.25,'iron',.5,n=10)
        p.bolt(q+Y*k*6.32,k*Y,4.4,'nickel',k==s)
        if k==s:
            p.pin(q+Y*k*6.05+Z*5.7-X*4.,q+Y*k*6.1+Z*10.-X*6.,1.08,'ocher',.2,8)
    p.finish()


def shoe_compliance(side,bed):
    """Two rubber pads on a common leaf. Wheel the pressure from heel to
    metatarsals through the brake. All motion stays below the ankle pivot.
    The bottom of the contact patch is pinned throughout the loading cycle.
    """
    strikes=[(B.T(b),arc,b) for a,b,x,y,yaw,arc in B.STEPS[T,side] if arc>0]
    def load(t):
        toe=rear=front=0.
        for mark,arc,f in strikes:
            dt=t-mark
            if -.10<dt<.25:
                brake=f==B.BRAKE
                k=1. if brake else (.67 if f in (B.SPLIT,246) else .46)
                toe=max(toe,k*B.ramp(dt,-.061,-.006)*(1-B.ramp(dt,-.004,.024)))
                if brake:
                    rear=max(rear,B.ramp(dt,0.,.015)*(1-B.ramp(dt,.028,.094)))
                    front=max(front,.94*B.ramp(dt,.018,.053)*(1-B.ramp(dt,.071,.141)))
                else:
                    rear=max(rear,k*B.ramp(dt,0.,.031)*(1-B.ramp(dt,.055,.134)))
                    front=max(front,k*B.ramp(dt,0.,.023)*(1-B.ramp(dt,.034,.106)))
        if side=='L':
            # One leg is carrying the body until the recovery. A second,
            # longer squeeze as the front ankle pushes back out of the slide.
            stop=B.T(B.SLIDE_END)
            release=1.-B.ramp(t,stop+.032,B.T(581))
            rear=max(rear,.40*B.ramp(t,B.T(B.BRAKE),B.T(B.PICKUP))*release)
            front=max(front,(.65+.23*B.ramp(t,B.T(B.PICKUP),stop))*
                      B.ramp(t,B.T(B.BRAKE)+.018,B.T(B.PICKUP))*release)
        return toe,rear,front
    keys=[(f,*load(B.now(f))) for f in POSES]
    if not any(max(x,y,z)>0 for f,x,y,z in keys):return
    for ob in bed.children:
        if not ob.name.endswith(('.Tread','.Sole','.Shoe')): continue
        ob.shape_key_add(name='Neutral deck')
        data=ob.data.shape_keys
        data.name=ob.name+'.Travel'
        rotate=ob.shape_key_add(name='Instep spring')
        heel=ob.shape_key_add(name='Heel strike')
        ball=ob.shape_key_add(name='Ball of foot')
        for i,vert in enumerate(ob.data.vertices):
            a=vert.co
            x,y,z=a
            if x>-.024:
                # A 12 mm kick at the nose just before contact. The flexure
                # approaches the rigid heel tangentially behind the first rib.
                angle=radians(4.32)*B.ramp(x,-.024,.036)
                rotate.data[i].co=(-.024+(x+.024)*cos(angle)-(z-.039)*sin(angle),y,
                                    max(0,.039+(x+.024)*sin(angle)+(z-.039)*cos(angle)))
            load_end=B.ramp(x,-.071,.046)
            bias=.88+.12*B.ramp(y*(1 if side=='L' else -1),-.025,.052)
            # The plate is allowed to bow under the fork. It stays keyed to
            # the boot at the shaft, while the heel and toe pads take 4 mm.
            profile=B.ramp(z,0,.032)*(1-B.ramp(z,.042,.077))
            swell=B.ramp(z,0,.012)*(1-B.ramp(z,.022,.036))
            for key,weight,mm in ((heel,1-load_end,4.55),(ball,load_end,3.8)):
                k=weight*bias
                key.data[i].co=(x+k*.0017*profile,y*(1+k*.076*swell),z-k*.001*mm*profile)
        for f,tip,back,fore in keys:
            for key,q in ((rotate,tip),(heel,back),(ball,fore)):
                key.value=q
                key.keyframe_insert('value',frame=f)
        B.linear(data)


def build():
    global COL, POSES, SAVE_ATTITUDE, SLIDE, SLIDE_LOCAL, SUPPORTS
    COL=B.collection('JADE')
    POSES=B.rig_poses(T)
    SUPPORTS=support_samples()
    SAVE_ATTITUDE=B.pose(T,B.T(B.PICKUP))['THIGH_L']
    SLIDE=(B.footmark(T,'L',B.T(B.SLIDE_END))-B.footmark(T,'L',B.T(B.BRAKE))).normalized()
    SLIDE_LOCAL=B.pose(T,B.T(B.PICKUP))['BOOT_L'][1].inverted()@SLIDE
    materials()
    chassis()
    collar()
    shoulder_caps()
    rear_plate()
    quills()
    pelvic_frame()
    waist()
    for side,s in LEGS:
        hip(side,s)
        thigh(side,s)
        knee(side,s)
        calf(side,s)
        bed,swivel,measured=ankle_mounts(side)
        ankle_links(side,bed,swivel,measured)
        harness(side,s,True)
        harness(side,s,False)
        footprint(side,s,bed)
        tread(side,s,bed)
        boot(side,s,bed)
        shoe_compliance(side,bed)
    residue()
    SUPPORTS.clear()
