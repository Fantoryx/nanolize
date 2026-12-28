"""Salvo's two shirts, both cut on his fitted upper-body block.
The trouser islands retain the pack's pocket normal map. Shirt fronts replace
the entire printed material. All cloth behaviour is stored on the meshes.
"""
import math
from math import sin,cos,pi,exp,sqrt,atan2
import bpy,bmesh,numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import assets,supplied,humankit as hk
import base as B
SEED=45302
BUTTONS=6
PITCH=.020
CLOTH='BALD_grain'
WORK=B.STATE=='C'
E=B.ease
def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))
def mat(name,col,rough=.68):
    m=bpy.data.materials.new('BALD_'+name);m.use_nodes=True
    p=hk._principled(m)
    p.inputs['Base Color'].default_value=(*rgb(col),1)
    p.inputs['Roughness'].default_value=rough
    return m
def feed(nt,dest,src):
    nt.links.new(src,dest)
def source(inp):
    return inp.links[0].from_socket
def attr(nt,name,socket='Fac'):
    a=nt.nodes.new('ShaderNodeAttribute');a.attribute_name=name
    return a.outputs[socket]
def uvmap(nt,name):
    a=nt.nodes.new('ShaderNodeUVMap');a.uv_map=name
    return a.outputs['UV']
def image_height(name):
    return assets.image(assets.path(name,'disp'),'Non-Color')
def weave():
    return None

def cotton():
    m=mat('Pigment washed cotton','B5492A' if WORK else '2F7F86')
    nt=m.node_tree; p=hk._principled(m); N=nt.nodes
    uv=uvmap(nt,CLOTH)
    def op(mode,*args,**kw):return assets._math(nt,mode,*args,**kw)
    def mix(mode,*args):return assets._mix(nt,mode,*args)
    def noise(s,d=3):return assets._noise(nt,uv,s,d).outputs[0]
    def ramp(a,k,b):return op('MULTIPLY_ADD',a,float(k),c=float(b),clamp=True)
    col=rgb('B5492A' if WORK else '2F7F86')
    grain=noise(670,2)
    mottle=noise(28)
    seam=attr(nt,'BALD_seam')
    if not WORK:
        # Warp stripe in metric space, on each pattern piece independently.
        sep=N.new('ShaderNodeSeparateXYZ');feed(nt,sep.inputs[0],uv)
        x=op('MULTIPLY',sep.outputs[0],1/PITCH)
        x=op('ADD',x,op('MULTIPLY',grain,.037))
        x=op('FRACT',x)
        thin=ramp(op('ABSOLUTE',op('SUBTRACT',x,.5)),-52,2.65)
        yarn=ramp(op('ABSOLUTE',op('SUBTRACT',x,.632)),-55,1.26)
        line=op('ADD',thin,op('MULTIPLY',yarn,.42))
        col=mix('MIX',line,col,rgb('6FB0B0'))
    col=mix('MULTIPLY',op('MULTIPLY_ADD',mottle,.66,c=-.06),col,(.68,.72,.66))
    col=mix('MIX',op('MULTIPLY',seam,.87),col,rgb('742D1E' if WORK else '255F63'))
    # Double row of hemstitching around each sleeve, with a little
    # intermittently abraded pale pile over the piping and along the fold.
    cuff=attr(nt,'BALD_cuff_mm')
    def at(pos,width):
        return ramp(op('ABSOLUTE',op('SUBTRACT',cuff,pos)),-1./width,1.43)
    edge=op('ADD',at(2.9,1.94),at(23.,2.9))
    wax=ramp(noise(190,2),2.1,-.51)
    worn=op('MULTIPLY',edge,op('MULTIPLY',wax,.42))
    col=mix('MIX',worn,col,rgb('CB7960' if WORK else '6D9E9C'))
    uvx=N.new('ShaderNodeSeparateXYZ')
    feed(nt,uvx.inputs[0],uv)
    u=op('MULTIPLY_ADD',uvx.outputs[0],337.9,c=op('MULTIPLY',grain,.079))
    line=op('ADD',at(5.4,.46),at(20.3,.52))
    stitch=op('MULTIPLY',line,ramp(op('ABSOLUTE',op('SUBTRACT',op('FRACT',u),.5)),-8.7,3.7))
    col=mix('MIX',stitch,col,rgb('C57850' if WORK else '5F9191'))
    # Use only the cotton relief from the licensed scan, at its measured
    # repeat. No ochre dye in the warp. A woven fallback stays on the bias.
    swatch=supplied.take('BALD',image_height,weave)
    if swatch:
        tc=assets._vmath(nt,'MULTIPLY',uv,(1/.281,1/.277,1)).outputs[0]
        im=N.new('ShaderNodeTexImage'); im.image=swatch
        feed(nt,im.inputs['Vector'],tc);relief=im.outputs[0]
    else:
        w=[]
        for ab in 'XY':
            n=N.new('ShaderNodeTexWave');n.bands_direction=ab
            n.inputs['Scale'].default_value=1010.
            n.inputs['Distortion'].default_value=1.1;feed(nt,n.inputs['Vector'],uv)
            w.append(n.outputs[0])
        relief=op('MAXIMUM',*w)
    value=op('ADD',op('MULTIPLY',relief,.28),op('MULTIPLY',grain,.21))
    col=mix('MULTIPLY',value,col,(1.29,1.32,1.34))
    feed(nt,p.inputs['Base Color'],col)
    feed(nt,p.inputs['Roughness'],op('MULTIPLY_ADD',mottle,.24,c=.544))
    p.inputs['Sheen Weight'].default_value=.235
    p.inputs['Sheen Roughness'].default_value=.63
    p.inputs['Specular IOR Level'].default_value=.25
    b=N.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.00085
    b.inputs['Strength'].default_value=.38
    feed(nt,b.inputs['Height'],op('ADD',op('ADD',relief,op('MULTIPLY',grain,.39)),stitch))
    n=N.new('ShaderNodeBump');n.inputs['Strength'].default_value=.35;n.inputs['Distance'].default_value=.00081
    feed(nt,n.inputs['Normal'],b.outputs[0]);feed(nt,n.inputs['Height'],noise(100,3))
    feed(nt,p.inputs['Normal'],n.outputs[0])
    return m

def worn_bottoms(suit,shoes):
    hk.restyle(suit,colour=rgb('6A7337'),keep_shading=0,roughness=.76)
    nt=suit.data.materials[0].node_tree
    p=hk._principled(suit.data.materials[0]); col=p.inputs['Base Color']
    uv=uvmap(nt,'UVMap')
    # Start with faded cotton. Repeat handling and kneeling have greyed the
    # knees, the inseams remain olive, the top edge is protected by the belt.
    fade=assets._mix(nt,'MIX',attr(nt,'BALD_knees'),source(col),rgb('8F8E57'))
    light=assets._noise(nt,uv,41,4).outputs[0]
    speck=assets._noise(nt,uv,345,3).outputs[0]
    yarn=assets._vmath(nt,'MULTIPLY',uv,(1950,410,1)).outputs[0]
    nap=assets._noise(nt,yarn,1,2).outputs[0]
    fold=assets._math(nt,'MULTIPLY_ADD',light,1.61,c=-.31,clamp=True)
    fade=assets._mix(nt,'MULTIPLY',fold,fade,(.68,.704,.72))
    fade=assets._mix(nt,'MULTIPLY',attr(nt,'BALD_concertina'),fade,(.44,.435,.39))
    chalk=assets._math(nt,'MULTIPLY',assets._math(nt,'MULTIPLY_ADD',speck,1.75,c=-.68,clamp=True),.31)
    fade=assets._mix(nt,'MIX',chalk,fade,rgb('938F67'))
    feed(nt,col,assets._mix(nt,'MULTIPLY',nap,fade,(1.16,1.13,1.09)))
    n=nt.nodes.new('ShaderNodeBump')
    n.inputs['Distance'].default_value=.00049
    n.inputs['Strength'].default_value=.43
    if p.inputs['Normal'].links:feed(nt,n.inputs['Normal'],source(p.inputs['Normal']))
    feed(nt,n.inputs['Height'],assets._math(nt,'MULTIPLY_ADD',nap,.62,c=speck))
    feed(nt,p.inputs['Normal'],n.outputs[0])
    p.inputs['Sheen Weight'].default_value=.193
    m=shoes.data.materials[0];nt=m.node_tree;p=hk._principled(m);cc=p.inputs['Base Color']
    shoe=source(cc) if cc.links else (.15,.078,.053)
    s=assets._mix(nt,'MULTIPLY',.86,shoe,(.22,.17,.145))
    dust=assets._math(nt,'MULTIPLY',attr(nt,'BALD_dust'),assets._noise(nt,uvmap(nt,'UVMap'),45,5).outputs[0])
    feed(nt,cc,assets._mix(nt,'MIX',dust,s,(.203,.13,.085)))
    scalar(shoes.data,'BALD_dust',[.61*(1-E(v.co.z,.008,.05)) for v in shoes.data.vertices])

def scalar(m,k,values):
    a=m.attributes.get(k) or m.attributes.new(k,'FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(values,'f'))

def rings(bm):
    seen=set()
    for e in bm.edges:
        if not e.is_boundary or e in seen: continue
        cur=e.verts[0];ring=[]
        while True:
            ee=next((q for q in cur.link_edges if q.is_boundary and q not in seen),None)
            if ee is None:break
            ring.append(cur);seen.add(ee);cur=ee.other_vert(cur)
        yield ring

def sleeve_frame(arm,side):
    A,F=[arm.data.bones[k+side].head_local.copy() for k in ('upperarm01.','lowerarm01.')]
    axis=(F-A).normalized()
    y=V((0,-1,0)); y=(y-axis*y.dot(axis)).normalized()
    return A,axis,y,axis.cross(y)
def let_out(bm,o,arm,r,side):
    """Extend the short cap to the lower biceps and turn under the last fold."""
    A,axis,y,x=sleeve_frame(arm,side)
    dl=bm.verts.layers.deform.active
    g=o.vertex_groups['upperarm02.'+side].index
    h=o.vertex_groups['upperarm01.'+side].index
    base=[v.co.copy() for v in r]
    mat=2
    start=sum((p-A).dot(axis) for p in base)/len(base)
    upper=.205 if WORK else .195
    for v,p in zip(r,base):
        d=p-A
        normal=(d-axis*d.dot(axis)).normalized()
        v.co+=normal*.006
    last=r
    for j,(lev,bulge) in enumerate([(.28,.007),(.70,.004),(.83,.003),(.878,.0032),(.89,.0055),(.94,.0059),(1,.0058),(1.016,.0056),(1.02,.002),(1,.001),(.925,0)]):
        ring=[]
        for k,(v,p) in enumerate(zip(r,base)):
            d=p-A
            normal=(d-axis*d.dot(axis)).normalized()
            a=atan2(d.dot(x),d.dot(y))
            t=(start+(d.dot(axis)-start)*(1-.66*lev))*(1-lev)+(upper+.005*sin(a*2.0+.8))*lev
            r1=.062+.004*sin(3*a+.74)+.002*cos(7*a-1.7)+.002*sin(4*a+3*lev)
            pt=A+axis*t+normal*(r1+bulge)
            pt.y+=.004
            nv=bm.verts.new(pt)
            nv[dl][g]=.93 if j else .84
            nv[dl][h]=.07 if j else .16
            ring.append(nv)
        for k in range(len(r)):
            ids=(last[k-1],last[k],ring[k],ring[k-1])
            face=bm.faces.new(ids)
            face.material_index=mat
            face.smooth=True
        last=ring

def open_neck(bm):
    edges=[e for e in bm.edges if all(abs(v.co.x)<.001 and v.co.z>1.38 and v.co.y<-.055 for v in e.verts)]
    bmesh.ops.split_edges(bm,edges=edges)
    for v in bm.verts:
        if v.co.z<1.384 or v.co.y>-.055 or abs(v.co.x)>.070:continue
        s=1 if sum(w.calc_center_median().x for w in v.link_faces)>0 else -1
        h=E(v.co.z,1.382,1.473)
        w=(1-E(abs(v.co.x),0,.058))
        v.co.x+=s*h*.033*w
        v.co.y-=.007*w
        v.co.z+=h*.004*w

def cut(suit,arm):
    """Subdivide the pattern before adding the fitted creases. Keep all
    smooth skinning weights and both sides of the seam in their original UVs."""
    m=suit.data
    bm=bmesh.new();bm.from_mesh(m)
    for f in bm.faces:
        if f.verts[0].index<810:f.material_index=1
    cuffs=[r for r in rings(bm) if len(r)==20 and abs(r[0].co.x)>.18]
    for r in cuffs:
        let_out(bm,suit,arm,r,'L' if r[0].co.x>0 else 'R')
    if not WORK:open_neck(bm)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(m);bm.free();m.update()
    arm_mod=suit.modifiers['Armature'];arm_mod.show_viewport=False
    sub=suit.modifiers['Subdivision'];sub.levels=1
    dg=bpy.context.evaluated_depsgraph_get();dg.update()
    temp=bpy.data.meshes.new_from_object(suit.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    temp.name='BALD_Pattern'
    arm_mod.show_viewport=True;sub.levels=0
    suit.data=temp
    if not m.users:bpy.data.meshes.remove(m)
    bm=bmesh.new();bm.from_mesh(temp)
    es=[e for e in bm.edges if e.link_faces and e.link_faces[0].material_index==1]
    bmesh.ops.subdivide_edges(bm,edges=es,cuts=1,use_grid_fill=True)
    bm.to_mesh(temp);bm.free();temp.update()
    return temp

def tailor_uv(o,arm):
    m=o.data
    layer=m.uv_layers.new(name=CLOTH);orig=m.uv_layers['UVMap']
    fr={s:sleeve_frame(arm,s) for s in 'LR'}
    tops=set();slv={}
    weight=hk._vgroups(o,['upperarm01.L','upperarm02.L','upperarm01.R','upperarm02.R'])
    wt=sum(weight.values())
    for f in m.polygons:
        f.use_smooth=True
        if f.material_index==0:continue
        tops.update(f.vertices)
        side='L' if f.center.x>0 else 'R'
        A,axis,y,x=fr[side]
        if sum(wt[i] for i in f.vertices)>.52*len(f.vertices):
            a0=atan2((f.center-A).dot(x),(f.center-A).dot(y))
            for li in f.loop_indices:
                vid=m.loops[li].vertex_index
                d=m.vertices[vid].co-A
                a=atan2(d.dot(x),d.dot(y))
                a-=round((a-a0)/(2*pi))*2*pi
                layer.data[li].uv=(a*.065,d.dot(axis))
                slv[vid]=(a,d.dot(axis),side)
        else:
            for li in f.loop_indices:
                u,v=orig.data[li].uv
                layer.data[li].uv=((u-.5589)*1.806,(v-.628)*1.76)
    return tops,slv

def bell(q,r=1):
    if abs(q)>3*r:return 0.
    return exp(-(q/r)**2)
def pinch(q,r):
    v=q/r
    if abs(v)>4:return 0.
    return bell(v)-.66*bell(v-.94,.64)

# Lines of tension in the cotton. The strip with the buttonholes is
# double thickness, so a crease begins shallow at a stitch and opens
# into the single thickness to either side. Heights are pattern heights.
def fastening(x,z):
    w=abs(x)
    if w>.184 or z>1.44:return 0.,0.
    pull=0.
    # Close to the belt, the folds draw down. Above the sternum they
    # start to pull up and out towards the reaching shoulder.
    skew=(.11,-.15,.09,-.19,.27,.08)
    for j in range(BUTTONS):
        h=1.06+.061*j
        dz=z-h
        if abs(dz)>.116:continue
        a=skew[j]
        line=dz-a*x-(.068*j-.145)*w-1.04*w*w
        strength=(.0038,.0050,.0031,.0037,.0044,.0047)[j]
        pull-=.0027*bell(line,.012)*bell(w,.017)
        fan=bell(w-.036,.047 if x>0 else .066)*E(w,.001,.024)
        pull+=strength*fan*pinch(line-.004-.086*w,.0085+.088*w)
        pull-=strength*.61*fan*pinch(line+.007+.198*w,.010+.041*w)
    # The corners of the loaded patch interrupt the weight of the cloth.
    for X,Z,dx in ((.044,1.344,-.34),(.149,1.346,1.09),(.043,1.215,.68),(.146,1.214,-.46)):
        u=x-X
        pull-=.0035*bell(u,.012)*bell(z-Z,.013)
        pull+=.0031*pinch(z-Z-dx*u-.004,.010)*bell(u,.038)
    return pull,.0014*bell(w,.022)*sin(111*z+1.3)

def trouser_folds(x,y,z):
    # Pattern coordinates relative to the outside of the leg. Pressed
    # seams run vertically until the cloth breaks on the instep. The cloth
    # draws taut over the knee and fans into folds either side of its back.
    sign=1 if x>0 else -1
    s=abs(x)-(.1535-.079*(z-.537))
    f=y+.028+.046*(z-.537)
    a=atan2(s,-f)
    side=bell(f,.052)
    back=E(f,-.056,.02)
    shin=E(z,.088,.124)*(1-E(z,.38,.55))
    crease=bell(f-.008*sin(22*z+sign),.012)
    seam=crease*(1-E(z,.728,.839))
    knee=z-.54+.012*sign+.009*sin(a*3.5+sign)
    k1=knee-.54*f-.012*cos(a*2+sign)
    k2=knee+.62*f+.005*sin(11*a)
    tuck=(.015*pinch(k1+.061,.022)+.013*pinch(k2-.039,.023)
        -.013*pinch(k1-.089,.020)+.009*pinch(k2+.131,.025))
    # The outer side of the knee gathers, but contact between the
    # inner thighs keeps the upper portion flat.
    tuck*=(.31*side+.69*back+.16)*E(s,-.08,-.04)
    bulge=.009*bell(knee,.119)*(.45+.55*side)
    outside=.0036*cos(6*a+.6*sin(z*12)+sign)*bell(z-.36,.26)
    outer=.0045*bell(s-.063,.035)*bell(z-.655,.107)*cos(k2*71+.26)
    trouser=bulge+outside+outer-.0024*seam
    # Extra length breaks once over the front of each shoe, twice
    # over the instep of the retreating leg.
    ankle=z-.163+.007*sign-.23*s*sign+.005*sin(a*3)
    drape=.012*pinch(ankle-.43*f,.021)-.009*pinch(ankle-.077+.58*f,.024)
    drape+=.009*bell(z-.15,.086)+.005*pinch(z-.113,.012)
    trouser+=drape+.002*shin
    shade=.32*seam+.47*max(0,min(1,-(tuck+drape)/.013))
    return trouser,tuck,shade
def drape(o,arm,top,sleeves):
    m=o.data
    seam=np.zeros(len(m.vertices),'f');knees=np.zeros_like(seam)
    co=hk._np_co(m)
    normals=[v.normal.copy() for v in m.vertices]
    cuff=np.zeros_like(seam)+120.
    dpose=np.zeros_like(co)
    dsleeve=np.zeros_like(co)
    crush=np.zeros_like(seam)
    for i,v in enumerate(m.vertices):
        x,y,z=co[i]
        n=normals[i]
        if i not in top:
            knees[i]=bell(z-.52,.082)*E(-y,.015,.125)*.64
            # Soft broken waves over the shoe vamp, folds over the kneecap.
            leg,tuck,crush[i]=trouser_folds(x,y,z)
            amp=bell(z-.16,.102)*.004+bell(z-.53,.117)*.003
            wave=.7*sin(90*z+39*x+sin(y*31))+.4*sin(140*z-19*x+32*y)
            # Worn diagonals from the fly toward the loaded thigh.
            q=z+.45*abs(x)+.007*sin(57*x)
            buckle=.0062*pinch(q-.913,.017)-.0044*pinch(q-.875,.014)
            pocket=-.0042*pinch(z-.89+.52*(.16-abs(x)),.011)
            press=.0031*sin(91*q+6*sin(15*y))*bell(z-.80,.13)
            buckle=(buckle+press+pocket)*E(-y,.0,.078)
            v.co+=n*(amp*wave+buckle+leg+.63*tuck)
            dpose[i]=np.array(n)*(.81*tuck-.005*bell(z-.54,.064)*E(-y,.033,.109))
            continue
        sign=1 if x>0 else -1
        if i in sleeves:
            a,d,side=sleeves[i]
            u=(.205 if WORK else .195)-d
            w=E(d,.01,.106)
            cuff[i]=(u+.005*sin(a*2.+.8)+.0026)*1000
            hem=bell(cuff[i]-22,3.6)
            seam[i]=(.92 if WORK else .48)*hem+(.87 if WORK else .235)*bell(cuff[i]-11,.009*1000)
            # Cuff puckering, gathered light on the upper edge of the arms.
            s=a+.6*d+sin(a*3+sign)*.15
            fold=.0026*sin(6*s+sign)+.0013*sin(11*a-13*u)+.00085*sin(17*a+sign)
            fold+=(.0031*sin(130*u+sin(a*3.2)*2)+.0011*sin(260*u+cos(a*4)))*bell(u-.07,.048)
            # Diagonal gathers above the heavier band. A little more
            # cloth is trapped under the arm when he holds the plate.
            above=u-.064-.021*cos(a*2+sign)-.009*sin(a*4+.64)
            knot=.45+.55*cos(2*a-.94*sign)
            drag=(.0058*pinch(above,.016)-.005*pinch(above-.027,.012))*knot
            fold+=drag+.0027*pinch(u-.027-.006*sin(4*a),.010)
            fold+=.0025*cos(4*a+sign*.66)*bell(u-.014,.035)
            bulge=.006*(1-E(d,.08,.145))-.0013*hem
            v.co+=n*(bulge+w*fold)
            dsleeve[i]=np.array(n)*w*(.0032*sin(a*5+u*32)*sign+.64*drag)
            continue
        # Side-seam shaping and a softly bloused waist. Crease fronts run
        # down and in from the armscye, and curl where the buttons pull.
        ay=abs(x)
        a=atan2(x,-y-.03)
        centre=1-E(ay,.008,.060) if y<0 else 0
        body=1-E(z,1.377,1.497)
        w=E(z,.982,1.072) if not WORK else 1
        tuck=(-.046 if not WORK else .006)*(1-w)
        roll=(.006*bell(z-1.069,.042) if not WORK else .013*bell(z-1.021,.089))
        mid=.0035+.009*body+tuck+roll
        q=z+.024*sin(3*a+.8)+.012*cos(6*a+z*9)
        diag=0
        for k,(start,slope,amp,width) in enumerate([(1.108,.88,.008,.015),(1.208,.53,-.007,.011),
           (1.227,.79,.008,.012),(1.325,.29,.006,.012),(1.356,.56,-.004,.008)]):
            path=start+slope*ay+.014*sin(ay*18+sign*k+(.8 if sign>0 else .1))
            diag+=amp*pinch(z-path,width)*bell(ay-.132,.091)
        pleat=(.006*sin(a*14+2*sin(z*12+a))+.0032*sin(a*24-z*13)+.0018*cos(37*a+3*sin(z*10)))*bell(z-1.082,.148)
        waist=(.008*pinch(q-1.114,.014)-.005*pinch(q-1.153,.013)+.005*pinch(q-1.058,.011))
        waist+=.0025*sin(q*116+sin(a*5))*bell(z-1.141,.116)
        if WORK:pleat*=.68
        crease=(diag+pleat+waist)*(1-centre*.79)
        crease+=.0013*sin(a*18+1.3*sin(19*z)+2*a)*body
        pull=0.
        if not WORK:
            if y<-.044:
                pull,shear=fastening(x,z)
                crease+=pull
                v.co.x+=shear
        else:seam[i]=.37*bell(z-.981,.0035)
        # The normals round the high shoulder have a large vertical part.
        radial=V((x,y+.029,0)).normalized()
        normal=n.lerp(radial,.76*body).normalized()
        v.co+=normal*(mid+w*crease)
        v.co.z+=.006*sin(a*3+z*12)*body*w
        if WORK:v.co.z-=.031*(1-E(z,.968,1.112))
        else:v.co.z+=.006*bell(z-1.075,.038)
        off=.0047*sin(91*q-1.3*a)*bell(z-1.182,.13)+.005*sin(31*a-z*21)*bell(z-1.07,.079)
        if WORK:off+=.022*E(-y,.02,.158)*(1-E(z,.965,1.142))
        dpose[i]=np.array(normal)*(off*(1-.9*centre)+.37*pull)
    scalar(m,'BALD_seam',seam);scalar(m,'BALD_knees',knees)
    scalar(m,'BALD_cuff_mm',cuff)
    scalar(m,'BALD_concertina',crush)
    m.update()
    basis=o.shape_key_add(name='BALD_fitted')
    origin=hk._np_co(m)
    for name,offset,track in [
      ('BALD_load',dpose,[(137,.06),(196,.23),(215,.81),(223,1),(227,.83),(236,.68)] if WORK else
       [(237,.1),(268,.31),(301,.13),(404,.33),(507,.24),(537,.45),(571,.17),(587,.53),(603,.33),(616,.17),(641,.86),(649,1),(667,.12),(689,.32),(720,.12)]),
      ('BALD_cuffs',dsleeve,[(137,.07),(185,.17),(193,.47),(208,.24),(219,.86),(226,.53),(236,.38)] if WORK else
       [(237,.43),(260,.74),(307,.24),(452,.56),(531,.11),(561,.81),(579,.53),(592,.78),(605,.15),(616,.56),(625,.39),(644,.77),(653,.84),(668,.11),(689,.49),(722,.43)])]:
        k=o.shape_key_add(name=name,from_mix=False)
        k.data.foreach_set('co',(origin+offset).astype('f').ravel())
        for f,g in B.frames():
            k.value=AT(track,g)[0]; k.keyframe_insert('value',frame=f)

class Pattern:
    """Transfer the cut pieces from their stitch points on the shirt.
    Nearest-triangle interpolation keeps the placket seated over the belly
    as the back bends. Buttons each take the weight of one stitch."""
    def __init__(self,o,tops=True):
        m=o.data;self.o=o
        m.calc_loop_triangles()
        self.tris=[tuple(p.vertices) for p in m.loop_triangles if bool(p.material_index)==tops]
        self.co=[v.co.copy() for v in m.vertices]
        self.bv=BVHTree.FromPolygons(self.co,self.tris,all_triangles=True)
        self.w=[[(g.group,g.weight) for g in v.groups] for v in m.vertices]
        self.clear()
    def clear(self):
        self.v=[];self.faces=[];self.uv=[];self.seam=[];self.loc=[];self.indices=[]
    def skin(self,p):
        q,n,i,d=self.bv.find_nearest(p)
        tri=self.tris[i]
        l=barycentric_transform(q,*(self.co[j] for j in tri),V((1,0,0)),V((0,1,0)),V((0,0,1)))
        return list(zip(tri,l))
    def add(self,p,uv=(0.,0.),seam=0,ref=None):
        self.v.append(p);self.uv.append(uv);self.seam.append(seam)
        self.loc.append(self.skin(p) if ref is None else ref)
        return len(self.v)-1
    def grid(self,rows,idx=0,cyc=False):
        for r1,r2 in zip(rows,rows[1:]):
            for k in range(0 if cyc else 1,len(r1)):
                self.faces.append((r1[k-1],r1[k],r2[k],r2[k-1]))
                self.indices.append(idx)
    def front(self,x,z):
        p,n,i,d=self.bv.ray_cast((x,-.4,z),(0,1,0))
        return p,n
    def finish(self,name,mats=None,sub=1,thick=.00135):
        o=self.o;name='BALD_'+name
        m=bpy.data.meshes.new(name)
        m.from_pydata(self.v,[],self.faces)
        m.update()
        a=bpy.data.objects.new(name,m)
        o.users_collection[0].objects.link(a);a.parent=o.parent
        for mx in (mats or [o.data.materials[1]]):m.materials.append(mx)
        layer=m.uv_layers.new(name=CLOTH)
        layer.data.foreach_set('uv',np.array([self.uv[l.vertex_index] for l in m.loops],'f').ravel())
        for f,idx in zip(m.polygons,self.indices):
            f.material_index=idx;f.use_smooth=True
        scalar(m,'BALD_seam',self.seam)
        groups={}
        for j,ref in enumerate(self.loc):
            weights={}
            for i,t in ref:
                for g,w in self.w[i]:weights[g]=weights.get(g,0)+w*t
            for g,w in weights.items():
                if w<.0004:continue
                if g not in groups:groups[g]=a.vertex_groups.new(name=o.vertex_groups[g].name)
                groups[g].add([j],w,'REPLACE')
        a.shape_key_add(name='BALD_baste')
        for src in list(o.data.shape_keys.key_blocks)[1:]:
            key=a.shape_key_add(name=src.name,from_mix=False)
            for j,ref in enumerate(self.loc):
                for i,t in ref:key.data[j].co+=(src.data[i].co-self.co[i])*t
            for f,g in B.frames():
                curve=next(c for c in o.data.shape_keys.animation_data.action.fcurves if src.name in c.data_path)
                key.value=curve.evaluate(f);key.keyframe_insert('value',frame=f)
        mod=a.modifiers.new('Drape','ARMATURE');mod.object=a.parent
        mod.use_deform_preserve_volume=o.modifiers['Armature'].use_deform_preserve_volume
        if sub:
            mod=a.modifiers.new('Ease','SUBSURF');mod.levels=mod.render_levels=sub
        if thick:
            mod=a.modifiers.new('Fold','SOLIDIFY');mod.offset=0.;mod.thickness=thick
        self.clear()
        return a

def placket(p):
    rows=[]
    for z in np.linspace(.986,1.39,57):
        row=[]
        cm=.0018*sin(43*z)+.0013*sin(71*z)
        for k,x in enumerate([-.016,-.015,-.013,-.010,0,.010,.013,.015,.016]):
            at,n=p.front(cm+x,z)
            at.y-=(.00045 if k in (0,8) else .0021 if k in (2,6) else .00315)
            row.append(p.add(at,(x+.006,z),[.52,.15,.63,0,.13,0,.57,.14,.52][k]))
        rows.append(row)
    p.grid(rows)
    p.finish('Placket')

def collar(p):
    # Stand, roll and leaf on each side, measured from centre back.
    # The near point has turned over just enough to miss the shoulder.
    for side in (-1,1):
        tip=1 if side<0 else 0
        outline=[
          ((-2,28,1519),(-2,32,1542),(-2,86,1507)),
          ((23,26,1521),(21,31,1548),(35,79,1509)),
          ((48,17,1521),(50,20,1538),(77,62,1500)),
          ((65,-3,1516),(70,-3,1534),(108,28,1496)),
          ((71,-29,1507),(76,-30,1526),(123,-19,1499)),
          ((65,-47,1494),(74,-50,1516),(129,-67,1475)),
          ((55,-62,1484),(68,-69,1502),(125,-100,1445)),
          ((48,-78,1476),(61,-88,1483),(120,-120,1416)),
          ((41,-89,1470),(52,-103,1465),(118,-134-5*tip,1394+5*tip)),
          ((36,-96,1463),(46,-110,1459),(117,-148-17*tip,1373+7*tip)),
          ((36,-99,1461),(44,-111,1456),(117,-149-19*tip,1372+7*tip))]
        rows=[]
        for i,(a,b,c) in enumerate(outline):
            A,M,D=[V((side*x,y,z))*.001 for x,y,z in (a,b,c)]
            # The collar has lost its starch, especially on the back roll.
            M.z+=.0033*sin(i*2.3+.7*side)
            M.x+=.0023*cos(i*2.1-side*3.6)
            vec=(D-M).normalized()
            stand=(M-A).normalized()
            row=[]
            for t in [-1,-.46,-.18,-.04,0,.06,.14,.35,.61,.84,.93,.95,1]:
                if t<0:pt=M.lerp(A,-t)
                else:
                    pt=M.lerp(D,t)
                    pt+=(stand-vec*.09)*sin(pi*t)*(.009+.002*sin(i*1.7))
                    pt+=stand*.003*bell(t-.1,.16)
                # narrow facing where the leaf turns under
                seam=.67*bell(t-.95,.024)+.24*bell(t+1,.24)
                row.append(p.add(pt,(side*(i*.024+t*.038),t*.085),seam))
            rows.append(row)
        p.grid(rows)
        # Lapel folds back from the last open button.
        rows=[]
        for i,(a,b) in enumerate([
          ((0,-137,1388),(15,-135,1387)),((3,-133,1392),(22,-134,1392)),
          ((8,-130,1406),(63,-134,1399)),((14,-124,1420),(78,-127,1407)),
          ((20,-117,1430),(79,-126,1411)),((21,-117,1431),(77,-126,1414)),
          ((28,-111,1440),(56,-119,1431)),((36,-102,1451),(64,-108,1449)),
          ((36,-99,1461),(65,-99,1461))]):
            A,D=[V((side*x,y,z))*.001 for x,y,z in (a,b)]
            row=[]
            for t in [0,.05,.15,.52,.89,.94,1]:
                pt=A.lerp(D,t)
                pt.y-=.007*sin(pi*(t+.12))+.004
                row.append(p.add(pt,(pt.x*.75+pt.z*.65,pt.z*.75-pt.x*.65),.53*bell(t-.94,.023)))
            rows.append(row)
        p.grid(rows)
    p.finish('Camp collar',sub=1,thick=.002)

def buttons(p):
    shell=mat('Horn','813D28',.31)
    hk._principled(shell).inputs['Coat Weight'].default_value=.28
    bore=mat('Drill hole','2C1510')
    thread=mat('Cotton thread','26605B')
    def lathe(c,x,y,z,profile,idx=0,n=18):
        rows=[]
        for r,h in profile:
            row=[]
            for i in range(n):
                q=pi*2*i/n
                pt=c+(x*(cos(q)*r)+y*(sin(q)*r)+z*h)*.001
                row.append(p.add(pt,ref=ref))
            rows.append(row)
        p.grid(rows,idx,True)
    for j in range(BUTTONS):
        h=1.06+.061*j
        q,n=p.front(.0018*sin(h*43)+.0013*sin(h*71),h)
        ref=p.skin(q)
        z=(n*.47+V((.05*sin(j*11),-.53,0))).normalized()
        x=V((0,0,1)).cross(z).normalized()
        y=z.cross(x)
        # Permit the two layers at the hole to rise around the shank.
        c=q+z*.0056
        lathe(c,x,y,z,[(0,-.7),(4.7,-.7),(5.6,-.22),(5.6,1.36),(5.1,1.77),(4.3,1.73),(3.6,.88),(0,.77)])
        lathe(c,x,y,z,[(1.4,-3.9),(1.27,-.6)],2,9)
        t=.3+j*1.4
        u=cos(t)*x+sin(t)*y;v=z.cross(u)
        for s in (-1,1):
            lathe(c+s*u*.0015,u,v,z,[(0,.93),(.81,1),(.82,.7)],1,8)
        lathe(c+z*.00127,v,z,u,[(.12,-1.68),(.39,-1.2),(.37,1.3),(.14,1.65)],2,7)
    p.finish('Six horn buttons',[shell,bore,thread],sub=0,thick=0)

def waxed(name,col,edge,rough,grain=.0004,metal=0.):
    m=mat(name,col,rough);nt=m.node_tree
    p=hk._principled(m)
    uv=uvmap(nt,CLOTH)
    def op(mode,*a,**kw):return assets._math(nt,mode,*a,**kw)
    def mix(mode,*a):return assets._mix(nt,mode,*a)
    grain1=assets._noise(nt,uv,335,4.).outputs[0]
    warp=assets._noise(nt,uv,42,5.).outputs[0]
    faded=op('MULTIPLY',attr(nt,'BALD_seam'),op('MULTIPLY_ADD',grain1,.82,c=.36))
    patina=mix('MIX',faded,rgb(col),rgb(edge))
    patina=mix('MULTIPLY',op('MULTIPLY_ADD',warp,2.,c=-.38),patina,(.56,.52,.43))
    s=nt.nodes.new('ShaderNodeSeparateXYZ');feed(nt,s.inputs[0],uv)
    f=op('FRACT',op('MULTIPLY',s.outputs[0],302.))
    thread=op('MULTIPLY',op('LESS_THAN',f,.73),attr(nt,'BALD_thread'))
    feed(nt,p.inputs['Base Color'],mix('MIX',thread,patina,rgb('8B7859')))
    feed(nt,p.inputs['Roughness'],op('MULTIPLY_ADD',grain1,.325,c=rough-.148))
    p.inputs['Metallic'].default_value=metal
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=grain;b.inputs['Strength'].default_value=.54
    feed(nt,b.inputs['Height'],op('MULTIPLY_ADD',thread,.81,c=grain1))
    feed(nt,p.inputs['Normal'],b.outputs[0])
    return m

def waistband(p):
    """Trace the trouser yoke, a darker waistband and one old leather belt.
    The binding rolls over the tucked cotton. A few of the threads on the
    loops have bleached. The buckle is below the leading edge of the board."""
    tab=waxed('Bark tanned strap','493027','88533A',.58,.00085)
    denim=waxed('Olive binding','59662C','9D9966',.71,.00083)
    stud=waxed('Aged brass','886338','B18A56',.36,.0002,.81)
    hole=mat('Punched holes','241608')
    bm=bmesh.new();bm.from_mesh(p.o.data)
    loop=next(r for r in rings(bm) if r[0].link_faces[0].material_index==0 and r[0].co.z>.93)
    centre=V((-.004,-.023,0))
    ring=sorted([(atan2(v.co.x-centre.x,-v.co.y+centre.y),v.co.copy()) for v in loop])
    bm.free()
    ang=np.array([r[0] for r in ring])
    values=np.array([r[1] for r in ring])
    def at(a,depth,h):
        u=V((sin(a),-cos(a),0))
        orig=V([np.interp(a,ang,L,period=2*pi) for L in values.T])
        rise=h+.002*(sin(3*a)-.3*cos(7*a))
        orig.z+=rise
        angle=.09*cos(a)-.20*(1-cos(a))
        return orig+u*(depth+rise*angle)
    # Fitted band, outer leather roll, returned tail and keeper.
    threads=[]
    def strip(profile,angles,idx):
        rows=[]
        for a in angles:
            row=[]
            for dep,h,wear,stitch in profile:
                pt=at(a,dep*.001,h*.001)
                uv=(a*.156,h*.001)
                row.append(p.add(pt,uv,wear))
                threads.append(stitch)
            rows.append(row)
        p.grid(rows,idx)
    angles=np.linspace(-pi,pi,85)
    strip([(-1,-47,.34,0),(2,-46,.24,.6),(2.9,-44,.3,0),
         (3,-28,0,0),(3,2,.19,0),(3.3,4,.22,.62),(2.5,6,.34,0),
         (-2,7,.33,0),(-13,5,.12,0),(-26,-10,0,0)],angles,1)
    outer=[(1,-35,.22,0),(5,-35,.42,0),(8,-34,.65,0),(8,-32,.15,.41),
           (7.8,-30,.1,0),(8.2,-16,0,0),(7.8,-6,0,0),(8,-4,.27,.47),(8,-2,.51,0),
           (6,-1,.69,0),(2,-1,.29,0),(1,-6,.12,0)]
    strip(outer,angles,0)
    strip([(d+5,h,wear,stitch) for d,h,wear,stitch in outer],np.linspace(.04,1.03,17),0)
    # Topstitched loops laid on the bias. Tight at their sewn ends.
    for u in (-2.59,-1.32,-.58,.51,1.64,2.74):
        profile=[(2,-48,.29,0),(4,-48,.46,0),(6,-43,.41,.82),
                 (12,-39,.16,0),(17 if u==.51 else 12,-22,0,0),
                 (15 if u==.51 else 12,-4,.17,0),(8,4,.38,.9),(4,6,.32,0),(-2,5,.21,0)]
        strip(profile,[u-.05,u-.046,u-.032,u+.032,u+.046,u+.05],1)
    # Buckle lies across the front. Rounded rectangular bent wire and tongue.
    def barrel(pts,rad,idx):
        rows=[]
        for i,c in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            u=t.cross(V((0,1,0))).normalized();v=u.cross(t)
            row=[]
            for j in range(9):
                q=2*pi*j/8
                pt=c+rad*(cos(q)*u+sin(q)*v)
                row.append(p.add(pt,(i*.005,q*rad),.29+.26*cos(q)))
                threads.append(0)
            rows.append(row)
        p.grid(rows,idx)
    buckle=[(-.191,1),(-.164,3),(.147,3),(.17,1),(.173,-3),(.173,-34),
            (.148,-38),(.126,-38),(-.172,-38),(-.199,-35),(-.2,-2),(-.191,1),(-.164,3)]
    barrel([at(a,.0163,h*.001) for a,h in buckle],.003,2)
    barrel([at(k,.02,-.018) for k in [-.21,-.189,-.06,.141,.197,.21]],.00165,2)
    for j in range(2):
        a=.345+j*.315
        c=at(a,.01328,-.017)
        t=V((cos(a),sin(a),0))
        barrel([c+.002*t,c+.0018*t,c-.0018*t,c-.002*t],.00157,3)
    a=p.finish('Belt and binding',[tab,denim,stud,hole],sub=1,thick=0)
    scalar(a.data,'BALD_thread',threads)

def pocket(p):
    """One patch pocket cut on the straight grain, reverse turned lip."""
    rows=[]
    for h in [0,.01,.02,.04,.084,.2,.3,.4,.5,.6,.7,.78,.841,.86,.878,.89,.93,.96,.978,.988,1,1.008]:
        row=[]
        for w in [0,.009,.03,.06,.12,.23,.36,.44,.5,.56,.64,.77,.88,.94,.97,.991,1]:
            x=.042+.107*w+.0018*h
            z=1.216+.13*h-.008*max(0,1-abs(2*w-1))*(1-h)**5
            inset=(1-E(w,0,.09)*E(1-w,0,.09)*E(h,0,.1))
            top=bell(h-.871,.015)
            seam=.71*(bell(w-.03,.012)+bell(w-.97,.012)+bell(h-.02,.011)+top)
            puff=sin(w*pi)**.5*(.005+.0031*sin(14*w+9*h))*h
            puff+=.0028*sin(w*pi)*pinch(h-.26-.35*w,.091)
            puff+=.0021*sin(w*pi)**2*bell(h-.88,.14)
            z-=.0038*sin(w*pi)**2*E(h,.60,1.)
            off=(.0027+.0018*E(h,.86,.9))*(1-inset*.53)+puff-.001*top
            if h>1:off-=.002
            pt,n=p.front(x,z)
            pt+=n*off
            row.append(p.add(pt,(x-.0023+.0025*h,z),seam))
        rows.append(row)
    p.grid(rows)
    p.finish('Patch pocket',sub=1,thick=.0011)

def work_trim(p):
    """Reinforce the crew neck of the worn work shirt. Turn up the hem."""
    rib=waxed('Rib knit','A94326','723322',.72,.00089)
    bm=bmesh.new();bm.from_mesh(p.o.data)
    for bottom in (False,True):
        loop=next(r for r in rings(bm) if r[0].link_faces[0].material_index and
            (max(v.co.z for v in r)>1.465 if not bottom else max(v.co.z for v in r)<1.016))
        # A snug band follows the actual cut rather than a circle.
        rows=[];length=0
        for i,v in enumerate(loop+[loop[0]]):
            if i:length+=(v.co-loop[i-1].co).length
            row=[]
            n=v.normal.normalized()
            d=(sum((x.co for x in (e.other_vert(v) for e in v.link_edges if not e.is_boundary)),V((0,0,0)))/max(1,len([e for e in v.link_edges if not e.is_boundary]))-v.co).normalized()
            for h,bulge,fade in [(-1,-3,.31),(-1,.4,.13),(.3,2.6,.11),
                      (2,3,.28),(4,2.1,.44),(8,2.4,.19),(11,2,.12),(13,.3,.34),(14,-2,.22)]:
                pt=v.co+.001*(n*bulge+d*h)
                row.append(p.add(pt,(length,h*.001),fade))
            rows.append(row)
        p.grid(rows);p.finish('Work hem' if bottom else 'Binding at neck',[rib],sub=1,thick=0)
    bm.free()

AT=B.at
def tailor(arm,suit,shoes):
    worn_bottoms(suit,shoes)
    shirt=cotton()
    suit.data.materials.append(shirt)
    suit.data.materials.append(shirt)
    m=cut(suit,arm)
    top,slv=tailor_uv(suit,arm)
    drape(suit,arm,top,slv)
    print('BALD pattern',len(m.polygons),'tops',len(top),'sleeves',len(slv))

    if not WORK:
        body=hk.parts(arm)['body']
        body.vertex_groups['Delete.male_casualsuit04'].remove([v.index for v in body.data.vertices if v.co.z>1.338 and abs(v.co.x)<.09 and v.co.y<-.04])
        front=Pattern(suit)
        placket(front);collar(front);buttons(front);pocket(front)
        waistband(Pattern(suit,tops=False))
    else:work_trim(Pattern(suit))
