"""DOORS • The pear tree on the roof.
Metres, one root per salvaged leaf. On each leaf -x is up when standing,
+y is north at supper, z=0 sits on the sawhorse, z=40mm is the paint.

Entry point at the bottom. To change the dinner contact patches see
bearing_strips and raised_field. For surface wear, guide paints local
masks and housepaint breaks them up with scanned wood, cracks and brush
marks. For the catch use lower_blue, horse_impact, latch_impact and
impact_dust. The transforms and support heights all come from base.
"""
import math, random
from math import pi, sin, cos, exp, radians
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector as V, Matrix
import base as B
import assets, supplied

ID = 'DOORS'
SEED = 83715
LEAVES = ('blue','yellow','red')
L, W, T = B.DOOR_SIZE
CROSS = B.TABLE_Y
H = B.TRESTLE_H
N_HORSES = dict(A=0, B=0, C=4, D=6)
LEGS = (-1,1)
HINGES = (.186, .912, 1.804)
STRAPS = (.186,1.922)
OXIDIZED = (2,6,10,14,17,23)
CHEWED = 2
KERFS = {0:.204, 1:-.134}
SHIM = (0,1,-1)
DRIPS = ((0,1,1),(0,1,-1),(1,-1,1),(2,1,-1),(4,-1,1))
N_DUST = 7020
IMPACT_SUBSTEPS = 8
SWATCHES = dict(blue='4FA3C4',yellow='E3C24A',red='C22B2B')
# u from foot, v across, wood flat depth, field profile width. The
# deepest three are for the olive bowl, tomato plate and vase.
PANELS = {
    'blue':[(.24,.86,-.29,-.040,0.,.036), (.24,.86,.021,.29,.006,.036),
            (1.04,1.76,-.29,-.034,0.,.041),(1.04,1.76,.034,.29,0.,.041)],
    'yellow':[(.229,.863,-.323,-.052,0.,.034),(.229,.863,.052,.323,.006,.021),
              (1.006,1.788,-.323,-.010,0.,.033),(1.006,1.788,.068,.323,.006,.021)],
    'red':[(.234,1.28,-.321,-.044,0.,.018),(.234,1.28,.044,.321,0.,.022),
           (1.425,1.875,-.321,.321,.004,.058)]}

# Stress and finish. Per colour the palette runs through two paint
# shades, primer, dark grain, pale grain and UV-bleached paint.
PALETTE = {'blue':('1E6B85','3C8FAD','CBC1AD','412D21','BE9368','83B0B4'),
       'red':('881F21','B12B26','BC9574','472D20','B78B65','C66A56'),
       'yellow':('AE7420','EBC134','DCC8A8','5C4533','BE9369','DBB873')}
# Remaining coverage on the narrow edges. The red door has been
# repainted more recently. The older yellow lost colour in long runs.
EDGE_WEAR = {'blue':(1.198,-.513), 'yellow':(1.82,-.894), 'red':(1.014,-.558)}
PX_M = 1200
FOOT_MARKS = {
    'blue':[(.036,.244,.116,.093),(.163,-.332,.097,.074)],
    'red':[(.088,-.349,.106,.058)],
    'yellow':[(.066,.103,.085,.114)]}
# (field, side 0=foot,1=head,2=south,3=north, fraction, length)
FLAKES = {
   'blue':[(0,2,.52,.25),(1,2,.38,.22),(0,0,.61,.072),(3,3,.20,.143),
           (2,0,.77,.092),(3,2,.71,.112),(0,1,.27,.121)],
   'yellow':[(1,2,.15,.141),(0,2,.42,.244),(3,3,.55,.167),(2,1,.27,.087)],
   'red':[(0,2,.47,.203),(0,3,.80,.151),(1,3,.12,.17),(2,0,.68,.182)]}
N_SOIL = {'blue':392,'red':280,'yellow':235}
N_SCARS = {'blue':68,'red':42,'yellow':51}
N_SCORE = {'blue':86,'red':50,'yellow':47}
N_DENTS = {'blue':145,'red':110,'yellow':96}

# Shop dimensions, measured in the coordinate system of each door.
STILE_NICKS = [(1,.028,.032,.0036),(-1,.12,.037,.0022),
               (1,1.04,.023,.0014),(-1,1.96,.042,.0015)]
# Through-chips in the outer stiles. Side, distance from foot, half-
# length of bite, and depth in metres. Keep the four grip stations and
# hardware clear. Wear through the overhang, never the bearing line.
EDGE_LOSS={
    'blue':((-1,.063,.035,.0063),(-1,.342,.022,.0027),(-1,.856,.019,.0033),
            (-1,1.273,.024,.0047),(-1,1.644,.039,.0034),(-1,1.923,.059,.0059),
            (1,.116,.051,.0065),(1,.421,.023,.003),(1,.782,.068,.0057),
            (1,.952,.014,.0035),(1,1.376,.036,.0043),(1,1.715,.051,.0056),
            (1,1.811,.012,.0027),(1,1.964,.024,.0046)),
    'red':((-1,.045,.033,.0055),(-1,.379,.016,.0036),(-1,.997,.039,.0037),
           (-1,1.692,.033,.0028),(1,.723,.031,.0026),(1,1.421,.061,.0041)),
    'yellow':((1,.025,.019,.0048),(1,.136,.038,.0057),(1,.824,.042,.0063),
              (1,1.533,.032,.0052),(1,1.793,.043,.0041),(-1,.354,.06,.0046))}
MORTISE=(-1.142,-.992,.006,.034)
# Contact radii in metres. Olives, vase and tomatoes have their own
# recessed flats at TOP - .006 instead of the full-height packing.
DISH_FOOT = dict(green=.056,teal=.036,roll=.052,loaf=.076,
                 stack=.055,fork=.056,cup1=.033,cup2=.036,plates=.051)
# In degrees about the vertical. The first horse is the hinge line.
HORSE_YAW = (0,-.33,1.13,-.83,-1.19,1.65)
STOOL_LEGS = 4
STOOL_CHIPS = (0,1,3)
BENCH_DOGS = (.567,.663)
# Three tiny punch marks where the packing at CUT is pinned below
# the surface. Measured up from the foot, then across from the centre.
BRADS = ((.7321,-.0497),(.821,-.0489),(.8501,-.1573))
GLAZE_NICK = (2.376,.02453)   # azimuth & height of a bruise at the collar
SCREW_IDS = {
    'brass': (1,2,26), 'mortise': (3,4), 'porcelain': (12,13),
    'blue_hinge': ((5,6,11),(7,8,21),(9,10,23)),
    'red_strap': ((14,15,16),(17,18,19)), 'slide': (20,22,24,25)}

COLL = None
MATS = {}

def obj(name, data=None, parent=None, loc=(0,0,0)):
    o = bpy.data.objects.new(ID+'_'+name,data)
    COLL.objects.link(o)
    o.parent=parent
    o.location=loc
    if not data: o.empty_display_size=.06
    return o

def bevel(o,b,n=2):
    if b:
        m=o.modifiers.new('Broken arris','BEVEL')
        m.width=b
        m.segments=n
        m.limit_method='ANGLE'
        m.angle_limit=.50
        m.harden_normals=True
        m=o.modifiers.new('Planed flats','WEIGHTED_NORMAL')
        m.keep_sharp=True
    return o

def rgb(s):
    return tuple(((int(s[j:j+2],16)/255+.055)/1.055)**2.4 for j in (0,2,4))+(1.,)

def material(name,color,rough=.6,metal=0):
    m=bpy.data.materials.new(ID+'_'+name)
    MATS[name]=m
    m.use_nodes=True
    m.diffuse_color=rgb(color)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return m

# -------------------------- memories of use ---------------------------------
# Paint is local to the leaf. R is stress under the top coat, G carries
# dirt (and UV fading below neutral), B scores. These are guides, not
# colour maps. The filmed edge of a chip is decided by wood and paint
# structure in the shader. Only these small packed maps travel to the farm.

def guide(k):
    seed=SEED+LEAVES.index(k)*67
    rg=random.Random(seed)
    rand=np.random.default_rng(seed)
    nx,ny=round(L*PX_M),round(W*PX_M)
    u=(np.arange(nx,dtype=np.float32)[None,:]+.5)/PX_M
    v=(np.arange(ny,dtype=np.float32)[:,None]+.5)/PX_M-W*.5
    def cloud(scale,r=1):
        # Bilinear interpolation of a very sparse field. The high
        # frequencies come from the individual chips and Cycles.
        m,n=round(L/scale)+2,round(W/scale*r)+2
        a=rand.standard_normal((n,m),dtype=np.float32)
        us=u.ravel()/scale
        vs=(v.ravel()+W*.5)/scale*r
        i,j=us.astype(np.int32),vs.astype(np.int32)
        a=a[:,i]+(us-i.astype(np.float32))*(a[:,i+1]-a[:,i])
        return a[j]+(vs-j.astype(np.float32))[:,None]*(a[j+1]-a[j])
    stress=.101+.061*cloud(.056)+.066*cloud(.018,1.4)+.044*cloud(.006,1.8)
    grime=.408+.047*cloud(.12)+.032*cloud(.047,2)
    scar=np.zeros_like(grime)
    def smooth(d,r):
        return np.maximum(0,1-d/r)**2
    def mark(layer,x,y,a,b,p,turn=0.,power=1.5):
        a=max(a,.00085); b=max(b,.00085)
        c,s=cos(turn),sin(turn)
        h,w=abs(a*c)+abs(b*s),abs(a*s)+abs(b*c)
        i,j=max(0,int((x-h)*PX_M)),min(nx,1+int((x+h)*PX_M))
        r,t=max(0,int((y-w+W/2)*PX_M)),min(ny,1+int((y+w+W/2)*PX_M))
        if i>=j or r>=t:return
        xx=u[:,i:j]-x; yy=v[r:t]-y
        d=((xx*c+yy*s)/a)**2+((yy*c-xx*s)/b)**2
        layer[r:t,i:j]+=p*np.maximum(0,1-d)**power
    def score(x,y,a,r,p,bend=0):
        # A point dragging over the finish chatters and lifts at the end.
        for j in range(6):
            q=(j-2.5)/3
            mark(scar,x+q*a*cos(r),y+q*a*sin(r)+q*q*bend,
                 a*.236,rg.uniform(.0008,.0021),p*rg.uniform(.49,1),r+q*bend/max(.001,a),.5)
    side=W/2-np.abs(v)
    end=np.minimum(u,L-u)
    outer=np.minimum(side,end)
    stress+=.236*smooth(outer,.036)+.295*smooth(outer,.005)
    stress+=.154*smooth(u,.35)+.071*smooth(side,.083)
    grime+=.11*smooth(outer,.039)+.22*smooth(u,.25)+.09*smooth(side,.057)
    stile=-PANELS[k][0][2]
    seam=np.abs(np.abs(v)-stile)
    stress+=.176*smooth(seam,.014)
    # The exposed end of each rail swells and opens where it is tenoned
    # into the stile. Narrow, branching black fissures run along the grain.
    for x in (0.,PANELS[k][0][0],PANELS[k][0][1],PANELS[k][2][0],PANELS[k][2][1],L):
        for sign in LEGS:
            y=sign*stile
            mark(grime,x,y,.042,.018,.198)
            mark(stress,x,y,.054,.017,.19)
            offset=rg.uniform(-.008,.008)
            for a in range(4):
                score(x+offset+a*.013,y+sign*(.0006*a+.00052*a*a),
                   .013,.06*sign,rg.uniform(.303,.567))
    # Old high-water line. Uneven staining follows the fibres.
    line=.048+(.012*cloud(.14,1.6))
    grime+=.107*smooth(np.abs(u-line),.029)
    grime+=.126*smooth(u,.121)+.099*smooth(u,.015)
    for j in range(43):
        y=rg.uniform(-W*.5,W*.5)
        mark(grime,rg.uniform(.005,.072),y,rg.uniform(.038,.145),
             rg.uniform(.001,.019),rg.uniform(-.18,.124),rg.uniform(-.05,.05))
    grime+=.328*smooth(seam,.0035)+.089*smooth(seam,.017)
    for idx,(a,b,c,d,h,w) in enumerate(PANELS[k]):
        i,j=max(0,round((a-.04)*PX_M)),min(nx,round((b+.04)*PX_M))
        r,t=max(0,round((W*.5+c-.04)*PX_M)),min(ny,round((W*.5+d+.04)*PX_M))
        rect=(slice(r,t),slice(i,j))
        offset=np.minimum(np.minimum(u[:,i:j]-a,b-u[:,i:j]),
                          np.minimum(v[r:t,:]-c,d-v[r:t,:]))
        stress[rect]+=.218*smooth(abs(offset),.014)+.126*smooth(abs(offset-w),.0085)
        # There is a narrow black line where water sat at the bottom
        # of the housing. Lighter raised ridges beyond, kept clean by hands.
        grime[rect]+=.35*smooth(abs(offset-.495*w),.32*w)+.108*smooth(abs(offset),.011)
        grime[rect]+=.146*smooth(abs(offset-.925*w),.16*w)
        mark(grime,a+.244*w,(c+d)/2,.29*w,(d-c)*.67,-.298)
        mark(grime,a+.483*w,(c+d)/2,.104*w,(d-c)*.60,.186)
        mark(stress,a+.301*w,(c+d)/2,.18*w,(d-c)*.56,.13)
        for j in range(8):
            x=rg.choice((a,b));y=rg.choice((c,d))
            mark(stress,x+rg.uniform(-.018,.018),y+rg.uniform(-.014,.014),
                 rg.uniform(.005,.032),rg.uniform(.003,.013),rg.uniform(.07,.32))
    for i,e,s,l in FLAKES[k]:
        a,b,c,d,_,w=PANELS[k][i]
        if e<2:
            x=(a,b)[e];y=c+s*(d-c);t=pi/2
        else:
            x=a+s*(b-a);y=(c,d)[e-2];t=0
        mark(stress,x,y,l*.66,.017,.28,t,.72)
        for z in range(24):
            off=rg.gauss(0,l*.26)
            mark(stress,x+off*cos(t)+rg.gauss(0,.004),y+off*sin(t)+rg.gauss(0,.004),
                 rg.uniform(.004,.023),rg.uniform(.001,.006),rg.uniform(.07,.31),t)
    for x,y,a,b in FOOT_MARKS[k]:
        mark(stress,x,y,a,b,.267,rg.uniform(-.7,.7),.59)
        for z in range(8):
            rx=x+rg.gauss(0,.47*a);ry=y+rg.gauss(0,.47*b)
            th=pi/2 if abs(ry)<stile else 0
            mark(stress,rx,ry,.049,.017,rg.uniform(.11,.26),th+rg.gauss(.02,.25))
            mark(grime,rx,ry,.037,.011,rg.uniform(-.09,.14),th+rg.gauss(0,.29))
        for j in range(86):
            mark(stress,x+rg.gauss(0,a*.55),y+rg.gauss(0,b*.47),
                 rg.uniform(.009,.043),rg.uniform(.001,.007),rg.uniform(.091,.248),rg.gauss(0,.1)+(pi*.5 if abs(y)<stile else 0))
    # Old rectangular backplate impressions, screw holes and narrow rust tails
    if k!='yellow':
        a,b,z=B.BLUE_KNOB if k=='blue' else B.RED_KNOB
        x=-a; y=b
        mark(grime,x,y,.223,.084,.265)
        mark(stress,x,y,.22,.083,.145)
        mark(stress,x+.009,y,.087,.063,.26)
        if k=='blue':
            # A dry hand rubbed the shoulder of the stile. Shorter
            # breaks either side of the latch soften the vertical scar.
            mark(stress,x+.015,stile,.075,.023,-.132)
            mark(stress,x-.087,stile,.028,.014,-.106)
            mark(grime,x+.012,stile+.006,.054,.023,-.068)
        x+=-.037 if k=='blue' else .064
        y+=.005 if k=='blue' else -.002
        e=np.maximum(np.abs(u-x)-.098,np.abs(v-y)-.027)
        grime+=smooth(np.abs(e),.005)*.17+.064*(e<0)
        stress+=smooth(np.abs(e),.009)*.12
        for sign in LEGS:
            px=x+sign*.088
            mark(scar,px,y,.0032,.003,.99,power=.45)
            mark(grime,px,y,.012,.006,.22)
            mark(grime,px-.023,y,.047,.002,.17)
            mark(grime,px-.047,y+.001,.067,.005,.12)
            mark(grime,px-.102,y+.002,.043,.002,.165)
        for j in range(42):
            mark(stress,x+rg.gauss(0,.085),y+rg.gauss(0,.034),
                 rg.uniform(.006,.023),rg.uniform(.001,.005),.19,rg.gauss(0,.27))
    else:
        mark(grime,.91,.356,.13,.085,.285)
    if k=='red':
        grime-=np.clip((u-1.16)/.59,0,1)*.156
        mark(grime,1.65,0,.275,.41,-.091)
    # Corrosion prints and runoff from the iron straps
    for u0 in (STRAPS if k=='red' else HINGES if k=='blue' else ()):
        sign=1 if k=='red' else -1
        mark(grime,u0,sign*.394,.062,.031,.22)
        mark(stress,u0,sign*.394,.077,.029,.123)
        for j in range(5):
            mark(grime,u0-.063,sign*rg.uniform(.354,.393),.158,
                 rg.uniform(.001,.005),rg.uniform(.062,.183),rg.uniform(-.018,.018))
    # Salt and rain descend the stiles in a few broken runs
    for j in range(33):
        x=rg.uniform(.1,1.9)
        y=rg.choice(LEGS)*rg.uniform(stile,W*.5)
        a=rg.uniform(.04,.28)
        mark(grime,x,y,a,rg.uniform(.0015,.01),rg.uniform(-.105,.119),rg.gauss(0,.008))
    # Blunt knocks in clusters, especially low on the kick rail
    for j in range(N_SCARS[k]):
        x=rg.random()**2*L;y=rg.uniform(-W*.5,W*.5)
        a=rg.uniform(.002,.014);b=rg.uniform(.002,.009)
        mark(stress,x,y,a,b,rg.uniform(.23,.57),rg.gauss(0,.2),.98)
        for l in range(rg.randint(3,10)):
            mark(stress,x+rg.gauss(0,a*.89),y+rg.gauss(0,b*.76),a*rg.random(),
                 b*rg.uniform(.13,.66),rg.uniform(.081,.4),rg.gauss(0,.57))
    for j in range(N_DENTS[k]):
        x=rg.random()*L;y=rg.uniform(-W*.5,W*.5)
        mark(scar,x,y,rg.uniform(.001,.003),rg.uniform(.0008,.0027),rg.uniform(.18,.806))
        mark(grime,x,y,.006,.0038,.106)
    for j in range(N_SCORE[k]):
        score(rg.random()*L,rg.uniform(-W*.5,W*.5),rg.uniform(.006,.081),
              rg.choice((0,0,0,pi*.5))+rg.gauss(0,.27),rg.uniform(.125,.51),rg.gauss(0,.001))
    if k=='blue':
        # One cross-grain graze, like the photographed reclaimed blue door.
        for j in range(22):
            t=rg.uniform(-.261,.145)
            mark(stress,1.542+t*.12,t,.005,.014,rg.uniform(.13,.42),-.09)
        for j in range(4):
            score(.51,-.27+j*.0024,.044+j*.0018,.13,.28)
        # The high part of the central bar has been rubbed under a palm.
        mark(grime,.567,-.005,.282,.035,-.114)
        mark(stress,.578,-.009,.267,.041,.284)
        for j in range(36):
            mark(stress,.571+rg.gauss(0,.107),rg.gauss(-.009,.012),
                 rg.uniform(.012,.063),rg.uniform(.001,.008),rg.uniform(.082,.161),
                 rg.gauss(0,.074),.73)
        # The flaked edge of the continuous scrape shows an earlier,
        # much lighter coat. An interrupted line with a few wider nicks.
        for j in range(17):
            d=rg.uniform(.089,.273)
            mark(stress,1.53+.147*d+rg.gauss(0,.004),d,rg.uniform(.003,.012),
                 rg.uniform(.006,.019),rg.uniform(.15,.37),rg.uniform(-.5,.42))
        # The small oval shadows of a knocker and striker removed long
        # before the lock was changed. No hardware left proud of the leaf.
        for x,rx,ry,holes in ((1.381,.036,.025,(-.024,.023)),(1.263,.019,.016,(0.,))):
            mark(grime,x,.0009,rx*1.32,ry*1.25,.217)
            mark(grime,x,.0009,rx,ry,-.206,power=.4)
            for j in range(54):
                a=2*pi*j/54
                dx=rx*cos(a);dy=ry*sin(a)
                mark(grime,x+dx,dy,.004,.004,rg.uniform(.042,.132))
                if j%5==2:mark(stress,x+dx,dy,.004,.0028,rg.uniform(.084,.253))
            for offset in holes:
                mark(grime,x+offset-.013,.0009,.027,.003,.186)
                mark(scar,x+offset,.0009,.0021,.00186,1.,power=.37)
        # Ash pegs through the tenons have taken the paint differently
        # from the wood around them. Only two close to the foot show much.
        for u0,v0 in ((.079,.325),(.159,.324),(.082,-.33),(.163,-.329)):
            mark(grime,u0,v0,.014,.010,.188)
            mark(stress,u0,v0,.0045,.0049,.322,power=.32)
            for j in range(5):
                mark(scar,u0+.0048*cos(j),v0+.0045*sin(j),.0016,.0018,.314,power=.5)
    # Paint has opened where the short grain of an end rail meets
    # a long stile. Keep the line broken and the deposits in the joint.
    joints=random.Random(seed+512)
    q=PANELS[k]
    for x0,x1 in ((0,q[0][0]),(q[0][1],q[2][0]),(q[2][1],L)):
        for sign in LEGS:
            y=sign*stile
            ix=x0+.0008
            while ix<x1:
                run=joints.uniform(.006,.032)
                centre=ix+joints.uniform(.32,.70)*run
                offset=joints.gauss(0,.000227)
                mark(scar,centre,y+offset,run*.8,.00113,joints.uniform(.26,.58),
                     joints.uniform(-.019,.019),.65)
                if joints.random()<.48:
                    mark(grime,ix,y+offset,run,.0021,.21)
                    mark(stress,ix,y+offset,.0063,.0037,.203,power=.612)
                ix+=run*joints.uniform(.74,1.53)
    # A few small checks in the red lock rail, near the panel shoulder
    # seen behind the tray when it is put down.
    if k=='red':
        for x in (1.292,1.301,1.406):
            for j in range(7):
                shift=.004*j
                mark(scar,x+.00025*j,-stile+shift,.0011,.0046,(7-j)*.089,-.093)
                mark(grime,x+.00025*j,-stile+shift,.0027,.006,(7-j)*.019)
    dust=random.Random(seed+2)
    for j in range(246):
        x=.118*dust.random()**2
        y=dust.uniform(-.4,.4)
        mark(grime,x,y,dust.uniform(.001,.008),dust.uniform(.001,.004),dust.uniform(.082,.5))
    # Water crept into the horizontal rebates when the door was still
    # hanging. The convex ridge took most of the rubbing from a rag.
    # Small interrupted scuffs follow this ridge on each mitred segment.
    patina=random.Random(seed+211)
    for a,b,c,d,h,w in PANELS[k]:
        for xx,yy,angle,run in [(a,c,0,b-a),(a,d,0,b-a),
                                (a,c,pi*.5,d-c),(b,c,pi*.5,d-c)]:
            vertical=angle==0
            sunken=xx==a and not vertical
            sign=1 if (yy==c if vertical else xx==a) else -1
            unit=cos(angle),sin(angle)
            def place(layer,t,off,long,short,amount,power=1):
                off*=sign
                mark(layer,xx+unit[0]*t+unit[1]*off,yy+unit[1]*t+unit[0]*off,
                     long,short,amount,angle,power)
            for f in range(int(run*21)+1):
                t=patina.uniform(.004,run-.004)
                length=patina.uniform(.006,.077)
                place(grime,t,w*.565,length,.0037,patina.uniform(.02,.16))
                if patina.random()<(.68 if sunken else .29):
                    place(stress,t,w*.138,length,.0022,patina.uniform(.192,.352),.89)
                    for j in range(5):
                        place(stress,t+patina.gauss(0,length*.41),w*.144+patina.gauss(0,.0013),
                              patina.uniform(.002,.013),.0017,.134)
                if patina.random()<.29:
                    place(scar,t,w*.79,length*.58,.0014,patina.uniform(.13,.34))
            if sunken:
                for j in range(36):
                    t=patina.uniform(.004,run-.004)
                    place(grime,t,w*.555+patina.gauss(0,.0029),
                          patina.uniform(.001,.005),.00187,patina.uniform(.1,.43))
    # Pinpricks, brush hairs and flyspecks. Most of the embedded soil
    # is below the lock, kicked up from the ground when the door swung.
    for j in range(N_SOIL[k]):
        x=patina.random()**2*L
        y=patina.uniform(-.4,.4)
        stain=patina.uniform(.156,.428)
        r=patina.uniform(.00086,.00226)
        mark(grime,x,y,r*3.1,r*2.8,.093)
        mark(scar,x,y,r*1.28,r,stain,patina.gauss(0,.34),.59)
        if j%4==0:
            for _ in range(5):
                mark(grime,x+patina.gauss(0,.0045),y+patina.gauss(0,.0038),
                     r*1.67,r,stain*patina.uniform(.51,.91))
    if k=='blue' and B.STATE=='D':
        for (x,y),r in zip(BRADS,(.76,.91,.83)):
            # A nail set on the brad bruised the old blue paint into a
            # little cup. One fleck exposes the fresh wood underneath.
            mark(grime,x,y,.0048,.0042,.138)
            mark(stress,x+.00098,y-.0008,.002,.0012,.306)
            mark(scar,x,y,.00185*r,.00183*r,.65,power=.52)
            mark(scar,x,y,.00108*r,.00102*r,.87,power=.33)
    # Abrasion runs across the top of the broad stiles and comes down
    # through the paint at the outer edge. A lost chip and its lighter
    # perimeter share the same centre as the cut in the cross-section.
    rnd=random.Random(seed+1841)
    def rub(x,y,length,width,pressure,angle=0):
        """A worn patch shreds along the old paint. Thin scratches extend
        beyond the body of each rub, where the blade only grazed it."""
        mark(stress,x,y,length,width,pressure*.58,angle,.87)
        mark(grime,x,y,length*1.34,width*1.08,pressure*.26,angle,1.2)
        for _ in range(18):
            a=rnd.gauss(0,.42)*length
            b=rnd.gauss(0,.48)*width
            X=x+a*cos(angle)-b*sin(angle)
            Y=y+b*cos(angle)+a*sin(angle)
            h=length*rnd.uniform(.135,.72)
            r=width*rnd.uniform(.053,.36)
            mark(stress,X,Y,h,r,rnd.uniform(.17,.61)*pressure,
                 angle+rnd.gauss(0,.043),.74)
            mark(grime,X,Y,h*1.05,r*1.1,rnd.uniform(-.107,.12),angle)
        for _ in range(5):
            a=rnd.gauss(0,.66)*length
            b=rnd.gauss(0,.55)*width
            X=x+a*cos(angle)-b*sin(angle)
            Y=y+b*cos(angle)+a*sin(angle)
            score(X,Y,.007+length*rnd.uniform(.33,1),angle+rnd.gauss(0,.043),
                  rnd.uniform(.13,.48),rnd.uniform(-.001,.001))
    for sign,x,span,loss in EDGE_LOSS[k]:
        y=sign*(.4-loss*.91)
        rub(x,y,span*1.61,.011+loss*1.86,.415 if k!='red' else .317)
        mark(grime,x,y,span,.013,.083,power=.92)
        mark(stress,x,y,span*.85,.005+loss,.155,power=.58)
        mark(scar,x,y,span*.54,.0014,.516,rnd.uniform(-.156,.156),.74)
        for t in range(3):
            mark(grime,x-.037,sign*(.4-.014*rnd.random()),rnd.uniform(.055,.13),
                 rnd.uniform(.001,.004),.143)
    # Fields are mostly sound. A few brushes against a wall and
    # windblown grit have taken the colour back in longer streaks.
    if k=='blue':
        # From the same dragging blow that scored the upper panels.
        for x,y,dx,dy,pressure in [
                 (1.559,.188,.013,.036,.44),(1.54,.065,.008,.012,.36),
                 (1.522,-.119,.007,.011,.22),(1.526,-.148,.007,.017,.246),
                 (1.707,-.337,.073,.036,.331),(1.30,-.36,.051,.017,.28),
                 (1.064,-.337,.189,.049,.31),(.919,-.35,.089,.029,.243),
                 (.757,-.157,.085,.013,.245),(.474,.226,.097,.017,.318),
                 (.309,.134,.052,.009,.31),(.326,-.18,.067,.033,.337),
                 (.276,.318,.184,.023,.351),(.758,.364,.157,.028,.323),
                 (1.412,.338,.173,.043,.265),(1.476,.35,.051,.014,.24),
                 (1.686,.368,.142,.02,.32),(1.888,.324,.125,.019,.334)]:
            rub(x,y,dx,dy,pressure)
        rub(.176,-.197,.053,.023,.34,pi/2)
        rub(.896,-.149,.144,.021,.302,pi/2)
        rub(1.006,.228,.063,.021,.39,pi/2)
        # A handprint does not last. A lifetime of hands does. There
        # is a sweep below the knob and a smaller one above the latch.
        mark(grime,1.093,.354,.204,.074,.183)
        mark(grime,1.055,.352,.105,.041,.15)
        rub(1.062,.31,.111,.0225,.395)
        rub(1.18,.373,.071,.019,.346)
        rub(.988,.34,.084,.025,.41)
        for _ in range(17):
            x=.934+rnd.random()*.14
            score(x,.321+rnd.random()*.048,rnd.uniform(.003,.015),
                  rnd.gauss(.26,.5),rnd.uniform(.25,.54),.0008)
        # The footprint of a smaller, older plate is still legible in
        # the bare patch. Rain dragged black residues from the fixings.
        for sign in LEGS:
            px=1.063+sign*.088
            mark(grime,px-.056,.349,.142,.0042,.182)
            mark(grime,px-.122,.350,.19,.011,.146)
            mark(scar,px,.349,.0038,.0031,.94,power=.53)
            mark(grime,1.065,.349+sign*.027,.117,.0022,.24)
        # One screw and two iron pins removed from the central muntin.
        # Protected lighter paint, then a rough, rusty print outside it.
        for x,rx,ry,pins in ((1.381,.036,.025,(-.024,.023)),(1.263,.019,.016,(0.,))):
            mark(grime,x,.001,rx,ry,-.166,power=.54)
            for j in range(90):
                t=j*2*pi/90
                px=x+rx*cos(t)+rnd.uniform(-.002,.002)
                py=.001+ry*sin(t)+rnd.uniform(-.002,.002)
                mark(grime,px,py,.005,.003,rnd.uniform(.015,.127)*(.59+.45*cos(2.1*t)))
                if j%4==1: mark(scar,px,py,.004,.002,.122)
                if 1.3<t<1.67 or 3.7<t<4.2:
                    mark(stress,px,py,.003,.005,.126)
            for off in pins:
                mark(grime,x+off-.026,0,.073,.0044,.276)
                mark(scar,x+off,.0009,.00365,.003,1.,power=.62)
                mark(stress,x+off,.0009,.0075,.005,.512,power=.79)
        # Old scribe marks tucked onto the hinge stile. No lettering.
        for j,h in enumerate((.985,1.026,1.114,1.165,1.186,1.308,1.342)):
            r=rnd.uniform(-.16,.087)
            size=rnd.uniform(.009,.023)
            score(h,-.398+size,size,pi/2+r,rnd.uniform(.45,.89))
            if j in (2,6):
                score(h+.0027,-.39,.011,pi/2+r*.6,.56)
        # More moisture was taken up at the bottom than at the head.
        grime+=.244*smooth(u,1.63)+.082*smooth(u,.375)
        grime-=.096*smooth(L-u,.55)
    if k=='red':
        rub(.594,-.362,.091,.029,.309)
        rub(1.62,.373,.116,.019,.266)
        rub(1.392,-.186,.095,.021,.31,pi/2)
        rub(1.416,.218,.061,.018,.32,pi/2)
        # Dark runoff under the two extreme points of each iron strap.
        for x in STRAPS:
            for y in (.215,.35,.381):
                mark(grime,x-.044,y,.077,.015,.15)
                mark(grime,x-.081,y,.132,.003,.167,-.002,.76)
                mark(grime,x-.037,y-.003,.046,.003,.188)
                mark(stress,x,y,.031,.033,.19)
    if k=='yellow':
        for x,y,l,w in [
                (.282,.37,.143,.022),(.45,.279,.134,.018),(.611,.164,.132,.022),
                (.762,.246,.126,.012),(.593,-.121,.148,.019),(.916,.35,.206,.022),
                (1.454,-.079,.139,.027),(1.83,.334,.143,.026),(1.626,.182,.164,.011)]:
            rub(x,y,l,w,.438)
        rub(.144,.072,.214,.047,.46,pi/2)
        rub(.94,-.212,.117,.039,.452,pi/2)
        rub(1.859,-.052,.154,.026,.395,pi/2)
        grime+=.055*cloud(.067,4)
        # Parallel breaks in the yellow oil paint near the top and
        # foot, with a narrow drybrush trail beside each. Beneath the
        # crockery the first coat clings in longer strips of colour.
        deep=random.Random(8521)
        for x,y,length in ((.411,.155,.294),(.683,.217,.383),
               (.492,.267,.221),(.745,.334,.263),(1.376,.177,.417),
               (.073,.373,.153),(1.658,.355,.415),(1.510,-.173,.298)):
            for i in range(22):
                pos=x+deep.gauss(0.,length*.228)
                yy=y+deep.gauss(0.,.008)
                size=deep.uniform(.011,length*.53)
                w=deep.uniform(.00088,.00375)
                a=deep.gauss(0,.018)
                mark(grime,pos,yy,size,w*2.3,deep.uniform(.044,.18),a,.73)
                mark(stress,pos,yy,size,w,deep.uniform(.052,.274),a,.6)
                if i%3==0:
                    mark(scar,pos,yy+.0018,size*.692,w*.76,deep.uniform(.08,.46),a,.6)
            mark(grime,x,y,length*.488,.027,.131)
        for j in range(9):
            x=deep.uniform(.128,1.77)
            y=deep.uniform(.067,.359)
            angle=deep.uniform(-1.32,1.51)
            for l in range(deep.randint(2,5)):
                score(x+.0026*l,y-.0012*l,deep.uniform(.022,.082),angle,
                      deep.uniform(.12,.42),deep.uniform(-.002,.002))
    # The stiles have split at three of the pegged tenons. Water has
    # entered the checks. Longer at the foot, with a little lateral wander.
    details=random.Random(1612+seed)
    def check(x,y,length,width,magnitude,tilt):
        count=max(6,int(abs(length)/.004))
        step=length/count
        drift=0.
        for j in range(count):
            weight=1.-j/count
            drift=drift*.73+details.uniform(-.064,.064)
            v1=y+step*(tilt+drift)
            q=width*(.3+.7*weight)*details.uniform(.63,1.5)
            mark(scar,x+.5*step,(y+v1)/2,abs(step)*.856,q,
                 magnitude*weight**.39,tilt+drift,.52)
            mark(grime,x,y,abs(step)*1.2,q*3,.086*weight,tilt+drift,.74)
            if details.random()<.24:
                mark(stress,x,y,abs(step)*1.59,q*1.45,.146*weight,tilt+drift)
            x+=step
            y=v1
    for x,y,d,m in ((.005,stile+.007,.209,.98),(.005,-stile-.016,.156,.98),
                    (.005,-stile-.021,.064,.811),
                    (2.,-stile-.003,-.198,.876),(.88,stile+.005,.091,.69)):
        check(x,y,d,.00162,m,details.gauss(0,.014))
    # Exposed pitch knots stain through light oil paint. Grain lines
    # pinch and bend on either side. Several remain under the paint.
    knots={
        'yellow':[(.427,.141,.033,.013),(.358,-.196,.029,.011),(.678,.366,.025,.009),
                  (1.386,-.172,.041,.017),(1.274,.186,.029,.014),(1.651,.365,.021,.016)],
        'blue':[(1.281,-.178,.018,.009),(.372,.369,.031,.011),(.732,.145,.018,.008)],
        'red':[(1.615,.088,.022,.010),(.59,-.184,.016,.008)]}
    for x,y,a,b in knots[k]:
        amp={'blue':.385,'red':.225,'yellow':.884}[k]
        mark(grime,x,y,a*1.4,b*1.3,.49*amp,.12,.55)
        mark(stress,x,y,a*.65,b*.59,.174*amp,.06,.75)
        mark(scar,x,y,a*.49,b*.33,.44*amp,.06,.91)
        for side in LEGS:
            for i in range(4):
                radius=b*(1.+.266*i)
                A=amp*details.uniform(.079,.21)
                for j in range(-14,15):
                    f=j/8
                    t=(1+f*f)**-.74
                    mark(grime,x+f*a*1.94,y+side*(radius*t+.36*i*b),a*.182,
                         .00158,A*t,side*-1.47*b*f*t/a,.87)
        check(x,y,-a*2.84,.00137,.6*amp,-.055)
    # The fine open joint between the mitred ends admits a small
    # amount of rain. Paint bridges almost all of it except down in
    # the two bottom corners. Traces of old water run down the rail.
    runs=random.Random(876+seed)
    for i,(a,b,lo,hi,d,w) in enumerate(PANELS[k]):
        for sign,y in ((1,lo),(-1,hi)):
            for j in range(18):
                t=j/18
                px,py=a+t*w,y+sign*t*w
                mark(grime,px,py,.0038,.0031,runs.uniform(.027,.203))
                mark(scar,px,py,.0033,.00108,runs.uniform(.15,.49),sign*.785)
            for j in range(4):
                z=y+sign*runs.uniform(.002,.025)
                mark(grime,a-.019,z,runs.uniform(.014,.057),runs.uniform(.0015,.0041),
                     runs.uniform(.088,.273),runs.uniform(-.054,.073))
                mark(stress,a,z,.0036,.0053,.196)
        for j in range(14 if k=='red' and i==2 else 6):
            y=runs.uniform(lo+w*.5,hi-w*.5)
            x=a+w*runs.uniform(.207,.41)
            l=runs.uniform(.009,.052)
            mark(stress,x,y,.0023,l,runs.uniform(.111,.418))
            mark(grime,x-.001,y,.0014,l,runs.uniform(.021,.189))
    # Some of the high ridges have been brushed almost clean.
    # Do not let the loss on an arris spread over its whole length.
    for i,e,fraction,span in FLAKES[k]:
        x0,x1,y0,y1,d,w=PANELS[k][i]
        if e<2:
            x=(x0,x1)[e]
            y=y0+fraction*(y1-y0)
            ang=pi/2
        else:
            x=x0+fraction*(x1-x0)
            y=(y0,y1)[e-2]
            ang=0
        rub(x,y,span*.56,.013,.223,ang)
        # Spared islands of paint among the bare fibres
        for j in range(16):
            z=rnd.gauss(0,span*.247)
            offset=rnd.gauss(0,.0044)
            mark(stress,x+z*cos(ang)+offset*sin(ang),
                 y+z*sin(ang)+offset*cos(ang),
                 rnd.uniform(.002,.025),rnd.uniform(.001,.004),-.347,ang+rnd.uniform(-.053,.053),.82)
    data=np.empty((ny,nx,4),dtype=np.float32)
    data[:,:,0]=stress;data[:,:,1]=grime;data[:,:,2]=scar;data[:,:,3]=1
    np.clip(data,0,1,out=data)
    im=bpy.data.images.new(ID+'_'+k+'_weather',width=nx,height=ny,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


class Surface:
    """A small node writer. All dimensions in the input geometry are metres."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.P=self.tree.nodes.get('Principled BSDF')
        self.tc=self.node('TexCoord','Local space')
        self.uv=self.tc.outputs['UV']
        self.xyz=self.tc.outputs['Object']
    def node(self,kind,title=''):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.label=title
        if title:
            n.width=max(n.width,min(320,len(title)*7.35))
        return n
    def put(self,s,v):
        if isinstance(v,bpy.types.NodeSocket):self.tree.links.new(v,s)
        else:s.default_value=rgb(v) if isinstance(v,str) else v
    def set(self,name,v):self.put(self.P.inputs[name],v)
    def math(self,op,*values):
        n=self.node('Math')
        n.operation=op
        for i,v in enumerate(values):self.put(n.inputs[i],v)
        return n.outputs[0]
    def add(self,*values):
        z=values[0]
        for x in values[1:]:z=self.math('ADD',z,x)
        return z
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def mad(self,a,b,c):return self.math('MULTIPLY_ADD',a,b,c)
    def vector(self,v,s,q=None):
        n=self.node('VectorMath')
        n.operation='MULTIPLY_ADD' if q is not None else 'MULTIPLY'
        self.put(n.inputs[0],v);self.put(n.inputs[1],s)
        if q is not None:self.put(n.inputs[2],q)
        return n.outputs[0]
    def ramp(self,v,a,b,lo=0.,hi=1.,label=''):
        n=self.node('MapRange',label)
        n.clamp=True
        for i,x in enumerate((v,a,b,lo,hi)):self.put(n.inputs[i],x)
        return n.outputs[0]
    def split(self,v):
        n=self.node('SeparateXYZ')
        self.put(n.inputs[0],v)
        return n.outputs
    def mix(self,f,a,b,mode='MIX',label=''):
        n=self.node('MixRGB',label)
        n.blend_type=mode
        for i,v in enumerate((f,a,b)):self.put(n.inputs[i],v)
        return n.outputs[0]
    def modulate(self,c,f):return self.mix(1,c,f,'MULTIPLY')
    def noise(self,v,scale,detail=3,r=.58,dist=.0):
        n=self.node('TexNoise')
        self.put(n.inputs[0],v)
        self.put(n.inputs['Scale'],scale)
        self.put(n.inputs['Detail'],detail)
        self.put(n.inputs['Roughness'],r)
        self.put(n.inputs['Distortion'],dist)
        return n.outputs[0]
    def picture(self,im,v,repeat=True):
        t=self.node('TexImage',im.name)
        t.image=im
        t.extension='REPEAT' if repeat else 'EXTEND'
        self.put(t.inputs[0],v)
        return t.outputs['Color']
    def bump(self,height,mm,strength=1):
        n=self.node('Bump','Microsurface • %.3f mm'%mm)
        self.put(n.inputs['Height'],height)
        self.put(n.inputs['Distance'],mm*.001)
        self.put(n.inputs['Strength'],strength)
        self.set('Normal',n.outputs['Normal'])

def arrange_shaders():
    """Lay out the shader layers from left to right for paint, brass and timber."""
    heights={'BSDF_PRINCIPLED':700,'TEX_IMAGE':474,'TEX_NOISE':480,
             'TEX_VORONOI':486,'MAPPING':470,'TEX_COORD':300,
             'NEW_GEOMETRY':392,'MAP_RANGE':347,'VECTOR_MATH':388,
             'MATH':226,'SEPARATE_XYZ':173,'ATTRIBUTE':260}
    for material in dict.fromkeys(MATS.values()):
        tree=material.node_tree
        if len(tree.nodes)<=2:continue
        inputs={node:[] for node in tree.nodes}
        for link in tree.links:inputs[link.to_node].append(link.from_node)
        depth={}
        def visit(node,col):
            if col<=depth.get(node,-1):return
            depth[node]=col
            for src in inputs[node]:visit(src,col+1)
        visit(tree.nodes['Material Output'],0)
        cols={}
        for node,level in depth.items():cols.setdefault(level,[]).append(node)
        left=600
        for level,nodes in sorted(cols.items()):
            left-=max(n.width for n in nodes)+123
            sizes=[heights.get(n.type,312) for n in nodes]
            top=sum(sizes)*.5
            for n,h in zip(nodes,sizes):
                n.location=(left,top)
                top-=h
        for n in inputs:
            if n not in depth:n.location=(0,-1060)

def load_scan(name,slot='color'):
    # Private datablocks keep other asset users' colour spaces intact.
    im=bpy.data.images.load(assets.path(name,slot),check_existing=False)
    im.name=ID+'_'+name+'_'+slot
    if slot!='color':im.colorspace_settings.name='Non-Color'
    return im

def sawn_fallback():
    # A null scan switches both sawn and housepaint to procedural grain.
    return None

def scans():
    receipt=Path.home()/'work/supply/DOORS.json'
    timber=None
    if receipt.is_file():
        timber=supplied.take(ID,lambda name:(load_scan(name),load_scan(name,'disp'),
                               assets.info(name).get('size_m') or .50),sawn_fallback)
    return dict(raw=timber,
                latewood=load_scan('oak_veneer_01'),
                end=load_scan('acg_treeend002'),
                dry=load_scan('acg_paint004','disp'),
                coat=load_scan('wood_peeling_paint_weathered'),
                cracks=load_scan('wood_peeling_paint_weathered','rough'))

def housepaint(k,maps):
    m=material(k,SWATCHES[k],.5)
    MATS[k+'_panel']=m
    MATS[k+'_end']=m
    g=Surface(m)
    n=g.node('Attribute','Raised field')
    n.attribute_name='DOORS_field'
    field=n.outputs['Fac']
    n=g.node('Attribute','Shade of the individual board')
    n.attribute_name='DOORS_grade'
    grade=n.outputs['Fac']
    w=g.vector(g.xyz,(-1/L,1/W,1),(0,.5,0))
    stress,grime,score=g.split(g.picture(guide(k),w,False))
    sample=g.vector(g.uv,(1.38,1.38,1))
    flake=g.split(g.picture(maps['coat'],sample))[0]
    cracks=g.picture(maps['cracks'],sample)
    # Old cross-cut edges hold islands of colour between two worn corners,
    # unlike the arris which, when exposed, loses its entire coat.
    x,y,z=g.split(g.xyz)
    edge=g.math('MAXIMUM',g.math('ABSOLUTE',g.add(x,L*.5)),g.add(g.math('ABSOLUTE',y),.6))
    side=g.mul(g.ramp(edge,.977,.994),g.mul(g.ramp(z,.039,.032),g.ramp(z,.0001,.005)))
    chip=g.noise(g.vector(g.uv,(.33,1,1)),13,4,.66)
    # Leave the specks and scratches on the broad painted face.
    # General wear continues round the corner. The narrow edge has
    # its own freckles and slivers in wood UV space.
    score=g.mul(score,g.mad(side,-.997,1.))
    grime=g.add(grime,g.mul(side,g.add(g.mul(grime,-.893),g.mad(chip,.343,.294))))
    amplitude,bias=EDGE_WEAR[k]
    stress=g.add(stress,g.mul(side,g.add(g.mul(stress,-.687),g.mad(chip,amplitude,bias+.19))))
    # Separate drying-brush streaks and craters in the older layer.
    brush=g.noise(g.vector(g.uv,(.055,1,1)),530,3,.60,.09)
    grain=g.noise(g.vector(g.uv,(.10,1,1)),127,4,.5,.17)
    tooth=g.noise(g.uv,975,2,.6)
    erosion=g.noise(g.uv,124,4,.657,.22)
    flecks=g.noise(g.uv,21,4,.66)
    flip=g.node('CombineXYZ','Along each timber')
    a,b,_=g.split(g.uv)
    g.put(flip.inputs[0],b);g.put(flip.inputs[1],a)
    film=g.picture(maps['dry'],flip.outputs[0])
    # The different faces were cut from one log. Read its earlywood
    # through the oil. The denser lines hold the older darker colour.
    rays=g.picture(maps['latewood'],g.vector(flip.outputs[0],(.61,.63,1)))
    rays=g.ramp(rays,.152,.355,label='Flat-sawn figure beneath the brush')
    red=g.ramp(flake,.025,.205)
    fissure=g.ramp(cracks,.796,.918)
    # The difference between a flake and abrasion. After the varnish
    # clouds, the older primer is exposed, then the bare wood.
    mix=g.add(stress,g.mad(erosion,.61,-.305),g.mad(brush,.29,-.145),g.mad(grain,.332,-.166),
              g.mad(red,.25,-.060),g.mad(fissure,.196,-.035),g.mad(film,.241,-.065),g.mul(score,.355))
    # A grazing abrasion takes a shaving along the fibre, rather than
    # stippling every inch of exposed wood. The scan runs with the grain.
    scoured=g.ramp(stress,.16,.53)
    mix=g.add(mix,g.mul(scoured,g.add(g.mad(red,.287,-.052),g.mad(rays,.118,-.051))))
    lift=g.ramp(mix,.523,.558,label='Broken paint')
    # Standing water, fingers and dragged edges wear it right to the grain.
    # Sudden blows often leave intact islands of the paler undercoat.
    wear=g.ramp(stress,.495,.79,label='Long-term abrasion')
    base=g.add(mix,g.mad(chip,.476,-.234),g.mul(wear,.167),g.mul(side,.085))
    bare=g.mul(lift,g.ramp(base,.681,.718,label='Back to wood'))
    polish=g.ramp(mix,.359,.56,label='Chalked paint edge')
    dirt=g.ramp(grime,.382,.88,label='Accumulated grime')
    fade=g.ramp(grime,.394,.12,label='Fading in sunlight')
    c=PALETTE[k]
    pigment=g.mix(g.ramp(flecks,.118,.865),c[0],c[1],label=k.title()+' oil paint')
    pigment=g.mix(g.mul(fade,.437 if k=='blue' else .45),pigment,c[5])
    pigment=g.modulate(pigment,g.add(1.0,grade,g.mul(field,-.243 if k=='red' else -.138),g.mad(grain,.192,-.090),g.mad(film,.341,-.089),
                                g.mad(brush,.281,-.140),g.mad(fissure,-.21,.046),
                                g.mad(erosion,.24,-.12)))
    # Early wood compresses and the ridge beside it catches bristles.
    # Broader splits of bare wood read through a thin remaining coat.
    drygrain=g.add(g.mad(rays,.59 if k=='yellow' else .43,-.24 if k=='yellow' else -.18),
                   g.mad(red,-.163,.053),g.mad(grain,.413,-.201))
    pigment=g.modulate(pigment,g.add(1.,g.mul(drygrain,{'blue':.695,'yellow':1.18,'red':.393}[k])))
    # Chalky abrasion just before the edge of a flake.
    if k=='blue':
        # Traces of a much older, greenish coat around the scraped edge.
        edgecoat=g.ramp(g.add(mix,g.mad(flecks,.36,-.189)),.335,.478)
        pigment=g.mix(g.mul(edgecoat,.572),pigment,'467975',label='Former green gloss')
    # The upper surface of the bottom bevel is where the sun and
    # dried salts first chalked the oil. Its geometry also catches
    # the light now that the door has been turned on its back.
    chalk=g.ramp(grade,.268,.884)
    powder=g.ramp(g.add(g.mul(film,.517),g.mul(flecks,.628),g.mul(grain,.492),
                        g.mul(fissure,.187),g.mul(dirt,-.275)),.388,1.04)
    pigment=g.mix(g.mul(chalk,g.mul(powder, .297 if k=='red' else .182)),
                  pigment,{'red':'E8BA8D','blue':'D0C9AF','yellow':'E8D9B4'}[k],
                  label='Chalk and sediment')
    pigment=g.mix(g.mul(polish,.082),pigment,c[2])
    # Uneven primer with a stain where it wicked water at the
    # boundary of a split. A narrow shadow under the curled top coat.
    lime=g.modulate(c[2],g.add(.278,g.mul(grain,.695),g.mul(erosion,.419),g.mad(flecks,.41,-.205)))
    primer=g.mix(lift,pigment,lime,label='Old lead white')
    if maps['raw']:
        col,_,size=maps['raw']
        wood=g.picture(col,g.vector(flip.outputs[0],(1/size,1/size,1)))
        raw=g.add(g.mul(g.ramp(wood,.077,.275),.89),g.mad(brush,.659,-.324),g.mad(grain,.337,-.001),g.mad(fissure,-.189,.033))
    else:raw=g.mad(grain,1.6,-.3)
    # Only the end faces of the two long stiles expose end grain. Read
    # circular latewood on the crosscut. The foot rail remains long grain.
    n=g.node('Attribute','Crosscut ends')
    n.attribute_name='DOORS_crosscut'
    end=n.outputs['Fac']
    ring=crosscut(g,maps)
    endwood=g.add(g.mul(ring,.706),g.mul(erosion,.428),-.13)
    substrate=g.mix(g.mix(end,raw,endwood),c[3],c[4],label='Timber under paint')
    colour=g.mix(bare,primer,substrate,label='Abraded through')
    lip=g.mul(g.ramp(mix,.50,.544),g.ramp(mix,.628,.542))
    colour=g.modulate(colour,g.add(1.,g.mul(dirt,-.773 if k=='yellow' else -.643),g.mul(score,-.826),
                           g.mad(tooth,.236,-.106),g.mul(lip,-.342)))
    rough=g.add(.574 if k!='yellow' else .612,g.mul(lift,.226),g.mul(dirt,.09),g.mad(film,-.171,.06),
                g.mad(flecks,.42,-.21),g.mad(brush,.32,-.16),g.mad(fissure,.14,-.05))
    height=g.add(g.mad(brush,.212,0),g.mul(grain,.248),g.mul(tooth,.107),g.mul(film,.464),
                 g.mul(fissure,-.189),g.mul(score,-.45),g.mul(lift,-.516),g.mul(bare,-.407),g.mul(lip,.31))
    g.set('Base Color',colour)
    g.set('Roughness',rough)
    g.set('Specular IOR Level',.243 if k=='yellow' else .328)
    g.bump(g.add(height,g.mul(end,g.mul(ring,.29)),g.mul(rays,.128 if k=='red' else .226),g.mul(red,-.108)),.778,.92)

def sawn(maps):
    g=Surface(MATS['Sawn'])
    along=g.vector(g.uv,(1,.071,1))
    grain=g.noise(along,205,4,.63,.16)
    coarse=g.noise(along,47,3,.57,.24)
    speck=g.noise(g.uv,89,3)
    height=g.split(g.node('NewGeometry').outputs[0])[2]
    soil=g.ramp(height,.021,.29,.53,1.01)
    if maps['raw']:
        im,h,span=maps['raw']
        uv=g.vector(g.uv,(1/span,1/span,1))
        scan=g.picture(im,uv)
        value=g.ramp(scan,.038,.33)
        trough=g.picture(h,uv)
        tone=g.add(g.mul(value,.69),g.mad(grain,.39,-.13),g.mul(coarse,.36))
        micro=g.add(g.mul(grain,.34),g.mul(value,.41),g.mul(trough,.47))
    else:
        tone=g.add(g.mul(grain,.52),g.mul(coarse,.58))
        micro=g.add(g.mul(grain,.46),g.mul(coarse,.26))
    n=g.node('Attribute','Stock colour')
    n.attribute_name='DOORS_grade'
    tint=g.mix(tone,'3C3026','AD9070')
    tint=g.modulate(tint,g.add(1.,n.outputs['Fac']))
    c=g.modulate(tint,g.mul(soil,g.mad(speck,.54,.72)))
    # The sharp corners were rubbed pale by repeated handling. Faded
    # grey fibres and tiny flecks of lime are strongest on the exposed end.
    edge=g.node('Attribute','Rounded timber corners')
    edge.attribute_name='DOORS_arris'
    high=g.ramp(speck,.270,.754)
    rub=g.mul(edge.outputs['Fac'],g.mul(high,.668))
    lime=g.ramp(g.add(speck,g.mul(grain,.46),g.mul(coarse,.298)),1.27,1.368)
    # Scattered scabs of old whitewash left on the trestles. There are
    # more of them in the checks than on the burnished flats. Vary the
    # residue across the members, so it breaks up the rhythm of the legs.
    wiped=g.noise(g.uv,8.2,4,.71,.4)
    spot=g.noise(g.uv,137,4,.72)
    salt=g.add(g.mul(wiped,.62),g.mul(spot,.76),g.mul(grain,.34))
    trace=g.ramp(salt,1.055,1.124,label='Remnants of whitewash')
    stain=g.ramp(wiped,.476,.221)
    c=g.modulate(c,g.mad(stain,-.437,1.))
    dust=g.ramp(salt,.931,1.09)
    c=g.mix(g.mul(dust,.17),c,'B5A88E')
    c=g.mix(g.add(rub,g.mul(lime,.68),g.mul(trace,.76)),c,'C3B7A0')
    # A broken stem of the original lime wash on the rougher sawn faces.
    chalk=g.ramp(g.add(g.mul(wiped,.81),g.mul(spot,.41),g.mul(grain,.30)),.941,1.059)
    c=g.mix(chalk,c,'CDBB9F')
    grain_stain=g.ramp(g.add(g.mul(coarse,.39),g.mul(grain,.42),g.mul(wiped,.54)),.696,.932,.982,.61)
    g.set('Base Color',g.modulate(c,grain_stain))
    g.set('Roughness',g.add(g.mad(speck,.43,.52),g.mul(rub,-.29)))
    g.bump(g.add(micro,g.mul(trace,.294),g.mul(spot,.11)),1.2,.82)
    g=Surface(MATS['Repair'])
    cut=g.noise(g.vector(g.uv,(1.,.096,1)),118,4,.67,.136)
    pigment=g.mix(g.ramp(cut,.237,.682),'725638','BFA176')
    g.set('Base Color',pigment)
    g.bump(cut,.639)
    g=Surface(material('Endgrain','8A7458',.71))
    value=crosscut(g,maps)
    pore=g.noise(g.uv,486,2,.64,.12)
    c=g.mix(value,'35251E','AA8858')
    shade=g.node('Attribute','End stain')
    shade.attribute_name='DOORS_grade'
    soot=g.ramp(g.noise(g.uv,26,3,.61),.336,.692,.59,1.09)
    g.set('Base Color',g.modulate(c,g.mul(soot,g.add(.93,g.mul(shade.outputs['Fac'],.714),g.mul(pore,.218)))))
    g.bump(g.add(g.mul(pore,.267),g.mul(value,.816)),.63,.87)

def crosscut(g,maps):
    # Crosscuts use metre UVs measured from the centre of the photographed
    # 50 cm section. Keep every end inside its clear 35 cm inner circle.
    scale=1./.50
    uv=g.vector(g.uv,(scale,scale,1.),(.5,.5,0))
    return g.ramp(g.picture(maps['end'],uv,False),.116,.478)

def hardware_materials():
    """Distinct metal at the shoulder, bright brass on the parts a hand polishes."""
    for name,dark,mid,bright,r in [
         ('Brass','513618','C69346','ECC479',.184),
         ('Antique','171811','54351D','866039',.372),
         ('Fillet','382915','895321','CFA85E',.264),
         ('Black','221F1C','36302A','83725E',.465),
         ('Oxide','351E11','67331E','86492C',.616),
         ('Iron','302F2C','6B6458','C4B6A8',.40)]:
        if name not in MATS:material(name,mid,r,.92)
        g=Surface(MATS[name])
        brass=name in ('Brass','Antique','Fillet')
        cloud=g.noise(g.xyz,71,4,.64,.175)
        fine=g.noise(g.xyz,876,3,.63,.15)
        fleck=g.noise(g.xyz,282,2,.68)
        pit=g.ramp(g.add(g.mul(fleck,.33),g.mul(cloud,.55),g.mul(fine,.36)),.74,.91)
        tarnish=g.ramp(cloud,.57,.76,label='Tarnish')
        col=g.mix(g.ramp(cloud,.294,.65),bright,mid)
        col=g.mix(tarnish,col,dark)
        rough=g.add(r,g.mad(cloud,.298,-.134),g.mad(fine,.21,-.108))
        micro=g.add(g.mul(fine,.23),g.mul(fleck,.18))
        if name in ('Brass','Antique'):
            z=g.split(g.xyz)[2]
            height=g.add(z,-B.BLUE_KNOB[2])
            # Cleaning follows the turned part. The edge of the stem and
            # the recess against the face retain tarnish and a little green.
            if name=='Brass':
                n=g.node('Attribute','Patina between the pressed lobes')
                n.attribute_name='DOORS_grade'
                groove=n.outputs['Fac']
                d=g.mul(groove,g.mad(cloud,.67,.598))
                col=g.mix(d,col,'42311C')
                rough=g.add(rough,g.mul(d,.203))
                belt=g.ramp(g.math('ABSOLUTE',g.add(height,-.0515)),.023,.008)
                rubbed=g.noise(g.vector(g.xyz,(.077,.077,1)),1186,3,.54)
                pit=g.mul(pit,g.mad(belt,-.76,1.))
                col=g.mix(g.mul(belt,.23),col,'E0B55F')
                rough=g.add(rough,g.mad(rubbed,.246,-.113),g.mul(belt,-.052))
                micro=g.add(micro,g.mul(rubbed,.231))
            elif name=='Antique':
                seam=g.mul(g.ramp(height,.008,.0035),g.ramp(height,-.0024,.00052))
                bloom=g.mul(seam,g.ramp(g.add(cloud,g.mul(fleck,.40)),.758,.916))
                pit=g.add(pit,g.mul(bloom,.587))
                col=g.modulate(col,g.mad(seam,-.486,1.))
                pit=g.add(pit,g.mul(seam,g.ramp(cloud,.456,.623,0,.461)))
        if name=='Antique':
            # The upper rim is polished. The flat of the lock has the
            # brown dull bloom of brass repeatedly exposed to the sea.
            blend=g.ramp(g.add(cloud,g.mul(fine,.311)),.568,.768)
            col=g.mix(g.mul(blend,.57),col,'392819')
            rough=g.add(rough,g.mul(blend,.15))
        col=g.mix(pit,col,'354D3F' if brass else '885336')
        g.set('Base Color',g.modulate(col,g.mad(fine,.57,.71)))
        g.set('Metallic',g.mad(pit,-.68,.953 if brass else .77))
        g.set('Roughness',g.add(rough,g.mul(pit,.32)))
        g.bump(g.add(micro,g.mul(pit,-.5)),.124 if brass else .46,.84)
    porcelain_glaze()

def porcelain_glaze():
    """Fired whiteware. Flat white on the crest, amber crackle and
    ingrained dirt mostly down near the ferrule. S8 sees 4 px/mm."""
    g=Surface(MATS['Porcelain'])
    v=g.vector(g.xyz,(1,1,1),tuple(-a for a in B.RED_KNOB))
    z=g.split(v)[2]
    crazed=g.ramp(z,.056,.024)
    n=g.noise(v,61,3)
    flea=g.noise(v,638,3)
    fleck=g.noise(v,341,4)
    # Local distortion of the crack network keeps the traces fine and tapered.
    warp=g.node('TexNoise','Glaze shrinkage')
    g.put(warp.inputs['Vector'],v)
    g.put(warp.inputs['Scale'],176)
    g.put(warp.inputs['Detail'],3)
    net=g.node('TexVoronoi','Stain where the glaze crazed')
    net.voronoi_dimensions='3D'
    net.feature='DISTANCE_TO_EDGE'
    g.put(net.inputs['Scale'],121)
    g.put(net.inputs['Vector'],g.vector(warp.outputs['Color'],(.0022,)*3,v))
    mark=g.mul(g.ramp(net.outputs['Distance'],.021,.001),
               g.ramp(g.add(n,g.mul(crazed,.32),g.mul(fleck,.31)),.76,1.16))
    lip=g.ramp(z,.026,.022)
    speck=g.ramp(g.add(flea,g.mul(crazed,.14)),.818,.928)
    col=g.mix(g.ramp(n,.29,.76),'F6F3EA','EBDFCA')
    col=g.mix(g.mul(lip,.64),col,'8A6447')
    # A shallow conchoidal nick along the ceramic collar. Expose the
    # unglazed, warmer paste and a hairline of dirt.
    angle,h=GLAZE_NICK
    off=(-.01483*cos(angle),-.01483*sin(angle),-h)
    centre=g.vector(v,(1,1,1),off)
    x,y,h=g.split(centre)
    slender=g.node('CombineXYZ','Flake along the turned edge')
    g.put(slender.inputs[0],x)
    g.put(slender.inputs[1],g.mul(y,.89))
    g.put(slender.inputs[2],g.add(g.mul(h,2.31),g.mul(x,-.51)))
    local=slender.outputs[0]
    dist=g.node('VectorMath','Glaze lost at the collar')
    dist.operation='LENGTH'
    g.put(dist.inputs[0],local)
    radius=g.add(dist.outputs['Value'],g.mad(flea,.00474,-.00204),g.mad(fleck,.0024,-.00106))
    chip=g.ramp(radius,.00217,.00195)
    paste=g.ramp(radius,.00189,.00151)
    col=g.mix(g.add(g.mul(mark,.737),speck),col,'694122')
    col=g.mix(chip,col,'745238')
    g.set('Base Color',g.mix(paste,col,g.mix(flea,'E9D7B4','C5A987')))
    g.set('Roughness',g.add(.145,g.mul(fleck,.118),g.mul(mark,.16),g.mul(crazed,.11),g.mul(chip,.468)))
    g.set('IOR',1.52)
    g.set('Coat Weight',g.mad(chip,-.729,.729))
    g.set('Coat Roughness',.058)
    g.bump(g.add(g.mul(mark,-.65),g.mul(flea,.31),g.mul(n,.73),g.mul(chip,-4.21)),.039)
    g.put(g.P.inputs['Coat Normal'],g.P.inputs['Normal'].links[0].from_socket)

def make_materials():
    maps=scans()
    for name in LEAVES:
        housepaint(name,maps)
    for name,c,r,metal in [
            ('Sawn','765E49',.77,0), ('Repair','A08B69',.8,0),
            ('Brass','CD9D42',.224,.93), ('Antique','7B5323',.37,.88),
            ('Black','332F2B',.43,.76), ('Oxide','6E3821',.67,.44),
            ('Iron','635B50',.42,.83), ('Porcelain','F1E8D2',.22,.0),
            ('BottleGreen','4E8A6A',.395,.21), ('Slot','1F1713',.88,0),
            ('Split','4B3426',.91,0), ('Rubber','2F2A24',.71,0), ('Dust','EADABB',.87,0), ('Primer','D6CBAD',.71,0),
            ('Scuff','946E44',.74,0),('OldRed','7F3A29',.63,0),('OldBlue','526E75',.68,0)]:
        material(name,c,r,metal)
    sawn(maps)
    hardware_materials()

def frame(axis):
    """U x V = longitudinal axis. Works for a tube along any vector."""
    w=V(axis).normalized()
    u=V((1,0,0)) if abs(w.x)<.78 else V((0,1,0))
    u=(u-w*u.dot(w)).normalized()
    return u,w.cross(u),w

class Mesh:
    """A batch of components attached to the same thing. Unit UV = 1m,
    x along the board for paint, y along the grain for sawn wood."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.uv=[]
        self.member=0.; self.member_values=[]; self.pale_corners=[]
    def verts(self,seq):
        i=len(self.v)
        self.v.extend(tuple(p) for p in seq)
        return list(range(i,len(self.v)))
    def face(self,ids,m,s=False,uv=None):
        ids=tuple(ids)
        self.f.append(ids); self.m.append(m); self.s.append(s)
        self.member_values.append(self.member)
        if uv is not None:
            self.uv.extend(uv)
        else:
            self.uv.extend([(self.v[j][0],self.v[j][1]) for j in ids])
    def connect(self,a,b,m,s=True):
        for j in range(len(a)):
            self.face((a[j-1],a[j],b[j],b[j-1]),m,s)
    def box(self,c,d,m,axis=None,offset=(0,0),lean=(0,0),rot=None):
        x,y,z=d
        pts=[(i*x/2+lean[0]*k/2,j*y/2+lean[1]*k/2,k*z/2)
             for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        q=V(c)
        ids=self.verts(q+(rot@V(p) if rot else V(p)) for p in pts)
        a=max(range(3),key=lambda i:d[i]) if axis is None else axis
        for normal,f in ((2,(3,2,1,0)),(2,(4,5,6,7)),(1,(0,1,5,4)),
                         (0,(1,2,6,5)),(1,(2,3,7,6)),(0,(3,0,4,7))):
            across=next(k for k in range(3) if k!=a and k!=normal)
            along=a if a!=normal else 3-normal-across
            uv=[]
            for j in f:
                p=list(pts[j])
                if a==2:
                    p[0]-=p[2]*lean[0]/d[2]
                    p[1]-=p[2]*lean[1]/d[2]
                u,v=p[along]+offset[0],p[across]+offset[1]
                uv.append((v,u) if m in ('Sawn','Repair') else (u,v))
            self.face([ids[j] for j in f],m,uv=uv)
    def turn(self,origin,prof,m,n=24,axis=(0,0,1),flute=None,closed=False):
        """Turn a sequence of (height,radius) rings. Optionally flute the casting."""
        u,v,w=frame(axis)
        c=V(origin)
        last=None
        for i,(z,r) in enumerate(prof):
            ring=self.verts(c+w*z+(u*cos(t)+v*sin(t))*(r+(flute(z,t) if flute else 0))
                            for t in (2*pi*j/n for j in range(n)))
            if last is None:
                first=ring
                if not closed: self.face(ring[::-1],m)
            else: self.connect(last,ring,m,True)
            last=ring
        if closed: self.connect(last,first,m,True)
        else: self.face(last,m)
    def rod(self,a,b,r,m,n=12):
        w=V(b)-V(a)
        self.turn(a,[(0,r),(w.length,r)],m,n,w)
    def torus(self,c,r,t,m,n=32,k=8,axis=(0,0,1)):
        self.turn(c,[(t*sin(q*2*pi/k),r+t*cos(q*2*pi/k)) for q in range(k)],m,n,axis,closed=True)
    def line(self,pts,r,m,n=7,closed=False):
        """Sweep a round or tapering moulding along a polyline."""
        p=list(map(V,pts))
        for i,c in enumerate(p):
            if i==0 and not closed:d=p[1]-c
            elif i==len(p)-1 and not closed:d=c-p[-2]
            else:d=p[(i+1)%len(p)]-p[i-1]
            w=d.normalized()
            if not i:u,v,w=frame(w)
            else:
                u=(u-w*u.dot(w)).normalized()
                v=w.cross(u)
            rad=r[i] if isinstance(r,(list,tuple)) else r
            ring=self.verts(c+(u*cos(t)+v*sin(t))*rad for t in [j*2*pi/n for j in range(n)])
            if i==0:
                initial=ring
                if not closed:self.face(initial[::-1],m)
            else:self.connect(last,ring,m)
            last=ring
        if closed:self.connect(last,initial,m)
        else:self.face(last,m)
    def poly(self,xy,z,h,m):
        ids=self.verts((x,y,z) for x,y in xy)
        ids2=self.verts((x,y,z+h) for x,y in xy)
        if sum(xy[j-1][0]*y-xy[j-1][1]*x for j,(x,y) in enumerate(xy))<0:
            ids.reverse();ids2.reverse()
        self.connect(ids,ids2,m,False);self.face(ids[::-1],m);self.face(ids2,m)
    def out(self,name,par=None,b=0,n=2):
        if not self.v:return
        mesh=bpy.data.meshes.new(ID+'_'+name)
        mesh.from_pydata(self.v,[],self.f)
        slots=list(dict.fromkeys(self.m))
        for m in slots: mesh.materials.append(MATS[m])
        mesh.polygons.foreach_set('material_index',np.array([slots.index(m) for m in self.m],dtype=np.int32))
        mesh.polygons.foreach_set('use_smooth',np.array(self.s,dtype=np.bool_))
        uv=mesh.uv_layers.new(name='DOORS_grain')
        uv.data.foreach_set('uv',np.array(self.uv,dtype=np.float32).ravel())
        if any(k.endswith('_panel') for k in slots):
            attr=mesh.attributes.new('DOORS_field','FLOAT','FACE')
            attr.data.foreach_set('value',np.array([float(k.endswith('_panel')) for k in self.m],dtype=np.float32))
        if any(k.endswith('_end') for k in slots):
            attr=mesh.attributes.new('DOORS_crosscut','FLOAT','FACE')
            attr.data.foreach_set('value',np.array([float(k.endswith('_end')) for k in self.m],dtype=np.float32))
        if self.pale_corners:
            attr=mesh.attributes.new('DOORS_arris','FLOAT','FACE')
            vals=np.zeros(len(self.f),dtype=np.float32)
            vals[self.pale_corners]=1.
            attr.data.foreach_set('value',vals)
        if any(self.member_values):
            attr=mesh.attributes.new('DOORS_grade','FLOAT','FACE')
            attr.data.foreach_set('value',np.array(self.member_values,dtype=np.float32))
        mesh.update()
        return bevel(obj(name,mesh,par),b,n)

# Where the circular feet straddle a groove the neighbours have let a
# matching slip into the rebate. Fit only in D, only below the service pieces.

def bearing_strips(k):
    if B.STATE!='D' or k=='red':return []
    e=B.EAST[k]
    refs=[(B.DISHES[n],r) for n,r in DISH_FOOT.items()]
    if k=='blue':refs.append((B.CUT,.080))
    result=[]
    for (x,y,z),r in refs:
        if e-L<x<e:
            dx=x-e;dy=y-CROSS;r+=.002
            result.append((dx-r,dx+r,dy-r,dy+r))
    if k=='blue':
        # Back of the parked hilt and either side of the service area.
        result.append((-1.803-e,-1.457-e,-2.092-CROSS,-1.777-CROSS))
    else:
        x,y,z=B.GREEN_CUP
        result.append((x-e-.051,x-e+.051,y-CROSS-.051,y-CROSS+.051))
    return result

def clip(poly,axis,val,sign):
    # Split a convex face with a vertical plane. Keep the two fragments.
    inside=[];outside=[]
    for i,p in enumerate(poly):
        q=poly[i-1]
        a=(p[axis]-val)*sign;b=(q[axis]-val)*sign
        if (a>0 and b<0) or (a<0 and b>0):
            t=b/(b-a)
            pivot=[q[j]+(p[j]-q[j])*t for j in range(3)]
            pivot[axis]=val
            inside.append(pivot);outside.append(pivot)
        if a>=0:inside.append(p)
        if a<=0:outside.append(p)
    return inside,outside

def knocks(k,i,side,run):
    """A handful of actual nicks, within the areas of missing paint.
    Each section carries position on this edge, tool wander, and damage."""
    rng=random.Random(SEED+131*LEAVES.index(k)+43*i+side)
    cuts=set(float(x) for x in np.linspace(0.,1.,max(5,round(run/.079))))
    dings=[]
    for field,e,fraction,length in FLAKES[k]:
        if field!=i or side!=(2,0,1,3)[e]:continue
        loc=(1-fraction if side<2 else fraction)*run
        for j in range(3):
            offset=loc+rng.uniform(-.28,.28)*length
            rad=rng.uniform(.004,.018)
            depth=rng.uniform(.0014,.00416)
            dings.append((offset,rad,depth))
            for delta in (-1,-.53,-.1,.27,.38,.76,1):
                s=(offset+rad*delta)/run
                if .002<s<.998:cuts.add(s)
    result=[]
    for s in sorted(cuts):
        if s==0 or s==1:
            result.append((s,0.,0.))
            continue
        if result and s-result[-1][0]<.00043/run:continue
        nick=sum(d*max(0.,1-abs((s*run-loc)/rad)) for loc,rad,d in dings)
        result.append((s,rng.uniform(-.000426,.000425),nick*rng.uniform(.59,1.21)))
    return result


def raised_field(mesh,k,i,spec):
    a,b,lo,hi,depth,wd=spec
    slips=[r for r in bearing_strips(k) if r[0]<-a and r[1]>-b and r[2]<hi and r[3]>lo]
    # The narrow foot of the olive bowl just crosses the return of
    # the raised panel. A short matching slip is flush with the inset
    # flat, six millimetres below the stiles. It is fitted at supper.
    recessed=None
    if B.STATE=='D' and k=='blue' and i==1:
        x,y,_=B.DISHES['olives']
        x-=B.EAST[k]
        y-=CROSS
        recessed=(x-.054,x+.054,y-.054,y+.054)
        slips.append(recessed)
    # Mitred bead, cove, quirk and bevel. The three recessed flats are
    # exactly 6mm lower than the raised panels on the opposite side.
    # Across the two upper panels the light follows a small raised bead,
    # a wide chamfer, a dust ledge at the back of the rebate, then the
    # tongue of the field stepping forward. Keep the centre flush. The
    # narrow rebates, especially at the olive dish, take a smaller cutter.
    narrow=wd<.03
    if narrow:
        profile=((0,0.),(.026,.00014),(.072,.00069),(.127,.00215),
                 (.296,.00742),(.376,.00918),(.426,.00958),(.495,.00966),
                 (.515,.01183),(.594,.01184),(.612,.01042),(.694,.0096),
                 (.915,depth+.00178),(.926,depth+.00149),(.938,depth+.00067),
                 (.970,depth+.00017),(1.,depth))
    else:
        profile=((0.,0.),(.018,.00011),(.043,.00092),(.082,.00283),
                 (.107,.0032),(.143,.00323),(.165,.00412),
                 (.349,.01233),(.378,.01323),(.404,.01357),(.438,.01357),
                 (.448,.01533),(.505,.01537),(.523,.01352),(.547,.01313),
                 (.608,.0131),(.633,.0128),(.922,depth+.00483),
                 (.937,depth+.00452),(.948,depth+.00107),
                 (.962,depth+.00037),(.98,depth+.00008),(1.,depth))
    tones=(.032,-.088,-.025,.047,-.062,-.012,-.08)
    tone=tones[(LEAVES.index(k)*2+i)%len(tones)]
    def rect(e,z):
        return [(-b+e,lo+e,z),(-a-e,lo+e,z),(-a-e,hi-e,z),(-b+e,hi-e,z)]
    # Weld matching samples. Leave the mitres and the edge of any insert sharp.
    cache={}
    radial=group=None
    def draw(poly,m,grade,across=False,soft=False,inlay=False):
        if len(poly)<3:return
        inds=[];uv=[]
        for p in poly:
            key=(group if soft else None,tuple(round(q,7) for q in p))
            if key not in cache:cache[key]=mesh.verts([p])[0]
            if cache[key] in inds:continue
            inds.append(cache[key])
            x,y,z=p
            if m=='Endgrain':
                # u across the narrow slip, v through its thickness.
                # The new saw cut shows only at the end of the packing.
                e=(y-lo if abs(y-lo)<abs(y-hi) else hi-y) if not across else min(x+b,-a-x)
                uv.append((e+.042-.031*i,z-.112+.021*i))
            elif inlay:
                uv.append((y-.35,x+i*.18) if across else (x+.173*i,y+.398))
            else:
                if radial and soft:
                    side,a0,a1,extra0,extra1=radial
                    r=min(x+b,-a-x,y-lo,hi-y)
                    unroll=extra0+(extra1-extra0)*(r-a0)/(a1-a0)
                    if side==0:x-=unroll
                    if side==1:y-=unroll
                    if side==2:x+=unroll
                    if side==3:y+=unroll
                uv.append((y+i*.38,x+(.08*i)) if across else (x+.48*i,y-.18*i))
        if len(inds)<3:return
        mesh.member=grade
        mesh.face(inds,m,soft,uv)
    def plug(poly,rect,along,frac):
        # Plane short lengths of darker blue timber flush. Pick up the
        # narrow shadow lines of the panel with seams on the long edges.
        # At the cut end, soften just the final 0.84 mm outside every foot.
        x0,x1,y0,y1=rect
        edge=.00084
        seat=T-depth if rect is recessed else T
        def top(p):
            x,y,z=p
            gap=min(x-x0,x1-x,y-y0,y1-y)
            bevel=max(0.,1-gap/edge)
            return (x,y,seat-bevel*min(.00064,seat-z))
        chunks=[poly]
        walls=((0,x0,1),(0,x1,-1),(1,y0,1),(1,y1,-1))
        for axis,wall,sign in walls:
            if min(abs(q[axis]-wall) for q in poly)>edge:continue
            temp=[]
            for chunk in chunks:
                for cut in clip(chunk,axis,wall+sign*edge,sign):
                    if len(cut)>=3:temp.append(cut)
            chunks=temp
        tint=-.348
        if frac<.086 or .956<frac<=1.:tint=-.637
        if frac>1:tint=-.286
        for chunk in chunks:
            lid=[top(q) for q in chunk]
            # A whisper of raw timber on the hand-broken arris. Only
            # expose it on the final facet, never inside the bearing.
            cut=any(p[2]<seat-.00026 for p in lid)
            draw(lid,'Endgrain' if cut else k,-.54 if cut else tint,along,False,True)
            for j,v in enumerate(chunk):
                q=chunk[j-1]
                if any(abs(v[t]-a)+abs(q[t]-a)<1.e-7 for t,a,_ in walls):
                    draw([q,v,lid[j],lid[j-1]],'Endgrain',-.218,along,False,True)
    def fit(poly,m,grade,across=False,soft=False,along=False,frac=2):
        parts=[poly]
        if any(p[2]<T-.0000001 for p in poly):
            for r in slips:
                x0,x1,y0,y1=r
                if r is recessed and min(p[2] for p in poly)>=T-depth-1e-7:continue
                temp=[]
                for f in parts:
                    if (max(p[0] for p in f)<=x0 or min(p[0] for p in f)>=x1 or
                        max(p[1] for p in f)<=y0 or min(p[1] for p in f)>=y1):
                        temp.append(f)
                        continue
                    inside=f
                    for axis,value,sig in ((0,x0,1),(0,x1,-1),(1,y0,1),(1,y1,-1)):
                        inside,out=clip(inside,axis,value,sig)
                        if len(out)>=3:temp.append(out)
                        if len(inside)<3:break
                    if len(inside)<3:continue
                    plug(inside,r,along,frac)
                parts=temp
        for f in parts:draw(f,m,grade,across,soft)
    old=rect(0,.0035)
    draw(old[::-1],k+'_panel',-.10)
    # The developed profile length lets paint follow the concave walls
    # without stretching vertical streaks over the steepest part.
    groove=[t*wd for t,h in profile]
    extra=[0.]*len(profile)
    for j in reversed(range(1,len(profile))):
        d=groove[j]-groove[j-1]
        extra[j-1]=extra[j]+math.hypot(d,profile[j][1]-profile[j-1][1])-d
    for side in range(4):
        start=rect(0,T)
        draw([old[side-1],old[side],start[side],start[side-1]],k,-.12)
        run=(hi-lo if side%2==0 else b-a)
        samples=knocks(k,i,side,run)
        # The vertical projection of damage goes to zero at both tangencies.
        # Neither tenon nor supporting flat moves under the service pieces.
        def course(at,h):
            edge=rect(at,T-h)
            u0,v0,_=edge[side-1]
            u1,v1,_=edge[side]
            f=at/wd
            bite=max(0.,1-abs(f-.157)/.154)**.71
            wobble=4*f*(1-f)
            dx,dy=((-1,0),(0,-1),(1,0),(0,1))[side]
            return [(u0+(u1-u0)*s+dx*wobble*error*1.37,
                     v0+(v1-v0)*s+dy*wobble*error*1.37,
                     T-max(0.,h+wobble*error+bite*depth))
                    for s,error,depth in samples]
        previous=course(0,0)
        for j,(t,h) in enumerate(profile):
            if not j:continue
            radial=(side,groove[j-1],groove[j],extra[j-1],extra[j])
            # Keep the quirk sharp. Interpolate the convex bead and ogee.
            group=(side,0 if t<=.438 else 1 if t<=.515 else 2 if t<=.612 else 3 if t<=.937 else 4)
            current=course(t*wd,h)
            # Chalk and salt lodge on the outside bevel that faced up
            # when the leaf was upright. Old colour survives on the return.
            grade=tone if t>.949 else -.145
            if t<.44:
                grade=(-.226,.005,.482,.019)[side]
                if side==2:
                    grade=.879 if .143<t<=.378 else (.658 if .08<t<=.404 else .274)
            elif t<.612:
                grade=-.538
            if .937<t<.95:grade=-.39
            if .612<=t<=.937:
                grade= -.299 if side!=0 else -.257
            for v in range(1,len(samples)):
                poly=[previous[v-1],previous[v],current[v],current[v-1]]
                fit(poly,k if t<.44 else k+'_panel',grade,side%2==0 and t<.52,True,side%2==0,t)
            previous=current
        radial=None
    fit(rect(wd,T-depth),k+'_panel',tone)
    mesh.member=0

# ----------------------------- Joinery --------------------------------------
# Cut sections around a slightly knocked arris. No bevel at an inside joint on
# the bearing plane. One edge of the north stile has a real pocket for a lock.

def plank(mesh,k,c,length,width,which,side,rng):
    """Make one stave. Each perimeter is a cross section, CCW looking
    down the length. A section may be split for a mortise or a chip."""
    ux=V((0,1,0)) if which=='rail' else V((1,0,0))
    vy=V((-ux.y,ux.x,0))
    middle=V(c)
    offset=(rng.uniform(-1,1),rng.uniform(-1,1))
    value=rng.uniform(-.05,.054)
    # Exposed edge of left/right stile or foot/head of rail.
    outer=side if which=='stile' else -side if which=='rail' else 0
    mort=k=='blue' and which=='stile' and side==1
    round_ends=which=='stile'
    land=length*.5
    w=width*.5
    splits=[]
    if outer:
        for j in range(int(length*8+4)):
            s=rng.uniform(-land+.003,land-.003)
            span=rng.uniform(.002,.019)
            dep=rng.uniform(.00065,.0025)
            splits.append((s,span,dep))
        if round_ends:
            splits.extend((land-u,r,d) for pole,u,r,d in STILE_NICKS if pole==side)
        if which=='rail' and side>0:
            splits.extend([(.074,.014,.0032),(.131,.045,.0039),(-.18,.013,.0021)])
    loss=([(land-x,half,amount) for sign,x,half,amount in EDGE_LOSS[k] if sign==side]
          if round_ends else [])
    # True eased ends where boot and stone have met the door.
    r0,r1=(.0017,.0031) if round_ends else (0.,0.)
    s_min,s_max=-land+r0,land-r1
    steps=int(length*(75 if outer else 14))+2
    stops=set(float(x) for x in np.linspace(s_min,s_max,steps))
    for s,l,d in splits:
        for x in (-1,-.57,-.39,-.04,.2,.46,.9):
            if s_min+.0003<s+x*l<s_max-.0003:stops.add(s+x*l)
    for s,r,d in loss:
        for v in (-1,-.86,-.64,-.62,-.35,-.19,-.12,.03,.18,.53,.57,.706,.79,.89,1):
            if s_min+.0003<s+r*v<s_max-.0003:stops.add(s+r*v)
    if mort:stops.update(MORTISE[:2][j]-middle.x for j in range(2))
    sections=[(s,0) for s in sorted(stops)]
    if round_ends:
        for ang in (.52,1.04,pi/2):
            sections.insert(0,(s_min-r0*sin(ang),r0*(1-cos(ang))))
            sections.append((s_max+r1*sin(ang),r1*(1-cos(ang))))
    def cross(s,trim):
        # Only outside edges have a worn round-over.
        wear=0
        for center,span,depth in splits:
            q=abs((s-center)/span)
            if q<1:wear+=depth*max(0,1-q)**1.1*rng.uniform(.65,1.24)
        # A knock breaks a flat on a rounded section. The depth
        # varies over the break and falls to zero beyond its two ends.
        gouge=0.
        for at,span,depth in loss:
            t=abs((s-at)/span)
            if t<1:
                gouge=depth*max(0.,1-t**1.55)**.56*rng.uniform(.576,1.16)
        rmed=rng.uniform(.00157,.00203)
        if which=='rail' and side>0:rmed+=.00135
        if round_ends and abs(s)>.97:rmed+=.002
        z0,z1=trim,T-trim
        points=[]
        for i,d in enumerate((1,-1)):
            is_outer=outer==d
            # Cross-section corners described from bottom towards top.
            band=[]
            y=w-trim
            if is_outer:
                y-=min(.00078,wear*.29)+gouge*.711
                rbot=rmed*.78+.28*wear+gouge*.97
                if k=='red' and which=='rail' and side>0:
                    # A pair of flat spots worn through the eased edge where
                    # the old shop door has often rested on its heel.
                    rbot*=max(.037,min(1.,(abs(abs(s)-.229)-.023)/.024))
                rtop=min(.013,rmed+wear+1.49*gouge)
                # Keep this one shallow chip inside the 10 mm overhang
                # beyond the knife. The long edge can lose wood below
                # the paint without cutting into the flat bearing above.
                if k=='blue' and which=='stile' and side<0 and .22<land-s<.641:
                    rtop=min(rtop,(.0086-(w-y))/1.369)
                for a in (0,.57,1.10,pi/2):
                    band.append((d*(y-rbot+rbot*sin(a)),z0+rbot-rbot*cos(a)))
                if mort:
                    # Run these two extra edges all the way along the
                    # stile, keeping them clear of the round-over at the ends.
                    zlo=max(z0+rbot+.00012,MORTISE[2])
                    zhi=min(z1-rtop-.00012,MORTISE[3])
                    band.extend(((d*y,zlo),(d*y,zhi)))
                for a in (0,.41,.94,1.34,pi/2):
                    fold=min(1.,gouge/.0024)*.82
                    far=rtop*(1+.45*fold)
                    f=cos(a)*(1-fold)+(1-a*2/pi)*fold
                    g=sin(a)*(1-fold)+a*2/pi*fold
                    band.append((d*(y-far+far*f),z1-rtop+rtop*g))
                if k=='red' and which=='stile' and side<0:
                    # Back of the lock stile. It has been planed away at
                    # the head and swollen very slightly near the bed rail.
                    # Keep the painted face and door transform unchanged.
                    u=land-s
                    cut=.00378*max(0.,(u-1.852)/.148)
                    swell=.001117*exp(-((u-.551)/.122)**2)
                    band=[(v+max(0.,1-z/.017)*(cut-swell),z) for v,z in band]
            else:
                band.extend(((d*y,z0),(d*y,z1)))
            if i:band.reverse()
            points.extend(band)
        return points
    def make_ring(s,pts):
        return mesh.verts(middle+ux*s+vy*y+V((0,0,z)) for y,z in pts)
    def cap(indices,pts):
        mesh.member=value-.1
        if round_ends:
            ox,oy=offset
            uv=[(y+.048*ox,z-.069+.017*oy) for y,z in pts]
            mesh.face(indices,k+'_end',False,uv)
        else:
            mesh.face(indices,k,False,[(y+offset[0],z+offset[1]) for y,z in pts])
    for i,(s,trim) in enumerate(sections):
        pts=cross(s,trim)
        ring=make_ring(s,pts)
        if i==0:
            cap(ring[::-1],pts[::-1])
        else:
            for j in range(len(pts)):
                # At +v (towards the camera in D), pare the lock slot through the arris.
                if mort and j==5 and MORTISE[0]<middle.x+(s+last_s)*.5<MORTISE[1]:continue
                indices=(last[j-1],last[j],ring[j],ring[j-1])
                y,z=pts[j-1];v,h=pts[j]
                top=abs(v-y)>abs(h-z)
                soft=abs(v-y)<.023 and abs(h-z)<.009
                mesh.member=value if top else value-.056
                uv=[(l+offset[0],section[h][0 if top else 1]+offset[1])
                    for l,section,h in [(last_s,prev,j-1),(last_s,prev,j),(s,pts,j),(s,pts,j-1)]]
                mesh.face(indices,k,soft,uv)
        last=ring;prev=pts;last_s=s
    cap(ring,pts)
    mesh.member=0
    if mort:
        # Five faces in the pocket. A few mm of accumulated dust along the bottom.
        x0,x1,z0,z1=MORTISE
        def rect(y):
            return mesh.verts(((x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)))
        front=rect(W*.5)
        rear=rect(W*.5-.024)
        mesh.connect(rear,front,'Scuff',False)
        mesh.face(rear[::-1],'Slot')

def joinery(par,k):
    p=PANELS[k]
    end=p[0][2]
    w=W*.5+end
    rails=Mesh()
    gen=random.Random(SEED+LEAVES.index(k))
    for sign in LEGS:
        plank(rails,k,(-L/2,sign*(W-w)*.5,0),L,w,'stile',sign,gen)
    for j,(a,b) in enumerate(((0,p[0][0]),(p[0][1],p[2][0]),(p[2][1],L))):
        plank(rails,k,(-(a+b)/2,0,0),-end*2,b-a,'rail',1-j,gen)
    for south,north in zip(p[::2],p[1::2]):
        a,b=south[:2];y0=south[3];y1=north[2]
        plank(rails,k,(-(a+b)/2,(y1+y0)/2,0),b-a,y1-y0,'muntin',0,gen)
    rails.out(k+'_stiles_rails',par)
    panels=Mesh()
    for i,q in enumerate(p):raised_field(panels,k,i,q)
    panels.out(k+'_fields',par)

def screw(iron,p,n,axis=(0,0,1),radius=.004,brass=False):
    """Slotted, oval-headed brass/steel woodscrew. The driven bit tore no. 2."""
    r=radius
    m='Oxide' if n in OXIDIZED else ('Fillet' if brass or n<=2 else 'Iron')
    u,v,w=frame(axis)
    # Oval heads on the older black lock stand slightly higher.
    t={12:1.167,13:2.04}.get(n,n*2.137)
    crown=1.54 if n in (12,13) else 1.
    ex=u*cos(t)+v*sin(t)
    ey=v*cos(t)-u*sin(t)
    q=V(p)
    iron.turn(q,[(-.00057,r*1.08),(.00010,r*1.038)],'Slot',20,w)
    iron.turn(q,[(.00003,r),(.00032,r*.98)],m,20,w)
    iron.turn(q,[(.00030,r*.945),(.00038,r*.94)],'Slot',20,w)
    for sign in LEGS:
        halves=[]
        for j,(rad,z) in enumerate(((.983,.061),(.937,.166),(.694,.246),(.38,.293))):
            theta=math.asin((.187 if n==CHEWED else .167 if n in (12,13) else .129)/rad)
            pts=[]
            for i in range(11):
                a=theta+i*(pi-2*theta)*.10
                x,y=rad*cos(a),rad*sin(a)
                h=z
                if n==CHEWED and i in (0,10):
                    if sign<0 or i==10:y+=.035+.048*j
                    h+=.07 if sign<0 and j!=0 else -.045
                pts.append(q+(ex*x*sign+ey*y*sign+w*h*crown)*r)
            ring=iron.verts(pts)
            if halves:iron.connect(halves[-1],ring,m)
            halves.append(ring)
        iron.face(halves[-1],m)

def bow_plate(cast,k,x,y,z):
    """Stepped ogee-edged brass plate, cast acanthus sprays in the corners."""
    shape=[(-.043,.0015),(-.041,.009),(-.038,.012),(-.034,.0125),(-.032,.016),
           (-.031,.021),(-.027,.022),(-.022,.021),(-.017,.019),(-.014,.019),
           (-.010,.023),(-.006,.0245),(.003,.025),(.011,.024),(.018,.021),
           (.020,.019),(.024,.019),(.026,.0215),(.032,.0215),(.035,.0195),
           (.073,.0195),(.076,.0215),(.082,.0215),(.086,.019),(.09,.018),
           (.093,.0185),(.096,.022),(.10,.023),(.104,.021),(.105,.017),
           (.104,.014),(.101,.013),(.101,.010),(.105,.009),(.112,.008),(.117,.002)]
    if k=='red':
        shape=[(-.044,.012),(-.040,.016),(-.038,.020),(-.030,.020),
               (-.026,.018),(-.021,.019),(-.016,.021),(.063,.021),
               (.068,.019),(.072,.018),(.077,.020),(.085,.020),(.087,.015),(.091,.010)]
    # The slot is below the spindle, i.e. towards the foot of the leaf.
    edge=[(u,-v) for u,v in shape]+shape[::-1]
    old='Antique' if k=='blue' else 'Black'
    worn='Fillet' if k=='blue' else 'Iron'
    for j,(s,h,mat) in enumerate([(1,-.00035,old),(1,.0026,old),(.983,.00315,worn),
                                     (.946,.00375,worn),(.92,.00374,worn),(.896,.0032,old),
                                     (.879,.00308,old),(.837,.00339,old)]):
        loop=cast.verts((x+.035+(u-.035)*(.70+s*.30),y+v*s,z+h) for u,v in edge)
        if j:cast.connect(last,loop,mat,True)
        else:cast.face(loop[::-1],old)
        last=loop
    cast.face(loop,old)
    if k!='blue':return
    for side in LEGS:
        for at,sign in ((-.033,1),(.101,-1)):
            # Short scrolls at the crowns
            path=[]
            for j in range(16):
                a=-.65*pi+j*1.72*pi/15
                r=.0068-.000384*j
                path.append((x+at+sign*(.0049+r*cos(a)),y+side*(.0123+r*sin(a)),z+.00354))
            cast.line(path,.00103,worn)
        path=[(x+dx*.001,y+side*dy*.001,z+.00353) for dx,dy in
               ((20,15),(24,13),(29,11),(34,11),(39,13),(47,14),(64,14),(76,13),(87,9),(97,3))]
        cast.line(path,[.0002,.00085,.0009,.0013,.0015,.00065,.00067,.0013,.0014,.0002],worn)
        for dx in (.032,.046,.061,.075):
            cast.turn((x+dx,y+side*.011,z+.00331),[(0,.00151),(.0007,.00142),(.00112,.00097)],worn,8)
        for dx in (.035,.084):
            path=[(x+dx+t*.003,y+side*(.004+.005*t),z+.00368) for t in (-.58,0,.48,1,1.65)]
            cast.line(path,[.00016,.00139,.0023,.00168,.00022],worn,7)
    # Fluted rose at the centre of the knob's stem
    for q in range(28):
        v=2*pi*q/28
        loc=V((x,y,z+.0062))+V((cos(v),sin(v),0))*.01895
        cast.turn(loc,[(0,.00174),(.00096,.00156),(.00148,.00074)],'Fillet',8)

def keyway(cast,k,x,y,z):
    p=x+.057
    m='Fillet' if k=='blue' else 'Iron'
    # A dark key throat seated within the rolled brass rim
    s=[(p+.004*cos(a),y+.004*sin(a)) for a in (.77+i*(2*pi-1.54)/21 for i in range(22))]
    s.extend([(p+.014,y-.00336),(p+.0149,y-.0028),(p+.0149,y+.00276),(p+.014,y+.00336)])
    edge=[(a,b,z+.00434) for a,b in s]
    cast.line(edge,.00094,m,7,True)
    cast.poly(s,z+.00334,.00013,'Slot')
    if k=='blue':
        path=[(p+.0105*cos(a),y+.008*sin(a),z+.00358)
              for a in (.64+i*(2*pi-1.28)/23 for i in range(24))]
        path.extend([(p+.0177,y-.0064,z+.0036),(p+.0183,y+.0064,z+.0036)])
        cast.line(path,.00044,m,6,True)

def melon_knob(cast,p):
    """Old pressed brass ball with chased ribs, palm-polished equator and boss."""
    x,y,z=p
    # Grooves fade into the round belt. Maximum diameter 55mm.
    profile=[(.0515+.0254*sin(a),.02745*cos(a))
             for a in (-1.10+2.45*i/49 for i in range(50))]
    def gadroon(h,a):
        q=max(0.,min(1.,(abs(h-.0515)-.0027)/.011))
        lobe=(.5+.5*cos(16*a+q*.22))**1.7
        return -q*(.00031+.00176*lobe)
    first=len(cast.f)+1
    cast.turn(p,profile,'Brass',112,flute=gadroon)
    # Leave tarnish in the troughs between the raised ribs. Store on
    # the metal itself so the blacking follows the spindle through impact.
    for tier,((v,_),(w,_)) in enumerate(zip(profile,profile[1:])):
        h=(v+w)/2
        q=max(0.,min(1.,(abs(h-.0515)-.0027)/.011))
        for k in range(112):
            a=(k-.5)*pi/56
            stain=(.5+.5*cos(16*a+q*.22))**2.1
            cast.member_values[first+tier*112+k]=q*(.09+.688*stain)
    for i in LEGS:
        cast.torus((x,y,z+.0515+i*.0026),.02715,.00056,'Fillet',72,8)
        cast.torus((x,y,z+.0515+i*.0040),.02680,.00032,'Antique',64,7)
    cast.turn(p,[(.074,.0091),(.0755,.0098),(.0766,.0094),(.0769,.0083),
                  (.0769,.0063),(.0776,.0047),(.0784,.0032),(.07868,.00074)],'Fillet',40)
    cast.torus((x,y,z+.0771),.006,.00051,'Brass',36,8)
    for i in range(12):
        a=i*pi/6
        path=[(x+r*cos(a),y+r*sin(a),z+h) for r,h in
             ((.002,.07853),(.0039,.07812),(.0052,.07752))]
        cast.line(path,[.00011,.00066,.00018],'Brass',6)

def porcelain_knob(cast,p):
    """Slightly flattened ball, spun mount at the bottom. Interpolate
    the section before turning to carry highlights smoothly over it."""
    x,y,z=p
    for i,offset in enumerate((.0049,.0109,.0190)):
        cast.torus((x,y,z+offset),(.0208,.0117,.00963)[i],
                   (.00043,.00046,.00032)[i],'Iron' if i==1 else 'Black',64)
    cast.turn(p,[(.0201,.0118),(.0213,.0138),(.02217,.0144),(.023,.01438),
                  (.0235,.01427),(.02386,.01388)],'Black',64)
    profile=[(.0227,.0129),(.02343,.014),(.02412,.0148),(.02504,.01488),
             (.02614,.01445),(.0279,.01318),(.0293,.0131),(.03069,.0138),
             (.0327,.01608),(.0352,.01862),(.0385,.02074),(.0419,.02202),
             (.04545,.0225),(.0492,.02236),(.053,.0215),
             (.0568,.0199),(.0601,.0175),(.0624,.01465),(.0642,.01115),
             (.0654,.00735),(.066,.00398),(.0662,.00104)]
    prof=[]
    padded=[profile[0],*profile,profile[-1]]
    for i in range(len(profile)-1):
        for j in range(3):
            t=j/3
            prof.append(tuple(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-a-3*c+d)))
                              for a,b,c,d in zip(*padded[i:i+4])))
    prof.append(profile[-1])
    def fired(h,a):
        q=max(0.,min((h-.025)/.01,(.066-h)/.01,1.))
        u,t=GLAZE_NICK
        d=(.0148*(a-u)/.00205)**2+((h-t+.002*(a-u))/.00092)**2
        return (.000099*sin(3*a+h*64)+.000057*cos(7*a))*q-.000335*max(0.,1.-d)**.84
    cast.turn(p,prof,'Porcelain',100,flute=fired)

def latch_impact(body,ball,bolts):
    """Travel within the old spindle and lock case. Play in the spindle
    takes a fraction of a frame to catch up after the wood has stopped."""
    body.shape_key_add(name='DOORS_Seat')
    body.data.shape_keys.name='DOORS_blue_lock'
    key=body.shape_key_add(name='DOORS_FreePlay',from_mix=False)
    key.slider_min=-1.
    pivot=V(B.BLUE_KNOB)+V((0,0,.026))
    swing=Matrix.Rotation(radians(-.52),3,'Y')@Matrix.Rotation(radians(.76),3,'Z')
    for j in ball:
        v=key.data[j]
        v.co=pivot+swing@(v.co-pivot)-V((0,0,.00023))
    for j in bolts:
        key.data[j].co.z-=.00054
    for g,amount in ((222.80,0.),(223.,0.),(223.32,.98),(223.89,-.42),
                     (224.37,.26),(224.70,-.12),(225.12,.23),(225.60,-.08),(226.28,0.)):
        key.value=amount
        key.keyframe_insert('value',frame=B.lf(g))

def lockset(par,k):
    cast=Mesh()
    blue=k=='blue'
    x,y,z=B.BLUE_KNOB if blue else B.RED_KNOB
    m='Antique' if blue else 'Black'
    bow_plate(cast,k,x,y,z)
    keyway(cast,k,x,y,z)
    ids=SCREW_IDS['brass' if blue else 'porcelain']
    for j,dx in enumerate((-.031,.088 if blue else .079)):
        screw(cast,(x+dx,y,z+.00341),ids[j])
    cast.turn((x,y,z),[(.00334,.018),(.0046,.021),(.0057,.021),(.006,.0197),
              (.00635,.018),(.00755,.016),(.0096,.015),(.010,.012),
              (.012,.011),(.017,.0093),(.021,.010),(.0225,.0135),(.024,.014),
              (.026,.014),(.029,.010)],m,48)
    cast.torus((x,y,z+.008),.016,.0012,'Fillet' if blue else 'Iron',48)
    if blue:screw(cast,(x+.00957,y,z+.016),ids[2],(1,0,0),.0024,True)
    cast.torus((x,y,z+.0227),.0135,.0013,'Brass' if blue else 'Iron',44)
    if blue:
        cast.rod((x,y,z+.025),(x,y,z+.033),.0085,'Black',24)
        first=len(cast.v)
        melon_knob(cast,(x,y,z))
        ball=range(first,len(cast.v))
        bolts=mortise(cast,x)
    else:
        porcelain_knob(cast,(x,y,z))
    body=cast.out(k+'_furniture',par)
    if blue and B.STATE=='C':latch_impact(body,ball,bolts)

def mortise(cast,x):
    """The old lock in the north edge. A scraped brass forend round a
    withdrawn day latch and a square steel bolt. Both sit inside the wood."""
    from mathutils.geometry import tessellate_polygon
    u,v,b,t=MORTISE
    a=u+.00065;d=v-.00072
    lo=b+.00082;hi=t-.00089
    front=W*.5-.00003
    # Clockwise in the x,z plane (normal towards positive y).
    def ring(y,x0,x1,z0,z1,r):
        p=[]
        for j,(xx,zz) in enumerate(((x0+r,z0+r),(x0+r,z1-r),(x1-r,z1-r),(x1-r,z0+r))):
            for i in range(5):
                q=-(1+j+.25*i)*pi/2
                p.append((xx+r*cos(q),y,zz+r*sin(q)))
        return cast.verts(p)
    def cover(out,holes,mat):
        loops=[out]+[h[::-1] for h in holes]
        which=[i for ls in loops for i in ls]
        pts=[[V((cast.v[i][0],cast.v[i][2])) for i in ls] for ls in loops]
        for tri in tessellate_polygon(pts):
            ids=[which[i] for i in tri]
            q,r,s=(V(cast.v[i]) for i in ids)
            if (r-q).cross(s-q).y<0:ids.reverse()
            cast.face(ids,mat)
    rim=ring(front-.0033,a,d,lo,hi,.0023)
    for j,(y,h,m) in enumerate(((-.00064,.00006,'Antique'),(-.00026,.00019,'Fillet'),
                              (0,.00057,'Fillet'))):
        new=ring(front+y,a+h,d-h,lo+h,hi-h,.0023-h)
        cast.connect(rim,new,m);rim=new
    openings=[];bolts=[]
    for n,(l,r) in enumerate(((x-.011,x+.012),(x+.046,x+.077))):
        # Bright rolled metal at the entrance to a dark, tarnished pocket.
        old=None
        for y,offset,mat in [(0,.00108,'Antique'),(-.00013,.00064,'Fillet'),
                           (-.00056,.00021,'Iron'),(-.0018,0,'Antique'),
                           (-.0036,.00018,'Black'),(-.0122,.00068,'Black')]:
            new=ring(front+y,l-offset,r+offset,.013-offset,.027+offset,.00169+offset)
            if old:cast.connect(old,new,mat)
            else:openings.append(new)
            old=new
        cast.face(old,'Slot')
        # A slant on the nose of the spring bolt. A little should still
        # be visible in the shadows when we skim the blue door in S4.
        start=len(cast.v)
        for j,(depth,ztrim,trim,mat) in enumerate(((.0123,0,0,'Black'),
                   ((.0056 if n else .00246),.00033,.0002,'Black'),
                   ((.0051 if n else .00182),.00075,.00081,'Iron'))):
            new=ring(front-depth,l+.00068+trim,r-.00063-trim,.01387+ztrim,.02602-ztrim,.0011)
            if n==0:
                for i in new:
                    tx,ty,tz=cast.v[i]
                    cast.v[i]=(tx,ty-max(0.,.0205-tz)*(.64 if j else .0),tz)
            if j:cast.connect(old,new,mat)
            old=new
        cast.face(new,'Black' if n else 'Iron')
        if not n:bolts.extend(range(start,len(cast.v)))
    cover(rim,openings,'Antique')
    for j,dx in enumerate((-.030,.098)):
        screw(cast,(x+dx,front,.020),SCREW_IDS['mortise'][j],(0,1,0),brass=True)
    for h in (.010,.030):
        cast.rod((a+.0008,front,h),(d-.0008,front,h),.00031,'Fillet',7)
    # Corners of the chiselled mortise darken with accumulated dust.
    cast.box(((a+d)*.5,front-.014,.020),(d-a,.0019,.025),'Slot')
    return bolts


def hinge_pin(mesh,x,y,z,length,r,old):
    """Rolled knuckles of an old butt hinge. Iron pin still in place,
    washer dividing the halves, peened head at the bottom."""
    origin=(x-length/2,y,z)
    axis=(1,0,0)
    mesh.rod((x-length/2-.001,y,z),(x+length/2+.001,y,z),r*.52,'Iron',16)
    for side in LEGS:
        a=(x+side*length/2,y,z)
        mesh.turn(a,[(-.00054,r*.87),(0,r*.922),(.00088,r*.90),(.0021,r*.78),
                     (.00312,r*.55),(.00367,r*.24)],'Black',26,(side,0,0))
        mesh.torus(a,r*.92,.00051,'Oxide' if old and side>0 else 'Iron',22,6,axis)
    for i in range(3):
        a=i*length/3+.00055
        b=(i+1)*length/3-.00055
        mesh.turn(origin,[(a-.00017,r*.68),(a,r*.9),(a+.0005,r),
              (b-.00045,r),(b,r*.90),(b+.00014,r*.66)],'Black',24,axis)
        if i!=2:
            mesh.turn(origin,[(b,r*.66),(b+.00032,r*.91),
                (b+.00081,r*.88),(b+.001,r*.68)],'Oxide' if old else 'Iron',20,axis)

def spear(mesh,x):
    # Wrought strap across the frame only, with a fishtailed spear at
    # the inner end. A slightly uneven forged arris catches light in S3.
    side=[(.023,.402),(.023,.383),(.022,.374),(.019,.349),(.013,.315),
          (.009,.285),(.0064,.249),(.006,.237),(.009,.23),(.0145,.226),
          (.017,.218),(.016,.213),(.013,.207),(.007,.204),(.004,.202),
          (.002,.198),(.0035,.192),(.0029,.187),(.00053,.181)]
    outline=side+ [(-a,b) for a,b in side[::-1]]
    outline.reverse()
    for j,(dz,s,m) in enumerate(((-.00034,1,'Black'),(.0023,1,'Black'),
                         (.00309,.969,'Black'),(.00349,.932,'Iron'),(.00378,.86,'Black'))):
        edge=mesh.verts((x+a*s,b+(.285-b)*(1-s)*.065,T+dz) for a,b in outline)
        if j:mesh.connect(last,edge,m)
        else:mesh.face(edge[::-1],m)
        last=edge
    mesh.face(edge,'Black')
    for side in LEGS:
        mesh.line([(x+side*w,y,T+.00377) for w,y in
             ((.019,.392),(.017,.366),(.013,.342),(.008,.313),(.005,.270),(.003,.245))],
             [.0004,.00062,.0007,.00074,.0005,.0001],'Black')
    for i,v in enumerate((.380,.351,.216)):
        mesh.turn((x,v,T+.0037),[(-.00029,.0074),(.00033,.0077),(.00104,.0068),
                  (.00136,.00564),(.00138,.004)],'Black',22)
    mesh.turn((x,.303,T+.00356),[(0,.00366),(.00089,.00339),(.00124,.002)],'Iron',18)

def hinges(par,k):
    mesh=Mesh()
    if k=='blue':
        y=-W*.5
        for j,u in enumerate(HINGES):
            mesh.box((-u,y-.00081,.0178),(.094,.002,.028),'Black')
            for i in range(2):
                screw(mesh,(-u-.032+i*.064,y-.0018,.0178),SCREW_IDS['blue_hinge'][j][i],(0,-1,0))
            screw(mesh,(-u,y-.0018,.0118),SCREW_IDS['blue_hinge'][j][2],(0,-1,0))
            hinge_pin(mesh,-u,y-.00735,.03316,.094,.00719,j==0)
            for side in LEGS:
                mesh.box((-u+side*.0313,y-.00268,.02894),(.0292,.00495,.0074),'Black')
    elif k=='red':
        for j,u in enumerate(STRAPS):
            x=-u
            spear(mesh,x)
            hinge_pin(mesh,x,W*.5+.0079,T-.00016,.071,.0078,j==0)
            for i,dy in enumerate((.380,.351,.216)):
                screw(mesh,(x,dy,T+.00509),SCREW_IDS['red_strap'][j][i])
    mesh.out(k+'_hinge',par)

def bolt(par):
    """A little cupboard bolt, caught open at the north edge of yellow."""
    m=Mesh()
    x=-.943;z=T+.009
    axis=(0,1,0)
    shape=[(-.019,.316),(.019,.316),(.026,.321),(.026,.395),(.02,.400),
           (-.02,.400),(-.026,.395),(-.026,.322)]
    for j,(lift,shrink) in enumerate(((-.00014,1),(.00163,1),(.00221,.978))):
        edge=m.verts((x+a*shrink,.358+(b-.358)*shrink,T+lift) for a,b in shape)
        if j:m.connect(last,edge,'Black')
        else:m.face(edge[::-1],'Black')
        last=edge
    m.face(edge,'Black')
    m.turn((x,.312,z),[(0,.0036),(.0008,.0052),(.0015,.00583),(.097,.00583),
            (.098,.0053),(.099,.00482)],'Iron',26,axis)
    for y in (.331,.388):
        m.box((x,y,T+.00368),(.0194,.0143,.00364),'Black')
        m.turn((x,y,z),[(-.0077,.00742),(-.00732,.00816),(-.0067,.00865),
               (.0067,.00865),(.00732,.00816),(.0077,.00742)],'Black',26,axis)
        for sign in LEGS:
            m.torus((x,y+sign*.0067,z),.00831,.00056,'Black',24,7,axis)
    m.turn((x,.353,z),[(.002,.00374),(.0057,.00444),(.0073,.00336),
                  (.0214,.0032),(.0254,.00462),(.0274,.002)],'Black',18)
    m.turn((x,.353,z+.025),[(-.004,.00356),(-.002,.00462),(.0028,.0047),
           (.006,.00414),(.016,.00567),(.018,.0064),(.020,.006),(.02183,.0032)],'Iron',22,(1,0,0))
    for j,(u,v) in enumerate(((-1,-1),(-1,1),(1,-1),(1,1))):
        screw(m,(x+u*.018,.358+v*.032,T+.0022),SCREW_IDS['slide'][j])
    m.out('yellow_slidebolt',par)


def lower_blue(par):
    """Keep the shared integer keys and shutter handles. Denser samples
    of the very same track around the easing and catch keep subframe
    motion on the rail pivot and avoid flattening the impact curve."""
    B.bake(par,B.door)
    for g in range(180,226):
        for sub in range(1,IMPACT_SUBSTEPS):
            frame=g+sub/IMPACT_SUBSTEPS
            mat=B.door(frame)
            par.location=mat.translation
            par.rotation_quaternion=mat.to_quaternion()
            for channel in ('location','rotation_quaternion'):
                par.keyframe_insert(channel,frame=B.lf(frame))
    B.linear(par)

def door(k):
    par=obj(k)
    if k=='blue' and B.STATE=='C':
        lower_blue(par)
    else:
        par.matrix_world=B.door(B.START,k)
    joinery(par,k)
    if k=='yellow': bolt(par)
    else:
        lockset(par,k)
        hinges(par,k)
    return par


def end_check(mesh,ring,pts,positive,ex,ey,local,axis,rng,cracked):
    """A real tapered check in a crosscut end. All the broken fibres
    are below the face and clear of the straight bearing on the beam."""
    insert=rng.choice((3,3,6,9)) if cracked else -1
    sign=1 if positive else -1
    def facing(seq):
        return seq if positive else seq[::-1]
    ids=[];uv=[]
    for j,corner in enumerate(ring):
        if j==insert:
            a=V(pts[j-1]);b=V(pts[j])
            t=(b-a).normalized()
            n=V((-t.y,t.x))
            start=a.lerp(b,rng.uniform(.23,.74))
            # Radial shrinkage toward a pith usually outside this board.
            lean=rng.uniform(-.52,.52)
            length=rng.uniform(.016,.037)
            width=rng.uniform(.00081,.00168)
            l=[];r=[];c=[]
            for z in (0.,.21,.28,.337,.48,.77,.79,1.):
                delta=length*z
                q=start+n*delta+t*(delta*lean+rng.uniform(-.00074,.00069))
                w=width*(1-z)**.671*rng.uniform(.57,1.25)
                if not w:
                    tip=mesh.verts([local(*q)])[0]
                    l.append((tip,q));r.append((tip,q));c.append(tip)
                else:
                    x=q-t*w;y=q+t*w
                    ca,cb,cc=mesh.verts([local(*x),local(*y),
                             local(*q)-axis*sign*w*(2.87 if z>0 else .001)])
                    l.append((ca,x));r.append((cb,y));c.append(cc)
            for ix,p in l+r[-2::-1]:
                ids.append(ix);uv.append((ex+p.x,ey+p.y))
            for i in range(1,len(c)):
                for path,forward,col in ((l,True,'Slot'),(r,False,'Split')):
                    face=[path[i][0],path[i-1][0],c[i-1]]
                    if i+1<len(c):face.append(c[i])
                    mesh.face(facing(face if forward else face[::-1]),col)
        ids.append(corner)
        uv.append((pts[j][0]+ex,pts[j][1]+ey))
    mesh.face(facing(ids),'Endgrain',False,facing(uv))


def timber(mesh,rng,centre,length,da,db,U,A,C,kerf=None,lip=False,
           pale=0,foot=False,sections=9):
    """Sawn stock. U along the grain, A and C the two cross-section
    directions (these need not be orthogonal, e.g. cut the feet level).
    Timber is cut *from* the texture. Each face uses a different strip."""
    mid=V(centre); U=V(U); A=V(A); C=V(C)
    m='Sawn'
    grade=pale+rng.uniform(-.168,.207)
    w=da*.5;h=db*.5;half=length*.5
    # A folded splinter on one arris and tool wander in the round-over.
    nick=rng.choice(range(4));pos=rng.uniform(-.9,.9)*half;rad=rng.uniform(.005,.021)
    gnaw=rng.uniform(.0009,.0043)
    stations=set(float(q) for q in np.linspace(-half+.008,half-.008,sections))
    if sections>6:
        for t in (-1,-.56,-.1,.18,.4,1):
            if abs(pos+t*rad)<half-.002:stations.add(pos+t*rad)
    cuts={}
    if kerf is not None:
        # One end of the circular saw over-ran the scrap board
        depth=rng.uniform(.012,.019)
        cuts={kerf-.0031:0,kerf-.00143:.0011,kerf-.00117:depth,
              kerf+.00104:depth,kerf+.00126:.0011,kerf+.0022:0}
        stations={q for q in stations if abs(q-kerf)>.004}
        stations.update(cuts)
    # Avoid a repeat between the shoulders of even the longest member.
    # A long section includes roughly 40 cm of photographed grain.
    # Drifting the start and direction of each strip avoids lining up knots
    # in the middle of adjacent boards. Don't disturb the carpentry seed.
    roll=random.Random(repr((SEED,tuple(centre),grade)))
    pitch=min(roll.uniform(.335,.470)/length,1)*roll.choice((-1,1))
    inset=abs(pitch)*half+.009
    offsets={j:(rng.uniform(.005+max(w,h),.494-max(w,h)),
                rng.uniform(inset,.5-inset)) for j in range(4)}
    dist=rng.uniform(.032,.114)
    heading=roll.uniform(-pi,pi)
    endaxis=cos(heading)*dist
    cy=sin(heading)*dist
    # The exposed corners are eroded along the grain. A wedge breaks
    # out of just one side of each chipped arris. Take the extra samples
    # from a separate seed, keeping the derived brace and foot locations.
    distress=random.Random(repr((SEED,'gouge',tuple(centre),grade)))
    notches=[]
    additions=set()
    if foot or sections==14:
        for j in range(3 if foot else 2):
            corner=(distress.choice((0,1)) if j==0 else distress.choice((0,1,2,3))) if foot else distress.choice((1,2))
            where=(distress.uniform(-.85,.8)*half if foot else
                   (1.-2*j)*(half-distress.uniform(.011,.046)))
            span=distress.uniform(.025,.077)
            size=distress.uniform(.0049,.0143)
            notches.append((corner,where,span,size))
            for off in [-1.,-.59,-.47,-.27,-.1,.09,.49,.62,1.]:
                at=where+off*span
                if abs(at)<half-.003 and all(abs(at-s)>.0003 for s in stations):
                    if kerf is None or abs(at-kerf)>.009:additions.add(at)
    for i,t in enumerate([-half,-half+.00176]+sorted(stations|additions)+[half-.00165,half]):
        bevelled=abs(t)>half-.0003
        e=.00149 if bevelled else 0.
        if t<-.5*half and foot:e+=max(0,-t-half+.021)*.06
        deep=cuts.get(t,0)
        pts=[]
        for ci,(ax,ay) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            picker=distress if t in additions else rng
            r=picker.uniform(.00163,.00439)
            chip=0.
            for c,at,span,size in notches:
                if c==ci and abs(t-at)<span:
                    chip+=size*(1.-abs((t-at)/span)**1.67)*distress.uniform(.69,1.15)
            if sections==14 and ci in (1,2):
                chip+=max(0.,1.-(half-abs(t))/.018)*distress.uniform(.002,.008)
            if ci==nick:r+=gnaw*max(0,1-abs(t-pos)/rad)
            if foot and t<.036-half:r+=picker.uniform(.001,.005)
            r+=chip
            if lip and ci==0:r=.00018
            if e:r*=1.13
            a=ax*(w-e-r)-(deep if ax>0 else 0.)
            b=ay*(h-e-r)
            for j in range(3):
                theta=ci*pi/2+j*pi/4
                d=.447*chip if j==1 else 0.
                # Leave two bearing patches square on the pivot arris.
                # Elsewhere even this lip is rounded off a fraction.
                if lip and ci==0 and j==1 and .028<abs(t)<.162 and not deep:
                    pts.append((a+r,b+r))
                    continue
                pts.append((a+r*cos(theta)-ax*d,b+r*sin(theta)-ay*d))
        ring=mesh.verts(mid+U*t+A*a+C*b for a,b in pts)
        if i==0:
            mesh.member=grade-.13
            end_check(mesh,ring,pts,False,endaxis,cy,
                      lambda a,b:mid-U*half+A*a+C*b,U,roll,sections==14)
        else:
            for j in range(12):
                corner=j%3!=0
                plane=((j+1)//3)%4
                delta=abs(deep-last_d)
                nu,nv=offsets[plane]
                uv=[(nu+sec[k][0 if plane%2 else 1],nv+z*pitch)
                    for sec,k,z in [(prev,j-1,prev_t),(prev,j,prev_t),(pts,j,t),(pts,j-1,t)]]
                cut=deep>.005 and last_d>.005
                mesh.member=grade+.072*corner+(.061 if bevelled else 0)
                mat='Slot' if cut and plane==0 else m
                if corner or bevelled:mesh.pale_corners.append(len(mesh.f))
                mesh.face([last[j-1],last[j],ring[j],ring[j-1]],mat,
                          corner and delta<.002,uv)
        last=ring;prev=pts;prev_t=t;last_d=deep
    mesh.member=grade-.071
    end_check(mesh,ring,pts,True,endaxis,cy,lambda a,b:mid+U*half+A*a+C*b,U,roll,
              sections==14 or (sections==7 and not foot and roll.random()<.39))
    mesh.member=0

def nail(m,point,axis,rng,r=.0043):
    """Flattened head, steel bright only on the lip. Leave a thin collar
    of rust, sometimes a neighbouring hole from an earlier fixing."""
    p=V(point);u,v,w=frame(axis)
    rng2=random.Random(repr((SEED,tuple(p))))
    r*=rng2.uniform(.84,1.13)
    mesh_stain(m,p,u,v,w,r,rng2)
    t=rng2.uniform(-1.,1.)
    normal=(w+u*.06*t+v*.038).normalized()
    mat=rng.choice(('Iron','Iron','Black','Oxide'))
    m.turn(p-normal*.001,[(0,r*.88),(.00115,r),
          (.00164,r*.958),(.00191,r*.77),(.00198,r*.57)],mat,12,normal,
          flute=lambda z,a:r*(.061*cos(2*a+t)+.057*sin(4*a+.511)))

def mesh_stain(m,p,u,v,w,r,rg):
    # A spalled ring around the head, extremely shallow to sit in the wood.
    hull=[]
    for i in range(16):
        a=2*pi*i/16
        radius=r*rg.uniform(1.25,1.974)
        hull.append(p+(u*cos(a)+v*sin(a))*radius-w*.00014)
    contact=m.verts(hull)
    last=m.verts([q.lerp(p,.23)+w*.00035 for q in hull])
    m.connect(contact,last,'Split')
    m.face(last,'Oxide' if rg.random()>.5 else 'Split')
    if rg.random()<.13:
        hole=p+u*rg.uniform(.010,.015)+v*rg.uniform(-.005,.006)
        m.turn(hole,[(-.00049,.00268),(.00015,.00255),(.00023,.00184)],'Slot',8,w)

def check_plate(g,studs,side,u,rng):
    # Cheeks clasp both splayed shoulders just under the beam.
    y=side*(u+.044)
    length=.204+rng.uniform(-.006,.006)
    z=H-B.BEAM[2]-.056
    # The ends were sawn with a handsaw, then knocked about on the tiles.
    hand=random.Random(repr((SEED,u,side)))
    dull=hand.uniform(.003,.009)
    profile=[(-length*.5,-.055+dull),(-length*.5+dull,-.055),(.039,-.055),
             (length*.5-.004,-.054),(length*.5,-.051),(.083,.012),
             (.072+hand.uniform(-.004,.006),.054),(.024,.055),
             (-.068+hand.uniform(-.005,.004),.055),(-.073,.049)]
    patina=random.Random(repr(('trestle',SEED,u,side)))
    # Keep nail centres on the flat. Lose a few fibres from the bottom
    # edge and split the end where the fixing has drawn the cheek tight.
    length2=length*.5
    amount=patina.uniform(.004,.011)
    across=patina.uniform(-.063,.037)
    nick=[(across-.018,-.055),(across-.009,-.053),
          (across,-.055+amount),(across+.012,-.056+amount*.59),
          (across+.023,-.055)]
    profile[2:3]=nick
    if patina.random()<.74:
        v=patina.uniform(-.026,.011)
        p=length2-(v+.051)*.27
        gap=patina.uniform(.024,.068)
        profile[-5:-5]=[(p,v-.0023),(p-.018,v-.00142),
             (p-gap*.69,v+.00121),(p-gap,v+.0002),(p-gap*.69,v+.00227),
             (p-.017,v+.00128),(p-.001,v+.00283)]
    def sideface(offset):
        return g.verts([(x,y+offset,z+v) for x,v in profile])
    ring=sideface(.010);rear=sideface(-.010)
    off=rng.uniform(.10,.405)
    g.member=patina.uniform(-.296,.081)
    for j in range(len(profile)):
        face=[ring[j-1],ring[j],rear[j],rear[j-1]]
        q=abs(profile[j][0]-profile[j-1][0])<abs(profile[j][1]-profile[j-1][1])
        if q:
            g.face(face,'Endgrain',False,[(g.v[i][1]-y+.41*(off-.243),g.v[i][2]-z+.068) for i in face])
        else:
            g.face(face,'Sawn',False,[(g.v[i][1]-y+off,g.v[i][0]+.25) for i in face])
    for face in (ring[::-1],rear):
        g.face(face,'Sawn',False,[(g.v[i][2]-z+off,g.v[i][0]+.25) for i in face])
    g.member=0.
    for s in LEGS:
        for a in (-.029,.031):
            x=s*(.05-a*.224)+hand.uniform(-.007,.007)
            h=z+a+hand.uniform(-.008,.006)
            nail(studs,(x,side*(u+.054),h),(0,side,0),rng)
            # A hairline split in the cheek follows a nail driven
            # too near the end. Staining wicks out along the split.
            if side==1 and (a<0. or s<0) and patina.random()<.71:
                dist=patina.uniform(.013,.022 if a>0 else .028)
                on=V((x,side*(u+.054),h))
                curve=[]
                for j in range(7):
                    t=j/6
                    curve.append(on+V((s*t*dist,.000012,
                                     patina.uniform(-.00048,.00048)-.00082*t*t)))
                studs.line(curve,(.00074,.00063,.00042,.00049,.00022,.00015,.00003),'Split',5)

def drip(g,leg,rng,index):
    """A brush rested on this trestle. Thin, irregular film down the
    outer face, with a bead where it lost speed and caught on a rough fibre."""
    m=('Primer','OldBlue','Primer','Primer','OldRed')[index]
    top=(.665,.431,.528,.615,.541)[index]
    y=rng.uniform(-.015,.009)
    end=top-rng.uniform(.112,.223)
    n=V((DRIPS[index][1],0,0))
    def splash(z,c,w,h):
        xy=[(cos(2*pi*i/11)*w*rng.uniform(.84,1.16),sin(2*pi*i/11)*h*rng.uniform(.84,1.16)) for i in range(11)]
        if n.x<0:xy.reverse()
        rim=g.verts(V(leg(z+j,c+i)) for i,j in xy)
        mid=g.verts(V(leg(z+j*.66,c+i*.64))+n*.00064 for i,j in xy)
        g.connect(rim,mid,m)
        g.face(mid,m)
    for shift,amp in ((0,1),(.005,.64),(.010,.17)):
        count=int(38*amp)+6
        length=(top-end)*amp
        center=y+shift
        for j in range(count+1):
            rate=j/count
            z=top-length*rate
            wt=amp*(.0014+max(.0,1-rate*9)*.0027)
            if j>=count-1:wt*=1.6
            center+=rng.uniform(-.0004,.0004)
            ring=g.verts(V(leg(z,center+wt*t*rng.uniform(.8,1.25)))+n*h
                         for t,h in [(-1,.0),(-.57,.00044),(.3,.00063),(1,0)])
            if j:
                for b in range(3):
                    ids=[prev[b],ring[b],ring[b+1],prev[b+1]]
                    g.face(ids if n.x>0 else ids[::-1],m,True)
            prev=ring
        splash(z,center,.00235*amp,.0047*amp)
        splash(top,shift+y,.006*amp,.009*amp)
    for j in range(18):
        r=rng.uniform(.0005,.0017)
        splash(top-rng.uniform(-.012,.12),y+rng.uniform(-.014,.017),r,r*rng.uniform(.8,2.1))

def wedge(g,x,y):
    """Shim under a short foot, blunt end split by the hammer."""
    q=V((x,y,0))
    shape=[(-.050,-.041),(.072,-.039),(.074,-.011),(.064,-.010),(.074,-.009),
           (.075,.022),(.071,.043),(-.051,.040)]
    bottom=g.verts(q+V((a,b,0.)) for a,b in shape)
    top=g.verts(q+V((a,b,.008+.04*a)) for a,b in shape)
    for i in range(len(shape)):
        face=[bottom[i-1],bottom[i],top[i],top[i-1]]
        g.face(face,'Repair',False,[(g.v[j][2],g.v[j][0]) for j in face])
    for face in (bottom[::-1],top):
        g.face(face,'Repair',False,[(g.v[j][1],g.v[j][0]) for j in face])

def opening_stop(par,index,spread,yleg):
    """On the first pair a short old chain still limits the opening.
    Hang alternating iron links by arc length between two buried staples."""
    h=(.304,.348)[index]
    sag=(.031,.044)[index]
    y=yleg+(.013 if index else -.008)
    face=spread+(.036-spread)*h/(H-B.BEAM[2])-.0355
    span=face-.009
    arch=np.linspace(-span,span,121)
    rise=sag*((arch/span)**2-1)
    length=np.r_[0,np.cumsum(np.hypot(np.diff(arch),np.diff(rise)))]
    n=2*round((length[-1]/.016-1)/2)+1
    pitch=length[-1]/n
    g=Mesh()
    for sign in LEGS:
        # The legs splay. Each arm of the staple is driven well into
        # the inner face, leaving only its round shoulder exposed.
        pts=[(sign*x,y+t,h) for x,t in (
             (face+.009,-.005),(face-.004,-.005),(face-.0074,-.0033),
             (span,0),(face-.0074,.0033),(face-.004,.005),(face+.009,.005))]
        g.line(pts,.00168,'Black',8)
    rng=random.Random(750+index)
    for j in range(n):
        pos=(j+.5)*pitch
        x=np.interp(pos,length,arch)
        z=h+np.interp(pos,length,rise)
        at=V((x,y,z))
        tangent=V((1,0,2*x*sag/span**2)).normalized()
        angle=(.5*pi if j%2 else 0)+rng.uniform(-.12,.14)
        up=tangent.cross(V((0,1,0)))*cos(angle)+V((0,1,0))*sin(angle)
        small=.00478
        a=pitch*.5+.00146-small
        path=[]
        for s in LEGS:
            for k in range(9):
                angle=pi*(k/8-.5)
                path.append(at+tangent*(s*(a+small*cos(angle)))+
                            up*(s*small*sin(angle)))
        g.line(path,.00149,'Iron' if j in (1,n-3) else 'Black',7,True)
    return g.out('iron_chain_%d'%(index+1),par),y,h

def chain_kick(link,y,h):
    # The two staples are fixed to the wood. The loose span rocks about
    # the line between them after the beam takes the door. X shear comes
    # from the parent horse's Shudder key. Store the other two components
    # of a small rotation explicitly so the links keep their lengths.
    lateral=link.shape_key_add(name='DOORS_Swing',from_mix=False)
    lateral.slider_min=-1.
    vertical=link.shape_key_add(name='DOORS_Rise',from_mix=False)
    for i,vertex in enumerate(link.data.vertices):
        if i<112:continue  # driven ends
        off=vertex.co-V((0,y,h))
        lateral.data[i].co+=V((0,-off.z,off.y))
        vertical.data[i].co-=V((0,off.y,off.z))
    for f,angle in ((222.5,0.),(223.,0.),(224.,-.067),(225.,-.143),
                    (225.7,-.162),(226.6,-.109),(228.,.033),(229.4,.075),
                    (230.4,.06),(232.2,-.018),(233.4,-.031),(235.5,.006),
                    (236.6,.015),(238.,0.)):
        lateral.value=sin(angle)
        vertical.value=1.-cos(angle)
        lateral.keyframe_insert('value',frame=B.lf(f))
        vertical.keyframe_insert('value',frame=B.lf(f))

def horse_impact(par):
    # Flex in the nailed shoulders, then the rack reverses as the feet take
    # the load. The deck follows B.door exactly (2.58 mm above the beam
    # centre at g224). The beam returns by 2 mm without striking it twice.
    # Use a linear shear at the shoulders. A rigid rotation of a horse
    # would move its feet through the floor at either end of the swing.
    shear=[]
    for m in par.children:
        m.shape_key_add(name='DOORS_Settled')
        m.data.shape_keys.name=m.name+'_flex'
        key=m.shape_key_add(name='DOORS_Shudder',from_mix=False)
        key.slider_min=-1.
        for v in key.data:
            v.co.x+=.003*v.co.z
        shear.append(key)
    for g,tilt,lift in [(222,0,0),(223,0,0),(223.24,-.049,-.00035),
                        (223.72,-.145,.00136),(224,-.098,.0020),
                        (224.62,.087,.0012),(225,.059,.00041),
                        (225.49,-.031,.00024),(226,0,0),(227,0,0)]:
        for key in shear:
            key.value=sin(radians(tilt))/.003
            key.keyframe_insert('value',frame=B.lf(g))
        par.scale.z=1+lift/H
        par.keyframe_insert('scale',index=2,frame=B.lf(g))

def sawhorse(index,xc):
    par=obj('horse_%d'%(index+1),loc=(xc,CROSS,0))
    sticks=Mesh();fixings=Mesh();brace=Mesh();paint=Mesh()
    rng=random.Random(SEED+79*index)
    # Other horses are a little out of square on the tiles, but the first
    # sharp shoulder must stay on its surveyed pivot.
    if index>0:par.rotation_euler.z=radians(HORSE_YAW[index])
    bw,bl,bh=B.BEAM
    timber(sticks,rng,(0,0,H-bh*.5),bl,bh,bw,(0,1,0),(0,0,1),(1,0,0),
           kerf=KERFS.get(index),lip=index==0,sections=14)
    yleg=.319+rng.uniform(-.006,.007)
    spread=.213+rng.uniform(-.013,.012)
    for side in LEGS:
        check_plate(brace,fixings,side,yleg,rng)
    for sign in LEGS:
        x=sign*spread
        top=sign*.036
        z=H-bh
        slope=(top-x)/z
        for side in LEGS:
            y=side*yleg
            foot=.008 if (index,sign,side)==SHIM else 0.
            start=len(sticks.v)
            angle=(slope,0,1)
            bright=.181 if (index,sign,side)==(2,-1,1) else 0
            timber(sticks,rng,(x+slope*(z+foot)*.5,y,(z+foot)*.5),z-foot,
                   .071,.070,angle,(1,0,0),(0,1,0),pale=bright,foot=True,
                   sections=12 if index<2 else 7)
            if foot>0:
                wedge(brace,x,y)
                # Match the sawn toe to the top face of the packing piece.
                for j in range(start,len(sticks.v)):
                    ax,ay,az=sticks.v[j]
                    amount=max(0.,min(1.,(.046-az)/.032))
                    sticks.v[j]=(ax,ay,az+.04*(ax-x)*amount)
            if (index,sign,side) in DRIPS:
                drip(paint,lambda h,j:(x+slope*h+.03535*sign,y+j,h),
                     rng,DRIPS.index((index,sign,side)))
        t=.201+rng.uniform(-.017,.017)
        stem=x+slope*t+sign*.0494
        timber(sticks,rng,(stem,0,t),yleg*2+.116,.063,.029,(0,1,0),(slope,0,1),(1,0,0),
               pale=-.056,sections=7)
        for side in LEGS:
            for dz in (-.012,.014):
                nail(fixings,(stem+slope*dz+sign*.01444,side*yleg+rng.uniform(-.01,.01),t+dz),
                     (sign,0,-sign*slope),rng)
    sticks.out('horse_timber_%d'%(index+1),par)
    brace.out('horse_cheeks_%d'%(index+1),par,.0015)
    fixings.out('horse_nails_%d'%(index+1),par)
    paint.out('horse_drips_%d'%(index+1),par)
    if index<2:
        chain=opening_stop(par,index,spread,yleg)
        if index==1 and B.STATE=='C':
            horse_impact(par)
            chain_kick(*chain)
    return par

def green_enamel():
    g=Surface(MATS['BottleGreen'])
    island=g.noise(g.xyz,32,4,.68,.30)
    pore=g.noise(g.xyz,397,3,.64)
    coarse=g.noise(g.xyz,6,3,.59)
    z=g.split(g.xyz)[2]
    splash=g.ramp(z,.115,.013)
    bright=g.mix(coarse,'31644C','70A284')
    bright=g.modulate(bright,g.add(.84,g.mul(island,.33),g.mul(splash,-.26)))
    scar=g.ramp(g.add(g.mul(island,.9),g.mul(pore,.61),g.mul(splash,.18)),1.016,1.121)
    # Shoes have scuffed the upper half of the hoop. Small losses on the
    # rolled edge of the seat, especially where the pan has been dented.
    v=g.vector(g.xyz,(1,1,0))
    r=g.node('VectorMath','Distance from seat centre')
    r.operation='LENGTH'
    g.put(r.inputs[0],v)
    radius=r.outputs['Value']
    shoe=g.mul(g.ramp(radius,.161,.174),g.mul(g.ramp(z,.159,.166),g.ramp(z,.189,.171)))
    bead=g.mul(g.ramp(radius,.149,.159),g.ramp(z,.412,.428))
    touch=g.add(shoe,bead)
    skin=g.ramp(g.add(g.mul(island,.977),g.mul(pore,.496),g.mul(touch,.254)),1.124,1.202)
    col=g.mix(g.mul(touch,.255),bright,'93876A')
    col=g.mix(scar,col,'554339')
    g.set('Base Color',g.mix(skin,col,'A29683'))
    g.set('Roughness',g.add(.289,g.mul(island,.262),g.mul(scar,.27),g.mul(touch,-.091)))
    g.set('Metallic',g.add(.14,g.mul(scar,.52),g.mul(skin,.65)))
    g.bump(g.add(g.mul(pore,.331),g.mul(island,.29),g.mul(scar,-.39),g.mul(skin,-.52)),.354)
    g=Surface(MATS['Rubber'])
    n=g.noise(g.xyz,332,3,.65,.18)
    wear=g.ramp(g.split(g.xyz)[2],.017,.001)
    col=g.mix(wear,'272522','584436')
    g.set('Base Color',g.modulate(col,g.mad(n,.95,.48)))
    g.bump(n,.38)

def stool_chip(g,p,azimuths,axis,rng):
    # Actual enamel lost at the three most knocked-about feet
    u,v,w=frame(axis)
    for theta,length,r in azimuths:
        points=[]
        q=V(p)
        for i in range(16):
            a=2*pi*i/16
            angle=theta+.401*cos(a)*rng.uniform(.7,1.29)
            h=length*sin(a)*rng.uniform(.59,1.25)
            points.append(q+(u*cos(angle)+v*sin(angle))*r+w*h)
        ids=g.verts(points)
        center=g.verts([q+(u*cos(theta)+v*sin(theta))*(r+.00001)])[0]
        for i in range(len(points)):
            g.face((ids[i-1],ids[i],center),'Iron' if i<6 else 'Oxide')

def green_stool():
    x,y,h=B.STOOL
    par=obj('stool',loc=(x,y,0))
    g=Mesh()
    m='BottleGreen'
    green_enamel()
    # Rolled hem and pressed ribs around a flat seat. Slightly dented rim.
    profile=[(-.029,.151),(-.032,.155),(-.032,.159),(-.030,.160),
        (-.0265,.1598),(-.024,.157),(-.018,.1566),(-.014,.157),
        (-.009,.1575),(-.005,.157),(-.002,.154),(0,.149),(0,.142),
        (-.0004,.14),(-.00195,.138),(-.0022,.135),(-.002,.133),(-.0005,.130),
        (0,.128),(0,.115),(0,.097)]
    g.turn((0,0,h),profile,m,80,
        flute=lambda z,a:-.0016*exp(-((a-1.41)/.106)**2)*(max(0,-z/.032)))
    g.torus((0,0,h-.025),.157,.0014,m,72,7)
    ringh=.158
    ringr=.176
    g.turn((0,0,ringh),[(.0076*sin(t*pi/6),ringr+.0076*cos(t*pi/6)) for t in range(12)],
           m,104,flute=lambda z,a:-.0021*exp(-((a-5.757)/.144)**2),closed=True)
    rng=random.Random(SEED+3)
    for j in range(STOOL_LEGS):
        a=j*2*pi/STOOL_LEGS+.34
        def leg(r,z):
            return V((r*cos(a),r*sin(a),z))
        # The tube bends under the thin pan and is spot-welded to it.
        axis=leg(.117,h-.045)-leg(.183,.012)
        path=[leg(.183,.012),leg(.154,.216),leg(.129,.368),leg(.121,h-.056),
              leg(.114,h-.045),leg(.107,h-.039),leg(.098,h-.038),leg(.071,h-.038)]
        g.line(path,.0114,m,18)
        # Ferrule canted to meet the tube but worn flat against the floor.
        start=len(g.v)
        g.turn(leg(.1846,0),[(0,.012),(.001,.014),(.005,.0146),(.017,.0144),
                 (.018,.0134),(.019,.0143),(.0225,.0142),(.024,.011)],'Rubber',24,axis)
        for i in range(48):
            x,y,z=g.v[start+i]
            g.v[start+i]=(x,y,(i//24)*.001)
        g.turn(leg(.161,ringh-.009),[(0,.0115),(.003,.0128),(.014,.0132),(.018,.0112)],m,14,axis)
        # Pooled enamel over the weld where hoop meets tube.
        g.torus(leg(.162,ringh-.004),.01252,.00118,m,24,6,axis)
        g.torus(leg(.160,ringh+.006),.01276,.00109,m,24,6,axis)
        if j in STOOL_CHIPS:
            stool_chip(g,leg(.1795,.037),[(a+.14,.009,.01146),(a-.71,.0042,.01145)],axis,rng)
        g.turn(leg(.121,h-.0336),[(0,.011),(.002,.012),(.004,.01)],'Iron',14)
    g.out('green_seat',par)

def bench_split(g,metal,length,width,z):
    # A single plank split on a latewood line from the eastern end.
    l=length*.5; w=width*.5
    parts=[(-l+.006,-w),(-.103,-w+.0009),(.34,-w),(l-.006,-w+.003),(l,-w+.01),
           (l,.064),(.678,.063),(.656,.065),(.641,.064),(.614,.068),(.594,.069),
           (.581,.068),(.566,.070),(.539,.069),(.512,.072),(.468,.0723),
           (.423,.075),(.408,.079),(.431,.0769),(.465,.074),(.533,.073),(.556,.074),
           (.589,.072),(.615,.073),(.658,.069),(l,.070),
           (l,w-.013),(l-.006,w-.005),(l-.016,w),(.003,w-.0015),
           (-.64,w-.001),(-l+.008,w),(-l,w-.006),(-l,-w+.008)]
    g.poly(parts,z-.043,.043,'Sawn')
    # Longitudinal grain on the seat and each long edge.
    g.uv.clear()
    for fi,face in enumerate(g.f):
        pts=[g.v[j] for j in face]
        dx=max(p[0] for p in pts)-min(p[0] for p in pts)
        if fi<len(parts) and dx<.005:
            g.m[fi]='Endgrain'
            g.uv.extend((y,t-z+.057) for x,y,t in pts)
        elif fi<len(parts):
            g.uv.extend((t-.33,.25+x*.32) for x,y,t in pts)
        else:g.uv.extend((.24+y,.25+x*.321) for x,y,t in pts)
    for idx,x in enumerate(BENCH_DOGS):
        # Flat iron dogs, peened down flush.
        metal.line([(x,.043,z-.014),(x,.043,z-.003),(x,.045,z-.0014),
                    (x+.004,.091,z-.00138),(x+.004,.094,z-.004),
                    (x+.004,.094,z-.018)],.00185,'Black' if idx else 'Iron',9)
    for sx in LEGS:
        for sy in LEGS:
            metal.turn((sx*.487,sy*.092,z-.0005),[(0,.0058),(.00056,.0058),
                       (.00065,.0037)],'Oxide',12)

def plank_bench():
    x,y,z=B.BENCH
    par=obj('bench',loc=(x,y,0))
    d,w=B.BENCH_SIZE
    rng=random.Random(SEED+2)
    g=Mesh();top=Mesh();pins=Mesh()
    bench_split(top,pins,d,w,z)
    for a in LEGS:
        for b in LEGS:
            timber(g,rng,(a*.513,b*.103,.1815),.363,.054,.053,(-a*.144,-b*.061,1),
                   (1,0,0),(0,1,0),foot=True,sections=6)
        timber(g,rng,(a*.486,0,z-.065),.269,.044,.081,(0,1,0),(0,0,1),(1,0,0),sections=5)
        for b in LEGS:
            nail(pins,(a*.486,b*.135,z-.065),(0,b,0),rng)
        # Housed crosspiece between the two feet, with a long tie on top.
        timber(g,rng,(a*.522,0,.111),.174,.042,.035,(0,1,0),(0,0,1),(1,0,0),sections=5)
        for b in LEGS:
            nail(pins,(a*.549,b*.095,.111),(a,0,.144),rng)
        nail(pins,(a*.522,0,.197),(0,0,1),rng)
    timber(g,rng,(0,0,.1645),1.105,.042,.065,(1,0,0),(0,1,0),(0,0,1),sections=7)
    g.out('bench_frame',par)
    pins.out('bench_dogs',par)
    top.out('bench_seat',par,.0012)

def impact_dust():
    """A short puff at the two beam ends. Ejected fines slow in the air,
    heavier flecks rebound off the head rail. Shape keys, no particle cache."""
    rng=np.random.default_rng(SEED+221)
    n=N_DUST
    u=rng.random
    layer=u(n)
    coarse=layer>.964
    south=layer<.71
    sign=np.where(south,-1.,1.)
    # Start outside the long edges, on the protruding ends of the beam.
    x=B.TRESTLES[1]+(u(n)-.5)*.072
    y=CROSS+sign*(.403+.017*u(n))
    z=H+.0004+u(n)*.0017
    x[coarse]=B.EAST['blue']-L+.055+.103*u(n)[coarse]
    y[coarse]=CROSS-.231+.478*u(n)[coarse]
    z[coarse]=B.TOP+.0005
    orig=np.array((x,y,z)).T
    # The jet has a denser centre. The handful of large flecks at the top
    # follow a much shorter arc and have a stronger gravity term.
    # The air escaping between the faces separates into small clumps,
    # some moving almost together under a much sparser spray of grit.
    sheet=rng.integers(0,18,n)
    curl=rng.normal(0,.46,(18,3))[sheet]
    curl[coarse]=0.
    eddy_x=rng.normal(0,.17,18)[sheet]
    eddy_z=rng.normal(0,.22,18)[sheet]
    shift=u(n)
    v0=np.array((rng.normal(-.06,.421,n),sign*(.18+.94*u(n)),
                 (.38+1.74*shift)*(.58+.73*u(n)))).T
    v0[~coarse,0]=v0[~coarse,0]*.69+eddy_x[~coarse]
    v0[~coarse,2]=np.maximum(.221,v0[~coarse,2]+eddy_z[~coarse])
    # Dust is forced hardest out of the gap at the trailing (west)
    # arris. A little of that jet rises above the worker's sleeve.
    jet=(~coarse)&south&(orig[:,0]<B.TRESTLES[1]+.013)
    v0[jet,0]-=.49
    v0[jet,2]*=1.47
    v0[coarse,:2]*=.203
    v0[coarse,2]=.29+.65*u(n)[coarse]
    drag=np.where(coarse,2.1,8.8+13.5*u(n))[:,None]
    final=np.array((-.049+u(n)*.084,sign*(.09+u(n)*.14),-(.081+.239*u(n)))).T
    final[coarse,:2]=0
    final[coarse,2]=-9.81/2.1
    radii=np.where(coarse,.00047+.00132*u(n)**2,.000361+.000677*u(n)**2.1)
    spawn=223.002+np.where(coarse,.12*u(n),.59*u(n)**2)
    span=np.where(coarse,4.3+u(n)*1.3,6.+u(n)*5.8)
    # Slightly flattened tetrahedra, local long axis changes as they tumble.
    shape=np.array([[.91,.56,-.31],[-1.16,.35,-.39],[.2,-1.26,-.29],[0,.02,.85]])
    shape=shape[None,:,:]*radii[:,None,None]
    spin=(u(n)-.5)*1.94
    phase=u(n)*2*pi
    def pose(g):
        t=np.maximum(g-spawn,0.)
        tsec=t[:,None]/B.FPS
        q=orig+final*tsec+(v0-final)*(1-np.exp(-drag*tsec))/drag
        q+=curl*tsec*tsec/(.142+tsec)*.398
        # Never curl back through the long stile.
        q[~coarse,1]=CROSS+sign[~coarse]*np.maximum(.402,np.abs(q[~coarse,1]-CROSS))
        f=np.clip((span-t)/(span*.69),0,1)*np.clip(t/.39,.017,1.)
        # Seat the heavy grit back on the moving head rail, at the
        # current height of the tilted paint rather than a fixed floor.
        tilt=radians(B.at(B.DOOR_TILT,g)[0])
        cx,_,cz=B.door(g).translation
        rail=cz+(cx-q[coarse,0])*math.tan(tilt)+T/cos(tilt)
        q[coarse,2]=np.maximum(rail+radii[coarse]*f[coarse]*1.246,q[coarse,2])
        a=phase+t*spin
        X,Y,Z=np.moveaxis(shape,2,0)
        p=np.empty_like(shape)
        p[:,:,0]=np.cos(a[:,None])*X-np.sin(a[:,None])*Z
        p[:,:,1]=Y
        p[:,:,2]=np.sin(a[:,None])*X+np.cos(a[:,None])*Z
        return (q[:,None,:]+p*np.maximum(.017,f[:,None,None])).astype(np.float32).reshape(-1,3)
    m=Mesh()
    m.verts(pose(223))
    for j in range(n):
        col='Dust' if shift[j]<.72 else ('Primer' if j%2 else 'Scuff')
        for face in ((0,2,1),(0,1,3),(1,2,3),(2,0,3)):
            m.face([4*j+i for i in face],col)
    cloud=m.out('dust_at_touchdown')
    cloud.visible_shadow=False
    cloud.shape_key_add(name='DOORS_Rest')
    cloud.data.shape_keys.name='DOORS_airborne'
    for g in range(224,236):
        shape_key=cloud.shape_key_add(name='DOORS_g%d'%g,from_mix=False)
        shape_key.data.foreach_set('co',pose(g).ravel())
        for i,value in ((g-1,0),(g,1),(g+1,0)):
            shape_key.value=value
            shape_key.keyframe_insert('value',frame=B.lf(i))
    B.linear(cloud.data.shape_keys)
    for i,h in ((222.75,True),(222.98,False),(235.15,False),(235.45,True)):
        cloud.hide_render=h
        cloud.keyframe_insert('hide_render',frame=B.lf(i))
    # SUMMER_ENTRY keys the other meshes. Here the object is invisible
    # until impact, including every frame of the opening whip.

def build():
    """Build only the state requested by base. No light or render changes."""
    global COLL
    COLL=B.collection(ID)
    MATS.clear()
    if B.STATE not in ('C','D'):return
    make_materials()
    for k in LEAVES:door(k)
    for i,x in enumerate(B.TRESTLES[:N_HORSES[B.STATE]]):
        sawhorse(i,x)
    if B.STATE=='D':
        green_stool()
        plank_bench()
    else:
        impact_dust()
    arrange_shaders()
