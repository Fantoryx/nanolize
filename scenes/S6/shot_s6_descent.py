"""The last part of the shared descent, in metres, local frames.
Keep the existing palm-to-fruit transforms and the split forearm twist.
"""
import math
import bpy
import craft
from mathutils import Vector as V, Quaternion as Q, Matrix as M
import base as B


# Difference from the original height, including S5's last frame.
# 10 and 12 are between the marks, settling onto the board at 13.
DROP = (.125, .128, .125, .117, .106, .093, .079, .064, .049,
        .030, .016, .006, .0015, 0.)


def shift(f):
    i = min(12,max(0,int(f)))
    return -((1.-(f-i))*DROP[i] + (f-i)*DROP[i+1]) if f<=13 else 0.


def channels(actor):
    return {(c.data_path,c.array_index):c for c in craft.curves(actor)}


class Skeleton:
    """Read a pose without evaluating unrelated characters or foliage.
    Each adjustment describes a rotation in world space at a joint.
    """
    def __init__(self,actor):
        self.actor = actor
        curves = channels(actor)
        self.chain = {}
        self.save = {}
        for leaf in ('wrist.R','wrist.L','eye.R','eye.L'):
            end = actor.pose.bones[leaf]
            for b in list(reversed(end.parent_recursive))+[end]+list(end.children_recursive):
                if b.name in self.chain:
                    continue
                p = b.parent
                basis = b.bone.matrix_local.copy()
                if p:
                    basis = p.bone.matrix_local.inverted() @ basis
                def curves_for(path,size):
                    return [curves.get((b.path_from_id(path),i)) for i in range(size)]
                self.chain[b.name] = (p.name if p else None,basis,curves_for('location',3),
                                      curves_for('rotation_quaternion',4))

    def sample(self,f):
        self.frame=f
        self.local={}
        self.world={None:self.actor.matrix_world.copy()}
        for n,(p,basis,loc,rot) in self.chain.items():
            x = V(tuple(c.evaluate(f) for c in loc)) if loc[0] else V()
            q = Q(tuple(c.evaluate(f) for c in rot)).normalized() if rot[0] else Q()
            self.local[n]=q
            self.world[n] = self.world[p] @ basis @ M.LocRotScale(x,q,None)

    def adjust(self,n,above,delta):
        r = self.world[n].to_quaternion()
        self.key(n,self.local[n] @ r.inverted() @ above.inverted() @ delta @ r)

    def key(self,n,q):
        row = self.save.setdefault(n,[])
        if q.dot(row[-1][1] if row else self.local[n]) < 0:
            q = -q
        row.append((self.frame,q.normalized()))

    def commit(self):
        for n,row in self.save.items():
            for j,c in enumerate(self.chain[n][-1]):
                if c is None: continue
                stop=row[-1][0]
                # Retain the outgoing tangent at the edge of the shot edit.
                k=next(k for k in c.keyframe_points if k.co.x==stop)
                k.handle_right_type='FREE'
                for f,q in row:
                    if f==stop: continue
                    k=c.keyframe_points.insert(f,q[j],options={'FAST'})
                    k.interpolation='LINEAR'
                c.update()
        self.actor.update_tag()


def solve(rig, side, goal, hand, pole=None, blend=0.):
    """Intersect shoulder and wrist spheres. Open the collar if a reach
    would straighten the arm, keep the elbow on the outside of the turn.
    """
    sh,up,lo,mid,end = (n+'.'+side for n in
         ('clavicle','upperarm01','lowerarm01','lowerarm02','wrist'))
    clav,a,b,m,c = [rig.world[n].translation for n in (sh,up,lo,mid,end)]
    ab,bc=b-a,c-b
    roll = Q()
    if side=='L':
        follow = B.at([(0,0.),(2,.22),(5,.84),(7,1.),(9,.67),(11,.31),(13,0.)],rig.frame)[0]
        roll = Q((0,0,1),math.radians(-5.*follow)) @ Q((0,1,0),math.radians(-4.5*follow))
    u = clav+roll @ (a-clav)
    reach = ab.length+bc.length-.002
    if (goal-u).length>reach:
        h=goal-clav
        r=u-clav
        q=r.rotation_difference(h)
        cos_limit=(r.length_squared+h.length_squared-reach**2)/(2.*h.length*r.length)
        limit=math.acos(max(-1.,min(1.,cos_limit)))
        roll=Q(q.axis,max(0.,q.angle-limit)) @ roll
        u=clav+roll @ (a-clav)
    line=goal-u
    d=line.length
    axis=line.normalized()
    along=(ab.length_squared-bc.length_squared+d*d)/(2*d)
    radius=math.sqrt(max(0.,ab.length_squared-along*along))
    def perp(v):
        return (v-axis*axis.dot(v)).normalized()
    outward=perp(ab)
    if pole is not None:
        outward=outward.lerp(perp(pole-u),blend).normalized()
    v=u+axis*along+outward*radius
    upper,fore=v-u,goal-v
    normal=ab.cross(bc).normalized()
    new=upper.cross(fore).normalized()
    def turn(orig,vec,amount):
        arc=orig.rotation_difference(vec)
        twist=(arc @ normal).rotation_difference(new)
        return Q().slerp(twist,amount) @ arc
    hum=turn(ab,upper,.50)
    ulna=turn(bc,fore,.32)
    rig.adjust(sh,Q(),roll)
    rig.adjust(up,roll,hum)
    # Distribute pronation over the two anatomical pivots, not at the wrist.
    rem=hand @ ulna.inverted()
    if rem.w<0: rem.negate()
    twist=2*math.atan2(V((rem.x,rem.y,rem.z)).dot(fore.normalized()),rem.w)
    proximal=ulna @ Q(m-b,.44*twist)
    distal=ulna @ Q(c-m,.90*twist)
    rig.adjust(lo,hum,proximal)
    rig.adjust(mid,proximal,distal)
    rig.adjust(end,distal,hand)
    error=(u+hum@ab+proximal@(m-b)+distal@(c-m)-goal).length
    if rig.frame in (0,1,4,7,10,13,15,18,21,24):
        print('S6 elbow',side,rig.frame,tuple(round(x,3) for x in v),
              'bend',round(math.degrees((-upper).angle(fore)),1),'gap',round(error*1000,4))
    gravity=(hum @ rig.world[up].to_quaternion() @ rig.actor.data.bones[up].matrix_local.to_quaternion().inverted()).inverted() @ V((0,0,-1))
    return error,gravity


def cloth(side,loads):
    sleeve=bpy.data.objects.get('TEAL_Flutter_'+side)
    if not sleeve or not sleeve.data.shape_keys: return
    for c in craft.curves(sleeve.data.shape_keys):
        name=c.data_path.split('"')[1]
        if name.startswith('Hang_'):
            axis='XYZ'.index(name[-1])
            for k in c.keyframe_points:
                if k.co.x in loads:
                    k.co.y=loads[k.co.x][axis]
            c.update()


def lower_knife(rig,knife):
    # Centre of the walnut, downward pitch and yaw while the other hand
    # brings the fruit in. The knife rejoins its original stroke at 22.
    marks=[(0,-1.674,-2.115,1.042,-31,46,-39),
           (3,-1.690,-2.079,1.017,-29,46,-38),
           (7,-1.702,-2.042,1.007,-26,46,-37),
           (11,-1.712,-2.014,1.014,-19,53,-32),
           (14,-1.723,-1.990,1.042,-11,61,-20),
           (17,-1.739,-1.939,1.073,-10,55,-9),
           (19,-1.759,-1.901,1.078,-10,46,-5),
           (21,-1.795,-1.873,1.069,-10,40,-1),
           (22,-1.813,-1.868,1.064,-10.5,41,0)]
    mats=[]
    for f in range(28):
        x,y,z,pitch,yaw,bank=B.at(marks,f)
        m=B.tr((x,y,z))@B.rot('Z',yaw)@B.rot('X',pitch)@B.rot('Y',bank)@B.tr(-V(B.KNIFE_HANDLE))
        mats.append(m.lerp(B.knife(B.gf(f)),B.ease(f,21,22)))
    # Use her closed grip from the start of the first stroke, in shaft
    # coordinates. Don't turn an open palm over the descending handle.
    rig.sample(27)
    name='wrist.R'
    fit=mats[27].inverted() @ rig.world[name]
    fingers={n:q for n,q in rig.local.items() if n.endswith('.R') and
             n.startswith(('finger','metacarpal')) and rig.chain[n][-1][0]}
    load={}
    largest=0.
    for tick in range(109):
        f=tick/4.
        rig.sample(f)
        i=min(26,int(f))
        handle=mats[i].lerp(mats[i+1],f-i)
        orig=rig.world[name]
        w=B.ease(f,24.,27.)
        # A little roll of the hilt under her thumb when she turns it edge down.
        twist=B.at([(10,0.),(15,2.),(19,15.),(22,18.),(25,7.),(27,0.)],f)[0]
        seat=B.tr(B.KNIFE_HANDLE) @ B.rot('Y',twist) @ B.tr(-V(B.KNIFE_HANDLE))
        wrist=(handle @ seat @ fit).lerp(orig,w)
        delta=wrist.to_quaternion() @ orig.to_quaternion().inverted()
        pole=V(B.at([(0,-1.601,-2.394,1.158),(7,-1.634,-2.33,1.104),
                     (12,-1.608,-2.242,1.109),(15,-1.548,-2.146,1.17),
                     (19,-1.566,-2.052,1.258),
                     (25,-1.668,-2.102,1.16)],f))
        error,load[f]=solve(rig,'R',wrist.translation,delta,pole,B.ease(f,22,16))
        largest=max(largest,error)
        for n,q in fingers.items():
            rig.key(n,q.slerp(rig.local[n],w))
    print('S6 knife wrist maximum error mm',round(largest*1000,5))
    # The same trajectory drives the invisible oval that seats each pad
    # against the handle in TEAL's pressure modifier.
    for obj in (knife,bpy.data.objects.get('TEAL_Grip_gauge')):
        if not obj: continue
        curves=channels(obj)
        for f,m in enumerate(mats[:22]):
            q=m.to_quaternion()
            if q.dot(Q(tuple(curves['rotation_quaternion',i].evaluate(f) for i in range(4))))<0:
                q.negate()
            for path,values in [('location',m.translation), ('rotation_quaternion',q)]:
                for j,x in enumerate(values):
                    curves[path,j].keyframe_points[f].co.y=x
        for c in curves.values(): c.update()
        obj.update_tag()
    cloth('R',load)


def apply():
    actor = bpy.data.objects.get('TEAL_Lucia')
    for name in ('Core_C','Cheek_A','Cheek_B'):
        obj = bpy.data.objects.get('FRUIT_Motion_'+name)
        if obj:
            curve = channels(obj)['location',2]
            for k in curve.keyframe_points:
                if 0 <= k.co.x < 13:
                    k.co.y+=shift(k.co.x)
            curve.update()
            obj.update_tag()
    if actor is None or actor.type!='ARMATURE': return
    rig=Skeleton(actor)
    largest=0.
    load={}
    for tick in range(53):
        f=tick/4
        rig.sample(f)
        goal=rig.world['wrist.L'].translation+V((0,0,shift(f)))
        pole=V((-2.232,-2.254,1.081))
        error,load[f]=solve(rig,'L',goal,Q(),pole,.42*B.ease(f,8,1))
        largest=max(largest,error)
    print('S6 descent maximum wrist error mm',round(largest*1000,5))
    knife=bpy.data.objects.get('FRUIT_Knife')
    if knife:
        lower_knife(rig,knife)
    nod(rig)
    rig.commit()
    cloth('L',load)


def nod(rig):
    """Continue looking down into the hand. Divide the turn over the
    vertebrae. Aim both eyes at one spot on the descending shoulder."""
    for f in range(13):
        rig.sample(f)
        yaw,pitch,roll=B.at([(0,23.,33.5,1.4),(2,24.,36.,2.1),(5,24.,39.,2.4),
                             (9,19.,42.,1.9),(12,15.,39.,1.)],f)
        amount=B.ease(f,12,5)
        def axis(n):
            return rig.world[n].to_quaternion() @ rig.actor.data.bones[n].matrix_local.to_quaternion().inverted()
        skull=axis('head')
        turn=Q((0,0,1),math.radians(180+yaw)) @ Q((1,0,0),math.radians(pitch)) @ Q((0,1,0),math.radians(roll))
        delta=turn @ skull.inverted()
        q=Q()
        base=rig.world['neck01'].translation
        above=base.copy()
        for n,w,arch in (('neck01',.095,.84),('neck02',.17,1.),('neck03',.31,.82),('head',1.,0.)):
            here=rig.world[n].translation
            base+=q @ (here-above)
            above=here
            # Lift from the nape as she watches the pear under her brows.
            change=Q((1.,.42,0.),math.radians(10.5)*arch*amount) @ Q().slerp(delta,w*amount)
            rig.adjust(n,q,change)
            q=change
        target=B.pear(B.gf(f)) @ V((0,0,.073))+V((0,0,shift(f)))
        for side in 'LR':
            n='eye.'+side
            eye=base+q @ (rig.world[n].translation-above)
            sight=target-eye
            follow=(axis(n)@V((0,-1,0))).rotation_difference(sight)
            rig.adjust(n,q,Q().slerp(follow,amount))
    # Relax the lids from the extreme downward glance as the chin follows.
    for part in ('body','lashes','teeth','tongue'):
        ob=bpy.data.objects.get('TEAL_Lucia.'+part)
        if ob is None or not ob.data.shape_keys: continue
        for c in craft.curves(ob.data.shape_keys):
            n=c.data_path.split('"')[1]
            for k in c.keyframe_points:
                f=k.co.x
                if f>12: break
                w=B.ease(f,12,5)
                if n.startswith('eyeLookDown'): v=B.at([(0,.52),(2,.55),(5,.61),(8,.70)],f)[0]
                elif n.startswith('eyeSquint'): v=.113
                elif n.startswith('eyeLookIn'): v=.08 if n.endswith('Right') else .005
                elif n.startswith('eyeLookOut'): v=.095 if n.endswith('Left') else .0
                elif n.startswith('mouthUpperUp'): v=.222+.014*n.endswith('Right')
                elif n.startswith('mouthLowerDown'): v=.014
                elif n.startswith('jawOpen'): v=.041
                elif n.startswith('mouthSmile'): v=.552+.027*n.endswith('Left')
                elif n.startswith('cheekSquint'): v=.337
                else: continue
                k.co.y += w*(v-k.co.y)
            c.update()
