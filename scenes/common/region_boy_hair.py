"""Golden straw locks over a cropped nape. Hand-combed cubic guides grouped in
tufts and subclumps. Distances in this file's guide tables are millimetres.
"""
from region_boy_tools import *
from region_boy_cast import SEED
from region_boy_skin import soft
import base as B
from mathutils import Matrix

FLYAWAYS=13
K=15
# A few flattened locks pulled out of the part at his left temple. Each has
# a different root colour and a fan of bleached ends.
# count, pigment shift, and four comb points moving from root to tip
LOCKS=[
 (167,.03,(-24,-84,1281),(-40,-138,1312),(-80,-134,1253),(-65,-108,1215)),
 (82,-.02,(-5,-84,1288),(-21,-152,1320),(-76,-143,1266),(-55,-124,1221)),
 (86,.05,(6,-81,1283),(18,-154,1326),(-70,-152,1272),(-52,-125,1225)),
 (128,.04,(13,-87,1287),(25,-158,1318),(-55,-167,1267),(-44,-132,1226)),
 (34,-.04,(23,-88,1280),(31,-158,1321),(-44,-171,1269),(-39,-134,1221)),
 (142,-.025,(24,-86,1286),(41,-145,1321),(-36,-166,1261),(-32,-139,1233)),
 (73,.02,(26,-88,1284),(35,-149,1309),(-36,-158,1259),(-23,-142,1230)),
 (133,.011,(24,-87,1284),(42,-152,1322),(-10,-167,1266),(-13,-143,1235)),
 (37,.055,(24,-92,1288),(31,-151,1310),(-11,-163,1265),(-11,-145,1229)),
 (72,-.037,(26,-86,1284),(50,-148,1312),(23,-164,1271),(1,-144,1239)),
 (116,.035,(30,-86,1281),(49,-138,1322),(11,-161,1264),(11,-144,1234)),
 (26,-.026,(20,-88,1284),(48,-128,1310),(39,-163,1264),(18,-144,1238)),
 (74,-.032,(21,-89,1281),(34,-155,1307),(58,-142,1262),(46,-125,1234)),
 (42,.045,(25,-85,1286),(40,-135,1319),(55,-131,1268),(47,-124,1228)),
 (88,.032,(27,-81,1284),(49,-133,1326),(74,-118,1261),(61,-107,1214)),
 (105,-.028,(32,-82,1282),(37,-132,1308),(82,-114,1268),(71,-91,1212)),
 # Salt and sweat separate a few longer ends. They have less lift and
 # lie closer to the skin, turning back in toward the forehead.
 (151,.066,(16,-91,1283),(18,-149,1329),(-45,-174,1255),(-49,-124,1210)),
 (63,-.021,(19,-89,1286),(31,-151,1314),(-39,-165,1261),(-43,-126,1214)),
 (148,.059,(20,-92,1287),(32,-143,1328),(-36,-170,1252),(-31,-138,1217)),
 (36,.063,(21,-92,1287),(36,-148,1321),(-28,-175,1259),(-32,-136,1210)),
 (118,-.04,(22,-91,1286),(37,-154,1310),(-18,-163,1259),(-18,-138,1226)),
 (89,.071,(22,-90,1288),(41,-144,1320),(-3,-164,1251),(-10,-141,1221)),
 (66,.02,(24,-84,1286),(44,-143,1319),(21,-163,1252),(5,-142,1234)),
 (66,.054,(25,-85,1286),(47,-145,1319),(56,-152,1252),(49,-114,1225)),
 (152,-.046,(27,-86,1287),(39,-150,1324),(69,-129,1258),(61,-98,1212)),
 (96,.06,(30,-83,1286),(45,-150,1312),(78,-110,1258),(65,-96,1205)),
 (182,.011,(29,-65,1286),(64,-136,1304),(97,-62,1264),(74,-54,1191)),
 (63,.061,(33,-61,1287),(56,-131,1314),(88,-84,1252),(71,-68,1184)),
 (103,-.015,(36,-53,1281),(84,-114,1301),(88,-88,1244),(74,-70,1188))]
# Short curved wisps, mostly around the part, stick close to damp skin.
# At the ear let several thin flyaways escape out over the sky.
START_WISPS=len(LOCKS)
LOCKS.extend([
 (28,.173,(21,-86,1286),(28,-149,1316),(-11,-163,1266),(-27,-140,1216)),
 (61,.124,(17,-89,1284),(26,-162,1310),(-19,-160,1257),(-25,-140,1223)),
 (19,.199,(20,-87,1284),(31,-151,1302),(-22,-163,1260),(-24,-138,1211)),
 (15,.165,(23,-92,1284),(24,-168,1312),(-26,-164,1251),(-45,-130,1206)),
 (23,.092,(28,-87,1282),(35,-148,1304),(2,-156,1254),(4,-143,1226)),
 (11,.145,(20,-89,1286),(29,-146,1305),(7,-156,1254),(-4,-142,1221)),
 (21,.069,(28,-90,1283),(59,-144,1309),(40,-151,1256),(46,-121,1215)),
 (38,.153,(31,-86,1286),(49,-157,1309),(78,-124,1255),(56,-115,1207)),
 (17,.095,(35,-82,1282),(65,-157,1296),(65,-127,1254),(58,-107,1206)),
 (62,.199,(37,-72,1281),(72,-128,1298),(83,-94,1244),(70,-74,1188)),
 (17,.039,(35,-69,1284),(68,-148,1304),(109,-95,1236),(84,-70,1191)),
 (11,.044,(42,-67,1282),(82,-136,1294),(114,-44,1254),(96,-31,1195)),
 (23,.172,(40,-64,1285),(79,-129,1298),(104,-48,1249),(86,-32,1196)),
 (12,.031,(37,-60,1282),(88,-105,1296),(101,-38,1252),(98,-25,1202))])
# Each arc gives emergence, lift, sweep and free end. The fan is worn long above
# his right brow, clipped shorter high on the other temple.
SWEEP=np.array([
 [[-43,-62,1280],[-77,-79,1301],[-92,-90,1245],[-74,-88,1206]],
 [[-33,-69,1286],[-63,-115,1321],[-95,-101,1247],[-69,-106,1225]],
 [[-22,-80,1293],[-39,-133,1321],[-81,-132,1261],[-64,-121,1224]],
 [[-10,-84,1295],[-15,-141,1333],[-58,-155,1267],[-48,-140,1229]],
 [[2,-89,1294],[3,-141,1322],[-36,-166,1265],[-24,-146,1237]],
 [[12,-89,1292],[19,-135,1331],[-12,-165,1271],[-13,-144,1246]],
 [[19,-84,1294],[27,-142,1320],[11,-161,1280],[-3,-143,1256]],
 [[23,-88,1290],[32,-135,1317],[22,-150,1286],[7,-142,1262]]
],float)
PART=np.array([
 [[21,-88,1288],[20,-134,1320],[43,-144,1288],[40,-128,1256]],
 [[25,-81,1289],[32,-134,1320],[63,-134,1270],[55,-117,1238]],
 [[30,-75,1287],[48,-128,1317],[85,-95,1265],[69,-92,1210]],
 [[38,-64,1284],[67,-118,1300],[85,-83,1245],[72,-77,1197]]],float)
# These are the crossing locks pulled loose from his side part. They are
# layered over the denser mass. They finish in little points over one eyebrow.
FORELOCK=np.array([
 [[-7,-94,1282],[-22,-134,1324],[-83,-126,1275],[-64,-105,1204]],
 [[ 5,-94,1285],[-4,-145,1326],[-75,-131,1272],[-54,-110,1217]],
 [[16,-91,1283],[16,-150,1316],[-64,-144,1260],[-46,-129,1218]],
 [[21,-87,1284],[28,-143,1322],[-54,-161,1259],[-36,-136,1228]],
 [[27,-90,1284],[26,-129,1326],[-42,-164,1263],[-15,-142,1231]],
 [[31,-84,1292],[35,-144,1314],[-23,-162,1263],[ -6,-139,1237]],
 [[35,-83,1290],[46,-142,1302],[5,-155,1251],[ 11,-137,1248]],
 [[37,-87,1285],[55,-143,1297],[27,-135,1264],[ 33,-131,1255]]
],float)
TEMPLES=np.array([
 [[27,-87,1289],[48,-122,1319],[71,-129,1264],[69,-84,1211]],
 [[26,-67,1286],[57,-120,1317],[83,-84,1265],[73,-51,1210]],
 [[28,-62,1294],[70,-113,1316],[78,-76,1275],[81,-21,1223]],
 [[30,-43,1289],[70,-89,1320],[88,-40,1267],[70, 0,1215]],
 [[24,-29,1291],[70,-78,1316],[95,-21,1262],[60,31,1200]]
],float)
SIDE=np.array([
 [[39,-69,1280],[80,-112,1293],[78,-70,1249],[73,-75,1194]],
 [[41,-57,1278],[77,-91,1302],[86,-51,1266],[78,-51,1212]],
 [[37,-44,1288],[73,-68,1310],[88,-32,1249],[74,-27,1198]],
 [[31,-27,1292],[78,-41,1316],[90,-9,1250],[74,1,1210]],
 [[35,-14,1284],[80,-5,1303],[80,25,1247],[53,24,1178]],
 [[33,-1,1286],[64,15,1296],[57,39,1225],[48,24,1161]],
 [[21,4,1286],[43,31,1301],[49,53,1220],[28,36,1167]],
 [[8,6,1287],[22,45,1294],[18,55,1212],[9,38,1162]]],float)
CROWN=np.array([
 [[-2,5,1280],[-22,15,1350],[-66,-53,1349],[-67,-102,1252]],
 [[-1,-4,1290],[-19,0,1357],[-42,-79,1356],[-63,-110,1262]],
 [[5,-25,1300],[-6,-16,1352],[-34,-108,1352],[-48,-124,1272]],
 [[14,-34,1299],[13,-56,1352],[-14,-116,1354],[-26,-142,1264]],
 [[23,-33,1297],[15,-43,1350],[25,-111,1336],[-3,-143,1282]],
 [[22,-28,1299],[30,-43,1344],[52,-90,1316],[66,-85,1270]],
 [[28,-17,1296],[43,-14,1349],[84,-67,1320],[78,-75,1251]]
],float)
LICK=np.array([
 [[17,-47,1292],[19,-88,1365],[34,-108,1340],[50,-114,1294]],
 [[21,-51,1292],[22,-105,1357],[45,-122,1327],[51,-121,1273]],
 [[29,-56,1290],[25,-116,1352],[35,-134,1301],[34,-140,1265]]],float)
C=np.array([0,-47,1226]);R=np.array([73.5,94.,92.])

def comb(rng,guides,count,tuftsize,wind,fly=0):
    idx=np.repeat(np.arange(count),tuftsize)
    n=len(idx)
    u=np.clip((np.arange(count)+rng.random(count))/count,0,1)*(len(guides)-1)
    base=np.floor(u).astype(int)
    basis=guides[base]+np.diff(guides,axis=0)[base]*(u-base)[:,None,None]
    amp=rng.uniform(.65,1.4,(count,1,1))
    locks=basis+rng.normal(size=(count,4,3))*amp*np.array([5.8,7.4,7.8,6.1])[None,:,None]
    locks=locks[idx]
    # A few short, wind-lifted ends diverge from the direction of the flock.
    phase=rng.uniform(0,2*pi,(count,1,1))[idx]
    curl=rng.normal(size=(count,1,3))[idx]*rng.uniform(.3,2.6,(count,1,1))[idx]
    # Broadband variance between clumps, finer wisps that flare out of each clump.
    ns=count*5
    groups=idx*5+rng.integers(5,size=n)
    locks+=rng.normal(size=(ns,4,3))[groups]*np.array([2.8,3.5,3.6,3.3])[None,:,None]
    thin=rng.random(n)<.073
    stray=rng.random(n)<.015
    var=1.+thin*.87+stray*1.6+fly*2
    ctrl=locks+rng.normal(size=(n,4,3))*var[:,None,None]*np.array([4.5,3.8,3.1,2.25])[None,:,None]
    t=np.linspace(0,1,K)[None,:,None]*rng.uniform(.815,1.042,(n,1,1))
    ctrl[:,3]+=rng.normal(size=(n,3))*np.array([1.7,2.2,3.8])
    p0,p1,p2,p3=[ctrl[:,i:i+1] for i in range(4)]
    pts=p0*(1-t)**3+3*p1*t*(1-t)**2+3*p2*t**2*(1-t)+p3*t**3
    pts+=np.sin(8.83*t+phase)*curl*t**.85
    # Press the groom over the head, soften creases between clumps.
    v=(pts-C)/R
    m=np.linalg.norm(v,axis=2,keepdims=True)
    r=m+(np.maximum(1.03-m,0)**2)/(np.maximum(1.03-m,0)+.018)
    r-=.09*(1-soft(t/.17))
    # The last few strands fall free behind the ear.
    limit=soft((pts[:,:,2:]-1156)/72)
    pts=C+(pts-C)*((r/m)*limit+(1-limit))
    # Shorter round the crown of the ear and at the sunlit nape.
    taper=soft((pts[:,:,1:2]+17.)/65)
    pts[:,:,1:2]-=taper*3.4
    pts[:,:,0:1]*=1-taper*.039
    # Curl loose long tips at the nape toward the neck.
    down=taper*soft((1201.-pts[:,:,2:3])/47.)
    pts[:,:,1:2]-=down*6.8
    pts[:,:,0:1]*=1.-down*.085
    pts[:,:,2:3]+=down*3.4
    jitter=rng.normal(size=(n,K,3))*.16
    jitter[:,1:-1]=(jitter[:,:-2]+2*jitter[:,1:-1]+jitter[:,2:])*.25
    pts+=jitter*var[:,None,None]*(t+.24)
    size=rng.uniform(.61,1.33,n)*np.where(thin,.7,1)
    size[stray]*=.8
    if fly:size[:]=1.14
    # Free ends lag behind the head with a little variation between tufts.
    movement=np.asarray(wind)[None,None,:]+rng.normal(size=(count,1,3))[idx]*1.9
    sail=movement*t**1.83*amp[idx]
    # A few strands part company in the breeze. Denser locks clump toward
    # the end, where the individual hairs settle together across the brow.
    lock=pts.reshape(count,tuftsize,K,3)
    centre=lock.mean(axis=1)[idx]
    tight=.45*soft((t-.36)/.38)*(1.-soft((t-.92)/.20))
    pts+=(centre-pts)*tight*(~(stray|thin))[:,None,None]
    pts+=stray[:,None,None]*curl*(1.-np.cos(t*4.1))*1.57*t
    return pts*.001,size,sail*.001

def fringe(rng):
    locks=[];radii=[];gust=[];pigment=[]
    for i,(count,p,*guide) in enumerate(LOCKS):
        group=rng.integers(6,size=count)
        width=rng.uniform(.68,1.32)
        thin=rng.random(count)<.10
        # The hairs in a small wet lock first come together, then flare
        # gently at the ends. Several tips escape the main direction.
        cloud=rng.normal(size=(6,4,3))[group]*np.array([3.8,1.7,1.63,1.45])[None,:,None]
        flare=1.0+.86*thin
        vary=rng.normal(size=(count,4,3))*np.array([3.6,1.8,1.15,.93])[None,:,None]*flare[:,None,None]
        a,b,c,d=(np.array(guide)+width*(cloud+vary)).transpose(1,0,2)[:, :, None]
        mu,sigma=(.965,.029) if i>=16 else (.933,.051)
        if START_WISPS-3<=i<START_WISPS:
            mu,sigma=.934,.051
            d[:,0,1]+=(group-2.5)*1.46
        if i>=START_WISPS:
            mu,sigma=.991,.019
            d[:,0,2]-=2.9
            c[:,0,1]-=3.
            d[:,0,1]-=3.8
        t=np.linspace(0,1,K)[None,:,None]*np.clip(rng.normal(mu,sigma,(count,1,1)),.781,1.036)
        q=a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3
        if i>=START_WISPS:
            q+=np.sin(8*t+i)*np.array([3.1,1.,.68])*t
        q+=np.sin(9*t+i)*rng.normal(size=(count,1,3))*t*.52
        q+=rng.normal(size=(count,K,3))*.083
        locks.append(q*.001)
        radii.append(rng.uniform(.81,1.34,size=count)*(1.26 if i>=START_WISPS else (.85 if i>=START_WISPS-3 else 1.)))
        wind=np.array([-6.5,-2,6.5])+rng.normal(size=(1,1,3))*1.9
        wind=wind+rng.normal(size=(count,1,3))*.68
        gust.append(t**2*wind*.001)
        pigment.extend([p]*count)
    return np.concatenate(locks),np.concatenate(radii),np.concatenate(gust),pigment

def wind(ob,data):
    """Apply the precomputed vector fields through keyframed Geometry Nodes."""
    a=ob.data.attributes.new('BOY_flutter','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',np.ascontiguousarray(data,'f').ravel())
    nt=bpy.data.node_groups.new('BOY_gust','GeometryNodeTree')
    nt.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    nt.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nt.is_modifier=True
    add=nt.nodes.new
    N=add('GeometryNodeInputNamedAttribute');N.data_type='FLOAT_VECTOR'
    N.inputs['Name'].default_value='BOY_flutter'
    a=add('NodeGroupInput');b=add('NodeGroupOutput')
    k=add('ShaderNodeVectorMath');k.operation='SCALE'
    p=add('GeometryNodeSetPosition')
    link=nt.links.new
    link(N.outputs['Attribute'],k.inputs[0]);link(k.outputs[0],p.inputs['Offset'])
    link(a.outputs[0],p.inputs['Geometry']);link(p.outputs[0],b.inputs[0])
    q=k.inputs['Scale']
    keys=[(1,.1),(22,.35),(32,.18),(38,.11),(45,.25),(51,.32),(56,.69),(60,.22),
          (63,.47),(66,1.12),(70,.52),(73,.79),(77,.69),(83,.31),
          (232,.19),(245,.05),(253,.66),(258,-.12),(264,.71),(268,.19),(272,.43),
          (275,.14),(333,.1),(418,.36),(463,.24),(497,.12),(520,.48),(555,.3),
          (584,.49),(606,.39),(618,.16),(628,.6),(635,-.18),(640,.17),(647,.09),
          (654,.04),(663,-.21),(672,.05),(684,-.06),(692,-.23),(696,.12),(700,.36),
          (703,-.22),(706,.08),(710,.18),(714,.85),(717,.27),(720,.42),(724,.27)]
    for frm,g in B.frames():
        q.default_value=B.at(keys,g)[0];q.keyframe_insert('default_value',frame=frm)
    ob.modifiers.new('Breeze','NODES').node_group=nt

def straw_material():
    mat=hk._hair_material('BOY_straw','blond',rough=.304)
    h=next(n for n in mat.node_tree.nodes if n.bl_idname=='ShaderNodeBsdfHairPrincipled')
    g=Graph(mat)
    attr=g.node('HairInfo')
    mel=g.mad(attr.outputs['Intercept'],-.151,.353)
    tone=g.node('Attribute');tone.attribute_name='BOY_honey'
    g.put(h.inputs['Melanin'],g.add(mel,g.add(g.mad(attr.outputs['Random'],.181,-.089),tone.outputs['Fac'])))
    g.put(h.inputs['Melanin Redness'],.41)
    g.put(h.inputs['Random Color'],.245)
    g.put(h.inputs['Coat'],.10)
    return mat

def nape(arm):
    # Scissor taper around the back. The bottom layer of hair on the skull
    # is short, following the neck instead of pointing back from it.
    d=hk.parts(arm)['hair'].data
    for h in d.materials[0].node_tree.nodes:
        if h.bl_idname=='ShaderNodeBsdfHairPrincipled':
            h.inputs['Melanin'].default_value+=.036
            h.inputs['Random Color'].default_value=.19
    p=np.zeros((len(d.points),3),'f')
    d.points.foreach_get('position',p.ravel())
    a=p.reshape((len(d.curves),-1,3))
    x,y,z=a[:,0].T
    w=(soft((y+.041)/.058)*soft((1.218-z)/.049))[:,None,None]
    root=a[:,:1].copy()
    a[:]=root+(a-root)*(1.-w*np.array([.18,.67,.20]))
    a[:,:,2:]-=w*np.linspace(0,.0038,a.shape[1])[None,:,None]
    d.points.foreach_set('position',p.ravel())

def groom(arm):
    nape(arm)
    rng=np.random.default_rng(SEED+114)
    tufts=[(SWEEP,67,82,(-5,-4,8)),(PART,32,80,(-2,-3,6)),(SIDE,51,68,(-2,3,3)),
           (SIDE*[-1,1,1],47,71,(-3,3,2)),(CROWN,66,71,(-4,-2,4)),
           (TEMPLES,35,65,(-3,1,3)),(TEMPLES*[-1,1,1],46,57,(-4,2,4)),
           (FORELOCK,48,96,(-10,-2,6)),
           (LICK,12,26,(-4,-3,7)),(CROWN,FLYAWAYS,1,(-5,-3,8),1)]
    fields=[comb(rng,*args) for args in tufts]
    locks,size,air,honey=fringe(rng)
    strands,radii,sail=zip(*fields,(locks,size,air))
    peaks=np.concatenate(strands)
    n=len(peaks)
    name='BOY_Luca.windblown fringe'
    h=bpy.data.hair_curves.new(name);h.add_curves([K]*n)
    h.points.foreach_set('position',np.ascontiguousarray(peaks,'f').ravel())
    radii=np.concatenate(radii)[:,None]*(.000051-.000045*np.linspace(0,1,K)**1.51)
    h.points.foreach_set('radius',radii.astype('f').ravel())
    # Hairs from the same clump catch different amounts of sun but
    # share some pigment. Keep the small highlights at the ends.
    tone=np.zeros(n,'f')
    u=0
    tint=np.random.default_rng(SEED+843)
    for guides,count,size,*_ in tufts:
        tone[u:u+count*size]=np.repeat(tint.normal(.021,.075,count),size)
        u+=count*size
    tone[-len(honey):]=honey
    tone[-len(honey)-FLYAWAYS:-len(honey)]=-.115
    h.attributes.new('BOY_honey','FLOAT','CURVE').data.foreach_set('value',tone)
    h.materials.append(straw_material())
    ob=bpy.data.objects.new(name,h)
    bpy.data.collections['BOY'].objects.link(ob)
    ob.parent=arm;ob.parent_type='BONE';ob.parent_bone='head'
    bone=arm.data.bones['head']
    ob.matrix_parent_inverse=(bone.matrix_local@Matrix.Translation((0,bone.length,0))).inverted()
    wind(ob,np.concatenate(sail))
