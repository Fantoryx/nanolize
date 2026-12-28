"""One quarry. Keep mineral veins and fractures, align the different stocks
of masonry to the same exposed rock. No composited masks.
"""
import base, bpy, sky
import numpy as np


def _read(field,key,n):
    x=np.empty((len(field),n),np.float32)
    field.foreach_get(key,x.ravel())
    return x

def _write(field,key,x):
    field.foreach_set(key,np.ascontiguousarray(x,np.float32).ravel())

def _principled(m):
    return next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')

def _grade(m, gains, clip=(.90,.87,.83)):
    if m is None:return
    t=sky._T(m.node_tree,'Sunbleach_')
    target=_principled(m).inputs['Base Color']
    old=target.links[0].from_socket if target.is_linked else tuple(target.default_value)[:3]
    gain=gains(t) if callable(gains) else gains
    color=t.vmath('MULTIPLY',old,gain)
    t.link(t.vmath('MINIMUM',color,clip),target)

def crown():
    m=bpy.data.materials.get('SUMMIT_honey_limestone')
    if not m:return
    # Compensate for the thick weathering rind in sheltered blocks, particularly
    # where the lower two courses meet the ridge. Preserve the darkest fissures.
    for ob in bpy.data.collections['SUMMIT'].objects:
        if ob.type!='MESH' or ob.active_material!=m:continue
        me=ob.data
        att=me.color_attributes.get('SUMMIT_patina')
        if not att:continue
        col=_read(att.data,'color',4)
        z=_read(me.vertices,'co',3)[:,2]
        c=col[:,:3]
        strength=np.clip((138.6-z)/3.3,0,1)
        # Concentrations of dark oxide become thin pale crust. Leave
        # tooth, which modulates the roughness and vein maps, unchanged.
        l=c@np.array([.24,.62,.14])
        veil=.105*np.clip((l-.043)/.10,0,1)*np.clip((.57-l)/.38,0,1)
        c[:]=c*(1.15+.23*strength[:,None])
        c+=(.55,.40,.263)*veil[:,None]
        _write(att.data,'color',col)
        me.update()
    for n in m.node_tree.nodes:
        if n.type=='MIX_RGB' and n.label=='Mineral stock':
            n.inputs[1].default_value=(.921,.907,.874,1)
            n.inputs[2].default_value=(1.067,1.057,1.043,1)
        if n.type=='MIX_RGB' and n.label=='Scoured tops':
            n.inputs[1].default_value=(1.,1.,.97,1)
            n.inputs[2].default_value=(1.055,1.022,.969,1)
    _grade(m,(1.112,1.193,1.337))
    import shot_s1_summit
    shot_s1_summit.dressing(m)

def _dressed(gn):
    """The surviving outer face inclines with the monument. Plane the
    front of the prototype stone before instancing. Deep tails, chips
    and stepped joints remain. Only the two P2 carriers use this cut."""
    import region_far as far
    g=gn.copy()
    g.name='S1_Pale backing'
    cut=next(n for n in g.nodes if n.bl_idname=='GeometryNodeSplitToInstances')
    src=cut.inputs['Geometry'].links[0].from_socket
    t=sky._T(g,'Facing_')
    p=t.new('GeometryNodeInputPosition').outputs['Position']
    x,y,z=t.sep(p)[:3]
    slope=t.math('MULTIPLY',.1828,z)
    tail=t.math('MULTIPLY_ADD',y,.684,.194)
    # Temper the relief on the weather face without thinning the rear.
    depth=t.math('MULTIPLY',tail,t.math('MULTIPLY_ADD',y,.524,.476))
    depth=t.math('MULTIPLY_ADD',y,depth,slope)
    dress=t.new('GeometryNodeSetPosition')
    t.link(src,dress.inputs['Geometry'])
    t.link(t.xyz(x,depth,z),dress.inputs['Position'])
    t.link(dress.outputs['Geometry'],cut.inputs['Geometry'])
    for tag in ('Core','Belt','Shoulder_spalls'):
        ob=bpy.data.objects['FAR_'+tag]
        me=ob.data
        v=_read(me.vertices,'co',3).astype(float)
        x,y,z=v.T
        radius=np.maximum(abs(x),abs(y))
        at=me.attributes
        rot=_read(at['FAR_angle'].data,'vector',3)
        size=_read(at['FAR_size'].data,'vector',3)
        dims=np.arange(len(x))
        rad=far.thickness(z)-far.OVERHANG*np.clip(z/far.BELT_FOOT,0,1)**2*(3.-2.*np.clip(z/far.BELT_FOOT,0,1))
        if tag=='Shoulder_spalls':
            # Keep the debris embedded along the chipped joints.
            accent=np.clip(.64*(radius-rad),-.82,.18)
            scale=np.minimum(1.,.42/size[:,0])
            size*=scale[:,None]
            v[:,:2]*=((rad+accent-.108)/radius)[:,None]
            z-=.11
        else:
            ob.modifiers[0].node_group=g
            face=np.rint(rot[:,2]/(.5*np.pi))
            res=rot[:,2]-face*(.5*np.pi)
            rot[:,2]-=.876*res
            rot[:,:2]*=.114
            axis=1-np.mod(face.astype(int),2)
            old=v[dims,axis]
            retreat=np.clip((rad-abs(old))*.046,-.039,.17)
            v[dims,axis]=np.sign(old)*(rad-retreat-.059)
            size[:,1]=np.clip(4.06*size[:,2],.84,6.55)
            size[:,0]*=1.014
            # The old vertical corner headers projected in a regular
            # comb after the faces on either side were cut to a batter.
            # Trim only their projecting ends. Keep the inner joints.
            across=v[dims,1-axis]
            tip=abs(across)+.5*size[:,0]
            trim=np.clip(tip-rad+.29*size[:,2],0.,.42*size[:,0])
            v[dims,1-axis]=across-.5*np.sign(across)*trim
            size[:,0]-=trim
        _write(at['FAR_angle'].data,'vector',rot)
        _write(at['FAR_size'].data,'vector',size)
        _write(me.vertices,'co',v)
        me.update()


def _casing():
    """Worn but still dressed outer faces. Leave the broken hem and
    intrados at full relief. Ease the losses higher up the cap."""
    import region_far as far
    me=bpy.data.objects['FAR_Cap'].data
    v=_read(me.vertices,'co',3).astype(float)
    x,y,z=v.T
    radius=np.maximum(abs(x),abs(y))
    depth=far.thickness(z)-radius
    upper=np.clip((z-far.LIP_Z-1.8)/5.2,0.,1.)
    gain=.705*upper**2*(3.-2.*upper)
    # A convex blend towards the casing plane keeps wedges in order.
    draw=gain*depth*np.clip((2.06-depth)/1.27,0.,1.)
    v[:,:2]*=(1.+draw/np.maximum(radius,.626))[:,None]
    _write(me.vertices,'co',v)
    me.update()

def distant():
    import region_far as far
    obs=bpy.data.objects
    if 'FAR_Cap' not in obs:return
    # Refit real wedges rather than drawing a scalloped boundary. An
    # exposed gap retains the packing bed behind it, with intact arrises.
    gn=obs['FAR_Packing'].modifiers[0].node_group
    mat=obs['FAR_Cap'].active_material
    teeth=far.TEETH
    try:
        far.TEETH=tuple((face,t,w*1.48,min(d*2.55,5.65)) for face,t,w,d in teeth)
        for tag in ('Casing_beds','Packing','Cap'):
            ob=obs['FAR_'+tag]
            mesh=ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            if not mesh.users:bpy.data.meshes.remove(mesh)
        far.cap(mat,gn)
    finally:
        far.TEETH=teeth
    _dressed(gn)
    _casing()
    for tag,amount in (('Third',1.27),('Core',1.),('Belt',1.04),('Packing',1.05),
                       ('Heart',1.49),('Third_heart',1.7),('Casing_beds',1.18)):
        ob=obs.get('FAR_'+tag)
        if ob is None:continue
        attr=ob.data.attributes.get('FAR_mineral')
        if attr is None:continue
        v=_read(attr.data,'color',4)
        if tag in ('Core','Belt'):
            # Stock is shared across the old change of register.
            v[:,:3]=v[:,:3]*.25+(.338,.256,.184)
            amount=1.
        v[:,:3]*=amount
        _write(attr.data,'color',v)
        ob.data.update()
    core=bpy.data.materials.get('FAR_Weathered_nummulitic_limestone')
    for n in core.node_tree.nodes:
        if n.label=='Nummulitic limestone':
            for e,gain in zip(n.color_ramp.elements,(.88,.96,1.036,1.08)):
                e.color=(gain,gain,gain,1)
        if n.label=='Pitting':n.inputs['Strength'].default_value=.08
        if n.label=='Carbonate streaks':n.inputs[0].default_value=.32
    _grade(core,(1.59,1.84,2.06))
    t=sky._T(core.node_tree,'Regolith_')
    color=_principled(core).inputs['Base Color']
    # The same pale dressing sits in the pits and in protected
    # interstices. Temper broad stains, keeping joints recessed.
    original=color.links[0].from_socket
    # Faint streaks of calcite run down the fall line, never across
    # the corner. The upper lip with its broken teeth keeps its shadow.
    g=t.new('ShaderNodeNewGeometry').outputs
    x,y,z=t.sep(t.vmath('SUBTRACT',g['Position'],base.P2))[:3]
    d=t.math('SUBTRACT',t.math('ABSOLUTE',x),t.math('ABSOLUTE',y))
    axis=t.math('GREATER_THAN',d,0.)
    cross=t.math('MULTIPLY_ADD',axis,t.math('SUBTRACT',y,x),x)
    p=t.xyz(t.math('MULTIPLY',cross,.207),t.math('MULTIPLY',z,.026),axis)
    flow=t.noise(p,1.,3.5,.595).outputs[0]
    drift=t.ramp(flow,.298,.733,.834,1.149)
    sand=t.vmath('SCALE',(.527,.385,.268),scale=drift)
    dust=t.mix(.792,original,sand)
    p2=t.ramp(t.math('MAXIMUM',t.math('ABSOLUTE',x),t.math('ABSOLUTE',y)),119.,157.,1.,0.)
    dry=t.mix(axis,(.532,.565,.638),(.542,.578,.652))
    dust=t.vmath('MULTIPLY',dust,t.mix(p2,(.79,.77,.76),dry))
    # A few larger washes cross the courses. Each flattens into the
    # sandy skirt where it meets the ground.
    sweep=t.noise(g['Position'],.046,detail=2.2,rough=.53).outputs[0]
    side=t.math('MULTIPLY_ADD',sweep,3.36,cross)
    run=t.xyz(t.math('MULTIPLY',side,.113),t.math('MULTIPLY',z,.024),axis)
    broad=t.noise(run,1.,3.86,.638).outputs[0]
    stripe=t.math('MULTIPLY_ADD',broad,.624,t.math('MULTIPLY',sweep,.376))
    ochre=t.mix(t.ramp(stripe,.284,.72),(.803,.791,.747),(1.138,1.131,1.118))
    dust=t.vmath('MULTIPLY',dust,t.mix(p2,(1.,1.,1.),ochre))
    t.link(dust,color)
    _grade(mat,(1.155,1.137,1.104))

def steps():
    def streaks(t):
        # Sunny sand returns warm, diffuse light to the south-facing
        # limestone. Separate that reflected fill from the cool skylight
        # on horizontal treads. Include the short south turns at each corner.
        g=t.new('ShaderNodeNewGeometry').outputs
        x,y,z=t.sep(g['Position'])[:3]
        lower=t.math('SUBTRACT',t.math('MULTIPLY',y,-1.),t.math('ABSOLUTE',x))
        south=t.ramp(lower,-.08,.51)
        up=t.sep(g['True Normal'])[2]
        tread=t.ramp(up,.48,.9)
        elevation=t.sep(g['Incoming'])[2]
        plain=t.mix(tread,(.913,.932,.946),(.948,.924,.868))
        # Looking upward, the wind-cleaned risers lose some of the
        # white glare which is so pronounced on dusty upper surfaces.
        plain=t.mix(t.ramp(elevation,-.02,.23),(.661,.624,.603),plain)
        gain=t.mix(tread,(1.014,1.034,1.072),(.756,.704,.652))
        # In the descent, seeing down into the joints, diffuse return
        # from the foot contributes much less than across the plain.
        lip=t.sep(t.new("ShaderNodeTexCoord").outputs["Generated"])[1]
        edge=t.math("MULTIPLY",tread,t.ramp(lip,.031,.145,1.,0.))
        lee=t.mix(tread,(.063,.088,.141),(.126,.151,.194))
        lee=t.mix(edge,lee,(.695,.654,.624))
        gain=t.mix(t.ramp(elevation,.042,.371),gain,lee)
        # A pale upper bed above the stained courses nearest the quarry.
        high=t.ramp(elevation,.125,.508)
        upper=t.math('MULTIPLY',t.ramp(z,35.,81.),high)
        # The south-east shoulder retains a little more ochre in the
        # weathering rind, even where its treads catch direct sunlight.
        shoulder=t.math('MULTIPLY',t.ramp(x,2.,25.),t.ramp(y,-8.,-27.))
        clean=t.mix(upper,(1.,1.,1.),(1.346,1.261,1.187))
        worn=t.mix(upper,(.803,.773,.736),(.868,.754,.701))
        plain=t.vmath('MULTIPLY',plain,t.mix(t.math('MULTIPLY',shoulder,high),clean,worn))
        gain=t.vmath('MULTIPLY',gain,t.mix(upper,(1.,1.,1.),(.975,.997,1.035)))
        stone=t.mix(south,plain,gain)
        # On the ridge, rain and wind clean the arris and leave the
        # interior of each joint stained. Measure shelter on the actual
        # masonry, including neighbours and the fallen chips.
        occlusion=t.new('ShaderNodeAmbientOcclusion')
        occlusion.label='Oxide under broken lips'
        occlusion.samples=2
        occlusion.inputs['Distance'].default_value=.176
        coat=t.ramp(occlusion.outputs['AO'],.05,.94,.49,1.)
        lee=t.math('MULTIPLY',t.ramp(elevation,.21,.55),
                  t.ramp(t.math('ABSOLUTE',lower),4.6,8.9,1.,0.))
        return t.mix(lee,stone,t.vmath('SCALE',stone,scale=coat))
    _grade(bpy.data.materials.get('RIDGE_Mokattam'),streaks)

def apply():
    crown()
    distant()
    steps()
    import shot_s1_summit
    shot_s1_summit.sill()
    import shot_s1_apron
    shot_s1_apron.bank()
