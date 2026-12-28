"""09 | Records of specific impacts on the two hero pressings.
Coordinates are horizontal and vertical millimetres on the unrolled panel.
Returns: heat oxidation, tooth of old chips, and debris (a wipe is negative).
The shader breaks the edges of these fields at finer scales.
"""
from math import exp,cos,sin,hypot,sqrt,pi
def bell(x):
    return exp(-x*x)
def clamp(t):
    return min(1.,max(0.,t))
def spot(u,v,x,y,r,h):
    return exp(-((u-x)/r)**2-((v-y)/h)**2)
def scar(u,v):
    a,b=u+49,v-49
    return .824*a+.567*b,.567*a-.824*b
def dent(u,v,w):
    # A glancing impact. A shallow folded channel runs out through the lip.
    q,t=scar(u,v)
    q+=.9*sin(t*.37)
    d=sqrt((q/7.7)**2+(t/10.7)**2)
    # Slight roll to the sides where the can split and folded inwards.
    split=1.73*bell((q+3.)/2.6)*bell((t-1)/12)
    crease=d+.046*sin(t*.73+q*.53)+.083*sin(t*.36)
    hit=-7.8*bell(crease)+1.67*bell((crease-1.36)*3.12)-split
    run=max(0,min(1,(t+3)*.11))
    furrow=(-2.67*bell(q/8)+1.39*bell((abs(q)-9)*.42))*run
    furrow+=.83*bell((q+8.4)/1.25)*bell((t-23)/16.)
    return (-5.1*(u/110)**2+.96*bell((v-96)*.075))+(hit+furrow)*w

def bite(u,v):
    # Lost section of the rolled brow, immediately above the right eye.
    end=19-14*(u+89*.908)/83.
    shoulder=bell((v-end)/11.)
    return shoulder*(2.3*bell((u+22.9)/6.73)+1.45*bell((u+26.4)/1.16)
                    +.73*bell((u+18.)/1.4)+.53*bell((u+32.2)/1.63))
def visor(u,v,edge):
    q,t=scar(u,v)
    # Temper colours beyond the oxidation, then soot in the depth.
    q+=1.35*sin(.33*t+.12*q)+.58*sin(.91*t)
    heat=1.013*spot(q,t,0,-2,20,23)
    heat=max(heat,.91*bell((q-2)/11)*clamp((t+7)/22),1.17*spot(q,t,0,5,12,25))
    heat=max(heat,.57*spot(u,v,2.5,53,5.2,10.3))
    heat*=1-.47*spot(q,t,-9,20,3,13)
    nick=1.22*spot(u,v,2,57,6.6,11)+.84*spot(u,v,3,43,3,6)
    nick=max(nick,1.13*spot(u,v,32,16,7.8,6),.58*spot(u,v,-6,9,8,10))
    nick=max(nick,.85*spot(u,v,-81,86,8,4),.57*spot(u,v,-101,66,5,14))
    # The socket at -87 was the leak. Dirt gathers round the old latch.
    dirt=.54*bell(edge/4.2)+.94*bell((abs(u)-93)/20)*bell((v-45)/21)
    dirt+=.58*spot(q,t,-15,4,13,31)+.38*spot(q,t,9,17,14,25)
    for x,y,k in ((-87,72,1.),(87,72,.69),(-95,31,.52),(95,31,.4)):
        d=y-v
        trail=bell((u-x+.03*d+.36*sin(.22*d))/(2.3+3*exp(-max(0,d)*.09)))
        dirt+=k*(.69*spot(u,v,x,y,9,10)+.98*trail*clamp(.72+d*.16)*exp(-max(0,d)*.052))
    # A curved, thumb-width wiped patch with a dirtier edge.
    radius=hypot(u-3,v+46)
    clean=bell((u-48)/47)*(bell((radius-104)/13)-.32*bell((radius-89)/3))
    dirt+=.29*spot(u,v,-22,20,74,25)-.53*clean
    dirt+=.26*spot(u,v,27,48,87,53)+.43*spot(u,v,-51,67,36,19)
    dirt+=.32*spot(u,v,98,77,31,17)+.34*spot(u,v,47,14,56,14)
    loss=1.16*spot(u,v,48,43,3.9,2.8)+.84*spot(u,v,59,41,2.9,3.3)
    loss+=.72*spot(u,v,33.1,51,2.63,2.4)+.58*spot(u,v,-.6,77,6,1)
    return heat,nick,dirt,loss

def top_form(u,v,w):
    q=.91*(u+22)+.41*(v+20)
    t=.41*(u+22)-.91*(v+20)
    roll=1.64*clamp((abs(u)-87)/22)**2+.91*clamp((abs(v)-107)/16)**2
    bruise=.41*spot(u,v,-21,-48,62,24)+.74*spot(u,v,50,7,20,9)
    return -(1.21*spot(u,v,46,-49,20,17)+.78*spot(q,t,0.,0.,2.,9.)
             +1.1*spot(u,v,-90,-82,17,13)+roll+bruise)*w

def top(u,v,edge):
    # Knock through the zero and across the rim of the nine.
    heat=.87*spot(u,v,43,-46,9,17)
    heat=max(heat,.47*spot(u,v,-89,64,15,10),.63*spot(u,v,75,88,18,13))
    # A ragged border of scale round the upper screw, mainly on the run-out.
    heat=max(heat,1.07*spot(u,v,72,95,9.1,8.6))
    heat=max(heat,.71*spot(u,v,-28,-17,6.5,6.0),.86*spot(u,v,78,-101,11,7))
    nick=max(spot(u,v,-23,-17,10,6)*1.05,.68*spot(u,v,-14,-25,3.5,4.4),
             .7*spot(u,v,28,-59,13,3.9),.72*spot(u,v,38,-40,4,13),
             .83*spot(u,v,-84,80,9,10),.91*spot(u,v,-94,43,10,7),
             .8*spot(u,v,75,-80,7,9),.62*spot(u,v,73,95,8,6),
             .72*spot(u,v,-64,-91,14,3),.82*spot(u,v,102,-68,8,13))
    # The vent blew a shadow of fine brown dust across the lower lip. A
    # fingerprint-free patch is left where the thumb rolls over the edge.
    dirt=.7*bell(edge/5.8)+.46*spot(u,v,40,-96,19,24)+.54*spot(u,v,-34,-90,19,24)
    dirt+=.55*spot(u,v,48,16,30,13)+.27*spot(u,v,67,85,28,14)
    dirt+=.52*spot(u,v,-79,-99,20,13)-.31*spot(u,v,-61,-48,14,18)
    dirt+=.62*spot(u,v,-94,59,7,17)+.74*spot(u,v,-64,79,5,30)
    dirt+=.54*spot(u,v,40,-52,13,19)+.47*spot(u,v,-24,-23,8,12)
    dirt+=.42*spot(u,v,-98,-1,16,54)+.37*spot(u,v,109,36,15,47)
    dirt+=.31*bell((v-13)/5.2)*bell((u-9)/72.)
    dirt+=.42*spot(u,v,-49,-90,23,17)
    for x,y in ((-77,-96),(77,-96),(-67,99),(67,99)):
        dirt+=.79*spot(u,v,x,y,7,9)
        dirt+=.57*spot(u,v,x+.4,y-8,1.8,10)
    loss=1.23*spot(u,v,3,109.3,3.8,3.3)+2.92*spot(u,v,24,108,5,3)
    loss+=.9*spot(u,v,-13,107,3.6,3.4)+2.1*spot(u,v,-33,-15,6.5,4.7)
    loss+=.84*spot(u,v,47,-46,7,12)+1.2*spot(u,v,19,-67,5,3)
    return heat,nick,dirt,loss

# scores, in mm. Each centre is displaced below the two upturned shoulders.
# Wider oxide wash on old cuts. A few almost fresh cuts are still shiny.
VISOR_CUTS=[
  (-62,59,-27,14,.87,1.24,.65),(-57,58,-23,11,.48,1.08,.56),
  (-55,54,-30,24,.77,1.2,.72),(-60,47,-35,15,.36,.91,.23),
  (-53,46,-34,16,.41,1.12,.27),(-73,68,-54,56,.34,.95,.55),
  (-50,39,-26,9,.42,1.26,.11),(-49,41,-35,22,.57,1.36,.32),
  (-66,72,-60,66,.42,.92,.23),(-45,45,-28,15,.55,1.3,.1),
  (-73,52,-63,39,.24,1.04,.63),(57,32,81,47,.36,1.27,.63),
  (48,30,62,37,.29,.9,.06),(3,37,5,57,.55,1.25,.52),
  (-4,38,-12,17,.21,.8,.34),(13,56,10,43,.32,.73,.47),
  (30,21,41,28,.33,1.25,.34),(28,22,46,33,.22,.9,.24),
  (-85,81,-42,85,.21,.5,.0),(-25,90,-9,96,.48,.74,.26),
  (-69,43,-57,28,.39,.9,.38),(-61,42,-35,14,.52,1.26,.49),
  (-72,46,-53,29,.54,1.24,.76),(-58,39,-27,9,.66,1.31,.43),
  (-80,84,-77,56,.22,.8,.21),(-89,73,-89.4,55,.51,.83,.44),
  (61,71,60,57,.18,.46,.03),(29,13,44,26,.62,1.16,.56),
  (88,65,83,43,.26,.93,.26),(93,66,91,52,.39,.83,.61)]
LID_CUTS=[
  (-33,-46,-6,-24,.96,1.40,.27),(-38,-54,-27,-43,.46,.83,.6),
  (-31,-23,-17,-39,.48,1.27,.2),(-27,-22,-6,-42,.17,.95,.43),
  (-35,-16,-11,-19,.68,1.21,.78),(-27,-17,-19,-16,.66,1.3,.52),
  (-12,-26,-1,-23,.23,.9,.63),(-19,-47,-15,-67,.62,1.4,.75),
  (-18,-48,-17,-61,.27,.88,.43),(-47,-65,-51,-36,.43,1.14,.48),
  (-47,-57,-43,-30,.22,.51,.38),(-62,-68,-45,-38,.21,.95,.16),
  (26,-58,63,-37,.77,1.23,.47),(35,-55,52,-40,.54,1.23,.15),
  (36,-53,57,-37,.32,.84,.3),(37,-55,52,-43,.66,1.01,.52),
  (46,-53,60,-44,.31,1.13,.22),(51,-65,84,-28,.33,.94,.11),
  (57,-66,78,-48,.25,.68,.09),(48,-81,75,-62,.57,1.36,.08),
  (50,-83,65,-69,.29,1.04,.25),(-92,65,-81,78,.66,1.21,.37),
  (-99,61,-84,76,.21,.9,.31),(-82,-109,-79,-54,.51,.91,.59),
  (-73,-100,-79,-61,.29,.72,.37),(-42,-23,-23,-21,.38,.82,.62),
  (-98,-75,-77,-88,.86,1.16,.72),(-93,-76,-67,-91,.41,1.04,.52),
  (-74,81,-61,93,.63,1.16,.62),(-87,61,-67,79,.72,1.24,.67),
  (-25,-65,-8,-64,.49,.83,.38),(65,-88,86,-79,.68,1.13,.37),
  (71,-92,91,-83,.53,.95,.61),(62,-104,78,-95,.23,.77,.05)]

def flat(u,v,w):return 0.
def release(u,v,edge):
    # Habitual thumbnail on the right corner of the lever.
    return (.52*spot(u,v,-29,-99,8,12),
            max(.81*spot(u,v,15,-118,7,5),.75*spot(u,v,-32,-84,4,8)),
            .45*bell(edge/3.)+.56*spot(u,v,-26,-88,7,12)-.67*spot(u,v,8,-95,10,10))

KEY_CUTS=[(-18,-101,7,-120,.67,1.18,.33),(-11,-93,1,-98,.37,.94,.32),
          (-6,-113,6,-121,.36,.81,.48),(22,-112,33,-97,.45,1.17,.31)]

def chin_form(u,v,w):
    # Shallow raised centre of the stamping. Ding near the lockplate.
    return w*(1.82*bell(u/16)*bell((v+95)/15)-1.42*spot(u,v,16,-98,8,16))

def chin(u,v,edge):
    a,b=u-14,v+98
    z=.87*a+.5*b
    p=.5*a-.87*b
    heat=max(.98*spot(z,p,2,0,5,14),.69*spot(u,v,21,-116,10.8,7.8))
    nick=max(1.22*spot(u,v,14,-99,6,10),
             .88*spot(u,v,24,-116,6,7),.94*spot(u,v,-24,-119,7.8,3),
             .74*spot(u,v,-42,-98,6,6),.61*spot(u,v,-8,-64,9,4))
    dirt=.45*bell(edge/3.)+.72*spot(u,v,0,-66,7.5,8.3)
    dirt+=.62*spot(u,v,1.8,-73,2.8,12.8)
    dirt+=.7*spot(z,p,3,6,13,15)+.5*spot(abs(u),v,29,-90,12,14)
    return heat,nick,dirt

CHIN_CUTS=[(11,-81,24,-118,.69,1.25,.61),(13,-86,23,-107,.65,1.2,.32),
           (12,-83,19,-98,.43,.93,.54),(18,-98,22,-114,.51,1.14,.49),
           (10,-118,22,-106,.94,1.16,.77),(8,-113,27,-104,.39,.91,.23),
           (11,-111,28,-102,.46,.84,.25),(-38,-105,-24,-119,.48,.94,.05),
           (-41,-103,-33,-111,.67,1.05,.1),(-32,-112,-17,-121,.54,.86,.13),
           (-19,-77,1,-83,.24,1.1,.43),(4,-72,-8,-100,.24,.76,.03)]

def jaw(u,v,edge):
    # Two high teeth scraped to white steel. The gouge continues through
    # both bars. Unequal thinning at the nose and tail of the strike.
    a,b=abs(u)-79,v+78
    if u<0:
        nick=max(spot(a,b,0,0,3.4,9)*1.56,spot(a,b,10.6,.1,3.2,6.5)*1.19)
    else:nick=.57*spot(a,b,9.9,8,13,5)
    return 0.,max(nick,.54*spot(a,b,42,16,12,4)),.24*bell(edge/1.6)+.84*spot(a,b,-5,-24,5,6)
