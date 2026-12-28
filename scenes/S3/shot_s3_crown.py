"""Sunlit tips on the far side of the fork.

Use the tree's own Geometry Nodes, so the leaves open and then shimmer in
the same gusts. Each spray grows from the fixed scaffold behind the fruit.
"""
import math
import random
import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.kdtree import KDTree


# Attachment on old wood, tip and spread of short laterals, metres.
_SPURS=(
    ((-.754,-.942,3.119),(-.65,-1.225,3.178),.202),
    ((-.669,-.867,3.059),(-.477,-.928,3.155),.154),
    ((-.249,-.648,3.235),(-.361,-.718,3.084),.185),
    ((-.270,-.497,3.157),(-.276,-.307,3.112),.185),
    ((-.474, .131,3.120),(-.355, .009,3.068),.191),
    ((-.159, .064,2.927),(-.058, .270,3.063),.211),
    (( .455, .519,2.834),( .185, .621,3.025),.228),
    (( .564, .800,2.920),( .253, .934,2.888),.221),
    (( .593,1.096,3.073),( .216,1.084,2.789),.223),
    (( .455, .519,2.834),( .219, .366,2.995),.236),
    ((-.079, .095,2.822),(-.241, .466,3.075),.212),
    ((-.270,-.497,3.157),(-.118,-.359,3.029),.174),
)


def _air(tree,stems,crown):
    """Sample the wind already baked into this portion of the crown.

    Both the petiole root and the wood it grows from are deflected in
    this same field. Taper the displacements to zero at the scaffold.
    """
    source=tree.data.shape_keys
    def read(data):
        pts=np.empty((len(data),3),np.float32)
        data.foreach_get('co',pts.ravel())
        return pts
    rest=read(source.key_blocks[0].data)
    anchors=np.array([a for a,b,span in _SPURS])
    index=KDTree(len(rest)-600)
    for i,p in enumerate(rest[600:],600):
        index.insert(p,i)
    index.balance()
    for ob in (stems,crown):
        p=read(ob.data.vertices)
        # Twelve neighbouring motion samples, with a soft influence
        # radius so a stem can cross the space between two shoots.
        neighbours=[index.find_n(q,12) for q in p]
        which=np.array([[i for _,i,d in group] for group in neighbours])
        gap=np.array([[d for _,i,d in group] for group in neighbours])
        weights=(gap**2+.009)**-1
        weights/=weights.sum(1,keepdims=True)
        reach=np.linalg.norm(p[:,None]-anchors[None,:],axis=2).min(1)
        reach=np.clip((reach-.026)*3.66,0.,1.)
        weights*=(reach**2*(3.-2.*reach))[:,None]
        base=ob.shape_key_add(name=source.key_blocks[0].name)
        for old in list(source.key_blocks)[1:]:
            diff=read(old.data)-rest
            bend=np.einsum('ij,ijk->ik',weights,diff[which])
            layer=ob.shape_key_add(name=old.name)
            layer.slider_min=old.slider_min
            layer.slider_max=old.slider_max
            layer.data.foreach_set('co',(p+bend).astype('f').ravel())
        anim=base.id_data.animation_data_create()
        anim.action=source.animation_data.action
        anim.action_slot=source.animation_data.action_slot


def apply(sc):
    tree=bpy.data.objects.get('TREE_Foliage')
    if not tree or tree.type!='MESH' or not tree.modifiers.get('TREE_Foliage'):return
    import region_tree as T
    rng=random.Random(22168)
    wood=T.Draw()
    leaves=[]
    def ray(az,z):
        return V((math.cos(az),math.sin(az),z)).normalized()
    for i,(a,b,span) in enumerate(_SPURS):
        start=V(a)
        end=V(b)
        axis=(end-start).normalized()
        bow=ray(i*1.42,.5)*.043
        path=[start-axis*.018,start.lerp(end,.35)+bow,start.lerp(end,.79)+bow*.76,end]
        wood.tube(path,[.007,.0051,.0032,.0016],'Twig',6,cap=False)
        for j,u in enumerate([1.,.89,.79,.67,.58]):
            p=T.at(path,u)
            az=i*1.756+j*2.4+rng.uniform(-.328,.436)
            last=p+ray(az,rng.uniform(-.433,.71))*span*rng.uniform(.61,1.16)
            mid=p.lerp(last,.47)+ray(az+.98,.86)*.035
            twig=[p,mid,last]
            wood.tube(twig,[.0033,.0021,.0009],'Twig',4,cap=False)
            for k,t in enumerate((1.,.914,.781,.689,.511,.337)):
                pos=T.at(twig,t)
                h=az+2.39*k+rng.uniform(-.4,.4)
                for l in range(3 if k<2 else 2):
                    angle=(rng.uniform(-1.32,.94),rng.uniform(-.572,.91),h+l*2.42)
                    leaf=(pos,rng.randrange(12),angle,rng.uniform(1.01,1.42),
                          rng.uniform(.63,.87) if l==0 else .17,rng.uniform(-3.2,5.2))
                    leaves.append(leaf)

    def put(name,coords,faces):
        me=bpy.data.meshes.new('S3_'+name)
        me.from_pydata(coords,[],faces)
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        sc.collection.objects.link(ob)
        return ob
    stems=put('Back spurs',wood.v,wood.f)
    stems.data.materials.append(bpy.data.materials['TREE_Twig'])
    points,j,ang,size,opening,phase=zip(*leaves)
    crown=put('Back leaves',points,[])
    T.attr(crown.data,'species',j,'INT')
    T.attr(crown.data,'angle',ang,'FLOAT_VECTOR')
    T.attr(crown.data,'radius',size)
    T.attr(crown.data,'initial',opening)
    T.attr(crown.data,'early',phase)
    crown.modifiers.new('S3_Growth','NODES').node_group=tree.modifiers['TREE_Foliage'].node_group
    _air(tree,stems,crown)
