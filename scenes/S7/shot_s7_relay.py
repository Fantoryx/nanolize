"""S7. Work in the frame of the turned board, all times here local to the shot."""
import bpy
from math import radians, sin, cos
import numpy as np
import base as B
from region_fruit_tools import rgb, board_at_shutter

E,A = B.ease, B.at
objects = bpy.data.objects

def palette():
    from shot_s7_evening import multiply
    def nodes(name):
        m=bpy.data.materials.get(name)
        return m.node_tree.nodes if m and m.use_nodes else ()
    dyes={'olive_linen':'5C6732','placket':'5B6333','join':'556234',
          'pear_yellow':'868A48','underlap':'7A7B41'}
    for label,col in dyes.items():
        for n in nodes('GREEN_'+label):
            if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and abs(n.inputs[0].default_value-.52)<.0001:
                n.inputs[1].default_value=rgb(col)
                print('S7 linen',label,col)
        fabric=bpy.data.materials.get('GREEN_'+label)
        if fabric:
            # The collar and turned cuffs catch full evening light.
            # Keep more green in the linen already shaded by her arms.
            trim=label in ('pear_yellow','underlap')
            multiply(fabric,(.76,.63,.46) if trim else (.76,.78,.56))


# Let the catch take her weight. Keep a small amount of lift and give on the next step.
HEIGHT=[(67,1.089),(69,1.0886),(72,1.09),(78,1.095),(86,1.10),
        (93,1.1),(99,1.098),(104,1.101),(110,1.10),(113,1.098),
        (117,1.109),(121,1.118),(127,1.145),(131,1.163)]
def drop(f):
    if not 67<f<131:return 0.
    return A(HEIGHT,f)[0]-B.board(B.gf(f)).translation.z

def low_board(f):
    t=B.board(B.gf(f))
    t[2][3]+=drop(f)
    return t

def lean(f,points):
    # Motion of the slice in the frame of the board. At rest the blunt ends
    # of the two cheeks brace it. Later, settle into the step beneath the rim.
    x,y,yaw,a=A([(48,0,0,0,17.4),(49,0,0,0,17.4),(50,.2,-6,0,18.8),
                (51,.2,-21,0,21.5),(53,-1,-62,0,28),(55,-1.8,-109.2,0,36.2),
                (56,-2,-115,0,38),(58,-2.2,-113,0,36.3),(61,-2.86,-115,0,38),
                (65,-2.86,-115,0,38),(124,-2.86,-115,0,38),
                (126,-4.5,-101,-1,42),(128,-10,-68,-3,58),
                (130,-22,-40,-5,88),(131,-23,-39,-5,90)],f)
    # The round heel has a wider bearing than the old fruit. Keep the
    # bearing inside the skin of both end lobes as they coast up to the lip.
    dx,dy=A([(50,0,0),(55,.60,-3),(56,1,-4),(124,1,-4),
             (125,1,-4),(126,1,0),(127,0,0)],f)
    x+=dx
    y+=dy
    M=B.rot('Z',yaw)@B.rot('Y',a)
    floor=-(points[:,2]*cos(radians(a))-points[:,0]*sin(radians(a))).min()
    M.translation=(.001*x,.001*y,floor)
    return M

def _points(name):
    mesh=objects['FRUIT_'+name].data
    p=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',p.ravel())
    return p


def _project(pose, points, axis):
    # Coordinates against the common tangent between two pieces of fruit.
    local=pose.to_3x3().transposed()@axis
    x,y,z=points.T
    return x*local.x+y*local.y+z*local.z+pose.translation.dot(axis)


def seat(f, side, slab, p, half, q):
    """Resolve in the board plane, leaving the roll bakes and the wet skin on wood."""
    from mathutils import Vector
    j=0 if side==1 else 1
    if f<=124:
        # Cheek A supports the leaning flat. Cheek B rolls round the low
        # corner onto the tangent of its own lobe at the end of the slide.
        slope=-slab[2][0]/slab[0][0]
        if side<0:slope=min(slope,.670)
        n=Vector((side,0,-side*slope))
        dx=(_project(slab,p,n).max()-_project(half,q,n).min())*1000+.018
    else:
        # Both shoulders separate during the turn back onto the shared track.
        dx=A([(124,1.85,1.),(125,2.06,1.5),(126,2.33,2.54),(127,2.83,2.1),
              (128,3.19,1.20),(129,1.70,.48),(131,0,0)],f)[j]
    # Extra travel in mm to the curved inner wall of the lip, then recoil.
    dy=A([(49,0,0),(53,1.10,1.40),(56,1.99,4.07),(58,1.94,3.75),
          (62,2.95,3.39),(124,2.95,3.39),(127,2.20,2.30),(131,0,0)],f)[j]
    half.translation+=Vector((side*dx*E(f,7,15),-dy,0))*.001


def transfer():
    from region_fruit_pear import hanging_piece
    for name in ('Board','Motion_Cheek_A','Motion_Cheek_B','Motion_Core_C'):
        ob=objects.get('FRUIT_'+name)
        if ob is None:continue
        for f in range(67,132):
            ob.delta_location.z=drop(f)
            ob.keyframe_insert('delta_location',index=2,frame=f)
        B.linear(ob)
    core=objects.get('FRUIT_Motion_Core_C')
    if core:
        points=_points('Core_C')
        sides=[(i,objects['FRUIT_Motion_'+name],_points(name))
               for i,name in ((1,'Cheek_A'),(-1,'Cheek_B'))]
        # Walk the same quaternion branch as the original quarter-frame keys.
        prev=None
        for k in range(131*4+1):
            f=k*.25
            g=B.gf(f)
            deck=board_at_shutter(g)
            orig=B.board(g).inverted()@hanging_piece(0,g)
            local=orig
            if 49<f<131:
                local=lean(f,points)
                offset=orig.translation-(B.board(g).inverted()@B.core(g)).translation
                local.translation+=offset
            if 7<f<131:
                for i,ob,qpoints in sides:
                    half=B.board(g).inverted()@hanging_piece(i,g)
                    seat(f,i,local,points,half,qpoints)
                    ob.location=(deck@half).translation
                    ob.keyframe_insert('location',frame=f)
            m=deck@local
            q=m.to_quaternion()
            if prev is not None and q.dot(prev)<0:q.negate()
            prev=q
            if 49<f<131:
                core.location=m.translation
                core.rotation_quaternion=q
                core.keyframe_insert('location',frame=f)
                core.keyframe_insert('rotation_quaternion',frame=f)
        B.linear(core)
        for i,ob,qpoints in sides:B.linear(ob)

def revise(sc):
    palette()
    transfer()
    from shot_s7_performance import stage
    stage(sc)
    if objects.get("BALD_Salvo"):summer_sleeve()
    if objects.get("GREEN_turned_cuff_R"):facing()

def summer_sleeve():
    """Take up the left sleeve at the turned hem, preserving its pleats."""
    from region_bald_tailor import sleeve_frame
    from region_green_person import hk
    arm=objects['BALD_Salvo']
    body=objects[arm.name+'.body']
    cloth=objects[arm.name+'.male_casualsuit04']
    # Reduce the flush only in the skin surrounding the elbow, retaining
    # the independent fingertip, knuckle and dry palm masks.
    attr=body.data.attributes['BALD_Warm joints']
    weights=np.empty(len(attr.data),'f')
    attr.data.foreach_get('value',weights)
    elbow=arm.data.bones['lowerarm01.L'].head_local
    d=np.linalg.norm(hk._np_co(body.data)-np.array(elbow),axis=1)
    t=np.clip((.171-d)/.078,0,1)
    attr.data.foreach_set('value',weights*(1-.76*t*t*(3-2*t)).astype('f'))
    body.data.update()
    origin,axis,y,x=sleeve_frame(arm,'L')
    rest=hk._np_co(cloth.data)
    cuff=np.empty(len(rest),'f')
    cloth.data.attributes['BALD_cuff_mm'].data.foreach_get('value',cuff)
    offset=rest-np.array(origin)
    long=offset@np.array(axis)
    radial=offset-long[:,None]*np.array(axis)
    r=np.linalg.norm(radial,axis=1)
    n=radial/r[:,None].clip(1.e-6)
    a=np.arctan2(n@np.array(x),n@np.array(y))
    # In the low view, the flexed biceps broke through the fold above
    # the left hem as he turned away. Give just that panel more room.
    ease=np.exp(-((a-.785)/.52)**2-((long-.111)/.050)**2)*np.clip((.092-r)/.023,0,1)
    panel=cloth.shape_key_add(name='S7_biceps',from_mix=False)
    panel.data.foreach_set('co',(rest+.011*n*ease[:,None]).astype('f').ravel())
    panel.value=1.
    t=np.clip((98-cuff)/75,0,1)*(rest[:,0]>.1)
    t=t*t*(3-2*t)
    # Measured radii through the biceps in mm at 30 degree intervals.
    # Two extra millimetres on the lower side of the turnback.
    radius=np.interp((a*6/np.pi-.5)%12,np.arange(13),
                     [53,46,44,50,52,51,48,42,41,44,50,54,53])
    goal=radius+9.75+1.6*np.sin(a+.38)
    take=np.clip((r*1000-goal)*.79,0,17)*t*.001
    key=cloth.shape_key_add(name='S7_left_turnback',from_mix=False)
    key.data.foreach_set('co',(rest-take[:,None]*n).astype('f').ravel())
    for frame,value in [(65,0.),(82,1.),(115,1.),(124,.87),(132,.18),(134,0.)]:
        key.value=value
        key.keyframe_insert('value',frame=frame)
    # Allow a little of the light striking the outside of the linen to
    # pass through its fibres into the folded return.
    lining=cloth.data.attributes.new('S7_inside','FLOAT','POINT')
    lining.data.foreach_set('value',t.astype('f'))
    nt=cloth.data.materials[-1].node_tree
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    back=nt.nodes.new('ShaderNodeNewGeometry')
    zone=nt.nodes.new('ShaderNodeAttribute')
    zone.attribute_name=lining.name
    amount=nt.nodes.new('ShaderNodeMath')
    amount.operation='MULTIPLY'
    nt.links.new(back.outputs['Backfacing'],amount.inputs[0])
    nt.links.new(zone.outputs['Fac'],amount.inputs[1])
    light=nt.nodes.new('ShaderNodeBsdfTranslucent')
    nt.links.new(bs.inputs['Base Color'].links[0].from_socket,light.inputs[0])
    frac=nt.nodes.new('ShaderNodeMath')
    frac.operation='MULTIPLY'
    frac.inputs[1].default_value=.26
    nt.links.new(amount.outputs[0],frac.inputs[0])
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(frac.outputs[0],mix.inputs[0])
    nt.links.new(out.inputs['Surface'].links[0].from_socket,mix.inputs[1])
    nt.links.new(light.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs['Surface'])


def facing():
    # Fold the binding back under the embroidered cuff. Cut it to the
    # available room around the biceps and inherit the moving hem weights.
    from region_green_cloth import Trim,shoulder,seam_map,hk
    from mathutils.bvhtree import BVHTree
    arm=objects['GREEN_Livia']
    cuff=objects['GREEN_turned_cuff_R']
    ref=hk._Surface(objects['GREEN_Livia.body'])
    skin=BVHTree.FromPolygons(ref.co,ref.tv[ref.body_tri],all_triangles=True)
    base,axis=shoulder(arm,-1)
    running=Trim(cuff)
    rows=[]
    for i,edge in enumerate(running.coords[:len(running.coords)//14]):
        d=edge-base
        radial=(d-axis*d.dot(axis)).normalized()
        width=min(.013,skin.find_nearest(edge)[3]*.78)
        wave=.00065*sin(i*2.5+.6)
        row=[]
        for u,h in [(-.18,1.2),(0.,.23),(.19,-.20),(.52,.14),(.70,1.05),
                    (.78,.76),(.92,.24),(1.,.87),(.99,2.3),(.87,4.8),(.54,9.),(.08,14.)]:
            row.append(edge-radial*width*u-axis*(.001*h+wave*u))
        rows.append(row)
    rows=list(zip(*rows))
    cloth=running.create('cuff_facing',cuff.data.materials[0],rows,True,sub=2)
    seam_map(cloth,rows,True)
    # Use the extra facing on the open sleeve only. While the arm is
    # folded to her mouth the original cuff is pressed into the elbow.
    # The interior is completely occluded from frames 40 through 50.
    for f,closed in ((44,True),(45,False)):
        cloth.hide_render=closed
        cloth.keyframe_insert('hide_render',frame=f)
