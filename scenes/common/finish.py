"""Assembly adjustments to neighbouring rigs. Film time in global frames."""
import sys
import bpy
from mathutils import Vector
import base as B

def _plant(arm, hk, ch):
    if not bpy.data.objects.get('GARDEN_S1_S_rail_2'):
        return
    left = {f:v for f,v,_ in ch['hand_L']}
    right = {f:v for f,v,_ in ch['hand_R']}
    bow = {f:v for f,v,_ in ch['bow']}
    if abs(right[B.lf(128)]['at'][0]+1.889) > .018:
        return
    # Leave adjacent pads of soil for the rake and the second pat. Ease
    # back a few degrees as the lower hem reaches the cap of the bed.
    for f,g in B.frames():
        if g<114: continue
        dx = .050 * B.ease(g,116,121)
        dx_right = .040 * B.ease(g,120,125)
        la = dict(left[f], at=Vector(left[f]['at'])+Vector((dx,0,0)))
        ra = dict(right[f], at=Vector(right[f]['at'])+Vector((dx_right,0,0)))
        hinge = B.at([(114,0),(119,2.7),(122,2.4),(125,6),(128,6),(131,3),(136,0)],g)[0]
        hk.key(arm, f, hand_L=la, hand_R=ra, bow=bow[f]-hinge)
    hk.bake_keys(arm, B.lf(114), B.N+1)
    print('SET planting clearances')

def _supper(arm, hk, ch):
    skirt=bpy.data.objects.get('GUESTS_ELDER.toigo_long_full_skirt')
    fan=bpy.data.objects.get('GUESTS_Palmetto')
    if not skirt or skirt.type!='MESH' or skirt.parent or not skirt.data.shape_keys:
        return
    keys=skirt.data.shape_keys.key_blocks
    if not keys.get('Seated') or abs(ch['foot_R'][0][1]['at'][0]+4.349)>.035:
        return
    # Turn the knees in beside each other. The guest stays seated on
    # the same spot, leaving a path between the bench and the doors.
    right = {f:v for f,v,_ in ch['hand_R']}
    rig=hk._rig(arm)
    goals=hk._goals(arm)
    mw=arm.matrix_world.copy()
    mi=mw.inverted()
    for f,g in B.frames():
        feet={'R':dict(at=(-4.705,-2.46,0),dir=98,knee=(-4.714,-2.48,.45)),
              'L':dict(at=(-4.817,-2.455,0),dir=99,knee=(-4.793,-2.49,.46))}
        hk.key(arm,f,foot_R=feet['R'],foot_L=feet['L'])
        # Counter the twist bones' small displacement at the ankles.
        target={s:hk._foot_frame(rig,s,hk._foot_resolve(rig,s,feet[s],mi))[0] for s in feet}
        for _ in range(3):
            pose,_,_=hk._solve(arm,rig,goals,f,24.,fingers=False)
            for s in feet:
                d=target[s]-pose.pos(rig.legs[s]['foot'])
                feet[s]['at']=Vector(feet[s]['at'])+mw.to_3x3()@d
        # Move the fan and the supporting hand as a unit, clear of
        # the answering gesture from the woman holding the cup.
        if fan and B.SID=='S4' and not fan.parent:
            dx=-.065*(B.ease(g,239,251)-B.ease(g,264,275))
            hk.key(arm,f,hand_R=dict(right[f],at=Vector(right[f]['at'])+Vector((dx,0,0))))
            fan.delta_location.x=dx
            fan.keyframe_insert('delta_location',index=0,frame=f)
    hk.bake_keys(arm,0,B.N+1)
    # Gather the hanging gores over the new shin positions. Keep the
    # waist, seat and the animated sag and flutter in the existing keys.
    for i,pt in enumerate(keys[0].data):
        x,y,z=pt.co
        blend=B.ease(y,-2.828,-2.65)*(1-B.ease(z,.548,.65))
        dx=blend*(-4.76+.575*(x+4.52)-x)
        for k in keys:
            k.data[i].co.x+=dx
    skirt.data.update()
    print('SET aisle clearance')

def _guests():
    hk=sys.modules.get('humankit')
    if hk is None or not bpy.data.objects.get('GREEN_Livia.body'):return
    if B.STATE=='B':
        actor='GUESTS_W_YELLOW'
        adjust=_plant
    elif B.STATE=='D' and bpy.data.objects.get('DOORS_bench_seat'):
        actor='GUESTS_ELDER'
        adjust=_supper
    else:return
    arm=bpy.data.objects.get(actor)
    if not arm or arm.type!='ARMATURE':return
    ch=getattr(hk,'_GOALS',{}).get(actor,{}).get('ch',{})
    if not all(len(ch.get(k,()))==B.N+2 for k in ('foot_R','foot_L','hand_L','hand_R','bow')):return
    # Only the original builder's complete goal tracks can be rebaked.
    for k in ('foot_R','foot_L','hand_L','hand_R'):
        if any(f!=i or not isinstance(v,dict) or v.get('at') is None
               for i,(f,v,_) in enumerate(ch[k])):return
    if arm.get('SET_adjusted'):return
    adjust(arm,hk,ch)
    arm['SET_adjusted']=True



def pads(actors, props, peel=False):
    """After skinning, flatten only points just inside the actual hard surface.
    Use relative object space so every loaded pair follows its normal track.
    Ignore the internal cut planes when approaching the intact pear.
    """
    objects=bpy.data.objects
    targets=[objects.get(n) for n in props]
    skins=[objects.get(n) for n in actors]
    if not all(o and o.type=='MESH' and o.data.polygons for o in targets):return
    label='SET_pad_contact_'+props[0]
    skins=[o for o in skins if o and o.type=='MESH' and not o.modifiers.get(label)]
    if not skins:return
    if peel and not all(ob.data.materials and ob.data.materials[0] and ob.data.materials[0]==targets[0].data.materials[0] for ob in targets):return
    tree=bpy.data.node_groups.new(label,'GeometryNodeTree')
    for d in ('INPUT','OUTPUT'):
        tree.interface.new_socket('Geometry',in_out=d,socket_type='NodeSocketGeometry')
    link=tree.links.new
    def node(name,x,y):
        n=tree.nodes.new(name)
        n.location=x,y
        return n
    stack=node('GeometryNodeJoinGeometry',-870,360)
    for i,obj in enumerate(targets):
        n=node('GeometryNodeObjectInfo',-1120,360-i*270)
        n.transform_space='RELATIVE'
        n.inputs['Object'].default_value=obj
        link(n.outputs['Geometry'],stack.inputs['Geometry'])
    surface=stack.outputs[0]
    if peel:
        mask=node('GeometryNodeMaterialSelection',-870,200)
        mask.inputs[0].default_value=targets[0].data.materials[0]
        split=node('GeometryNodeSeparateGeometry',-670,360)
        split.domain='FACE'
        link(surface,split.inputs['Geometry'])
        link(mask.outputs[0],split.inputs['Selection'])
        surface=split.outputs['Selection']
    pos=node('GeometryNodeInputPosition',-660,20).outputs[0]
    nearest=node('GeometryNodeProximity',-390,430)
    nearest.target_element='FACES'
    link(surface,nearest.inputs['Geometry'])
    link(pos,nearest.inputs['Sample Position'])
    sample=node('GeometryNodeSampleNearestSurface',-390,130)
    sample.data_type='FLOAT_VECTOR'
    link(surface,sample.inputs['Mesh'])
    link(node('GeometryNodeInputNormal',-640,-120).outputs['True Normal'],sample.inputs['Value'])
    link(pos,sample.inputs['Sample Position'])
    delta=node('ShaderNodeVectorMath',-130,280)
    delta.operation='SUBTRACT'
    link(nearest.outputs['Position'],delta.inputs[0])
    link(pos,delta.inputs[1])
    depth=node('ShaderNodeVectorMath',80,220)
    depth.operation='DOT_PRODUCT'
    link(delta.outputs[0],depth.inputs[0])
    link(sample.outputs['Value'],depth.inputs[1])
    def calc(op,x,y,a,b):
        m=node('ShaderNodeMath',x,y)
        m.operation=op
        for j,val in enumerate([a,b]):
            if isinstance(val,bpy.types.NodeSocket):link(val,m.inputs[j])
            else:m.inputs[j].default_value=val
        return m.outputs[0]
    close=calc('LESS_THAN',90,480,nearest.outputs['Distance'],.005)
    push=calc('GREATER_THAN',300,260,depth.outputs['Value'],.00002)
    active=calc('MULTIPLY',510,440,close,push)
    deform=node('GeometryNodeSetPosition',715,630)
    link(node('NodeGroupInput',500,630).outputs[0],deform.inputs['Geometry'])
    # Limit the two closest-surface queries to a small region around the
    # prop. The body has hundreds of thousands of unrelated vertices.
    box=node('GeometryNodeBoundBox',-410,870)
    link(surface,box.inputs['Geometry'])
    def vector(op,x,y,a,b):
        m=node('ShaderNodeVectorMath',x,y)
        m.operation=op
        link(a,m.inputs[0])
        link(b,m.inputs[3 if op=='SCALE' else 1])
        return m.outputs['Value' if op=='DISTANCE' else 'Vector']
    lo=vector('MAXIMUM',-160,840,pos,box.outputs['Min'])
    hi=vector('MINIMUM',40,840,lo,box.outputs['Max'])
    distance=vector('DISTANCE',240,840,hi,pos)
    link(calc('LESS_THAN',440,840,distance,.006),deform.inputs['Selection'])
    link(vector('SCALE',530,180,delta.outputs[0],active),deform.inputs['Offset'])
    link(deform.outputs[0],node('NodeGroupOutput',930,630).inputs[0])
    for ob in skins:
        if ob and ob.type=='MESH':
            ob.modifiers.new(tree.name,'NODES').node_group=tree

def _contacts():
    if B.SID in ('S5','S6'):
        pads(('TEAL_Lucia.body','TEAL_Short_nails'),('FRUIT_Cheek_A','FRUIT_Core_C','FRUIT_Cheek_B'),True)
    if B.SID in ('S6','S7','S8'):
        grips={'S6':['TEAL_Lucia.body','TEAL_Short_nails'],'S7':['TEAL_Lucia.body','TEAL_Short_nails','CHECK_Sandro.body','GREEN_Livia.body','BALD_Salvo.body'],'S8':['BALD_Salvo.body']}
        pads(grips[B.SID],('FRUIT_Disc_and_lip','FRUIT_Pedestal'))
    if B.SID=='S3':
        pads(('BALD_Salvo.body','CHECK_Sandro.body'),('DOORS_blue_stiles_rails','DOORS_blue_fields'))


def _stem():
    # The lower stem rubbed through the side of Livia's finger on the
    # descent. Seat it in the gap between fingers, still inside the plug.
    if B.STATE!='B' or not bpy.data.objects.get('GREEN_Livia.body'):return
    stem=bpy.data.objects.get('GARDEN_seedling_stem')
    if (stem and stem.type=='MESH' and stem.parent and
            stem.parent.name=='GARDEN_planting' and stem.delta_location.length<1e-6):
        stem.delta_location=(.00172,.00078,0)


def _timber():
    objects=bpy.data.objects
    # On the leaning leaf, the back edge reached 0.56 mm into the
    # irregular top plank. Keep that edge bearing on the plank.
    if B.STATE=='C' and objects.get('GARDEN_S1_N_rail_2'):
        red=objects.get('DOORS_red')
        if red and red.parent is None and (red.location-Vector(B.RED_FOOT)).length<.0001:
            red.location.y+=.000565
    # At the toast, the carrier leans against a proud end of the third
    # crossbar. Re-seat this horse a little farther under the yellow door.
    if B.STATE=='D' and objects.get('GUESTS_M_JUG.male_casualsuit06'):
        horse=objects.get('DOORS_horse_3')
        if horse and not horse.parent and abs(horse.location.y-B.TABLE_Y)<.0001:
            horse.location.y-=.006


def finish():
    # A replacement package may use another rig, material layout or mesh.
    # Keep each adjustment optional, including during --only previews.
    for step in (_timber, _stem, _guests, _contacts):
        try:
            step()
        except (AttributeError, KeyError, TypeError, IndexError, ValueError,
                ReferenceError, RuntimeError) as exc:
            print('SET skipped', step.__name__, exc)
