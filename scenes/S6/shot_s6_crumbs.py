"""Two small breaks from the roll, either side of the cutting board."""
from math import sin, cos, radians, tau, pi, exp
from random import Random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# x and y in mm about each tear, length, breadth, height, angle,
# fraction of the torn inside that shows, turn of the broken edge
GROUPS = [
    ((-1.655,-1.815), (
        ( -2,  1, 11., 7.5, 5.7, 31,.70, .86),
        (  9,  3, 4.7, 3.8, 3.4, 118,.86, .13),
        ( -17, 14, 4.1, 2.8, 2.2, -23,.61,-.61),
        ( 20,-13, 4.0, 2.3, 1.6,  54,.50, .37),
        (-27,  2, 4.9, 3.1, 2.6, -61,.87, .62))),
    ((-2.190,-2.015), (
        ( -5,  6, 18.,10.8, 3.95,  8,.48,-.33),
        (  6, 17, 6.0, 4.7, 3.1, -28,.54,-.20),
        (-11, 14, 4.2, 3.0, 2.4,  76,.28,-.35),
        (  9,  1, 3.6, 2.6, 1.9, -72,.75, .10),
        ( 22, 11, 4.3, 3.1, 1.8, -30,.59,-.23),
        (-23,  6, 4.4, 3.2, 2.4, -22,.81, .10),
        ( 34, 10, 5.6, 3.6, 2.8,  91,.65,-.13)))
]


def door():
    # The panel, its flush infills and the rim of the rebate are all
    # possible bearing surfaces. Ray-cast them in the assembled set.
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for ob in bpy.context.scene.objects:
        if ob.type=='MESH' and ob.name.startswith('DOORS_blue_') and not ob.hide_render:
            m = ob.evaluated_get(dg).matrix_world.copy()
            parts.append((BVHTree.FromObject(ob,dg),m,m.inverted()))
    def paint(x,y):
        high = None
        for tree,m,inv in parts:
            p,_,_,_ = tree.ray_cast(inv @ Vector((x,y,.81)), -inv.col[2].xyz, .064)
            if p is not None:
                h = (m @ p).z
                high = h if high is None else max(high,h)
        return high
    return paint


def piece(row,rng):
    dx,dy,l,w,h,yaw,open_edge,tilt = row
    angle = radians(yaw)
    n = 44 if l>8 else 22
    steps = 23 if l>8 else 12
    # Roughly elliptical, but with tooth marks and a few larger lobes.
    radii = [rng.uniform(.76,1.14) for i in range(n//2)]
    side = rng.choice((-1,1))
    # Tear exposes some of the larger air cells on the upper surface.
    holes = [(rng.uniform(-.72,.72),rng.uniform(-.71,.71),
              rng.uniform(.11,.23),rng.uniform(.09,.275)) for i in range(12 if l>8 else 3)]
    v, fray, faces = [], [], []
    for k in range(steps+1):
        t = k/steps
        r = (.54+.46*sin(t*pi*1.26)**.68 if t<.40
             else max(.002,1-((t-.40)/.60)**1.59)**.56)
        for j in range(n):
            phi = tau*(j+rng.uniform(-.29,.29))/n
            radius = radii[j//2]
            if j%2:
                radius = .5*(radius+radii[((j+1)//2)%(n//2)])
            rho = r*radius*rng.uniform(.91,1.09)
            x = cos(phi)*rho+.19*t+.08*rho*sin(3*phi)
            y = sin(phi)*rho*(1-.27*x)+.06*x*x
            # One edge of the crust is broken across the bubbles.
            if l>8:
                y += .062*rho*sin(5*phi+.5)+.042*rho*cos(9*phi)+.27*x*x
            torn = side*y+.46*t+open_edge-.61+x*tilt
            bite = sum(depth*exp(-((x-u)**2+(y-vv)**2)/size**2)
                       for u,vv,size,depth in holes)
            z = t*(.91-.18*x+.09*y)+(.029 if l>8 else .065)*rng.uniform(-1.,1.)
            if l>8:
                z += .126*t*(sin(x*11.7+y*5.2)*cos(y*7-x*6.3))
                z -= .3*max(0.,x+.39*y-.21)**1.7
            z -= bite*min(1,t**3*1.91)
            z += (.09 if h>l*.25 else .21)*max(0,1.4*x*x-.24)
            if k==0:
                z = max(0,z)*.1
            v.append((x,y,max(.015 if k else 0,z)))
            fray.append(max(0.,min(1., .36 + torn*1.78 + rng.uniform(-.21,.15))))
            if k:
                a = n*(k-1)
                b = a+(j+1)%n
                faces.append((a+j,b,b+n,a+j+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(n*steps,n*steps+n))])
    low = [min(c[i] for c in v) for i in range(3)]
    high = [max(c[i] for c in v) for i in range(3)]
    points = []
    for c in v:
        x,y,z = ((u-a)/(b-a) for u,a,b in zip(c,low,high))
        x,y = l*(x-.5), w*(y-.5)
        points.append(((dx+x*cos(angle)-y*sin(angle))*.001,
                       (dy+x*sin(angle)+y*cos(angle))*.001, z*h*.001))
    return points,faces,fray


def apply():
    toast = bpy.data.materials.get('SUPPER_toast')
    if not toast:
        return
    rng = Random(2332)
    paint = door()
    # Use the roll's own crust, fray mask, and porous interior shader.
    for name,((x,y),group) in zip(('Olives','Saucer'),GROUPS):
        verts,faces,inside = [],[],[]
        heights = []
        for row in group:
            points,polys,fray = piece(row,rng)
            contact = []
            for u,v,w in points:
                if w < .001:
                    surface = paint(x+u,y+v)
                    if surface is not None:
                        contact.append(surface-w)
            h = (max(contact) if contact else .8)-.000024
            heights.append(round(h,5))
            q = len(verts)
            verts.extend((u,v,w+h-.8) for u,v,w in points)
            faces.extend([i+q for i in p] for p in polys)
            inside.extend(fray)
        me = bpy.data.meshes.new('S6_Crumbs_'+name)
        me.from_pydata(verts, [], faces)
        me.materials.append(toast)
        me.attributes.new('SUPPER_fray','FLOAT','POINT').data.foreach_set('value',inside)
        for f in me.polygons:
            f.use_smooth = len(f.vertices)==4 and rng.random()<.81
        me.update()
        ob = bpy.data.objects.new(me.name,me)
        ob.location = x,y,.8
        bpy.context.scene.collection.objects.link(ob)
        print('S6 crumbs', name, heights)
