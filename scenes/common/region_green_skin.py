"""Sculpt and fine detail at the distance of the catch. Shape offsets below in mm."""
import bpy
import numpy as np
from region_green_person import NAME,hk,rgb

VELLUS_SEED=4332
VELLUS_COUNT=13900
ARM_HAIRS=6540

def sculpt(body):
    raw=hk._np_co(body.data)
    x,y,z=(raw*1e3).T
    a=abs(x);s=np.sign(x)
    def bell(v,ctr,width):
        return np.exp(-((v-ctr)/width)**2)
    def spot(cx,cz,w,h):
        return bell(a,cx,w)*bell(z,cz,h)
    # Work away from the oral cavity and tear ducts. Face and ear asymmetry are subtle.
    mask=hk._smooth(-96,-132,y)
    front=hk._smooth(-135,-147,y)
    ax=spot(30,1529,23,19)
    cheek=spot(38,1519,19,28)
    dx=cheek*.78*s+ax*1.3*s+spot(25,1487,20,14)*.43
    dy=-cheek*1.28+spot(49,1503,16,18)*.81
    dz=-cheek*(1.7-.41*s)+ax*.16
    # A narrowing plane where the nasolabial fold turns into the cheek.
    fold=18.4-.37*(z-1517)-.0023*(z-1517)**2
    fall=bell(z,1506,15.7)
    dy+=fall*(2.04*bell(a,fold,3.24)-1.22*bell(a,fold+5.2,5.19))*(1+.12*s)
    dy+=.91*spot(28,1490,3.5,7.1)
    dy-=.73*spot(23,1477,18.3,10)
    dy+=spot(12,1481,10,3.1)*.68
    dz+=spot(20,1497,9,8)*.6*s
    # The tip and wings in distinct planes. A slight deviation in the bridge.
    nose=hk._smooth(-145,-166,y)
    dx+=nose*(bell(z,1527,10)*.69+bell(z,1544,18)*.19)
    dy+=nose*(1.79*spot(0,1527,10,8)+.91*spot(0,1534,5,11))
    dy-=front*1.67*spot(13,1520,5,5)
    dz+=front*(.9*spot(0,1523,7,6)+.32*spot(12,1524,6,6)*s)
    dy+=front*(.96*spot(6.4,1512,3.5,6)-.73*spot(8,1513,2.7,4.3))
    # Lids have thickness. Press the socket back under the orbital ridge,
    # and let the tissue beneath the eye pick up a narrow edge of sky.
    arc=.016*(a-31)**2
    lid=spot(32,1561+arc,13,1.79)
    lower=spot(32,1544.8+arc,13.4,2)
    trough=spot(32,1542+arc,16.8,2.1)
    dy+=.98*lid-1.23*spot(32,1563.5+arc,14.7,2.56)
    dy+=1.32*trough-1.14*lower
    dx-=s*spot(42,1553,8,5)*.44
    dy-=spot(36,1571,19,6.3)*1.0
    dy+=spot(18,1562,6,6)*.78
    dz+=spot(30,1573,24,9)*(.69*s-.42)
    # Restore a little weight to the edge of the jaw. Reduce symmetry across mouth.
    dx+=spot(42,1478,14,12)*1.3*s
    dz+=spot(11,1461,12,12)*.86
    # An alar groove, a softly faceted tip and the two nostril wells. Index by
    # depth as well as height here to leave the inside of the mouth alone.
    deep=hk._smooth(-146,-157,y)
    tip=spot(.3,1528,8.35,6.83)*hk._smooth(-158,-168,y)
    ala=spot(14.8,1522,4.15,4.61)*hk._smooth(-148,-154,y)
    well=spot(10.2,1521,3.97,3.15)*bell(y,-158.9,3.9)
    groove=spot(18.7,1521.6,2.48,6.5)+.83*spot(12.3,1527.1,4.61,2.07)
    dx+=s*(1.01*ala-.5*tip*hk._smooth(1,7,a))
    dy+=1.12*well-2.73*tip-1.82*ala+1.63*groove*hk._smooth(-141,-153,y)
    dz+=1.63*tip-.97*ala+2.33*well+.46*spot(0,1517,5.3,5.9)*deep
    # Philtrum, upper bow, lower vermilion and crease above the chin.
    outer=hk._smooth(-138,-149,y)
    dy+=outer*(.74*spot(.0,1506,2.21,5.17)-.66*spot(3.8,1505,1.88,4.35))
    dy-=outer*(.89*spot(6.9,1499,7.81,2.5)+1.44*spot(6,1487,10.5,3.31))
    dy+=outer*1.12*spot(1,1479,13.8,3.1)
    dy-=outer*.94*spot(3,1468,13,6)
    # Weight against the lower face, orbital trough, little smile folds,
    # and the slack between cheek pad and jaw. One side rides higher.
    dx+=s*(2.0*spot(48,1491,18,21)+.86*spot(37,1470,14,20))
    dy+=fall*(1.27*bell(a,fold,3.17)-.76*bell(a,fold+5.5,6.2))
    dy+=1.02*spot(29.4,1491,3.54,6.2)-1.21*spot(36,1506,13.81,20.7)
    dy+=1.02*spot(26,1541.9+arc,14,2.28)-.31*lower
    dy+=.55*spot(41,1540,13,6)-.53*spot(40,1534,13,5)
    dy+=.63*spot(30,1561.65-arc,13,2.23)-.93*spot(28,1565-arc,13,2.58)
    dz-=.92*spot(39,1504,13,20)*(1+.34*s)
    # The pad under the eye turns back into a soft groove below the
    # inside corner. Soften the lower third of the cheek, pull the
    # line down a little under the mouth.
    dy+=1.28*spot(23,1537.5+.42*(a-20),11,3.23)
    dy-=.88*spot(26,1539.3,10.1,3.84)
    dy+=.98*spot(45,1518,14,9.4)
    dx+=s*.99*spot(46,1484,13.9,21)
    dz-=spot(37,1490,18,22)*1.82+spot(17,1486,8.8,5.4)*.67
    dy-=.68*spot(0,1472,16,9)
    dy+=.98*spot(25.4,1488,4.2,7.1)*front
    # Small rise just above the apex of the nostril.
    dy-=spot(14,1524.5,4.24,3.13)*front*1.09
    dy+=spot(20,1525,3.29,5.87)*front*1.18
    dz-=.56*spot(15,1521,3.36,2.32)*front
    delta=np.stack((dx,dy,dz),1)*(mask*.001)[:,None]
    delta*=hk._smooth(1437,1451,z)[:,None]
    for k in body.data.shape_keys.key_blocks:
        v=np.empty_like(raw,dtype=np.float32)
        k.data.foreach_get('co',v.ravel())
        extra=np.zeros_like(v)
        if k.name in ('mouthSmileLeft','mouthSmileRight'):
            side=hk._smooth(-.3,.3,s if k.name.endswith('Left') else -s)
            crease=(2.46*bell(a,fold,3.8)-1.13*bell(a,fold+5.1,3.53))*fall
            extra[:,1]=side*(1.4*crease+spot(26,1496,5,5)*2.6-spot(35,1528,18,15)*1.21)
            extra[:,2]=side*(3.31*spot(36,1514,23,21)-.97*spot(19,1498,12,12))
        if k.name in ('cheekSquintLeft','cheekSquintRight'):
            side=hk._smooth(-.3,.3,s if k.name.endswith('Left') else -s)
            extra[:,1]=side*(1.03*spot(37,1540,16,3)-1.27*spot(39,1534,21,5))
            extra[:,2]=side*1.65*spot(38,1530,21,13)
        if k.name=='jawOpen':
            extra[:,0]=spot(20,1484,20,22)*.82
        if k.name=='mouthFunnel':
            # As the jaw drops the corners draw down and in. Hold the centre
            # of the lower lip out. Its upper edge rolls from wet to dry.
            front=hk._smooth(-129,-144,y)
            corner=spot(23.5,1493.,9.63,9.73)
            extra[:,0]=-s*front*(3.69*corner+1.69*spot(19,1496,8,8))
            extra[:,1]=front*(-5.31*spot(8,1487.6,13,5.6)-3.6*corner+2.17*spot(3,1497,7,5))
            extra[:,2]=front*(3.58*spot(0,1491,7.15,5.4)-2.93*spot(15,1490,7.4,5.84)-1.92*corner)
        if k.name=='browInnerUp':
            # Lift between brows but retain a little tension in the glabella.
            extra[:,0]=-s*spot(17,1572,11,12)*1.34
            extra[:,1]=-spot(12,1576,4.5,10)*.72
            extra[:,2]=spot(18,1577,13,9)*1.38
        v+=delta+extra*(mask*.001)[:,None]
        k.data.foreach_set('co',v.ravel())
    body.data.vertices.foreach_set('co',(raw+delta).astype(np.float32).ravel())
    body.data.update()

def vellus(body):
    # Little copper and gold hairs visible on the cheek and jaw in rim light.
    s=hk._Surface(body)
    rng=np.random.default_rng(VELLUS_SEED)
    centers=s.co[s.tv].mean(1)
    X,Y,Z=centers.T
    x=abs(X)
    w=(hk._smooth(.046,.071,x)+.28*hk._smooth(.028,.042,x))
    w*=hk._smooth(1.428,1.463,Z)*hk._smooth(1.621,1.542,Z)
    w*=hk._smooth(-.014,-.083,Y)
    tri=s.co[s.tv]
    areas=s.body_tri*np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)
    w*=areas
    # Fine down concentrated on the outside of the forearm, fading at the wrist.
    outside=hk._smooth(-.8,.43,np.sign(X)*s.nrm[s.tv].mean(1)[:,0])
    arms=areas*hk._smooth(.277,.35,x)*hk._smooth(.473,.43,x)
    arms*=hk._smooth(.931,.996,Z)*hk._smooth(1.26,1.158,Z)*(.26+.74*outside)
    sel=np.r_[rng.choice(len(w),size=VELLUS_COUNT,p=w/w.sum()),
              rng.choice(len(w),size=ARM_HAIRS,p=arms/arms.sum())]
    bc=rng.dirichlet((1.,1.,1.),len(sel))
    def mix(data):
        return (bc[:,:,None]*data).sum(1)
    def unit(v):
        return v/np.maximum(1e-10,np.linalg.norm(v,axis=1,keepdims=True))
    points=mix(tri[sel])
    n=unit(mix(s.nrm[s.tv[sel]]))
    uv=mix(s.uv[s.tl[sel]])
    D=unit(np.array([0,-.21,-.97])+rng.normal(0,.25,n.shape))
    arm=slice(VELLUS_COUNT,None)
    D[arm,0]+=.72*np.sign(points[arm,0])
    D[arm,1]+=.34
    D=unit(D-n*np.sum(D*n,axis=1,keepdims=True))
    length=rng.uniform(.00045,.0023,(len(sel),1))
    lift=rng.uniform(.23,.68,(len(sel),1))
    length[arm]*=2.49
    lift[arm]*=.693
    p=points+n*.000032
    strands=np.stack((p,p+length*(.43*D+lift*.67*n),p+length*(D+n*lift)),axis=1)
    mat=hk._hair_material('GREEN_peach','ginger',.06,.49)
    ob=hk._curves_object('GREEN_velvet',body,strands,uv,.000013,.0000021,mat)
    for coll in list(ob.users_collection):coll.objects.unlink(ob)
    body.users_collection[0].objects.link(ob)

def matte_lips(parts):
    m=parts['body'].data.materials[1]
    p=hk._principled(m)
    nt=m.node_tree
    for n in nt.nodes:
        if n.type=='BUMP' and abs(n.inputs['Distance'].default_value-.00028)<1.e-6:
            n.inputs['Distance'].default_value=.000074
            n.inputs['Strength'].default_value=.24
    p.inputs['Coat Roughness'].default_value=.226
    c=nt.nodes.new('ShaderNodeMixRGB');c.blend_type='MULTIPLY'
    c.inputs[0].default_value=.61
    c.inputs[2].default_value=(.83,.85,.95,1)
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,c.inputs[1])
    nt.links.new(c.outputs[0],p.inputs['Base Color'])
