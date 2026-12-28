"""Lucia's hands. Unpainted keratin, creases mapped in palm coordinates,
raised tendons. Functions here work in the rig's neutral pose in mm.
"""
import bpy
import math
import numpy as np
from mathutils import Vector as V
import humankit as hk
from region_teal_portrait import Pencil,data,setdata,image
from region_teal_cloth import Detail

PREFIX='TEAL_'
SEED=7907
NAIL_COUNT=10
NAIL_AROUND=40
CREASES=3
PX=8
WIDTH=256
HEIGHT=184
ORIGIN=np.array([146.,84.])

def vec(v):
    return np.asarray(v,dtype=float)
def length(v):
    return np.linalg.norm(v,axis=-1)
def unit(v):
    return v/np.maximum(length(v)[...,None],1e-9)
def fade(x):
    x=x.clip(0,1)
    return x*x*(3-2*x)
def outer(co,faces):
    # Positions of surviving points after one Catmull-Clark step.
    a=faces.ravel()
    b=np.roll(faces,1,axis=1).ravel()
    n=np.bincount(a,minlength=len(co)).clip(1)[:,None]
    d=np.zeros_like(co)
    np.add.at(d,a,co[b]+np.repeat(co[faces].mean(1),4,axis=0))
    return co*(1.-2./n)+d/(n*n)

def nail_material():
    m=bpy.data.materials.new(PREFIX+'Keratin')
    m.use_nodes=True
    c=Pencil(m)
    x,y,z=c.split(c.attr(PREFIX+'Nail_bed').outputs['Vector'])
    coord=c.node('CombineXYZ')
    c.put(coord.inputs,(c.product(y,18),c.product(x,1.3),c.product(z,.9)))
    grooves=c.node('TexNoise')
    grooves.inputs['Scale'].default_value=2.35
    grooves.inputs['Detail'].default_value=2.
    c.link(coord.outputs[0],grooves.inputs['Vector'])
    ridges=grooves.outputs[0]
    # x runs from the root at -1 to the free edge at +1.
    v=c.product(y,y)
    boundary=c.calc('ADD',c.calc('ADD',x,c.product(v,.297)),c.linear(ridges,.046,-.023))
    cut=c.limit(c.linear(boundary,15,-12.88))
    crescent=c.limit(c.linear(c.calc('ADD',x,c.product(v,.61)),-6.1,-4.25))
    side=c.limit(c.linear(v,1.13,.0))
    pink=c.mix('MIX',c.limit(c.linear(x,.34,.42)),(.617,.288,.253,1),(.566,.273,.231,1))
    pink=c.mix('MIX',side,pink,(.44,.215,.179,1))
    # Translucent lunula, narrow bed of vessels before the free edge,
    # and a pale dry fringe beside the proximal fold. A faint trace
    # of worked-in dirt lodges under the outer two corners.
    edge=c.calc('ADD',c.product(x,x),c.product(v,.81))
    fold=c.product(c.limit(c.linear(edge,12.,-9.50)),c.limit(c.linear(x,-1.9,.63)))
    clean=c.limit(c.linear(boundary,18.,-12.31))
    reach=c.product(clean,c.linear(cut,-1.,1.))
    soil=c.product(reach,c.limit(c.linear(v,3.44,-.583)))
    pink=c.mix('MIX',c.product(crescent,.68),pink,(.826,.62,.503,1))
    pink=c.mix('MULTIPLY',reach,pink,(1.064,.90,.895,1))
    pink=c.mix('MULTIPLY',soil,pink,(.688,.682,.668,1))
    pink=c.mix('MIX',c.product(fold,.42),pink,(.703,.481,.399,1))
    pink=c.mix('MIX',cut,pink,(.734,.581,.536,1))
    c.send('Base Color',c.mix('MULTIPLY',1.,pink,c.linear(ridges,.19,.905)))
    p=c.p
    c.send('Roughness',c.calc('ADD',c.linear(ridges,.25,.141),c.product(fold,.13)))
    p.inputs['IOR'].default_value=1.51
    p.inputs['Coat Weight'].default_value=.46
    p.inputs['Coat Roughness'].default_value=.174
    p.inputs['Subsurface Weight'].default_value=.42
    p.inputs['Subsurface Scale'].default_value=.00051
    p.inputs['Subsurface Radius'].default_value=(1.,.44,.26)
    bump=c.node('Bump')
    bump.inputs['Distance'].default_value=.000053
    bump.inputs['Strength'].default_value=.44
    c.link(ridges,bump.inputs['Height'])
    c.send('Normal',bump.outputs[0])
    return m

def nails(arm,coll,body,rig):
    rng=np.random.default_rng(SEED)
    co=hk._np_co(body.data)*1000
    nail=hk._vgroups(body,['fingernails'])['fingernails']>.5
    faces=np.asarray([p.vertices[:] for p in body.data.polygons if len(p.vertices)==4])
    smooth=outer(co,faces)
    obj=Detail(arm,coll,'Short_nails',[nail_material()])
    local=[]
    for side in 'LR':
        f=rig.fingers[side]
        ids=np.where(nail & (co[:,0]*(1 if side=='L' else -1)>0))[0]
        last=[f[nm][-1] for nm in hk._FINGERS]
        ends=np.asarray([rig.tail[bone] for bone in last])*1000
        which=np.argmin(length(co[ids,None,:]-ends[None,:,:]),axis=1)
        for j,bone in enumerate(last):
            # Fit a low convex cap to the nail bed, extending the plate
            # only a fraction of a millimetre beyond the fingerprint.
            sample=smooth[ids[which==j]]
            center=sample.mean(0)
            _,_,basis=np.linalg.svd(sample-center,full_matrices=False)
            x,_,n=basis
            if x@vec(rig.tail[bone]-rig.head[bone])<0:x=-x
            if n@vec(rig.hand[side]['dorsal'][hk._FINGERS[j]])<0:n=-n
            y=np.cross(n,x)
            a,b,d=(sample-center)@x,(sample-center)@y,(sample-center)@n
            k=np.linalg.lstsq(np.array([np.ones_like(a),a,b,a*b,a*a,b*b]).T,d,rcond=None)[0]
            length0=(max(a)-min(a))*.50
            width0=(max(b)-min(b))*.504
            middle=(max(a)+min(a))*.5+.21
            height=rng.uniform(.298,.381)
            bias=rng.uniform(-.065,.065)
            prev=None
            for radius,relief in [(.001,1.),(.29,1.),(.58,.97),(.77,.86),(.91,.67),(.972,.51),(1,.28),(1.003,-.14),(.979,-.52),(.002,-.68)]:
                row=[]
                for i in range(NAIL_AROUND):
                    ang=math.tau*i/NAIL_AROUND
                    X,Y=math.cos(ang),math.sin(ang)
                    power=2.71+.59*X+.17*math.sin(j+side.count("L"))
                    norm=(abs(X)**power+abs(Y)**power)**(-1/power)
                    X*=norm*radius;Y*=norm*radius
                    A=X*length0+middle+bias*Y+.167*max(X,0)*(1-Y*Y)
                    D=Y*width0*(1-.064*X)
                    h=k@[1,A,D,A*D,A*A,D*D]+height*relief
                    h+=.085*max(0,X)**3-.094*max(-X,0)**2-.071*Y*Y
                    v=center+x*A+y*D+n*h
                    row.append(obj.point(V(v*.001),{bone:1.}))
                    local.append((X,Y,j))
                if prev:obj.strip(prev,row,rev=True)
                prev=row
    o=obj.done()
    at=o.data.attributes.new(PREFIX+'Nail_bed','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',local)

class Relief:
    """Small strokes in millimetres. Colour, occlusion and signed relief."""
    def __init__(self,rng):
        self.rng=rng
        self.pix=np.zeros((HEIGHT*PX,WIDTH*PX,4),np.float32)
        self.pix[:]=(.224,0.,.44,1.)
        self.u=np.arange(WIDTH*PX,dtype=np.float32)/PX-ORIGIN[0]
        self.v=np.arange(HEIGHT*PX,dtype=np.float32)/PX-ORIGIN[1]
    def patch(self,center,axis,ex,ey):
        u,v=self.u,self.v
        dx=ex*abs(axis[0])+ey*abs(axis[1])
        dy=ex*abs(axis[1])+ey*abs(axis[0])
        i=slice(max(0,int((center[0]+ORIGIN[0]-dx)*PX)),int((center[0]+ORIGIN[0]+dx)*PX)+1)
        j=slice(max(0,int((center[1]+ORIGIN[1]-dy)*PX)),int((center[1]+ORIGIN[1]+dy)*PX)+1)
        x=u[None,i]-center[0];y=v[j,None]-center[1]
        return (self.pix[j,i],x*axis[0]+y*axis[1],y*axis[0]-x*axis[1])
    def joint(self,center,axis,scale,which,level):
        q,x,y=self.patch(center,axis,18,16)
        u=self.rng.uniform
        # Reds pool around flex lines and to either side of an extended joint.
        x=x/scale;y=y/scale
        edge=np.exp(-((x/6.3)**2+(y/8.7)**2))
        minor=np.exp(-((x/3.5)**2+(y/5.2)**2))
        q[:,:,0]+=(.57*edge-.24*minor)*level
        q[:,:,2]+=(.121*minor-.028*edge)*level
        q[:,:,1]+=(.086*edge-.083*minor)*level
        # Crosswise arcs, compressed at the sides and interrupted near centre.
        for j in range(CREASES+8):
            main=j<CREASES
            span=u(5.3,8.7) if main else u(1.5,4.4)
            width=u(.215,.405) if main else u(.068,.185)
            mid=u(-1.59,1.59) if main else u(-6.1,6.1)
            at=(j-1)*u(1.47,2.16)+u(-.34,.34) if main else u(-4.8,4.8)
            lean=u(-.16,.19);bend=u(.011,.047)
            phi=u(0,math.tau)
            dist=x+at-lean*y-bend*y*y+.16*np.sin(y*u(.4,.78)+phi)+.068*np.sin(y*2.16+phi)
            width=width*(.97+.23*np.sin(y*1.27+phi))
            lengthwise=np.exp(-((y-mid)/span)**4)
            sweep=lengthwise*np.exp(-(dist/width)**2)
            sides=lengthwise*np.exp(-((abs(dist)-width*1.53)/(.13+width))**2)
            fac=(u(.78,1.06) if main else u(.31,.68))*level
            q[:,:,2]+=fac*(.062*sides-.222*sweep)
            q[:,:,1]+=fac*(.59*sweep-.062*sides)
            q[:,:,0]+=fac*(.117*sweep)
        # Fainter crossing wrinkles break up parallel folds.
        for j in range(6):
            d=y-x*u(-1.96,1.96)+u(-7,7)
            r=edge*np.exp(-(d/u(.09,.224))**2)
            q[:,:,2]-=.084*r*level
            q[:,:,1]+=.092*r*level
    def tendon(self,start,end,level):
        axis=unit(end-start)
        dl=length(end-start)
        q,x,y=self.patch((start+end)*.5,axis,dl*.63,13.)
        f=fade(.5-x/dl)
        w=2.69+f*.89
        along=fade((dl*.5-abs(x))/(.26*dl))
        ridge=np.exp(-(y/w)**2)*along
        q[:,:,2]+=level*.29*ridge
        q[:,:,0]-=level*.03*ridge
        q[:,:,1]+=level*.061*(np.exp(-(y/(w*1.83))**2)*along-ridge)
    def vein(self,guide,weight):
        # A branch curves shallowly into the surface before the wrist.
        pts=np.asarray(guide)
        lo=pts.min(0)-9;hi=pts.max(0)+9
        q,x,y=self.patch((hi+lo)*.5,vec([1.,0.]),*((hi-lo)*.5))
        x+=(hi[0]+lo[0])*.5;y+=(hi[1]+lo[1])*.5
        at=np.interp(x,pts[:,0],pts[:,1])
        d=y-at-.31*np.sin(.33*x+at*.25)-.52*np.sin(.093*x)
        w=1.55+.23*np.sin(.18*x)
        along=fade((x-pts[0,0])/16)*fade((pts[-1,0]-x)/9)
        q[:,:,0]-=.197*weight*along*np.exp(-(d/(w*1.53))**2)
        q[:,:,2]+=.212*weight*along*np.exp(-(d/w)**2)
    def bridge(self,pts,axis):
        # Fold beside the base of the nail.
        q,x,y=self.patch(pts,axis,9.,6.)
        e=np.exp(-((x-.092*y*y+.67)/.43)**2-(y/3.7)**4)
        q[:,:,0]+=.205*np.exp(-((x-.39)/4)**2-(y/5.42)**2)
        q[:,:,1]+=.31*e
        q[:,:,2]+=.117*np.exp(-((x-.081*y*y+1.2)/.69)**2-(y/4)**4)-.137*e

def hands(arm,body,rig):
    m=body.data
    co=hk._np_co(m)
    normals=data(m.vertices,'normal',3)
    rng=np.random.default_rng(SEED+3)
    coords=np.zeros_like(co)
    ventral=np.zeros_like(co)
    coords[:,:2]=.002
    delta=np.zeros_like(co)
    tiles=[]
    for si,side in enumerate('LR'):
        H=rig.hand[side]
        basis=np.array([H['f0'],H['a0'],H['pn0']]).T
        grip=np.asarray(H['grip'])
        def proj(p):
            return ((np.asarray(p)-grip)@basis*1000)[...,:2]
        local=(co-grip)@basis*1000
        uv=local[:,:2]
        active=(length(local)<149)&(local[:,0]>-135)
        sign=normals@(-np.array(H['pn0']))
        back=fade((sign+.32)/.89)*fade((local[:,0]+135)/47.)*active
        tile=Relief(rng)
        wrist=proj(H['W0'])
        for i,nm in enumerate(hk._FINGERS):
            bone=rig.fingers[side][nm]
            p=[rig.head[b] for b in bone]+[rig.tail[bone[-1]]]
            nail_dir=H['dorsal'][nm]
            # Project the actual dorsal surface above each bone pivot.
            width=(.95,.99,1.03,.96,.79)[i]
            for j in range(3):
                if i==0 and j==0:continue
                out=nail_dir.lerp(-H['pn0'],(.81,.38,.15)[j] if i else .13)
                radius=(.0105,.0083,.0068)[j]*width
                pt=proj(p[j]+out.normalized()*radius)
                axis=unit(proj(p[j+1])-proj(p[max(0,j-1)]))
                tile.joint(pt,axis,width*(1.25,1.,.83)[j],i,(.52,.932,.74)[j]*(.84 if not i else 1.))
                if j==0:
                    start=wrist+(pt-wrist)*.057
                    end=pt
                    tile.tendon(start,end,1.)
                    ax=unit(end-start)
                    t=(uv-start)@ax/length(end-start)
                    d=(uv-start)@np.array([-ax[1],ax[0]])
                    tendon=np.exp(-(d/(3.69+1.17*(1.-np.clip(t,0,1))))**2)
                    gain=tendon*fade(t*3.2)*fade((1.04-t)*5.)
                    peak=np.exp(-((t-.985)/.123)**2-(d/5.56)**2)
                    change=(.00128*gain+.00085*peak)*back
                    delta+=change[:,None]*(-np.array(H['pn0']))
            axis=unit(proj(p[3])-proj(p[2]))
            tile.bridge(proj(p[2]+nail_dir*.006)+(proj(p[3])-proj(p[2]))*.44,axis)
            if not i:
                tv=length(co-np.asarray(p[2]))
                mask=fade((.048-tv)/.023)
                back=back*(1.-mask)+fade((normals@np.asarray(nail_dir)+.27)/.74)*mask
        tile.vein([(-127,10),(-89,13),(-72,13),(-57,16),(-48,15),(-34,12),(-14,15),(13,9)],.88)
        tile.vein([(-67,18),(-53,14),(-41,6),(-35,4),(-28,-3),(-24,-9),(-19,-11),(-8,-12),(8,-21)],.7)
        tile.vein([(-101,-10),(-65,-13),(-54,-13),(-45,-15),(-30,-10),(-15,-11)],.66)
        tile.vein([(-121,-22),(-87,-22),(-60,-27),(-42,-22),(-32,-25),(-17,-23),(-4,-29)],.71)
        coords[active,:2]=((uv[active]+ORIGIN)/np.array([WIDTH,HEIGHT])+[0,si])*[1.,.5]
        coords[active,2]=back[active]
        ventral[active,:2]=(uv[active]+ORIGIN)/np.array([WIDTH,HEIGHT])
        ventral[active,2]=(fade((-sign+.21)/.86)*fade((local[:,0]+124.)/27.))[active]
        tiles.append(tile.pix)
    # Local height on the dorsal surface only. Keep the pad contacts unchanged.
    for k in m.shape_keys.key_blocks:
        setdata(k.data,'co',data(k.data,'co',3)+delta)
    at=m.attributes.new(PREFIX+'Dorsal','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',coords)
    skin=Pencil(m.materials[0])
    # Soften the uniform grain in the kit while retaining pores in glancing light.
    for n in skin.tree.nodes:
        if n.type!='BUMP':continue
        d=n.inputs['Distance']
        if abs(d.default_value-.00028)<1e-7:d.default_value=.000117
        if abs(d.default_value-.0005)<1e-7:d.default_value=.000218
    v=skin.attr(at.name).outputs['Vector']
    _,_,back=skin.split(v)
    tex=skin.node('TexImage')
    tex.image=image('Palms',np.clip(np.concatenate(tiles),0,1));tex.extension='EXTEND'
    skin.link(v,tex.inputs[0])
    red,line,height=skin.split(tex.outputs[0])
    flush=skin.limit(skin.linear(red,1.44,-.32))
    vein=skin.limit(skin.linear(red,-4.12,.91))
    skin.color('MULTIPLY',skin.product(vein,back),(.818,.964,1.019,1))
    skin.color('MULTIPLY',skin.product(flush,back),(1.048,.652,.576,1))
    skin.color('MULTIPLY',skin.product(line,back),(.45,.318,.298,1))
    skin.bump(skin.product(skin.linear(height,1.,-.44),back),.81,.00154)

    at=m.attributes.new(PREFIX+'Palm','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',ventral)
    u=skin.attr(at.name).outputs['Vector']
    front=skin.split(u)[2]
    tx=skin.node('TexImage')
    tx.image=palm_lines(rig)
    tx.extension='CLIP'
    skin.link(u,tx.inputs[0])
    lines=skin.product(front,tx.outputs[0])
    skin.color('MULTIPLY',lines,(.774,.595,.558,1))
    skin.bump(lines,.51,.000391,True)

def palm_lines(rig):
    # Thenar crease curves round the thumb pad. Crosswise creases below the
    # fingers and wrist form in the deeper skin to either side of the bones.
    grid=Relief(np.random.default_rng(SEED))
    rng=np.random.default_rng(SEED+9)
    grid.pix[:,:,0:3]=0
    def stroke(points,w,d,jitter=1.):
        pts=vec(points)
        lo=pts.min(0)-3;hi=pts.max(0)+3
        q,x,y=grid.patch((hi+lo)*.5,vec([1.,0.]),*((hi-lo)*.5))
        x+=(hi[0]+lo[0])*.5;y+=(hi[1]+lo[1])*.5
        a=rng.uniform(-3.,3.)
        x+=jitter*(.21*np.sin(.39*y+a)+.071*np.sin(1.8*y))
        y+=jitter*(.19*np.sin(.41*x-a)+.062*np.sin(1.73*x))
        dist=x*0+1e4
        for p,v in zip(pts,np.diff(pts,axis=0)):
            eta=((x-p[0])*v[0]+(y-p[1])*v[1])/(v@v)
            t=eta.clip(0,1)
            off=(x-p[0]-t*v[0])**2+(y-p[1]-t*v[1])**2
            dist=np.minimum(dist,off)
        ends=np.minimum((x-pts[0,0])**2+(y-pts[0,1])**2,(x-pts[-1,0])**2+(y-pts[-1,1])**2)
        k=fade(ends/(w*21.))*d
        groove=k*np.exp(-dist/(w*(1.+.13*np.cos(.36*x-.18*y)))**2)
        q[:,:,0]=np.maximum(q[:,:,0],groove)
    for path,w,depth in [
       ([[-67,-3],[-58,2],[-44,4],[-29,3],[-20,6],[-12,11],[-7,19],[-6,31]],.49,.83),
       ([[-68,-17],[-44,-9],[-33,-7],[-26,-2],[-18,10]],.224,.5),
       ([[-27,-31],[-20,-22],[-14,-8],[-10,6],[-7,20],[-5,30]],.42,.91),
       ([[-12,-41],[-9,-31],[-1,-18],[1,-6],[-1,7],[-5,14]],.457,.86),
       ([[-37,30],[-20,27],[-10,22],[-7,19]],.28,.56),
       ([[-54,22],[-48,12],[-39,8],[-30,7]],.237,.3),
       ([[-77,-33],[-74,-17],[-72,1],[-74,20],[-80,43]],.535,.74),
       ([[-85,-29],[-81,-17],[-79,2],[-83,27]],.39,.81),
       ([[-91,-23],[-88,-3],[-90,13],[-94,32]],.26,.48)]:
        stroke(path,w,depth)
    for j in range(36):
        u,v=rng.uniform(-55,-4),rng.uniform(-33,33)
        t=rng.uniform(-math.pi,math.pi)
        h=rng.uniform(5.,16)
        stroke([[u,v],[u+h*math.cos(t),v+h*math.sin(t)]],rng.uniform(.084,.197),.34)
    H=rig.hand['L']
    basis=np.array([H['f0'],H['a0']]).T
    for i,nm in enumerate(hk._FINGERS):
        bones=rig.fingers['L'][nm]
        for j,bone in enumerate(bones):
            p=(vec(rig.head[bone])-vec(H['grip']))@basis*1000
            a=unit(vec(rig.tail[bone]-rig.head[bone])@basis)
            p-=a*(4 if j else 2.1)
            b=vec([-a[1],a[0]])
            for off in [-1.,.95]:
                stroke([p+a*(off+t*t*1.13)+b*(8.35*t) for t in np.linspace(-1,1,8)],.312,.72,.56)
    grid.pix[:,:,1:3]=grid.pix[:,:,:1]
    return image('Life_line',grid.pix)

def vellus(coll,body):
    # Short light-coloured hairs settle back along the arm. A finer patch of
    # facial vellus catches very low light at the cheek and chin silhouette.
    rng=np.random.default_rng(SEED+18)
    surface=hk._Surface(body)
    mid=surface.co[surface.tv].mean(1)
    x,y,z=mid[:,0],mid[:,1],mid[:,2]
    face=surface.body_tri&(z>1.479)&(z<1.565)&(y<-.066)&((abs(x)>.031)|(z<1.496))
    arm=surface.body_tri&(abs(x)>.281)&(abs(x)<.418)&(z>1.006)
    mat=hk._hair_material(PREFIX+'Fine_gold','dark_blond',0.,.49)
    for name,mask,N,width,extent in [
      ('Cheeks',face,2300,.000010,.00096),('Forearms',arm,6400,.000018,.0048)]:
        p,n,uv,tri,bc=surface.sample(mask.astype(float),N,rng)
        side=np.sign(p[:,0])
        direction=np.stack([side*(.38 if name=='Forearms' else .18),side*0+(-.48 if name=='Forearms' else .21),side*0-.82],1)
        direction+=rng.normal(0,.33,direction.shape)
        tangent=unit(direction-n*(direction*n).sum(1)[:,None])
        t=np.linspace(0.,1.,4)[None,:,None]
        l=rng.uniform(.4,1.15,(len(p),1,1))*extent
        pts=p[:,None,:]+l*(t*tangent[:,None,:]+(.56*t-.283*t*t)*n[:,None,:])
        ob=hk._curves_object(PREFIX+name,body,pts,uv,width,width*.175,mat)
        coll.objects.link(ob)
        bpy.context.scene.collection.objects.unlink(ob)

def make(arm,coll,P):
    rig=hk._rig(arm);body=P['body']
    nails(arm,coll,body,rig)
    vellus(coll,body)
    hands(arm,body,rig)

def shaft_gauge(B):
    # The pressure field follows the same rigid handle track as the knife.
    # Elliptical sections in millimetres, measured at the contact patches.
    # This surface is only for distance queries. It never renders.
    profile=[(-175,7.2,8.4),(-173.4,11.43,12.72),(-172,12.13,13.18),
        (-169,12.25,13.31),(-162,11.97,13.18),(-145,11.59,12.8),
        (-125,12.,13.),(-108,11.93,12.94),(-98,11.50,12.55),
        (-90,11.8,12.6),(-89,11.56,12.39),(-88,12.01,12.96),
        (-86,12.02,12.93),(-79,12.05,12.81),(-76,12.07,12.83),
        (-75,11.21,12.21)]
    n=52
    verts=[];faces=[]
    for k,(y,w,h) in enumerate(profile):
        for i in range(n):
            theta=math.tau*i/n
            verts.append((w*.001*math.cos(theta),.001*y,B.KNIFE_HANDLE[2]-.001*h*math.sin(theta)))
            if k:
                a=(k-1)*n+i
                b=(k-1)*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(len(verts)-n,len(verts))))
    m=bpy.data.meshes.new(PREFIX+'Grip_gauge')
    m.from_pydata(verts,[],faces);m.update()
    obj=bpy.data.objects.new(m.name,m)
    bpy.data.collections['TEAL'].objects.link(obj)
    obj.hide_render=True
    obj.display_type='WIRE'
    obj.hide_set(True)
    return B.bake(obj,B.knife)

def seat_handle(body):
    """Allow the bent finger pads to flatten around the actual oval shaft.
    The shaft also rolls from wood to ferrule in her fist. Work on the
    skinned right hand only and ease out when the knife is set down.
    """
    import base as B
    if B.SID not in ('S4','S5','S6'):return
    obj=shaft_gauge(B)
    nt=bpy.data.node_groups.new(PREFIX+'Shaft_pressure','GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    link=nt.links.new
    def node(n,x,y):
        k=nt.nodes.new(n);k.location=(x,y)
        return k
    p=node('GeometryNodeInputPosition',-1040,10).outputs[0]
    src=node('GeometryNodeObjectInfo',-1040,330)
    src.transform_space='RELATIVE'
    src.inputs['Object'].default_value=obj
    near=node('GeometryNodeProximity',-810,330)
    near.target_element='FACES'
    link(src.outputs['Geometry'],near.inputs['Geometry'])
    link(p,near.inputs['Sample Position'])
    def vector(op,x,y,a,b):
        k=node('ShaderNodeVectorMath',x,y)
        k.operation=op
        link(a,k.inputs[0]);link(b,k.inputs[3 if op=='SCALE' else 1])
        return k.outputs['Vector']
    def op(name,x,y,a,b):
        k=node('ShaderNodeMath',x,y)
        k.operation=name
        for j,v in enumerate([a,b]):
            if isinstance(v,bpy.types.NodeSocket):link(v,k.inputs[j])
            else:k.inputs[j].default_value=v
        return k.outputs[0]
    delta=vector('SUBTRACT',-530,330,near.outputs['Position'],p)
    ramp=node('ShaderNodeMapRange',-530,-50)
    ramp.interpolation_type='SMOOTHSTEP'
    ramp.clamp=True
    link(near.outputs['Distance'],ramp.inputs['Value'])
    for j,v in enumerate((.004,.025,1.,0.)):ramp.inputs[j+1].default_value=v
    squeeze=node('ShaderNodeValue',-510,-360)
    for f,g in B.frames():
        squeeze.outputs[0].default_value=.00339+.00093*(1.-B.ease(g,350,367)+B.ease(g,423,431))
        squeeze.outputs[0].default_value*=1.-B.ease(g,438,441)
        squeeze.outputs[0].keyframe_insert('default_value',frame=f)
    dist=near.outputs['Distance']
    fraction=op('DIVIDE',-294,-246,squeeze.outputs[0],op('MAXIMUM',-509,-530,dist,.000001))
    weight=op('MULTIPLY',108,-95,ramp.outputs[0],op('MINIMUM',-95,-242,fraction,1.))
    shift=vector('SCALE',310,10,delta,weight)
    hand=node('GeometryNodeInputNamedAttribute',70,302)
    hand.data_type='FLOAT'
    hand.inputs['Name'].default_value=PREFIX+'Right_hand'
    warp=node('GeometryNodeSetPosition',535,477)
    link(node('NodeGroupInput',310,536).outputs[0],warp.inputs['Geometry'])
    link(hand.outputs['Attribute'],warp.inputs['Selection'])
    link(shift,warp.inputs['Offset'])
    link(warp.outputs[0],node('NodeGroupOutput',760,477).inputs[0])
    for o in [body,bpy.data.objects.get(PREFIX+'Short_nails')]:
        if not o:continue
        m=o.data
        at=m.attributes.new(PREFIX+'Right_hand','FLOAT','POINT')
        xyz=data(m.vertices,'co',3)
        at.data.foreach_set('value',(xyz[:,0]<-.348).astype(np.float32))
        o.modifiers.new(nt.name,'NODES').node_group=nt
