import os
import sys
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import bpy, numpy as np, humankit as hk
import base as B
from mathutils import Vector as V, Matrix, Quaternion
WHO = 'M_BALD'
NAME = 'BALD_Salvo'
SEED = 3964
SUIT='male_casualsuit04'
SHOES='shoes02'
def person():
    face=dict(head_width=.15,head_height=.05,head_fat=.14,chin_height=.18,eye_bags=.70,eye_open=-.12,eye_size=-.05,brow_height=-.23,eye_spacing=.13,nose_width=.22,nose_tip=-.46,nose_length=.28,nose_volume=.35,nose_curve=.18,ear_size=.51,ear_lobe=.55,ear_wing=.24,cheek_bones=.12,jaw_width=.2,neck_width=.14,double_chin=.24,mouth_width=.16)
    return hk.make(NAME, dict(sex='male',height=B.HEIGHT[WHO],age=69,weight=.68,muscle=.56,proportions=.43,ethnicity={'caucasian':.92,'african':.08},skin_tone=.75,seed=SEED,face=face,face_strength=.53,eyes='brownlight',hair=dict(style='balding',colour='grey',grey=.74,recede=.82,strands=23000),beard=dict(style='moustache',colour='grey',grey=.57,length=.015,density=1.5),brow_colour='dark_brown',clothes=[SUIT],shoes=SHOES))


# The stock arms are short for this stature. Keep the 18 cm hand but give
# the humerus and forearm 28 and 25.5 cm between joint centres. Broaden
# the bellies of the forearm muscles, with a narrower band at the styloid.
def proportion(arm):
    bpy.context.view_layer.objects.active=arm
    arm.select_set(True)
    deltas={}
    for s in 'LR':
        b=arm.data.bones
        A,E,W=[b[k+s].head_local.copy() for k in ('upperarm01.','lowerarm01.','wrist.')]
        du=(E-A).normalized()*.037; df=(W-E).normalized()*.015
        for key in ('body',SUIT):
            o=hk.parts(arm)[key]; m=o.data
            co=hk._np_co(m)
            names=[n.name for n in b['upperarm01.'+s].children_recursive]+['upperarm01.'+s]
            wt=hk._vgroups(o,names)
            strength=np.minimum(1,sum(wt.values()))
            R=co-np.array(E)
            u,l=np.array((E-A).normalized()),np.array((W-E).normalized())
            t=R@u
            v=R@l
            d=np.clip(1+t/.24,0,1)[:,None]*np.array(du)
            d=np.where(((t+v)>0)[:,None],np.array(du)+np.clip(v/.24,0,1)[:,None]*np.array(df),d)
            d=np.where((v>.174)[:,None],np.array(du)+np.clip(v/.24,0,1)[:,None]*np.array(df),d)
            # Translate the entire wrist and fingers as one, retaining hand frame.
            d=np.where((v>.21)[:,None],np.array(du+df),d)
            bulge=(R-np.outer(v,l))*(.14+.046*np.exp(-((v-.083)/.049)**2))[:,None]
            bulge*=np.clip((.29-v)/.068,0,1)[:,None]
            bicep=(R-np.outer(t,u))*.093
            h=np.clip((v+t+.05)/.108,0,1)[:,None]
            flesh=bicep*(1-h)+bulge*h
            flesh*=np.clip((.092-np.linalg.norm(R-np.outer(v,l)*h-np.outer(t,u)*(1-h),axis=1))/.036,0,1)[:,None]
            delta=(d+flesh)*strength[:,None]
            if m.shape_keys:
                for k in m.shape_keys.key_blocks:
                    z=np.empty(len(co)*3,np.float32)
                    k.data.foreach_get('co',z)
                    k.data.foreach_set('co',(z.reshape(-1,3)+delta).astype('f').ravel())
            m.vertices.foreach_set('co',(co+delta).astype('f').ravel())
            m.update()
        deltas[s]=du,df
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        b=arm.data.edit_bones
        for s,(du,df) in deltas.items():
            for q in [b['wrist.'+s]]+list(b['wrist.'+s].children_recursive):
                q.head+=du+df;q.tail+=du+df
            for n,a,c in [('upperarm01.', V((0,0,0)),du*.29),('upperarm02.',du*.29,du),
                          ('lowerarm01.',du,du+.5*df),('lowerarm02.',du+.5*df,du+df)]:
                b[n+s].head+=a;b[n+s].tail+=c
        from region_bald_act import twist_bones
        twist_bones(arm)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    hk._RIGS.pop(arm.name,None)

def dress(arm):
    import region_bald_tailor
    parts=hk.parts(arm)
    region_bald_tailor.tailor(arm,parts[SUIT],parts[SHOES])

def build():
    c=B.collection('BALD')
    if B.STATE not in ('C','D'):return
    import region_bald_act as act
    groups=['actions','materials','meshes','images','shape_keys','node_groups','hair_curves','armatures','textures']
    old={k:set(getattr(bpy.data,k)) for k in groups}
    arm=person()
    sub=bpy.data.collections[NAME]
    c.children.link(sub);bpy.context.scene.collection.children.unlink(sub)
    proportion(arm)
    dress(arm)
    import region_bald_skin
    region_bald_skin.finish(arm)
    act.animate(arm)
    region_bald_skin.wet_rims(arm)
    for k in groups:
        for d in set(getattr(bpy.data,k))-old[k]:
            if not d.name.startswith('BALD_'):d.name='BALD_'+d.name
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection
