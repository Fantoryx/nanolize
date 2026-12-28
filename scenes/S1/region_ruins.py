"""The southern tombs and shrine, the broken step and three yards.

Start with build() at the end. The plans below use local metres east,
north and above each base.py seat. Change a plan to change the silhouette.
The named schedules are also the counts. Scatter amounts are candidates
before grade checks and erosion. Keep the drop corridor and crest open.
Wall schedules give original centre lines. Gaps remove whole bond stones.
One point per stone. Unique shapes and the strata shader live in region_ruins_stone.
"""
import math
from math import cos, sin, pi, exp, hypot
from mathutils.noise import noise
import base
from region_ruins_stone import Works, Site, Deposit, ASHLAR, MASONRY, FIELD, SPALL, FLAKE

STEP_SEED = 7212
TOMB_SEED = 18483
SHRINE_SEED = 612
YARD_SEED = 1932
# edge offsets from base, level above footing, number of preserved beds
TIERS = ((0., 2.34, 6), (1.99, 4.47, 6), (4.35, 6.56, 5), (6.63, 8.50, 5))
# Local coordinates of roof subsidence and fallen corners. Signs are east, north.
TOMBS = (
    (( .8,  8.9, 1.30), (( 1, 1),)),
    ((-.7, -4.0, 2.12), ((-1, -1), (1, 1))),
    (( .5, -11.8, .89), (( 1, -1),)),
    ((-.1,  1.8, 1.53), ((-1, 1),)),
    ((1.5, 10.2, 1.96), ((-1, -1),)),
)
# The deep plan in the west, a broken forecourt and the trace of a broad east gate.
PARTITIONS = (
    (-20, -18, -20, 10, 3.1), (-20, 14, -20, 19, 2.5),
    (-29, -12, -20, -12, 2.3), (-29, -6, -23, -6, 3.2),
    (-29, 0, -20, 0, 3.0), (-29, 7, -22, 7, 2.6), (-29, 13, -20, 13, 2.9),
    (-12, -14, -12, 7, 2.9), (-12, 12, 15, 12, 1.9),
    (-19, -13, 12, -13, 2.1), (6, -19, 6, -13, 1.7),
    (15, 5, 15, 18, 2.9), (15, -14, 15, -3, 2.6), (16, 6, 29, 6, 2.1),
)
# Main yard first, then the two smaller enclosures from west to east.
CROSSWALLS = (
    ((-4, -7.3, -4, 3.2, 2.0), (-4, 3.2, 4, 3.2, 1.5), (5, -2, 5, 7.5, 2.3)),
    ((-2, -5.4, -2, 2, 1.6), (-2, 2, 3.6, 2, 1.1)),
    ((-6.6, -1, 2.5, -1, 1.6), (2.5, -1, 2.5, 5.6, 1.96)),
)
# From south side, counterclockwise: (wall, distance along its axis
# from the centre, half-width of missing section). +u is west on north face.
BREACHES = (
    ((0, 6., 1.3), (2, -1.8, 1.0), (3, -3., 1.3)),
    ((0, -.5, 1.15), (1, 1., 1.35)),
    ((2, 0., 1.2), (3, 1., 1.4)),
    ((0, 3.9, 2.0), (1, -.3, 2.7), (2, -11.2, 4.), (3, -8.7, 2.5)),
)
# x, y, horizontal radii and height. Ten court heaps, six tomb falls,
# and the two drifts banked against the north and west of the Step.
HEAPS = (
    ((-9.8, -3.6, 4.51, 5.15, 1.47), (8.6, 6.8, 4.5, 2.4, .98), (1.5, 1.9, 3.4, 3.75, .76)),
    ((-5, 2., 2.25, 4., 1.4), (5., -5., 3.3, 2.9, .83)),
    ((4.6, 3.3, 3.4, 2.85, 1.25), (-3., -1., 4., 3.2, .95)),
    ((-26, 10., 4., 5.1, 1.7), (14., -13.3, 6., 4., 1.4), (-14, 16, 6.2, 4., .9)),
)
THRESHOLDS = (
    ((6., -7.42, 0.), (-10.2, 3., pi/2)),
    ((-.5, -5.5, 0.), (6.37, 1., pi/2)),
    ((0., 5.47, 0.),),
    ((28.6, -.7, pi/2), (-20, 11.75, pi/2), (3.8, -19.25, 0.))
)
# Twenty-three stone outliers, apart from small spalls, at the edges of falls.
OUTLIERS = (
    ((-14.76, 3.19), (-7.96, 10.12), (12.31, -8.84)),
    ((-10.76, .01), (5.58, 9.10)),
    ((-3.87, -9.07), (3.81, 8.30)),
    ((33.0, -10.), (.93, 22.71), (-15.62, 23.17)),
    ((-18.02, 11.54), (-10., 16.25), (2.91, 15.99), (19.21, -3.47),
     (16.91, -10.75), (9.87, -18.17), (-11.27, -16.26)),
    ((9.06, 11.03), (-8.57, 19.1)), ((8.37, 2.8),), ((-5.11, -22.66),),
    ((-8.84, 3.42),), ((8.95, 13.68),),
)
HALF_PI = pi*.5

# Six strokes of undercut sand on the stepped ruin. The other two are on
# the battered tombs. Tier, face, bed, signed u, half length.
WASHED = (
    (0, 2, 2, -5.25, 2.3), (0, 3, 3, 6.1, 1.8), (1, 2, 3, 1.7, 2.2),
    (1, 3, 1, -4.5, 1.6), (2, 3, 2, 1.6, 2.4), (3, 2, 1, 4.6, 1.7)
)
STEP_SETTLING = (
    # x,y, radius x,y, total thickness at high spot, skew
    (10.65, 4.25, 10.0, 10.95, 5.37, -.25),  # east fan below the lost veneer
    (8.45, 10.8, 7.42, 5.5, 3.72, -.58),     # swept round the corner
    (-1.45, 12.55, 5.4, 3.55, 1.56, .31),
    (-12.5, 8.95, 4.55, 4.67, 2.14, -.2),
    (-12.78, -5.6, 5.7, 6.75, 1.7, .38),
    (7., -11.86, 6.84, 6.6, 2.22, -.5),
)
STEP_BED_DENSITY = .195
STEP_GRIT = 2960
STEP_RUBBLE = 5700
STEP_TOE = 2670

# Facing slabs slipping over the breaks. Positions are centres, following
# the old headers at the top of each slip. The last stones twist off the bed.
# x, y, length, depth, angle, tilt along the wall and amount of embedment.
SLIPS = (
    (-6.48, -.59, 1.31, .74, 1.62, -.03, .105),
    (-6.62, -1.93, 1.18, .77, 1.47, .03, .062),
    (-6.58, -3.07, .94, .75, 1.51, .19, .036),
    (-7.31, -.78, 1.05, .79, 1.83, .12, .011),
    (-7.51, -2.39, 1.27, .73, 1.37, -.09, .08),
    (-7.93, -3.46, .91, .78, 2.06, -.28, .02),
    (-8.34, -1.66, 1.12, .82, 1.16, -.33, .13),
    (-8.52, .27, 1.44, .67, 1.66, .14, .041),
    (-8.21, -2.77, .83, .72, .55, .13, .096),
    (-5.32, 9.51, 1.41, .86, -.19, .13, .04),
    (-4.03, 9.75, 1.09, .8, -.06, .14, .033),
    (-4.69, 10.33, 1.06, .87, .38, -.08, .13),
    ( .23, 11.75, 1.27, .78, -.05, .11, .051),
    (1.72, 11.87, 1.43, .86, -.04, -.07, .047),
    (2.63, 12.17, .9, .7, -.14, .08, .076),
    (1.43, 12.83, 1.15, .77, .36, .06, .08),
    ( .35, 12.63, 1.08, .87, .17, .38, .09),
    (8.61, 10.24, 1.04, .78, -.27, .19, .056),
    (9.84, 10.54, 1.31, .79, -.16, .08, .11),
    (11.04, 10.48, .91, .66, .06, .25, .01),
    (10.35, 11.43, 1.51, .61, .46, -.14, .04),
)

# Thin drifts cling to protected stretches between the broken courses.
# (centre local x,y, radii, original ledge z, maximum thickness)
STEP_DRIFTS = (
    (-12.27, 7.4, .91, 4.24, 2.34, .21), (-12.71, -6.87, .72, 4.33, 2.34, .23),
    (-10.37, 1.75, 1.19, 6.12, 4.47, .24), (-10.23, -8.12, .91, 1.42, 4.47, .22),
    (-7.96, 4.39, .86, 2.01, 6.56, .14), (-8.03, -3.61, .98, 3.81, 6.56, .265),
    (2.63, 12.49, 2.65, .97, 2.34, .16), (-6.43, 10.32, 3.44, 1.06, 4.47, .19),
    (2.47, -10.35, 5.21, 1.27, 4.47, .21), (-1.32, -8.02, 3.38, .74, 6.56, .29),
    (-4.65, 4.96, 2.11, 1.19, 8.50, .14), (2.1, -5.44, 3.39, .83, 8.50, .129),
)

# Southern Cemetery. The surviving roofs read as different plans, from a
# shallow single trough to a deep rectangular failure with bits of lining.
MOUTHS = (-11.84, -9.4, -5.6, -10.36, -6.6)
SURVIVING_LINTELS = (0, 3)
VENEER_LOSS = {0:(1, 3.7, 5.2), 1:(3, -3.15, 8.6), 4:(2, 1.2, 2.96)}
OPEN_BEDS = {2:(2, 2, -.63, 1.94), 3:(1, 3, 3.9, 3.38)}
ROOF_MEASURES = ( # half length, width, steepness at the shaft, drift
    (4.51, 2.33, .84, .46), (6.22, 3.35, 1.4, -.18), (2.86, 2.32, 1.52, .89),
    (4.55, 2.51, 1.47, .11), (4.18, 2.7, 1.09, -.22),
)
ROOF_DRIFTS = ( # axial strips of partly buried roof slabs
    ((-3.3, -16., 4.), (0., -7., 1.7), (2.48, -16., -9.)),
    ((1.74, 9.43, 13.), (-3., -17.1, -10.1)),
    ((-2.8, -6., 14.), (1.4, 2.1, 12.5)),
    ((1.79, -15., -6.1), (-3., 4., 11.5)),
    ((-3.35, -9.3, 4.),)
)
TOMB_FILLS = (782, 1076, 497, 752, 1140)
TOMB_SPACING = .32
# Fallen lengths of facing. Run-out, total height, shear and loose rock
# count for each corner. A short high fall and a broad low fall stay distinct.
TOMB_SCREE = (
    ((4.34, 7.25, .74, .16, 520),),
    ((4.85, 5.03, .77, -.26, 496), (5.18, 6.92, .62, .41, 585)),
    ((5.31, 4.83, .57, -.32, 348),),
    ((3.82, 8.53, .82, .29, 445),),
    ((5.52, 7.15, .63, .33, 588),)
)
TOMB_WALL_LITTER = 740
# Pairs of trapped fragments at the foot of the east wall. Keep the worn
# approach to the chapel clear even at the widest beds.
TOMB_SKIRTS = (
    ((1.6, 3.62, 24), (8.69, 2.56, 31)),
    ((-16.6, 2.54, 21), (10.71, 4.26, 27)),
    ((-12.33, 3.26, 28), (9.76, 4.51, 19)),
    ((-15.27, 2., 31), (-2.76, 1.87, 25), (5.24, 2.88, 8), (14.2, 3.81, 30)),
    ((-1.72, 1.7, 16), (14., 3.18, 25)),
)
# A few slipped stretches along the lower beds. Local east wall coordinate,
# length of accumulation either side, depth of the drift over the bottom bed.
TOMB_TOES = (
    ((-15.62, 2.87, .52), (3.6, 5.49, .82)),
    ((-4.14, 3.47, .43), (12.22, 5.36, .71)),
    ((-11.4, 3.76, .46), (9.52, 4.06, .56)),
    ((-16.21, 3.46, .76), (-6.24, 2.12, .31), (3.41, 5.7, .86)),
    ((.26, 3.43, .46), (15.3, 6.2, .56)),
)

# Each profile is a level in the old bond, not a height above the talus.
# A higher, thick L survives near the centre of the main enclosure.
COURT_THICKNESS = (1.61, 1.51, 1.36, 2.16)
COURT_APRONS = ((-14.8, -11.58, 14.68, 9.7),
                (-10.3, -9.47, 8.05, 9.54), (-8.02, -9., 10.05, 8.53),
                (-31.95, -21.92, 32.84, 22.88))
COURT_SPACING = (.161, .191, .187, .426)
COURT_DRESSING = (1960, 885, 947, 2146)
COURT_VENTS = ( # Small accumulations at returns and the centres of stripped walls
    ((3.8, -5., 4., 4.75, .58), (6.9, 1., 3., 3.65, .7)),
    ((2., -1.6, 4., 3., .75),), ((-4., 2., 2.8, 4., .52),),
    ((-16., 2., 5., 9., .64), (18., -1., 8., 6., .57)),
)

# Exposed places along the west heels and the high broken return. Banks
# of small chips follow the windward side of the rubble round the ends.
YARD_SPALLS = (
    ((-12.16, -4.3, 1.95, 3.8, 142), (-10.79, -6.35, 2.8, 2.2, 54),
     (-11.94, 5.47, 1.5, 1.7, 74), (10.6, -7.6, 1.74, 2.46, 104)),
    ((-7.38, 2.46, 2.47, 3.12, 138), (3.15, 5.81, 3., 1.6, 83)),
    ((6.44, 5.74, 2.71, 2.42, 99), (-6.11, -3.51, 1.5, 3.61, 101)),
    ((-20., 17., 3., 3.5, 81), (20.5, 3.7, 5., 2., 38), (-27., 6.5, 4., 3., 30)),
)
# Large tilted masonry still rooted in the south-east corner and the west return.
YARD_CORNER = (
    (10.52, -7.41, 2.58, 1.41, .97, .59, .03),
    (10.11, -6.47, 2.27, 1.12, .85, .51, 1.32),
    (10.99, -6.17, 1.83, 1.34, 1.01, .53, 1.69),
    (10.95, -7.14, 1.34, 1.21, .98, .55, 1.38),
    (11.56, -7.18, .42, 1.22, .71, .81, 1.19),
    (-10.64, -4.34, 1.88, 1.36, .84, .46, 1.57),
    (-11.1, -4.83, 1.51, 1.43, .81, .42, 1.26),
    (-11.23, -4.06, .96, 1.25, .69, .93, 1.82),
    (-11.85, -3.83, .88, 1.34, .63, .44, 1.32),
)

# Tomb courses are fractions of each seat height.
TOMB_ROWS = (.196, .155, .203, .144, .158, .144)

# Pier base and gate pier centres and surviving heights.
SHRINE_PIERS = (
    (-6.7, -8.8, 2.24), (-6.7, -3., 1.49), (-6.7, 7.9, 2.68), (-1.1, 8., 1.51),
    (4.3, 8., 1.86), (9.76, 7.93, .64), (9.76, 2.28, 1.92), (9.76, -8.8, .51)
)
SHRINE_JAMBS = ((27., 3.34, 3.28), (27., -4.6, 3.35), (14.15, 4.06, 2.74), (14.04, -3.43, 2.04))
SHRINE_PAVING_ROWS = 6



# Coordinate and density functions

def local(face, u, r):
    """Rotate the coordinates of the south side onto each other face."""
    return ((u, -r), (r, u), (-u, r), (-r, -u))[face]


def bell(x, y, a, b, rx, ry):
    return exp(-((x-a)/rx)**2-((y-b)/ry)**2)


def edges(a, b, w, rng):
    """Variable-length beds. Close residuals with a long block."""
    while a < b-.025:
        u = a+w*rng.uniform(.56, 1.39)
        if u > b-.52*w:
            u = b
        yield .5*(a+u), u-a
        a = u


def grit(x, y, k, band=1.723):
    return noise((x*k, y*k, band))


def crush(x, y, a, b, rx, ry, h, skew=0.):
    """Height of a long tail of scree sheared by the old face."""
    u = x-a
    v = y-b
    return h*max(0., 1.-hypot((u+v*skew)/rx, v/ry))


# The stepped ruin

def bite(x, y, i, r):
    # The joints on the NE corner have let go almost down to the next
    # platform. The two other faults are shallower and staggered.
    ne = bell(x, y, r-1.45, r-1.18, 4.83, 3.76)
    ea = bell(x, y, r, .66, 3.2, 4.6)
    nn = bell(x, y, -2.2+.83*i, r, 2.35+.66*i, 3.08)
    ws = bell(x, y, -r, -4.8+i, 3.25, 2.3+.31*i)
    ss = bell(x, y, 3.2, -r, 4.5, 3.31)
    nw = bell(x, y, -r+.31, r-1.6, 2.47, 4.16)
    damage = (2.45*ne+.94*ea+(.59+.31*i)*nn+
            (.63, 1.74, .64, 1.83)[i]*ws+(.83, .48, 1.23, .66)[i]*ss+
            (.89, .08, 1.76, .19)[i]*nw)
    weather = .48*grit(x, y, .35, i+2.4)+.29*grit(x, y, 1.26, i+.35)
    return max(.015, damage+.095+weather*(.54+.56*min(1., damage)))


def pit(x, y):
    """Deep ragged scar, extending below the top tier into older fill."""
    q = .77*grit(x, y, .37)+.38*grit(x, y, 1.18)
    u = (x-.55+.24*y)/3.43
    v = (y+.87-.13*x)/3.08
    d = (u**4+v**4)**.25+.29*q
    depth = (2.72+.42*q)*base.ease((1.41-d)/.91)
    depth += 1.14*bell(x, y, -1.35, .15, 1.85, 1.54)
    depth += .89*bell(x, y, .54, 3.38, 1.25, 3.)
    return depth


def step_core(s):
    # Set all four levels in a continuous mass. The inner rubble is carried
    # almost up to the dressings, then descends into the single open mouth.
    def profile(x, y):
        m = max(abs(x), abs(y))
        deep = grit(x, y, .17)
        mid = grit(x, y, .61)
        small = grit(x, y, 2.85)
        rough = .42*deep+.23*mid+.17*small
        floor = s.z(x, y) if m > 13.45 else 0
        top = floor-.36
        for i, (off, h, n) in enumerate(TIERS):
            r = s.w*.5-off
            if m > r+.21: break
            damage = bite(x, y, i, r)
            eroded_edge = r-.79+rough*.42-.28*damage
            z = h-damage-.295-4.85*max(0., m-eroded_edge)+rough*.67
            top = max(top, z)
        hole = pit(x, y) if m < 7.2 else 0.
        top -= hole
        fall = max(crush(x, y, *p) for p in STEP_SETTLING)
        # The NE fan thins away in scallops across the horns of the apron.
        # Wind has eaten into the outer edge of the north drift.
        shore = 16.28+.59*grit(x, y, .33)+.26*mid
        crop = base.ease((shore-y)/2.12)
        # Fines packed around the toe. Most is buried.
        foot = max(0., .39+.93*deep+.55*mid-.41*max(0., m-13.69))
        foot *= base.ease((16.32-m)/1.54)
        embankment = floor-.125+max(fall*(.98+.15*mid), foot)*crop+(rough+.235*small)*base.ease(.1+fall+foot)
        final = max(embankment, top)
        stain = .063+.56*deep+.24*mid
        if embankment > top:
            stain += 1.56*base.ease(1.-max(0., final-floor)/.92)
        stain -= .62*base.ease(hole/2.38)
        return final, max(-.78, stain)
    return Deposit(s, (-19.7, -19.3, 21.8, 16.92), STEP_BED_DENSITY, profile)


def step_courses(s, fill):
    U = s.U
    z0 = 0.
    for i, (off, level, n) in enumerate(TIERS):
        half = s.w*.5-off
        # Unequal beds within a tier, a shared level at each turn of the bond.
        heights = [U(.74, 1.22) for _ in range(n)]
        rows = [(level-z0)*h/sum(heights) for h in heights]
        for side in range(4):
            yaw = side*HALF_PI
            bed = z0
            for k, rh in enumerate(rows):
                low = bed
                bed += rh
                r = half-.117*(low-z0)-.39
                end = r+.39-(.765 if (side+k)%2 else 0)
                for u, w in edges(-end, end, .77 if i < 2 else .74, s.rng):
                    x, y = local(side, u, r)
                    loss = bite(x, y, i, half)
                    if i == 3:
                        loss += pit(x, y)
                    margin = level-loss-low
                    if margin < rh*U(.25, .68): continue
                    # A few open bed seams have lost all the original packing.
                    bare = any((i, side, k) == (a, b, c) and abs(u-d) < l for a, b, c, d, l in WASHED)
                    wear = base.ease((loss+.32)/(margin+.54))
                    if margin < 1.4*rh and U(0, 1) < .12+.29*wear:
                        continue
                    shift = -.16 if bare else 0.
                    shift += U(-.055, .047)+U(-.15, .17)*wear
                    x, y = local(side, u, r+shift)
                    h = rh+U(-.019, .028)
                    drop = .18*(k == 0)+.103*(k == 0 and i == 0)
                    dk = .18*wear+.05
                    stain = (-.18 if k == 0 else .035)+.39*grit(x, y, .34)+.19*grit(x, y, 1., i+1.)
                    if bare:
                        h -= .085
                        stain -= .13
                    if margin < rh*1.85:
                        h *= U(.71, 1.1)
                        dk += .074
                    # A split stone occupies the same bed as its neighbours.
                    # Both pieces stay local to this stretcher.
                    bottom = low
                    if (k+side)%2 and w > .71 and h > .355 and .55 < grit(u, 1.*k, .43)+.35:
                        s.stone(x, y, low+h*.24-drop*.5, w, .843, h*.51+drop, yaw+U(-.068, .058),
                                MASONRY, -.028, .048, .02)
                        bottom += .45*h
                        h *= .55
                        drop = 0.
                    s.stone(x, y, bottom+(h-drop)*.5, w+U(-.026, .014), U(.75, .999), h+drop,
                            yaw+U(-dk, dk)*.5, MASONRY if U(0, 1) > .12*wear else FIELD,
                            U(-1, .89)*dk-.036, U(-1, 1)*dk*.69, stain)
            # Backs of facing stones coming up through the powdered limestone.
            for q in range(4 if i == 3 else 2):
                radius = half-1.41-q*.675
                for u, w in edges(-radius-.28, radius+.28, .865, s.rng):
                    x, y = local(side, u, radius+U(-.078, .078))
                    z, normal = fill.hit(x, y, 0.)
                    if abs(z-level) > .87 or normal.z < .66:
                        continue
                    frail = grit(x, y, .21, i+.71)+.22*grit(x, y, .74)
                    if U(.07, .82) > frail+.39:
                        continue
                    ax = U(-.17, .17)
                    ay = U(-.18, .18)
                    s.stone(x, y, z+U(-.137, .106), w-.033, U(.58, .81), .39,
                            yaw+U(-.122, .088), MASONRY, ax, ay, .42*frail)
        z0 = level


def shaft_lining(s, fill):
    """A corner of the throat, broken and slumped back into the shaft."""
    U = s.U
    # Far wall and short return, seen from the north-west.
    for j in range(5):
        z = 5.23+.39*j
        x0 = (-.26, -.75, -.78, .21, 1.13)[j]
        y = -2.62-.16*j
        for x, w in edges(x0, 3.15+.13*j, .88, s.rng):
            if z < fill.hit(x, y)[0]-.62:
                continue
            s.stone(x, y, z, w, .94, .47, U(-.037, .088), MASONRY, -.055, .049, -.215)
        for a, w in edges(y+.38, 1.26-j*.33, .705, s.rng):
            s.stone(3.47+j*.09, a, z, w, .93, .42, HALF_PI+U(-.08, .066), MASONRY, .12, .04, -.29)
    # Fallen facing stones bridging loose chert. A few stand up on end.
    for x, y, w, d, h, rot, rx, ry in (
            (-1.7, 2.4, 1.33, .86, .33, .53, .34, .55),
            (.25, -1.36, 1.7, .83, .36, 1.27, -.47, .12),
            (3.15, 1.3, 1.9, .68, .57, .68, .21, -.8),
            (-2.8, -4.42, 1.22, .6, .58, -.31, -.3, -.44),
            (.6, 3.6, 1.35, .84, .58, .77, -.42, -.83),
            (-1., -2.6, 1.18, .86, .4, -.24, -.73, .47),
            (6.93, 1.86, 1.3, .62, .39, 1.74, -.39, -.19)):
        z, _ = fill.hit(x, y)
        s.stone(x, y, z+h*.24, w, d, h, rot, MASONRY, rx, ry, .09)


def toe_fines(s, fill, bb, sources, count):
    """Pocket deposits. Scatter tails taper to angular hand-sized stones.
    A broad area of intact footing sends little to the foot of the wall.
    """
    U = s.U
    for _ in range(count):
        x, y, rx, ry, _, shear = s.rng.choice(sources)
        th = U(-pi, pi)
        r = U(.5, 1.34)
        v = r*ry*sin(th)
        x += r*rx*cos(th)-shear*v
        y += v
        if not (bb[0] < x < bb[2] and bb[1] < y < bb[3]): continue
        if U(0, 1) > .63+grit(x, y, .66):
            continue
        if y > 14.1 and grit(x, y, .66) < .38*(y-15.8):
            continue
        w = U(.074, .248)
        fill.shed(x, y, w, U(-.16, .41))
        for i in range(s.rng.choice((0, 0, 1, 2, 4))):
            j, k = x+U(-.315, .315), y+U(-.26, .24)
            fill.shed(j, k, w*U(.32, .87), U(-.086, .386), SPALL)


def step_slips(s, fill):
    U = s.U
    for x, y, w, d, theta, lift, sink in SLIPS:
        z, n = fill.hit(x, y)
        c, b = cos(theta), sin(theta)
        rx = math.atan2(b*n.x-c*n.y, n.z)
        ry = math.atan2(c*n.x+b*n.y, n.z)
        s.stone(x, y, z-sink, w, d, U(.31, .57), theta, MASONRY, .87*rx+U(-.17, .13),
                .62*ry+lift, U(.16, .49))
        for _ in range(s.rng.randrange(7, 21)):
            a, h = U(-.86, .86)*w, U(-.85, .85)*d
            fill.shed(x+c*a-b*h, y+b*a+c*h, U(.083, .266))
    # One heavy capstone at the original level, half out of the southwest shoulder.
    s.stone(-5.61, -5.44, s.h-.168, 1.38, .843, .57, .017, MASONRY, -.02, .06, .058)


def backing(s, fill):
    """Exposed rough pack behind the lost west facing. One of its beds
    has fractured along its length. The lower half slides down the ramp.
    """
    U = s.U
    for k, (x, start, end) in enumerate(((-6., -2.66, -.82), (-5.87, -3.52, .49),
                                      (-5.49, -3.26, .31), (-5.05, -2.52, .24))):
        for y, w in edges(start, end, .738, s.rng):
            a = x+U(-.094, .056)
            z = 6.15+.356*k+.08*(y+1.)
            s.stone(a, y, z, .87, w, .391, U(-.116, .116),
                    MASONRY if U(.11, .92) > .35 else FIELD, U(-.16, .071),
                    -.23+U(-.17, .17), U(-.29, .19))
    # A small wedge of core, sheared off the northwest foot.
    for x, y, w, d, az in ((-14.22, 14.55, .87, .61, 1.38), (-14.66, 14.58, .5, .72, .38),
                       (-13.95, 15.1, .61, .38, -.27), (-13.52, 14.32, .64, .51, .45)):
        s.stone(x, y, .26, w, d, .49, az, MASONRY, U(-.24, .42), U(-.62, .49), U(.09, .36))
    for x, y, rx, ry, count in ((-14.12, 14.69, 2.76, 1.44, 238), (-15.1, 12.82, .86, .74, 40),
                            (-5.29, -1.75, 1.51, 3., 176), (-4.85, -3.88, .86, .68, 32)):
        for j in range(count):
            angle = U(-pi, pi)
            r = U(0., 1.)**.64
            a, b = x+rx*r*cos(angle), y+ry*r*sin(angle)
            if grit(a, b, .62) < -.21:
                continue
            w = U(.16, .53 if x > -8. else .41)*(1.-r*.55)
            fill.shed(a, b, w, U(-.19, .46))


def step_tone(s, course_end):
    """The core stone and its talus have more dark crust than the worked edges.
    Related stones weather alike along a length of wall. Dust accumulates
    in broad, low pockets between ledges, washing out the small chips there.
    """
    for j, (x, y, z) in enumerate(s.xyz):
        bed = grit(x, y, .154, 1.35)
        mottling = grit(x, y, .41, z*.143)
        frost = .32*bed+.143*mottling
        tone = s.stain[j]
        m = max(abs(x), abs(y))
        # A shallow shelf of lime, interrupted by slipped and wind-scoured
        # areas. Keep the aggregate in the shaft and the east fall brown.
        top = z+.45*s.size[3*j+2]
        shelf = tread(s, x, y, top)
        cloud = base.clamp(.63+grit(x,y,.27,2.31)+.38*mottling)
        s.lime[j] = shelf*(.227+.412*cloud)
        if j < course_end:
            # The pale edges are mostly remnants of the top headers.
            exposed = max(base.ease((.565-abs(z-h+.18))/.42) for _, h, _ in TIERS)
            tone = .7*tone+frost-.102+.128*exposed+.114*shelf
        else:
            tail = base.ease((m-13.)*.48)
            tone = .42*tone+frost-.286+.28*tail+.23*shelf
        # The intact courses on the south shoulder show the older crust.
        # Interrupt the pale capping where the outer skin still survives.
        if y < -5.6 and z > 3.6:
            crust = max(bell(x,y,-4.17,-8.68,2.78,2.57),
                        bell(x,y,-9.72,-10.32,1.86,2.96))
            crust *= base.clamp(.74+1.12*mottling+.48*bed)
            s.lime[j] *= 1.-.84*crust
            tone -= .241*crust
        s.stain[j] = max(-.595, min(.51, tone))


def tread(s, x, y, z):
    """Dust on exposed bed surfaces. Follow the setback, even at a corner."""
    r = max(abs(x),abs(y))
    if r < 4. or r > 14.34 or z < 1.37:
        return 0.
    # The eastern side has mostly lost its original surface to the fan.
    intact = 1.-.87*base.ease((x-2.)*.14)
    bank = .58+.42*base.ease((-x-2.)*.2)
    for off, level, _ in TIERS:
        u = .5*s.w-off-r
        if -.32 < u < 2.71 and level-1.07 < z < level+.32:
            a = base.ease((z-level+1.07)/.756)*base.ease((level+.32-z)/.24)
            b = base.ease((u+.32)/.59)*base.ease((2.71-u)/.94)
            return intact*bank*a*b
    return 0.


def step_drifts(s):
    """Sand reaches the backs of the facing stones first. Add a mantle
    after the tumbled blocks land, then check seating on its actual skin."""
    for k, (x, y, z) in enumerate(s.v):
        if z < .9:
            continue
        shelf = tread(s, x, y, z+.12)
        cloud = base.clamp(.68+grit(x,y,.27,2.31)+.36*grit(x,y,.86))
        a = shelf*(.27+.47*cloud)
        t = .176*a
        for cx, cy, rx, ry, level, h in STEP_DRIFTS:
            dz = abs(z-level+.49)
            if dz > .6 or abs(x-cx) > 1.56*rx or abs(y-cy) > 1.59*ry: continue
            w = .58*grit(x, y, .66)+.217*grit(x, y, 2.6)
            weight = base.ease((.64-dz)/.44)*base.ease(bell(x, y, cx, cy, rx, ry)*1.19-.068+w)
            t = max(t, h*weight)
            a = max(a, .76*weight)
        if t > 0:
            s.v[k] = (x, y, z+t)
            s.silt[k] = max(s.silt[k], a)


def shelf_chips(s):
    """Small concentrations in the lee of broken headers and at the shaft.

    Sample the final course tops. Keep long stretches clear where the beds
    are intact. Slide thin scales into the depressions between stones.
    """
    U = s.U
    def select(x,y,z,w,d,h):
        return z > 1.45 and w > .32
    hull = s.top_surface(select)
    # Tier, side, start and end of broken masonry, number of groups.
    patches = ((0, 3, -11., -7.2, 18), (0, 3, .8, 6.76, 22),
               (1, 3, -7.3, .33, 39), (1, 3, 4.29, 9.34, 25),
               (2, 3, -6.84, -3.22, 21), (2, 3, -1.2, 5.45, 44),
               (0, 2, -6.32, 1.43, 24), (0, 2, 5.13, 11.54, 33),
               (1, 2, -1.43, 4.57, 43), (2, 2, 3.45, 8.15, 33),
               (3, 2, -3.62, 1.42, 27), (3, 0, -6.54, 4.72, 52),
               (3, 1, -5.47, 5.7, 46), (3, 3, -6.14, 6.27, 57),
               (2, 0, -7.67, -5.24, 20), (2, 0, -2.52, .58, 17),
               (1, 0, -8.87, -4.92, 16))
    used = {}
    for tier,face,left,right,n in patches:
        off,level,_ = TIERS[tier]
        for _ in range(n):
            u = U(left,right)
            r = .5*s.w-off-U(.25,2.16 if tier<3 else 3.85)
            flake = U(.18,.47)
            trail = U(-.83,.83)
            for j in range(s.rng.randint(2,7)):
                v = U(-1,1)
                x,y = local(face,u+v*.72,r+trail*v+U(-.29,.29))
                p,norm,_,_ = hull.ray_cast((x,y,11.), (0,0,-1))
                if p is None or norm.z < .68 or not level-1.62 < p.z < level+.07:
                    continue
                w = flake*U(.36,.95)*(1-.45*abs(v))
                h,d = w*U(.18,.49), w*U(.41,.87)
                if p.z+.79*h > s.h-.024 or w < .083:
                    continue
                key = (int((x+20)*5.), int((y+20)*5.))
                if key in used:
                    continue
                used[key] = True
                yaw = U(-pi,pi)
                rx = math.atan2(sin(yaw)*norm.x-cos(yaw)*norm.y,norm.z)
                ry = math.atan2(cos(yaw)*norm.x+sin(yaw)*norm.y,norm.z)
                shape = FLAKE if j in (0,1,4) else SPALL
                s.stone(x,y,p.z+.184*h,w,d,h,yaw,shape,rx+U(-.14,.14),ry+U(-.13,.13),U(-.43,.24))
                s.lime[-1] = U(.04,.21)


def step(work):
    s = Site(work, 'Step', base.STEP, STEP_SEED)
    U = s.U
    fill = step_core(s)
    step_courses(s, fill)
    course_end = len(s.xyz)
    # Rills and lenses of angular spall run across the terraces. Keep tracts
    # of bare coping between drifts. The trench head has a few fallen slabs.
    for _ in range(STEP_RUBBLE):
        x, y = U(-14.12, 14.12), U(-14.12, 14.12)
        m = max(abs(x), abs(y))
        under = pit(x, y) if m < 7. else 0.
        if U(0, 1) > .65+.57*grit(x, y, .3)+.24*under:
            continue
        if m < 7.:
            w = U(.16, .76)*U(.54, 1.)
        else:
            w = U(.1, .63)*U(.66, 1.)
        fill.shed(x, y, w, -.22*base.ease(under*.63))
    for _ in range(STEP_TOE):
        i = s.rng.choices(range(len(STEP_SETTLING)), weights=(12, 5, 2, 3, 3, 2))[0]
        x, y, rx, ry, h, skew = STEP_SETTLING[i]
        a = U(0, pi*2)
        d = U(.18, 1.2)**.73
        v = d*ry*sin(a)
        x += d*rx*cos(a)-skew*v
        y += v
        if y > 16.4 or x > 21.54 or y < -19.:
            continue
        if y > 15.7+.94*grit(x, y, .45)+.54*grit(x, y, .86):
            continue
        w = U(.28, .98)*(.98-.48*d)
        if U(0, 1) < .115:
            w *= 1.63
        fill.shed(x, y, w, U(-.14, .07))
    for x, y in OUTLIERS[4]:
        fill.shed(x, y, U(.75, 1.26), kind=MASONRY)
    shaft_lining(s, fill)
    toe_fines(s, fill, (-19.2, -18.9, 21.44, 16.5), STEP_SETTLING, STEP_GRIT)
    step_slips(s, fill)
    backing(s, fill)
    step_tone(s, course_end)
    step_drifts(s)
    s.finish(shelf_chips)


# The cemetery

def stripped(i, side, u):
    zone = VENEER_LOSS.get(i)
    if zone is None or side != zone[0]:
        return 0.
    return base.ease((1.28-abs(u-zone[1])/zone[2])/.67)


def living_edge(i, x, y):
    """How much of the high core survives below the lost facings."""
    n = grit(x, y, .24, i+2.4)
    taper = max(0., min(1., (max(abs(x)/5.22, abs(y)/19.)-.6)*3.4))
    breaks = sum(bell(x, y, sx*4.72, sy*18.38, 4.92, 8.08) for sx, sy in TOMBS[i][1])
    if i in VENEER_LOSS:
        side, u, l = VENEER_LOSS[i]
        nib = bell(x, y, *local(side, u, 5.3 if side%2 else 19.), *((2.8, l) if side%2 else (l, 4.1)))
    else:
        nib = 0.
    return min(.967, max(.0, .85*breaks+.31*nib+.08*taper+taper*.22*n+.067*grit(x, y, .68)))


def roof_sag(i, x, y):
    (a, b, drop), _ = TOMBS[i]
    l, w, t, _ = ROOF_MEASURES[i]
    x += .36*grit(x, y, .56, i+1.31)
    u = abs(x-a)/w
    v = abs(y-b)/l
    d = (u**6+v**6)**(1/6)
    return drop*base.ease((1.33-d)*t)


def tomb_core(s, i):
    x0, y0 = s.w*.5, s.d*.5
    door = MOUTHS[i]
    falls = [(a*4.86, b*18.64, rx, ry, s.h*ht, shear*a*b)
           for (a, b), (rx, ry, ht, shear, _) in zip(TOMBS[i][1], TOMB_SCREE[i])]
    def profile(x, y):
        ground = s.z(x, y)
        slow = grit(x, y, .175, i+1.4)
        n = grit(x, y, .77)
        r = grit(x, y, 1.85)
        weather = .23*slow+.152*n+.085*r
        sag = roof_sag(i, x, y)
        lost_top = living_edge(i, x, y)
        h = s.h-.398-sag-s.h*lost_top+weather
        edge = max(abs(x)-x0, abs(y)-y0)
        # The cupboard-like chapel recess goes behind the two projecting
        # uprights. An offset blind return keeps the back out of direct sun.
        hollow = x > 1.01 and abs(y-door-.095*(x0-x)) < 1.09
        if hollow:
            h = .025+.16*weather
        cap = min(h, (-edge-.49)*3.71+weather)
        mound = max(crush(x+.65*n, y+.894*slow, *p) for p in falls)
        # Low sills of scree except on the clear, east-side path.
        windward = .12+.42*base.ease((y+20.)/36.)+.59*slow+.176*n
        if x > 4.6:
            windward += .49*max(bell(x, y, 5.61, t, 1.32, l*.81) for t, l, _ in TOMB_SKIRTS[i])
            windward -= .087+(.11*grit(y, i, .19))
        foot = windward+.64*lost_top-.51*max(0., edge)+.19*weather
        if x > 4.8:
            # Most of the dropped facing lies against the bottom course,
            # leaving only low tongues of packed gravel in the passage.
            bank = max(bell(x+.32*n, y+.74*slow, 5.78, t, 1.23, l)*rise
                       for t,l,rise in TOMB_TOES[i])
            foot += bank*(1.+.26*n+.28*slow)*base.ease((abs(y-door)-.7)*.69)
            # Wind strips sand off the wall between falls, leaving only
            # a ragged trace in the shelter of the slipped courses.
            foot -= base.ease((edge+.16)*2.1)*(.11+.28*slow+.156*r)
        if hollow:
            foot *= .12
        height = ground+max(mound*(1.02+.14*slow)+weather, foot, -.16)-.16
        if abs(x) > x0+2. or abs(y) > y0+2.:
            height = min(height, ground-.15+max(0., mound+.5*weather, .24*slow))
        if cap > height:
            # The brown core beneath the slipped roof flags.
            tone = .32+.59*slow+.18*n+.23*ROOF_MEASURES[i][3]
            tone -= .88*base.ease(sag/.99)
            if hollow:
                tone = -.53
        else:
            tone = .44+.33*slow+.71*base.ease(1.-height/.51)
        return min(s.h-.206, max(height, cap)), max(-.64, tone)
    return Deposit(s, (-9.69, -25.6, 9.69, 25.5), TOMB_SPACING, profile)


def tomb_sides(s, i):
    U = s.U
    door = MOUTHS[i]
    # A wide basal stretcher course, narrow packing and a deep return.
    for side in range(4):
        low = 0.
        for k, f in enumerate(TOMB_ROWS):
            rh = f*s.h
            z = low+.5*rh
            l = (s.w if side%2 == 0 else s.d)*.5-.238*z
            r = (s.d if side%2 == 0 else s.w)*.5-.238*z-.381
            end = l-(.792 if (k+side)%2 else 0.)
            runs = ((-end, door-1.23), (door+1.23, end)) if side == 1 else ((-end, end),)
            for a, b in runs:
                for u, w in edges(a, b, (1.57, 1.33, 1.41, 1.26, 1.49, 1.25)[k], s.rng):
                    x, y = local(side, u, r)
                    loss = living_edge(i, x, y)
                    scar = stripped(i, side, u)
                    h = s.h*(1-loss)-.28*roof_sag(i, x, y)
                    if z > h+U(-.25, .19) or (scar > .1 and k >= max(0, 3-3*scar)):
                        continue
                    wash = OPEN_BEDS.get(i)
                    bare = (wash and (side, k) == wash[:2] and abs(u-wash[2]) < wash[3])
                    dev = .043+.117*loss
                    dx = U(-dev, dev)-(.16 if bare else 0)
                    # Long beds remain level in intact sections. Over a
                    # washed joint the next few courses subside together.
                    shear = base.ease((loss+.07)*1.94)
                    if wash and side == wash[0] and k > wash[1]:
                        shear += .83*base.ease(1.-abs(u-wash[2])/wash[3])
                    zz = z-.29*shear*base.ease(z/s.h)
                    lip = base.ease((z-h+.89)*1.53)
                    dx += .066*lip + (.07*lip+.064)*grit(u,z,.51,side+.75)
                    x, y = local(side, u, r+dx)
                    knd = ASHLAR if U(0, 1) > .12+.21*loss else MASONRY
                    height = rh+U(.009, .054)
                    if bare:
                        height -= .083
                    if k == 0:
                        height += .24
                        zz -= .12
                    # The highest bed retains the old brown skin. Runoff
                    # streaks survive down two or three courses below it.
                    rain = grit(u, side, .51, i+1.16)
                    under_lip = base.ease((z/s.h-.58+.42*rain)/.29)
                    tone = -.026+.285*grit(x, y, .189, i+1)+.089*grit(u,z,.82)
                    tone -= .336*under_lip
                    if side == 1:
                        # Discoloured streaks run over several courses just
                        # under broken projecting capstones.
                        stain = max(bell(u+.19*rain, z, t+.83, 2.91, l*.39, 1.95)
                                   for t,l,_ in TOMB_TOES[i])
                        tone -= .378*stain*base.clamp(.8+.89*rain)
                        tone -= .128*base.ease(1.2-z)
                    tone = max(-.595, tone)
                    s.stone(x, y, zz, w+.021, U(.856, 1.036), height, side*HALF_PI+U(-.54, .54)*dev,
                            knd, -.209+U(-dev, dev)-.091*shear, U(-dev, dev)+.077*lip*rain, tone)
            low += rh


def chapel(s, i):
    # The upright returns are deep enough for the slot to cast its own shade.
    y = MOUTHS[i]
    U = s.U
    h = min((2.25,2.01,1.72,2.39,1.84)[i], s.h*.69)
    for a in (-1, 1):
        for k in range(4):
            z = (k+.5)*h/4
            s.stone(s.w*.5-.41-z*.22, y+a*(.944-.018*k*a), z-.035,
                    1.21, .813, h/4+.1, -.028, ASHLAR, .032, -.212, -.112)
            s.stone(3.47, y+a*.861+.21, z-.045, 2.26, .67, h/4+.145, -.06, MASONRY, .04, .03, -.41)
        # A fillet below the springing of the lintel.
        s.stone(s.w*.5-.39-.91*.22, y+a*.587, .47*h, .81, .262, h+.12, -.02, ASHLAR,
                .017*a, -.22, -.19)
    if i in SURVIVING_LINTELS:
        s.stone(5.182, y, h+.212, 1.41, 2.97, .647, -.044, ASHLAR,
                .033 if i==3 else -.046, -.121, -.127)
        for j in (-1, 0, 1):
            s.stone(4.98, y+j*.87, h+.59, .92, .93, .64, U(-.11, .04), MASONRY, .1, -.2)
    # Two corbelled roof flags behind the slot. They turn it into a blind passage.
    for j in (0, 1):
        s.stone(2.07+j*1.52, y+.21, h+.19, 1.64, 2.7, .68, -.045, MASONRY, .065, .023, -.22)


def fallen_facing(s, i, fill):
    """Visible tails of the courses, from a leaning stretcher to thin spalls."""
    U = s.U
    for j, (centre, half, rise) in enumerate(TOMB_TOES[i]):
        hand = -1 if j&1 else 1
        # Broken toe beneath the intact portion. The bottom edge of each
        # ashlar is buried in the old debris, the uppers lean on the wall.
        for k in range(1+int(rise>.5)+int(rise>.72)):
            x = 6.22+.28*k+U(-.12,.16)
            y = centre+(k-.62)*hand*1.09+U(-.13,.27)
            z, _ = fill.hit(x,y)
            s.stone(x, y, z-.07, U(.84,1.39), U(.56,.8), U(.41,.71),
                    HALF_PI+U(-.31,.27)+k*.119*hand, MASONRY if k else ASHLAR,
                    U(-.33,.4)+.59-.22*k, U(-.27,.27), U(-.38,-.06))
        for _ in range(round(26*rise)):
            dx = U(.01,1.)**1.79
            x = 5.93+dx*2.34
            y = centre+U(-.94,1.08)*half+.83*dx*hand
            if abs(y-MOUTHS[i]) < 1.16:
                continue
            fill.shed(x,y,U(.165,.68)*(1.-.62*dx),U(-.27,.08))
    # Wind-worn entry. Sand rises through the interrupted paving and
    # catches behind the surviving lip on one side of each slot.
    door = MOUTHS[i]
    s.stone(5.87,door+.05,.038,1.35,1.42,.224,.069,ASHLAR,.014,-.062,-.22)
    if i not in SURVIVING_LINTELS:
        s.stone(5.97,door+.28,.153,1.02,.84,.4,.24,MASONRY,.27,.16,-.25)
    for _ in range(16):
        u=U(-1.,1.)
        x,y = 6.18+U(-.02,.79), door+(.77+.37*u)*(-1 if i%2 else 1)
        fill.shed(x,y,U(.093,.34),U(-.12,.176))


def bed_packing(s,i):
    """Fitted limestone, with bits of gritty packing still in the joints.
    The broken runs expose more depth near corners and under washed beds.
    """
    U = s.U
    door = MOUTHS[i]
    for side in (1,2):
        z = 0.
        for k,f in enumerate(TOMB_ROWS[:-1]):
            z += s.h*f
            end = .5*(s.d if side == 1 else s.w)-.238*z-.41
            radius = .5*(s.w if side == 1 else s.d)-.238*z
            for u,w in edges(-end,end,1.27,s.rng):
                x,y = local(side,u,radius-.42)
                if (side == 1 and abs(u-door) < 1.17+.5*w
                    or stripped(i,side,u) > .031
                    or living_edge(i,x,y) > .21
                    or z> s.h-.31-roof_sag(i,x,y)):
                    continue
                wash = OPEN_BEDS.get(i)
                if (wash and side == wash[0] and k in (wash[1]-1,wash[1])
                        and abs(u-wash[2]) < wash[3]+.5*w):
                    continue
                t = grit(u*.86, z, .29, i+.53*side)
                if t < -.25 or U(0,1)<.11:
                    continue
                # A little behind the original face. Vary how much of a
                # bed is still plugged. Keep the long joints in the bond.
                pos = radius-.245+U(-.064,.015)+.059*t
                x,y = local(side,u,pos)
                s.stone(x,y,z-.033,w*U(.87,1.08),.452,U(.14,.25),side*HALF_PI+
                        U(-.027,.03),MASONRY,-.176,U(-.092,.061),U(-.19,.12))
    # Two shallow remnants of the surround with a worn outer lip.
    if i in SURVIVING_LINTELS:
        key = -1 if i==0 else 1
        s.stone(6.06,door+.886*key,.28,.52,.81,.79,.055,ASHLAR,.071,-.214,-.15)
        s.stone(6.34,door-.12*key,.052,.68,1.18,.25,-.082,MASONRY,.03,.052,-.076)


def slipped_flags(s,i,fill):
    """Surviving pieces of roof lining have tilted into the depressions.
    The runs differ in length and lie over different parts of the old cut."""
    (a,b,drop), _ = TOMBS[i]
    length,radius,_,_ = ROOF_MEASURES[i]
    U = s.U
    hand,start,count = ((1,-3.45,4),(-1,.05,6),(-1,-1.35,3),
                        (1,-3.48,5),(-1,-2.26,5))[i]
    for j in range(count):
        x = a + hand*(.82*radius+U(-.32,.21))
        y = b+start+j*.885+U(-.098,.13)
        z, n = fill.hit(x,y)
        tilt = min(.93,(.19+drop*.22)*U(.68,1.42))
        s.stone(x,y,z+.039,U(1.25,2.16),U(.7,1.01),U(.32,.55),U(-.187,.23),
                MASONRY,U(-.21,.22),-hand*tilt,U(-.26,.18))
        for _ in range(s.rng.randrange(5,12)):
            fill.shed(x-hand*U(.4,1.23),y+U(-.52,.53),U(.19,.59),
                      stain=U(-.47,-.09),kind=FLAKE)
    # The breach exposes material not previously chalked by the wind.
    for j,(x,y,z) in enumerate(s.v):
        if abs(x-a)<radius*1.4 and abs(y-b)<length*1.42 and x<4.9:
            exposed = base.ease(1.33*roof_sag(i,x,y)/drop)
            s.patina[j] = max(-.71,s.patina[j]-.42*exposed)


def mastaba_roof(s, i, fill):
    U = s.U
    (a, b, depth), _ = TOMBS[i]
    length, radius, _, _ = ROOF_MEASURES[i]
    for u, start, end in ROOF_DRIFTS[i]:
        for y, d in edges(start, end, 1.53, s.rng):
            x = u+U(-.11, .16)
            z, n = fill.hit(x, y)
            if z < s.h-1.4 or n.z < .62:
                continue
            s.stone(x, y, z-.097, U(1.47, 2.16), d, .55, U(-.067, .065), MASONRY,
                    U(-.17, .16), U(-.18, .06), .079)
    # Fragments of the shaft lining survive above the rubble.
    for axis in (-1, 1):
        x = a+axis*radius*.91
        for bb, w in edges(b-length, b+length, 1.03, s.rng):
            z, n = fill.hit(x, bb)
            if U(0, 1) < .35 or abs(x) > 4.46 or z < s.h-1.42:
                continue
            s.stone(x, bb, z+.033, .62, w, .53, U(-.11, .14), MASONRY, .055, -axis*.19, -.18)
    for _ in range(TOMB_FILLS[i]):
        x, y = U(-5., 5.), U(-19., 19.)
        z, n = fill.hit(x, y)
        if z < 1.13 or n.z < .57:
            continue
        if U(0, 1) > .51+.86*grit(x, y, .31, i+1.2)+.19*abs(x)/4.:
            continue
        w = U(.14, 1.066)
        fill.shed(x, y, w, U(-.18, .15), MASONRY if w > .82 and U(0, 1) < .45 else FIELD)


def tomb_falls(s, i, fill):
    U = s.U
    for (a, b), (rx, ry, _, shear, count) in zip(TOMBS[i][1], TOMB_SCREE[i]):
        for _ in range(count):
            t = U(0., 2*pi)
            r = U(.07, 1.26)**.63
            v = ry*r*sin(t)
            x, y = a*4.84+rx*r*cos(t)-v*shear*a*b, b*18.46+v
            rough = grit(x, y, .62, i+1.7)
            if r > 1.+.33*rough and U(.06, .96) > .19:
                continue
            if abs(x) > 9.27+.68*rough or abs(y) > 24.83+rough:
                continue
            if abs(x) < 4.37 and abs(y) < 16.:
                continue
            w = U(.16, 1.36)*(1.18-.51*r)
            fill.shed(x, y, w, .021, MASONRY if w > .64 else FIELD)
        # Long blocks still in sequence, rotated by the leaning corner.
        for k in range(4):
            x = a*U(5.36, 6.17)+shear*k
            y = b*(19.52-1.29*k+U(-.16, .12))
            z, _ = fill.hit(x, y)
            s.stone(x, y, z+.056, U(1.14, 1.65), U(.73, 1.), U(.57, .84),
                    HALF_PI+U(-.22, .39), ASHLAR, -.61*a+U(-.21, .36),
                    U(-.36, .27), U(-.37, -.09))
    for _ in range(TOMB_WALL_LITTER):
        side = s.rng.choices((0, 1, 2, 3), weights=(1, 3, 1, 4))[0]
        end = (s.w if side%2 == 0 else s.d)*.5
        r = (s.d if side%2 == 0 else s.w)*.5
        u = U(-1.046, 1.035)*end
        v = r+U(-1., 2.64)
        x, y = local(side, u, v)
        q = grit(x, y, .29, i+.49)+stripped(i, side, u)
        if U(0, 1) > .24+.85*q:
            continue
        if side == 1 and abs(u-MOUTHS[i]) < 1.02:
            continue
        fill.shed(x, y, U(.16, .78)*(.83+.26*min(q, 1.)), .24)
    for y0, length, n in TOMB_SKIRTS[i]:
        for j in range(n):
            x, y = 6.+U(-.44, 2.01), y0+U(-length, length)
            if abs(y-MOUTHS[i]) < 1.63:
                continue
            w = U(.097, .416)*(.8+.52*base.ease((8.-x)*.63))
            fill.shed(x, y, w, U(-.29, .31))
        fill.shed(U(6.04, 6.52), y0+.52, U(.76, .984), -.15, MASONRY)
    for x, y in OUTLIERS[i+5]:
        fill.shed(x, y, U(.88, 1.37), kind=MASONRY)


def fallen_headers(s, i, fill):
    """Across each broken corner the end wall fell outwards a little
    farther than the flank. A length of its coping broke on the lower
    stones. Leave the middle of the run-out bare in the higher falls.
    """
    U = s.U
    for (a,b),(rx,ry,height,shear,_) in zip(TOMBS[i][1], TOMB_SCREE[i]):
        reach = (.77,.52,.94,.6,.84)[i]
        az = U(-.63,.48)*a*b
        for j in range(3):
            v = reach*(1.57+1.19*j)+U(-.23,.25)
            x = a*(5.29+.96*(j-1)-v*shear*.37)
            y = b*(18.96+v)
            z,_ = fill.hit(x,y)
            yaw = az + a*b*U(.17,.29)*j
            w = U(1.17,1.68)*(1.08-.13*j)
            h = U(.49,.83)*(1.-.137*j)
            s.stone(x,y,z+.03,w,U(.67,1.02),h,yaw,ASHLAR if j<2 else MASONRY,
                    b*U(-.63,.16),a*(U(.43,.86)-.39*j),U(-.31,-.08))
            for k in range(18):
                dx,dy = U(-1.26,.97), U(-.83,1.87)
                if j==1 and height>.69 and abs(dx)<.86:
                    continue
                u = x+dx-.23*a*dy
                r = y+b*dy
                w = U(.137,.57)*base.clamp(1.22-.29*hypot(dx,dy))
                fill.shed(u,r,w,U(-.36,.03),FLAKE if k%4 else FIELD)


def east_ravel(s, fill):
    """Narrow tails of broken dressing on the open side of the cemetery.
    Follow spalled facing around the fourth doorway, down the shallow
    grade and short of the desert path. A few hard cores travelled farther.
    """
    U = s.U
    for x,y,w,yaw in (
        (7.23,-18.46,1.24,.64), (8.16,-17.63,.81,1.88),
        (7.54,-14.94,.86,-1.34), (9.13,-15.72,.63,.43),
        (7.46,-7.34,1.17,-.49), (8.06,-6.75,.89,.73),
        (9.18,-5.66,.75,-1.56), (7.96,-1.81,1.28,.29),
        (9.01,-2.71,.84,1.12), (7.4,4.75,1.06,.31)):
        z,_ = fill.hit(x,y)
        s.stone(x,y,z+.05*w,w,w*U(.58,.86),w*U(.42,.65),yaw,MASONRY,
                U(-.68,.51),U(-.33,.29),U(-.27,.02))
    for y0,reach,width,skew,count in (
            (-18.15,3.32,1.84,-.46,97), (-14.85,4.1,1.36,-.37,77),
            (-7.37,4.42,1.69,.53,129), (-1.44,4.21,2.04,-.48,101),
            (4.07,3.28,2.46,.33,55)):
        for j in range(count):
            r = U(0.,1.)**.73
            x = 6.47+reach*r
            y = y0+skew*reach*r+width*U(-1.,1.)*(1.33-.5*r)
            if abs(y-MOUTHS[3]) < 1.62 or abs(y) > 20.2:
                continue
            if grit(x,y,.86,.65)+U(-.57,.83) < -.084:
                continue
            w = U(.18,.65)*(1.-.59*r)
            fill.shed(x,y,w,U(-.32,.06),FIELD if w>.26 else SPALL)


def mastaba(work, idx, seat):
    s = Site(work, 'Mastaba_%02d'%(1+idx), seat, TOMB_SEED+idx)
    fill = tomb_core(s, idx)
    tomb_sides(s, idx)
    chapel(s, idx)
    mastaba_roof(s, idx, fill)
    tomb_falls(s, idx, fill)
    fallen_facing(s, idx, fill)
    bed_packing(s, idx)
    slipped_flags(s, idx, fill)
    fallen_headers(s, idx, fill)
    if idx == 3:
        east_ravel(s, fill)
    s.finish()


# Roofless courts and shrine

class Run:
    """A wall centreline, including its foot, the two skins and the line of loss."""
    def __init__(self, s, i, j, x, y, xx, yy, h, t, gaps=()):
        self.x, self.y = x, y
        self.i, self.j = i, j
        self.h, self.t = h, t
        self.l = hypot(xx-x, yy-y)
        self.c, self.a = (xx-x)/self.l, (yy-y)/self.l
        self.angle = math.atan2(self.a, self.c)
        self.gaps = gaps
        self.seed = 1.7+3.47*j+i
        self.strength = s.U(.88, 1.) if j < 4 else s.U(.65, .89)
        self.burial = s.U(.06, .34)
        # One pier is still intact beyond each of the narrow western rooms.
        if i == 3 and j >= 4:
            self.strength = 1.17 if j in (4, 6, 7, 8, 10, 12, 16) else 1.03
        elif i != 3 and j >= 4:
            self.strength = 1.09
        elif i == 3:
            self.strength = (.62, .83, .68, .87)[j]

    def point(self, d, v):
        return self.x+self.c*d-self.a*v, self.y+self.a*d+self.c*v

    def height(self, d):
        # Slow losses along a bed, then sudden losses at the door or breach.
        v = .86+.36*grit(d, self.seed, .17)+.32*grit(d, self.seed, .61)+.12*grit(d, self.seed, 1.39)
        if self.j >= 4:
            v *= 1.-.30*base.ease((d-self.l+2.)*.5)
        if self.i == 0 and self.j == 1:
            v *= 1.-.39*base.ease((d-6.2)*.24)
        if self.i == 1 and self.j == 0:
            v *= .78
        if self.i == 2 and self.j == 1:
            v *= .58+.4*base.ease((d-2.5)*.35)
        if self.i == 3:
            if self.j == 2:
                v *= .71-.27*grit(d, 8., .125)
            elif self.j == 0:
                v *= .7+.69*grit(d, 1.32, .084)
            elif self.j == 1:
                v *= .44+.69*base.ease((15.-abs(d-self.l*.5))*.102)
            if self.j >= 4:
                v += .21*grit(d, self.seed, .21)
        for u, r in self.gaps:
            v *= .02+.98*base.ease((abs(d-u)-r*.56)/(1.63*r))
        return self.h*base.clamp(v*self.strength)

    def strain(self, d):
        a = 0.
        for u, r in self.gaps:
            # A leaning jamb on one side of every breach and both ends of
            # the broken north wall of the main court.
            if d < u or (self.i == 0 and self.j == 2):
                a += (-1 if d < u else .84)*base.ease((3.4*r-abs(u-d))/(1.8*r))
        return a

    def section(self, x, y):
        dx, dy = x-self.x, y-self.y
        return dx*self.c+dy*self.a, dy*self.c-dx*self.a

    def section_fill(self, x, y, sand):
        d, v = self.section(x, y)
        r = hypot(v, max(0., -d, d-self.l))
        if r > 3.7:
            return -.5
        d = min(max(d, 0.), self.l)
        h = self.height(d)
        basebank = max(0., .59+self.burial+.18*(self.h-h)-.35*r+sand*.29)
        # A tapering core held between the courses. It stays low at a breach.
        for u, radius in self.gaps:
            # A worn passage through the fall. Most of the spoil lies
            # under its shoulders. Old sills are very near the ground.
            a = .11 if self.i != 3 else .23
            if self.i == 0 and self.j == 2:
                a = .35
            basebank *= a+(1.-a)*base.ease((abs(d-u)-.59*radius)/(1.27*radius))
        if self.i == 3:
            basebank *= .39 if self.j >= 4 else .53
        elif self.j >= 4:
            basebank *= .73
        core = h-.47-max(0., abs(v)-.19*self.t)*3.1
        if r > self.t*.65:
            core = -1.
        return max(basebank, core)


def yard_fill(s, i, walls):
    """Crumbling cores and dark gravel in shade pockets. Sand has drifted
    in through the lower breaks, swallowing end courses in the small yards.
    """
    h0 = HEAPS[i]
    vents = COURT_VENTS[i]
    def profile(x, y):
        ground = s.z(x, y)
        # Fall at the walls. Most of the pale court stays open.
        slow = grit(x, y, .19, 3.53+i)
        wet = grit(x, y, .61, i+.76)
        fine = grit(x, y, 2.12)
        r = max(abs(x)-s.w*.5, abs(y)-s.d*.5)
        drift = base.ease((.31-r)/1.9)*(.17+.21*slow+.046*wet)
        ridge = max(w.section_fill(x, y, slow) for w in walls)
        rubble = max(crush(x, y, *p) for p in h0)
        heel = max(crush(x, y, *p) for p in vents)
        # Irregular feather edge, including breaks where traffic has
        # cleared a path. The buried apron mustn't draw out the floor plan.
        edge = r+.69*slow+.46*wet+.21*fine
        cap = base.ease((2.35-edge)/1.56) if i != 3 else base.ease((1.8-edge)/1.27)
        tone = .03+.46*slow+.37*wet+.21*fine
        rough = .22*slow+.12*wet+.137*fine
        h = max(.0, ridge, heel, rubble, drift)*(.99+.15*wet)
        # Bedrock under surviving sills runs level with the old floor.
        # Taper through the bottom of the door, avoiding a cut-out rectangle.
        if i != 3:
            passage = max(bell(x, y, a, b, 1.26 if az else 1.62, 1.71 if az else 1.21)
                        for a, b, az in THRESHOLDS[i])
            h *= 1.-.61*passage
            rough *= 1.-.82*passage
        rough *= .12+.88*base.ease((h-.18)/.53)
        bulk = max(0., h+rough)*cap
        if i < 3:
            # Deposited sand inside each court covers the bed in a single
            # layer. Leave it thin at the sills, tapering into the dunes.
            cover = base.ease((-r-.8)*.69)*(1.-.86*passage)
            bulk = max(bulk, (.212+.074*slow+.035*wet+.014*fine)*cover)
        z = ground-.115+bulk
        if r > .1:
            z -= base.ease((r-.1)*.63)*(.04+.22*wet+.15*fine)
        # Dust settles low. Angular, darker debris projects above.
        if i == 3:
            tone += .23
        tone += 1.28*base.ease((.54-bulk)*2.76)
        if i < 3 and r < 0:
            tone -= .38*base.ease(-r)*base.ease(1.-abs(x-s.w*.25)/4.5)
        return min(s.h-.3, z), max(-.54, tone)
    return Deposit(s, COURT_APRONS[i], COURT_SPACING[i], profile)


def court_plan(s, i):
    t = COURT_THICKNESS[i]
    walls = []
    for side in range(4):
        r = ((s.d if side%2 == 0 else s.w)-t)*.5
        end = (s.w*.5 if side%2 == 0 else s.d*.5-t*.93)
        gaps = [(u+end, radius) for which, u, radius in BREACHES[i] if which == side]
        walls.append(Run(s, i, side, *local(side, -end, r), *local(side, end, r), s.h, t, gaps))
    for a in (PARTITIONS if i == 3 else CROSSWALLS[i]):
        walls.append(Run(s, i, len(walls), *a, (.94 if i == 3 else .736)*t))
    return walls


def wall(s, run, fill):
    """Staggered facing rows packed around a cheaper chert and gravel heart."""
    U = s.U
    t = run.t
    ash = run.i == 3
    beds = max(2, round(run.h/(.62 if ash else .325)))
    heights = [U(.68, 1.29) for k in range(beds)]
    bedsizes = [v*run.h/sum(heights) for v in heights]
    low = 0.
    for k, rh in enumerate(bedsizes):
        # Narrow headers and long stretchers. Occasional through stones bite
        # across both skins. The ruined tops turn irregularly through the core.
        header = (k+run.j)%4 == 2 or (run.j >= 4 and k%3 == 1)
        n = 1 if header else 2
        for q in range(n):
            inner = (q+.5)/n-.5
            length = (1.62 if ash else .735)*(.81 if header else 1.)
            for d, w in edges(0, run.l, length, s.rng):
                h = run.height(d)+U(-.14, .11)
                if low+.46*rh > h:
                    continue
                shoulder = base.ease((low+1.-h)*1.18)
                if shoulder > .5 and U(0, 1) < .085:
                    continue
                lean = run.strain(d)
                dz = low+.5*rh
                thick = t-.118*dz
                jitter = (1+.66*shoulder)*(.086 if ash else .185)
                v = inner*thick+U(-.68, .68)*jitter+lean*dz*.172
                x, y = run.point(d, v)
                z, _ = fill.hit(x, y)
                if z > low+rh+.25:
                    continue
                ori = run.angle+U(-.73, .73)*jitter
                kind = (ASHLAR if ash and U(0, 1) < .39 else
                      FIELD if U(0, 1) < .26+.38*shoulder else MASONRY)
                sink = .34 if k == 0 else 0.
                ext = U(.022, .103)+U(-.125, .125)*shoulder
                weather = (.11 if ash else -.03)+.39*grit(x, y, .56)+.46*grit(x, y, .19)
                weather -= .195*base.ease((.77-dz)/.61)
                s.stone(x, y, dz-.5*sink, w+U(-.025, .09), thick/n+U(.015, .12), rh+ext+sink,
                        ori, kind, U(-.89, .9)*jitter-.16*lean, U(-.78, .81)*jitter, weather)
        low += rh
    # Broken small stone along the crest. The exposures above these narrow
    # shoulders give a second scale alongside the large block shadows.
    for _ in range(int(run.l*(1.5 if ash else 4.4))):
        d = U(.31, run.l-.27)
        v = U(-.49, .49)*t
        x, y = run.point(d, v)
        h = run.height(d)
        w = U(.24, .5)*(1.4 if ash else 1)
        s.chip(x, y, max(h-.116, fill.hit(x, y)[0]), w, stain=.04)


def yard_falls(s, i, fill, walls):
    x0, y0, x1, y1 = COURT_APRONS[i]
    U = s.U
    def inside(x, y):
        return x0+.59 < x < x1-.59 and y0+.59 < y < y1-.59
    # A few big blocks have turned over. The finer pieces collect against
    # the western walls and in tight rows under the remaining masonry.
    for x, y, rx, ry, h in HEAPS[i]:
        for _ in range(int(rx*ry*(8 if i == 3 else 14))):
            t = U(-pi, pi)
            r = U(.04, 1.29)**.68
            a, b = x+r*rx*cos(t), y+r*ry*sin(t)
            if not inside(a, b):
                continue
            w = U(.2, .92)*(1.14-.33*r)
            fill.shed(a, b, w*(1.5 if i == 3 else 1.), U(-.12, .27), MASONRY if w > .679 else FIELD)
    for _ in range(COURT_DRESSING[i]):
        wall = s.rng.choice(walls)
        d = U(-.46, wall.l+.53)
        v = (U(.15, 2.45)**.84+.22)*s.rng.choice((-1, 1))
        for where, radius in wall.gaps:
            if abs(d-where) < .81*radius:
                hand = -1 if d < where else 1
                d += hand*radius*.72
                v *= 1.19
        x, y = wall.point(d, v)
        if not inside(x, y):
            continue
        if U(0, 1) > .69+grit(x, y, .52):
            continue
        w = U(.115, .52)*(1.53 if i == 3 else 1.)
        fill.shed(x, y, w, U(-.13, .34))
    for x, y in OUTLIERS[i]:
        fill.shed(x, y, U(.8, 1.26), stain=.113, kind=MASONRY)
    # The thresholds are sunk nearly flush. Both ends are still at the
    # width of their original opening, despite the break at a jamb.
    for x, y, yaw in THRESHOLDS[i]:
        z, _ = fill.hit(x, y)
        s.stone(x, y, max(s.z(x, y)-.046, z-.107), U(1.72, 2.64), U(.83, 1.15), .48,
                yaw+U(-.076, .064), ASHLAR, .046, .082, -.037)


def wall_heel(s, i, fill):
    """Short, offset lenses at returns. Leave the approaches bare."""
    U = s.U
    if i == 0:
        for x, y, z, w, d, h, yaw in YARD_CORNER:
            s.stone(x, y, z, w, d, h, yaw, MASONRY, U(-.23, .26), U(-.27, .19), U(-.32, .13))
    x0, y0, x1, y1 = COURT_APRONS[i]
    for x, y, rx, ry, count in YARD_SPALLS[i]:
        for j in range(count):
            t = U(0., 2*pi)
            r = U(.12, 1.)**.83
            a, b = x+rx*r*cos(t), y+ry*r*sin(t)
            if not x0+.44 < a < x1-.46 or not y0+.47 < b < y1-.48:
                continue
            if U(0., 1.) > .73+grit(a, b, .58):
                continue
            w = U(.12, .53)*(1.11-.4*r)
            if i == 3:
                w *= 1.39
            if j%9 == 2:
                w *= 1.5
            fill.shed(a, b, w, U(-.16, .38))


def dropped_return(s):
    """Exposed southwest footing of the high yard.

    The main platform stands six metres above the twins. The lower stones
    of its west heap have run down that grade. Keep the heel in the wall,
    letting two scallops of debris come to rest at the natural foot.
    """
    def ramp(x,y):
        z = s.z(x,y)
        # A strip of sheared packing below the wall. Fall steepest on
        # the southern edge, broken up by two tongues of coarser debris.
        a = -(x+11.16)
        b = -(y+7.52)
        r = hypot(max(0.,a),max(0.,b))
        w = grit(x,y,.29,1.84)
        n = grit(x,y,.83,2.16)
        q = grit(x,y,2.95)
        mass = base.ease((7.45-r+.78*w+.37*n)/2.8)
        mass *= base.ease((-.8-y+.28*n)/4.1)*base.ease((-9.-x+.36*w)/2.8)
        talus = .92-.88*r+.47*w+.21*n+.16*q
        tongue = max(crush(x,y,-14.697,-7.45,3.62,4.14,1.37,.33),
                     crush(x,y,-12.7,-10.78,2.86,2.07,1.18,-.27))
        z1 = z+mass*max(.0, .178+.27*w+.29*n+.22*q+.83*tongue, min(1.79,talus-z))
        return z1-.162, .16+.33*w+.24*n+.18*q
    fall = Deposit(s, (-18.74,-13.46,-8.83,-.44), .192, ramp)
    U = s.U
    # A length of supporting masonry survives where the apron has gone.
    # The exposed courses widen at the bottom, most of them now buried.
    for k in range(7):
        z = .08-.57*k
        start = -9.58+.17*k+U(-.46,.46)
        end = -2.75-.61*k+U(-.56,.56)
        for y,w in edges(start,end,1.182,s.rng):
            x = -12.11-.55*k+U(-.17,.22)+.17*(y+6)
            floor = fall.hit(x,y)[0]
            if z < floor-.49 or z > floor+1.15:
                continue
            s.stone(x,y,z,w+.014,U(1.,1.42),U(.61,.93),
                    HALF_PI+U(-.24,.18),MASONRY,U(-.39,.23),U(-.24,.17),U(-.07,.28))
    # Litter grows finer towards the edge. Old through-stones register
    # before their packing does. Bury their heels in the actual mesh.
    for _ in range(1140):
        a = U(-.68,1.17)
        r = U(.03,1.)**.57
        x = -11.05-7.02*r*cos(a)
        y = -7.28-5.93*r*sin(a)
        z,n = fall.hit(x,y)
        if z <= s.z(x,y)+.038 or grit(x,y,.66,23.1) < -.37:
            continue
        w = U(.13,1.04)*(1.04-.53*r)
        if n.z < .65:
            w *= 1.23
        fall.shed(x,y,w,U(-.24,.34), MASONRY if w>.61 else FIELD, bank=.86)


def court_dust(s,i):
    """Leave the interiors dark and allow wind-borne sand to soften
    the edge of the outer courses that stand behind the camel crest."""
    for j,(x,y,z) in enumerate(s.xyz):
        inner = min(.5*s.w-abs(x), .5*s.d-abs(y))
        # The most exposed faces are the cleanest. Accumulation at the
        # bottom of the wall has softened most of the smaller fragments.
        crust = base.ease((1.9-inner)*.73)
        fines = base.ease((1.6-z)*.71)
        dust = base.clamp(.64+.63*grit(x,y,.255,6.87)+.33*grit(x,y,.72))
        if i==3:
            # Long discoloured rooms contrast with paler jambs and paving.
            s.stain[j] = .67*s.stain[j]+.17*grit(x,y,.131)-.1
            s.lime[j] = .134*dust*base.ease(z/1.5)
        else:
            mantle = .21*crust*fines
            front = 0.
            if not i:
                front = base.ease((y-3.4)/3.22)*base.ease((8-x)/6.)
                mantle += .16*front
            s.lime[j] = mantle*(.41+.59*dust)
            tone = .43*s.stain[j]+.26*grit(x,y,.208,1.86+i)
            tone += .08*crust+.31*mantle-.12*base.ease(inner/1.86)
            # The rusty crust on the windward wall is more continuous.
            tone = base.mix(tone, -.21+.27*fines, front*.74)
            s.stain[j] = max(-.5,min(.45,tone))


def court(s, i):
    walls = court_plan(s, i)
    fill = yard_fill(s, i, walls)
    for run in walls:
        wall(s, run, fill)
    yard_falls(s, i, fill, walls)
    wall_heel(s, i, fill)
    if i==0:
        dropped_return(s)
    court_dust(s,i)
    return fill


def enclosure(work, i, seat):
    s = Site(work, 'Court_%02d'%(i+1), seat, YARD_SEED+i)
    court(s, i)
    s.finish()


def shrine_gate(s):
    # Vestigial pier bases and incompletely robbed slabs in the court.
    for x, y, h in SHRINE_PIERS:
        s.stone(x, y, .5*h-.065, 2.35, 2.36, h+.14, .069, MASONRY, .023, -.044, -.18)
    # Four short jambs bracket the broken forecourt.
    for x, y, h in SHRINE_JAMBS:
        for row in range(3):
            z0 = h*row/3
            s.stone(x+s.U(-.16, .16), y, z0+h*.16-.08, 3.2-row*.11, 2.48, h/3+.17,
                    s.U(-.06, .06), ASHLAR, .037, -.03, -.17)


def shrine_paving(s, fill):
    # Robbed paving. The approach through the centre is still clear.
    for row in range(SHRINE_PAVING_ROWS):
        for x, w in edges(-9., 12., 2.73, s.rng):
            y = (row-3.5)*1.78
            if abs(x*.26-y) < 3.1 and s.U(0, 1) > .26:
                continue
            z, _ = fill.hit(x, y)
            s.stone(x, y, z-.24, w, 1.83, .57, s.U(-.052, .069), ASHLAR, .036, .05, -.26)


def shrine_returns(s,fill):
    """A little old pavement and the toppled ends of the east gate."""
    U = s.U
    for x,y,h in SHRINE_JAMBS:
        sign = 1 if y>0. else -1
        s.stone(x+1.32,y-sign*.89,h*.395-.1,1.04,1.15,h*.82,.052,
                ASHLAR,.023,-.04,-.12)
        for j in range(3):
            u,v = x-.61-j*1.38,y+.77*sign+U(-.46,.63)
            z,_ = fill.hit(u,v)
            s.stone(u,v,z+.05,U(1.47,2.31),U(.92,1.5),U(.55,1.1),
                    U(-.21,.24),MASONRY,U(-.27,.34),-.6+.27*j,U(-.07,.26))
    for x in (18.7,21.26,23.85,26.5,29.15):
        for y in (-1.62,.31):
            z,_ = fill.hit(x,y)
            s.stone(x+U(-.18,.13),y,z-.254,U(2.32,2.67),U(1.7,2.),.663,
                    U(-.09,.06),ASHLAR,.042,U(-.046,.094),U(-.39,-.19))
    # Rubble collects against the high northern return, particularly
    # where a run of dressing has fallen from the old storerooms.
    for x,y,l,r in ((-23.7,19.32,7.1,2.),(-5.7,19.62,8.,1.82),(27.,8.1,2.12,7.18)):
        for j in range(65):
            theta = U(-pi,pi)
            d = U(0.,1.)**.63
            a,b = x+l*d*cos(theta),y+r*d*sin(theta)
            if j%4 and grit(a,b,.51) < -.156:
                continue
            w = U(.27,1.69)*(1.-.44*d)
            fill.shed(a,b,w,U(-.26,.21), MASONRY if w>.74 else FIELD)


def shrine(work):
    s = Site(work, 'Shrine', base.SHRINE, SHRINE_SEED)
    fill = court(s, 3)
    shrine_gate(s)
    shrine_paving(s, fill)
    shrine_returns(s, fill)
    s.finish()


def build():
    """Public package entry. No render-time code or simulation."""
    work = Works()
    step(work)
    for i, seat in enumerate(base.MASTABAS):
        mastaba(work, i, seat)
    shrine(work)
    for i, seat in enumerate((base.RUBBLE, *base.TWINS)):
        enclosure(work, i, seat)
