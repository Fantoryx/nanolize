"""Khafre and Menkaure • all heights above the local pad, in metres.
FAR_Cap is sloping masonry. Both camera and reflection see this same geometry.

Build order
  pyramid   common horizontal beds, separate point sets for the body and belt
  blocks    wear, collapse, mineral colour and register of each course
  wash_down catchment and patina of the visible east and north courses
  remnants  quarry fragments placed by ray tests against their parent stones
  cap       individually fitted wedges, packing and stepped backing for P2
  footing   granite, sand and stones confined to the immediate toe of each wall

The quarry is hidden. FAR_Lay_courses splits it once per carrier and places
instances with permanent attributes. Preserve instancing to keep memory low.
Adjustments to HEMS and TEETH change the dressed-stone outline in both long views.
BELT_FOOT is the visible change of register below the cap. The last backing
courses rise behind the lower casing so that the torn edge has real thickness.

Faces count anticlockwise from east. Their +u runs N, W, S, E respectively.
"""
from os import environ as _film_env
import bpy
import math
from math import sin, pi
from pathlib import Path
from random import Random
import base
from mathutils.noise import noise
from mathutils import Vector, Euler

SEED_CORE, SEED_CAP, SEED_CHIP, SEED_TOE, SEED_PACK = 24211, 44875, 1819, 8591, 96719
SEED_GRIT, SEED_FALL = 7013, 28438
SEED_GRANITE, SEED_SCREE = SEED_TOE+18, SEED_TOE+53
SEED_SLUMP, SEED_LIP = 150016, 52638
FACE_SEED_Z, FACE_SEED_U = 4903, 2711
N_BASE, N_BELT, N_BACKING, N_SMALL, N_CAP = 109, 20, 11, 81, 75
OVERHANG = 1.90
BELT_FOOT = 84.
P2_R, P3_R = base.P2_BASE/2, base.P3_BASE/2
LIP_Z = base.P2_H-base.P2_CAP
N_KINDS, N_STATES = 48, 8    # variants per family, then number of families
N_SKIRTS = (17, 8)             # clusters on each face of P2 and P3
# Heights of the first beds in each run. The remaining heights fit the full rise.
FIRST_P2 = (1.71,1.37,1.34,1.22,1.19)
FIRST_P3 = (1.16,1.09,1.08)
FIRST_CASING = (.82,.67,.35,.45,.66,.44,.45)
GRANITE_WIDTHS = (1.21,2.67,2.43,1.97,3.04,2.5,1.87,2.2,1.42)
GRANITE_REMAINS = (.53,1.28,1.61,1.66,1.53,1.13,1.51,.78,.41)
E, N, W, S = range(4)
# physical damage • (face, along face, elevation, half width, half height, depth)
GULLIES = ((N,-34,46,7.8,32,2.0),(N,-9,57,6.,31,2.45),
           (N,12,35,9.3,24,1.85),(N,49,23,7.7,18,2.32),
           (E,-23,32,7.8,24,1.85),(E,19,58,6.2,23,1.63))
# Casing losses: distance in half-face widths, half width, maximum rise in m
TEETH = ((E,-.42,.081,1.82),(E,-.065,.067,1.14),(E,.63,.07,1.6),
         (N,-.75,.12,1.7),(N,-.26,.16,1.65),(N,.52,.095,2.1),
         (S,.4,.15,3.3),(W,-.26,.12,3.9),(W,.45,.16,2.1))
FALLS = ((E,-12,102.4,7.,2.,.94),(E,13,104.,5.,2.4,1.),(N,-5,101.8,9.,3.1,.9))
# Arris at positive end of face, height of pocket and length along edge
ARRIS_LOSS = ((E,26,5),(E,60,9),(N,74,8),(N,39,5),(S,15,5),(S,81,6),(W,53,7))
RUNOFF = ((-56,35,11,24),(-21,60,13,32),(6,47,12,34),(36,33,17,19))
ENDS = ((E,4,1),(E,19,-1),(E,47,1),(E,89,-1),(N,19,-1),
        (N,45,1),(N,54,-1),(N,78,-1),(W,16,-1),(S,31,1))
GRANITE_U = 15.4
# Face, station, half width, elevation and setback of basal washouts.
TOE_FAULTS = ((E,-94,4.5,3.8,1.14),(E,-43,9.6,7.7,2.15),
              (E,7,4.2,3.9,1.49),(E,68,6.,6.1,1.55),
              (N,-90,5.2,5.,1.64),(N,-23,11.8,9.2,2.13),
              (N,4,4.6,4.3,1.07),(N,56,7.8,4.83,1.37))
THIRD_BASE_LOSS = ((N,-41,4.,2.4,1.1),(N,5.,9.,4.,1.7),
                   (E,26.,5.1,2.6,1.3),(E,-28.,6.7,3.8,1.6))
# Lesser breaks along the edge of the foundation, beneath exposed courses.
# The NE and SE returns have some of the tallest remnants.
TOE_DRIFTS = ((E,-77,6.7,2.4),(E,-61,2.3,1.8),(E,-14,8.1,2.7),
              (E,39,4.8,1.9),(E,99,8.,2.9),(N,-62,10.,2.3),
              (N,-51,6.,2.),(N,29.,5.,1.7),(N,88.,9.,2.4))
PANELS = ((-8,114,6,3),(5,119,6,4),(-4,126,4,3),(2,130,4,2),(-1,136,2,2))
# Broken arrises on P3, starting with the northeast at the positive end of E.
# Each loss reaches over the edge and down the second slope.
THIRD_CORNERS = ((40.1,7.3,1.31),(17.7,6.9,1.59),(34.6,11.8,1.51),(26.5,6.8,1.72))
WEST_CUTS = ((W,-13,34,2.5,11,2.3),(W,-6,43,2.1,11,1.7),(W,8,34,2.4,17,2.0))
# Short losses in the stronger ribbed courses. Leave long intact runs between.
BELT_POCKETS = ((N,-21.,85.,8.3,3.35),(N,-7.9,98.7,3.5,3.7),
                (N,19.,91.4,7.9,2.2),(E,12.,96.7,6.,4.8),
                (E,-26.,86.,7.9,3.9),(S,2.,94.,7.6,3.2),(W,13.,89.,7.,3.))
# Height at the centre of a harder layer, degree of preservation, half height.
HARD_BEDS = ((5.2,.70,1.93),(15.5,.95,2.4),(27.,.82,3.12),
             (43.,.66,3.5),(54.2,.62,1.62),(70.,.87,2.86))
SMALL_BEDS = ((5.,.8,3.41),(15.7,.85,3.23),(24.,.72,2.29),
              (42.,.67,1.8),(49.5,.68,2.76))
# Survey of the surviving hem, in fractions across each face and heights above
# the deepest stone. The NE return is high on both sides, with a longer skirt to N.
HEMS=(
  ((-1,9.25),(-.8,8.66),(-.69,6.96),(-.62,1.46),(-.51,.27),(-.19,0.),
   (.01,.3),(.19,3.36),(.53,3.14),(.69,4.82),(.89,7.96),(1,8.21)),
  ((-1,8.21),(-.88,6.87),(-.63,1.92),(-.38,.2),(.19,.14),(.56,.85),(.72,.86),(.86,3.8),(1,5.8)),
  ((-1,5.8),(-.91,3.84),(-.54,.02),(-.09,.26),(.01,.92),(.33,1.2),(.81,1.0),(1,5.92)),
  ((-1,5.92),(-.8,1.28),(-.27,.0),(.24,1.1),(.51,.53),(.69,2.2),(.85,7.2),(1,9.25)))

# Quarry colours (linear). Clouds of calcite and the darker lower brow are added later.
LIME = (.439,.313,.202)
CLOAK = (.548,.465,.353)
SMALL = (.304,.216,.146)
ASWAN = (.347,.211,.164)
SAND = (.399,.270,.159)

def mult(c,s):
    return tuple(v*s for v in c)

def pos(face,u,r,z):
    return ((r,u,z),(-u,r,z),(-r,-u,z),(u,-r,z))[face]

def ell(u,z,x,y,w,h):
    return max(0.,1.-((u-x)/w)**2-((z-y)/h)**2)

def attr(mesh,name,kind,values,domain='POINT'):
    a=mesh.attributes.new(name,kind,domain)
    key={'FLOAT_VECTOR':'vector','FLOAT_COLOR':'color'}.get(kind,'value')
    import numpy as np
    a.data.foreach_set(key,np.asarray(values,dtype='i' if kind=='INT' else 'f').ravel())

def obj(name,centre,verts,faces,material=None):
    key='FAR_'+name
    me=bpy.data.meshes.new(key)
    me.from_pydata(verts,[],faces)
    if material: me.materials.append(material)
    me.update()
    ob=bpy.data.objects.new(key,me)
    bpy.data.collections['FAR'].objects.link(ob)
    ob.location=centre
    return ob

def stone_shader(name,inst=False,kind='tura'):
    """Dry dielectric. The mineral bed of each block is supplied by its placement.
    Use world metres for the bedding and runoff so a scaled block doesn't stretch them.
    """
    mat=bpy.data.materials.new('FAR_'+name)
    mat.diffuse_color=(*dict(local=LIME, tura=CLOAK, sand=SAND, granite=ASWAN)[kind],1.)
    mat.use_nodes=True
    nt=mat.node_tree
    def node(t,x,y,label):
        n=nt.nodes.new('ShaderNode'+t)
        n.location=(x,y)
        n.label=label
        return n
    bs=nt.nodes['Principled BSDF']
    bs.location=(480,190)
    bs.inputs['IOR'].default_value=1.51
    nt.nodes['Material Output'].location=(824,190)
    link=nt.links.new
    def ramp(src,points,x,y,label):
        n=node('ValToRGB',x,y,label)
        link(src,n.inputs[0])
        elements=n.color_ramp.elements
        for i,(k,c) in enumerate(points):
            e=elements[i] if i<2 else elements.new(k)
            e.position=k
            e.color=(*c,1.)
        return n.outputs[0]
    def field(pos,xyz,detail,x,y,label):
        stretch=node('VectorMath',x,y,'Spacing in metres')
        stretch.operation='MULTIPLY'
        link(pos,stretch.inputs[0])
        stretch.inputs[1].default_value=xyz
        n=node('TexNoise',x+199,y,label)
        link(stretch.outputs[0],n.inputs['Vector'])
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.66
        n.inputs['Distortion'].default_value=.106
        return n.outputs[0]
    def times(a,b,factor,x,y,label):
        n=node('MixRGB',x,y,label)
        n.blend_type='MULTIPLY'
        n.inputs[0].default_value=factor
        link(a,n.inputs[1])
        link(b,n.inputs[2])
        return n.outputs[0]
    at=node('Attribute',-1500,650,'Quarry bed')
    at.attribute_name='FAR_mineral'
    at.attribute_type='INSTANCER' if inst else 'GEOMETRY'
    mineral=at.outputs['Color']
    if inst:
        strata=node('Attribute',-1500,417,'Hard and soft laminae')
        strata.attribute_name='FAR_bedding'
        lamina=node('VectorMath',-1225,576,'Broken limestone')
        lamina.operation='SCALE'
        link(mineral,lamina.inputs[0])
        link(strata.outputs['Fac'],lamina.inputs['Scale'])
        mineral=lamina.outputs[0]
    geo=node('NewGeometry',-1720,2,'Physical survey')
    faces=geo.outputs['Position']
    # Islands of porous yellow-grey crust surround exposed chalk.
    pits=field(faces,(1.34,1.34,2.08),2.4,-1370,32,'Eroded beds')
    mottled=ramp(pits,((.23,(.43,.39,.38)),(.42,(.85,.81,.76)),
                        (.61,(1.16,1.21,1.25)),(.78,(1.26,1.37,1.47))),
                  -883,180,'Nummulitic limestone')
    if kind in ('tura','local'):
        vertical=field(faces,(.97,.97,.13),3.1,-1368,-385,'Rain paths')
        deposits=ramp(vertical,((.27,(.70,.66,.62)),(.49,(.96,.96,.98)),
                         (.62,(1.04,1.05,1.085)),(.718,(1.46,1.57,1.7))),
                      -885,-171,'Weathering and pale drips')
        mineral=times(mineral,deposits,.9 if inst else .52,-503,492,'Carbonate streaks')
    mineral=times(mineral,mottled,.52 if kind=='sand' else 1.,-245,342,'Crust')
    maximum=node('VectorMath',12,401,'Diffuse reflectance')
    maximum.operation='MINIMUM'
    maximum.inputs[1].default_value=(.82,.82,.82)
    link(mineral,maximum.inputs[0])
    link(maximum.outputs[0],bs.inputs['Base Color'])
    low,high,bump_height={
       'local':(.67,.97,.158),'tura':(.54,.88,.058),
       'sand':(.78,.99,.03),'granite':(.49,.85,.085)}[kind]
    finish=node('MapRange',75,26,'Dry roughness')
    for key,v in zip(('From Min','From Max','To Min','To Max'),(.26,.77,low,high)):
        finish.inputs[key].default_value=v
    link(pits,finish.inputs['Value'])
    link(finish.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',85,-317,'Pitting')
    bump.inputs['Strength'].default_value=.61
    bump.inputs['Distance'].default_value=bump_height
    link(pits,bump.inputs['Height'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])
    return mat

def cut_stone():
    return stone_shader('Weathered_nummulitic_limestone',True,'local')

def limestone():
    # Supply receipts are issued during the build round. Preserve the same fallback
    # for a standalone check if the upstream library is absent.
    if (Path(_film_env["FILM_ROOT"])/'assets/supply/FAR.json').is_file():
        import assets, supplied
        return supplied.take('FAR',lambda name: assets.pbr('FAR_Limestone',name),cut_stone)
    return cut_stone()

class Shell:
    """Static fitted stonework. Colour stored per polygon; faces share corner points."""
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.colors=[]
    def add(self,coords,faces,col):
        k=len(self.verts)
        self.verts.extend(coords)
        for f in faces:
            self.faces.append(tuple(i+k for i in f))
            self.colors.append((*col,1.))
    def connect(self,a,b,col,closed=False):
        n=len(a)
        fs=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        if closed:
            fs.extend((tuple(reversed(range(n))),tuple(range(n,2*n))))
        self.add(a+b,fs,col)
    def finish(self,name,pad,mat):
        ob=obj(name,pad,self.verts,self.faces,mat)
        attr(ob.data,'FAR_mineral','FLOAT_COLOR',self.colors,'FACE')
        return ob

def corner_slice(faces,sx,sz,du,dz,dv,skew):
    """Trim a convex stone on an oblique plane. Keep the new fracture surface."""
    # Local coordinates relative to the front corner. dv is a fraction of depth.
    nx=-sx/du+(0 if sx else skew)
    ny=1/dv
    nz=-sz/dz+(0 if sz else skew)
    b=-1+(.5/du if sx else 0)+((.5+.5*sz)/dz if sz else -skew*.5)
    out=[]
    cuts=set()
    for face in faces:
        p=face[-1]
        vp=nx*p[0]+ny*p[1]+nz*p[2]+b
        new=[]
        for q in face:
            vq=nx*q[0]+ny*q[1]+nz*q[2]+b
            if (vp<0)!=(vq<0):
                k=vp/(vp-vq)
                mid=tuple(round(a+k*(c-a),7) for a,c in zip(p,q))
                cuts.add(mid)
                new.append(mid)
            if vq>=0:new.append(q)
            p,vp=q,vq
        if len(new)>2:out.append(new)
    if len(cuts)>=3:
        # y is linear in x,z on the plane, so winding in the xz projection suffices.
        x=sum(p[0] for p in cuts)/len(cuts)
        z=sum(p[2] for p in cuts)/len(cuts)
        out.append(sorted(cuts,key=lambda p:math.atan2(p[2]-z,p[0]-x)))
    return out

def chipped(mesh,rng,k):
    """Worn edges, occasional wedge fracture across a corner and a tumbled edge."""
    state=k//N_KINDS
    q=(.044,.13,.233)[state]*rng.uniform(.65,1.35)
    front=[(-.5,0,0),(.5,0,0),(.5,0,1),(-.5,0,1)]
    back=[(x,1,z) for x,y,z in front]
    faces=[front,back[::-1]]+[[front[i],front[i-1],back[i-1],back[i]] for i in range(4)]
    for x,z in ((0,-1),(1,0),(0,1),(-1,0)):
        # Chamfering is irregular. Some faces retain one crisp edge.
        if rng.random()<.08 and z!=1:continue
        faces=corner_slice(faces,x,z,q*rng.uniform(.24,.87),q*rng.uniform(.4,1.31),
                           q*rng.uniform(.2,.57),rng.uniform(-1.24,1.24))
    corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
    rng.shuffle(corners)
    for i,(x,z) in enumerate(corners):
        if i>0 and rng.random()>.45:continue
        m=(1.15 if i else 1.7)*q
        faces=corner_slice(faces,x,z,m*rng.uniform(.25,1.25),m*rng.uniform(.56,1.62),
                           m*rng.uniform(.29,1.05),0.)
    # Retain connected facets and let ashlar fronts bow or recede locally.
    ids={}
    pts=[]
    polys=[]
    for f in faces:
        for p in f:
            if p in ids:continue
            x,y,z=p
            ids[p]=len(pts)
            pts.append((x+rng.uniform(-.055,.055)*q,
                        y+rng.uniform(-.08,.16)*q,
                        z+rng.uniform(-.14,.09)*q))
        polys.append(tuple(ids[p] for p in f))
    mesh.add(pts,polys,LIME)

def rib(mesh,rng):
    """A hard upper lamina above a softer bed. Wind and loss of the bedding mortar
    hollow the softer register and leave a pale lip. x is along the course.
    """
    slope=rng.uniform(.034,.135)
    top=rng.uniform(.57,.83)
    under=rng.uniform(.067,.161)
    cut=rng.uniform(.046,.12)
    z=top-rng.uniform(.05,.17)
    profile=[(.18,0.),(.92,0.),(.99,.98),(.24,1.0),(slope,.985),
             (.0,top),(-.015,z),(under,z-.042),(.8*under,.14),(cut,.024)]
    def side(sign):
        points=[]
        wider=rng.uniform(.008,.038)
        for i,(y,h) in enumerate(profile):
            c=0 if i in (1,2,6) else rng.uniform(.07,.87)
            points.append((sign*(.5-c*wider),y+rng.uniform(-.014,.017),h+rng.uniform(-.025,.027)))
        return points
    mesh.connect(side(-1),side(1),LIME,True)
    # top lamina, oxidised face below the lip, remnants of the chalky joint
    chalk=rng.uniform(1.21,1.53)
    return [.82,.84,1.,1.14,chalk,1.06,.76,rng.uniform(.53,.88),.76,.72,.93,.91]

def scallop(mesh,rng):
    """Hollowed limestone. Older hard rims surround a paler exposed centre.
    The spalls are on the order of a block, as in the photograph of large cups.
    """
    # One circuit of the outer face as seen from outside the pyramid.
    outer=((-1,-.75),(-.67,-1),(.48,-1),(1,-.84),(1,.61),(.83,1),(-.74,1),(-1,.76))
    m=rng.uniform(.55,.94)
    n=rng.uniform(.54,.97)
    xoff=rng.uniform(m-1,1-m)
    zoff=rng.uniform(n-1,1-n)
    cut=rng.uniform(.054,.181)
    rear=[]
    bevel=[]
    edge=[]
    pocket=[]
    for u,v in outer:
        x=.49*u
        z=.5+.5*v
        rear.append((x,1.,z))
        bevel.append((x+rng.uniform(-.029,.016),rng.uniform(.05,.17),z+rng.uniform(-.03,.03)))
        t=(xoff+u*m)*.48
        h=.5+(zoff+v*n)*.48
        edge.append((t+rng.uniform(-.023,.024),rng.uniform(-.045,.025),h+rng.uniform(-.046,.046)))
        a=rng.uniform(.64,.93)
        pocket.append((t*a,cut*rng.uniform(.54,1.16),.5+(h-.5)*a))
    points=rear+bevel+edge+pocket
    fs=[tuple(reversed(range(8))),tuple(range(24,32))]
    weathering=[.94,rng.uniform(1.11,1.41)]
    for n,tone in ((0,.94),(8,.80),(16,1.19)):
        for k in range(8):
            nxt=(k+1)%8
            fs.append((n+k,n+nxt,n+8+nxt,n+8+k))
            weathering.append(rng.uniform(.83,1.04)*tone)
    mesh.add(points,fs,LIME)
    return weathering

def bedded_stone(mesh,rng,kind):
    """Limestone backing blocks exposed by the removal of the casing.

    In the eastern light the important shadows come from the bottom of a hard
    layer where a softer one has gone. Undercut part of one end or the middle
    of a block, varying both the surviving length and the tilt of that ledge.
    Type 6 has a broad, battered front. Type 7 has split along a steep joint.
    Coordinates use the same bearing and 3.1 m tail as the other quarry stones.
    """
    U=rng.uniform
    tones=[]
    def piece(left,right,lean_l,lean_r,grade):
        pts,fs=[],[]
        # Follow the edge of a shell fracture at irregular intervals.
        axis=(0.,U(.042,.102),U(.16,.28),U(.37,.60),U(.69,.81),U(.89,.96),1.)
        soft=kind==5
        x0=U(.04,.96)
        reach=U(.43,.94)
        upper=U(.48,.79)
        dip=U(-.21,.21)
        shade=U(.52,.89)
        chalk=U(1.08,1.45)
        toe=U(.013,.125)
        fall=U(-.086,.087)
        broken=U(.13,.33)
        corner=U(.54,.83)
        if rng.random()<.5:corner=1.-corner
        tall=rng.random()<.5
        n=len(axis)
        rows=7
        for i,t in enumerate(axis):
            prop=base.ease(1.-abs(t-x0)/reach)
            veer=(t-.5)*dip+U(-.046,.046)
            h=max(.32,min(.86,upper+veer))
            shoulder=h+U(.042,.097)
            width=U(.70,.99)
            heel=U(.053,.14) if soft else U(.012,.07)
            jut=(.043+prop*U(.14,.27)) if soft else (.012+U(.01,.05)*prop)
            edge=U(.038,.151) if i in (0,n-1) else 0.
            floor=h-U(.02,.09)
            profile=((0.,heel+toe), (floor*U(.24,.57),jut*.83+toe*.27),
                     (floor,jut), (h,-.026*prop), (shoulder,.004),
                     (base.mix(shoulder,1.,.61),U(.002,.069)), (1.,U(.075,.18)))
            for v,(z,depth) in enumerate(profile):
                # One end of the front has shelled off diagonally. Taper into
                # the side joint. Never repeat a vertical slot at every block.
                a=(t if corner<.5 else 1.-t)
                b=(z if tall else 1.-z)
                loss=base.clamp(1.-(a+.53*b)/(.26+abs(corner-.5)+.1*prop))
                y=depth+edge*U(.58,1.11)+loss*broken+fall*(t-.5)
                y+=U(-.018,.017)
                z+=U(-.026,.033) if v in (0,6) else 0.
                s=t+(.5-t)*(1.-width)*edge+U(-.012,.012)
                x=base.mix(left+lean_l*(z-.5),right+lean_r*(z-.5),s)
                pts.append((x,y,z))
                if v and i:
                    p=len(pts)-1
                    fs.append((p-rows-1,p-1,p,p-rows))
                    value=(.8,shade if soft else .97,.69,chalk,1.07,.91)[v-1]
                    if i==1 or i==n-1:value*=U(.51,.87)
                    tones.append(grade*value*U(.85,1.12))
        # Keep the tails solid for casting shadows and supporting scree.
        rim=([i*rows for i in range(n)]+list(range((n-1)*rows+1,n*rows))+
             [i*rows+rows-1 for i in range(n-2,-1,-1)]+list(range(rows-2,0,-1)))
        base_id=len(pts)
        pts.extend((pts[p][0],1.,pts[p][2]) for p in rim)
        for i,p in enumerate(rim):
            fs.append((rim[i-1],base_id+(i-1)%len(rim),base_id+i,p))
            tones.append(grade*U(.64,.91))
        fs.append(tuple(reversed(range(base_id,len(pts)))))
        tones.append(.7)
        mesh.add(pts,fs,LIME)
    if kind==7:
        split=U(-.23,.22)
        rake=rng.choice((-1.,1.))*U(.13,.37)
        gap=U(.012,.033)
        piece(-.49,split-gap,0.,rake,1.)
        piece(split+gap,.49,rake,0.,U(.68,1.19))
    else:
        piece(-.493,.493,0.,0.,1.)
    return tones

def prototypes(mat):
    """A single hidden quarry mesh. Each connected solid has its own group ID."""
    rng=Random(SEED_CHIP)
    mesh=Shell()
    ids=[]
    bedding=[]
    for k in range(N_KINDS*N_STATES):
        if k<3*N_KINDS:
            chipped(mesh,rng,k)
            bedding.extend([1.]*(len(mesh.faces)-len(ids)))
        elif k<4*N_KINDS:bedding.extend(rib(mesh,rng))
        elif k<5*N_KINDS:bedding.extend(scallop(mesh,rng))
        else:bedding.extend(bedded_stone(mesh,rng,k//N_KINDS))
        ids.extend([k]*(len(mesh.faces)-len(ids)))
    proto=obj('Quarry',(*base.P2[:2],24),mesh.verts,mesh.faces,mat)
    attr(proto.data,'FAR_variant','INT',ids,'FACE')
    attr(proto.data,'FAR_bedding','FLOAT',bedding,'FACE')
    proto.hide_render=True
    proto.hide_set(True)
    return proto

def layout(proto):
    g=bpy.data.node_groups.new('FAR_Lay_courses','GeometryNodeTree')
    for t in ('INPUT','OUTPUT'):
        g.interface.new_socket(name='Geometry',in_out=t,socket_type='NodeSocketGeometry')
    def nn(key,x,y):
        n=g.nodes.new(key)
        n.location=(x,y)
        return n
    def get(name,y,type='FLOAT_VECTOR'):
        n=nn('GeometryNodeInputNamedAttribute',-600,y)
        n.data_type=type
        n.inputs['Name'].default_value='FAR_'+name
        return n.outputs[0]
    link=g.links.new
    gi=nn('NodeGroupInput',-300,440)
    go=nn('NodeGroupOutput',250,420)
    stock=nn('GeometryNodeObjectInfo',-820,220)
    stock.inputs['Object'].default_value=proto
    cut=nn('GeometryNodeSplitToInstances',-350,230)
    cut.domain='FACE'
    link(stock.outputs['Geometry'],cut.inputs['Geometry'])
    link(get('variant',50,'INT'),cut.inputs['Group ID'])
    place=nn('GeometryNodeInstanceOnPoints',0,420)
    place.inputs['Pick Instance'].default_value=True
    link(gi.outputs[0],place.inputs['Points'])
    link(cut.outputs[0],place.inputs['Instance'])
    link(get('stone',-130,'INT'),place.inputs['Instance Index'])
    rot=nn('FunctionNodeEulerToRotation',-320,-270)
    link(get('angle',-320),rot.inputs[0])
    link(rot.outputs[0],place.inputs['Rotation'])
    link(get('size',-520),place.inputs['Scale'])
    link(place.outputs[0],go.inputs[0])
    return g

class Courses:
    """Explicitly located masonry. Each stone holds a point and a quarry index."""
    def __init__(self):
        self.points=[]
        self.size=[]
        self.rot=[]
        self.col=[]
        self.index=[]
    def put(self,point,size,rot,col,k):
        self.points.append(point)
        self.size.append(size)
        self.rot.append(rot)
        self.col.append((*col,1.))
        self.index.append(k)
    def finish(self,name,pad,gn):
        ob=obj(name,pad,self.points,[])
        attr(ob.data,'FAR_stone','INT',self.index)
        attr(ob.data,'FAR_angle','FLOAT_VECTOR',self.rot)
        attr(ob.data,'FAR_size','FLOAT_VECTOR',self.size)
        attr(ob.data,'FAR_mineral','FLOAT_COLOR',self.col)
        ob.modifiers.new('FAR_Lay','NODES').node_group=gn
        return ob

def beds(z0,z1,n,rng,initial=(),spread=.21):
    """A common level on the four faces, adjusted to end on the measured datum."""
    heights=[rng.uniform(1-spread,1+spread) for i in range(n-len(initial))]
    factor=(z1-z0-sum(initial))/sum(heights)
    z=z0
    for h in list(initial)+[t*factor for t in heights]:
        yield z,h
        z+=h

def thickness(z):
    return (P2_R-1.37)*(1-z/base.P2_H)+1.37

def loss_line(face,t):
    """Fronts are absent by whole blocks, with a few teeth left behind."""
    t=min(1,max(-1,t))
    points=HEMS[face]
    for (a,lo),(b,hi) in zip(points,points[1:]):
        if t<=b:
            z=base.mix(lo,hi,(t-a)/(b-a))
            break
    for j,x,w,d in TEETH:
        if face==j:z+=d*max(0.,1.-abs(t-x)/w)**.83
    return LIP_Z+z

def weather(u,z,offset):
    # The vector noise helper consumes global random offsets. Scalar improved
    # Perlin noise with fixed translations is independent of load order.
    return Vector((noise((u,z,offset), noise_basis='PERLIN_NEW'),
                   noise((u+13.24,z+3.61,offset+41.26), noise_basis='PERLIN_NEW'),
                   noise((u-35.12,z+72.33,offset-11.73), noise_basis='PERLIN_NEW')))

def channel(face,u,z,small,grain,run):
    """Channels wander down the masonry; intact resistant beds divide the falls."""
    sink=0.
    for j,x,y,w,h,d in WEST_CUTS if small else GULLIES:
        if face!=j or abs(z-y)>h or abs(u-x)>w*2.6:continue
        wander,neck,pool=weather(.085*z,.47*x, j+8.14)
        across=u-x+w*(wander*.84+.26*grain[0]+.13*run[1])
        cut=ell(across,z,0,y,w*(1.+.44*neck),h)
        sink+=cut*d*base.clamp(.50+.59*pool+.63*grain[1]+.27*run[2])
    return sink

def cut_depth(face,u,r,z,i,small,grain,run):
    sink=channel(face,u,z,small,grain,run)
    if small:
        if z<5.:
            for j,x,w,h,d in THIRD_BASE_LOSS:
                if face==j:sink+=d*ell(u+1.24*grain.x,z,x,.1,w,h)**.82
        if face==N: # The old breach that cuts across several northern beds.
            wind=weather(z*.134,8.81,2.36)
            radius=max(1.4,4.8+2.6*wind.x+.13*(35.-z))
            centre=1.3+2.4*wind.z+1.8*grain.y
            sink+=2.32*ell(u,z,centre,34.,radius,15.6)**.72
            sink+=1.20*ell(u+grain.x,z,4.,39.,4.22,6.)
            sink+=.75*ell(u,z,-1.25,28.,6.,7.1)
            sink*=1.+.68*grain.x
    else:
        for j,x,y,w,h,d in FALLS:
            if face==j:
                sink+=d*ell(u+grain.x,z,x,y,w,h)
        for j,y,w in ARRIS_LOSS:
            if j==face or (j+1)%4==face:
                sink+=1.26*ell(u,z,r if j==face else -r,y,5.0,w)
        for j,idx,side in ENDS:
            if j==face and i==idx and r-u*side<4:sink+=1.1
        if z<10.:
            if face==E and i==0 and GRANITE_U-.82<u<GRANITE_U+20.6:sink+=1.19
            for j,x,w,h,d in TOE_FAULTS:
                if face==j:sink+=1.41*d*ell(u+2.1*grain.x,z,x,.4,w,h)**.72
            for j,x,w,h in TOE_DRIFTS:
                if face==j:sink+=1.12*ell(u+grain.x,z,x,0.,w*.84,h)**.71
    return min(2.45,sink)

def edge_loss(j,z,r,small):
    """One offset shared by two meeting faces; both lose their quoins together."""
    wind,cove,chip=weather(z*.131,j*1.54,10.29)
    lost=.16+.54*wind+.35*chip
    if small:
        lost+=.44+max(0.,.49+cove)*.98
        # The northeast corner is exposed in both long views. Its interlock
        # has gone in short runs, leaving the corner behind the two faces.
        if j==E:
            for h,w in ((12.,4.9),(28.,2.2),(45.,5.6),(58.,3.5)):
                lost+=max(0.,1.-abs(z-h)/w)*(.79+.61*chip)
    else:
        for side,y,h in ARRIS_LOSS:
            if side==j:lost+=1.42*max(0,1.-((z-y)/h)**2)
    return min(max(0,lost)*base.ease(z/2),r*.28)

def stain(face,u,z,small,run):
    patina=1.
    if not small and face==N:
        for x,y,w,h in RUNOFF:
            a=ell(u+.82*run.y,z,x,y,w,h)
            patina-=.44*a*(.66+.92*run.x+.31*run.z)
    return patina

def rock_grade(z,small,mass,grain):
    """Alternating hard ledges and soft beds. The upper belt survives best."""
    if small:
        weathering=.56+.39*mass.x+.29*grain.y+.16*base.ease((z-48)/13)
        return base.clamp(weathering),.96+.17*mass.y+.13*grain.z
    shelf=base.ease((z-BELT_FOOT+4.1+4.3*mass.x+1.6*grain.z)/6.2)
    packing=base.ease((z-(LIP_Z-6)+4.6*mass.z+1.41*grain.y)/5.2)
    apron=base.ease((z-8)/30)
    # Long sections of intact horizontal bedding within the fields of spalled blocks.
    ledge=base.ease((6.-abs(z-28.4+.8*mass.z))/3.5)+base.ease((4.-abs(z-43.7+mass.y))/1.6)
    wear=base.clamp(.46+apron*.35+.39*mass.z+.32*grain.x-.48*ledge)
    wear=base.mix(wear,.06+.22*max(0,grain.x),shelf)
    wear=base.mix(wear,.52+.22*grain.x,packing)
    grade=1.+mass.y*.16+grain.y*.11-.10*wear-.175*packing-.252*shelf
    return wear,grade

def ring(r,z):
    return [pos(f,-r,r,z) for f in range(4)]

def core(mesh,layers,small):
    """Buried hearting supports the loose blocks, also visible through joints."""
    col=mult(SMALL if small else LIME,.71)
    old=None
    for i,(z,h,r) in enumerate(layers):
        rr=max(.18,r-min(2.70,r*.56))
        bottom=ring(rr,z if i else -.85)
        if old is not None:mesh.connect(old,bottom,col)
        old=ring(rr,z+h)
        mesh.connect(bottom,old,col)
    mesh.add(old,[(0,1,2,3)],col)

def mineral_colour(col,grade,mass,grain,run,z,sink,wear,small):
    """Colour by quarry bed, leaching and loss of the hard, tea-coloured rind.
    Broad beds go through several courses. Small-scale brightness belongs to each block.
    """
    calcite=mass.y*.22+grain.x*.15+.14*grain.z
    ferric=(mass.x*.29+mass.z*.24+.24*run.z+.16*grain.y)
    # Older hard beds. Broken sections bleach toward grey buff.
    u=base.ease((z-16)/13)*(1.-base.ease((z-64)/12))
    pale=base.ease((z-77.)/7.)*(1.-base.ease((z-84.)/4.))
    old=base.ease((z-35.)/4.)*(1.-base.ease((z-40.)/6.))
    if not small:
        calcite+=pale*.087-old*.082
        ferric+=u*.047+old*.073-pale*.081
        # Dense, grey-buff stone in the lower lifts, interrupted at the
        # transition by paler shell beds. Keep its colour distinct from
        # windblown ochre on the bluff without drawing a horizontal border.
        dense=base.ease((83.-z+5.*mass.y+3.*run.x)/34.)
        dense*=.63+.37*base.ease((z-11.)/16.)
        col=(col[0]*(1.-.172*dense),col[1]*(1.-.122*dense),col[2]*(1.+.032*dense))
    calcite+=.091*wear-.091*sink
    ferric+=.058*sink
    brightness=grade*max(.46,1.+calcite*.73+run.y*.12)
    return (col[0]*brightness*(1.+.099*ferric),
            col[1]*brightness*(1.+.062*calcite-.12*ferric),
            col[2]*brightness*(1.+.26*calcite-.38*ferric))

def differential_loss(u,z,r,small,sink,run,mass,grain,k):
    """A bed weathers across many blocks. Paler, harder bands support a little
    of the missing step. Short fissures open below their surviving ends.
    """
    # Coherent across a few courses and tens of metres. Beds on either side of
    # an arris are subject to different exposure, but they share the hard layer.
    i=base.ease(z/3.)*(1.-base.ease((z-(55. if small else 79.))/5.))
    if not i:return 0.,1.,False
    zscale=1.48 if small else 1.
    hard=0.
    indent=0.
    for h,amp,width in SMALL_BEDS if small else HARD_BEDS:
        d=(z-h+(.37*grain.y+.94*mass.z)/zscale)*zscale
        if abs(d)>width+3.:continue
        band=amp*max(0.,1.-(d/width)**2)
        hard+=band
        indent+=amp*max(0.,1.-((d+width+.52)/1.7)**2)
    if small:
        hold=base.clamp(.28+.84*mass.z+.75*grain.x+.19*run.y)
    else:
        hold=base.clamp(.57+1.06*mass.x+.82*grain.x+.39*run.y)
    hard*=i*hold
    indent*=i*hold*(.55 if small else .84)
    # A few neighbouring stones have split down the joints and lost their
    # whole front. A deeper pocket at the foot attracts blown sand.
    edge=base.ease((5.-r+abs(u))*.21)
    seam=run.x*.41+grain.y*.43+.22*mass.x+.18*edge+.08*min(1.,sink)
    failed=base.clamp((seam+.32*indent-.43*hard+.16*(k/N_KINDS)-.29)/.37)
    eroded=i*failed**1.3
    recess=eroded*(1.02+.73*run.x+.33*grain.z)+.47*indent-.33*hard
    grade=1.+.092*hard-.11*indent-.14*eroded
    return recess,grade,hard>.47 and sink<.38 and seam<.41

def broken_corner(face,u,r,z,grain):
    side=1 if u>=0 else -1
    height,spread,depth=THIRD_CORNERS[face if side==1 else (face-1)%4]
    loss=ell(u,z+.68*grain.y,side*r,height,5.8,spread)
    return depth*loss**.78*base.clamp(.91+.47*grain.z)

def crust(face,u,z,small,grain,run,mass,sink,color):
    """Long-term runoff across beds. Pale wash down the broken joints and
    a warmer rind either side. In between, harder stone stays intact in long
    patches. Work on the outside plane of the monument, in metres, so these
    traces follow the slope instead of restarting on every projecting block.
    """
    plume=weather(.082*u+.078*mass.x+.036*grain.x,z*.024,face+16.32)
    tail=base.ease((z-5.)/24.)*(1.-base.ease((z-76.)/19.))
    wash=base.clamp(.31+plume.x+run.y*.47+.43*mass.z)
    exposed=base.ease((wash-.27)*1.87)
    stain=base.ease((plume.y+.24*run.x+.51*mass.x+.06)/.59)
    age=tail*(.62*stain+.38*exposed)
    # An interrupted pale register of stronger ledges above the crumbling
    # courses. Two lower beds retain traces of the same long joints.
    along=weather(.032*u+.08*grain.x,.19*z,face*.27+29.53)
    hold=base.ease((.32+along.z+mass.y*.44-wash*.39)/.55)
    hold*=base.ease((1.32-sink)/1.17)
    if small:
        hold*=.62
        age*=.65
    else:
        hold*=base.ease((z-3.)/9.)*(1.-base.ease((z-61.)/13.))
        hold*=.53+.47*base.ease((.78-abs(z-30.+4.*mass.z)/23.)*1.9)
    scour=(.28+.72*base.ease(sink))*tail
    bleached=base.clamp(1.12*plume.z+.79*run.z+.45*along.y)*scour
    value=(1.-.29*age+.31*bleached+.14*along.x+.095*hold)
    iron=age-.57*bleached+.31*along.y
    c=(color[0]*value*(1.+.047*iron),color[1]*value*(1.-.09*iron),
       color[2]*value*(1.-.18*iron))
    return c,hold

def blocks(band,face,z,h,r,i,small,rng):
    """The centres are out on the bed edges, with +local Y pointing inward."""
    upper=(not small and i>=N_BASE)
    centre=SMALL if small else LIME
    # The ends lap in alternation, rather than four cut faces glued at the arris.
    left=edge_loss((face-1)%4,z,r,small)
    right=edge_loss(face,z,r,small)
    lap=min(r*.45,rng.uniform(1.14,1.74))
    start=-r+left+(lap if i%2 else 0)
    end=r-right-(0 if i%2 else lap)
    width=rng.uniform(1.24,1.69) if upper else rng.uniform(1.28,2.02)
    if i<7:width*=1.38
    if i<2:width*=1.25
    count=max(1,round((end-start)/width))
    widths=[rng.uniform(.56,1.51) for k in range(count)]
    # Some of the large stretchers remain in the older beds. Short packing
    # stones fill the distance either side. Share the same level throughout.
    pick=Random(62197+523*face+3*i+small)
    if not small and not upper:
        for k in range(1,count-1):
            if pick.random()<(.17 if i<18 else .089) and widths[k]>.83:
                extra=min(.68,.41*widths[k-1],.43*widths[k+1])
                widths[k]+=extra*1.72
                widths[k-1]-=extra
                widths[k+1]-=extra*.72
    factor=(end-start)/sum(widths)
    a=start
    tone=rng.uniform(.93,1.07)
    for k,v in enumerate(widths):
        w=v*factor
        u=a+w*.5
        a+=w
        mass=weather(.049*u,.079*z,face*3.32+.25)
        grain=weather(.146*u,.268*z,face+9.46)
        run=weather(.39*u,.058*z,face+6.6)
        sink=cut_depth(face,u,r,z,i,small,grain,run)
        wear,grade=rock_grade(z,small,mass,grain)
        wear=base.clamp(wear+sink*.46)
        state=int(base.clamp(wear+rng.uniform(-.4,.32))*2.997)
        recess=wear*(.23*mass.x+.32*grain.z+.14*run.x)
        d=sink+recess+rng.uniform(-.03-.22*wear,.05+.27*wear)
        # A little dry talus remains where the softer facing has fallen.
        if rng.random()<.012+.102*wear**1.4:
            d+=rng.uniform(.22,1.08)
            state=2
        if upper:
            gap=loss_line(face,u/r)-z
            # The hard backing stone beneath the surviving mantle is a
            # browner bed. Its tide line is cut by the losses in the lip.
            sheltered=base.ease((9.-gap+2.5*mass.x+2.1*grain.z)/6.)
            grade*=1.-.225*sheltered
            centre=(LIME[0],LIME[1]*(1.-.081*sheltered),LIME[2]*(1.-.113*sheltered))
            if z>LIP_Z-6. and -.5<gap<3.5:
                d+=rng.uniform(.11,.49)
                grade*=rng.uniform(.51,.75)
                state=2 if rng.random()<.5 else 1
            # Hard seams hold up the cup-shaped hollows on the upper ledge.
            ledge=base.ease((z-92.)/8.)*base.ease((gap-.1)/2.7)
            d-=ledge*(.32+.25*mass.x)
            if -.25<gap<4.8:
                d+=.31+.46*run.y+.35*grain.z
                grade*=.90+.14*run.y
            # The three bands of failed backing expose brown, porous stone.
            # Recess the loose centres while retaining short chalky edges.
            for j,x,y,dx,dy,depth in FALLS:
                if face!=j:continue
                blow=ell(u+grain.x*1.71,z+.7*run.x,x,y,dx,dy*1.29)
                if blow:
                    edge=base.clamp(.72*grain.z+.56*run.y+.61)
                    d+=blow*depth*edge
                    grade*=1.-blow*(.26+.35*edge)
                    if edge*blow>.34:state=2
        if not small and z<BELT_FOOT:
            # The broad exposed tread laps the more regular upper band.
            shelf=base.ease((z-BELT_FOOT+5.1)/4.4)
            d-=shelf*(.66+.43*grain.y+.58*mass.x)
            grade*=1.+shelf*(.198+.16*mass.z+.1*run.x)
        bottom=base.ease(1.-z/(16. if small else 17.))
        if bottom>0.:
            d+=bottom*max(0.,.35+.71*mass.y+.36*grain.x+.14*run.z)
            grade*=1.-bottom*(.19+.38*mass.z+.22*run.x)
            if small:
                t=bottom*.72
                centre=tuple(base.mix(a,.73*b,t) for a,b in zip(SMALL,ASWAN))
            if i==0:d=max(.088,d)
            # Windblown fines collect between headers. On exposed blocks
            # the lowest courses keep more of the old brown rind.
            grade*=1.-(.17+.21*grain.y+.2*mass.x)*base.ease((5.7-z)/5.7)
        t=(.014,.045,.109)[state]
        if not i:t*=.57
        ang=(rng.uniform(-t,t),rng.uniform(-t,t),pi*.5*(face+1)+rng.uniform(-t,t))
        richness=rng.uniform(.74,1.25)*tone*grade*stain(face,u,z,small,run)
        brightness=richness*max(.60,1.-.15*sink)
        color=mineral_colour(centre,brightness,mass,grain,run,z,sink,wear,small)
        # The intact ashlar courses read most clearly under the ragged hem.
        if not small and sink<.65:
            if upper and gap>1.+mass.x+1.36*grain.z and wear<.67 and (grain.x+run.x*.41>-.41):state=3
            if not upper and wear<.49 and grain.y+.3*mass.y>.13:state=3
        z0=z-(.38 if not i else .017)
        rise=z+h-z0-rng.uniform(-.015,.026)
        if small and i==N_SMALL-1:
            rise-=.19
            ang=(ang[0]*.5,ang[1]*.5,ang[2])
        size=(w*rng.uniform(.974,1.003),min(r*.84,3.1),rise)
        variant=rng.randrange(N_KINDS)
        # Dissolution scoops crop out in families, particularly in softer strata.
        if (not small and z>3. and z<BELT_FOOT and state in (1,2) and
            variant/N_KINDS<(.27+.36*grain.z+.19*mass.y+.27*run.x)):
            state=4
            variant=(variant*13+int(z*37.+u))%N_KINDS
        if not upper:
            delta,change,hard=differential_loss(u,z,r,small,sink,run,mass,grain,variant)
            d+=delta
            color=mult(color,change)
            if hard:state=3
            elif delta>.77:state=2 if variant%5 else 4
        if upper and z<101.:
            for j,x,y,dx,dy in BELT_POCKETS:
                if j!=face:continue
                damage=ell(u+2.34*grain.z,z+1.26*run.y,x,y,dx,dy)
                if damage<=.01:continue
                failed=damage*base.clamp(.61+.56*run.x+.47*grain.z)
                d+=failed*(.43+1.05*variant/N_KINDS)
                color=mult(color,1.-.31*failed)
                if failed>.22:state=2 if variant%2 else 4
        if small and r-abs(u)<5.8:
            fall=broken_corner(face,u,r,z,grain)
            d+=.98*fall
            u-=math.copysign(.45*fall,u)
            color=mult(color,1.-.09*fall)
            if fall>.41:state=2
            if r>3.8 and r-abs(u)<3.35 and (face==E and u>0. or face==N and u<0.):
                # Break the regular tooth of alternating header ends. The
                # fractured heels recede, intermittently exposing a new face.
                scar=base.ease(.34+grain.z+.73*mass.y+.35*run.x)
                loss=scar*pick.uniform(.06,1.02)
                d+=loss
                u-=math.copysign(.31*loss,u)
                if scar>.47:
                    state=6 if variant%3 else 2
                    ang=(ang[0],ang[1],ang[2]+pick.uniform(-.15,.15))
        color,hold=crust(face,u,z,small,grain,run,mass,sink,color)
        if small:
            # The third pyramid has lower, shorter beds. The scar in its north
            # face cuts through these at an angle, opening into rubble below.
            if face==N and abs(u)<11. and 17.<z<52.:
                cavity=ell(u+1.8*grain.x,z,1.,35.,8.6,16.8)
                d+=cavity*pick.uniform(-.77,.51)
                color=mult(color,1.-cavity*(.33+.45*run.z))
                if cavity>.14 and pick.random()<.57:state=6
            if i<9 and pick.random()<.27:state=6
        else:
            # Keep the long ribbed register directly under the dressed casing.
            # Below it, the exposed core has lost the lip of each soft bed at
            # different points. Allow individual headers to stand out over
            # recessed ends, especially at the bottom of a run of hard blocks.
            v=pick.random()
            if upper:
                keep=.31+.23*grain.z
                if face==E:keep+=.17*base.ease(.57+mass.x+.44*grain.x)
                if state==3 and v<keep:state=5 if variant%3 else 1
                elif state==1 and v<.45:state=6
            elif v<hold*.73:
                state=3 if variant%4==1 else 1
            elif state==3:
                if v<.42:state=5
                elif v<.69:state=6
                elif v<.81 and w>1.3:state=7
                elif v<.89:state=1
            elif v<.14 and w>1.67:state=7
            elif v<.27:state=6
            elif v<.42+.17*run.z:state=5
            elif i<6 and v<.64:state=1
            if z<103.:
                offset=pick.uniform(-1.,1.)
                if upper:
                    d+=offset*(.119+.21*wear)
                else:
                    # A chipped block face recedes at the break, leaving the
                    # next sound stone proud, never a row of identical nosings.
                    if state==5:d-=.19
                    d+=offset*(.21+.16*wear)
                    if abs(offset)>.78 and z>3.:
                        d+=(.49 if offset>0. else -.27)
                    d=base.mix(d,sink+.24*grain.z+.18*offset,.83*hold)
                    if not i:d=max(d,.043)
                    if state in (5,6,7):
                        size=(size[0]*pick.uniform(.935,1.01),size[1],size[2])
                    if abs(u)>r-3.1:
                        d+=pick.triangular(-.22,.95,.09)*base.ease(z/3.)
                    if z<25.:
                        ang=(ang[0]+pick.uniform(-.026,.026),
                             ang[1]+pick.uniform(-.025,.025),ang[2]+pick.uniform(-.074,.074))
        # Pitch about the bed, not about the outside edge. Allow for the
        # thickness of bedding mortar beneath rougher surfaces. This keeps
        # the deep tails in contact even when the exposed arris has crumbled.
        pitch=ang[0]*.38
        roll=ang[1]*.73
        z0-=pitch*size[1]*.51
        ang=(pitch,roll,ang[2])
        mortar=.016+.035*wear if i else .0
        size=(size[0],size[1],rise+mortar)
        band.put(pos(face,u,r-min(d,2.63),z0-mortar),size,ang,color,variant+state*N_KINDS)

def tread_surfaces(proto):
    """Build a tiny ray tree of each quarry shape once, in local coordinates.
    Only used at construction to seat calcified debris on actual tread surfaces.
    """
    from mathutils.bvhtree import BVHTree
    me=proto.data
    types=me.attributes['FAR_variant'].data
    faces=[[] for i in range(N_STATES*N_KINDS)]
    for tri in me.loop_triangles:
        faces[types[tri.polygon_index].value].append(tri.vertices[:])
    surfaces=[]
    for tris in faces:
        idx=sorted({v for tri in tris for v in tri})
        order={k:i for i,k in enumerate(idx)}
        local=[tuple(order[v] for v in tri) for tri in tris]
        surfaces.append(BVHTree.FromPolygons([me.vertices[k].co for k in idx],local,all_triangles=True))
    return surfaces

def remnants(layers,small,gn,surfaces):
    """Fallen fragments choked in dust. Most survive on the broad change of bed.
    Elsewhere restrict them to strings of damaged steps and scattered broken corners.
    """
    rng=Random(SEED_GRIT+small)
    debris=Courses()
    for band in layers:
        rows=zip(band.points,band.rot,band.size,band.index)
        for centre,rot,size,index in rows:
            x,y,z=centre
            if z<1. or z>(55 if small else 103.):continue
            collar=not small and -1.28<z-BELT_FOOT<.07
            edge=abs(abs(x)-abs(y))<3.
            section=.9*(x+y)
            a,b,c=weather(.18*section,.37*z,14.8)
            p=.025+.11*max(0.,a+.19*c)
            if edge:p+=.13
            if small:p*=.61
            elif collar:p=.82+.4*a
            elif z>BELT_FOOT:p*=.38
            if rng.random()>p:continue
            width,depth,rise=size
            rot_matrix=Euler(rot).to_matrix()
            w=rng.uniform(.53,1.31) if collar else rng.uniform(.27,.78)
            w=min(.89*width,w)
            count=rng.randint(1,3) if collar or (a>.19 and width>1.24) else 1
            for k in range(count):
                # Pick a point on the parent in local coordinates, inside its front arris.
                u=rng.uniform(-.23,.23) if count==1 else .57*(k/(count-1)-.5)
                v=rng.uniform(.095,.22) if collar else rng.uniform(.07,.143)
                hit,normal,_,_=surfaces[index].ray_cast((u,v,1.3),(0.,0.,-1.),.74)
                if hit is None or normal.z<.46:continue
                contact=Vector(centre)+rot_matrix@Vector((hit.x*width,hit.y*depth,hit.z*rise))
                length=w if k==0 else w*rng.uniform(.34,.64)
                aspect=rng.uniform(.58,.96)
                h=length*rng.uniform(.31,.87)
                depth2=aspect*length
                # Embed the shard at its central bearing point. Lenses of coarser stone
                # taper from the shoulder, with occasional survivors on the corner.
                spin=(rng.uniform(-.41,.27),rng.uniform(-.38,.38),rot[2]+rng.uniform(-1.24,1.24))
                anchor=contact-Euler(spin).to_matrix()@Vector((0.,depth2*.48,h*.205))
                if small:color=SMALL
                else:color=(.54,.411,.271) if collar else LIME
                albedo=mult(color,rng.uniform(.73,1.17))
                debris.put(tuple(anchor),(length,depth2,h),spin,albedo,rng.randrange(2*N_KINDS,3*N_KINDS))
    debris.finish('Third_spalls' if small else 'Shoulder_spalls',base.P3 if small else base.P2,gn)

def wash_down(rows,j,small):
    """Carry the mineral stain down the laid courses. A recessed joint
    concentrates runoff. Where a sound header interrupts that path the water
    fans out, leaving paler chalk on the lip. The only saved data is colour.
    """
    import numpy as np
    radius=P3_R if small else P2_R
    x=np.linspace(-radius,radius,round(6*radius)+1)
    flow=np.zeros_like(x)
    upstream=np.zeros_like(x)
    rng=np.random.default_rng(9346+j+4*small)
    for z,h,r,band,begin,end in reversed(rows):
        # Stations are integers in thirds of a metre. Map each to its
        # nearest course front, including the short joints on either side.
        p=np.asarray(band.points[begin:end])
        u,front=(p[:,1],p[:,0]) if j==E else (-p[:,0],p[:,1])
        w=np.asarray(band.size[begin:end])[:,0]
        seam=.5*(u[1:]+u[:-1])+.25*(w[:-1]-w[1:])
        idx=np.searchsorted(seam,x)
        inside=np.abs(x)<r
        joint=np.clip((np.abs(x-u[idx])-w[idx]*.5+.41)*2.6,0.,1.)
        trough=np.clip(r-front[idx],-.6,2.)+.44*joint
        # Follow the lower of the adjacent channels. A shallow diffusive
        # shift at each step prevents perfectly straight top-to-bottom bars.
        incline=np.gradient(np.convolve(trough,[.17,.22,.22,.22,.17],'same'))
        delta=.15*rng.normal()+.09*rng.normal(size=len(x))
        carried=flow*np.clip(-.91*incline+delta,-.65,.65)
        flow+=.5*(np.roll(carried,-1)-np.roll(carried,1))
        flow=np.convolve(flow,[.186,.628,.186],'same')
        ledge=np.clip(upstream-trough-.3,0.,1.)
        flow*=.978-.077*ledge
        flow+=.054*np.maximum(.0,trough-.22)
        if not small:
            for face,station,width,rise in TEETH:
                if face==j and z<=loss_line(j,station)<z+h:
                    path=(x-station*thickness(z))/(width*thickness(z))
                    flow+=1.48*np.exp(-3.4*path**2)
        flow=np.clip(flow,0.,2.2)*inside
        upstream=trough*inside
        # The patina follows whole stones, not a vertical image projection.
        counts=np.bincount(idx,minlength=end-begin)
        damp=np.bincount(idx,flow,minlength=end-begin)/np.maximum(counts,1)
        strength=base.ease((z-1.)/8.)*(.55 if small else .84 if j==N else .70)
        for k,t in enumerate(damp):
            wash=base.ease((t-.106)/.48)*strength
            if wash<.005:continue
            i=begin+k
            scoured=base.ease(.71-r+front[k]+rng.uniform(-.25,.25))
            red,green,blue,alpha=band.col[i]
            fade=1.+wash*(-.42+.76*scoured)
            band.col[i]=(red*fade,green*fade*(1.-.066*wash),
                         blue*fade*(1.+wash*(.16*scoured-.15)),alpha)

def pyramid(small,mat,gn,surfaces):
    rng=Random(SEED_CORE+int(small))
    p=base.P3 if small else base.P2
    if small:
        rows=list(beds(0,base.P3_H,N_SMALL,rng,FIRST_P3))
        layers=[(z,h,P3_R-(P3_R-1.27)*z/base.P3_H) for z,h in rows]
    else:
        rows=list(beds(0,BELT_FOOT,N_BASE,rng,FIRST_P2))
        rows+=list(beds(BELT_FOOT,LIP_Z+11.,N_BELT+N_BACKING,rng,spread=.185))
        layers=[(z,h,thickness(z)-OVERHANG*base.ease(z/BELT_FOOT)) for z,h in rows]
    shell=Shell()
    core(shell,layers,small)
    shell.finish('Third_heart' if small else 'Heart',p,mat)
    low,high=Courses(),Courses()
    faces=[[],[],[],[]]
    for i,(z,h,r) in enumerate(layers):
        for j in range(4):
            band=low if i<N_BASE else high
            first=len(band.points)
            blocks(band,j,z,h,r,i,small,rng)
            faces[j].append((z,h,r,band,first,len(band.points)))
    for j in (E,N):wash_down(faces[j],j,small)
    low.finish('Third' if small else 'Core',p,gn)
    if high.points:high.finish('Belt',p,gn)
    remnants((low,high),small,gn,surfaces)

def scar(face,u,z,t,lip,rng):
    """The exposed panel centres flake along their beds. Long stone margins
    survive intact where they meet the corner stones.
    """
    n=weather(.19*u,.35*z,face+18.24)
    m=weather(.24*u,.089*z,face+4.3)
    run=weather(.11*u,.716*z,face+24.65)
    flow=t+.21*m.z-.12*n.x
    body=base.ease((.88-abs(flow)+.27*m.y+.16*run.x)/.46)
    if face==N:body=base.clamp(body*.84+.12+.19*run.x)
    if face==E:
        body=base.clamp(body*.96+.048+.11*m.y)
        panels=max(ell(u+n.x,z+n.y,*spec) for spec in PANELS)
    else:
        panels=body*max(0,.6+1.38*m.y+.41*n.z)
    hem=base.ease((1.45-lip)/1.45)
    crown=base.ease((z-138.1)/4.7)
    damage=.29+.26*body+.57*n.z+.22*m.x+.78*panels+.7*run[1]
    wear=base.clamp(damage)*(.109+.89*body)
    wear=base.clamp(wear+.61*hem+.66*crown)
    p=base.clamp(.081*n.y+.17*hem+.49*wear+.33*crown+.27*run.z*body)
    failed=rng.random()<p
    worn=rng.uniform(.026,.51)*wear+(.41 if failed else 0.)
    recess=rng.uniform(-.018,.021)+worn**1.27*rng.uniform(.041,.52)
    if failed and rng.random()<.46:recess+=rng.uniform(.15,.66)
    if lip<.02:recess+=rng.uniform(0.,.54)
    if crown>.35:recess+=.35*crown
    grade=rng.uniform(.90,1.072)+n.z*.086+m.y*.111+run.x*.22*body
    grade*=1.-.23*worn-.29*max(0,recess)-.22*crown
    # Protected edges have a warm rind; newly exposed surfaces are chalkier.
    buff=base.clamp(m.x+.52-worn)
    # Calcite survives in the old face. Tawny crust clings to broken, porous
    # margins, especially near the chipped shelf and at the exposed point.
    dust=base.clamp(.64*worn+.67*hem+.29*crown+.23*run.z+.36*n.y-.08)
    # Fractures spread out from patches of weakness in particular beds.
    # A partly detached panel still has a sloped face in front of that bed.
    # On the sheltered side much of the dark rind survives in place.
    cloud=weather(.093*u+.05*n.z,.126*z,face+97.5)
    flaw=base.ease(.41+.94*cloud.x+.59*run.y+.28*panels)
    hollow=base.clamp(.32+.83*flaw+.56*hem+.21*crown)
    if face==N:hollow*=.61
    if recess>0.:
        recess*=.13+.87*hollow
    worn*=.34+.66*hollow
    dust=base.clamp(dust+.18*cloud.z+.33*body-.13)
    grade*=1.+.19*m.z+.119*n.x-.085*dust+.26*cloud.y
    grade*=1.-.125*base.clamp(.6*panels+.74*body+.45*cloud.x-.36)
    # A narrow tan weather skin at the intact margins and pale chalk
    # between the breaks in the old veneer. Avoid a white stripe at a corner.
    crust=base.clamp(1.-body+.48*cloud.y+.24*run.z)
    grade*=1.-.157*crust-.11*hem-.19*crown+.04*body
    color=(CLOAK[0]*grade*(1.+.028*buff+.035*dust+.03*crust),
           CLOAK[1]*grade*(1.-.081*dust-.039*crust),
           CLOAK[2]*grade*(1.-.107*buff-.237*dust+.134*worn-.085*crust))
    # The oldest, least abraded surface remains around the returns. An
    # intermittent grey seam runs down the shoulder behind the corner
    # stones. Freshly flaked limestone is cooler than the gritty packing.
    width=thickness(z)-abs(u)
    seam=weather(width*.66+.18*m.x,z*.113,22.41+face)
    rind=base.ease((7.6-width+3.*cloud.x)/4.)*base.ease((141.-z)/6.)
    shadow=rind*base.ease(.38+.84*seam.x+.42*seam.z+.23*run.y)
    clean=base.clamp(1.-.71*dust-.53*hem)
    color=(color[0]*(1.-.32*shadow-.072*clean),
           color[1]*(1.-.27*shadow-.012*clean),
           color[2]*(1.-.18*shadow+.145*clean))
    return color,min(.94,recess),worn,hem

def scaled_face(points,j,relief,seed):
    """Carve an irregular scoop into the original face, keeping its fractured rim."""
    flat=Vector(pos(j,0,1,0))
    rng=Random(seed)
    centre=sum(map(Vector,points),Vector((0.,0.,0.)))/len(points)
    centre=centre.lerp(Vector(points[rng.randrange(len(points))]),rng.uniform(.02,.37))
    facets=[]
    for p in points:
        onstone=Vector(p).lerp(centre,rng.uniform(.12,.54))
        facets.append(tuple(onstone-flat*relief*rng.uniform(.35,1.18)))
    return facets

def quoin(edge,z):
    """Shared damage on the two meeting slopes. Abrasion follows the arris,
    interrupted by short clusters where the corner has fractured away.
    """
    flaw=weather(z*.28,1.99*edge+2.5,7.03)
    weathered=base.clamp(.49+.83*flaw.x+.53*flaw.y)
    split=base.ease((flaw.z-.08)/.43)
    # Local chips on both sides of a joint, interrupting the straight chalk
    # arris at a different level on each corner. Keep the crown blunt.
    nick=0.
    for edge_id,height,half,depth in ((E,127.2,1.7,.48),(E,136.,.86,.32),
                                      (N,121.4,2.3,.51),(N,131.6,1.5,.38),
                                      (S,124.7,1.8,.56),(S,134.2,1.1,.32)):
        if edge==edge_id:
            nick+=depth*max(0.,1.-abs(height-z)/half)
    return (.09+.19*weathered+.34*split+nick)*(1.-.68*base.ease((z-141.)/2.))

def facing(mesh,j,z,h,left,right,color,depth,wear,hem,rng,corner,top):
    """One wedge in a horizontal bed. The survey edges lie on the slant.
    Eight points bound the chalky face, another four the fractured edge, and
    four more lie far enough back that a broken soffit has visible thickness.
    """
    a,b=left
    c,d=right
    # Stock is cut out of square in depth. Face arrises nearly meet except where chipped.
    joint=.003+rng.uniform(.001,.018)+wear*.023
    z0=z+joint*.45
    z1=z+h-joint*.45
    shrink=(joint*.5)/max(.26,c-a)
    lost=min(.94,wear+hem*.27)
    width=max(.3,c-a)
    setback=rng.uniform(-1.,1.)*(.018+.09*wear)
    bevel=.027+.172*lost
    heel=.018+.17*lost
    # Keep a short, irregular remnant at the missing point.
    t0=rng.uniform(.03,.46) if top else 0.
    t1=rng.uniform(.0,.62) if top else 0.
    if top and j==0 and corner==1:t1=-joint*.45/h
    if corner:
        edge=j if corner>0 else (j-1)%4
        chip=quoin(edge,z),quoin(edge,z+h)
    def point(t,s,dep,back=False):
        height=base.mix(z0,z1,s)-h*s*base.mix(t0,t1,t)
        limit=thickness(height)
        loc=base.mix(base.mix(a,b,s),base.mix(c,d,s),t)
        u=max(-limit,min(limit,loc))
        if back:u*=max(.13,(limit-dep)/limit)
        elif corner:
            # The small bevel is shared by the meeting corner blocks. Their
            # projected tips retreat along the diagonal without opening a hole.
            edge=max(.27,limit-dep)
            u=math.copysign(min(abs(u),edge),u)
            worn=base.mix(*chip,s)
            cut=worn*max(0.,1.-(edge-corner*u)/(worn*2.7))
            cut=min(.25*edge,cut)
            dep+=cut
            u-=corner*cut
        return pos(j,u,limit-dep,height)
    def px():
        return min(.31,max(.012,(.035+.41*lost)*rng.uniform(.13,1.12)/width))
    def pz():
        return min(.36,max(.019,(.068+.27*lost)*rng.uniform(.24,1.36)))
    lx,rx=shrink,1.-shrink
    y=depth
    boundary=((lx+px(),pz()*.25),(rx-px(),pz()*.24),(rx,pz()),(rx,1.-pz()),
              (rx-px(),1.-pz()*.19),(lx+px(),1.-pz()*.24),(lx,1.-pz()),(lx,pz()))
    face=[point(t,s,y+(t-.5)*setback+bevel*rng.uniform(-.14,.12)) for t,s in boundary]
    four=((lx,0),(rx,0),(rx,1),(lx,1))
    shoulder=[point(t,s,y+heel*rng.uniform(.49,1.48)) for t,s in four]
    block=[point(t,s,min(heel_depth(z+s*h)+.68,thickness(z+s*h)*.88),True) for t,s in four]
    # Ring covers the broken edge. Orient the outer skin toward the observer.
    sides=[tuple(range(8)),(15,14,13,12)]
    for i in range(4):
        k=(i+1)%4
        sides.append((2*i+1,2*i,8+i,8+k))
        sides.append((2*k,2*i+1,8+k))
        sides.append((8+k,8+i,12+i,12+k))
    cut=[]
    if z>LIP_Z-.02 and wear>.35 and not corner and not top:
        cut=scaled_face(face,j,.042+(.58 if j==E else .32)*wear, int(FACE_SEED_Z*z+FACE_SEED_U*a))
        sides[0]=tuple(range(16,24))
        for m in range(8):
            n=(m+1)%8
            sides.append((m,n,n+16,m+16))
    start=len(mesh.faces)
    mesh.add(face+shoulder+block+cut,sides,color)
    if cut:
        mesh.colors[start]=(*mult(color,.66),1.)
        # Dust collects against the lower fracture, with fresher chalk at the rim.
        for i in range(8):
            factor=.76 if i in (6,7,0) else 1.04
            mesh.colors[start+14+i]=(*mult(color,factor),1.)
    # A deposited rind on the projecting lip and a darker exposed bedding plane.
    for i in range(4):
        f=start+2+3*i
        factor=(.79 if i==0 else 1.01)+rng.uniform(-.14,.09)
        mesh.colors[f]=(*mult(color,factor),1.)
        mesh.colors[f+1]=(*mult(color,factor*.90),1.)
        mesh.colors[f+2]=(*mult(color,.74),1.)

def heel_depth(z):
    # Where the broken skirt reveals the surrounding wall, keep the backing
    # behind the actual core stones, and lengthen the buried tails of the wedges.
    return 1.83+1.13*(1.-base.ease((z-LIP_Z-8.5)/5.))

def cap_seat(shell,z,h,prev):
    """The rear third of the wedges beds onto stepped backing.
    Keep the exposed outer part of the underside clear.
    """
    radius=max(.19*thickness(z),thickness(z)-heel_depth(z))
    finish=ring(radius,z+h-.003)
    start=ring(radius,z-.003)
    ash=mult(LIME,.70)
    if prev is None:
        prev=ring(radius+.73,z-.003)
        shell.connect(ring(radius+.73,z-1.95),prev,ash)
    shell.connect(prev,start,ash)
    shell.connect(start,finish,ash)
    return finish

def packing(pack,j,left,right,z,rng):
    """Short broken stacks under the lip. Occasionally a taller inclined shim
    bridges the gap, as in the upward view of the undersides in look_12.
    """
    w=right-left
    u=(left+right)*.5
    # Most of the gap stays open in front of the backing blocks.
    tall=(j==E and left<=-9.4<right and LIP_Z<z+.24<LIP_Z+.85)
    if not tall and rng.random()<.53:return
    height=rng.uniform(1.32,2.74)
    count=1 if tall else rng.randint(2,5)
    offset=rng.uniform(-.18,.22)
    setback=1.07 if tall else rng.uniform(1.45,2.14)
    breadth=min(.82,w*.67) if tall else w*rng.uniform(.49,.91)
    for base_z,rise in beds(z-height,z,count,rng,spread=.19):
        along=u+offset+rng.uniform(-.15,.15)
        r=thickness(base_z)-setback-rng.uniform(-.17,.17)
        along=min(r-.3,max(-r+.3,along))
        roll=-.27 if tall else rng.uniform(-.05,.06)
        a=(roll,rng.uniform(-.11,.11),pi*.5*(j+1)+rng.uniform(-.12,.12))
        kind=rng.randint(0,N_KINDS-1)+(0 if tall else rng.randrange(1,3)*N_KINDS)
        col=mult(LIME,rng.uniform(.46,.81) if not tall else .96)
        pack.put(pos(j,along,r,base_z-.028),(breadth*rng.uniform(.86,1.1),2.1,rise+.062),a,col,kind)

def soffit(mesh,j,a,b,z,depth,rng):
    """Lower halves of broken wedges. The heel stays in the backing course,
    the chipped nose projects unevenly over the gap above the packing stones.
    Width and thickness vary independently of the intact stone above.
    """
    U=rng.uniform
    left=a+(b-a)*U(.00,.47)
    right=b-(b-a)*U(.01,.27)
    height=min(U(.23,.82),(z-LIP_Z)/1.2)
    projection=depth+U(.07,.64)
    pigment=mult(CLOAK,U(.47,.85))
    cuts=U(.13,.35),U(.43,.74)
    profiles=[]
    # Each section is a closed profile in radial distance and height.
    for t in (0.,*cuts,1.):
        u=base.mix(left,right,t)
        drop=height*U(.29,.78) if t in (0.,1.) else height*U(.61,1.2)
        nose=projection+U(-.08,.13)
        back=heel_depth(z)+.42
        profile=((back,.16),(nose+.07,.14),(nose,-drop*.26),
                 (nose+U(.065,.37),-drop*.75),(nose+U(.48,.79),-drop),
                 (back,-drop*.89))
        profiles.append([pos(j,u*(1.-max(0.,d-1.)/thickness(z)),thickness(z)-d,z+h)
                         for d,h in profile])
    verts=sum(profiles,[])
    faces=[tuple(range(5,-1,-1)),tuple(range(18,24))]
    for k in range(3):
        for p in range(6):
            x=k*6+p
            y=k*6+(p+1)%6
            faces.append((x,y,y+6,x+6))
    start=len(mesh.faces)
    mesh.add(verts,faces,pigment)
    for i in range(2,len(faces)):
        tone=(.67,1.16,1.,.91,.61,.56)[(i-2)%6]
        mesh.colors[start+i]=(*mult(pigment,tone*U(.8,1.18)),1.)

def cap(mat,gn):
    """Fit the fine sloping skin over the broken shoulder. No capstone."""
    rng=Random(SEED_CAP)
    c=Shell()
    seat,prev=Shell(),None
    pack,prng=Courses(),Random(SEED_PACK)
    lip_rng=Random(SEED_LIP)
    rows=beds(LIP_Z,base.P2_H,N_CAP,rng,FIRST_CASING,spread=.18)
    for i,(z,h) in enumerate(rows):
        r=thickness(z)
        s=thickness(z+h)
        prev=cap_seat(seat,z,h,prev)
        for j in range(4):
            n=max(2,round(2*r/rng.uniform(1.69,2.67)))
            widths=[rng.uniform(.62,1.31) for a in range(n)]
            scale=2*r/sum(widths)
            left=(-r,-s)
            for k,width in enumerate(widths):
                v=left[0]+width*scale
                right=(v,max(-s+.38,min(s-.38,v+rng.uniform(-.14,.13)))) if k+1<n else (r,s)
                u=.5*(left[0]+right[0])
                t=u/r
                corner=-1 if k==0 else (1 if k+1==n else 0)
                line=loss_line(j,t)
                lip=z+.51*h-line
                variation=weather(.43*u,.14*z,j+2.129)
                if lip>variation.y*.82+rng.uniform(-.24,.24):
                    color,depth,wear,hem=scar(j,u,z,t,lip,rng)
                    facing(c,j,z,h,left,right,color,depth,wear,hem,rng,corner,i==N_CAP-1)
                    if lip<.87:packing(pack,j,left[0],right[0],z,prng)
                    if z>LIP_Z+.01 and not corner and lip<.54 and lip_rng.random()<.64:
                        soffit(c,j,left[0],right[0],z,depth,lip_rng)
                left=right
    seat.add(prev,[(0,1,2,3)],mult(CLOAK,.66))
    seat.finish('Casing_beds',base.P2,mat)
    pack.finish('Packing',base.P2,gn)
    c.finish('Cap',base.P2,mat)

def granite(mat):
    """The remains of one low pink Aswan course. The top is missing at both ends."""
    rng=Random(SEED_GRANITE)
    mesh=Shell()
    u=GRANITE_U
    for i,(w,h) in enumerate(zip(GRANITE_WIDTHS, GRANITE_REMAINS)):
        grade=rng.uniform(.78,1.06)
        wear=.24+.54*(h<1.4)
        ab=(u,u+rng.uniform(-.15,.18))
        cd=(u+w,u+w+rng.uniform(-.09,.16))
        depth=rng.uniform(.11,.26)+.21*(i in (0,5,8))
        facing(mesh,E,-.32,h+.32,ab,cd,mult(ASWAN,grade),depth,wear,0.,rng,0,False)
        u+=w+.038
    mesh.finish('Aswan',base.P2,mat)

def bed(u,r,face,centre):
    x,y,_=pos(face,u,r,0.)
    return base.desert_z(x+centre[0],y+centre[1])-centre[2]

def infill(mesh,stones,small,rng,j,x,w,h,sink):
    """A windward toe partly buries the fallen headers. The thicker, more
    angular talus lies against the break. Bank the sand up into the fault,
    burying every free edge, and seat shards on the resulting triangles.
    """
    centre,radius=(base.P3,P3_R) if small else (base.P2,P2_R)
    U=rng.uniform
    length=min(radius-abs(x)-.64,w*U(1.12,1.49))
    spill=U(1.15,1.44)
    sweep=U(-.29,.11)
    crest=min(3.03,h*.71)
    color=mult(SAND,U(.83,1.07))
    n=max(14,round(length*3.8))
    m=11
    grid=[]
    faces=[]
    surface=[]
    for row in range(m+1):
        a=row/m
        for i in range(n+1):
            t=2*(i+U(-.16,.16))/n-1
            u=x+length*(t+sweep*a*(1-t*t))
            drift,rough,cut=weather(u*.46,a*2.3,12.7+j*5.)
            foot=spill*(1.-.46*t*t)+.39*drift
            out=base.mix(min(1.47,foot),-3.1-sink,a)
            z=bed(u,radius+out,j,centre)
            slope=.61+.11*drift+.13*rough
            support=base.ease((1.-abs(t))/.59)
            z+=min(a*(foot+3.1+sink)*slope,crest)*support
            z+=.16*cut-.15
            if row==m:z=-.4
            if not row or i in (0,n):z=-.19
            grid.append(pos(j,u,radius+out,z))
            surface.append((out,z,support,rough))
            if i<n and row<m:
                q=row*(n+1)+i
                a0,b0,c0,d0=q,q+1,q+n+2,q+n+1
                if rng.random()<.5:faces.extend(((a0,b0,c0),(c0,d0,a0)))
                else:faces.extend(((a0,b0,d0),(d0,b0,c0)))
    start=len(mesh.faces)
    mesh.add(grid,faces,color)
    for f,tri in enumerate(faces):
        k=tri[0]
        out,z,support,rough=surface[k]
        dust=1.-.09*z+.14*rough+U(-.04,.04)
        mesh.colors[start+f]=(*mult(color,dust),1.)
        if z<.03 or out< -1.96 or support<.09:continue
        p=base.clamp(.18+rough*.55+.39*support)
        if rng.random()>p:continue
        # Barycentric placement in the actual slope, spinning and burying each
        # piece about the centre of its bearing. Anchor the loose toe in grade.
        a,b,c=[Vector(grid[q]) for q in tri]
        contact=a.lerp(b,U(.06,.94)).lerp(c,U(.09,.81))
        length=U(.21,.54)
        if rng.random()<.14+max(0.,rough*.34):
            length=U(.65,1.76) if out<.12 else U(.4,.86)
        if small:length*=.78
        width=U(.39,.95)*length
        rise=U(.22,.74)*length
        spin=(U(-.21,.63),U(-.34,.37),pi*.5*(j+1)+U(-1.53,1.43))
        anchor=contact-Euler(spin).to_matrix()@Vector((0.,width*.5,rise*.31))
        ox,oy,oz=anchor
        if max(abs(ox),abs(oy))>radius+1.42-max(length,width)*.78:continue
        col=mult(SMALL if small else LIME,U(.46,1.06))
        stones.put(tuple(anchor),(length,width,rise),spin,col,
                   rng.randrange(2*N_KINDS,3*N_KINDS))

def banked_talus(gn,mat,small):
    """The swales stop within the foundation margin. No scatter out on the
    plateau. Lesser drifts between faults gather where courses have spalled.
    """
    sand,stones=Shell(),Courses()
    rng=Random(SEED_TOE+small)
    for fault in THIRD_BASE_LOSS if small else TOE_FAULTS:
        infill(sand,stones,small,rng,*fault)
    if not small:
        for face,u,w,h in TOE_DRIFTS:
            infill(sand,stones,small,rng,face,u,w,h,.36)
    p=base.P3 if small else base.P2
    ob=sand.finish('Third_fill' if small else 'Fault_fill',p,mat)
    ob.data.polygons.foreach_set('use_smooth',[True]*len(ob.data.polygons))
    stones.finish('Third_talus' if small else 'Talus',p,gn)

def scree(gn,small):
    """A discontinuous skirt of spalls, always sunk in the local ground.
    Clusters stop less than 1.5 m beyond the stone line. DESERT owns the apron."""
    rng=Random(SEED_SCREE+int(small))
    cen,radius=(base.P3,P3_R) if small else (base.P2,P2_R)
    fragments=Courses()
    def cluster(j,x,span,n,wash):
        for _ in range(n):
            u=x+span*rng.triangular(-1,1,0)
            u=max(-radius+.92,min(radius-.92,u))
            mate=rng.random()
            w=rng.uniform(.22,.63) if mate<.77 else rng.uniform(.63,1.38)
            rise=w*rng.uniform(.26,.87)
            depth=w*rng.uniform(.49,.91)
            radi=radius+rng.uniform(.12,.94)-(.46*wash+.17*w)
            angle=pi*.5*(j+1)+rng.uniform(-.72,.72)
            tilt=rng.uniform(-.27,.24)
            z=bed(u,radi,j,cen)-(.3*rise+.05)
            rot=(tilt,rng.uniform(-.32,.32),angle)
            jolt=rng.choice((.68,.76,.87,.95,1.03,1.13))
            colour=mult(SMALL if small else LIME,jolt)
            fragments.put(pos(j,u,radi,z),(w,depth,rise),rot,colour,
                          rng.randrange(N_KINDS,3*N_KINDS))
    if not small:
        for j,x,w,h,sink in TOE_FAULTS:
            cluster(j,x,w*1.51,round(11*w),.32)
    for j in range(4):
        for _ in range(N_SKIRTS[int(small)]):
            x=rng.uniform(-radius,radius)
            cluster(j,x,rng.uniform(1.3,7.2),rng.randint(4,24),0.)
    fragments.finish('Third_scree' if small else 'Scree',cen,gn)

def fallen_blocks(gn,small):
    """Partly buried toes of the first bed. Keep complete gaps between the falls.
    The scatter beyond the seat is in DESERT, only the break line belongs here.
    """
    rng=Random(SEED_FALL+int(small))
    cen,radius=(base.P3,P3_R) if small else (base.P2,P2_R)
    ruins=Courses()
    pockets=THIRD_BASE_LOSS if small else TOE_FAULTS
    for j,x,span,h,d in pockets:
        # Most surviving headers lean into the pocket, a few have rolled forward.
        u=x-span*rng.uniform(.4,1.)
        while u<x+span*.78:
            length=rng.uniform(1.02,3.47)
            t=u+length*.5
            u+=length+rng.uniform(.11,1.4)
            if rng.random()<.22:continue
            if small:length*=.76
            slide=rng.random()
            lean=rng.uniform(-.27,.22)
            turn=rng.uniform(-.53,.55)
            roll=rng.uniform(-.31,.28)
            depth=length*rng.uniform(.37,.69)
            rise=min(2.,length*rng.uniform(.38,.86))
            limit=1.31-abs(sin(turn))*length*.53-abs(sin(lean))*rise
            r=radius+min(limit,.46+.58*slide)
            z=bed(t,r,j,cen)-(.16+.32*slide)*rise
            col=mult(SMALL if small else LIME,rng.uniform(.56,1.26))
            rot=(lean,roll,pi*.5*(j+1)+turn)
            v=rng.randrange(N_KINDS,3*N_KINDS)
            ruins.put(pos(j,t,r,z),(length,depth,rise),rot,col,v)
    slump(ruins,cen,radius,small)
    ruins.finish('Third_foot' if small else 'Fallen_headers',cen,gn)

def slump(ruins,cen,radius,small):
    """Pairs of dark stretcher ends and brighter fragments at old breaks.
    Fit a tilted box about its bearing point and clip the fall distance to
    the actual footprint margin. The exposed head alone emerges from the sand.
    """
    rng=Random(SEED_SLUMP+small)
    U=rng.uniform
    pockets=list(THIRD_BASE_LOSS if small else TOE_FAULTS)
    if not small:pockets.extend((*t,.42) for t in TOE_DRIFTS)
    for j,x,w,h,d in pockets:
        axis=Vector(pos(j,0.,1.,0.))
        # A large leaning half block near one margin, the spalled end and
        # smaller fragments trailing toward the centre of the washout.
        sign=rng.choice((-1,1))
        start=x+sign*w*U(.42,.88)
        for k in range(rng.randint(4,7)):
            big=k==0 or (k==1 and h>3.3)
            length=U(1.84,3.21) if big else U(.52,1.56)
            if small:length*=.69
            u=start-sign*min(w*1.5,k*U(1.05,1.82))
            u=max(-radius+2.1,min(radius-2.1,u))
            thickness=length*U(.45,.8)
            rise=min(1.94,length*U(.51,.88))
            ang=(U(-.57,.51),U(-.71,.62),pi*.5*(j+1)+U(-1.24,1.24))
            matrix=Euler(ang).to_matrix()
            # Half extents after rotation, including the scars of chipped().
            size=Vector((length,thickness,rise))
            local=matrix.transposed()@axis
            extent=sum(abs(v*s) for v,s in zip(local,size))*.55
            r=radius+U(1.,1.48)-extent
            z=bed(u,r,j,cen)
            pin=Vector(pos(j,u,r,z))
            anchor=pin-matrix@Vector((0.,thickness*.5,rise*U(.06,.33)))
            grade=U(.54,.87) if big else U(.66,1.15)
            ruins.put(tuple(anchor),tuple(size),ang,mult(SMALL if small else LIME,grade),
                      rng.randrange(2*N_KINDS,3*N_KINDS))

def footing(gn):
    granite(stone_shader('Aswan_rose',kind='granite'))
    mat=stone_shader('Blown_sand',kind='sand')
    for small in (False,True):
        banked_talus(gn,mat,small)
        scree(gn,small)
        fallen_blocks(gn,small)

def build():
    """Add the FAR collection without changing the active shot or the timeline."""
    col=bpy.data.collections.new('FAR')
    bpy.context.scene.collection.children.link(col)
    stone=limestone()
    fitted=stone_shader('Tura_and_packing')
    quarry=prototypes(stone)
    surfaces=tread_surfaces(quarry)
    gn=layout(quarry)
    pyramid(False,fitted,gn,surfaces)
    cap(fitted,gn)
    pyramid(True,fitted,gn,surfaces)
    footing(gn)
