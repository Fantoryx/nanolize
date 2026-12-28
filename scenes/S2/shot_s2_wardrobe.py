"""Planting day cotton. Livia's portrait is handled by the cast module."""
import numpy as np
import bpy

YELLOW='GUESTS_W_YELLOW'


def multiply(mat,rgb):
    if not mat:
        return
    tree=mat.node_tree
    cloth=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    color=cloth.inputs['Base Color']
    if color.is_linked:
        node=tree.nodes.new('ShaderNodeVectorMath')
        node.label='S2  Pigment'
        node.operation='MULTIPLY'
        node.inputs[1].default_value=rgb
        node.location=cloth.location
        node.location.x-=190
        tree.links.new(color.links[0].from_socket,node.inputs[0])
        tree.links.new(node.outputs[0],color)
    else:
        color.default_value=tuple(a*b for a,b in zip(color.default_value,rgb))+(1.,)


def _olive_block(mat):
    """An engraved repeat on the flat cutting pattern, drawn in mm.

    The wandering stems run across both edges of the block. Draw each
    blade from its own node so it stays attached even over a tight bend.
    """
    from math import pi, sin, cos, hypot
    from region_green_person import rgb
    t=mat.node_tree
    tex=next(n for n in t.nodes if n.type=='TEX_IMAGE' and n.image
             and n.image.name.startswith('GREEN_press_vine'))
    block=376.
    size=1536
    k=size/block
    rng=np.random.default_rng(3321)
    rnd=rng.uniform
    ink=np.zeros((size,size),'f')

    def stroke(a,b,r,dye,curve=None):
        x0,y0=a
        dx,dy=b-a
        ll=hypot(dx,dy)
        # Distance along the local chord and to its left.
        pad=r+(abs(curve) if curve else 0)+1.
        xx=np.arange(int((min(x0,b[0])-pad)*k),int((max(x0,b[0])+pad)*k)+1)[None,:]
        yy=np.arange(int((min(y0,b[1])-pad)*k),int((max(y0,b[1])+pad)*k)+1)[:,None]
        x,y=xx/k-x0,yy/k-y0
        u=np.clip((x*dx+y*dy)/ll**2,0,1)
        if curve is None:
            edge=r-np.hypot(x-u*dx,y-u*dy)
            density=dye
        else:
            # One dark and one slightly wiped side to each lanceolate
            # blade, a thin cut to pick out the middle rib.
            v=(y*dx-x*dy)/ll-curve*4*u*(1-u)
            envelope=np.sin(pi*u)
            radius=r*envelope**.84*(1.17-.34*u)
            radius*=1+.034*np.sin(61*u+v*.67)+.016*np.cos(97*u+v*.29)
            edge=np.minimum(radius-abs(v),ll*np.minimum(u,1-u)-.15)
            rib=np.exp(-((v-.19*np.sin(6*u))/.34)**2)
            density=dye*(.928+.072*np.tanh(v))*(1-.37*rib*envelope**.65)
            density*=.961+.039*np.sin(64*u-abs(v)*1.48)
        patch=ink[yy%size,xx%size]
        ink[yy%size,xx%size]=np.maximum(patch,np.clip(edge*1.25+.5,0,1)*density)

    for j in range(4):
        phase,bend,turn=rnd(0,2*pi,3)
        def branch(y):
            t=2*pi*y/block
            x=(j+.45)*block/4+17*sin(t+phase)+7*sin(2*t+bend)+3.6*sin(4*t+turn)+2.1*sin(7*t+phase)
            return np.array((x,y))
        for i in range(108):
            r=1.80+.145*sin(i*pi/18+turn)+rnd(-.08,.08)
            stroke(branch(block*i/108),branch(block*(i+1)/108),r,.83)
        n=[12,12,13,12][j]
        for i in range(n):
            y=block*(i+rnd(.13,.79))/n
            sign=(-1)**(i+j)
            point=branch(y)
            lean=(branch(y+9)-point)[0]/9
            a=rnd(.53,1.28)*sign+lean*.4
            axis=np.array((sin(a),cos(a)))
            pair=i in ((j+1)%5,5+j%2,8+j%3,11)
            petiole=point+axis*(rnd(15.,22.) if pair else rnd(4.,9.))
            stroke(point,petiole+4*axis,1.49 if pair else 1.26,.83)
            stroke(petiole,petiole+rnd(40,50)*axis,rnd(4.3,6.2),
                   rnd(.74,.95),rnd(-5.,5.))
            if pair:
                # One short side branch carries two leaves.
                a-=sign*rnd(.76,1.44)
                fork=np.array((sin(a),cos(a)))
                start=.28*point+.72*petiole
                stroke(start,start+4*fork,1.19,.77)
                stroke(start,start+rnd(40,48)*fork,rnd(4.1,5.5),.81,rnd(-4.,4.))
    # Edge where the ink has seeped into the open weave.
    for axis in (0,1):
        ink=.56*ink+.22*(np.roll(ink,1,axis)+np.roll(ink,-1,axis))
    # Preserve the cotton shader's own grain, finish, and seam shading.
    pixels=np.ones((size,size,4),'f')
    pixels[:,:,:3]=ink[:,:,None]
    plate=bpy.data.images.new('S2_Olive block',width=size,height=size,alpha=False)
    plate.colorspace_settings.name='Non-Color'
    plate.pixels.foreach_set(pixels.ravel())
    plate.update()
    plate.pack()
    tex.image=plate
    repeat=tex.inputs['Vector'].links[0].from_node
    repeat.inputs[1].default_value=(1000/block,1000/block,1.)
    # The flat pattern has a continuous front running onto both
    # shoulders. Fit it in metres on the dressed body. The narrow
    # strips cut for the neck binding stay plain.
    from region_green_person import TEE
    shirt=bpy.data.objects['GREEN_Livia.'+TEE].data
    sheet=np.empty((len(shirt.loops),2),'f')
    shirt.uv_layers['UVMap'].data.foreach_get('uv',sheet.ravel())
    centres=sheet.reshape(-1,4,2).mean(axis=1)
    binding=(centres[:,0]>.6)&(centres[:,1]<.19)
    # Cut the shoulder and yoke in one piece with the front. Rotate the
    # two upper back sections into the flat pattern at the shoulder seam,
    # matching the print loop for loop along the fold.
    back=np.repeat((centres[:,1]<.503)&(centres[:,1]>.25),4)
    front=np.repeat(centres[:,1]>.857,4)
    idx=np.empty(len(sheet),np.int32)
    shirt.loops.foreach_get('vertex_index',idx)
    cloth=sheet[:,0].astype(float)+1j*sheet[:,1]
    seam=np.intersect1d(idx[front],idx[back])
    edges=np.empty((2,len(shirt.vertices)),complex)
    for slot,mask in zip(edges,(back,front)):
        slot[idx[mask]]=cloth[mask]
    u,v=edges[:,seam]
    # Each side of the yoke slopes in the opposite direction.
    for side in (-1,1):
        pick=(u.real-.35)*side>0
        i=np.where(back & ((cloth.real-.35)*side>0))[0]
        a,b=u[pick],v[pick]
        turn=np.vdot(a-a.mean(),b-b.mean())/np.vdot(a-a.mean(),a-a.mean())
        gap=np.abs(cloth[i,None]-a)
        w=1./(gap**2+.0000001)
        flat=turn*cloth[i]+w@(b-turn*a)/w.sum(axis=1)
        sheet[i]=np.column_stack((flat.real,flat.imag))
    sheet-=(.351,.835)
    sheet*=(1.205,1.08)
    sheet+=block*.001*np.array((.081,.82))
    sheet[np.repeat(binding,4)]=0.
    grain=shirt.uv_layers.new(name='S2_Olive')
    grain.data.foreach_set('uv',sheet.ravel())
    repeat.inputs[0].links[0].from_node.uv_map=grain.name
    shirt.update()
    for node in t.nodes:
        if node.type=='MIX_RGB' and node.blend_type=='MIX' and not node.inputs[1].is_linked:
            if np.allclose(node.inputs[1].default_value[:3],rgb('C7CD91'),atol=.001):
                node.inputs[2].default_value=(*rgb('677140'),1.)


def _cloth():
    materials=bpy.data.materials
    for m in ('GREEN_press_print','GREEN_double_hem','GREEN_binding'):
        multiply(materials.get(m),(.873,.752,.95))
    printmat=materials.get('GREEN_press_print')
    if printmat:
        _olive_block(printmat)
    # Shared swatches of the woman in mustard, including the dinner rig.
    hair=bpy.data.objects.get(YELLOW+'.hair')
    if hair:
        for mat in hair.data.materials:
            shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
            ramp=shader.inputs['Melanin'].links[0].from_node
            ramp.inputs['To Min'].default_value=.95
            ramp.inputs['To Max'].default_value=.82
            shader.inputs['Melanin Redness'].default_value=.25
    multiply(materials.get(YELLOW+'.skin'),(.62,.66,.68))
    for name in (' cotton',' jersey binding',' Turned cotton',' Fold return'):
        multiply(materials.get(YELLOW+name),(.42,.40,.60))
    for name in ('Indigo warp','Indigo twill','Return'):
        cloth=materials.get('GUESTS_'+name)
        if cloth:
            multiply(cloth,(.35*.39,.38*.69,.36*.73))
            # Keep the indigo in the folds, with a quieter nap in shade.
            denim=next(n for n in cloth.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            for k in ('Sheen Weight','Specular IOR Level'):
                denim.inputs[k].default_value*=.65


def _sleeves(arm):
    # Work in garment space, measuring from the turned-under open edge.
    # The first 44 rows are regular quad loops, even where the old cuff
    # doubles back on itself. Keep all of them, with the original skinning.
    from region_guests_fabric import boundary
    shirt=bpy.data.objects[arm.name+'.toigo_basic_tucked_t-shirt']
    body=bpy.data.objects[arm.name+'.body']
    lining=body.vertex_groups['GUESTS_Under cloth']
    bones=arm.data.bones
    me=shirt.data
    p=np.array([v.co[:] for v in me.vertices])
    skin=np.array([v.co[:] for v in body.data.vertices])
    move=np.zeros_like(p)
    edge={i:set() for i in range(len(p))}
    for e in me.edges:
        i,j=e.vertices
        edge[i].add(j)
        edge[j].add(i)
    attrs={k:np.empty(len(p),'f') for k in ('Turnup','TopStitch','SleeveEnd','Hem')}
    for k,a in attrs.items():
        me.attributes[k].data.foreach_get('value',a)
    for loop in boundary(me):
        x=p[loop,0].mean()
        if abs(x)<.20:
            continue
        sign=1 if x>0 else -1
        side='L' if sign==1 else 'R'
        base=np.array(bones['upperarm01.'+side].head_local)
        armvec=np.array(bones['lowerarm01.'+side].head_local)-base
        length=np.linalg.norm(armvec)
        direction=armvec/length
        u=(skin-base)@direction
        r=skin-base-u[:,None]*direction
        sel=(np.linalg.norm(r,axis=1)<.085)&(u>length*.318)&(u<length*.75)
        lining.remove(np.flatnonzero(sel).tolist())
        # Keep about 12 mm of ease around her actual arm, including
        # the asymmetry of the triceps. Leave the turn 1.5 mm thick.
        sample=(abs(u-length*.47)<.037)&(np.linalg.norm(r,axis=1)<.064)
        radial=r[sample]
        radii=np.linalg.norm(radial,axis=1)
        normals=radial/radii[:,None]
        loops=[loop]
        seen=set(loop)
        for step in range(43):
            row=[next(j for j in edge[i] if j not in seen) for i in loops[-1]]
            seen.update(row)
            loops.append(row)
        rings=np.asarray(loops)
        q=p[rings]
        along=(q-base)@direction
        out=q-base-along[:,:,None]*direction
        unit=out/np.linalg.norm(out,axis=2)[:,:,None]
        unit=unit[21:40].mean(axis=0)
        # Smooth the progression around the circumference to take out
        # the rippling cut of the rolled edge without losing the armhole.
        for _ in range(4):
            unit=(np.roll(unit,1,axis=0)+np.roll(unit,-1,axis=0)+unit*2)*.25
        unit/=np.linalg.norm(unit,axis=1)[:,None]
        w=np.exp(20*((unit@normals.T)-1))
        R=(w@radii)/w.sum(axis=1)
        angle=np.arctan2(unit[:,2],unit[:,1])
        drop=length*.51+.0034*np.cos(2*angle-.34*sign)+.0021*np.sin(3*angle+sign)
        row=np.arange(len(loops))[:,None]
        # A soft, narrow hem and a short return on the inside. The new
        # signed distance also moves the sewn line in the existing shader.
        back=np.interp(row,[0,1,2,3,4,5,6,10,14,19,26,32,38,43],
                      [4,1.7,.5,0,.04,.35,1.15,5,9,13,19,25,34,46])*.001
        crease=np.interp(row,[0,2,3,4,6,11,14,15,16,21,43],
                         [-1.4,-1.5,-1,-.2,.18,.32,-.16,-.49,.1,0,0])*.001
        ripple=.0018*np.sin(5*angle+sign*.61+back*23)+.0014*np.cos(3*angle+back*43)
        ease=.0121+.002*sign*unit[:,0]+.001*sign
        # Redistribute the rows along the sleeve before easing into the
        # original armhole. The old roll has backwards sections here.
        s=np.clip((row-16)/27,0,1)
        height=drop-back
        height=np.where(row>16,height[16]+(along[-1]-height[16])*(.53*s+.47*s*s),height)
        radial=(R+ease+ripple+crease)[:,:,None]*unit[None,:,:]
        a=np.clip((row-18)/25,0,1)
        blend=1-a*a*(3-2*a)
        # Approach the head of the sleeve on the last ring, skipping the
        # old raised seam and its inset. Fair the few neighbouring rows.
        head=out[-1]
        move[rings]=(height-along)[:,:,None]*direction+(
            (radial*blend[:,:,None]+head*(1-blend[:,:,None]))-out)
        weight=np.zeros(len(p))
        weight[rings[22:]]=np.clip((row[22:]-22)/18,0,1)
        prev=set(loops[-1])
        for j in range(6):
            prev={k for i in prev for k in edge[i] if k not in seen}
            seen.update(prev)
            weight[list(prev)]=(6-j)/7
        ind=np.flatnonzero(weight)
        neighbours=[list(edge[i]) for i in ind]
        left=np.repeat(np.arange(len(ind)),[len(ns) for ns in neighbours])
        right=np.concatenate(neighbours)
        factor=np.bincount(left)[:,None]
        for _ in range(9):
            co=p+move
            avg=np.zeros((len(ind),3))
            np.add.at(avg,left,co[right])
            move[ind]+=.67*weight[ind,None]*(avg/factor-co[ind])
        attrs['Turnup'][rings]=0.
        attrs['TopStitch'][rings]=0.
        attrs['SleeveEnd'][rings]=blend
        attrs['Hem'][rings]=back+.003
    for k,a in attrs.items():
        me.attributes[k].data.foreach_set('value',a)
    for data in [me.vertices]+[k.data for k in me.shape_keys.key_blocks]:
        co=np.empty_like(move,dtype='f')
        data.foreach_get('co',co.ravel())
        co+=move
        data.foreach_set('co',co.ravel())
    me.update()


def _hair_coordinates(arm):
    """Keep the scalp binding and its full deformation in head space.

    The rapid turn at 28–30 carries the knot nearly four centimetres
    over the open shutter. Carry the rigid part on the object so Cycles
    only has to expand each strand's local bounds by its residual motion.
    The input of the original surface deformer is still in body space.
    """
    from mathutils import Matrix
    hair=bpy.data.objects.get(arm.name+'.hair')
    if not hair or not hair.modifiers.get('hk_follow'):
        return
    body=hair.parent
    head=arm.data.bones['head']
    hair.parent=arm
    hair.parent_type='BONE'
    hair.parent_bone='head'
    hair.matrix_parent_inverse=(head.matrix_local @ Matrix.Translation((0,head.length,0))).inverted()
    hair.matrix_basis=Matrix.Identity(4)
    mod=hair.modifiers['hk_follow']
    tree=mod.node_group.copy()
    tree.name='S2_Scalp in head coordinates'
    mod.node_group=tree
    surface=next(n for n in tree.nodes if n.type=='DEFORM_CURVES_ON_SURFACE')
    start=surface.inputs[0].links[0].from_socket
    body_space=tree.nodes.new('GeometryNodeObjectInfo')
    body_space.transform_space='RELATIVE'
    body_space.inputs['Object'].default_value=body
    local=tree.nodes.new('GeometryNodeTransform')
    local.mode='MATRIX'
    body_space.location=(-545,-170)
    start.node.location=(-545,65)
    local.location=(-280,65)
    surface.location=(-45,65)
    surface.outputs[0].links[0].to_node.location=(210,65)
    tree.links.new(body_space.outputs['Transform'],local.inputs['Transform'])
    tree.links.new(start,local.inputs[0])
    tree.links.new(local.outputs[0],surface.inputs[0])
    hair.update_tag()


def apply():
    _cloth()
    arm=bpy.data.objects.get(YELLOW)
    if arm:
        _sleeves(arm)
        _hair_coordinates(arm)
