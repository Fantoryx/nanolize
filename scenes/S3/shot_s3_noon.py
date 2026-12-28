"""The summer reveal in S3. Changes are baked on the existing set and rigs."""
import bpy
from mathutils import Vector as V
import base as B
import craft

# local frames, length in mm
_GROWTH = [(1,40,24),(12,42,25),(15,45,27),(18,48,38),(21,50,52),
           (24,54,71),(27,58,83),(30,60,88),(100,60,88)]


def pair(i,f):
    import region_tree as tree
    p,h,q = tree.green_motion(i,B.gf(f))
    length = .001 * B.at(_GROWTH,f)[i]
    # Grow away from the existing stem socket. The animated wood,
    # pedicel, leaf stems and all their wind keys stay exactly together.
    return p + q @ V((0,0,.48*(h-length))), length


def _pears():
    import region_tree as tree
    objects=bpy.data.objects
    # Save the original sunward blush before limiting the green pair.
    over=objects.get('TREE_Small_pear')
    if over and over.type=='MESH':
        mat=over.data.materials[0].copy()
        mat.name='S3_August pear'
        _yellow(mat)
        over.data.materials[0]=mat
        for a in over.data.attributes['TREE_ripening'].data:
            a.value=1.
        for f,g in B.frames():
            p,h,q=tree.green_motion(2,g)
            over.location=p+q@V((0,0,.48*(h-.087)))
            over.scale=(.087,)*3
            over.keyframe_insert('location',frame=f)
            over.keyframe_insert('scale',frame=f)
        B.linear(over)
    for i in (0,1):
        fruit=objects.get('TREE_Growth_'+str(i))
        eye=objects.get('TREE_Dry_eye_'+str(i))
        if not fruit:continue
        beads=[o for o in objects if o.name.startswith('TREE_Dew_%d_'%i)]
        curves=[]
        if beads:
            # The dew belongs to individual points on the waxy skin.
            # Find each point at maturity and include its sideways motion.
            key=fruit.data.shape_keys.key_blocks['S3_Filling']
            gain=next(c for c in craft.curves(key) if c.data_path==key.path_from_id('value'))
            pos,size,ori=tree.green_motion(i,B.gf(34))
            basis=key.relative_key.data
            for bead in beads:
                xyz=sorted((fc for fc in craft.curves(bead) if fc.data_path=='location'),
                           key=lambda fc:fc.array_index)
                rest=ori.inverted()@(V([fc.evaluate(34) for fc in xyz])-pos)/size
                j=min(range(len(basis)),key=lambda v:(basis[v].co-rest).length_squared)
                curves.append((bead,xyz,key.data[j].co-basis[j].co))
        for f,g in B.frames():
            p,h,q=tree.green_motion(i,g)
            centre,length=pair(i,f)
            fruit.location=centre
            fruit.scale=(length,)*3
            fruit.keyframe_insert('location',frame=f)
            fruit.keyframe_insert('scale',frame=f)
            if eye:
                eye.location=centre+q@(tree._eye_offset(i)*length)
                eye.keyframe_insert('location',frame=f)
            for bead,xyz,offset in curves:
                before=V([fc.evaluate(f) for fc in xyz])
                bead.location=centre+(before-p)*(length/h)+q@(offset*(length*gain.evaluate(f)))
                bead.keyframe_insert('location',frame=f)
        for o in (fruit,eye,*beads):
            if o:B.linear(o)
    m=bpy.data.materials.get('TREE_Fruitlet')
    if m:
        for n in m.node_tree.nodes:
            if n.type=='MATH' and n.operation=='MULTIPLY':
                for c in n.inputs[:2]:
                    if c.is_linked:continue
                    if abs(c.default_value-.949)<1e-5:c.default_value=0.
                    elif abs(c.default_value-.253)<1e-5:c.default_value=.07
            if n.type=='MIX_RGB':
                # Heal the few red scratches to warm olive cork. Keep
                # the irregular freckles and the green on the underside.
                for c in n.inputs[1:]:
                    if c.is_linked:continue
                    for old,new in [('B66125','927237'),('85471A','66501C'),('B77E37','A68F46')]:
                        if max(abs(a-b) for a,b in zip(c.default_value,tree.rgba(old)))<1e-5:
                            c.default_value=tree.rgba(new)


def _surfaces():
    from region_doors import rgb
    # Adjust the oil colour, leaving primer, chips and grime intact.
    paint={'Red oil paint':('B02A26','D03A32'),
           'Yellow oil paint':('D39A22','F0C63A')}
    for m in bpy.data.materials:
        if not m.name.startswith('DOORS_') or not m.use_nodes:continue
        nodes=m.node_tree.nodes
        oil=next((n for n in nodes if n.label in paint),None)
        if not oil:continue
        a,b=paint[oil.label]
        oil.inputs[1].default_value=rgb(a)
        oil.inputs[2].default_value=rgb(b)
        for n in nodes:
            if oil.label=='Red oil paint' and n.type=='MIX_RGB':
                t=n.inputs[2]
                if not t.is_linked and abs(t.default_value[0]-.733)<1e-5:
                    t.default_value=(1.,1.,1.,1.)
            if oil.label=='Yellow oil paint' and n.type=='MATH' and n.operation=='MULTIPLY':
                if abs(n.inputs[1].default_value-1.18)<1e-5 and not n.inputs[1].is_linked:
                    n.inputs[1].default_value=.5
    floor=bpy.data.objects.get('ROOF_cotto')
    if not floor:return
    nt=floor.data.materials[0].node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    color=bs.inputs['Base Color']
    bleach=nt.nodes.new('ShaderNodeMixRGB')
    bleach.label='Sun-bleached cotto'
    bleach.location=bs.location+V((-250,260))
    bleach.blend_type='MIX'
    bleach.inputs[0].default_value=.5
    bleach.inputs[2].default_value=rgb('CDB8A6')
    nt.links.new(color.links[0].from_socket,bleach.inputs[1])
    nt.links.new(bleach.outputs[0],color)
    r=bs.inputs['Roughness']
    src=r.links[0].from_socket
    for op,k,x in [('ADD',.12,-465),('MINIMUM',.95,-250)]:
        n=nt.nodes.new('ShaderNodeMath')
        n.operation=op
        n.label='Dry tile'
        n.location=bs.location+V((x,-480))
        n.inputs[1].default_value=k
        nt.links.new(src,n.inputs[0])
        src=n.outputs[0]
    nt.links.new(src,r)


def _planting():
    """The summer end of the planting bed in the gap beside the door."""
    obs=bpy.data.objects
    if not obs.get('GARDEN_tall_stem'):return
    import region_garden as garden
    from math import radians
    import numpy as np
    # Carry the one waterer, including its pot, soil, meniscus and bubbles.
    offset=V((-2.973,-3.307,.506))-V(B.BOTTLE)
    for part in ('terracotta','packed_around_pot','demijohn','third_fill','caught_air'):
        obs['GARDEN_'+part].location+=offset
    # The last few centimetres of bank are pressed up against the rim.
    for v in obs['GARDEN_packed_around_pot'].data.vertices:
        if v.co.y>.049:v.co.y=.049+.22*(v.co.y-.049)
    obs['GARDEN_silverbeet'].location=V((-3.19,-3.758,.493))
    obs['GARDEN_tall_stem'].location=V((-3.301,-3.304,.515))
    # Grow two beside the existing 50 cm shoot. Use the planted annual's
    # leaf atlas, stem construction, petiole flex and wind keys.
    for name,base,height,seed,count in [
            ('Summer_west',(-3.489,-3.527,.511),.593,426,21),
            ('Summer_east',(-3.151,-3.430,.511),.536,379,17)]:
        garden.annual(name,base,height,seed,count)
        for suffix in ('_stem','_leaves'):
            ob=obs['GARDEN_'+name+suffix]
            ob.name=ob.data.name='S3_'+name+suffix
            rest=ob.data.attributes.new('GARDEN_rest_m','FLOAT_VECTOR','POINT')
            xyz=np.empty(3*len(ob.data.vertices),'f')
            ob.data.vertices.foreach_get('co',xyz)
            rest.data.foreach_set('vector',xyz)
    # Let the central crown rise behind the other two. Their leaves
    # turn away from the bottle and each other as the wind picks up.
    for name,spread,turn in [('GARDEN_tall',.81,151),('S3_Summer_east',.80,15),
                             ('S3_Summer_west',.785,348)]:
        stem=obs[name+'_stem']
        stem.scale=(spread,spread,1.072 if name=='GARDEN_tall' else 1.)
        stem.delta_rotation_euler.z=radians(turn)


def set_dressing(sc):
    _pears()
    _surfaces()
    red=bpy.data.objects.get('DOORS_red')
    if red:
        # Stand between the two proud straps, against the timber rim.
        # Leave daylight to see the plants between the hinge and the man.
        red.matrix_world=B.tr((-2.125,-3.199009,.000304))@B.rot('Z',90)@B.rot('Y',90)
    _planting()
    # Leave the occluded box contributing shadows and bounce. Its near
    # tuft is an independent object added by the roof motion pass.
    for ob in sc.objects:
        if ob.name.startswith(('GARDEN_F1_','GARDEN_green_5','MOTION_Edges of F1')):
            ob.visible_camera=False


_TILT=[(0,33),(40,33),(45,31),(50,28),(54,25.5),(60,22.5),
       (66,20.5),(69,19),(72,16.5),(75,13),(78,9.5),(81,6),(84,2.6),
       (86,.7),(87,0),(88,.11),(90,0)]

# x, y, bend (hip hinge plus spine), chin depression. The shoulders
# remain above the load until the back foot is committed to the step.
_SANDRO=[(20,-2.140,-2.599,5.6,5),(40,-2.146,-2.601,5.8,6),
         (47,-2.155,-2.608,5.9,8),(50,-2.164,-2.610,6,10.8),
         (54,-2.175,-2.608,6.3,13),(57,-2.181,-2.604,6.7,14),
         (63,-2.209,-2.605,7.5,16.5),(69,-2.254,-2.612,11.5,18),
         (72,-2.282,-2.621,13.5,21),(75,-2.310,-2.632,15.9,22.5),
         (78,-2.340,-2.655,24.4,21.3),(81,-2.365,-2.680,35.9,18.4),
         (83,-2.380,-2.689,42.0,16.8),(84,-2.383,-2.685,43.8,15.1)]
_SALVO=[(20,-2.249,-.789,2.5,10),(40,-2.251,-.790,2.6,8.5),
        (45,-2.254,-.789,2.7,11),(50,-2.258,-.790,3.,14.6),
        (54,-2.267,-.786,4.,19),(57,-2.272,-.787,4.5,21.),
        (63,-2.280,-.789,5.5,23),(69,-2.310,-.773,11,22),
        (75,-2.350,-.730,17,23),(79,-2.366,-.684,24.0,22.6),
        (81,-2.380,-.672,28.3,22.0),(84,-2.410,-.697,34.3,20.)]


def _balance(arm,goals,f,young):
    if f>=84:return
    x,y,bend,chin=B.at(_SANDRO if young else _SALVO,f)
    # Keep the solved leg timing, including the rear shoe's heel-to-toe
    # movement. Blend into the original low press and impact response.
    w=1-B.ease(f,80,84)
    def shift(ch,target):
        goals[ch]+=w*(target-goals[ch])
    def move(ch,target):
        goals[ch]=V(goals[ch]).lerp(V(target),w)
    g=B.gf(f)
    loc=arm.matrix_world.inverted()@V((x,y,0))
    drop=goals['hips'][2]
    brace=0.
    if not young:
        # Soft knees under the far corner, rising before the reveal.
        drop-=B.at([(8,.223),(12,.123),(16,.084),(19,.052),(24,0),(30,0)],f)[0]
        # Start the trailing foot under the shifted hip. Same step
        # timing and landing point, same pivot on the planted shoe.
        foot=goals['foot_L']
        fx,fy,fz=foot['at']
        foot['at']=(fx-.146*(1-B.ease(f,59.25,69.28)),fy,fz)
        drop+=.025*B.ease(f,32,44)*(1-B.ease(f,51,61))
        # Brace the near elbow against the flank. Counterturn from
        # the waist to carry the two hands at different heights.
        brace=B.ease(f,32,43)*(1.-B.ease(f,51,64))
        goals['side']+=2.9*brace
        drop+=.0018*brace
    # Avoid coming up against the leg extension limit just before
    # the weight transfers. A few mm here softens the bend of both knees.
    flex=[(12,.008),(38,.009),(45,.007),(50,.0055),(57,.003),(66,0.)] if young else [
        (24,0.),(32,.002),(41,.008),(45,.010),(49,.010),(52,.0115),(56,.011),(62,.002),(67,0.)]
    move('hips',(loc.x,-loc.y,drop-B.at(flex,f)[0]))
    shift('lean',bend*(.16 if young else .21))
    shift('bow',bend*(.84 if young else .79))
    # Look to the disappearing upper edge, then follow the descending
    # stile to the trestle. The eyes make the change before the chin.
    head=goals['head']
    # Turn the chest square to the rail, so the nearer arm takes
    # weight with a bent elbow. Keep the head on the previous sightline.
    square=(8.0 if young else -14.0)*(1.-B.ease(f,51,72))
    # Salvo watches the moving upper corner then tucks his chin,
    # looking down the stile before he steps. Counterturn at the neck.
    tip=0. if young else B.ease(f,28,41)*(1-B.ease(f,49,60))
    square+=5*tip-12.8*brace
    goals['twist']+=square
    move('head',(head[0]-square+11.7*brace,
                 bend-chin-3.8*brace,head[2]-3*tip-.8*brace))
    if young:
        target=B.pt(B.door(g),(-1.82+.32*B.ease(f,52,69),.06,.04))
    else:
        target=B.pt(B.door(g),(-1.38+.17*B.ease(f,44,59),.23-.037*B.ease(f,49,69),.04))
    move('look',target)


def _young(a):
    import humankit as hk
    import region_check_act as act
    x0,y0,*_=B.mark(act.WHO,181)
    for f,g in B.frames():
        g=min(g,236)
        x,y,d,turn,bow,lean,side,twist=act.balance(g)
        left,right=act.footing(g)
        goals=dict(hips=(x0-x,y-y0,d),turn=turn,bow=bow,lean=lean,side=side,twist=twist,
                   foot_L=left,foot_R=right,**act.performance(g,bow,lean))
        for side,guide in zip('LR',(act.polepath.ELBOW_CL,act.polepath.ELBOW_CR)):
            hand,fingers=act.door_hand(g,side)
            hand['elbow']=V(B.at(guide,g))
            goals['hand_'+side]=hand
            goals['fingers_'+side]=fingers
        _balance(a,goals,f,True)
        hk.key(a,f,ease='linear',**goals)
    act.correct_endpoints(a)
    hk.bake_keys(a,0,B.N+1)
    # The old high lift needed a large forward collarbone rotation
    # which used to release in just two frames. Ease the right shoulder
    # back over the palm roll before re-solving both grips.
    bone=a.pose.bones['clavicle.R']
    curves=sorted((c for c in craft.curves(a)
                   if c.data_path==bone.path_from_id('rotation_quaternion')),
                  key=lambda c:c.array_index)
    if len(curves)==4:
        from mathutils import Quaternion
        q=Quaternion([c.evaluate(71) for c in curves]).normalized()
        for f in range(72,82):
            bone.rotation_quaternion=q.slerp(Quaternion(),B.ease(f,71,81))
            bone.keyframe_insert('rotation_quaternion',frame=f)
        B.linear(a)


def _older(a):
    import humankit as hk
    import region_bald_act as act
    # The five radius bones and their skin weights already exist.
    rig=hk._rig(a)
    G=hk._goals(a)
    G['lastq']={}
    inv=a.matrix_world.inverted()
    for tick in range(2*(B.N+1)+1):
        f=tick*.5
        if tick%2 and not 51<f<90:continue
        goals=act.goals(B.gf(f))
        _balance(a,goals,f,False)
        hk.key(a,f,**goals)
        pose,shape,info=hk._solve(a,rig,G,f,B.FPS)
        for side in 'LR':
            act.arm_ik(pose,side,goals['hand_'+side],inv)
        hk._write(a,rig,G,pose,shape,f,set(shape))
        act.key_radius(a,f,pose,G['lastq'])
        G['baked'][f]=info
    B.linear(a)


def lower(sc):
    import region_doors
    obs=bpy.data.objects
    door=obs.get('DOORS_blue')
    if not door:return
    # Use a single pivot track for all the solves. Restore the shared
    # module immediately after writing the keys for this shot.
    old=B.DOOR_TILT
    try:
        B.DOOR_TILT=[(B.gf(f),angle) for f,angle in _TILT]
        region_doors.lower_blue(door)
        for actor,bake in [('CHECK_Sandro',_young),('BALD_Salvo',_older)]:
            arm=obs.get(actor)
            if arm and arm.type=='ARMATURE':bake(arm)
    finally:
        B.DOOR_TILT=old
    sc.frame_set(1)


def elbow(tag,f,previous):
    # Low, slightly flared elbows under load. Rotate world down into
    # door space so that gravity stays constant as the rail turns.
    d=B.at(_TILT,f)[0]
    # The two upper elbows open to accommodate the roll onto the flat
    # of each palm. This keeps the wrists from bending toward the thumb.
    spread=B.at({
        'CL':[(40,-.04),(50,.025),(64,.045),(66,.018),(69,-.31),
              (73,-.83),(76,-.97),(81,-.81)],
        'CR':[(40,.58),(64,.55),(75,.50)],
        'BR':[(40,-.64),(50,-.74),(60,-.95),(68,-1.43),(71,-1.54),
              (75,-1.22),(79,-.84)],
        'BL':[(40,.19),(51,.23),(62,.44),(72,.68),(81,.59)]}[tag],f)[0]
    guide=B.axis(B.rot('Y',-d),(spread,0,-1)).normalized()
    return guide.lerp(previous.normalized(),B.ease(f,71,81))


def _yellow(mat):
    # The later variety on the pendant has a yellow ground and the
    # exposed patch wraps farther round the shoulder. Keep the freckles,
    # the green heel, the .949 blush and the same sun-facing gradient.
    from shot_s3_summer import rgba
    for n in mat.node_tree.nodes:
        if n.type=='VALTORGB' and abs(n.color_ramp.elements[0].position-.241)<1.e-5:
            for e,h in zip(n.color_ramp.elements,('739223','A3B02B','DAC340','EFD553','F9DD6A')):
                e.color=rgba(h)
        if n.type=='MAP_RANGE' and abs(n.inputs[1].default_value-.772)<1.e-5:
            n.inputs[1].default_value=.647
            n.inputs[2].default_value=.882
