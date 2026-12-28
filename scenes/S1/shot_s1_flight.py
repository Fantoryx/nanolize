"""Flying the lens and the lanners. World in metres, bearing clockwise from north.
The camera has its own angular momentum. Only the initial rendezvous and the
short glides at the corners are specified relative to the lens.
"""
import base
from base import spline, ease, scaled, plus, minus, basis
from shot_s1_marks import SURVEY, CHASE, TRIM, BANK

# Skim the northern limit of the camera zone in a broad left arc. Bring
# the line in towards the eastern faces and let the gaze swing further west.
# Converge on the survey at the turn onto the face.
_APPROACH = (
    (1,  70.3,  3.6, 152.50, 235.0, -22.8, -10.7),
    (13, 64.6,  5.7, 152.05, 235.3, -23.3, -12.4),
    (25, 59.0,  8.8, 151.00, 236.0, -23.1, -14.0),
    (37, 53.1, 11.9, 149.08, 239.1, -21.0, -14.6),
    (49, 46.7, 13.5, 146.41, 243.8, -17.9, -13.0),
    (61, 40.1, 14.1, 143.98, 248.8, -14.8, -10.6),
    (73, 33.6, 14.1, 142.23, 249.2, -12.9,  -7.4),
    (85, 27.6, 13.9, 141.07, 246.5, -12.0,  -4.2),
    (94, 23.5, 13.6, 140.59, 244.4, -12.9,  -2.7),
    (99, 21.33,12.9, 140.42, 244.0, -14.5,  -3.4),
)

_route = spline(_APPROACH + SURVEY)
# Extra look down as the whole sweep and the stern disappear to the left.
# Stay on the late bank through the reflection reveal.
def bell(f,a,b,c,d):
    return ease((f-a)/(b-a))*ease((d-f)/(d-c))

def _sweep(f,entry,apex,exit):
    """A lateral or vertical offset with zero acceleration at either join."""
    if not entry<f<exit:return 0.
    v=(f-entry)/(apex-entry) if f<apex else (exit-f)/(exit-apex)
    return v**3*(10.+v*(6.*v-15.))

def camera(f):
    x,y,z,h,p,b = _route(f)
    if 529 <= f <= 608: z = base.WATER_Z+2.
    rail=bell(f,480,507,512,533)
    # A small pan to hold the last sliver of smooth casing at the
    # right-hand edge, leaving the smaller pyramid beyond the tail.
    h+=1.65*bell(f,313,340,376,398)
    h-=4.3*rail
    p-=1.65*rail
    # Cross the light reflected in the channel just astern of the
    # helmsman. Let parallax bring the leech out of the palm crowns.
    # Finish the dip before the low turn. There is no added roll.
    passing=_sweep(f,465,504,531)
    dip=_sweep(f,480,505,529)
    x-=1.36*passing
    y+=3.63*passing
    z-=2.29*dip
    h-=.44*passing
    p+=2.11*dip
    b-=.59*ease((f-674)/23)
    return x,y,z,h,p,b

# Fit the lead-in by triangulating each shoulder mark against the arc.
# Merge back into the measured world curve behind the pilot, well before
# the handover to the travelling shadow.
def _join():
    meet=((1,3.40,-1.27,5.72), (13,2.44,-1.11,5.05), (25,1.73,-.91,4.14),
          (37,.96,-.55,3.70), (49,.05,-.29,3.76), (55,-.75,-.42,3.62),
          (61,-1.59,-.71,3.61), (67,-2.68,-1.06,3.60), (73,-4.01,-1.18,3.47))
    rows=[]
    for f,r,u,d in meet:
        cam=camera(f)
        pt=cam[:3]
        for axis,t in zip(basis(*cam[3:]),(r,u,d)):
            pt=plus(pt,scaled(axis,t))
        rows.append((f,*pt))
    rows.extend(((82,30.077,6.968,138.104),(93,26.763,5.585,139.376)))
    return spline(tuple(rows)+CHASE)

_path=_join()
_bank=spline(BANK)
_trim=spline(tuple(sorted(TRIM+((60,0),(75,0),(240,0),(305,0),(317,0),(420,0),(435,0),(700,0)))))

def leader(f):
    x,y,z=_path(f)
    # A few cm at the close crossing. The shoulder moves independently of
    # the head's small compensation in the glide.
    s=bell(f,321,339,351,376)
    # Follow the line of the sunlight in towards the ledge. Shorten
    # the throw of the moving shadow without displacing its centre.
    flight=bell(f,90,116,124,160)
    offset=3.98*flight-.38*bell(f,122,135,144,158)
    offset+=.595*bell(f,92,113,134,158)
    q=minus((x-.012*s,y-.047*s,z+.036*s),scaled(base.SUN_DIR,offset))
    # Ease into formation slightly early, checking the lateral drift
    # through the glance. The head can be read as the gap still closes.
    if 325<f<363:
        q=plus(q,scaled(basis(*camera(f)[3:])[0],_catch(f)[0]*bell(f,325,329,360,363)))
    # Thread the stoop over the bright tongue of sand beyond the huts.
    # During the four trimming strokes allow the falcon to fall back
    # along the lens axis before it moves sideways through the edge.
    if 155<f<236 or 364<f<413:
        r,u,d=basis(*camera(f)[3:])
        bx,by,bz=(_drop if f<300 else _release)(f)
        # Fade the transverse speed as the two free flights resume.
        soft=bell(f,155,164,228,236) if f<300 else bell(f,364,369,404,413)
        delta=plus(scaled(r,bx),plus(scaled(u,by),scaled(d,bz)))
        q=plus(q,scaled(delta,soft))
    return q

_catch=spline(((325,0),(329,0),(335,-.031),(341,-.071),(344,-.055),
               (348,0),(351,.020),(354,.016),(360,0),(363,0)))
_drop=spline(((155,0,0,0),(164,0,0,0),(174,.183,.053,-.091),
    (181,.341,-.214,-.224),(187,.252,-.441,-.361),
    (193,.048,-.533,-.502),(200,-.061,-.39,-.487),(207,.117,-.203,-.32),
    (218,.06,-.047,-.08),(228,0,0,0),(236,0,0,0)))
_release=spline(((364,0.0000,0.0000,0.0000),(369,0.0000,0.0000,0.0000),
    (373,0.0278,0.0002,-0.0176),(376,0.0685,-0.0048,-0.0075),
    (379,0.1118,0.0076,-0.0202),(382,0.1280,0.0535,-0.0433),
    (385,0.0219,0.1164,-0.0719),(388,-0.0647,0.1617,-0.1250),
    (391,-0.1544,0.1912,-0.1924),(394,-0.2982,0.1881,-0.2437),
    (397,-0.4463,0.1859,-0.2185),(400,-0.4619,0.2398,-0.1503),
    (404,-.3597,.2655,.0076),(409,-.095,.092,.014),(413,0,0,0)))

def attitude(f):
    h,p=base.track_angles(leader,f)
    meet=bell(f,318,341,371,380)
    stoop=bell(f,146,174,193,210)
    draw=bell(f,316,333,338,350)
    # Account for the rig's own in-plane shoulder rotation and roll cues.
    cant=4.72*meet+6.8*stoop
    lean=.46*meet-15.8*draw+2.1*stoop
    lean+=26.*bell(f,98,114,136,153)
    lean+=21.5*bell(f,110,127,132,147)
    lean+=12.9*bell(f,167,185,198,212)
    cant-=10.*bell(f,164,181,200,220)
    lean-=9.8*bell(f,371,379,381,388)+5.3*bell(f,388,392,397,404)
    cant-=6.15*bell(f,387,394,398,407)
    plane=bell(f,166,185,194,210)
    return (h-_trim(f)[0]+cant+1.8*plane,
            p+4.+7.8*plane+4.8*bell(f,104,119,128,140)+5.8*bell(f,323,349,380,398),
            _bank(f)[0]-lean+5.65*plane)

def write_camera(scene):
    import craft
    from mathutils import Matrix
    track=[]
    prev=None
    for f in range(base.FRAMES+2):
        x,y,z,h,p,b=camera(f)
        r,u,d=basis(h,p,b)
        q=Matrix((r,u,scaled(d,-1))).transposed().to_quaternion()
        if prev and q.dot(prev)<0:q.negate()
        prev=q
        track.append(((x,y,z),tuple(q)))
    # Keep the original seeded mount tremble, baked by base on delta channels.
    for fc in craft.curves(scene.camera):
        if fc.data_path not in ('location','rotation_quaternion'):continue
        channel=int(fc.data_path=='rotation_quaternion')
        for pt in fc.keyframe_points:
            pt.co.y=track[round(pt.co.x)][channel][fc.array_index]
            pt.interpolation='LINEAR'
        fc.update()
