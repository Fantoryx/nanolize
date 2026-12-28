"""A seated summer skirt, shaped over the bench and free in front.
The seam under the thighs turns over the edge before falling. Distances
in the section table are measured from the sitter and the seat in mm.
"""
import bpy
import numpy as np
from math import sin, cos, pi
from region_guests import B,hk,GRAN,SKIRT,PREFIX,E,material
from region_guests_material import Shader
from mathutils import Matrix

GORES=92
# offset, half-girth, front, rear, top of lap, back height, side height,
# squareness, fold depth. Z values are measured from the top of the bench.
PROFILE=[
   (0,138,127,-98,227,222,224,.91,2),
   (0,148,159,-113,191,170,186,.90,3),
   (5,168,198,-127,159,127,152,.87,5),
   (9,181,238,-131,151,78,124,.83,6),
   (15,190,291,-123,135,35,95,.79,5),
   (21,201,337,-91,124,11,69,.74,4),
   (25,209,377,-60,115,2,43,.72,4),
   (32,216,404,-10,105,0.6,25,.67,4),
   (36,220,420,69,97,0.4,15,.63,4),
   (40,224,431,144,82,0.4,8,.61,5),
   (44,229,443,202,62,0.6,3,.59,6),
   (48,235,452,216,36,0.6,-7,.59,7),
   (51,241,459,234,6,-9,-24,.6,9),
   (54,247,464,241,-32,-34,-51,.60,10),
   (57,260,472,247,-85,-78,-93,.61,12),
   (61,266,477,250,-147,-136,-149,.63,16),
   (63,275,482,252,-203,-197,-205,.63,16),
   (66,283,489,255,-267,-254,-263,.65,21),
   (66,289,498,257,-316,-306,-315,.67,23),
   (67,291,503,257,-345,-335,-343,.67,24),
   (68,292,504,257,-350,-340,-348,.67,24),
   (68,292,504,258,-351,-341,-349,.67,24),
   (68,289,501,260,-351,-341,-349,.67,24),
   (68,288,500,261,-342,-332,-340,.67,24)]

def coords():
    p=[];follow=[];breeze=[]
    seat=B.BENCH[2]
    x0,y0,_,_=B.mark(GRAN,237)
    edge=B.BENCH[1]+B.BENCH_SIZE[1]/2
    for i,(off,rad,front,back,lap,under,side,sq,depth) in enumerate(PROFILE):
        t=i/len(PROFILE)
        for j in range(GORES):
            a=2*pi*j/GORES
            u,v=cos(a),sin(a)
            # Skew the hanging side where the right calf turns inwards.
            dx=np.sign(u)*abs(u)**sq
            dy=np.sign(v)*abs(v)**sq
            gathers=.59*sin(13*a+t*3.1)+.44*cos(8*a-2.1*t)+.36*sin(21*a-2.7*t)
            waves=.66*cos(a*22+t*1.8)+.34*sin(a*9-t)
            x=x0+.001*(off+dx*(rad+depth*gathers))
            y=y0+.001*(back+(front-back)*(.5+.5*dy)+dy*depth*waves)
            z=seat+.001*(side+abs(dy)*((lap if v>=0 else under)-side))
            z+=.001*E(i,13,18)*(9*sin(a*5+.4)+6*sin(a*7))
            if v>0:
                # Two knee caps with a low shelf of gathered fabric between.
                z+=.001*E(i,1,4)*(1-E(i,8,14))*abs(v)*(8*cos(dx*10)-6*cos(dx*4)+gathers*4)
                z-=.013*E(i,2,4)*(1-E(i,9,18))*(.5+.5*dx)
            if y<edge+.025 and i>4:
                z=max(seat+.00035,z)
            if z<seat:
                y=max(y,edge+.004)
            p.append([x,y,z])
            follow.append((1-E(i,2,12))*(.95+.05*u))
            breeze.append(np.array([.004*waves,.008+.004*sin(a*3),.005*cos(a*6)])*E(i,13,20))
    return np.array(p),np.array(follow),np.array(breeze)

def fabric():
    m=material('Garnet voile','5B2D35',.79,Sheen_Weight=.24)
    a=Shader(m)
    big=a.noise(24,detail=3)
    fleck=a.noise(763,detail=2)
    col=a.blend(big,'46212A','643339')
    a.into('Base Color',a.blend(1,col,a.map(fleck,.24,.76,.76,1.23),'MULTIPLY'))
    a.bump(fleck,.00044,.74)
    a.bump(big,.002,.41)
    return m

def drape(arm):
    ob=hk.parts(arm)[SKIRT]
    # The fitted kit skirt supplies the occlusion mask. Replace its standing
    # net with one continuous piece tailored around the sitter at this bench.
    old=ob.data
    ob.modifiers.clear()
    ob.parent=None
    ob.matrix_world=Matrix.Identity(4)
    pos,follow,breeze=coords()
    F=[]
    for i in range(1,len(PROFILE)):
        for j in range(GORES):
            a=(i-1)*GORES+j
            b=(i-1)*GORES+(j+1)%GORES
            F.append((a,a+GORES,b+GORES,b))
    me=bpy.data.meshes.new(PREFIX+'Gathered voile')
    me.from_pydata(pos,[],F)
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*len(F))
    me.materials.append(fabric())
    me.materials.append(material('Skirt hem','49212D',.72))
    for p in me.polygons:
        if p.index//GORES in (19,21):p.material_index=1
    ob.data=me
    ob.add_rest_position_attribute=True
    if not old.users:bpy.data.meshes.remove(old)
    ob.shape_key_add(name='Seated')
    def key(name,delta):
        k=ob.shape_key_add(name=name);k.slider_min=-1
        k.data.foreach_set('co',np.ascontiguousarray(pos+delta,dtype='f').ravel())
        return k
    X=key('Left',follow[:,None]*np.array([-.065,0.,0.]))
    Y=key('Back',follow[:,None]*np.array([0.,-.046,0.]))
    air=key('Soft air',breeze)
    x0,y0,_,_=B.mark(GRAN,237)
    for f,g in B.frames():
        x,y,_,_=B.mark(GRAN,g)
        X.value=(x0-x)/.065
        Y.value=(y0-y)/.046
        air.value=.81*B.at([(235,.28),(259,-.34),(277,.68),(339,.12),(420,-.57),
             (475,.09),(532,.33),(544,-.61),(550,-.47),(569,.64),(596,-.22),(716,.45)],g)[0]
        for p in (X,Y,air):p.keyframe_insert('value',frame=f)
    B.linear(me.shape_keys)
    md=ob.modifiers.new('Drape','SUBSURF')
    md.levels=md.render_levels=1
