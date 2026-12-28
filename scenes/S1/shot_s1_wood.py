"""The returning spur on the right-hand bough, before fruit set."""
import numpy as np
import bpy
from mathutils import Vector, Matrix, Quaternion
import base as B


def pigment(mat,kind,slot,gain):
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type==kind)
    inp = shader.inputs[slot]
    step = tree.nodes.new('ShaderNodeVectorMath')
    step.operation = 'MULTIPLY'
    step.location = shader.location + Vector((-224,142))
    tree.links.new(inp.links[0].from_socket,step.inputs[0])
    step.inputs[1].default_value = gain
    tree.links.new(step.outputs[0],inp)


def points(data):
    p = np.empty((len(data),3),'f')
    data.foreach_get('co',p.ravel())
    return p.astype(float)


def axis(p):
    return p[:109*16].reshape(109,16,3).mean(axis=1)


def along(centres,positions):
    from mathutils.kdtree import KDTree
    guide = KDTree(len(centres))
    for j,p in enumerate(centres):
        guide.insert(p,j)
    guide.balance()
    return np.fromiter((guide.find(p)[1] for p in positions),int,len(positions))


def frames(line):
    # Transport a radial frame without flipping across either inflection.
    right = Vector((0.,1.,0.))
    axes = []
    for tangent in np.gradient(line,axis=0):
        normal = Vector(tangent).normalized()
        up = normal.cross(right).normalized()
        right = up.cross(normal)
        axes.append((right,up,normal))
    return np.array(axes)


def rosette(leaf,j):
    # Fan the existing eight blades around their own joints. Keep the
    # characteristic curled and worn surfaces, and the flutter of each.
    # The return goes west. The upper leaves turn up to the light and
    # two curl down over the blossom.
    laterals = ((.87,.45,-.58,.43), (.73,.33,.72,-.43),
                (-.27,-.78,-.91,-.18),(-.78,.18,-.42,-.77),
                (-.88,-.31,.55,.37),(.36,.74,-.68,.27),
                (.74,.16,.58,-.21),(-.97,-.11,-.35,.25))
    dx,dy,dz,roll = laterals[j]
    midrib = Vector((dx,dy,dz)).normalized()
    rim = Vector((-.22,.86,.49)).cross(midrib).normalized()
    normal = midrib.cross(rim)
    aim = Matrix((midrib,rim,normal)).transposed().to_quaternion()
    leaf.delta_rotation_quaternion = aim @ Quaternion((1,0,0),roll) @ leaf.rotation_quaternion.inverted()
    leaf.delta_scale = (1.74,1.80,1.65) if j<6 else (1.55,1.72,1.55)
    # First thirteen eight-sided rings in TREE's close_leaf.
    mesh = leaf.data
    for data in [mesh.vertices]+[k.data for k in mesh.shape_keys.key_blocks]:
        rings = np.array([p.co for p in data[:104]]).reshape(13,8,3)
        core = rings.mean(axis=1,keepdims=True)
        pts = core+2.45*(rings-core)
        for p,q in zip(data[:104],pts.reshape(-1,3)):
            p.co = q
    mesh.update()


def collar(scene):
    """Carry the taper of the right scaffold down to the returning shoot."""
    mesh = scene.objects['TREE_Fork_three_scaffolds'].data
    p = points(mesh.vertices)
    # The last twenty sections of the third limb in TREE.framework.
    rings = p[-20*54:].reshape(20,54,3)
    mid = rings.mean(axis=1,keepdims=True)
    radial = rings-mid
    d = np.linalg.norm(radial,axis=2,keepdims=True)
    neck = np.linspace(0.,1.,len(rings))[:,None,None]
    rings[:] += .00595*neck**2.1*radial/d
    rings[-1] += np.array((-.0016,-.0008,-.0036))
    mesh.vertices.foreach_set('co',p.astype('f').ravel())
    mesh.update()


def hook(tree,scene):
    collar(scene)
    o = scene.objects['TREE_Whip']
    mesh = o.data
    rest = points(mesh.vertices)
    line = axis(rest)
    # Keep the same socket in the old wood and let the terminal growth
    # turn out toward the water before coming back under the right limb.
    curl = np.array(tree.smooth([
        B.LIMBS[2],(-2.278,-2.145,2.56),(-2.334,-2.159,2.503),
        (-2.39,-2.119,2.471),(-2.436,-2.018,2.419),(-2.462,-1.958,2.375),
        (-2.466,-1.873,2.319),(-2.444,-1.831,2.276),(-2.413,-1.8,2.235),
        (-2.374,-1.775,2.218),(-2.326,-1.775,2.174),(-2.298,-1.765,2.12),
        (-2.293,-1.743,2.039),(-2.267,-1.731,1.988),(-2.224,-1.749,1.963),
        (-2.17,-1.755,1.951),(-2.118,-1.775,1.935),(-2.044,-1.813,1.939),
        (-1.95,-1.795,1.963)],6))
    turn = frames(curl).transpose(0,2,1) @ frames(line)
    idx = along(line,rest)
    idx[:109*16] = np.repeat(np.arange(109),16)
    def grow(p):
        # Carry the movement of each original ring through every bend key.
        base = axis(p)
        move = base + (curl-line)
        return move[idx]+np.einsum('ijk,ik->ij',turn[idx],p-base[idx])
    def thicken(p):
        mid = axis(p)
        k = along(mid,p)
        remaining = np.linalg.norm(np.diff(mid,axis=0),axis=1)
        remaining = np.r_[np.cumsum(remaining[::-1])[::-1],0.]
        d = .0005 + .0045*np.minimum(1.,remaining/.20)
        radial = p-mid[k]
        lengths = np.maximum(np.linalg.norm(radial,axis=1),1e-9)
        return p + radial*(d[k]/lengths)[:,None]
    for data in [mesh.vertices]+[key.data for key in mesh.shape_keys.key_blocks]:
        p = thicken(grow(points(data)))
        data.foreach_set('co',p.astype('f').ravel())
    mesh.update()
    # Petiole and flower origins have their own wind keys. Translate the
    # sockets in rest space, leaving their flutter and spring unchanged.
    sites = [int(np.argmin(abs(line[:,2]-line[-1,2]-dz)))
             for dz in (.057,.089,.116,.153,.168,.182,.224,.317)]
    def carry(name,k):
        scene.objects[name].delta_location = curl[k]-line[k]
    for j,k in enumerate(sites):
        name = 'TREE_Spur_leaf_2_%02d'%j
        carry(name,k)
        rosette(scene.objects[name],j)
    carry('TREE_May_cluster2',108)
    tip = scene.objects['TREE_May_cluster2']
    tip.scale *= 1.3923
    # The last corymb hangs under its own weight, below the wake.
    up = tip.rotation_quaternion @ Vector((0,0,1))
    tip.delta_rotation_quaternion = up.rotation_difference(Vector((-.109,.88,-.74)))
    for j,k in enumerate((sites[0],sites[3])):
        flower = 'TREE_Hook_flowers_'+str(j)
        carry(flower,k)
        scene.objects[flower].scale *= 1.12
    slot = next(s for s in o.material_slots if s.name=='TREE_Whips')
    m = slot.material.copy()
    m.name = 'S1_Winter wood'
    slot.material = m
    pigment(m,'BSDF_PRINCIPLED','Base Color',(.55,.50,.47))
