"""Turned oak plate. The working surface is the zero plane of base.board()."""
from math import pi,tau,cos,sin,radians,hypot,exp
from pathlib import Path
import random
import bpy, numpy as np
import base as B
from region_fruit_tools import (Shell, Shader, rig, ellipsoid, linear_scale, rgb, mm, board_at_shutter)

BOARD_SEED=421
SCORES=21
CHIPS=12
KEYS=(105.,164.8)
REPAIR=radians(98)
DROP_LOC=((13.98,25.48,2.16,381),(-13.54,36.18,1.58,417))

# A single non-repeating map in cutting-board coordinates. Stored in the file, not in a cache.
MAP_WIDTH=2560
PATCH=320.
OLD_STAINS=((23.7,38.3,13.4,16.25),(-16.5,34.7,10.23,13.82))
CUP_ARC=(86.,-28.,30.5)
HAIRLINES=365
SESSIONS=67

def wear_map():
    """Knife scores with a narrow pulled-up lip and footprints of previous meals.
    R is the groove, G its torn lip, B the darkening of wood by old stains.
    """
    rng=random.Random(BOARD_SEED+48)
    rand=np.random.default_rng(BOARD_SEED)
    n=MAP_WIDTH
    ppm=n/PATCH
    tex=np.zeros((n,n,4),np.float32)
    tex[:,:,3]=1
    def mark(x,y,a,l,w,intensity,bend,pale=False):
        c,s=cos(a),sin(a)
        # Walk down a length with a few pixels on either side and evaluate distance in
        # board coordinates to anti-alias. Indexing only the stroke saves time and memory.
        along_x=abs(c)>abs(s)
        origin,rate=(x,c) if along_x else (y,s)
        reach=abs(l*rate*.5)+.38
        start=int((origin-reach)*ppm+.5*n)
        stop=int((origin+reach)*ppm+.5*n)+1
        index=np.arange(start,stop,dtype=np.int32)
        t=((index.astype(np.float32)+.5-.5*n)/ppm-origin)/rate
        shift=y+t*s if along_x else x+t*c
        mid=(n*.5+shift*ppm).astype(np.int32)
        steps=int((w+abs(bend)+.36)*ppm/abs(rate))
        delta=np.arange(-steps,steps+1,dtype=np.int32)
        strip=mid[:,None]+delta[None,:]
        xx,yy=(index[:,None],strip) if along_x else (strip,index[:,None])
        xx=np.clip(xx,0,n-1)
        yy=np.clip(yy,0,n-1)
        dx=(xx.astype(np.float32)+.5-n*.5)/ppm-x
        dy=(yy.astype(np.float32)+.5-n*.5)/ppm-y
        u=(dx*c+dy*s)/l
        p=np.maximum(0.,1.-np.abs(2*u)**2)
        v=(dy*c-dx*s)-p*bend
        v+=.036*np.sin(u*47.+x)+.021*np.sin(173*u+y)
        g=np.clip((w*p**.39*.53-np.abs(v))*ppm+.52,0.,1.)
        tooth=np.sin(u*l*6.4+x*.37)+.52*np.cos(u*l*15.3+y)
        tooth+=.61*np.cos(u*l*1.95+y*.54)+.78*np.sin(u*l*.91+x*.37)
        interrupted=.14*np.cos(u*l*.44+x)+.12*np.cos(u*l*.169+y*1.3)
        g*=np.minimum(1.,p*4)*intensity*np.clip(.81+.243*tooth+interrupted,.10,1.21)
        # A cut breaks the grain hardest on the side the blade rolled away from.
        torn=np.clip((.126-np.abs(v-w*.56))*ppm+.49,0.,1.)*np.sqrt(p)*intensity
        torn*=np.clip(.82-.44*tooth,.06,1.12)
        if pale:
            torn,g=g,torn*.47
        tex[yy,xx,0]=np.maximum(tex[yy,xx,0],np.minimum(1.,g))
        tex[yy,xx,1]=np.maximum(tex[yy,xx,1],torn)
    for j in range(SCORES):
        a=rng.gauss((.34,1.54,2.78)[j%3],.137)
        mark(rng.gauss(-4,39),rng.gauss(0,33),a,rng.uniform(66,184),rng.uniform(.28,.54),
             rng.uniform(.81,1.11),rng.uniform(-.31,.42))
    for j in range(HAIRLINES):
        a=rng.gauss((-.17,1.36,.46,1.83,2.67)[j%5],.16)
        x,y=rng.gauss(-6,48),rng.gauss(0,36)
        if hypot(x,y)>111.: continue
        mark(x,y,a,rng.uniform(16,126),rng.uniform(.117,.292),rng.uniform(.27,.74),rng.uniform(-.48,.32))
    # Bundles left by successive strokes. Quieter near the rim, with one
    # prevailing direction from a right-handed cook. Older groups cross it
    # after the plate was turned. Recently raised fibres stay bone pale.
    for j in range(SESSIONS):
        x,y=rng.gauss(6.,58),rng.gauss(7.,52)
        if hypot(x,y)>109: x*=.53; y*=.59
        a=rng.gauss(rng.choice((-.18,-.14,.22,.54,1.27,1.44,1.51,1.79,2.38,2.88)),.105)
        l=rng.uniform(26,98)
        count=rng.randrange(6,19)
        step=rng.uniform(1.15,4.31)
        strength=rng.uniform(.31,.76)
        pale=rng.random()<.305
        fan=rng.uniform(-.14,.14)
        for k in range(count):
            t=k/count-.5
            off=t*count*step + rng.gauss(.0,.7)
            along=rng.gauss(.0,8.7)
            xx=x-sin(a)*off+cos(a)*along
            yy=y+cos(a)*off+sin(a)*along
            mark(xx,yy,a+t*fan+rng.gauss(.0,.039),l*rng.uniform(.53,1.43),
                 rng.uniform(.112,.317),strength*rng.uniform(.52,1.16),rng.uniform(-.38,.47),pale)
    def stain(x,y,a,b,ring=False):
        h=max(a,b)*1.37
        xs=slice(int(n*.5+(x-h)*ppm),int(n*.5+(x+h)*ppm))
        ys=slice(int(n*.5+(y-h)*ppm),int(n*.5+(y+h)*ppm))
        i,j=np.mgrid[ys,xs]
        u=((j+.5-n*.5)/ppm-x)/a
        v=((i+.5-n*.5)/ppm-y)/b
        ang=np.arctan2(v,u)
        radius=np.hypot(u,v)
        # A harder, darker drying front. Wicking fingers run along the oak fibres.
        scale=.28 if ring else 1.
        radius+=scale*(.026*np.sin(ang*9.2+x)+.072*np.sin(ang*4.+y)+
                .022*np.cos(ang*24.+y)+.013*np.sin(ang*52+x)+
                .016*np.sin(u*68.+v*8.1)+rand.normal(0.,.009,size=i.shape))
        if ring:
            start=np.sin(ang*3.0-2)*.3+np.sin(ang+1.)*.63+.28
            strength=np.clip(start-.071+.21*np.cos(ang*13.),0.,1.)
            dark=.62*np.exp(-((radius-1.)/.036)**2)*strength
            dark+=.2*np.exp(-((radius-1.)/.081)**2)*strength
        else:
            strong=np.clip(1.17-radius,.0,.66)
            dark=.63*strong+.41*np.exp(-((radius-.82)/.086)**2)
            dark+=.07*np.sin(41*u+v*4)*strong
        tex[ys,xs,2]=np.maximum(tex[ys,xs,2],dark)
    # The tips of the old split have several tiny checks following the fibres.
    for off,along,length,tilt in ((2.0,123,14,-.11),(-1.7,94,10,.063),(1.2,72,14,.06),
                                  (-2.6,148,22,-.12),(2.2,126,8,.15),(-1.5,69,19,.117)):
        px=along*cos(REPAIR)+off*sin(REPAIR)
        py=along*sin(REPAIR)-off*cos(REPAIR)
        mark(px,py,REPAIR+tilt,length,.15,.68,.12)
    for blob in OLD_STAINS: stain(*blob)
    x,y,r=CUP_ARC
    stain(x,y,r,r,True)
    # The scrubbed patches follow the density of scores, with paler
    # fresh cuts lying across them.
    # Pack this below zero in the blue channel shared with the drying rings.
    relief=tex[:,:,0]+tex[:,:,1]*.56
    for axis in (0,1):
        k=13 if axis else 19
        acc=np.cumsum(np.pad(relief,((0,0),(k,k)) if axis else ((k,k),(0,0))),axis=axis)
        relief=((acc[:,k*2:]-acc[:,:-k*2]) if axis else
                (acc[k*2:,:]-acc[:-k*2,:]))/(k*2)
    tex[:,:,2]=.5+.5*tex[:,:,2]-.50*np.minimum(1.,relief*4.3)*np.maximum(0.,1.-tex[:,:,2]*7.)
    im=bpy.data.images.new('FRUIT_Marks_in_oak',n,n,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(tex.ravel())
    im.update()
    im.pack()
    return im

def oak_images():
    """The supplied surface is oak veneer. Sample just its grain, in one continuous patch."""
    import assets
    def take(name):
        images=[]
        for k in ('color','disp','rough'):
            im=bpy.data.images.load(assets.path(name,k),check_existing=False)
            im.name='FRUIT_Oak_'+k
            if k!='color': im.colorspace_settings.name='Non-Color'
            images.append(im)
        return images
    def oak_grain():
        # Supply picked the very same local oak as the proposed substitute. Never
        # re-open a failed / changed file. Retain the procedural growth and pore layers.
        return None
    if (Path.home()/'work/supply/FRUIT.json').exists():
        import supplied
        return supplied.take('FRUIT',take,oak_grain)
    try:
        return take('oak_veneer_01')
    except (ValueError, OSError, KeyError, RuntimeError):
        return oak_grain()

def picture(s,im,coord):
    node=s.node('TexImage',im.name)
    node.image=im
    s.put(node.inputs[0],coord)
    return node.outputs['Color']

def animated(s,label,keys):
    n=s.node('Value',label)
    for g,value in keys:
        n.outputs[0].default_value=value
        n.outputs[0].keyframe_insert('default_value',frame=B.lf(g))
    if s.nt.animation_data and s.nt.animation_data.action:
        s.nt.animation_data.action.name=s.m.name+'_motion'
    B.linear(s.nt)
    return n.outputs[0]

def new_juice(s,wick):
    """Darkening begins at each impact in its own cut plane. Slowly soaks into wood."""
    mask=0.
    score=0.
    x,y,z=s.sep()
    # The sharpened edge crushes a few fibres at impact. A nick interrupts the mark.
    from region_fruit_knife import NICK
    interrupted=s.remap(s.ab(s.sub(y,NICK+10)),.19,.54)
    track=s.mul(interrupted,s.remap(s.ab(s.sub(y,10.)),31.,73.,1.,0.))
    for j,(cx,cy,r,g) in enumerate(DROP_LOC):
        f=animated(s,'Wetting %d'%j,[(g-1,0.),(g,.31),(g+2,.69),(g+11,1.),(g+72,1.21)])
        gap=s.sub(x,(1 if j==0 else -1)*B.CUT_X*1000.)
        depth=s.remap(s.ab(s.add(gap,s.mad(wick,.15,-.075))),.047,.17,1.,0.)
        score=s.add(score,s.mul(depth,s.remap(f,0.,.31)))
        u=s.add(s.mul(gap,1./(4.7-j*.61)),s.mad(wick,.84,-.42))
        v=s.mul(s.sub(y,4.6+j*1.3),1./(21.7+j*.52))
        tail=s.add(s.mul(u,u),s.mul(v,v))
        d=s.vec('DISTANCE',s.xyz,(cx,cy,0.))
        near=s.mul(d,1./(r*2.23))
        wet=s.calc('MINIMUM',tail,s.mul(near,near))
        strength=s.remap(s.add(s.sub(f,wet),s.mad(wick,1.03,-.509)),-.04,.44)
        mask=s.calc('MAXIMUM',mask,s.mul(strength,f))
    return mask,s.mul(track,score)

def oak_coords(s):
    a=REPAIR-pi/2
    long=s.vec('DOT_PRODUCT',s.xyz,(cos(a),sin(a),0.))
    cross=s.vec('DOT_PRODUCT',s.xyz,(-sin(a),cos(a),0.))
    # Natural run-out along the length of the grain.
    slow=s.noise(105,3,.44,title='Gently bowed grain')
    long=s.add(long,s.mad(slow,28,-14))
    return long,cross

def oak_surface(s,images,u,v,colour_only=False):
    """One patch across deck and chipped rim. Can also supply the grain if a file is lost."""
    if images:
        coord=s.pack(s.mad(u,1./1075.,.43),s.mad(v,1./960.,.48),0.)
        if colour_only:return picture(s,images[0],coord)
        return [picture(s,im,coord) for im in images]
    w=s.pack(u,s.mul(v,.073),0.)
    oak=s.noise(7.7,5,.58,v=w,dist=.24,title='Hand rubbed oak')
    colour=s.ramp(oak,[(.19,'643F21'),(.36,'9D6536'),(.56,'BF8B5D'),(.74,'D7AA82')])
    if colour_only:return colour
    return colour,oak,s.mad(oak,-.42,.75)

def grain(images,im):
    s=Shader('Oiled_oak','9A6B45')
    u,v=oak_coords(s)
    x,y,z=s.sep()
    oak,height,rough=oak_surface(s,images,u,v)
    uv=s.pack(s.mad(x,1./PATCH,.5),s.mad(y,1./PATCH,.5),.0)
    groove,lip,history=s.sep(picture(s,im,uv))
    stain=s.remap(history,.505,.96)
    scoured=s.remap(history,.475,.067)
    # The broad, hand-rubbed middle is greyer than the waxed wood at the raised edge.
    dist=s.vec('LENGTH',s.xyz)
    dark=s.remap(dist,117,155,0,.26,'SMOOTHSTEP')
    wood=s.mix(oak,(.79,.78,.80,1.),1,'MULTIPLY')
    wood=s.mix(wood,'45312C',dark)
    fibre=s.noise(1.87,3,.61,v=s.pack(u,s.mul(v,.13),0),dist=.28,title='Dash pores')
    wax=s.noise(26,4,.56,title='Uneven oil')
    wear=s.noise(.47,2,.54,title='Cut fibres')
    vr=s.add(s.mad(fibre,.83,.238),s.mul(wax,.68))
    wood=s.mix(wood,vr,1.,'MULTIPLY')
    # Oily dark grain, interrupted by the grey-beige, newly exposed fibres.
    cutwood=s.mix('67452B','D8AE77',s.remap(wax,.34,.68))
    rough_patch=s.mul(scoured,s.remap(fibre,.24,.75,.57,.06))
    wood=s.mix(wood,cutwood,rough_patch)
    # Ring-porous earlywood at cutting-board scale, and occasional medullary flecks.
    vessels=s.noise(.71,3,.56,v=s.pack(u,s.mul(v,.139),.0),dist=.121,title='Open vessels')
    darkband=s.remap(s.add(vessels,s.mad(fibre,.26,-.13)),.272,.42,.93,.0)
    pores=s.mul(darkband,s.remap(wear,.25,.67,.62,1.))
    flecks=s.noise(1.01,3,.57,v=s.pack(s.mul(u,.254),v,.0),dist=.31)
    rays=s.mul(s.remap(flecks,.66,.748),s.remap(fibre,.31,.62))
    wood=s.mix(wood,'2F180B',pores)
    wood=s.mix(wood,'D6B184',s.mul(rays,.486))
    # Tannin washed from a small patch beside the repair.
    seam=s.attr('split')
    polished=s.mul(s.remap(seam,.05,.86),s.remap(wax,.31,.57))
    wood=s.mix(wood,'4F2F22',s.mul(polished,.43))
    torn=s.mul(s.remap(seam,.963,.992),s.remap(vessels,.29,.57,.27,1.))
    wood=s.mix(wood,'D3A065',s.mul(torn,.42))
    wet,fresh=new_juice(s,fibre)
    stain=s.mul(stain,s.remap(fibre,.27,.69,.77,1.18))
    patina=s.mad(wet,.62,s.mul(stain,.88),clip=True)
    wood=s.mix(wood,'401911',patina)
    # Sharp fibres catch the light along one side of a score. The other side holds grime.
    # Oiled grooves hold dirt most readily where they cross earlywood.
    scored=s.mul(groove,s.remap(wear,.32,.68,.63,1.36))
    scored=s.add(scored,s.mul(fresh,s.remap(wear,.27,.72,.12,.89)))
    exposed=s.mul(lip,s.remap(fibre,.26,.74,.27,.65))
    wood=s.mix(wood,'D6B38A',exposed)
    settled=s.mul(scored,s.remap(fibre,.30,.67,1.06,.395))
    wood=s.mix(wood,'30190B',settled)
    s.set('Base Color',wood)
    normal=s.bump(height,.232,.77)
    micro=s.sub(s.add(s.mul(fibre,1.1),s.mul(wear,.52)),s.mul(pores,1.39))
    normal=s.bump(micro,.132,.68,normal)
    s.bump(s.mad(scored,-1.,s.mul(lip,.39)),.241,.87,normal,coat=True)
    gloss=s.add(s.mad(rough,.43,.137),s.mad(wax,.36,-.043))
    s.set('Roughness',s.mad(patina,-.335,s.mad(scoured,.052,gloss),clip=True))
    s.set('Coat Weight',s.mad(wet,.786,.057,clip=True))
    s.set('Coat Roughness',s.mad(fibre,.22,.095))
    return s.finish()

def foot_material():
    """Turned across the grain. Earlywood pores, close tool passes and a burnished groove."""
    s=Shader('Turned oak','AC7D50')
    x,y,z=s.sep()
    radius=s.vec('LENGTH',s.pack(x,y,0.))
    seed=s.noise(29,3,.56,title='Uneven growth')
    cross=s.mad(x,.34,y)
    along=s.mad(y,-.34,x)
    bends=s.add(s.mad(seed,4.3,-2.15),s.mul(.062,along))
    trunk=s.pack(0.,s.add(cross,19.6),s.mad(z,1.,113.))
    r=s.add(s.vec('LENGTH',trunk),bends)
    w=s.vec('MULTIPLY',s.pack(along,cross,z),(.114,1.,1.))
    pores=s.noise(2.31,4,.56,v=w,dist=.13)
    # Year rings run closer at one side of the turning blank.
    runout=s.noise(25,2,.49,v=s.pack(r,0.,0.))
    yearly=s.calc('FRACT',s.add(s.mad(r,.264,s.mul(.115,pores)),s.mul(2.64,runout)))
    oak=s.ramp(yearly,[(0.,'BC8B62'),(.205,'AE7951'),(.315,'A26F46'),
                  (.395,'A5754C'),(.59,'BB885C'),(1.,'BC8B62')])
    tone=s.mad(pores,.99,.51)
    oak=s.mix(oak,tone,1.,'MULTIPLY')
    neck=s.remap(s.ab(s.add(z,56.1)),.0,1.28,.69,.0)
    base=s.remap(z,-60.4,-63.,0,.4)
    darkness=s.add(s.add(base,neck),s.remap(z,-24,-18,0,.44))
    oak=s.mix(oak,'482915',darkness)
    s.set('Base Color',oak)
    cut=s.add(radius,s.mul(z,.63))
    tools=s.calc('SINE',s.mad(cut,9.5,s.mul(seed,6.)))
    s.set('Roughness',s.add(s.remap(seed,.21,.73,.49,.28),s.mul(darkness,.23)))
    s.set('Coat Weight',.095)
    s.set('Coat Roughness',.26)
    n=s.bump(s.add(pores,s.mul(.26,oak)),.169,.68)
    s.bump(tools,.013,.65,n,coat=True)
    return s.finish()

# (azimuth, height, reach along rim, reach in height, depth). A cluster at the
# repaired end, one opposite and others where hands or the shelf rub the wood.
CHIP_POS=((14,6.2,21.,6.,.38),(42,9.,17.,8.9,.65),(48,4.,6.,9.,.29),
          (69,11.6,8.,4.7,.29),(86,10.5,13.,7.,.39),(109.,9.,16.,5.,.83),
          (113.,5.6,8.5,4.5,.28),(135.,6.,22.7,7.,.49),
          (169.,-2.,11.,7.,.56),(209.,10.4,14.,7.4,.45),(254.,6.4,24.,8.8,.29),
          (310.,9.8,15.,7.8,.69))
PIN_RADII=(158.4,171.8)
LIP_SEGMENTS=464
def paint_surface(images):
    """Older bottle green with a thin, still legible cream line inside and outside."""
    s=Shader('Teal on turned edge','3F7D7A')
    x,y,z=s.sep()
    r=s.vec('LENGTH',s.pack(x,y,0))
    wear=s.attr('wear')
    ding=s.attr('chip')
    age=s.noise(31,4,.59,title='Old paint')
    torn=s.noise(3.64,4,.64,dist=.21,title='Peeling')
    grit=s.noise(.72,3,.62,title='Flakes')
    drag=s.noise(1.43,3,.6,v=s.pack(s.mul(x,.44),s.mul(y,.44),z),title='Brush drag')
    fray=s.add(s.mad(torn,.62,-.31),s.mad(grit,.44,-.22))
    brush=s.add(s.mad(age,2.35,-1.175),s.mad(torn,.79,-.395))
    cream=0.
    for j,d in enumerate(PIN_RADII):
        # One line wanders a little farther from the lip than the other.
        band=s.sub(s.add(r,s.mul(brush,(1.09,.69)[j])),d)
        band=s.add(band,s.mad(grit,.38,-.19))
        band=s.add(s.ab(band),s.mad(drag,.45,-.22))
        cream=s.calc('MAXIMUM',cream,s.remap(band,.61+.11*j,.87+.11*j,1,0))
    cream=s.mul(cream,s.remap(z,8,10))
    base=s.ramp(age,[(.17,'244C49'),(.42,'326560'),(.62,'477F7B'),(.82,'70A39C')])
    base=s.mix(base,s.mix('D1AD78','EEDEB1',torn),cream)
    paint=s.mix(base,s.mad(drag,.86,.52),1.,'MULTIPLY')
    # Edge chips expose dull primer round abraded patches of the same wood.
    attr=s.add(s.mad(wear,.55,.047),s.mul(ding,.653))
    # Long flakes on exposed fibre ends, short chips in hard latewood.
    u,v=oak_coords(s)
    torn_edge=s.noise(.862,4,.6,v=s.pack(u,s.mul(v,.22),s.mul(z,.37)),dist=.18)
    fray=s.add(fray,s.mad(torn_edge,.386,-.193))
    cut=s.mul(s.remap(s.attr('split'),.44,1.),s.remap(grit,.27,.61))
    score=s.add(s.add(attr,s.mul(fray,1.84)),s.mul(cut,.33))
    primer=s.remap(score,.62,.80)
    bare=s.remap(score,.748,.853)
    wood=oak_surface(s,images,u,s.add(v,z),True)
    wood=s.mix(wood,'4D2E1D',s.remap(torn_edge,.24,.68,.94,.03))
    wood=s.mix(wood,s.mad(grit,1.21,.32),1.,'MULTIPLY')
    # A handled edge discolours in the worn paint. The little fresh nicks
    # have a line of chalky primer on their shoulders.
    residue=s.mix('75492E','E9C68E',s.remap(torn,.31,.61))
    paint=s.mix(paint,residue,s.mul(primer,.85))
    paint=s.mix(paint,wood,bare)
    scum=s.mul(s.remap(r,154,156,1,0),s.remap(z,.05,3.3,.54,0))
    paint=s.mix(paint,'33291D',scum)
    s.set('Base Color',paint)
    s.set('Roughness',s.add(s.remap(torn,.21,.79,.52,.31),s.mul(bare,.21)))
    s.set('Coat Weight',s.mad(bare,-.086,.115))
    s.set('Coat Roughness',.34)
    edge=s.bump(s.mad(bare,-1.,s.mul(cream,.27)),.245,.87)
    s.bump(s.add(drag,s.mul(grit,.77)),.162,.71,edge,coat=True)
    return s.finish()

def keys_material(disc,im):
    s=Shader('Field maple','D8B573',.44)
    x,y,z=s.sep()
    bend=s.noise(13,3,.53)
    v=s.pack(s.mul(x,.115),s.add(y,s.mad(bend,2.7,-1.35)),s.mul(z,1.1))
    log=s.vec('MULTIPLY',s.node('ObjectInfo').outputs['Random'],(3.,7.,.2))
    n=s.noise(1.92,4,.56,v=s.vec('ADD',v,log),dist=.23)
    vessels=s.noise(.48,3,.61,v=v,dist=.214)
    w=s.noise(.91,2)
    maple=s.ramp(n,[(.18,'835322'),(.38,'B88A59'),(.52,'D4B58A'),(.77,'F4DBA1')])
    end=s.remap(s.add(s.ab(x),s.mad(vessels,7.,-3.5)),15.81,20.1,0,.84)
    maple=s.mix(maple,s.mad(vessels,1.16,.41),1.,'MULTIPLY')
    maple=s.mix(maple,'704527',s.mul(end,.87))
    # The outer key absorbs more oil from hands than the one on the deck.
    exposed=s.attr('rimkey')
    maple=s.mix(maple,'95653D',s.mul(exposed,s.remap(n,.33,.62,.52,.22)))
    # The replacement stock has its own grain but later knife cuts
    # continue from the oak uninterrupted across the first key.
    ref=s.node('TexCoord','Continuous strokes')
    ref.object=disc
    a,b,_=s.sep(ref.outputs['Object'])
    uv=s.pack(s.mad(a,1000./PATCH,.5),s.mad(b,1000./PATCH,.5),0.)
    deep,lip,_=s.sep(picture(s,im,uv))
    scar=s.mul(deep,s.sub(1.,exposed))
    dust=s.mul(lip,s.sub(1.,exposed))
    dry=s.noise(.73,3,.61,v=s.pack(s.mul(x,.267),y,z),dist=.24)
    lines=s.mul(s.remap(dry,.25,.41,.78,.0),s.remap(w,.31,.56))
    # End grain drinks the oil, and the raised lip collects it unevenly
    # around the glue joint. A little colour remains from the old paint.
    border=s.add(s.attr('shoulder'),s.mad(w,1.34,-.67))
    oil=s.remap(border,.18,1.75,.81,0.)
    brown=s.mix('4C2D16','543D24',dry)
    glaze=s.mix(brown,'21443A',s.mul(exposed,s.remap(vessels,.44,.63)))
    maple=s.mix(maple,glaze,s.mul(oil,s.remap(w,.24,.64,.93,.22)))
    maple=s.mix(maple,'603516',s.add(s.mul(lines,.82),s.mul(scar,.93)))
    maple=s.mix(maple,'FADFA4',s.mul(dust,.63))
    s.set('Base Color',maple)
    n=s.bump(n,.14,.72)
    n=s.bump(s.add(vessels,s.mul(.73,w)),.082,.9,n)
    s.bump(s.sub(s.mul(dust,.39),s.add(scar,s.mul(lines,.566))),.226,.82,n)
    s.set('Roughness',s.remap(w,.27,.74,.37,.57))
    return s.finish()

def socket(nx):
    interior=[.905*i/nx for i in range(-nx,nx+1)]
    e=[.961,.989,1.,1.013] if nx>18 else [.948,.978,1.,1.032]
    return [-v for v in reversed(e)]+interior+e

def joinery(root,disc,im):
    """Two individually chiselled bow ties. Scrape their tops to the actual curved surface.
    The dark border is aged glue. Width varies slightly around the ends.
    """
    from mathutils.bvhtree import BVHTree
    from region_fruit_tools import smoothstep
    tree=BVHTree.FromPolygons([v.co*1000 for v in disc.data.vertices],
                             [f.vertices[:] for f in disc.data.polygons])
    glue=Shader('Repair joint','60432C',.624)
    glue.set('Base Color',glue.ramp(glue.noise(.78,3,.58),[(.3,'341D10'),(.68,'906543')]))
    dark=glue.finish()
    maple=keys_material(disc,im)
    for j,r in enumerate(KEYS):
        z=(0.,12.)[j]
        tilt=REPAIR-pi/2+(.014,-.019)[j]
        b=Shell()
        xx,yy=socket(28),socket(14)
        margin=[]
        def hewn(u,v):
            # The two stations have different offsets at the waist of the dovetail.
            a=abs(u)
            m=(v+1.)*.5
            if u<0:
                xe=-19.7-.2*m
                ye=-7.91+v*.06+15.45*m
            else:
                xe=19.91-.26*m
                ye=-7.65+14.86*m
            x=xe*a+(.73-.52*m-.37*j)*(1.-a)
            y=ye*a+(-3.54+7.05*m+.19*j)*(1.-a)
            # One tiny chisel tear-out near one corner and less than a tenth of wandering.
            y+=.045*sin(x*1.54+j)+.015*cos(x*3.76-j)
            x+=.06*cos(.86*y+7*j)+.024*sin(6.3*y)
            x+=.23*exp(-((x-19.5)**2+(y-5.)**2)*1.54)
            # Probe the turned rim. On the crack itself use the adjacent flat.
            top=0.
            if j:
                cx=r*cos(REPAIR)+x*cos(tilt)-y*sin(tilt)
                cy=r*sin(REPAIR)+y*cos(tilt)+x*sin(tilt)
                hit=tree.ray_cast((cx,cy,14.),(0.,0.,-1.),4.)[0]
                if hit is not None and abs(x)>2.12:top=min(hit.z-z,0.)
            shoulder=max((abs(v)-.948)*6.7,(a-.961)*10.1)
            h=.092-.056*smoothstep(0.,.34,shoulder)
            h+=.019*sin(3*u+1.1*j)*cos(1.6*v)
            # Leave a few hundredths over the rounded fillet for hand scraping.
            h+=.046*smoothstep(-.01,-.27,top)
            margin.append(min((1.-a)*19.8,(1.-abs(v))*(3.54+4.2*a)))
            return b.point((x,y,h+top))
        grid=[[hewn(x,y) for x in xx] for y in yy]
        for row in range(1,len(yy)):
            for k in range(1,len(xx)):
                inset=abs((xx[k-1]+xx[k])*.5)<1 and abs((yy[row-1]+yy[row])*.5)<1
                b.face((grid[row-1][k-1],grid[row-1][k],grid[row][k],grid[row][k-1]),int(inset))
        rim=grid[0][:-1]+[q[-1] for q in grid[:-1]]+grid[-1][:0:-1]+[q[0] for q in grid[:0:-1]]
        base=b.ring((b.v[i][0],b.v[i][1],-3.12) for i in rim)
        b.span(base,rim)
        b.face(base[::-1])
        o=b.mesh('Field_key' if j==0 else 'Rim_key',[dark,maple],root,False)
        a=o.data.attributes.new('rimkey','FLOAT','POINT')
        a.data.foreach_set('value',np.full(len(b.v),j,np.float32))
        a=o.data.attributes.new('shoulder','FLOAT','POINT')
        a.data.foreach_set('value',np.asarray(margin+[0.]*len(rim),np.float32))
        o.location=mm((r*cos(REPAIR),r*sin(REPAIR),z))
        o.rotation_euler.z=tilt

def rim_sections():
    # Meridional section of the turned plate, running from underside to cutting surface.
    p=[(56,-B.DISC_T*1000,1),(85,-18,1),(115,-18,1),(146,-18,1),(153,-17.96,1),
       (161,-16.6,1),(169,-12,1),(173.2,-7.5,1),(174.4,-5.2,1),(175,-3.,1),
       (175,2,1),(174.87,4.6,1),(174.85,6,1),(174.5,8.4,1),(173.9,10.2,1),
       (172.9,11.38,1),(172.45,11.62,1),(170.74,11.92,1),(169,12,1),(165,12,1),
       (161,12,1),(159.05,11.94,1),(157.4,11.75,1),(156.72,11.52,1),
       (156.21,11.03,1),(155.72,10.23,1),(155.21,8.91,1),(155,5,1),
       (155,2.3,1),(154.7,1.07,1),(154.1,.37,1),(153.2,.07,1),(152.5,0,1)]
    return p+[(r,0,0) for r in range(152,55,-4)]

def checked_rim(root,wood,paint):
    """A single closed turned shell with the two irregular walls of an actual radial check."""
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    from region_fruit_tools import smoothstep
    wall=Shader('Oak in split','674224',.81)
    fibres=wall.noise(1.13,3,.51,v=wall.vec('MULTIPLY',wall.xyz,(1.,.17,1.)))
    wall.set('Base Color',wall.ramp(fibres,[(.22,'26120A'),(.51,'754B2F'),(.67,'CAA474')]))
    wall.bump(fibres,.29,.84)
    dark=wall.finish()
    n=LIP_SEGMENTS
    b=Shell()
    p=rim_sections()
    edges=[]
    crack=[]
    patches=[]
    left,right=[],[]
    rng=random.Random(BOARD_SEED+6)
    # Round and erode the ragged cut separately from the lathe profile.
    stations=[0.,.064,.19,.413,*range(1,n),n-.413,n-.19,n-.064,n]
    for k,(r,z,m) in enumerate(p):
        before,after=p[max(0,k-1)],p[min(k+1,len(p)-1)]
        dr,dz=after[0]-before[0],after[1]-before[1]
        h=hypot(dr,dz)
        nr,nz=dz/h,-dr/h
        # Uneven split nearly along grain. Thin at its blind end.
        w=(.107+.57*smoothstep(60,161,r))*rng.uniform(.83,1.11)
        jog=.33*sin(r*.32+z*.11)+.37*cos(.1*r+z*.2)+rng.uniform(-.33,.33)
        row=[]
        for i in stations:
            if i==n and r==56:
                row.append(row[0])
                continue
            d=min(i,n-i)
            spread=(w if i<n//2 else -w) if r!=56 else 0.
            t=REPAIR+tau*i/n+(jog+spread)*exp(-d*d/14.)/r
            rr,zz=r,z
            if d<.4:
                erode=smoothstep(57,101,r)*(.171+.084*sin(r*.861+z*1.1+i*.55))
                dent=erode*exp(-(r*d*tau/(n*.157))**1.17)
                rr-=nr*dent
                zz-=nz*dent
            # Small knocks, loss to wood and worn corners are concentrated together.
            rub=chip=0.
            if r>153:
                rub=.95*exp(-((r-173.9)/1.58)**2-((z-9.85)/3.41)**2)
                rub+=.76*exp(-((r-156.7)/1.41)**2-((z-11.13)/2.91)**2)
                rub+=.61*exp(-((r-173.7)/1.56)**2-((z+6.2)/3.9)**2)
                rub+=.2*exp(-((r-175)/4.25)**2)
                ruffle=.117*sin(11*t)+.082*cos(29*t-.241*z)+.058*sin(61*t+r*.21)
                rr+=ruffle
                for angle,height,length,depth,amount in CHIP_POS:
                    a=(t-radians(angle)+pi)%tau-pi
                    d2=(a*174/length)**2+((z-height)/depth)**2+((r-173.7)/7.5)**2
                    if d2>3.: continue
                    chip=max(chip,1.11*exp(-d2*1.54))
                    cut=amount*exp(-2*d2)*(1.+.36*cos(t*228.+z*.84))
                    rr-=cut
                    zz-=.44*cut*smoothstep(8,12,z)
            if m and 152<=r<154: rr+=.27*cos(31*t)+.12*sin(129*t)
            row.append(b.point((rr*cos(t),rr*sin(t),zz)))
            crack.append(exp(-(r*d*tau/(n*1.77))**2)*smoothstep(56,69,r))
            edges.append(rub)
            patches.append(min(1.,chip+.42*exp(-d*d/.023)))
        left.append(row[0])
        right.append(row[-1])
        if k==0:b.face(row[:-1][::-1],1)
        else:b.span(prev,row,m,closed=False)
        prev=row
    b.face(row[:-1],0)
    planar=[Vector((r,z,0)) for r,z,m in p]
    for a,c,d in tessellate_polygon([planar]):
        u,v=planar[c]-planar[a],planar[d]-planar[a]
        if u.cross(v).z<0: c,d=d,c
        b.face((left[a],left[c],left[d]),2)
        b.face((right[a],right[d],right[c]),2)
    o=b.mesh('Disc_and_lip',[wood,paint,dark],root)
    for f in reversed(o.data.polygons[:]):
        if f.material_index!=2: break
        f.use_smooth=False
    for key,values in [('wear',edges),('chip',patches),('split',crack)]:
        a=o.data.attributes.new(key,'FLOAT','POINT')
        a.data.foreach_set('value',np.asarray(values,dtype=np.float32))
    return o

def plate(root):
    images=oak_images()
    assert len(CHIP_POS)==CHIPS
    im=wear_map()
    disc=checked_rim(root,grain(images,im),paint_surface(images))
    joinery(root,disc,im)

def foot(root):
    wood=foot_material()
    # Broad contact pad, softly relieved toward the outer bead. It can rock in
    # without that bead cutting through the door on the last 1.26 degree tilt.
    p=[(28,-63,0),(35,-63,0),(42,-62.94,0),(48,-62.85,0),
        (54,-62.73,0),(61,-62.58,0),(67,-62.45,0),(70.2,-62.36,0),
        (73.2,-62.17,0),(74.45,-61.7,0),(75,-60.7,0),(75,-59,0),(74.52,-57.8,0),
        (73.62,-57,0),(72.1,-56.45,0),(71.9,-56,0),(72,-55.4,0),(71.86,-53.94,0),
        (70.5,-52.5,0),(64,-50.7,0),(59,-49,0),(55.9,-47.8,0),(54,-46,0),
        (53.3,-44.2,0),(53.5,-42.55,0),(55,-39,0),(57.8,-35.6,0),
        (63.4,-31.3,0),(70.9,-27.56,0),(77,-25.53,0),(82,-24.94,0),(84.5,-23.7,0),
        (85,-22.56,0),(85,-19,0),(84,-17.6,0)]
    Shell().lathe(p,208).mesh('Pedestal',wood,root)

def run_down(o,base_coords,i,x,y,r,impact):
    """The very same drop on the knife and on the oak. Grow at the exposed
    end of the incision. Remain pinned to one station of the bevel until
    the advancing foot of the drop reaches the wood, squash and rebound."""
    from region_fruit_knife import HARDENED_BAND
    from region_fruit_pear import steel_frame
    from region_fruit_tools import smoothstep
    side=1 if i==0 else -1
    first=impact-(3 if i==0 else 6)
    # The borrowed frames at each end of the shot are exactly the same in
    # all assemblies. Only S6 contains the moment of impact.
    if B.SID!='S6':
        return
    vv=np.array(base_coords,dtype=np.float64)
    u,v,h=vv.T
    o.shape_key_add(name='On the wood',from_mix=False)
    keys=o.data.shape_keys
    keys.name=o.name+'_Surface_tension'
    keys.use_relative=False
    keys.eval_time=0.
    keys.keyframe_insert("eval_time",frame=B.lf(first-1))
    last=None
    for j in range((impact-first)*4+1):
        g=first+j*.25
        stroke=smoothstep(first,impact-.12,g)
        size=.002+.945*stroke**.61
        blade=B.board(impact).inverted() @ steel_frame(g)
        X,Y,Z=blade.translation*1000.
        # The first bead begins on the exposed part of the grind, just
        # ahead of the peel, and slips back along the blade during the draw.
        station=y-10.+(.83*(1.-stroke) if not i else 0.)
        dy=v*size*.877
        # Slowly elongate towards the honed edge, leaving a narrow tail
        # attached above the belly. The last 0.4 mm rests on the wood.
        centre=r*(1.62-stroke*.81)
        dz=centre-side*u*size*1.21
        dz=np.maximum(.0,dz)
        band=HARDENED_BAND+.264*np.sin(.084*(station+dy))+.086*np.cos(.31*(station+dy))
        w=np.where(dz<.31,.015+.10*dz/.31,.115+(.997-.115)*(dz-.31)/(band-.31))
        outside=np.maximum(.0,w+h*size*1.11)
        water=np.stack((X+side*outside-x,Y+station+dy-y,Z+dz),axis=1)
        key=o.shape_key_add(name='Juice_%07.3f'%g,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',(water*.001).astype(np.float32).ravel())
        keys.eval_time=key.frame
        if j==0: keys.keyframe_insert('eval_time',frame=B.lf(g-.25))
        keys.keyframe_insert('eval_time',frame=B.lf(g))
        last=water
    for d,flat,scale in ((.34,.58,(.99,.96,.7)),(.68,.93,(1.16,1.09,.65)),(1.,1.,(1.,1.,1.))):
        # Keep liquid on the steel and the wood through the turn.
        mapped=(1.-flat)*last+flat*vv*np.asarray(scale)
        if flat<1: mapped[:,2]-=max(0.,mapped[:,2].min()+.01)
        key=o.shape_key_add(name='Impact_%.2f'%d,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',(mapped*.001).astype(np.float32).ravel())
        keys.eval_time=key.frame
        keys.keyframe_insert('eval_time',frame=B.lf(impact+d))
    B.linear(keys)

def juice(root):
    """Two small, clear beads at the cuts. Low receding contact line on absorbing wood."""
    import craft
    m=craft.broth('FRUIT_Pear_juice',ior=1.358,oil=0,ripple=0,depth_tint=0)
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=rgb('FFFBEB')
    p.inputs['Roughness'].default_value=.134
    for i,(x,y,r,g) in enumerate(DROP_LOC):
        # Uneven meniscus, taut top. The rim on the downhill side stays pinned longer.
        def cap(a,w,h,j):
            waviness=.022*cos(4*a+.42)+.032*sin(7*a-.72)+.044*sin(3*a)
            w*=r*(1.+.53*waviness*(1.-h)**3)
            return w*cos(a),w*(1.18-i*.078)*sin(a)+.034*r*(1.-h)*cos(a*2.)*w,h*r
        a=radians(79.-3.4*i)
        # A pinned footprint and a spherical cap, flattened slightly as it soaks in.
        profile=[(.96,-.034,0),(.997,-.017,0)]
        for t in np.linspace(a,.032,19):
            profile.append((sin(t)/sin(a),(cos(t)-cos(a))/sin(a),0))
        b=Shell().lathe(profile,52,cap)
        o=b.mesh('Juice_%02d'%i,m,root)
        run_down(o,b.v,i,x,y,r,g)
        first=g-(3 if i==0 else 6)
        linear_scale(o,[(first-.25,.0001),(first,1.),(g+1,1.),(g+2,(.97,.98,1.12)),(g+4,1.),
                        (468,(1.04,1.09,.81)),(517,(1.04,1.1,.745)),
                        (525,(.95,1.45,.59)),(532,(1.03,1.19,.625)),(620,(1.067,1.18,.41)),
                        (669,(1.06,1.22,.36)),(720,(1.075,1.26,.24))])
        for f,drift in [(g,0.),(g+3,.45),(461,.6),(517,.71),(526,2.85),(533,2.42),(670,2.52)]:
            o.location=mm((x+.045*drift,y-drift*(1. if i==0 else .81),0))
            o.keyframe_insert('location',frame=B.lf(f))
        B.linear(o)

def crust():
    s=Shader('Broken bread','A96931',.66)
    x,y,z=s.sep()
    pore=s.noise(.39,3,.67,dist=.17)
    n=s.noise(.74,3,.61)
    crumb=s.ramp(pore,[(.19,'89542D'),(.43,'C4905E'),(.67,'FDE3BA')])
    brown=s.ramp(n,[(.18,'391B0E'),(.4,'773614'),(.56,'B46724'),(.77,'C89049')])
    skin=s.remap(s.add(z,s.mad(n,3.1,-1.5)),.25,.38)
    s.set('Base Color',s.mix(crumb,brown,skin))
    s.set('Roughness',s.mad(skin,-.16,.693))
    s.bump(pore,.213,.94)
    return s.finish()

def crumb_shape(x,y,z):
    """One jagged piece of crust with torn-out cells on the pale side."""
    w=1.+.14*cos(7*x+.76)*cos(6*y)+.063*sin(z*11-y*4)+.067*cos(8*y+4*x)
    for a,b,c in ((.7,.45,-.42),(-.61,.54,-.65),(-.4,-.74,.11),(.55,-.42,.1)):
        w-=.34*exp(-18*((x-a)**2+(y-b)**2+(z-c)**2))
    return (x*w+.24*y-.17*z,y*w,z*w-.12*x+.05*y)

def crumb():
    """From the low painted lip into free fall, then two little hops on the yellow door."""
    o=ellipsoid('Crumb',None,crust(),(0,0,0),(2.48,1.80,1.56),n=22,rings=16,shape=crumb_shape)
    # Anchor on the lowest point of the ragged underside.
    h=-min(v.co.z for v in o.data.vertices)
    def depart(g):
        f=max(0.,g-519)
        return B.pt(board_at_shutter(g),(-.064+.00021*f*f,-.148-.00162*f*f,.012+h))
    release=522.25
    p=depart(release)
    v=(p-depart(release-.08))*(B.FPS/.08)
    def flights(p,v,bounce):
        G=9.81
        z=B.TOP+h
        duration=(v.z+(v.z**2+2*G*max(0.,p.z-z))**.5)/G
        def ballistic(t):return p+t*v+B.V((0,0,-G*t*t*.5))
        q=ballistic(duration)
        return duration,ballistic,q,B.V((v.x*.58,v.y*.55,bounce*(duration*G-v.z)))
    arcs=[]
    start=release
    for rebound in (.21,.27,0.):
        dt,fn,p,v=flights(p,v,rebound)
        arcs.append((start,start+dt*B.FPS,fn))
        start+=dt*B.FPS
    def pose(g):
        if g<=release:
            return B.tr(depart(g))@board_at_shutter(g).to_quaternion().to_matrix().to_4x4()@B.rot('Z',8*max(0.,g-519)**2)
        for a,b,f in arcs:
            if g<=b:
                q=f((g-a)/B.FPS)
                break
        else:q=p
        t=B.ease(g,release,arcs[0][1])
        return B.tr(q)@B.rot('X',-23+383*t)@B.rot('Z',259.5+188*t+54*B.ease(g,arcs[0][1],start))
    o.rotation_mode='QUATERNION'
    prev=None
    for f,g in B.frames():
        n=4 if 518<=g<start else 1
        for j in range(n):
            m=pose(g+j/n)
            rot=m.to_quaternion()
            if prev is not None and rot.dot(prev)<0:rot.negate()
            o.rotation_quaternion=rot
            o.location=m.translation
            for key in ('rotation_quaternion','location'):o.keyframe_insert(key,frame=f+j/n)
            prev=rot
    B.linear(o)

def board():
    root=rig('Board',B.board)
    plate(root)
    foot(root)
    juice(root)
    crumb()
