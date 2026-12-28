"""Luca's facial relief and eye surface. Modify the expressions in the local
face cage too, so the cheek rolls up under a smile instead of merely widening it.
"""
import bpy,json
import base as B
import numpy as np
from region_boy_cast import hk,SEED
from region_boy_tools import *
from region_boy_skin import packed,shape,reshape,soft,sat,cloud

def brush(p,extra=False):
    x,y,z=p.T*1000
    l=np.abs(x)
    def G(x0,z0,sx,sz):
        return np.exp(-((l-x0)/sx)**2-((z-z0)/sz)**2)*soft((-y-65)/37)
    # A shallower chin with a soft fold under the lower lip, full malar pads,
    # round cheeks still low on the face, a faint asymmetry to the nostrils.
    da=np.zeros_like(p)
    right=soft((x+4)/8)
    da[:,0]=np.sign(x)*(1.86*G(49,1153,24,26)+1.47*G(37,1133,22,21))
    da[:,1]=(-1.35*G(42,1165,19,19)-1.09*G(47,1142,21,25)
             +2.86*G(0,1121,28,16)+.43*G(2,1136,11,2.8))
    da[:,2]=(2.51*G(0,1114,28,16)+.86*G(7,1171,11,6)
             +.27*right*G(6,1175,7,10))
    da[:,2]+=.52*G(30,1126,12,19)
    # Round the brow, move the soft tissue over the nose bridge away from the canthus.
    da[:,2]+=2.21*G(14,1224,13,8)-1.32*G(42,1226,10,8)
    da[:,0]+=np.sign(x)*(.43*G(41,1203,6,7)-.86*G(17,1203,6,6))
    da[:,1]-=.52*G(14,1201,7,6)
    da[:,1]+=.55*G(18,1145,5,5)
    da[:,2]+=.84*G(19,1146,7,6)+.29*right*G(23,1143,9,6)
    # A rounded, free lobule and the rim of cartilage on the near face
    # of each ear. Widen the fork in the upper half of the antihelix.
    def auricle(a,b,c,i,j,k):
        return np.exp(-((l-a)/i)**2-((y-b)/j)**2-((z-c)/k)**2)
    lobule=auricle(77,-46,1166,7.5,6,7)
    helix=auricle(86,-35,1196,5.,6.,11.)
    fork=auricle(78,-41,1195,3.,4.,5.)
    cup=auricle(71,-45,1186,3.5,4.,4.4)
    da[:,0]+=np.sign(x)*(.46*lobule+1.16*helix+.63*fork-.58*cup)
    da[:,1]-=1.29*lobule+.94*helix+.78*fork
    da[:,2]+=-1.23*lobule+.75*helix+1.24*fork
    # A shallow, oblique neck muscle rising behind the ear. The
    # front remains round beneath the chin when the head is tipped.
    scm=l-14.-.338*(z-1046.)
    side=np.exp(-((z-1091)/42.)**2)*soft((-y-17.)/23.)
    relief=(2.41*np.exp(-(scm/9.)**2)-.86*np.exp(-((scm-13.)/6.8)**2))*side
    da[:,0]+=np.sign(x)*.46*relief
    da[:,1]-=.88*relief+1.04*side*np.exp(-((z-1081)/10.)**2-(x/10.)**2)
    if extra:
        sm=np.zeros_like(p)
        corner=G(20,1146,9,9)
        marionette=G(27,1149,6,7)
        chevron=G(32,1167,14,19)
        # An oblique dimple, cheeks rise, the palpebral opening shortens from below.
        sm[:,0]=np.sign(x)*(.59*corner+.43*chevron)
        sm[:,1]=(.87*marionette-.91*chevron-1.22*G(44,1184,12,8)
                 +.83*G(4,1144,14,7)+.51*corner)
        sm[:,2]=((2.43+.56*right)*corner+1.83*G(44,1179,13,14)
                 +1.13*G(34,1198,15,6)+.25*G(4,1150,11,6))
        # A smile pushes a cushion of soft tissue up against the lower
        # lid. Roll the margin out over the fine crease underneath it.
        def roll(c,w,t):
            return np.exp(-((z-c)/w)**2-((l-32)/t)**2)*soft((-y-106)/11)
        arc=1193.35+.016*(l-30.)**2
        crease=roll(arc,1.22,13.9)
        edge=roll(arc+2.42,1.76,12.7)
        sm[:,1]-=.71*crease+.17*edge+1.5*G(35,1188,15,7.3)
        sm[:,2]+=.77*edge+1.12*G(30,1198,12.,2.9)
        sm[:,1]+=.57*G(43,1201,7,1.8)-.83*G(46,1195,9,5.2)
        # The fat pad rises outside the oblique fold that runs from the
        # wing of the nose down to the corner of the mouth.
        line=l-25.4+.33*(z-1145.)+.008*(z-1145.)**2
        pleat=np.exp(-(line/3.46)**2-((z-1155)/16)**2)*soft((-y-103)/17)
        mound=G(32,1165,12.7,17.)
        sm[:,1]+=2.4*pleat-3.64*mound+2.29*G(25,1141,3.9,6.1)
        sm[:,2]+=2.54*G(34,1164,17,16)+.57*G(16,1172,7.2,5.7)
        sm[:,0]+=np.sign(x)*(.73*G(14,1172,7.,9.)-.69*pleat)
        sm[:,1]-=.48*G(15,1170,5.8,8.)
        sm[:,2]-=1.53*G(21,1143,9,8)
        return sm*.001
    return da*.001

def round_jaw(me,p):
    """Fair the jawline between chin and ear without disturbing the lips."""
    x,y,z=p.T*1000
    lower=soft((1171-z)/38)*soft((z-1095)/17)*soft((-y-34)/49)
    lower*=1.-soft((33-abs(x))/13)*soft((z-1121)/14)
    E=np.empty((len(me.edges),2),'i')
    me.edges.foreach_get('vertices',E.ravel())
    i,j=np.concatenate([E,E[:,::-1]]).T
    # Weight unequal edges inversely. Tangential smoothing alone would
    # leave a little point of shadow on each side of the chin.
    n=len(p)
    w=1./np.maximum(.001,np.linalg.norm(p[i]-p[j],axis=1))
    w/=np.bincount(i,w,minlength=n)[i]
    q=p.copy()
    for _ in range(4):
        delta=(q[j]-q[i])*w[:,None]
        q+=np.array([np.bincount(i,d,minlength=n) for d in delta.T]).T*(.45*lower[:,None])
    return q-p

def sculpt(arm):
    parts=hk.parts(arm)
    for name in ('body','lashes'):
        o=parts[name];me=o.data
        p=hk._np_co(me)
        offset=brush(p);sm=brush(p,True)
        if name=='body':offset+=round_jaw(me,p+offset)
        reshape(o,offset)
        keys=me.shape_keys.key_blocks
        for side in ('Left','Right'):
            blink=keys.get('eyeBlink'+side)
            if blink:lid_fit(blink,p+offset)
            k=keys.get('mouthSmile'+side)
            if k is None:continue
            sign=1 if side=='Left' else -1
            amt=soft((p[:,0]*sign+.006)/.012)[:,None]
            q=np.empty_like(p,'f')
            k.data.foreach_get('co',q.ravel())
            k.data.foreach_set('co',(q+sm*amt).astype('f').ravel())
    if B.START<700<=B.END:press_lips(parts['body'])

def lid_fit(blink,p):
    """Tuck the upper margin just over the lower. Adjust the outer third
    for this child's wider eye, and turn the lashes down over the globe.
    """
    q=np.empty_like(p,dtype='f')
    blink.data.foreach_get('co',q.ravel())
    drop=(p[:,2]-q[:,2])*1.e3
    x=np.abs(p[:,0])*1.e3
    contact=soft((drop-1.6)/7.2)
    outer=np.exp(-((x-38.65)/4.6)**2)
    middle=np.exp(-((x-31.5)/7.2)**2)
    q[:,2]+=.001*contact*(1.12*middle+2.72*outer)
    q[:,1]-=.001*contact*(.69+.45*middle+.91*outer)
    q[:,0]-=.001*contact*.64*outer*np.sign(p[:,0])
    blink.data.foreach_set('co',q.ravel())

def press_lips(o):
    """The outside of the lower lip presses back over the lower teeth;
    the upper lip rises round the narrow end. The pear holds its shape.
    """
    p=hk._np_co(o.data)
    keys=o.data.shape_keys.key_blocks
    opened=np.empty_like(p,'f')
    keys['jawOpen'].data.foreach_get('co',opened.ravel())
    jaw=soft((p[:,2]-opened[:,2]-.006)/.016)
    x,y,z=p.T*1000.
    def bell(a,b,r,s):
        return np.exp(-((x-a)/r)**2-((z-b)/s)**2)
    chin=jaw*soft((-y-116)/14)
    pad=bell(-5,1133,11.4,9.9)
    roll=bell(-5,1141.5,11.5,6.3)
    delta=np.zeros_like(p)
    delta[:,1]=chin*(6.16*pad+2.27*roll+1.17*bell(-2.,1129.,11.8,7.8))
    delta[:,2]=chin*(1.17*pad+.82*roll)
    delta[:,0]=chin*(-.52*pad-.35*roll)
    k=shape(o,'BOY_lower lip yield',delta*.001)
    upper=(1-jaw)*soft((-y-123)/12)*bell(2,1148,9.8,8.1)
    u=shape(o,'BOY_upper lip lift',np.stack([-1.91*upper,-1.74*upper,4.55*upper],1)*.001)
    # The narrow end first brushes the inside of his lip and rolls it
    # back, then the tooth takes the pressure. Key across the shutter.
    rim=(1.-jaw)*soft((-y-127.)/8.)*bell(1.8,1145.1,5.9,4.2)
    brush=shape(o,'BOY_lip contact',np.stack([-.06*rim,.48*rim,1.18*rim],1)*.001)
    for f,g in B.frames():
        if g==700:
            for df,r in ((-1.,0.),(-.56,.32),(-.25,1.),(0.,0.)):
                brush.value=r
                brush.keyframe_insert('value',frame=f+df)
        if 697<=g<=706:
            k.value,u.value=B.at([(697,0,0),(699,.08,.12),(700,1.,.91),
                          (701,.55,.91),(702,.08,1.),(703,0,.23),(705,0,0)],g)
            for q in (k,u):q.keyframe_insert('value',frame=f)

def waterline(arm):
    """Both wet lower lid margins. Sample and follow the actual blinking loops."""
    base=hk.parts(arm)['body']
    p=hk._np_co(base.data)
    me=base.data
    ids=np.array([7770,7771,7764,7763,7762,7761,7760,7759,7758,7757,7756,7755])
    ids=np.concatenate([ids,ids-6692])
    verts=[];faces=[];indices=[];rows=[]
    for cnt,index in enumerate(ids):
        pos=cnt%12
        for j,(dy,dz) in enumerate([(-1.06,-.33),(-1.31,-.08),(-1.19,.28),(-.84,.45),(-.20,-.12)]):
            factor=.29+.71*sin(pos*pi/11)**.7
            a=len(verts)
            verts.append(p[index]+np.array([0,dy*factor,dz*factor])*.001)
            rows.append(index)
            if j>0 and pos:
                q=(a-6,a-1,a,a-5)
                faces.append(q if cnt<12 else q[::-1])
    g=Graph('lower tear film')
    g.set('Base Color','D99489')
    g.set('Roughness',.065);g.set('IOR',1.36)
    g.set('Transmission Weight',.51)
    g.set('Coat Weight',.65);g.set('Coat Roughness',.06)
    varnish(g,.47)
    ob=mesh('Luca.lower lacrimal margins',verts,faces,[g.m],arm,'head',2)
    sk=me.shape_keys.key_blocks
    for k in sk:
        if k.name=='Basis':continue
        d=np.array([k.data[i].co for i in rows])-p[rows]
        if np.abs(d).max()>1.e-6:
            shape(ob,k.name,d)
    # hk._write keys these matching offsets along with the lids themselves.
    info=json.loads(arm['hk_parts']);info['tearfilm']=ob.name
    arm['hk_parts']=json.dumps(info)

def iris_map():
    """Pale grey-blue stroma broken around a warm collarette.
    34 mm wide atlas on the iris and sclera inside each cornea.
    """
    n=768
    r=np.random.default_rng(SEED+381)
    y,x=np.mgrid[:n,:n].astype('f')*(34/n)-17.
    a=np.arctan2(y,x)
    d=np.hypot(x,y)
    def band(k):
        wave=r.normal(size=k).astype('f')
        idx=(a/2/pi+.5)*k
        return np.interp(idx,np.arange(k),wave,period=k)
    fibre=band(515);rays=band(125);clump=band(46)
    structure=np.sin(5*d+clump+rays*2)*.4+fibre*.39+rays*.41+clump*.21
    stroma=.91+.25*structure+.18*np.cos(1.6*d)
    stroma*=1+.21*cloud(r,390,n,n)+.18*cloud(r,131,n,n)
    stroma*=.70+.63*soft((-y+3)/6)
    fray=soft((d-2.65-.17*clump-.24*rays)/.82)
    dark=soft((d-4.94+.06*structure)/.77)
    limbus=soft((d-5.63+.04*structure)/.47)
    aperture=2.29 if B.STATE=='D' else 2.11
    pupil=soft((d-aperture+.026*structure)/.17)
    glint=soft((abs(.3+structure)-1.0)/.7)*np.exp(-((d-3.55)/.29)**2)
    # A few diffuse conjunctival vessels away from the iris.
    veins=np.zeros_like(d)
    for j in range(2):
        edge=x*(1 if j==1 else -1)
        for k in range(14):
            t=r.uniform(-7,6)+r.uniform(-.7,.7)*(edge-9)+.14*np.sin(r.uniform(.8,2)*x+k)
            t+=.08*np.cos(x*4+k)
            veins+=np.exp(-((y-t)/.068)**2)*soft((edge-r.uniform(7,13))/3.)
    rgba=[]
    for c,(shade,grey,honey,rim,globe) in enumerate(zip((.001,.0012,.002),(.234,.375,.447),(.29,.245,.128),
                                                           (.036,.064,.092),(.668,.615,.581))):
        i=honey+(grey-honey)*fray+glint*.085
        i=(i*(1-dark)+dark*rim)*stroma
        i=shade*(1-pupil)+pupil*i
        sclera=globe*(1.-.245*soft((d-6.6)/5.1)-.17*soft(y/6.))+cloud(r,130,n,n)*.017
        sclera-=np.minimum(veins,.9)*[.03,.18,.16][c]
        rgba.append(i*(1-limbus)+sclera*limbus)
    return packed('iris fibres',rgba)

def corneas(arm):
    o=hk.parts(arm)['eyes']
    p=hk._np_co(o.data)
    x,y,z=p.T
    uv=np.stack([.5+(x-np.sign(x)*.02847)/.034,.5+(z-1.20446)/.034,0*y],1)
    # reflected irregularities differ between the eyes
    uv[x<0,0]=1-uv[x<0,0]
    vertex_field(o,'BOY_iris',uv)
    c=Graph(o.data.materials[0]);t=c.node('TexImage');t.image=iris_map()
    c.put(t.inputs['Vector'],c.attr('BOY_iris'))
    c.set('Base Color',t.outputs[0])
    c.set('Roughness',.41)
    c.set('Subsurface Weight',.038)
    g=Graph(o.data.materials[1])
    # The wet corneal cap is small. Off it the tear film over the
    # conjunctiva scatters the reflections of the white terrace much more.
    uv=g.attr('BOY_iris')
    x,y,z=g.xyz(uv)
    u,v=g.add(x,-.5),g.add(y,-.5)
    r2=g.add(g.mul(u,u),g.mul(v,v))
    cap=g.ramp(r2,(0.,1.),(.018,1.),(.037,0.),(1.,0.))
    g.set('Roughness',g.mix(cap,.112,.052))
    g.set('Coat Weight',g.mul(cap,.083))
    g.set('Coat Roughness',.043)
    g.set('Specular IOR Level',g.mad(cap,.32,.068))
    # Away from the bulge the tears lie over soft, vascular tissue.
    # Keep that part mostly diffuse, especially in grazing views.
    fade=g.node('MixShader')
    for link in list(g.p.outputs[0].links):g.put(link.to_socket,fade.outputs[0])
    g.put(fade.inputs[0],g.mad(cap,.66,.31))
    g.put(fade.inputs[1],g.node('BsdfTransparent').outputs[0])
    g.put(fade.inputs[2],g.p.outputs[0])
    varnish(g,g.mul(cap,.55))
    brows(arm)
    lashes(arm)

def varnish(g,weight=1.):
    """Reflection of the open sector of sky in the convex tear surface.
    A wet, highly polished specular lobe. All illumination is from the set.
    """
    geo=g.node('NewGeometry')
    v=g.vec('MULTIPLY',geo.outputs['Incoming'],(-1.,-1.,-1.))
    ref=g.vec('REFLECT',v,geo.outputs['Normal'])
    def lobe(az,el,width):
        ray=B.heading(az)*cos(el*pi/180)+V((0.,0.,sin(el*pi/180)))
        d=g.node('VectorMath');d.operation='DOT_PRODUCT'
        g.put(d.inputs[0],ref);g.put(d.inputs[1],tuple(ray))
        val=g.mad(d.outputs['Value'],width,1.-width)
        return g.math('MAXIMUM',0,val)
    angle,elev=(184,36) if B.STATE=='A' else (72,36)
    q=lobe(angle,elev,68.)
    patch=g.add(g.mul(q,q),g.mul(lobe(angle+12,elev+3.,298.),.59))
    patch=g.add(patch,g.mul(lobe(angle-22,elev+10.,7.),.153))
    # Second opening between the arms, toward the enamel rim when
    # he is looking down. Retain the actual colours of the set.
    if B.STATE=='D':
        q=lobe(49,-42,96.)
        patch=g.add(patch,g.mul(g.mul(q,q),1.43))
    factor=g.mul(patch,g.mul(.965,weight))
    n=g.node('BsdfAnisotropic')
    g.put(n.inputs['Color'],(1.,1.,1.))
    g.put(n.inputs['Roughness'],.053)
    mx=g.node('MixShader')
    for link in list(g.p.outputs[0].links):g.put(link.to_socket,mx.outputs[0])
    g.put(mx.inputs[0],factor)
    g.put(mx.inputs[1],g.p.outputs[0]);g.put(mx.inputs[2],n.outputs[0])

UPPER_LASHES=83
LOWER_LASHES=48

def lashes(arm):
    """Tapered chestnut lashes anchored to the blinking rims."""
    base=hk.parts(arm)['body']
    p=hk._np_co(base.data)
    sk=base.data.shape_keys.key_blocks
    upper=[7768,7767,7766,7765,7748,7747,7749,7750,7751,7752,7753,7754]
    lower=[7771,7764,7763,7762,7761,7760,7759,7758,7757,7756,7755]
    verts=Pieces()
    r=np.random.default_rng(SEED+3148)
    source=[];motion=[]
    for s,off in ((1,0),(-1,6692)):
        for up,ids,N in [(True,upper,UPPER_LASHES),(False,lower,LOWER_LASHES)]:
            ids=np.array(ids)-off
            d=np.cumsum([0,*np.linalg.norm(np.diff(p[ids],axis=0),axis=1)])
            d/=d[-1]
            for j in range(N):
                a=.06+.924*(j+r.random())/N
                i=np.searchsorted(d,a)
                t=(a-d[i-1])/(d[i]-d[i-1])
                m,n=ids[i-1],ids[i]
                edge=p[m]*(1-t)+p[n]*t
                edge+=.001*np.array([0,(-.47 if up else -1.09)+r.normal(0,.117),(.265 if up else -.46)+r.normal(0,.185)])
                taper=.32+.69*sin(a*pi)**.58
                length=(5.95 if up else 3.96)*taper*r.uniform(.73,1.17)
                fan=(a-.32)*.85+r.normal(0,.15)
                curve=r.uniform(.26,.73) if up else r.uniform(-.28,.26)
                tip=r.normal(.091 if up else -.91,.114)
                roll=r.normal(0,.13)
                width=r.uniform(.036,.061) if up else r.uniform(.027,.043)
                path=[];rad=[]
                for h in np.linspace(0,1,6):
                    dx=s*(fan+roll*h)
                    dz=tip+curve*h
                    ray=np.array([dx,-1,dz]);ray/=np.linalg.norm(ray)
                    path.append(edge+ray*(h*length*.001))
                    rad.append((.98-.86*h**1.8)*width*.001)
                    for k in range(4):
                        source.append((m,n,t))
                        motion.append(np.array([0.,.16 if up else -.12,-.93 if up else -.25])*(h*length*.001))
                verts.tube(path,rad,int(r.random()<.25),4)
    brow=plain('Chestnut lash','51372A',.44)
    sunlit=plain('Fair lash','90684B',.41)
    ob=verts.make('Luca.cilia',[brow,sunlit],arm,'head')
    m,n,t=np.array(source).T
    m=m.astype(int);n=n.astype(int)
    t=t[:,None]
    motion=np.array(motion)
    for k in sk:
        if not k.name.startswith(('eye','cheek','mouthSmile')):continue
        q=np.empty_like(p,dtype='f')
        k.data.foreach_get('co',q.ravel());q-=p
        d=q[m]*(1.-t)+q[n]*t
        if k.name.startswith('eyeBlink'):
            d+=motion*((p[m,:1]>0)==k.name.endswith('Left'))
        if np.max(abs(d))>1.e-6:shape(ob,k.name,d)
    info=json.loads(arm['hk_parts']);info['cilia']=ob.name
    arm['hk_parts']=json.dumps(info)

def brows(arm):
    # Trim the ends and raise the medial hairs over the bridge. Deform the
    # brow line softly through the apex so each hair meets the skin.
    b=hk.parts(arm)['brows'].data
    q=np.zeros((len(b.points),3),'f')
    b.points.foreach_get('position',q.ravel())
    p=q.reshape((-1,4,3))
    root=p[:,:1]
    rng=np.random.default_rng(SEED+8081)
    amp=rng.uniform(.55,1.,(len(root),1,1))
    p[:]=root+amp*(p-root)
    x=np.abs(p[:,:,0])*1000
    p[:,:,2]+=.001*(1.7*np.exp(-((x-14)/10)**2)-1.43*np.exp(-((x-39)/6.8)**2))
    p[:,:,2]+=.00055*rng.normal(size=(len(root),1))
    p[:,:,1]-=.00019
    b.points.foreach_set('position',p.ravel())
