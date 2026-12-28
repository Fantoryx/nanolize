"""Cotton gauze jersey, sewn patch and canvas shoes.
Use the kit's cut and skin weights as a pattern. The shirt carries its own grain,
ribbing, cuff and pocket, creases under tension and a separately animated hem.
"""
import math
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
from region_boy_tools import *
from region_boy_skin import soft
from region_boy_cast import CASUAL,SHOES,SEED
import base as B
import supplied

RED='C8402F';CREAM='E6D5B0';BINDING='8E2A2A';DENIM='2E4F5B';WASH='3F7A80'
# Source topology of the unmarked 06 jersey. Keep just the fitted pattern.
NECK=2676
SLEEVES=(2639,2712)
SHIRT_HEM=2775
WAIST=3066
POCKET_SIZE=(.070,.080)
PX=18;PZ=20
STITCH_LENGTH=.00316
STITCH_ROWS=2
def wave(g,x,period):return g.math('SINE',g.mul(x,2*pi/period))

def textile(g,w,colour,yarn=.00075,rough=.72,strength=.37,rib=False):
    x,y,z=g.xyz(w)
    weft=g.mad(y,.52,x)
    cells=g.noise(w,1040,2.2,.69)
    crinkle=g.noise(g.vec('MULTIPLY',w,(265.,87.,44.)),1,3.7)
    off=g.mad(crinkle,.00108,-.00054)
    a=wave(g,g.add(weft,off),.00162 if rib else yarn)
    b=wave(g,g.add(z,off),yarn*.92)
    cross=g.mul(a,b)
    weave=g.add(g.mul(cross,.30),g.add(g.mul(.25,a),g.mul(.13,b)))
    # Slubs are thicker where the two loosely twisted yarns change direction.
    vertical=g.noise(g.vec('MULTIPLY',w,(620,527,31)),1.,2.5)
    horizontal=g.noise(g.vec('MULTIPLY',w,(45,35,471)),1.,2.3)
    dobby=g.add(g.mad(vertical,.59,-.45),g.mul(horizontal,.36))
    light=g.add(g.mad(cells,.53,.52),g.mad(crinkle,.32,.06))
    light=g.add(g.add(light,g.mul(weave,.32)),dobby)
    g.set('Base Color',g.mix(1,colour,light,'MULTIPLY'))
    g.set('Roughness',g.mad(cells,.26,rough-.13))
    g.set('Sheen Weight',.152)
    g.set('Sheen Roughness',.68)
    g.set('Specular IOR Level',.24)
    texture=g.add(g.add(g.mul(weave,.77),g.mul(cells,.46)),g.mul(dobby,.56))
    normal=g.bump(texture,strength,.00038 if not rib else .00045)
    g.set('Normal',g.bump(crinkle,.46,.00113,normal))
    return g.m

def gauze():
    g=Graph('tomato and ecru gauze');v=g.attr()
    x,y,z=g.xyz(v)
    crinkle=g.add(g.mad(g.noise(v,81,3.5),.0026,-.0013),g.mad(g.noise(v,800,2),.0014,-.0007))
    bands=g.math('FRACT',g.mad(g.add(z,crinkle),25.,.091))
    # Small overdyed flags along the boundary of the old woven red.
    color=g.ramp(bands,(0,'AF392F'),(.027,'B53E31'),(.046,'D44B37'),(.065,'C4412E'),
                 (.37,RED),(.50,'C5402F'),(.529,'CF4F39'),(.54,'DE816A'),(.555,'C34333'),
                 (.579,'B8362B'),(.618,'B43423'),(.629,'DC9C79'),(.661,CREAM),
                 (.697,'EBDAB3'),(.708,'CC8D6D'),(.722,'E3CBA7'),(.763,CREAM),
                 (.886,'ECDBB6'),(.915,'DCB68F'),(.925,'CA7A66'),(.941,'E3C5A3'),
                 (.971,'E7C49F'),(.99,'C69279'),(1,'BA4939'))
    uneven=g.noise(v,36,3)
    washed=g.mix(g.mul(.146,uneven),color,'CD987A')
    return textile(g,v,washed,.00087,.72,.48)

def knit():
    g=Graph('crew and cuffs');v=g.attr()
    a,b,h=g.xyz(g.attr('BOY_binding'))
    row=g.math('ARCTAN2',b,a)
    fibres=g.noise(v,296.,2.6)
    base=g.add(h,g.mad(fibres,.065,-.033))
    fade=g.ramp(base,(0,'742723'),(.7,'882526'),(.97,'A44033'),(1,'932921'))
    # A closed angular coordinate is continuous across the sleeve seam.
    rib=g.math('COSINE',g.add(g.mul(row,205.),g.mad(fibres,1.75,-.8)))
    c=g.mix(g.mad(rib,.12,.17),fade,'C87153')
    c=g.mix(.18,c,g.mix(fibres,'592425','AE463A'))
    textile(g,v,c,.00068,.66,.26,True)
    g.set('Normal',g.bump(rib,.29,.00021,g.old('Normal')))
    return g.m

def check():
    g=Graph('aubergine and carmine plaid');v=g.attr()
    x,_,z=g.xyz(v)
    def line(a,off):
        phase=g.math('FRACT',g.mad(a,47,off))
        return g.ramp(phase,(.0,'4D2231'),(.30,'50212B'),(.33,'81222D'),(.37,'D06551'),
                   (.40,'A83937'),(.46,'80222E'),(.49,'AD4041'),(.82,'962935'),(.85,'B6493D'),(.90,'692032'),(.95,'7C222B'))
    return textile(g,v,g.mix(.46,line(x,.12),line(z,.36)),.00074)

def jeans():
    g=Graph('blue spruce denim');v=g.attr()
    x,y,z=g.xyz(v)
    knees=g.math('ABSOLUTE',g.add(g.add(z,-.357),g.mad(g.noise(v,27),.062,-.031)))
    sun=g.math('MAXIMUM',0.,g.mad(knees,-12.,1.))
    front=g.math('MINIMUM',1.,g.math('MAXIMUM',0.,g.mad(y,-14.,.34)))
    twill=g.add(g.mad(x,.82,y),z)
    wear=g.mul(g.mul(sun,front),g.mad(g.noise(v,42),.85,.33))
    tone=g.mix(wear,DENIM,'729294')
    tone=g.mix(g.mad(wave(g,twill,.00087),.06,.07),tone,'97AFAB')
    # The folded seam on each outer leg. Millimetres from the needle,
    # transported by the fabric on either side of the knee.
    distance,hem,pucker=g.xyz(g.attr('BOY_selvedge'))
    high=g.add(distance,g.mad(g.noise(v,91.),.69,-.35))
    along=g.math('ABSOLUTE',high)
    outer,_,_=g.xyz(g.attr('BOY_leg'))
    width=g.mad(g.math('MAXIMUM',0.,g.mad(outer,-1.,.74)),2.,g.mul(along,.061))
    ridge=g.ramp(width,(0,.68),(.2,.81),(.26,1.),(.32,.14),(.39,.58),(.67,.48))
    c=g.mix(g.ramp(width,(0,.22),(.16,.33),(.255,.56),(.32,0.),(.76,0.)),tone,'7B9493')
    c=g.mix(g.ramp(width,(.23,0),(.295,.74),(.42,.05),(.48,0)),c,'132D39')
    h=g.mul(hem,.029)
    c=g.mix(g.ramp(h,(0,.74),(.08,.39),(.40,.08),(.46,.51),(.5,0.),(.59,0.)),c,'88A6A5')
    ridge=g.add(ridge,g.ramp(h,(0,.47),(.075,.68),(.37,.64),(.49,.04),(.60,.26)))
    def stitch(dist,period):
        a=g.math('ABSOLUTE',dist)
        t=g.ramp(a,(0,1),(.34,.93),(.73,.0))
        return g.mul(t,g.ramp(period,(0,0),(.095,.76),(.82,.92),(.98,.03)))
    d=g.math('FRACT',g.add(g.mul(z,253.),g.mul(x,21)))
    q=g.math('FRACT',g.add(g.mul(y,190.),g.mul(x,129)))
    line=g.add(g.mul(stitch(g.add(along,-2.78),d),g.math('GREATER_THAN',outer,.74)),stitch(g.add(hem,-13.5),q))
    tone=g.mix(g.mul(line,.58),c,'CA9D68')
    tone=g.mix(.54,tone,pucker,'MULTIPLY')
    textile(g,v,tone,.00068,.61,.29)
    g.set('Normal',g.bump(g.add(ridge,line),.61,.0027,g.old('Normal')))
    return g.m

def waistband():
    g=Graph('faded belt band')
    return textile(g,g.attr(),WASH,.00082,.65,.32,True)

def plimsolls(o):
    g=Graph('worn plimsoll')
    v=g.attr()
    x,y,z=g.xyz(v)
    stain=g.noise(v,119,4.)
    cap=g.math('LESS_THAN',g.add(y,g.mul(stain,.004)),-.124)
    rubber=g.math('MAXIMUM',cap,g.math('LESS_THAN',z,.020))
    toe=g.mix(stain,'A49A7B','DDD7BA')
    sole=g.mix(g.mul(.36,g.noise(v,180)),toe,'625546')
    fox=g.ramp(g.mul(z,34.),(0,'645643'),(.12,'AF9666'),(.18,'DDD2B9'),
               (.415,'DFCDAD'),(.443,'294450'),(.535,'28434A'),(.559,'D2BB97'),(.68,'DBC5A7'))
    sole=g.mix(g.math('LESS_THAN',z,.02),sole,g.mix(.34,fox,sole))
    canvas=g.mix(g.noise(v,44), '2B5B65','54878A')
    quarter=g.add(y,g.mul(z,.57))
    rib=g.ramp(g.mad(quarter,9,.85),(.36,0),(.436,.14),(.481,.84),(.497,.26),(.61,0))
    canvas=g.mix(rib,canvas,'719499')
    grit=g.noise(g.vec('MULTIPLY',v,(350.,76.,94.)),1.,4)
    soil=g.math('MAXIMUM',g.math('LESS_THAN',z,.009),cap)
    sole=g.mix(g.mul(soil,g.ramp(grit,(.17,.71),(.44,.32),(.55,.0))),sole,'796247')
    g.set('Base Color',g.mix(rubber,canvas,sole))
    g.set('Roughness',g.mad(stain,.33,.5))
    g.set('Normal',g.bump(g.add(g.noise(v,755),g.mul(rib,.5)),.45,.00087))
    vertex_field(o,'BOY_grain',hk._np_co(o.data))
    o.data.materials.clear();o.data.materials.append(g.m)
    # Loose parts 1..4 per shoe are the four actual cross straps.
    lace=Graph('tea stained tape');h=lace.attr()
    mat=textile(lace,h,lace.mix(lace.noise(h,83.),'B5A183','E3D8B7'),.00093,.71,.36)
    o.data.materials.append(mat)
    groups=hk._components(o.data)
    tape=set(i for ids in groups if len(ids)<100 for i in ids)
    for group in groups:
        if len(group)>100:continue
        p=hk._np_co(o.data)[group]
        c=p.mean(0)
        toes=soft((-c[1]-.059)/.018)
        for i,a in zip(group,p):
            a=c+(a-c)*np.array([1.20,1.65,1.20])
            a+=np.array([0,.0001-.0064*toes,.0001-.0054*toes-.0027*abs((a[0]-c[0])/.024)**2])
            o.data.vertices[i].co=a
    for f in o.data.polygons:f.material_index=int(f.vertices[0] in tape)

def selvedge(o,C,p,ids):
    """Fit cloth to each leg independently. Folds form in the pit behind
    the knees, and stack over the shoes at the front of the inseam.
    """
    x,y,z=p[ids].T*1000
    sg=np.sign(x)
    xc=np.interp(z,[71,142,236,341,410,534,643],[149,145,134,116,104,83,71])
    yc=np.interp(z,[71,170,276,367,441,536,640],[-12,-15,-20,-35,-41,-33,-17])
    angle=np.arctan2(y-yc,np.abs(x)-xc)
    outer=np.cos(angle)
    front=-np.sin(angle)
    def g(x,s):return np.exp(-(x/s)**2)
    band=soft((625-z)/120)
    gather=g(z-147,68)
    knee=g(z-347,81)
    back=(1-front)*.5
    # Alternating ridges across the leg, with different pinch points
    # behind the two knees. A few of the lines end in a shallow fork.
    fold=(2.9*np.sin(angle*4+z*.023)+1.9*np.cos(5*angle-z*.014))*band
    fold+=gather*(8.*np.sin(z*.081-.58*sg+front*1.66)+3.*np.sin(angle*3.-.057*z))
    fold+=knee*(3.2+6.9*back)*np.cos(z*.091+sg*1.4+front*(2.+sg)+.8*outer)
    fold+=4.4*np.cos(5.*angle+sg+z*.006)*g(z-557,104)
    fold+=5.6*g(z-435+32*outer-10*sg,18)*back
    fold+=8.2*g(z-383-23*front+10*sg,17)*back
    fold+=3.2*g(z-310+19*front-24*sg,17)*outer
    fold+=2.7*g(z-122+27*front,11)
    fold+=1.4*g(y-yc,24)*np.maximum(outer,0.)
    fold+=g(z-341,184)*3.
    fold*=.92*soft((684-z)/87)
    # Keep space between cloth and underlying shoe with the loose hems.
    fold=np.maximum(fold,-1.9-7.5*soft((z-98)/69))
    C[ids,0]+=sg*outer*fold*.001
    C[ids,1]-=front*fold*.001
    C[ids,2]+=.001*(gather*6.1*np.sin(angle*3+sg+z*.026)+knee*3.*np.cos(angle*4+z*.014))
    fields=np.zeros_like(p)
    seam=y-yc+1.87*np.sin(z*.031+sg)+2.6*np.cos(z*.019-sg)
    ankle=(z<90.)
    hem=z-75.
    hem[ankle]=0.
    fields[ids]=np.stack([seam,hem,np.clip(.96+fold*.054,.54,1.32)],1)
    vertex_field(o,'BOY_selvedge',fields)
    fields[ids]=np.stack([outer,front,sg],1)
    vertex_field(o,'BOY_leg',fields)

def broken_knees(o):
    """Diagonal folds at the finer resolution of the subdivided cloth."""
    from region_boy_pressure import Press
    g=Press(o)
    g.node.name='BOY_worn denim'
    def xyz(name):
        a=g.new('GeometryNodeInputNamedAttribute');a.data_type='FLOAT_VECTOR'
        a.inputs['Name'].default_value=name
        s=g.new('ShaderNodeSeparateXYZ')
        g.wire(s.inputs[0],a.outputs['Attribute'])
        return s.outputs[:3]
    x,y,z=xyz('BOY_grain')
    side,front,leg=xyz('BOY_leg')
    h=g.mul(z,1000.)
    def tent(q,r):
        t=g.clip(g.add(1.,g.mul(-1./r,g.m('ABSOLUTE',q))))
        return g.mul(g.mul(t,t),g.add(3,g.mul(-2,t)))
    def crease(height,width,slope,diag,shift):
        center=g.add(height,g.add(g.mul(front,slope),g.mul(side,diag)))
        d=g.m('SUBTRACT',h,g.add(center,g.mul(leg,shift)))
        return g.add(tent(d,width),g.mul(-.46,tent(g.add(d,width*.88),width*.97)))
    back=g.add(.56,g.mul(-.46,front))
    inner=g.add(.66,g.mul(-.33,side))
    pit=g.mul(back,g.add(g.mul(.0087,crease(357,22,30,12,5)),g.mul(.0065,crease(322,20,11,-13,4))))
    arch=g.mul(inner,g.add(g.mul(.006,crease(293,23,-12,15,11)),g.mul(.006,crease(425,22,-28,-8,10))))
    stack=g.add(g.mul(.0065,crease(149,23,28,-7,6)),g.mul(.0065,crease(112,20,6,9,-3)))
    normal=g.new('GeometryNodeInputNormal').outputs[0]
    g.finish(g.scale(normal,g.add(stack,g.add(arch,pit))))
    o.modifiers[-1].name='Sharp folds behind knees'

def garment_loops(me):
    """Ordered loops of successive rows of quads, from the folded-in edges."""
    neighbors=[set() for _ in me.vertices]
    boundary=[set() for _ in me.vertices]
    n={}
    for p in me.polygons:
        for e in p.edge_keys:n[e]=n.get(e,0)+1
    for (i,j),count in n.items():
        neighbors[i].add(j);neighbors[j].add(i)
        if count==1:
            boundary[i].add(j);boundary[j].add(i)
    def rows(start,count):
        path=[start]
        while boundary[path[-1]]-set(path):path.append(min(boundary[path[-1]]-set(path)))
        loops=[path];done=set(path)
        for _ in range(count):
            row=[min(neighbors[i]-done) for i in loops[-1]]
            loops.append(row)
            done.update(row)
        return loops
    return {k:rows(k,n) for k,n in [(NECK,3),(SLEEVES[0],7),(SLEEVES[1],6),(SHIRT_HEM,6),(WAIST,2)]}

def tailor(o,arm):
    me=o.data
    loops=garment_loops(me)
    # Oriented grain before shaping. Keep the stripes continuous around the chest,
    # rotate on the set-in sleeves. The two cuffs are slightly different lengths.
    p=hk._np_co(me)
    C=p.copy()
    grain=p.copy()
    top,bottom=hk._components(me)
    t=np.zeros(len(p));t[top]=1.
    x,y,z=p.T
    f=soft((-y+.022)/.081)
    side=soft((np.abs(x)-.082)/.065)
    theta=np.arctan2(x,-y-.018)
    neck=soft((z-.976)/.106)
    body=t*soft((1.083-z)/.076)
    shirt=soft((z-.72)/.1)
    # Long flutes peaking below the armholes, broken at waist by the bend.
    pleat=x+.024*np.sin(z*12+x*11)+.021*np.cos(18*y+z*6)
    fold=.0041*np.sin(pleat*113+1.2)*f+.0035*np.cos(pleat*179+y*23)*f
    fold+=.0032*np.sin(16*theta+z*39+.9*np.sin(57*x))
    fold+=.0023*np.cos(z*167+theta*2.6)*side
    for sg in (-1,1):
        for i,h in enumerate([.885,.802,.724]):
            amp=np.exp(-((x*sg-.098)/.076)**2)*f
            crease=z-h-(x*sg-.095)*(.71-.21*i)+.008*np.sin(31*x+i*4)
            fold+=amp*(.009-.0007*i)*(np.exp(-(crease/.013)**2)-.59*np.exp(-((crease+.015)/.011)**2))
    fullness=body*(.006+fold+.002*np.cos(13*theta+6*z))
    C[:,0]+=fullness*np.sin(theta)
    C[:,1]-=fullness*np.cos(theta)
    C[:,2]+=body*(.005*np.sin(theta*3+z*13)+.003*np.cos(5*theta-z*10))
    C[:,2]-=.006*neck*f*t
    # Small gathers radiating from shoulder seams, collapsing at waist.
    span=np.abs(x)
    pleats=3.2*theta+z*211+36*y
    shock=soft((.174-span)/.042)*soft((span-.018)/.07)
    armhole=t*f*shock*np.exp(-((z-.985)/.089)**2)
    C[:,1]+=armhole*(.0045*np.sin(pleats)+.0026*np.cos(x*295-z*94))
    C[:,0]+=armhole*.0019*np.sin(z*68+x*46)
    C[:,2]+=t*f*.0024*np.cos(x*74-z*36)*np.exp(-((z-.945)/.143)**2)
    # The kit pattern has nearly three fingers of ease at this age.
    # Take in below the yoke, keeping the hem loose over his waistband.
    take=body*(.62+.38*soft((z-.728)/.134))*(1.-soft((abs(x)-.089)/.053))
    C[:,1]+=take*(.0135*soft((-y-.035)/.063)-.008*soft(y/.06))
    grain[:,2]+=(.0026*np.cos(36*x+z*13)+.0015*np.sin(5*theta+z*16+3)-.024*x)*t
    grain[:,2]+=t*(.012*y+.004*neck*np.cos(31*x))
    # Buckling across knees, points of wear, stacked creases above the shoes.
    cuff=soft((.238-z)/.143)
    knee=np.exp(-((z-.354)/.070)**2)
    relax=(1-t)*(.002+.004*soft((.68-z)/.2)+(.002*np.cos(z*49+x*87)+.004*np.sin(z*127-60*x+12*y))*(knee+cuff))
    C[:,0]+=relax*np.sin(np.arctan2(x-.12*np.sign(x),-y))
    C[:,1]-=relax*np.cos(np.arctan2(x-.12*np.sign(x),-y))
    selvedge(o,C,p,bottom)
    sleeves=[]
    for j,k in enumerate(SLEEVES):
        cols=loops[k];sg=1 if j else -1
        ax=V((-sg*.64,0,.77)).normalized()
        sleeve=[]
        for i,ids in enumerate(cols):
            if i==len(cols)-1:continue
            sleeve.extend(ids)
            center=p[ids].mean(0)
            q=p[ids]-center
            phase=np.arctan2(q[:,1],q[:,0]*sg)
            w=(1.-i/len(cols))
            fullness=.104*w+.037*np.sin(5*phase+i*.3)+.051*w*np.sin(3*phase-i*.56)
            C[ids]=p[ids]+q*fullness[:,None]
            C[ids,2]-=w*(.005+.0025*np.cos(3*phase+.6*j)+.0018*np.sin(5*phase))
            C[ids,1]+=.0024*np.sin(phase*4-.52*i)
            if i>=2:
                # little folds pinched at both sides of the binding
                C[ids]+=q*(.055*np.sin(phase*5+.96*i)+.045*np.sin(phase*9+.4*i))[:,None]
            grain[ids,2]=.925+i*.0161+.003*np.sin(phase*2+.3*i)+.001*sin(i*.4)+j*.004
        sleeves.append(set(sleeve))
    trim=np.zeros_like(C)
    # A softened asymmetric neck line
    for i,ids in enumerate(loops[NECK]):
        q=p[ids].mean(0);d=p[ids]-q
        C[ids,2]-=f[ids]*(.006+.022*x[ids])*(4-i)*.25
        C[ids,1]-=f[ids]*(.002+.0014*i)
        C[ids,2]-=f[ids]*(.0018*i+.00075*sin(2.4*i))
        C[ids,0]+=d[:,0]*(.035-.012*i)
    for k in [NECK,*SLEEVES]:
        ring=loops[k][2]
        d=C[ring]-np.roll(C[ring],1,axis=0)
        segment=np.linalg.norm(d,axis=1)
        u=np.cumsum(segment)/np.sum(segment)
        for h,indices in enumerate(loops[k][:4]):
            trim[indices]=np.column_stack([np.cos(u*2*pi),np.sin(u*2*pi),np.full(len(u),h*.44)])
            # Tiny ridged seam and short puckers where stitches gather the cotton
            if h>0:
                axis=C[indices]-C[indices].mean(0)
                axis/=np.linalg.norm(axis,axis=1)[:,None]
                C[indices]+=axis*(.00085*np.cos(u*19*pi)+(.0009 if h==2 else 0))[:,None]
    me.vertices.foreach_set('co',C.astype('f').ravel())
    me.update()
    vertex_field(o,'BOY_grain',grain)
    vertex_field(o,'BOY_binding',trim)
    for mod in o.modifiers:
        if mod.type=='SUBSURF':mod.render_levels=2
    # Material slots replace both the stock picture AND its normal map.
    me.materials.clear()
    fabric=supplied.take('BOY',lambda asset:gauze(),gauze)
    for m in (fabric,knit(),jeans(),waistband()):me.materials.append(m)
    binding=set(sum(loops[NECK][:4]+loops[SLEEVES[0]][:3]+loops[SLEEVES[1]][:3],[]))
    waist=set(sum(loops[WAIST],[]))
    for po in me.polygons:
        if set(po.vertices)<=waist:po.material_index=3
        elif set(po.vertices)<=binding:po.material_index=1
        elif not t[po.vertices[0]]:po.material_index=2
        else:po.material_index=0
        po.use_smooth=True
    # Baked follow-through of the free, untucked shirt hem after each turn.
    flutter=t*soft((.866-z)/.195)
    breeze=np.stack((flutter*.008*(1+.6*np.sin(theta*6)),flutter*(-.007*np.cos(theta)+x*.07),
                     flutter*.005*np.cos(theta*6+z*3)),1)
    breath=body*soft((z-.793)/.146)*soft((.140-np.abs(x))/.065)
    swell=np.stack((.001*np.sin(theta)*breath,-.003*breath*f,.001*breath*f),1)
    h=shape(o,'BOY_hem',breeze)
    k=shape(o,'BOY_inhale',swell)
    for frame,g in B.frames():
        lag=B.at([(1,0),(18,-.26),(35,-.08),(40,.34),(49,.18),(59,-.58),(74,-.31),(83,-.49),
                 (237,.29),(248,-.40),(255,.26),(263,-.41),(270,.29),(280,-.10),(411,.2),(475,-.16),
                 (498,.32),(523,-.5),(549,.43),(560,-.22),(606,.18),(620,-.3),(640,.31),
                 (653,.29),(660,.92),(669,-.42),(678,.18),(690,-.29),(699,.44),(709,-.1),(720,.1)],g)[0]
        h.value=lag+.13*sin(.115*g)
        k.value=breath_value(g)
        for sk in (h,k):sk.keyframe_insert('value',frame=frame)
    return loops

def breath_value(g):
    return .6*cos(.087*g+.91)+.53*B.ease(g,51,61)-.5*B.ease(g,71,81)

def follow_chest(ob,shirt):
    pts=hk._np_co(ob.data)
    p=hk._np_co(shirt.data)
    dp=np.zeros_like(p,'f')
    shirt.data.shape_keys.key_blocks['BOY_inhale'].data.foreach_get('co',dp.ravel())
    dp-=p
    tris=np.array([t.vertices[:] for t in shirt.data.loop_triangles])
    if not len(tris):
        shirt.data.calc_loop_triangles()
        tris=np.array([t.vertices[:] for t in shirt.data.loop_triangles])
    bvh=BVHTree.FromPolygons(p,tris,all_triangles=True)
    d=np.zeros_like(pts)
    for i,v in enumerate(pts):
        q,_,j,_=bvh.find_nearest(v)
        a,b,c=tris[j]
        d[i]=barycentric_transform(q,*map(V,(p[a],p[b],p[c],dp[a],dp[b],dp[c])))
    key=shape(ob,'BOY_breathe cotton',d)
    for f,g in B.frames():
        key.value=breath_value(g)
        key.keyframe_insert('value',frame=f)

def stitches(o,arm,loops):
    # Double rows of topstitch. The two ends dip into the ribbing at every
    # needle hole. Sample the limit patch of the jersey, including its weights.
    a=Pieces()
    p=hk._np_co(o.data)
    n=np.zeros_like(p,'f')
    o.data.vertices.foreach_get('normal',n.ravel())
    rng=np.random.default_rng(SEED+82)
    def cubic(t):
        return np.array([(1-t)**3,4-6*t*t+3*t**3,1+3*t+3*t*t-3*t**3,t**3])/6
    for k in [NECK,*SLEEVES]:
        ix=np.array(loops[k][:4])
        ring=ix[2]
        nc=len(ring)
        lengths=np.linalg.norm(p[ring]-np.roll(p[ring],-1,axis=0),axis=1)
        boundaries=np.cumsum(np.r_[0,lengths])
        count=int(boundaries[-1]/STITCH_LENGTH)
        weights={i:skinweights(o,int(i)) for i in ix.ravel()}
        for row in range(STITCH_ROWS):
            for j in range(count):
                points=[];W=[]
                y=(.45 if k==NECK else .58)+.29*row
                y+=rng.normal(0,.018)
                for t,offset in ((.055,-.00008),(.474,.00068),(.94,-.00016)):
                    u=boundaries[-1]*(j+t)/count
                    i=np.searchsorted(boundaries,u)-1
                    fac=(u-boundaries[i])/lengths[i]
                    w=np.outer(cubic(y),cubic(fac)).ravel()
                    ids=ix[:,(i+np.arange(-1,3))%nc].ravel()
                    point=w@p[ids]
                    normal=w@n[ids]
                    points.append(point+normal*offset)
                    ww={}
                    for v,h in zip(ids,w):
                        for bone,z in weights[v].items():
                            ww[bone]=ww.get(bone,0)+h*z
                    W.append(ww)
                a.tube(points,[.00018,.000255,.00015],row,4,W)
    a.make('Luca.binding topstitch',[plain('oiled thread','88332F'),plain('faded thread','D99A70')],arm)

def cutting_surface(o):
    """Sample the rendered cloth at rest. Keep breathing and joint weights
    on the original cage. The position and normal come from the final weave.
    """
    sm=next(m for m in o.modifiers if m.type=='SUBSURF')
    levels=sm.levels
    old=o.show_only_shape_key,o.active_shape_key_index
    try:
        if o.data.shape_keys:
            o.show_only_shape_key=True
            o.active_shape_key_index=0
        sm.levels=sm.render_levels
        dg=bpy.context.evaluated_depsgraph_get()
        return BVHTree.FromObject(o,dg)
    finally:
        sm.levels=levels
        o.show_only_shape_key,o.active_shape_key_index=old

def pocket(o,arm):
    # Fit a pocket to the shaped chest and transfer barycentric joint weights.
    me=o.data
    me.calc_loop_triangles()
    co=[p.co.copy() for p in me.vertices]
    tri=[list(t.vertices) for t in me.loop_triangles]
    bvh=BVHTree.FromPolygons(co,tri,all_triangles=True)
    surface=cutting_surface(o)
    def point(u,v,stitched=False):
        xx=.052+(u-.5)*POCKET_SIZE[0]*(1-.084*max(1-v*8,0))+.0033*(v-.5)
        zz=.894+v*POCKET_SIZE[1]-.0025*(u-.5)+.005*(abs(u-.5)*2)**6*(1-v)**12
        loc,n,i,d=bvh.ray_cast(V((xx,-.45,zz)),V((0,1,0)))
        a,b,c=tri[i]
        w=barycentric_transform(loc,co[a],co[b],co[c],V((1,0,0)),V((0,1,0)),V((0,0,1)))
        ww={}
        for weight,j in zip(w,(a,b,c)):
            for name,t in skinweights(o,j).items():
                if arm.data.bones.get(name):ww[name]=ww.get(name,0)+weight*t
        loc,n,_,_=surface.ray_cast(V((xx,-.45,zz)),V((0,1,0)))
        puff=sin(pi*u)**.91*min(1.,v*4.7)
        slack=.00122+puff*(.00224+.00165*v+.00154*sin(pi*u*5+1.5*v)*sin(pi*v))
        slack+=puff*(.0016*sin(8*u)*v**5+.00094*math.exp(-((v-.966)/.04)**2))
        if stitched:
            guess=loc+n*slack
            tip,_,_,_=sewn.ray_cast(V((guess.x,-.45,guess.z)),V((0,1,0)))
            if tip is None:tip=sewn.find_nearest(guess)[0]
            return tip,ww
        return loc+n*slack,ww
    verts=[];faces=[];weights=[];uv=[]
    for j in range(PZ+1):
        for i in range(PX+1):
            u,v=i/PX,j/PZ
            p,w=point(u,v);verts.append(p);weights.append(w)
            uv.append((u*POCKET_SIZE[0],0,v*POCKET_SIZE[1]))
            if i*j:
                k=len(verts)-1;faces.append((k-PX-2,k-PX-1,k,k-1))
    ob=mesh('Luca.plaid patch',verts,faces,[check()],arm,weights,1)
    vertex_field(ob,'BOY_grain',uv)
    solid=ob.modifiers.new('turned pocket','SOLIDIFY');solid.thickness=.0011;solid.offset=-1
    sewn=cutting_surface(ob)
    seam=Pieces()
    for row in (0,1):
        r=.021+row*.026
        pattern=[(r,1),(r,r),(1-r,r),(1-r,1),(r,1),(r,.93-r),(1-r,.93-r)]
        for (u,v),(s,t) in zip(pattern,pattern[1:]):
            n=max(1,int(23*math.hypot(u-s,v-t)))
            for i in range(n):
                pairs=[point(u+(s-u)*(i+k)/n,v+(t-v)*(i+k)/n,True) for k in (0,.44,.85)]
                seam.tube([p+V((0,dy,0)) for (p,_),dy in zip(pairs,(.00010,-.00046,.00007))],.00021,row,4,[w for p,w in pairs])
    p,w=point(.04,.97,True)
    seam.tube([p,p+V((-.001,-.002,-.002)),p+V((-.004,-.003,-.004)),
               p+V((-.0045,-.003,-.010)),p+V((-.006,-.003,-.012))],
              [.00039,.00034,.0003,.00027,.0001],0,5,[w]*5)
    stitch=seam.make('Luca.patch stitches',[plain('sewing silk','C28364'),plain('red twist','733131')],arm)

    follow_chest(ob,o)
    follow_chest(stitch,o)

def dress(arm):
    parts=hk.parts(arm)
    shirt=parts[CASUAL]
    loops=tailor(shirt,arm)
    from region_boy_gathers import gathers
    gathers(shirt,hk._np_co(shirt.data),hk._components(shirt.data)[0],loops,[NECK,*SLEEVES])
    broken_knees(shirt)
    turned(shirt)
    stitches(shirt,arm,loops)
    pocket(shirt,arm)
    plimsolls(parts[SHOES])

def turned(o):
    """Roll the free hems back inside. Capture the normal and the direction
    toward the adjacent loop once, on the dressed and subdivided garment.
    """
    from region_boy_pressure import Press
    g=Press(o)
    g.node.name='BOY_folded edges'
    thickness=.00168
    obj=g.new('NodeGroupInput').outputs[0]
    adj=g.new('GeometryNodeInputMeshEdgeNeighbors')
    sel=g.m('LESS_THAN',adj.outputs['Face Count'],1.5)
    normal=g.new('GeometryNodeInputNormal').outputs[0]
    blur=g.new('GeometryNodeBlurAttribute');blur.data_type='FLOAT_VECTOR'
    blur.inputs['Iterations'].default_value=1
    g.wire(blur.inputs['Value'],g.pos)
    t=g.sub(blur.outputs['Value'],g.pos)
    t=g.unit(g.sub(t,g.scale(normal,g.v('DOT_PRODUCT',normal,t))))
    data=g.new('GeometryNodeCaptureAttribute')
    data.domain='POINT'
    data.capture_items.clear()
    data.capture_items.new('VECTOR','Across')
    data.capture_items.new('VECTOR','Inside')
    g.wire(data.inputs['Geometry'],obj)
    g.wire(data.inputs['Across'],t)
    g.wire(data.inputs['Inside'],normal)
    geo=data.outputs['Geometry']
    for u,v in ((-.38,-.38),(.13,-.62),(1.54,-.055)):
        e=g.new('GeometryNodeExtrudeMesh');e.mode='EDGES'
        g.wire(e.inputs['Mesh'],geo)
        g.wire(e.inputs['Selection'],sel)
        along=g.scale(data.outputs['Across'],thickness*u)
        inward=g.scale(data.outputs['Inside'],thickness*v)
        g.wire(e.inputs['Offset'],g.plus(along,inward))
        geo=e.outputs['Mesh'];sel=e.outputs['Top']
    g.wire(g.new('NodeGroupOutput').inputs[0],geo)
    o.modifiers.new('Turn backs','NODES').node_group=g.node
