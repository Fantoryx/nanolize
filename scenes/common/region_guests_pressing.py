"""Drape corrections for the three guests. Pleat coordinates are in mm
on the fitted pattern, with curves running out to tapered ends."""
from math import hypot
import numpy as np
from region_guests import B,hk,GARDENER,HOST,GRAN
from region_guests_fabric import fade,norm,fair,vertex_float,boundary

# A diagonal pocket with the pull running down from the side opening,
# longer relaxed folds on the leg, and compression behind the knee.
CHINOS=[
 (-68,991,13,866,1.,9.2,4.5),(-60,975,14,869,-1.4,6.7,3.2),
 (51,988,-46,879,14,17,-9.6),(46,963,-103,845,5,13,-6.7),
 (29,958,-59,830,-6,13,7.),(-115,908,-21,845,-7.2,14,6.8),
 (-119,891,-61,863,-4,8.3,-3.9),(-114,853,-21,627,8,16,-7.9),
 (-62,765,-12,556,-7,14,6.8),(-9,747,16,557,5,17,-6.7),
 (63,847,19,718,-18,16,8.3),(67,837,27,794,-1,9,6.6),
 (58,548,-78,659,17,15,-9.1),(55,597,-7,594,7,12,7.8),
 (67,582,-32,535,10,15,8.6),(53,529,-51,571,3,12,7.1),
 (52,506,-67,458,-9,14,-7.6),(53,485,-8,456,-5,8,-6.7)]

# Start, end, deflection of centre, width of return, height of ridge.
# Signed height controls the side on which the material folds under.
SCOOP=[
(-145,1263,-40,1333,6.5,9.1,4.8),
(-146,1263,-24,1306,-5.,8.3,4.2),
(-158,1251,-92,1262,3.,5.,3.1),
(-128,1246,-47,1266,-4.1,7.,2.9),
(-116,1366,-80,1304,2.,6.1,2.6),
(-79,1367,-55,1326,.6,4.8,1.5),
(71,1378,57,1284,-6.,7.,3.7),
(128,1329,98,1252,-6.,6.7,4.2),
(138,1272,42,1208,8.6,11.,4.9),
(154,1265,86,1214,-4.,7.3,4.1),
(147,1232,101,1200,-.8,6.4,2.7),
(147,1220,61,1164,-2.,8.5,3.),
]
TUCK=[
(-149,1034,-7,1106,11.,11.,-9.4),
(-162,1082,-59,1126,6.3,9.,-7.1),
(-157,1123,-70,1138,4.,7.,-4.5),
(-123,1044,-73,1063,-2.,6.,4.3),
(-88,1013,-14,1052,-5.,5.8,-5.2),
(-91,1019,-31,1098,3.,8.,6.9),
(-66,1014,-31,1066,5.,6.5,4.2),
(-42,1005,-40,1049,-2.6,5.,-4.4),
(-32,995,-12,1115,7.,7.7,6.7),
(-17,994,14,1067,6.,5.4,4.6),
(4,995,14,1043,3.,5.2,-4.),
(26,1001,29,1161,-11.,10.7,-7.9),
(30,1028,12,1111,-4.,6.7,-4.9),
(56,1006,76,1079,-3.,7.,-7.1),
(85,992,70,1169,7.,11.,-9.4),
(103,1008,83,1112,2.,6.,-5.),
(148,1014,108,1138,7.2,10.,-6.4),
(153,1104,72,1148,-3.,9.,6.),
(144,1134,66,1158,3.,7.1,4.1),
(151,1152,93,1183,1.8,5.,4.2),
]
# Pulling on the right sleeve drags the front of the blouse diagonally.
BLOUSE=[
(-183,1166,-45,1249,7,12,9),(-169,1161,34,1216,-8,11,7),
(-167,1155,-37,1172,5.5,8,6),(-189,1136,-109,1161,1.6,7,6),
(-187,1119,13,1086,-10.,13.,-9.5),(-176,1080,-99,1089,4.,9.,-6.),
(-168,1017,20,1052,12,15,9),(-140,971,-55,1063,1,13,8),
(-161,892,-77,1026,4,12,8),(-132,846,-51,998,-11,16,10.5),
(-122,835,-64,943,-3,10,-8),(-34,826,-58,1011,4,16,-10),
(40,847,45,1069,-13,17,-9.5),(64,877,65,1001,7,12,-8),
(148,935,-54,952,-19,11,-9.5),(143,981,31,1007,4,11,-7.1),
(154,1011,33,1047,4,12,-7.1),(133,1029,78,1055,-2,7,-5),
(164,1138,101,1194,-3,9,-6.9),(158,1168,43,1258,-12.,14.,5.1),
(-72,1313,-90,1234,-7,7,4),(79,1288,50,1221,-6,10,3.8)]
# Seen mostly in profile. These run around the side onto the back panel.
BEARER=[
(-139,1443,39,1484,9,13,8),(-134,1431,114,1350,-17,17,-9.5),
(-119,1394,24,1343,-2.,12,-7.5),(-117,1364,-27,1334,3,8,-6),
(-150,1325,47,1138,19,16,-11),(-113,1195,13,1105,6,14,7),
(132,1276,-18,1163,-11,11,9.5),(143,1231,3,1122,3,9,7.7),
(112,1205,71,1066,8,17,8.4),(126,1095,-13,1072,8.6,11,-8.3),
(-73,1128,-157,1072,-9,8,6),(41,1237,131,1471,-16,12,9.1)]

def pleats(u,v,lines):
    height=np.zeros_like(u)
    valley=np.zeros_like(u)
    for i,(x0,z0,x1,z1,bend,width,h) in enumerate(lines):
        x=x1-x0;z=z1-z0;r=hypot(x,z)
        t=((u-x0)*x+(v-z0)*z)/(r*r)
        d=(((u-x0)*z-(v-z0)*x)/r+4*bend*t*(1-t))
        d+=.75*np.sin(11*t+i)+.32*np.sin(23*t-.3*i)
        s=fade(-.084,.228,t)*fade(1.05,.48,t)
        q=np.sign(h)*d/width/(.47+.61*fade(-.11,.47,t))
        # Convex bank, then a sharp turnover and an eased-out shadow.
        groove=s*np.exp(-((q+.35)/.54)**2)
        height+=abs(h)*(.001*s*np.exp(-((q-.57)/.91)**2)-.00066*groove)
        valley=np.maximum(valley,groove*min(1,abs(h)/5))
    return height,valley

def shirt(arm,ob,w,initial,co,N,top,front,back,waist,sel):
    # Refit the ease near the ribs and neckline, then fold it. Underarm
    # folds follow the reach while the lower hem stays in the waistband.
    x,y,z=initial.T
    a=abs(x)
    pulse=np.zeros_like(co)
    if w==GARDENER:
        # Keep the front fall from ballooning out over the jeans. Tension
        # across the right hip is greater than over the left.
        ease=fade(.986,1.049,z)*fade(1.241,1.087,z)*fade(.206,.114,a)
        co[:,1]+=front*ease*(.024+.004*np.sin(27*x))
        co[:,0]-=np.sign(x)*waist*.008*fade(.05,.118,a)*fade(.19,.146,a)
        co[:,2]+=ease*(.011+.009*np.sin(27*x+1.))
        seam=fade(.214,.153,a)
        gate=front*seam*fade(.969,1.025,z)*fade(1.405,1.355,z)
        # Preserve room for the binding, but smooth the fitted neck curve.
        fair(ob.data,co,gate*.56,3)
        for loop in boundary(ob.data):
            if co[loop,2].mean()<1.31:continue
            v=co[loop].copy()
            for i in range(10):
                v=(v*.52+.24*(np.roll(v,1,0)+np.roll(v,-1,0)))
            co[loop]=v
        upper,hi=pleats(x*1000,z*1000,SCOOP)
        lower,lo=pleats(x*1000,z*1000,TUCK)
        # Extend a handful of the narrower underfolds into the waistband.
        small,shade=pleats(x*1000,z*1000,[
                (-119,976,-56,1091,4,6,-4.2),(-97,981,-71,1056,3,8,-5.4),
                (-66,980,-45,1083,-2,6,5.7),(-40,966,-25,1030,3,5,3.6),
                (17,954,27,1075,2,7,-6.),(39,962,54,1096,6,8,7.3),
                (65,953,71,1031,-6,6,5.8),(97,971,67,1069,-5,7,-6.2)])
        lower+=small*1.07
        lo=np.maximum(shade,lo)
        gate=front*seam*fade(.953,.988,z)*fade(1.405,1.355,z)
        d=(upper+lower)*gate
        valley=np.maximum(hi,lo)*gate
        pulse=N*((.51*upper-.31*lower)*gate)[:,None]
        pulse[:,2]+=gate*(.31*upper-.14*lower)
        # The upper arm lies on the side of her shirt as she scoops.
        # Leave the arm in place. Take in the fabric inside the armpit.
        inset=np.exp(-((co[:,0]+.133)/.026)**2-((co[:,1]-.014)/.044)**2-((co[:,2]-1.183)/.035)**2)
        co[:,0]+=.0102*inset
        # Soft transverse creases over each upper arm, unbalanced drape
        # between arm and sleeve on the two sides of the roll.
        for side,sign in [('L',1),('R',-1)]:
            armature=hk._rig(arm).arms[side]
            origin=np.array(armature['a0'])
            axis=np.array((armature['b0']-armature['a0']).normalized())
            along=(initial-origin)@axis
            radial=initial-origin-along[:,None]*axis
            theta=np.arctan2(radial[:,2],-radial[:,1])
            sgate=fade(.157,.209,sign*x)*fade(.033,.065,along)*fade(.187,.145,along)
            ridges,shade=pleats(60*theta,along*1000,
               [(-91,152,67,90,-9,10,6.),(-81,128,49,67,3,7,-3.6),
                (-79,96,-14,133,3,6,3.4),(-54,36,74,101,-7,10,4.2),
                (-21,72,22,116,1,6.1,2.5),(37,135,83,92,4,8,3.8)])
            d+=ridges*sgate
            valley+=sgate*shade
            pulse+=N*(ridges*sgate*sign*.54)[:,None]
            if side=='R':
                # Extra ease at the braced deltoid, where the top of
                # the inner cuff turns under and the sleeve pulls tight.
                alpha=np.arctan2(radial[:,2],radial[:,1])
                cap=fade(.16,.225,-x)*fade(.045,.092,along)*fade(.194,.158,along)
                release=(.0031+.0061*np.exp(-((alpha-1.85)/.81)**2))*cap
                co+=radial*(release/np.maximum(.036,np.linalg.norm(radial,axis=1)))[:,None]
            # A rolled sleeve is softer and narrower on its inside.
            fall=fade(.177,.235,sign*x)*fade(.114,.164,along)
            co+=fall[:,None]*(-radial*.058+np.array([0.,-.001,-.004]))
    elif w==GRAN:
        gate=front*fade(.19,.135,a)*fade(.823,.883,z)*fade(1.332,1.256,z)
        d,valley=pleats(x*1000,z*1000,BLOUSE)
        # The wrist lifts the lower part of the sleeve. Carry a few of
        # those lines right across the yoke and over the first hip fold.
        drag,k=pleats(x*1000,z*1000,[
          (-111,1197,42,1251,5,11,6.7),(-125,1173,28,1216,-11,10,6.4),
          (-135,1155,43,1178,-11,13,8.6),(-95,1126,42,1017,8,13,-7.8),
          (-105,1073,73,1020,12,12,-8.8),(-102,1057,23,1017,3,8,-5.6),
          (35,905,18,1131,8,13,-6.8),(7,941,-78,1098,12,9,5.8),
          (54,1278,36,1167,6,8,-7),(-58,1283,-42,1193,3,7,4.1)])
        d=gate*(d*1.28+drag)
        valley=gate*np.maximum(k,valley)
        co[:,2]+=gate*fade(.117,-.107,x)*fade(.911,1.123,z)*(drag*.84+d*.56)
        pulse=N*(d*fade(.091,-.11,x)*.58)[:,None]
        pulse[:,2]+=gate*fade(.095,-.096,x)*fade(.994,1.154,z)*.008
    else:
        gate=fade(.142,.194,a)*fade(.298,.182,a)*fade(1.011,1.074,z)*fade(1.567,1.466,z)*(~sel)
        d,valley=pleats(y*1000,z*1000,BEARER)
        d*=gate
        valley*=gate
        # Bias changes near the seam are visible even in grazing light.
        j=fade(.076,.179,a)*fade(.424,.516,z)*fade(1.012,.947,z)*sel
        j*=1.-fade(-.024,-.103,y)*fade(.924,.773,z)
        rel=1000*(y+.009*np.sin(14*z)+.015*(z-.78)-.005)
        f,k=pleats(1000*y,1000*z+11*np.sign(x),CHINOS)
        f+=.0029*np.exp(-(rel/5.8)**2)-.0019*np.exp(-((rel+6.9)/6.8)**2)
        k=np.maximum(k,.57*np.exp(-((rel+5.)/2.75)**2))
        d+=j*f
        valley+=j*k
        pulse=N*(d*.49)[:,None]
        # The cloth above his elbow crumples across the forward sleeve.
        for side,sign in [('L',1),('R',-1)]:
            rig=hk._rig(arm).arms[side]
            axis=np.array((rig['b0']-rig['a0']).normalized())
            t=(initial-np.array(rig['a0']))@axis
            g=fade(.21,.307,x*sign)*fade(.027,.118,t)*fade(.241,.186,t)*fade(1.26,1.38,z)
            f,k=pleats(1000*y,1000*t,[(-120,159,27,96,10,14,-8),(-114,145,43,57,-7,12,6),
                           (-67,74,41,168,9,10,7),(-91,121,-12,183,6,10,-5.4)])
            d+=g*f
            valley+=g*k
            pulse+=N*(g*f*.57)[:,None]
    vertex_float(ob,'Seated folds',np.clip(valley,0,1))
    vertex_float(ob,'Fold return',np.clip(.5+d*70.,0,1))
    co+=N*d[:,None]
    return pulse

def tension(shirt,w,co,pulse):
    key=shirt.shape_key_add(name='Tension at sleeve')
    key.slider_min=-1
    key.data.foreach_set('co',np.ascontiguousarray(co+pulse,dtype='f').ravel())
    if w==GARDENER:
        keys=[(84,.08),(97,.64),(102,.71),(108,-.31),(112,-.52),(117,.61),(121,.79),
             (124,.4),(125,.73),(127,.19),(129,.66),(136,.34),
             (235,-.31),(257,.25),(272,.91),(301,-.15),(399,.02),(421,.71),(447,-.32),(498,.05)]
    elif w==GRAN:
        keys=[(236,.05),(256,.21),(277,.13),(525,.19),(540,.21),(555,-.71),(586,-.88),(604,.31)]
    else:
        keys=[(232,-.19),(259,.03),(265,.25),(271,.92),(274,.39),(287,-.18),(340,.24),(422,-.11)]
    for f,g in B.frames():
        motion=B.at(keys,g)[0]
        if w==GRAN:
            import region_guests as G
            motion+=.31*np.sin((g-246.7)*2*np.pi/G.FAN_PERIOD+.29*np.sin(.068*g))*(1-.72*B.ease(g,539,554))
        key.value=motion
        key.keyframe_insert('value',frame=f)
    B.linear(shirt.data.shape_keys)

def densify(me,zone):
    # Increase sampling at changes of direction only. The waist and cuffs
    # keep the same boundary loops and the weights interpolate on the net.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(me)
    edges=[]
    for e in bm.edges:
        a,b=e.verts
        if e.is_boundary or not zone(*((a.co+b.co)*.5)):continue
        edges.append(e)
    if edges:
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True,smooth=0.)
    bm.to_mesh(me)
    bm.free()
    me.update()

# Flat pattern projected along the outer and inner side seams of a leg.
# The folds all end short of the crown of the knee, which is pulled smooth.
KNEE=[
 (158,525,8,568,9,17,12), (164,482,20,538,7,11,10),
 (148,454,61,522,3,11,8), (184,453,7,453,-13,12,12.6),
 (178,397,12,408,-8,14,-10),(167,418,58,372,6,10,-7.5),
 (-185,538,-27,597,-10,17,-12.8),(-163,484,-1,533,-11,14,-9.3),
 (-142,457,-14,507,-3.4,9,-8),(-155,438,-9,405,13,15,-12),
 (-151,401,-38,369,6,10,-7),(-173,382,-76,398,-1,7,-6.9),
 (-149,463,-52,446,-8,7,-8.2),(-118,531,-15,571,-5,11,-6.2),
 (121,600,62,507,5,10,6.7),(31,453,100,326,-11,13,-7.1),
 (-81,401,-27,273,-7,11,6.8),
]
THIGH=[
 (-8,552,-97,782,16,16,-6.5),(48,571,12,758,4,14,5.6),
 (-43,545,-129,651,16,11,-7.4),
 (161,808,10,737,-17,14,9.2),(156,776,41,718,7,12,9.7),
 (152,756,65,687,-6,10,6.6),(149,786,-10,873,12,18,10.2),
 (-176,831,-24,764,-14,17,-10.7),(-142,768,-28,790,3,13,-8.1),
 (-157,783,-4,700,-14,11,-7.2),(-122,688,21,802,5.,13.,-8.5),
 (-61,896,60,858,-9.,12.,8.9),
]
STACK=[
 (-193,167,-54,208,11.,17.,12.1),(-179,121,-67,168,-6.,13.,-10.1),
 (-119,156,83,93,-18.,14.,-11.6),(-85,101,57,132,12.,11.,-10.8),
 (-76,134,32,215,10.,14.,11.7),(-104,232,81,150,15.,11.,-9.4),
 (-36,271,101,224,-11,11,7.1),(31,122,157,202,-5,13,8),
 (56,147,183,104,7,10,9),(63,108,184,129,-4,8,7.2),
 (132,142,36,268,12.,11.,8.1),(-86,319,-55,210,-7,9,5.4),
]

def trousers(ob,co,u,v,angle,base_depth):
    x,y,z=co.T
    # Stagger compression depending on inward twist and supporting foot.
    a=angle*70.
    b=z*1000+(9.-15.*np.cos(2*angle))*np.sign(x)+4.*np.sin(angle*3.+z*27)
    b+=np.where(x<0,14.*np.cos(21*z-1),0.)
    f=np.zeros_like(x);shade=f.copy()
    hold=fade(-.039,-.074,v)*fade(.514,.590,z)*fade(.758,.674,z)*(x>0.)
    for group in (KNEE,THIGH,STACK):
        d,occlusion=pleats(a,b,group)
        f+=d
        shade=np.maximum(shade,occlusion)
    taper=fade(.079,.112,z)*fade(.91,.806,z)*fade(.208,.162,abs(a*.001))*(1-hold)
    f*=taper*(.85-.26*fade(.007,-.058,v))
    shade*=taper
    # Tuck the ankle hem on the outside of the sneaker and leave some
    # fabric for the long run of the outseam to pool on its forward edge.
    foot=fade(.192,.088,z)
    hem=fade(.124,.089,z)
    f+=foot*(.0024+.0021*np.cos(5.8*angle+z*17))
    disp=base_depth*(.78-.41*taper)+f
    p=co+norm(ob.data)*disp[:,None]
    p[:,2]+=foot*(.0048*np.sin(3*angle+np.sign(x)*1.4)+.0029*np.sin(5*angle+.43))
    p[:,2]+=hem*(.0064+.021*fade(-.033,-.084,v))
    if B.STATE=='D':
        soften=fade(.061,.109,z)*fade(.605,.555,z)
        fair(ob.data,p,soften*(.33+.27*fade(-.016,-.064,v)),2)
    # Soft fold return with an uneven sanded crest and dark crease.
    vertex_float(ob,'Stack shade',shade)
    vertex_float(ob,'Stack ridge',np.clip(.5+f*42.,0.,1.))
    vertex_float(ob,'Hem level',z-.074+.008*np.sin(2.8*angle))
    return p
