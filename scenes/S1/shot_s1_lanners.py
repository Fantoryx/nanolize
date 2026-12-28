"""Blocking on the two existing armatures. All edits are to the bake, in
the bird's anatomical coordinate system. Nothing needs a runtime callback.
"""
from contextlib import contextmanager
import base, bpy
from mathutils import Vector as V, Quaternion
from base import ease
import shot_s1_flight as course
import region_falcon as bird
from shot_s1_flight import bell


def _hinge(data, names, pivot, rot):
    for name in names:
        p,q=data[name]
        data[name]=pivot+rot@(p-pivot),rot@q


def _arms(data,side,rot):
    k=bird.lr(side)
    names=[n for n in data if n.startswith(k) and n[1:] not in ('Nape','Lid') and n[1]!='T']
    _hinge(data,names,data[k+'Humerus'][0],rot)


def _trim(data, f, hero):
    meet=bell(f,328,342,372,390)
    opening=ease((49-f)/16)
    close=ease((f-629)/18)
    end=opening+close
    for side in (-1,1):
        k=bird.lr(side)
        # The outboard primaries fan from a common wrist. Turn both the
        # web and the distal shaft about it, then flex about each shaft.
        wrist=data[k+'Wrist'][0]
        if hero and meet and side==-1:
            _hinge(data,[k+s for s in ('Hand','Alula')]+
                   [k+t+str(i) for i in range(10) for t in ('P','Quill')],
                   wrist,bird.Ry(-5.5*meet))
        for i in range(1,10):
            quill=k+'Quill'+str(i)
            if not hero and end:
                a=(0,.16,.19,.38,.42,.92,1.62,2.14,3.33,4.62)[i]*end
                _hinge(data,(k+'P'+str(i),quill),wrist,bird.Rz(side*a))
            # Preserve the pinpoint of each quill across a bend.
            spring=(0.,.3,1.8,.9,3.6,2.1,3.8,5.9,6.4,6.9)[i]
            feather=(0.,-.6,.1,-.9,.2,-.55,.4,-.24,.47,-.16)[i]
            curl=(spring+.57*bird.air(i+19,f/3.2))*(meet+.78*end)
            twist=feather*(meet+end)*(1. if hero else .87)
            span=bird.flip(side,(48+127*i/9.,-54,0))
            pt,q=data[quill]
            q2=q@bird.Ry(-side*curl)@bird.Rz(side*twist)@bird.Rx(3*twist)
            data[quill]=(pt+q@span-q2@span,q2)


def _leader(f,pos,q,data):
    # The pose builder introduces a small move to the left and upwards
    # at the crossing. Our shoulder marks already contain that movement.
    meet=bell(f,318,341,371,380)
    if meet:
        r,u,d=map(V,base.camera_axes(f))
        pos-=meet*(-.038*r+.024*u-.029*d)
        # Hand the first look over to the full fixation through one motion.
        w=ease((f-339)/6)*(1.-base.look_weight(f))*ease((371-f)/6)
        if w:
            turn=q.inverted()@bird.Rz(27*w)@q@bird.Rx(-3.5*w)
            _hinge(data,('skull','mandible','LLid','RLid','LNape','RNape'),
                    data['skull'][0],turn)

    # Open the outside wing into clean air and hold it above the mantle.
    # Let the elbow come out of the tuck as the bird clears the top edge.
    window=bell(f,321,332,349,367)
    if window:_arms(data,1,bird.Ry(-12.85*window)@bird.Rz(-19.3*window))
    lift=bell(f,324,338,351,370)
    if lift:_arms(data,-1,bird.Ry(7.5*lift))
    departure=bell(f,373,378,392,402)
    if departure:
        _arms(data,1,bird.Ry(10.7*departure)@bird.Rz(-10*departure))
        float_in=bell(f,373,378,381,388)
        lead=bell(f,374,382,395,401)
        _arms(data,-1,bird.Ry(-3.88*departure+2.65*float_in)@bird.Rz(8.3*departure+6.1*lead+13.5*bell(f,387,394,396,403)))
    # Lengthen the primaries' shadow by reaching forward as the falcon
    # tips into its bank behind the mount.
    hook=bell(f,99,113,138,154)
    if hook:
        for side in (-1,1):
            _arms(data,side,bird.Rz(side*hook*6.))
    fall=bell(f,161,184,194,211)
    if fall:
        for side in (-1,1):
            k=bird.lr(side)
            _hinge(data,[k+s for s in ('Hand','Alula')]+
                   [k+t+str(i) for i in range(10) for t in ('P','Quill')],
                   data[k+'Wrist'][0],bird.Rz(side*fall*21))
    _trim(data,f,True)
    return pos,q,data


# Windward companion. Shoulder offset in the moving basis, and
# forearm yaw and elevation. The primaries still flex independently.
_cross=base.spline((
    (331,0,0,0,0), (345,.253,-.016,39,4),
    (349,.293,.143,46,22),(355,.261,.133,43,30),
    (361,.300,.132,39,31),(367,.288,.191,33,26),
    (373,.315,.264,37,26),(379,.310,.311,39,22),
    (382,.341,.293,39,21),(386,.413,.227,24,12),(394,.069,.095,9,2),(400,0,0,0,0)))

def _wing(f,pos,q,data,now):
    # Transport the companion in the moving lens basis, including its
    # fractional-frame wing contacts. Offset it in world space behind
    # the pilot in the hook. It still casts a real shadow, below frame.
    old=base.camera_pose(f)
    x,y,z,h,p,b=course.camera(now)
    look=bell(f,331,343,381,395)
    old_q=bird.compass((old[3]-1.35*look,old[4]+3.1*look,old[5]+.15*look))
    new_q=bird.compass((h,p,b))
    relative=old_q.inverted()@(pos-V(old[:3]))
    q=new_q@old_q.inverted()@q
    meet=bell(f,339,359,377,389)
    first=ease((36-f)/35)
    rise=ease((f-649)/45)
    relative+=V((.048*meet+.019*first+.043*rise,
                 -.011*meet-.010*rise, .052*meet+.007*first+.003*rise))
    pos=V((x,y,z))+new_q@relative
    slip=bell(f,74,112,130,156)
    if slip:
        vx,vy=base.velocity(course.camera,f)[:2]
        pos-=V((vx,vy,0)).normalized()*(3.*slip)
        pos.z-=2.*slip
    _trim(data,f,False)
    # A slight arch to the wrist exposes the upper vanes at the
    # opening. Keep the loading on the outer quills through the glide.
    start=ease((40-f)/16)
    last=ease((f-643)/41)
    if start or last:
        pos+=new_q@(V((-.034,.083,-.090))*start+V((-.0588,-.0531,-.0472))*last)
        _arms(data,1,bird.Rz(12.9*start-18.3*last)@bird.Ry(-8.*start-10.8*last))
        wrist=data['RWrist'][0]
        hand=data['RHand'][1]
        turn=hand@bird.Ry(.5*start-4.7*last)@bird.Rx(3.*start-3.11*last)
        turn=turn@bird.Rz(-3.87*start+1.4*last)
        _hinge(data,('RHand','RAlula'),wrist,turn@hand.inverted())
        for i,fraction in enumerate((0.,.02,.04,.12,.17,.24,.35,.57,.88,1.23)):
            v=max(0,i-5)*.25
            pitch=(-.94*start-4.95*last)*v
            toe=(-2.44*start+3.04*last)*v+(-.57*start+.56*last)*v*v
            flex=(.32*start-.44*last)*v+(-.59*start+.12*last)*v*v
            fan=turn@bird.Rz(toe)@bird.Ry(flex)@bird.Rx(pitch)
            fan=fan@bird.Rz(fraction*(5.*start+5.71*last))
            fan=fan@bird.Ry(fraction*(-.9*start-2.1*last))@hand.inverted()
            pair=('RP'+str(i),'RQuill'+str(i))
            _hinge(data,pair,wrist,fan)
            # The web opens about the feather's own insertion. Keep
            # the calamus tucked just under its greater primary covert.
            if i>=5:
                pivot=V((210+10.5*i,12+3*i,21))-bird.W
                shift=(turn@pivot-data[pair[0]][1]@pivot)*(start+last)
                for name in pair:
                    p,r=data[name]
                    data[name]=p+shift,r

    if 331<f<400:
        reach,drop,yaw,bank=_cross(f)
        pos+=new_q@V((reach,0,-drop))
        # Lead with the shoulder through the turn. Yaw the torso with
        # it to carry the head and the opposite wing past the right rim.
        lead=bell(f,343,372,384,400)*44
        rot=new_q@bird.Rz(lead)@new_q.inverted()
        pivot=q@data['RHumerus'][0]*.001
        pos+=pivot-rot@pivot
        q=rot@q
        _arms(data,1,q.inverted()@new_q@bird.Ry(-8*bell(f,340,347,384,389))@bird.Rz(yaw)@bird.Rx(bank)@bird.Rz(-lead)@new_q.inverted()@q)
    # Rotation about the shoulder-to-primary axis exposes the full
    # width of the vanes without re-aiming the tip at the leader.
    turn=.204*start+.307*bell(f,342,352,380,391)
    if turn>0.:
        a,b=bird.TIPS[8]
        ent,rot=data['RQuill8']
        end=ent+rot@(V((a,b,bird.wing_z(a,b)))-bird.W)
        axis=(end-data['RHumerus'][0]).normalized()
        _arms(data,1,Quaternion(axis,turn))
    if 342<f<391:
        # The loaded hand arcs gently down from the wrist while the
        # forearm remains nearly level. Keep the overlapping primary
        # coverts on the same hinge as the feather bases.
        arch=bell(f,342,352,380,391)
        delta=q.inverted()@new_q@bird.Ry(-10.6*arch)@new_q.inverted()@q
        wrist=data['RWrist'][0]
        _hinge(data,['RHand','RAlula']+
               [k+str(i) for k in ('RP','RQuill') for i in range(10)],wrist,delta)
        # Primary tips lag slightly as the hand takes the weight.
        for i,angle in enumerate((0.,0.,0.,0.,.9,1.2,3.1,5.3,7.2,8.6)):
            if not angle: continue
            name='RQuill'+str(i)
            pin,ori=data[name]
            bend=ori@bird.Ry(angle*arch)
            span=V((48+127*i/9.,-54,0.))
            data[name]=(pin+ori@span-bend@span,bend)
        reach=.003*arch-.021*bell(f,354,365,380,389)
        lift=.028*arch+.012*bell(f,378,383,385,390)-.015*bell(f,368,378,380,386)
        pos+=new_q@V((reach,0.,lift))
    return pos,q,data


@contextmanager
def formation(hero):
    old=(base.camera_pose,base.leader_pos,base.leader_angles,base.HEAD_TURN,
         bird.pose,bird.BEATS,bird.flapping)
    try:
        if hero:
            base.camera_pose,base.leader_pos=course.camera,course.leader
            base.leader_angles=course.attitude
            base.HEAD_TURN=(359,364,371,377)
            bird.BEATS=old[5][:3]+((371.8,4,5.34,30.),)+old[5][4:6]+(
                (640,2,5.35,38),(672,2,5.35,38))
            def sweep(f,hero=True):
                force,phase,amp=old[6](f,hero)
                if 371<f<394:
                    # Shallow trimming beats. Reduce the recovery fold
                    # as well as the arc, preserving all four impulses.
                    # The leading edge takes load first. A quiet, longer
                    # loaded portion of each stroke and a short recovery.
                    from math import sin
                    phase-=.46*sin(phase-2.48)
                    force*=.298+.078*bell(f,371.9,373.5,375,378)+.12*bell(f,386,390,392,394)
                return force,phase,amp
            bird.flapping=sweep
        def pose(f,lead):
            if lead:return _leader(f,*old[4](f,lead))
            # A held glide at both ends. Ease the closing rate in formation,
            # leaving the gusts on the camera and the world flight untouched.
            dt=f-(1. if f<100 else 696.)
            t=f-.736*dt*ease(1.-abs(dt)/12.)
            return _wing(t,*old[4](t,lead),f)
        bird.pose=pose
        yield
    finally:
        (base.camera_pose,base.leader_pos,base.leader_angles,base.HEAD_TURN,
         bird.pose,bird.BEATS,bird.flapping)=old


def bake(scene):
    import bpy, craft
    for hero,name in ((True,'Leader'),(False,'Wing')):
        rig=scene.objects.get('FALCON_'+name+'_Flight')
        if not rig:continue
        previous=rig.animation_data.action
        with formation(hero):
            bird.animate(rig,hero)
        if previous.users==0:bpy.data.actions.remove(previous)
        if not hero:
            for fc in craft.curves(rig):
                if fc.data_path=='location':
                    for key in fc.keyframe_points:key.interpolation='LINEAR'
                    fc.update()


def _outer_row(ob,cache):
    """Short major coverts bridge the three outer shafts at full spread.
    Each takes the same weighted wrist and primary rotation as its mate.
    """
    import random
    # The builder stores its seed and the palette at module scope. Bind
    # them for this one mesh and preserve the main bird's material slots.
    colors={'shaft':cache['Rachis'],'contour':cache['Contour'],'down':cache['Plumae']}
    m=bird.Skin('Hand')
    m.name='FALCON_Wing_R_Tract'
    before={k:getattr(bird,k) for k in ('R','MATS') if hasattr(bird,k)}
    try:
        bird.R=random.Random(22108)
        bird.MATS=colors
        for j,start,tip,width in ((7,(268,11),(357,-14),24.),
                                   (8,(270,29),(361,-2),27.),
                                   (9,(278,41),(376,12),28.),
                                   (9,(272,52),(348,30),21.)):
            bird.covert(m,1,start,tip,width,6.4,True,'carpal',j)
        # Just above the solid ridges, curving back to the distal web.
        m.v=[(x,y,z+.0022*ease((x-.27)/.036)*ease((.39-x)/.042)) for x,y,z in m.v]
        return m.finish(ob.users_collection[0],ob.parent)
    finally:
        for key in ('R','MATS'):
            if key in before:setattr(bird,key,before[key])
            else:delattr(bird,key)



def _plumage(t):
    """Pigment on opposite faces of each flight feather, in its own
    barb coordinates. The growing edge of a marking moves down the vane
    from the rachis, ending at different lengths on the two webs.
    """
    import numpy as np
    h,w=1104,208
    rng=np.random.default_rng(93731)
    def sat(a):
        return np.clip(a,0.,1.)
    def smooth(a,b,x):
        v=sat((x-a)/(b-a))
        return v*v*(3.-2.*v)
    out=np.ones((4*h,bird.VARIANTS*w,4),'f')
    v=np.linspace(0.,1.,h,dtype='f')[:,None]
    u=np.linspace(-1.,1.,w,dtype='f')[None,:]
    # Atlas matches the ten individual primaries and the five inner webs.
    for j in range(3*bird.VARIANTS):
        a=j%bird.VARIANTS
        b=j//bird.VARIANTS
        # Narrow forward web and wider, softer trailing edge.
        forward=smooth(-.10,.095,u)
        d=np.abs(u)*(1.21-.61*forward if b<2 else 1.)
        arch=rng.uniform(.084,.12)*d*(.92+.38*v-.47*smooth(.70,1.,v))
        fibre=v-arch
        def cluster(pos,n):
            return np.interp(pos,np.linspace(-.3,1.1,n),rng.standard_normal(n))
        shafts=cluster(fibre,490)
        groups=cluster(fibre,82)
        stain=cluster(fibre,17)
        # About four bars outside the greater coverts. Irregular growth
        # and small discontinuities at the shaft prevent a grid across
        # the hand, while preserving the family of marks across the fan.
        angular=rng.uniform(0.,6.28)
        period=rng.uniform(7.51,8.04)
        phase=period*(v-.89)+rng.uniform(.33,.67)
        phase=phase-.26*arch*period-.068*forward
        phase+=.052*np.sin(16.*v+3.12*u+angular)+.038*np.sin(31.*v-2.6*u-angular)
        phase+=.018*stain+.024*groups+.013*shafts
        band=np.cos(6.283185*phase)
        melanin=1.-smooth(.28,.84,forward)*(.27 if j<6 else .58)
        fade=smooth(.961,.82,v+.011*groups+.007*shafts)
        # Broader discontinuous slate markings, fading out through the
        # worn barb groups on either side of the shaft. Underside
        # retains the abrupt, warm barring of the high pass.
        dapples=np.cos(6.283185*(phase+.04*stain+.065*np.sin(19.*v+u*4.+angular)))
        stripe=smooth(-.86,1.22,dapples+.145*stain+.177*groups)*smooth(1.12,.57,abs(u))
        upper=stripe*fade*melanin*sat(.855+.118*stain+.05*groups)
        # Pigment concentrates along the front of the shaft and in the
        # tip. Small worn groups break the terminal border in transmitted light.
        dark=smooth(-.921,-.523,band+.05*groups+.07*stain)
        toe=smooth(.933,.844,v+.014*stain+.005*groups+.031*(u*u)-.038*forward)
        tip=.048+.096*smooth(.975,.875,v)
        under=(.134+.865*dark)*toe+tip*(1.-toe)
        under*=1.-.32*forward*smooth(.26,.89,v)
        variation=rng.uniform(.923,1.075)
        abrade=.51+.033*stain+.072*groups+.046*shafts
        abrade+=.067*np.sin(7.*v+angular+u*1.3)+.086*np.abs(u)
        tile=out[b*h:b*h+h,a*w:a*w+w]
        tile[:,:,0]=sat(upper)
        tile[:,:,1]=sat(under)
        tile[:,:,2]=sat(abrade*variation)
        # Keep the original high-contrast bar field in the spare
        # channel, including the edges returning over the underside.
        stripe=smooth(-.163,.93,band+.084*stain+.1*groups)
        tile[:,:,3]=sat(stripe*fade*melanin*sat(.855+.118*stain+.05*groups))
    atlas=bpy.data.images.new('FALCON_Companion_vanes',width=out.shape[1],height=out.shape[0],alpha=True)
    atlas.alpha_mode='CHANNEL_PACKED'
    atlas.colorspace_settings.name='Non-Color'
    atlas.pixels.foreach_set(out.ravel())
    atlas.update()
    atlas.pack()
    tex=t.new('ShaderNodeTexImage',image=atlas,extension='EXTEND')
    return (*t.sep(tex.outputs[0])[:3],tex.outputs['Alpha'])


def _sweep_key(key,prop='value'):
    # Only the unloaded, dorsal glide at either end. Return fully to
    # the original web and underside before the wing-to-wing passage.
    for f,v in ((0,1.),(43,1.),(76,0.),(590,0.),(635,1.),(697,1.)):
        setattr(key,prop,v)
        key.keyframe_insert(prop,frame=f)


def _glide_web(ob):
    """Close the broad inner webs in the glide and taper the last five.
    The barbs, strand ends and the shaft move as a single feather about
    its existing curved midrib. Never edit the leader's linked mesh."""
    import numpy as np
    from shot_s1_stone import _read,_write
    ob.data=ob.data.copy()
    me=ob.data
    me.name='S1_Companion_vanes'
    ob.shape_key_add(name='Basis')
    web=ob.shape_key_add(name='Gliding primaries')
    uv=_read(me.uv_layers['Feather'].data,'uv',2)
    ids=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',ids)
    tile=np.floor(uv[:,0]*bird.VARIANTS)+bird.VARIANTS*np.floor(uv[:,1]*4.)
    materials=np.empty(len(me.polygons),'i')
    sizes=np.empty_like(materials)
    me.polygons.foreach_get('material_index',materials)
    me.polygons.foreach_get('loop_total',sizes)
    tile[np.repeat(materials,sizes)!=me.materials.find('FALCON_Remiges')]=-1
    # Mesh order is web, rachis tube, then several hundred barb tips.
    starts=[int(ids[tile==j].min()) for j in range(10)]+[len(me.vertices)]
    xyz=_read(me.vertices,'co',3).astype(float)*1000.
    # Quadratic camber fits in mm. Each row is one primary. Fitted
    # across the overlapping portions of the actual deformed webs
    # at opening and closing wrist loads for about 1 mm clearance.
    opening=(
        (-6.05, 0.06, 0.13, -3.05, 0.20, 0.30),
        (0.17, 0.25, 0.64, -1.65, -0.59, -0.98),
        (-0.08, -1.28, 1.13, -0.81, -1.31, 0.35),
        (-1.00, -1.20, 1.58, -1.91, -0.39, -0.90),
        (-1.37, -0.25, 2.06, -0.62, -0.68, -0.18),
        (-0.19, 1.34, 1.85, 0.55, 0.68, -1.07),
        (1.21, 0.88, 1.02, 2.92, -0.14, 0.31),
        (1.55, -0.05, 1.07, 2.48, -0.38, -1.47),
        (0.81, -0.85, 1.71, 4.71, -0.31, 1.11),
        (-2.11, -1.92, 1.15, 1.30, -0.95, -0.85),
    )
    closing=(
        (0.00, 0.00, 0.00, 0.00, 0.00, 0.00),
        (0.79, 1.75, 0.30, -2.09, 0.27, -1.15),
        (1.46, 0.03, 0.92, -0.38, -0.64, 0.36),
        (1.21, -0.27, 1.13, -1.03, 0.04, -0.96),
        (1.22, 0.05, 1.86, -0.25, -0.58, -1.15),
        (1.96, 0.90, 1.43, 0.16, 0.37, -1.62),
        (0.79, 1.06, 1.15, 1.65, -0.24, 0.19),
        (-0.91, 0.87, 1.58, 1.33, -0.33, -0.33),
        (-4.04, 0.13, 1.66, 2.05, -0.14, 1.14),
        (-8.84, -1.23, 0.89, -1.87, -0.59, -0.01),
    )
    recovery=np.zeros_like(xyz)
    for j,(a,b) in enumerate(zip(starts,starts[1:])):
        tip=np.asarray(bird.TIPS[j])
        root=np.array([210+10.5*j,12+3*j])
        axis=tip-root
        cross=np.array([-axis[1],axis[0]])/np.linalg.norm(axis)
        shaft=xyz[a+5:int(ids[tile==j].max())+1:11,:2]-root
        x=xyz[a:b,:2]-root
        f=np.clip((x@axis)/(axis@axis),0.,1.)
        off=x@cross-np.interp(f,(shaft@axis)/(axis@axis),shaft@cross)
        open_web=(.33,.46,.44,.503,.485,.413,.343,.254,.215,.184)[j]
        widen=open_web*np.clip((f-.07)*2.28,0,1)
        L=np.linalg.norm(axis)
        along=axis/L
        if j>=5:
            # Emargination on the wider trailing web. Keep the narrow
            # leading edge straighter, and a fine feathered point.
            end=np.clip((f-.657)/.343,0.,1.)
            widen-=end**1.40*(.554+open_web)
            x+=(1.88*end**2)[:,None]*cross
        else:
            # Sweep the inner webs along the trailing margin of the
            # hand. The web on the rearward side of each shaft is short
            # and the front web extends across the next vane.
            c=np.clip((f-.575)/.425,0.,1.)
            close=c*c*(3.-2.*c)
            slope=(.134,.145,.139,.161,.204)[j]
            sweep=(cross[1]-slope*cross[0])/(slope*along[0]-along[1])
            cut=(.035,.044,.043,.049,.041)[j]
            shift=L*(.52*(1.-f)-cut)+off*sweep*(1.+widen)*.97
            x+=(close*shift)[:,None]*along
        xyz[a:b,:2]=x+root+(off*widen)[:,None]*cross
        span=np.clip((f-.6)/.32,-1.,1.)
        across=off/20.
        soft=np.clip((f-.106)/.24,0.,1.)
        pressure=soft**2*(3.-2.*soft)
        if j>4:
            protect=np.clip((1.-f)/.233,0.,1.)
            pressure*=.675+.325*protect*protect*(3.-2.*protect)
        matrix=pressure[:,None]*np.array([np.ones_like(f),across,across**2,span,span*across,span**2]).T
        camber=matrix@opening[j]
        xyz[a:b,2]+=camber
        recovery[a:b,2]=matrix@closing[j]-camber
    _write(web.data,'co',xyz*.001)
    _sweep_key(web)
    landing=ob.shape_key_add(name='Closing load',from_mix=False)
    _write(landing.data,'co',_read(me.vertices,'co',3)+recovery*.001)
    _closing_key(landing)
    me.update()



def _sheath(ob):
    # On the underside of the outer hand the short ventral coverts
    # bear against P8/9. Carry them with the webs under load. Above,
    # the greater coverts lap over these same insertions.
    import numpy as np
    from shot_s1_stone import _read,_write
    ob.data=ob.data.copy()
    me=ob.data
    me.name='S1_Companion_mantle'
    xyz=_read(me.vertices,'co',3)
    x,y,z=(1000.*xyz).T
    arm=np.flatnonzero(x>312.)
    low=np.array([z[k]<bird.wing_z(x[k],y[k])-1.45 for k in arm])
    w=np.clip((x[arm]-312.)/71.,0.,1.)
    w=w*w*(3.-2.*w)
    ob.shape_key_add(name='Basis')
    for i,name in enumerate(('Primary coverts','Closing load')):
        seat=ob.shape_key_add(name=name,from_mix=False)
        p=xyz.copy()
        p[arm,2]-=w*(np.where(low,.0035,0.) if not i else np.where(low,.0068,.0021))
        _write(seat.data,'co',p)
        if i:_closing_key(seat)
        else:_sweep_key(seat)
    me.update()


def _closing_key(key):
    for f,v in ((0,0.),(618,0.),(643,0.),(684,1.),(697,1.)):
        key.value=v
        key.keyframe_insert('value',frame=f)


def mantle(scene):
    """Companion's worn upper vanes and lighter transmitted lower webs.
    The leaders' linked data, markings and shaders are retained."""
    import sky, numpy as np
    from shot_s1_stone import _read, _write, _principled
    from shot_s1_morning import _value
    cache={}
    for tag in ('Covert','Remiges'):
        ob=scene.objects.get('FALCON_Wing_R_'+tag)
        if ob is None:continue
        if tag=='Remiges':_glide_web(ob)
        if tag=='Covert':
            _sheath(ob)
            # Identify each tract in its rest position, before deformation.
            me=ob.data
            rest=_read(me.vertices,'normal',3)[:,2]
            # The slate leading edge wraps around onto the underside.
            # Keep the cream field inboard of that narrow dark margin.
            x,y,_=_read(me.vertices,'co',3).T*1000.
            leading=np.interp(x,*zip(*bird.LEAD))
            melanin=np.clip((leading-y+1.)/14.,0.,1.)
            att=me.attributes.new('S1_Ventral','FLOAT','POINT')
            _write(att.data,'value',(rest<-.42)*melanin)
        for slot in ob.material_slots:
            name=slot.material.name[7:]
            if name not in ('Remiges','Contour','Plumae','Rachis'):continue
            shared=slot.material
            slot.link='OBJECT'
            if name in cache:
                slot.material=cache[name]
                continue
            mat=shared.copy()
            mat.name='S1_Companion_'+name
            cache[name]=slot.material=mat
            t=sky._T(mat.node_tree,'Companion_')
            bs=_principled(mat)
            inp=bs.inputs['Base Color']
            old=_value(inp)
            geometry=t.new('ShaderNodeNewGeometry').outputs
            grey=t.vmath('DOT_PRODUCT',old,(.30,.55,.15))
            glide=t.new('ShaderNodeValue').outputs[0]
            _sweep_key(glide,'default_value')
            if name=='Remiges':
                f,g,r=next(n.outputs for n in t.nt.nodes if n.type=='SEPXYZ'
                           and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type=='TEX_IMAGE')
                bars,ventral,fine,return_bars=_plumage(t)
                grain=t.math('MULTIPLY_ADD',r,.32,t.math('MULTIPLY_ADD',fine,.872,.351))
                # Individual barb bundles pick up the sky, strongest
                # between the markings on the dark forward vane.
                grain=t.math('MULTIPLY',grain,t.math('MULTIPLY_ADD',glide,
                             t.math('MULTIPLY_ADD',fine,.481,-.251),1.))
                top=t.mix(bars,(.063,.069,.088),(.155,.134,.121))
                top=t.mix(glide,t.mix(return_bars,(.054,.063,.077),(.166,.169,.181)),top)
                lower=t.mix(ventral,(.092,.059,.048),(.858,.521,.287))
                underside=geometry['Backfacing']
                color=t.vmath('SCALE',t.mix(underside,top,lower),scale=grain)
                edge=t.new('ShaderNodeAttribute',attribute_name='S1_Distal').outputs['Fac']
                wear=t.math('MULTIPLY',edge,t.ramp(fine,.34,.73,.11,.47))
                wear=t.math('MULTIPLY',wear,t.math('MULTIPLY_ADD',glide,-.5,1.))
                color=t.mix(wear,color,(.442,.416,.389))
            elif name=='Rachis':
                color=t.vmath('SCALE',(.44,.43,.47),scale=grey)
                color=t.mix(t.math('MULTIPLY',glide,.44),color,(.064,.056,.054))
            else:
                underside=t.new('ShaderNodeAttribute',attribute_name='S1_Ventral').outputs['Fac']
                top=t.vmath('SCALE',t.mix(glide,(.306,.472,.705),(.305,.422,.598)),scale=t.ramp(grey,0.,.18,.022,.116))
                light=t.ramp(grey,.002,.47,.563,1.)
                lower=t.vmath('SCALE',(.872,.727,.559),scale=light)
                if name=='Contour':
                    detail=next(n.outputs for n in t.nt.nodes if n.type=='SEPXYZ'
                                and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type=='TEX_IMAGE')
                    lower=t.vmath('SCALE',lower,scale=t.ramp(detail[0],.18,.74,.767,1.27))
                color=t.mix(underside,top,lower)
            if name in ('Contour','Remiges'):
                shadow=t.new('ShaderNodeAmbientOcclusion')
                shadow.samples=3
                shadow.inputs['Distance'].default_value=.011 if name=='Remiges' else .006
                layer=t.ramp(shadow.outputs['AO'],.001,.935,.475,1.13)
                color=t.vmath('SCALE',color,scale=layer)
            t.link(color,inp)
            t.link(t.mix(glide,(.47,.55,.67),(.561,.537,.518)),bs.inputs['Sheen Tint'])
            for n in list(t.nt.nodes):
                if n.type=='BSDF_TRANSLUCENT':t.link(color,n.inputs['Color'])
            if name=='Rachis':
                # Soft return over the rounded upper rachis. This
                # reduces the thin black seam along each midrib.
                t.link(color,bs.inputs['Emission Color'])
                t.link(t.math('MULTIPLY',glide,.203),bs.inputs['Emission Strength'])
            else:
                # Diffuse transport in the fine down and through the lower vane.
                # Near the river the lower side of a thin vane gathers
                # the bright reflected sky. A broad soft return through
                # the barbules keeps the blue-grey in the darker webs.
                level=t.sep(geometry['Position'])[2]
                reflected=t.ramp(level,base.WATER_Z+3.,base.WATER_Z+24.,1.,0.)
                uplight=t.vmath('SCALE',t.mix(glide,(.704,.727,.79),(1.035,.704,.469)),scale=reflected)
                skyfill=t.vmath('ADD',uplight,(.144,.144,.144))
                light=t.mix(underside,skyfill,(.372,)*3)
                # Long-wave return from the sunlit silt through the
                # upper vane. Keep the ventral plumage in the pass intact.
                warm=t.math('MULTIPLY',glide,reflected)
                fill=t.mix(warm,(1.,1.,1.),(1.69,1.161,.719))
                t.link(t.vmath('MULTIPLY',color,fill),bs.inputs['Emission Color'])
                t.link(light,bs.inputs['Emission Strength'])
    if 'Rachis' in cache:
        _outer_row(ob,cache)
