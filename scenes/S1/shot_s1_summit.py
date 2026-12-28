"""Recess the core behind the crown. Pack the weathered east bed over
the actual crowns of course 198, keeping the top stones in place."""
import bpy, base, random, math, sky
import numpy as np
from mathutils import Vector as V, Matrix, Euler
from shot_s1_stone import _principled,_read,_write
from shot_s1_apron import surface


def packing(coll,m):
    import shot_s1_beds, region_summit as stone
    obs=bpy.data.objects
    if not all(k in obs for k in ('RIDGE_Khufu','RIDGE_Heart','SUMMIT_Deck_199_E')):return
    # The horizontal cap of the blind core lay on top of the bruised
    # treads. Preserve the floor of each joint, recess the exposed lip.
    heart=obs['RIDGE_Heart'].data
    co=_read(heart.vertices,'co',3)
    top=co[:,2]>base.SUMMIT_Z-.004
    co[top,:2]*=.967
    co[top,2]-=.064
    _write(heart.vertices,'co',co)
    heart.update()

    pool=shot_s1_beds._library(bpy.data.collections['RIDGE_Quarry'])
    me=obs['RIDGE_Khufu'].data
    pos=_read(me.vertices,'co',3)
    forms=[]
    at=me.attributes
    for k in np.flatnonzero((pos[:,0]>5.9)&(pos[:,2]>134.3)):
        t=Matrix.LocRotScale(V(pos[k]),Euler(at['RIDGE_dip'].data[k].vector),at['RIDGE_span'].data[k].vector)
        inv=t.inverted()
        forms.append((t,inv,pool.tree(at['RIDGE_bed'].data[k].value),inv.to_3x3()@V((0,0,-1))))
    def support(x,y):
        at=V((x,y,135.3))
        best=134.
        for t,inv,tree,down in forms:
            hit=tree.ray_cast(inv@at,down)[0]
            if hit is not None:best=max(best,(t@hit).z)
        return best
    upper=obs['SUMMIT_Deck_199_E'].data
    toe=surface(upper,_read(upper.vertices,'co',3))
    r=random.Random(45210)
    u=r.uniform
    bed=stone.Batch('Lime_packing')
    plates=stone.Batch('Broken_seats')
    # Strips of compacted sand intermixed with flat shell limestone.
    # A broken edge follows the actual undercut of the next course.
    for k in range(14):
        start=-6.91+k*.979+u(.005,.06)
        length=u(.87,.97)
        last=None
        margin=u(.059,.124)
        for i in range(26):
            y=start+length*i/25.
            hit=toe.ray_cast((8.7,y,135.095),(-1,0,0),1.05)[0]
            x=hit.x if hit is not None else 7.915
            x=min(8.084,x)
            front=x+margin+u(-.027,.025)+.03*math.sin(11.5*y)
            h=.058*math.sin(math.pi*i/25.)**.47
            base_z=support(front,y)
            if base_z<134.82:
                last=None
                continue
            section=[]
            for j,(px,z) in enumerate(((x-.17,134.87),(x-.17,135.049),
                                       (x+.015,135.007+h),(front,base_z-.009),(front-.052,base_z-.106))):
                col=stone.tint((.248,.173,.109),u(.71,1.11))
                section.append(bed.point((px,y,z+u(-.012,.009)),col))
            if last:bed.join(last,section)
            else:bed.faces.append(tuple(reversed(section)))
            last=section
        if last:bed.faces.append(tuple(last))
        for j in range(33):
            y=u(start,start+length)
            hit=toe.ray_cast((8.7,y,135.066),(-1,0,0),.92)[0]
            if not hit:continue
            x=hit.x+u(.01,.173)
            z=support(x,y)
            a=(u(.093,.22) if j<4 else .013+.084*r.random()**2.4)
            if z<134.85 or x+a*.56>8.30:continue
            h=a*u(.31,.82)
            color=stone.tint((.543,.403,.249),u(.56,1.24))
            stone.flint(plates,r,V((x,y,z+h*u(.048,.207))),V((u(-.22,.22),u(-.08,.08),1.)),
                        1.57+u(-.43,.43),a,u(.45,.94)*a,h,color,'flake' if j%5 else 'fist')
    bed.launch(coll,bpy.data.materials['SUMMIT_gypseous_sand'],angle=30)
    plates.launch(coll,m,angle=28)


def joints(t,bs,reach):
    from shot_s1_morning import _value
    inp=bs.inputs['Base Color']
    ao=t.new('ShaderNodeAmbientOcclusion')
    ao.label='Packed joint'
    ao.samples=4
    ao.inputs['Distance'].default_value=reach
    shade=t.ramp(ao.outputs['AO'],.19,.923,.368,1.01)
    t.link(t.vmath('SCALE',_value(inp),scale=shade),inp)


def sill():
    """Carry the cream shell beds across the formerly exposed core.
    Chalk in the narrow bearing shelf weathers with the stone above."""
    from shot_s1_morning import _value
    m=bpy.data.materials.get('RIDGE_Mokattam')
    if not m:return
    t=sky._T(m.node_tree,'Sill_')
    bs=_principled(m)
    g=t.new('ShaderNodeNewGeometry').outputs
    p=g['Position']
    upper=t.ramp(t.sep(p)[2],122.5,133.45)
    wall=t.ramp(t.sep(g['Normal'])[2],.35,.89,1.,.225)
    q=t.vmath('ADD',p,t.vmath('SCALE',(.31,.12,.64),scale=g['Random Per Island']))
    bands=t.noise(t.vmath('MULTIPLY',q,(.581,.515,3.25)),1.,detail=3.6,rough=.593).outputs[0]
    seam=t.noise(t.vmath('MULTIPLY',q,(1.45,1.05,12.7)),1.,detail=2.9,rough=.57).outputs[0]
    layers=t.ramp(t.math('MULTIPLY_ADD',seam,.345,bands),.418,.858,.909,1.107)
    flake=t.math('MULTIPLY',layers,t.ramp(seam,.318,.478,.924,1.))
    pattern=t.math('MULTIPLY_ADD',wall,t.math('SUBTRACT',flake,1.),1.)
    col=bs.inputs['Base Color']
    old=_value(col)
    light=t.vmath('DOT_PRODUCT',old,(.237,.661,.102))
    lobe=t.math('MULTIPLY_ADD',light,.54,.082)
    chalk=t.vmath('SCALE',(1.132,.994,.801),scale=lobe)
    shell=t.vmath('SCALE',t.mix(.773,old,chalk),scale=pattern)
    t.link(t.mix(upper,old,shell),col)
    rough=bs.inputs['Roughness']
    t.link(t.math('MULTIPLY_ADD',upper,.088,_value(rough),clamp=True),rough)


def _parting(me,course,rng):
    """Cut an uneven bed into the exposed sides of each block. Keep
    both lips on the same solid, joined behind the recess. Preserve
    the original worn upper surface, in particular the inscriptions."""
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(me)
    _,lo,hi,_=base.COURSES[course-1]
    shift=bm.verts.layers.float.new('_bearing')
    centre=bm.verts.layers.float_vector.new('_axis')
    # Work on connected stone islands, including the broken halves
    # of the blocks that have already split along a vertical fault.
    for v in bm.verts:v.tag=False
    for v in bm.verts:
        if v.tag:continue
        island=[v]
        v.tag=True
        for q in island:
            for e in q.link_edges:
                other=e.other_vert(q)
                if not other.tag:
                    other.tag=True
                    island.append(other)
        points=np.array([tuple(q.co) for q in island])
        x0,y0,z0=points.min(axis=0)
        x1,y1,z1=points.max(axis=0)
        mid=(lo+min(hi,z1))*.5+rng.uniform(-.088,.083)
        a,b=.5*(x0+x1),.5*(y0+y1)
        dx,dy=rng.uniform(-.035,.037),rng.uniform(-.044,.045)
        phase=rng.uniform(-12.,12.)
        # Flatten the prospective break only for the topology operation.
        # The interpolated displacement restores all the original heights.
        for q in island:
            x,y,z=q.co
            # A bed tends to run straight, throwing onto the next
            # thin lamina where it meets a fault in the stone.
            fault=math.sin(3.37*x-2.93*y+phase)+.346*math.cos(5.15*x+4.21*y-.402*phase)
            f=mid+dx*(x-a)+dy*(y-b)+.039*math.tanh(5.1*fault)
            f+=.011*math.sin(17.*x+11.3*y+phase)+.006*math.sin(28.1*x-26.8*y)
            q[shift]=f
            q[centre]=(a,b,phase)
            q.co.z=z-q[shift]
    for level in (-.068,-.022,-.007,.008,.024,.063,.145):
        geom=[e for e in bm.edges if (e.verts[0].co.z-level)*(e.verts[1].co.z-level)<=0.]
        if geom:
            faces=set(f for e in geom for f in e.link_faces)
            bmesh.ops.bisect_plane(bm,geom=geom+list(faces),dist=.00006,
                                   plane_co=(0,0,level),plane_no=(0,0,1))
    col=bm.verts.layers.float_color.get('SUMMIT_patina')
    for q in bm.verts:
        x,y,h=q.co
        q.co.z=h+q[shift]
        if -.08<h<.35:
            a,b,phase=q[centre]
            dx,dy=x-a,y-b
            scale=max(.38,math.hypot(dx,dy))
            wear=.49+.22*math.sin(4.37*x+3.2*y+phase)+.173*math.sin(11.18*x-7.7*y+phase)
            # Pockets alternate with short stretches of sound calcite.
            open_bed=base.ease(.64+.52*math.cos(3.87*x+5.75*y-phase)+.27*math.cos(9.1*x-3.2*y))
            notch=max(0.,1.-max(0.,abs(h)-.006)/(.013+.031*wear+.015*open_bed))**1.67
            lip=base.ease((h+.015)/.033)*base.ease((.35-h)/.235)
            recess=(notch*(.027+.083*wear)+lip*(.009+.046*wear))*(.86+.14*math.sin(37*x+29*y))
            recess*=.416+.704*open_bed
            q.co.x-=dx/scale*recess
            q.co.y-=dy/scale*recess
            if col:
                r,g,b,t=q[col]
                k=1.-(.406+.319*open_bed)*notch
                q[col]=(r*k,g*k,b*k,t)
    bm.verts.layers.float.remove(shift)
    bm.verts.layers.float_vector.remove(centre)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()


def dressing(m):
    from shot_s1_morning import _value
    coll=bpy.data.collections['SUMMIT']
    packing(coll,m)
    rng=random.Random(3709)
    for ob in coll.objects:
        if ob.name.startswith(('SUMMIT_Deck_199','SUMMIT_Deck_200','SUMMIT_Deck_201')):
            _parting(ob.data,int(ob.name.split('_')[2][:3]),rng)
            ob.data.set_sharp_from_angle(angle=math.radians(30.))
    bs=_principled(m)
    t=sky._T(m.node_tree,'Shell_')
    # Tone down the black pits and scattered surface noise. Retain
    # incised graffiti, fissures, dissolution cups and the worn tops.
    for n in list(t.nt.nodes):
        if n.label=='Micro cavities':n.inputs[1].default_value=1.26;n.inputs[2].default_value=-.232
        if n.label=='Pocket':n.inputs[1].default_value=-.37
        if n.label=='Joint patina':n.inputs[1].default_value=-.713
        if n.label=='Variable scale':n.inputs[1].default_value=.025
        if n.label=='Chalk':n.inputs[1].default_value=1.28
        if n.type=='BUMP' and not n.inputs['Strength'].is_linked:n.inputs['Strength'].default_value*=.83
    g=t.new('ShaderNodeNewGeometry').outputs
    v=g['Position']
    # Uneven beds with hard shell-rich ledges and fine ochre interbeds.
    # Shift them independently at every masonry joint.
    p=t.vmath('ADD',v,t.vmath('SCALE',(.23,.56,.97),scale=g['Random Per Island']))
    def seam(size,freq):
        q=t.vmath('MULTIPLY',p,(size,size*.914,freq))
        return t.noise(q,1.,detail=3.6,rough=.574).outputs[0]
    strata=seam(.51,2.74)
    up=t.sep(g['True Normal'])[2]
    top=t.ramp(up,.54,.932)
    ridges=t.ramp(strata,.312,.684,.909,1.072)
    col=bs.inputs['Base Color']
    old=_value(col)
    # The worn top collects oxides and dust. A newer fracture through
    # the same block is largely plain fossiliferous cream limestone.
    tone=t.vmath('DOT_PRODUCT',old,(.25,.637,.113))
    core=t.vmath('SCALE',(1.211,1.,.767),scale=t.math('MULTIPLY_ADD',tone,.522,.306))
    cream=t.mix(.847,old,core)
    warm=t.vmath('MULTIPLY',cream,(.927,.917,.91))
    upper=t.vmath('MULTIPLY',old,(1.032,1.027,.968))
    rind=t.mix(.46,upper,t.vmath('MULTIPLY',core,(.724,.639,.555)))
    t.link(t.vmath('SCALE',t.mix(top,warm,rind),scale=ridges),col)
    bump=t.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.235
    bump.inputs['Distance'].default_value=.015
    t.link(ridges,bump.inputs['Height'])
    t.link(_value(bs.inputs['Normal']),bump.inputs['Normal'])
    t.link(bump.outputs[0],bs.inputs['Normal'])
    joints(t,bs,.273)
    sand=bpy.data.materials['SUMMIT_gypseous_sand']
    t=sky._T(sand.node_tree,'Settled_')
    joints(t,_principled(sand),.225)
    pigment=_principled(sand).inputs['Base Color']
    grain=t.noise(t.new('ShaderNodeNewGeometry').outputs['Position'],17.,3.6,.64).outputs[0]
    ochre=t.mix(t.ramp(grain,.294,.673),(.309,.317,.347),(.693,.725,.836))
    t.link(t.vmath('MULTIPLY',_value(pigment),ochre),pigment)
