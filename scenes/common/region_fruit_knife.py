"""An old, repeatedly honed kitchen knife. Local Y points from butt to tip."""
from math import cos, sin, tau, exp
import base as B
from region_fruit_tools import Shell, Shader, material, rig

NICK=36.5
FERRULE_LEN=13.35

# Four blooms of oxide broken by scrub marks, in blade coordinates.
OXIDE=((-53.,22.,17.,9.),(-24.,13.8,8.4,3.9),(-10.,28.8,21.,7.4),(31.,18.,15.,10.))
HARDENED_BAND=7.27

def juice_mask(s,y,z):
    from region_fruit_board import animated
    # The line of wet steel widens with depth, starting at the ground edge.
    # At the shoulder a broken trail is left when the edge is drawn back.
    clock=animated(s,'Cut with wet edge',[(365,0.),(369,.57),(377,1.),(381,1.),(385,.89),
                   (393,.72),(401,.67),(407,.91),(412,1.),(417,1.),(426,.83),(438,.73),(630,.46)])
    passed=animated(s,'Path through flesh',[(365,0.),(367,6.),(370,19.),(373,32.),(377,43.),
                   (381,44.),(387,40.),(402,38.),(409,38.),(415,44.),(432,36.),(470,28.)])
    noise=s.noise(5.4,4,.55,title='Broken meniscus')
    across=s.add(s.ab(s.add(y,2.6)),s.mad(noise,8.,-4.))
    front=s.add(s.sub(z,passed),s.mad(noise,7.9,-3.95))
    wet=s.mul(s.remap(across,23.,30.,1.,0.),s.remap(front,-1.,.7,1.,0.))
    edge=s.remap(s.add(z,s.mad(noise,6.1,-3.)),0.,9.,1.,.45)
    return s.mul(s.mul(wet,edge),clock)

def stroke(s,vec,amount):
    """Direction of the last pass of the stone, carried along with the blade."""
    n=s.node('VectorTransform','Direction of strop')
    n.vector_type='VECTOR'
    n.convert_from='OBJECT'
    n.convert_to='WORLD'
    n.inputs[0].default_value=vec
    s.set('Tangent',n.outputs[0])
    s.set('Anisotropic',amount)

def spine_finish():
    """Softly crowned, rubbed by the pad of the index finger, a few old pits near the clip."""
    s=Shader('Spine polish','BFC0C1',.26,.89)
    x,y,z=s.sep()
    long=s.pack(x,s.mul(.083,y),s.mul(.044,z))
    lines=s.noise(.41,3,.56,v=long,dist=.15,title='Back of the blade')
    scratches=s.noise(.23,2,.59,v=s.pack(x,s.mul(.046,y),s.mul(.19,z)))
    pore=s.noise(1.52,3,.57)
    deep=s.noise(6.5,3,.65,dist=.27)
    scratch=s.remap(s.add(scratches,s.mad(lines,.34,-.17)),.61,.75)
    clouds=s.add(deep,s.mad(pore,.4,-.20))
    tarnish=s.mul(s.remap(clouds,.38,.66),s.remap(y,-66,22,.53,.92))
    polished=s.ramp(lines,[(.22,'555B65'),(.43,'8A9096'),(.61,'ADBBC3'),(.76,'E4E7E5')])
    steel=s.mix(polished,'493F34',tarnish)
    # Shallow longitudinal swale left by the file. Both shoulders have
    # been brightened by use, with a darker grey, pitted strip between.
    across=s.ab(s.add(x,s.mad(deep,.17,-.085)))
    rail=s.remap(s.add(across,s.mad(lines,.26,-.13)),.638,.912)
    etch=s.mul(s.remap(clouds,.528,.705),s.remap(pore,.37,.58))
    etched=s.mix(steel,'392F26',etch)
    worn=s.mix(etched,'D4DBDD',s.mul(scratch,.76))
    worn=s.mix(worn,s.mix('999D9C','FBF7F1',lines),rail)
    clip=s.remap(y,35.,60.)
    cloud=s.mul(s.remap(s.add(deep,s.mad(pore,.88,-.44)),.35,.59),clip)
    # Acid has etched an uneven line between the polished lands. As
    # the shoulders enter the fruit a thin film wells up on the back.
    acid=s.mul(cloud,s.sub(1.,s.mul(.77,rail)))
    wet=juice_mask(s,y,z)
    liquid=s.mul(wet,s.remap(s.add(pore,s.mad(deep,.5,-.25)),.38,.63))
    worn=s.mix(worn,'35353A',s.mul(.81,acid))
    worn=s.mix(worn,'E4C581',s.mul(liquid,s.remap(scratches,.545,.68,.0,.89)))
    s.set('Base Color',worn)
    rough=s.add(s.remap(lines,.28,.72,.31,.16),s.mul(.168,tarnish))
    r=s.add(s.mul(rough,s.sub(1.,rail)),s.mul(rail,.144))
    s.set('Roughness',s.mad(acid,.288,r))
    s.set('Metallic',s.sub(s.mad(tarnish,-.11,.973),s.mul(acid,.36)))
    s.set('Coat Weight',s.mul(liquid,.95))
    s.set('Coat Roughness',.073)
    s.set('Coat IOR',1.36)
    stroke(s,(0.,1.,0.),.32)
    normal=s.bump(s.sub(deep,s.mul(etch,.53)),.085,.72)
    polish=s.bump(s.sub(lines,s.mul(scratch,.48)),.019,.78,normal)
    s.bump(s.sub(liquid,s.mul(acid,.431)),.24,.76,polish,coat=True)
    s.set('Normal',polish)
    return s.finish()

def metal(ground=False):
    s=Shader('Hone' if ground else 'Carbon steel','777675',.35,.92)
    x,y,z=s.sep()
    oil=s.noise(22,4,.63,dist=.16,title='Ferrous bloom')
    etch=s.noise(3.8,3,.61,title='Etching')
    grit=s.noise(.61,2,.56)
    wet=juice_mask(s,y,z)
    stains=0.
    # Sharp grey-brown islands on a better-preserved field. One narrow line of grind scratches.
    dull=s.add(oil,s.mad(etch,.41,-.205))
    if not ground:
        for a,b,c,d in OXIDE:
            i=s.mul(s.sub(y,a),1./c)
            j=s.mul(s.sub(z,b),1./d)
            radius=s.add(s.mul(i,i),s.mul(j,j))
            mark=s.add(radius,s.mad(dull,5.,-2.5))
            stains=s.calc('MAXIMUM',stains,s.remap(mark,.48,1.7,1.,0.))
    if ground:
        # Crossing old hone lines run up at an angle to the edge.
        v=s.pack(x,s.add(y,s.mul(.47,z)),s.mul(z,.124))
        lines=s.noise(.48,3,.61,v=v,dist=.14,title='Grind strokes')
        color=s.mix('ACAAA5','F8F5F2',s.remap(lines,.31,.69))
        r=s.remap(lines,.28,.75,.311,.149)
        s.set('Metallic',.783)
        stroke(s,(0.,-.43,.903),.67)
    else:
        v=s.pack(x,s.mul(.097,y),s.add(z,s.mul(y,.061)))
        lines=s.noise(.55,2,.51,v=v,title='Steel wool streaks')
        hue=s.ramp(dull,[(.23,'56565A'),(.41,'868383'),(.52,'A29F9B'),(.68,'828990'),(.78,'B1A396')])
        brown=s.ramp(etch,[(.24,'413D3A'),(.39,'645A50'),(.59,'5D5652'),(.72,'878488')])
        color=s.mix(hue,brown,s.mul(stains,.91))
        r=s.add(s.remap(dull,.27,.69,.43,.27),s.mul(stains,.13))
        s.set('Metallic',s.mad(stains,-.27,.868))
        stroke(s,(0.,1.,-.061),.37)
    color=s.mix(color,s.mad(lines,.65,.707),1.,'MULTIPLY')
    film=s.mul(wet,s.remap(etch,.345,.563,.09,1.))
    # Discontinuous lip at the edge of the liquid film, with tiny
    # fragments of pale pulp. The ground steel is brightest against it.
    crest=s.remap(s.ab(s.sub(film,.34)),.011,.169,1.,0.)
    pulp=s.mul(s.remap(grit,.587,.727),s.mul(crest,.71))
    color=s.mix(color,'473322',s.mul(film,.63))
    s.set('Base Color',s.mix(color,'FFF6CB',pulp))
    s.set('Roughness',s.mad(s.remap(film,.09,.4),-.115,r))
    s.set('Coat Weight',s.mad(film,.98,.014))
    s.set('Coat Roughness',.083)
    s.set('Coat IOR',1.36)
    # Scuffs across the lower half where the stone has ridden up from the edge.
    cross=s.add(y,s.mul(z,.36))
    rub=s.noise(.45,2,.56,v=s.pack(x,cross,s.mul(.082,z)),dist=.07)
    scraped=s.mul(s.remap(rub,.617,.71),s.remap(z,6.2,17.,1.,0.))
    cut=s.add(s.mul(.34,grit),lines)
    scratches=s.sub(cut,s.mul(scraped,.74))
    waves=s.bump(oil,.115,.74)
    base=s.bump(scratches,.045,.78,waves)
    s.bump(s.mad(crest,.26,film),.076,.84,base,coat=True)
    s.set('Normal',base)
    return s.finish()

def spine(y):
    """The heel and first two thirds are nearly straight. A shallow descending clip."""
    t=(y+75.)/150.
    return 40.-1.61*t-6.31*t**4-31.88*t**9.0

def halfwidth(z,h):
    """Thickness on one side of the centre plane, including the secondary bevel."""
    e=min(HARDENED_BAND,h*.74)
    w=min(1.25,.052+h*.34)
    u=min(.997,w*.86)
    if z<=.31: return .015+.10*z/.31
    if z<e: return .115+(u-.115)*(z-.31)/(e-.31)
    return min(w,u+(z-e)*(w-u)/(h-e))

def blade(root):
    mats=[metal(),metal(True),spine_finish()]
    b=Shell()
    ys=[-75.,-74.87,-74.62]+[j*.8 for j in range(-93,94)]+[74.65,74.85,74.96,75.]
    ys=sorted(set(ys+[NICK+x for x in (-.48,-.22,-.12,.02,.15,.31,.55)]))
    for i,y in enumerate(ys):
        h=spine(y)
        z=.373*exp(-((y-NICK)/.294)**2)
        # Leave the bearing face near full width at the end of the clip.
        # Grinding away the other side gives the last 13 mm a finer taper.
        w=halfwidth(h,h)
        e=min(HARDENED_BAND+.264*sin(y*.084)+.086*cos(y*.31),h*.74)
        u=min(.997,w*.86)
        d=min(.417,w*.39,h*.069)
        mid=min(.31,.57*e)
        head=min(.115,u*.52)
        half=[(.015,z),(head,.89*mid+z),(head+.004,mid+z),
              (u*.959,e*.971),(u,e),(u+.009,e+min(.043,.058*h)),
              (w-.005,h-1.83*d),(w,h-d),(w-.10*d,h-.663*d),
              (w-.52*d,h-.235*d),(w-d,h-.079*d),(.58*w,h-.029*d),
              (.29*w,h-.009*d),(.037*w,h)]
        # The back runs out by 0.154 mm at the clip. This and the brass lip are the
        # two points bearing on the door when parked. Keep the actual edge straight.
        lean=.154*B.ease(y,47.,72.8)
        taper=.49*B.ease(y,62.,75.)
        point=1.-.48*B.ease(y,72.8,75.)
        row=b.ring((s*x*(1.-taper if s<0 else point)+lean*min(1.,r/(h*.89)),y,r) for s in (-1,1)
                   for x,r in (half if s<0 else reversed(half)))
        if not i: b.face(row[::-1])
        else:
            for j in range(len(row)):
                jj=min(j,len(row)-j)
                m=2 if jj<=1 or jj>=9 else (1 if jj in (2,3,4,5) else 0)
                b.face((prev[j-1],prev[j],row[j],row[j-1]),m)
        prev=row
    b.face(prev,2)
    return b.mesh('Blade',mats,root,False)

def walnut():
    s=Shader('Oiled walnut','5A3A28')
    x,y,z=s.sep()
    grainvec=s.pack(x,s.mul(.124,y),z)
    band=s.noise(4.6,4,.57,v=grainvec,dist=.47,title='Heartwood')
    pores=s.noise(.75,3,.5,v=grainvec)
    n=s.noise(21,3,.61)
    wood=s.ramp(band,[(.18,'351B10'),(.44,'57301C'),(.59,'794B2F'),(.76,'A26A44')])
    finish=s.mix(wood,s.mad(pores,.62,.65),1.,'MULTIPLY')
    # Thumb polish behind the ferrule, end darkened in the block.
    rub=s.remap(y,-116,-91)
    s.set('Base Color',s.mix(finish,'37180E',s.remap(y,-163,-175,0,.36)))
    s.set('Roughness',s.sub(s.remap(n,.21,.74,.49,.32),s.mul(.11,rub)))
    s.set('Coat Weight',s.mad(rub,.1,.09))
    s.set('Coat Roughness',.232)
    s.bump(s.add(band,s.mul(pores,.72)),.091,.72,coat=True)
    return s.finish()

def ferrule():
    s=Shader('Aged brass','C79A3E',.3,.92)
    x,y,z=s.sep()
    n=s.noise(7.9,4,.62,dist=.33,title='Tarnish')
    t=s.noise(1.18,2,.55)
    # Fine turning marks on the end grain run concentrically around the tang.
    rad=s.vec('LENGTH',s.pack(x,0.,s.mul(s.sub(z,27.),.928)))
    end=s.remap(y,-75.32,-74.95)
    around=s.noise(.27,2,.53,v=s.pack(s.mul(x,.14),rad,s.mul(z,.09)))
    tool=s.noise(.32,2,.51,v=s.pack(s.mul(x,.134),y,s.mul(z,.134)))
    turn=s.add(tool,s.mul(s.sub(around,tool),end))
    hit=s.add(y,s.mad(t,1.63,-.8))
    burnish=s.mul(s.remap(hit,-76.9,-75.3),s.remap(n,.24,.66,.18,1.))
    dark=s.remap(y,-86.,-89.1,0,.73)
    col=s.ramp(n,[(.2,'643B15'),(.44,'B2813D'),(.63,'D4AB6D'),(.77,'E5C594')])
    rim=s.remap(rad,9.3,11.47)
    thin=s.mul(burnish,s.mad(rim,.88,.09))
    col=s.mix(col,'F3DBA6',s.mul(.87,thin))
    col=s.mix(col,'49321A',dark)
    # Old black cement beside the slotted heel, a dark crescent of
    # verdigris on the less handled side and a well-polished front lip.
    joint=s.remap(s.add(s.ab(x),s.mad(t,1.,-.5)),1.3,2.34,1.,0.)
    pit=s.remap(s.add(t,s.mad(n,.75,-.375)),.576,.706)
    bloom=s.mul(pit,s.mul(end,s.remap(x,1.6,7.8,.62,.19)))
    col=s.mix(col,'49594A',bloom)
    col=s.mix(col,'3E240F',s.mul(end,joint))
    s.set('Base Color',s.mix(col,s.mad(turn,1.04,.466),1.,'MULTIPLY'))
    s.set('Roughness',s.sub(s.remap(n,.26,.69,.514,.235),s.mul(.109,thin)))
    normal=s.bump(n,.113,.47)
    s.bump(s.sub(s.add(turn,s.mul(.52,t)),s.mul(3.,bloom)),.022,.78,normal)
    return s.finish()

def hilt(root):
    wood=walnut()
    brass=ferrule()
    dark=material('Old joint','331F13',.61)
    # Y stations, X and Z radii, material, centre at height of handle.
    p=[(-175,7.1,8.2,0),(-174.5,10,11,0),(-173.2,11.39,12.70,0),(-172,12.1,13.15,0),
       (-169,12.24,13.3,0),(-162,11.96,13.17,0),(-145,11.59,12.8,0),
       (-125,12.,13.,0),(-108,11.93,12.94,0),(-98,11.50,12.55,0),(-90,11.8,12.6,0),
       (-89.5,11.72,12.5,0),(-89,11.5,12.32,2),(-75.-FERRULE_LEN,11.4,12.45,2),
       (-88,11.93,12.8,1),(-87,12.,12.96,1),(-86.8,11.86,12.83,1),(-86.57,11.86,12.83,1),
       (-86.3,12.01,12.93,1),(-78.81,12.05,12.81,1),(-78.42,11.94,12.66,1),
       (-78.16,11.94,12.66,1),(-77.98,12.05,12.82,1),(-76.,12.07,12.83,1),
       (-75.4,11.91,12.73,1),(-75.09,11.5,12.4,1),(-74.94,11.12,12.15,1)]
    b=Shell()
    for i,(y,w,h,m) in enumerate(p):
        row=b.ring((w*cos(t),y,1000*B.KNIFE_HANDLE[2]-h*sin(t)) for t in (tau*j/52 for j in range(52)))
        if i: b.span(prev,row,m)
        else: b.face(row[::-1],m)
        prev=row
    b.face(prev,1)
    b.mesh('Handle_and_ferrule',[wood,brass,dark],root)

def knife():
    root=rig('Knife',B.knife)
    blade(root)
    hilt(root)
