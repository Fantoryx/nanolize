"""Thicken the existing shoot in every bend pose. Grow lenticels in
surface coordinates so that the release carries even the edges of a pore.
"""
from math import pi, sin, cos
import numpy as np
import bpy
from shot_s5_evening import multiply

RINGS, SIDE = 109, 16
TUBE = RINGS*SIDE


def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)


def shoot(xyz):
    return xyz[:TUBE].reshape(RINGS,SIDE,3)


def wood(o):
    mesh = o.data
    keys = mesh.shape_keys.key_blocks
    rows = []
    for layer in keys:
        xyz = np.empty((len(layer.data),3),'f')
        layer.data.foreach_get('co',xyz.ravel())
        xyz = xyz.astype(float)
        centre = shoot(xyz).mean(1)
        if layer == keys[0]:
            # Height along the cambium. Use rest lengths for the taper,
            # otherwise the bark swells every time the bough flexes.
            s = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(centre,axis=0),axis=1))]
            taper = .0005 + .0045*np.minimum((s[-1]-s)/.20,1.)
            idx = np.repeat(np.arange(RINGS),SIDE)
            a = xyz[TUBE:,None,:]-centre[None,:,:]
            neighbours = np.einsum('ijk,ijk->ij',a,a).argmin(axis=1)
            idx = np.r_[idx,neighbours]
        outward = xyz-centre[idx]
        # At a scar or a bud, extend the ring axis to the height of the
        # feature. The sleeve of old bark moves radially, never lengthwise.
        axis = unit(np.gradient(centre,axis=0))[neighbours]
        uv = outward[TUBE:]
        uv -= axis*(uv*axis).sum(axis=1,keepdims=True)
        xyz += unit(outward)*taper[idx,None]
        layer.data.foreach_set('co',xyz.astype('f').ravel())
        if layer == keys[0]:
            mesh.vertices.foreach_set('co',xyz.astype('f').ravel())
        rows.append(shoot(xyz))
    mesh.update()
    for slot in o.material_slots:
        if slot.material.name == 'TREE_Whips':
            m = slot.material.copy()
            m.name = 'TREE_Whips_Supper'
            multiply(m,(.55,.50,.47))
            slot.material = m
            break
    return np.stack(rows),s


def cork(o,rings,s):
    # An oval of pale, broken cork. Interpolate all keys at once with
    # identical surface weights. Immerse the outer edge just under the bark.
    rnd = np.random.default_rng(67561)
    keys = o.data.shape_keys
    points, faces = [],[]
    rim = 16
    def sample(h,angle,lift):
        u = angle*SIDE/(2*pi)
        j = int(np.floor(u))
        v = u-j
        i = min(RINGS-2,max(0,np.searchsorted(s,h)-1))
        t = (h-s[i])/(s[i+1]-s[i])
        ring = (1-t)*rings[:,i]+t*rings[:,i+1]
        p = (1-v)*ring[:,j%SIDE]+v*ring[:,(j+1)%SIDE]
        return p+unit(p-ring.mean(1))*lift

    sites = []
    while len(sites)<42:
        dist = rnd.uniform(.004,.198)
        h = s[-1]-dist
        phi = rnd.uniform(-pi,pi)
        j = np.searchsorted(s,h)
        r = np.linalg.norm(rings[0,j]-rings[0,j].mean(0),axis=-1).mean()
        if any((h-y)**2+2*r*rr*(1-cos(phi-u))<.0047**2 for y,u,rr in sites):
            continue
        sites.append((h,phi,r))
        length = rnd.uniform(.00310,.00394)
        width = rnd.uniform(.00140,.00160) if dist<.05 else rnd.uniform(.00204,.00277)
        inclination = rnd.normal(.79,.87)
        a,b = cos(inclination),sin(inclination)
        rho = rnd.uniform(.845,1.065,rim)
        kink = rnd.uniform(-.270,.270)
        chip = int(phi*749.)%rim
        rho[chip] *= .69
        rho[(chip+1)%rim] *= .94
        start = len(points)
        rise = rnd.uniform(.000095,.000155)
        # A shallow fissure in the cork catches a broken sliver
        # of the dark bark. Splay the lips without rounding the chip.
        depth = -.000026 + .000106*abs(kink)/.27
        points.append(sample(h,phi,-depth))
        for row,(scale,lift) in enumerate(((.27,rise*.58),(.59,rise),(.95,.000054),(1.06,-.000125))):
            for k in range(rim):
                theta = 2*pi*k/rim
                x = .5*width*scale*rho[k]*(cos(theta)+kink*sin(theta)**2)
                y = .5*length*scale*rho[k]*sin(theta)
                if row == 0:
                    x *= .52
                    y *= 1.65
                points.append(sample(h+y*a-x*b,phi+(x*a+y*b)/r,lift))
                m = start+1+row*rim
                p,q = m+k,m+(k+1)%rim
                if row:
                    faces.append((p-rim,p,q,q-rim))
                else:
                    faces.append((start,p,q))

    co = np.array(points,'f').transpose(1,0,2)
    mesh = bpy.data.meshes.new('TREE_Cork')
    mesh.from_pydata(co[0].tolist(),[],faces)
    mesh.materials.append(bpy.data.materials['TREE_Pore'])
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    mesh.update()
    ob = bpy.data.objects.new('TREE_Whip_lenticels',mesh)
    o.users_collection[0].objects.link(ob)
    ob.matrix_world = o.matrix_world
    for layer,xyz in zip(keys.key_blocks,co):
        key = ob.shape_key_add(name=layer.name,from_mix=False)
        key.slider_min,key.slider_max = layer.slider_min,layer.slider_max
        key.data.foreach_set('co',xyz.ravel())
    # Same action, same slot. Includes the lower hanging pose S5_Bough.
    anim = mesh.shape_keys.animation_data_create()
    anim.action = keys.animation_data.action
    anim.action_slot = keys.animation_data.action_slot


def apply():
    o = bpy.data.objects.get('TREE_Whip')
    if o:
        cork(o,*wood(o))
