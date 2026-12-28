"""Face planes and gathering the hair. All fields live on the rest mesh."""
import numpy as np
from math import pi
import region_guests as G
from region_guests import GARDENER, GRAN, HOST, hk
from region_guests_fabric import fade, vertex_float
from region_guests_material import Shader

def portrait(body,w,surf,landmarks):
    # Map from the eye line on each individual, in mm. Use colour on the
    # curved surface, so the warm ear and cheek side survive a profile turn.
    ex,ey,ez=landmarks['eye']
    x,y,z=surf.co.T
    u=np.abs(x)*30/ex
    v=(z-ez)*63/(ez-landmarks['mouth_z'])
    front=fade(ey+.070,ey+.018,y)
    skin=np.ones((len(x),4))
    def egg(dx,dz,s,t,slope=0.):
        return np.exp(-((u-dx)/s)**2-((v-dz-(u-dx)*slope)/t)**2)*front
    def dye(weight,colour):
        skin[:,:3]*=1+weight[:,None]*(np.array(colour)-1.)
    ear=np.exp(-((z-landmarks['ear_z']-.011)/.026)**2-((y-landmarks['ear_y'])/.021)**2)*fade(.061,.074,abs(x))
    malar=egg(40,-21,20,10,.27)
    apples=egg(45,-35,25,19,.35)
    crease=egg(33,-53,5.7,11,-.80)
    lower=egg(44,-59,22,19,.44)
    sides=egg(15,-34,6,12,-.35)
    eye=egg(29,-7,20,6,.22)
    chin=egg(1,-82,17,8)
    bridge=egg(4,-16,6,17)+.56*egg(3,-32,8,8)
    temporal=egg(60,15,21,20)
    dye(ear,(1.29,.923,.84))
    dye(apples,(1.24,.936,.903))
    dye(malar,(1.16,1.39,1.53))
    dye(lower,(.85,.82,.81))
    dye(crease,(.78,.67,.71))
    dye(sides,(.80,.698,.69))
    dye(eye,(.78,.68,.841))
    dye(chin,(1.092,1.117,1.138))
    dye(bridge,(1.29,1.28,1.28))
    dye(temporal,(.872,.82,.81))
    dye(egg(10,-35,10,7,.1),(1.23,.899,.82))
    dye(egg(25,8,19,5,.14),(1.02,.753,.671))
    if w==GRAN:
        dye(egg(33,-43,30,37,.24),(1.22,1.21,1.27))
        dye(egg(28,-14,13,5,-.13),(.82,.773,.861))
        dye(egg(43,-18,19,4,.33),(1.24,1.28,1.25))
        dye(egg(28,-70,4,13,-.82),(.68,.61,.59))
    # Lip tubercles, cupid's bow and saliva at the centre of the lower lip.
    dye(egg(3,-73,19,3),(.72,.65,.58))
    dye(egg(25,-63,6,6,.32),(.52,.47,.416))
    skin[:,3]=np.clip(.92*malar+.33*apples+.29*bridge+.14*chin,0,1)
    field=body.data.color_attributes.new(name='Complexion',type='FLOAT_COLOR',domain='POINT')
    field.data.foreach_set('color',np.ascontiguousarray(skin,dtype='f').ravel())
    lip=egg(6,-65,22,4)
    vertex_float(body,'Lip cushion',lip)
    # Give the smile volume above each nasolabial fold. The fold deepens
    # with the zygomatic movement and gives way as she returns to the soil.
    for side,sign in [('Left',1),('Right',-1)]:
        key=body.data.shape_keys.key_blocks.get('mouthSmile'+side)
        if not key: continue
        a=egg(39,-33,18,18,.34)
        roll=egg(36,-48,10,13,-.75)
        corner=egg(23,-62,10,7,.29)
        bank=egg(27,-51,4,15,-1.25)
        mask=fade(0,.01,sign*x)*(surf.groups['body']>.1)
        delta=np.array([sign*(a*.00098+corner*.0013),
                        -.0031*a-.0017*roll+.0025*bank+.001*corner,
                         .0032*a+.0017*roll+.0015*corner]).T
        patch=np.empty_like(surf.co,dtype='f')
        key.data.foreach_get('co',patch.ravel())
        patch+=delta*mask[:,None]
        key.data.foreach_set('co',patch.ravel())

def colour(a,w,col):
    attr=a.node('Attribute')
    attr.attribute_name='Complexion'
    crest=attr.outputs['Alpha']
    col=a.blend(1,col,attr.outputs['Color'],'MULTIPLY')
    # Enough oil to break the sky over the high plane of her cheek.
    a.into('Roughness',a.math('MAXIMUM',.145,a.add(a.get('Roughness'),a.times(crest,-.118))))
    a.into('Coat Weight',a.add(a.get('Coat Weight'),a.times(crest,.233 if w!=GRAN else .164)))
    a.into('Specular IOR Level',a.lin(crest,.276,.48))
    a.into('Subsurface Scale',a.lin(crest,-.00054,.0024))
    return col

def lip_colour(a,w,col):
    cushion=a.attr('Lip cushion')
    color=a.blend(1,col,(1.15,.743,.798) if w!=HOST else (1.24,.821,.82),'MULTIPLY')
    color=a.blend(cushion,color,(1.28,1.27,1.29),'MULTIPLY')
    color=a.blend(.043,color,'B55449' if w==GARDENER else '884338')
    a.into('Subsurface Weight',.58)
    a.into('Subsurface Scale',.00137)
    a.into('Roughness',a.lin(cushion,-.074,.393))
    a.into('Coat Weight',a.lin(cushion,.108,.033))
    return color

def enamel(ob,w):
    # Incisors transmit slightly more blue at the thin edge. The whole
    # enamel body is warm against the very cool sky over the planting bed.
    ob.add_rest_position_attribute=True
    x,y,z=hk._np_co(ob.data).T
    vertex_float(ob,'Dental arch',fade(.004,.024,abs(x)))
    a=Shader(ob.data.materials[0])
    c=a.blend(1,a.get('Base Color'),(1.04,.768,.56),'MULTIPLY')
    c=a.blend(a.attr('Dental arch'),c,(.60,.535,.482),'MULTIPLY')
    a.into('Base Color',c)
    a.into('Specular IOR Level',.31)
    a.into('Subsurface Scale',.00113)
    a.into('Coat Weight',.185)
    a.into('Coat Roughness',.177)

def gather(pts,cu,arm,t,rng):
    """Draw locks together along the comb, anchored at scalp and knot.
    Several loose, curly ends pull backwards from behind the ear."""
    surf=hk._Surface(hk.parts(arm)['body'])
    head=hk._Head(surf,arm)
    n=G.KNOT_STRANDS
    p=pts[:n]
    length=np.linalg.norm(p[:,-1]-p[:,0],axis=1)
    unit=lambda x:x/np.maximum(1.e-7,np.linalg.norm(x,axis=-1,keepdims=True))
    axis=unit(np.array([0.,.45,.90]))
    side=np.cross(axis,[1,0,0])
    d=p-head.c
    angle=np.arctan2(d[:,0,0],d[:,0]@side)[:,None]
    # Draw in slightly different directions. Bulge and lift change along
    # each group and pick up an uneven band of skylight.
    ph=26*angle+2.5*np.sin(7*angle-.4)+1.15*np.cos(13*angle+.5)+1.3*np.sin(5*t+2*angle)
    k=.5+.5*np.cos(ph)
    gain=(.54+.46*np.sin(11*angle+2.6))*(.71+.29*np.cos(8*t+angle*13))
    gate=fade(.01,.10,length)[:,None]*np.sin(pi*t)**.74
    tangent=unit(np.cross(d,axis))
    normal=unit(d)
    p+=gate[:,:,None]*(normal*((.0047+.0082*gain)*k-.0019)[:,:,None] +
                         tangent*(.0054*np.sin(ph)+.0047*np.cos(13*angle+7*t))[:,:,None])
    # The lighter streaks are warmer brown hairs grouped in the raised
    # locks. Avoid stripes extending from the hairline into the knot.
    sun=np.zeros(pts.shape[:2],dtype='f')
    sun[:n]=np.clip((k**1.6)*(.57+.57*gain)*gate+rng.normal(.02,.14,(n,1)),0.,1.)
    knot=pts[n:]
    knot_rad=unit(knot-knot[:,5:].mean(axis=(0,1)))
    wind=np.sin(5*(knot_rad@axis)+3*t)+np.sin(knot_rad[:,:,1]*5-3*t)
    wrap=np.arctan2(knot_rad[:,:,0],knot_rad@side)
    turn=wrap*6+9*(knot_rad@axis)+2*np.sin(wrap*3-7*t)
    wind+=np.sin(turn)*.63+.18*np.cos(turn*2.6)
    wind+=rng.normal(0,.47,(len(knot),1))
    knot+= .0023*wind[:,:,None]*knot_rad*fade(.06,.2,t)[:,:,None]
    sun[n:]=np.clip(.108*wind+rng.random((len(knot),1))*.36,0.,1.)
    attr=cu.attributes.new('Sunned ends','FLOAT','POINT')
    attr.data.foreach_set('value',sun.ravel())
    tree=cu.materials[0].node_tree
    h=next(i for i in tree.nodes if i.type=='BSDF_HAIR_PRINCIPLED')
    c=tree.nodes.new('ShaderNodeAttribute');c.attribute_name='Sunned ends'
    m=tree.nodes.new('ShaderNodeMapRange')
    m.inputs['To Min'].default_value=.893
    m.inputs['To Max'].default_value=.44
    tree.links.new(c.outputs['Fac'],m.inputs['Value'])
    tree.links.new(m.outputs[0],h.inputs['Melanin'])
    h.inputs['Roughness'].default_value=.268
    h.inputs['Radial Roughness'].default_value=.317
    h.inputs['Melanin Redness'].default_value=.45
    h.inputs['Coat'].default_value=.31
    h.inputs['Random Color'].default_value=.17
    # A small halo of grouped hairs with different radii. Retain an
    # unbroken path from the anchored roots through each disturbed comb.
    # Short interrupted ends coming out of the top of the twist.
    stray=rng.choice(len(knot),240,replace=False)
    knot[stray]+=knot_rad[stray]*rng.uniform(.004,.014,(len(stray),1,1))*fade(.48,.84,t)[:,:,None]
    ii=rng.choice(np.flatnonzero(length>.096),440,replace=False)
    p[ii]+=normal[ii]*rng.uniform(.007,.021,(len(ii),1,1))*np.sin(pi*t[:,:,None])
    rr=p[:,0]
    base=np.flatnonzero((rr[:,2]<head.eye_z+.008)&(rr[:,1]>head.c[1]-.024)&(abs(rr[:,0])>.029))
    if len(base)>200:
        ii=rng.choice(base,174,replace=False)
        mix=np.linspace(0,1,p.shape[1])[None,:,None]
        start=rr[ii,None,:]
        d=unit(start-head.c)
        forward=unit(np.cross(d,[0,0,1]))
        bend=rng.uniform(.52,1.4,(len(ii),1,1))
        p[ii]=(start+d*(.011*np.sin(pi*mix*.83)+.007*mix)
              +forward*(.0047*bend*np.sin(8*mix*bend)+.008*mix)
              +np.array([0.,.004,-.038])*mix*bend)
