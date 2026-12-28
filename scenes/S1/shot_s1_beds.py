"""Close masonry. Weathering at the corner, windblown spalls on the
northern steps. The same transformed blocks carry all the loose fragments.
"""
import bpy, base, random, sky
import numpy as np
from mathutils import Euler, Vector
from shot_s1_stone import _grade, _read, _write


def _follow(mesh, adjustments, pool):
    if mesh is None:return
    me=mesh.data
    coords=_read(me.vertices,'co',3)
    x,y,z=coords.T
    chosen=np.flatnonzero((x>11)&(y<-11)&(abs(x+y)<8.3))
    pts=coords[chosen]
    moved=pts.copy()
    nearest=np.full(len(pts),.4)
    down=Vector((0.,0.,-1.))
    for before,after,source,new in adjustments:
        p,w,e=before
        q,new_dim,angles=after
        # Use the original bed coordinates even for slanted and
        # overhanging fragments. The layer below is a separate support.
        near=np.flatnonzero(abs(pts[:,2]-(p[2]+w[2]*.48))<.242)
        if not len(near):continue
        R=np.asarray(Euler(e).to_matrix())
        local=(pts[near]-p)@R/w
        gap=np.maximum(abs(local[:,:2]).max(axis=1)-.5,0.)
        height=abs(local[:,2]-.5)
        rating=gap*3.+height
        fit=np.flatnonzero((nearest[near]>rating)&(gap<.039))
        if not len(fit):continue
        nearest[near[fit]]=rating[fit]
        moved[near[fit]]=q+(local[fit]*new_dim)@np.asarray(Euler(angles).to_matrix()).T
        # Transfer the *surface* contact too. The old and new forms
        # have the same XY coordinates, but the chipped rim may be
        # several centimetres below the plane of the tread. Carry the
        # overlying dust and the chips embedded in it together.
        original=pool.tree(source)
        bed=pool.tree(new)
        for j in fit:
            a,b,c=local[j]
            here=Vector((a,b,1.))
            p0=original.ray_cast(here,down)[0]
            p1=bed.ray_cast(here,down)[0]
            if p0 is None or p1 is None or p0.z<.22:continue
            moved[near[j],2]+=(p1.z-p0.z)*new_dim[2]-.0025
    coords[chosen]=moved
    _write(me.vertices,'co',coords)
    me.update()


def _library(group):
    # Add a few new forms after all existing stones and sherds. The
    # numbered library remains shared by all three point fields.
    import region_ridge as quarry
    pool=object.__new__(quarry.Quarry)
    pool.col=group
    pool.field=[]
    pool.forms=sorted(group.objects,key=lambda o:o.name)
    pool.bvh={}
    return pool


def _wear(pool,source,index):
    """Short exposed bedding planes, limestone removed along the joint
    and below a narrow harder lip. Reproject along the original radius
    so folds cannot turn inside out on the cut."""
    obj=pool.forms[source]
    me=obj.data
    v=_read(me.vertices,'co',3).astype(float)
    x,y,z=v.T
    scar=_read(me.attributes['RIDGE_scar'].data,'value',1)[:,0]
    rng=np.random.default_rng(index*23+39)
    # Cut a corner off the end on an oblique plane. A darker vein
    # then runs out through that break in the exposed end.
    depth=rng.uniform(.091,.168)
    exposed=np.clip((x-.27)/.151,0,1)
    plane=x*.95-y*.84+z*.994
    p=np.maximum(plane-(.95+.84+.994)*.5+depth+.013*np.sin(y*41.),0.)
    bite=p/np.maximum(plane,.1)
    for dy,radius,h,drift in ((-.265,.222,.218,.111),(-.349,.182,.415,.032),(.027,.152,.328,-.152)):
        edge=y-dy+.022*np.sin(29*x+13*y)
        center=z-h+drift*edge
        loss=np.maximum(0.,1.-(edge/radius)**2-(center/.095)**2)
        bite+=exposed*rng.uniform(.043,.146)*np.sqrt(loss)
    if index==91:bite*=.286
    bite*=np.clip(1.+rng.normal(0,.055,len(v)),.76,1.21)
    scar=np.clip(scar-bite*3.1,-.69,.72)
    v*=1.-bite[:,None]
    k=pool.form('Weathered_return',v,[p.vertices[:] for p in me.polygons],
                obj.active_material,True,scar)
    pool.forms[k].data.set_sharp_from_angle(angle=.547)
    return k


def _seat(pool,old,new,origin,dims,angles):
    """Reseat the spalls which came to rest on a newly worn end."""
    grit=bpy.data.objects['RIDGE_Talus'].data
    pos=_read(grit.vertices,'co',3)
    rot=np.asarray(Euler(angles).to_matrix())
    point=(pos-origin)@rot/dims
    x,y,z=point.T
    req=(x>.18)&(x<.51)&(abs(y)<.51)&(z>.27)&(z<.61)
    ray=Vector((0.,0.,-1.))
    for j in np.flatnonzero(req):
        u,v,w=point[j]
        a=pool.tree(old).ray_cast(Vector((u,v,1.)),ray)[0]
        if a is None:continue
        for _ in range(7):
            b,n,_,_=pool.tree(new).ray_cast(Vector((u,v,1.)),ray)
            if b is not None and n.z>.54:break
            u-=.024
        if b is not None:
            p=(u,v,w+b.z-a.z)
            grit.vertices[j].co=origin+rot@(dims*p)
    grit.update()


def _north(pool,stone,rows):
    """Wind sorts fallen chips on the new near side of the approach.
    Ray-test both the bedrock and the individual, uneven cap blocks."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Matrix
    import region_ridge as quarry
    main=bpy.data.collections['RIDGE']
    rng=random.Random(788)
    rock=[k for k,a in enumerate(pool.forms) if a.name.endswith('_Scales')]
    if not rock:return
    rr=rng.uniform
    occupied=[]
    def place(x,y,z,stone_size,support):
        if any((x-u)**2+(y-v)**2 < (.435*(radius+stone_size))**2
               for u,v,radius in occupied):return
        p,n=support(Vector((x,y,z+.44)))
        if p is None or n.z<.761 or abs(p.z-z)>.198:return
        h=stone_size*rr(.195,.559)
        shape=(stone_size,stone_size*rr(.47,.9),h)
        quarry.grounded(pool,rng,rock,(p,n),shape,rr(-3.1,3.1))
        occupied.append((x,y,stone_size))
    def scatter(x,y,z,r,size,cast):
        place(x,y,z,size,cast)
        for _ in range(rng.randrange(8,22)):
            span=size*rr(.08,.74)**1.25
            a=x+rng.gauss(.031,.66*size)
            b=y+rng.gauss(.002,.34*size)
            if r[0]+.012+span*.45 < b < r[1]-.39*span:
                place(a,b,z,span,cast)
    down=Vector((0.,0.,-1.))
    dips=stone.attributes['RIDGE_dip'].data
    widths=stone.attributes['RIDGE_span'].data
    beds=stone.attributes['RIDGE_bed'].data
    first=0
    for row in rows:
        start=first
        first+=len(row)
        i=row[0].i
        if i<174:continue
        _,_,z,b=base.COURSES[i-1]
        a=base.COURSES[i][3]
        occupied=[]
        for j,block in enumerate(row):
            if block.side!=2 and j!=1:continue
            k=start+j
            pt=stone.vertices[k].co
            if pt.x< -8.5 or pt.y<a-.25 or pt.x>b-.15:continue
            centre=pt.x
            chain=max(0.,1.-abs(centre-3.72)/1.59)
            density=.19+chain*.56+.34*base.ease((i-182)/12.)
            if rng.random()>density:continue
            transform=Matrix.LocRotScale(pt,Euler(dips[k].vector),widths[k].vector)
            inv=transform.inverted()
            tree=pool.tree(beds[k].value)
            ray=inv.to_3x3()@down
            def cast(p):
                q,n,_,_=tree.ray_cast(inv@p,ray)
                if q is None:return None,None
                return transform@q,(inv.to_3x3().transposed()@n).normalized()
            for _ in range(1+(rng.random()<.48)):
                x=centre+rr(-.48,.48)
                width=rr(.078,.301)*(.59+.41*base.ease((i-170)/16.))
                y=a+(b-a)*rr(.27,.77)
                scatter(x,y,z,(a,b),width,cast)

    # Fractures in the two broad, uppermost treads shed larger flakes.
    for i in (199,200):
        _,_,z,b=base.COURSES[i-1]
        a=base.COURSES[i][3]
        occupied=[]
        support=[]
        for name in ('N','E','W'):
            obj=bpy.data.objects.get('SUMMIT_Deck_%d_%s'%(i,name))
            if obj is None:continue
            me=obj.data
            support.append(BVHTree.FromPolygons([p.co[:] for p in me.vertices],
                                                [q.vertices[:] for q in me.polygons]))
        def cast(p):
            for tree in support:
                q,n,_,_=tree.ray_cast(p,down)
                if q is not None:return q,n
            return None,None
        if i==199:
            scatter(6.57,a+.418,z,(a,b),.535,cast)
            scatter(4.81,a+.56,z,(a,b),.357,cast)
        else:
            scatter(5.461,a+.541,z,(a,b),.437,cast)
        for point in (-4.65,-1.6,2.82,4.43,b-.68,b-.32):
            for _ in range(rng.randrange(3,7)):
                x=point+rng.gauss(0,.393)
                width=rr(.084,.414)
                scatter(x,a+rr(.19,.736),z,(a,b),width,cast)
    if pool.field:
        print('S1 north shoulder, grounded chips',len(pool.field))
        pool.emit(main,'North_shoulder')


def _fines():
    """The deposits and their grit were transferred independently.
    Press the smallest flakes into the triangulated surface of the
    dust where its interpolation leaves a hairline of air."""
    from mathutils.bvhtree import BVHTree
    dust=bpy.data.objects['RIDGE_Dust'].data
    support=BVHTree.FromPolygons([v.co[:] for v in dust.vertices],
                                 [p.vertices[:] for p in dust.polygons])
    talus=bpy.data.objects['RIDGE_Talus'].data
    pos=_read(talus.vertices,'co',3)
    x,y,z=pos.T
    h=_read(talus.attributes['RIDGE_span'].data,'vector',3)[:,2]
    down=Vector((0.,0.,-1.))
    for i in np.flatnonzero((x>11)&(y<-11)&(abs(x+y)<8.3)&(h<.016)):
        p=support.ray_cast((x[i],y[i],z[i]+.01),down,.036)[0]
        if p is not None:z[i]=min(z[i],p.z+.109*h[i])
    _write(talus.vertices,'co',pos)
    talus.update()


def corner():
    from region_ridge import plan_bond, assign_damage
    ob=bpy.data.objects.get('RIDGE_Khufu')
    if ob is None:return
    me=ob.data
    rows=plan_bond()
    if sum(map(len,rows))!=len(me.vertices):return
    assign_damage(rows)
    angles=me.attributes['RIDGE_dip'].data
    widths=me.attributes['RIDGE_span'].data
    rot=_read(angles,'vector',3)
    size=_read(widths,'vector',3)
    pos=_read(me.vertices,'co',3)
    rng=random.Random(41103)
    offsets=[]
    chips=[]
    first=0
    pool=_library(bpy.data.collections['RIDGE_Quarry'])
    variants={}
    beds=me.attributes['RIDGE_bed'].data
    def bedded(source,cleft=False):
        # Plane only the bearing surfaces. Leave the spalled edges,
        # split faces and tool marks. Each form is shared up the run.
        key=source,cleft
        if key not in variants:
            ob=pool.forms[source]
            v=_read(ob.data.vertices,'co',3)
            scar=_read(ob.data.attributes['RIDGE_scar'].data,'value',1)[:,0]
            v[:,0]=np.clip(v[:,0],-.5,.5)
            v[:,1]=np.clip(v[:,1],-.5,.5)
            z=v[:,2]
            if cleft:
                # This prominent split runs obliquely through the
                # quoin. Keep both halves bearing on the same course
                # and tighten the fissure without closing its mouth.
                v[:,0]*=.589+1.644*v[:,0]**2
                rhs=z[len(z)//2:]
                rhs+=.5-np.percentile(rhs,97.)
            p=np.clip((abs(z)-.418)/.071,0.,1.)
            z+=p*p*(3-2*p)*(np.sign(z)*.5-z)
            n=pool.form('Bedded',v,[f.vertices[:] for f in ob.data.polygons],
                        ob.active_material,True,scar)
            pool.forms[n].data.set_sharp_from_angle(angle=.582)
            variants[key]=n
        return variants[key]
    for row in rows:
        start=first
        first+=len(row)
        i=row[0].i
        if i<16 or i>183:continue
        if i in (81,91,110,112):chips.append((start,i))
        _,floor,ceiling,outer=base.COURSES[i-1]
        k=next(j for j,b in enumerate(row[4:],4) if b.side==1)
        # Keep each course continuous around a single alternating
        # quoin. The next south and east stretchers butt up to its
        # two inside faces. The four stones to either side sit level.
        here=row[0]
        x0=here.u-.5*here.w
        y0=here.r-here.d
        for j in (0,k-1,k,k-2,k+1,k-3,k+2,k-4,k+3):
            n=start+j
            b=row[j]
            before=pos[n].copy(),size[n].copy(),rot[n].copy()
            source=beds[n].value
            beds[n].value=bedded(source,i==90 and j==0)
            rot[n]=(0.,0.,b.side*np.pi*.5)
            pos[n,2]=(floor+ceiling)*.5
            size[n,2]=ceiling-floor
            if j==0:
                # The exposed point is worn back a different amount
                # on the two axes. Its inside beds do not move.
                right=min(outer+.039,max(outer-.123,here.u+.5*here.w))
                front=min(outer+.039,max(outer-.123,here.r))
                # Even out tread widths through the change from
                # low to high courses around the prominent fracture.
                if 88<=i<=91:
                    offset=(-.012,.018,-.134,-.027)[i-88]
                    right=outer+offset+.19*(right-outer)
                    front=outer+offset+.19*(front-outer)
                size[n,:2]=(right-x0,front-y0)
                pos[n,:2]=(.5*(right+x0),-.5*(front+y0))
            else:
                # Preserve the survey's stagger. Half the nominal gap
                # at each end leaves a 1–3 cm perpendicular seam.
                joint=rng.uniform(.014,.027)
                # Put each end half a joint back from the shared
                # midpoint so adjacent blocks have the same clearance.
                lo=b.u-.5*b.w
                hi=b.u+.5*b.w
                if j not in (k-4,k):
                    prev=row[j-1]
                    lo=(prev.u+.5*prev.w+lo+joint)*.5
                if j not in (k-1,k+3):
                    nxt=row[j+1]
                    hi=(nxt.u-.5*nxt.w+hi-joint)*.5
                if j==k-1:hi=x0-joint
                if j==k:lo=-y0+joint
                size[n,0]=hi-lo
                front=np.clip(b.r,outer-.114,outer+.05)
                if 88<=i<=91:
                    offset=(-.012,.018,-.134,-.027)[i-88]
                    front+=offset*(1.-min(abs(j-k+.5)/4.,1.))
                if j==k-1:size[n,1]=min(size[n,1],front-y0)
                if j==k:size[n,1]=min(size[n,1],front-x0)
                if b.side==0:pos[n,:2]=(.5*(lo+hi),-front+.5*size[n,1])
                else:pos[n,:2]=(front-.5*size[n,1],.5*(lo+hi))
            offsets.append((before,(pos[n],size[n],rot[n]),source,beds[n].value))
    print('S1 level at the return',len(offsets),'stones',len(variants),'forms')
    _follow(bpy.data.objects.get('RIDGE_Talus'),offsets,pool)
    _follow(bpy.data.objects.get('RIDGE_Dust'),offsets,pool)
    for n,i in chips:
        src=me.attributes['RIDGE_bed'].data[n]
        key=_wear(pool,src.value,i)
        _seat(pool,src.value,key,pos[n],size[n],rot[n])
        src.value=key
    _write(angles,'vector',rot)
    _write(widths,'vector',size)
    _write(me.vertices,'co',pos)
    me.update()
    _fines()
    _north(pool,me,rows)


def ledges():
    # Exposed upper limestone is chalky. Protected vertical joints
    # retain a cool, thin patina from dust and running water.
    def colour(t):
        g=t.new('ShaderNodeNewGeometry').outputs
        x,y,z=t.sep(g['Position'])[:3]
        u,v,s=t.sep(g['Normal'])[:3]
        east=t.ramp(x,4.,26.)
        side=t.ramp(y,-28.,-8.,1.,0.)
        low=t.ramp(t.sep(g['Incoming'])[2],.18,.64)
        reach=t.math('MULTIPLY',low,t.math('MULTIPLY',east,side))
        foot=t.sep(t.new('ShaderNodeTexCoord').outputs['Generated'])[2]
        mottled=t.noise(g['Position'],7.2,detail=2.9,rough=.72).outputs[0]
        deposit=t.math('MULTIPLY_ADD',mottled,.293,foot)
        toe=t.ramp(deposit,.221,.501)
        vertical=t.mix(toe,(.43,.469,.556),(.807,.831,.895))
        lee=t.ramp(v,-.25,-.816)
        wear=t.mix(lee,vertical,(.34,.444,.654))
        wear=t.mix(t.ramp(s,.44,.922),wear,(1.09,1.077,1.047))
        return t.mix(reach,(1.,1.,1.),wear)
    _grade(bpy.data.materials.get('RIDGE_Mokattam'),colour)


def veil():
    # The north-facing core stone sees the open sky. The east face
    # takes the direct sun and needs a little less bleaching than the
    # much smoother veneer above it.
    def pale(t):
        geo=t.new('ShaderNodeNewGeometry').outputs
        x,y,z=t.sep(geo['Position'])[:3]
        front=t.math('ADD',y,-base.P2[1])
        breadth=t.math('ABSOLUTE',t.math('ADD',x,-base.P2[0]))
        north=t.ramp(t.math('SUBTRACT',front,breadth),-.51,1.95)
        return t.mix(north,(.884,.911,.927),(1.28,1.279,1.31))
    _grade(bpy.data.materials.get('FAR_Weathered_nummulitic_limestone'),pale)
    if 'FAR_Cap' in bpy.data.objects:
        _grade(bpy.data.objects['FAR_Cap'].active_material,(.952,.931,.892))


def apply():
    corner()
    ledges()
    veil()
