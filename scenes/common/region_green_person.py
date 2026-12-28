"""Livia, age forty. Stable model, armature-space patterns in metres."""
import os
import sys, math, json
import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Quaternion
from math import radians as rad, degrees as deg, pi, sin, cos, exp
import base as B
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import humankit as hk

SEED = 1782
BOB_COUNT = 37000
TEE = 'toigo_basic_tucked_t-shirt'
PANTS = 'toigo_harem_pants'
SHOES = 'toigo_flats'
NAME = 'GREEN_Livia'
WHO = 'W_GREEN'

def rgb(s):
    a = [int(s[i:i+2],16)/255 for i in range(0,6,2)]
    return tuple(((v+.055)/1.055)**2.4 if v>.04045 else v/12.92 for v in a)

def woman():
    return hk.make(NAME,dict(sex='female',age=40,height=B.HEIGHT[WHO],weight=.65,
        bust=.49,muscle=.45,proportions=.45,eyes='bluegreen',seed=SEED,face_strength=.47,
        face=dict(head_shape=('round',.52),head_width=.10,cheek_bones=.18,cheek_volume=.32,head_height=-.09,
                  nose_length=-.32,nose_depth=-.19,nose_tip=.11,nose_tip_width=.22,nose_curve=-.14,chin_height=-.14,
                  brow_angle=.11,brow_height=.17,eye_open=.18,eye_size=.18,eye_bags=.25,
                  mouth_width=.12,mouth_corners=.14,upper_lip=.10,lower_lip=-.04,neck_width=.1),
        skin='toigo_light_skin_female_freckles',skin_tone=.98,brows=None,
        hair=dict(style='bob',colour='ginger',part=-.19,strands=BOB_COUNT,grey=.014,length=.119,
                  lift=.27,clump=.58,frizz=.052),brow_colour='auburn',
        clothes=[dict(asset=TEE,colour=rgb('C9CF9A' if B.STATE=='B' else '7E9A3C'),keep_shading=0),
                 dict(asset=PANTS,pattern='stripes',angle=90,scale=.013,colour=rgb('4A3A2C'),colour2=rgb('614C38'),keep_shading=0)],
        shoes=dict(asset=SHOES,colour=rgb('805136'),keep_shading=0)))

def tailored_body(parts):
    # Keep only exposed skin and a generous overlap beneath hems.
    body=parts['body']
    co=hk._np_co(body.data)
    x,y,z=co.T
    under=(z<1.264+.088*hk._smooth(.048,.097,np.abs(x)))&(z>.862)&(np.abs(x)<.196)
    under|=(np.abs(x)>.102)&(np.abs(x)<.193)&(z>1.243)&(z<1.415)
    under|=(np.abs(x)>.116)&(np.abs(x)<.212)&(z>1.222)&(z<1.393)
    under|=(np.abs(x)>.195)&(np.abs(x)<.217)&(z>1.249)&(z<1.338)
    # Back yoke and the upper two thirds of each arm, under both sleeves.
    under|=(y>.008)&(np.abs(x)<.13)&(z<1.38)&(z>1.16)
    for side in ('L','R'):
        p=body.parent.data.bones['upperarm01.'+side].head_local.copy()
        q=body.parent.data.bones['lowerarm01.'+side].head_local.copy()
        d=np.array((q-p).normalized())
        h=(co-np.array(p))@d
        ray=np.linalg.norm(co-np.array(p)-h[:,None]*d,axis=1)
        under|=(h<.114)&(ray<.096)&(h>-.038)&(z<1.4)
    vg=body.vertex_groups.new(name='GREEN_under_blouse')
    vg.add(np.where(under)[0].tolist(),1.0,'REPLACE')
    md=body.modifiers.new('GREEN_under','MASK')
    md.vertex_group=vg.name;md.invert_vertex_group=True
    body.modifiers.move(len(body.modifiers)-1,len(body.modifiers)-2)
    # Ease through bust and waist
    for item in (body,parts[TEE],parts[PANTS]):
        item.modifiers[0].use_deform_preserve_volume=True
    o=parts[TEE]
    for v in o.data.vertices:
        x,y,z=v.co; r=abs(x)
        if r<.162 and z<1.32:
            v.co.y-=.013*hk._smooth(.02,-.13,y)*hk._smooth(1.32,1.205,z)
            v.co.x*=1+.055*hk._smooth(1.29,1.01,z)
            v.co.z-=.038*hk._smooth(1.072,.975,z)
    o.data.update()

def waves(parts):
    o=parts['hair']
    pts=np.empty((len(o.data.points),3),np.float32)
    o.data.points.foreach_get('position',pts.ravel())
    x,y,z=pts.T
    u=np.tile(np.linspace(0,1,16),len(x)//16)
    grow=hk._smooth(0,.33,u)
    side=np.sign(x)
    front=hk._smooth(-.025,-.12,y)
    mask=hk._smooth(1.643,1.573,z)*grow
    offset=np.maximum(0,.080-np.abs(x))
    x+=side*offset*front*mask
    y+=.054*front*mask*hk._smooth(1.604,1.522,z)
    x+=side*grow*(.006+.005*np.sin(82*z+42*y+1.2*side))
    o.data.points.foreach_set('position',pts.ravel())
    o.data.update_tag()
