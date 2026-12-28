"""Green reaches of the Nile. Fixed deposits in the same channels, a
sheltered date orchard, and the far side of the village in the haze."""
import bpy, math, base
import numpy as np
from random import Random
from shot_s1_apron import surface, _read
from shot_s1_flight import camera

W=base.WATER_Z
POINT=((138,-362,17),(154,-362,14),(168,-364,17),(181,-366,16),
       (168,-348,10),(176,-348,10),(193,-352,17))
SHOAL=((236,-46),(262,-30),(300,-26),(325,-32),(350,-30),(398,-40),
       (424,-58),(420,-80),(401,-89),(384,-98),(342,-118),(308,-150),
       (278,-172),(259,-165),(250,-160),(236,-124),(238,-108),(229,-84))
SOUTH=(
    ((344,-619),(358,-620),(365,-638),(350,-683),(333,-701),(329,-739),
     (314,-773),(305,-769),(315,-698),(338,-647)),
    ((153,-518),(170,-537),(169,-570),(184,-599),(181,-633),(169,-623),
     (151,-581),(146,-547)),
    ((256,-720),(275,-771),(268,-800),(244,-851),(223,-873),
     (234,-831),(235,-807),(255,-769)),
    ((420,-880),(427,-847),(477,-710),(494,-688),(493,-730),(460,-785))
)


class Shore:
    """The actual island mesh sets the collar of every new root."""
    def __init__(self,name):
        me=bpy.data.objects['BANKS_'+name].data
        self.bvh=surface(me,_read(me.vertices,'co',3))
    def z(self,x,y):
        v=self.bvh.ray_cast((x,y,5.),(0,0,-1),46.)[0]
        return v.z if v else W-2.
    def relief(self,x,y):
        return [np.array([self.z(a,b) for a,b in zip(x,y)])]


def thin(palm,records):
    # Open views up the channel on the right of the closing frame.
    # Remove whole trees including suckers, old fronds and fruit.
    gone=set(range(27,38))|{0,4,6,8,14,17,19,21,25,140,143,145,147,150,155,157}
    keys=tuple('PALMS_%s_%03d_'%(base.PALM_SITES[i][0],i) for i in gone)
    for ob in palm.objects:
        if ob.name.startswith(keys):ob.hide_render=True
        mod=ob.modifiers.get('PALMS_Spread')
        if not mod:continue
        pts=mod[mod.node_group.interface.items_tree['Planting points'].identifier].data
        attrs=pts.attributes
        for j,row in enumerate(attrs['PALMS_site'].data):
            if row.value in gone:attrs['PALMS_spread'].data[j].vector=(0.,)*3
        pts.update()
    # Apical buds, skirts and stems of the near tongue of reeds.
    ids={802,803,806,810,814}
    for ob in palm.objects:
        if ob.get('survey_index',-1) in ids:ob.hide_render=True
    for _,tufts in records.values():
        for rows,*_ in tufts:
            rows[:]=[row for row in rows if row[-1] not in ids]


def village(x,y,z,i,r):
    # The same mud, joinery and parapets as the original two hamlets.
    tag=(1,3,7,2,5,9,8,0)[i%8]
    src=bpy.data.objects.get('VILLAGE_B%d_Walls'%tag)
    if src is None:return
    house=src.copy()
    src.users_collection[0].objects.link(house)
    house.name='VILLAGE_S1_Levee_%02d'%i
    house.location=(x,y,z-.18)
    house.rotation_euler.z+=r.uniform(-.19,.20)
    house.scale.x*=r.uniform(.79,1.09)
    house.scale.y*=r.uniform(.78,1.03)
    house.scale.z*=r.uniform(.86,1.12)


def grove(Spit,shoots,palm,records,r,tag,centres,houses,start):
    shore=Shore('Island_'+tag)
    roots=[(a,b) for _,a,b,*_ in base.PALM_SITES]
    def outside(x,y):
        return min((x-u)**2+(y-v)**2 for u,v in roots)
    pads=[]
    if tag=='B':
        for j,(x,y) in enumerate(((304.,-363.),(306.,-395.),(306.,-385.5),(317.,-398.))):
            if outside(x,y)>34.:
                village(x,y,shore.z(x,y),64+j,Random(748+j))
                pads.append((x,y))
    for x,y in houses:
        if outside(x,y)<33. or base.island_inset(tag,x,y)<7.:continue
        pads.append((x,y))
        village(x,y,shore.z(x,y),len(pads)+start,r)
    def margin(x,y,m):
        return base.house_clear(x,y,m) and all(abs(x-u)>5.+m or abs(y-v)>4.+m for u,v in pads)
    # Leave room for the westward flush. Its furthest inland perch is
    # at east 288.4. Also keep a window on the village's minaret.
    views=[camera(f)[:2] for f in (445,481,505,509,512,531,548)]
    def sanctuary(x,y):
        if tag!='B':return False
        return x<303 or (-409<y<-338 and x<308)
    sites=[]
    for a,b,sx,sy,count in centres:
        for _ in range(count):
            for trial in range(80):
                u=r.uniform(-math.pi,math.pi)
                rad=math.sqrt(r.random())
                x,y=a+sx*rad*math.cos(u),b+sy*rad*math.sin(u)
                if sanctuary(x,y) or base.island_inset(tag,x,y)<3.4 or not margin(x,y,1.4):continue
                if outside(x,y)<16.:continue
                if tag=='B' and any(base.path_distance(x,y,(pt,base.MINARET[:2]))<3.2 for pt in views):continue
                z=shore.z(x,y)
                if z<=W+.28:continue
                h=r.triangular(7.1,19.,14.8)
                if -345<y<-295 and x<340:h*=.75
                if tag=='B' and y>-342 and x-y>621:
                    # Leading edge of the village, kept lower behind
                    # the glowing cloth, climbing again to starboard.
                    h*=.81
                sites.append((x,y,h))
                roots.append((x,y))
                break
    Spit.trees(shore,sites,r,palm,records,start,.828)
    # Irregular raised thickets surround the tree groups, with smaller
    # plants closing the banks. Retain some of the cultivated plots.
    for a,b,sx,sy,count in centres:
        for i in range(count*38):
            x,y=r.gauss(a,sx*.76),r.gauss(b,sy*.71)
            if sanctuary(x,y) or not margin(x,y,.42):continue
            z=shore.z(x,y)
            if z<W:continue
            kind=r.choice(('Shrub','Scrub','Shrub','Shrub','Sedge'))
            sc=r.uniform(.6,1.44)*(1.+.33*math.sin(x*.47-y*.11))
            shoots.plant(r,kind,(x,y,z-.10),sc*1.94,sc*r.uniform(.93,2.39),r.uniform(.056,.132))
    ymin,ymax=base.ISLANDS[tag][0][0],base.ISLANDS[tag][-1][0]
    for i in range(round((ymax-ymin)*12)):
        y=r.uniform(ymin,ymax)
        x0,x1=base.island_edges(tag,y)
        edge=r.random()<.70
        x=x0+r.uniform(.25,4.9) if edge else x1-r.uniform(.25,4.9)
        if sanctuary(x,y) or r.random()>.68+.4*math.sin(y*.22+x*.11):continue
        h=shore.z(x,y)
        if h<W-.16:continue
        shoots.plant(r,r.choice(('Reed','Sedge','Shrub','Rush')),(x,y,h-.099),
                     r.uniform(1.12,2.),r.uniform(.7,1.77),r.uniform(.069,.139))
    print('S1 bank',tag,len(sites),'palms',len(pads),'houses')


def distant(Spit,shoots,palm,records):
    # Seen across the backwaters in the swing towards the stone head.
    # Use the existing drowned fields and the narrow southern bars.
    # Small bunches of trees follow high ground. The lower rims
    # retain long broken lines of rushes between openings in the haze.
    r=Random(19661)
    u=r.uniform
    fields=Shore('Alluvial_plots')
    roots=[(x,y) for _,x,y,*_ in base.PALM_SITES]
    sites=[]
    for i,n in ((4,8),(31,7),(44,8),(55,6),(81,8),(93,7),(94,7)):
        _,_,_,w,d,angle=base.FLOOD_PLOTS[i]
        a,b=u(-.27,.29),u(-.27,.29)
        for j in range(n):
            for attempt in range(12):
                t,k=r.gauss(a,9./w),r.gauss(b,17./d)
                if max(abs(t),abs(k))>.364:continue
                x,y,z=base.field_point(i,t,k)
                if fields.z(x,y)<W+.16:continue
                if any((x-x0)**2+(y-y0)**2<32. for x0,y0 in roots):continue
                sites.append((x,y,u(8.,18.6)))
                roots.append((x,y))
                break
        for j in range(48):
            x,y,z=base.field_point(i,u(-.35,.35),u(-.35,.35))
            h=fields.z(x,y)
            if h>W+.11:
                shoots.plant(r,'Swale',(x,y,h-.23),u(.75,1.33),u(.68,1.85),.03,
                             angle=r.gauss(math.radians(angle+90.),.28))
    Spit.trees(fields,sites,r,palm,records,1210,.793)
    count=len(sites)
    for i in (2,3):
        shore=Shore('S1_reach_Backwater%d'%i)
        sites=[]
        patches=(((259,-774),(244,-824)),((482,-720),(454,-781),(431,-840)))[i-2]
        for a,b in patches:
            for j in range(17):
                x,y=r.gauss(a,8.),r.gauss(b,14.)
                if shore.z(x,y)<W+.7:continue
                if any((x-x0)**2+(y-y0)**2<30. for x0,y0 in roots):continue
                roots.append((x,y))
                sites.append((x,y,u(8.8,18.2)))
            for j in range(87):
                x,y=r.gauss(a,8.),r.gauss(b,19.)
                h=shore.z(x,y)
                if h<W+.19:continue
                shoots.plant(r,'Shrub',(x,y,h-.18),u(1.5,2.72),u(1.,3.21),.062)
        Spit.trees(shore,sites,r,palm,records,1280+(i-2)*60,.82)
        count+=len(sites)
    # The inner curve carries a long, low fan of green reeds.
    # Two cuts into the soft bank keep a narrow channel visible.
    wet=Spit(((209,-575),(220,-583),(238,-591),(261,-593),(279,-609),
              (285,-625),(306,-647),(315,-675),(296,-657),(282,-650),
              (272,-656),(252,-677),(245,-678),(249,-663),(270,-637),
              (266,-630),(252,-639),(236,-637),(222,-620),(231,-617),
              (255,-621),(237,-608),(220,-604),(209,-594)),
             False,np.random.default_rng(34782))
    wet.ground('Marsh',1.09)
    wet.grasses(shoots,r,.76)
    rim=[]
    for a,b in ((231,-596),(263,-615),(287,-641)):
        for _ in range(6):
            x,y=r.gauss(a,5.),r.gauss(b,6.49)
            if wet.relief(np.array([x]),np.array([y]))[2][0]<3.:continue
            if any((x-x0)**2+(y-y0)**2<27. for x0,y0,_ in rim):continue
            rim.append((x,y,u(8.3,16.4)))
    wet.trees(rim,r,palm,records,1410,.813)
    count+=len(rim)
    print('S1 distant palms',count)


def plant(Spit,shoots,palm,records):
    # The pale tips of the northern beds scatter the light in the
    # sunward view over the ridge. Preserve the dark egret shrubs.
    import sky
    from shot_s1_morning import _value
    m=bpy.data.materials['BANKS_Fronds']
    t=sky._T(m.node_tree,'Rush_')
    p=t.new('ShaderNodeNewGeometry').outputs['Position']
    x,y,z=t.sep(p)[:3]
    mask=t.math('MULTIPLY',t.ramp(x,214.,235.),t.ramp(y,-191.,-162.))
    leaf=t.noise(t.vmath('MULTIPLY',p,(1.,.41,.2)),.137,detail=3.).outputs[0]
    gold=t.mix(t.ramp(leaf,.33,.67),(.51,1.032,.688),(.928,1.486,.995))
    channel=t.ramp(x,208.,256.)
    normal=t.mix(channel,(.639,.937,.792),(.403,1.173,.948))
    gain=t.mix(mask,normal,gold)
    for n in list(t.nt.nodes):
        if n.type=='BSDF_PRINCIPLED' or n.type=='BSDF_TRANSLUCENT':
            if n.type=='BSDF_PRINCIPLED':
                n.inputs['Specular IOR Level'].default_value=.16
            tint=n.inputs[0]
            t.link(t.vmath('MULTIPLY',_value(tint),gain),tint)
    thin(palm,records)
    r=Random(5937)
    rng=np.random.default_rng(8256)
    shore=Shore('West_bank')
    Spit.trees(shore,POINT,r,palm,records,860,.846,True)
    for x,y,h in POINT[1::2]:
        for i in range(19):
            a,b=r.gauss(x,2.5),r.gauss(y,1.7)
            shoots.plant(r,r.choice(('Shrub','Scrub','Shrub')),(a,b,shore.z(a,b)-.09),
                         r.uniform(1.13,1.94),r.uniform(.93,2.48),.075)
    # The north reach shelters the sunward facet seen from the ridge.
    bar=Spit(SHOAL,False,rng)
    bar.ground('Reed beds',1.01)
    bar.grasses(shoots,Random(7831),1.18)
    sites=[]
    for x,y,n in ((252,-115,5),(266,-144,3),(277,-59,7),(313,-87,5),(357,-65,4),(399,-74,6)):
        for i in range(n):
            for _ in range(35):
                a,b=r.gauss(x,9.7),r.gauss(y,7.8)
                if bar.relief(np.array([a]),np.array([b]))[2][0]<4:continue
                if any((a-p)**2+(b-q)**2<19 for p,q,_ in sites):continue
                sites.append((a,b,r.uniform(7.,16.)))
                break
    bar.trees(sites,r,palm,records,900,.91)
    for i,line in enumerate(SOUTH):
        spit=Spit(line,False,rng)
        spit.ground('Backwater%d'%i,1.28)
        spit.grasses(shoots,r,.42)
        if i<2:
            extent=(352,-642,335,-685,321,-733,160,-552,170,-593,175,-611)
            sites=[]
            for j in range(3):
                x,y=extent[i*6+2*j:i*6+2*j+2]
                for _ in range(6):
                    a,b=r.gauss(x,5.6),r.gauss(y,8.4)
                    if spit.relief(np.array([a]),np.array([b]))[2][0]<2.:continue
                    if all((a-p)**2+(b-q)**2>17. for p,q,_ in sites):
                        sites.append((a,b,r.uniform(9.,17.2)))
            spit.trees(sites,r,palm,records,940+i*20,.82)
            if i==0:
                for j,(x,y) in enumerate(((349,-654),(345,-665),(346,-675),(339,-676),(333,-690))):
                    h=spit.relief(np.array([x]),np.array([y]))[0][0]
                    if h>W+.63 and all((x-a)**2+(y-b)**2>33. for a,b,_ in sites):
                        village(x,y,h-.23,j+53,Random(j+154))
    grove(Spit,shoots,palm,records,r,'B',
          ((330,-271,17,13,7),(354,-289,15,15,7),(320,-315,13,15,6),
           (366,-335,19,17,6),(326,-351,18,12,10),(354,-370,25,18,7),
           (313,-394,14,11,8),(384,-406,28,26,8),(342,-428,14,19,8),
           (408,-470,14,26,9),(363,-479,16,18,10),(392,-498,21,14,7),
           (422,-517,11,22,5),(403,-551,22,12,4)),
          ((352,-339),(364,-340),(377,-339),(357,-350),(341,-344),
           (340,-381),(350,-383),(361,-385),(355,-395),(367,-397),
           (373,-454),(385,-455),(389,-467),(379,-468),
           (384,-495),(395,-495),(406,-496),(413,-505)),1010)
    grove(Spit,shoots,palm,records,r,'C',
          ((410,-158,16,13,10),(390,-194,13,25,9),(439,-205,13,28,7),
           (417,-248,19,12,12),(446,-234,9,16,7)),(),1140)
    distant(Spit,shoots,palm,records)
    from shot_s1_marsh import banks
    banks(Spit,shoots,palm,records)
