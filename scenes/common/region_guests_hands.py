"""Small-scale surface changes in the grasping hand and soil caught on wet skin."""
from math import pi, sin,cos
import numpy as np
from mathutils import Vector as V
from region_guests import B,GARDENER,GRAN,SEEDS,material,mesh,hk
from region_guests_fabric import fade,vertex_float,attach_weights

FINGERS=('thumb','index','middle','ring','pinky')
GRAIN_SEED=SEEDS[GARDENER]+154
PICKUP={'L':136,'R':64}
MATERIALS=('36251D','4D3020','26191A','725344','756037')
TIP_STAIN={'L':(.49,.91,.74,.77,.54),'R':(.33,.72,.55,.66,.52)}
SPOTS=((.018,.910,.0030),(.013,.834,.0021),(.001,.956,.00268),(-.019,.871,.00358))

def hand_fields(arm,w,body,surface):
    co=surface.co
    rig=hk._rig(arm)
    from numpy.linalg import norm
    top=np.zeros(len(co));vein=top.copy();warm=top.copy()
    soil=top.copy();margin=top.copy()
    garden=w==GARDENER and B.STATE=='B'
    thenar=top.copy()
    along=top.copy()
    across=top.copy()
    hand=top.copy()
    down=top.copy()
    elbow=top.copy()
    tendon=top.copy()
    tone=top.copy()
    palm=top.copy()
    if garden:
        nail=hk._vgroups(body,['fingernails'])['fingernails']
        adj=np.array([e.vertices[:] for e in body.data.edges])
        joins=adj[abs(nail[adj[:,0]]-nail[adj[:,1]])>.4]
        margin[joins.flatten()]=1
        vertex_float(body,'Free edge',margin)
    for side in 'RL':
        H=rig.hand[side]
        W=np.array(H['W0'])
        dorsal=surface.nrm@np.array(-H['pn0'])
        outer=fade(.08,.85,dorsal)
        # A continuous field over the back of the hand. The thumb side
        # is always positive so it can drive both weave-like creases and
        # a wind of fine vessels branching across the metacarpals.
        k=H['size']
        dr=co-W
        u=dr@np.array(H['f0'])/k
        radial=dr@np.array(H['a0'])
        clip=fade(.224,.172,norm(dr,axis=1))
        m=(co[:,0]<0) if side=='R' else (co[:,0]>0)
        along[m]=u[m]
        across[m]=radial[m]
        # Light catches the extensor tendons just before the wrist.
        # Use the line to the elbow, not a fixed axis in the room.
        E=np.array(rig.arms[side]['b0'])
        axis=E-W
        dist=dr@axis/(axis@axis)
        d=norm(dr-dist[:,None]*axis,axis=1)
        forearm=fade(-.115,.086,dist)*fade(1.24,.871,dist)*fade(.082,.062,d)*m
        elbow+=fade(.094,.024,norm(co-E,axis=1))*m
        along_bone=dr@(np.array(H['a0'])-axis*(np.array(H['a0'])@axis/(axis@axis)))
        across_wrist=along_bone+.0038*np.sin(13*dist)
        radius=.004+.012*np.clip(dist,0.,1.)
        bundle=np.exp(-((across_wrist-.014)/radius)**2)+.74*np.exp(-((across_wrist+.008)/radius)**2)
        tendon+=forearm*outer*bundle*fade(.95,.22,dist)
        tone+=forearm*fade(-.025,.031,across_wrist)
        palm+=clip*(1.-outer)*fade(-.176,.185,u)*fade(1.61,.79,u)*m
        hand+=clip*fade(-.69,.005,u)*(.35+.65*outer)*m
        down+=clip*outer*fade(-.6,.051,u)*fade(1.065,.84,u)*m
        for i,name in enumerate(FINGERS):
            chain=rig.fingers[side][name]
            K=np.array(rig.head[chain[0]])
            A=np.array(rig.tail[chain[-1]])
            last=np.array(rig.head[chain[-1]])
            tip=norm(co-A,axis=1)
            if not i:
                np.maximum(thenar,fade(.081,.028,tip),out=thenar)
            # Lateral, slightly crooked ridges between wrist and knuckle.
            if i:
                vec=K-W
                t=np.clip((co-W)@vec/(vec@vec),0.,1.)
                line=W+vec*t[:,None]
                d=norm(co-line,axis=1)
                sel=fade(-.18,.41,t)*fade(1.08,.89,t)
                np.maximum(top,sel*outer*np.exp(-(d/.022)**2),out=top)
                if i in (2,4):
                    D=V(vec).cross(H['pn0']).normalized()
                    tangent=np.array(D)[None,:]
                    line+=tangent*(.005*np.sin(7*t+i)+.002*np.cos(15*t+i))[:,None]
                    dist=norm(co-line,axis=1)
                    np.maximum(vein,outer*sel*np.exp(-(dist/.016)**2),out=vein)
            # Warmer, redder skin across the knuckles and nail beds.
            redness=fade(.019,.006,norm(co-K,axis=1))+.85*fade(.020,.008,tip)
            np.maximum(warm,redness,out=warm)
            if garden:
                pigment=TIP_STAIN[side][i]
                distal=fade(.038 if side=='L' else .029,.007,tip)
                crease=fade(.014,.007,norm(co-last,axis=1))
                # A little stays at the nail wall and in the distal creases.
                np.maximum(soil,(distal+.135*crease)*pigment,out=soil)
    vertex_float(body,'Elbow',elbow)
    vertex_float(body,'Extensors',tendon)
    vertex_float(body,'Radial',tone)
    vertex_float(body,'Palm surface',palm)
    vertex_float(body,'Thenar',thenar)
    vertex_float(body,'Along palm',along)
    vertex_float(body,'Across palm',across)
    vertex_float(body,'Hand colour',np.minimum(1.,hand))
    vertex_float(body,'Dorsum',down)
    vertex_float(body,'Tendon',top)
    vertex_float(body,'Blue vein',vein)
    vertex_float(body,'Joint warmth',warm)
    if garden:
        vertex_float(body,'Garden',soil)
        vertex_float(body,'Pat side',(co[:,0]<0).astype(float)*soil)
        dirt(body,surface,soil,margin)

def dirt(body,surf,stain,edge):
    rng=np.random.default_rng(GRAIN_SEED)
    vv=[];ff=[];idx=[];pairs=[]
    base=np.array([[1,0,.02],[.04,1,.2],[-1,0,-.07],[-.13,-1,0],[.16,-.13,1],[-.22,.12,-.87]])
    for side,count in PICKUP.items():
        field=stain**2.75*(1.+1.88*edge)
        field[(surf.co[:,0]<0) != (side=='R')]=0.
        P,N,UV,tri,bar=surf.sample(surf.body_tri*field[surf.tv].mean(axis=1),count,rng)
        for i,(p,n,k,abc) in enumerate(zip(P,N,tri,bar)):
            mix=dict(zip(map(int,surf.tv[k]),abc))
            dry=rng.random()
            r=rng.uniform(.00053,.00131) if dry<.91 else .00167
            l=rng.uniform(.7,1.78)
            x=V(n).orthogonal().normalized()
            y=V(n).cross(x)
            angle=rng.uniform(-pi,pi)
            tx=np.array(x*cos(angle)+y*sin(angle));ty=np.array(y*cos(angle)-x*sin(angle))
            M=np.stack((tx*l*r,ty*r,n*r*.83))
            verts=p+((base+rng.normal(0,.109,base.shape))@M)-n*r*.16
            start=len(vv);vv.extend(verts);pairs.extend([mix]*6)
            shade=int(rng.choice(len(MATERIALS),p=[.37,.22,.302,.089,.019]))
            for j in range(4):
                a=start+j;b=start+(j+1)%4
                ff.extend([(a,b,start+4),(b,a,start+5)])
                idx.extend([shade,shade])
    if not vv:return
    mats=[material('Loam '+str(i),c,.806) for i,c in enumerate(MATERIALS)]
    ob=mesh('Earth at the nails',vv,ff,mats[0],smooth=False)
    for m in mats[1:]:ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',np.array(idx,dtype='i'))
    attach_weights(ob,body,pairs)

def colour(a,c,w):
    t=a.attr('Tendon')
    v=a.attr('Blue vein')
    joint=a.attr('Joint warmth')
    u=a.attr('Along palm')
    x=a.attr('Across palm')
    back=a.attr('Dorsum')
    if w==GARDENER:
        c=a.blend(a.attr('Hand colour'),c,(1.025,.824,.848),'MULTIPLY')
        # Warm transition into the palmar skin. The source texture has
        # a sudden pale patch across the base of each thumb.
        pale=a.times(a.attr('Thenar'),a.map(c,.133,.412))
        c=a.blend(pale,c,(.67,.49,.42),'MULTIPLY')
    if w!=GRAN:
        elbow=a.attr('Elbow')
        cords=a.attr('Extensors')
        c=a.blend(elbow,c,(1.02,.81,.79),'MULTIPLY')
        c=a.blend(a.attr('Radial'),c,(1.077,1.137,1.156),'MULTIPLY')
        c=a.blend(cords,c,(1.134,1.171,1.154),'MULTIPLY')
        a.bump(cords,.0028,.69)
        a.into('Roughness',a.add(a.get('Roughness'),a.times(elbow,.096)))
    if w!=GARDENER:
        c=a.blend(a.attr('Palm surface'),c,(1.56,1.47,1.36),'MULTIPLY')
    # A fine warm crease on each knuckle. The joint mask and proximal
    # axis are attached to the rest hand so the creases follow the curl.
    span=a.node('SeparateColor')
    a.put(a.attr('hk_mask2','Color'),span.inputs[0])
    fold=a.add(a.times(span.outputs[1],2*pi/.00265),a.times(a.noise(103.),3.12))
    wrinkle=a.times(a.map(span.outputs[0],.17,.87),a.map(a.math('SINE',fold),-.225,.96))
    c=a.blend(wrinkle,c,(.71,.555,.512),'MULTIPLY')
    # Low, narrow ridges with an irregular, branching path to the wrist.
    flow=a.noise(68.,detail=2.)
    u0=a.times(u,.0088)
    q=a.add(x,a.add(u0,a.lin(flow,.012,-.0055)))
    branch=a.add(q,a.lin(u,-.030,.012))
    dist=a.math('MINIMUM',a.math('ABSOLUTE',q),a.math('ABSOLUTE',branch))
    line=a.times(back,a.map(dist,.0036,.00081))
    c=a.blend(line,c,(.858,.937,.955),'MULTIPLY')
    a.bump(line,.00072,.58)
    # Faint depigmentation clustered across four of the elder's knuckles.
    if w==GRAN:
        c=a.blend(a.attr('Hand colour'),c,(1.37,1.26,1.23),'MULTIPLY')
        v0=a.lin(u,.087,0)
        for px,py,r in SPOTS:
            dd=a.node('VectorMath')
            dd.operation='DISTANCE'
            pair=a.node('CombineXYZ')
            a.put(x,pair.inputs[0])
            a.put(v0,pair.inputs[1])
            a.put(pair.outputs[0],dd.inputs[0])
            dd.inputs[1].default_value=(px,py*.087,0)
            dot=a.map(a.add(dd.outputs['Value'],a.lin(flow,.0028,-.0014)),r+.001,r-.0005)
            dot=a.times(dot,a.attr('Knuckle'))
            sep=a.node('SeparateXYZ')
            a.put(a.rest,sep.inputs[0])
            dot=a.times(dot,a.map(sep.outputs['X'],.0,-.035))
            c=a.blend(dot,c,(2.14,2.24,2.49),'MULTIPLY')
    c=a.blend(t,c,(1.20,1.134,1.125),'MULTIPLY')
    c=a.blend(v,c,(.895,.912,.956),'MULTIPLY')
    c=a.blend(joint,c,(1.12,.86,.75),'MULTIPLY')
    a.bump(a.add(a.times(t,.73),v),.0014,.56)
    return c

def earth(a,c,nail):
    # Right fingertips return from the two pats with fresh wet earth.
    pick=a.node('Value').outputs[0]
    for f,g in B.frames():
        pick.default_value=.34*B.ease(g,124.,125.25)+.15*B.ease(g,127.7,128.6)
        pick.keyframe_insert('default_value',frame=f)
    stain=a.add(a.attr('Garden'),a.times(pick,a.attr('Pat side')))
    breakup=a.noise(527,detail=3.)
    patch=a.noise(208,detail=4.)
    edge=a.times(a.attr('Free edge'),.25)
    amount=a.times(stain,a.add(edge,a.add(a.times(breakup,.93),a.times(patch,.93))))
    if nail:
        # Leave a sliver of translucent nail bed behind the earth held
        # at the cuticle and along the free edge of each nail.
        amount=a.times(amount,a.map(a.attr('Free edge'),.08,.58,.89,1.08))
        c=a.blend(.23,c,(.69,.52,.42),'MULTIPLY')
    crust=a.map(amount,.584,.921)
    dye=a.map(amount,.17,.76)
    grit=a.blend(a.noise(1020),'271912','573E25')
    c=a.blend(dye,c,(.73,.577,.485),'MULTIPLY')
    c=a.blend(crust,c,grit)
    a.bump(a.times(crust,breakup),.0011,.59)
    a.into('Roughness',a.blend(crust,a.get('Roughness'),(.84,.84,.84)))
    a.into('Coat Weight',a.times(a.get('Coat Weight'),a.lin(dye,-.67,1.)))
    a.into('Subsurface Weight',a.lin(crust,-.66,.68))
    return c

def plank_contact(arm):
    """Deform the heels of the bracing palms against the south plank.

    The body has a fixed transform. Use its rest matrix to measure distances
    to the world plane after armature deformation, with a rounded pressure
    falloff towards each long edge. Do not affect the fingers in the soil.
    """
    import bpy
    from region_guests import PREFIX
    ob=hk.parts(arm)['body']
    M=ob.matrix_world
    tree=bpy.data.node_groups.new(PREFIX+'Palms on rail','GeometryNodeTree')
    for kind in ['INPUT','OUTPUT']:
        tree.interface.new_socket(name='Geometry',in_out=kind,socket_type='NodeSocketGeometry')
    nodes=tree.nodes;link=tree.links.new
    p=nodes.new('GeometryNodeInputPosition').outputs[0]
    def dist(i,x0):
        dot=nodes.new('ShaderNodeVectorMath')
        dot.operation='DOT_PRODUCT'
        dot.inputs[1].default_value=M[i][:3]
        link(p,dot.inputs[0])
        return calc('ADD',dot.outputs['Value'],M[i][3]-x0)
    def calc(op,a,b=0.):
        node=nodes.new('ShaderNodeMath')
        node.operation=op
        for i,v in enumerate((a,b)):
            if hasattr(v,'node'):link(v,node.inputs[i])
            else:node.inputs[i].default_value=v
        return node.outputs[0]
    y=B.BEDS['S1'][2]+.5*B.BED_T
    d=calc('ABSOLUTE',dist(1,y))
    z=dist(2,B.BED_H+.00018)
    weight=nodes.new('ShaderNodeMapRange')
    weight.interpolation_type='SMOOTHSTEP'
    link(d,weight.inputs[0])
    for i,a in enumerate((.5*B.BED_T+.008,.5*B.BED_T+.001,0.,1.),1):
        weight.inputs[i].default_value=a
    select=calc('GREATER_THAN',z,-.022)
    pad=calc('MAXIMUM',0.,calc('MULTIPLY',z,-1.))
    offset=nodes.new('ShaderNodeCombineXYZ')
    link(calc('MULTIPLY',pad,weight.outputs[0]),offset.inputs[2])
    edit=nodes.new('GeometryNodeSetPosition')
    link(nodes.new('NodeGroupInput').outputs[0],edit.inputs[0])
    link(select,edit.inputs[1])
    link(offset.outputs[0],edit.inputs['Offset'])
    link(edit.outputs[0],nodes.new('NodeGroupOutput').inputs[0])
    ob.modifiers.new('Heel of palm','NODES').node_group=tree
