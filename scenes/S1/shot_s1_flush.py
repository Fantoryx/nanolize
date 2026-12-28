"""The edge of the egret roost. Take-off still ripples down the shore from
531. A thin westward tongue of reeds lets one skein catch the wind early.
The near passes and wet launches retain their original tracks.
"""
import numpy as np
import base
from shot_s1_flight import camera
# No time shift: the existing actions play in sync with the other birds.
# index, perch x/y, breast height over water, course north of W, climb in
# m/s at launch, cruise speed, start of turn, final course
SKEIN=(
    (19,255.3,-379.1,1.67,32,3.20,9.82,580,106),
    (23,256.9,-378.9,1.46,37,4.45,9.88,584,111),
    (20,258.8,-379.5,1.89,40,4.8,10.54,594,111),
    (25,260.4,-379.4,1.66,43,2.75,10.29,593,110),
    (18,255.0,-381.6,1.37,19,1.28,9.88,576,99),
    (10,256.1,-383.8,1.51,39,2.15,10.31,589,101),
    (11,258.6,-382.4,1.37,24,1.1,10.1,588,103),
    (12,260.5,-383.2,1.98,39,2.67,11.0,579,109),
    (14,262.5,-382.6,1.64,34,2.96,9.99,585,111),
    (15,263.8,-384.1,1.37,16,0.47,10.38,605,105),
    (16,265.0,-382.6,1.71,13,3.18,9.77,598,100),
    (17,262.3,-380.3,1.96,29,4.32,9.87,587,110),
    (35,257.7,-381.0,1.85,49,3.52,10.45,600,109),
    (38,261.1,-381.5,1.64,29,1.75,10.64,595,100),
    (41,265.5,-381.0,1.87,25,3.78,9.64,597,109),
    (42,267.1,-382.5,1.41,11,.88,9.66,598,102),
    (45,267.4,-380.2,1.55,22,2.7,9.34,610,102),
)
REED_TAIL=((252.9,-380.1),(255.8,-377.7),(259.9,-378.4),(264.1,-379.5),
           (271.1,-378.7),(272.1,-383.8),(264.2,-385.3),
           (261.7,-384.2),(258.6,-384.4),(255.4,-385.0))

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def track(row,frames):
    """Integrate turning and climbing at constant air speed after push-off."""
    i,x,y,z,h,v,s,start,end=row
    a=frames-base.ROOST[i][0]
    dt=np.diff(np.where(a<0,0.,np.where(a<6.,a*a/12.,a-3.)),prepend=0.)/24.
    head=np.radians(h+(end-h)*smooth((frames-start)/70.))
    vert=v*(1.-.87*smooth((a-12)/53))+.24*np.sin(.105*a+i)
    cruise=s+.22*np.sin(.09*a+1.5*i)
    u=np.sqrt(cruise*cruise-vert*vert)
    v3=np.column_stack((-u*np.cos(head),u*np.sin(head),vert))
    path=(x,y,base.WATER_Z+z)+np.cumsum(v3*dt[:,None],axis=0)
    path[:,2]-=.063*np.exp(-((a+1)/1.24)**2)
    return path

def spacing(pts,fr):
    # Solve only the new arcs. The first ten, including the overhead
    # crossing, and every low skid remain fixed, even at closest approach.
    idx=[r[0] for r in SKEIN]
    free=smooth((fr[None,:]-np.array([base.ROOST[i][0] for i in idx])[:,None])/10)
    for lap in range(8):
        shift=np.zeros_like(pts)
        for l,i in enumerate(idx):
            r=pts[i]-pts
            d2=np.einsum('ijk,ijk->ij',r,r)
            d2[i]=99
            for j in np.where(d2.min(axis=1)<1.35**2)[0]:
                k=np.argmin(d2[j])
                d=np.sqrt(d2[j,k])
                push=(.45 if j in idx else .8)*(1.36-d)*r[j,k]/max(.001,d)
                shift[i]+=push*(np.exp(-.5*((fr-fr[k])/9.)**2)*free[l])[:,None]
        pts+=shift
    return pts

def positions(scene,fr):
    import craft
    pts=np.zeros((len(base.ROOST),len(fr),3))
    obs={}
    for ob in scene.objects:
        if ob.name.startswith('EGRET_') and ob.name.endswith('_Breast'):
            i=int(ob.name.split('_')[1][-3:])
            obs[i]=ob
            for fc in craft.curves(ob):
                if fc.data_path!='location':continue
                pts[i,:,fc.array_index]=[fc.evaluate(int(f)) for f in fr]
    if obs:
        for row in SKEIN:pts[row[0]]=track(row,fr)
        spacing(pts,fr)
    return pts,obs

def _animate(body,i,fr,p,ang,eg):
    import bpy, craft
    # Re-solve the folding neck against this bank angle and travel
    # tangent, including the scan and the anticipation before launch.
    ph=eg.phases(i,fr)
    prior=int(fr[0]-419)
    look=eg.head_cues(i,np.arange(419,fr[-1]+1),
                      np.vstack((np.tile(ang[0],(prior,1)),ang)))
    mod=body.modifiers['EGRET_look']
    ids=mod.node_group.interface.items_tree
    def channel(key):
        return mod.path_from_id()+'["'+ids[key].identifier+'"]'
    controls={channel(k):v for k,v in zip(('Nod','Level','Look'),look.T)}
    tail=channel('Rudder')
    spread=smooth((fr-base.ROOST[i][0]-6)/9)*(.56*np.sin(ang[:,1])**2+.175*np.cos(ph-.72))
    def write(fc,values,start):
        for k in fc.keyframe_points:
            k.co.y=values[round(k.co.x)-start]
            k.interpolation='LINEAR'
        fc.update()
    for fc in craft.curves(body):
        path=fc.data_path
        if path in ('rotation_euler','location'):
            write(fc,(ang if path=='rotation_euler' else p)[:,fc.array_index],500)
        elif path in controls:write(fc,controls[path],419)
        elif path==tail:write(fc,spread,500)
    # Replant on the new fork and carry both hocks through the push.
    for side,sym in ((-1,'L'),(1,'R')):
        _,angles=eg.legs(i,side,fr,ang,p)
        for key,v in zip(('Thigh','Shin','Foot'),angles.T):
            limb=body.name[:-6]+key+'.'+sym
            for fc in craft.curves(bpy.data.objects[limb]):
                if fc.data_path=='rotation_euler' and fc.array_index==0:
                    write(fc,v,500)

def bake(scene):
    import region_egret as eg
    fr=np.arange(500,699)
    pts,obs=positions(scene,fr)
    if not obs:return
    feet=base.ROOST_FEET
    try:
        rest=list(feet)
        for i,x,y,z,*_ in SKEIN:rest[i]=(x,y,base.WATER_Z+z-.18)
        base.ROOST_FEET=tuple(rest)
        for row in SKEIN:
            i=row[0]
            p=pts[i]
            ang=eg.pose(i,fr,p,eg.phases(i,fr))
            _animate(obs[i],i,fr,p,ang,eg)
    finally:
        base.ROOST_FEET=feet
    for f in (569,580,590,601):
        eye=camera(f)
        v=pts[:,f-500]-eye[:3]
        x,y,z=(v@np.array(base.basis(*eye[3:])).T).T
        r=np.hypot(x,y)
        a=np.arctan2(r,np.maximum(1.e-5,z))
        k=base.LENS_MM*(.65*a+.35*np.tan(a))/r
        X,Y=.5+x*k/36.,.5-y*k/18.
        m=(X>=0)&(X<=1)&(Y>=0)&(Y<=1)&(z>0.)
        print('S1 flock centres',f, [round(v,3) for v in (X[m].min(), X[m].max())],
              np.histogram(X[m], [0,1/3,2/3,1])[0])


def stagger(scene):
    """Let 007 finish the upstroke over the dark channel.
    Phase is in radians. Both wings retain their differential lift."""
    import craft, math
    for side in 'LR':
        w=scene.objects.get('EGRET_Near007_Wing.'+side)
        if w is None:continue
        arc=w.modifiers['EGRET_arc']
        phase=arc.node_group.interface.items_tree['Phase'].identifier
        path=arc.path_from_id()+'["'+phase+'"]'
        fc=next(fc for fc in craft.curves(w) if fc.data_path==path)
        for pt in fc.keyframe_points:
            pt.co.y-=math.tau/3*base.ease((pt.co.x-560)/25.)
        fc.update()
