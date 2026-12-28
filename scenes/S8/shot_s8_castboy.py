"""Luca. Rest-space portrait, comb and garden soil, independent of the action.

Sculpt in millimetres and transfer the same edit to every expression. Everything
on the moving skin is bound by its material coordinates or the existing rig.
"""
import bpy
import numpy as np
from region_boy_cast import hk, SEED
from region_boy_tools import Graph, vertex_field
from region_boy_skin import soft, sat, cloud, reshape


def _portrait(parts):
    ob = parts['body']
    p = hk._np_co(ob.data)*1000.
    x, y, z = p.T
    a = abs(x)
    sign = np.sign(x)
    d = np.zeros_like(p)
    face = soft((-y-56)/42)
    def pad(u,v,w,h):
        return face*np.exp(-((a-u)/w)**2-((z-v)/h)**2)

    # The apples sit high, flanking the nose. The underlying model
    # already carries most of the fat pad between the chin and the ear.
    cheek = pad(47,1158,23,27)*soft((1196-z)/17)
    chin = pad(14,1124,21,13)
    d[:,0] = sign*(.4*cheek+.4*chin*soft(a/18))
    d[:,1] = -.50*chin-.80*pad(31,1171,14,11)
    d[:,2] = .41*pad(0,1115,32,15)
    # The line under the jaw turns up towards the ear. Fill in the
    # hollows beside the chin so the silhouette rolls into it gradually.
    turn=soft((a-6.)/37.)*soft((-y-39.)/41.)
    d[:,2]+=.82*turn*np.exp(-((z-1119.-.35*(a-24.))/19.)**2)
    d[:,1]-=.2*pad(34,1133,14,14)
    # Round the tip, keeping the bridge straight.
    tip = pad(3,1177,10,8)*soft((-y-129)/11)
    d[:,1] += .18*pad(0,1185,10,13)+.4*tip
    d[:,2] -= .55*tip
    d[:,0] += .54*sign*tip*soft(a/5)
    # Roll the two flat planes of the tip back toward the open nares.
    roll=pad(8.1,1178.1,5.4,6.9)*soft((-y-135.)/9.)
    wing=pad(13.1,1173.7,3.6,3.9)*soft((-y-128.)/10.)
    d[:,1]+=1.24*roll-.62*wing
    d[:,0]-=sign*(.4*roll-.26*wing)
    d[:,2]+=.26*roll-.21*wing
    # Extend the helix and lobe together, feathering into the cheek at the tragus.
    ear = soft((a-60)/9)*soft((44-abs(y+43))/21)*soft((45-abs(z-1186))/14)
    d[:,2] += .133*ear*(z-1186)
    d[:,0] += .108*sign*ear*(a-66)
    d[:,1] += (.044*(y+44)-.48)*ear
    # Curve the free lobule under, with a hollow where it meets the cheek.
    lobe=np.exp(-((a-76.)/7.1)**2-((z-1162.)/6.8)**2-((y+46.)/7.8)**2)
    d[:,0]-=.21*lobe*sign*(a-75.7)
    d[:,1]-=.61*lobe
    d[:,2]+=(.047*(a-75.3)**2-.81)*lobe
    # Model the fork of the antihelix and the sloping bowl of the
    # concha in the plane of the cartilage. Displace both surfaces.
    dx=a+sign*d[:,0]-78.
    dy=y+d[:,1]+43.
    u=.842*dx+.54*dy
    v=.54*dx-.842*dy
    h=z+d[:,2]-1185.
    fork=np.exp(-((u-6.+.047*(h-2.)**2)/2.8)**2-(h/11.)**4)
    branch=np.exp(-((u-2.+.8*(h-10.))/2.7)**2-((h-10.)/6.)**2)
    bowl=np.exp(-((u+.2)/5.)**2-((h+1.)/5.)**2)
    tragus=np.exp(-((u+7.8)/2.6)**2-((h+3.)/3.7)**2)
    shape=ear*soft((15.-abs(v))/6.)*(2.53*fork+1.26*branch-1.51*bowl+1.14*tragus)
    d[:,0]+=sign*.54*shape
    d[:,1]-=.842*shape
    # Thin the red lip about the seam. Don't pull the contact edges apart.
    w = z-1144.72-.42*soft(a/18)
    mouth = soft((30-a)/19)*soft((-y-112)/17)
    wall = soft((21.-abs(w))/11)
    d[:,2] -= .229*w*wall*mouth
    d[:,1] += mouth*wall*(1.4*soft((w-.1)/6)*soft((-y-132)/7) -
                           .50*soft((-w+.1)/4)*soft((-y-128)/7))
    d[:,2] -= mouth*wall*.15
    # Reducing the low cheek pad has already brought the commissures
    # in by 1.6 mm per side. Carry the adjacent skin into the corners.
    d[:,0] -= sign*1.04*soft(a/18)*pad(23,1145,13,12)
    d[:,1] -= .38*pad(23,1145,7,6)
    # The philtrum and its soft ridges finish on the bow. Fade out on
    # the dry surface of the lip, clear of both sides of the mouth seam.
    bow=soft((w-2.1)/3.)*soft((-y-132.)/6.)
    d[:,1]+=bow*(.56*pad(0.,1159.,2.8,7.7)-.32*pad(4.4,1156.,2.2,7.4))
    d[:,2]+=bow*(.41*pad(4.5,1152.,2.7,4.6)-.19*pad(0,1151.,2.5,4.1))
    # Carry the finished tip, both wings and the nostril lining down
    # together. Ease into the bridge above, shortening the philtrum below.
    u,v,h=(p+d).T
    nose=soft((27.-abs(u))/11.)*soft((-v-115.)/15.)
    nose*=soft((1199.-h)/21.)*soft((h-1150.)/16.)
    bulb=soft((-v-135.)/12.)*np.exp(-((h-1175.)/10.)**2)
    under=np.exp(-(u/9.)**2-((h-1165.)/6.)**2)
    d[:,2]-=nose*(4.9+.48*bulb-1.37*under)
    d[:,0]+=nose*u*(.031+.063*soft((16.-abs(u))/9.))
    d[:,1]-=nose*(.67*bulb+.92*np.exp(-((h-1186.)/11.)**2-(u/9.)**2))
    # Continue the straight bridge into the tip. Give the outer wing a
    # little more relief above its sill and a soft crease where it turns in.
    tip=soft((-v-137.)/10.)*np.exp(-((h-1176.)/9.)**2)
    d[:,1]-=.76*tip+.73*pad(0.,1185.,6.7,5.4)
    d[:,1]-=.98*pad(7.4,1175.,4.7,4.7)*soft((-y-134.)/8.)
    wing=pad(13.8,1173.3,3.75,4.5)
    rim=np.hypot((a-11.8)/6.,(z-1172.)/6.6)
    crease=np.exp(-((rim-.97)/.26)**2)*soft((a-11.)/4.)*face
    d[:,1]+=1.18*crease-1.03*wing
    d[:,2]-=.42*wing
    # Smooth the ridge between upper lip and nose. Leave the dry edge
    # against the lower lip, and the original commissure positions.
    d[:,1]+=.86*pad(6.,1155.,11.5,6.6)*soft((w-1.)/5.)
    # Keep the vermilion broad as the skin of the upper lip shortens.
    # Ease the transition into the philtrum. Move the lip faces together
    # where they meet, and leave the width and the bite line alone.
    border=soft((23.-a)/8.)*soft((-y-124.)/10.)
    d[:,2]+=border*.94*np.exp(-((w-7.2)/4.7)**2)*soft((w-.3)/4.)
    d[:,1]+=border*(.52*np.exp(-((w-3.5)/3.6)**2)-.44*np.exp(-((w-10.2)/2.7)**2))
    d[:,1]+=border*np.exp(-(a/7.1)**2)*(.46*np.exp(-((w-8.6)/2.32)**2)
                                      -.68*np.exp(-((w-12.5)/2.65)**2))
    d *= soft((z-1103)/10)[:,None]
    reshape(ob,d*.001)
    # Spread the pull over the apple. Ease the sharp little dimple and
    # diagonal pleat in the smile sculpts, retaining the lift of the lids
    # and the asymmetry of the two corners.
    line=a-25.4+.33*(z-1145.)+.008*(z-1145.)**2
    pleat=np.exp(-(line/3.46)**2-((z-1155)/16)**2)*soft((-y-103)/17)
    ease=np.zeros_like(p)
    ease[:,0]=sign*.47*pleat
    ease[:,1]=(-1.74*pleat-1.83*pad(25,1141,4.2,6.5)
               -.65*pad(27,1149,6,7)+2.31*pad(32,1165,12.7,17)
               -.91*pad(33,1179,17,9)-.37*pad(41,1163,17,15))
    # Let the smile turn up into the cheeks without stretching a dark
    # triangle open beyond the little incisors. The lower margin meets
    # the upper near the corner, leaving the middle of the bite free.
    corner=pad(20.5,1145.,10.5,11.)
    ease[:,0]-=sign*3.92*corner*soft(a/13)
    ease[:,1]-=.78*corner
    ease[:,2]-=1.46*corner*np.tanh((w+.42)/2.6)
    open_pos=np.empty(p.shape,'f')
    ob.data.shape_keys.key_blocks['jawOpen'].data.foreach_get('co',open_pos.ravel())
    jaw_delta=z+d[:,2]-1000.*open_pos[:,2]
    upper=1.-soft((jaw_delta-9.)/18.)
    ease[:,2]-=.50*upper*pad(6,1146,16,10)
    ease[:,1]+=1.27*pad(20.,1152.,7.5,6.7)
    ease[:,2]+=.49*corner+.18*(1.-upper)*pad(3,1143,9,9)
    # Soft central tubercle and two shallow arcs. Lift the lip a little
    # more over the lateral teeth as it stretches, leaving the centre full.
    line=soft((-y-128.)/7.)*upper
    ease[:,2]+=line*(.64*pad(9,1146,6,6)-.12*pad(0,1147,4.7,6))
    ease[:,1]-=.38*line*pad(1,1147,6.6,4.7)
    # The side of the lip rolls out around the premolar in a full smile.
    support=pad(17,1138.6,8.2,6.7)*soft((-y-121.)/7.)
    ease[:,1]-=.78*support
    ease[:,0]+=sign*.32*support
    # The labial margins turn inward together in front of the canines.
    fold=pad(18.,1145.,5.8,5.9)*soft((-y-119.)/8.)
    ease[:,2]+=fold*(1.34*soft((jaw_delta-10.6)/4.)-.77)
    ease[:,1]-=.48*fold
    ease[:,0]-=sign*.61*pad(20,1145,7,8)
    for side,sgn in [('Left',1),('Right',-1)]:
        k=ob.data.shape_keys.key_blocks['mouthSmile'+side]
        q=np.empty(p.shape,'f')
        k.data.foreach_get('co',q.ravel())
        q+=.001*ease*soft((sgn*x+6.)/12.)[:,None]
        k.data.foreach_set('co',q.ravel())
    # The reshaped incisors support the centre of the lower lip as it
    # rolls in. Preserve the jaw and bite controls and the contact edge.
    k=ob.data.shape_keys.key_blocks['mouthRollLower']
    k.data.foreach_get('co',q.ravel())
    support=(1.-upper)*pad(4.,1143.,8.5,7.5)*soft((-y-125.)/8.)
    q[:,1]-=.00334*support
    q[:,2]-=.00043*support
    k.data.foreach_set('co',q.ravel())
    # Most of the change around the eyes is pigment. Ease just the temporal
    # canthus, using a common field on the two margins and the lash roots.
    for key in ('body','cilia','lashes','tearfilm'):
        o=parts[key]
        q=hk._np_co(o.data)*1000
        u,v,h=q.T
        outer=np.exp(-((abs(u)-43.)/7.)**2-((h-1203.)/8.)**2)*soft((-v-99.)/15.)
        delta=np.zeros_like(q)
        delta[:,2]=-.47*outer
        delta[:,0]=-.77*np.sign(u)*outer
        # The upper lid passes over, and just in front of, the lower
        # rim. Ease the turn where it meets the temple. Keep the inside
        # edges of both lids together and the lash roots on the skin.
        temple=soft((abs(u)-40.6)/2.5)*np.exp(-((abs(u)-43.)/5.)**2)
        temple*=soft((-v-116.)/5.)*np.exp(-((h-1203.4)/4.8)**2)
        delta[:,2]+=temple*(1.18*soft((h-1201.2)/2.5)-.29)
        delta[:,1]+=temple*.73*soft((h-1201.2)/2.5)
        reshape(o,.001*delta)


def _enamel(o):
    me=o.data
    old=hk._np_co(me)*1000
    groups=hk._components(me)
    new=old.copy()
    # Use the existing incisor cage for the front four teeth. Its paired
    # edge loops meet underneath subdivision, with a soft embrasure at the tip.
    mold=old[groups[24]]
    u,v,h=mold.T
    t=(u-1.04)/7.83
    t=np.clip(t,-.016,1.014)
    # Straighten the two proximal surfaces and relax the cutting edge.
    t[[9,10,11,23,29,34,39,48,51,52,53,54,55,61,62]] = [
        .026,.05,.022,-.026,-.022,.008,-.012,.016,-.013,-.021,-.018,-.024,.0,-.023,-.02]
    t[[6,7,8,12,13,14,15,16,19,20,21,31,36,59,60]] = [
        .97,.95,.91,1.024,1.021,1.008,1.018,.99,.966,.96,1.0,.993,1.018,.96,1.005]
    t[[17,41,44]] = (.921,.945,.936)
    front=v+133.24-.017*(u-4.46)**2
    along=np.clip((h-1144.38)/10.24,.0,1.)
    along=along*(1.-soft((.12-along)/.074))
    # The kit stores the last two interproximal vertices in a different
    # place on the lateral teeth. Match cage connectivity before reshaping.
    lateral=np.r_[0:43,61,43:46,62,46:61]
    fields=_field(me,'BOY_incisors')
    # Lateral incisors and the rounded faces of the new canines follow
    # a single arch. The free edges almost touch, leaving a small bevel.
    def arch(a):
        return -132.45+.0125*a*a+.00082*a**3
    for i in (24,32,23,31,22,30):
        s=1 if i<25 else -1
        index=(24-i)%8
        width=(7.73,6.27,5.15)[index]
        start=(0.,7.73,14.)[index]
        a=t*width+start+.07*(t-.5)*soft((along-.31)/.29)
        z=1143.19-.36*np.exp(-(a/8.)**2)+.0051*a*a+(.12 if s<0 else 0)+(.0,.08,.21)[index]
        z+=along*(10.75,10.82,10.48)[index]
        # The lateral pair is a little shorter. Round the outer ends,
        # retaining the centre incisors' existing biting plane.
        if index==1:
            z+=(.5+.075*s)*(1.-along)
        edge=soft((.51-along)/.43)
        z+=(.165+.55*edge)*(abs(t-.5)*2)**5+.08*np.sin(2.1*a+s)
        z+=.22*s*(t-.5)*edge
        # Round the distal corners into the shorter neighbouring teeth.
        # Keep the middle of the two central edges on the bite plane.
        if index==0:
            z+=edge*(.37*t**4+.11*(1.-t)**5)
        if index==1:
            z+=edge*(.15-.27*s*(t-.5)+.34*(2*t-1)**4)
        if index==2:
            z+=.73*(abs(t-.51)*2)**2
        y=arch(a)+front*(1.,.92,.87)[index]+.09*soft((1146.-z)/2.)
        y-=.17*soft((t-.71)/.29)*soft((1152.-z)/2.)
        y+=(.12*(2*t-1)**4-.13)*soft((1153.-z)/4.)
        # A small change of plane across each face catches the light in
        # a different place, without opening the contact with its neighbour.
        y+=soft((1152.-z)/5.)*(.16*(2*t-1)**2-.063)
        y+=(t-.5)*(.15*s,-.24*s,.22*s)[index]
        y+=soft((1147.-z)/2.)*(.0,.08,-.10)[index]
        # Keep a common plane of contact at each proximal surface.
        # Subdivision rounds the lips of the contact by a fraction of a mm.
        a=np.clip(a,start+.002,start+width-.002)
        cage=np.stack([s*a,y,z],1)
        new[groups[i]]=cage[lateral] if index else cage
        fields[groups[i],0]=(new[groups[i],2]-z.min())/np.ptp(z)
    for i in (21,29):
        ids=groups[i]
        new[ids,0]+=np.sign(new[ids,0])*.63
        new[ids,1]+=2.87
    # A little more breadth on the corresponding lower incisal edges.
    for i in (2,3,4,10,11,12):
        ids=groups[i]
        w=(old[ids,0]-old[ids,0].mean())
        new[ids,0]+=(.116 if i in (4,12) else .079)*w
    # The first premolar is already turning away down the side of the
    # arch. Give it and the canine a transverse plane. Follow the arc
    # between the lower incisors to keep the rounded neighbours distinct.
    def meet(i,j,x,y):
        axis=np.array([x,y,0.])
        axis/=np.linalg.norm(axis)
        a,b=groups[i],groups[j]
        forward=new[a]@axis
        back=new[b]@axis
        limit=(forward.max()+back.min())*.5
        new[a]-=np.maximum(0.,forward-limit+.002)[:,None]*axis
        new[b]+=np.maximum(0.,limit+.002-back)[:,None]*axis
    meet(12,4,1,0)
    for off,direction in ((0,1.),(8,-1.)):
        meet(4+off,3+off,direction,.19)
        meet(3+off,2+off,direction,.47)
        meet(2+off,5+off,direction,.94)
        meet(22+off,21+off,0.,1.)
        meet(21+off,20+off,0.,1.)
    gum=groups[0]
    x,y,z=new[gum].T
    fall=soft((-y-109.)/13.)*soft((z-1141.)/4.)
    new[gum,1]+=fall*np.maximum(0.,arch(abs(x))+1.92-y)
    reshape(o,(new-old)*.001)
    me.attributes['BOY_incisors'].data.foreach_set('vector',fields.ravel())
    me.attributes['BOY_dentin'].data.foreach_set('vector',np.asarray(new*.001,'f').ravel())
    g=Graph(me.materials[1])
    height,tint,_=g.xyz(g.attr('BOY_incisors'))
    milk=g.ramp(height,(0.,'DAD6CC'),(.14,'F5ECDD'),(.28,'F6ECDD'),(.62,'E7D2BF'),(.88,'C49A81'))
    enamel=g.mix(.70,g.old('Base Color'),milk)
    g.set('Base Color',g.mix(tint,enamel,(1.014,.975,.946),'MULTIPLY'))
    g.set('Roughness',g.mad(g.old('Roughness'),.62,.148))
    g.set('Coat Roughness',.23)
    g.set('Subsurface Weight',.46)
    g.set('Subsurface Scale',.00155)


def _field(me, name, prop='vector', n=3):
    a=me.attributes[name].data
    data=np.empty((len(a),n),'f')
    a.foreach_get(prop,data.ravel())
    return data


def _painted(name):
    im=bpy.data.images[name]
    w,h=im.size
    v=np.empty((h,w,4),'f')
    im.pixels.foreach_get(v.ravel())
    return im,v


def _store(im,v):
    im.pixels.foreach_set(sat(v).ravel())
    im.update()
    im.pack()


def _skin(body,summer):
    me=body.data
    im,v=_painted('BOY_sun and dust')
    h,w=v.shape[:2]
    # Preserve his pattern of sun freckles, with very little contrast.
    v[:,:,0] *= .48*soft((v[:,:,0]+.02)/.42)
    v[:,:,1] *= .64
    v[:,:,2] = 0.
    if summer:
        rng=np.random.default_rng(SEED+625)
        b=cloud(rng,18,h,w)
        m=cloud(rng,61,h,w)
        f=cloud(rng,245,h,w)
        y,x=np.mgrid[:h,:w].astype('f')*(160./w)-80
        u=x-37.+.68*b
        r=y+16.6+.073*u+.010*u*u+1.05*b+.51*m+.12*f
        # A worn thumbprint. The slight curve of the drag is common
        # to the fine striations, with separate interruptions on each.
        veil=.039*np.exp(-(u/14.)**2-(r/5.6)**2)*(.93+.56*m+.26*b)
        for k,(level,width,centre,reach,weight) in enumerate((
                (-4.3,.52,3.,5.2,.27),(-2.47,.66,-4.4,8.2,.25),
                (-.3,.76,1.,11.4,.31),(1.53,.62,5.6,7.4,.28),
                (3.6,.51,-1.,7.8,.21))):
            drift=np.roll(m,(13*k,42*k),axis=(0,1))
            d=r-level+.65*drift+.24*f
            stroke=np.exp(-((u-centre)/reach)**2-(d/width)**2)
            drag=np.roll(b,(42*k,91*k),axis=(0,1))
            veil+=weight*stroke*soft((.44+.69*drift+.57*f+.60*drag)/.81)
        from region_boy_skin import paint
        for i in range(19):
            dx=rng.uniform(-14.,14.)
            dy=-.073*dx-.010*dx**2+rng.normal(0.,3.3)
            radius=rng.uniform(.24,.40)*w/160.
            paint(veil,(117.+dx)*w/160.,(63.4+dy)*h/160.,radius,
                  rng.uniform(.19,.37),radius*.91)
        v[:,:,2]=veil*soft((64.-x)/14.)
    _store(im,v)
    x,y,z=_field(me,'BOY_complexion').T*1000
    frontal=soft((-y-58)/42)
    face=soft((z-1094)/43)*soft((1266-z)/29)
    def falloff(a,b,c,d):
        return np.exp(-((abs(x)-a)/c)**2-((z-b)/d)**2)*frontal
    eye=falloff(32,1203,18,10)
    mouth=falloff(0,1147,31,18)
    temple=face*soft((-y-19)/59)
    vertex_field(body,'BOY_portrait',np.stack([temple,mouth,eye],1))
    a=_field(me,'BOY_cartilage')
    me.attributes['BOY_cartilage'].data.foreach_set('vector',np.zeros_like(a).ravel())
    a=_field(me,'BOY_malar')
    a[:,0]*=.10
    a[:,1]*=.54
    a[:,2]*=.76
    me.attributes['BOY_malar'].data.foreach_set('vector',a.ravel())
    a=_field(me,'hk_mask1','color',4)
    a[:,1]*=1.-.39*face
    a[:,2]*=1.-.54*face
    me.attributes['hk_mask1'].data.foreach_set('color',a.ravel())

    g=Graph(me.materials[0])
    main,edge,orbit=g.xyz(g.attr('BOY_portrait'))
    # The base photographic map carries its own lash shadows and
    # vermilion. Retire those marks around the new canthus and lip line.
    corner=falloff(47.,1202.,9.6,6.5)*soft((abs(x)-39.)/5.)
    border=falloff(3.,1146.,20.,9.)
    # Reduce the hint of a painted brow beneath the hairs.
    feather=np.maximum(.79*corner+.16*eye,.77*border)
    feather=np.maximum(feather,.56*falloff(29.,1216.6,18.,5.2))
    # Feather dry vermilion across the material boundary. A common
    # marginal colour on both sides lets the lip catch a much softer edge.
    face_ids={i for f in me.polygons if f.material_index==0 for i in f.vertices}
    lip_ids={i for f in me.polygons if f.material_index==1 for i in f.vertices}
    transition=np.zeros_like(x)
    transition[list(face_ids & lip_ids)]=1.
    edges=np.empty((len(me.edges),2),'i')
    me.edges.foreach_get('vertices',edges.ravel())
    for weight in (.57,.23,.061):
        neighbours=edges[(transition[edges]>0.).any(axis=1)]
        np.maximum.at(transition,neighbours.ravel(),weight)
    warm=falloff(31.,1173.,18.,15.)+.61*falloff(5.,1176.,13.,8.)
    vertex_field(body,'BOY_bare',np.stack([sat(feather),transition,warm],1))
    tone=next(n for n in g.nt.nodes if n.label=='hk_tone')
    paint=tone.inputs['Color']
    clean,rim,apple=g.xyz(g.attr('BOY_bare'))
    g.put(paint,g.mix(clean,paint.links[0].from_socket,'E2B79F'))
    # Keep the skin scan, its pores and circulation. Blend a quiet, warm
    # base into the pale philtrum and the painted shadows below the eyes.
    base=g.old('Base Color')
    base=g.mix(g.mul(.108,main),base,'E2B097')
    base=g.mix(g.mul(.56,edge),base,'D39582')
    base=g.mix(g.mul(.14,orbit),base,'D0A18C')
    base=g.mix(g.mul(.91,rim),base,'D99C8E')
    base=g.mix(apple,base,(1.03,.80,.82),'MULTIPLY')
    # The scan already carries the warmth of the skin. Cool only the
    # tanned outer cheeks, jaw and throat, blending out above the collar.
    side=np.maximum(soft((abs(x)-21.)/25.),soft((y+95.)/25.))
    throat=soft((1120.-z)/23.)
    side=np.maximum(side*soft((1243.-z)/43.),throat)
    side*=soft((z-1019.)/42.)*soft((102.-abs(x))/22.)
    coat=me.attributes.new('BOY_fair','FLOAT','POINT')
    # Adding another point attribute below may move Blender's storage.
    # Keep just its name for the separate peach-fuzz material.
    coat_name=coat.name
    coat.data.foreach_set('value',np.asarray(side,'f'))
    tint=g.node('Attribute')
    tint.attribute_name=coat_name
    base=g.mix(tint.outputs['Fac'],base,(.86,1.,1.22),'MULTIPLY')
    # Soft shadow of the fine, overlapping brow hairs. Measure across
    # the arch in skin coordinates, so it follows the moving follicles.
    bx=abs(x)
    line=1217.85-.0093*(bx-29.)**2+.81*np.exp(-((bx-38.)/6.2)**2)
    breadth=3.45-1.14*soft((bx-24.)/26.)
    weight=soft((bx-7.)/8.)*soft((54.-bx)/17.)*frontal
    ear=soft((abs(x)-65.)/10.)*soft((32.-abs(y+42.))/16.)*soft((41.-abs(z-1186.))/13.)
    vertex_field(body,'BOY_arch',np.stack([(z-line)/breadth,weight,ear],1))
    level,bed,pinna=g.xyz(g.attr('BOY_arch'))
    base=g.mix(pinna,base,(.97,1.09,1.29),'MULTIPLY')
    nap=g.noise(g.attr('BOY_complexion'),930.,2.5,.58)
    edge=g.math('ABSOLUTE',g.add(level,g.mad(nap,.81,-.405)))
    bed=g.mul(bed,g.ramp(g.mul(edge,.54),(0.,1.),(.34,.76),(.74,.09),(.91,0.)))
    base=g.mix(bed,base,(.59,.81,1.05),'MULTIPLY')
    g.set('Base Color',base)
    # Peach fuzz inherits the complexion mask from its source points.
    # Leave the separate growth over the forearms at its original colour.
    fur=Graph(bpy.data.materials['BOY_peach fuzz'])
    down=fur.node('Attribute')
    down.attribute_name=coat_name
    fur.set('Base Color',fur.mix(down.outputs['Fac'],'D6A66D','D7C4B9'))
    light=next(n for n in fur.nt.nodes if n.type=='BSDF_TRANSLUCENT')
    fur.put(light.inputs['Color'],fur.mix(down.outputs['Fac'],'E8BD80','E6D5C7'))
    g.set('Roughness',g.mix(g.mul(.44,main),g.old('Roughness'),.55))
    g.set('Coat Weight',g.mul(g.old('Coat Weight'),g.mad(main,-.51,1.)))

    # Light passes through the thin edge of the lobule. Feather its
    # transmitted shadow onto the jaw without changing the ear's outline.
    lobe=soft((abs(x)-64.)/7.)*soft((21.-abs(y+46.))/10.)
    lobe*=soft((1176.-z)/10.)*soft((z-1151.)/7.)
    mask=me.attributes.new('BOY_lobule','FLOAT','POINT')
    mask.data.foreach_set('value',np.asarray(lobe,'f'))
    att=g.node('Attribute')
    att.attribute_name=mask.name
    material=g.p.outputs[0]
    outputs=[link.to_socket for link in material.links]
    scatter=g.node('MixShader')
    light=g.node('BsdfTransparent')
    g.put(light.inputs[0],(1.,.975,.938))
    g.put(scatter.inputs[0],g.mul(g.node('LightPath').outputs['Is Shadow Ray'],
                                  g.mul(att.outputs['Fac'],.87)))
    g.put(scatter.inputs[1],material)
    g.put(scatter.inputs[2],light.outputs[0])
    for out in outputs:
        g.put(out,scatter.outputs[0])

    lip=Graph(me.materials[1])
    # The wet inner edge meets dry vermilion, gradually losing colour
    # toward the skin rather than showing a rim of lipstick.
    loc=lip.attr('BOY_complexion')
    zz=lip.xyz(loc)[2]
    seam=lip.ramp(lip.mad(zz,40.,-45.30),(.05,0.),(.29,.52),(.492,1.),(.67,.60),(.9,0.))
    grain=lip.noise(loc,560.,3.)
    pink=lip.mix(lip.mad(grain,.75,.12),'C88D8B','DCA8A3')
    col=lip.mix(lip.mad(seam,.16,.02),pink,lip.old('Base Color'))
    # Fine striae follow the soft tissue towards the lip seam. Use the
    # same rest coordinates on both sides, even when the lips part.
    edge_lip=lip.xyz(lip.attr('BOY_bare'))[1]
    col=lip.mix(lip.mul(.72,edge_lip),col,'D99C8E')
    whorl=lip.noise(lip.vec('MULTIPLY',loc,(956.,144.,265.)),1.,2.7,.62)
    furrow=lip.ramp(whorl,(.185,.51),(.36,.82),(.48,.99),(.59,1.05),(.81,1.12))
    col=lip.mix(lip.mad(edge_lip,-.25,.38),col,furrow,'MULTIPLY')
    lip.set('Base Color',col)
    lip.set('Roughness',lip.mad(grain,.15,.55))
    lip.set('Specular IOR Level',lip.mad(edge_lip,.135,.223))
    lip.set('Coat Weight',lip.mul(lip.old('Coat Weight'),.053))
    lip.set('Coat Roughness',.4)
    lip.set('Subsurface Scale',lip.mad(edge_lip,.00033,.00141))


def _hair_shader(mat):
    return next(n for n in mat.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')


def _eyes(parts):
    im,v=_painted('BOY_iris fibres')
    n=v.shape[0]
    y,x=np.mgrid[:n,:n].astype('f')*(34./n)-17.
    d=np.hypot(x,y)
    # Dye the original radial fibres. Keep the limbus, collarette and
    # capillaries. The annulus is muted sage grey with a warm inner edge.
    iris=1.-soft((d-5.6)/.61)
    tone=v[:,:,:3].mean(2)
    shade=np.stack([1.15*tone,1.146*tone,.97*tone],2)
    shade[:,:,0]+=.048*np.exp(-((d-2.81)/.56)**2)
    # Lift the pale stromal fibres between pupil and limbal ring.
    # Keep the rim dark. Both the iris and catchlight turn with the eye.
    ring=soft((d-2.27)/.46)*soft((5.42-d)/.75)
    shade*= (1.27+.29*soft((d-3.4)/1.5)+.66*ring)[:,:,None]
    shade+=ring[:,:,None]*np.array([.026,.046,.043],dtype='f')
    v[:,:,:3]=v[:,:,:3]*.78*(1.-iris[:,:,None])+shade*iris[:,:,None]
    _store(im,v)
    eye=Graph(parts['eyes'].data.materials[0])
    eye.set('Specular IOR Level',.21)
    eye.set('Roughness',.53)
    cap=Graph(parts['eyes'].data.materials[1])
    cap.set('Coat Weight',.017)
    cap.set('Roughness',.074)
    cap.set('Specular IOR Level',.235)
    # A single small, soft catch in the convex outer film. Cut down the
    # supplementary specular lobes which used to read as double reflections.
    for n in list(cap.nt.nodes):
        if n.bl_idname=='ShaderNodeBsdfAnisotropic':
            cap.put(n.inputs['Roughness'],.069)
            cap.put(n.inputs['Color'],(.62,.605,.58))
    rim=Graph(parts['tearfilm'].data.materials[0])
    rim.set('Coat Weight',.13)
    rim.set('Roughness',.18)
    for n in rim.nt.nodes:
        if n.bl_idname=='ShaderNodeBsdfAnisotropic':
            rim.put(n.inputs['Color'],(.21,.19,.16))

    # Ease the medial raise in the sculpt. Surface-bound hair follows
    # the same skin through every expression on the existing action.
    body=parts['body'].data
    k=body.shape_keys.key_blocks['browInnerUp']
    co=np.empty((len(k.data),3),'f')
    k.data.foreach_get('co',co.ravel())
    co[:]=.5*(co+hk._np_co(body))
    k.data.foreach_set('co',co.ravel())
    b=parts['brows'].data
    rng=np.random.default_rng(SEED+290)
    b.remove_curves(indices=sorted(rng.choice(len(b.curves),len(b.curves)//3,replace=False).tolist()))
    h=_hair_shader(b.materials[0])
    h.inputs['Melanin'].default_value=.28
    h.inputs['Melanin Redness'].default_value=0.
    h.inputs['Tint'].default_value=(.263,.38,.985,1.)
    h.inputs['Random Color'].default_value=.205
    h.inputs['Roughness'].default_value=.46
    radii=_field(b,'radius','value',1).reshape(-1,4)
    p=np.empty((len(b.points),3),'f')
    b.points.foreach_get('position',p.ravel())
    a=p.reshape(-1,4,3)
    x,y,z=a[:,0].T*1000.
    t=np.linspace(0.,1.,4)[None,:]
    # Splayed inner hairs turn progressively out into the arch. Thin
    # the tails and vary the directions within the sweep.
    l=abs(x)
    arch=1.23*np.exp(-((l-32.)/11.)**2)-.66*np.exp(-((l-13.)/7.5)**2)
    arch-=1.36*soft((l-36.)/12.)
    curl=rng.normal(.0,1.58,(len(x),1))-.90*soft((l-32.)/8.)[:,None]
    curl+=.79*soft((25.-l)/12.)[:,None]
    tuft=rng.normal(0.,1.06,51)[np.clip(np.round(l/1.36).astype(int),0,50)]
    curl+=tuft[:,None]*soft((39.-l)/12.)[:,None]
    a[:,:,0]+=.00086*np.sign(x)[:,None]*rng.normal(size=(len(x),1))*t
    a[:,:,2]+=.001*(arch[:,None]+curl*t+.31*np.sin(t*np.pi))
    a[:,:,1]-=.0001*rng.normal(.25,1.,(len(x),1))*t
    b.points.foreach_set('position',p.ravel())
    line=1216.61+.8*np.exp(-((l-37)/9)**2)-.018*(l-29)**2
    # More down than guard hairs. The darker, stiffer ones catch
    # separately along the top of the arch and at the inner end.
    dark=rng.random(len(x))<(.15+.13*soft((30.-l)/11.))
    # Keep the brow fibre count constant. Fill in the inner half
    # with broader shafts, thinning progressively towards the tail.
    taper=rng.uniform(.48,1.23,len(x))+dark*.99
    radii*=(taper*(.6+.4*np.exp(-((z-line)/3.5)**2))*(1.-.12*soft((l-37)/18)))[:,None]
    b.attributes['radius'].data.foreach_set('value',radii.ravel())


# First and last control points are inside the scalp and at the free end.
# Short over the ear. The longer forelocks cross the brow on his right.
_sweep = [
    [(-40,-87,1267),(-58,-117,1282),(-84,-102,1259),(-70,-78,1230)],
    [(-28,-94,1274),(-45,-134,1299),(-82,-122,1268),(-73,-94,1231)],
    [(-16,-98,1277),(-38,-138,1293),(-73,-138,1264),(-68,-103,1235)],
    [(-5,-102,1278),(-32,-146,1292),(-65,-145,1260),(-58,-118,1237)],
    [(5,-103,1279),(-21,-155,1298),(-47,-151,1257),(-51,-126,1238)],
    [(13,-101,1281),(-3,-154,1298),(-41,-152,1267),(-43,-136,1243)],
    [(19,-98,1279),(10,-150,1293),(-27,-154,1265),(-35,-143,1247)],
    [(20,-106,1274),(12,-146,1282),(-12,-150,1264),(-26,-142,1253)]]
_bang = [
    [(-9,-92,1285),(-37,-126,1317),(-76,-129,1283),(-72,-93,1245)],
    [(-3,-91,1284),(-23,-149,1311),(-67,-146,1279),(-65,-112,1242)],
    [(10,-95,1285),(-7,-158,1318),(-53,-151,1272),(-56,-125,1241)],
    [(17,-94,1286),(8,-155,1311),(-33,-160,1277),(-52,-134,1246)],
    [(21,-90,1284),(20,-151,1301),(-17,-159,1263),(-41,-140,1246)],
    [(24,-88,1283),(29,-144,1301),(-8,-156,1262),(-26,-148,1251)]]
_part = [
    [(20,-103,1276),(32,-145,1288),(43,-133,1255),(55,-111,1245)],
    [(22,-98,1283),(43,-143,1297),(55,-136,1261),(63,-109,1238)],
    [(28,-91,1279),(49,-135,1295),(66,-118,1262),(67,-90,1234)],
    [(31,-81,1279),(64,-129,1294),(72,-109,1263),(72,-80,1233)],
    [(36,-68,1282),(67,-108,1290),(82,-85,1256),(71,-61,1222)]]
_temple = [
    [(45,-84,1263),(64,-112,1274),(76,-95,1243),(69,-73,1213)],
    [(48,-78,1265),(75,-101,1278),(83,-80,1249),(73,-59,1219)],
    [(48,-68,1272),(76,-90,1282),(85,-65,1254),(75,-43,1222)],
    [(49,-59,1270),(77,-78,1286),(87,-38,1248),(78,-25,1219)],
    [(49,-45,1275),(83,-55,1281),(80,-22,1245),(72,-12,1203)],
    [(51,-36,1274),(77,-35,1287),(81,-14,1230),(67,-2,1194)],
    [(51,-19,1272),(73,-15,1272),(81,-3,1221),(57,12,1186)]]
_rise = [
    [(-18,-42,1300),(-48,-53,1343),(-91,-59,1287),(-78,-58,1253)],
    [(1,-49,1303),(-40,-55,1350),(-82,-96,1295),(-80,-76,1254)],
    [(12,-56,1301),(-17,-65,1349),(-73,-120,1305),(-70,-108,1258)],
    [(16,-68,1297),(-4,-90,1346),(-60,-145,1300),(-65,-119,1256)],
    [(20,-78,1293),(6,-112,1344),(-40,-150,1301),(-52,-133,1255)],
    [(22,-89,1282),(12,-132,1330),(-22,-158,1290),(-47,-136,1252)]]
_ridge = [
    [(24,-86,1289),(37,-116,1324),(66,-138,1284),(71,-99,1250)],
    [(24,-74,1290),(43,-94,1332),(73,-104,1283),(78,-74,1246)],
    [(24,-57,1298),(54,-72,1342),(85,-78,1279),(81,-52,1237)],
    [(24,-29,1300),(59,-42,1336),(84,-50,1278),(79,-30,1244)],
    [(22,-6,1290),(62,-8,1324),(84,-19,1263),(74,-5,1232)]]
_crown = [
    [(11,-21,1304),(-28,-38,1356),(-77,-52,1304),(-81,-52,1263)],
    [(12,-11,1298),(-26,-11,1352),(-85,-23,1284),(-76,-18,1248)],
    [(8,3,1294),(-26,23,1332),(-83,1,1267),(-71,2,1213)],
    [(9,13,1287),(-18,43,1321),(-55,48,1252),(-44,36,1196)]]
_back = [
    [(43,-12,1278),(76,-9,1270),(79,-1,1209),(55,4,1171)],
    [(41,-4,1275),(68,21,1264),(69,11,1202),(47,12,1160)],
    [(31,10,1272),(56,44,1268),(51,39,1183),(33,22,1155)],
    [(25,18,1277),(47,55,1253),(42,47,1174),(22,21,1154)],
    [(6,24,1281),(13,67,1247),(11,55,1200),(3,27,1150)]]


def _layers(cage,seed):
    """Cut a bank of cubic guides into overlapping upper and lower locks.
    Alternate the roots along the old sweep. Each shortened lock is still
    a cubic, with its own first tangent coming out through the crop."""
    r=np.random.default_rng(seed)
    n=len(cage)
    root=cage[:,0]
    # Above the temple the part is a short notch. Crossing strands behind
    # it run in both directions, with a little of the same shift in the bend.
    scatter=soft((root[:,1]+96.)/26.)*soft((45.-abs(root[:,0]-20.))/30.)
    scatter*=soft((30.-root[:,1])/36.)
    lateral=r.uniform(-15,15,n)*scatter
    across=(r.random(n)<.24)*scatter
    lateral+=np.sign(root[:,0]-cage[:,2,0])*across*14.
    root[:,0]+=lateral
    cage[:,1,0]+=.52*lateral
    # Keep the high tufts on both sides at slightly different heights.
    high=cage[:,1,2]
    high-=.20*np.maximum(0.,high-1311)
    cage[:,2,2]-=.05*np.maximum(0.,cage[:,2,2]-1310)
    a,b,c,d=cage.transpose(1,0,2)
    def at(t):
        return a*(1-t)**3+3*b*t*(1-t)**2+3*c*t**2*(1-t)+d*t**3
    def tangent(t):
        return (b-a)*(1-t)**2+2*(c-b)*t*(1-t)+(d-c)*t*t
    grid=np.linspace(0,1,25)
    samples=np.stack([at(t) for t in grid],1)
    dist=np.linalg.norm(np.diff(samples,axis=1),axis=-1).cumsum(1)
    dist=np.column_stack((np.zeros(n),dist))
    total=dist[:,-1]
    # Less length above the ear. Ends at the nape run down behind it.
    short=soft((1242.-d[:,2])/32.)*soft((abs(d[:,0])-47.)/17.)
    length=r.uniform(80.,105.,n)-short*25.
    upper=r.random(n)<(.44-.20*short)
    def arc(amount):
        return np.array([np.interp(s,q,grid) for s,q in zip(amount,dist)])[:,None]
    lo=arc(np.where(upper,0.,total-length))
    hi=arc(np.where(upper,length,total))
    # Most of the upper tips bend into the next course. Several shorter
    # tufts break the line of the crown, each with its own lifted end.
    start=at(lo)
    end=at(hi)
    p=np.stack((start,start+tangent(lo)*(hi-lo),
                end-tangent(hi)*(hi-lo),end),1)
    tuft=(np.arange(n)%3==0)&(high>1311.)
    p[:,3,2]+=upper*np.where(tuft,r.uniform(4.,10.,n),-r.uniform(1.5,7.5,n))
    # Draw roots inside, allowing a flatter take-off from the head
    # than on the longer sweep.
    origin=np.array([0.,-47.,1226.])
    v=start-origin
    m=np.linalg.norm(v/np.array([66.,84.,77.]),axis=1)
    diff=v*(1./m[:,None]-1.)
    p[:,0]+=diff
    p[:,1]+=.21*diff
    p[:,1:3,2]+=6.6*soft((start[:,2:3]-1265.)/30.)
    return p


def _lock(r,bank,count,bulk,wind,points=False):
    # Separate large waves, narrower wisps within a wave and individual
    # tapered strands. Keep the random part of a wave shared across its width.
    bank=np.asarray(bank,float)
    f=(np.arange(count)+r.random(count))*(len(bank)-1)/count
    j=f.astype(int)
    jitter=r.normal(size=(count,4,3))*np.array([3.6,5.8,5.45,4.15])[None,:,None]*bulk*1.3
    if points:
        # A few comb teeth left their own small groups on the leading
        # edge. A broad base narrows to one point on each little lock.
        bank_index=np.arange(count)*len(bank)//count
        span=(np.arange(count)%5-2)*1.45
        cage=bank[bank_index]+.29*jitter
        cage[:,:,0]+=span[:,None]*np.array([1.6,1.2,.65,.21])
    else:
        cage=bank[j]+(f-j)[:,None,None]*(bank[j+1]-bank[j])
        cage=_layers(cage+jitter,SEED+count*31+int(bank[0,0,0]))
    family=np.repeat(np.arange(count),r.integers(15,31,count))
    n=len(family)
    stray=r.random(n)<.099
    wisp=family*4+r.integers(4,size=n)
    delta=r.normal(size=(4*count,4,3))[wisp]*np.array([2.9,2.4,2.75,1.8])[None,:,None]
    delta+=r.normal(size=(n,4,3))*np.array([3.7,2.46,1.7,1.45])[None,:,None]*(1.+1.57*stray)[:,None,None]
    if points:
        delta*=np.array([.75,.61,.52,.38])[None,:,None]
    a,b,c,d=(cage[family]+delta).transpose(1,0,2)[:,:,None]
    t=np.linspace(0,1,15)[None,:,None]*np.clip(r.normal(.952,.055,(n,1,1)),.77,1.04)
    p=a*(1.-t)**3+3*b*t*(1.-t)**2+3*c*t*t*(1.-t)+d*t**3
    phase=r.uniform(-np.pi,np.pi,(count,1,1))[family]
    swing=r.normal(size=(count,1,3))[family]*bulk
    p+=np.sin(t*8.76+phase)*swing*(.32+.73*t)
    p+=np.sin(t*9.1+phase+.4)*r.normal(size=(n,1,3))*(.24+stray[:,None,None])*t

    # Give the hair a soft collision envelope. Sink the start of every
    # guide a few mm, so that there are no hanging roots above the part.
    centre=np.array([0.,-47.,1226.])
    radii=np.array([73.6,94.,83.])
    vec=(p-centre)/radii
    m=np.linalg.norm(vec,axis=-1,keepdims=True)
    limit=soft((p[:,:,2:]-1169.)/57.)
    low=1.018-.123*(1-soft(t/.305))
    rise=(m+low+np.sqrt((m-low)**2+.00069))*.5
    rad=m+(rise-m)*limit
    rad-=np.maximum(0,rad-.912)*(1.-soft(t/.086))*limit
    p=centre+(p-centre)*rad/m
    # A lock is a fan at the root and a narrow point at its free end.
    avg=_guide_mean(p,family)
    normal=vec/radii
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    spread=avg-p
    depth=(spread*normal).sum(-1,keepdims=True)*normal
    p+=.46*depth*soft(t/.39)
    p+=(avg-p)*soft((t-.27)/.69)*(.73-.58*stray[:,None,None])
    fly=r.normal(size=(n,1,3))*stray[:,None,None]
    p+=fly*(1.-np.cos(3.92*t))*1.39*t
    p+=r.normal(size=p.shape)*(.06+.09*t)
    # Feather the ends near the ear into the short underlayer.
    taper=soft((p[:,:,1:2]+23.)/58.)
    p[:,:,0:1]*=1.-.052*taper
    rad=r.uniform(.65,1.31,n)*np.where(stray,.77,1.)
    shift=r.normal(.0,.058,count)[family]
    sail=(np.array(wind)+r.normal(0,1.1,(count,1,3))[family])*t**1.79
    return p,rad,shift,sail,family


def _guide_mean(w,family):
    # Average a strand's points with the other strands on the same guide.
    size=np.bincount(family)
    mean=np.stack([np.bincount(family,weights=q)/size
                   for q in w.reshape(len(w),-1).T],1)
    return mean[family].reshape(w.shape)


def _ash(mat,under=False):
    h=_hair_shader(mat)
    g=Graph(mat)
    strand=g.node('HairInfo').outputs
    # Natural bleaching from root to end. The short crop has
    # spent less time in the sun than the free ends of the forelocks.
    t=strand['Intercept']
    mel=g.mad(t,-.05,.47) if under else g.mad(t,g.mad(t,.325,-.545),.406)
    jitter=g.mad(strand['Random'],.108,-.054)
    if not under:
        locks=g.node('Attribute')
        locks.attribute_name='BOY_honey'
        jitter=g.add(jitter,g.mul(.68,locks.outputs['Fac']))
    # Violet cuts the yellow cast where light passes through the ends.
    sun=(.80,.85,1.)
    radial=.425
    if not under:
        # Newly cut ends on the fringe have less of the pale cast
        # than the older, exposed strands at the sides.
        tips=g.node('Attribute')
        tips.attribute_name='BOY_forelock'
        blush=tips.outputs['Fac']
        shade=g.ramp(locks.outputs['Fac'],(.085,0.),(.25,1.))
        sun=g.mix(shade,sun,(.70,.75,1.))
        sun=g.mix(blush,sun,(.95,.80,.85))
        mel=g.mad(blush,-.009,mel)
        radial=g.mad(blush,-.050,.425)
    g.put(h.inputs['Melanin'],g.math('MAXIMUM',.038,g.add(mel,jitter)))
    g.put(h.inputs['Melanin Redness'],.12)
    g.put(h.inputs['Random Color'],.16)
    g.put(h.inputs['Coat'],.032)
    g.put(h.inputs['Tint'],sun)
    g.put(h.inputs['IOR'],1.436)
    g.put(h.inputs['Radial Roughness'],g.mad(strand['Intercept'],.108,radial))
    g.put(h.inputs['Roughness'],g.mad(strand['Random'],.086,.246))


def _temple_ends(h):
    # The setting sun skims the ends of both layers just above the
    # visible ear. Feather the extra absorption in rest space (mm).
    p=np.empty((len(h.points),3),'f')
    h.points.foreach_get('position',p.ravel())
    x,y,z=(1000.*p).T
    height=z+.25*y-.062*(x-78.)-1206.1
    band=soft((7.75-abs(height-.40))/5.)*soft((x-62.)/7.)
    band*=soft((y+85.)/7.)*soft((-y-34.)/11.)
    band*=.45+.15*soft((-y-58.)/16.)+.245*soft((-y-48.)/13.)*soft((5.7-abs(height-.33))/4.9)
    # Catch the last few tips where the lower edge turns down in front of the ear.
    seam=soft((10.3-abs(y+69.7))/5.8)*soft((x-67.)/6.)
    tips=soft((7.7-abs(height+8.10))/5.55)
    band+=.74*(1.-band)*seam*tips
    h.attributes.new('BOY_temple','FLOAT','POINT').data.foreach_set('value',band.astype('f'))
    g=Graph(h.materials[0])
    hair=_hair_shader(g.m).outputs[0]
    attr=g.node('Attribute')
    attr.attribute_name='BOY_temple'
    # The sun catches the grazing reflection even at high melanin.
    # Give the cut ends a dull response so they hold colour in shadow.
    dye=g.node('MixShader')
    dye.label='Temple ends'
    for dest in [link.to_socket for link in hair.links]:
        g.put(dest,dye.outputs[0])
    g.put(dye.inputs[0],attr.outputs['Fac'])
    g.put(dye.inputs[1],hair)
    matt=g.node('BsdfDiffuse')
    g.put(matt.inputs['Color'],(.18,.119,.079,1.))
    g.put(matt.inputs['Roughness'],.67)
    g.put(dye.inputs[2],matt.outputs[0])

def _comb(parts):
    rng=np.random.default_rng(SEED+582)
    # Keep the short growth with its existing follicles and scalp attachment.
    # Shorten any strands dangling forward under the new part.
    under=parts['hair'].data
    p=np.empty((len(under.points),3),'f')
    under.points.foreach_get('position',p.ravel())
    q=p.reshape(len(under.curves),-1,3)*1000.
    root=q[:,:1].copy()
    x,y,z=root[:,0,:].T
    hem=soft((-y-49)/52)*soft((z-1173)/57)
    over=soft((y+85)/27)*soft((-y+2)/37)*soft((1247-z)/32)
    q=root+(q-root)*(1.-.44*hem-.54*over)[:,None,None]
    u=np.linspace(0,1,q.shape[1])[None,:,None]
    q[:,:,1:2]+=u**2*(6.3*over)[:,None,None]
    q[:,:,:1]+=u**1.4*(8*hem*np.tanh((x-21)/5.))[:,None,None]
    # The cropped underlayer lies close to the high crown.
    high=soft((z-1261.)/46.)*soft((47.-y)/28.)
    t=(root-np.array([0.,-47.,1226.]))
    t/=np.linalg.norm(t,axis=2,keepdims=True)
    q=root+(q-root)*(1.-.19*high)[:,None,None]
    q-=t*u**1.22*(3.4*high)[:,None,None]
    # Keep a darker underlayer under the loft at the back of the head.
    cushion=soft((y+85.)/51.)*np.maximum(soft((z-1212.)/35.),soft((y+10.)/22.))
    cushion*=soft((1285.-z)/35.)*soft((z-1155.)/32.)
    q+=t*soft(u/.75)*(7.4*cushion)[:,None,None]
    under.points.foreach_set('position',np.asarray(q*.001,'f').ravel())
    # Thin and lay back the down at the temples. The undercoat ends
    # should mingle with the longer locks as they cross over the ear.
    radii=_field(under,'radius','value',1).reshape(len(under.curves),-1)
    taper=soft((y+94.)/31.)*soft((-y+12.)/25.)*soft((1255.-z)/36.)
    radii*=1.-taper[:,None]*np.linspace(.13,.72,radii.shape[1])[None,:]
    under.attributes['radius'].data.foreach_set('value',radii.ravel())
    _ash(under.materials[0],True)
    # Replace only the combing. The bone binding, object and keyed breeze
    # stay in place, and the new points carry their own wind offsets.
    o=bpy.data.objects['BOY_Luca.windblown fringe']
    old=o.data
    groups=[
        (_sweep,109,1.04,(-4,-1,4)),(_bang,79,.89,(-5,-1,5)),
        (_part,107,1.,(-1,-1,4)),(_rise,125,1.06,(-3,-1,4)),
        (_ridge,113,1.08,(-2,1,3)),(_crown,106,1.07,(-3,1,4))]
    for s in (-1.,1.):
        groups.extend([(np.array(_temple)*[s,1,1],98,.93,(-2,2,2)),
                       (np.array(_back)*[s,1,1],73,.93,(-2,2,2))])
    # Small curved locks breaking the part and fringe. Bleached tips
    # catch light as the waves lift, then return close to skin.
    wisps=[
        [(14,-97,1280),(-8,-163,1313),(-82,-147,1270),(-62,-115,1231)],
        [(18,-100,1280),(8,-160,1308),(-58,-154,1262),(-47,-132,1235)],
        [(22,-97,1281),(22,-153,1309),(-35,-166,1262),(-30,-137,1239)],
        [(20,-97,1283),(29,-151,1303),(-13,-164,1269),(-22,-145,1244)],
        [(23,-97,1282),(39,-147,1296),(1,-155,1266),(-13,-139,1249)],
        [(25,-98,1281),(46,-143,1290),(23,-149,1260),(6,-141,1248)]]
    fold=[
        [(23,-94,1281),(40,-133,1310),(48,-153,1267),(58,-120,1232)],
        [(26,-92,1282),(42,-138,1321),(72,-139,1261),(66,-103,1225)],
        [(26,-84,1281),(56,-131,1317),(75,-106,1278),(77,-82,1229)],
        [(27,-61,1290),(64,-109,1312),(83,-92,1251),(80,-60,1227)]]
    peak=[
        [(26,-25,1292),(30,-58,1349),(-35,-121,1331),(-62,-133,1266)],
        [(29,-28,1290),(19,-52,1356),(-3,-136,1333),(-49,-140,1279)],
        [(28,-48,1293),(26,-91,1340),(9,-145,1317),(-41,-142,1272)],
        [(27,-58,1293),(37,-90,1334),(11,-137,1315),(-13,-149,1261)],
        [(22,-55,1293),(43,-91,1337),(19,-144,1300),(2,-139,1269)]]
    groups.extend([(wisps,39,.8,(-5,-2,5)),(fold,41,1.03,(-2,-1,4)),(peak,62,1.1,(-3,0,5))])
    banks=[_lock(rng,*args) for args in groups]
    paths,width,honey,sail=[np.concatenate(v) for v in zip(*[b[:4] for b in banks])]
    families=[b[4] for b in banks]
    # Reuse the first small groups on each temple as the tapered points
    # in front of the ear. Keep the same roots, pigment and wind.
    at_ear=[]
    for j,side in ((6,-1.),(8,1.)):
        lead=sum(map(len,families[:j]))
        which=families[j]
        at_ear.append((lead+np.where(which<17)[0],which[which<17],side))
    wispy_ids=families[10]
    long_fall=np.where(wispy_ids>=13)[0]+sum(map(len,families[:10]))
    del banks
    front=soft((-paths[:,:,1]+20.)/151.)
    left=soft((-paths[:,:,0]+22.)/65.)
    paths[:,:,0]*=1.-.041*front*left
    paths[:,:,1]+=3.8*front*left
    honey[-3110:]-=.062
    # Fine overlapping tendrils outside the dense mass, with a few
    # ends returning onto the brow. Bundle pigment follows each lock.
    tendrils=[
        [(-32,-111,1280),(-55,-141,1268),(-70,-130,1250),(-62,-118,1232)],
        [(-26,-114,1284),(-47,-149,1276),(-59,-144,1256),(-52,-133,1240)],
        [(-23,-117,1282),(-40,-156,1269),(-46,-149,1251),(-41,-135,1233)],
        [(-14,-120,1286),(-34,-158,1279),(-45,-154,1259),(-33,-144,1241)],
        [(-4,-120,1286),(-21,-161,1276),(-29,-155,1259),(-25,-145,1234)],
        [(3,-121,1288),(-9,-161,1279),(-18,-163,1258),(-15,-150,1240)],
        [(12,-119,1286),(7,-161,1277),(-14,-157,1251),(-4,-146,1244)]]
    wispy=[
        [(21,-96,1280),(26,-150,1317),(54,-162,1269),(45,-124,1242)],
        [(21,-90,1280),(37,-158,1314),(68,-144,1249),(66,-91,1237)],
        [(27,-86,1281),(38,-151,1320),(78,-135,1262),(74,-91,1225)],
        [(28,-79,1280),(55,-136,1317),(89,-117,1265),(69,-80,1227)],
        [(30,-68,1281),(59,-120,1317),(88,-87,1268),(77,-65,1223)]]
    backcomb=[
        [(35,-96,1273),(59,-133,1291),(89,-91,1259),(68,-74,1204)],
        [(48,-84,1261),(71,-122,1298),(91,-70,1240),(75,-52,1211)],
        [(49,-75,1262),(73,-109,1271),(93,-62,1250),(74,-15,1205)]]
    for bank,total,wind in ((tendrils,35,(-5,-2,4)),(wispy,34,(-3,0,4)),(backcomb,49,(-2,2,3))):
        w,r,c,air,which=_lock(rng,bank,total,.82,wind,bank is tendrils)
        families.append(which)
        # Gather the tips in families with the odd hair breaking free.
        average=_guide_mean(w,which)
        length=np.linspace(0,1,15)[None,:,None]
        w+=(average-w)*soft(length/.64)*rng.uniform(.38,.92,(len(r),1,1))
        w+=(1.-np.cos(length*5.1))*rng.normal(size=(len(r),1,3))*.29
        if bank is tendrils:
            # A few broken points sit out over the underlayer. The fibres
            # in a point fan out at its base, but the tips travel together.
            point=which//5
            w+=(_guide_mean(w,point)-w)*soft((length-.56)/.46)*.30
            r*=1.09
            c+=np.array([.03,-.041,.08,.004,.081,-.026,.025])[point]
        paths=np.concatenate([paths,w])
        width=np.concatenate([width,r*.98])
        honey=np.concatenate([honey,c+rng.uniform(-.12,.052,total)[which]])
        sail=np.concatenate([sail,air])
    # The hair bleaches most over the crown. Deeper, shorter growth
    # in the lee of the longer locks stays darker round both temples.
    temple=soft((abs(paths[:,-1,0])-37.)/32.)*soft((1273.-paths[:,-1,2])/46.)
    honey+=.024*temple
    # Fine hairs cross the part in both directions, some still growing
    # forward, others caught up into the wave. Let just the tips turn down.
    over=[
        [(17,-82,1292),(26,-126,1317),(10,-152,1284),(-5,-140,1252)],
        [(18,-84,1289),(11,-133,1318),(-13,-159,1271),(-23,-143,1248)],
        [(22,-95,1289),(17,-146,1303),(-10,-161,1266),(-34,-143,1241)],
        [(25,-97,1286),(12,-142,1306),(-28,-150,1269),(-43,-141,1233)]]
    fringe=[
        [(24,-100,1278),(7,-141,1290),(6,-151,1256),(29,-136,1247)],
        [(20,-105,1277),(27,-149,1289),(32,-149,1248),(49,-116,1232)],
        [(25,-92,1288),(18,-164,1304),(42,-164,1257),(64,-96,1235)],
        [(24,-90,1280),(26,-158,1307),(80,-136,1262),(75,-71,1232)]]
    crest=[
        [(24,-57,1293),(39,-83,1358),(24,-127,1316),(-48,-138,1260)],
        [(24,-34,1299),(42,-47,1364),(22,-119,1328),(-61,-115,1267)],
        [(22,-17,1296),(25,-18,1369),(-11,-103,1338),(-67,-87,1266)]]
    for bank,total,tint in ((over,24,-.035),(fringe,27,-.024),(crest,14,-.075)):
        w,r,c,air,which=_lock(rng,bank,total,.85,(-3,0,4))
        families.append(which)
        if bank is over:
            fall=np.r_[len(paths)+np.arange(len(r)),long_fall]
            which_fall=np.r_[which,24+wispy_ids[wispy_ids>=13]-13]
            pieces=np.r_[which//4,(38-wispy_ids[wispy_ids>=13])*6//26]
        # Keep the pale hairs that cross the notch close to the temples.
        tuck=soft((-w[:,:,1]-130.)/19.)*soft((w[:,:,2]-1246.)/29.)
        w[:,:,1]+=tuck*(4. if bank is over else 10.)
        paths=np.concatenate([paths,w])
        width=np.concatenate([width,r*.84])
        honey=np.concatenate([honey,c+tint])
        sail=np.concatenate([sail,air])
    # A loose curl following the ear. Fine tips lie obliquely across
    # the temple and disappear in the hair behind the pinna.
    fringe_side=[
        [(32,-101,1264),(58,-143,1287),(89,-84,1248),(69,-72,1197)],
        [(30,-89,1277),(65,-138,1299),(88,-110,1247),(68,-88,1213)],
        [(31,-94,1272),(59,-142,1291),(90,-107,1242),(75,-44,1215)],
        [(38,-87,1285),(69,-131,1306),(96,-100,1264),(80,-34,1221)],
        [(39,-73,1280),(70,-130,1308),(94,-91,1260),(75,-22,1213)],
        [(49,-63,1281),(76,-104,1308),(94,-64,1246),(70,-12,1190)]]
    for side in (1.,-1.):
        w,r,c,air,which=_lock(rng,np.array(fringe_side)*[side,1.,1.],28,.85,(-2,1,3))
        families.append(which)
        mean=_guide_mean(w,which)
        length=np.linspace(0,1,15)[None,:,None]
        w+=(mean-w)*soft(length/.71)*rng.uniform(.47,.84,(len(r),1,1))
        # Some ends slip forward, others tuck back behind a higher lock.
        sweep=np.random.default_rng(SEED+int(side)).normal(0.,1.,(28,1))[which]
        w[:,:,1]+=sweep*(13.*length[:,:,0]**2)
        w[:,:,2]-=sweep*(4.6*length[:,:,0]**2)
        paths=np.concatenate([paths,w])
        width=np.concatenate([width,r*.96])
        honey=np.concatenate([honey,c+rng.uniform(-.145,.169,28)[which]])
        sail=np.concatenate([sail,air])
    n=len(width)
    # Ease the comb around the pinna, with irregular soft points where
    # the short hairs emerge under the larger waves.
    cut=soft((abs(paths[:,:,0])-61)/11)*soft((paths[:,:,1]+88.)/22.)*soft((-paths[:,:,1]+8)/30.)
    cut*=soft((1248.-paths[:,:,2])/29.)
    paths[:,:,1]+=cut*6.6
    paths[:,:,2]-=cut*(3.1+rng.normal(0,4.25,(n,1)))
    paths[:,:,0]*=1.-.025*cut
    # Sunlit and shaded locks ripple across one another toward the part.
    a,b,c=paths.transpose(2,0,1)
    top=soft((-b-49)/63)*soft((c-1224.)/38.)
    top*=soft(np.linspace(0,1,15)/.42)[None,:]
    paths[:,:,2]+=top*(.52*np.cos((a+1.7*b)/9.4)+.53*np.sin((a-.68*b)/12.6))
    paths[:,:,1]+=top*(.49*np.cos((a-1.16*b)/8.2))
    # Comb away from the part in a shallow S over each temple. Vary
    # the sweep by lock so the sun picks up the turn in different places.
    x,y,z=paths.transpose(2,0,1)
    travel=soft(np.linspace(0.,1.,15)/.6)[None,:]
    edge=soft((abs(x)-21.)/37.)*soft((-y+17.)/49.)*soft((1308.-z)/43.)*travel
    angle=(z-1249.)/11.1+(y+85.)/25.2
    turn=edge*(4.7+.9*np.cos(angle)+.59*np.cos(.23*y+.14*z))
    paths[:,:,1]+=turn
    paths[:,:,0]+=np.sign(x)*(.29*turn-.71*edge*np.sin(angle))
    paths[:,:,2]+=edge*(1.42*np.sin(.176*y+.055*z)+.17*turn)
    # The short hairs behind the curve of the ear keep their colour.
    honey+=.031*edge[:,-1]
    # Leave a few longer hairs caught between adjacent locks. They
    # separate as the overlying short ends lift, especially at the ear.
    mist=rng.random(n)<.034
    tips=travel*soft(np.linspace(0,1,15)/.84)[None,:]*mist[:,None]
    paths[:,:,0]+=np.sign(x)*tips*(rng.normal(3.6,2.8,(n,1)))
    paths[:,:,1]-=tips*rng.normal(3.2,5.4,(n,1))
    paths[:,:,2]+=tips*rng.normal(-.4,6.1,(n,1))
    width*=np.where(mist,.74,.89)
    # Use a few less pigmented shafts to carry the line of the longer sweep.
    honey-=.051*soft((-paths[:,-1,0]+18.)/78.)*soft((-paths[:,-1,1]-32.)/88.)
    honey-=honey.mean()
    # Register the cut layers to the existing follicles, including the
    # receding hairline above the temples. Let the buried ends emerge
    # gradually, instead of exposing a vertical wall along the part.
    from mathutils.kdtree import KDTree
    follicles=KDTree(len(root))
    for j,r in enumerate(root[:,0]):
        follicles.insert(r,j)
    follicles.balance()
    heel=paths[:,0]
    anchor=np.array([follicles.find(p)[0] for p in heel])
    inward=np.array([0.,-47.,1226.])-anchor
    anchor+=inward*(1.25/np.linalg.norm(inward,axis=1))[:,None]
    along=np.linspace(0.,1.,paths.shape[1])[None,:,None]
    paths+=(anchor-heel)[:,None,:]*(1.-soft(along/.44))
    # Leave the wave high over the part, with a short, raised crest.
    x,y,z=paths.transpose(2,0,1)
    ridge=soft((z-1281.)/29.)*soft((-y+5.)/30.)*soft((y+151.)/31.)
    peak=np.exp(-((x-19.+.18*(y+76.))/11.)**2-((y+82.)/28.)**2)
    paths[:,:,2]+=ridge*2.4*peak*soft(along[:,:,0]/.50)
    # With the comb running across the part, the high points break up
    # in separate waves. Shorter banks lie down between the lifted ones.
    tuft=soft((z-1288.)/25.)*soft((y+153.)/25.)*soft(along[:,:,0]/.34)
    wave=np.cos((x-.37*(y+72.)-18.)*.208)
    tuft*=wave*(.7+.3*np.sin((y+92.)*.079))
    paths[:,:,2]+=5.5*tuft
    paths[:,:,0]+=2.4*tuft
    # The upper course ends at irregular distances above the forehead.
    # Let hanging locks split to either side of a few lower points.
    q=x-.47*(z-1243.)
    free=soft((1276.-z)/34.)*soft((-y-92.)/38.)*soft((12.-x)/24.)
    free*=soft(along[:,:,0]/.73)
    for mid,wid,offset in [(-59.,5.,-1.8),(-48.,6.,2.4),(-37.,4.,-1.6),
                            (-28.,5.,2.9),(-17.,4.,-2.1),(-8.,5.,1.2)]:
        d=(q-mid)/wid
        wave=free*np.exp(-d*d)
        paths[:,:,2]+=offset*wave
        paths[:,:,0]+=.53*offset*d*wave
        paths[:,:,1]+=offset*.52*wave
    # Bring six wisps down over the forehead, leaving small wedges of
    # bare skin. Gather their ends a little without bending the roots.
    free=soft((1297.-z)/35.)*soft((-y-92.)/38.)*soft(along[:,:,0]/.62)
    paths[:,:,2]-=free*6.5*soft((x+27.)/30.)*soft((58.-x)/23.)
    for mid,tip in ((-56.,7.),(-41.,9.),(-27.,7.5),(-12.,9.),(4.,8.),(20.,8.5)):
        distance=q[:,-1:]-mid
        pull=free*np.exp(-(distance/6.4)**2)
        paths[:,:,2]-=tip*pull*(1.-.76*soft((x+32.)/31.))
        paths[:,:,0]-=.44*distance*pull
    # The ends turn back towards the layer below as they reach the ear.
    turn=soft((abs(x)-78.)/12.)*soft((z-1226.)/29.)*soft((y+94.)/35.)
    paths[:,:,0]-=np.sign(x)*5.2*turn*along[:,:,0]
    # Tuck the outermost layer over the ear. A few individual fibres
    # can still lift off the silhouette without a whole lock coming free.
    arc_radius=np.sqrt((x/73.6)**2+((y+47.)/94.)**2+((z-1226.)/83.)**2)
    tuck=soft((abs(x)-39.)/27.)*soft((y+66.)/32.)*soft((z-1258.)/29.)
    tuck*=soft(along[:,:,0]/.55)*(1.-.76*mist[:,None])
    drawn=tuck*np.maximum(0.,arc_radius-1.40)
    paths[:,:,0]-=np.sign(x)*46.*drawn
    paths[:,:,2]-=42.*drawn
    # The long layers stand out from the short crop around the sides
    # and nape. A lock lifts together so its fine ends still read as one.
    v=paths-np.array([0.,-47.,1226.])
    v/=np.linalg.norm(v,axis=2,keepdims=True)
    sidewall=np.maximum(soft((abs(x)-40.)/30.)*soft((y+100.)/35.),soft((y-5.)/30.))
    lift=np.concatenate([rng.normal(size=i[-1]+1)[i] for i in families]).clip(-1.5,1.5)
    depth=sidewall*(13.2+4.7*lift[:,None])*soft(along[:,:,0]/.33)
    depth*=1.-.69*soft((1223.-z)/56.)
    paths+=v*depth[:,:,None]
    # Split the short course over the part into six strokes that turn
    # back towards the forehead. Fan at their roots, fine at the ends.
    tips=np.array([[35.,-136.,1248.],[20.,-141.,1243.],[9.,-143.,1248.],
                   [-4.,-145.,1240.],[-20.,-141.,1246.],[-35.,-135.,1237.]])
    tuft=tips[pieces]+rng.normal(size=(50,3))[which_fall]*[1.15,.72,1.7]
    tuft+=rng.normal(size=tuft.shape)*[1.0,.85,1.85]
    centre=(paths[fall,5]+tuft)*.5+np.array([-.5,-12.,.4])
    t=sat((along-.34)/.66)
    fall_arc=(1.-t)**2*paths[fall,5:6]+2*t*(1.-t)*centre[:,None]+t*t*tuft[:,None]
    paths[fall]+=(fall_arc-paths[fall])*soft((t-.03)/.63)
    width[fall]*=1.64
    honey[fall]+=.131
    # Let neighbouring locks sweep into the same few points, as if he
    # had pushed the hair aside with damp fingers. Keep finer strays free.
    edge=np.array([[-52.,-129.,1236.],[-38.,-141.,1234.],[-26.,-145.,1243.],
                   [-10.,-147.,1236.],[8.,-148.,1241.],[21.,-145.,1237.],
                   [40.,-137.,1241.]])
    loose=np.random.default_rng(SEED+572)
    section=np.concatenate([loose.normal(size=(i[-1]+1,3))[i] for i in families])
    drift=section[:,0]*1.7
    tufts=np.searchsorted([-44.,-32.,-18.,-1.,15.,34.],x[:,-1]+drift)
    rake=soft((55.-abs(x[:,-1]))/14.)*soft((-y[:,-1]-109.)/19.)
    rake*=soft((1269.-z[:,-1])/15.)*loose.uniform(.68,1.,n)
    rake*=.37+.63*soft((x[:,-1]+50.)/24.)
    rake*=1.-.91*mist
    fan=edge[tufts]+section*[1.29,.92,2.72]
    fan+=loose.normal(size=(n,3))*[.9,.66,1.36]
    t=soft((along-.41)/.6)*rake[:,None,None]
    shift=fan-paths[:,-1]
    paths+=t*shift[:,None,:]
    # The fringe takes a shallow bow outwards before each wisp turns
    # back in, slightly to one side of its own root.
    sweep=t*(1.-t)
    paths[:,:,0]+=sweep[:,:,0]*np.array([-4.,8.,-6.,4.,-17.,-8.,-13.])[tufts,None]
    paths[:,:,1]-=sweep[:,:,0]*13.
    # On the sparse side of the part, a few stronger, less bleached
    # lengths support the finer strands as they curl across the brow.
    fore=rake*soft((x[:,-1]+5.)/13.)
    honey+=rake*(.015+.064*section[:,2])+.095*fore
    width*=1.+.11*fore
    # Accent the lift of the shorter course of hair at the crown.
    crest=soft((z-1279.)/30.)*soft((y+148.)/32.)*soft((11.-y)/38.)
    crest*=soft(along[:,:,0]/.39)
    wave=(x-.37*(y+72.)-18.)*.208
    paths[:,:,0]-=crest*(2.5*np.sin(wave)+.84*section[:,1:2])
    paths[:,:,2]+=crest*(2.74*np.cos(wave)-1.9+section[:,2:3]*1.6)
    honey+=crest.max(axis=1)*(.013+.045*section[:,1])
    # Two tapered curls and a shorter wisp, bending in towards the
    # cheekbone. Keep the tips forward of the rim of the pinna.
    for ix,clump,side in at_ear:
        curl=np.array([[68.,-69.,1186.],[69.,-75.,1192.],[70.,-66.,1194.]])
        point=curl[clump//6]+rng.normal(size=(17,3))[clump]*[.87,1.65,3.2]
        point+=rng.normal(size=point.shape)*[1.2,1.65,2.35]
        point[:,0]*=side
        start=paths[ix,7]
        bend=(start+point)*.5+np.array([4.6*side,-4.3,0.])
        t=soft((along-.37)/.63)
        arc=(1.-t)**2*start[:,None]+2*t*(1.-t)*bend[:,None]+t*t*point[:,None]
        paths[ix]+=(arc-paths[ix])*soft((along-.41)/.35)
        sail[ix]*=.46
        honey[ix]+=.16
        width[ix]*=1.18
    # Tuck the short inner curls behind the longer side layer.
    temple=soft((abs(x)-65.)/22.)*soft((-y-54.)/20.)*soft((y+102.)/22.)
    temple*=soft((1241.-z)/31.)*soft(along[:,:,0]/.72)
    paths[:,:,0]-=np.sign(x)*temple*(7.7+.69*lift[:,None])
    paths[:,:,1]-=temple*(1.6+1.3*lift[:,None])
    # Between the short side growth and the ear, vary both the length
    # and roll of each lock. The lower ones curl under the pale top layer,
    # forward of the cartilage. Let a few quite fine ends cross them.
    cuts=np.random.default_rng(SEED+467)
    order=np.concatenate([cuts.random(i[-1]+1)[i] for i in families])
    low=soft((abs(x[:,-1])-70.)/11.)*soft((1240.-z[:,-1])/22.)
    low*=soft((y[:,-1]+101.)/18.)*soft((-y[:,-1]-36.)/25.)
    rows=low*soft((order-.17)/.65)
    fold=soft((along[:,:,0]-.45)/.51)*rows[:,None]
    paths[:,:,0]-=np.sign(x)*fold*(15.8+lift[:,None]*3.2)
    paths[:,:,1]-=fold*(5.8+lift[:,None]*3.1)
    paths[:,:,2]-=fold*(12.6+lift[:,None]*8.2)
    honey+=low*(.042+.137*order)
    # Layer fine ends against the upper rim, leaving gaps between them.
    upper=soft((abs(x[:,-1])-78.)/10.)*soft((1235.-z[:,-1])/23.)
    upper*=soft((y[:,-1]+78.)/19.)*soft((-y[:,-1]-14.)/21.)
    drift=(upper*(order-.5))[:,None]*soft((along[:,:,0]-.57)/.43)
    paths[:,:,1]+=14.*drift
    paths[:,:,2]+=12.*drift
    honey+=.052*upper
    # Turn back into the head as the overhanging tips approach the
    # top of the ear. Keep the undercut close under this overhang.
    hook=soft((1248.-z)/36.)*soft((y+94.)/18.)*soft((-y-27.)/27.)
    hook*=soft((abs(x)-64.)/14.)*soft((along[:,:,0]-.35)/.55)
    paths[:,:,0]-=np.sign(x)*hook*(np.maximum(0.,abs(x)-70.)*.70+1.4*lift[:,None])
    paths[:,:,1]+=hook*(5.+4.5*lift[:,None])
    paths[:,:,2]+=hook*(2.8+4.7*lift[:,None])
    # A finer leading edge running into the tapered sideburn.
    lower=soft((abs(x)-58.)/12.)*soft((-y-58.)/12.)*soft((y+90.)/12.)
    lower*=soft((1243.-z)/30.)*soft((along[:,:,0]-.24)/.62)
    paths[:,:,0]-=np.sign(x)*lower*np.maximum(0.,abs(x)-67.)*.56
    paths[:,:,1]+=lower*(.82+order[:,None]*3.3)
    width*=1.-.17*lower[:,-1]
    # Short lengths between the sideburn and pinna, resting along
    # the temple. The closest ones are combed nearly straight down.
    trim=np.where((low>.53)&(order>.45)&(y[:,-1]<-47.))[0]
    point=np.array([73.,-65.5,1197.])+section[trim]*[1.84,1.65,4.4]
    point+=cuts.normal(size=point.shape)*[1.07,1.32,2.17]
    point[:,0]*=np.sign(x[trim,-1])
    j=paths[trim,7]
    via=point*.6+j*.4
    via[:,0]+=.97*np.sign(j[:,0])
    via[:,1]-=2.83
    t=sat((along-.5)*2.)
    curve=j[:,None]*(1.-t)**2+2.*(1.-t)*t*via[:,None]+point[:,None]*t*t
    paths[trim]+=(curve-paths[trim])*soft(t/.62)
    sail[trim]*=.51
    honey[trim]+=.101
    # Carry the back of the wave out behind each ear. The finer hair
    # growing below it is left unbleached at the tips.
    rear=soft((abs(x)-67.)/18.)*soft((y+34.)/24.)*soft((29.-y)/22.)
    rear*=soft((z-1166.)/37.)*soft((1281.-z)/44.)*soft(along[:,:,0]/.49)
    rear*=soft((108.-abs(x))/20.)
    paths[:,:,0]+=np.sign(x)*rear*(7.5+1.4*lift[:,None])
    paths[:,:,1]-=rear*2.8
    paths[:,:,2]-=rear*2.8
    honey+=.077*lower.max(1)
    # Carry the finer inner layer down the nape behind the ears.
    nape=soft((abs(x)-52.)/22.)*soft((y+19.)/17.)*soft((42.-y)/28.)
    nape*=soft((1235.-z)/39.)*soft((along[:,:,0]-.19)/.51)
    paths[:,:,2]-=nape*(6.4+3.2*lift[:,None])
    paths[:,:,0]+=np.sign(x)*nape*(2.5-1.5*lift[:,None]-5.*soft((abs(x)-84.)/16.))
    # Bleached ends on the long overlying wave, above the darker crop.
    honey-=.026*soft((z[:,-1]-1212.)/22.)*soft((-y[:,-1]-27.)/54.)
    # The tip of an isolated flyaway can turn under the short hair.
    # Keep even these strands clear of the brow throughout the breeze.
    fringe=soft((56.-abs(x))/10.)*soft((-y-101.)/14.)
    paths[:,:,2]+=fringe*np.maximum(0.,1226.-z)
    # Trim over a curved margin without flattening the tips. Keep a
    # little extra length in small clusters above the outer rim.
    radius=35.8-soft((abs(x)-88.)/6.)*(2.3+1.4*lift[:,None])
    clearance=np.hypot((y+42.)/25.5,(z-1183.)/radius)
    inside=(abs(x)>67.)&(y>-63.)&(clearance<1.)&(along[:,:,0]>.28)
    clip=np.where(inside.any(1))[0]
    first=inside[clip].argmax(1)
    # A few locks emerge immediately over the ear. Give them extra
    # room to move when the breeze is blowing toward the skin.
    end=first-.27-1.6*soft((8.-first)/4.)-rng.uniform(0.,.71,len(clip))
    sample=end[:,None]*along[:,:,0]
    idx=sample.astype(int)
    a=paths[clip[:,None],idx]
    paths[clip]=a+(sample-idx)[:,:,None]*(paths[clip[:,None],idx+1]-a)
    shade=soft((1223.-z[:,-1])/24.)*soft((-y[:,-1]-49.)/21.)
    honey+=.115*shade+.097*shade*soft((abs(x[:,-1])-48.)/15.)
    # Lay the first few millimetres down against the scalp. Match the
    # tangent part-way along each lock for a continuous bend at take-off.
    u=np.linspace(0.,1.,7)[None,:,None]
    base=paths[:,6:7]-paths[:,:1]
    tangent=3.*(paths[:,7:8]-paths[:,5:6])
    normal=-inward/np.linalg.norm(inward,axis=1,keepdims=True)
    arc=paths[:,:1]+base*u+(base-tangent)*u**2*(1.-u)
    arc+=normal[:,None,:]*19.*u*(1.-u)**2
    paths[:,1:6]+=(arc[:,1:6]-paths[:,1:6])*(1.-u[:,1:6]**2)
    # Let the fibre turn through an arc where two layers overlap.
    # Relax the sharper bends, keeping every follicle and free tip.
    # The shorter crown locks spring up after combing.
    top=soft((z-1285.)/34.)*soft(along[:,:,0]/.34)
    paths[:,:,2]+=top*(1.68+.97*lift[:,None])
    for _ in range(4):
        tangent=np.diff(paths,axis=1)
        unit=tangent/np.maximum(.05,np.linalg.norm(tangent,axis=2,keepdims=True))
        bend=1.-np.sum(unit[:,1:]*unit[:,:-1],axis=2)
        blend=.065+.163*top[:,1:-1]+.157*soft((bend-.067)/.27)
        paths[:,1:-1]+=blend[:,:,None]*(tangent[:,1:]-tangent[:,:-1])
    # Room for the fine ends to lift and settle against the temple.
    close=soft((1225.-z)/25.)*soft((-y-54.)/8.)*soft((y+86.)/17.)
    close*=soft((abs(x)-61.)/5.)*soft((along[:,:,0]-.52)/.36)
    paths[:,:,0]+=np.sign(x)*close*np.maximum(0.,69.-abs(x))
    # Narrow ribbons of darker blond survive between the light tips.
    bleach=np.concatenate([cuts.random(i[-1]+1)[i] for i in families])
    honey+=.188*bleach**5-.028
    honey-=.034*soft((z[:,-1]-1213.)/26.)*soft((abs(x[:,-1])-54.)/28.)
    honey-=.023*soft((-y[:,-1]-82.)/43.)*soft((52.-abs(x[:,-1]))/20.)
    # Most shadow comes from the overlying layers, not extra pigment.
    honey-=.63*np.maximum(0.,honey-.125)
    # Sun-bleached strokes around the turn of each temple. Take some
    # of the pigment out of the darker wisps above the ear as well.
    layer=soft((abs(x[:,-1])-58.)/13.)*soft((-y[:,-1]-49.)/21.)
    layer*=soft((y[:,-1]+113.)/21.)
    honey-=layer*(.040+.065*soft((1229.-z[:,-1])/25.))
    h=bpy.data.hair_curves.new('BOY_soft locks')
    h.add_curves([15]*n)
    h.points.foreach_set('position',np.asarray(.001*paths,'f').ravel())
    taper=1.49+1.10*rake+1.21*nape.max(1)+1.68*fore
    radius=width[:,None]*(.000049-.000044*np.linspace(0,1,15)**taper[:,None])
    h.points.foreach_set('radius',radius.astype('f').ravel())
    h.attributes.new('BOY_honey','FLOAT','CURVE').data.foreach_set('value',honey.astype('f'))
    forelock=soft((-y[:,-1]-65.)/45.)*soft((27.-x[:,-1])/46.)
    h.attributes.new('BOY_forelock','FLOAT','CURVE').data.foreach_set('value',forelock.astype('f'))
    h.attributes.new('BOY_flutter','FLOAT_VECTOR','POINT').data.foreach_set('vector',np.asarray(.001*sail,'f').ravel())
    h.materials.append(old.materials[0])
    _ash(h.materials[0])
    _temple_ends(under)
    _temple_ends(h)
    o.data=h
    old_name=old.name
    if old.users==0:
        bpy.data.hair_curves.remove(old)
        h.name=old_name
    print('BOY brushed locks',n,'strands over',len(under.curves),'short underneath')


def _hand_field(arm,body):
    # Coordinates along the palm, across toward the thumb, and out through
    # the palm. The patches wrap round the metacarpal onto the thumb side.
    rig=hk._rig(arm)
    p=hk._np_co(body.data)
    normal=np.zeros_like(p,'f')
    body.data.vertices.foreach_get('normal',normal.ravel())
    value=np.zeros(len(p))
    depth=np.ones(len(p))
    rubbed=np.zeros(len(p))
    grain=p.copy()
    for side in ('L','R'):
        hand=rig.hand[side]
        basis=np.stack([hand['f0'],hand['a0'],hand['pn0']]).T
        u,v,d=((p-np.array(hand['W0']))@basis*1000.).T
        back=soft((.64-normal@hand['pn0'])/1.18)
        # Skin stretches lengthwise at the bend. Increase the resolution
        # of the broken earth there, without changing the skin coordinates
        # or making the soil swim when the hand turns.
        bend=np.exp(-((u-2.)/25.)**2)*soft((82.-np.hypot(d,v))/38.)
        grain+=.00052*(u*bend)[:,None]*np.array(hand['f0'])
        depth*=1.-.38*bend
        # Loose clods have worn off the flexing digits. Only the thin
        # layer below remains there, even where the pigment is dark.
        depth*=1.-.62*soft((u-53.)/25.)*soft((128.-np.hypot(d,v))/75.)
        def patch(a,b,c,i,j,k):
            return np.exp(-((u-a)/i)**2-((v-b)/j)**2-((d-c)/k)**2)
        wrist=patch(-4,2,-5,27,33,22)
        metacarpal=patch(38,0,-6,38,37,22)
        edge=patch(17,22,6,35,21,22)
        thumb=patch(37,36,20,21,18,19)
        pinky=patch(42,-24,0,28,18,19)
        index=patch(87,20,7,18,9,11)
        # Flexing the heel of the thumb wears the clay down to a stain.
        # Rest coordinates keep worn places fixed when the palms turn over.
        wear=sat(.86*patch(25,25,13,34,27,30)+.47*thumb+.23*bend)
        wear+=.66*patch(39,32,22,15,23,17)+.26*patch(-6,-5,-11,17,16,15)
        rubbed+=wear
        depth*=1.-.58*sat(wear)
        if side=='L':
            mud=(.74*wrist+.802*metacarpal+.16*pinky)*(.515+.485*back)
            mud+=.484*edge+.594*thumb+.67*index*(.31+.69*back)
            mud+=.38*patch(-36,9,4,13,15,16)
            mud+=.24*patch(-47,17,5,9,11,9)
            mud=sat(mud)*.818
            mud*=1.-.51*patch(15,20,-4,10,12,10)
            mud*=1.-.46*patch(37,22,18,8,12,14)
            mud*=1.-.57*patch(6,10,14,15,11,12)
            mud*=1.-.53*patch(49,12,-7,18,13,9)
            mud+=.31*patch(66,-4,2,22,32,19)*back
            mud*=1.-.55*patch(7,-3,-13,8,23,10)
            mud*=1.-.31*patch(28,24,1,9,9,13)
            mud+=.052*patch(29,35,20,24,16,13)
            mud*=1.-.23*patch(36,42,22,9,9,8)
        else:
            mud=.34*edge+.42*thumb+.31*pinky+.61*patch(44,2,-10,17,28,13)
            mud+=.435*index*back+.36*patch(23,15,20,16,13,14)
            mud+=.28*patch(62,-6,0,44,36,24)
            mud+=.515*patch(78,8,0,18,15,13)*back
            mud+=.379*patch(80,-23,3,18,10,13)*back
            mud+=.33*patch(4,-9,-5,17,25,24)
            mud*=1.-.24*patch(23,13,19,17,19,13)
            mud*=1.-.42*patch(38,38,20,21,14,11)
            mud+=.09*patch(46,-5,13,23,26,16)
            mud*=soft((u+10)/19)
        # The high spots rub clean. Leave the pads bare all the way
        # back from the nails to the last joint of every digit.
        for name,bones in rig.fingers[side].items():
            end=np.array(rig.head[bones[-1]])
            tip=np.array(rig.tail[bones[-1]])
            center=.72*end+.28*tip
            radius=np.linalg.norm(p-center,axis=1)*1000.
            mud*=soft((radius-12.5)/(14. if name=='thumb' else 7.5))
            knuckle=np.array(rig.head[bones[0]])
            dist=np.linalg.norm(p-knuckle,axis=1)*1000.
            if name!='thumb':
                mud*=1.-(.67 if side=="L" else .49)*soft((16.-dist)/9.)
        value+=mud
    nails=hk._vgroups(body,['fingernails'])['fingernails']
    vertex_field(body,'BOY_clay',grain)
    rubbed_field=body.data.attributes.new('BOY_rubbed','FLOAT','POINT')
    rubbed_field.data.foreach_set('value',np.asarray(rubbed,'f'))
    return sat(value)*(1.-nails),depth


def _earth(arm,body):
    from region_boy_pressure import Press
    val,depth=_hand_field(arm,body)
    # A little skin showing through the fine silt along the direction
    # of the wipe. The two smears turn with the hands, in rest space.
    rig=hk._rig(arm)
    p=hk._np_co(body.data)
    marks=np.zeros_like(p)
    for side in 'LR':
        hand=rig.hand[side]
        basis=np.stack([hand['f0'],hand['a0'],hand['pn0']]).T
        u,v,d=((p-np.array(hand['W0']))@basis).T
        wrist=np.abs(u)<.22
        if side=='L':
            w=v-.16*u-.6*(u-.04)**2
            stroke=np.stack([.39*u,1.72*w,1.32*d],1)
        else:
            w=v+.11*u-1.24*(u-.04)**2+.16*d
            stroke=np.stack([.48*u,2.27*w,1.82*d],1)
        marks[wrist]=stroke[wrist]
    vertex_field(body,'S8_smear',marks)
    thick=body.data.attributes.new('BOY_crust','FLOAT','POINT')
    thick.data.foreach_set('value',np.asarray(depth,'f'))
    att=body.data.attributes['BOY_grains']
    att.data.foreach_set('value',np.asarray(val,'f'))
    # Remove the dispersed grain contribution from the three skin shaders.
    # At the edge of the crust the finger still carries a stain of fine silt.
    for i,mat in enumerate(body.data.materials):
        g=Graph(mat)
        gate=next(n for n in g.nt.nodes if n.type=='MATH' and n.operation=='MAXIMUM'
                  and n.inputs[1].is_linked and n.inputs[1].links[0].from_node.type=='MATH'
                  and abs(n.inputs[1].links[0].from_node.inputs[1].default_value-.77)<.0001)
        soil=0.
        if i==0:
            attr=g.node('Attribute')
            attr.attribute_name='BOY_grains'
            field=attr.outputs['Fac']
            v=g.attr('BOY_clay')
            macro=g.noise(v,62.,4.,.66)
            micro=g.noise(v,246.,3.,.66)
            score=g.add(field,g.mad(macro,2.36,g.mad(micro,.93,-1.645)))
            torn=g.ramp(score,(.02,.0),(.18,.12),(.40,.36),(.58,.72),(.70,1.))
            soil=g.mul(torn,g.ramp(field,(.0,0.),(.13,.118),(.35,.79),(.54,1.)))
            rubbed=g.node('Attribute')
            rubbed.attribute_name='BOY_rubbed'
            soil=g.mul(soil,g.mad(rubbed.outputs['Fac'],-.398,1.035))
            drag=g.noise(g.attr('S8_smear'),141.,3.,.62)
            gaps=g.ramp(drag,(.18,.27),(.33,.34),(.43,.59),(.53,.99),(.62,1.16),(.78,1.30))
            soil=g.mul(soil,gaps)
        g.put(gate.inputs[0],soil)

    # Grow one thin, broken crust from a fixed selection on the subdivided
    # hand. The input is the final deformed skin, including pad compression.
    # Selection, breakup and thickness all depend on *rest* attributes.
    o=bpy.data.objects['BOY_Luca.loam']
    old=o.modifiers.get('Dry flecks')
    g=Press(o)
    g.node.name='BOY_soil on the backs of the hands'
    def attr(key,kind):
        n=g.new('GeometryNodeInputNamedAttribute')
        n.data_type=kind
        n.inputs['Name'].default_value=key
        return n.outputs['Attribute']
    def noise(v,scale,detail,roughness):
        n=g.new('ShaderNodeTexNoise')
        g.wire(n.inputs['Vector'],v)
        for name,k in [('Scale',scale),('Detail',detail),('Roughness',roughness)]:
            g.wire(n.inputs[name],k)
        return n.outputs['Fac']
    def keep(geo,mask,domain):
        sel=g.new('GeometryNodeSeparateGeometry')
        sel.domain=domain
        g.wire(sel.inputs[0],geo)
        g.wire(sel.inputs[1],mask)
        return sel.outputs['Selection']
    info=g.new('GeometryNodeObjectInfo')
    info.transform_space='RELATIVE'
    info.inputs['Object'].default_value=body
    field=attr('BOY_grains','FLOAT')
    v=attr('BOY_clay','FLOAT_VECTOR')
    hand=keep(info.outputs['Geometry'],g.m('GREATER_THAN',field,.085),'POINT')
    refine=g.new('GeometryNodeSubdivideMesh')
    g.wire(refine.inputs['Mesh'],hand)
    refine.inputs['Level'].default_value=2
    coarse=noise(v,62.,4.,.66)
    fine=noise(v,246.,3.,.66)
    grain=g.add(g.mul(coarse,2.36),g.mul(fine,.93))
    score=g.add(field,grain)
    wear=attr('BOY_rubbed','FLOAT')
    mask=g.mul(g.m('GREATER_THAN',score,g.add(2.42,g.mul(wear,.157))),g.m('GREATER_THAN',field,.299))
    islands=keep(refine.outputs['Mesh'],mask,'FACE')
    normal=g.new('GeometryNodeInputNormal').outputs[0]
    sink=g.new('GeometryNodeSetPosition')
    g.wire(sink.inputs[0],islands)
    g.wire(sink.inputs['Offset'],g.scale(normal,-.00029))
    crust=g.new('GeometryNodeExtrudeMesh')
    crust.mode='FACES'
    crust.inputs['Individual'].default_value=False
    g.wire(crust.inputs['Mesh'],sink.outputs[0])
    fall=g.clip(g.mul(1.8,g.add(score,-2.36)))
    heft=g.add(.00029,g.add(g.mul(field,.00044),g.mul(fine,.00086)))
    # Only a film of dust stands proud of the stain, even at the centre.
    heft=g.mul(g.mul(heft,.105),attr('BOY_crust','FLOAT'))
    g.wire(crust.inputs['Offset Scale'],g.add(.00029,g.mul(heft,g.add(.24,g.mul(fall,.76)))))
    smooth=g.new('GeometryNodeSubdivisionSurface')
    smooth.inputs['Level'].default_value=1
    g.wire(smooth.inputs[0],crust.outputs['Mesh'])
    coat=g.new('GeometryNodeSetMaterial')
    soil=Graph(o.data.materials[0])
    stone=soil.attr('BOY_clay')
    broad=soil.noise(stone,87.,3.,.59)
    grit=soil.noise(stone,756.,3.,.68)
    warp=soil.node('TexNoise')
    soil.put(warp.inputs['Vector'],stone)
    soil.put(warp.inputs['Scale'],226.)
    uv=soil.vec('ADD',stone,soil.vec('MULTIPLY',warp.outputs['Color'],(.004,.004,.004)))
    crack=soil.node('TexVoronoi')
    crack.feature='DISTANCE_TO_EDGE'
    soil.put(crack.inputs['Vector'],uv)
    soil.put(crack.inputs['Scale'],107.)
    grooves=soil.ramp(crack.outputs['Distance'],(0.,1.),(.011,.62),(.035,0.))
    fissure=soil.mul(grooves,soil.ramp(broad,(.29,.12),(.57,.77)))
    tone=soil.add(soil.mul(broad,.36),soil.mul(grit,.64))
    # The remnant of grit has the same colours as the rubbed-in silt.
    hue=soil.ramp(tone,(.1,'34271F'),(.48,'503B2D'),(.57,'6F523E'),(.74,'A88765'))
    clay=soil.mix(fissure,hue,'2F2823')
    worn=soil.node('Attribute')
    worn.attribute_name='BOY_rubbed'
    soil.set('Base Color',soil.mix(worn.outputs['Fac'],clay,(1.28,1.26,1.25),'MULTIPLY'))
    soil.set('Roughness',.85)
    soil.set('Specular IOR Level',.125)
    soil.set('Normal',soil.bump(soil.mad(fissure,-.39,soil.add(tone,soil.mul(grit,.81))),.27,.00017))
    coat.inputs['Material'].default_value=soil.m
    g.wire(coat.inputs[0],smooth.outputs[0])
    g.wire(g.new('NodeGroupOutput').inputs[0],coat.outputs[0])
    old.node_group=g.node


def apply():
    arm=bpy.data.objects.get('BOY_Luca')
    if arm is None:
        return
    parts=hk.parts(arm)
    summer=bpy.context.scene.get('state')=='D'
    _portrait(parts)
    _enamel(parts['teeth'])
    _skin(parts['body'],summer)
    _eyes(parts)
    _comb(parts)
    if summer:
        _earth(arm,parts['body'])
