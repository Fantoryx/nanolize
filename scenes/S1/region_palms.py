"""Phoenix dactylifera along the receding flood, S1.

One identifier per surveyed root, e.g. PALMS_islet_197_*. Heights include
the open spears. The two age classes of a crown share a collar. Meshes are
linked for the whole take, including their keyed responses to the breeze.

Edit root posture in BOW_ANGLES and INCLINED. Heights and root positions
come from base. The planting point attribute PALMS_site carries the same
index as a trunk's survey_index. HABITS controls the spiral of leaves and
TRUNK_FORMS the profiles. Grove.plant joins the parts in world space.
The breeze is deforming geometry, with no motion handlers at render time.
"""
import math
from math import pi, cos, sin, radians
from random import Random
import bpy
import numpy as np
from mathutils import Euler, Vector
import base

SEED = 785233
STIPES = 8
# Geometry counts, from distant fields through the closest grove.
RIB_SEGMENTS = (7,12,17)
PINNAE = (37,78,166)
HORIZON_FRONDS = 40
STORM_REMAINS = 11
SNAPPED_FRONDS = 6
SKIRT_RANGE = (7,14)
PRUNED_BASES = 36
TORN_SHEATHS = 16
ROOTLETS = 105
STRANDS = (21,16)
DRUPE_SIDES = 4
GOLDEN = radians(137.50776)
# Indices into the immutable base.PALM_SITES, grouped by composition.
LEAN = {75,9,13,18,26,27,35,40,48,55,59,66,79,90,116,147,197}
STORM = {5,10,23,28,45,51,60,67,82,94,120,153,161}
SKIRT = {1,3,8,16,19,22,26,29,31,37,39,46,50,57,61,64,69,78,85,103,110,133,143,158,169,198}
CUT = {4,9,11,13,15,17,22,64,66,197,198}
DOUBLE = {3,32,42,68,86,123,162}
GAP = {0,6,25,30,48,63,74,80,96,130,149,166}
SNAP = {5,13,22,27,43,56,62,66,70,89,98,117,140,170}
FIBRES = {9,13,16,17,35,52,61,66,197}
# Exposed head of the root mass along eroded margins. Marks on stems, no
# independent ground cover. These are the trees visible right to the soil.
FLOOD_FEET = {1,3,4,7,9,11,12,13,15,16,17,18,20,22,25,26,27,30,36,48,
              53,54,57,59,60,63,64,66,70,79,80,85,89,197,198,199}
# Full and harvested pendant sprays, including two on exposed fruiting stems.
CROPS = {1:1,4:1,9:2,12:1,13:2,17:1,22:2,27:1,30:1,35:2,36:1,
         47:1,52:1,54:1,57:2,61:1,169:1,197:1}
GLEANED = {4,12,22,30,54,61}
# Palms with part of last year's green whorl still attached. Bankside
# trees retain more than those kept close cropped beside houses. Mark the
# exposed groups on the bluff slope and the sailing reach individually.
RETAINED = {
    0:{1,8,14,19,26,32,35,37,42,44,46,52,54,64,71,73,79,86,89,
       99,106,113,118,134,141,148,158,162,166,170,173},
    1:{2,3,9,11,20,22,31,33,36,39,41,49,53,57,59,65,68,72,76,81,
       85,91,95,108,126,133,136,140,144,147,154,156,159,165,167,176,178},
    2:{7,12,18,21,34,40,55,62,66,70,75,83,90,97,100,105,110,115,117,
       121,128,142,151,155,157,160,164,168,171,179}
}
PENDANT = {i:k for k,group in RETAINED.items() for i in group}
# Orient the bows into light gaps in the stand. 75 keeps clear of the sail
# peak. At 197–198 let the lowest leaf tips catch the sun over the channel.
# Angles are mathematical CCW degrees about the stem's original stool.
BOW_ANGLES={4:-104,5:128,9:87,11:147,12:33,13:114,15:27,17:0,18:28,25:36,26:-76,
            27:201,28:34,32:157,35:108,36:1,37:210,40:124,53:-20,61:69,63:156,
            65:35,75:-127,139:157,140:-26,141:-2,144:-88,147:151,153:124,165:66,
            168:-126,197:-24,198:-120}
# Additional inclination on the exposed river side and the islet.
# One opens the sail peak and the other catches the bright water.
INCLINED = {11:1.6,13:2.0,16:2.8,27:1.7,28:2.3,35:2.8,36:1.5,37:1.2,61:1.8,
            65:1.6,75:9.3,139:2.7,140:1.2,141:2.4,147:2.3,168:2.4,197:5.72}
PX = 'PALMS_'
Z = Vector((0,0,1))
BREEZE = Vector(base.WIND).normalized()
# Pulse centres from the valley-wide breeze, 51–76 frames per push.
PULSES = ((-35,.56),(25,.95),(92,.65),(163,.16),(227,.72),(280,.42),(335,.87),
          (396,.29),(450,1.),(509,.60),(581,.92),(636,.18),(695,.95),(754,.71))


def scale(c,v):
    return (c[0]*v,c[1]*v,c[2]*v)


def mix(c,d,t):
    return tuple(a*(1-t)+b*t for a,b in zip(c,d))


def axis(a):
    return Vector((cos(a),sin(a),0))


def tinted(name, gloss, thin=0):
    """Mix point pigments with wax on the instance or individual object tint."""
    mat=bpy.data.materials.new(PX+name)
    mat.use_nodes=True
    n,L=mat.node_tree.nodes,mat.node_tree.links.new
    p=n.get('Principled BSDF')
    p.inputs['Roughness'].default_value=gloss
    p.inputs['Specular IOR Level'].default_value=.29
    attr=n.new('ShaderNodeVertexColor')
    attr.layer_name=PX+'pigment'
    if name=='Glaucous pinnae':
        # Broad highlights at grazing angles on the pale wax.
        p.inputs['Specular IOR Level'].default_value=.35
        p.inputs['Sheen Weight'].default_value=.20
        p.inputs['Sheen Roughness'].default_value=.4
        p.inputs['Sheen Tint'].default_value=(.63,.64,.57,1.)
        info=n.new('ShaderNodeAttribute')
        info.attribute_name=PX+'bloom'
        info.attribute_type='INSTANCER'
    else:
        info=n.new('ShaderNodeObjectInfo')
    mod=n.new('ShaderNodeVectorMath')
    mod.operation='MULTIPLY'
    L(attr.outputs['Color'],mod.inputs[0])
    L(info.outputs['Color'],mod.inputs[1])
    L(mod.outputs[0],p.inputs['Base Color'])
    p.location=(250,240)
    attr.location=(-580,180)
    info.location=(-580,-80)
    mod.location=(-330,160)
    n.get('Material Output').location=(840,160)
    if thin:
        cuticle=n.new('ShaderNodeAttribute')
        cuticle.attribute_name=PX+'bloom_roughness'
        cuticle.location=(-90,-210)
        L(cuticle.outputs['Fac'],p.inputs['Roughness'])
        transmitted=n.new('ShaderNodeVectorMath')
        transmitted.operation='MULTIPLY'
        transmitted.location=(-98,50)
        transmitted.inputs[1].default_value=(1.63,1.61,1.12) if name=='Glaucous pinnae' else (1.53,1.29,.86)
        L(mod.outputs[0],transmitted.inputs[0])
        trans=n.new('ShaderNodeBsdfTranslucent')
        trans.location=(295,-445)
        L(transmitted.outputs[0],trans.inputs['Color'])
        m=n.new('ShaderNodeMixShader')
        m.location=(625,100)
        m.inputs[0].default_value=thin
        L(p.outputs[0],m.inputs[1])
        L(trans.outputs[0],m.inputs[2])
        L(m.outputs[0],n.get('Material Output').inputs[0])
    return mat


def trunk_skin():
    import assets, supplied
    def palm_set(name):
        before=set(bpy.data.images)
        m=assets.pbr(PX+'Old leaf scars',name,scale_m=1.30,variation=.25,
                     tint=(.81,.743,.667),break_tiling=.32,relief_mm=19.)
        assets.shaped(m)
        for img in set(bpy.data.images)-before:
            img.name=PX+'Stipe_'+img.name
        n,L=m.node_tree.nodes,m.node_tree.links.new
        p=next(o for o in n if o.type=='BSDF_PRINCIPLED')
        col=p.inputs['Base Color']
        att=n.new('ShaderNodeVertexColor')
        att.layer_name=PX+'pigment'
        mod=n.new('ShaderNodeVectorMath')
        mod.operation='MULTIPLY'
        L(col.links[0].from_socket,mod.inputs[0])
        L(att.outputs[0],mod.inputs[1])
        L(mod.outputs[0],col)
        return m
    return supplied.take('PALMS',palm_set,carved_scars)


def carved_scars():
    """Fallback for a missing or invalid texture manifest."""
    m=tinted('Pruned stipe',.77)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=95
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.014
    nt.links.new(tex.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    return m


def wind_seed(kind,k):
    return SEED+200*sum(map(ord,kind))+k


def pulses(seed,lag=0):
    r=Random(SEED+seed)
    last=-90
    for f,force in PULSES:
        now=f+r.uniform(-4,4)+lag
        peak=force*r.uniform(.89,1.02)
        yield last+(now-last)*r.uniform(.38,.53),r.uniform(.015,.105)
        yield now,peak
        last=now


def leaflet_wind(seed):
    """Short, irregular ripple of the folded pinnae during each push.
    Pinnae turn in the light several times within a single heavy sweep.
    """
    r=Random(SEED+seed+47)
    for k,(f,power) in enumerate(PULSES):
        if k==0:
            yield f,.0
            continue
        last=PULSES[k-1][0]
        n=r.randint(10,15)
        for i in range(1,n+1):
            t=(i+r.uniform(-.28,.28) if i<n else n)/n
            strength=PULSES[k-1][1]*(1-t)+power*t
            strength*=.18+.82*(t*2-1)**2
            yield last+t*(f-last),strength*r.uniform(-1,1)


def date_wind(seed,number,scale,gleaned):
    """Damped swing from the same pressure curve that bends this tree's fan.
    Integrate before saving. An orange bunch is about 90 cm below the fork.
    Partial harvest takes mass off the bottom and cuts the pendulum short.
    """
    r=Random(SEED+number)
    length=scale*r.uniform(.78,.99)*(.81 if gleaned else 1.)
    omega2=9.81/length
    damping=2*math.sqrt(omega2)*r.uniform(.56,.74)
    lean=r.uniform(.036,.05)*(1.24 if gleaned else 1.)
    prop=list(pulses(seed,2))
    theta=speed=0.
    dt=1./(base.FPS*3)
    j=0
    for step in range(-60*3,(base.FRAMES+7)*3):
        f=step/3.
        while prop[j+1][0]<f:j+=1
        a,low=prop[j]
        b,high=prop[j+1]
        force=low+(high-low)*base.ease((f-a)/(b-a))
        speed+=dt*(omega2*(-lean*force-theta)-damping*speed)
        theta+=dt*speed
        if step>=-12 and step%12==0:yield f,theta


class Mesh:
    """Local surface and deflection fields in metres."""
    def __init__(self,name):
        self.name=PX+name
        self.points=[]
        self.faces=[]
        self.tones=[]
        self.roughness=[]
        self.finish=.65
        self.bends=[]

    def v(self,p,c,wind=None):
        i=len(self.points)
        self.points.append(tuple(p))
        self.tones.append((*c,1))
        self.roughness.append(self.finish)
        if wind is not None:
            self.bends.append(wind)
        return i

    def f(self,*corners):
        self.faces.append(corners)

    def bridge(self,a,b):
        for j in range(len(a)):
            self.f(a[j-1],a[j],b[j],b[j-1])

    def make(self,mat,seed=None):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.points,[],self.faces)
        me.materials.append(mat)
        color=me.color_attributes.new(PX+'pigment','FLOAT_COLOR','POINT')
        color.data.foreach_set('color',np.asarray(self.tones,dtype='f').ravel())
        if seed is not None or self.name in ('PALMS_Gleanings','PALMS_Rutab'):
            cuticle=me.attributes.new(PX+'bloom_roughness','FLOAT','POINT')
            cuticle.data.foreach_set('value',np.asarray(self.roughness,dtype='f'))
        if seed is not None:
            src=bpy.data.objects.new(self.name,me)
            src.shape_key_add(name='Rest',from_mix=False)
            me.shape_keys.name=self.name+'_Draft'
            pos=np.asarray(self.points,dtype='f')
            bend=np.asarray(self.bends,dtype='f')
            for j in range(bend.shape[1]):
                key=src.shape_key_add(name=('Reach','Retard','Ripple')[j],from_mix=False)
                key.data.foreach_set('co',(pos+bend[:,j,:]).ravel())
                if j==2:key.slider_min=-1.
                for frame,value in (leaflet_wind(seed) if j==2 else pulses(seed,6*j)):
                    key.value=value
                    key.keyframe_insert(data_path='value',frame=frame)
            me.shape_keys.animation_data.action.name=self.name+'_North'
            bpy.data.objects.remove(src,do_unlink=True)
        me.update()
        return me


# Horizontal reach at the crown, bow, side bow, girth radius, count of
# scars along a 9 m reference shaft, weathering to a bare column.
TRUNK_FORMS=(
    (1.59, .53, .27,.159,90,.41),
    (1.28, .32,-.25,.171,83,.58),
    ( .54, .21,-.13,.160,78,.81),
    ( .69,-.19, .14,.179,88,.36),
    ( .23,-.14,-.11,.154,84,.63),
    ( .39, .24, .21,.166,76,.50),
    ( .08, .09, .08,.184,31,.10),
    ( .26,-.12,-.06,.17, 35,.14),
)


def stipe(k,mat):
    """Interlocking rows of scars between the flared root and scaly crown.
    Each cut is a bevelled ledge with a ridged underside. The raised
    shoulders progressively weather off toward the ground.
    """
    b=Mesh('Stipe_%02d'%k)
    r=Random(SEED+380+k)
    U=r.uniform
    reach,bow,sweep,radius,count,rough=TRUNK_FORMS[k]
    # Eight initiations move roughly half a course along the circumference
    # (8 * 137.5 degrees modulo 360). Thirteen make a near-upright rank.
    spiral=(-1 if k%3 else 1)*U(.63,1.48)
    ranks=8 if k<6 else 9
    if k<6:count=int(count*1.47)
    step=2*pi/ranks
    freq=U(.8,1.3)
    bend=U(-.172,.17)
    age=Random(SEED+329*k)
    heading=age.uniform(-pi,pi)
    cut_band=age.uniform(.43,.71)
    worn=(.21,.65,.34,.19,.52,.43,.13,.23)[k]

    def erosion(t,a):
        # The old, low rows are rubbed nearly flush. A strip trimmed
        # close by a climber runs partway up one side. A few bands of
        # cut leaf bases farther up have started to let go.
        sense=math.cos(a-heading+.31*math.sin(t*8))
        low=base.ease((.63-t)*3.)*worn
        smooth=base.ease((sense-.35)/.6)*base.ease((.76-t)*2)*.84
        peeled=base.ease((.104-abs(t-cut_band+.046*sense))/.073)
        return min(1,low+smooth+.88*peeled)

    shreds=[]
    spurs=[]
    def pos(t):
        # Slow bow and a slight change of direction at the old flood scar.
        q=min(1.,max(0.,t))
        shift=math.exp(-((q-.67)/.14)**2)*sin(q*pi)
        return Vector((reach*q+bow*sin(pi*q)+bend*shift,
                       sweep*sin(q*pi)*(.4+.73*q)+bend*.54*sin(2*pi*q),9*t))
    rings=[]
    for j in range(-2,count+2):
        t=j/count
        p=pos(t)
        boot=base.ease((t-.69)/.25)
        foot=base.ease((.08-t)/.095)
        phase=step*(.5*(j%2))+spiral*t
        width=radius*(1.+.48*foot+.213*boot+.072*sin(12*t+k)+.039*sin(43*t*freq+k))
        width*=1+U(-.037,.037)+.028*sin(j*.69)
        if j==count+1:width*=.62
        # Dense bands of resprouting after pruning alternate with years of
        # weathered bases. The cut faces darken close to water and the stem.
        split=sin(38*t+k)-.33*sin(89*t+freq)
        weather=base.ease((split+.18)*1.34)
        height_tint=.45+.55*base.ease(t/.09)
        c=height_tint*(.795+.28*weather-.06*boot)
        ring=[]
        for u in range(ranks):
            a=step*u+phase
            radial=axis(a+U(-.036,.036))
            v=p+radial*(width+U(-.006,.008))+Z*U(-.012,.012)
            rubbed=erosion(t,a)
            col=mix((.73,.61,.54),(1.02,1.,1.06),rubbed)
            col=scale(col,c*U(.64,.99))
            ring.append(b.v(v,col))
        rings.append(ring)
        if len(rings)<3:continue
        # Complete a course of diamonds, points between the previous rows.
        for u in range(ranks):
            v=(u+(j-1)%2)%ranks
            hi,lo=rings[-1][v],rings[-3][v]
            lft,rgt=rings[-2][u],rings[-2][(u+1)%ranks]
            a=step*u+step*(.5+.5*((j-1)%2))+spiral*(t-1/count)
            normal=axis(a)
            tangent=axis(a+pi/2)
            if k>=6 or (r.random()<(.045+.106*weather)*(1-boot)):
                b.f(lo,rgt,hi,lft)
                continue
            rubbed=erosion(t,a)
            exposed=mix((1.,.919,.83),(1.07,1.05,1.10),rubbed)
            tone=scale(exposed,c*U(.69,1.34))
            relief=.011+rough*U(.015,.051)-weather*.007+boot*U(.022,.095)
            if r.random()<.087:relief*=U(.28,.64)
            relief*=1-.92*rubbed
            if boot and age.random()<.19:relief*=age.uniform(.29,1.35)
            # Toothed under the crown, flatter old timber below.
            ledge=pos(t-1/count)+normal*(width+relief)+Z*U(.013,.032)
            left=ledge-tangent*U(.026,.054)+Z*U(-.005,.006)
            right=ledge+tangent*U(.022,.053)+Z*U(-.005,.006)
            v1=b.v(left,tone)
            v2=b.v(right,scale(tone,U(.85,1.12)))
            b.f(lo,rgt,v2,v1)
            b.f(lo,v1,lft)
            b.f(lft,v1,hi)
            b.f(hi,v1,v2)
            b.f(hi,v2,rgt)
            # Woody splinters and brittle papery edges on a few courses.
            # Keep these out of the list of shaft rings used for closure.
            if .38<t<.975 and rubbed<.6 and age.random()<.034+.126*boot:
                shreds.append((left,right,normal,tangent,tone))
                if boot or (t>.58 and weather>.70):
                    spurs.append((left,right,normal,tangent,tone,boot))
    # Close both serrated ends. The lower end is buried, the upper nestles
    # under the tightly wrapped boots of the innermost green stems.
    for j in range(ranks):
        nxt=(j+1)%ranks
        b.f(rings[0][j],rings[0][nxt],rings[1][j])
        b.f(rings[-1][nxt],rings[-1][j],rings[-2][(j+(count+1)%2)%ranks])
    b.f(*rings[-1])
    b.f(*reversed(rings[0]))
    for left,right,out,side,c in shreds:
        for _ in range(age.randint(1,4)):
            basept=left.lerp(right,age.uniform(.03,.96))
            wid=age.uniform(.007,.034)
            dr=age.uniform(.011,.061)
            length=age.uniform(.077,.309)
            lower=basept-side*age.uniform(-.041,.052)+out*dr-Z*length
            mid=basept.lerp(lower,.51)+out*.012
            tint=scale(c,age.uniform(.57,1.17))
            root=basept-.016*out
            i=b.v(root,tint)
            j=b.v(root+side*wid,scale(tint,.86))
            m=b.v(mid,scale(tint,.85))
            n=b.v(mid+side*wid*.71,scale(tint,.71))
            tip=b.v(lower,scale(tint,1.27))
            b.f(i,m,n,j)
            b.f(m,tip,n)
    # The stub of a previously cut petiole may tear off along its fibres.
    # These shoulders need a real projecting edge in the backlit views.
    # Only a few survive on the exposed side of each trimmed stem.
    for left,right,out,side,c,boot in age.sample(spurs,min(len(spurs),22+k*2)):
        seam=(left+right)*.5
        pull=age.uniform(-.05,.05)*side
        slope=age.uniform(.02,.12)*Z*boot
        size=age.uniform(.056,.193)*(.3+.7*boot)
        end=seam+pull+out*size+slope
        torn=end+Z*age.uniform(-.039,.042)
        fold=seam-out*.057-Z*.071
        root=b.v(fold,scale(c,.31))
        a=b.v(left-out*.024,scale(c,.58))
        z=b.v(right-out*.024,scale(c,.59))
        x=b.v(torn-side*.025,scale(c,1.47))
        y=b.v(end+side*.031,scale(c,1.21))
        edge=b.v(end-Z*.032,scale(c,.92))
        b.f(a,x,edge,root)
        b.f(root,edge,y,z)
        b.f(a,z,y,x)
        b.f(x,y,edge)
        for sign in (-1,1):
            p=end+sign*side*age.uniform(.02,.046)+out*age.uniform(.05,.135)
            p+=Z*age.uniform(-.22,.08)
            b.f(x if sign<0 else y,edge,b.v(p,scale(c,1.62)))
    return b.make(mat),reach


# Number of new and mature leaves, base angle at an emerging frond,
# extra arch of the outer whirl, fullness of the pinnae, weathering,
# drift of the leaf plane toward sun, shortening of old leaf length.
# Positive X is reversed for a left-handed spiral, negative Y is downwind.
HABITS=(
    (19,25, -5,-12,1.14,.65, .28,.95), # pruned, lifting outer fan
    (23,29,  5, 10,1.26,.33,-.11,1.08),# heavy, young uncut growth
    (22,28, -3, 15,1.18,.85,-.33,1.16),# open, long half-dead leaves
    (21,24,  1, -4,1.03,.47, .39,1.),  # airy and wind-swept
    (24,28,  9, 13,1.22,.66,-.27,1.12),# tall spear head, ragged skirt
    (18,24,-7,  5,1.23,.86, .07,.97),  # stocky olive crown
)
HEART_FRAC=.435


def anatomy(r,age,form,dry):
    """Length, pitch entering the fan, total fall, curvature exponent.
    The lowest leaves hook back, the young folded ones point skywards.
    """
    _,_,lift,arc,_,_,_,old=HABITS[form]
    U=r.uniform
    l=U(2.91,3.68)
    # Folded new spears emerge at different lengths.
    l*=.43+.57*base.ease(age/.23)
    l*=1+(old-1)*base.ease((age-.56)/.33)
    start=87-60.5*age**1.25+lift+U(-7,8)
    bend=U(.87,1.56)+.14*base.ease(age/.5)
    turn=11+120*base.ease((age-.02)/.91)+U(-14,15)+arc*age
    # Only the inner spears stay upright. A fresh leaf opens to the
    # sides before the heaviest end begins to hang below the collar.
    turn+=(21,17,24,11,3,22)[form]*math.exp(-((age-.293)/.157)**2)
    bend+=(-.18,.18,-.12,.09,.11,-.12)[form]
    if age<.105:
        turn*=.40
        start=U(80,91)+lift*.22
    if dry:
        start=U(-25,21)
        turn=start+U(85,117)
        l=U(1.75,3.26)
        bend=U(.38,.96)
    return l,start,turn,bend


def pigment(r,age,form,dry):
    """Yellow spears, silvery adult wax, then chlorosis and dry straw.
    Keep the large shifts together over a whole leaf, visible at distance.
    """
    dust=HABITS[form][5]
    patina=r.uniform(.09,.35)*dust
    grey=(.34,.329,.251)
    if dry:
        colour=mix((.134,.078,.038),(.363,.249,.141),r.random())
        return scale(colour,r.uniform(.69,1.16))
    wet=r.random()
    leaf=mix((.228,.314,.079),(.094,.147,.077),base.ease(age/.36))
    leaf=mix(leaf,(.060,.133,.074),wet*.26)
    leaf=mix(leaf,grey,patina)
    bloom=base.ease((age+.02)/.31)*(1-base.ease((age-.45)/.31))
    leaf=tuple(u+bloom*v for u,v in zip(leaf,(.067,.072,.102)))
    if age>.57:
        yellow=mix((.134,.189,.056),(.217,.202,.089),wet)
        leaf=mix(leaf,yellow,base.ease((age-.57)/.35)*(.41+.49*dust))
    if age>.79:
        senescence=base.ease((age-.79)/.19)*base.ease((dust+.71*wet-.91)/.45)
        leaf=mix(leaf,(.298,.173,.079),senescence)
    return scale(leaf,r.uniform(.71,1.21))


def leaflet(b,detail,p,vec,delta,gutter,ray,ln,curl,c,tip,drift,rolled):
    """Edges in tapered pairs. Longitudinal fold and a heavier drooping end."""
    p0=p-vec*.83
    p1=p+vec*.83
    end=p+ln*(ray-curl*Z+delta)
    basec=scale(c,.78)
    a=b.v(p0,basec,drift[0])
    d=b.v(p1,basec,drift[0])
    e=b.v(end,tip,drift[2])
    if not detail:
        b.f(a,d,e)
        return
    mid=p+ln*(ray*.54-Z*(curl*.22)+delta*.32)
    # The middle of each blade twists slightly about its own long axis,
    # flashing the silver face in the light. Both root and end stay put
    # relative to the bending rib. Opposite sides move in opposite senses.
    twist=gutter*min(.47,ln*.73)
    shift=Vector(drift[1][2])
    f=b.v(mid-vec*.95,c,(*drift[1][:2],tuple(shift-twist)))
    g=b.v(mid+vec*.95,c,(*drift[1][:2],tuple(shift+twist)))
    if rolled:
        # The fold is shallower as the leaflet opens. Shade either vane
        # independently to get the broken silver highlights in backlight.
        h=b.v(p,basec,drift[0])  # keeled edge anchored in the midrib
        j=b.v(mid-gutter*.67,scale(c,.93),drift[1])
        b.f(a,h,j,f)
        b.f(h,d,g,j)
        b.f(f,j,e)
        b.f(j,g,e)
    else:
        b.f(a,d,g,f)
        b.f(f,g,e)


def pinnae(r,tally):
    """Groups of one to five. Neighbours share insertion angle and open
    in a comb, rather than pointing independently in every direction.
    """
    U=r.uniform
    for side in (-1,1):
        n=tally//2
        j=0
        while j<n:
            group=min(r.choice((1,2,2,3,3,3,4,5)),n-j)
            spread=U(.79,.99)
            start=U(.0,.86)+(group-1)*(1-spread)*.42
            rake=U(.461,.51)
            fold=U(.355,.413)
            phase=U(-.018,.018)
            for k in range(group):
                t=(j+start+(k+U(-.17,.17))*spread)/n
                yield side,.181+.809*t,rake,fold,phase+(k-(group-1)*.5)*.006
            j+=group


def frond(b,r,ang,age,kind,detail,form):
    """Integrate a bending rachis, with real pinnae in its twisting plane."""
    U=r.uniform
    dry=kind in ('skirt','snap')
    broken=kind=='snap'
    torn=kind=='stump'
    pendulous=kind=='retained'
    length,pitch,drop,bend=anatomy(r,age,form,dry)
    # At the bottom of the crown the leaf has yielded under its weight.
    # Gravity straightens the hanging part. Old live leaves outboard of
    # it turn over more slowly than the bleached, partly collapsed skirt.
    if kind=='spear':
        length,pitch,drop,bend=3.41,83.,25.,1.32
    if pendulous:
        length=U(3.60,4.45)
        pitch=U(-14,17)+(5,-4,8)[form]
        hinge=U(.37,.69)+(.0,-.07,.12)[form]
        fall=U(-101,-78)
    elif dry:
        length*=1.17
        hinge=U(.20,.45)
        fall=U(-101,-84)
    if broken:
        # A split in the midrib acts as a hinge. After the kink the free
        # section hangs nearly vertically and corkscrews in the wind.
        splinter=Random(SEED+int(ang*5971)).uniform
        fold_at=splinter(.32,.54)
        low=splinter(-103.,-80.)
        pitch=splinter(6,31)
        drop=splinter(33,51)
        bend=1.16
    if torn:
        length=U(.54,1.57)
        pitch=U(-14,37)
        drop=U(14,48)
    _,_,_,_,fullness,weather,bias,_=HABITS[form]
    spiral=U(-.41,.41)
    roll_tip=U(-.75,.75)
    lag=U(.025,.61)
    strength=U(.136,.166)
    chroma=pigment(r,age,form,dry)
    if pendulous:
        chroma=mix(chroma,((.102,.152,.07),(.152,.153,.072),(.294,.188,.107))[form],U(.19,.76))
        bias*=.44
        strength*=.91
    chaff=mix((.261,.178,.063),(.138,.102,.04),r.random())
    if not dry:
        chaff=mix((.234,.273,.088),chaff,base.ease((age-.19)/.51))
    nodes=RIB_SEGMENTS[detail]
    count=PINNAE[detail]
    if age<.105: count=int(count*.60)
    if dry:count=int(count*.61)
    if torn:
        strength*=.43
        chroma=mix(chroma,(.197,.127,.047),.67)
        count=28
    start=axis(ang)*.084+Z*(.15-.55*age)
    coords=[start]
    downwind=U(.05,.158)
    def section(t):
        el=radians(pitch-drop*t**bend)
        if pendulous or kind=='skirt':
            # Smooth change in curvature into a long, near-vertical fall.
            v=base.ease(t/hinge)
            el=radians(pitch*(1-v)+fall*v+6*sin(t*8+ang)*v)
        elif not (torn or broken):
            # Overhanging old leaves do not curl back into the trunk.
            q=base.ease((age-.54)/.36)
            depth=(.10,.68,.90,.32,.75,.51)[form]
            phase=base.ease(t/(1.04-.31*depth))
            end=radians(-76.-19*depth+9*sin(ang))
            el=el*(1-q*depth)+q*depth*((1-phase)*radians(pitch)+phase*end)
        if broken:
            f=base.ease((t-fold_at)/.104)
            el=el*(1.-f)+radians(low+14*(1.-t))*f
        a=ang+spiral*t*t
        A=axis(a)*cos(el)+Z*sin(el)
        # A persistent wind and a favoured side for light. Lopsided arch,
        # especially in sheltered mature trees overtaken by neighbours.
        A=(A+t*(Vector((bias,-downwind,0))*(.37+.35*age))).normalized()
        lateral=axis(a+pi/2)
        cross=A.cross(lateral).normalized()
        roll=roll_tip*t*t
        if broken:roll+=f*roll_tip
        normal=cross*cos(roll)-lateral*sin(roll)
        return A,normal.cross(A).normalized(),normal
    def position(t):
        j=min(nodes-1,int(t*nodes))
        return coords[j].lerp(coords[j+1],t*nodes-j)
    # Accumulate cantilever deflection, removing the axial component of
    # the force to first order. Slow response at the end of the frond.
    displacements=[Vector()]
    for i in range(nodes):
        t=(i+.5)/nodes
        axis_t=section(t)[0]
        coords.append(coords[-1]+axis_t*(length/nodes))
        push=BREEZE-axis_t*(.72*axis_t.dot(BREEZE))
        displacements.append(displacements[-1]+push*(2*t/nodes))
    response=strength/max(.66,displacements[-1].length)
    def wind(t,leaf=0,flutter=0):
        j=min(nodes-1,int(t*nodes))
        d=displacements[j].lerp(displacements[j+1],t*nodes-j)*response
        d+=(BREEZE*.013+Z*(.55*flutter))*leaf
        q=min(.98,lag+.215*t+.14*leaf)
        riffle=(Z*flutter*1.65+BREEZE*abs(flutter)*.85)*(leaf*leaf)
        return tuple(d*(1-q)),tuple(d*q),tuple(riffle)
    old=None
    b.finish=.625
    for i,p in enumerate(coords):
        t=i/nodes
        _,side,up=section(t)
        w=.059*(1-t)**2.1+(.024 if torn else .006)
        c=scale(mix(chaff,chroma,t*.68),U(.75,1.2))
        ring=[b.v(p+side*(w*xx)+up*(w*zz),scale(c,k),wind(t))
              for xx,zz,k in ((-1,-.35,.84),(1,-.35,.87),(0,.64,1.13))]
        if old:b.bridge(old,ring)
        old=ring
    # Blown-out rachises dry from the torn end. A small pale split face.
    if torn:
        split=b.v(coords[-1]+section(1.)[0]*.035,(.37,.214,.089),wind(1.))
        for j in range(3):b.f(old[j-1],old[j],split)
    agefold=base.ease((age-.035)/.10)
    blade=U(.97,1.21)*fullness
    damage=U(.06,.33)*weather*age
    if pendulous:damage*=2.9
    lacuna=U(.34,.9)
    dryend=U(.83,1.53)-age*weather*.16
    for side,t,rake,fold,phase in pinnae(r,count):
        p=position(t)
        A,S,N=section(t)
        expansion=.13+.87*base.ease((t-.184)/.195)
        extent=expansion*(1-.71*base.ease((t-.70)/.31))
        ln=U(.424,.562)*extent*blade
        w=U(.023,.037)*(3.81,1.86,1.02)[detail]*min(1.,.25+extent)
        if dry:w*=1.22
        # An exposed spray loses leaflets in strips. Keep the protected
        # side longer and track loss along each strip to its neighbours.
        wear=base.ease((age-.47)/.45)*(.41+.59*weather)
        tatter=base.ease((sin(43*t+ang*3+side)+sin(t*18-side*ang)-.39)/.93)*wear
        ln*=1-.51*tatter
        w*=1-.29*tatter
        if torn:
            ln*=U(.04,.72)*t
            w*=.82
        if broken and abs(t-fold_at)<.135:
            ln*=.16
        scar=abs(t-lacuna)
        if age>.56 and scar<damage*.18 and r.random()<.72:
            ln*=U(.09,.64)
        fold+=U(-.019,.019)+phase+.126*sin(t*8+ang+side)+.16*(1-age)
        lean=(S*(cos(fold)*side)+N*sin(fold))
        rake+=.62*base.ease((t-.60)/.40)+phase+.12*sin(t*6-ang)
        ray=(lean*agefold+A*(rake+.14*cos(ang)+.41*(1-agefold))).normalized()
        edge=(A-ray*ray.dot(A))
        if edge.length<.01:edge=S
        edge.normalize()
        shallow=edge.cross(ray)
        flutter=(U(-.012,.012)+.011*cos(ang+13*t+side)) * min(1.,ln/.33)
        twist=U(-.31,.31)+roll_tip*.32+.17*sin(ang*2+13*t+side)
        vec=(edge*cos(twist)+shallow*sin(twist))*(w*.54)
        gutter=ray.cross(vec)*side*U(.36,.72)
        delta=N*U(-.014,.014)+S*phase
        curl=U(.133,.164)+.154*age
        if pendulous:curl+=.18+.49*tatter
        if dry:curl=U(.53,1.28)
        vane=U(.57,1.42)
        # Dry tips lose their bloom, healthy leaflets vary by angle and age.
        b.finish=(.68 if dry else .381+.097*age+.053*sin(ang+t*4)+.095*(1.11-vane))
        shade=scale(chroma,vane*(.84+.27*base.ease((t-.37)/.35)))
        burnt=base.ease((t-dryend+.06)/.15)
        tip=mix(scale(shade,U(1.19,1.56)),(.327,.226,.111),min(1,burnt+U(.0,.21)*age+.43*tatter))
        drift=(wind(t),wind(t,.5,flutter),wind(t,1.,flutter))
        # Fold most strongly where it shows in profile. In the compact
        # whorl the close-set folded shoots largely hide one another.
        rolled=detail==2 and t>.30 and r.random()<(.13 if age<HEART_FRAC else .31)
        leaflet(b,detail,p,vec,delta,gutter,ray,ln,curl,shade,tip,drift,rolled)


def crown(kind,k,mat):
    """One spiral. Index zero lies at the first mature leaf in the fan."""
    b=Mesh('Fronds_%s_%d'%(kind,k))
    seed=wind_seed(kind,k)
    r=Random(seed)
    detail=2 if k<3 else 1
    early,late=HABITS[k][0:2]
    start=0
    if kind=='heart':
        ages=[HEART_FRAC*(i+.52)/early for i in range(early)]
        start=-early
    elif kind=='fan':
        ages=[HEART_FRAC+(1-HEART_FRAC)*(i+.55)/late for i in range(late)]
    elif kind=='gap':
        ages=[.443+.55*i/27 for i in range(27)]
    elif kind=='storm':
        ages=[.44+.27*i/9 for i in range(9)]
    elif kind=='horizon':
        ages=[(i+.3)/HORIZON_FRONDS for i in range(HORIZON_FRONDS)]
        detail=0
    elif kind=='retained':
        n=(6,8,5)[k]
        ages=[.847+i*.154/n for i in range(n)]
        detail=1
    elif kind=='skirt':
        ages=[1.0]*r.randint(*SKIRT_RANGE)
        detail=1
    elif kind=='snap':
        ages=[.9]*SNAPPED_FRONDS
        detail=1
    a0=r.uniform(0,2*pi)
    for i,age in enumerate(ages):
        theta=(start+i)*GOLDEN+r.uniform(-.143,.143)
        if kind=='gap' and sin(theta)>.40:continue
        if kind=='snap':theta=(-1.21 if k else -.58)+r.uniform(-.72,.72)
        if kind=='skirt':theta+=a0
        if kind=='retained':theta+=a0+r.uniform(-.26,.26)
        frond(b,r,theta,age,kind,detail,k)
    if kind=='storm':
        for i in range(STORM_REMAINS):
            theta=(i+len(ages))*GOLDEN+r.uniform(-.143,.143)
            frond(b,r,theta,.71+i*.026,'stump',1,k)
    if k==0 and kind=='heart':
        # An opening spear and three intermediate leaves part the young
        # fan. Their looser tips break the line of the outermost spears.
        for j,t in enumerate((.223,.297,.358,.416)):
            frond(b,r,(-early-4+j)*GOLDEN,t,'spear' if not j else kind,detail,k)
    # Arrays are temporary construction data. Use the tips in all three
    # dimensions to allow the new season to push out towards a light gap.
    pts=np.asarray(b.points,dtype='f')
    return b.make(mat,seed),pts[:,2].max(),pts


def fit_crown(forms,diameter,height,angles,hand,oval):
    """Size the combined fan after inclining the newer leaves.
    The vertical component of any tip is a*width_scale + b*height_scale.
    Solve for the highest tip at the surveyed height, whatever its rank.
    """
    axes=[]
    for (_,_,pts),angle in zip(forms,angles):
        R=np.asarray(Euler(angle).to_matrix(),dtype='f')
        plane=(pts[:,:2]*np.array((hand,oval),dtype='f')) @ R[:,:2].T
        upright=pts[:,2:3]*R[:,2]
        axes.append((plane,upright))
    horizontal=np.concatenate([a for a,b in axes]).T.copy()
    vertical=np.concatenate([b for a,b in axes]).T.copy()
    plus=vertical[2]>.001
    x,z=horizontal[2,plus],vertical[2,plus]
    scale_w=1.
    for _ in range(4):
        scale_h=np.min((height-scale_w*x)/z)
        span=np.ptp(horizontal[:2]*scale_w+vertical[:2]*scale_h,axis=1)
        change=min(diameter/span.mean(),5.98/span.max())
        if diameter>4.5:change=max(change,5.015/span.mean())
        scale_w*=change
        if abs(change-1)<.00025:break
    return float(scale_w),float(np.min((height-scale_w*x)/z))


def boots(mat):
    """Pruned fans. Cupped, overlapping leaf bases enclose the last metre.
    The scar at the cut is lighter, sometimes split into a pair of tongues.
    """
    b=Mesh('Boots')
    r=Random(SEED+102)
    U=r.uniform
    for i in range(PRUNED_BASES):
        a=GOLDEN*i+U(-.093,.09)
        depth=.27+.029*i+U(-.025,.025)
        side=axis(a+pi/2)
        rad=axis(a)
        p=Vector((-.064*depth,0,-depth))
        c=scale((.168,.085,.034),U(.44,1.15))
        w=U(.057,.094)
        # The older stubs are worn down. Half-cut young leaves, and
        # the outward spines on them, still point up between the fans.
        fresh=1-i/PRUNED_BASES
        reach=.296+U(-.024,.086)+U(.077,.424)*fresh
        rise=U(.073,.18)+fresh*U(.066,.43)
        direction=rad*reach+Z*rise+side*U(-.072,.072)
        end=p+direction
        up=direction.cross(side).normalized()
        old=None
        wedge=U(-.047,.071)
        for u in (.23,.65,1.):
            centre=p+direction*u+Z*(.05*sin(pi*u))
            now=[]
            for xx,zz,mul in ((-1.,.5,.85),(-.45,-.78,.68),(.48,-.78,.83),(1.,.3,1.1),(0,-.24,.42)):
                q=centre+(side*xx+up*zz)*w*(1-.45*u)
                q+=direction.normalized()*(wedge*xx+U(-.023,.023))*u*u
                col=scale(c,mul*(.61+u*u))
                now.append(b.v(q,col))
            if old:b.bridge(old,now)
            old=now
        cut=b.v(end+direction*.033,mix(c,(.34,.187,.064),U(.15,.9)))
        for j in range(len(now)):
            b.f(now[j-1],now[j],cut)
        if i%4:
            for k in range(r.randint(2,7)):
                bar=direction*U(.04,.33)
                bar+=up*U(-.039,.041)
                middle=end+side*U(-.041,.041)-up*.023
                p0=b.v(middle-direction*.21,scale(c,1.13))
                p1=b.v(middle-direction*.21+side*U(.007,.025),scale(c,1.25))
                tip=b.v(middle+bar,scale(c,1.86))
                b.f(p0,p1,tip)
    return b.make(mat)


def tow(mat):
    """Hanging sheaths fray into amber cords. A few long streamers move
    under the skirt. Scale and rotation keep the loose ends in the breeze.
    """
    b=Mesh('Tow')
    r=Random(SEED+103)
    U=r.uniform
    for i in range(TORN_SHEATHS):
        a=GOLDEN*i+U(-.19,.19)
        depth=U(.32,.87)
        reach=U(.32,.61)
        fall=U(.44,2.13)
        drift=U(-.34,.23)
        side=axis(a+pi/2)
        rad=axis(a)
        c=scale((.186,.094,.036),U(.36,1.34))
        for j in range(r.randint(11,24)):
            length=fall*U(.41,1.21)
            width=U(.006,.028)
            if j<3:width*=1.9
            waver=U(-.047,.048)
            phase=U(-pi,pi)
            root=U(-.076,.073)
            spread=U(-.112,.096)
            shade=scale(c,U(.56,1.34))
            old=None
            for k in range(6):
                t=k*.2
                arch=math.sin(t*pi)
                q=.10+reach*(1-(1-t)**5)*(.81+U(-.04,.04))+.074*arch
                p=rad*q-Z*(depth+t*length)
                p+=side*(root+spread*t+drift*t*t+waver*sin(phase+6*t))
                p+=BREEZE*(.06*t*t*length)
                vec=(side*cos(phase+1.7*t)+rad*sin(phase+1.7*t))*width*(1.18-t)
                tone=scale(shade,U(.76,1.19)*(.66+.71*t))
                d=BREEZE*(.045*t*t*length)
                wind=(tuple(d*(1-t)),tuple(d*t))
                now=(b.v(p-vec,tone,wind),b.v(p+vec,scale(tone,.77),wind))
                if old:b.f(old[0],old[1],now[1],now[0])
                old=now
    return b.make(mat,SEED+210)


def split_petiole(k,mat):
    """A pruner's half-cut leaf. The foot sticks out of the collar and
    the wood splits at the heel. Rib fibres with a handful of old pinnae
    still on them peel down one side of the stem. Three different cuts.
    """
    b=Mesh('Peeling_base_%d'%k)
    r=Random(SEED+456+k)
    U=r.uniform
    b.finish=.73
    for i in range((3,5,4)[k]):
        az=U(-.37,.37)+(pi*.76 if i>2 else 0)
        eye=axis(az)
        side=axis(az+pi/2)
        depth=U(.33,.62)
        dry=scale((.258,.145,.056),U(.56,1.10))
        pale=mix(dry,(.438,.325,.194),U(.3,.77))
        foot=-Z*depth
        width=U(.056,.095)
        reach=U(.47,.84)
        end=foot+reach*eye+Z*U(-.28,.16)
        drop=U(1.04,2.42) if i else (2.43,2.99,2.62)[k]
        drift=U(-.39,.24)
        cork=U(-1.37,1.42)
        q=U(-.16,.23)
        def rib(t):
            out=eye*(.148*math.sin(t*pi)+q*t)
            return end+out+side*(drift*t**1.4)+BREEZE*(t*t*.14)-Z*(drop*t)
        def swing(t):
            sway=BREEZE*(.11*t*t*drop/2.76)
            return tuple(sway*.25),tuple(sway*.75)
        # A trough-shaped, folded rachis. The dark rib persists after
        # the paper along the outside has perished in strips.
        old=None
        for j in range(-3,9):
            t=max(0,j/8)
            p=rib(t) if j>=0 else foot.lerp(end,1+j/3)+Z*(.079*sin((j+3)*pi/3))
            a=side*cos(cork*t)+eye*sin(cork*t)
            w=width*(1.-.84*t)
            c=scale(dry,(.69+.67*t)*U(.82,1.19))
            folds=[b.v(p+w*(a*dx+eye*dy),scale(c,val),swing(t))
                   for dx,dy,val in ((-1.,0.,1.),(.04,.49,.66),(.87,0.,1.11))]
            if old:
                b.f(old[0],old[1],folds[1],folds[0])
                b.f(old[1],old[2],folds[2],folds[1])
            old=folds
        for j in range(23):
            # Missing barbs form one long gap rather than scattered holes.
            if 9-k<=j<=12+k:continue
            t=(j+.5)/23
            corner=rib(t)
            wind=swing(t)
            vec=side*(1 if j%2 else -1)
            length=U(.17,.53)*(.37 if r.random()<.24 else 1)
            fall=U(.78,1.17)
            p=corner+length*(vec*U(.33,.79)+eye*U(-.25,.34)-Z*fall)
            middle=corner.lerp(p,.41)+eye*.038+Z*.067
            c=scale(pale,U(.63,1.17))
            w=U(.008,.021)*eye
            u=b.v(corner,dry,wind)
            v=b.v(corner-Z*.019,dry,wind)
            m=b.v(middle-w,c,swing(t+.045))
            n=b.v(middle+w,c,swing(t+.045))
            tip=b.v(p,scale(c,1.18),swing(t+.11))
            b.f(u,v,m,n)
            b.f(m,n,tip)
    return b.make(mat,SEED+738+k)


def rootlets(mat):
    """Aerial root initials and their silt stains about the swollen foot."""
    b=Mesh('Rootlets')
    r=Random(SEED+119)
    U=r.uniform
    for i in range(ROOTLETS):
        a=i*GOLDEN+U(-.058,.058)
        rad,side=axis(a),axis(a+pi/2)
        width=U(.004,.014)
        high=U(.103,.374)+.075*sin(3*a)
        reach=U(.229,.335)+.022*sin(a*4)
        drift=U(-.078,.072)
        colour=scale((.086,.054,.029),U(.36,1.35))
        old=None
        for u,v in ((0,.47),(.4,.84),(.69,.92),(1,1)):
            p=rad*(reach*v)+Z*(high*(1-u)-u*.072)+side*(drift*u*u)
            w=width*(1-.52*u)
            ring=[b.v(p+(side*xx+rad*yy)*w,scale(colour,(1.47-u)*tint))
                  for xx,yy,tint in ((-1,0,1.12),(0,1,.97),(1,-.6,.72))]
            if old:b.bridge(old,ring)
            old=ring
    return b.make(mat)


# Dates share only the two bunch meshes. Bunch motion is about the root of
# the load-bearing rachis, with a separate phase for each pendulum.
def stalk(b,centres,guide,thickness,c0,c1,n):
    """A tapered polygonal stem, following the actual line of attachments."""
    old=None
    b.finish=.64
    for i,p in enumerate(centres):
        t=i/(len(centres)-1)
        tangent=(centres[min(i+1,len(centres)-1)]-centres[max(0,i-1)]).normalized()
        right=tangent.cross(guide).normalized()
        up=tangent.cross(right)
        color=mix(c0,c1,t)
        w=thickness*(1-.64*t)
        ring=[b.v(p+w*(right*cos(k*2*pi/n)+up*sin(k*2*pi/n)),color) for k in range(n)]
        if old:b.bridge(old,ring)
        old=ring
    b.f(*ring)


def date(b,r,p,a,t,ripeness):
    """Oblong fruit with a small pale calyx and a duskier, soft far end."""
    U=r.uniform
    length=U(.048,.071)
    width=U(.016,.023)
    shade=U(.72,1.13)
    b.finish=.35+.1*ripeness
    pm=base.clamp(ripeness+U(-.27,.25)+.17*(1-t))
    pigment=scale(mix((.286,.038,.008),(.79,.278,.026),pm),shade)
    tangent=(axis(a)*U(.41,1.71)-Z).normalized()
    side=axis(a+pi/2)
    out=tangent.cross(side)
    cap=b.v(p,mix((.249,.136,.032),pigment,.33))
    tip=b.v(p+tangent*length,scale(pigment,.57))
    def belt(u,w,lit):
        mid=p+tangent*(u*length)
        return [b.v(mid+(side*cos(k*2*pi/DRUPE_SIDES)+out*sin(k*2*pi/DRUPE_SIDES))*(width*w),
                    scale(pigment,lit)) for k in range(DRUPE_SIDES)]
    a=belt(.29,.96,1.1)
    d=belt(.73,.83,.87)
    b.bridge(a,d)
    for k in range(DRUPE_SIDES):
        b.f(cap,a[k],a[k-1])
        b.f(tip,d[k-1],d[k])


def infructescence(stripped,mat):
    b=Mesh('Gleanings' if stripped else 'Rutab')
    r=Random(SEED+39+stripped)
    U=r.uniform
    saddle=Vector((.887,.056,-.522))
    stem=[saddle*(j/11)+Z*(.253*sin(j*pi/11)) for j in range(12)]
    tawny=(.387,.183,.019)
    stalk(b,stem,Vector((0,1,0)),.049,(.18,.134,.041),tawny,6)
    for i in range(STRANDS[stripped]):
        a=i*GOLDEN+U(-.1,.1)
        direction=axis(a)
        spread=(.205 if stripped else .177)*math.sqrt((i+1)/STRANDS[stripped])
        reach=U(.65,.90)-.74*spread
        n=r.randrange(12,19)
        sway=U(-.04,.058)
        colour=U(.11,.89)
        points=[]
        # From a common fork, spray out and curve back under gravity.
        for j in range(n+1):
            t=j/n
            lateral=spread*(1.14*(1-(1-t)**4)-.48*t*t)
            c=saddle+direction*lateral-Z*(reach*t)
            c+=axis(a+pi/2)*(sway*sin(4*t))+axis(j*GOLDEN)*U(0,.008)
            points.append(c if j else saddle)
        stalk(b,points,axis(a+pi/2),.008,tawny,(.459,.21,.033),3)
        last=r.randint(4,n-2) if stripped else n
        for j in range(1,last+1):
            if r.random()<(.25 if stripped else .047):continue
            date(b,r,points[j],a+j*GOLDEN+U(-.32,.32),j/n,colour)
    return b.make(mat)


def choose_lean(i,root,d,r):
    """Check a collar, particularly the 2 minaret shoulders and drift gaps."""
    a=r.uniform(-pi,pi)
    x,y,z=root
    group=base.PALM_SITES[i][0]
    if group=='egret':
        a0=base.camera_pos(520)[:2]
        ray=(a0,base.MINARET[:2])
        if base.path_distance(x,y,ray)<6:
            line=Vector(base.MINARET[:2])-Vector(a0)
            v=Vector((-line.y,line.x))
            if (Vector((x,y))-Vector(a0)).dot(v)<0:v.negate()
            a=math.atan2(v.y,v.x)
    if i in BOW_ANGLES:
        a=radians(BOW_ANGLES[i])
    for j in range(30):
        top=root+axis(a)*d
        # Flats lie behind the drifting camera. The infinite sightlines
        # through it can intersect those plots, the actual view rays cannot.
        if group=='flats' or (base.mirror_clear(top.x,top.y,6) and
                base.house_clear(top.x,top.y,1) and base.path_distance(top.x,top.y)>1.3):
            return a
        a+=GOLDEN
    raise ValueError('No clear collar at palm %d'%i)


def is_near(i):
    # Closest in either direction of travel. Not evaluated at render time.
    return (i<38 or 47<=i<=68 or i in (72,75) or 139<=i<=158 or
            165<=i<=170 or 197<=i<=199)


def instance_group():
    """Bend each linked frond mesh once, then use its evaluated surface at
    all of its sites. Deforming after placement multiplies the render memory.
    Local X-mirroring preserves the wind. None of the copies is realised.
    """
    ng=bpy.data.node_groups.new('PALMS_Bearing','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    seats=ng.interface.new_socket(name='Planting points',in_out='INPUT',socket_type='NodeSocketObject')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    n=ng.nodes
    link=ng.links.new
    def node(kind,x,y):
        a=n.new(kind)
        a.location=x,y
        return a
    # Local eddies travel south. The collar stays attached. Leaves on
    # the same tree feel the same intermittent twist within the main gust.
    # Feed the world station in metres so adjacent mesh variants agree,
    # even though each group has a different local origin.
    seconds=node('GeometryNodeInputSceneTime',-1900,-240)
    flow=node('ShaderNodeVectorMath',-1670,-240)
    flow.operation='SCALE'
    flow.inputs[0].default_value=base.WIND
    link(seconds.outputs['Seconds'],flow.inputs['Scale'])
    at=node('GeometryNodeInputNamedAttribute',-1670,40)
    at.data_type='FLOAT_VECTOR'
    at.inputs[0].default_value=PX+'station'
    drift=node('ShaderNodeVectorMath',-1440,-30)
    drift.operation='SUBTRACT'
    link(at.outputs[0],drift.inputs[0])
    link(flow.outputs[0],drift.inputs[1])
    gust=node('ShaderNodeTexNoise',-1230,-30)
    gust.inputs['Scale'].default_value=.113
    gust.inputs['Detail'].default_value=1.6
    gust.inputs['Roughness'].default_value=.37
    link(drift.outputs[0],gust.inputs['Vector'])
    centre=node('ShaderNodeVectorMath',-1000,-30)
    centre.operation='SUBTRACT'
    centre.inputs[1].default_value=(.5,.5,.5)
    link(gust.outputs['Color'],centre.inputs[0])
    torque=node('ShaderNodeVectorMath',-790,-30)
    torque.operation='MULTIPLY'
    torque.inputs[1].default_value=(.047,.018,.023)
    link(centre.outputs[0],torque.inputs[0])
    # Short, young palms have flexible petiole bases. Keep the small
    # fans responsive even where the geometry scales down to half size.
    give=node('GeometryNodeInputNamedAttribute',-1020,-385)
    give.data_type='FLOAT_VECTOR'
    give.inputs[0].default_value=PX+'yield'
    twist=node('ShaderNodeVectorMath',-580,-30)
    twist.operation='ADD'
    link(torque.outputs[0],twist.inputs[0])
    link(give.outputs[0],twist.inputs[1])
    power=node('ShaderNodeVectorMath',-360,-30)
    power.operation='SCALE'
    link(twist.outputs[0],power.inputs[0])
    for frame,amount in pulses(125):
        value=power.inputs['Scale']
        value.default_value=.14+.86*amount
        value.keyframe_insert(data_path='default_value',frame=frame)
    ng.animation_data.action.name=PX+'Eddies'
    ii=node('NodeGroupInput',-560,810)
    oo=node('NodeGroupOutput',550,630)
    info=node('GeometryNodeObjectInfo',-340,910)
    link(ii.outputs[1],info.inputs['Object'])
    yaw=node('GeometryNodeInputNamedAttribute',-300,380)
    yaw.data_type='FLOAT_VECTOR'
    yaw.inputs[0].default_value='PALMS_yaw'
    size=node('GeometryNodeInputNamedAttribute',-20,105)
    size.data_type='FLOAT_VECTOR'
    size.inputs[0].default_value='PALMS_spread'
    flex=node('FunctionNodeRotateEuler',-20,380)
    flex.space='OBJECT'
    link(yaw.outputs[0],flex.inputs['Rotation'])
    link(power.outputs[0],flex.inputs['Rotate By'])
    inst=node('GeometryNodeInstanceOnPoints',270,630)
    link(info.outputs['Geometry'],inst.inputs['Points'])
    link(ii.outputs[0],inst.inputs['Instance'])
    link(flex.outputs[0],inst.inputs['Rotation'])
    link(size.outputs[0],inst.inputs['Scale'])
    link(inst.outputs[0],oo.inputs[0])
    return ng,seats.identifier


class Grove:
    def __init__(self):
        self.coll=bpy.data.collections.new('PALMS')
        bpy.context.scene.collection.children.link(self.coll)
        self.twig=tinted('Vascular bundles',.78)
        self.green=tinted('Glaucous pinnae',.417,.29)
        self.date=tinted('Khalal and rutab',.365,.098)
        self.skin=trunk_skin()
        self.trunks=[stipe(k,self.skin) for k in range(STIPES)]
        self.crowns={}
        self.plantings={}
        self.fruits=[infructescence(i,self.date) for i in (False,True)]
        self.stubs=boots(self.twig)
        self.bast=tow(self.green)
        self.peels=[split_petiole(k,self.green) for k in range(3)]
        self.roots=rootlets(self.twig)

    def put(self,name,mesh,point,yaw,sz=(1,1,1),tone=(1,1,1)):
        ob=bpy.data.objects.new(self.label+name,mesh)
        ob.location=point
        ob.rotation_euler.z=yaw
        ob.scale=sz
        ob.color=(*tone,1)
        self.coll.objects.link(ob)
        return ob

    def spread(self,mesh,point,yaw,sz,tone=(1,1,1),incline=(0.,0.)):
        data=self.plantings.setdefault(mesh,[])
        data.append((point,(*incline,yaw),sz,tone,self.index))

    def finish(self):
        """Point meshes hold transforms and tints. Their linked source is
        deformed before instancing. Keep both origins together for precision.
        """
        ng,socket=instance_group()
        for mesh,rows in self.plantings.items():
            centres,angles,sizes,waxes,ids=zip(*rows)
            origin=sum(centres,Vector())/len(centres)
            pts=bpy.data.meshes.new(mesh.name+'_Sites')
            pts.from_pydata([tuple(p-origin) for p in centres],[],[])
            extra=.019 if 'heart' in mesh.name else -.013
            hinges=[(extra if i in (198,199) else 0.,0.,0.) for i in ids]
            for name,values in (('yaw',angles),('spread',sizes),('bloom',waxes),
                                ('station',centres),('yield',hinges)):
                att=pts.attributes.new(PX+name,'FLOAT_VECTOR','POINT')
                att.data.foreach_set('vector',np.asarray(values,dtype='f').ravel())
            index=pts.attributes.new(PX+'site','INT','POINT')
            index.data.foreach_set('value',np.asarray(ids,dtype='i'))
            obj=bpy.data.objects.new(pts.name,pts)
            obj.location=origin
            self.coll.objects.link(obj)
            obj.hide_render=True
            obj.hide_select=True
            src=bpy.data.objects.new(mesh.name,mesh)
            src.location=origin
            self.coll.objects.link(src)
            m=src.modifiers.new(PX+'Spread','NODES')
            m.node_group=ng
            m[socket]=obj

    def get(self,kind,k):
        key=kind,k
        if key not in self.crowns:
            self.crowns[key]=crown(kind,k,self.green)
        return self.crowns[key]

    def fruit(self,i,point,r,seed):
        g,x,y,z,h=base.PALM_SITES[i]
        key=438 if g=='spit' else 463 if g=='islet' else 535 if g=='egret' else 696
        v=Vector(base.camera_pos(key))-point
        a=math.atan2(v.y,v.x)+r.uniform(-.44,.44)
        for j in range(CROPS.get(i,0)):
            glean=int(i in GLEANED and not j)
            s=r.uniform(.86,1.15)
            if i==197:a,s=2.9,1.09
            tone=(r.uniform(.87,1.09),r.uniform(.86,1.19),r.uniform(.82,1.21))
            ob=self.put('Bunch%d'%j,self.fruits[glean],point-Z*.13,
                        a+(.92 if j else -.85),(s,s,s),tone)
            ob.rotation_mode='ZYX'
            for f,angle in date_wind(seed,179*i+j,s,glean):
                ob.rotation_euler.x=angle
                ob.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
            ob.animation_data.action.name=ob.name+'_Load'

    def plant(self,i):
        self.index=i
        tag,x,y,z,h=base.PALM_SITES[i]
        self.label=PX+'%s_%03d_'%(tag,i)
        root=Vector((x,y,z))
        r=Random(SEED+i*971)
        U=r.uniform
        young=h<=6.1
        far=tag=='flats' or 180<=i<=196
        k,m=r.randrange(3),r.randrange(3)
        if not is_near(i):
            k+=3
            m+=3
        if i==197:k,m=0,1
        if i==198:k,m=2,1
        if i==199:k,m=1,2
        outer='gap' if i in GAP else 'storm' if i in STORM else 'fan'
        outer_form=m if outer=='fan' else 3
        if far:
            forms=[self.get('horizon',3+i%2)]
        else:
            forms=[self.get('heart',k),self.get(outer,outer_form)]
        height=h*.37 if young else U(2.51,3.13)
        if i==197:height=3.36
        width=U(1.60,2.02) if young else U(2.58,2.96)
        if i in (59,66,79,90):width=2.56
        if i==198:width=1.79
        stem=h-height
        radius=U(.87,1.12)*(.81 if young else 1)
        shape=(i%2 if i in LEAN else 6+i%2 if far else r.randrange(2,6))
        if i in (197,198):shape=3
        if i==199:shape=4
        mesh,d=self.trunks[shape]
        tilt=radians(INCLINED.get(i,0))
        length=(stem+d*radius*sin(tilt))/cos(tilt)
        span=d*radius*cos(tilt)+length*sin(tilt)
        a=choose_lean(i,root,span,r)
        tree=self.put('Stipe',mesh,root,a,(radius,radius,length/9),(.145,.112,.082))
        tree.rotation_euler.y=tilt
        tree['height_m']=h
        tree['survey_index']=i
        centre=root+axis(a)*span+Z*stem
        # Mirror X (spiral handedness) but preserve the direction of wind.
        hand=-1 if r.random()<.5 else 1
        oval=U(.95,1.06)
        hue=U(-.069,.136)
        wax=scale((1+hue,1.,1.-1.1*hue),U(.85,1.28))
        ang=U(-.44,.44)
        if i==197:width,hand,ang,oval=2.95,-1,-.37,1.
        if i==79:ang=.07
        # Buds turn into space above the old whorl. Tilt from the collar,
        # so that the two seasons still meet and share the stem's motion.
        growth=Random(SEED+713*i+101).uniform
        sunward=math.atan2(.43*sin(a),.57+.43*cos(a))
        heading=sunward+growth(-1.64,1.64)
        tip=growth(.031,.228) if not far else 0.
        if i in STORM:tip*=1.31
        if i==197:tip=.064
        if i==199:tip=.07
        delta=growth(-.165,.165) if not far and i!=197 else 0.
        heart=(-tip*sin(heading-ang),tip*cos(heading-ang),ang+delta)
        angles=(heart,(0.,0.,ang))
        stretch,vert=fit_crown(forms,width*2,height,angles,hand,oval)
        scale3=(hand*stretch,stretch*oval,vert)
        # Distinct seasons of growth. Sheltered inner growth retains its
        # grey wax while the old outside leaves turn yellow from the tips.
        year=Random(SEED+29+655*i).uniform
        fading=year(0,1)
        old_tint=mix((.83,.94,1.06),(1.16,1.03,.89),fading)
        old=tuple(a*b for a,b in zip(wax,old_tint))
        for j,(f,_,_) in enumerate(forms):
            rx,ry,rz=angles[j]
            self.spread(f,centre,rz,scale3,old if j else wax,(rx,ry))
        if i in PENDANT:
            lower=self.get('retained',PENDANT[i])[0]
            # Independent depth, following the weight and length of the
            # older fronds. Keep these above the root on shorter palms.
            sag=min(stem*.137,year(.66,1.04))
            elder=scale(old,year(.81,1.19))
            self.spread(lower,centre,year(-.54,.54),(hand*stretch,stretch*oval,sag),elder)
        if i in SKIRT:
            size=(radius*hand,radius,min(vert*year(.86,1.15),stem*.157))
            self.spread(self.get('skirt',i%2)[0],centre,year(-.47,.47),size,scale(wax,year(.77,1.17)))
        if i in SNAP:
            self.spread(self.get('snap',i%2)[0],centre,ang,scale3,scale(wax,year(.82,1.16)))
        if i in FIBRES:self.spread(self.bast,centre,ang,(hand,1.,vert),wax)
        if i in CUT:
            self.put('Pruned',self.stubs,centre,a,(radius,radius,min(1,stem/7)))
            remnant={4:0,9:2,11:1,13:0,15:2,17:1,22:1,64:2,66:0,197:2,198:0}[i]
            side=-hand if i!=197 else 1
            turn=-.51 if i==197 else year(-.56,.56)
            self.spread(self.peels[remnant],centre,turn,
                        (radius*side,radius,min(1.12,stem*.18)),scale(wax,year(.7,1.05)))
        if i in FLOOD_FEET:
            fine=Random(SEED+35*i).uniform
            extent=radius*fine(.86,1.03)
            self.put('Roots',self.roots,root-Z*fine(.003,.068),a+fine(-1.1,1.7),
                     (extent,extent,fine(.63,1.29)),scale((1,.97,.90),fine(.73,1.38)))
        if i in DOUBLE:
            # Basal offshoot, both axes from the same stool.
            off,d=self.trunks[1]
            b=a+pi+U(-.75,.75)
            length=stem*.60
            self.put('Sucker',off,root,b,(.93,.93,length/9),(.145,.112,.082))
            child=root+Z*length+axis(b)*(.93*d)
            size=max(.51,min(.79,stem*.087))
            for age in ('heart','fan'):
                self.spread(self.get(age,(k+1)%3)[0],child,-ang,(-size*hand,size,size*.94),wax)
        if i in CROPS:
            self.fruit(i,centre,r,wind_seed(outer,outer_form))


def build():
    grove=Grove()
    for i in range(len(base.PALM_SITES)):
        grove.plant(i)
    grove.finish()
    meshes={o.data for o in grove.coll.objects if o.data.polygons}
    total=sum(len(m.polygons) for m in meshes)
    print('PALMS',len(base.PALM_SITES),'stools',len(meshes),'linked meshes',total,'unique faces')
