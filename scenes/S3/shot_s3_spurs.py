"""Leaf passage and the three shoots in the two camera distances of S3."""
import math
import bpy
import numpy as np
from mathutils import Vector as V
from shot_s3_summer import multiply


def _coords(layer):
    p=np.empty((len(layer),3),'f')
    layer.foreach_get('co',p.ravel())
    return p.astype(float)


def _unit(v):
    return v/np.maximum(1.e-10,np.linalg.norm(v,axis=-1,keepdims=True))


def _rings(p,n):
    return p[:n*16].reshape(n,16,3).mean(axis=1)


def _nearest(points,axis):
    # Coordinates along the polyline, continuous at adjoining rings.
    # A nearest-vertex offset would stretch the fine pores along the wood.
    edges=np.diff(axis,axis=0)
    e2=(edges*edges).sum(1)
    i=np.sum((points[:,None]-axis)**2,axis=2).argmin(1)
    left=np.maximum(0,i-1)
    right=np.minimum(len(axis)-2,i)
    def distance(j):
        t=np.clip(((points-axis[j])*edges[j]).sum(1)/e2[j],0,1)
        return ((points-axis[j]-t[:,None]*edges[j])**2).sum(1),t
    d0,t0=distance(left)
    d1,t1=distance(right)
    return np.where(d0<d1,left,right),np.where(d0<d1,t0,t1)[:,None]


def _lerp(values,along):
    j,t=along
    return values[j]+t*(values[j+1]-values[j])


def _write(ob,transform):
    me=ob.data
    keys=me.shape_keys.key_blocks
    for j,block in enumerate(keys):
        pts=transform(_coords(block.data)).astype('f').ravel()
        block.data.foreach_set('co',pts)
        if not j:me.vertices.foreach_set('co',pts)
    me.update()


def _hook(ob):
    n=109
    m=16*n
    def change(p):
        centre=_rings(p,n)
        # Five millimetres of wood up to the last 20 cm. Work in
        # each deflected key's cross section, including the details.
        length=np.linalg.norm(np.diff(centre,axis=0),axis=1)
        remaining=np.r_[length[::-1].cumsum()[::-1],0.]
        d=.0005+.0045*np.minimum(1.,remaining/.20)
        tube=p[:m].reshape(n,16,3)
        tube+=_unit(tube-centre[:,None])*d[:,None,None]
        edges=_nearest(p[m:],centre)
        base=_lerp(centre,edges)
        p[m:]+=_unit(p[m:]-base)*_lerp(d[:,None],edges)
        return p
    _write(ob,change)
    mat=ob.data.materials[0].copy()
    mat.name='S3_Hook bark'
    multiply(mat,(.55,.50,.47))
    ob.data.materials[0]=mat


def _dots(me):
    # The lenticels are closed, separate islands. Read the index of
    # each one once so the same pores are prominent in every wind key.
    k=me.materials.find('TREE_Pore')
    vertices=set()
    for f in me.polygons:
        if f.material_index==k: vertices.update(f.vertices)
    v=np.array(sorted(vertices))
    groups=np.split(v,np.flatnonzero(np.diff(v)!=1)+1)
    pores=[]
    for g in groups:
        if len(g)==25: pores.append(g)    # one of the bract scars
        elif len(g)%20==0:pores.extend(g.reshape(-1,20))
    return pores[::6]


def _line(c,i):
    # Maintain a little camber. Join the straight distal wood smoothly to
    # the upper branch and never translate the terminal stalk attachment.
    h=c[:,2]-c[-1,2]
    high=np.array([np.interp(.27,h[::-1],col[::-1]) for col in c.T])
    if i:
        # Screen right is to the north-east on the young fruit.
        high=c[-1]+np.array([.026,.063,.270])
    u=h[:,None]/.27
    bow=np.array([.001,.0035 if i else -.004,0])
    line=c[-1]+(high-c[-1])*u+4*u*(1-u)*bow
    t=((h-.20)/(h[0]-.20)).clip(0,1)[:,None]
    new=line+(c-line)*t*t*(3-2*t)
    new[-1]=c[-1]
    return new


def _round_nodes(ob):
    """Soften the knuckle at a leaf scar without losing its cork.
    Convolve the radius along the wood, leaving the stalk seat alone.
    Use the same radial correction for attached scars in every bend.
    """
    n=43
    m=n*16
    rest=_coords(ob.data.vertices)
    axis=_rings(rest,n)
    along=_nearest(rest[m:],axis)
    radius=np.linalg.norm(rest[:m].reshape(n,16,3)-axis[:,None],axis=2).mean(1)
    dist=np.r_[0,np.linalg.norm(np.diff(axis,axis=0),axis=1).cumsum()]
    blur=np.exp(-.5*((dist[:,None]-dist)/.0058)**2)
    blur/=blur.sum(1,keepdims=True)
    weight=.88*np.clip((dist[-1]-dist-.003)/.009,0,1)
    gain=1.+weight*((blur@radius)/radius-1.)
    detail=_lerp((gain*radius)[:,None],along)/_lerp(radius[:,None],along)
    def adjust(p):
        c=_rings(p,n)
        ring=p[:m].reshape(n,16,3)
        ring[:]=c[:,None]+(ring-c[:,None])*gain[:,None,None]
        mid=_lerp(c,along)
        p[m:]=mid+(p[m:]-mid)*detail
        return p
    _write(ob,adjust)


def _wood(ob,i,mat):
    me=ob.data
    n=43
    m=n*16
    original=_coords(me.vertices)
    centre=_rings(original,n)
    shape=_line(centre,i)
    shift=shape-centre
    # Square the ring planes up to the new axis. Transport the material
    # coordinates, original section irregularities and wind displacements.
    def tangents(c):
        return _unit(np.gradient(c,axis=0))
    R=np.array([V(a).rotation_difference(V(b)).to_matrix()
                for a,b in zip(tangents(centre),tangents(shape))])
    pores=_dots(me)
    along=_nearest(original[m:],centre)
    lerpR=_lerp(R.reshape(n,9),along).reshape(-1,3,3)
    def change(p):
        c=_rings(p,n)
        q=c+shift
        tube=p[:m].reshape(n,16,3)
        offsets=np.einsum('ijk,ilk->ilj',R,tube-c[:,None])*1.5
        tube[:]=q[:,None]+offsets
        radius=np.linalg.norm(offsets,axis=2).mean(1)
        foot=_lerp(q,along)
        radial=np.einsum('ijk,ik->ij',lerpR,p[m:]-_lerp(c,along))
        size=_lerp(radius[:,None],along)
        dist=np.linalg.norm(radial,axis=1,keepdims=True)
        # Low domes of cork at the old growth nodes.
        r=dist*1.5
        limit=size*(.98+.12*np.tanh((r/size-.98)*4))
        p[m:]=foot+_unit(radial)*np.where(r<size*.98,r,limit)
        for ix in pores:
            mid=p[ix].mean(0)
            base=foot[ix-m].mean(0)
            normal=_unit(mid-base)
            local=p[ix]-mid
            side=local-(local@normal)[:,None]*normal
            # A pale, flattened, round cork fleck. The tiny closed base
            # sinks into the wood, even as a ring bends in the breeze.
            width=np.linalg.norm(side,axis=1).max()
            # Limit the broadest bract flecks to 1.86 mm across.
            scale=min(.00093/max(1.e-6,width),6.)
            p[ix]=base+normal*size[ix-m].mean()*1.013+side*scale+(local-side)*.73
        radial=p[m:]-foot
        p[m:]=foot+_unit(radial)*np.minimum(np.linalg.norm(radial,axis=1,keepdims=True),1.35*size)
        return p
    _write(ob,change)
    _round_nodes(ob)
    me.materials[0]=mat
    # Spur leaves have their own animation. Offset the socket in rest
    # space and let the original individual gusts roll the four blades.
    for j in range(7):
        leaf=bpy.data.objects.get('TREE_Spur_leaf_%d_%02d'%(i,j))
        if not leaf: continue
        if j not in (0,3):
            leaf.hide_render=True
        else:
            h=(.019 if j==0 else .042)
            k=np.abs(centre[:,2]-centre[-1,2]-h).argmin()
            leaf.delta_location=shift[k]


def _dry_shoot(mat,bs):
    # Use the rest attribute for the bleached bark and pale flecks.
    # Otherwise the pore pattern could slide along a bending shoot.
    import region_tree as tree
    co=tree.attrib(mat,'TREE_rind','Vector')
    patch=tree.noise(mat,co,161,4)
    fibre=tree.noise(mat,tree.vec(mat,'MULTIPLY',co,(1.,1.,.34)),868,2)
    dist=tree.cells(mat,tree.vec(mat,'MULTIPLY',co,(1.,1.,1.18)),297)
    eye=tree.remap(mat,tree.mathn(mat,'ADD',dist,tree.mathn(mat,'MULTIPLY',fibre,.16)),.239,.155)
    base=bs.inputs['Base Color'].links[0].from_socket
    bark=tree.mix(mat,.54,base,tree.remap(mat,fibre,.278,.697,.34,1.68),'MULTIPLY')
    bark=tree.mix(mat,.32,bark,tree.remap(mat,patch,.308,.68,.43,1.58),'MULTIPLY')
    pale=tree.mix(mat,tree.remap(mat,patch,.33,.64),'C3AA88','FEEFD6')
    normal=bs.inputs['Normal'].links[0].from_socket
    tree.shade(mat,bs,tree.mix(mat,eye,bark,pale),None,tree.bump(mat,fibre,.39,.000142,normal))


def _pair():
    objects=bpy.data.objects
    wood=objects.get('TREE_Fruitwood_0')
    if not wood or wood.type!='MESH':return
    mat=wood.data.materials[0].copy()
    mat.name='S3_Fruiting wood'
    bs=multiply(mat,(1.,1.34,1.205))
    _dry_shoot(mat,bs)
    rough=bs.inputs['Roughness']
    for wire in list(rough.links):mat.node_tree.links.remove(wire)
    rough.default_value=.75
    for i in range(2):_wood(objects['TREE_Fruitwood_%d'%i],i,mat)
    # Remove the young curtain only. Keep the far crown and its wind.
    canopy=objects['TREE_Foliage'].data
    r=canopy.attributes['radius'].data
    sizes=np.empty(len(r),'f')
    r.foreach_get('value',sizes)
    sizes[:600]=0
    r.foreach_set('value',sizes)
    canopy.update()
    objects['TREE_Hangers'].hide_render=True


def _passage(sc):
    """A lateral shoot close to the first camera mark. All coordinates
    in this small group use the fixed plane of the lens at frame 1.5."""
    leaves=[bpy.data.objects.get('TREE_Spur_leaf_2_%02d'%j) for j in range(8)]
    if any(not o or o.type!='MESH' for o in leaves): return
    curve=bpy.data.curves.new('S3_Low shoot','CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=.00115
    curve.bevel_resolution=2
    curve.resolution_u=3
    curve.use_fill_caps=True
    curve.materials.append(leaves[0].data.materials[0])
    branch=bpy.data.objects.new('S3_Low shoot',curve)
    sc.collection.objects.link(branch)
    branch.location=(2.455,-1.349,1.891)
    branch.rotation_euler=(math.radians(96.2),0,math.radians(59.85))
    def stick(points):
        sp=curve.splines.new('BEZIER')
        sp.bezier_points.add(len(points)-1)
        for p,(co,r) in zip(sp.bezier_points,points):
            p.co=co
            p.radius=r
            p.handle_left_type=p.handle_right_type='AUTO'
    stem=[(-.197,-.021,-.152),(-.083,-.014,-.148),
          (-.047,-.016,-.144),(.002,-.021,-.146),(.071,-.018,-.149)]
    stick(list(zip(stem,(2.,1.57,1.27,1.,.67))))
    # blade index, x,y, depth in mm, blade length, in-plane angle,
    # roll and tilt. Stagger petioles on both sides of the branch.
    positions=[
        (3,-44,25,121,75,-11,12,-4),(6,-1,23,108,74,174,-9,4),(7,43,26,131,77,9,-14,-5),
        (2,-40,6,104,67,191,14,0),(3,3,5,128,73,4,-10,-6),(1,43,7,111,74,170,8,-3),
        (7,-42,-14,137,76,-7,12,3),(6,-1,-14,114,73,158,-15,-3),(3,46,-14,139,75,-18,9,6),
        (5,-45,-31,103,71,173,-9,-3),(7,-1,-35,131,75,7,3,6),(7,32,-31,109,79,174,-5,0)]
    def appear(o):
        for f,hidden in ((11,False),(12,True)):
            o.hide_render=hidden
            o.keyframe_insert('hide_render',frame=f)
    appear(branch)
    # Cool, deeply shaded leaves against the brighter blades behind.
    # The crowns and the four blades at the macro marks keep their own
    # colour. These overrides belong to the low shoot only.
    colours={}
    for tone,rgb in [('mid',(.99,.89,1.94)),('deep',(.55,.52,1.40)),
                     ('light',(1.14,1.08,2.02))]:
        mat=leaves[0].data.materials[1].copy()
        mat.name='S3_In shadow '+tone
        multiply(mat,rgb)
        nt=mat.node_tree
        tx=next(n for n in nt.nodes if n.type=='BSDF_TRANSLUCENT')
        sock=tx.inputs['Color']
        grade=nt.nodes.new('ShaderNodeMixRGB')
        grade.blend_type='MULTIPLY'
        grade.location=tx.location+V((-250,210))
        grade.inputs[0].default_value=1.
        grade.inputs[2].default_value=(*rgb,1.)
        nt.links.new(sock.links[0].from_socket,grade.inputs[1])
        nt.links.new(grade.outputs[0],sock)
        colours[tone]=mat
    for j,(ix,x,y,depth,L,a,r,t) in enumerate(positions):
        o=bpy.data.objects.new('S3_Passing leaf %02d'%j,leaves[ix].data)
        sc.collection.objects.link(o)
        o.parent=branch
        o.material_slots[1].link='OBJECT'
        tone='deep' if j in (1,6,7) else 'light' if j in (3,8) else 'mid'
        o.material_slots[1].material=colours[tone]
        # Fit the actual blade only, excluding the petiole and midrib.
        ids={v for p in o.data.polygons if p.material_index==1 for v in p.vertices}
        xyz=_coords(o.data.vertices)[sorted(ids)]
        centre=xyz.mean(0)
        scale=L*.001/np.ptp(xyz[:,0])
        o.scale=(scale,)*3
        o.rotation_euler=tuple(map(math.radians,(r,t,a)))
        o.location=V((x,y,-depth))*.001-o.rotation_euler.to_matrix()@V(centre)*scale
        q=o.location
        root=V(min(stem[1:],key=lambda p:abs(p[0]-q.x)))
        mid=root.lerp(q,.55)+V((.004,0,-.003))
        stick([(root,.87),(mid,.64),(q,.53)])
        appear(o)
    # The emerging upper leaves respond to the gust with the stem. The
    # very slow rightward drift across the join is under a millimetre.
    # A little lift into the rise keeps the motion of the dark mass
    # below 2% of the screen width, including the shutter samples.
    for f,x,y,turn in [(-1,-.64,-.92,-.14),(1,-.37,-.525,-.06),(2,.02,.580,0),
                        (4,.81,-.52,.22),(7,1.07,-.9,.52),(11,.28,-.57,.19)]:
        branch.delta_location=branch.rotation_euler.to_matrix()@V((x*.001,y*.001,0))
        branch.delta_rotation_euler.z=math.radians(turn)
        branch.keyframe_insert('delta_location',frame=f)
        branch.keyframe_insert('delta_rotation_euler',index=2,frame=f)


def _limb(sc):
    # The real scaffold bark and its UV relief, close behind the low
    # shoot. The rising camera carries the axis through the two pears.
    if not bpy.data.objects.get('TREE_Fork_three_scaffolds'):return
    import region_tree as tree
    mid=V((2.15,-1.17,2.05))
    axis=V((.478,.823,.31)).normalized()
    wood=tree.Draw()
    path=[axis*(.005*j) for j in range(-70,71)]
    # Two old growth collars break up the silhouette of the straight limb.
    tree.rind(wood,path,[.027,.025,.024],'Bark',32,301,collars=(.315,.587))
    # The older wood has more dark, ridged bark than the new tips.
    wood.tip=[.27*t for t in wood.tip]
    limb=wood.emit('Near limb',sc.collection)
    limb.name=limb.data.name='S3_Near limb'
    limb.location=mid
    # Keep the shared crossing fixed through 12. The last corner clears
    # below the shutter's field of view before the exposure at 14.
    for f,dz in [(12,0.),(13,.025),(14,.064)]:
        limb.location.z=mid.z-dz
        limb.keyframe_insert('location',index=2,frame=f)
    for f,hide in [(13,False),(14,True)]:
        limb.hide_render=hide
        limb.keyframe_insert('hide_render',frame=f)


def apply(sc):
    ob=bpy.data.objects.get('TREE_Whip')
    if ob and ob.type=='MESH':_hook(ob)
    _pair()
    _passage(sc)
    _limb(sc)
