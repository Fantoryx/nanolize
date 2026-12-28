"""One offer at the short end. Local film time, world metres.
The contact frames are solved against the moving surfaces, before keying.
"""
from math import radians as rad
import bpy
import numpy as np
from mathutils import Vector as V, Quaternion
import base as B
from base import at, ease, pt, tr, axis, rot, heading
import craft

UP=V((0,0,1))
def xyz(rows,f): return V(at(rows,f))
def val(rows,f): return at(rows,f)[0]

# Keep the outgoing velocity through the seam. The old man bends into
# the offer, turning the three cut faces up to the boy and the camera.
PASS=[
    (1,*B.at(B.BOARD_PATH,605)[:3],41.8743,-1.1071),
    (4,-5.537,-2.012,1.164,56.3,-.67),
    (8,-5.757,-1.974,1.160,77.4,.14),
    (13,-6.101,-1.899,1.153,105.1,0.2),
    (18,-6.426,-1.831,1.129,131.1,-1.0),
    (22,-6.683,-1.778,1.102,144.1,-2.5),
    (25,-6.811,-1.745,1.076,149.3,-4.0),
    (31,-6.863,-1.706,1.066,152.7,-6.5),
    (34,-6.881,-1.695,1.062,153.1,-7.5),
    (38,-6.916,-1.678,1.046,153.4,-8.0),
    (42,-6.942,-1.66,1.033,153.9,-8.0),
    (47,-6.982,-1.649,1.008,154.4,-7.5),
    (53,-7.006,-1.638,.964,155.1,-5.5),
    (58,-7.018,-1.631,.914,155.6,-2.5),
    (61,-7.021,-1.630,.877,155.96,-1.2),
    (63,-7.022,-1.630,.859,156.1,0),
    (64,-7.022,-1.630,.8594,156.1,.19),
    (65,-7.022,-1.630,.859,156.1,0)]
def board(f):
    if f<=1:return B.board(604+f)
    x,y,z,a,t=at(PASS,f)
    return tr((x,y,z))@rot('X',t)@rot('Z',a)

def fruit_local(f,s):
    return B.board(604+f).inverted()@({1:B.cheek_a,-1:B.cheek_b,0:B.core}[s])(604+f)

def flat(f):
    return board(f)@fruit_local(min(f,86),-1)

# The cut face turns out across the frame and catches the sky.
# Lift in the local meridian. Rotate the whole grip, keeping the pads fixed.
def slice_at(f):
    if f<=86:return flat(f)
    origin=flat(86)
    # Roll the peel towards the lens on the rise. Turn the pale face out
    # when he looks up. Unwrap yaw to let the forearm turn continuously.
    x,y,z,yaw,pitch,roll=at([
        (86,*pt(origin),161.1,-90,0),
        (87,*pt(origin)+UP*.004,162.,-87,0),
        (88,-6.941,-1.561,.918,173,-79,0),
        (90,-7.069,-1.604,.99,234,-57,-1),
        (91,-7.148,-1.629,1.021,264,-44,-11),
        (92,-7.202,-1.660,1.040,296,-29,-21),
        (93,-7.241,-1.674,1.046,324,-16,-26),
        (95,-7.258,-1.686,1.054,338,-12,-30),
        (99,-7.268,-1.699,1.063,344,-13,-32),
        (100,-7.270,-1.702,1.065,349,-12,-32),
        (103,-7.242,-1.722,1.073,377,3,-20),
        (106,-7.192,-1.746,1.076,416,9,5),
        (110,-7.151,-1.763,1.079,461,1,30),
        (116,-7.145,-1.769,1.074,486,-9,37),
        (118,-7.146,-1.769,1.073,487,-9,37)],f)
    return tr((x,y,z))@rot('Z',yaw)@rot('Y',pitch)@rot('X',roll)

def slice_contact(f):
    # Match the moving wrist to the linearly keyed root, including the
    # subframes where the wrist rolls quickly after the pinch.
    i=int(f)
    if f<=86 or f==i:
        return slice_at(f)
    pivot=tr((B.CUT_X,0,-.0475))
    a,b=slice_at(i)@pivot,slice_at(i+1)@pivot
    t=f-i
    qa,qb=a.to_quaternion(),b.to_quaternion()
    if qa.dot(qb)<0: qb.negate()
    q=Quaternion([(1-t)*x+t*y for x,y in zip(qa,qb)])
    return tr(pt(a).lerp(pt(b),t))@q.normalized().to_matrix().to_4x4()@pivot.inverted()

ROLL_KEYS=[i+t for i in range(86,94) for t in (.25,.75)]

def rekey():
    # The rigid roots include tiny, independent settling motions. Keep
    # these in deck space, including each of their sub-frame keys.
    for name in ['Board','Motion_Cheek_B','Motion_Cheek_A','Motion_Core_C']:
        ob=bpy.data.objects.get('FRUIT_'+name)
        if ob is None:continue
        curves={(c.data_path,c.array_index):c for c in craft.curves(ob)}
        frames=[p.co.x for p in curves['location',0].keyframe_points]
        prev=None
        for f in frames:
            if name=='Board':m=board(f)
            elif name=='Motion_Cheek_B' and f>=86:m=slice_at(f)@tr((B.CUT_X,0,-.0475))
            else:
                q=Quaternion(tuple(curves['rotation_quaternion',j].evaluate(f) for j in range(4)))
                x=V([curves['location',j].evaluate(f) for j in range(3)])
                m=tr(x)@q.normalized().to_matrix().to_4x4()
                a=int(f)
                m=(board(a) if f==a else board(a).lerp(board(a+1),f-a))@B.board(a+604).lerp(B.board(a+605),f-a).inverted()@m
            q=m.to_quaternion()
            if prev is not None and prev.dot(q)<0:q.negate()
            ob.rotation_quaternion=q
            ob.location=pt(m)
            for prop in ('location','rotation_quaternion'):ob.keyframe_insert(prop,frame=f)
            prev=q
        B.linear(ob)

def pressure(body):
    # This field lies downstream of the armature and of subdivision.
    mod=body.modifiers.get('Soft fingertips')
    if not mod:return
    group=mod.node_group
    transform=body.matrix_world.inverted()
    faces=[(1,0,0),(0,0,1)]
    for node in group.nodes:
        if node.bl_idname!='FunctionNodeInputVector':continue
        name=node.label
        if name=='Cheek B axis':v=faces.pop(0)
        times=[f for f,g in B.frames()]
        if name in ('Cheek B axis','Flat of cheek B'):
            times.extend(i+.5 for i in range(86,109))
            times.extend(ROLL_KEYS)
        for f in times:
            if name=='Cheek B axis':p=transform.to_3x3()@axis(slice_contact(f),v)
            elif name=='Flat of cheek B':p=transform@pt(slice_contact(f))
            elif name=='Board centre':p=transform@pt(board(f))
            elif name=='Deck normal':p=transform.to_3x3()@axis(board(f),UP)
            else:continue
            node.vector=p
            node.keyframe_insert('vector',frame=f)
    B.linear(group)
    piece=bpy.data.objects.get('FRUIT_Cheek_B')
    if piece:
        _seat_pads(group,piece)

    # At radius 158 mm the underside already curves up from the flat
    # deck. Only the short fifth finger misses that bevel, by 0.98 mm.
    lip=bpy.data.objects.get('FRUIT_Disc_and_lip')
    if lip:
        _seat_pads(group,lip,'finger5-3.L')

def _seat_pads(group,piece,finger=None):
    # Follow the actual bevel and peel right up to the contact patch.
    def node(kind,x,y):
        n=group.nodes.new(kind)
        n.location=(x,y)
        return n
    link=group.links.new
    out=next(n for n in group.nodes if n.type=='GROUP_OUTPUT')
    src=out.inputs[0].links[0].from_socket
    x=out.location.x+240.
    obj=node('GeometryNodeObjectInfo',x,0)
    obj.transform_space='RELATIVE'
    obj.inputs['Object'].default_value=piece
    pos=node('GeometryNodeInputPosition',x,-390).outputs[0]
    sel=node('ShaderNodeMath',x+460,345)
    if finger:
        weight=node('GeometryNodeInputNamedAttribute',x+235,345)
        weight.data_type='FLOAT'
        weight.inputs['Name'].default_value=finger
        sel.operation='GREATER_THAN'
        link(weight.outputs['Attribute'],sel.inputs[0])
        sel.inputs[1].default_value=.2
    else:
        pivot=next(n for n in group.nodes if n.label=='Flat of cheek B')
        bounds=node('ShaderNodeVectorMath',x+235,345)
        bounds.operation='DISTANCE'
        link(pos,bounds.inputs[0])
        link(pivot.outputs[0],bounds.inputs[1])
        sel.operation='LESS_THAN'
        link(bounds.outputs['Value'],sel.inputs[0])
        sel.inputs[1].default_value=.064
    prox=node('GeometryNodeProximity',x+235,50)
    link(obj.outputs['Geometry'],prox.inputs['Geometry'])
    link(pos,prox.inputs['Sample Position'])
    sample=node('GeometryNodeSampleNearestSurface',x+235,-260)
    sample.data_type='FLOAT_VECTOR'
    link(obj.outputs['Geometry'],sample.inputs['Mesh'])
    link(node('GeometryNodeInputNormal',x,-520).outputs['True Normal'],sample.inputs['Value'])
    link(pos,sample.inputs['Sample Position'])
    delta=node('ShaderNodeVectorMath',x+475,-275)
    delta.operation='SCALE'
    link(sample.outputs['Value'],delta.inputs[0])
    if finger:
        delta.inputs['Scale'].default_value=.000027
    else:
        # The straight edges of the thumb mesh span an arc of peel. Keep
        # that clearance on the peel only. The other pads lie on a plane.
        flat=next(n for n in group.nodes if n.label=='Cheek B axis')
        align=node('ShaderNodeVectorMath',x+475,-565)
        align.operation='DOT_PRODUCT'
        link(sample.outputs['Value'],align.inputs[0])
        link(flat.outputs[0],align.inputs[1])
        margin=node('ShaderNodeMapRange',x+700,-565)
        margin.clamp=True
        link(align.outputs['Value'],margin.inputs[0])
        margin.inputs[3].default_value=.000082
        margin.inputs[4].default_value=.000009
        link(margin.outputs[0],delta.inputs['Scale'])
    fade=node('ShaderNodeMapRange',x+475,80)
    fade.interpolation_type='SMOOTHSTEP'
    link(prox.outputs['Distance'],fade.inputs[0])
    lo,hi=(.00119,.00255) if finger else (.00060,.00132)
    for i,v in enumerate((lo,hi,1.,0.),1):
        fade.inputs[i].default_value=v
    target=node('ShaderNodeVectorMath',x+700,-240)
    target.operation='ADD'
    link(prox.outputs['Position'],target.inputs[0])
    link(delta.outputs[0],target.inputs[1])
    mix=node('ShaderNodeMix',x+900,85)
    mix.data_type='VECTOR'
    link(fade.outputs[0],mix.inputs[0])
    link(pos,mix.inputs[4])
    link(target.outputs[0],mix.inputs[5])
    press=node('GeometryNodeSetPosition',x+1110,300)
    link(src,press.inputs['Geometry'])
    link(sel.outputs[0],press.inputs['Selection'])
    link(mix.outputs[1],press.inputs['Position'])
    link(press.outputs[0],out.inputs[0])
    out.location=(x+1320,300)

# One continuous C2 path for the dolly, pan-tilt and focal length.
# Smaller negative bearings in the shared module are unwrapped below.
CAM=[
    (1,*B.camera_at(605)[:3],188.33,5.63,37.3,1.484),
    (5,-5.726,-.717,1.22,189.85,4.20,35.7,1.389),
    (10,-6.025,-.634,1.251,193.44,2.31,33.5,1.366),
    (15,-6.332,-.578,1.283,193.14,1.14,32.1,1.332),
    (20,-6.583,-.535,1.301,191.45,-.06,31.6,1.28),
    (25,-6.724,-.523,1.311,190.3,-1.86,31.99,1.196),
    (30,-6.766,-.58,1.332,189.81,-5.23,32.05,1.122),
    (35,-6.79,-.676,1.345,190.1,-9.01,31.23,1.05),
    (40,-6.81,-.774,1.332,190.41,-11.28,30.28,.982),
    (49,-6.83,-.836,1.235,191.7,-10.67,28.68,.878),
    (58,-6.854,-.855,1.14,193.83,-9.04,28.13,.799),
    (65,-6.895,-.860,1.098,194.75,-6.81,28.0,.785),
    (71,-6.934,-.878,1.071,194.65,-4.55,27.8,.774),
    (79,-6.973,-.876,1.039,191.2,-1.59,27.23,.745),
    (87,-7.012,-.880,1.023,186.65,-.39,26.65,.697),
    (92,-7.043,-.889,1.012,186.08,1.42,27.29,.759),
    (97,-7.069,-.895,1.003,186.45,3.05,28.02,.799),
    (106,-7.088,-.903,.991,187.34,4.80,29.65,.821),
    (113,-7.090,-.909,.989,187.25,4.96,30.37,.832),
    (119,-7.087,-.912,.99,187.19,5.00,30.67,.835)]

def spline(rows,start):
    v=np.array(rows)
    h=np.diff(v[:,0])
    sec=np.diff(v[:,1:],axis=0)/h[:,None]
    a=np.diag(2*np.r_[h[0],h[1:]+h[:-1],h[-1]])+np.diag(h,1)+np.diag(h,-1)
    rhs=6*np.vstack((sec[0]-start,np.diff(sec,axis=0),np.zeros_like(start)))
    d=np.linalg.solve(a,rhs)
    def sample(f):
        i=next(i for i in range(len(h)) if f<=rows[i+1][0])
        u=(f-rows[i][0])/h[i]
        t=1-u
        return t*v[i,1:]+u*v[i+1,1:]+h[i]**2/6*((t**3-t)*d[i]+(u**3-u)*d[i+1])
    return sample
def camera(cam):
    start=(np.array(B.camera_at(605.01))-np.array(B.camera_at(604.99)))[:7]*50
    track=spline(CAM,start)
    # Leave the first spline intact through the shutter at 79. Pick up
    # its velocity at 80 for the closer view as the hand comes up.
    finish=spline([
        (80,*track(80)[:6]),
        (87,-6.994,-.915,1.000,186.86, .66,28.09),
        (92,-7.028,-.935,1.005,185.74, 2.31,28.78),
        (97,-7.065,-.955,1.014,185.68, 4.27,30.19),
        (106,-7.101,-.948,1.004,186.75,6.49,31.19),
        (113,-7.096,-.939, .995,187.10,6.91,31.97),
        (119,-7.085,-.935, .993,187.09,7.03,32.45)],
        (track(80.01)-track(79.99))[:6]*50)
    for f in range(2,119):
        x,y,z,a,p,l,d=track(f)
        if f>80:
            x,y,z,a,p,l=finish(f)
        cam.location=(x,y,z)
        cam.rotation_euler=(rad(90+p),0,rad(360-a))
        cam.data.lens=l
        cam.data.dof.focus_distance=d
        for prop in ('location','rotation_euler'):cam.keyframe_insert(prop,frame=f)
        for prop in ('lens','dof.focus_distance'):cam.data.keyframe_insert(prop,frame=f)
    B.linear(cam);B.linear(cam.data)

def lighting():
    # Broad, low-intensity returns. Keep specular cards reflected at
    # the height of the eyes but out of the path of the real sunlight.
    vs=bpy.context.scene.view_settings
    for f,ev in [(41,-.47),(59,-.412),(90,-.438),(116,-.46)]:
        vs.exposure=ev
        vs.keyframe_insert('exposure',frame=f)
    can=bpy.data.objects.get('LIFE_Can')
    if can:can.location=V((-8.336,-2.325,.635))
    for name,power,tone in [('Open_loggia',4.4,(1.,.82,.74)),('Honey',7.8,None),
                             ('Porcelain',.8,(1.,.84,.72)),('Plaster',1.4,None),
                             ('Glaze',.68,None),('Shutter_glass',1.61,None)]:
        lamp=bpy.data.objects.get('S8_'+name)
        if lamp is None:continue
        lamp.location+=V((-.8,.60,0))
        lamp.data.energy=power
        lamp.data.keyframe_insert('energy',frame=41)
        if tone:lamp.data.color=tone
        # The board glints in the eyes as he looks down. Limit this
        # specular return to his corneas so it can't light its own source.
        if name=='Glaze':
            lamp.location=(-6.958,-1.554,.935)
            lamp.data.size,lamp.data.size_y=.11,.055
            lamp.rotation_euler=(V((-7.33,-1.58,1.122))-lamp.location).to_track_quat('-Z','Y').to_euler()
            eyes=bpy.data.objects.get('BOY_Luca.eyes')
            if eyes:
                receivers=bpy.data.collections.new('S8_Corneas')
                receivers.objects.link(eyes)
                lamp.light_linking.receiver_collection=receivers
            else:lamp.hide_render=True
        if name=='Shutter_glass':
            lamp.location=(-6.27,-1.305,1.672)
            lamp.data.size,lamp.data.size_y=.105,.131
            lamp.rotation_euler=(V((-7.326,-1.664,1.144))-lamp.location).to_track_quat('-Z','Y').to_euler()

def clean(block,channels):
    for c in list(craft.curves(block)):
        if not any(t in c.data_path for t in channels):continue
        for k in c.keyframe_points:k.co.y=0.;k.handle_left.y=0.;k.handle_right.y=0.
        c.update()

def material():
    from region_fruit_tools import rgb
    for name,c,d in [('red','B02A26','D03A32'),('yellow','D39A22','F0C63A')]:
        m=bpy.data.materials.get('DOORS_'+name)
        if not m:continue
        for n in m.node_tree.nodes:
            if n.label==name.title()+' oil paint':
                n.inputs[1].default_value=rgb(c)
                n.inputs[2].default_value=rgb(d)
            if name=='red' and n.type=='MIX_RGB' and n.label.startswith('Oil paint and lime') and abs(n.inputs[2].default_value[0]-.733)<1e-4:
                n.inputs[2].default_value=(1.,1.,1.,1.)
            if name=='yellow' and n.type=='MATH' and n.operation=='MULTIPLY' and abs(n.inputs[1].default_value-1.18)<1e-4:
                n.inputs[1].default_value=.5
    m=bpy.data.materials.get('FRUIT_Sun cheek and bloom')
    if m:
        for n in m.node_tree.nodes:
            if n.label=='Peel broken at bite':
                clean(m.node_tree,[n.path_from_id()])
                n.outputs[0].default_value=0.
        keys=bpy.data.objects['FRUIT_Cheek_B'].data.shape_keys
        clean(keys,['Bite'])
        keys.key_blocks['Bite'].value=0.
    ob=bpy.data.objects.get('BOY_Luca.body')
    if ob:
        keys=ob.data.shape_keys
        names=['BOY_lower lip yield','BOY_upper lip lift','BOY_lip contact']
        clean(keys,names)
        for name in names:keys.key_blocks[name].value=0.
        from shot_s8_cast import smile,smile_fold
        smile_fold(ob)
        for m in ob.data.materials:
            if m.name=='BOY_Luca.lips':
                for n in m.node_tree.nodes:
                    if n.type=='VALUE':clean(m.node_tree,[n.path_from_id()])
            for n in m.node_tree.nodes:
                if n.label=='BOY_zygomatic pull':
                    for f,g in B.frames():
                        n.outputs[0].default_value=min(1.,1.24*smile(f))
                        n.outputs[0].keyframe_insert('default_value',frame=f)

def crumbs():
    """Breaks left on the cross rail. Toast flakes and softer, porous crumb."""
    from region_fruit_tools import rgb
    import random,bmesh
    rng=random.Random(6416)
    mesh=bpy.data.meshes.new('S8_torn crumb')
    ob=bpy.data.objects.new('S8_crumbs',mesh)
    bpy.context.scene.collection.objects.link(ob)
    for col in ['F5D699','FFE5B0','DC9C53','F4C679','C87A2F','A85323']:
        m=bpy.data.materials.new('S8_Bread '+col)
        m.use_nodes=True
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=.87
        p.inputs['Subsurface Weight'].default_value=.062
        p.inputs['Subsurface Scale'].default_value=.00039
        coords=nt.nodes.new('ShaderNodeTexCoord')
        vac=nt.nodes.new('ShaderNodeTexVoronoi')
        nt.links.new(coords.outputs['Object'],vac.inputs['Vector'])
        vac.inputs['Scale'].default_value=779.
        grain=nt.nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value=1511.
        grain.inputs['Detail'].default_value=3.
        nt.links.new(coords.outputs['Object'],grain.inputs['Vector'])
        v=nt.nodes.new('ShaderNodeMath')
        v.operation='MULTIPLY_ADD'
        v.inputs[1].default_value=.66
        nt.links.new(grain.outputs[0],v.inputs[0])
        nt.links.new(vac.outputs[0],v.inputs[2])
        shade=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(v.outputs[0],shade.inputs[0])
        ramp=shade.color_ramp
        ramp.elements[0].position=.51
        ramp.elements[0].color=tuple(c*.24 for c in rgb(col)[:3])+(1.,)
        ramp.elements[1].position=.803
        ramp.elements[1].color=rgb(col)
        nt.links.new(shade.outputs[0],p.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.64
        bump.inputs['Distance'].default_value=.00054
        nt.links.new(v.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])
        mesh.materials.append(m)
    bm=bmesh.new()
    sites=[]
    # A few larger fragments have shed splinters along one side. Most
    # of the weight rests on the flat cross rail, just shy of the bevel.
    for cx,cy,count,wx,wy in [(-6.616,-1.784,41,.026,.047),(-6.681,-1.868,46,.019,.049)]:
        for i in range(count):
            diam=rng.uniform(.0035,.0077) if i else rng.uniform(.0145,.018)
            thin=rng.random()<.29
            if thin:
                sx,sy,sz=rng.uniform(1.17,1.65),rng.uniform(.30,.67),rng.uniform(.19,.48)
            else:
                sx,sy,sz=rng.uniform(.92,1.32),rng.uniform(.6,1.03),rng.uniform(.57,.96)
            d=diam*sx
            for _ in range(260):
                factor=1.44 if i%5==1 else .69
                x=cx+rng.gauss(0,wx)*factor
                y=cy+rng.gauss(0,wy)*factor
                if x> -6.583-d*.49 or x< -6.72+d*.49 or y< -1.972 or y> -1.681:continue
                if all((x-u)**2+(y-v)**2>((s+d)*.559)**2 for u,v,s in sites):break
            else:continue
            sites.append((x,y,d))
            color=rng.choice((2,3,4,4,5)) if thin else rng.choice((0,0,1,1,3))
            chunk=bmesh.ops.create_icosphere(bm,subdivisions=4 if diam>.01 else 3,radius=1.)['verts']
            q=Quaternion(UP,rad(rng.uniform(0,360)))
            # A pinched end, an angled ridge and a scatter of ripped cells.
            pits=[V((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-.45,1))).normalized() for _ in range(9)]
            turn=rng.uniform(-.45,.45)
            low=0.
            for v in chunk:
                u,vv,w=v.co
                recess=max(0.,max(a.dot(v.co) for a in pits)-.922)/.078
                pinch=1.-.36*recess**2
                curvature=.40*u*u if thin else -.09*u
                v.co=q@V((sx*(u+.11*w),sy*(vv*(1.-.29*u)+turn*w),sz*max(-.58,w+curvature)))
                v.co*=.5*diam*pinch*rng.uniform(.69,1.22)
                low=min(low,v.co.z)
            for v in chunk:
                for face in v.link_faces:
                    face.material_index=color
                    face.smooth=False
                v.co+=V((x,y,.79993-low))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return ob
