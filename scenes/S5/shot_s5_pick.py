"""S5. Follow the pick in a level frame. All times are local at 24 fps."""
import bpy
import numpy as np
from math import radians as rad, degrees, atan2, asin, sqrt
from mathutils import Vector as V, Matrix as M, Quaternion as Q, Euler
import base as B
import craft
import tremble

# Camera centre, compass heading, elevation, focal length. The common
# move supplies the handles and the diaphragm through the whole shot.
RAIL = [
    (3, -1.741, -.955, 1.040, -164.0, 23.0, 34.1),
    (4, -1.762,-1.068, 1.048, -164.6, 24.2, 35.2),
    (5, -1.778,-1.143, 1.070, -165.0, 24.3, 36.2),
    (6, -1.791,-1.190, 1.099, -165.3, 23.8, 37.0),
    (8, -1.814,-1.236, 1.161, -165.8, 22.0, 38.0),
    (10,-1.838,-1.256, 1.214, -166.3, 20.2, 38.6),
    (14,-1.893,-1.296, 1.281, -168.71, 17.82, 39.65),
    (20,-1.972,-1.354, 1.318, -171.01, 16.85, 40.93),
    (25,-2.048,-1.384, 1.322, -172.76, 16.61, 41.17),
    (30,-2.099,-1.397, 1.324, -174.03, 16.48, 41.28),
    (36,-2.141,-1.395, 1.325, -175.53, 16.38, 41.46),
    (41,-2.129,-1.378, 1.312, -176.0, 16.35, 41.56),
    (45,-2.088,-1.357, 1.281, -176.1, 16.45, 41.58),
    (48,-2.056,-1.339, 1.245, -176.2, 16.95, 41.6),
    (50,-2.044,-1.331, 1.203, -176.6, 17.7, 41.7),
    (52,-2.041,-1.322, 1.158, -177.6, 17.4, 41.8),
    (53,-2.045,-1.312, 1.138, -178.5, 16.6, 41.8),
    (54,-2.054,-1.298, 1.122, -179.8, 15.3, 41.8),
    (55,-2.068,-1.278, 1.111, -181.5, 13.3, 41.8),
]
# Calyx, metres. Keep the small give and recovery just after separation.
DRAW = [(10,1.750),(14,1.742),(16,1.726),(20,1.666),(25,1.616),
        (30,1.602),(34,1.587),(36,1.576),(38.7,1.555),(41,1.562),
        (43,1.556),(46,1.515),(49,1.440),(52,1.355),(54,1.295),
        (56,1.241),(57,1.214),(58,1.1808)]

def tracks(o):
    return {(c.data_path,c.array_index): c for c in craft.curves(o)}

def edit(curve, rows):
    for f,v in rows:
        curve.keyframe_points.insert(f,v,options={'FAST'}).interpolation='LINEAR'
    curve.update()

def background():
    # Lean the three young shoots at the base with their own wind left on
    # top. The tall one tucks behind her shoulder. Match the bed on the
    # way in and out, where the camera sees it past the table.
    for i,tilt in enumerate(((6,13,0),(19,14,0),(5,-19,0))):
        for part in ('stem','crown'):
            ob=bpy.data.objects.get('GARDEN_sapling_%02d_%s'%(i,part))
            if not ob: continue
            for f in range(2,58):
                w=B.ease(f,2,9)*B.ease(f,57,48)
                ob.delta_rotation_euler=Euler([rad(a*w) for a in tilt])
                ob.keyframe_insert('delta_rotation_euler',frame=f)
            B.linear(ob)

# Focus distances in metres, frames 1 through 58.
FOCUS = (
    1.8868244886398315, 1.7323486804962158, 1.5968422889709473, 1.4670565128326416,
    1.3739609718322754, 1.3175125122070312, 1.2782056331634521, 1.2471598386764526,
    1.2237502336502075, 1.204166054725647, 1.1852666139602661, 1.167028546333313,
    1.1499665975570679, 1.1343656778335571, 1.1192659139633179, 1.1036405563354492,
    1.0878485441207886, 1.072203278541565, 1.057497262954712, 1.0444719791412354,
    1.032613754272461, 1.0213394165039062, 1.0111627578735352, 1.0025427341461182,
    0.9958292245864868, 0.9902456998825073, 0.9847201108932495, 0.9793462157249451,
    0.9742715954780579, 0.9702472686767578, 0.9658237099647522, 0.9599754810333252,
    0.9537444710731506, 0.9480714201927185, 0.9426998496055603, 0.9368205070495605,
    0.9309836626052856, 0.9299742579460144, 0.933314859867096, 0.9397028684616089,
    0.946448802947998, 0.9532370567321777, 0.9603881239891052, 0.9654837846755981,
    0.9674342274665833, 0.9674032330513, 0.9647610187530518, 0.9560517072677612,
    0.94041508436203, 0.9198859930038452, 0.8960573077201843, 0.8711382150650024,
    0.8482444882392883, 0.8416895866394043, 0.8347613215446472, 0.8002961874008179,
    0.7620304822921753, 0.7310000061988831,
)

# Approach in metres along the ray through the belly. Unload some of
# the reach on the rebound, before the elbow would straighten fully.
# The last column pulls focus close to the harmonic mean of the
# near peel and near eye distances. Ease back to the smile at release.
NEAR = [(2,0.,0.),(3,0.,0.),(6,.071,.027),(10,.202,.086),(14,.234,.112),
        (20,.214,.117),(25,.183,.099),(30,.164,.086),
        (36,.158,.079),(39,.148,.079),(41,.14,.092),
        (44,.125,.113),(46,.112,.107),(49,.068,.075),
        (52,.016,.021),(55,0.,0.),(56,0.,0.)]

def approach(f,fruit):
    # Keep this rigid translation common to stem, peel and palm.
    # Return along the sightline as the arm folds at the elbow.
    if f<=2 or f>=49: return V()
    if f<10:
        length=B.at([(2,.0),(3,.009),(6,.082),(10,.202),(14,.234)],f)[0]
        eye=V(B.at(IN,f)[:3]).lerp(V(B.at(RAIL,f)[:3]),B.ease(f,5.,10.))
    elif f<=44:
        length=B.at(NEAR,f)[0]
        eye=V(B.at(RAIL,f)[:3])
    else:
        length=B.at([(41,.14),(44,.125),(46,.078),(48,.013),(49,0.),(50,0.)],f)[0]
        eye=V(B.at(RAIL,f)[:3])
    return (eye-fruit @ MIDDLE).normalized()*length

# Shared push and return from the adjoining shots. Row 0 is S4's
# last frame and row 59 is the opening exposure of S6.
IN = [
    (0,-1.504,-0.427,1.142,-154.04,8.79,37.89,2.11),
    (1,-1.551,-0.523,1.131,-155.01,9.93,37.50,2.02),
    (2,-1.595,-0.617,1.124,-156.03,11.08,37.10,1.93),
    (3,-1.635,-0.706,1.120,-157.09,12.21,36.76,1.84),
    (4,-1.673,-0.792,1.120,-158.18,13.29,36.51,1.75),
    (5,-1.708,-0.873,1.124,-159.30,14.30,36.39,1.68),
    (6,-1.740,-0.949,1.133,-160.44,15.22,36.42,1.60),
    (7,-1.769,-1.019,1.145,-161.61,16.03,36.61,1.53),
    (8,-1.795,-1.083,1.161,-162.78,16.72,36.94,1.47),
    (9,-1.818,-1.141,1.181,-163.96,17.30,37.39,1.41),
    (10,-1.837,-1.191,1.202,-165.13,17.74,37.92,1.35),
    (11,-1.854,-1.232,1.225,-166.25,18.06,38.47,1.30),
    (12,-1.867,-1.264,1.249,-167.27,18.23,38.98,1.25),
    (13,-1.879,-1.286,1.269,-168.13,18.19,39.40,1.19),
]
OUT = [
    (45,-2.089,-1.346,1.280,-176.19,16.58,41.58),
    (46,-2.080,-1.323,1.269,-176.38,16.84,41.59),
    (47,-2.072,-1.295,1.257,-176.65,17.15,41.59),
    (48,-2.068,-1.262,1.242,-177.01,17.44,41.60),
    (49,-2.065,-1.226,1.225,-177.45,17.67,41.64),
    (50,-2.064,-1.187,1.207,-177.98,17.80,41.70),
    (51,-2.065,-1.147,1.186,-178.60,17.82,41.76),
    (52,-2.067,-1.107,1.165,-179.31,17.70,41.80),
    (53,-2.069,-1.067,1.143,-180.10,17.42,41.80),
    (54,-2.072,-1.029,1.121,-180.94,16.94,41.80),
    (55,-2.076,-0.995,1.098,-181.82,16.20,41.80),
    (56,-2.080,-0.964,1.075,-182.71,15.13,41.85),
    (57,-2.084,-0.939,1.053,-183.59,13.79,41.87),
    (58,-2.089,-0.919,1.033,-184.44,12.22,41.90),
    (59,-2.094,-0.904,1.016,-185.25,10.50,41.98),
]

def camera(scene):
    cam=scene.camera
    data=cam.data
    # Sample the original spline with both of its original neighbours.
    # Even changing a control just outside the close view changes the
    # tangents within it, so splice the moves after sampling.
    def join(f): return (f,*B.camera_at(B.gf(f))[:6])
    path=[join(1),join(2),*RAIL,join(56),join(57),join(58)]
    for f in range(60):
        if f<14:
            _,x,y,z,h,p,lens,focus=IN[f]
        elif f<=44:
            x,y,z,h,p,lens=B.at(path,f)
            focus=FOCUS[f-1]-B.at(NEAR,f)[1]
        else:
            _,x,y,z,h,p,lens=OUT[f-45]
            # Pass through the two depths as she lowers the pear.
            # The last six steps lead into S6. The stop is locked.
            if f<49:
                focus=B.at([(43,.8474),(44,FOCUS[43]-.113),(45,.88),
                            (46,.917),(47,.952),(48,.990),(49,1.020),(55,1.15)],f)[0]
            else:
                focus=1.020 + (1.15-1.020)*min(1.,(f-49)/6)
        cam.location=x,y,z
        cam.rotation_euler=Euler((rad(p+90),0.,rad(-h)))
        data.lens=lens
        data.dof.focus_distance=focus
        for k in ('location','rotation_euler'): cam.keyframe_insert(k,frame=f)
        for k in ('lens','dof.focus_distance'): data.keyframe_insert(k,frame=f)
    B.linear(cam)
    B.linear(data)
    tremble.bake(cam,58,seed=817,preset='handheld',rotation=False,strength=.082,
                 envelope=lambda f: B.ease(f,4,15)*B.ease(f,53,43))

# Keep the green flank forward under load. The wrist carries through
# the snap, then the peel rolls back a few degrees in the same grip.
# Angles in order about X,Y,Z. Rejoin the table approach before 44.
MIDDLE = V((0,0,.043))
JOINT = V((0,0,.120))
TURN = [(15,0.,*B.at([(289,0,0),(294,4,5),(302,27,48)],B.gf(15))),
        (20,0.,3.,2.9), (26,0.,4.,-4.), (32,0.,5.,-18.6),
        (36,0.,6.65,-35.), (37,-1.8,10.58,-39.), (39,-7.,20.18,-43.),
        (41,-11.94,29.24,-39.8), (42,-14.,29.94,-37.9),
        (44,-17.,30.,-36.5), (47,-20.,27.,-18.516), (50,-19.,22.,12.862),
        (52,-17.,18.,35.), (53,*B.at(B.PEAR_PATH,B.gf(53))[3:5],42.),
        *[(f,*B.at(B.PEAR_PATH,B.gf(f))[3:]) for f in (56,57,58)]]

# Vertical difference of the two measured paths, metres. Each quarter
# frame transports the entire fitted grasp, including the thumb web.
LOWER = [(48,0.),(49,0.),(50,.008),(51,.020),(52,.034),(53,.050),
         (54,.067),(55,.084),(56,.101),(57,.115),(58,.125),(59,.128)]

def draw():
    pieces=[bpy.data.objects.get('FRUIT_Motion_'+s) for s in ('Core_C','Cheek_A','Cheek_B')]
    if not all(pieces): return {}
    fc=tracks(pieces[0])
    sample={}
    # DRAW describes the old calyx. It gives the displacement of the
    # bough, not the height of the calyx after turning the fruit upright.
    for k in range(0,237):
        f=k*.25
        t=V([fc['location',i].evaluate(f) for i in range(3)])
        r=Q([fc['rotation_quaternion',i].evaluate(f) for i in range(4)]).normalized()
        dz=B.at(DRAW,f)[0]-t.z if 10<f<58 else 0.
        dz-=B.at(LOWER,f)[0]
        drop=V((0,0,dz))
        old=M.LocRotScale(t+drop,r,None)
        fruit=old
        if 15<f<56:
            g=B.gf(f)
            a,b,c=B.at(TURN,f)
            if f>=52:
                # From here on even the direction of the neck is common.
                q=r @ Q((0,0,1),rad(c-B.at(B.PEAR_PATH,g)[-1]))
            else:
                q=(B.rot('X',a) @ B.rot('Y',b) @ B.rot('Z',c)).to_quaternion()
            if f<=36:
                # Match the linear bend keys between integer samples too.
                h=int(g)
                neck=B.spur(h).lerp(B.spur(h+1),g-h)+drop
                pos=neck-q @ JOINT
                if f==36:
                    release=pos+q @ MIDDLE-old @ MIDDLE
            else:
                centre=old @ MIDDLE+release*B.ease(f,50,36)
                pos=centre-q @ MIDDLE
            fruit=M.LocRotScale(pos,q,None)
        sample[f]=dz,fruit
    for piece in pieces:
        for f,(dz,fruit) in sample.items():
            piece.delta_location=approach(f,fruit)+V((0,0,dz))
            piece.keyframe_insert('delta_location',frame=f)
            if 15<=f<=56:
                piece.location=fruit.translation-V((0,0,dz))
                piece.rotation_quaternion=fruit.to_quaternion()
                for key in ('location','rotation_quaternion'):
                    piece.keyframe_insert(key,frame=f)
        B.linear(piece)
    # Leave the joint on the stem and bow the upper end slightly to the
    # side. The petioles take the same displacement at their attachment
    # heights. Let the longer bough recover after the tip has sprung free.
    whip=bpy.data.objects.get('TREE_Whip')
    leaves=[o for o in bpy.data.objects if o.name.startswith(('TREE_Spur_leaf_2_','TREE_Stalk_2'))]
    if whip:
        key=whip.shape_key_add(name='S5_Bough',from_mix=False)
        xyz=np.empty((len(key.data),3),'f')
        key.data.foreach_get('co',xyz.ravel())
        def ramp(t):
            t=np.clip(t,0.,1.)
            return t*t*(3.-2.*t)
        def bow(z):
            return .022*ramp((z-B.HOOK[2])/.15)
        bend=ramp((2.66-xyz[:,2])/.42)
        xyz[:,0]+=bow(xyz[:,2])*bend
        xyz[:,2]-=.2*bend
        key.data.foreach_set('co',xyz.ravel())
        # Preserve the root of the long whip at the scaffold. By the
        # first leaf the entire shoot moves rigidly with the stalk.
        key.relative_key.data.foreach_get('co',xyz.ravel())
        near_bend=ramp((B.LIMBS[2][2]-xyz[:,2])/.351)
        pulls=[]
        for j,axis in enumerate('XYZ'):
            unit=whip.shape_key_add(name='S5_Reach_'+axis,from_mix=False)
            delta=xyz.copy()
            delta[:,j]+=.25*near_bend
            unit.data.foreach_set('co',delta.ravel())
            unit.slider_min=-1.
            pulls.append(unit)
        roots={ob:bow(tracks(ob)['location',2].evaluate(10))
               for ob in leaves if 'Spur_leaf' in ob.name}
        for f,(dz,fruit) in sample.items():
            offset=approach(f,fruit)
            for unit,d in zip(pulls,offset):
                unit.value=d/.25
                unit.keyframe_insert('value',frame=f)
            if f>36:
                dz=sample[36][0]*B.at([(36,1.),(39,1.073),(41,.86),
                                        (45,.23),(47,.045),(49,0.)],f)[0]
            key.value=-dz/.2
            key.keyframe_insert('value',frame=f)
            for ob in leaves:
                ob.delta_location=offset+V((roots.get(ob,0.)*key.value,0,dz))
                ob.keyframe_insert('delta_location',frame=f)
        B.linear(whip.data.shape_keys)
        for ob in leaves: B.linear(ob)
    return sample

class Pose:
    """Sample the film's baked FK without changing frame under the other actors.
    Changes are world rotations about the existing anatomical pivots.
    """
    def __init__(self, actor):
        self.actor=actor
        self.fc=tracks(actor)
        self.parent={}
        self.offset={}
        self.rest={}
        self.rot={}
        self.loc={}
        self.out={}
        self.worst=0.
        for leaf in ['eye.R','eye.L','wrist.L','wrist.R']+[b.name for b in actor.pose.bones['wrist.L'].children_recursive]:
            bone=actor.pose.bones[leaf]
            for b in reversed([bone]+list(bone.parent_recursive)):
                n=b.name
                if n in self.rest: continue
                parent=b.parent
                self.parent[n]=parent.name if parent else None
                rest=b.bone.matrix_local
                self.rest[n]=rest.to_quaternion()
                self.offset[n]=parent.bone.matrix_local.inverted() @ rest if parent else rest
                self.rot[n]=[self.fc.get((b.path_from_id('rotation_quaternion'),i)) for i in range(4)]
                self.loc[n]=[self.fc.get((b.path_from_id('location'),i)) for i in range(3)]

    def sample(self,f):
        self.frame=f
        self.src={}
        self.world={None:self.actor.matrix_world.copy()}
        for n,p in self.parent.items():
            xyz=self.loc[n]
            rot=self.rot[n]
            t=V([c.evaluate(f) for c in xyz]) if xyz[0] else V()
            q=Q([c.evaluate(f) for c in rot]).normalized() if rot[0] else Q()
            self.src[n]=q
            self.world[n]=self.world[p] @ self.offset[n] @ M.LocRotScale(t,q,None)

    def point(self,n):
        return self.world[n].translation

    def relative(self,n):
        return self.world[n].to_quaternion() @ self.rest[n].inverted()

    def adjust(self,n,above,change):
        ref=self.world[n].to_quaternion()
        q=self.src[n] @ ref.inverted() @ above.inverted() @ change @ ref
        q.normalize()
        if q.dot(self.src[n])<0: q.negate()
        self.out.setdefault(n,[]).append((self.frame,q))

    def write(self):
        for n,keys in self.out.items():
            prev=Q([c.evaluate(keys[0][0]) for c in self.rot[n]])
            for f,q in keys:
                if q.dot(prev)<0: q.negate()
                prev=q
            for j,c in enumerate(self.rot[n]):
                edit(c,((f,q[j]) for f,q in keys))

# Angular corrections in the joint's own frame, in degrees. The row at
# the far end is the incoming S6 fit on the broad new shoulder of the pear.
BOARD = ((.82,.12,-.80),(3.14,.38,-.94),(.39,.06,-.09),
         (-1.73,-.06,-.16),(-3.57,.42,-1.01))
# Increase the opposition of the thumb and cup the index at the waist.
# Slightly more space between the two middle pads admits a strip of sun
# on the cheek. One grip, fitted in the frame of the pear at frame 15.
PICK = ((-12.40,-10.19,6.07),(-10.05,-1.42,1.45),(-13.89,-2.63,3.34),
        (-13.40,1.33,-2.29),(-4.35,1.74,-2.95))
CURL = {'finger1-1.L':(2.10,-.97,-5.26), 'finger1-3.L':(23.32,-7.22,-12.80),
        'finger2-2.L':(11.17,-.63,.62),  'finger2-3.L':(12.35,-.36,.48),
        'finger3-2.L':(19.16,-1.01,.91), 'finger3-3.L':(7.33,-.56,.65),
        'finger4-2.L':(18.57,.48,-.46),  'finger4-3.L':(4.96,.27,-.32),
        'finger5-2.L':(6.03,.36,-.50),   'finger5-3.L':(-3.05,.21,-.33)}

# From release to the board. Rotation vectors (degrees) at the five
# joints in BOARD, fitted to closest points on the subdivided pads.
ROLL = [
    (44, *(0.,)*15),
    (45, -0.03,0.01,0.05, -0.37,0.05,-0.11, 0.05,0.02,-0.01, -0.10,0.02,-0.04, -0.33,0.13,-0.17),
    (46, 0.15,0.18,-0.79, -0.76,0.11,-0.27, 0.70,0.10,-0.02, 0.21,-0.03,0.08, -0.71,0.24,-0.34),
    (47, 0.59,0.26,-1.63, -0.09,-0.02,-0.02, 1.06,0.19,-0.10, 0.73,-0.07,0.20, -1.40,0.41,-0.63),
    (48, 0.95,0.35,-2.16, 0.69,-0.10,0.27, 1.63,0.26,-0.20, 1.09,-0.07,0.28, -1.96,0.44,-0.78),
    (49, 1.24,0.26,-1.94, 0.90,-0.06,0.23, 1.80,0.29,-0.26, 1.32,-0.05,0.26, -1.66,0.30,-0.56),
    (50, 0.85,0.11,-1.07, 0.86,0.01,0.07, 1.35,0.21,-0.21, 1.97,0.02,0.25, -1.13,0.19,-0.39),
    (51, 0.65,0.05,-0.64, 0.81,0.04,-0.07, 1.33,0.24,-0.28, 1.86,0.02,0.24, -0.67,0.09,-0.19),
    (52, -0.34,-0.03,0.34, 0.37,0.03,-0.07, 1.00,0.16,-0.18, 1.64,0.00,0.25, -0.31,0.04,-0.10),
    (53, -0.49,-0.03,0.50, 0.36,0.03,-0.08, 0.80,0.13,-0.14, 0.88,0.04,0.04, -0.36,0.04,-0.10),
    (54, -0.33,-0.03,0.36, 0.36,0.03,-0.08, 0.49,0.08,-0.09, 0.46,0.02,0.02, -0.20,0.02,-0.05),
    (55, -0.09,-0.01,0.09, 0.23,0.02,-0.05, 0.29,0.05,-0.06, 0.39,0.02,0.01, 0.02,0.00,0.01),
    (56, *(0.,)*15)]

class Hold:
    """Transport one fitted hand through the draw, tip and rebound.
    For the free roll use the centre of the fruit in the palm frame as
    the constraint. Interpolating wrist positions would cut a chord
    into the pear instead of letting the hand sweep around it.
    """
    def __init__(self,rig,samples):
        self.fingers=[b.name for b in rig.actor.pose.bones['wrist.L'].children_recursive
                      if rig.rot[b.name][0]]
        def grasp(f):
            rig.sample(f)
            dz,fruit=samples[f]
            wrist=M.Translation((0,0,dz)) @ rig.world['wrist.L']
            return fruit.inverted() @ wrist,rig.src
        self.K,self.closed=grasp(15)
        table,self.lowered=grasp(52)
        self.start=(samples[44][1] @ self.K).to_quaternion()
        self.end=(samples[52][1] @ table).to_quaternion()
        self.from_palm=self.K.inverted() @ MIDDLE
        self.to_palm=table.inverted() @ MIDDLE
        # Match the turning rates on both sides of the free roll. The
        # forearm is already moving when the table approach takes over.
        early=(samples[43.5][1] @ self.K).to_quaternion()
        rig.sample(52.5)
        late=rig.world['wrist.L'].to_quaternion()
        self.omega0=(early.inverted() @ self.start).to_exponential_map()*2
        self.omega1=(self.end.inverted() @ late).to_exponential_map()*2

    def wrist(self,rig,dz,fruit):
        f=rig.frame
        if not 15<f<52:
            return rig.point('wrist.L')+V((0,0,dz)),Q()
        if f<=44:
            target=fruit @ self.K
            pos,q=target.translation,target.to_quaternion()
        else:
            t=B.ease(f,44,52)
            q=self.start.slerp(self.end,t)
            w0=max(0.,1.-(f-44)/2.5)**2
            w1=max(0.,1.-(52-f)/3.)**2
            du=self.omega0*(w0*(f-44))+self.omega1*(w1*(f-52))
            q=q @ Q(du)
            pos=fruit @ MIDDLE-q @ self.from_palm.lerp(self.to_palm,t)
        diff=q @ rig.world['wrist.L'].to_quaternion().inverted()
        if diff.w<0: diff.negate()
        return pos,diff.normalized()

    def cup(self,rig):
        f=rig.frame
        if f<11: return
        t=B.ease(f,44,52)
        for n in self.fingers:
            q=rig.src[n].copy()
            if 15<=f<=52:
                q=self.closed[n].slerp(self.lowered[n],t)
            if n.startswith('finger'):
                i=int(n[6])-1
                if n[8]==('2' if i==0 else '1'):
                    v=V(PICK[i]).lerp(V(BOARD[i]),t)*B.ease(f,11,15)
                    if 44<f<56:
                        v+=V(B.at(ROLL,f)[i*3:i*3+3])
                    # As the forearm accelerates into the cut, the two
                    # leading pads travel a slightly longer arc than
                    # the peel. Seat them at the shutter samples too.
                    if 52<f<54 and i in (1,2):
                        v.x+=B.at([(52,0.,0.),(52.5,1.28,1.),(53,0.,0.),
                                   (53.5,-1.25,-1.),(54,0.,0.)],f)[i-1]
                    if i==1 and f<14.25:
                        # Keep a little weight on the first two pads
                        # while the outer three curl round the fruit.
                        v.x+=B.at([(11,0.),(12,2.41),(12.5,2.52),
                                   (13,1.96),(14.25,0.)],f)[0]
                else:
                    v=V(CURL.get(n,(0.,0.,0.)))*B.ease(f,11,15)*(1.-t)
                    if n=='finger4-2.L' and 56<f<57:
                        # Follow the free roll between the shared poses.
                        v.x+=.82*4*(f-56)*(57-f)
                if v.length>1e-6:
                    q=q @ Q(v.normalized(),rad(v.length))
            rig.out.setdefault(n,[]).append((f,q.normalized()))

# Distance and angle of the palm from the glenohumeral joint. Carry
# the hand in a shallow cup until the wrist turns to admit the pear.
# Columns are elevation, length, heading, finger heading and pitch,
# and a reference normal for the palm. The thumb is free of the grip.
OFFER = [
    (0,-30,.460,310,312,17, .45,.52,1.),
    (1,-28,.466,310,312,18, .44,.52,1.),
    (2,-25,.473,310,313,18, .42,.50,1.),
    (3,-19,.480,310,315,18, .39,.47,1.),
    (4,-10,.486,310,317,19, .38,.45,1.),
    (5,  0,.490,310,319,21, .42,.47,1.),
    (6, 10,.491,311,319,27, .48,.48,.81),
    (7, 20,.487,313,317,34, .53,.69,.54),
    (8, 30,.475,317,311,39, .45,.88,.28),
    (9, 36,.463,321,300,43, .33,.96,.06),
    (10,43,.457,325,294,44, .31,.97,0.)]

def offer(rig,u,goal,hand):
    # Reconstruct the palm triangle from the rest knuckles. Pose
    # forward and roll first, then solve back to the wrist pivot.
    f=rig.frame
    def at(name): return rig.actor.data.bones[name+'.L'].head_local
    fwd=at('finger3-1')-at('wrist')
    normal=fwd.cross(at('finger2-1')-at('finger5-1')).normalized()
    # Measure from the heel at the cut. As the hand uncurls the
    # moving contact centre goes forward to the pads of the palm.
    centre=fwd*(.30+.38*B.ease(f,1.25,5.))+normal*.009
    def basis(direction,n):
        front=direction.normalized()
        across=n.cross(front).normalized()
        return M((front,across,front.cross(across))).transposed().to_quaternion()
    def direction(a,t):
        return Q((0,0,1),-rad(a)) @ (Q((1,0,0),rad(t)) @ V((0,1,0)))
    pitch,length,az,heading,rise,*side=B.at(OFFER,f)
    R=basis(direction(heading,rise),V(side)) @ basis(fwd,normal).inverted()
    palm=u+direction(az,pitch)*length
    # The pads already have a fitted arrival. Interpolate their
    # frame and the palm centre together, completing before touch.
    raw=rig.relative('wrist.L')
    weight=B.ease(f,7.78,10.)
    palm=palm.lerp(goal+raw @ centre,weight)
    # The index traces the far side of the neck. Give it a little
    # clearance between the open pose and the fitted thumb landing.
    palm+=V((-.0068,-.010,0.))*B.ease(f,7.72,8.94)*B.ease(f,10.,9.)
    grip=R.slerp(raw,weight)
    change=grip @ raw.inverted()
    if change.w<0: change.negate()
    return palm-grip @ centre,change

def arm(rig,dz,fruit,hold):
    f=rig.frame
    sh,up,lo,end='clavicle.L','upperarm01.L','lowerarm01.L','wrist.L'
    clav,a,b,c=map(rig.point,(sh,up,lo,end))
    # Take up the pull at the shoulder before the fruit descends. Unload
    # the clavicle as the forearm comes forward with the weight.
    w=B.at([(5,0),(10,.016),(15,.20),(20,.63),(26,1.103),
            (32,1.102),(36,1.1),(39,.97),(43,.66),(47,.54),
            (52,.163),(56,0.),(58,0.)],f)[0]
    roll=Q((0,0,1),rad(38.55*w)) @ Q((0,1,0),rad(-9.65*w))
    if f<15:
        # Let the collar lead as the upper arm swings, then complete
        # elevation under the grip instead of shrugging at the wrist.
        lift=B.at([(0,16.5),(1,16.),(2,13.),(5,2.),(7,-1.8),
                   (9,-16.),(10,-21.),(11,-16.),(13,-4.),(15,0.)],f)[0]
        roll=Q((0,1,0),rad(lift)) @ roll
    u=clav+roll @ (a-clav)
    goal,hand=hold.wrist(rig,dz,fruit)
    # Solve the original hand in the palm frame first. Translate the
    # entire grip, leaving the local pad contacts and wrist roll intact.
    goal+=approach(f,fruit)
    if f<10: goal,hand=offer(rig,u,goal,hand)
    reach=goal-u
    d=reach.length
    ax=reach.normalized()
    ab,bc=b-a,c-b
    # Solve the circle of elbow positions at this wrist distance. The elbow
    # stays outside, under the fruit, with some depth behind the fingers.
    t=(ab.length_squared-bc.length_squared+d*d)/(2*d)
    radius=sqrt(max(.0,ab.length_squared-t*t))
    def across(v): return (v-ax*ax.dot(v)).normalized()
    open_elbow=B.ease(f,6,14)*B.ease(f,32,20)
    pole=across(V((-.825+.105*open_elbow,-1.,.19+.133*open_elbow)))
    blend=B.ease(f,6,16)*B.ease(f,55,46)
    if blend<1:
        pole=across(ab).lerp(pole,blend).normalized()
    if f<10.75:
        early=across(V((-.49,-.83,-.83)))
        pole=early.lerp(pole,B.ease(f,5.,10.75)).normalized()
    if f>53:
        # As the pear reaches her hip let the tip of the elbow
        # settle. Keep the wrist from folding toward the thumb.
        pole=Q(ax,rad(-20*B.ease(f,53,59))) @ pole
    v=u+ax*t+pole*radius
    upper,fore=v-u,goal-v
    normal=ab.cross(bc).normalized()
    new=upper.cross(fore).normalized()
    def turn(src,dst,weight):
        swing=src.rotation_difference(dst)
        twist=(swing @ normal).rotation_difference(new)
        return Q().slerp(twist,weight) @ swing
    hum=turn(ab,upper,.50)
    ulna=turn(bc,fore,.32)
    rig.adjust(sh,Q(),roll)
    rig.adjust(up,roll,hum)
    # Resolve the extra pronation in the two bones of the forearm.
    # They are not quite collinear. Twist each around its own long axis,
    # preserving the elbow and wrist pivots even at full load.
    mid='lowerarm02.L'
    m=rig.point(mid)
    roll=2*atan2(V((hand.x,hand.y,hand.z)).dot(fore.normalized()),hand.w)
    if f<10:
        swing=hand @ ulna.inverted()
        if swing.w<0: swing.negate()
        twist=2*atan2(V((swing.x,swing.y,swing.z)).dot(fore.normalized()),swing.w)
        roll+=(twist-roll)*B.ease(f,10.,7.)
    proximal=ulna @ Q(m-b,.44*roll)
    distal=ulna @ Q(c-m,roll)
    rig.adjust(lo,hum,proximal)
    rig.adjust(mid,proximal,distal)
    rig.adjust(end,distal,hand)
    if 6<f<11:
        # Approach on either side of the shoulder, leaving daylight
        # until the first contact exposure at 11.
        open_angle=B.at([(6,0.),(8,1.3),(9,2.8),(9.85,3.4),(10.4,2.52),(11,0.)],f)[0]
        swing=Q((.75,-.16,.64),rad(open_angle))
        give=B.at([(9,0.),(10.14,1.02),(10.36,.96),(10.69,.56),(11,0.)],f)[0]
        for n,axis in [('finger2-1.L',(-.80,.20,-.55)),('finger1-2.L',(-.30,-.20,.96))]:
            basis=rig.world[n].to_quaternion()
            q=Q(basis @ V(axis),rad(give))
            rig.adjust(n,Q(),swing @ q if n=='finger2-1.L' else q)
    error=(u+hum @ ab+proximal @ (m-b)+distal @ (c-m)-goal).length
    rig.worst=max(error,rig.worst)
    if f in (11,15,20,25,29,36,39,43,47,52):
        print('S5 arm',int(f),'bend',round(degrees((-upper).angle(fore)),1),
              'shoulder',u,'elbow',v,'wrist',goal,'roll',round(degrees(roll),1),'miss mm',round(error*1000,3))
    return (hum @ rig.relative(up)).inverted() @ V((0,0,-1))

def lower_knife_elbow(rig):
    # A small swivel about shoulder to wrist lets the free elbow drop
    # and recede as her body bends. It preserves *both* the position
    # and orientation of the knife hand, even at the shutter samples.
    f=rig.frame
    up,lo,end='upperarm01.R','lowerarm01.R','wrist.R'
    a,b,c=map(rig.point,(up,lo,end))
    amount=B.at([(38,0.),(42,0.),(46,5.),(50,20.),(54,31.),
                 (57,32.),(59,32.)],f)[0]
    q=Q(c-a,rad(amount))
    def swing(v,w):
        return v.rotation_difference(q @ v).slerp(q,w)
    upper=swing(b-a,.42)
    lower=swing(c-b,.25)
    rig.adjust(up,Q(),upper)
    rig.adjust(lo,upper,lower)
    rig.adjust(end,lower,Q())
    return (upper @ rig.relative(up)).inverted() @ V((0,0,-1))

def drape(load,knife):
    hanging=bpy.data.objects.get('TEAL_Flutter_R')
    if hanging:
        for curve in craft.curves(hanging.data.shape_keys):
            name=curve.data_path.split('"')[1]
            if not name.startswith('Hang_'): continue
            axis='XYZ'.index(name[-1])
            for k in curve.keyframe_points:
                f=k.co.x
                if f in knife:
                    k.co.y+=(knife[f][axis]-k.co.y)*B.ease(f,42,54)
            curve.update()
    sleeve=bpy.data.objects.get('TEAL_Flutter_L')
    if not sleeve: return
    keys=sleeve.data.shape_keys
    for curve in craft.curves(keys):
        name=curve.data_path.split('"')[1]
        if name.startswith('Hang_'):
            j='XYZ'.index(name[-1])
            for k in curve.keyframe_points:
                f=k.co.x
                if f in load:
                    k.co.y=load[f][j]
            curve.update()
        if name=='Slide':
            for k in curve.keyframe_points:
                k.co.y*=1-.71*B.ease(k.co.x,6,18)*B.ease(k.co.x,56,43)
            curve.update()

    # Settle the free, piped edge onto the upper arm. The stitch and
    # binding paths share the displacement of the row they are sewn to.
    arm=sleeve.parent
    shoulder=arm.data.bones['upperarm01.L'].head_local
    ax=(arm.data.bones['lowerarm01.L'].head_local-shoulder).normalized()
    down=load[29]
    down=(down-ax*ax.dot(down)).normalized()
    front=down.cross(ax).normalized()
    key=sleeve.shape_key_add(name='S5_Settle',from_mix=False)
    bias=sleeve.shape_key_add(name='S5_Rim',from_mix=False)
    for i,v in enumerate(key.data):
        if i<1600: row,j=divmod(i,100)
        elif i<2000: continue
        else: row,j=14+(i-2000)//300,((i-2000)//3)%100
        u=row/15
        top=np.exp(-(min(j,100-j)/8.4)**2)
        peak=np.exp(-(min(abs(j-99),j+1)/3.2)**2)
        apron=np.exp(-((j-19)/12.2)**2)
        free=B.ease(u,.15,.77)
        ledge=np.exp(-((j-22)/5.2)**2)
        seam=np.exp(-((j-3.7)/1.4)**2)
        lift=np.exp(-((j-1.25)/1.55)**2)
        fall=down*(.008*top+.011*peak+.018*apron+.004*lift-.0035*seam+.005*ledge)
        v.co+=free*(fall-front*(.016*apron)+ax*(.013*apron-.006*top-.013*ledge)*u)
        bias.data[i].co-=down*(.010*seam*free*u)
    for f in range(4,57):
        key.value=B.ease(f,4,14)*B.ease(f,56,46)
        key.keyframe_insert('value',frame=f)
        bias.value=B.ease(f,42,47)*B.ease(f,53,49)
        bias.keyframe_insert('value',frame=f)
    B.linear(keys)

# Gaze is measured in the neck's rest frame. Swing the head from the neck
# vertebrae, following the eyes into the downward move after the blink.
HEAD = [(3,39,10.8,-2),(8,39,5.2,-1.6),(13,39,2.4,-1.9),
        (17,40.6,2.3,-1.1),(23,40.5,.2,-.4),(28,41.5,2.0,-1.0),
        (33,42.6,1.2,-1.3),(36,43.5,.4,-1.9),(39,43,-1.4,-1.1),
        (43,42.2,-1.6,.3),(46,42.4,-4.3,1.5),(48,42.4,-10.6,1.6),
        (51,40.3,-19.2,.6),(52,39.2,-21.8,.3),(53.6,36.1,-25.7,-.2),
        (55,31.6,-28.5,-.8),(57,25.2,-32.,-1),(58,23,-33.1,-1),
        (59,21.,-34.2,-.8)]
def aim(rig,fruit,breath):
    f=int(rig.frame)
    yaw,pitch,bank=B.at(HEAD,f)
    # Continue turning into the pick as the hand descends beside her.
    yaw+=B.at([(4,0),(15,2.8),(24,2.),(36,3.1),(43,3.2),
               (49,6.),(52,6.5),(54,5.7),(56,2.15),(58,0.)],f)[0]
    # Her eyes are still in frame at the end. Let the chin follow
    # the descending fruit without returning to the table eyeline.
    turn=B.ease(f,3,10)
    desired=(Q((0,0,1),rad(180+yaw+breath['yaw'][min(f,58)])) @
             Q((1,0,0),rad(-pitch-breath['pitch'][min(f,58)])) @ Q((0,1,0),rad(bank)))
    diff=desired @ rig.relative('head').inverted()
    base=Q()
    pivot=rig.point('neck01')
    offset=V()
    for bone,weight in [('neck01',.11),('neck02',.23),('neck03',.40),('head',1.)]:
        pos=rig.point(bone)
        offset+=base @ (pos-pivot)-(pos-pivot)
        q=Q().slerp(diff,turn*weight)
        if bone!='head':
            # Support the bow on a tall neck. Lift the base of the
            # skull on the last few degrees rather than folding the
            # cervical chain all the way forward with the chin.
            q=Q((1.,0.,0.),rad(8.8*B.ease(f,47,54))) @ q
        rig.adjust(bone,base,q)
        base,pivot=q,pos
    skull=base @ rig.relative('head')
    looking={}
    # Watch the shoulder of the fruit, a little above the turn of
    # the thumb, then the centre of the fruit as it comes down.
    target=fruit+V((0.,0.,B.at([(3,0.),(10,.019),(18,.021),(29,.022),
                              (36,.019),(43,.014),(48,.01),(52,-.004),(57,.014)],f)[0]))
    # Calibrate the projected line of sight once at the centre between
    # the eyes. Both eyes now share one point even at this short distance.
    yaw_bias,down_bias=B.at([(3,0,0),(9,-1.9,.8),(15,-2.4,.35),(22,-3.2,0.),
                            (29,-3.6,0.),(36,-3.35,0.),(43,-3.,0.),
                            (48,-1.,.6),(53,2.5,.25),(58,0,0)],f)
    def turn_sight(sight):
        rotated=Q((0,0,1),rad(-yaw_bias)) @ sight
        return Q(rotated.cross(V((0,0,1))),rad(-down_bias)) @ rotated
    mid=(rig.point('eye.R')+rig.point('eye.L'))*.5
    mid=pivot+offset+base @ (mid-pivot)
    correction=turn_sight(target-mid)-(target-mid)
    # Keep the mark within the skin. When she tips the fruit it crosses
    # the narrower shoulder at 55 mm above the calyx under the blink.
    radius=.0235-.0019*B.ease(f,40,43)*B.ease(f,44,43)
    correction*=min(1.,radius/max(1.e-7,correction.length))
    mark=target+correction
    for side,sign in [('Right',-1),('Left',1)]:
        eye='eye.'+side[0]
        pos=pivot+offset+base @ (rig.point(eye)-pivot)
        desired=(mark-pos).lerp(turn_sight(target-pos),B.ease(f,43,48)).normalized()
        fw=skull @ V((0,-1,0))
        gaze=fw.rotation_difference(desired)
        ocular=gaze @ skull @ rig.relative(eye).inverted()
        rig.adjust(eye,base,Q().slerp(ocular,B.ease(f,3,9)))
        vx,vy,vz=skull.inverted() @ desired
        x=degrees(atan2(vx,-vy))*sign
        y=degrees(asin(max(-1,min(1,vz))))
        for axis,angle in [('In',-x/40),('Out',x/40),('Up',y/30),('Down',-y/30)]:
            looking['eyeLook'+axis+side]=max(0.,min(1.,angle))
    return looking

def lip_seal():
    # The mouthClose unit pinches the centre first. Roll up just the
    # lower corners for the last millimetre, relaxing into the smile.
    ob=bpy.data.objects['TEAL_Lucia.body']
    keys=ob.data.shape_keys.key_blocks
    key=ob.shape_key_add(name='S5_Lip_contact',from_mix=False)
    xyz=np.empty((len(key.data),3),'f')
    close=np.empty_like(xyz)
    # Lucia's fitted face and hands live on the Basis. Starting from the
    # unposed mesh here would also erase fitted detail outside the lips.
    key.relative_key.data.foreach_get('co',xyz.ravel())
    keys['mouthClose'].data.foreach_get('co',close.ravel())
    x,y,z=xyz.T*1000
    dz=(close[:,2]-xyz[:,2])*1000.
    lower=np.clip((dz-5.)*.11,0,1)
    roll=lower*np.exp(-((abs(x)-18.)/6.0)**2-((z-1520.)/5.)**2-((y+147)/10.)**2)
    # At each corner the lips meet a little behind the main volume.
    corner=np.exp(-((abs(x)-22.4)/3.25)**2-((z-1521.)/3.3)**2-((y+143.6)/5.5)**2)
    bottom=np.clip((dz-6.)/5.,0,1)
    xyz[:,1]-=.00148*roll+.0003*corner*bottom
    xyz[:,2]+=.00148*roll+corner*(.00156*bottom-.00075*(1.-bottom))
    key.data.foreach_set('co',xyz.ravel())
    for f in range(3,59):
        key.value=B.ease(f,3,10)*B.ease(f,46.6,44)
        key.keyframe_insert('value',frame=f)
    B.linear(ob.data.shape_keys)

def smile_lift():
    # Lift the two corners and the tissue over the cheekbones together,
    # carrying the far corner round the cheek. The cheeks stay up
    # through the blink, even as the jaw begins to release.
    ob=bpy.data.objects['TEAL_Lucia.body']
    shape=ob.shape_key_add(name="S5_Exhale",from_mix=False)
    xyz=np.empty((len(shape.data),3),'f')
    shape.relative_key.data.foreach_get('co',xyz.ravel())
    x,y,z=xyz.T*1000
    turn=np.where(x<0,.855,1.17)
    a=abs(x)
    corner=turn*np.exp(-((a-25.)/10.)**2-((z-1520.)/10.)**2-((y+143)/14.)**2)
    # Arc through the midpoints of the lips into a softer commissure.
    # The far side is foreshortened and turns back into the cheek.
    bow=np.exp(-((x-18.)/9.9)**2-((z-1522.)/9.)**2-((y+148)/12.)**2)
    curve=np.exp(-((x+15.4)/8.17)**2-((z-1522.)/8.)**2-((y+150.)/11.)**2)
    cheek=turn*np.exp(-((a-35.)/16.)**2-((z-1543.)/16.)**2-((y+133)/19.)**2)
    fold=a-29.7+.395*(z-1522.)+.009*(z-1522.)**2
    smile_line=np.exp(-(fold/3.43)**2-((z-1531.)/14.)**2-((y+142)/14.)**2)
    # Let the upper lip roll up over the incisors. The lower pad
    # follows the jaw and keeps a rounded lower border at the centre.
    contact=np.empty_like(xyz)
    ob.data.shape_keys.key_blocks['mouthClose'].data.foreach_get('co',contact.ravel())
    dz=1000.*(contact[:,2]-xyz[:,2])
    mid=np.exp(-(x/6.4)**2-((z-1522.)/9.)**2)*np.clip((-y-139.)/8.,0,1)
    upper=mid*np.clip(-dz/4.,0,1)
    lower=mid*np.clip(dz/20.,0,1)
    xyz[:,0]+=.00061*corner*np.sign(x)
    xyz[:,1]+=.00067*corner-.00139*cheek+.00076*smile_line+.00021*upper
    xyz[:,2]+=.00342*corner+.00291*cheek+.00055*upper-.00036*lower+.0015*bow-.00162*curve
    # Allow the central pads to retain thickness as the corner
    # shortens into the fold. Both margins keep their line of contact.
    rim=np.exp(-((z-1528.2)/3.25)**2-(a/18.)**2-((y+155.)/10.)**2)
    under=np.exp(-((z-1514.)/3.9)**2-(a/17.)**2-((y+152.)/9.)**2)
    sidewall=np.exp(-((a-17.)/7.6)**2-((z-1521.)/6.3)**2-((y+148)/9.)**2)
    xyz[:,1]-=.00066*rim+.00037*under+.00064*sidewall
    # Keep a soft margin in the corner of the lip beneath the
    # malar pad, with a small roll following the smile crease.
    raised=np.exp(-((a-20.)/7.2)**2-((z-1524.9)/3.55)**2-((y+145.)/11.)**2)
    xyz[:,2]+=.00058*raised
    xyz[:,1]-=.00042*raised
    # The far corner wraps towards the cheek. Keep its upper
    # border raised over the curved spring of the teeth.
    far=np.exp(-((x-22.)/11.5)**2-((z-1524.)/9.4)**2-((y+145.)/16.)**2)
    centre=np.exp(-(x/14.)**2-((z-1522.)/10.)**2-((y+153.)/14.)**2)
    xyz[:,0]+=.00032*far
    xyz[:,1]-=.00025*far
    xyz[:,2]+=.00101*far-.0004*centre
    xyz[:,2]+=.00112*rim-.00071*under
    shape.data.foreach_set('co',xyz.ravel())
    for f in range(31,60):
        shape.value=B.at([(31,0.),(32,.074),(35,.765),(38,.975),(43,.953),
                          (47,.96),(50,1.),(53,.96),(58,.80)],f)[0]
        shape.keyframe_insert('value',frame=f)
    # As her chin dips she draws her lower lip up over the lower
    # incisors. The outside of the lip rolls forward as it rises.
    cover=ob.shape_key_add(name='S5_Lower_roll',from_mix=False)
    rest=np.empty_like(xyz)
    cover.relative_key.data.foreach_get('co',rest.ravel())
    roll=(np.exp(-((z-1518.)/6.7)**2-((y+151.)/9.3)**2)
          *np.exp(-((x-4.)/15.)**2)*np.clip(dz/18.,0,1))
    rest[:,1]-=.00061*roll
    rest[:,2]+=.00154*roll
    cover.data.foreach_set('co',rest.ravel())
    for f in range(46,60):
        cover.value=B.at([(46,0.),(49,.30),(52,.89),(54,.97),(58,.81)],f)[0]
        cover.keyframe_insert('value',frame=f)
    B.linear(ob.data.shape_keys)

def follow_lid():
    # Follow the high, inward turn of her nearer eye with the curved
    # upper margin. The far lid lifts towards the temple instead. Let the
    # squint take up a little of the exposed white at the outer corner.
    # Keep the lash roots and wet edge on the moving lids.
    lift=[(3,0.),(9,.27),(15,.31),(21,.26),(29,.24),(36,.20),(40,0.)]
    def smooth(t):
        t=np.clip(t,0.,1.)
        return t*t*(3.-2.*t)
    for part in ('body','lashes'):
        ob=bpy.data.objects['TEAL_Lucia.'+part]
        keys=ob.data.shape_keys
        key=ob.shape_key_add(name='S5_Follow',from_mix=False)
        def pts(b):
            xyz=np.empty((len(b.data),3),'f')
            b.data.foreach_get('co',xyz.ravel())
            return xyz
        xyz=pts(key.relative_key)
        def shift(name,side='Right'):
            return pts(keys.key_blocks[name+side])-xyz
        x,y,z=(xyz*1000).T[:,:,None]
        inner=np.exp(-((x+25.)/10.5)**2)
        outer=smooth((-x-26.)/13.)
        d=shift('eyeWide')*(.60*inner+.014)
        d+=shift('eyeBlink')*.09*outer
        d+=shift('eyeSquint')*(.19*outer+.054*inner)
        edge=np.exp(-((x+43.1)/9.8)**2-((z-1579.3)/5.6)**2-((y+134.2)/10.)**2)
        d+=edge*np.array([.00176,-.00091,-.00064])
        d+=shift('eyeWide','Left')*.154*smooth((x-23.)/15.)
        d+=shift('eyeSquint','Left')*.144*smooth((43.-x)/15.)
        key.data.foreach_set('co',(xyz+d).ravel())
        for f in range(3,41):
            key.value=B.at(lift,f)[0]
            key.keyframe_insert('value',frame=f)
        B.linear(keys)

def expression(gaze):
    smile_lift()
    # Share each pulse across all its surfaces. The smile anticipates
    # release, then opens as the eyes return to the fruit.
    for part in ('body','lashes','teeth','tongue'):
        keys=bpy.data.objects['TEAL_Lucia.'+part].data.shape_keys
        for curve in craft.curves(keys):
            name=curve.data_path.split('"')[1]
            right=name.endswith('Right')
            for point in curve.keyframe_points:
                f,old=point.co
                if f not in gaze: continue
                w=B.ease(f,3,10)
                smile=B.at([(31,0.),(32,.037),(34,.203),(35,.353),
                            (38,.433),(43,.432),(46,.53),(49,.63),
                            (53,.66),(58,.58)],f)[0]
                parting=B.ease(f,44,47.75)*(1.-.084*B.ease(f,53,58))
                recover=B.ease(f,49,53)
                bow=B.ease(f,49,56)
                settle=B.ease(f,11,27)*B.ease(f,41,35)
                blink=B.ease(f,40,41.86)-B.ease(f,44,46.)
                if name.startswith('eyeBlink'):
                    keys.key_blocks[name].slider_max=1.04
                    v=blink*(1.028 if not right else 1.)
                elif name.startswith('eyeLook'):
                    v=gaze[f][name]*(1.-blink)
                elif name.startswith('eyeWide'): v=.112*bow
                elif name.startswith('eyeSquint'): v=.109+.070*settle+.32*smile*(1.-blink)
                elif name.startswith('mouthSmile'): v=(1.02 if right else 1.055)*smile
                elif name.startswith('mouthDimple'): v=(.288 if right else .25-.135*bow)*smile
                elif name.startswith('mouthClose'): v=(.077+.02*smile)*(1.-parting)
                elif name.startswith('mouthPress'): v=(.211+.025*settle-.21*smile)*(1.-parting)
                elif name.startswith('mouthUpperUp'): v=(.327+.218*recover+.126*bow)*parting
                elif name.startswith('mouthLowerDown'): v=(.021-.013*recover)*parting
                elif name.startswith('jawOpen'): v=(.084-.017*recover+.038*bow)*parting
                elif name.startswith('cheekSquint'): v=.055+.028*settle+(.705-.146*bow)*smile+.035*blink
                elif name.startswith('browDown'): v=.033+.046*settle-.032*smile
                elif name.startswith('browInnerUp'): v=.134-.061*settle+.022*smile
                elif name.startswith('browOuterUp'): v=.087-.056*settle-.058*smile
                elif name.startswith('noseSneer'): v=.034*settle
                else: continue
                point.co.y=old+(v-old)*w
            curve.update()
    lip_seal()
    follow_lid()

def perform(actor,samples):
    rig=Pose(actor)
    load,gaze,knife={},{},{}
    hold=Hold(rig,samples)
    breath=tremble.channels(58,seed=352,preset='handheld',substeps=1)
    for f,(dz,pear) in samples.items():
        rig.sample(f)
        load[f]=arm(rig,dz,pear,hold)
        if f>=42:
            knife[f]=lower_knife_elbow(rig)
        hold.cup(rig)
        if 3<=f and f==int(f):
            gaze[f]=aim(rig,pear @ MIDDLE+approach(f,pear),breath)
    rig.write()
    print('S5 largest rigid grip shift from target, mm',rig.worst*1000)
    drape(load,knife)
    expression(gaze)

def apply(scene):
    background()
    samples=draw()
    actor=bpy.data.objects.get('TEAL_Lucia')
    if actor and samples:
        perform(actor,samples)
        pressure()
    camera(scene)

# Same pad and web seating as the adjoining shot, throughout the pick.
def seat_pad_faces(press):
    """Check the centres of the polygons as well as their vertices.

    Between two vertices seated on the new, rounder neck, a broad face
    in the thumb web could still cross the peel. Re-evaluate the same
    displacement on the projected faces. Blender averages the result
    back over incident faces, so each corner shares the correction.
    """
    tree=press.node_group
    make=tree.nodes.new
    link=tree.links.new
    proj=next(n for n in tree.nodes if n.type=='SET_POSITION')
    out=next(n for n in tree.nodes if n.type=='GROUP_OUTPUT')
    delta=proj.inputs['Offset'].links[0].from_socket
    selection=proj.inputs['Selection'].links[0].from_socket
    near=make('GeometryNodeSwitch')
    near.input_type='VECTOR'
    near.location=(930,180)
    link(selection,near.inputs[0])
    link(delta,near.inputs['True'])
    sample=make('GeometryNodeFieldOnDomain')
    sample.data_type='FLOAT_VECTOR'
    sample.domain='FACE'
    sample.location=(1160,180)
    link(near.outputs[0],sample.inputs[0])
    scale=make('ShaderNodeVectorMath')
    scale.operation='SCALE'
    scale.location=(1360,180)
    link(sample.outputs[0],scale.inputs[0])
    scale.inputs['Scale'].default_value=2.55
    reseat=make('GeometryNodeSetPosition')
    reseat.location=(1560,630)
    reseat.label='Round the pad between contact points'
    link(proj.outputs[0],reseat.inputs['Geometry'])
    link(selection,reseat.inputs['Selection'])
    link(scale.outputs[0],reseat.inputs['Offset'])
    out.location=(1790,630)
    link(reseat.outputs[0],out.inputs[0])


def pressure():
    skin=bpy.data.objects['TEAL_Lucia.body']
    press = skin.modifiers.get('SET_pad_contact_FRUIT_Cheek_A')
    if press:
        # The widened neck beds deeper into the thumb web between samples.
        # Include that patch in the existing projection to the actual skin.
        for node in press.node_group.nodes:
            if node.type != 'MATH':
                continue
            if node.operation == 'LESS_THAN' and abs(node.inputs[1].default_value-.005)<1e-7:
                node.inputs[1].default_value = .0086
            elif node.operation == 'GREATER_THAN':
                node.inputs[1].default_value = 0.
        seat_pad_faces(press)
