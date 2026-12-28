"""Individual grooming and weathering of Salvo's skin.

All measures used to pattern his hair and skin are in millimetres on
the neutral model. The detail follows the skinned points through the
entire performance, including the smile and the finger articulation.
"""
import bpy, numpy as np, math, humankit as hk, assets
from mathutils import Vector as V
from region_bald_tailor import rgb,attr,feed,source,scalar
SEED=23112
BROW_STRAYS=(-48.,-31.,-17.,15.,19.,42.)

def strands(o):
    c=o.data
    co=np.empty(3*len(c.points),'f')
    rad=np.empty(len(c.points),'f')
    c.points.foreach_get('position',co);c.points.foreach_get('radius',rad)
    pts=co.reshape(len(c.curves),-1,3)*1000.
    radii=rad.reshape(pts.shape[:2])*1.e6
    t=np.linspace(0.,1.,pts.shape[1])[None,:]
    return pts,radii,t

def commit(o,pts,radii,dark,grey):
    c=o.data
    c.points.foreach_set('position',np.asarray(.001*pts,'f').ravel())
    c.points.foreach_set('radius',np.asarray(1.e-6*radii,'f').ravel())
    nt=c.materials[0].node_tree
    h=next(q for q in nt.nodes if q.type=='BSDF_HAIR_PRINCIPLED')
    # Intermix the remaining dark hairs, shorter silvers and yellowed tips.
    hf=nt.nodes.new('ShaderNodeHairInfo')
    rng=hf.outputs['Random']
    op=lambda mode,*a,**kw:assets._math(nt,mode,*a,**kw)
    med=op('MULTIPLY_ADD',rng,.19,c=dark-.18)
    salt=op('MULTIPLY_ADD',rng,.077,c=.003)
    base=op('ADD',op('MULTIPLY',op('LESS_THAN',rng,grey),salt),op('MULTIPLY',op('GREATER_THAN',rng,grey),med))
    feed(nt,h.inputs['Melanin'],op('MULTIPLY',base,op('MULTIPLY_ADD',hf.outputs['Intercept'],-.26,c=1.)))
    h.inputs['Melanin Redness'].default_value=.33
    h.inputs['Random Roughness'].default_value=.245
    h.inputs['Coat'].default_value=.15
    c.update_tag()

def moustache(o,rng):
    pts,r,t=strands(o)
    x,y,z=pts[:,0].T
    d=pts-pts[:,0:1]
    n=len(d);dx=np.abs(x)
    # A narrow notch to one side of the philtrum. Salt-and-pepper ends
    # droop beside the mouth but the central lip is clipped straight.
    sign=np.sign(x+.7)
    taper=1-hk._smooth(25,40,dx)
    stray=rng.uniform(size=n)<.034
    span=rng.uniform(.68,1.19,n)*(1+stray*.52)
    length=span*(6.8+3.1*taper)
    point=z-1568.55+hk._smooth(12,30,dx)*10.8+1.25*np.sin(x*.4)
    point=np.minimum(point,16.)*(span+rng.normal(0,.115,n))
    point*=.55+.45*hk._smooth(0,2.5,np.abs(x+.7))
    # Fade out the upper root row where the lip turns up against
    # the cheeks. Short silver hairs break up this boundary.
    brow=1579.7-7.35*hk._smooth(12,36,dx)+.52*np.sin(x*.31)
    fur=rng.normal(0.,1.36,n)
    edge=hk._smooth(-3.25,1.47,z-brow+fur)
    r*=(1.-.987*edge)[:,None]
    side=hk._smooth(18,31,dx)
    point+=.8*side+.7*(1-side)+.4*np.sin(.51*x)
    length*=1.+.152*fur
    length+=.93*np.sin(x*.25)*side
    # Clip the overhang over the lip. Leave longer, unpaired tips
    # between the shorter tufts and a small gap under the philtrum.
    groove=hk._smooth(3.45,.5,np.abs(x+.7))
    r*=(1.-.68*groove[:,None])
    point-=1.72*(1.-side)+.54*np.cos(x*.95)+.3*np.sin(x*1.54)
    length*=1.-.25*side
    r*=(.84+.16*np.cos(x*.69))[:,None]
    # Delete spurious roots inside or on the end of the nose.
    r*=np.where((y<-155.8)&(z>1576),0.,.62+.27*rng.random(n))[:,None]
    r*=(1-.7*t**3)*(1-.6*hk._smooth(31,38,dx)[:,None])
    pts[:,:,0]=x[:,None]+sign[:,None]*length[:,None]*t**1.38+.23*(d[:,:,0]-d[:,-1:,0]*t)
    target=.32*dx-4.6+np.sin(x*1.11)*1.35
    pts[:,:,1]=y[:,None]+(target+1.86*rng.normal(size=n)+.91*side)[:,None]*t-2.93*np.sin(t*2.5)+d[:,:,1]*.17
    pts[:,:,2]=z[:,None]-point[:,None]*t**1.21+.42*(d[:,:,2]-d[:,-1:,2]*t)
    pts[:,:,2]+=rng.normal(0.,.76,n)[:,None]*np.sin(t*3.7)
    pts[:,:,1]-=(.51+.45*side)[:,None]*np.sin(t*2.33)
    commit(o,pts,r,.676,.694)

def eyebrows(o,rng):
    pts,r,t=strands(o)
    x,y,z=pts[:,0].T
    n=len(pts)
    lift=3.1*hk._smooth(49.,10.,abs(x))+rng.normal(1.,1.71,n)
    wave=1.1*np.sin(x*.52)+rng.normal(0,.56,n)
    pts[:,:,2]+=t*lift[:,None]+wave[:,None]*np.sin(t*2.9)
    pts[:,:,1]-=np.abs(rng.normal(1.12,.61,n))[:,None]*t
    pts[:,:,0]+=np.sign(x)[:,None]*rng.normal(0,1.18,n)[:,None]*t
    r*=rng.uniform(.63,1.21,n)[:,None]
    for i,q in enumerate(BROW_STRAYS):
        k=np.argmin(abs(x-q)+.22*abs(z-1642))
        pts[k,:,0]+=np.sign(q)*t[0]*(5.-i%3)
        pts[k,:,1]-=t[0]*2.
        pts[k,:,2]+=np.sin(t[0]*2.3)*(4.-i%2)
        r[k]=[66,50,35,9]
    commit(o,pts,r,.7,.237)

def fringe(o,rng):
    pts,r,t=strands(o)
    x,y,z=pts[:,0].T
    n=len(pts)
    # Retain a few fine wisps beyond the retreating hairline. Ragged ends
    # of the grey hair catch the light above and behind the ears.
    scatter=np.sin(.3*x+.23*z)*1.9+np.sin(.48*y)
    edge=hk._smooth(1669,1695,z+scatter)*hk._smooth(-75,-104,y)
    edge+=hk._smooth(1612,1592,z+scatter)*hk._smooth(-33,-70,y)
    edge=np.clip(edge,0,1)
    frizz=rng.random(n)<.045
    back=hk._smooth(4,46,y)
    crown=hk._smooth(1660,1701,z+scatter)
    size=(rng.uniform(.66,1.03,n)-edge*.39+frizz*.38)
    size*=1-.35*back-.21*crown
    d=pts-pts[:,0:1]
    pts[:]=pts[:,0:1]+d*size[:,None,None]
    pts[:,:,0]+=np.sign(x)[:,None]*frizz[:,None]*np.sin(t*2.7)*rng.uniform(1.4,4.8,n)[:,None]
    pts[:,:,1]+=rng.normal(size=n)[:,None]*2.36*t**1.5
    pts[:,:,2]+=rng.normal(size=n)[:,None]*1.69*t
    r*=(1-.7*crown[:,None])
    r*=(1-.72*edge[:,None])*rng.uniform(.72,1.14,n)[:,None]
    commit(o,pts,r,.66,.82)

def breeze(o):
    """Silvers flutter with a gust or a nod. Position after the surface
    binding means a moving head slips through the air. Keep roots fixed."""
    import base as B
    g=bpy.data.node_groups.new('BALD_Baby hairs','GeometryNodeTree')
    for io in ['INPUT','OUTPUT']:
        g.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    n=g.nodes.new
    a=n('NodeGroupInput');b=n('NodeGroupOutput')
    shift=n('GeometryNodeSetPosition')
    feed(g,shift.inputs[0],a.outputs[0]);feed(g,b.inputs[0],shift.outputs[0])
    pos=n('GeometryNodeInputPosition');length=n('GeometryNodeSplineParameter')
    noise=n('ShaderNodeTexNoise');noise.noise_dimensions='4D'
    feed(g,noise.inputs['Vector'],pos.outputs[0])
    noise.inputs['Scale'].default_value=5.8
    noise.inputs['Detail'].default_value=1.7
    noise.inputs['Roughness'].default_value=.48
    for f,global_frame in B.frames():
        noise.inputs['W'].default_value=global_frame*.018
        noise.inputs['W'].keyframe_insert('default_value',frame=f)
    centre=assets._vmath(g,'SUBTRACT',noise.outputs['Color'],(.42 if B.STATE=='D' else .57,.49,.46)).outputs[0]
    force=assets._vmath(g,'MULTIPLY',centre,(.0083,.004,.0048)).outputs[0]
    factor=assets._math(g,'POWER',length.outputs['Factor'],1.62)
    move=n('ShaderNodeVectorMath');move.operation='SCALE'
    feed(g,move.inputs[0],force);feed(g,move.inputs['Scale'],factor)
    feed(g,shift.inputs['Offset'],move.outputs[0])
    o.modifiers.new('BALD_Breeze','NODES').node_group=g

# Counts of isolated hairs outside the main fringe. Most are short enough
# to show only where they catch the sun against the cheek contour.
WHISKERS=4940
FLUFF=2510
WISPS=372
def day_growth(body,rng):
    surf=hk._Surface(body)
    E=hk._smooth
    c=surf.co[surf.tv].mean(1)*1.e3
    x,y,z=c.T
    a=np.abs(x)
    clean=surf.body_tri & ~(surf.groups['lips'][surf.tv]>.35).any(1)
    top=1548+55*E(29,80,a)
    w=E(1496,1511,z)*E(top,top-10,z)*E(-52,-75,y)
    w*=E(0,9,1549-z)+E(32,39,a)
    w*=1-.61*E(65,79,a)
    # Thin wisps in advance of the horseshoe, fine stubble over the crown.
    retreat=z-1690.+.04*x+.052*(y+34)+np.sin(.42*x)*.82
    halo=E(-20,5,retreat)*E(1749,1702,z)*E(-91,-60,y)
    tuft=E(-14,-1,retreat)*E(22,2,retreat)*E(-97,-66,y)
    t=np.linspace(0,1,4)[None,:,None]
    curves=[]
    for prob,n,style in [(w,WHISKERS,0),(halo,FLUFF,1),(tuft,WISPS,2)]:
        pts,nrm,uv,tri,bc=surf.sample(prob*clean,n,rng)
        N=hk._unit(nrm)
        if style==0:
            lengths=rng.uniform(.00035,.00121,n)*(1.11-.37*E(32,68,np.abs(pts[:,0])*1000))
            lengths+=np.minimum(.002,rng.exponential(.00024,n))
            lay=np.array([0.,-.33,-.9])+rng.normal(0.,.28,(n,3))
            out=hk._unit(lay+.8*N)
            width=rng.uniform(.73,1.32,n)
        else:
            lengths=rng.uniform(.001,.0035,n) if style==1 else rng.uniform(.006,.015,n)
            lay=np.stack((.57*np.sign(pts[:,0]),np.ones(n)*.78,-.33*np.ones(n)),axis=1)
            tangent=hk._unit(lay-(lay*N).sum(1,keepdims=True)*N)
            out=hk._unit(tangent+N*rng.uniform(.12,.48,(n,1))+rng.normal(0,.19,(n,3)))
            width=rng.uniform(.27,.81,n) if style==1 else rng.uniform(.52,1.02,n)
        open_up=np.maximum(.29-(N*out).sum(1,keepdims=True),0)
        out=hk._unit(out+N*open_up)
        d=out[:,None,:]*t+N[:,None,:]*(.17*np.sin(t*2.9))
        v=pts[:,None,:]+d*lengths[:,None,None]
        curves.append((v,uv,width))
    mat=hk._hair_material('BALD_Silvered regrowth','grey',.67,.39)
    pts,uv,width=[np.concatenate(v,axis=0) for v in zip(*curves)]
    ob=hk._curves_object('BALD_Fine regrowth',body,pts,uv,.000042,.000008,mat,width)
    dest=body.users_collection[0]
    if dest not in ob.users_collection:dest.objects.link(ob)
    if bpy.context.scene.collection in ob.users_collection:bpy.context.scene.collection.objects.unlink(ob)
    # Give the beard draughts of darker whiskers between the silver.
    q,rad,_=strands(ob)
    commit(ob,q,rad,.92,.68)

def finish(arm):
    parts=hk.parts(arm)
    rng=np.random.default_rng(SEED)
    moustache(parts['beard'],rng)
    eyebrows(parts['brows'],rng)
    fringe(parts['hair'],rng)
    breeze(parts['hair'])
    day_growth(parts['body'],rng)
    from region_bald_weather import weather
    weather(arm,parts)

def wet_rims(arm):
    """A thin bead where the lower lid turns into the globe. Build on
    the two edges of the lid rather than the eyeball, so the margin can
    track all of the same shape keys through a squint, smile or blink."""
    body=hk.parts(arm)['body']
    m=body.data
    # The inner and outer edges of the human kit lower lid, on the left.
    inside=[7770,7771,7764,7763,7762,7761,7760,7759,7758,7757,7756,7755]
    outside=[7770,13362,13378,13367,13368,13370,13372,13373,13374,13366,13375,7755]
    P=hk._np_co(m)
    def mirror(idx):
        dest=P[idx]*np.array([-1.,1.,1.])
        return [int(np.argmin(np.linalg.norm(P-v,axis=1))) for v in dest]
    steps=8
    spans=[];offsets=[];faces=[]
    for sign in (1,-1):
        a,b=(inside,outside) if sign==1 else (mirror(inside),mirror(outside))
        for i,(q,r) in enumerate(zip(a,b)):
            amp=max(.04,min(1.,.72*i,.68*(len(a)-1-i)))
            w=.44+.09*math.sin(i*.74)
            for j in range(steps):
                t=j*2*math.pi/steps
                h=.10+.32*math.sin(t)
                dp=.06-.39*math.cos(t)
                u=len(spans)
                if i:
                    nxt=u+1 if j+1<steps else u+1-steps
                    face=(u-steps,nxt-steps,nxt,u)
                    faces.append(face[::-1] if sign>0 else face)
                spans.append((q,r,w))
                offsets.append((.0,.001*dp*amp,.001*h*amp))
    q,r,w=np.array(spans).T
    q=q.astype(int);r=r.astype(int);wt=w[:,None]
    def coords(co):
        return co[q]*(1-wt)+co[r]*wt+np.asarray(offsets)
    mesh=bpy.data.meshes.new('BALD_Lid margins')
    mesh.from_pydata(coords(P).tolist(),[],faces)
    mesh.update()
    obj=bpy.data.objects.new(mesh.name,mesh)
    body.users_collection[0].objects.link(obj)
    obj.parent=body.parent
    for f in mesh.polygons:f.use_smooth=True
    groups={}
    for j,(l,h,amount) in enumerate(spans):
        sums={}
        for i,v in [(l,1-amount),(h,amount)]:
            for g in m.vertices[i].groups:
                name=body.vertex_groups[g.group].name
                if name in arm.data.bones:sums[name]=sums.get(name,0)+g.weight*v
        for name,val in sums.items():
            if name not in groups:groups[name]=obj.vertex_groups.new(name=name)
            groups[name].add([j],val,'REPLACE')
    # Reuse the face's baked action so the lid tracks on the farm.
    src=m.shape_keys
    co=np.empty_like(P,dtype='f')
    for k in src.key_blocks:
        key=obj.shape_key_add(name=k.name,from_mix=False)
        k.data.foreach_get('co',co.ravel())
        key.data.foreach_set('co',coords(co).astype('f').ravel())
        key.value=k.value
    act=mesh.shape_keys.animation_data_create()
    act.action=src.animation_data.action
    act.action_slot=src.animation_data.action_slot
    mod=obj.modifiers.new('BALD_lids','ARMATURE');mod.object=arm
    sub=obj.modifiers.new('BALD_Smooth','SUBSURF')
    sub.levels=sub.render_levels=1
    mat=bpy.data.materials.new('BALD_Tear line');mat.use_nodes=True
    p=hk._principled(mat)
    p.inputs['Base Color'].default_value=(*rgb('D8947E'),1)
    p.inputs['IOR'].default_value=1.36
    p.inputs['Transmission Weight'].default_value=.49
    p.inputs['Roughness'].default_value=.068
    p.inputs['Coat Weight'].default_value=.57
    p.inputs['Coat Roughness'].default_value=.079
    mesh.materials.append(mat)
