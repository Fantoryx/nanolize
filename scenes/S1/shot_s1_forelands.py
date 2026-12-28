"""Two low alluvial bars and the end of the egret thicket. Shared scans,
moving fronds and live reed prototypes with the rest of this bank.
"""
import bpy, base
import numpy as np
import math
from random import Random
from mathutils import Vector as V, Matrix
from shot_s1_marks import AOUTLINE, BOUTLINE, APALMS, BPALMS
from shot_s1_flush import REED_TAIL, SKEIN, smooth

W=base.WATER_Z

class Spit:
    def __init__(self, outline, small, rng):
        self.outline=outline
        self.small=small
        self.reach=np.ptp(outline,axis=0)[0]>150.
        self.low=np.min(outline,axis=0)-3.
        self.high=np.max(outline,axis=0)+3.
        self.rng=rng
    def relief(self,x,y):
        # Signed distance to waterline, modulated by branching runnels.
        a,b=self.outline[-1]
        inside=np.zeros_like(x,dtype=bool)
        d2=np.full_like(x,1.e6,dtype=float)
        for c,d in self.outline:
            vx,vy=c-a,d-b
            ins=((b>y)!=(d>y))&(x<a+(y-b)*vx/(vy+1.e-20))
            inside^=ins
            t=np.clip(((x-a)*vx+(y-b)*vy)/(vx*vx+vy*vy),0.,1.)
            d2=np.minimum(d2,(x-a-t*vx)**2+(y-b-t*vy)**2)
            a,b=c,d
        fold=np.sin(2.23*x-.31*y)*np.sin(1.7*y+.63*x)
        wash=np.sin(.88*y-.71*x)*np.cos(.43*x+.26*y)
        crumb=np.sin(4.61*y+2.43*x)*np.sin(3.3*x-2.8*y)
        margin=np.sqrt(d2)*np.where(inside,1.,-1.)+.52*wash+.22*fold+.083*crumb
        if self.reach:
            # Long fingers of sedge interrupted by low, muddy runnels.
            margin+=2.91*np.sin(.17*x-.193*y)+1.02*np.sin(.39*y+.28*x)
            cut=np.abs(y+136.+.19*(x-295.)+6.*np.sin(.063*x)+1.06*wash)
            cut=np.minimum(cut,np.abs(y+40.-18.*np.sin(.049*x)+.72*wash))
            margin=np.minimum(margin,cut-1.74+10.*smooth((x-284.)/42.)*smooth((-y-65.)/32.))
        z=.92*smooth((margin+.04)/2.8)-1.35*smooth((.46-margin)/2.63)+.073
        z+=.041*fold+.071*wash+.03*crumb
        if self.small:z=np.minimum(z,.39+.08*wash)
        tint=smooth((margin-.35)/1.6)*(.59+.27*wash+.14*fold)
        return z+W,tint,margin
    def ground(self,tag,spacing=.245):
        import region_banks as bank
        nx,ny=np.ceil((self.high-self.low)/spacing).astype(int)
        x,y=np.meshgrid(*(np.linspace(a,b,k) for a,b,k in zip(self.low,self.high,(nx,ny))))
        x,y=x.ravel(),y.ravel()
        x+=self.rng.uniform(-.068,.068,len(x))
        y+=self.rng.uniform(-.068,.068,len(y))
        z,t,d=self.relief(x,y)
        idx=np.arange(nx*ny).reshape(ny,nx)[:-1,:-1].ravel()
        idx=idx[d[idx]>-2.36]
        p=bank.Patch()
        p.v=np.column_stack((x,y,z)).tolist()
        p.f=np.column_stack((idx,idx+1,idx+nx+1,idx+nx)).tolist()
        col=(np.array((.222,.145,.081))*(1.-t[:,None])+np.array((.064,.095,.021))*t[:,None])
        if spacing>.8:
            # Sheltered centres hold the darkest sedges. Wind combs
            # the high reed heads pale in streaks along the sandbars.
            fan=.5+.27*np.sin(x*.23+y*.072)+.18*np.cos(y*.089-x*.062)+.17*np.sin(x*.036-y*.213)
            cover=smooth((d+.52)/2.1)[:,None]
            shoots=np.array((.023,.071,.021))+fan[:,None]*np.array((.087,.132,.042))
            col=col*(1.-cover)+shoots*cover
        col*=self.rng.uniform(.79,1.17,len(col))[:,None]
        p.c=np.column_stack((col,np.ones(len(t)))).tolist()
        p.emit('S1_reach_'+tag)
    def grasses(self,shoots,r,density=None):
        count=int(np.prod(self.high-self.low)*(density or (4.5 if self.small else 3.7)))
        x,y=self.rng.uniform(self.low,self.high,(count,2)).T
        z,_,d=self.relief(x,y)
        # Dense clones of reeds enter the water. Willow and tussock find
        # the drier lenses. Open pockets leave the stems visible.
        patch=.53+.21*np.sin(x*.84-y*.67)+.18*np.cos(y*1.56+x*.21)+.13*np.cos(x*2.5-y*1.76)
        ok=(z>W-.29)&(self.rng.random(count)<(.39+.77*patch))
        if self.reach:
            hummock=.69+.23*np.sin(x*.19+y*.068)+.164*np.sin(x*.177-y*.14)
            ok&=(self.rng.random(count)<hummock)&(d>1.35+.97*np.sin(.26*y+.102*x))
        for a,b,c,v,w in zip(x[ok],y[ok],z[ok],d[ok],patch[ok]):
            root=(a,b,c-.065)
            if self.small:
                key=r.choice(('Sedge','Shrub','Turf','Rush'))
                height=r.uniform(.26,.54)*(1.+.33*w)
                size=r.uniform(.55,.95)
            elif v<.61:
                key=r.choice(('Sedge','Rush','Reed','Reed'))
                height=r.uniform(.34,.84)*(.68+.64*w)
                size=r.uniform(.68,1.22)
            elif v<1.94 and w>.32:
                key=r.choice(('Sedge','Reed','Reed','Broken','Shrub'))
                height=r.uniform(.55,1.14)*(.75+.56*w)
                size=r.uniform(.75,1.32)
            else:
                key=r.choice(('Shrub','Sedge','Turf','Scrub','Shrub'))
                height=r.uniform(.61,1.45)*(.63+1.21*w)
                size=r.uniform(.73,1.43)
            if density:
                size*=1.34 if self.reach else 1.68
                if v>2.5:
                    swell=.5+.32*math.sin(a*.21+b*.11)+.28*math.cos(a*.103-b*.12)
                    key=r.choice(('Scrub','Shrub','Shrub')) if swell>.73 else r.choice(('Rush','Sedge','Reed','Reed'))
                    height*=.82+.63*swell
            shoots.plant(r,key,root,size,height,r.uniform(.066,.14))
    def trees(self,sites,r,coll,records,offset,slender=1.,dates=False):
        # A fresh arrangement of stipes, each with the same head socket
        # as the source. Rotate the two generations of leaves together.
        for n,(x,y,h) in enumerate(sites):
            idx=(offset+n*7)%27
            if idx==3 and offset>=860:idx=5  # use a single-stemmed stool
            stem,tufts=records[idx]
            trunk=stem.copy()
            trunk.name='PALMS_S1_reach_%03d'% (offset+n)
            coll.objects.link(trunk)
            soil=self.relief(np.array([x]),np.array([y]))[0][0]
            root=V((x,y,soil-.10))
            trunk.location=root
            trunk.hide_render=False
            theta=r.uniform(-math.pi,math.pi)
            trunk.rotation_euler.z+=theta
            width=r.uniform(.91,1.09)
            width*=slender
            trunk.scale.x*=width
            trunk.scale.y*=width
            trunk.scale.z=(h-min(3.04,h*.316))/9
            trunk['height_m']=h
            trunk['survey_index']=offset+n
            oldscale=stem.scale
            oldrotation=stem.rotation_euler.to_matrix()
            rot=trunk.rotation_euler.to_matrix() @ Matrix.Diagonal(trunk.scale) @ Matrix.Diagonal(oldscale).inverted() @ oldrotation.transposed()
            wax=r.uniform(.81,1.19)
            size=r.uniform(.86,1.03)*min(1.,h/8.)
            azimuth=r.uniform(-1.9,1.9)
            if dates:size=1.
            for src,p,yaw,scale,bloom in tufts:
                pt=root+rot@(p-stem.location)
                spread=scale*size
                spread.x*=slender
                spread.y*=slender
                src.append((pt,(yaw.x,yaw.y,yaw.z+azimuth),spread,bloom*wax,offset+n))

            if dates and tufts:
                for k in range((3,2,4,3,2,2,4)[n]):
                    sample=bpy.data.objects['PALMS_point_027_Bunch0']
                    ob=sample.copy()
                    ob.hide_render=False
                    ob.name=trunk.name+'_Fruit%d'%k
                    ob.location=pt-V((0,0,.14))
                    ob.rotation_euler.z=r.uniform(-.41,.41)+1.71*k
                    ob.scale*=r.uniform(.79,.97)
                    coll.objects.link(ob)


def _stock():
    stocks={}
    for ob in bpy.data.collections['PALMS'].objects:
        if ob.name.endswith('_Stipe') and 'survey_index' in ob:
            stocks[ob['survey_index']]=(ob,[])
    mesh_rows={}
    for src in bpy.data.collections['PALMS'].objects:
        mod=src.modifiers.get('PALMS_Spread')
        if not mod:continue
        sites=mod[mod.node_group.interface.items_tree['Planting points'].identifier]
        me=sites.data
        att=me.attributes
        ids=att['PALMS_site'].data
        for j,num in enumerate(ids):
            i=num.value
            if i>=27:continue
            station,yaw,scale,bloom=[att['PALMS_'+name].data[j].vector.copy()
                                    for name in ('station','yaw','spread','bloom')]
            stocks[i][1].append((mesh_rows.setdefault(src.data,[]),station,yaw,scale,bloom))
    return stocks,mesh_rows

def _forks(tongue,shoots,r):
    import region_banks as bank
    twigs=bank.Patch()
    for i,x,y,z,*_ in SKEIN:
        level=tongue.relief(np.array([x]),np.array([y]))[0][0]
        foot=W+z-.18
        # Exposed bowed fork with an almost flat final contact.
        knee=(x+.14,y-.04,(level+foot)/2)
        twigs.tube(((x+.18,y-.07,level-.24),knee,(x+.045,y,foot-.03)),
                   (.075,.057,.036),bank.BARK,6)
        twigs.tube(((x+.054,y-.17,foot-.065),(x,y-.08,foot-.023),
                    (x,y+.09,foot-.023),(x-.015,y+.21,foot-.016)),
                   (.023,.027,.026,.017),bank.BARK,6)
        shoots.plant(r,'Shrub',(x+.19,y-.05,level-.04),.99,foot-level-.02,.05)
        shoots.plant(r,'Sedge',(x+.34,y+.16,level-.09),.73,.89,.09)
    twigs.emit('S1_willow_forks','wood')

def _rustle(pts,species):
    # Local recoil of the sedges under the first downstroke, with
    # the same signal convention as the original canopy.
    signal=np.zeros((len(pts),3),'f')
    amp=dict(Shrub=.052,Rush=.083,Reed=.095,Sedge=.131).get(species,0)
    if not amp:return signal
    x,y,z=np.asarray([p for p,*_ in pts]).T
    ids=np.flatnonzero((x>251)&(x<271)&(y<-376)&(y>-387))
    if not len(ids):return signal
    best=np.full(len(ids),1.38)
    for i,a,b,_,heading,*_ in SKEIN:
        d2=(x[ids]-a)**2+(y[ids]-b)**2
        update=d2<best
        k=ids[update]
        best[update]=d2[update]
        angle=math.radians(180-heading)+.36*np.sin(42.32*x[k]+31.2*y[k])
        amount=amp*smooth(1.-best[update]/1.38)
        signal[k,0]=base.ROOST[i][0]+.57*np.sqrt(best[update])
        signal[k,1]=amount*np.sin(angle)
        signal[k,2]=-amount*np.cos(angle)
    return signal

def _plant(bank,coll):
    import region_palms as palms
    shoots=bank.Shoots()
    for ob in coll.objects:
        if ob.name.startswith('BANKS_Source_'):
            key=ob.name[len('BANKS_Source_'):].rsplit('_',1)[0]
            shoots.src.setdefault(key,[]).append(ob)
            shoots.points[ob]=[]
    r=Random(52441)
    rng=np.random.default_rng(112013)
    palm=bpy.data.collections.get('PALMS')
    if palm:records,rows=_stock()
    for j,(key,line,trees) in enumerate((('Spit',AOUTLINE,APALMS),('Cliff',BOUTLINE,BPALMS),('Tail',REED_TAIL,()))):
        s=Spit(line,j==2,rng)
        s.ground(key)
        s.grasses(shoots,r)
        if j==2:_forks(s,shoots,r)
        elif palm:s.trees(trees,r,palm,records,800+20*j)
    if palm:
        import shot_s1_reach
        shot_s1_reach.plant(Spit,shoots,palm,records)
    shoots.finish()
    if palm:
        g=object.__new__(palms.Grove)
        g.coll=palm
        g.plantings={m:r for m,r in rows.items() if r}
        g.finish()
        import shot_s1_marsh
        shot_s1_marsh.river_lean(palm)


def build():
    import region_banks as bank
    coll=bpy.data.collections.get('BANKS')
    if not coll:return
    original=vars(bank).copy()
    try:
        bank.C=coll
        bank.MAT=dict(soil=bpy.data.materials['BANKS_Levee'],wood=bpy.data.materials['BANKS_Bark'])
        bank.departure_response=_rustle
        _plant(bank,coll)
    finally:
        for name in ('C','MAT','departure_response'):
            if name in original:setattr(bank,name,original[name])
            else:delattr(bank,name)
