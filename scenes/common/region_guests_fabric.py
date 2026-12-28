"""The guests' clothes, all shaped in the fitted rest frame. Metres."""
from math import radians as rad, pi, sin, cos, sqrt
import bpy, numpy as np
import region_guests as G
from region_guests import GARDENER, HOST, GRAN, PREFIX, TEES, DENIM, hk, E, B

# Distance, strength and falloff along each draw fold, in millimetres.
WAIST = [(-109,50,-76,135,7,12),(-106,34,-32,153,9,10),(-87,26,-11,94,7,10),
         (-62,5,-35,109,7,10),(-56,6,-57,54,6,6),(-13,27,-11,128,5,9),
         (37,19,18,117,6,9),(57,11,67,93,6,7),(88,23,30,148,11,10),
         (79,76,136,145,6,12),(119,75,2,116,5,12),(115,8,84,52,5,7)]
CHEST = [(-163,274,-40,372,6,8),(-135,228,-88,347,5,10),
         (88,246,133,335,6,11),(124,225,170,330,7,9),(54,261,71,352,4,9),
         (-51,298,-30,327,3.5,8),(114,279,53,351,3,11)]
SEAM_EASE = .0012
PRINT_SIZE = 512

def attach_weights(ob,ref,pairs):
    # One or two source indices and a barycentric weight per new vertex.
    ob.parent=ref.parent
    ob.matrix_parent_inverse=ref.matrix_parent_inverse.copy()
    ob.matrix_basis=ref.matrix_basis.copy()
    groups={}
    for i,pair in enumerate(pairs):
        if isinstance(pair,dict):blend=pair.items()
        else:
            j,k,t=pair
            blend=((j,1-t),(k,t))
        by_name={}
        for v,f in blend:
            if f==0:continue
            for l in ref.data.vertices[v].groups:
                name=ref.vertex_groups[l.group].name
                by_name[name]=by_name.get(name,0)+l.weight*f
        for n,w in by_name.items():
            if w<.0001:continue
            if n not in groups:groups[n]=ob.vertex_groups.new(name=n)
            groups[n].add([i],w,'REPLACE')
    mod=ob.modifiers.new('Tailoring','ARMATURE')
    mod.object=next(m.object for m in ref.modifiers if m.type=='ARMATURE')
    mod.use_deform_preserve_volume=next(m.use_deform_preserve_volume for m in ref.modifiers if m.type=='ARMATURE')
    return ob

def vertex_float(o,name,values):
    fld=o.data.attributes.new(name,'FLOAT','POINT')
    fld.data.foreach_set('value',np.ascontiguousarray(values,dtype=np.float32))
    return fld

def hidden_skin(body,w):
    # The kit's Delete masks are optional on these shirts. Remove occluded
    # skin selectively so the undershirt never peeks through a gathered fold.
    co=hk._np_co(body.data)
    x,y,z=co.T
    x=np.abs(x)
    cut={GARDENER:1.352,HOST:1.535,GRAN:1.259}[w]
    trunk=(z<cut)&(x<.198*(cut/1.35))
    if w==GARDENER:
        # Preserve the chest below the scoop so a bent neck reveals skin.
        trunk&=~((x<.098)&(z>1.278))
        trunk|=(x>.106)&(x<.223)&(z>1.291)&(z<1.412)
        sel=(trunk|(z<.825))&(z>.129)
    elif w==HOST:
        sel=(trunk|(z<.92))&(z>.165)
    else:
        sel=trunk&(z>.838)
    if w in (GARDENER,HOST):
        for side in ('L','R'):
            ax=body.parent.data.bones
            a=np.array(ax['upperarm01.'+side].head_local)
            v=np.array(ax['lowerarm01.'+side].head_local)-a
            t=((co-a)@v)/(v@v)
            dist=np.linalg.norm((co-a)-t[:,None]*v,axis=1)
            sel|=(dist<.09)&(t>-.02)&(t<(.54 if w==GARDENER else .48))
    v=body.vertex_groups.new(name=PREFIX+'Under cloth')
    v.add(np.where(sel)[0].tolist(),1,'REPLACE')
    md=body.modifiers.new('Lining','MASK')
    md.vertex_group=v.name;md.invert_vertex_group=True
    body.modifiers.move(len(body.modifiers)-1,len(body.modifiers)-2)

def resample(shirt,twice):
    # Subdivide the unposed tailoring net once, with UVs and skinning intact.
    arm=next(m for m in shirt.modifiers if m.type=='ARMATURE')
    sub=next(m for m in shirt.modifiers if m.type=='SUBSURF')
    arm.show_viewport=False
    sub.levels=1
    dg=bpy.context.evaluated_depsgraph_get()
    me=bpy.data.meshes.new_from_object(shirt.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    old=shirt.data
    shirt.data=me
    if not old.users:bpy.data.meshes.remove(old)
    arm.show_viewport=True
    if twice: sub.levels=0
    else:shirt.modifiers.remove(sub)
    me.update()

def norm(me):
    n=np.empty((len(me.vertices),3),dtype='f')
    me.vertex_normals.foreach_get('vector',n.ravel())
    return n.astype(float)

def setverts(me,pts):
    me.vertices.foreach_set('co',np.ascontiguousarray(pts,dtype='f').ravel())
    me.update()

def fade(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)

def ridge(x,z,params):
    # Short, tapered ridge with a shadowed return at either side.
    d=0
    for x0,z0,x1,z1,height,width in params:
        u=x1-x0;v=z1-z0
        t=((x-x0)*u+(z-z0)*v)/(u*u+v*v)
        s=((x-x0)*v-(z-z0)*u)/sqrt(u*u+v*v)
        s+=1.6*np.sin(9*t)
        q=s/(width*(.64+.48*fade(.12,.7,t)))
        d+=height*.001*fade(-.1,.36,t)*fade(1.14,.62,t)*(1-1.15*q*q)*np.exp(-q*q)
    return d

def fair(me,co,weight,passes):
    # Diffuse sharp changes in the drape within a limited strip. Leave
    # the bound edges, pleat tips and side seams completely still.
    edges=np.empty((len(me.edges),2),dtype='i')
    me.edges.foreach_get('vertices',edges.ravel())
    i,j=np.concatenate([edges,edges[:,::-1]]).T
    cnt=np.maximum(1,np.bincount(i,minlength=len(co)))
    for _ in range(passes):
        out=np.array([np.bincount(i,p[j],minlength=len(co))/cnt for p in co.T]).T
        co+=(out-co)*weight[:,None]

def shirt_fit(arm,shirt,w):
    resample(shirt,w==GARDENER)
    # Bake the second render subdivision into the rest net. The creases
    # need this sampling before the armature, not another smoothing afterwards.
    if w==GARDENER:resample(shirt,False)
    me=shirt.data
    if w==GRAN:
        # The tiny notch under the original fisherman's placket has
        # opposed open edges. Sew them closed before relaxing the cloth.
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(me)
        stitch=[v for v in bm.verts if v.is_boundary and
                abs(v.co.x)<.001 and 1.21<v.co.z<1.24 and v.co.y<-.10]
        bmesh.ops.remove_doubles(bm,verts=stitch,dist=.0009)
        bm.to_mesh(me)
        bm.free()
        me.update()
        from region_guests_pressing import densify
        densify(me,lambda x,y,z: y<-.079 and .875<z<1.241 and abs(x)<.172)
    if w==HOST:
        # Trousers shown in three-quarter profile, soft cotton pulling
        # over the thigh of the leg bearing the load of the pitcher.
        from region_guests_pressing import densify
        densify(me,lambda x,y,z: .57<z<.942 and x>.135 and y>-.123)
    co=hk._np_co(me)
    n=norm(me)
    C=co.copy()
    x,y,z=C.T
    a=np.abs(x)
    z0=1.001 if w==GARDENER else (1.019 if w==HOST else .827)
    h=1.423 if w==GARDENER else (1.655 if w==HOST else 1.345)
    J=(z-z0)/(h-z0)
    top=fade(.016,.21,J)*fade(1.02,.89,J)
    front=fade(.014,-.075,y)
    back=fade(-.018,.043,y)
    A=np.arctan2(x,-y-.032)
    waist=fade(.0,.115,J)*fade(.62,.31,J)
    if w==GARDENER:
        # Ease at ribs, underarm and waist. The back blouses above the jeans.
        co[:,1]-=front*(.013*top+.008*waist+.01*fade(.65,.41,J)*fade(.05,.18,J))*fade(.214,.133,a)
        co[:,1]+=back*waist*.016
        co[:,0]+=np.sign(x)*fade(.042,.12,a)*fade(.18,.129,a)*waist*.013
        co[:,2]-=.011*waist+.006*front*top
        co[:,1]-=front*fade(.193,.13,a)*(.007*fade(.6,.22,J)*fade(.012,.18,J))
        co[:,0]+=np.sign(x)*.014*fade(.054,.12,a)*fade(.19,.15,a)*fade(.52,.19,J)*fade(.015,.13,J)
        atneck=fade(.126,.061,a)*fade(.794,.946,J)
        co[:,1]-=front*atneck*.017
        co[:,2]-=front*atneck*.024
        co[:,0]*=1+.115*atneck
    if w==GRAN:
        co[:,1]+=(back-front)*top*.014*fade(.262,.176,a)
        # Let the front hang freely from the fullest part of the chest. The
        # line of gravity falls in front of the waist of the original knit.
        drag=front*fade(.162,.093,a)*fade(.864,.984,z)*fade(1.18,1.092,z)
        co[:,1]-=drag*(.019+.011*np.exp(-((a-.092)/.039)**2))
        co[:,1]-=front*fade(.069,.007,a)*.012*fade(.97,1.076,z)*fade(1.246,1.137,z)
        co[:,0]+=np.sign(x)*.017*fade(.05,.145,a)*fade(.26,.169,a)*fade(.72,.21,J)
        co[:,2]-=.024*waist*fade(.276,.194,a)
    if w==HOST:
        co[:,1]+=(back-front)*top*.011
        co[:,1]+=back*.017*waist
    # Cotton compresses where it is tucked and drags diagonally from the armhole.
    folds=top*(.0016*np.sin(19*A+5*J+.5*np.sin(19*J))+.0012*np.sin(12*A-12*J))
    folds+=waist*(.004*np.sin(15*A+2*J)+.004*np.cos(6*A+2*J))
    stretch=1.18 if w==HOST else (1.08 if w==GRAN else 1.)
    folds+=ridge(x*1000/stretch,J*420,WAIST)*(front+.25)
    folds+=ridge(x*1000/stretch,J*420,CHEST)*front
    folds+=back*top*ridge(x*1000/stretch,J*420,
        [(-161,342,-68,303,6,10),(184,302,4,245,9,11),(-191,279,-7,210,6,8),
        (164,285,64,195,7,9),(-155,124,-19,220,8,14),(-122,174,-76,239,6,9),
        (107,37,-70,119,8,12),(-100,30,127,67,8,13),(138,106,17,168,5,9)])
    if w==GARDENER:
        # Bias the compression towards the left-hand tuck. Longer, subdued
        # tension lines travel up towards the braced arm.
        folds+=front*ridge(x*1000,J*420,[
            (-156,132,-27,74,6.6,13),(-108,84,71,126,4.4,11),
            (98,46,18,193,6.3,12),(124,63,69,188,5,11),
            (21,19,-51,146,4,11),(-88,102,-138,199,5.8,12),
            (-157,230,6,364,5.6,12),(-124,231,-28,339,3.3,10)])
    if w==GARDENER:folds*=.32
    if w==GRAN:folds*=.63
    foldshade=np.clip(.5+folds*29,0,1)
    rolled=np.zeros(len(C))
    seam=np.zeros(len(C))
    arm_seams=np.full(len(C),-.14)
    hem_seams=np.full(len(C),-.14)
    # Loosen the sleeves around the upper arm. Shape each on its bone axis.
    rig=hk._rig(arm)
    for s,sign in [('L',1),('R',-1)]:
        armature=rig.arms[s]
        origin=np.array(armature['a0'])
        axis=np.array((armature['b0']-armature['a0']).normalized())
        d=C-origin
        u=d@axis
        outer=d-u[:,None]*axis
        angle=np.arctan2(outer[:,2],outer[:,1])
        m=fade(.157,.222,sign*x)*fade(.05,.104,u)
        # Sleeve heads and inset top stitching on the eased cotton.
        gate=(sign*x>.097)&(z>origin[2]-.259)
        # An armhole follows the crease of the shoulder rather than a
        # section normal to the upper arm. Pull it in beside the armpit.
        dz=(z-origin[2])/stretch
        shoulder=abs(origin[0])+stretch*(.014+.011*fade(-.007,.061,dz)
             -.016*np.exp(-((dz+.06)/.045)**2)+.003*np.sin(y*41))
        d=sign*x-shoulder
        arm_seams[gate]=d[gate]
        folds+=gate*fade(-.181,-.099,dz)*(.0014*np.exp(-((d-.005)/.005)**2)-.0011*np.exp(-((d+.004)/.006)**2))
        if w==HOST:m*=fade(.17,.46,J)
        if w==GRAN:m*=fade(.39,.255,u)
        folds+=m*(.0027*np.sin(6*angle+4*u)+.002*np.cos(5*angle+9*u+sign)+.0021*np.cos(u*138+4*angle))
        co+=m[:,None]*(outer*(.22 if w!=GRAN else .31)+np.array([0,0,-.005]))
        if w==GARDENER:
            # This particular tee has return loops inside each short sleeve.
            # Raise those on the original net so a roll remains continuous even
            # as the deltoid and biceps twist in opposite directions.
            band=u+.005*np.sin(3*angle+.76*sign)+.003*np.cos(4*angle-.3*sign)+.002*sign
            select=fade(.16,.22,sign*x)
            a0=.14-.003*sign
            hem_seams[gate]=band[gate]-a0
            rolled+=select*fade(a0-.002,a0+.005,band)
            seam+=select*(np.exp(-((band-a0+.002)/.0034)**2)*.9+
                 np.exp(-((band-.168)/.0014)**2)*.52+
                 np.exp(-((band-.044-.012*np.sin(angle))/.008)**2)*.64)
            cap=select*(.0041*np.exp(-((band-a0-.007)/.0075)**2)
                -.0029*np.exp(-((band-a0+.002)/.006)**2)+.007*fade(a0,a0+.012,band)
                +.0035*np.exp(-((band-.176)/.009)**2))
            co+=cap[:,None]*outer/np.maximum(np.linalg.norm(outer,axis=1)[:,None],.015)
            co-=select[:,None]*fade(.092,.146,u)[:,None]*axis*(.014+.003*sign)
    if w==GARDENER:
        vertex_float(shirt,'Turnup',rolled)
        vertex_float(shirt,'TopStitch',seam)
    arm_seams=np.where(a>.258,.09,arm_seams)
    if w==HOST:
        a0=np.empty(len(C),dtype='f')
        me.attributes['hk_part'].data.foreach_get('value',a0)
        arm_seams[a0>.5]=-.2
    vertex_float(shirt,'SleeveHead',fade(-.167,-.108,dz))
    vertex_float(shirt,'SleeveEnd',fade(.151,.201,a)*fade(-.240,-.205,dz))
    vertex_float(shirt,'Seam',arm_seams)
    vertex_float(shirt,'Hem',hem_seams)
    vertex_float(shirt,'FoldLight',foldshade)
    co+=n*(folds*(1.55 if w==GARDENER else 1.35)+.0026*top)[:,None]
    if w==HOST:
        flag=np.empty(len(C),dtype='f')
        me.attributes['hk_part'].data.foreach_get('value',flag)
        sel=flag>.5
        co[sel]=C[sel]+n[sel]*(.002*np.cos(80*z[sel]+11*A[sel]))[:,None]
    if w==GRAN:
        # Blouse sleeves have their own fall. Gather the lower sleeve on
        # the wrist bone and keep its opening concentric when the hand turns.
        for s,sign in [('L',1),('R',-1)]:
            armature=rig.arms[s]
            e=np.array(armature['b0'])
            f=np.array(armature['c0']-armature['b0'])
            d=C-e
            t=(d@f)/(f@f)
            rad=d-t[:,None]*f
            tangent=np.cross(f,[0.,0.,1.])
            tangent/=np.linalg.norm(tangent)
            angle=np.arctan2(rad@tangent,rad@np.cross(f/np.linalg.norm(f),tangent))
            radius=np.linalg.norm(rad,axis=1)
            m=fade(.218,.307,sign*x)*fade(-.117,.276,t)
            neck=fade(.774,.925,t)
            gathering=.0046*np.sin(8*angle+3*t)+.003*np.cos(5*angle-6*t)+.0038*np.sin(31*t+4*angle)
            r=(np.maximum(radius,.034)+.007+.008*np.sin(2.74*t)+gathering)*(1-neck)
            r+=neck*(.024+.0017*np.sin(6*angle-2*t))
            new=e+t[:,None]*f+rad*(r/np.maximum(radius,.002))[:,None]
            new[:,2]-=.008*(1-neck)
            co+=(new-co)*m[:,None]
    if w==GRAN:
        # The blouse is cut loose. Take up the corners of the old knit
        # and allow the front to drop in two hanging folds into her lap.
        support=fade(.175,.121,a)*fade(-.052,-.119,y)
        co[:,1]+=support*(.0158*np.exp(-((a-.089)/.05)**2-((z-1.113)/.040)**2)
               -.0107*np.exp(-((a-.102)/.036)**2-((z-1.026)/.095)**2))
        co[:,1]-=support*.005*fade(1.132,1.023,z)*fade(.832,.912,z)*np.sin(x*90.-z*7.8+1)
        fair(me,co,support*fade(1.241,1.163,z)*fade(.969,1.05,z)*.584,7)
    elif w==GARDENER:
        # Cotton tucks into the waistband, with a little extra ease where
        # it rides over the brass button.
        band=front*fade(.158,.094,a)*fade(1.021,1.081,z)*fade(1.2,1.131,z)
        co[:,1]+=band*(.010-.004*np.sin(49*x+13*z))
        fair(me,co,band*.22,3)
        lift=fade(1.309,1.224,z)*fade(1.065,1.167,z)*front*fade(.202,.141,a)
        co[:,1]+=lift*(.012*np.exp(-((a-.086)/.039)**2-((z-1.201)/.045)**2)
                 -.008*np.exp(-((a-.117)/.026)**2-((z-1.145)/.059)**2))
        fair(me,co,lift*.46,5)
    else:
        # Ease the long diagonal on his back and soften the pinched
        # shoulder when he lifts the weight with both hands.
        shoulder=back*fade(1.014,1.255,z)*fade(1.692,1.602,z)*fade(.372,.242,a)
        fair(me,co,.33*shoulder,3)
    import region_guests_pressing as pressing
    pulse=pressing.shirt(arm,shirt,w,C,co,n,top,front,back,waist,sel if w==HOST else None)
    setverts(me,co)
    # Keys on this shell add a little drag between movements of the skeleton.
    shift=n*(waist*(.0048*np.sin(A*5+J*11)+.003*np.cos(A*8-J*8)))[:,None]
    shift[:,2]-=.005*waist*np.cos(A*3)
    if w==HOST:shift[sel]=0
    if w==GRAN:shift*=fade(.31,.17,a)[:,None]
    shirt.shape_key_add(name='Tailored')
    shape=shirt.shape_key_add(name='Compression')
    shape.slider_min=-1
    shape.data.foreach_set('co',np.ascontiguousarray(co+shift,dtype='f').ravel())
    for f,g in B.frames():
        follow=0
        if w==GARDENER and B.STATE=='B':
            follow=B.at([(84,-.06),(99,.77),(105,.47),(111,-.75),(117,-.15),
                   (121,.7),(125,.38),(127,.69),(129,.47),(134,.31)],g)[0]
        if w==HOST:
            follow=.78*(E(g,261,273)-E(g,274,285))
        shape.value=follow+.182*sin(g*.128+w.count('E'))
        shape.keyframe_insert('value',frame=f)
    pressing.tension(shirt,w,co,pulse)
    if w==HOST:
        damp=np.exp(-((x-.141)/.102)**2-((z-1.526)/.107)**2)*fade(-.055,.043,y)
        damp+=.64*np.exp(-((x-.215)/.075)**2-((z-1.489)/.090)**2)*fade(-.058,.006,y)
        vertex_float(shirt,'Sweat',damp)
    return shirt

def boundary(me):
    from collections import Counter
    edges=Counter(tuple(sorted(e)) for p in me.polygons for e in p.edge_keys)
    free={};loops=[]
    for (i,j),n in edges.items():
        if n==1:
            free.setdefault(i,[]).append(j)
            free.setdefault(j,[]).append(i)
    seen=set()
    for a in free:
        if a in seen:continue
        loop=[a];seen.add(a)
        while True:
            i=next((j for j in free[loop[-1]] if j not in seen),None)
            if i is None:break
            loop.append(i);seen.add(i)
        if len(loop)>7:loops.append(loop)
    return loops

def rolled_cuffs(arm,shirt,w):
    # Irregular doubled hem with an eased outer lip. Same skinning as the
    # binding below it. Vary fold width around the circumference and by side.
    co=hk._np_co(shirt.data)
    normals=norm(shirt.data)
    rig=hk._rig(arm)
    colour={GARDENER:'DBA43A',HOST:'54302E',GRAN:'722D2E'}[w]
    roll=G.material(w+' Turned cotton',colour,.73,Sheen_Weight=.25)
    dark=G.material(w+' Fold return',{GARDENER:'AC731A',HOST:'392225',GRAN:'552027'}[w],.79)
    for loop in boundary(shirt.data):
        coords=co[loop]
        center=coords.mean(0);x,y,z=center
        if z<.9:continue
        sleeve=abs(x)>.21
        if not sleeve and z<1.3:continue
        if sleeve and w==GARDENER:continue
        if not sleeve:
            import region_guests_trim as trim
            trim.neckband(shirt,loop[::2] if w==GARDENER else loop,w)
            continue
        if sleeve:
            A=rig.arms['R' if x<0 else 'L']
            axis=np.array(((A['b0']-A['a0']) if w!=GRAN else (A['c0']-A['b0'])).normalized())
            curve=[(-.004,-.003),(0,-.002),(.002,.002),(.0005,.005),(-.004,.007),
                   (-.011,.006),(-.016,.008),(-.022,.007),(-.025,.005),(-.026,.001),(-.019,-.003)]
            if w!=GARDENER:curve=[(-.004,-.003),(.0005,-.002),(.001,.0015),(-.001,.0028),(-.005,.0031),(-.012,.0022),(-.015,0)]
        vv=[];ff=[];weights=[]
        count=len(loop)
        for i,(off,lift) in enumerate(curve):
            for j,k in enumerate(loop):
                phase=j*2*pi/count
                p=coords[j]
                d=p-center
                n=d-axis*(d@axis)
                n/=np.linalg.norm(n)+1e-9
                wrinkle=.19*sin(3*phase+rad(9)*i)+.13*cos(5*phase+rad(12)*i)
                shift=off*(1+wrinkle)
                vv.append(p+axis*shift+n*(lift*(1+wrinkle*.5)))
                weights.append((k,k,0))
                if i:
                    a=(i-1)*count+j; b=(i-1)*count+(j+1)%count
                    face=(a,b,b+count,a+count)
                    normal=np.cross(vv[b]-vv[a],vv[a+count]-vv[a])
                    if j==0 and i==3:flip=normal@n<0
                    ff.append(face)
        if flip:ff=[f[::-1] for f in ff]
        ob=G.mesh(w+' Rolled sleeve',vv,ff,roll)
        ob.data.materials.append(dark)
        for p in ob.data.polygons:
            if p.index//count in (0,len(curve)-2):p.material_index=1
        attach_weights(ob,shirt,weights)
        md=ob.modifiers.new('Eased turn','SUBSURF');md.levels=0;md.render_levels=1

def dress(arm,w):
    parts=hk.parts(arm)
    hidden_skin(parts['body'],w)
    shirt=shirt_fit(arm,parts[TEES[w]],w)
    rolled_cuffs(arm,shirt,w)
    if w==GARDENER:
        import region_guests_trim as trim
        denim_fit(parts[DENIM])
        trim.denim_trim(parts[DENIM])

def denim_fit(pants):
    # Ease pulled from the lap to the knee and stacked at the ankle. Keep
    # the area directly carrying her left palm smooth. The back folds crowd
    # together where her knees are fully bent over the garden tiles.
    resample(pants,False)
    me=pants.data
    import region_guests_pressing as pressing
    if B.STATE=='D':
        pressing.densify(me,lambda x,y,z: .091<z<.213 or .362<z<.576 or (.708<z<.79 and y<.002))
    co=hk._np_co(me)
    x,y,z=co.T
    cx=np.interp(z,[.09,.20,.43,.57,.72,.9],[.162,.164,.127,.112,.099,.089])
    cy=np.interp(z,[.09,.28,.44,.56,.72,.91],[-.046,-.031,-.045,-.050,-.036,-.008])
    u=abs(x)-cx
    v=y-cy
    a=np.arctan2(u,-v)
    side=fade(-.014,.048,u)
    ext=side*fade(.060,.128,abs(x))
    sec=np.sign(x)
    front=fade(.013,-.039,v)
    fold=np.zeros_like(z)
    ankle=fade(.073,.126,z)*fade(.30,.186,z)
    knee=fade(.319,.431,z)*fade(.61,.471,z)
    pull=fade(.58,.717,z)*fade(.871,.742,z)
    # A few horizontal rolls across the deep bend, pulled towards one seam.
    for c,d,s,h in [(.404,.038,.8,.006),(.372,.037,1.8,.0055),(.447,.036,.38,.007),
                     (.498,.044,-1,.005),(.552,.049,-.86,.0038),
                     (.106,.016,.4,.0058),(.139,.022,-.7,.0075),(.175,.021,.307,.005),
                     (.228,.025,.87,.0048),(.725,.072,1.,.0052),(.769,.035,1.4,.0058)]:
        dist=z-c+.022*np.cos(a+s)+.018*sec*np.sin(2*a-c*22)
        q=dist/(d*.48)
        fold+=h*(1.-1.72*q*q)*np.exp(-q*q)
    drape=ankle+knee*(1.-.91*front)+pull*(1.-.85*front)
    d=fold*drape+.0022*np.sin(9*a+15*z)*drape+.0023*drape
    seam=(v-.009*np.sin(8*z)-.006*(z-.5))
    d+=ext*fade(.91,.84,z)*(.0028*np.exp(-(seam/.006)**2)-.00097*np.exp(-((seam-.008)/.005)**2))
    # Break up the lower hem and the folds above the sneaker.
    d+=fade(.109,.075,z)*(.0024*np.cos(7*a)+.0018*np.sin(4*a))
    vertex_float(pants,'Denim crease',np.clip(.5+d*39.,0.,1.))
    vertex_float(pants,'Outseam',seam)
    vertex_float(pants,'Outer leg',ext)
    vertex_float(pants,'Weather knees',knee*front)
    out=pressing.trousers(pants,co,u,v,a,d)
    setverts(me,out)
