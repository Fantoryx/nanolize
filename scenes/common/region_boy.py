"""BOY · Luca at eight. Geometry is in the actor's rest space, metres.
The same child and wardrobe for A and D. No lights, props or runtime code.
"""
import bpy
import base as B
from region_boy_cast import hk,actor,NAME
from region_boy_play import perform
GROUPS=('meshes','materials','images','shape_keys','armatures','actions','hair_curves','node_groups','curves','textures','collections','objects')

def existing():
    return {k:set(getattr(bpy.data,k,())) for k in GROUPS}
def names(before):
    for k,was in before.items():
        for o in set(getattr(bpy.data,k,()))-was:
            if o.name!='BOY' and not o.name.startswith('BOY_'):
                o.name='BOY_'+o.name
def build():
    before=existing()
    collection=B.collection('BOY')
    if 'BOY' not in B.CAST[B.STATE]:return
    old=bpy.context.view_layer.active_layer_collection
    arm=actor()
    sub=bpy.data.collections[NAME]
    for o in list(sub.objects):
        collection.objects.link(o)
        sub.objects.unlink(o)
    bpy.data.collections.remove(sub)
    from region_boy_tools import bracelet
    from region_boy_skin import skin,teeth,eyes
    from region_boy_cloth import dress
    dress(arm)
    bracelet(arm)
    from region_boy_face import sculpt,corneas,waterline
    sculpt(arm)
    from region_boy_joint import joints
    joints(arm)
    skin(arm)
    teeth(arm)
    eyes(arm)
    corneas(arm)
    waterline(arm)
    from region_boy_hair import groom
    groom(arm)
    perform(arm)
    from region_boy_pressure import pads
    pads(arm)
    from region_boy_grit import flecks
    flecks(arm)
    from region_boy_vellus import fine_hairs
    fine_hairs(arm)
    names(before)
    bpy.context.view_layer.active_layer_collection=old
