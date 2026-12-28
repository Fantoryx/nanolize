"""Late April. Add flowering wood between the old leaders.
Use TREE's own library, local wind and transpiring leaves.
"""
from math import sin,cos,tau,atan2
from mathutils import Vector as V, Quaternion
import numpy as np
import bpy
import base as B

# Lateral index, bearing stem and terminal bud on the west side of the tree.
LEADERS = (
    (10, (-1.19,-.32,4.53), (-1.411,-.361,4.798)),
    (10, (-1.26,-.51,4.48), (-1.16,-.82,4.718)),
    (10, (-1.463,-.23,4.46), (-1.655,-.391,4.748)),
    (13, (-1.07,-1.38,4.387), (-.93,-1.06,4.725)),
    (13, (-1.34,-1.62,4.31), (-1.47,-1.46,4.634)),
    (15, (-1.64,-1.05,4.37), (-1.35,-.901,4.729)),
    (15, (-1.84,-1.12,4.39), (-1.98,-1.01,4.466)),
    (12, (-.53,-.803,4.61), (-.789,-.79,4.701)),
    ( 3, (1.63,1.49,2.475), (1.726,1.62,2.316)),
    (17, (-2.403,-.936,3.57), (-2.49,-1.184,3.397)),
    (16, (-1.83,-2.05,3.38), (-2.04,-1.75,3.08)),
    (17, (-2.372,-1.235,3.14), (-2.32,-1.406,2.872)),
)


def wind(o,source,w):
    """The same five displacement fields at wood and instance roots.
    At a junction with existing wood carry its exact flexibility onward."""
    n = len(o.data.vertices)
    p = np.empty((n,3),'f')
    o.data.vertices.foreach_get('co',p.ravel())
    x,y,z = p.T
    u = 1.23*x-.48*y+z*.711
    v = 3.32*y-2.61*x+z*2.43
    fields = [(np.ones_like(u),(-.0089,.0015,.0009)),(np.cos(u),(-.0056,-.0013,.0041)),
              (np.sin(u),(-.0061,.003,-.0017)),(np.sin(v),(.003,-.00241,.0025)),
              (np.cos(v),(-.002,-.00272,.00205))]
    rest = o.shape_key_add(name='Rest')
    for j,(mask,vec) in enumerate(fields):
        key = o.shape_key_add(name='Breeze_'+str(j))
        key.slider_min = -1.5
        key.slider_max = 1.5
        key.data.foreach_set('co',(p+np.outer(w*mask,vec)).astype('f').ravel())
    breeze = source.data.shape_keys.animation_data
    anim = rest.id_data.animation_data_create()
    anim.action = breeze.action
    anim.action_slot = breeze.action_slot


def shoots(T,cam,source,greens,d,roots):
    """Keep the old fruiting wood, extend its leaders, then open the
    interior to the light. The tree and the holes in it are in 3D."""
    import shot_s1_wood as wood
    petals, leaves = [], []
    R = T.rng(381)
    rng = np.random.default_rng(88405)
    p = wood.points(source.data.vertices)
    b = wood.points(source.data.shape_keys.key_blocks['Breeze_0'].data)
    flex = np.clip((p[:,0]-b[:,0])/.0089,0.,1.)
    parents = np.column_stack((p,flex))
    parents = parents[(p[:,2]>2.3)&(p[:,2]<4.72)&(np.linalg.norm(p[:,:2],axis=1)<2.79)]
    # Real wood from the old bearing tips to the tops of the sprays.
    for ix,mid,tip in LEADERS:
        start = V(T.TRACERY[ix][-1])
        a = T.smooth([start,start.lerp(V(mid),.56)+T.polar(ix)*.034,mid,tip],4)
        d.tube(a,[.0097,.0076,.004,.0019],'Twig',7,.122,cap=False)
        strength = [B.ease((x-start).length,.022,.44) for x in a]
        roots.extend(np.repeat(strength,7))
        parents = np.concatenate([parents,np.tile(np.column_stack((a,strength))[3:],(8,1))])
    m = np.array(cam.matrix_world.inverted())
    def project(pts):
        x,y,z = (pts @ m[:3,:3].T + m[:3,3]).T
        f = cam.data.lens/cam.data.sensor_width
        return .5-f*x/z,.5+f*(16/9)*y/z,-z

    # Where a spur sits across the face of a main bough, let the older
    # wood show. Retain the spur behind it. Measure on the actual bark.
    layer = np.zeros((540,960),'f')
    for name in ('Fork_three_scaffolds','Orchard_laterals'):
        u,v,z = project(wood.points(bpy.data.objects['TREE_'+name].data.vertices))
        np.maximum.at(layer,((v*540).astype(int),(u*960).astype(int)),z)
    for axis in (0,1):
        layer = np.maximum.reduce([np.roll(layer,k,axis=axis) for k in range(-5,6)])
    def veil(x,y,depth):
        branch = layer[np.clip((y*540).astype(int),0,539),np.clip((x*960).astype(int),0,959)]
        return (branch>depth-.045)
    def low_leaf(xyz):
        # The last rosette at the left dips into the downward crane.
        x,y,z = xyz.T
        return ((x-1.81)/.52)**2+((y-1.37)/.55)**2+((z-2.31)/.30)**2<1.
    def prune(o,is_flower):
        co = wood.points(o.data.vertices)
        x,y,depth = project(co)
        r = o.data.attributes['radius']
        size = np.empty(len(x),'f')
        r.data.foreach_get('value',size)
        rake = .18*np.cos(102*x+32*y)+.106*np.sin(233*x-35*y)
        density = (.56 if is_flower else .898)+rake
        density *= np.where(veil(x,y,depth),.111,.999)
        keep = (rng.random(len(x))<density)|low_leaf(co)|(co[:,2]<2.22)
        keep[-(12 if is_flower else 24):] = True    # the moving pendant
        size *= np.where(keep,1.0 if is_flower else 1.326,0.)
        r.data.foreach_set('value',size)
        # Omit wholly dormant tips from the instance BVH.
        t = o.modifiers[0].node_group
        inst = next(n for n in t.nodes if n.type=='INSTANCE_ON_POINTS')
        select = t.nodes.new('ShaderNodeMath')
        select.operation = 'GREATER_THAN'
        select.inputs[1].default_value = .001
        select.location = inst.location+V((-234,169))
        t.links.new(inst.inputs['Scale'].links[0].from_socket,select.inputs[0])
        t.links.new(select.outputs[0],inst.inputs['Selection'])
        return keep
    kept = prune(source,True)
    leaf_count = int(prune(greens,False).sum())
    # Select tips in families at different depths. The profile only bounds
    # the orchard, it doesn't impose a continuous layer of blossom.
    indices = rng.integers(0,len(parents),size=61000)
    base = parents[indices,:3]
    direction = rng.standard_normal(base.shape)
    direction[:,2] += .24
    size = rng.uniform(.12,.443,len(base))
    end = base + direction*(size/np.linalg.norm(direction,axis=1))[:,None]
    end[:,2] = np.minimum(end[:,2],rng.uniform(4.69,4.806,len(end)))
    top = np.array([(.255,.358),(.28,.299),(.309,.264),(.338,.183),(.381,.112),
                    (.421,.154),(.458,.155),(.482,.153),(.51,.137),(.545,.136),
                    (.572,.146),(.61,.12),(.646,.078),(.66,.045),(.679,.046),(.696,.048),(.715,.116),
                    (.755,.151),(.781,.213),(.81,.288)])
    low = np.array([(.255,.421),(.271,.487),(.301,.46),(.326,.418),(.364,.365),
                    (.398,.299),(.421,.312),(.454,.385),(.495,.367),(.541,.354),(.593,.391),
                    (.651,.363),(.702,.375),(.752,.411),(.793,.415),(.812,.373)])
    x,y,z = project(end)
    hi = np.interp(x,*top.T)+.014*np.sin(169*x-.55)
    lo = np.interp(x,*low.T)+.019*np.sin(172*x-.96)
    radius = np.linalg.norm(end[:,:2],axis=1)
    inside = (x>.258)&(x<.805)&(y>hi)&(y<lo)&(radius<2.72)
    open_light = ~veil(x,y,z)
    rim = (inside & ((y-hi<.032)|(lo-y<.026)) & open_light)
    crown = inside & open_light
    # Keep air in the forks. Dense flowering areas come in lobes.
    field = np.zeros((122,212))
    dy,dx = np.mgrid[-5:6,-5:6]
    kernel = np.exp(-.122*(dx*dx+dy*dy))
    def register(pts):
        u,v,_ = project(pts)
        for i,j in zip(np.rint(u*208).astype(int),np.rint(v*117).astype(int)):
            if 5<=j<117:
                field[j-5:j+6,i-5:i+6] += kernel
    register(p[kept])
    budget = 5220-int(kept.sum())
    target = 7010-leaf_count
    eye = cam.matrix_world.translation

    def grow(start,tip,w0,count,large=False):
        az = atan2(tip.y-start.y,tip.x-start.x)
        side = T.polar(az+1.571)
        mid = start.lerp(tip,.54)+T.Z*R.uniform(-.012,.048)+side*R.uniform(-.041,.041)
        arm = T.smooth([start,start.lerp(mid,.48)+side*.009,mid,
                        mid.lerp(tip,.58)+T.polar(az)*.013,tip],3)
        def bend(q):
            return w0+(1.-w0)*B.ease((q-start).length,.0,.345)
        d.tube(arm,[.0055,.0043,.0032,.00181],'Twig',5,.08,cap=False)
        roots.extend(np.repeat([bend(q) for q in arm],5))
        if count==0:
            # Slender, pointed shoots above the clustered rosettes.
            leaves.append((arm[-4],R.randrange(T.LEAF_VARIANTS),(.42,-.37,az+.82),.94,bend(arm[-4])))
            d.nut(tip,.0036,.0065,arm[-1]-arm[-2],'Bud',5)
            roots.extend([bend(tip)]*25)
            return
        count = min(count,budget-len(petals))
        if not count:
            return
        # A few young blades surround each corymb. Shift the balance
        # between green and white from one bearing shoot to the next.
        ratio = (target-len(leaves))/max(1,budget-len(petals))
        leafy = R.uniform(.52,1.49) if budget-len(petals)>97 else 1.
        n = min(target-len(leaves),round(count*ratio*leafy))
        local = []
        for i in range(count):
            u = 1.-R.uniform(.38,.61)*i/count
            joint = T.at(arm,u)
            a = az+i*2.4+R.uniform(-.31,.31)
            normal = T.polar(a,R.uniform(-1.15,1.35)).normalized()
            q = joint+normal*R.uniform(.041,.114)
            q.z = min(q.z,4.841-.117*B.ease(q.y,-.492,.069))
            if q.xy.length>2.79:
                q.xy = q.xy.normalized()*2.79
            w = bend(q)
            # New wood arches toward the light as the corymb opens.
            spur = [joint,joint.lerp(q,.51)+T.polar(a+.94,-.95+.47*sin(a*4.73+q.z))*.007,q]
            if (joint-q).length>.063:
                spur = T.smooth(spur,2)
            d.tube(spur,[.00237,.00133],'Twig',3,cap=False)
            roots.extend(np.repeat([bend(t) for t in spur],3))
            direct = T.unit(normal+T.Z*R.uniform(.31,1.23))
            orient = (T.Z.rotation_difference(direct) @ Quaternion(T.Z,R.uniform(0,tau))).to_euler()
            j = R.randrange(T.FLOWERS)
            if large or (i==1 and (q-eye).length<6.53):
                j = 2*T.FLOWERS+2+j%T.FLOWER_CLOSE
            elif i!=1 or (q-eye).length>7.8:
                j += T.FLOWERS+2
            petals.append((q,j,orient,(1.132 if large else .983)*R.uniform(1.024,1.368),w))
            local.append(q)
            for l in range((n*(i+1))//count-(n*i)//count):
                rot = a+l*2.4+R.uniform(-.55,.56)
                angle = (R.uniform(-1.15,1.18),R.uniform(-.64,1.13),rot)
                leaves.append((q,R.randrange(T.LEAF_VARIANTS),angle,
                               R.uniform(1.01,1.53 if large else 1.645),w))
        register(np.array(local))
    def make(k,count,large=False):
        grow(V(base[k]),V(end[k]),parents[indices[k],3],count,large)
    # A bank of loaded, downward-curving laterals over the tanks.
    low = np.flatnonzero(low_leaf(end)&(radius<2.728)&(end[:,2]>2.129))
    for k in rng.choice(low,30,replace=False):
        make(k,R.randint(7,11),True)
    # A few naked ends stand proud by a hand's breadth.
    light = (x>.256)&(x<.82)&(radius<2.795)&(y>.024)&(y<hi-.012)&(y>hi-.034)
    for k in rng.choice(np.flatnonzero(light),27,replace=False):
        make(k,0)
    highest = np.flatnonzero((x>.664)&(x<.704)&(y>.034)&(y<.068))
    for k in rng.choice(highest,8,replace=False):
        make(k,7)
    edge = np.flatnonzero(rim)
    options = np.flatnonzero(crown)
    while len(petals)<budget:
        # Choose several siblings in the same growing area. Saturate a
        # family once the neighbouring twigs are in heavy blossom.
        ids = rng.choice(edge if rng.random()<.36 else options,11)
        local = field[np.rint(y[ids]*117).astype(int),np.rint(x[ids]*208).astype(int)]
        k = ids[np.argmin(abs(local-rng.uniform(4,16)) + rng.uniform(0,10,len(ids)))]
        make(k,R.randint(6,10))
    # A few extensions of last year's wood stand clear of the blossom.
    # Attach to an actual node, carrying its deflection up the shoot.
    terminals = np.vstack((np.column_stack((p,flex)),
                           np.array([(*q,w) for q,_,_,_,w in petals])))
    for a,b in [
            ((1.888,1.244,3.546),(2.075,1.354,3.835)),
            ((1.077,1.316,4.169),(1.204,1.341,4.329)),
            ((.753,.648,4.444),(.516,.493,4.66)),
            ((-.136,.045,4.410),(-.671,-.12,4.572)),
            ((-1.634,-.457,4.73),(-1.88,-.578,4.71)),
            ((-1.792,-1.415,4.498),(-1.942,-1.542,4.701)),
            ((-2.106,-1.503,4.224),(-2.347,-1.441,4.174))]:
        parent = terminals[np.argmin(np.sum((terminals[:,:3]-a)**2,axis=1))]
        start,tip = V(parent[:3]),V(b)
        az = atan2(tip.y-start.y,tip.x-start.x)
        side = T.polar(az+1.571)
        elbow = start.lerp(tip,.62)+T.Z*R.uniform(.013,.062)+side*R.uniform(-.04,.035)
        path = T.smooth([start, start.lerp(elbow,.44)-side*.008, elbow, tip],4)
        d.tube(path,[.0053,.0049,.0031,.00166],'Twig',6,.085,cap=False)
        wt = [parent[3]+(1.-parent[3])*B.ease((q-start).length,.0,.31) for q in path]
        roots.extend(np.repeat(wt,6))
        for j in (4,6,9,12):
            t = T.unit(path[j]-path[j-1])
            out = T.polar(az+2.4*j,.56).normalized()
            d.nut(path[j]+out*.0027,.0033,.00585,t+out,'Bud',5)
            roots.extend([wt[j]]*25)
            if j!=12 and R.random()<.82:
                leaves.append((path[j],R.randrange(T.LEAF_VARIANTS),
                               (R.uniform(-.9,.64),R.uniform(-.83,.06),az+2.4*j),
                               R.uniform(.58,.948),wt[j]))
    print('S1 orchard',int(kept.sum()),'+',len(petals),'sprays,',leaf_count,'+',len(leaves),'leaves')
    return petals,leaves


def leaflets(T):
    """Roll the two sides of each young blade around the midrib. Model
    only the small shared library, retaining every socket and wind key."""
    from shot_s1_wood import points
    collection = bpy.data.collections['TREE_Foliage_library']
    for i,obj in enumerate(collection.objects):
        mesh = obj.data
        xyz = points(mesh.vertices)
        # Three sections of petiole and the two sides of the spring leaf.
        if len(xyz)!=39:
            continue
        d = T.Draw()
        base = xyz[:12].reshape(3,4,3).mean(axis=1)
        stem = T.smooth(base,3)
        d.tube(stem,[.00118,.00094,.000661],'Stipule',6,cap=False)
        d.use('Lamella')
        R = T.rng(5052+i)
        whole = xyz[12:].reshape(9,3,3)
        left,centre,right = [T.smooth(side,3) for side in whole.transpose(1,0,2)]
        roll = R.uniform(.063,.214)
        bank = R.uniform(-.116,.142)
        decay = R.uniform(-.0032,.0014)
        phase = R.uniform(0.,tau)
        marks = (-1.,-.63,-.244,0.,.244,.63,1.)
        for j,p in enumerate(centre):
            u = j/(len(centre)-1)
            out = right[j]-left[j]
            r = max(.0005,.5*out.length)
            side = V((0.,-out.z,out.y)).normalized()
            sag = (u*u*(3.-2.*u))*decay
            tip = sin(u*(.5*tau))**.74
            for k,a in enumerate(marks):
                edge = left[j] if a<0. else right[j]
                lip = sin(u*18.15+phase+(1 if a<0 else 0))
                ripples = (.5-(j%2))*tip*R.uniform(.00061,.00131) if abs(a)==1. else 0.
                v = p+(edge-p)*abs(a)
                v += side*(sag+r*(a*bank+(a*a-abs(a))*roll*2.1
                                +abs(a)**3*lip*.073)+(.0004*tip if not a else 0.))
                if ripples:
                    v += out.normalized()*a*ripples
                d.v.append(v)
                if j and k:
                    q = len(d.v)-1
                    l = len(marks)
                    a1,a0 = (a+1.)*.5,(marks[k-1]+1.)*.5
                    u0 = (j-1)/(len(centre)-1)
                    d.face((q-l-1,q-1,q,q-l),((u0,a0),(u,a0),(u,a1),(u0,a1)))
        mesh.clear_geometry()
        mesh.from_pydata(d.v,[],d.f)
        mesh.polygons.foreach_set('material_index',np.array(d.mat,dtype='i'))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(d.f),dtype=bool))
        uv = mesh.uv_layers.new(name='TREE_cambium')
        uv.data.foreach_set('uv',np.array(d.uv,dtype='f').ravel())
        mesh.update()


def flush(obj,flower):
    """Young leaves are largest on the shoots with fewer open flowers.
    Vary the timing of bud burst across boughs, in the wood's rest space."""
    from shot_s1_wood import points
    x,y,z = points(obj.data.vertices).T
    stage = (.47*np.sin(6.12*x+7.3*y-4.7*z)+.34*np.sin(9.9*z+6.8*x-2.51*y)
             +.19*np.cos(17.3*y+3.6*z-10.7*x))
    late = np.clip(.54+.92*stage,0.,1.)
    late = late*late*(3.-2.*late)
    r = obj.data.attributes['radius']
    size = np.empty(len(x),'f')
    r.data.foreach_get('value',size)
    factor = (1.119-.39*late) if flower else (.955+.268*late)
    # The low terminal tuft is already open. Keep the centre pendant
    # legible in front of the moving water, with slightly fuller leaves.
    factor = np.where(z<2.57,1.,factor)
    if obj.name in ('TREE_Blossom','TREE_Foliage'):
        factor[-(12 if flower else 24):] = 1.186 if flower else 1.232
        if not flower:
            factor[(x>-.4)&(z>4.82)] *= .585
    r.data.foreach_set('value',(size*factor).astype('f'))


def pendant(scene):
    """Keep the woody forks readable all the way out to the flower stalks."""
    from shot_s1_wood import points, pigment
    mesh = scene.objects['TREE_Pendant'].data
    # Whips is shared with the returning hook. Darken only this lateral.
    bark = mesh.materials[0].copy()
    bark.name = 'S1_Bearing wood'
    mesh.materials[0] = bark
    pigment(bark,'BSDF_PRINCIPLED','Base Color',(.51,.415,.412))
    # Dry reddish wood with scattered lenticels. Enlarge the existing
    # whips' grain on this older lateral, which passes close to the lens.
    for node in bark.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            node.inputs['Specular IOR Level'].default_value = .30
        elif node.type == 'TEX_VORONOI':
            node.inputs['Scale'].default_value = 163.
        elif node.type == 'TEX_NOISE' and node.inputs['Scale'].default_value > 100:
            node.inputs['Scale'].default_value *= .54
        elif node.type == 'BUMP':
            node.inputs['Distance'].default_value *= 4.9
    # The supporting wood swells a little where side shoots emerge.
    growth = np.linspace(1.01,1.28,57)
    for i,amount in ((9,.106),(14,.12),(19,.095),(27,.25),(34,.094),(41.7,.24)):
        growth += amount*np.exp(-((np.arange(57)-i)/.91)**2)
    for data in [mesh.vertices]+[key.data for key in mesh.shape_keys.key_blocks]:
        p = points(data)
        offset = 0
        # Preserve the existing taper, but carry 6–8 mm of dark wood
        # through the thin ends of each fork, including every wind key.
        for n,sides,taper,tip in [(57,10,growth,.004),
                                 (17,8,np.linspace(1.20,1.23,17),.0037),
                                 (9,7,np.linspace(1.20,1.23,9),.0032)]:
            span = n*sides
            rings = p[offset:offset+span].reshape(n,sides,3)
            axis = rings.mean(axis=1,keepdims=True)
            radius = np.linalg.norm(rings-axis,axis=2).mean(axis=1)
            gain = np.maximum(taper,tip/radius)
            rings[:] = axis+(rings-axis)*gain[:,None,None]
            if n == 57:
                # Old spur bases on alternating faces of the branch.
                for i,k in ((9,0),(14,8),(19,1),(23,6),(30,8),(34,4),(37,1),(40,8)):
                    idx = [k-1,k,k+1]
                    offset_r = rings[i,idx]-axis[i]
                    rings[i,idx] += offset_r*np.array([.12,.35,.12])[:,None]
            offset += span
        # Twelve short laterals feed the flowers. The intervening bud
        # meshes and all the centre lines stay on their original tracks.
        for i in range(12):
            start = offset+i*(3+5)*6
            rings = p[start:start+18].reshape(3,6,3)
            axis = rings.mean(axis=1,keepdims=True)
            rings[:] = axis+(rings-axis)*np.array([1.61,1.72,1.94])[:,None,None]
        data.foreach_set('co',p.astype('f').ravel())
    mesh.update()


def build(scene):
    old = scene.objects.get('TREE_Blossom')
    greens = scene.objects.get('TREE_Foliage')
    if not old or not greens:
        return
    import region_tree as T
    cut = scene.objects.get('TREE_Pruning_knuckle')
    if cut:
        cut.hide_render = True
    scene.frame_set(1)
    for obj in scene.objects:
        if obj.name.startswith(('TREE_Hook_flowers_','TREE_May_cluster')):
            obj.scale *= 1.2
    import shot_s1_wood as branches
    branches.hook(T,scene)
    pendant(scene)
    leaflets(T)
    for node in T.M['Petal'].node_tree.nodes:
        if node.type=='MIX_RGB' and not node.inputs[1].is_linked:
            if node.inputs[1].default_value[2]>.70:
                node.inputs[1].default_value = (*B._rgb('F4EADF'),1.)
    for node in T.M['Lamella'].node_tree.nodes:
        if node.type=='MIX_SHADER':
            node.inputs[0].default_value = .296
    for kind,slot in [('BSDF_PRINCIPLED','Base Color'),('BSDF_TRANSLUCENT','Color')]:
        # Pigment on both sides of each blade and petal, including
        # transmitted light. Keep the old distribution of the sprays.
        branches.pigment(T.M['Lamella'],kind,slot,(.61*.98,.565*.71,1.16*.93))
        branches.pigment(T.M['Cupped'],kind,slot,(.98,.71,.93))
        branches.pigment(T.M['Petal'],kind,slot,(1.08,.95,.97))
    wood = T.Draw()
    weights = []
    petals, leaves = shoots(T,scene.camera,old,greens,wood,weights)
    # Slight crook below the heaviest sprays on the right-hand tips.
    def droop(q):
        return .042*B.ease(q.z,4.73,4.84)*B.ease(-q.x,.79,1.3)
    for q in wood.v:
        q.z -= droop(q)
    # Some rosettes share a position vector with a spray. Deflect each
    # joint only once, including the leaf-only tips.
    for q in {id(q):q for q,*_ in petals+leaves}.values():
        q.z -= droop(q)
    wind(wood.emit('Spring_tips'),old,np.array(weights))
    for source,pts in ((old,petals),(greens,leaves)):
        pos,species,angle,size,w = zip(*pts)
        mesh = bpy.data.meshes.new(source.name+'_April')
        mesh.from_pydata(pos,[],[])
        T.attr(mesh,'species',species,'INT')
        T.attr(mesh,'angle',angle,'FLOAT_VECTOR')
        T.attr(mesh,'radius',size)
        T.attr(mesh,'initial',np.ones(len(pos)))
        T.attr(mesh,'early',np.zeros(len(pos)))
        ob = T.obj(source.name[5:]+'_April',mesh)
        ob.modifiers.new('April','NODES').node_group=source.modifiers[0].node_group
        wind(ob,old,np.array(w))
        flush(source,source==old)
        flush(ob,source==old)
