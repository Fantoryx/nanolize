"""Soft pads on hard objects, baked as rest-space blend shapes.

Build-time skinning in the vessel and board frames lets the soft part of
the hand give under load without moving the nail, joint or wrist target.
"""
import numpy as np
from math import radians as rad
from mathutils import Matrix,Quaternion,Vector,Euler
import humankit as hk
import base as B
import region_check_act as act

def smooth(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)

def reference(a,b,S,x):
    rig=hk._rig(a)
    hand=rig.hand[S]
    groups=rig.fingers[S]
    P=hk._Pose(rig)
    hk._apply_fingers(P,S,act.digits(x))
    palm=Matrix([hand['f0'],hand['a0']*(1 if S=='L' else -1),hand['pn0']])
    meta=['metacarpal%d.'%j+S for j in range(1,5)]
    if len(x)>27:
        for j,name in enumerate(meta):
            R=rig.rest3[name].transposed()@palm.transposed()
            P.q[name]=Quaternion(R@act.Y,rad(x[27+2*j]))@Quaternion(R@act.Z,rad(x[28+2*j]))
    P._m.clear()
    bones=[n for k in ('thumb','index','middle','ring','pinky') for n in groups[k]]+meta
    bones.append('wrist.'+S)
    groups=hk._vgroups(b,bones)
    weights=np.stack([groups[n] for n in bones],axis=1)
    mask=np.nonzero(weights.sum(1)>.52)[0]
    w=weights[mask]
    w=w/w.sum(1)[:,None]
    co=hk._np_co(b.data)[mask]
    # Blend normalized dual quaternions. Evaluate in millimetres.
    qs=[];duals=[]
    for n in bones:
        m=P.mat(n)@rig.rest[n].inverted()
        q=m.to_quaternion()
        if q.w<0:q.negate()
        qs.append(q[:])
        duals.append((Quaternion((0,*m.translation))@q)[:])
    q=w@np.array(qs)
    norm=np.linalg.norm(q,axis=1)[:,None]
    q=q/norm
    d=w@np.array(duals)/norm
    def rot(v,inverse=False):
        xyz=-q[:,1:] if inverse else q[:,1:]
        t=2*np.cross(xyz,v)
        return v+q[:,0:1]*t+np.cross(xyz,t)
    shift=d[:,1:]*q[:,0:1]-q[:,1:]*d[:,0:1]+np.cross(q[:,1:],d[:,1:])
    mat=np.array(Euler(tuple(map(rad,x[3:6]))).to_matrix()@palm)
    scale=act.HAND_SCALE*1000
    pos=(rot(co)+shift-np.array(hand['W0']))@mat.T*scale+np.array(x[:3])
    def inverse(delta):return rot(delta@mat/scale,True)
    return mask,pos,inverse,w

def pads(a,b,side):
    glass=side=='R'
    params=act.GLASS if glass else act.BOARD
    ids,v,inverse,w=reference(a,b,side,params)
    x,y,z=v.T
    if glass:
        # Twelve facets fade to a round lip. A shallow pressure gradient
        # in the thenar eminence, much less give at each fingertip.
        radius=np.interp(-y,[-55,-47,-44,-30,-10,10,24,35,55],[29,30.4,31.,32.1,33.6,33.9,34.5,35,35])
        r=np.hypot(x,z)
        amount=np.maximum(0,radius-r+.09)*smooth((56-abs(y))/4)
        amount*=.32+.68*smooth((w[:,15:].sum(1)-.15)/.5)
        # A little extra space for the rounds of the glass between facets.
        amount+=.55*smooth((38-r)/3)*smooth((w[:,15:].sum(1)-.08)/.55)
        # Let the rounded pads settle onto their facets, each with a
        # different patch size. The hard stop is on the limit surface.
        load=np.array([.85,1.02,1.22,1.31,1.03])
        amount-=smooth((40-r)/5)*(w[:,2:15:3]@load)
        delta=np.column_stack([x,np.zeros_like(y),z])*(amount/np.maximum(.01,r))[:,None]
    else:
        # The broad fleshy part below the thumb yields on the underside.
        r=np.hypot(175-x,y)
        press=smooth((180-r)/7)*smooth((z+24)/7)*(1-smooth((z+7)/6))
        press*=smooth((w[:,15:].sum(1)-.12)/.46)
        delta=np.zeros_like(v)
        delta[:,2]=-np.maximum(0,z+15.48)*press
    shape=b.shape_key_add(name='CHECK_' + ('glass_pressure' if glass else 'rim_pressure'),from_mix=False)
    for i,d in zip(ids,inverse(delta)):
        if d.dot(d)>1e-13:shape.data[int(i)].co+=Vector(d)
    if glass:
        shape.value=1
    else:
        for f,g in B.frames():
            shape.value=B.ease(g,469,474)*(1-B.ease(g,537,541))
            shape.keyframe_insert('value',frame=f)

def door(a,b,S):
    """The skin gives on the underside of the long stile, before release."""
    left=S=='L'
    angle=51 if left else 10
    vals=act.DOOR.copy()
    vals[6:11]=act.door_hand(181,S)[1]['thumb']
    ids,v,inverse,w=reference(a,b,S,vals)
    from mathutils import Matrix
    normal=act.Z
    forward=Quaternion(normal,rad(angle))@act.Y
    M=np.array(Matrix((forward,normal.cross(forward)*(1 if left else -1),normal)))
    if not left:
        R=np.array(Euler(tuple(map(rad,vals[3:6]))).to_matrix())
        Q=R@np.diag([1,-1,1])@R.T
        M=Q@M
        v=(v-vals[:3])@M+vals[:3]@Q@M
    else:v=v@M
    v+=np.array([0,2,.45 if left else .54])
    x,y,z=v.T
    # Share compression between the underside and the bevel.
    dz=z+20
    dy=y+3
    r=smooth((dz+5)/6)*smooth((dy+4)/6)*(1-smooth((z+15)/8))
    r*=smooth((w[:,15:].sum(1)+w[:,3::3][:,:4].sum(1)-.02)/.45)
    delta=np.zeros_like(v)
    delta[:,2]=-r*np.maximum(0,dz+1.22)
    delta[:,1]=-r*np.maximum(0,dy+1.33)*smooth((dz+1)/4)*(1-smooth((dy-3)/6))
    key=b.shape_key_add(name='CHECK_load_'+S,from_mix=False)
    for i,d in zip(ids,inverse(delta@M.T)):
        if d.dot(d)>1e-13:key.data[int(i)].co+=Vector(d)
    release=197 if left else 211
    for f,g in B.frames():
        key.value=1-B.ease(g,release,release+3)
        key.keyframe_insert('value',frame=f)


def tumbler_seat(b, vessel):
    """A hard stop after subdivision, against the actual pressed facets."""
    names=['finger%d-%d.R'%(d,j) for d in range(1,6) for j in range(1,4)]
    names+=['metacarpal%d.R'%j for j in range(1,5)]
    group=b.vertex_groups.new(name='CHECK_tumbler_pads')
    w=sum(hk._vgroups(b,names).values())
    group.add(np.flatnonzero(w>.25).tolist(),1.,'REPLACE')
    gate=b.modifiers.new('CHECK_Pad_stop','SHRINKWRAP')
    gate.target=vessel
    gate.vertex_group=group.name
    gate.wrap_method='NEAREST_SURFACEPOINT'
    gate.wrap_mode='OUTSIDE'
    gate.offset=.000012
