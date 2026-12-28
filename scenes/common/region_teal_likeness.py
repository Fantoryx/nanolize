"""Lucia in the low camera. Dimensions in millimetres in rest space."""
import numpy as np
import base as B
from region_teal_portrait import data, setdata, Pencil

def bulge(t):
    return np.exp(-t*t)
def gate(t):
    u=np.clip(t,0,1)
    return u*u*(3-2*u)

def planes(o):
    m=o.data
    keys=m.shape_keys.key_blocks
    basis=data(keys[0].data,'co',3)*1000
    x,y,z=basis.T
    a=np.abs(x)
    side=np.sign(x)
    # SCM from the mastoid process to the breastbone, forking to
    # the medial clavicle. A shallow groove lies behind each head.
    h=(z-1380)/142
    center=-13-18*h
    theta=np.arctan2(a,center-y)
    d=(theta-(.15+1.43*h))*(69-17*h)
    t=gate((z-1366)/40)*gate((1521-z)/36)*gate((y+110)/21)
    scm=t*bulge(d/(8+6*np.clip(h,0,1)))
    trough=t*bulge((d-17)/10)
    outer=t*bulge((d-24+16*h)/9)*gate((1480-z)/64)
    hollow=t*bulge((d-39)/15)*bulge((z-1398)/28)
    front=gate((-y-54)/25)
    larynx=bulge((z-1445)/14)*bulge(a/9)*front
    v=(z-1367-.16*a-1.7*np.sin(a*.063))
    clav=bulge(v/6.8)*gate((a-4)/16)*gate((110-a)/26)*front
    dip=bulge((v-10)/7.2)*gate((a-4)/13)*gate((103-a)/37)*front
    notch=bulge((z-1375)/10)*bulge(a/13)*front
    depth=4.66*scm-2.92*trough+2.32*outer-3.2*hollow+5.12*clav-3.18*dip-3.75*notch+2.24*larynx
    # Camera-side band tightens as she turns to her own left.
    tense=(6.52*scm-2.35*trough+1.63*outer-1.33*hollow)*np.where(x<0,1.,-.27)
    direction=np.stack((side*np.sin(theta),-np.cos(theta),0.*a),1)
    change=depth[:,None]*direction
    # The cheek turns below the orbital rim. Keep the lower lid,
    # nose wing and lip corners independent from that larger plane.
    face=gate((-y-101)/23)
    def spot(u,v,w,f):
        return bulge((a-u)/w)*bulge((z-v)/f)*face
    malar=spot(41,1559,18,12)
    cheek=spot(33,1544,18,13)
    fossa=spot(49,1527,19,16)
    bags=spot(30,1570.4,14,4)
    groove=(a-30+.40*(z-1522)+.008*(z-1522)**2)
    fold=bulge(groove/3.14)*spot(24,1531,14,16)
    smile=spot(29,1519,5,5)
    change[:,1]+=1.74*fossa-1.83*malar-.86*cheek+.87*fold+.94*smile
    change[:,1]+= .74*spot(34,1565,14,4)-.84*bags-.62*spot(29,1596,19,6)
    change[:,1]+=.74*spot(5,1505,16,4)-.48*spot(10,1496,13,6)
    change[:,1]+=.51*spot(15,1525,12,6)+.75*spot(16,1515,10,5)
    change[:,0]+=side*(.82*malar-.95*fossa)
    change[:,2]+=np.where(x<0,.95,-.24)*smile
    for key in keys:
        setdata(key.data,'co',data(key.data,'co',3)+change*.001)
    key=o.shape_key_add(name='TEAL_Look_left',from_mix=False)
    setdata(key.data,'co',data(keys[0].data,'co',3)+tense[:,None]*direction*.001)
    for f,g in B.frames():
        key.value=B.at([(236,.23),(258,.56),(268,.37),(278,.59),(289,.84),(303,1.),
           (315,.93),(325,.67),(343,.14),(371,.06),(454,.17),(480,.41),(488,.94),(527,.37)],g)[0]
        key.keyframe_insert('value',frame=f)
    # Deeper skin colour at small, naturally shaded hollows, over the
    # jaw, around the ear and in the blood vessels under the eye.
    ear=bulge((a-79)/13)*bulge((z-1552)/30)*bulge((y+49)/26)
    warm=ear*.74+cheek*.26+malar*.17+.6*smile+.27*spot(19,1535,11,7)
    hollow_tint=.26*fold+.4*smile+.2*fossa+.46*trough+.58*hollow+.38*notch+.33*dip
    orbit=spot(33,1573,17,7)*.34+spot(16,1575,7,10)*.19
    albedo=np.ones_like(basis)+warm[:,None]*[.069,-.218,-.208]+hollow_tint[:,None]*[-.32,-.48,-.46]+orbit[:,None]*[-.43,-.46,-.21]
    at=m.attributes.new('TEAL_Shallow_vessels','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',albedo)
    c=Pencil(m.materials[0])
    c.color('MULTIPLY',1.,c.attr(at.name).outputs['Vector'])
    throat(m,basis,theta)
    # Kit wetness is broad on this topology. Leave it only on the inner margin.
    mask=m.color_attributes['hk_mask1']
    a=data(mask.data,'color',4)
    a[:,2]=.27*a[:,2]**2
    setdata(mask.data,'color',a)

def pigment(o):
    skin,lips=o.data.materials[:2]
    c=Pencil(skin)
    # A light tan, short and long patches of colour and sheen in addition
    # to pore roughness. A little extra warmth over the bridge and arms.
    x,y,z=c.split(c.rest)
    arm=c.limit(c.linear(c.calc('ABSOLUTE',x),9.1,-2.14))
    short=c.noise(142,3)
    tan=c.noise(46,2)
    red=c.calc('ADD',c.linear(short,1.11,-.55),c.linear(tan,1.52,-.744))
    red=c.product(red,c.linear(arm,.64,1.))
    c.color('MULTIPLY',c.limit(c.linear(red,.59,.37)),(1.018,.807,.754,1.))
    c.color('MULTIPLY',1.,c.linear(red,.147,.974))
    c.send('Roughness',c.calc('MAXIMUM',.24,c.calc('ADD',c.old('Roughness'),c.linear(red,.155,.021))))
    # Vermilion fades into skin as the lips narrow toward the corners.
    p=Pencil(lips)
    lx,ly,lz=p.split(p.rest)
    taper=p.limit(p.linear(p.calc('ABSOLUTE',lx),72,-.93))
    p.color('MULTIPLY',1.,(.952,1.16,1.118,1))
    p.color('MULTIPLY',taper,(1.07,1.18,1.18,1))
    p.send('Coat Weight',p.product(p.old('Coat Weight'),p.linear(taper,-.61,.83)))
    p.send('Roughness',p.calc('ADD',p.old('Roughness'),p.linear(taper,.114,.035)))

def wrists(arm,o):
    """Change of section at the ulnar styloid and the thumb side of
    the wrist. Longitudinal relief belongs to the moving skin."""
    import humankit as hk
    rig=hk._rig(arm)
    m=o.data
    keys=m.shape_keys.key_blocks
    basis=data(keys[0].data,'co',3)*1000
    delta=np.zeros_like(basis)
    pigment=np.ones_like(basis)
    for sd in 'LR':
        W=rig.hand[sd]
        w=np.array(W['W0'])*1000
        f=w-np.array(rig.head['lowerarm01.'+sd])*1000
        f/=np.linalg.norm(f)
        u=np.cross(-np.array(W['pn0']),f)
        u/=np.linalg.norm(u)
        h=np.cross(f,u)
        if sd=='R':u*=-1
        p=basis-w
        x,y,z=p@f,p@u,p@h
        side=gate((np.abs(y)-7)/12)
        dorsal=gate((z+2)/16)
        palm=gate((-z+2)/16)
        outer=bulge((x+9)/12)*bulge((y-23)/10)*bulge((z-6)/13)
        inner=bulge((x+3)/12)*bulge((y+23)/9)*bulge(z/13)
        slope=bulge((x+27)/15)*bulge((y-21)/13)
        sg=1. if sd=='L' else .82
        mask=gate((x+222)/70)*gate((31-x)/18)*gate((62-np.abs(y))/18)*gate((60-np.abs(z))/15)
        # Flexor cords with separated heads at the heel of the hand.
        span=gate((x+141)/107)*gate((27-x)/31)
        cord=(bulge((y-3+.045*x)/4.7)+.84*bulge((y+9+.011*x)/5.7))*span
        extensor=bulge((y-8-.021*x)/6.)*span
        valley=bulge((x+1.7)/5.2)*side
        lift=(2.74*outer-1.1*slope-2.33*inner-.74*valley*np.sign(y))*mask
        height=(1.04*outer+.95*extensor*dorsal-1.21*cord*palm-.51*inner)*mask
        delta+=sg*(lift[:,None]*u+height[:,None]*h)
        warmth=mask*(.58*outer+.43*inner+.38*bulge((x+156)/43)*side+.19*valley)
        pigment+=warmth[:,None]*np.array([.024,-.222,-.254])
        # Follow the vessels up the forearm with broken colour and profile.
        for dist,strength in [(y-9+2.3*np.sin(.076*x)+.032*x,.67),
                              (y+2-4*np.cos(.043*x)-.21*x,.58),
                              (y+2+.082*x+1.9*np.cos(.11*x),.42)]:
            trace=mask*gate((-x+4)/37)*gate((x+177)/75)*strength*dorsal
            vein=trace*bulge(dist/3.15)
            pigment+=vein[:,None]*[-.197,-.041,.028]
            delta+=(vein*.73)[:,None]*h
    for key in keys:
        setdata(key.data,'co',data(key.data,'co',3)+delta*.001)
    at=m.attributes.new('TEAL_Wrist_tone','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',pigment)
    c=Pencil(m.materials[0])
    c.color('MULTIPLY',1.,c.attr(at.name).outputs['Vector'])

def throat(m,basis,th):
    # Interpolate the azimuth on a continuous patch across the throat.
    # This carries sub-grid creases and the two narrowing borders of
    # sternocleidomastoid as the neck extends. No projection in screen space.
    from region_teal_portrait import image
    x,y,z=basis.T
    r=np.sqrt(x*x+(y+16)**2)
    msk=gate((109-r)/24)*gate((y+102)/22)*gate((-x+6)/7)*gate((abs(x)-6)/10)
    at=m.attributes.new('TEAL_Mastoid','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',np.stack((th/2.5,(z-1350)/175,msk),axis=-1))
    size=640
    u=(np.arange(size,dtype=np.float32)+.5)/size
    a=u[None,:]*2.5
    z=1350+175*u[:,None]
    h=(z-1380)/142
    d=(a-(.15+1.43*h))*(69-17*h)
    t=gate((z-1368)/35)*gate((1512-z)/42)*gate((2.42-a)/.35)
    # A fine depression at the front edge of the muscle, a wider
    # hollow towards the shoulder. Short transverse lines at the base.
    ridge=bulge((d+.73*np.sin(z*.12))/(6+6*h))
    groove=bulge((d+9+7*h)/(3.6+4*h))
    edge=bulge((d-14-2*h)/6.5)
    fork=bulge((d-24+16*h)/5.8)*gate((1468-z)/62)
    delta=t*(.52*ridge-.245*groove-.31*edge+.26*fork)
    fold=np.zeros_like(delta)
    for i,(height,slope) in enumerate([(1408,11.4),(1425,9.8),(1428,9.4),(1454,6.2)]):
        dz=z-height-slope*a**2+.65*np.sin(7*a+i)+.14*np.sin(18*a-i)
        fold+=bulge(dz/(.53+.047*i))*bulge((a-.43-.21*i)/.52)
    cavity=t*(.47*groove+.78*edge+.27*bulge((d-40)/16)*bulge((z-1400)/26))
    blue=t*bulge((d-27+6*np.sin(z*.045)+.17*(z-1420))/2.7)*bulge((z-1437)/53)
    pix=np.stack((.5+delta*.72-.094*t*fold,cavity+.25*t*fold,blue,np.ones_like(blue)),axis=2)
    im=image('Throat',np.clip(pix,0,1))
    p=Pencil(m.materials[0])
    uv=p.attr(at.name).outputs['Vector']
    tex=p.node('TexImage');tex.image=im;tex.extension='EXTEND'
    p.link(uv,tex.inputs[0])
    band=p.split(uv)[2]
    bump,dark,trace=p.split(tex.outputs[0])
    p.bump(p.product(band,p.linear(bump,1.,-.502)),.69,.0034)
    p.color('MULTIPLY',p.product(dark,band),(.756,.66,.632,1.))
    p.color('MULTIPLY',p.product(trace,band),(.817,.934,1.036,1.))
