"""Load, roll and recover. Install before building any of the linked hardware."""
import math
from math import radians, sin, cos
from mathutils import Vector as V


def install(B):
    T, smooth, ramp, mix = B.T, B.smooth, B.ramp, B.mix
    oldfoot, oldplace, oldhead = B.foot, B.place, B.head
    on, off = T(106), T(269)
    steps = {k: [r for r in rows if 60 <= r[0] <= 265] for k, rows in B.STEPS.items()}

    # The two changes of base include short intervals with no support.
    B.HOPS[B.RED] = ((199,205),)+B.HOPS[B.RED]
    B.HOPS[B.TEAL] = ((180,187),(224,229))+B.HOPS[B.TEAL][1:]

    def roll(actor,x,y,yaw,alpha):
        """Return the sole centre when the *tread* is planted.
        Support profile in the sagittal plane measured on the two meshes.
        The end of the teal tread is radiused. Roll along it as load shifts.
        """
        a = radians(alpha)
        s,c = sin(a),cos(a)
        if actor == B.RED:
            u = .1538 if alpha >= 0 else -.155
            h = max(u*s, .15545*s-.00067*c)
        elif alpha >= 0:
            u = .132
            h = max(.12355*s,.13021*s-.00201*c,.13219*s-.00288*c,
                    .13457*s-.00410*c,.1412*s-.00817*c)
        else:
            u = -.133
            h = max(-.13148*s,-.13236*s-.00011*c,-.13782*s-.00184*c)
        return V((x,y,h)) + B.rot(yaw) @ (B.X*(u*(1-c)))

    def shoe(actor,side,t):
        if not on<t<off:
            return oldfoot(actor,side,t)
        rows = steps[actor,side]
        _,last,x,y,yaw,_ = rows[0]
        for a,b,xx,yy,rr,lift in rows[1:]:
            if t >= T(b):
                x,y,yaw,last = xx,yy,rr,b
                continue
            on_toe = actor == B.TEAL and side == 'R' and b == 251
            if t < T(a):
                break
            u = (t-T(a))/(T(b)-T(a))
            w = smooth(u)
            # Travel between the last loaded toe and the next loaded heel.
            # The last recovery of TEAL's back shoe ends on the toe.
            angle = 25 if on_toe else -18
            p0 = roll(actor,x,y,yaw,38)
            p1 = roll(actor,xx,yy,rr,angle)
            pt = p0.lerp(p1,w)
            pt.z += lift*4*u*(1-u)
            tilt = mix(38,angle,smooth((u-.04)/.87))
            return pt, B.rot(mix(yaw,rr,w),tilt)
        else:
            a = 288
        heel = -18*(1-ramp(t,T(last),T(last)+.10))
        toe = 38*ramp(t,max(T(last)+.10,T(a)-.17),T(a))
        tilt = heel + toe
        if actor==B.TEAL and side=='R' and last==251:
            tilt=25.
        return roll(actor,x,y,yaw,tilt), B.rot(yaw,tilt)

    def suspended(actor,side,t):
        for a,b,*_ in steps[actor,side][1:]:
            if T(a)<t<T(b):
                return ramp(t,T(a),T(a)+.09)*(1-ramp(t,T(b)-.09,T(b)))
        return 0.

    def carriage(actor,t):
        if not on<t<off:
            return oldplace(actor,t)
        x,y,z,yaw,turn,pitch,bank,sink = B.track(B.ROOTS[actor],t)
        for start,finish,after,dv in B._transitions(actor):
            if start<t<finish:
                u=(t-start)/(finish-start)
                k=u*(1-u)*(finish-start)*((1-u) if after else -u)
                x,y,z=V((x,y,z))+dv*k
        for a,b in B.HOPS[actor]:
            if T(a)<=t<=T(b):
                u=(t-T(a))/(T(b)-T(a))
                pa,pb=[B.track(B.ROOTS[actor],T(f)) for f in (a,b)]
                x,y,z=(mix(i,j,u) for i,j in zip(pa[:3],pb[:3]))
                z=B.jump_z(t,a,b,z)
        drop = (suspended(actor,'R',t)-suspended(actor,'L',t))*(4 if actor==B.RED else 3)
        qp=B.rot(yaw,.45*pitch,.45*bank+drop)
        q=B.rot(turn,pitch,bank)
        feet={s:shoe(actor,s,t) for s in 'RL'}
        p=V((x,y,z))
        c=p+qp@(B.Z*.098)+q@(B.Z*(B.CHEST_Z[actor]-.098-sink))
        return p,qp,c,q,feet

    def gaze(actor,t,c,q):
        if not on<t<off:
            return oldhead(actor,t,c,q)
        yaw,angle,bank=B.track(B.LOOK[actor],t)
        incline=B.track(B.ROOTS[actor],t)[5]
        extra=20*ramp(incline,10,19)
        neck=c+q@V(B.NECK[actor])
        # Hinge and head share a trunnion. Counter-pitch the head as the
        # post swings ahead of the torso, keeping the same line of sight.
        nq=q@B.rot(yaw,extra)
        hq=nq@B.rot(0,angle-extra,bank)
        pivot=neck+nq@(V(B.HEAD[actor])-V(B.NECK[actor])+V(B.HEAD_PIVOT))
        return (neck,nq),(pivot-hq@V(B.HEAD_PIVOT),hq)

    B.foot, B.place, B.head = shoe, carriage, gaze

def regulate(B):
    """Run the solved arcs against the flight clock. Keep launch
    energy through the turn of the skirt before easing into the last lift.
    The speed changes within an arc integrate to zero at its end mark."""
    def flight(i,t):
        dt = t-B.CONTACT_TIMES[i]
        elapsed = dt*B.CLOCK[i]
        rate = B.CLOCK[i]
        # Extra draw off the strings at the serve, push and lift.
        # No residual velocity change at the next mark.
        if i==0 and 0<=dt<30/B.FPS:
            u=dt*B.FPS/30
            elapsed+=.226*dt*(1-u)**3
            rate+=.226*(1-u)**2*(1-4*u)
        if i==3:
            tail,burst,tau = 8,.08,.25
            u=dt*B.FPS
            if 0<=u<tail:
                q=1.-u/tail
                e=math.exp(-u/tau)
                elapsed+=burst*(1-e)*q**3 / B.FPS
                rate+=burst*q*q*(e*q/tau-3*(1-e)/tail)
        if i==4 and dt>=0:
            # Accelerate off the strings, decelerate through the turn.
            # The cork needs to stay clear as the racket rises behind it.
            tail,burst,tau=12,.58,.822
            u=dt*B.FPS
            e=math.exp(-u/tau)
            elapsed+=burst*(1-e-u/tail)/B.FPS
            rate+=burst*(e/tau-1/tail)
        p,v=B._ARCS[i](elapsed)
        return p,v*rate
    B.flight=flight

def sightlines(B):
    """Align the look marks with the new trajectories and moving neck pivot.
    Use the poses either side of every mark to ease across fast reversals."""
    from math import atan2, hypot, asin, degrees
    for actor in B.ACTORS:
        target = {}
        rod = V(B.HEAD[actor])-V(B.NECK[actor])+V(B.HEAD_PIVOT)
        for k in range(212,540):
            t=B.T(.5*k)
            _,_,c,q,_=B.place(actor,t)
            incline=B.track(B.ROOTS[actor],t)[5]
            extra=20*B.ramp(incline,10,19)
            pt=B.shuttle(t)[0]
            v=q.inverted()@(pt-c)-V(B.NECK[actor])
            r=B.rot(0,extra)@rod
            dx,dz=hypot(v.x,v.y)-r.x,v.z-r.z
            yaw=degrees(atan2(v.y,v.x))
            angle=degrees(asin(.055/hypot(dx,dz))-atan2(dz,dx))
            target[k]=(yaw,angle)
        rows=[]
        for k in range(218,535):
            t=B.T(.5*k)
            authored=B.track(B.LOOK[actor],t)
            weights=(1,5,12,20,24,20,12,5,1)
            if actor==B.TEAL:
                # Keep the lens on the drop almost to contact, then
                # come up with the serve. Narrow the look-ahead briefly.
                w=B.ramp(t,B.T(143),B.T(148))*(1.-B.ramp(t,B.T(150),B.T(155)))
                weights=tuple(B.mix(a,b,w) for a,b in zip(weights,(0,2,8,20,30,20,8,2,0)))
            def follow(d):
                smooth=sum(w*target[k+j-4][d] for j,w in enumerate(weights))/sum(weights)
                return B.mix(authored[d],smooth,.81)
            rows.append((.5*k,follow(0),follow(1),authored[2]))
        B.LOOK[actor]=tuple(row for row in B.LOOK[actor] if row[0]<109)+tuple(rows)+tuple(row for row in B.LOOK[actor] if row[0]>267)
