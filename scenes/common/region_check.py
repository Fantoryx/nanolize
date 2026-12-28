"""Sandro, the younger door carrier. CHECK, The pear tree on the roof."""
import sys,os
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import humankit as hk
import bpy,math
from math import sin,cos,pi
from mathutils import Vector as V
import numpy as np
import base as B
import region_check_cloth as cloth
import region_check_act as act
import region_check_skin as skin
import region_check_dermis as dermis
import region_check_glass as glass
import region_check_contact as contact
import region_check_workwear as workwear

NAME='CHECK_Sandro'
WHO='M_CHECK'
SEED=6638
STRANDS=37300
CARGO='cortu_cargo_pants'
SLACKS='toigo_wool_pants'
SHOES='shoes02'
def cast():
    return hk.make(NAME, dict(sex='male',age=30,height=B.HEIGHT[WHO],weight=.45,muscle=.69,proportions=.58,
        ethnicity={'african':.59,'caucasian':.41},seed=SEED,skin='young_african_male',skin_tone=1.13,
        face_strength=.62,face=dict(cheek_bones=.26,cheek_volume=-.44,cheek_inner=-.14,chin_forward=.28,
        jaw_width=.19,nose_width=-.16,nose_depth=.16,brow_height=-.17,eye_open=-.13,
        eye_size=.11,eye_bags=.2,mouth_width=.02,ear_wing=-.26,head_width=-.18),
        hair=dict(style='curly',colour='black',length=.022,top=1.78,curl=(.0036,2.8),frizz=.13,lift=.69,bend=.26,
        clump=.75,recede=.15,strands=STRANDS),beard=dict(style='short',length=.008,colour='dark_brown',density=.76),
        eyes='brown',clothes=[CARGO if B.STATE=='C' else SLACKS],shoes=SHOES,subdiv=1))

def septum(a,P,coll):
    frame=hk._face_frame(hk._Surface(P['body']),a)
    x,y,z=frame['nose_tip']
    centre=V((0,y+.006,frame['nose_base_z']+.0004))
    gold=cloth.plain('Gold','EAB059',.22,.92)
    pts=[];faces=[]
    for i in range(36):
        t=i*2*pi/36
        n=V((cos(t),.11*sin(t),sin(t)))
        for j in range(9):
            b=j*2*pi/9
            pts.append(centre+n*(.0053+.00088*cos(b))+V((0,.00088*sin(b),0)))
            m=i*9+j;k=i*9+(j+1)%9
            faces.append((m,k,(k+9)%324,(m+9)%324))
    ob=cloth.geometry('Septum',coll,pts,faces,[gold])
    cloth.armature(ob,a,[{'head':1}]*len(pts))

def build():
    coll=B.collection('CHECK')
    if WHO not in B.CAST[B.STATE]:return
    groups=['objects','materials','images','node_groups','shape_keys','actions','meshes','hair_curves','armatures','collections']
    before={k:set(getattr(bpy.data,k)) for k in groups}
    a=cast()
    P=hk.parts(a)
    hk_coll=a.users_collection[0]
    for ob in list(hk_coll.objects):
        coll.objects.link(ob)
        hk_coll.objects.unlink(ob)
    bpy.data.collections.remove(hk_coll)
    work=B.STATE=='C'
    workwear.trousers(a,P[CARGO if work else SLACKS],coll,work)
    workwear.shoes(a,P[SHOES],coll)
    skin.haircut(P)
    skin.complexion(a,P)
    skin.eyes(P)
    dermis.detail(a,P)
    dermis.fuzz(a,P,coll)
    dermis.nails(a,P)
    import region_check_hands
    region_check_hands.model(a,P['body'])
    dermis.eyebrow(a,P,coll)
    septum(a,P,coll)
    shirt=cloth.henley(a,P,coll)
    cloth.settle_hem(shirt,P[CARGO if work else SLACKS])
    if work:
        workwear.sleeves(shirt)
        for s in 'LR':
            contact.door(a,P['body'],s)
    else:
        tumbler=glass.build(coll)
        glass.dew(coll,tumbler,a,P['body'])
        contact.pads(a,P['body'],'R')
        contact.tumbler_seat(P['body'],tumbler)
        if B.SID in ('S6','S7'):contact.pads(a,P['body'],'L')
    act.animate(a)
    # Name only data created here. Leave shared images and follow groups alone.
    for k in groups:
        for block in set(getattr(bpy.data,k))-before[k]:
            if not block.name.startswith('CHECK_'):block.name='CHECK_'+block.name
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection
