"""Planting. Solve both figures from their existing four hand tracks."""
from math import radians, degrees, cos, acos
from mathutils import Vector as V, Matrix, Quaternion
import bpy
import base as B

# Pelvis, compass bearing of the hips, waist hinge, spinal flexion, side bend,
# rib rotation. The gardener in yellow shifts off her right hand at 29.
YELLOW=[
 ( 0,-1.5030,-4.4420,0.7510,  8.50, 43.30,  9.00,  5.00,  -4.50),
 ( 7,-1.5084,-4.4333,0.7483,  7.83, 43.91,  8.33,  7.22,  -3.16),
 (13,-1.5110,-4.4260,0.7470,  7.50, 44.30,  8.00,  8.30,  -2.50),
 (16,-1.5120,-4.4227,0.7516,  7.50, 44.37,  8.84,  6.92,  -2.50),
 (18,-1.5091,-4.4291,0.7559,  7.71, 44.50,  8.94,  6.05,  -1.99),
 (19,-1.5032,-4.4373,0.7589,  8.10, 44.65,  8.80,  5.70,  -1.10),
 (22,-1.4883,-4.4631,0.7712,  9.50, 45.07,  8.00,  4.40,   1.50),
 (24,-1.4893,-4.4732,0.7712, 10.05, 45.11,  7.40,  4.40,   1.69),
 (25,-1.4896,-4.4762,0.7706,  9.86, 45.10,  7.14,  4.40,   2.20),
 (26,-1.4903,-4.4741,0.7698,  9.39, 45.12,  7.00,  4.40,   2.92),
 (27,-1.4922,-4.4635,0.7683,  8.15, 45.16,  7.00,  4.70,   4.25),
 (28,-1.4982,-4.4398,0.7656,  5.21, 45.20,  7.00,  4.80,   5.58),
 (30,-1.5279,-4.3559,0.7578, -2.75, 43.83,  8.50,  3.50,   6.81),
 (32,-1.5626,-4.2708,0.7608,-10.20, 42.56,  9.00,  2.00,   7.10),
 (34,-1.5940,-4.2110,0.7638,-15.50, 42.90,  9.00,  1.20,   7.90),
 (35,-1.6058,-4.1968,0.7651,-17.50, 43.25,  9.00,  1.00,   8.40),
 (36,-1.6107,-4.1895,0.7666,-19.00, 43.42,  9.00,  1.00,   9.00),
 (39,-1.6000,-4.1850,0.7648,-23.00, 43.60,  9.00,  0.00,  12.00),
 (41,-1.6090,-4.1766,0.7609,-24.00, 44.60,  9.00,  0.00,  13.00),
 (43,-1.6000,-4.1890,0.7560,-24.00, 43.60,  9.00,  0.00,  13.00),
 (44,-1.6051,-4.1792,0.7524,-24.00, 44.59,  9.00,  0.00,  13.00),
 (49,-1.5911,-4.1968,0.7267,-23.00, 43.46,  8.00,  1.00,  12.00),
 (53,-1.5860,-4.2000,0.7160,-23.00, 42.40,  8.00,  1.00,  12.00),
]

GREEN=[
 ( 0,-2.4370,-4.2370,0.8099, 17.00,  7.60,  5.00,  5.00, -13.00),
 ( 7,-2.4214,-4.2229,0.7982, 17.50,  8.48,  5.00,  5.00, -11.66),
 (11,-2.4137,-4.2156,0.7908, 17.82,  9.13,  5.00,  5.00, -11.09),
 (13,-2.4110,-4.2062,0.7864, 18.00,  9.60,  5.00,  5.00, -11.00),
 (15,-2.4092,-4.1995,0.7803, 18.28, 11.39,  5.45,  5.46, -11.40),
 (16,-2.4087,-4.2009,0.7767, 18.40, 12.70,  5.80,  6.04, -11.80),
 (19,-2.4100,-4.2332,0.7639, 18.60, 17.70,  7.00,  9.57, -13.66),
 (22,-2.3987,-4.2619,0.7427, 18.20, 24.18,  7.40, 11.80, -15.15),
 (23,-2.3980,-4.2660,0.7363, 18.10, 26.60,  7.50, 12.00, -15.95),
 (26,-2.4030,-4.2780,0.7456, 18.00, 33.20,  8.00, 12.40, -18.45),
 (28,-2.4106,-4.2819,0.7419, 16.97, 37.22,  8.93, 11.61, -18.28),
 (29,-2.4155,-4.2781,0.7393, 16.20, 38.91,  9.40, 10.36, -17.90),
 (31,-2.4260,-4.2591,0.7337, 14.40, 41.40, 10.00,  6.34, -14.85),
 (33,-2.4336,-4.2385,0.7359, 12.90, 42.85, 10.00,  3.00, -11.40),
 (36,-2.4318,-4.2226,0.7290, 11.40, 44.19, 10.00, -1.40,  -6.40),
 (37,-2.4296,-4.2214,0.7186, 11.30, 44.09, 10.00, -2.80,  -4.70),
 (38,-2.4260,-4.2210,0.7056, 11.50, 43.80, 10.00, -3.70,  -4.00),
 (39,-2.4245,-4.2213,0.7124, 11.90, 43.53, 10.00, -3.80,  -4.00),
 (41,-2.4197,-4.2217,0.7112, 12.60, 44.58, 10.00, -2.60,  -4.00),
 (43,-2.4170,-4.2220,0.7104, 13.00, 43.60, 10.00, -2.00,  -5.00),
 (47,-2.4246,-4.2225,0.7142, 13.00, 42.56, 10.00, -2.00,  -5.00),
 (51,-2.4220,-4.2290,0.7211, 13.00, 41.80, 10.00, -2.00,  -5.00),
 (53,-2.4220,-4.2330,0.7211, 13.00, 41.50, 10.00, -2.00,  -5.00),
]

def step(hk,arm,f,yellow):
    rig=hk._rig(arm)
    tracks=hk._goals(arm)['ch']
    x,y,z,az,bow,lean,side,twist=B.at(YELLOW if yellow else GREEN,f)
    local=arm.matrix_world.inverted()@V((x,y,z))-(rig.legs['R']['a0']+rig.legs['L']['a0'])*.5
    def foot(dx,dy,bearing,kx,ky):
        return dict(at=V((dx,dy,0)),dir=90.-bearing,knee=(kx,ky,.42))
    cfg=dict(hips=(local.x,-local.y,local.z),turn=(-26 if yellow else 22)-az,
             bow=bow,lean=lean,side=side,twist=twist)
    if yellow:
        # Livia is a little higher during the exchanged glance.
        glance=B.ease(f,17,21)*(1.-B.ease(f,23,26))
        cfg['look']=V(tracks['look'][f][1])+V((-.035,.09,.141))*glance
        cfg.update(foot_L=foot(-1.706,-4.426,-21,-1.73,-3.85),
                   foot_R=foot(-1.335,-4.420,3,-1.326,-3.94))
    else:
        cfg.update(foot_L=foot(-2.538,-4.448,-11,-2.611,-3.95),
                   foot_R=foot(-2.219,-4.463,16,-2.115,-3.98))
    return cfg

# Bend profiles in degrees, and the outward/back direction in which the
# elbow folds. The arms take the load as they straighten in the soil.
_FOLD={
    (True,'L'):[(0,23.0,2.389),(9,19.5,3.388),(13,18.6,4.172),(16,15.7,3.708),
                 (20,22.8,1.259),(21,23.4,0.993),(22,20.3,0.804),(23,22.3,0.691),
                 (24,33.2,0.623),(25,29.9,0.617),(26,20.2,0.663),(27,17.6,0.697),
                 (31,24.7,0.664),(32,22.7,0.633),(36,24.7,0.468),(37,27.2,0.458),
                 (39,47.5,0.51),(43,48.1,0.537),(44,49.9,0.498),(46,51.3,0.47),
                 (53,54.1,0.42)],
    (True,'R'):[(0,18.0,0.953),(18,16.9,1.124),(23,14.8,1.227),(26,16.4,1.135),
                 (28,20.5,0.991),(29,22.1,0.955),(30,35.8,0.919),(31,51.2,0.922),
                 (32,59.2,1.025),(33,66.6,1.146),(36,74.1,1.32),(37,72.5,1.492),
                 (38,66.0,1.639),(39,54.8,1.678),(40,39.9,1.689),(41,34.9,1.595),
                 (42,52.6,1.433),(43,54.4,1.368),(44,34.9,1.31),(46,25.4,1.201),
                 (49,16.6,1.126),(53,13.7,1.097)],
    (False,'L'):[(0,48.3,0.504),(1,49.0,0.487),(4,45.7,0.434),(10,39.0,0.327),
                 (18,25.4,0.193),(22,19.5,0.124),(26,24.9,0.202),(28,27.0,0.38),
                 (29,34.0,0.507),(31,45.4,0.754),(33,36.4,0.849),(34,29.2,0.827),
                 (38,14.9,0.619),(40,20.9,0.6),(42,16.4,0.592),(44,15.5,0.602),
                 (53,18.8,0.63)],
    (False,'R'):[(0,65.1,1.001),(1,65.4,1.027),(3,61.6,1.043),(8,53.9,1.098),
                 (15,42.8,1.124),(19,38.8,1.12),(23,32.0,1.197),(28,26.8,1.34),
                 (31,21.3,1.387),(32,21.0,1.384),(33,28.5,1.38),(34,41.0,1.37),
                 (35,45.9,1.312),(38,23.0,1.153),(40,26.4,1.113),(42,19.4,1.135),
                 (44,17.5,1.147),(53,21.7,1.152)]
}

def reach(hk,p,arm,s,f,yellow,wrist,rot):
    # Let the shoulder blade travel around the ribcage so that the elbow
    # can cushion the pat without popping back out on the next sample.
    rig=p.rig
    a=rig.arms[s]
    for key in ('clav','upper_tw','lower_tw'):
        p.q.pop(a[key],None)
    p._m.clear()
    clav=p.pos(a['clav'])
    base=p.pos(a['upper'])-clav
    if yellow and s=='R':
        brace=1.-B.ease(f,27,34)
        back=arm.matrix_world.to_3x3().transposed()@V((0,-.033*brace,0))
        p.turn(a['clav'],base.rotation_difference(base+back).to_matrix())
        base=p.pos(a['upper'])-clav
    n=wrist-clav
    d=n.length
    n.normalize()
    upper,lower=(a['b0']-a['a0']).length,(a['c0']-a['b0']).length
    bend,az=B.at(_FOLD[yellow,s],f)
    span2=upper**2+lower**2+2*upper*lower*cos(radians(bend))
    angle=base.angle(n)-acos(max(-1,min(1,(d*d+base.length_squared-span2)/(2*d*base.length))))
    p.turn(a['clav'],Quaternion(base.cross(n),angle).to_matrix())
    pole=arm.matrix_world.to_3x3().transposed()@V(((-1 if s=='L' else 1)*az,-1.,0.))
    hk._ik2(p,a['upper'],a['upper_tw'],a['lower'],a['a0'],a['b0'],a['c0'],wrist,pole,(0,1,-.2))
    p.orient(a['hand'],rot)
    swing,twist=p.q[a['hand']].to_swing_twist('Y')
    if abs(twist)>.03:
        p.local(a['lower_tw'],Quaternion((0,1,0),twist*.60))
        p.orient(a['hand'],rot)

def fit(hk, arm, frame, yellow):
    """Keep the existing contact frame of each palm and pad. Aim the
    head in world space, so that her new waist hinge adds no extra nod."""
    g=hk._goals(arm)
    r=hk._rig(arm)
    m=arm.matrix_world
    def solve():
        return hk._solve(arm,r,g,frame,B.FPS,fingers=False)[0]
    def palm(p,s):
        return m@p.point(r.arms[s]['hand'],r.hand[s]['palm'])
    def sole(p,s):
        return m@p.point(r.legs[s]['foot'],r.foot[s]['g0'])
    pose=solve()
    wrists={s:(pose.pos(r.arms[s]['hand']),pose.mat(r.arms[s]['hand']).to_3x3()) for s in 'LR'}
    head=pose.delta('head')
    if yellow:
        nod=B.at([(0,8.),(14,8.),(19,3.),(22,1.),(26,-3.),(31,11.),(38,7.)],frame)[0]
        head=head@Matrix.Rotation(radians(nod),3,'X')
    else:
        # Lift her chin a little with the shallower bend. Continue to
        # look down at the plug until her original upward glance.
        weight=B.ease(frame,14,22)*(1.-B.ease(frame,26,34))
        head=head@Matrix.Rotation(radians(2*weight),3,'Z')@Matrix.Rotation(radians(-3*weight),3,'X')
    pads={s:palm(pose,s) for s in 'LR'}
    cfg=step(hk,arm,frame,yellow)
    feet={s:cfg['foot_'+s]['at'].copy() for s in 'LR'}
    cfg.update(look_head=0.,head=V())
    hk.key(arm,frame,**cfg)
    for _ in range(5):
        pose=solve()
        residual=pose.delta(r.chest).transposed()@(head@pose.delta('head').transposed()).to_quaternion().to_exponential_map()
        cfg['head']+=V((degrees(residual.z),-degrees(residual.x),degrees(residual.y)))
        for s in 'LR':
            cfg['foot_'+s]['at']+=feet[s]-sole(pose,s)
    pose,shp,info=hk._solve(arm,r,g,frame,B.FPS)
    # Compensate the small wrist displacement introduced by twist bones.
    for s in 'LR':
        target,rot=wrists[s]
        goal=target.copy()
        for _ in range(5):
            reach(hk,pose,arm,s,frame,yellow,goal,rot)
            goal+=target-pose.pos(r.arms[s]['hand'])
    errors=[(pads[s]-palm(pose,s)).length for s in 'LR']
    ground=[(feet[s]-sole(pose,s)).length for s in 'LR']
    hk._write(arm,r,g,pose,shp,frame,g['units'])
    g['baked'][frame]=info
    return errors,ground

def apply(hk):
    for name in ('GUESTS_W_YELLOW','GREEN_Livia'):
        arm=bpy.data.objects.get(name)
        if not arm or not hk or len(hk._goals(arm)['ch'].get('hips',()))!=B.N+2:
            continue
        if name=='GUESTS_W_YELLOW':
            drape(arm,hk)
        hk._goals(arm)['lastq']={}
        stats=[fit(hk,arm,f,name.startswith('GUESTS')) for f,g in B.frames()]
        print('S2',name,'maximum drift mm (palms, soles)',
              *(round(1000*max(max(t[k]) for t in stats),3) for k in (0,1)))
    scene=bpy.context.scene
    scene.frame_set(scene.frame_current)

def drape(arm,hk):
    """Let the existing denim draw across the hips as she turns off the
    rail. Leave the waistband, seams, binding, materials and fit intact."""
    import numpy as np
    from region_guests_fabric import fade,norm,fair,setverts
    from region_guests_pressing import densify,pleats
    ob=bpy.data.objects.get(arm.name+'.toigo_wool_pants')
    if not ob or ob.data.shape_keys:
        return
    me=ob.data
    co=hk._np_co(me)
    x,y,z=co.T
    outer=fade(.105,.187,abs(x))*fade(.57,.71,z)*fade(.89,.81,z)
    fair(me,co,outer*.40,3)
    setverts(me,co)
    for _ in range(2):
        densify(me,lambda x,y,z:.49<z<.879 and y<.033)
    co=hk._np_co(me)
    x,y,z=co.T
    u=abs(x)-.106
    v=y+.044
    phi=np.arctan2(u,-v)
    weight=fade(.497,.567,z)*fade(.878,.831,z)*fade(.033,-.05,y)*fade(.014,.049,abs(x))
    fair(me,co,weight*.31,3)
    setverts(me,co)
    d=norm(me)
    lines=[(159,747,-68,766,-18,18,9.),(124,718,-23,727,-20,14,6.4),
           (-101,752,60,783,9,10,-6.),(-129,687,69,703,24,12,-6.8),
           (119,644,62,725,5,14,-4.8),(-71,519,3,681,-14,13,-4.3),
           (77,593,-8,550,7,11,-4.2)]
    ob.shape_key_add(name='Standing')
    for left in (True,False):
        w=weight*((x>0)==left)
        h,_=pleats(86*phi,z*1000. if left else z*1000.+22.-19.*phi,lines)
        delta=h*w*.85
        key=ob.shape_key_add(name='Draw across '+('left' if left else 'right')+' thigh')
        key.data.foreach_set('co',np.ascontiguousarray(co+delta[:,None]*d,dtype='f').ravel())
        for f,v in [(0,.53),(14,.59),(22,.76),(26,.68),(31,.48),(36,.67),(41,.92),(45,.78),(53,.82)]:
            key.value=v if left else 1.19-v*.62
            key.keyframe_insert('value',frame=f)
    md=ob.modifiers.new('Soft folds','SUBSURF')
    md.levels=md.render_levels=1
