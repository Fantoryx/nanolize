"""Borrowed crockery at dusk. All profiles and local dimensions below in mm.
World anchors in metres from base.DISHES, B.CUT and B.LAND. State D only.

Start with build() at the end. Each helper handles one family, using local
coordinates and point attributes for its finish. Sizes and offsets in
profiles are millimetres. here() adds them to metre anchors. The painted
surfaces are at B.TOP, with three inset seats specified directly in DISHES.

S4 f20 shows the pinched spout against the knife. In S6 use f11 for the
torn side of the small roll, f95 for flakes and f111 for the olives.
S8 f63 shows the red end as the board lands. Values in TAPS are GLOBAL.

SETTLED and PLUMS are baked local positions (mm) and XYZ rotations
(radians). BLUE_TRAIL, RED_TRAIL and KERNELS are relative to the two
board centres. These lists are adjacent to their builders. Check contact
again if a section, a seed or a settled transform changes.
"""
from math import sin, cos, pi, atan2, exp, hypot, radians as rad, tau
from random import Random
from pathlib import Path

import bpy
from mathutils import Vector as V, Euler
from mathutils.bvhtree import BVHTree
import base as B

ID = 'SUPPER'
MM = .001
D = B.DISHES

# Contact fits depend on the selected seeds. Variation between dishes also
# uses their fixed names, independent of build order, lens and frame number.
SEED = 38591
OLIVE_SEED, OLIVE_STEP = SEED, 712
PLUM_SEED, PLUM_STEP = SEED+590, 127
TORN_SEED = SEED+2873
SCATTER_SEED = SEED+37
PLATE_SEEDS = {'roll': SEED+76, 'loaf': SEED+165}

N_GREEN, N_BLACK = 12, 3
N_STACK, N_SIDE, N_CUPS, N_TOMATO = 5, 3, 2, 5
N_BLUE, N_RED, N_SEED = 34, 15, 9
N_ROLL_FLAKES, N_LOAF_FLAKES = 25, 12
# Four flakes lie beside the tear. Local x, y and amount of exposed crumb.
TORN_FLAKES = {16:(53.84,11.52,.385), 0:(51.51,16.78,.71),
               12:(49.83,12.94,.267), 3:(61.28,6.14,0.)}
# Crust and crumb from a single pull. Coordinates, length and exposed crumb.
PULL_FLAKES = {
    'roll': {18:(28.2,34.5,5.96,.64),19:(32.7,36.8,2.68,.42),20:(32.9,31.1,2.32,.74),
             21:(24.45,37.11,1.89,.12),22:(25.43,39.4,1.24,.71),
             23:(34.69,28.1,4.12,.12),24:(18.6,42.9,3.72,.39)},
    'loaf': {9:(69.41,41.27,4.86,.31),10:(74.62,39.1,2.37,.13),11:(74.8,47.34,3.57,.27)}
}
N_RIM, N_FOOT, N_DRIPS, N_BRUISE, N_SMEAR = 2, 1, 3, 2, 4

# Local knock angle in radians, radius, strike height, half width and depth.
RIM_CHIPS = {'olive_bowl': (-2.532,80,40.5,6.81,2.91),
             'roll_saucer': (1.937,85,21,5.47,1.94)}
FOOT_CHIPS = {'green_jug': (.704,50,0,6.68,2.651)}
RUNS = ((-1.338,151,4.72,.96), (-1.61,187,3.23,.71), (-.243,173,5.26,1.07))
JUG_YAW = rad(128)  # Turned slightly away from the knife silhouette.
BLACK, BRUISED = (3,9,12), (7,13)
BOWL_SECTORS = 236

# Global frame, travel in mm, yaw in radians, launch speed in metres/second.
# Include shutter handles. The lighter blue flake also starts to move just
# ahead of the second impact (skitter, below).
TAPS = {('blue',3): (417,-.817,.412,-.18,.096),
        ('red',5): (667,3.168,1.14,.51,.168)}

# --- Materials and mesh helpers
def here(p,x=0,y=0,z=0):
    return V(D[p] if isinstance(p,str) else p) + V((x,y,z))*MM


def colour(s):
    v = [int(s[i:i+2],16)/255. for i in (0,2,4)]
    return tuple((t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4) for t in v)+(1.,)


def surface(name,c,r=.41,metal=0,coat=0):
    m=bpy.data.materials.new(ID+'_'+name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=colour(c)
    bs.inputs['Roughness'].default_value=r
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.183
    m.diffuse_color=colour(c)
    return m

# --- Textures in object coordinates. Mapped in metres (incl. roughness and coat).
def mark(o,name,values):
    layer=o.data.attributes.new(ID+'_'+name,'FLOAT','POINT')
    layer.data.foreach_set('value',values)


class Paint:
    """Build a material from shader sockets, in local coordinates."""
    def __init__(self,m):
        self.m=m
        self.t=m.node_tree
        self.bs=self.t.nodes.get('Principled BSDF')
        self.xyz=self.node('TexCoord').outputs['Object']

    def node(self,kind,**props):
        n=self.t.nodes.new('ShaderNode'+kind)
        for key,val in props.items(): setattr(n,key,val)
        return n

    def wire(self,n,i,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.t.links.new(v,n.inputs[i])
        else: n.inputs[i].default_value=colour(v) if isinstance(v,str) else v

    def set(self,key,val):
        self.wire(self.bs,key,val)

    def attr(self,key):
        return self.node('Attribute',attribute_name=ID+'_'+key).outputs['Fac']

    def math(self,op,*args):
        n=self.node('Math',operation=op)
        for i,a in enumerate(args): self.wire(n,i,a)
        return n.outputs[0]

    def mul(self,a,b):
        return self.math('MULTIPLY',a,b)

    def add(self,a,b):
        return self.math('ADD',a,b)

    def ma(self,a,b,c):
        return self.math('MULTIPLY_ADD',a,b,c)

    def vec(self,op,a,b):
        n=self.node('VectorMath',operation=op)
        self.wire(n,0,a)
        self.wire(n,1,b)
        return n.outputs[0]

    def mix(self,f,a,b,mode='MIX'):
        n=self.node('MixRGB',blend_type=mode)
        for i,v in enumerate((f,a,b)): self.wire(n,i,v)
        return n.outputs[0]

    def scale(self,x,lo,hi,left=0,right=1):
        n=self.node('MapRange',clamp=True)
        for i,a in enumerate((x,lo,hi,left,right)): self.wire(n,i,a)
        return n.outputs[0]

    def ramp(self,fac,*stops):
        n=self.node('ValToRGB')
        self.wire(n,0,fac)
        el=n.color_ramp.elements
        for i,(f,c) in enumerate(stops):
            e=el[i] if i<2 else el.new(f)
            e.position=f
            e.color=colour(c) if isinstance(c,str) else c
        return n.outputs[0]

    def noise(self,freq,detail=3,rough=.62,vec=None,dist=0):
        n=self.node('TexNoise')
        self.wire(n,'Vector',self.xyz if vec is None else vec)
        for k,v in [('Scale',freq),('Detail',detail),('Roughness',rough),('Distortion',dist)]:
            self.wire(n,k,v)
        return n.outputs['Fac']

    def cells(self,freq,edge=False,vec=None):
        n=self.node('TexVoronoi',feature='DISTANCE_TO_EDGE' if edge else 'F1')
        self.wire(n,'Vector',self.xyz if vec is None else vec)
        self.wire(n,'Scale',freq)
        return n.outputs['Distance']

    def bump(self,h,mm,strength=.65,normal=None,coat=True):
        n=self.node('Bump')
        self.wire(n,'Height',h)
        self.wire(n,'Distance',mm*MM)
        self.wire(n,'Strength',strength)
        if normal: self.wire(n,'Normal',normal)
        self.set('Normal',n.outputs[0])
        if coat: self.set('Coat Normal',n.outputs[0])
        return n.outputs[0]

    def sss(self,amt,mm):
        self.set('Subsurface Radius',(1,.68,.39))
        self.set('Subsurface Scale',mm*MM)
        self.set('Subsurface Weight',amt)

    def finish(self):
        # Arrange the graph so that upstream work is easy to inspect.
        output=self.t.nodes.get('Material Output')
        sources={}
        for link in self.t.links:
            sources.setdefault(link.to_node,[]).append(link.from_node)
        levels={output:0}
        todo=[output]
        while todo:
            n=todo.pop()
            for p in sources.get(n,()):
                if levels.get(p,-1)<=levels[n]:
                    levels[p]=levels[n]+1
                    todo.append(p)
        pos={}
        for n,d in levels.items():
            n.location=(400-310*d,pos.get(d,350))
            pos[d]=n.location.y-510
        return self.m


def mesh(name,p,verts,faces,mat,indices=None,smooth=True):
    """Build at world p (m or dish key) with object-local vertices in mm."""
    data=bpy.data.meshes.new(ID+'_'+name)
    data.from_pydata([(x*MM,y*MM,z*MM) for x,y,z in verts],[],faces)
    if not isinstance(mat,(tuple,list)): mat=[mat]
    for m in mat: data.materials.append(m)
    if indices is not None: data.polygons.foreach_set('material_index',indices)
    if smooth: data.polygons.foreach_set('use_smooth',[True]*len(faces))
    data.update()
    o=bpy.data.objects.new(data.name,data)
    TABLE.objects.link(o)
    o.location=here(p)
    return o


def raycaster(o):
    # In local coordinates. Avoid re-evaluating the entire set or relying
    # on another package's objects being present.
    tree=BVHTree.FromPolygons([v.co for v in o.data.vertices],
                              [p.vertices[:] for p in o.data.polygons])
    def cast(start,direction):
        p,n,i,d=tree.ray_cast(start,direction)
        if i is None: raise ValueError("Missed "+o.name+" at "+str(start))
        return p,n
    return cast


def rings(name,p,rows,mat,sections=None):
    """Sweep bottom-to-top or from underside through rim to centre."""
    n=len(rows[0])
    faces=[tuple(range(n-1,-1,-1))]
    idx=[0]
    for i in range(len(rows)-1):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
            idx.append(sections.get(i,0) if sections else 0)
    faces.append(tuple(range(n*(len(rows)-1),n*len(rows))))
    idx.append(0)
    return mesh(name,p,[v for row in rows for v in row],faces,mat,idx)


def pot(name,p,profile,glaze,n=64,sections=None,deform=None):
    phase=Random(name).uniform(0,tau)
    rows=[]
    for i,(r,z) in enumerate(profile):
        row=[]
        for j in range(n):
            a=j*tau/n
            rr=r*(1+.005*cos(2*a+phase)+.002*sin(3*a-phase+.013*z)+.001*sin(7*a+phase))
            zz=z+min(1,max(0,(z-11)/8))*(.34*sin(2*a+phase)+.17*sin(a+2*phase)+.10*cos(6*a-phase))
            if deform: rr,zz=deform(i,a,rr,zz)
            row.append((rr*cos(a),rr*sin(a),zz))
        rows.append(row)
    return rings(name,p,rows,glaze,sections)


def ball(name,p,axes,m,n=20,k=12,yaw=0):
    rows=[]
    for i in range(k+1):
        b=(i/k-.5)*(pi-.14)
        rows.append([(cos(b)*cos(tau*j/n)*axes[0],cos(b)*sin(tau*j/n)*axes[1],sin(b)*axes[2]) for j in range(n)])
    o=rings(name,p,rows,m)
    o.rotation_euler.z=rad(yaw)
    return o


# --- Thrown clay and local chips in the glaze.
def clay_foot():
    p=Paint(M['foot'])
    kiln=p.noise(50,4,.57)
    grit=p.noise(708,3,.68)
    granule=p.scale(p.cells(297),.125,.027)
    biscuit=p.ramp(p.ma(kiln,.62,p.mul(grit,.38)),(.27,'865733'),(.5,'B0855F'),(.71,'CCAA82'))
    p.set('Base Color',p.mix(granule,biscuit,'6A472E'))
    p.set('Roughness',p.ma(kiln,.411,.52))
    p.bump(p.ma(granule,-.42,grit),.205,.79)
    p.finish()


def broken_clay():
    p=Paint(surface('chamotte','AF7545',.71))
    shale=p.noise(636,3,.67)
    p.set('Base Color',p.ramp(shale,(.31,'976F4D'),(.50,'C39872'),(.674,'E2C4A0')))
    p.set('Roughness',p.ma(shale,.35,.41))
    p.bump(shale,.437,.75)
    return p.finish()


def join_patch(bm):
    """Resolve the edges between a locally refined surface and its coarser ring."""
    import bmesh
    transition=[f for f in bm.faces if 4<len(f.verts)<16]
    bmesh.ops.triangulate(bm,faces=transition,ngon_method='BEAUTY')


def notch(o,foot=False):
    """Spall the corner. Subdivide just the knock site to resolve the broken edge."""
    import bmesh
    chips=FOOT_CHIPS if foot else RIM_CHIPS
    name=o.name[len(ID)+1:]
    if name not in list(chips)[:N_FOOT if foot else N_RIM]:return
    angle,radius,rim_z,length,depth=chips[name]
    m=o.data
    m.materials.append(M['chip'])
    bm=bmesh.new()
    bm.from_mesh(m)
    rng=Random(name+' flake')
    def relative(v):
        x,y,z=v.co*1000
        a=atan2(y,x)
        d=atan2(sin(a-angle),cos(a-angle))*radius
        return a,d,radius-hypot(x,y),z-rim_z if foot else rim_z-z
    site=set()
    for v in bm.verts:
        _,d,dr,dz=relative(v)
        if abs(d)<length+2 and dr<4.34 and dz<4.92:
            for f in v.link_faces:site.update(f.edges)
    bmesh.ops.subdivide_edges(bm,edges=sorted(site,key=lambda e:e.index),cuts=3,use_grid_fill=True)
    damaged=set()
    for v in bm.verts:
        a,d,dr,dz=relative(v)
        if abs(d)>length+2.6 or dz>5.9 or dr>5.4:continue
        # Shell fracture, shallow across the lip and fluted into the biscuit.
        s=d+dz*.33-dr*.28
        facet=1.
        if name=='olive_bowl':
            # Two unequal planes meet at the edge of the broken glaze.
            q=s/length
            u=(q+.042)**2+((dr-.38+.15*q)/3.24)**2+((dz-.59-.65*q)/3.65)**2
            u+=.178*abs(q+.51)+.064*sin(d*.8+dr*1.24)-.087
            u+=.063*cos(1.21*d+dz*.91)+.073*sin(1.13*dr-1.08*dz)+.026*rng.uniform(-1,1)
            facet=max(.19,.923-.156*abs(d-.51*dz+dr*.12+.8)+.105*abs(d+.44*dz-1.28))
        else:
            u=(s/length)**2+((dr-.79)/3.15)**2+((dz-.65)/3.42)**2
            u+=.103*sin(d+dr*.63+dz*.4)+.067*cos(2.3*d+.4*dr)+.052*sin(4*d+3.8*dz)
            u+=.039*rng.uniform(-1,1)
        if u>=1:continue
        damage=(1-u)**.83*depth*facet
        v.co.x-=MM*cos(a)*damage*.63
        v.co.y-=MM*sin(a)*damage*.63
        v.co.z+=MM*damage*(.692 if foot else -.789)
        if u<.857:damaged.add(v)
    # Porous clay diffuses where the glassy skin has chipped away.
    bm.faces.index_update()
    faces={f for v in damaged for f in v.link_faces}
    bmesh.ops.triangulate(bm,faces=sorted(faces,key=lambda f:f.index),quad_method='BEAUTY')
    for f in {f for v in damaged for f in v.link_faces}:
        if len(damaged.intersection(f.verts))>=2:
            f.material_index=len(m.materials)-1
            f.smooth=False
    join_patch(bm)
    bm.to_mesh(m)
    bm.free()
    m.update()


# Firing colours under the glaze. Pooling, iron bleed and bare biscuit are
# separate so the same glaze can be used on the inside and on the lip.
CUPBOARDS={
    'basalt':('435D64','687E87','94ABB2','293E51','B9A88F',.048),
    'grey':('70838E','93A4A4','B9C2B7','445C7B','CDB799',.036),
    'sage':('707662','8E987D','AFB799','505E44','BDAC86',.076),
    'clotted':('B0A38C','D3C6AC','DED8C8','848C86','A57C4A',.056),
    'teal':('2F7168','58998D','7EB6A0','1A5651','B9B198',.035),
    'sky':('5E738A','7996A6','A6B8B9','324B69','CDC3B0',.058),
    'pine':('284B38','4C7758','789769','162E21','A59256',.089)
}


def plate_scuffs(p,coords):
    """Faint marks from cutlery inside a well. Two directions of use."""
    slit=[]
    across=p.vec('CROSS_PRODUCT',coords,(0,0,1))
    for axis,direction in [(coords,(.16,6.,3)),(across,(.18,5.2,3))]:
        grain=p.vec('MULTIPLY',axis,direction)
        n=p.noise(344,2.4,.614,vec=grain)
        slit.append(p.scale(n,.698,.795))
    strikes=p.math('MAXIMUM',*slit)
    return p.mul(p.attr('scuff'),strikes)


def glaze_checking(p,coords,tint):
    """A few short discoloured checks under old pale glaze."""
    warp=p.node('TexNoise')
    p.wire(warp,'Vector',coords)
    p.wire(warp,'Scale',187)
    p.wire(warp,'Detail',3)
    perturb=p.vec('MULTIPLY',warp.outputs['Color'],(.0051,.0051,.0051))
    cells=p.cells(114,edge=True,vec=p.vec('ADD',coords,perturb))
    hairline=p.scale(cells,.018,.002)
    return p.mul(hairline,p.scale(tint,.503,.301))


def glazes():
    for key,(thin,body,pale,deep,biscuit,density) in CUPBOARDS.items():
        p=Paint(M[key])
        pool=p.attr('pool')
        loss=p.attr('lip')
        muggy=key in ('sky','pine','teal','clotted')
        # Shift the iron grain on each piece. Keep the handle and the
        # green jug in the same coordinates through the slip joint.
        seed=.491 if key=='pine' else p.node('ObjectInfo').outputs['Random']
        local=p.xyz
        if key!='pine':p.xyz=p.vec('ADD',local,p.vec('MULTIPLY',seed,(.378,-.428,.234)))
        vec=p.vec('MULTIPLY',p.xyz,(1.54,1.54,.46)) if muggy else p.xyz
        tint=p.noise(28,3,.57,vec,.39)
        grit=p.noise(567,2.5,.61)
        micro=p.noise(1483,2,.68)
        speck=p.cells(226 if key=='sage' else 140)
        stain=p.scale(p.ma(grit,-.087,speck),density+.03,density-.054)
        stain=p.mul(stain,p.scale(tint,.288,.621,.143,1))
        drifts=p.ma(seed,.116,p.mul(tint,.876))
        c=p.ramp(drifts,(.26,thin),(.505,body),(.726,pale))
        glaze=p.scale(p.ma(grit,.24,pool),.14,1.19)
        c=p.mix(glaze,c,deep)
        worn=p.scale(p.ma(micro,.28,p.ma(tint,.35,loss)),.49,1.26)
        c=p.mix(worn,c,biscuit)
        c=p.mix(stain,c,'59462C' if key!='pine' else '352D13')
        rough=p.ma(worn,.109,p.ma(tint,.29,p.bs.inputs['Roughness'].default_value-.154))
        residue=scuff=checks=None
        if key in ('sage','grey','basalt'):
            scuff=plate_scuffs(p,p.xyz)
            c=p.mix(p.mul(scuff,.41),c,'655645')
            rough=p.ma(scuff,.22,rough)
        if key in ('sage','teal'):
            checks=glaze_checking(p,p.xyz,tint)
            c=p.mix(p.mul(checks,.41),c,'645243')
            rough=p.ma(checks,.116,rough)
        if key in ('sage','basalt'):
            # The plate caught a little fine meal when the bread was put
            # down. The mask is confined to the two bread plates.
            veil=p.noise(104,3.7,.668,dist=.126)
            loose=p.scale(p.ma(micro,.41,p.ma(veil,.44,p.mul(grit,.15))),.565,.697)
            residue=p.mul(p.attr('meal'),loose)
            c=p.mix(residue,c,'EDCF9E')
            rough=p.ma(residue,.432,rough)
        if key in ('grey','basalt','teal'):
            # Iron underglaze line shared by the three smaller dishes.
            # The dark pair has a much broader pale break in the glaze.
            drag=p.ma(p.attr('fillet'),1.,p.ma(grit,.232,p.mul(tint,.291)))
            stroke=p.scale(drag,.592,.97)
            pigment={'grey':'344865','basalt':'BBAE8B','teal':'235653'}[key]
            c=p.mix(p.mul(stroke,.846),c,pigment)
            rough=p.ma(stroke,-.067,rough)
        p.set('Base Color',c)
        p.set('Roughness',rough)
        p.set('Coat Roughness',p.ma(glaze,-.062,p.ma(grit,.24,.079)))
        # Thrown ridges below the glaze, strongest on the jug's shoulder.
        p.xyz=local
        if muggy:
            sep=p.node('SeparateXYZ')
            p.wire(sep,0,p.xyz)
            coord=sep.outputs[2]
        else:
            d=p.node('VectorMath',operation='LENGTH')
            p.wire(d,0,p.vec('MULTIPLY',p.xyz,(1,1,0)))
            coord=d.outputs['Value']
        ridges=p.math('SINE',p.ma(coord,938 if muggy else 1690,p.mul(tint,4.61)))
        relief=p.ma(ridges,.21 if muggy else .067,p.ma(tint,2.11,p.ma(grit,.34,p.mul(stain,-.57))))
        if scuff:relief=p.ma(scuff,-.872,relief)
        if checks:relief=p.ma(checks,-.566,relief)
        if residue:relief=p.ma(residue,.776,relief)
        p.bump(relief,.129 if key!='pine' else .205,.65)
        p.finish()


def dipped(o,n,levels,worn,func=None):
    """Wheel section controls how much colour accumulated in a groove."""
    pools=[]
    edges=[]
    for i,v in enumerate(o.data.vertices):
        a=tau*(i%n)/n
        x,y,z=v.co*1000
        band=i//n
        e=levels.get(band,0)
        c=worn.get(band,0)
        if func:
            f=func(band,a,z)
            e+=f
        pools.append(min(1,e*(.87+.096*cos(a*7+z*.11)+.12*sin(3*a-z*.035))))
        edges.append(min(1,c*(.74+.29*sin(a*3)+.11*cos(a*12+.2*z))))
    mark(o,'pool',pools)
    mark(o,'lip',edges)
    return o


# --- Plate profiles support nesting and the fitted bread and fork.
def plate(name,p,r,h,glaze,n=64):
    f=r*.43
    tall=glaze==M['basalt']
    broad=glaze==M['grey']
    # The basin is dead flat up to .53r, so the next foot can sit off axis.
    profile=[(f-6,4),(f-5,3.4),(f-4,.7),(f-3.3,0),(f-.7,0),(f,.65),
             (f+.7,3.8),(f+3,4.5),(.625*r,5.6),(.751*r,.4*h),
             (.91*r,.68*h),(r-1.6,h-4.2),(r-.42,h-3.1),(r,h-2.2),(r-.39,h-.81),(r-1.45,h),
             (r-2.52,h-.05),(r-3.51,h-.67),(r-4.65,h-1.66),(.862*r,h*.792),(.715*r,12.2),
             (.621*r,10.35),(.53*r,10),(.35*r,10)]
    if tall:
        profile[10]=(.894*r,.549*h)
        profile[19]=(.841*r,.659*h)
    if broad:
        profile[10]=(.86*r,.69*h)
        profile[19]=(.812*r,.82*h)
        profile[20]=(.724*r,.672*h)
    sections={i:1 for i in (1,2,3,4,5)}
    o=pot(name,p,profile,[glaze,M['foot']],n,sections)
    tone={5:.34,6:.34,12:.21,13:.31,14:.36,18:.84 if tall else .47,19:.12,21:.17}
    bare={14:.51,15:.88,16:.64,17:.396}
    if glaze==M['sage']:
        tone.update({10:.23,13:.51,17:.74,18:.47,20:.15})
        bare.update({14:.692,15:1.,16:.56,17:.13})
    if glaze in (M['sage'],M['grey'],M['basalt']):
        mark(o,'scuff',[B.ease(i,17,22) for i in range(len(profile)) for _ in range(n)])
    if glaze in (M['grey'],M['basalt']):
        if name.startswith('stack_'):
            bands={13:.27,14:1.,15:.8,16:.41} if tall else {12:.78,13:.38,17:.42,18:1.25}
        elif name=='flat_plate':
            bands={13:.43,17:1.02,18:.22}
        else:bands={}
        mark(o,'fillet',[bands.get(i,0)*(.862+.21*cos(5*a+i)+.24*sin(3*a+r))
              for i in range(len(profile)) for a in (j*tau/n for j in range(n))])
    if name in ('roll_saucer','loaf_plate'):
        # A sweep rather than a perfect ring in the well.
        sweep=[]
        for j,v in enumerate(o.data.vertices):
            x,y,z=v.co*1000
            a=atan2(y,x)
            level={19:.093,20:.337,21:.473,22:.627,23:.449}.get(j//n,0)
            amount=.6+.337*sin(3*a+.456)+.22*cos(8*a)+.096*cos(12*a+.709)
            sweep.append(max(0,amount)*level)
        mark(o,'meal',sweep)
    elif glaze in (M['sage'],M['basalt']):
        mark(o,'meal',[0.]*len(o.data.vertices))
    return dipped(o,n,tone,bare)


def plates():
    roll=plate('roll_saucer','roll',85,21,M['sage'],184)
    notch(roll)
    plate('loaf_plate','loaf',110,27,M['basalt'])
    service=plate('flat_plate','fork',100,20,M['grey'])
    service.data.materials[0]=M['basalt']
    mark(service,'meal',[0.]*len(service.data.vertices))
    plate('tomato_plate','tomatoes',90,25,M['clotted'])
    stack=[(1.8,-1.4,80.1,21.3),(-4.1,2.8,79.4,23),(-9.83,6.2,80.7,20.8),
           (-3.27,2.51,80.12,22.8),(2.74,-1.04,79.7,21)]
    for i,(x,y,r,h) in enumerate(stack[:N_STACK]):
        plate('stack_%d'%i,here('stack',x,y,i*10),r,h,M['basalt' if i in (1,3) else 'grey'],48 if i<4 else 56)
    for i,(x,y) in enumerate([(0,0),(-2,-3.6),(1,-4.4)][:N_SIDE]):
        plate('spare_%d'%i,here('plates',x,y,i*10),73,22,[M['basalt'],M['grey'],M['sage']][i],36)


def cups():
    """Straight teal beaker, pale footed wine cup and squat blue tumbler."""
    profiles=[
        ('teal','teal',68,
         [(25,3),(27,1),(28,0),(31,0),(32,1),(32.1,2.9),
          (32.44,5),(33.51,7.51),(34.59,10.63),(35.12,14.7),
          (35.43,23),(35.61,48),(36.3,81),(36.5,92),
          (36.84,95),(37,97.3),(36.88,98.91),(36.08,99.69),
          (34.8,100),(33.86,99.46),(33.23,98.55),(33.13,96),
          (32.14,61),(31.11,21),(30.64,14),(29,10),(25,8),(21,8)],
         {5:.38,6:.64,7:.31,12:.092,14:.58,15:.81,16:.41,19:.51,22:.173,26:.29},
         {15:.11,16:.46,17:.91,18:.674,19:.37}),
        ('cup1','clotted',40,
         [(18,3),(20,1),(21,0),(24,0),(25,1),(25,3.3),
          (24.1,4.47),(21.97,6.31),(21,8.5),(22.3,12.11),(25.61,17.81),
          (30,31),(33,51),(34,73),(33.38,81),(33.52,86),(33.94,88),
          (33.43,89.52),(32.14,90),(30.87,89.74),(30.33,88),(29.71,83),
          (29.38,61),(27.62,43),(25,31),(19.8,19),(16,15),(12,12),(8,12)],
         {6:.28,7:.75,8:.63,9:.11,12:.08,14:.761,16:.21,20:.18},
         {5:.89,7:.18,15:.41,17:.74,18:.612,19:.39}),
        ('cup2','grey',40,
         [(17,3),(19,1),(20,0),(23,0),(24,1),(24.2,3),
          (26,7),(33.41,16),(37.4,24.53),(39.74,39),(40,47),
          (39.7,60),(40,65),(39.66,69),(39,70),
          (37.6,70),(36.74,69),(36.13,67),(35.91,64),
          (35.6,42),(33.43,29),(29,19),(21,10),(17,8),(13,8)],
         {5:.46,6:.67,9:.34,10:.51,11:.56,12:.04,13:.89,16:.51,21:.11},
         {11:.173,12:.31,14:.86,15:.451,16:.12})
    ]
    for key,colour_id,n,profile,tone,wear in profiles[:1+N_CUPS]:
        o=pot(key,key,profile,[M[colour_id],M['foot']],n,{i:1 for i in range(4)})
        dipped(o,n,tone,wear)
        if colour_id in ('grey','teal'):
            band={6:.87,7:1.04,8:.64,14:.48} if colour_id=='teal' else {}
            mark(o,'fillet',[band.get(i,0)*(.734+.29*cos(5*a+.53*i)+.17*cos(3*a))
                  for i in range(len(profile)) for a in (j*tau/n for j in range(n))])
        if colour_id=='grey':
            # Same glaze as the fork plate. No cutlery marks inside a cup.
            mark(o,'scuff',[0.]*len(o.data.vertices))


def vase():
    # Small bottle with a slightly swaying collared neck. The mouth stays empty.
    n=44
    def pull(i,a,r,z):
        return r+1.241*B.ease(z,96,217)*cos(a-.46),z
    o=pot('bottle_vase','vase',[(25,3),(28,0),(32,0),(33,2),(34,7),(42,17),(48,42),(49,65),
             (48,85),(43,113),(32,135),(21,149),(16,159),(15,176),(15,206),
             (18,212),(18,218),(17,220),(13,220),(12,218),(11,175),(13,157),
             (18,147),(28,133),(38,110),(43,85),(43,50),(37,20),(27,9),(23,8)],
             [M['sky'],M['foot']],n,{0:1,1:1,2:1},pull)
    dipped(o,n,{3:.57,4:.86,5:.36,8:.17,11:.27,12:.54,14:.76,15:.54,18:.27},{16:.22,17:.83,18:.36})

# The downward-flowing glaze thickened and stood slightly proud at its ends.
# --- The green jug stays on the table. GUESTS owns the moving pitcher.
def jug_run(i,a,z):
    if not (13<=i<=36):return 0
    value=0
    for theta,bottom,width,weight in RUNS[:N_DRIPS]:
        arc=(a-theta+.025*sin(.062*z)+.014*cos(.18*z))
        s=atan2(sin(arc),cos(arc))*47
        d=z-bottom
        if d < -24:continue
        value+=weight*(B.ease(d,-3,4)*exp(-(abs(s)/(width*(.66+.007*d)))**2.49)
                   +.68*exp(-((d-2)/5)**2-(s/(1.23*width))**2))
    return value


def jug():
    def lip(i,a,r,z):
        i=band[i]
        d=atan2(sin(a),cos(a))
        t=max(0,(z-193)/47)**1.63
        # thumb and two fingers pinch the edges inward
        spout=21.76*exp(-10.61*d*d)-6.42*exp(-31*(abs(d)-.493)**2)
        pull=t*(5.41*exp(-11*d*d)-1.09*exp(-14*(abs(d)-.61)**2))
        if 8<=i<=36:r+=.117*cos(z*.422+.73*sin(a))+.301*sin(z*.034+3*a+.144*sin(a))
        return r+spout*t+.78*jug_run(i,a,z),z+pull
    n=120
    outside=[(36,6),(41,5),(42,1),(43,0),(49,0),(50,1),(50,6),(52,9),
        (59,14),(65,21),(72,37),(78,58),(80,77),(79,95),(74,119),(65,142),
        (60.9,149),(58,154),(55,159),(51.5,164),(47,171),(44.7,175),(42.7,180),(41.63,185),
        (41,190),(41,195),(41.69,201),(42.46,207),(43.51,211),(45,217),(48,228),(50,231.16),
        (52,233.24),(52.31,235.35),(52.08,237.89),(51,239.45),(49.73,240)]
    inside=[(48.12,240.09),(46.75,239.25),(45.8,237),(44,232),(38.62,214),(36,195),
        (37,182),(38,176),(46,160),(60,139),(69,118),(74,96),(75,77),(72,57),(67,39),(60,26),(50,16),(37,13)]
    # More sections around the turn into the foot and across the shoulder.
    # Keep all the glaze stops in the original wheel-section coordinates.
    more={7:2,8:2,9:3,10:3,11:3,12:3,13:3,14:3,15:2}
    profile=[]
    band=[]
    waist=[(z,r) for r,z in outside[6:22]]
    for i,(r,z) in enumerate(outside+inside):
        profile.append((r,z))
        band.append(i)
        if i in more:
            for k in range(1,more[i]):
                t=k/more[i]
                h=z+t*(outside[i+1][1]-z)
                profile.append((B.at(waist,h)[0],h))
                band.append(i+t)
    def resample(stops):
        return {j:((1-a%1)*stops.get(int(a),0)+(a%1)*stops.get(int(a)+1,0))
                for j,a in enumerate(band)}
    body=resample({7:.37,8:.65,9:.22,11:.14,21:.19,23:.32,24:.27,
                   25:.18,31:.18,32:.51,33:.37,39:.43,40:.22})
    wear=resample({8:.14,34:.25,35:.84,36:.97,37:.49})
    j=pot('green_jug','green',profile,[M['pine'],M['foot']],n,{i:1 for i in range(1,7)},lip)
    j.rotation_euler.z=JUG_YAW
    dipped(j,n,body,wear,lambda i,a,z:jug_run(band[i],a,z))
    # Old knock in the biscuit where it landed hard on the sink.
    notch(j,foot=True)
    jug_handle(j)
    oil_print()


def jug_handle(body):
    # A pulled strap. The slip joints flare, the centre has thumb wear
    # and the lower end is pinched against the belly.
    guide=[(0,40,211,8.4,16),(4,48,214.5,8.1,14.5),(8,64,217,6,12.78),
           (13,85,214,5.7,11.41),(17,104,204,5.9,11.94),(20,117,188,6.61,11.43),
           (25,123,165,6.38,10.7),(30,121,146,6.17,10.64),(35,113,130,6.15,10),
           (39,98,113,6.03,9.84),(43,85,101,6.91,10.16),(46,76,95,8.74,13.23)]
    rows=[]
    cast=raycaster(body)
    n=20
    for i in range(47):
        x,z,h,w=B.at(guide,i)
        xa,za,_,_=B.at(guide,i-.28)
        xb,zb,_,_=B.at(guide,i+.28)
        norm=hypot(xb-xa,zb-za)
        nx,nz=(zb-za)/norm,(xb-xa)/norm
        row=[]
        for k in range(n):
            a=tau*k/n
            t=cos(a)
            end=min(i,46-i)
            skirt=7.57*B.ease(end,4,0)*(.93+.08*cos(3*a+.713))
            across=sin(a)*(w+skirt*.887)+.68*sin(i*.16)
            depth=(1.22*t-.22*t**3)*(h+skirt)
            depth-=1.57*max(0,t)**4*B.ease(i,41,32)*B.ease(i,2,9)
            v=V((-x+nx*depth,across,z+nz*depth))
            # Press both ends into the actual outer contour, without an
            # exposed edge on the inside of the neck or the belly.
            if i<6 or i>39:
                radius=hypot(v.x,v.y)
                d=V((v.x/radius,v.y/radius,0))
                hit,_=cast(d*.178+V((0,0,MM*v.z)),-d)
                clay=hypot(hit.x,hit.y)*1000
                if end==0: target=clay-1.91
                elif end==1: target=clay-.161
                elif end==2: target=clay+.52
                elif end==3: target=clay+1.927
                elif end==4: target=max(clay+3.27,radius-.911)
                else: target=max(clay+4.41,radius)
                v+=d*(target-radius)
            row.append(v)
        rows.append(row)
    handle=rings('green_handle','green',rows,M['pine'])
    handle.rotation_euler.z=JUG_YAW
    dipped(handle,n,{0:.26,1:.53,2:.36,44:.33,45:.48},{0:.09,8:.27,9:.22,10:.18})


def oil_print():
    # Interrupted transfer from the porous foot, left when the jug moved.
    # The film thins at the boundary so grain and paint can show through.
    mat=surface('foot_oil','6A762F',.147,coat=.27)
    p=Paint(mat)
    t=p.noise(175,3,.67)
    grit=p.noise(739,3.3,.64)
    streak=p.ma(p.attr('film'),.673,p.ma(t,.51,p.mul(grit,.263)))
    saturation=p.scale(streak,.48,1.03)
    p.set('Roughness',p.ma(t,.193,.083))
    p.bump(p.ma(grit,.24,saturation),.076,.68)
    clear=p.node('BsdfTransparent')
    p.wire(clear,0,p.mix(saturation,(1,1,1,1),(.673,.615,.452,1)))
    mix=p.node('MixShader')
    p.wire(mix,0,p.mul(saturation,p.ma(t,.236,.069)))
    p.wire(mix,1,clear.outputs[0])
    p.wire(mix,2,p.bs.outputs[0])
    p.wire(p.t.nodes.get('Material Output'),0,mix.outputs[0])
    p.finish()
    vs,fs,film=[],[],[]
    # The west arc runs over the narrow rail and breaks at the recess.
    for start,end,w in [(-.39,.58,1.73),(.655,1.91,3.07),(2.014,2.106,1.67),
                        (2.982,3.635,3.51),(3.688,3.961,2.9),(4.26,5.31,2.16)]:
        m=int((end-start)*36)+2
        for i in range(m+1):
            a=start+(end-start)*i/m
            r=46+1.31*cos(a*2+.7)+.378*sin(a*21)+.183*cos(a*73)
            swell=sin(pi*(.04+.925*i/m))**.574
            half=w*(1+.256*sin(11*a+.7)+.156*cos(37*a))*swell
            k=len(vs)
            for u,v,f in [(-1,.044,0),(-.77,.077,.45),(-.51,.113,.984),
                          (.087,.098,.43),(.583,.134,.93),(.849,.079,.71),(1,.041,0)]:
                vs.append(((r+u*half)*cos(a),(r+u*half)*sin(a),v))
                film.append(max(0,f*swell*(1.07+.246*sin(a*6)+.219*sin(a*36+u))))
            if i:
                for q in range(6):
                    d=k-7+q
                    fs.append((d,d+1,d+8,d+7))
    o=mesh('oil_print',here('green',-32,1.2),vs,fs,mat)
    mark(o,'film',film)

# --- The olive bowl, cured skins and their settled arrangement.
def coarse_wheat():
    """Iron specks in oatmeal glaze, pinholes and one brushstroke of slip."""
    p=Paint(M['wheat'])
    broad=p.noise(39,4)
    tooth=p.noise(480,3,.6)
    salt=p.noise(1650,2,.56)
    dots=p.cells(149)
    flea=p.noise(97,3.2,.646)
    fleck=p.scale(p.ma(tooth,-.184,dots),.093,.004)
    fleck=p.mul(fleck,p.scale(flea,.334,.645,.22,.96))
    tiny=p.scale(p.add(salt,p.mul(tooth,.21)),.762,.87)
    tint=p.ramp(p.ma(flea,.36,p.mul(broad,.64)),(.316,'996134'),(.49,'C7A77D'),(.64,'D8C5AA'),(.76,'E4D3B6'))
    tint=p.mix(fleck,tint,'41251A')
    tint=p.mix(tiny,tint,'906238')
    # A thin uneven band painted inside the bowl during turning. Some
    # iron pigment came off with the spoon, some bled into the glaze.
    band=p.attr('stripe')
    z=p.ma(tooth,.164,band)
    depth=p.math('ABSOLUTE',p.add(z,-.409))
    hairs=p.math('SINE',p.ma(z,45,p.mul(broad,5)))
    ink=p.scale(p.ma(hairs,.079,p.ma(broad,.54,depth)),1.306,.991)
    loading=p.noise(22,4,.67)
    slip=p.ramp(p.ma(loading,.73,p.mul(tooth,.27)),
        (.258,'301F17'),(.45,'542C22'),(.61,'76412C'),(.69,'AE7B52'))
    tail=p.scale(p.ma(tooth,.32,p.attr('tail')),.176,1.07,1,.291)
    dry=p.mul(tail,p.scale(loading,.566,.708,.989,.303))
    # The outermost bristles split off a short, incomplete hairline.
    trace=p.scale(p.math('ABSOLUTE',p.add(z,-1.887)),.296,.071)
    trace=p.mul(trace,p.scale(p.ma(flea,.39,loading),.734,.552,0,.738))
    tint=p.mix(trace,tint,'733E24')
    tint=p.mix(p.mul(ink,dry),tint,slip)
    # Olive liquor leaves wet patches inside the well. Fallen drops
    # dry unevenly along the boundary of the matte and wet clay.
    tide=p.ma(flea,.22,p.ma(broad,.37,p.attr('inside')))
    wash=p.scale(p.ma(tooth,.09,tide),.645,.82)
    p.set('Base Color',p.mix(p.mul(wash,.459),tint,'845328'))
    p.set('Roughness',p.ma(wash,-.188,p.ma(broad,.238,.267)))
    p.set('Coat Weight',p.ma(wash,.537,.108))
    p.set('Coat Roughness',p.ma(wash,-.072,p.ma(tooth,.209,.106)))
    relief=p.ma(fleck,-.49,p.ma(ink,.12,p.ma(salt,.24,tooth)))
    p.bump(relief,.18,.677)
    return p.finish()


def dry_lip():
    """Warm iron-rich clay left bare, dark at the accidental glaze overlap."""
    p=Paint(surface('unglazed_rim','B2835D',.59))
    firing=p.noise(51,3.5,.625)
    sand=p.noise(705,3,.69)
    grit=p.noise(206,3,.65)
    oxide=p.scale(p.ma(grit,-.123,p.cells(191)),.093,.007)
    oxide=p.mul(oxide,p.scale(firing,.64,.41,.25,.87))
    rubbed=p.ma(grit,.28,p.ma(firing,.54,p.mul(sand,.18)))
    slip=p.ramp(rubbed,(.21,'64371E'),(.37,'92542D'),(.51,'B27E4D'),(.63,'CB9E77'),(.74,'E3CAA2'))
    # Patches of vitrified slip on the inside edge of the lip.
    overlap=p.scale(p.ma(grit,.29,p.ma(firing,.35,p.attr('stripe'))),-.744,-.434)
    p.set('Base Color',p.mix(oxide,p.mix(overlap,slip,'844D2B'),'4E2B1D'))
    p.set('Roughness',p.ma(overlap,-.23,p.ma(firing,.34,.421)))
    p.set('Coat Weight',p.mul(overlap,.38))
    p.bump(p.ma(oxide,-.642,p.ma(grit,.46,sand)),.187,.77)
    return p.finish()


def olive_glaze(black=False):
    """Cured skin under a film of oil, with softer flesh around the stem."""
    p=Paint(M['black' if black else 'olive'])
    hue=p.attr('ripeness')
    p.xyz=p.vec('ADD',p.xyz,p.vec('MULTIPLY',hue,(.064,.113,-.057)))
    macro=p.noise(84,3,.63)
    freckles=p.noise(803,2.2,.65)
    skin=p.noise(277,3,.65,p.vec('MULTIPLY',p.xyz,(1,1,.32)),.34)
    value=p.ma(hue,.367,p.ma(macro,.53,p.mul(freckles,.103)))
    shades=((.15,'160B12'),(.45,'30191C'),(.65,'4C2228'),(.82,'6C3729')) if black else (
          (.15,'392814'),(.327,'55501A'),(.441,'73641D'),(.53,'828936'),(.654,'A59D39'),(.79,'C5AE59'))
    base=p.ramp(value,*shades)
    spot=p.scale(p.ma(freckles,.31,p.attr('bruise')),.315,.889)
    base=p.mix(p.mul(spot,.9),base,'4B2216')
    silvery=p.scale(p.ma(skin,.58,freckles),.847,.994,0,.26)
    base=p.mix(silvery,base,'705043' if black else 'B6AA68')
    lenticels=p.cells(356,vec=p.vec('MULTIPLY',p.xyz,(1,1,.72)))
    light=p.scale(p.ma(freckles,.174,lenticels),.242,.122,0,.79)
    light=p.mul(light,p.scale(macro,.631,.319,.26,1))
    base=p.mix(light,base,'E8CE76' if not black else '7D4933')
    pocks=p.scale(p.ma(freckles,.02,lenticels),.061,.019,0,.78)
    p.set('Base Color',p.mix(pocks,base,'55301A' if not black else '2A1220'))
    # Cured fruit from the top of the jar have drained further.
    drain=p.node('ObjectInfo').outputs['Random']
    p.set('Roughness',p.ma(drain,.143,p.scale(skin,.273,.718,.107,.346)))
    sheen=p.ma(drain,-.154,p.noise(158,2.4,.623))
    oil=p.scale(sheen,.331,.512)
    p.set('Coat Weight',p.ma(oil,.621,.221))
    p.set('Coat IOR',1.467)
    p.set('Coat Roughness',p.ma(oil,-.183,.249))
    p.sss(.124 if black else .262,1.67)
    pucker=p.scale(skin,.36,.485)
    ridges=p.ma(pucker,.45 if black else .309,skin)
    relief=p.ma(light,-.15,p.ma(freckles,.179,ridges))
    # Oil collects in the long wrinkles but breaks on the smoother flesh.
    creases=p.scale(skin,.419,.339)
    folds=p.mul(creases,p.scale(macro,.341,.577))
    relief=p.ma(folds,-.442 if black else -.193,relief)
    p.bump(relief,.481 if black else .283,.762)
    return p.finish()


# --- Pitted end, healed flower scar and gathers on each fruit.
def olive(i,p,rotation):
    rng=Random(OLIVE_SEED+OLIVE_STEP*i)
    black=i in BLACK[:N_BLACK]
    r=rng.uniform(10.7,12.0) if black else rng.uniform(12.15,13.97)
    slender=rng.uniform(1.12,1.28) if black else rng.uniform(1.18,1.42)
    h=r*slender
    squeeze=rng.uniform(.915,1.006)
    lopsided=rng.uniform(-.085,.086)
    phase=rng.uniform(0,tau)
    mark_at=-.6 if i==7 else -1.73
    rows=[]
    spots=[]
    n=54 if black else 36
    angles=[-1.538,-1.497,-1.441]+[-1.356+j*.125 for j in range(22)]+[1.363,1.416,1.463,1.507,1.54]
    for ring_index,b in enumerate(angles):
        row=[]
        for j in range(n):
            a=tau*j/n
            neck=sin(b)
            gather=(cos(9*a+phase+2*b)+.76*sin(14*a-2*b+phase)+.42*cos(6*a-1.4*phase))
            bruise=0
            if i in BRUISED[:N_BRUISE]:
                da=atan2(sin(a-mark_at),cos(a-mark_at))
                if i==7:
                    bruise=exp(-((da+.13*sin(5*b))/.237)**2-((b-.3)/.324)**2)
                else:
                    bruise=.857*exp(-((da+.168*sin(5*b))/.326)**2-((b-.34)/.213)**2)
            dimple=exp(-((pi/2-b)*6.37)**2)
            other=exp(-((pi/2+b)*11)**2)
            rr=r*cos(b)*(1+neck*lopsided+.014*cos(2*a+phase+.9*b)+.009*cos(3*a+phase-.4*b)
                +(.016 if black else .005)*gather+.025*dimple*gather-.086*bruise)
            # Shrinkage along the pit leaves tapered folds. Some fruit
            # have almost none, the darker late pick is gathered deeply.
            if black or i in (2,6,7,11):
                furrow=0.
                for k in range(7 if black else 3):
                    shift=phase*.97+k*.913+.19*sin(k*17+phase)+.227*sin(1.72*b+k)
                    da=atan2(sin(a-shift),cos(a-shift))
                    q=da/(.083+.06*(1+cos(k)))
                    scale=exp(-((b-.78*sin(4*k+phase))/(1.04+.42*sin(12*k+phase)))**2)
                    furrow+=scale*(1.23*exp(-q*q)-.36*exp(-q*q*.16))
                rr-=cos(b)*furrow*(.845 if black else .4)
            z=h*neck-(1.77+.33*cos(phase))*dimple+.56*other+.17*cos(3*a+phase)*cos(b)
            z+=.19*gather*exp(-((b-1.32)*7)**2)
            if ring_index<=2:
                # A pinprick of dried tissue at the old flower end.
                rr*=1+(.186*cos(2*a-phase)+.081*cos(5*a+phase)-.21)*other
                z+=.088*sin(3*a+phase)*other
            if ring_index>=len(angles)-4:
                rr*=1+.141*cos(4*a-phase)*dimple
                z+=.123*sin(4*a+phase)*dimple
            row.append((rr*cos(a)+.7*neck*neck,rr*sin(a)*squeeze,z))
            spots.append(min(1,bruise+rng.uniform(-.1,.1)+.95*dimple+.81*other))
        rows.append(row)
    o=rings(('gaeta_' if black else 'green_olive_')+str(i),p,rows,
            [M['black' if black else 'olive'],M['scar']],{0:1,len(angles)-2:1})
    mark(o,'bruise',spots)
    ripeness=(.42,.346,.265,.42,.704,.566,.155,.324,.532,.292,
              .484,.743,.41,.589,.558)
    mark(o,'ripeness',[ripeness[i]]*len(spots))
    o.rotation_euler=rotation
    if i==4:
        stem_remnant(p,rotation,h-1.77-.33*cos(phase))
    return o


def stem_remnant(p,rotation,z):
    # A single snapped stem, half buried in the scar. Dry cambium on the break.
    bark=surface('calyx','644729',.552)
    straw=surface('broken_stalk','BFA167',.702)
    n=12
    rows=[]
    for h,r in [(-.67,.91),(-.09,1.08),(.46,1.123),(.72,.69),(1.2,.564),(2.5,.54),(3.1,.473)]:
        row=[]
        for j in range(n):
            a=tau*j/n
            ridge=cos(a*5+.56)
            radius=r*(1+.161*ridge+.117*sin(4*a+h))
            end=.42*sin(a)+.352*ridge if h>3 else 0
            row.append((.7-.088*h*h+radius*cos(a),.12*h+radius*sin(a),z+h+end))
        rows.append(row)
    o=rings('olive_remnant',p,rows,[bark,straw])
    o.rotation_euler=rotation
    o.data.polygons[-1].material_index=1
    o.data.polygons[-1].use_smooth=False


def brine_beads(fruit,bowl):
    """Shallow drops of the dressing. Cast each footprint onto the actual
    cured skin or the inner wall, with a longer tail on steeper slopes."""
    # Submillimetre film clinging to a solid. Keep the reflected sky and
    # warm the through-light only once at the air boundary.
    m=surface('brine','F9F3D7',.092,metal=1)
    p=Paint(m)
    clear=p.node('BsdfTransparent')
    p.wire(clear,0,(.844,.761,.544,1))
    edge=p.node('Fresnel')
    p.wire(edge,0,1.414)
    film=p.ma(edge.outputs[0],.735,.051)
    mix=p.node('MixShader')
    p.wire(mix,0,film)
    p.wire(mix,1,clear.outputs[0])
    p.wire(mix,2,p.bs.outputs[0])
    p.wire(p.t.nodes.get('Material Output'),0,mix.outputs[0])
    p.finish()
    verts,faces=[],[]
    origin=here('olives')
    def pearl(o,start,dirn,r,h,l):
        cast=raycaster(o)
        basis=o.rotation_euler.to_matrix()
        centre,n=cast(start,dirn)
        down=basis.transposed()@V((0,0,-1))
        x=down.cross(n).normalized()
        y=n.cross(x)
        steps=11
        first=len(verts)
        for j,(s,level) in enumerate(((.947,-.11),(1.,.027),(.886,.417),(.576,.858),(.222,1))):
            for k in range(steps):
                a=tau*k/steps
                u=cos(a)*(1+.143*sin(a)+.036*sin(a*3+l))
                v=sin(a)*l+.176*level
                q=centre+(x*u+y*v)*(s*r*MM)
                hit,_=cast(q+n*.003,-n)
                pt=hit+n*MM*(level*h-.024)
                verts.append((basis@pt+o.location-origin)*1000)
                if j:
                    f=first+(j-1)*steps+k
                    g=first+(j-1)*steps+(k+1)%steps
                    faces.append((f,g,g+steps,f+steps))
        faces.append(tuple(range(first+steps-1,first-1,-1)))
        faces.append(tuple(range(first+4*steps,first+5*steps)))
    for i,ray,r,h,l in [(7,(-.79,.73,.33),1.07,.522,1.23),
                        (7,(-.67,.82,.559),.491,.26,1.08),
                        (4,(-1,.24,.49),.847,.373,1.093),
                        (4,(-.3,-.27,.93),.593,.27,1.092),
                        (12,(-.88,.32,.814),1.146,.506,1.31),
                        (1,(-.37,.82,.445),.725,.318,1.27),
                        (14,(-.8,-.51,.6),.95,.452,1.4),
                        (2,(-.85,-.23,.65),1.15,.524,1.306)]:
        o=fruit[i]
        n=o.rotation_euler.to_matrix().transposed()@V(ray).normalized()
        pearl(o,n*.029,-n,r,h,l)
    for a,z,r,h,l in [(-1.541,32.1,1.22,.58,1.47),(-1.594,33.6,.63,.31,1.14),
                      (-.926,30.2,.92,.48,1.222),(.116,34.42,1.29,.55,1.35),
                      (.29,32.63,.58,.293,1.15)]:
        pearl(bowl,V((0,0,z*MM)),V((cos(a),sin(a),0)),r,h,l)
    mesh('dressing',origin,verts,faces,m)


def olives():
    profile=[(24,4),(33,3.4),(34,1),(35,0),(39,0),(40,1),(41,4.8),(44,6),(50,7.6),(56,10),
      (63,14),(69,19.7),(74,26),(78,33),(80,37),(80,39),(79,40),(77.7,40.5),(76.4,40.3),
      (75,39),(74.6,37.7),(74,36.6),(73.3,35.3),(72,32.5),(69,28),(66,24.6),(62,21.3),(58,18.3),(52,15.2),(45,12.5),
      (39,11.3),(31,10.5),(17,10),(7,10)]
    coarse_wheat()
    M['scar']=surface('stem_scar','432F1B',.42)
    olive_glaze()
    olive_glaze(True)
    def turn(i,a,r,z):
        # The painter steadied the brush against a turning rim.
        ribbon=.483*sin(a+.519)+.276*cos(a*4)+.128*sin(7*a)+.054*sin(18*a)
        if i in (20,21,22,23):
            z+=ribbon+(.15 if i==22 else -.132)*cos(6*a)
        # The glaze was wiped from the rim with a damp sponge.
        if i in (15,19):
            q=.284*sin(7*a)+.156*cos(21*a)+.093*cos(38*a+2*i)
            z+=q+.064*sin(90*a)+.242*sin(3*a+.46*i)
        if 12<=i<=23:
            shift=B.ease(i,12,16)*B.ease(i,23,19)
            r+=.129*sin(11*a+z*.12)+.083*cos(22*a)+shift*(.38*cos(4*a)+.24*sin(7*a+.521))
            z+=.107*sin(7*a)+.073*cos(18*a)+.04*sin(25*a)+shift*.41*sin(5*a+1.84)
        return r,z
    bowl=pot('olive_bowl','olives',profile,[M['wheat'],M['foot'],dry_lip()],BOWL_SECTORS,
        {1:1,2:1,3:1,4:1,15:2,16:2,17:2,18:2},turn)
    # The last dry fibres leave a few millimetres of pale pigment
    # where the brush was lifted as it reached the start of the stroke.
    smear=[]
    for j in range(BOWL_SECTORS):
        a=j*tau/BOWL_SECTORS+1.37
        d=atan2(sin(a),cos(a))
        smear.append(exp(-(d/(.037 if d<0 else .119))**2))
    mark(bowl,'tail',smear*len(profile))
    mark(bowl,'stripe',[max(-1.5,min(2.5,i-21.+.141*sin(9*a+.52)+.086*cos(12*a+i*.91)))
         for i in range(len(profile)) for a in (j*tau/BOWL_SECTORS for j in range(BOWL_SECTORS))])
    mark(bowl,'inside',[B.ease(i,23,28) for i in range(len(profile)) for _ in range(BOWL_SECTORS)])
    notch(bowl)
    fruit=[]
    for i,(x,y,z,a,b,c) in enumerate(SETTLED[:N_GREEN+N_BLACK]):
        fruit.append(olive(i,here('olives',x,y,z),(a,b,c)))
    brine_beads(fruit,bowl)

# sim.settle, convex olive hulls in a 36-sector replica, drag .86.
SETTLED=[
    ( 45.557,  3.730, 25.677,   1.33083,-0.37722, 2.70883),
    (-22.543, 34.543, 24.178,   1.99239,-1.17883,-1.31901),
    (-15.747,-37.155, 25.271,  -1.04176,-1.10789, 1.81431),
    ( 24.330, 53.573, 33.376,  -1.93931, 0.29199,-1.84765),
    (-39.078,-12.056, 25.024,  -1.29603,-0.13765, 1.01849),
    (  7.875,-17.497, 22.088,  -1.68036,-0.79865,-1.47837),
    (-18.919,  5.498, 23.198,  -1.91112,-1.82843, 0.95036),
    (-11.062,-15.501, 41.789,  -2.01442,-0.83312, 1.63682),
    ( 17.736,  9.706, 23.287,  -1.55584,-0.75324,-0.99497),
    (-43.913, 15.535, 25.667,   2.51435, 0.68130, 1.48042),
    (  9.957,-43.619, 25.903,   2.27540, 2.10741,-0.10587),
    (  9.413, 37.335, 24.558,   2.24261,-1.39687, 0.42305),
    (-42.027,-38.301, 32.239,  -2.35247, 0.70351,-0.21534),
    ( 35.700,-28.059, 26.736,  -1.29586, 0.53574,-2.84438),
    ( -3.402, 18.672, 38.107,  -0.18796,-2.96672,-0.47709),
]
# --- The two bakes. Flour stays out of the gap that opened in the oven.
def crust(small):
    p=Paint(surface('rye' if small else 'wheat_loaf','79482B' if small else 'AD7236',.58))
    crust=p.attr('toasted')
    torn=p.attr('crumb')
    split=p.attr('score')
    flour=p.attr('flour')
    browning=p.noise(36,4,.6)
    crumb=p.noise(401,4,.61)
    flecks=p.noise(1907,2,.68)
    pocks=p.cells(615)
    grain=p.noise(105,4,.68,dist=.56)
    bubble=p.scale(p.ma(crumb,.238,pocks),.421,.235)
    bubble=p.mul(bubble,p.scale(browning,.326,.577))
    # Pore fields stretch as the score opens. Deep baked orange at the lip.
    stretched=p.vec('MULTIPLY',p.xyz,(.61,1.14,1.32))
    splay=p.node('TexNoise')
    p.wire(splay,'Vector',p.xyz)
    p.wire(splay,'Scale',166)
    p.wire(splay,'Roughness',.56)
    foam=p.cells(212,vec=p.vec('ADD',stretched,p.vec('MULTIPLY',splay.outputs['Color'],(.0025,.0025,.0025))))
    alveoli=p.scale(p.ma(crumb,.311,foam),.596,.282)
    warp=p.vec('ADD',p.xyz,p.vec('MULTIPLY',splay.outputs['Color'],(.0038,.0038,.0038)))
    edge=p.cells(129,edge=True,vec=warp)
    fractures=p.mul(p.scale(edge,.049,.011),p.scale(grain,.482,.631))
    bake=p.ma(browning,.448,p.ma(grain,.354,p.mul(crumb,.198)))
    heat=p.ma(crust,-.321,p.ma(bubble,.048,p.ma(fractures,-.241,bake)))
    if small:
        stops=[(.094,'26160D'),(.225,'422214'),(.334,'5A2D16'),(.406,'743D1F'),(.496,'924D27'),
               (.578,'AD6F38'),(.69,'CB9555'),(.85,'E8CDA6')]
    else:
        stops=[(.045,'31190D'),(.192,'56250C'),(.319,'873914'),(.412,'AC5921'),(.53,'C67931'),
               (.62,'D79B4A'),(.77,'E7C390')]
    baked=p.ramp(heat,*stops)
    holes=p.ma(alveoli,-.262,p.ma(crumb,.53,p.mul(grain,.47)))
    if small:holes=p.ma(p.attr('cavity'),-.326,holes)
    if small:holes=p.ma(p.attr('crumb'),.077,holes)
    torn_colour=p.ramp(holes,(.02,'391E10'),(.205,'724329'),(.375,'C59761'),(.50,'DAB583'),(.74,'F8E6C6'))
    if small:
        # Lacy transition from outer crust into the pull. Keep the darkest
        # recesses of the broken cells and islands of crust at the edges.
        frill=p.ma(grain,1.06,p.ma(crumb,.88,-.974))
        border=p.mul(p.scale(torn,.016,.24),p.scale(torn,1.05,.62))
        torn=p.ma(frill,border,torn)
    bare=p.scale(p.ma(crumb,.5,torn),.51,.94)
    fissure=p.scale(p.ma(grain,.43,split),.54,1.12)
    # A few swipes from a floured board and much finer dust on top.
    flour_vec=p.vec('MULTIPLY',p.xyz,(.55,1.15,.731))
    dust=p.noise(49,3.7,.65,vec=flour_vec,dist=.681)
    powder=p.ma(flecks,.214,p.ma(crumb,.222,p.ma(dust,.386,p.mul(grain,.178))))
    # The cloth leaves uneven swathes of flour where it touched the dough.
    cloth=p.noise(25,2.8,.63,vec=p.vec('MULTIPLY',p.xyz,(.62,1.47,.96)),dist=.31)
    veil=p.scale(cloth,.331,.601,.128,1.)
    if small:
        powder=p.mul(p.scale(powder,.489,.692),p.mul(p.ma(veil,.756,.244),flour))
    else:
        powder=p.mul(p.scale(powder,.466,.596),p.mul(veil,flour))
        # One partial thumb in the flour. Ridges loop to a side of the pad,
        # taper at the contact limits and skip where the crust is blistered.
        q=p.vec('SUBTRACT',p.xyz,(.033,.036,0))
        sep=p.node('SeparateXYZ')
        p.wire(sep,0,q)
        x,y=sep.outputs[0],sep.outputs[1]
        shift=p.ma(y,.223,p.ma(p.mul(y,y),18,x))
        ink=p.node('CombineXYZ')
        p.wire(ink,0,p.mul(shift,1.184))
        # Curved loop with a longer tail to the left side.
        tail=p.scale(y,-.0002,-.0058)
        p.wire(ink,1,p.mul(y,p.ma(tail,-.271,.878)))
        length=p.node('VectorMath',operation='LENGTH')
        p.wire(length,0,ink.outputs[0])
        d=length.outputs['Value']
        blur=p.scale(p.ma(grain,.316,dust),.504,.742)
        broken=p.ma(blur,.289,p.mul(crumb,.262))
        drag=p.ma(grain,11.43,p.mul(broken,8.89))
        zone=p.math('SINE',p.ma(y,468,p.mul(x,197)))
        whorl=p.ma(zone,4.75,p.ma(x,1110,drag))
        ridges=p.math('SINE',p.ma(d,15539,whorl))
        track=p.scale(p.ma(grain,.003,d),.01121,.0083)
        pressure=p.ma(blur,.349,.682)
        dustbank=p.mul(p.scale(d,.0142,.0107),p.scale(d,.0085,.0106))
        powder=p.ma(dustbank,p.mul(flour,.272),powder)
        powder=p.mul(powder,p.ma(track,p.mul(pressure,p.ma(ridges,.346,-.664)),1))
    flour_colour=p.mix(crumb,'BE9F6F','F6E7CC')
    albedo=p.mix(powder,baked,flour_colour)
    albedo=p.mix(bare,albedo,torn_colour)
    p.set('Base Color',albedo)
    p.set('Roughness',p.ma(powder,.28,p.ma(bare,.184,p.ma(grain,.398,.246))))
    p.set('Specular IOR Level',.373 if small else .353)
    p.sss(.078,.71)
    airy=p.math('MAXIMUM',bare,fissure)
    height=p.ma(airy,p.ma(alveoli,-1.52,crumb),p.ma(bubble,.481,p.ma(fractures,-.414,grain)))
    base=p.bump(height,.736,.71)
    p.bump(p.ma(flecks,.36,crumb),.28,.68,base)
    return p.finish()


def bread_materials():
    return crust(True),crust(False)


def bake_round(small,material):
    from mathutils.noise import noise
    if small:
        key,r,h,yaw,nu,nv='roll',40,54,-18.5,193,107
    else:
        key,r,h,yaw,nu,nv='loaf',70,81,39,143,83
    rows=[]
    scorch,score,tear,meal=[],[],[],[]
    def lump(x,y,z,s):
        return noise((x/s,y/s,z/s),noise_basis='PERLIN_ORIGINAL')
    def opening(run,d,spread,w,leaven,top):
        end=B.ease(abs(run/r),.974,.351)
        dist=d/(spread*(3.35+4.2*end+leaven*1.6))
        # Scorched raised ear and undercut adjacent to the lighter crumb.
        centre=top*exp(-abs(.963*dist)**3)
        ear=top*exp(-((dist+1.045)*3.84)**2)*(.57+.43*end)
        thick=top*exp(-((dist-.98)*2.31)**2)
        close=top*exp(-((dist+.51)*6.04)**2)
        return centre,ear*w,thick,close
    # The base sits on the stone while the centre inflates. A single slash
    # on the dark roll, two quite different diagonal openings on the loaf.
    for i in range(nv+1):
        a=-.743+2.309*(i/nv)
        ca,sa=cos(a),sin(a)
        row=[]
        for j in range(nu):
            t=tau*j/nu
            border=1+.032*cos(3*t+a)+.017*sin(5*t+1.07)+.013*sin(9*t+2*a)
            x,y,z=ca*r*cos(t)*border,ca*r*sin(t)*border*.964,h*(sa+.677)/1.677
            leaven=lump(x,y,z,12)
            grain=lump(x+4,y,z,4.3)
            pore=lump(x-12,y,z,1.5)
            crimp=1.5*grain+.76*pore
            cut1=(x-.051*y+sin(.157*y)+crimp-.057*r)
            cut2=(y+.098*x-1.4*sin(.075*x)-.054*r+crimp)
            top=B.ease(sa,.106,.54)
            split,ear,thick,close=opening(y,cut1,1 if small else 1.48,1,leaven,top)
            if not small:
                # The second score opens shorter across the first. Interrupted
                # ears on either side leave a soft frayed hollow at the cross.
                s,e,b,c=opening(x-4.61,-cut2,1.528,.824,leaven,top)
                ear=ear*(1-s)+e*(1-split)
                thick=thick*(1-s)+b*(1-split)
                close=close*(1-s)+c*(1-split)
                split+=s*(1-split)
            dry=exp(-((z-3)*.47)**2)
            # A patch where the baker pulled two touching rolls apart.
            pull=0
            if small and y>23:
                # The attachment to a neighbouring roll was pulled up and
                # to one side. A torn strip runs obliquely into the slash.
                s=abs((x-12+.233*(z-17)+sin(.417*z)-1.43*leaven)/14.2)**2.76+abs((z-17-.22*x)/13.41)**2.4
                s+=.634*crimp+.47*leaven+.42*sin(.941*x-.48*z)
                s-=.46*exp(-((x-8.4)/3.48)**2-((z-30)/4.7)**2)
                pull=B.ease(s,1.11,.39)
            # Blister blown out on the north shoulder. Softly pinched centre.
            blister=0
            if small and y>0:
                q=hypot((x+17)/6.23,(z-36+.38*(x+17))/4.42)+.051*crimp
                blister=1.49*exp(-((q-1)*4.15)**2)-3.2*exp(-(q*1.53)**2)
            else: q=4
            lift=(4.72*ear+1.56*thick-6.82*split-2.61*close+1.19*leaven
                  +split*(1.51*grain+1.2*pore))*(1 if small else 1.41)
            if not small:
                # Unequal tension across the cross. Leave the far shoulder
                # high and stretch a curled lip on one side of the score.
                lift+=ear*(1.64+2.45*sin(t*3+.52)+1.51*grain)
                lift+=1.81*sin(t*3+1.69)*ca+1.6*sin(t-1.68)*ca
            rough=(1.39*leaven+.978*grain+.623*pore+
                   .69*max(0,grain-.48)+blister)*B.ease(z,0,6)
            r2=rough+lift*top
            x+=ca*cos(t)*r2
            y+=ca*sin(t)*r2
            z+=sa*r2+min(1,z/12)*ca*(1.16*sin(2*t+.69)+.21*sin(6*t))
            y+=pull*(min(y,31.2-.286*(x-12))+3.13*grain+1.846*pore-y)
            if not small:
                # Shallow thumb compression beneath the interrupted flour.
                z-=2.47*exp(-((x-33)/9)**2-((y-36)/11)**2)*top
            row.append((x,y,max(0,z)))
            crown=.147*B.ease(sa,.213,.874) if small else 0.
            scorch.append(.092+crown+ear*.791+thick*.29+.48*close-.28*split+.29*dry+
                          .491*exp(-((q-1.14)/.33)**2)+.149*leaven)
            score.append(split)
            tear.append(max(pull,split*max(0,(.34 if small else .395)+.32*grain+.192*leaven)))
            m=(.108+.697*B.ease(sa,-.401,.97)) if small else (.146+.884*B.ease(sa,-.215,.692))
            meal.append(min(1,m*max(0,1-.98*split-.83*ear-.76*pull)))
        rows.append(row)
    loc=here(key,7.1,-3.4,9.964) if small else here(key,-5,6,9.964)
    o=rings(key,loc,rows,material)
    o.rotation_euler.z=rad(yaw)
    for name,attr in [('toasted',scorch),('score',score),('crumb',tear),('flour',meal)]:
        mark(o,name,attr)
    if small:aerate(o)
    return o


def aerate(o):
    """Broken cells stretch across the side torn loose from its neighbour."""
    import bmesh
    from mathutils.noise import noise
    m=o.data
    bm=bmesh.new()
    bm.from_mesh(m)
    # The underside can be divided about its centre. Avoid slivers in
    # the flat base which has many nearly parallel boundary edges.
    bm.faces.ensure_lookup_table()
    bmesh.ops.poke(bm,faces=[bm.faces[0]])
    field=bm.verts.layers.float[ID+'_crumb']
    site=set()
    for v in bm.verts:
        if v[field]>.32 and v.co.y>.019 and v.co.z<.037:
            for f in v.link_faces:site.update(f.edges)
    bmesh.ops.subdivide_edges(bm,edges=sorted(site,key=lambda e:e.index),
                              cuts=1,use_grid_fill=True)
    shadow=bm.verts.layers.float.new(ID+'_cavity')
    rng=Random(TORN_SEED)
    pockets=[(11.8,16.4,3.29,2.25,.26),(5.55,21.1,1.61,1.19,.35),(16.3,23,2.53,2.68,.69),
             (19.45,15.09,2.43,1.12,-.16),(9.6,26.8,1.83,1.22,-.38)]
    for _ in range(210):
        x,z=rng.uniform(-2.4,25),rng.uniform(4,33)
        r=rng.uniform(.63,1.92)
        stretch=rng.uniform(.54,1.22)
        if ((x-12)/12.5)**2+((z-17-.25*x)/12.8)**2>1:continue
        if min(hypot(x-X,z-Z)-max(A,B) for X,Z,A,B,_ in pockets)<r+.32:continue
        pockets.append((x,z,r,r*stretch,rng.uniform(-.238,.237)))
    for v in bm.verts:
        if v[field]<.25 or v.co.y<.019 or v.co.z>.037:continue
        x,y,z=v.co*1000
        wobble=noise((x*.53,y*.57,z*.69),noise_basis='PERLIN_ORIGINAL')
        d=0
        for X,Z,A,H,angle in pockets:
            q=hypot((x-X)/A,(z-Z-angle*(x-X))/H)+.31*wobble
            if q>1.43:continue
            hollow=.508*(A+H)*B.ease(q,1.12,.31)
            lip=.25*exp(-((q-1.06)*3.4)**2)
            d+=hollow-lip
            v[shadow]=max(v[shadow],B.ease(q,1.09,.21))
        v.co.y+=MM*v[field]*(.512*wobble-d)
        # The crust remains attached under the lower fold. A ragged
        # tongue of baked skin curls into the exposed honeycomb.
        edge=x+.46*(z-10)+1.98*wobble+.97*sin(z*.95-.4*x)
        v[field]*=B.ease(edge,-.51,6.43)
    join_patch(bm)
    bm.to_mesh(m)
    bm.free()
    m.update()


def crust_lip(roll):
    """A paper-thin lifted edge where the oven blister ruptured."""
    cast=raycaster(roll)
    m,n=27,5
    coords,faces=[],[]
    chalk,scorch,sugar=[],[],[]
    for i in range(m):
        f=i/(m-1)
        a=rad(-37+159*f)
        c,s=cos(a),sin(a)
        taper=.59+.31*sin(pi*f)+.103*cos(12*f)
        rim=1.232+.065*cos(6*a)+.061*sin(11*a)
        length=.747*taper*(1+.112*cos(7*a)+.063*sin(18*a)+.024*cos(43*a)
                             -.19*exp(-((f-.62)*17)**2))
        for j in range(n):
            u=j/(n-1)
            q=rim-u*length
            x=-17+6.23*c*q
            z=36-.38*(x+17)+4.41*s*q
            hit,normal=cast((x*MM,.067,z*MM),(0,-1,0))
            peel=B.ease(u,.0,.92)*(.674+1.07*sin(f*pi)**2+.147*sin(9*a))
            y=hit.y*1000-.261+peel
            coords.append((x,y,z))
            chalk.append(.133+.127*sin(3*a))
            scorch.append(.395+.245*sin(2*a+1.35)+.227*cos(4*u))
            sugar.append(.441*B.ease(u,.65,1))
            if i and j:
                k=i*n+j
                faces.extend([(k-n-1,k-n,k),(k-n-1,k,k-1)])
    count=m*n
    coords+=[(x,y-.241,z) for x,y,z in coords]
    faces+=[tuple(count+i for i in reversed(f)) for f in faces]
    # Join both sides along the broken edge.
    edge=list(range(n))+[i*n+n-1 for i in range(1,m)]
    edge+=list(range(count-2,count-n-1,-1))+[i*n for i in range(m-2,0,-1)]
    for v,w in zip(edge,edge[1:]+edge[:1]):
        faces.append((w,v,v+count,w+count))
    p=mesh('roll_blister',roll.location,coords,faces,roll.data.materials[0])
    p.rotation_euler=roll.rotation_euler
    for f in list(p.data.polygons)[4*(n-1)*(m-1):]:f.use_smooth=False
    mark(p,'toasted',scorch+scorch)
    mark(p,'flour',chalk+[.06]*count)
    mark(p,'crumb',sugar+[.621]*count)
    mark(p,'cavity',[0.]*(2*count))
    mark(p,'score',[0.]*(2*count))


def bread():
    import supplied, assets
    if (Path.home()/'work/supply/SUPPER.json').exists():
        roll,loaf=supplied.take(ID,lambda name:(assets.pbr(ID+'_crust',name),)*2,bread_materials)
    else:
        roll,loaf=bread_materials()
    crust_lip(bake_round(True,roll))
    bake_round(False,loaf)

# --- Plum tomatoes for sharing, flesh cut through the two seed cavities.
def tomato_finish():
    p=Paint(M['red'])
    pigment=p.noise(74,3,.71)
    fine=p.noise(515,2,.67)
    tint=p.ma(p.node('ObjectInfo').outputs['Random'],.19,p.ma(pigment,.61,p.mul(fine,.20)))
    skin=p.ramp(tint,(.215,'792819'),(.46,'B72F1A'),(.608,'CB3B20'),(.80,'C06830'))
    blush=p.scale(p.ma(pigment,.15,p.attr('stem')), .16,.93)
    p.set('Base Color',p.mix(blush,skin,'925327'))
    p.set('Roughness',p.ma(fine,.197,.183))
    p.set('Coat Roughness',p.ma(pigment,.135,.108))
    p.bump(p.ma(fine,.39,pigment),.145,.71)
    p.sss(.216,1.47)
    p.finish()
    p=Paint(surface('sliced','D65D34',.33,coat=.55))
    flesh=p.noise(78,3.6,.67)
    fibre=p.noise(894,2.7,.68)
    crosses=p.noise(287,3.8,.617,p.vec('MULTIPLY',p.xyz,(.317,1,.86)),.56)
    grain=p.ma(crosses,.57,p.mul(fibre,.43))
    gel=p.scale(p.ma(grain,.402,p.attr('locule')),.409,.911)
    core=p.scale(p.ma(grain,.518,p.attr('heart')),.58,1.12)
    bloom=p.scale(p.ma(grain,.34,p.attr('vein')),.468,.89)
    red=p.ramp(p.ma(grain,.48,p.mul(flesh,.52)),
               (.238,'952911'),(.404,'CB3922'),(.536,'DF5228'),(.69,'F68852'))
    pulp=p.ramp(p.ma(flesh,.428,p.mul(grain,.572)),(.28,'AB2C15'),(.467,'E67340'),(.681,'FFE4A0'))
    red=p.mix(core,red,pulp)
    fluid=p.ramp(p.ma(flesh,.483,p.mul(grain,.517)),(.343,'772008'),(.454,'9E4712'),
                 (.542,'CE771F'),(.69,'D7AC32'))
    red=p.mix(gel,red,fluid)
    p.set('Base Color',p.mix(p.mul(bloom,.482),red,'FFC685'))
    p.set('Roughness',p.ma(gel,-.105,p.ma(fibre,.238,.169)))
    p.set('Coat Weight',p.ma(gel,.276,.676))
    p.set('Coat Roughness',p.ma(flesh,.133,.032))
    p.set('Coat IOR',1.345)
    relief=p.ma(crosses,.55,p.ma(fibre,.426,p.ma(bloom,.71,flesh)))
    p.bump(relief,.396,.711)
    p.sss(.254,1.197)
    M['sliced']=p.finish()
    p=Paint(surface('tomato_pip','E0AE61',.32,coat=.53))
    p.set('Base Color',p.mix(p.noise(733,2.6,.53),'B5782C','ECC778'))
    p.sss(.278,.734)
    M['tom_pip']=p.finish()


def tomato(i,p,rot):
    rng=Random(PLUM_SEED+PLUM_STEP*i)
    radius=[24.56,22.73,21.14,23.23,22.31][i]
    length=[28.17,30.64,27.21,26.18,28.53][i]
    depth=radius*rng.uniform(.831,1.068)
    phase=rng.uniform(0,tau)
    def contour(a):
        return 1+.033*cos(3*a+phase)+.021*sin(5*a+phase)+.011*sin(7*a-.5*phase)
    def data(u,v):
        # Fibrous, slightly asymmetric cores with pale filaments into
        # the gel. The two locules of a plum tomato vary in depth.
        side=1 if u>0 else -1
        l=abs(u+.036*sin(4*v+phase)+.047*v)
        broad=.247+.046*cos(4*v-1.243*phase)+.017*sin(8*v+phase)
        centre=.442+.049*cos(4*v+phase)+.033*sin(6*v+phase*2)
        t=v-.016*sin(9*u+phase)
        shell=hypot((l-centre)/broad,t/(.666+.04*sin(phase*2+side)))
        ring=exp(-((shell-1.037)/.126)**2)
        chamber=B.ease(shell,1.08,.714)
        stalk=.129+.14*B.ease(v,.266,1)+.039*sin(6*t+phase*side)
        heart=B.ease(l,stalk+.04,.034)*B.ease(abs(v-.156),.969,.46)
        fingers=.061*sin(8*l+phase)
        start=0
        for j,dy in enumerate((-.411,-.206,.071,.354)):
            origin=dy+.138*sin(j*2.13+phase+side*.77)
            d=abs(v-origin+.27*(l-.26)*sin(41*dy+phase)+fingers)
            reach=.45+.077*sin(phase-j*1.22+side)
            start=max(start,B.ease(d,.126,.002)*B.ease(l,reach,.094))
        vein=max(.729*ring,.584*start,.695*B.ease(l,.067,.01))*B.ease(abs(t),.864,.475)
        heart=min(1,max(heart,.723*start)+.322*ring+.16*abs(sin(15*u+5*v+phase)))
        chamber*=1-.58*start
        up=-.846*chamber-.141*heart+.238*sin(8*u-3*v+phase)+.112*cos(14*v+7*u+phase)
        up+=.178*ring+.18*start+.216*chamber*sin(31*u-23*v+phase)+.123*sin(46*v+13*u+phase)
        return up,chamber,heart,vein
    rows,locule,heart,stem,vein=[],[],[],[],[]
    n=43 if i in (0,3,4) else 36
    for k in range(14):
        t=-1.513+1.476*k/13
        row=[]
        for j in range(n):
            a=tau*j/n
            m=cos(t)*contour(a)
            u,v=cos(a)*m,sin(a)*m
            dimple=exp(-((v-.972)**2+u*u+sin(t)**2)*14.72)
            row.append((u*radius*(1+.097*v),v*length-2.27*dimple,
                        sin(t)*depth+.21*cos(a*3+phase)*cos(t)))
            stem.append(dimple)
            locule.append(0)
            heart.append(0)
            vein.append(0)
        rows.append(row)
    # Two cut faces rest against the plate. Keep their entire perimeter,
    # with a coarser mesh on the underside between the seeds.
    rings_cut=24 if i in (0,3,4) else 14
    for k in range(rings_cut):
        row=[]
        for j in range(n):
            a=tau*j/n
            m=(.993-.965*k/(rings_cut-1))*contour(a)
            u,v=cos(a)*m,sin(a)*m
            dimple=exp(-((v-.972)**2+u*u)*14.72)
            z,c,h,w=data(u,v)
            row.append((u*radius*(1+.097*v),v*length-2.24*dimple,z))
            locule.append(c)
            heart.append(h)
            stem.append(dimple)
            vein.append(w)
        rows.append(row)
    o=rings('tomato_%d'%i,p,rows,[M['red'],M['sliced']],{k:1 for k in range(14,len(rows)-1)})
    o.data.polygons[-1].material_index=1
    for key,arr in [('locule',locule),('heart',heart),('stem',stem),('vein',vein)]:mark(o,key,arr)
    o.rotation_euler=rot
    cast=raycaster(o)
    vs,fs=[],[]
    for side in (-1,1):
        used=[]
        for j in range(rng.randint(5,10)):
            for tries in range(29):
                v=rng.uniform(-.489,.541)
                u=side*(rng.uniform(.288,.558)+.049*cos(4*v+phase))
                z,c,h,_=data(u,v)
                if c<.33:continue
                if all(hypot(u-x,v-y)>.116 for x,y in used):break
            if tries==28:continue
            used.append((u,v))
            a=rng.uniform(-1.67,1.57)
            hit,normal=cast((MM*u*radius*(1+.097*v),MM*v*length,.012),(0,0,-1))
            surf=hit*1000+(.142*sin(6.61*a+.38*j)-.026)*normal
            orient=V((0,0,1)).rotation_difference(normal)
            off=len(vs)
            for k in range(5):
                b=(k/4-.5)*(pi-.4)
                for m in range(8):
                    x=cos(tau*m/8)*cos(b)*1.49
                    y=sin(tau*m/8)*cos(b)*(.944+.218*x)
                    vs.append(surf+orient@V((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),.426*sin(b))))
                    if k:
                        q=off+(k-1)*8+m
                        r=off+(k-1)*8+(m+1)%8
                        fs.append((q,r,r+8,q+8))
            fs.extend([tuple(range(off+7,off-1,-1)),tuple(range(off+32,off+40))])
    pip=mesh('tomato_pips_%d'%i,(0,0,0),vs,fs,M['tom_pip'])
    pip.parent=o
    return o


def smears():
    """Juice around four loose seeds, dragged across the curved glaze."""
    m=surface('pomodoro_juice','D0551B',.117,coat=.82)
    p=Paint(m)
    pulp=p.noise(448,2.7,.672)
    wet=p.scale(p.ma(pulp,.337,p.attr('fluid')),.212,.918)
    transparent=p.node('BsdfTransparent')
    p.wire(transparent,0,p.mix(wet,(1,1,1,1),(.973,.786,.539,1)))
    p.set('Roughness',p.ma(pulp,.167,.061))
    p.set('Coat IOR',1.349)
    p.bump(pulp,.17,.493)
    mix=p.node('MixShader')
    p.wire(mix,0,p.mul(wet,p.ma(pulp,.213,.112)))
    p.wire(mix,1,transparent.outputs[0])
    p.wire(mix,2,p.bs.outputs[0])
    p.wire(p.t.nodes.get('Material Output'),0,mix.outputs[0])
    p.finish()
    cast=raycaster(TABLE.objects[ID+'_tomato_plate'])
    stains=[(16,48,63,16.8,2.43,11),(41,21,143,10.12,3.19,7),
            (24,53,115,5.75,1.87,8),(-57,-19,63,10.37,1.61,12)]
    for i,(x,y,theta,l,w,seed_at) in enumerate(stains[:N_SMEAR]):
        vs,fs,film=[],[],[]
        for k in range(17):
            f=k/16
            d=f-seed_at/16
            b=w*sin(.029+f*3.06)**.617
            b*=.213+.4*f+.181*sin(9*f+i)+.592*exp(-23*d*d)
            v=f*l-.52*l
            for j in range(7):
                t=j/3-1
                u=t*b+.476*sin(v*.628+i)+.049*b*cos(43*f+6*t)
                xx=x+v*cos(rad(theta))-u*sin(rad(theta))
                yy=y+v*sin(rad(theta))+u*cos(rad(theta))
                hit,n=cast((xx*MM,yy*MM,.031),(0,0,-1))
                h=(1-t*t)**.63*(b/w)**.607
                vs.append(hit*1000+n*(.031+.382*h))
                film.append(h*(.743+.133*cos(12*f+3*t)))
                if j and k:
                    q=k*7+j
                    fs.append((q-8,q-1,q,q-7))
                if k==seed_at and j==3:
                    size=1-.086*i
                    loc=here('tomatoes')+hit+n*MM*(.402*size)
                    pip=ball('tomato_seed_%02d'%i,loc,(1.77*size,.937,.451*size),M['tom_pip'],10,6)
                    yaw=rad(theta-21+18*i)
                    pip.rotation_euler=(V((0,0,1)).rotation_difference(n)@Euler((0,0,yaw)).to_quaternion()).to_euler()
        o=mesh('smear_%02d'%i,'tomatoes',vs,fs,m)
        mark(o,'fluid',film)

# Baked local placements, each half resting on skin or on its neighbour.
PLUMS=[
    (-40.121, 12.133, 35.024,   0.28267, 0.80881, 0.52121),
    (  3.017, 23.527, 17.489,   3.08082, 0.32022, 1.23637),
    ( 43.009,-14.291, 19.503,   0.18003,-2.77182, 0.22102),
    (-30.179,-33.468, 33.204,   0.34746,-0.76325,-2.77477),
    (  5.773,-18.371, 32.371,   0.14818, 0.51311, 1.17576),
]
def tomatoes():
    tomato_finish()
    for i,(x,y,z,a,b,c) in enumerate(PLUMS[:N_TOMATO]):
        tomato(i,here('tomatoes',x,y,z),(a,b,c))
    smears()

# --- A single borrowed fork, 187 mm. Its uneven nail mark is worn to black at
# the bottom of each stroke. The handle and four bent tines form one shell.
def fork_finish():
    p=Paint(M['steel'])
    buff=p.noise(212,3,.529,p.vec('MULTIPLY',p.xyz,(5,.31,2.7)))
    scrapes=p.noise(615,2.4,.58,p.vec('MULTIPLY',p.xyz,(5.16,.27,2.82)))
    rubbed=p.noise(51,4,.673)
    pits=p.scale(p.cells(469),.077,.042)
    axes=p.node('SeparateXYZ')
    p.wire(axes,0,p.xyz)
    x,y=axes.outputs[0],axes.outputs[1]
    v=p.add(y,.075)
    def cut(slope,shift,length):
        # A pair of shallow, slightly wandering strokes on the haft.
        off=p.ma(v,slope,p.ma(buff,.00026,p.ma(scrapes,.000095,p.add(x,shift))))
        groove=p.scale(p.math('ABSOLUTE',off),.000422,.000084)
        tail=p.scale(p.math('ABSOLUTE',v),length,length-.00052)
        return p.mul(groove,tail)
    owner=p.math('MAXIMUM',cut(.86,.00029,.0035),cut(-.98,-.00025,.00394))
    body=p.ramp(p.ma(rubbed,.618,p.mul(buff,.382)),(.25,'918879'),(.505,'BBB3A8'),(.73,'D7D7CF'))
    worn=p.ma(pits,.633,owner)
    p.set('Base Color',p.mix(worn,body,'302922'))
    patina=p.ma(rubbed,.161,p.ma(scrapes,.104,p.ma(buff,.144,.035)))
    p.set('Roughness',p.ma(worn,.15,patina))
    axis=p.node('VectorTransform',vector_type='VECTOR',convert_from='OBJECT',convert_to='WORLD')
    p.wire(axis,0,(0,1,0))
    p.set('Anisotropic',.236)
    p.set('Tangent',axis.outputs[0])
    p.bump(p.ma(worn,-.94,p.ma(buff,.032,p.mul(scrapes,.047))),.112,.738)
    p.finish()


def fork():
    import bmesh
    fork_finish()
    # Longitudinal sections [y, half width, height, half thickness, half slot].
    stations=[(-94,1.78,10.62,1.02,0),(-93.39,4.4,10.58,1.13,0),
              (-91.2,7.08,10.38,1.31,0),(-87.8,8.11,10.16,1.41,0),
              (-80.5,7.89,9.949,1.43,0),(-73,7.36,9.605,1.41,0),(-58,6.4,9.24,1.34,0),
              (-31,5.06,8.83,1.292,0),(-8,4.03,8.03,1.234,0),
              (8,3.69,7.39,1.213,0),(17,3.37,6.42,1.131,0),
              (24,3.81,4.469,1.05,0),(28,4.67,3.17,.962,0),
              (32,6.57,1.91,.919,0),(36,9.01,1.15,.905,0),(40,10.69,.58,.85,0),
              (44,11.56,.43,.791,0),(48,11.91,.64,.776,0),
              (51,12.03,1.,.76,.281),(51.6,12.075,1.16,.756,.72),
              (52.35,12.1,1.29,.739,.935),(55,12.21,1.93,.737,1.198),
              (61,12.32,3.48,.724,1.412),(72,12.19,6.88,.63,1.783),
              (81,11.82,9.315,.504,2.031),(89,11.55,11.51,.42,2.30),
              (92,11.19,12.68,.35,2.34),(93,10.94,13.03,.29,2.36)]
    vs=[]
    fs=[]
    count=16
    for i,(y,r,z,h,gap) in enumerate(stations):
        first_gap=gap if gap else .082*r
        pos=[]
        for tine in range(4):
            lo=-r if tine==0 else (tine-2)*r/2+first_gap
            hi=r if tine==3 else (tine-1)*r/2-first_gap
            # The outside prongs converge at their tips.
            if tine==0:lo+=max(0,gap-1.52)*1.87
            if tine==3:hi-=max(0,gap-1.52)*1.87
            pos.extend(lo+(hi-lo)*f/3 for f in range(4))
        for sign in (-1,1):
            for j,x in enumerate(pos):
                prong=j//4
                u=x/r
                curl=B.ease(y,18,40)*(1-B.ease(y,59,98))
                crown=.218+.42*B.ease(y,9,-47) if sign>0 else .218
                zz=z+1.62*u*u*curl+crown*(1-u*u)*(1-curl)
                zz+=.29*B.ease(y,55,85)*[.89,-.91,-.09,.43][prong]
                yy=y-max(0,2.41*u*u)*B.ease(y,82,93)
                vs.append((x,yy,zz+sign*h))
        if not i:continue
        start=(i-1)*count*2
        for k in range(count-1):
            if i>18 and k in (3,7,11):continue
            a=start+k
            b=a+2*count
            fs.extend(((a,b,b+1,a+1),(a+count,a+1+count,b+1+count,b+count)))
    boundary=set()
    for face in fs:
        if face[0]%(count*2)>=count:continue
        for a,b in zip(face,face[1:]+face[:1]):
            if (b,a) in boundary:boundary.remove((b,a))
            else:boundary.add((a,b))
    for a,b in sorted(boundary):
        fs.append((b,a,a+count,b+count))
    o=mesh('fork',D['fork'],vs,fs,M['steel'])
    bm=bmesh.new()
    bm.from_mesh(o.data)
    bevel=[edge for edge in bm.edges if edge.calc_face_angle(0)>.785]
    bmesh.ops.bevel(bm,geom=bevel,offset=.00022,segments=2,affect='EDGES',clamp_overlap=True)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    # Balanced between heel and end. The support plane was fitted to the
    # raised verge of this specific flat plate in local coordinates.
    o.rotation_euler=(.0156732,.0046588,rad(-165))
    o.location=here('fork',2.372,-3.611,9.647)
    return o

# --- Loose bread. A few broken trails with an occasional larger piece. Values
# are dx,dy from the board centre and the approximate long dimension in mm.
BLUE_TRAIL=[
    (-207,-77,5.57),(-214,-75,2.32),(-203,-81,3.29),(-201,-70,1.98),(-208,-73,2.39),
    (-195,-76,2.22),(-201,-88,1.73),(-214,-91,1.92),(-225,-108,2.73),
    (-220,-113,3.66),(-224,-118,1.79),(-214,-109,2.09),(-205,-37,2.77),
    (-197,16,2.34),(-193,34,4.57),(-196,37,1.88),(-187,40,2.12),
    (-151,141,3.88),(-147,143,2.14),(-142,138,3.02),(-145,156,1.87),
    (-172,193,2.53),(-204,218,3.51),
    (316,95,2.12),(327,89,3.62),(349,69,5.98),(342,81,3.18),(336,82,2.03),
    (363,92,2.44),(353,84,2.14),(388,104,1.96),
    (-414,-223,4.31),(-406,-230,2.65),(-416,-215,3.92)]
RED_TRAIL=[
    (206,22,5.78),(213,18,2.39),(215,29,3.16),(205,33,1.97),(213,44,3.95),
    (200,26,2.67),(194,8,2.96),(199,61,5.29),(201,72,3.05),(192,80,2.45),
    (238,-105,2.03),(225,-114,4.81),(219,-105,2.19),
    (-254,-111,3.96),(-271,-117,2.11)]
KERNELS=[('red',211,6,4.1),('red',221,19,3.6),('red',189,73,4.5),('red',199,51,3.5),
         ('red',236,-111,3.82),('red',-241,-108,3.57),('blue',-193,-68,4.71),
         ('blue',-223,-91,3.58),('blue',343,94,4.43)]


def flake_materials():
    p=Paint(M['toast'])
    varietal=p.node('ObjectInfo').outputs['Random']
    p.xyz=p.vec('ADD',p.xyz,p.vec('MULTIPLY',varietal,(.0424,-.329,.197)))
    cavity=p.cells(1227)
    corn=p.noise(1661,3,.64)
    coarse=p.noise(448,2,.68)
    pores=p.scale(p.ma(corn,.21,cavity),.494,.283)
    dark=p.ma(pores,-.175,p.ma(coarse,.27,p.ma(corn,.35,p.mul(varietal,.348))))
    tear=p.scale(p.ma(corn,.397,p.attr('fray')),.408,.823)
    c=p.ramp(dark,(.092,'481B0C'),(.29,'7E431F'),(.41,'A3602F'),(.53,'BA8344'),
                     (.65,'CFAB72'),(.80,'E9CC95'))
    dry=p.ramp(p.ma(coarse,.376,p.mul(corn,.624)),
              (.22,'885627'),(.344,'B57F48'),(.48,'E2C28E'),(.72,'FAEACA'))
    p.set('Base Color',p.mix(tear,c,dry))
    p.set('Roughness',p.ma(corn,.39,.432))
    p.bump(p.ma(pores,-.863,corn),.46,.73)
    p.finish()
    p=Paint(surface('kernel','B48546',.52))
    shape=p.vec('MULTIPLY',p.xyz,(.33,1,1))
    grain=p.noise(1681,2.3,.6,vec=shape)
    base=p.ramp(grain,(.259,'956333'),(.49,'CAA164'),(.73,'ECCA91'))
    p.set('Base Color',p.mix(p.attr('seam'),base,'814015'))
    p.set('Roughness',p.ma(grain,.356,.324))
    p.bump(grain,.132,.67)
    M['kernel']=p.finish()


def flake(name,loc,size,yaw,normal=(0,0,1),exposed=0.):
    """Curled crust flakes mixed with ragged fragments of exposed crumb."""
    rng=Random(name+str(SEED))
    n=12 if size>3 else 9
    width=size*rng.uniform(.45,.891)
    height=size*rng.uniform(.248,.718)
    radii=[rng.uniform(.632,1.23) for _ in range(n)]
    tip=rng.uniform(-.415,.415)
    thin=(height/size)<.429
    tear=rng.uniform(0,tau)
    rows=[]
    fray=[]
    for lev,(f,z) in enumerate(((.53,0),(.80,.097),(1,.33),(.83,.61),(.76,.81),(.39,.93),(.16,1))):
        row=[]
        for j,r in enumerate(radii):
            a=tau*(j+rng.uniform(-.13,.13))/n
            rho=r*rng.uniform(.855,1.172)*f
            x=cos(a)*rho+tip*z
            y=sin(a)*rho
            v=(z+[0,.067,.103,.072,.052,.039,.018][lev]*rng.uniform(-.954,1.273))*.83
            if thin:
                v=.538*v+.36*max(abs(x+.16*y)-.48,0)**1.34
                fray.append(min(1,max(0,1.76*(z-.51)+.33*cos(a-tear))))
            else:
                fray.append(min(1,max(0,cos(a-tear)+.38*z+rng.uniform(-.464,-.128))))
            row.append((x*size*.5,y*width*.5,v*height))
        rows.append(row)
    o=rings(name,loc,rows,M['toast'])
    mark(o,'fray',[min(1,f+exposed) for f in fray])
    for face in o.data.polygons:
        if rng.random()<.363:face.use_smooth=False
    o.rotation_euler=(V((0,0,1)).rotation_difference(V(normal))@Euler((0,0,yaw)).to_quaternion()).to_euler()
    return o


def kernel(name,loc,size,yaw):
    # Split tawny husks. Roll a few onto their flanks, then seat the low point.
    rng=Random(name+str(SEED))
    angle=rng.uniform(-.667,.728)+(pi if name.endswith(('01','04','06')) else 0)
    breadth=rng.uniform(.194,.247)
    thickness=rng.uniform(.132,.167)
    rows=[]
    groove=[]
    for j in range(11):
        b=(j/10-.5)*(pi-.177)
        x=sin(b)
        row=[]
        for k in range(16):
            a=k*tau/16
            crease=exp(-((k-4+.113*sin(6*x))/.79)**2)
            taper=cos(b)*(1-.29*x+.057*cos(a*3+x)+.02*sin(a*7-.88))
            y=cos(a)*taper*breadth+.048*x*x
            z=sin(a)*taper*thickness*(1-crease*.387)+.028*x
            row.append((x*.5*size,(y*cos(angle)-z*sin(angle))*size,(z*cos(angle)+y*sin(angle))*size))
            groove.append(crease*.91)
        rows.append(row)
    zero=min(v[2] for row in rows for v in row)
    o=rings(name,here(loc,z=-zero),rows,M['kernel'])
    mark(o,'seam',groove)
    o.rotation_euler.z=yaw
    return o


def tap(o,global_frame,dx,dy,dtheta,speed):
    """Small free hop on impact, then friction checks the horizontal slide."""
    loc=o.location.copy()
    yaw=o.rotation_euler.z
    flight=2*speed/9.81
    # Vertical launch speed in m/s. Both hops last less than one frame.
    arc=[]
    for i in range(9):
        u=i/8
        t=u*flight
        h=(speed*t-4.905*t*t)/MM
        arc.append((t,.84*u,h,4*u*(1-u)))
    for i in range(1,5):
        u=i/4
        arc.append((flight*(1+.381*u),1-.16*(1-u)**2,0,0))
    for t,frac,h,lift in arc:
        o.location=here(loc,dx*frac,dy*frac,h)
        o.rotation_euler=(.127*lift,-.081*lift,yaw+dtheta*frac)
        for channel in ('location','rotation_euler'):
            o.keyframe_insert(channel,frame=B.lf(global_frame+t*B.FPS))
    B.linear(o)


def dish_crumbs(key,plate_name,n,start,stop):
    rng=Random(PLATE_SEEDS[key])
    cast=raycaster(TABLE.objects[ID+'_'+plate_name])
    angles=(.41,.68,1.33,2.27,3.11,4.39)
    taken=[]
    for j in range(n):
        size=rng.uniform(.848,2.51)*(1.52 if j in (1,6,14,16) else 1)
        for _ in range(20):
            a=rng.gauss(rng.choice(angles),.154)
            r=rng.uniform(start,stop)
            x,y=r*cos(a),r*sin(a)
            if min([hypot(x-u,y-v) for u,v in taken]+[5])>4.12:break
        exposed=0.
        if key=='roll' and j in TORN_FLAKES:
            x,y,exposed=TORN_FLAKES[j]
        if j in PULL_FLAKES[key]:
            x,y,size,exposed=PULL_FLAKES[key][j]
        taken.append((x,y))
        hit,normal=cast((MM*x,MM*y,.037),(0,0,-1))
        piece=flake(key+'_flake_%02d'%j,here(key)+hit,size,rng.uniform(0,tau),normal,exposed)
        # Some straddle the break in slope at the plate verge. Find the
        # highest bearing point beneath the underside. Allow 25 µm of give.
        rot=piece.rotation_euler.to_matrix()
        gap=0.
        for v in piece.data.vertices:
            if v.co.z>.0002:continue
            p=hit+rot@v.co
            q,_=cast(p+normal*.005,-normal)
            gap=max(gap,(q-p).dot(normal))
        piece.location+=normal*(gap-.000025)


def wiped_grain():
    """A hand has swept up most of the meal behind the olive bowl.

    Dust catches in the timber, then an oily fingertip draws through it.
    Keep the blue and the exposed fibres underneath visible. Both traces
    end on the flat strip between the two bevels, short of the knife.
    """
    p=Paint(surface('bread_dust','C8AA79',.57))
    # The residue breaks into filaments along the grain of the rail.
    grain=p.vec('MULTIPLY',p.xyz,(.092,1.34,1.))
    long=p.noise(373,1.65,.529,vec=grain)
    fibres=p.noise(948,1,.55,vec=grain)
    drag=p.ma(long,.66,p.mul(fibres,.34))
    speck=p.noise(1480,1,.66)
    patch=p.noise(81,1.6,.63)
    fill=p.attr('deposit')
    oil=p.mul(fill,p.scale(p.ma(patch,.17,drag),.526,.76))
    flour=p.mul(fill,p.scale(p.ma(speck,.297,drag),.613,.439))
    base=p.mix(patch,'A97E46','E2CCA1')
    p.set('Base Color',p.mix(oil,base,'5E4D27'))
    p.set('Roughness',p.ma(oil,-.47,.681))
    clear=p.node('BsdfTransparent')
    p.wire(clear,0,p.mix(oil,(1,1,1,1),(.39,.35,.267,1)))
    mix=p.node('MixShader')
    p.wire(mix,0,p.ma(oil,.131,p.mul(flour,.404)))
    p.wire(mix,1,clear.outputs[0])
    p.wire(mix,2,p.bs.outputs[0])
    p.wire(p.t.nodes.get('Material Output'),0,mix.outputs[0])
    m=p.finish()
    vs,fs,film=[],[],[]
    # mm from CUT. This is one thin deposit, without stacked cards.
    for x,y,run,half,amount in [(302,78,167,22,.92),(300,21,109,7,.64)]:
        for i in range(23):
            t=i/22
            dx=run*(t-.5)
            dy=1.28*sin(9*t)+.64*cos(17*t)+.71*t
            fade=sin(.013+3.114*t)**.61
            for j in range(11):
                u=j/5-1
                v=u*(half+.85*sin(16*t))*fade**.29
                band=abs(u+.12*sin(t*6+.14))**1.37
                thick=max(0,1-band)*fade*(.89+.22*sin(21*t+u)+.24*cos(9*t+4*u))
                if not i or not j or i==22 or j==10:thick=0.
                film.append(thick*amount)
                vs.append((x+dx,y+dy+v,.023+.068*thick))
                if i and j:
                    k=len(vs)-1
                    fs.append((k-12,k-1,k,k-11))
    film_mesh=mesh('wiped_meal',(*B.CUT[:2],B.TOP),vs,fs,m)
    mark(film_mesh,'deposit',film)
    film_mesh.visible_shadow=False


def skitter(o):
    """Light crust flake tipped by moving air as the blade comes down.
    One corner lifts, the flake slips downwind, bites and rocks back.
    Seat the low point at each key, including between the frames.
    """
    origin=o.location.copy()
    angle=o.rotation_euler.z
    path=[(413,0,0,0,0,0),(414.5,-.84,.21,-.16,.06,-.12),
          (416,-4.62,.61,-.52,.31,-.37),(417,-8.37,.93,-.615,.16,-.62),
          (417.42,-9.93,1.18,-.031,.036,-.8),(418,-11.57,1.14,.13,-.082,-.94),
          (418.55,-13.33,1.33,0,0,-1.04),(419.5,-14.61,1.49,0,0,-1.065)]
    for i in range(27):
        g=413+i*.25
        x,y,rx,ry,rz=B.at(path,g)
        o.rotation_euler=(rx,ry,angle+rz)
        mat=o.rotation_euler.to_matrix()
        drop=min((mat@v.co).z for v in o.data.vertices)
        o.location=here(origin,x,y,-drop/MM)
        for channel in ('rotation_euler','location'):
            o.keyframe_insert(channel,frame=B.lf(g))
    B.linear(o)


def flakes():
    rng=Random(SCATTER_SEED)
    flake_materials()
    for key,pattern in [('blue',BLUE_TRAIL[:N_BLUE]),('red',RED_TRAIL[:N_RED])]:
        centre=B.CUT if key=='blue' else B.LAND
        for i,(x,y,size) in enumerate(pattern):
            assert hypot(x,y)>B.BOARD_R/MM+size
            loc=here((*centre[:2],B.TOP),x,y,-.065)
            palette=({3:.536,4:.21,8:.487,11:.193,24:.31,25:.662,28:.186}
                     if key=='blue' else {5:.546,7:.134,11:.278})
            exposed=palette.get(i,0.)
            o=flake('%s_%02d'%(key,i),loc,size,rng.uniform(0,tau),exposed=exposed)
            if (key,i) in TAPS:
                tap(o,*TAPS[key,i])
            if key=='blue' and i==25:
                skitter(o)
    for i,(key,x,y,s) in enumerate(KERNELS[:N_SEED]):
        centre=B.CUT if key=='blue' else B.LAND
        kernel('seed_%02d'%i,here((*centre[:2],B.TOP),x,y,-.046),s,rng.uniform(0,tau))
    dish_crumbs('roll','roll_saucer',N_ROLL_FLAKES,51,69)
    dish_crumbs('loaf','loaf_plate',N_LOAF_FLAKES,81,94)
    wiped_grain()
    # A few pale tears and small crust splinters where the sweep stopped.
    trail=[(287,69,5.91,.58),(291,74,2.8,0),(296,76,1.9,.41),(303,80,1.32,.38),
           (290,65,1.54,.32),(310,89,2.46,.38),(329,94,1.12,.53),
           (146,157,4.78,.65),(149,154,1.87,.39),(156,165,1.61,.42),
           (302,27,4.48,.71),(307,26,1.88,.31),(309,23,1.33,0)]
    for i,(x,y,s,light) in enumerate(trail):
        z=D['olives'][2] if y>130 else B.TOP
        loc=here((*B.CUT[:2],z),x,y,-.048)
        flake('swept_%02d'%i,loc,s,rng.uniform(-.66,.53),exposed=light)


# --- Public entry point for build.py
def build():
    """Register the collection on every day. Only dinner gets dishes."""
    global TABLE, M
    TABLE=B.collection(ID)
    if B.STATE!='D': return
    M={s:surface(s,c,r,coat=k) for s,c,r,k in [
       ('foot','B58A5A',.71,0),('sage','8E9A84',.35,.2),('basalt','748590',.32,.2),
       ('grey','8D9A9D',.29,.3),('clotted','D2C6B1',.29,.4),('teal','5E9E8C',.33,.3),
       ('sky','7E97A6',.29,.42),('pine','4E7A5E',.24,.43),('wheat','C9B79A',.42,.11),
       ('olive','8A9139',.31,.4),('black','392631',.37,.31),('red','B5402A',.31,.5),('toast','A97846',.7,0)]}
    M['steel']=surface('steel','BDBBB5',.29,.94)
    clay_foot()
    M['chip']=broken_clay()
    glazes()
    plates()
    cups()
    vase()
    jug()
    olives()
    bread()
    tomatoes()
    fork()
    flakes()
