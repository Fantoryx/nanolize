"""RED's permanent finishes and the folded guard behind the turret.

All dimensions on the paint bench are millimetres. The two sliding blanks
retain their own registered maps, including the cream band and inspection
stamp. Other local repairs are laid out on the unfolded metal and stored
with the part. No external textures are required.
"""
import re
import math
import numpy as np
import bpy

_MARK = 'foundry_finish'
_sat = lambda a: np.clip(a, 0., 1.)


def _ramp(x, a, b):
    t = _sat((x-a)/(b-a))
    return t*t*(3-2*t)


def _lerp(a, b, w):
    return a + w*(b-a)


def _rgb(code):
    return tuple(((int(code[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)) + (1.,)


def _pack(name, data):
    h,w,c = data.shape
    im = bpy.data.images.new(name, width=w, height=h, alpha=c==4, is_data=True)
    if c==4:
        im.alpha_mode='CHANNEL_PACKED'
    else:
        a = np.ones((h,w,4), dtype='f')
        a[:,:,:3]=data
        data=a
    im.pixels.foreach_set(np.ascontiguousarray(_sat(data), 'f').ravel())
    im.update()
    im.pack()
    return im


class _Sheet:
    """A seeded paint mask in the two coordinates of a pressing."""
    def __init__(self, bounds, density, seed):
        self.rng=np.random.default_rng(seed)
        self.bounds=bounds
        x,y,w,h=bounds
        self.shape=(h*density,w*density)
        self.d=density
        self.u=x+(np.arange(self.shape[1],dtype='f')[None,:]+.5)/density
        self.v=y+(np.arange(self.shape[0],dtype='f')[:,None]+.5)/density
        self.haze=self.grain(33)
        self.cloud=self.grain(14)
        self.scab=self.grain(4.8)
        self.pits=self.grain(1.83)
        self.dust=self.grain(.68)
        self.grit=self.grain(.26)
        self.fine=.55*self.dust+.61*self.grit+.46*self.pits
        self.broken=(.73*self.cloud+.58*self.scab+.39*self.pits+
                     .298*self.dust+.205*self.grit)
        self.paint=np.zeros((*self.shape,4),'f')

    def grain(self,dx,dy=None):
        dy=dy or dx
        h,w=self.shape
        if max(dx,dy)*self.d<=1.1:
            return self.rng.standard_normal((h,w),dtype='f')
        def axis(n,q):
            a=np.arange(n,dtype='f')/(q*self.d)
            i=a.astype('i')
            k=a-i.astype('f')
            return i,k*k*(3-2*k)
        i,a=axis(w,dx)
        j,b=axis(h,dy)
        g=self.rng.standard_normal((j[-1]+2,i[-1]+2),dtype='f')
        rows=_lerp(g[:,i],g[:,i+1],a)
        return _lerp(rows[j],rows[j+1],b[:,None])

    def oval(self,x,y,w,h,angle=0):
        # Signed elliptical distance, in units of the minor radius.
        c=math.cos(math.radians(angle))
        s=math.sin(math.radians(angle))
        a=self.u-x
        b=self.v-y
        return 1-np.sqrt(((a*c+b*s)/w)**2+((b*c-a*s)/h)**2)

    def brush(self,*strokes):
        return np.maximum.reduce([self.oval(*k) for k in strokes])

    def layer(self,amount,colour,variation=1):
        a=_sat(amount)
        for i,c in enumerate(colour):
            self.paint[:,:,i]=_lerp(self.paint[:,:,i],(c/255)*variation,a)
        self.paint[:,:,3]+=(1-self.paint[:,:,3])*a

    def finish(self, name):
        self.paint[:,:,:3]/=np.maximum(self.paint[:,:,3:],.0001)
        return (_pack(name,self.paint),self.bounds)

    def scores(self, strokes):
        """A tool skips on the rough paint and cuts furrows of unequal length."""
        out=np.zeros(self.shape,'f')
        rng=self.rng
        for u,v,x,y,n,width,spread in strokes:
            length=math.hypot(x-u,y-v)
            dx,dy=(x-u)/length,(y-v)/length
            for j in range(n):
                off=rng.uniform(-spread,spread) if j else 0
                begin,end=(rng.uniform(0,.53),rng.uniform(.60,1.13)) if j else (0,1)
                a=u+begin*(x-u)-off*dy
                b=v+begin*(y-v)+off*dx
                xx=u+end*(x-u)-off*dy+rng.uniform(-1.12,1.12)
                yy=v+end*(y-v)+off*dx+rng.uniform(-.72,.72)
                i,k=np.searchsorted(self.u[0],(min(a,xx)-2,max(a,xx)+2))
                l,m=np.searchsorted(self.v[:,0],(min(b,yy)-2,max(b,yy)+2))
                sl=np.s_[l:m,i:k]
                p,q=self.u[:,i:k]-a,self.v[l:m,:]-b
                ln=math.hypot(xx-a,yy-b)
                t=(p*(xx-a)+q*(yy-b))/(ln*ln)
                d=(p*(yy-b)-q*(xx-a))/ln
                var=self.fine[sl]
                wav=self.scab[sl]
                d+=.092*var+.085*wav+rng.uniform(-1,1)*t*(1-t)
                rad=width*(rng.uniform(.15,.41) if j else .5)
                profile=_ramp(t,0,.09)*_ramp(t,1,.86)
                a=_ramp(abs(d),profile*rad+.18,profile*rad-.14)
                strength=rng.uniform(.32,.77) if j else .92
                a*=profile*strength*_sat(.75+.44*var+.41*wav)
                np.maximum(out[sl],a,out=out[sl])
        return out


def _seep(t, col, layers, paths):
    """Oil weeping from a fastener or a buckled edge. A thin rivulet
    collects dust on either bank and a heavier drop at the end of the run."""
    for x,y,length,width,dx in paths:
        i,j=np.searchsorted(t.u[0],(x-19,x+19))
        l,m=np.searchsorted(t.v[:,0],(y-length-7,y+5))
        sl=np.s_[l:m,i:j]
        y0=y-t.v[l:m,:]
        wet,grit=t.scab[sl],t.fine[sl]
        f=_sat(y0/length)
        u=t.u[:,i:j]-x-dx*f+.52*wet+.28*t.pits[sl]+.13*grit
        d=abs(u)
        w=width*(1-.74*f)
        mask=_ramp(y0,-3.,3)*_ramp(y0,length+1,length-4.)
        dirt=_ramp(d-.69*grit,2.*w+3.,w)*mask
        run=_ramp(d,w+.78,w*.26)*mask
        drop=_ramp(np.hypot(u,.73*(y0-length)),width*.92,.38*width)
        trail=np.maximum(run,drop)*_sat(.82-.32*f+.26*wet+.17*grit)
        for k,(o,a) in enumerate(zip((.248,.132,.085),(.126,.091,.079))):
            c=col[sl][:,:,k]
            c[:]=_lerp(c,o*(1+.21*grit),dirt*.49)
            c[:]=_lerp(c,a*(1+.18*grit),trail*.83)
        rough,metal,height=layers[sl].transpose(2,0,1)
        rough[:]=_lerp(rough,.388+.081*wet,trail)
        metal[:]=_lerp(metal,.014,trail)
        height+=.104*trail+.054*dirt*grit


def _leaf(col, layers, left):
    """Use the undisturbed paint as the ground. Remove the outline of the
    old broad cuts, keeping the edge wear, seams and counterbore stains."""
    h,w=col.shape[:2]
    t=_Sheet((0,-196,270,392),w//270,42682 if left else 13854)
    u,v=t.u,t.v
    r,g,b=col.transpose(2,0,1)
    rough,metal,height=layers.transpose(2,0,1)
    cloud,scab,fine,pits=t.cloud,t.scab,t.fine,t.pits
    haze,crust=t.haze,t.broken
    wet=t.grain(1.18,15)
    scour=t.grain(.52,5)
    # Keep the label, the dim broken safety bars and the stripe.
    bare=_sat((metal-.105)*5)
    clean=_ramp(r-g,.09,.28)
    clean*=(1-bare*.86)
    dust=_sat(.12+.041*haze+.026*scab+.016*fine)
    r[:]=_lerp(r,r*.859,clean)
    g[:]=_lerp(g,g*1.205+.055,clean)
    b[:]=_lerp(b,b*1.25+.076,clean)
    for k,c in enumerate((.51,.45,.433)):
        col[:,:,k]=_lerp(col[:,:,k],c,dust*_sat(.3+clean*.69))
    # Thin dust clings to low points in the rolled enamel.
    patina=.938+.059*cloud+.042*scab+.061*fine+.028*wet
    for k in range(3):
        col[:,:,k]*=_lerp(1.,patina,clean*.77)
    rough[:]=_lerp(.572+.049*haze+.032*scab+.056*fine,.441+.05*pits,bare)
    # Uniform old pinstriped gouges are filled with grime even at the
    # thinnest end. Lose the gold outline in the original height channel too.
    fade=_ramp(u,5,19)*_ramp(u,208,184)*_ramp(v,-175,-157)
    if left:
        keep=1-_ramp(abs(v-.457*u+34),6.4,8.6)
        keep=np.maximum(keep,_ramp(u,79,90)*_ramp(v,129,142))
    else:
        keep=0
    for x,y in [(31,77),(34,-102),(171,-160),(193 if left else 227,54),(33,145),(148,156)]:
        fade*=_ramp((u-x)**2+(v-y)**2,15**2,23**2)
    ycut=_ramp(1-height,.405,.552)
    # Feather the fill right across the old varnish halo, so side
    # lighting cannot recover the shape of the former cut in relief.
    fill=t.brush((68,147,60,20,-39),(51,91,47,22,39),
                 (82,67,24,14,-44),(95,-86,98,38,-46)) if left else t.brush(
                 (98,-77,116,61,-44),(141,38,33,23,-51))
    fill=_ramp(fill+.061*crust,-.55,.071)
    repair=fade*np.maximum(_sat(bare+ycut),fill)*(1-keep)
    stock=.453+.017*haze+.027*cloud+.023*scab+.038*fine
    bar=_ramp(v,112,128)*_ramp(abs((u+(1 if left else -1)*v+23)%81-40),18.6,20.3)
    for k,c in enumerate((stock-.061*bar,.211+.016*scab,.217+.018*pits)):
        col[:,:,k]=_lerp(col[:,:,k],c,repair)
    rough[:]=_lerp(rough,.569+.036*haze+.032*scab+.051*fine,repair)
    height[:]=_lerp(height,.624+.035*fine,repair)
    height+=np.maximum(clean,repair)*(.021*pits+.028*fine)
    metal[:]=_lerp(metal,.026,repair)
    metal[:]=_lerp(metal,.032,clean*.93)
    # The first scrape went across the leading edge. The second broke the
    # louvre, dragging oil and flecks of undercoat down the opposite leaf.
    if left:
        scrape=t.brush((101,-87,74,20,-47),(64,-56,36,14,-54),
                       (120,-127,46,26,-25),(122,-79,48,11,-65),
                       (91,-92,47,11,-48),(145,-99,38,7,-68),
                       (102,-78,38,14,-32),
                       (82,-108,26,11,-49),(136,-135,42,12,-7))
        top=t.brush((76,71,39,13,32),(63,139,40,11,-39),(37,116,26,17,40))
        bar=_ramp(t.oval(126,-133,56,20,-3)+.118*crust,-.11,.08)
        for k,c in enumerate((.341,.118,.107)):
            col[:,:,k]=_lerp(col[:,:,k],c,bar*.85)
        mark=np.maximum(scrape,top-.24)
        drag=v+.99*u-8
        lines=[(59,-16,128,-99,3,.58,3.5),(145,-67,179,-58,2,.47,4.7),
               (63,-111,149,-95,3,.51,1.9),(120,-58,171,-148,3,.56,6),
               (49,78,91,45,2,.64,3.5),(125,111,52,172,4,.47,4.4)]
    else:
        scrape=t.brush((114,-81,101,37,-34),(72,-106,32,60,51),
                       (121,-137,31,62,59),(175,-77,23,45,-14),
                       (48,-34,49,18,-21),(118,-39,71,26,-47),
                       (191,-98,38,24,-13),(87,-146,37,17,-24))
        top=t.brush((43,134,41,17,27),(128,57,34,23,24))
        mark=np.maximum(scrape,top-.26)
        drag=v+.90*u-36
        lines=[(21,8,94,-55,5,.69,4.9),(95,-155,150,-58,3,.87,7.2),
               (11,19,112,-3,4,.87,4.8),(113,-42,207,-95,3,.64,3),
               (62,-87,109,-111,3,.48,3.6),(77,-111,74,-145,2,.31,5),
               (58,-66,24,-41,2,.57,5.9),(159,16,71,76,3,.59,5)]
    # Long, erratically spaced striations from something dragged across
    # the sheets. The still adherent paint between them is stained too.
    grain=np.random.default_rng(515 if left else 718)
    def raking(pitch):
        d=(drag+1.24*cloud+.5*pits+.21*fine)/pitch
        a=np.floor(d).astype('i')
        n=grain.standard_normal(2048,dtype='f')
        return _lerp(n[a],n[a+1],(d-a.astype('f')))
    grooves=raking(2.85)+.59*raking(.81)
    cut=mark+.339*crust+.089*grooves+.046*wet
    envelope=_ramp(mark,-1.12,-.066)*(1-keep*.94)
    if not left:
        # A veil of spent oil dropped from the ragged mouth.
        leak=_ramp(t.oval(142,-28,64,111,4)+.21*crust+.138*wet,-.076,.43)
        cut+=.091*leak
        envelope=np.maximum(envelope,.84*leak)
    # Only the deepest part of the scuff cuts all the way through the
    # red topcoat. Around it, old colour shows in islands through the dirt.
    breaks=.67*t.grain(13,8)+.41*scab+.4*grooves+.28*fine
    worn=_ramp(mark,.98,.16)
    cut-=_ramp(breaks,.26,1.31)*(.37+.24*worn)
    smear=envelope*_ramp(cut,-.78,.44)
    dark=_ramp(cut,-.016 if left else -.074,.124 if left else .058)*envelope
    oxide=_ramp(.61*t.grain(10)+.43*scab+.21*fine+.23*wet+.23*haze,.34,.79)
    if not left:
        oxide=np.maximum(oxide,.91*_ramp(t.oval(155,-94,33,27)+.37*crust,.03,.52))
    var=.105*cloud+.115*pits+.133*fine+.058*grooves
    grit=_ramp(cut+.07*fine,.49,.94)
    for k,(o,a,f) in enumerate(zip((.177,.145,.128),(.338,.206,.141),(.219,.103,.082))):
        c=_lerp(o,a,oxide)*(1+var)-grit*(1-oxide)*.057
        col[:,:,k]=_lerp(col[:,:,k],f,smear*.48)
        col[:,:,k]=_lerp(col[:,:,k],c,dark*.986)
    rough[:]=_lerp(rough,.671+.093*scab+.055*fine+.122*oxide,dark)
    metal[:]=_lerp(metal,.022,dark)
    height+=dark*(.060+.171*fine+.052*grooves+.097*scab)
    # Islands of steel and the thinnest remaining fragments of cream ground.
    bright=_ramp(.47*grooves+.41*scab+.51*fine+.25*scour,1.29,1.77)
    chips=bright*envelope*_ramp(cut,-.13,.39)
    for k,c in enumerate((.729,.650,.53)):
        col[:,:,k]=_lerp(col[:,:,k],c,chips)
    height-=.302*chips
    metal[:]=_lerp(metal,.39,chips)
    rough[:]=_lerp(rough,.47,chips)
    # Sparse pits of oxide along the folded lower corners, and a few
    # scattered specks of old ground where a scratch skipped.
    bite=_ramp(.48*fine+.61*pits+.72*scab+.62*cloud,1.12,1.63)
    bite*=_ramp(v,-100,-186)*_ramp(abs(u-117),6,81)
    for k,c in enumerate((.17,.117,.082)):
        col[:,:,k]=_lerp(col[:,:,k],c,bite)
    height-=.12*bite
    if not left:
        # The slot is actually sheared 0.143 mm/mm. Curl metal along
        # its lip, then crush a few facets flat in the direction of impact.
        z=v+.143*(u-81)-29
        d=np.hypot(np.maximum(abs(u-81)-47.5,0),z)-16.
        distort=t.grain(6,13)
        teeth=t.grain(2,6)
        # Faceted creases and peeled slivers radiate from the impact.
        # Long rips along the free lower edge, short buckles on the return.
        plane=u+.29*z
        crease=(np.abs(np.sin(.225*plane+.093*z+.32*distort))*.64+
                np.abs(np.sin(.14*plane-.29*z+.17*teeth))*.36)
        fold=d+3.45*distort+1.73*scab+1.2*fine+1.44*teeth+3*crease
        under=_ramp(fold-1.9*cloud,32,9)*_ramp(v,77,60)
        silver=_ramp(fold,16,9)*_ramp(d,22,5)
        silver=np.maximum(silver,_ramp(fold,9,4)*_ramp(d,19,12))
        side=_ramp(u,109,151)
        silver*=_sat(.97-.28*side+.21*pits+.11*fine)
        wave=np.abs(distort+.37*teeth)
        run=_ramp(d,20,4)
        stress=_ramp(wave,.81,.13)
        silver*=_sat(.495+.42*cloud+.21*distort+.18*grooves+.18*teeth+.48*_ramp(z,6,-18))
        slivers=t.brush((52,9,29,3,-14),(98,10,30,4,-8),(131,43,14,4,-20),(34,57,13,4,18))
        silver=np.maximum(silver,_ramp(slivers+.32*crust,.04,.29))
        steel=.344+.18*stress+.072*scab+.094*teeth+.079*fine-.097*side+.2*(.5-crease)
        for k,(o,a) in enumerate(zip((.206,.149,.108),(.055,.011,-.048))):
            col[:,:,k]=_lerp(col[:,:,k],o+.026*fine,under*.86)
            col[:,:,k]=_lerp(col[:,:,k],steel+a,silver)
        height[:]=_lerp(height,.51+.06*fine+.065*scab,under)
        height+=run*(.36*stress-.18+.128*teeth+.086*fine+.69*(.5-crease))
        rough[:]=_lerp(rough,.66,under)
        rough[:]=_lerp(rough,.351+.081*teeth+.083*fine,silver)
        metal[:]=_lerp(metal,.12,under)
        metal[:]=_lerp(metal,.77,silver)

        # Short tears run out into the face from the turned edge. An
        # irregular ridge of cold-worked metal has folded back along
        # one side of each split. Dimensions and directions in the sheet.
        cuts=[(38,47,-12,16,4.5),(44,47,-3,9,1.8),(79,44,-21,11,3.7),
              (96,41,-19,18,4.7),(113,38,-4,7,2),(127,37,13,7,2.9),(137,15,13,-3,1.7),
              (27,23,21,-15,4),(47,18,28,-13,4.6),(68,15,13,-11,3.7),
              (82,14,6,-19,3.2),(104,11,19,-9,1.7),(111,9,22,-8,3.2)]
        for x,y,dx,dy,radius in cuts:
            i,j=np.searchsorted(t.u[0],(min(x,x+dx)-13,max(x,x+dx)+13))
            l,m=np.searchsorted(t.v[:,0],(min(y,y+dy)-13,max(y,y+dy)+13))
            q=np.s_[l:m,i:j]
            x1=u[:,i:j]-x
            y1=v[l:m]-y
            length=math.hypot(dx,dy)
            s=(dx*x1+dy*y1)/length**2
            f=(dy*x1-dx*y1)/length+.65*pits[q]+.31*teeth[q]+.14*fine[q]
            bend=radius*(1.-.69*_sat(s))
            taper=_ramp(s,-.24,.18)*_ramp(s,1.24,.68)
            slit=_ramp(abs(f),.92*bend,.088*bend)*taper
            crest=f-bend*.87
            peel=_ramp(abs(crest),bend*1.38+.3,bend*.19)*taper
            foil=_ramp(abs(crest),.61*bend,.1*bend)*taper
            for k,c in enumerate((.531,.497,.435)):
                a=col[q][:,:,k]
                a[:]=_lerp(a,c+.087*fine[q]+.26*foil,peel)
                a[:]=_lerp(a,.079+.043*fine[q],slit*.93)
            height[q]+=.48*peel-.57*slit
            metal[q]=_lerp(metal[q],.82,peel)*(1.-.76*slit)
            rough[q]=_lerp(rough[q],.31+.049*pits[q],peel)+.12*slit
        # A hard contact at the upper edge. The oxidised roll is buckled
        # into angular flats. Only raised ridges expose bright stock.
        sel=np.s_[np.searchsorted(t.v[:,0],30):np.searchsorted(t.v[:,0],72),
                  np.searchsorted(t.u[0],18):np.searchsorted(t.u[0],146)]
        a=u[:,sel[1]]+.47*(z[sel]-16)+.23*pits[sel]+.15*fine[sel]
        station=(20,30,35,38,41,48,53,56,61,67,73,76,82,93,96,99,108,116,123,130,142)
        setback=(0,.3,1,4,2.7,.5,1.6,4.8,1.2,4.2,2.8,1.7,1.8,6.1,2.9,.7,1,5.2,3,1,.6)
        fold=np.interp(a,station,setback).astype('f')
        lip=d[sel]-.97*fold+.36*pits[sel]+.19*fine[sel]
        bed=_ramp(a,21,35)*_ramp(a,142,126)
        turn=bed*_ramp(lip,1.03,.04)
        ridge=bed*_ramp(abs(lip-.99),1.8,.06)*_sat(.69+.52*scab[sel]+.24*pits[sel])
        for k,c in enumerate((.62,.60,.55)):
            src=col[sel][:,:,k]
            src[:]=_lerp(src,.065+.024*fine[sel]+.014*scab[sel],turn)
            src[:]=_lerp(src,c+.078*fine[sel],ridge)
        height[sel]+=.39*ridge-.47*turn
        metal[sel]=_lerp(metal[sel]*(1-turn*.87),.8,ridge)
        rough[sel]=_lerp(_lerp(rough[sel],.75,turn),.38,ridge)
    _seep(t,col,layers,[(29,65,106,1.71,-2.6),(37,65,34,1.3,-.38),
                         (169,-170,18,2.6,-.42),(38,-113,21,2.4,1.9)] if left else
                        [(149,145,45,2.2,3.8),(125,4,34,1.5,.68),(141,14,87,3.1,1.2),
                         (134,6,42,1.3,.5),(165,-169,17,1.5,-1.)])
    # Breaks through modern dirt in the deepest scrapes. Older scratches
    # catch only intermittent light through a thinner film of burnt oil.
    scores=t.scores(lines)*_sat(.74+.24*scab+.22*pits+.28*cloud)
    for k,c in enumerate((.807,.754,.686)):
        col[:,:,k]=_lerp(col[:,:,k],c,scores)
    height-=.335*scores
    rough[:]=_lerp(rough,.379,scores)
    metal[:]=_lerp(metal,.56,scores)
    np.clip(layers[:,:,0],.31,.94,out=layers[:,:,0])


def _blank(nt,bs):
    # Repack, rather than mutate a packed image in place. Blender will
    # otherwise sometimes restore the old packed bytes on loading.
    maps=[]
    for prefix in ('CORE_Signal red','CORE_Chip depth'):
        n=next((n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image
                and n.image.name.startswith(prefix)),None)
        if not n:
            return
        w,h=n.image.size
        a=np.empty((h,w,4),'f')
        n.image.pixels.foreach_get(a.ravel())
        maps.append((n,a[:,:,:3].copy()))
    if w!=2160 or h!=1568:
        return
    for left in (True,False):
        _leaf(*(a[:,:w//2][:,::-1] if left else a[:,w//2:] for n,a in maps),left)
    for n,a in maps:
        n.image=_pack(n.image.name+' • stripped',a)
    # Read the absolute new response without any earlier polish multiplier.
    for s in ('Coat Weight','Coat Roughness','Specular IOR Level','Roughness'):
        for link in list(bs.inputs[s].links):
            nt.links.remove(link)
    splitter=next(n for n in nt.nodes if n.bl_idname=='ShaderNodeSeparateXYZ' and
                  n.inputs[0].is_linked and n.inputs[0].links[0].from_node==maps[1][0])
    nt.links.new(splitter.outputs[0],bs.inputs['Roughness'])
    bs.inputs['Specular IOR Level'].default_value=.147
    bs.inputs['Coat Weight'].default_value=.006
    bs.inputs['Coat Roughness'].default_value=.462
    bs.inputs['Specular Tint'].default_value=(1.,.987,.068,1.)
    bs.inputs['Coat Tint'].default_value=(1.,.924,.236,1.)
    for n in nt.nodes:
        if n.type=='BUMP':
            n.inputs['Distance'].default_value=.00103
            n.inputs['Strength'].default_value=.685


def _upper_lip(o):
    """Carry the exposed facets, rust and shadow of the rolled edge onto
    the bevel of the opening. No change to the shape or the grille behind."""
    skin=next((s.material for s in o.material_slots
               if s.material and _base(s.material.name)=='CORE_Salvaged lacquer'),None)
    if not skin:
        return
    me=o.data
    n=len(me.polygons)
    ids=np.empty(n,dtype='i')
    me.polygons.foreach_get('material_index',ids)
    c=np.empty(n*3,dtype='f')
    me.polygons.foreach_get('center',c)
    x,y,z=c.reshape(-1,3).T*1000.
    v=z+.143*(y-81)-29
    d=np.hypot(np.maximum(abs(y-81)-47.5,0),v)-16
    fold=(abs(d)<4.5)&(x>176)&(v>6)&(y<139)&(y>22)
    ids[fold]=me.materials.find(skin.name)
    me.polygons.foreach_set('material_index',ids)
    me.update()


def _primer(t,shape,wash):
    """Powder still clings to islands of undercoat inside the knock."""
    rough=shape+.293*t.broken
    patch=_ramp(rough,-.032,.079)
    grit=t.fine
    t.layer(.58*_ramp(rough,-.42,.09),(76,47,34),1+.19*grit)
    t.layer(_ramp(rough,-.071,.018)*.87,(57,39,31),1+.13*grit)
    t.layer(patch,(184,164,131),.97+.067*t.haze+.062*t.scab+.081*grit)
    old=_ramp(t.scab+.57*t.pits+.69*grit+.39*t.cloud,.63,2.23)
    t.layer(patch*old*wash,(96,69,45),1+.18*grit)
    chip=patch*_ramp(.69*t.pits+.44*t.grit+.74*t.dust+.47*t.cloud,1.25,1.81)
    t.layer(chip,(59,48,38))
    t.layer(chip*_ramp(t.grit+t.scab,.42,1.11),(136,129,114))


def _scorch(t,burn):
    grime=burn+.32*t.broken+.063*t.grain(1.6,22)
    var=1+.104*t.cloud+.124*t.scab+.16*t.fine
    t.layer(.53*_ramp(grime,-.91,.46),(77,41,29),var)
    t.layer(_ramp(grime,-.067,.14)*.89,(47,36,29),var)
    t.layer(_ramp(grime,.19,.76)*_ramp(.87*t.scab+t.fine,.56,1.63),
            (111,62,34),var)


def _bearing():
    """Part of a turn of the shoulder bearing, unrolled around local X.
    Old grease packed beside the land survives a roughly semicircular wipe."""
    t=_Sheet((-82,-254,164,508),3,29456)
    x,y=t.u,t.v
    turn=t.grain(.58,22)
    wide=t.grain(2.1,34)
    cut=abs(x+1.88)-61.47
    rim=abs(cut+.31*t.pits+.12*t.fine)
    # Leave clean metal either side of the thin grease trap.
    broken=.56*t.scab+.33*t.fine+.43*wide
    var=1+.107*t.pits+.066*t.fine+.12*wide
    skim=_ramp(rim+.85*turn+.48*broken,5,1.1)
    t.layer(skim*.68,(142,140,130),var)
    lip=_ramp(rim+.29*t.fine+.27*t.pits,2.14,.91)
    t.layer(lip*.83,(47,39,28),var)
    # At the end of travel a dry arc of compound has picked up grit.
    old=t.brush((49,71,3.1,63,-6),(36,110,2.1,36,-12),(66,-41,3.1,52,4),
                (47,-66,6,36,9),(-56,-33,6,64,-6),(-24,86,3,82,8))
    f=old+.49*broken+.28*wide+.19*turn
    t.layer(.77*_ramp(f,-.31,.57),(52,43,35),var)
    t.layer(_ramp(f,.2,1.17)*_ramp(t.scab+t.fine,.41,1.62),(109,61,36),var)
    flecks=_ramp(t.broken+.44*wide+.35*turn,1.39,2.11)
    t.layer(flecks*_ramp(abs(x),7.,38.),(68,49,35),var)
    scores=t.scores([(53,19,57,82,6,.74,2.7),(28,102,12,161,4,.84,3),
                     (39,-101,32,-17,5,.89,3.5),(58,-71,57,-13,4,.59,2)])
    t.layer(.76*scores,(167,162,148))
    t.paint[:,:,3]*=_ramp(abs(y),240,196)*_ramp(abs(x),77,71)
    return t.finish('ARMS_Spherical race')


def _shoulder(side):
    t=_Sheet((-75,-155,450,270),4,74934+side)
    u,v=t.u,t.v
    # Wrap around the fold. The damage centres straddle the crease while
    # the castle on each separate transfer shares the same coordinates.
    a=1 if side<0 else -1
    # Old smoke on the return. Dirt collects down the folded edge and
    # on the blind side of the lifting eye.
    film=_ramp(u,107,158)*_sat(.256+.083*t.haze+.047*t.cloud+.035*t.fine)
    t.layer(film,(68,43,36),1+.102*t.fine)
    d=t.brush((44+a*7,-18,38,23,47*a),(33,-11+a*6,16,26,-21*a),
              (77,-28+14*a,21,16,43),(258,37,47,16,-25*a),
              (181,-87,31,44,32),(24,-43,18,36,-22),
              (34,-88,34,10,8*a),(163,23,28,9,-15*a),
              (252,-119,41,17,-11),(133,-74,12,43,3))
    trails=t.grain(2,15)
    d=np.maximum(d,t.oval(42-5*a,-43,13,37,2*a)+.29*trails-.08)
    _scorch(t,d)
    patch=t.brush((86,52,31,31,8),(107,37+a*8,12,39,-8),
                  (188+side*9,69,51,33,11*a),(134,70,32,19,-18),
                  (302,-137,19,11,24))
    _primer(t,patch,.79)
    # Grease seeps from the screw seats down the face.
    for x,y in ((79,46), (76,-94), (-17,-76), (122+109-24,38),(207,-92)):
        dist=np.hypot(u-x,v-y)
        ring=_ramp(dist-2*t.broken,23,10)
        run=_ramp(abs(u-x+a*(y-v)*.06+1.6*t.scab+1.2*t.fine),7,1)
        run*=_ramp(y-v,54,11)*_ramp(y-v,1,9)
        t.layer(.71*ring+.67*run*_sat(trails*.44+.83),(45,33,25))
    lines=[(4,-19,84,-54,6,1.01,5.5),(2,-22,71,-52,3,.88,3.3),
           (12,-30,92,-65,3,.81,4),(151,-49,215,25,7,1.27,8),
           (157,-33,233,54,5,.92,6),(271,-68,287,21,4,.78,5),
           (197,-105,253,-50,5,1.04,6),(209,-111,246,-72,3,.83,5),
           (14,-99,65,-107,2,.72,4)]
    if side>0:
        lines[:3]=[(7,-6,92,-36,6,1.13,5.7),(18,-16,87,-40,4,.97,3.8),
                   (28,-74,57,-4,3,.84,4),(6,-28,83,-55,5,.92,3.7)]
    # Small losses along the cut and the two bottom corners.
    dist=np.minimum(np.abs(u-101),np.abs(v+115+.062*u))
    dist=np.minimum(dist,abs(v-1.23*u+10.2)*.63)
    edge=_ramp(dist+1.9*t.broken,14,1)*_ramp(u,121,94)*_ramp(v,73,22)
    chips=_ramp(.73*t.scab+.36*t.pits+.51*t.fine,.13,.58)
    t.layer(.52*edge,(70,34,25),1+.21*t.fine)
    t.layer(edge*chips,(37,31,29),1+.16*t.grit)
    t.layer(edge*chips*_ramp(t.scab+t.pits+.51*t.fine,1.11,2.3),
            (120,109,94),1+.18*t.fine)
    t.layer(t.scores(lines)*1.24,(234,222,205))
    return t.finish('ARMS_Turret scrape '+('R' if side<0 else 'L'))


def _forearm(side):
    # Distance around the cuff, from the long flat opposite the gauge.
    t=_Sheet((-270,-305,540,174),3,25452+side)
    u,v=t.u,t.v
    k=side*9
    _scorch(t,t.brush((-63,-241,74,28,-20),(-149,-156,56,31),
                      (14,-178,55,22,-17),(139,-254,84,23,9)))
    # A wide wipe across the latch, through to the primer on the ridges.
    # The damage continues over one lip of the retainer on each casting.
    patch=t.brush((-36+k,-210,34,29,21),(-64+k,-210,21,41,-32),
                  (-25+k,-243,33,10,-5),(-16,-182,19,32,-49),
                  (191,-211+k,42,37,-7),(218,-171,24,12,-7),
                  (161,-291,49,14,-5))
    if side>0:
        blows=t.brush((40,-248,21,33,34),(62,-231,13,8,22),
                      (48,-283,35,11,-4),(-101,-285,22,13,12))
        lines=[(18,-193,64,-268,4,.88,3),(14,-221,49,-267,3,.74,6),
               (-39,-246,16,-261,3,.86,5)]
    else:
        blows=t.brush((-82,-279,19,24,-29),(-75,-291,27,10,2),
                      (14,-293,21,8,5),(-41,-155,19,9,-6),
                      (23,-166,24,11,35),(-66,-213,26,43,-18))
        lines=[(-74,-166,-19,-248,5,1.1,7),(20,-246,-75,-269,3,.93,6)]
    stria=t.grain(1.4,11.5)
    patch=np.maximum(patch,blows)+.083*stria
    _primer(t,patch,.96)
    # Dark soil trapped behind the tabs. Leave broken red and brown flecks
    # between the scuffs instead of a continuous pale band at the wrist.
    recess=t.brush((-34,-207,12,26,-18),(-44,-242,28,12,11),
                   (-89,-187,13,42,-7),(2,-174,34,10,2),
                   (95,-217,9,54,-4),(41,-293,17,4,25),
                   (-89,-282,10,22,-19),(-10,-277,89,3,-1))
    dirt=recess+.29*t.broken+.091*stria
    var=1+.14*t.pits+.16*t.fine
    t.layer(_ramp(dirt,-.57,.41)*.45,(83,60,39),var)
    t.layer(_ramp(dirt,.11,.67)*.86,(53,38,29),var)
    loss=_ramp(t.scab+.71*t.pits+.43*t.fine+.52*stria,1.25,1.89)
    t.layer(loss*_ramp(patch,-.5,.2),(107,46,32),var)
    lines.extend([(-134,-204,-82,-216,4,.57,4),(67,-187,138,-248,3,.89,4),
                  (202,-168,171,-248,6,1.22,6)])
    t.layer(t.scores(lines),(214,199,171))
    t.paint[:,:,3]*=_ramp(abs(u),261,248)
    return t.finish('ARMS_Cuff abrasion '+('R' if side<0 else 'L'))


def _dried(t):
    """A crust dries into irregular plates. The split is darkest where
    the flakes have separated, with a curled lip on either side."""
    x=t.u+.78*t.scab+.29*t.pits+.094*t.fine
    y=t.v+.64*t.cloud+.51*t.grain(3.1)+.18*t.dust
    u=(x*.92-y*.39+1.4*t.haze)/8.9+20
    v=(y*.92+x*.39+.83*t.cloud)/6.7+12
    i,j=np.floor(u).astype('i'),np.floor(v).astype('i')
    grain=t.rng.uniform(-.46,.46,(48,48,2)).astype('f')
    p=q=np.full(t.shape,64,'f')
    for a in (-1,0,1):
        for b in (-1,0,1):
            d=grain[j+a,i+b]
            rr=((j+a+.5+d[:,:,0]-v)*6.7)**2+((i+b+.5+d[:,:,1]-u)*8.9)**2
            q=np.minimum(q,np.maximum(rr,p))
            p=np.minimum(p,rr)
    edge=(np.sqrt(q)-np.sqrt(p))*.5
    thick=_ramp(.38*t.cloud+.56*t.scab+t.fine*.17,-.8,.46)
    gap=_ramp(edge,.097+.74*thick,.03)*thick
    raised=_ramp(edge,.29,.68)*_ramp(edge,1.6,.79)*thick
    split=_ramp(t.haze+.45*t.scab+.17*t.fine,-.95,.58)
    return (gap*(.67+.58*split)).astype('f'),raised.astype('f')


def _brow():
    t=_Sheet((-116,0,232,104),6,58203)
    x,y=t.u,t.v
    # Dust bakes above the two hot windows. It packs in behind the broken
    # lip on the left, collecting in flakes above the old black puncture.
    a=t.brush((-66,57,46,35,9),(-74,38,45,19,-9),(-91,77,32,17,48),
              (-26,87,86,8,0),(56,22,29,6,14),(91,78,20,18,-46),
              (33,88,24,16,-5))
    a+=.32*t.broken+.091*t.grain(1.3,7)
    fissure,lip=_dried(t)
    oldcut=t.oval(-38,42,29,9,-38)+t.broken*.26
    wedge=np.minimum((y-22)*.71,22+(y-53)*.19)
    # The shield mark survives, with a little silt still dried across
    # its upper-left corner. A straight mask here looks freshly painted.
    splash=_ramp(t.oval(-25,89,21,14,11)+.32*t.broken,-.57,.28)
    protect=_ramp(abs(x)-wedge+3.7*t.broken,3,-3)*_ramp(y,18,37)
    protect*=1-.88*splash
    protect=np.maximum(protect,_ramp(oldcut,-.53,.21))
    protect=np.maximum(protect,_ramp(x,20,29)*_ramp(abs(y-51),16,8))
    edge=1-protect*.942
    thin=_ramp(a,-.93,.35)*edge
    mud=_ramp(a,-.035,.109)*edge
    dry=_ramp(a,.14,.63)
    var=.074*t.cloud+.117*t.scab+.061*t.pits+.096*t.fine
    t.layer(.61*thin,(117,94,77),1+var)
    t.layer(mud,(112,84,59),1+var-.18*fissure)
    t.layer(dry*mud,(130,108,85),1+var-.43*fissure+.13*lip)
    freckle=_ramp(.61*t.pits+.59*t.dust+.54*t.grit+.36*t.cloud,1.59,2.29)
    t.layer(freckle*_ramp(a,-1.06,-.47)*.83,(82,58,39),1+var)
    t.layer(thin*_ramp(.68*t.pits+.52*t.fine+.35*t.cloud,1.04,1.55),
            (63,48,34),1+var)
    pits=t.brush((-71,54,1.2,1.72),(-68,63,1.5,1.05),(-61,75,1.1,1.44),
                 (-76,75,2.,1.4),(-32,71,1.47,1.85),(37,87,1.66,1.48),
                 (-66,48,1.6,1.48),(-58,82,1.36,1.56))
    wells=_ramp(pits+.18*t.broken,-.31,.39)*edge
    t.layer(wells,(54,39,28),1+var)
    # The first half of alpha gives coverage and the rest records the
    # height of the baked-on clay, independent of the colour of the mud.
    h=_sat(.19+.62*dry+var+.18*lip-.56*fissure-.73*wells)
    t.paint[:,:,:3]/=np.maximum(t.paint[:,:,3:],.0001)
    t.paint[:,:,3]*=.49+.51*h
    return _pack('RED_Caked silt',t.paint),t.bounds


_STUDS=((-161,374),(-111,350),(-76,391),(77,391),(112,350),(161,374))


def _guard_stains():
    t=_Sheet((-200,245,400,184),3,81502)
    u,v=t.u,t.v
    trails=t.grain(2.9,26)
    stain=(.51*t.broken+.49*trails+.19*t.cloud+
           _ramp(v,360,303)*1.1+.93*_ramp(abs(u),143,184))
    var=1+.122*t.fine+.14*t.scab
    t.layer(.85*_ramp(stain,.17,1.84),(49,39,31),var)
    t.layer(.88*_ramp(stain,1.14,2.41),(104,58,32),var)
    for x,y in _STUDS:
        r=np.hypot(u-x,v-y)
        d=y-v
        run=_ramp(abs(u-x+1.4*t.scab+.84*t.pits+.04*d),8,1)
        run*=_ramp(d,51+9*t.cloud,7)*_ramp(d,1,9)
        t.layer(.91*_ramp(r-1.5*t.broken,15,7)+.91*run*_sat(.7+trails*.4),(36,30,25),var)
        t.layer(.72*run*_ramp(trails,-.36,.68),(113,53,24),var)
    rim=420.-_ramp(abs(u),54,161)*26.
    worn=_ramp(abs(v-rim+7)+2.1*t.broken,7,2)
    t.layer(worn*.89,(72,62,46),var)
    t.layer(worn*_ramp(t.grit+.7*t.pits,.17,.91),(143,132,112),var)
    t.layer(t.scores([(-170,366,-102,392,4,1.1,4),(94,403,167,372,4,.98,6),
                      (106,323,145,360,3,.94,5),(-63,379,15,393,4,1.23,3),
                      (6,348,82,373,3,.97,4)]),(170,165,149))
    return t.finish('CORE_Shield runoff')


_STEEL={
    'ARMS_gun': ('393F40',.65,.528), 'ARMS_iron':('4C5152',.62,.536),
    'ARMS_blued':('3D464D',.61,.531), 'ARMS_turn':('434F54',.62,.532),
    'ARMS_mill':('535E63',.64,.519), 'ARMS_steel':('697478',.68,.467),
    'ARMS_chrome':('767E80',.73,.41),
    'CORE_dark':('424443',.61,.511), 'CORE_iron':('575C5A',.63,.471),
    'CORE_zinc':('747873',.64,.465),'CORE_zn':('9C9587',.61,.44),
    'RED_Parkerised':('595A51',.45,.523),'RED_Gill covers':('3D4140',.61,.483),
    'RED_Cast steel':('716F65',.58,.485),'RED_Dull zinc':('B4B3A8',.54,.405),
    'CORE_Wing':('626154',.42,.636),
    'CORE_Shield':('635A48',.217,.669),'CORE_Return':('7F7968',.57,.513),
    'CORE_Swage':('8A8B82',.78,.343)
}
# Plated fixings and bright chamfers occur on other mechanisms too.
# Age just the exposed stocks on the two doors.
_PLATING={
    'CORE_rubbed':('52504A',.86,.311),'CORE_drawn':('6A655F',.78,.354),
    'CORE_plate':('626160',.78,.409),
    'CORE_passivated':('79756F',.78,.421),'CORE_oxidised':('65594D',.69,.496)
}
_RED={'ARMS_red','ARMS_ox','CORE_red','CORE_ox','CORE_ruby','CORE_casing',
      'RED_Kiln red','RED_Cooling cover','RED_Rolled cheeks','RED_Service vermilion',
      'RED_Lower pressing','RED_Cheek stripe','RED_Thumb catch','RED_Oxide',
      'RED_Thermal hood','CORE_Red hem'}
_IVORY={'ARMS_ivory','RED_Folded ivory','RED_Kiln ivory'}
_EDGE={'ARMS':'ARMS_edge','CORE':'CORE_rub','RED':'RED_Edge'}


class _Finish:
    """Leave the substrate intact where it already has local grain and
    lettering. Build the last paint and wear layers before the BSDF."""
    def __init__(self,mat,key,part,sign,atlas):
        self.nt=mat.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.key=key
        self.part=part
        self.sign=sign
        self.atlas=atlas
        self.columns={}
        self.start=min(n.location.y for n in self.nt.nodes)-520
        if key=='CORE_Salvaged lacquer':
            _blank(self.nt,self.bs)
            skin=self.bs.inputs['Base Color']
            normal=self.bs.inputs['Normal']
            if skin.is_linked and normal.is_linked:
                colour=skin.links[0].from_socket
                red,green,_=self.node('SeparateXYZ',5,colour).outputs
                pigment=self.ramp(self.math('SUBTRACT',red,green,4),.028,.142,3)
                # Powdered red oxide collects over the surviving enamel.
                dust=self.mix(1.,colour,(1.145,1.296,.912,1.),3,'MULTIPLY')
                self.dust(self.mul(pigment,.424,2),dust,normal.links[0].from_socket)
            return
        self.pos=self.node('TexCoord',14).outputs['Object']
        if part=='Boot':
            self.pos=self.attr('rest_position','Vector')
        self.x,self.y,self.z=self.node('SeparateXYZ',13,self.pos).outputs
        self.edge=self.attr(_EDGE[key.split('_')[0]])
        if key in _STEEL or key in _PLATING:
            self.metal()
        elif part=='Boot':
            self.boot()
        else:
            self.enamel()

    def node(self,typ,col,*values):
        a=self.nt.nodes.new('ShaderNode'+typ)
        x,y=self.bs.location
        a.location=x-215*col,self.columns.get(col,self.start)
        self.columns[col]=a.location.y-(480 if typ in ('TexImage','TexNoise') else 246)
        for socket,val in zip(a.inputs,values):
            self.plug(socket,val)
        return a

    def plug(self,socket,val):
        if isinstance(val,bpy.types.NodeSocket):
            self.nt.links.new(val,socket)
        else:
            for l in list(socket.links):
                self.nt.links.remove(l)
            socket.default_value=val

    def attr(self,key,out='Fac'):
        a=self.node('Attribute',14)
        a.attribute_name=key
        return a.outputs[out]

    def math(self,op,x,y,col):
        n=self.node('Math',col,x,y)
        n.operation=op
        return n.outputs[0]

    def ma(self,x,y,b,col,clip=False):
        n=self.node('Math',col,x,y,b)
        n.operation='MULTIPLY_ADD'
        n.use_clamp=clip
        return n.outputs[0]

    def ramp(self,x,lo,hi,col):
        return self.ma(x,1/(hi-lo),-lo/(hi-lo),col,True)

    def mul(self,x,y,col):
        return self.math('MULTIPLY',x,y,col)

    def mix(self,f,a,b,col=4,mode='MIX'):
        n=self.node('MixRGB',col,f,a,b)
        n.blend_type=mode
        return n.outputs[0]

    def noise(self,scale,detail,col=11):
        n=self.node('TexNoise',col,self.pos)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.672
        return n.outputs[0]

    def relief(self,height,dist,strength,normal=None):
        n=self.node('Bump',1)
        n.inputs['Distance'].default_value=dist
        n.inputs['Strength'].default_value=strength
        self.plug(n.inputs['Height'],height)
        if normal is not None:
            self.plug(n.inputs['Normal'],normal)
        return n.outputs[0]

    def output(self,color,metal,rough,normal,coat=.0,spec=.34):
        for socket,val in [('Base Color',color),('Metallic',metal),('Roughness',rough),
                           ('Normal',normal),('Coat Weight',coat),('Coat Roughness',.461),
                           ('Specular IOR Level',spec)]:
            self.plug(self.bs.inputs[socket],val)

    def dust(self, coverage,colour,normal):
        """Powder left on the broad faces of the enamel scatters the
        grazing return. Let the underlying paint show through at the edges."""
        target=[link.to_socket for link in self.bs.outputs[0].links]
        chalk=self.node('BsdfDiffuse',0,colour,.58,normal)
        mix=self.node('MixShader',-1,coverage,self.bs.outputs[0],chalk.outputs[0])
        for socket in target:
            self.nt.links.new(mix.outputs[0],socket)

    def tex(self):
        im,(u,v,w,h)=self.atlas
        x,y=self.y,self.z
        if self.part=='Shoulder':
            # Follow the fold from the front (x=109) onto the return.
            out=self.mul(self.y,self.sign,12)
            turn=self.ramp(out,.101,.116,11)
            x=self.ma(turn,self.ma(self.x,-1,.109,11),out,10)
        if self.part=='Cuff':
            theta=self.math('ARCTAN2',self.mul(self.y,self.sign,12),
                            self.ma(self.x,1,.007,12),11)
            x=self.mul(theta,.084,10)
        if self.part=='Bearing':
            x=self.x
            y=self.mul(self.math('ARCTAN2',self.y,self.z,11),.0807,10)
        uv=self.node('CombineXYZ',8,self.ma(x,1000/w,-u/w,9),self.ma(y,1000/h,-v/h,9))
        n=self.node('TexImage',7,uv.outputs[0])
        n.image=im
        n.extension='CLIP'
        coverage=n.outputs[1]
        if self.part=='Bearing':
            coverage=self.mul(coverage,self.ramp(self.z,-.081,-.069,8),6)
        if self.part=='Shoulder':
            # Keep the inside unpainted by the projection round the fold.
            front=self.ramp(self.x,.101,.1088,11)
            outside=self.ramp(out,.112,.122,11)
            coverage=self.mul(coverage,self.math('MAXIMUM',front,outside,9),6)
        return self.node('Gamma',6,n.outputs[0],2.18).outputs[0],coverage

    def metal(self):
        base,z,r=(_PLATING if self.key in _PLATING else _STEEL)[self.key]
        # A broad oxidised patch, isolated rust on its perimeter, and a
        # smooth silver land only on the crests. Keep hollows dark.
        layers=sorted((n.inputs['Scale'].default_value,n.name) for n in self.nt.nodes
                      if n.type=='TEX_NOISE' and not n.inputs['Scale'].is_linked)
        if len(layers)>=3:
            h,p,sand=[self.nt.nodes[layers[j][1]].outputs[0] for j in (0,1,-1)]
        else:
            h,p,sand=self.noise(16,5),self.noise(111,4),self.noise(936,2)
        mottled=self.ma(h,.79,self.ma(p,.49,self.ma(sand,.21,-.745,10),9),8)
        edge=self.ramp(self.edge,.18,.93,9)
        occluded=self.ma(edge,-.104,mottled,7)
        dirt=self.ramp(occluded,.002,.113,6)
        rust=self.mul(self.ramp(p,.604,.689,7),self.ramp(h,.48,.589,7),6)
        bright=self.mul(edge,self.ramp(p,.347,.596,8),7)
        c=self.mix(self.ramp(h,.31,.70,9),_rgb(base),_rgb('39372F'),8)
        c=self.mix(.54,c,_rgb(base),7)
        c=self.mix(dirt,c,_rgb('282623'),5)
        c=self.mix(rust,c,_rgb('774124'),4)
        c=self.mix(self.mul(bright,.58,4),c,_rgb('7B807D'),3)
        bs=self.bs.inputs
        if bs['Base Color'].is_linked:
            c=self.mix(.235,c,bs['Base Color'].links[0].from_socket,2)
        rough=self.ma(mottled,.37,r,7)
        rough=self.ma(dirt,.109,self.ma(bright,-.061,rough,6),5)
        metal=self.ma(dirt,-z*.60,z,6)
        lift=self.ma(p,.69,self.ma(sand,.73,self.mul(rust,-.47,5),4),3)
        if self.part=='Bearing':
            # The split shells of the ball run round the local X axis.
            # Grease collects inboard of the two joint lines. A wider
            # band on either side gets wiped back to bright metal.
            cap=self.ramp(self.z,-.08,-.06,10)
            axial=self.ma(self.x,1000.,1.88,10)
            a=self.math('ABSOLUTE',axial,0,9)
            dist=self.math('ABSOLUTE',self.ma(a,1.,-61.47,8),0,7)
            worn=self.ramp(self.ma(mottled,29.,dist,6),14.,2.,5)
            ring=self.ramp(self.ma(p,7.,dist,6),7.32,4.14,5)
            wipe=self.mul(cap,worn,4)
            grit=self.mul(cap,self.mul(ring,self.ramp(mottled,-.055,.058,4),3),2)
            c=self.mix(self.mul(wipe,.73,3),c,_rgb('989C98'),3)
            c=self.mix(grit,c,_rgb('352C23'),2)
            rough=self.ma(grit,.166,self.ma(wipe,-.087,rough,3),2)
            lift=self.ma(grit,.83,lift,3)
        if self.part=='Turret':
            # Scraped edges around the oil-black seal and bolt circle.
            ring=self.ramp(edge,.15,.84,6)
            ring=self.mul(ring,self.ramp(p,.361,.615,7),5)
            c=self.mix(.27,c,_rgb('827E71'),4)
            c=self.mix(ring,c,_rgb('A39D90'),3)
            # Wiping the spindle clears the thrust washer and leaves a
            # thin silver ring on the outer diameter of the bearing.
            pos=self.node('VectorMath',11,self.pos,(0.,0.,.119))
            pos.operation='DISTANCE'
            radius=self.ma(pos.outputs['Value'],1000.,0.,10)
            outer=self.ramp(self.math('ABSOLUTE',self.ma(radius,1.,-32.8,9),0,8),1.9,.45,7)
            wipe=self.mul(outer,self.ramp(self.x,-.011,-.004,8),6)
            if self.key=='RED_Dull zinc':
                wipe=self.ramp(self.x,-.008,-.004,6)
            wipe=self.mul(wipe,self.ramp(mottled,.207,.048,5),4)
            c=self.mix(self.mul(wipe,.76,3),c,_rgb('BEBBB1'),2)
            rough=self.ma(wipe,-.052,rough,3)
            metal=self.ma(wipe,-.08,metal,3)
        if self.key=='CORE_rubbed':
            # Abraded slide faces reflect the hot coil between patches
            # of carbon baked onto the wiping lip.
            stain=self.ramp(mottled,-.042,.061,6)
            c=self.mix(stain,c,_rgb('302622'),3)
            metal=self.ma(stain,-.34,.86,4)
            rough=self.ma(stain,.208,self.ma(p,.46,.024,6),4)
            lift=self.ma(stain,1.12,lift,3)
        if self.key in ('CORE_Wing','CORE_Shield','CORE_Return'):
            self.bs.inputs['Specular Tint'].default_value=(.94,.831,.392,1.)
            c=self.mix(.20,c,_rgb(base),4)
            worn=self.mul(edge,self.ramp(p,.375,.52,7),6)
            pocks=self.mul(worn,self.ramp(h,.521,.65,7),5)
            c=self.mix(worn,c,_rgb('B6AE9A'),4)
            c=self.mix(pocks,c,_rgb('433125'),3)
            rough=self.ma(worn,-.121,rough,3)
            if self.key=='CORE_Return':
                oxide=self.ramp(mottled,.015,.069,5)
                c=self.mix(oxide,c,_rgb('4D3D2E'),3)
                nick=self.ramp(self.ma(sand,.42,self.ma(p,.8,-.61,6),5),.073,.14,4)
                c=self.mix(nick,c,_rgb('A6A69C'),3)
                lift=self.ma(nick,-.73,self.ma(oxide,-.56,lift,4),2)
            if self.key=='CORE_Wing':
                pocks=self.ramp(self.ma(sand,.18,mottled,6),.166,.23,5)
                c=self.mix(pocks,c,_rgb('372A1F'),3)
                lift=self.ma(pocks,-.46,lift,3)
        if self.key in ('CORE_Shield','CORE_Return','CORE_Swage'):
            # A broad rubbed sweep on the racket side of the guard.
            # The back and the pocket under the shelf retain the oxide.
            face=self.ramp(self.x,-.253,-.244,9)
            sweep=self.ma(h,.039,self.y,8)
            sweep=self.ma(p,.025,sweep,7)
            sweep=self.ramp(sweep,-.025,-.084,6)
            buff=self.ramp(self.z,.297,.354,7)
            buff=self.mul(self.mul(sweep,buff,6),face,5)
            skips=self.ramp(mottled,.128,.018,5)
            worn=self.mul(buff,self.ma(skips,.49,.51,4),3)
            c=self.mix(worn,c,_rgb('CDC8B3'),2)
            metal=self.ma(worn,-.104,metal,3)
            rough=self.ma(worn,-.028,rough,3)
        if self.key=='CORE_Swage':
            # Thin clean streaks where the edge of the fold stands proud.
            wipe=self.ramp(mottled,-.027,.045,6)
            c=self.mix(wipe,c,_rgb('ACAAA3'),3)
            rough=self.ma(wipe,-.088,rough,3)
        if self.atlas:
            stain,a=self.tex()
            c=self.mix(a,c,stain,2)
            rough=self.ma(a,.105,rough,3)
            lift=self.ma(a,.42,lift,2)
        normal=bs['Normal']
        old=normal.links[0].from_socket if normal.is_linked else None
        spec=.194 if self.key in ('CORE_Wing','CORE_Shield') else .315
        self.output(c,metal,rough,self.relief(lift,.000297,.66,old),spec=spec)

    def boot(self):
        # The former alternated the material along the rubber folds.
        # The grain stays on the moulding, including when crushed flat.
        n=self.noise(77,4)
        grain=self.noise(667,2)
        valley=self.key=='ARMS_black'
        base='36332D' if valley else '4D493F'
        dust=self.ramp(n,.414,.67,6)
        c=self.mix(dust,_rgb(base),_rgb('534E45' if valley else '776E5D'))
        self.output(c,0.,self.ma(n,.52,.41,3),self.relief(grain,.00018,.49))

    def enamel(self):
        key=self.key
        part=self.part
        base=self.bs.inputs['Base Color']
        c=base.links[0].from_socket if base.is_linked else tuple(base.default_value)
        normal=self.bs.inputs['Normal']
        old=normal.links[0].from_socket if normal.is_linked else None
        # Reuse the native variation when available, especially on the
        # intricately printed stampings. Keep the final sheen independent
        # of any prior coat adjustments.
        layers=sorted((n.inputs['Scale'].default_value,n.name) for n in self.nt.nodes
                      if n.type=='TEX_NOISE' and not n.inputs['Scale'].is_linked)
        if len(layers)>=3:
            h,p,g=[self.nt.nodes[layers[j][1]].outputs[0] for j in (0,1,-1)]
        else:
            h,p,g=self.noise(17,5),self.noise(142,4),self.noise(985,2)
        if key in _RED:
            # Tint only the red pigment. Preserve cream stencils on the
            # same pressing and retain the original oxide undercolours.
            rr,gg,bb=self.node('SeparateXYZ',12,c).outputs if not isinstance(c,tuple) else self.node('SeparateXYZ',12,c[:3]).outputs
            red=self.ramp(self.math('SUBTRACT',rr,gg,11),.018,.14,10)
            paint=(.717,1.075,1.162,1.) if part in ('Shoulder','Cuff') else (.769,1.08,.995,1.)
            c=self.mix(red,c,paint,9,'MULTIPLY')
            c=self.mix(self.mul(red,self.ma(h,.305,-.067,10,True),9),c,_rgb('80786A'),8)
        rag=self.ma(h,.81,self.ma(p,.71,self.ma(g,.36,-.94,11),10),9)
        medium=self.ma(p,1.08,self.ma(h,.38,-.73,10),9)
        edge=self.edge
        if key=='RED_Folded ivory':
            edge=self.ma(self.attr('RED_Heat'),.85,edge,9,True)
        nib=self.ma(edge,.221,medium,8)
        chips=self.mul(self.ramp(nib,.153,.24,7),self.ramp(edge,.27,.65,7),6)
        rough=self.ma(rag,.452,.557,7)
        metal=.114
        height=self.ma(g,.36,self.mul(chips,-.81,6),5)
        strength=.49
        depth=.00032
        if key=='RED_Folded ivory':
            # The folded tips have had the most knocks, by the eyelet
            # and down the leading return of the ear.
            tip=self.ramp(self.x,-.053,-.103,10)
            notch=self.ma(tip,.074,nib,8)
            chips=self.ramp(notch,.079,.144,7)
        if part=='Bail':
            # Bare spots on the outside of the two curved lifting handles.
            turn=self.ramp(self.math('ABSOLUTE',self.z,0,10),.041,.063,9)
            rub=self.ma(turn,.071,self.ma(g,.44,self.ma(p,1.13,-.782,10),9),8)
            chips=self.ramp(rub,.046,.108,7)
            polish=self.ramp(rub,.13,.19,6)
            height=self.ma(chips,-.69,height,4)
        if part=='Knuckles':
            chips=self.mul(self.ramp(edge,.17,.66,7),self.ramp(nib,.082,.143,7),6)
            height=self.ma(chips,-.6,height,4)
        if part not in ('Brow','Shoulder','Cuff') and key not in ('RED_Service vermilion','RED_Lower pressing'):
            level=.139
            weight=.67
            if part in ('Lower','Thigh','Sump','Pack','Pelvis'):
                level=.069
                weight=.84
            if part=='Pack':
                q=self.node('VectorMath',11,self.pos,(-.095,.106,.127))
                q.operation='DISTANCE'
                close=self.ramp(q.outputs['Value'],.17,.048,10)
                rag=self.ma(close,.168,rag,8)
            if part in ('Head','Ear'):
                rag=self.ma(self.attr('RED_Dirt'),.084,rag,8)
            stain=self.ramp(rag,level-.058,level+.063,7)
            c=self.mix(self.mul(stain,weight,6),c,_rgb('3B2B21'),5)
            rough=self.ma(stain,.084,rough,5)
            if part in ('Thigh','Lower','Sump','Pelvis','Pack'):
                primer=self.ramp(rag,-.139,-.24,7)
                c=self.mix(primer,c,_rgb('BCA785'),4)
                height=self.ma(primer,-.65,height,4)
            if part in ('Lower','Sump','Boot casting','Knee'):
                if part=='Lower':
                    rag=self.ma(self.z,-.39,rag,8)
                limit={'Knee':.113,'Lower':.127,'Boot casting':.011,'Sump':.116}[part]
                mud=self.ramp(rag,limit-.058,limit+.05,7)
                c=self.mix(mud,c,self.mix(g,_rgb('5B4938'),_rgb('A18D74'),6),4)
                rough=self.ma(mud,.21,rough,4)
                height=self.ma(mud,.48,height,3)
        c=self.mix(chips,c,_rgb('32271F'),3)
        if key=='CORE_Red hem':
            # The bent edge is heavily rubbed but the red of the cheek
            # still shows around the screw on the nose.
            rub=self.ma(edge,.127,self.ma(p,.72,self.ma(g,.5,-.556,9),8),7)
            c=self.mix(self.ramp(rub,.043,.10,6),c,_rgb('3C3024'),3)
            c=self.mix(self.ramp(rub,.116,.171,6),c,_rgb('959488'),2)
            metal=self.ma(self.ramp(rub,.113,.165,6),.51,metal,4)
        if part=='Bail':
            c=self.mix(polish,c,_rgb('9A8C77'),2)
            metal=self.ma(polish,.53,metal,3)
        if self.atlas:
            stain,a=self.tex()
            if part=='Brow':
                crust=a
                a=self.ramp(crust,.0,.495,4)
            light=self.node('SeparateXYZ',5,stain).outputs[1]
            if key=='ARMS_transfer':
                # The middle is smoked through. The battlements and plinth
                # above and below the impact retain the cream impression.
                top=self.ramp(self.z,-.028,-.012,5)
                base=self.ramp(self.z,-.036,-.061,5)
                outer=self.math('MAXIMUM',top,base,5)
                read=self.ma(outer,-.214,.309,4)
                a=self.mul(a,self.math('MAXIMUM',read,self.ramp(light,.54,.82,5),4),3)
                c=self.mix(self.ma(outer,.15,.263,4),c,_rgb('D8C5A1'),3)
            c=self.mix(a,c,stain,2)
            # Flaking primer sits lower than the clear coat. Dry mud
            # instead builds up a broken, raised crust on the brow.
            if part=='Brow':
                relief=self.ma(crust,1.59,self.ma(g,.25,-.558,5),4)
                depth=.00132
                strength=.76
                rough=self.ma(a,.26,rough,4)
            else:
                relief=self.ma(light,-1.67,self.ma(g,.95,-.31,5),4)
                rough=self.ma(a,self.ma(light,-.34,.179,4),rough,3)
            height=self.ma(a,relief,height,2)
            metal=self.ma(a,-.074,.108,3)
            if key in _RED and part in ('Shoulder','Cuff'):
                rough=self.ma(rough,.953,.053,2)
                metal=self.ma(a,-.032,.062,3)
                self.bs.inputs['Specular Tint'].default_value=(1.,.912,.241,1.)
                self.bs.inputs['Coat Tint'].default_value=(1.,.947,.507,1.)
                self.output(c,metal,rough,self.relief(height,depth,strength,old),.016,.162)
                return
        if part=='Head' and key in ('RED_Rolled cheeks','RED_Cooling cover','RED_Cheek stripe'):
            # Soot is held against the lower rolled seam and the ends
            # of the stamping. Hot, high spots wear through to steel.
            if key=='RED_Rolled cheeks':
                ash=self.ma(self.attr('RED_Dirt'),.69,rag,6)
                strike=self.ma(self.attr('RED_Heat'),.79,nib,6)
                c=self.mix(self.ramp(ash,.205,.52,5),c,_rgb('38251C'),4)
                c=self.mix(self.ramp(strike,.45,.81,5),c,_rgb('665342'),3)
                c=self.mix(self.ramp(strike,.82,1.11,5),c,_rgb('918675'),2)
            self.bs.inputs['Specular Tint'].default_value=(1.,.86,.233,1.)
            self.bs.inputs['Coat Tint'].default_value=(1.,.961,.604,1.)
            c=self.mix(red,c,(1.09,1.,.681,1.),2,'MULTIPLY')
            normal=self.relief(height,depth,strength,old)
            self.output(c,.053,self.ma(rough,.79,.144,4),normal,.009,.132)
            bare=self.ma(edge,-.46,self.ma(h,.47,.42,6),5,True)
            self.dust(self.mul(red,bare,3),c,normal)
            return
        if key in _RED:
            self.bs.inputs['Specular Tint'].default_value=(1.,.856,.431,1.)
            self.bs.inputs['Coat Tint'].default_value=(1.,.978,.868,1.)
        self.output(c,metal,rough,self.relief(height,depth,strength,old),.026,.255)


def _housing(chest, stock):
    """A single open-fronted sheet assembly. Recess the rear fold for the
    sweep of the jaw, and land two mounting tabs in the gap ahead of the pack."""
    from region_core_parts import Part, X,Y,Z,round2
    name='CORE_Neck shield'
    p=Part('Neck shield',chest)
    def press(edge,profile,mat,radius):
        # A continuous rolled section. Drop the two outer corners for
        # visibility when looking back over the shoulder. Only the upper
        # part of the wall bends. The shelf and its mounts remain square.
        path=round2(profile,radius)
        last=None
        for y,drop in ((-edge,26),(-151,24.5),(-99,12),(-78,4),(-55,0),
                       (55,0),(78,4),(99,12),(151,24.5),(edge,26)):
            pts=[(x,y,z-drop*min(1.,max(0.,(z-341.)/67.))) for x,z in path]
            ring=p.verts(pts,.23 if mat=='Shield' else .75 if mat=='Return' else .42)
            if last is None:
                p.face(ring[::-1],mat)
            else:
                p.bridge(last,ring,mat,mat!='Return')
            last=ring
        p.face(ring,mat)
    # Continuous bend from the foot of the shelf to the backward hem.
    section=[(-172,261),(-172,264),(-246,333),(-246,367),
             (-257,376),(-256,413),(-244,413),(-245,381),(-234,372),(-234,338),
             (-163,267),(-163,261)]
    press(184,section,'Shield',1.18)
    # Rolled lip, and the much smaller fold halfway up the pressing.
    rolled=[(-262,409),(-262,416),(-260,420),(-246,420),
            (-243,417),(-243,409),(-245,408),(-259,408)]
    press(187,rolled,'Return',1.16)
    press(182,[(-259,405),(-259,409),(-243.9,409),(-244,405)],'dark',.88)
    press(182,[(-236,367),(-236,373),(-232,372),(-230,370),(-231,367)],'Swage',.91)
    for s in (-1,1):
        # End returns taper towards the tube banks. The feet are narrower
        # than the sheet, for clearance over the shoulder of the casting.
        end=[(-246,334),(-255,367),(-255,386),(-247,394),(-235,394),(-165,355),
             (-165,270),(-181,275),(-224,312)]
        p.plate((0,s*186,0),-Y,end,8,'Wing',1.44,2)
        # Folded seam and flush rivets on the exposed return.
        p.plate((0,s*190,0),-Y,[(-246,336),(-254,372),(-254,383),
                  (-247,387),(-247,371),(-238,340)],2.2,'iron',.62,2.3)
        # Turned front return of the end wall and a shallow die mark.
        p.plate((0,s*190,0),-Y,[(-175,282),(-178,356),(-169,351),
                (-169,279)],1.92,'iron',.67,2.47)
        p.plate((0,s*190,0),-Y,[(-222,330),(-225,367),(-218,371),
                (-207,360),(-205,321),(-211,315)],3.65,'Wing',1.56,5.3)
        for x,z in ((-243,348),(-250,377),(-173,341)):
            p.cyl((x,s*191.2,z),s*Y,3.5,1.95,'zn',.68,12)
        p.box((-167.4,s*94,230.4),(10,57,68.2),'Shield',1.55,axis=X,c=4)
        p.box((-167.7,s*94,201),(13,60,10.2),'iron',1.18,c=3)
        # Narrow rolled red edge on each of the two projecting cheeks.
        side=[(-169,260),(-166,308),(-145,316),(-30,316),
              (-3,294),(-3,268),(-14,260)]
        p.plate((0,s*119,0),-Y,side,10,'Wing',1.7,2.1)
        rail=[(-166,308),(-145,317),(-30,317),(-2,294),(-2,266),
              (-8,266),(-8,290),(-32,312),(-147,312),(-165,303)]
        # Square folds, so bevels on the concave rolled strip cannot
        # cross over at its narrow ends.
        p.plate((0,s*119,0),-Y,rail,12,'Red hem',1.03)
        p.plate((0,s*124,0),-Y,[(-49,288),(-26,291),(-17,282),
                (-18,275),(-45,275)],1.48,'iron',.61,2.4)
        p.cyl((-28,s*125,282.2),s*Y,3.35,1.56,'zn',.4,14)
        p.screw((-2,s*119,279),X,3.4,'zn',True)
        # A shallow pressed stay above the shelf. It is furthest forward
        # at the ends of the wall, clear of the swept centre of the head.
        p.box((-204,s*179.4,336.2),(10,10,83),'Red hem',2.06,c=1.5,r=.9)
        p.box((-204,s*179.4,371),(12,12,10),'iron',1.06,c=1.4)
        p.screw((-198,s*179.4,371),X,2.85,'zn')
        p.box((-241.4,s*133,378),(8.2,13.7,19),'Wing',3.15,axis=X,c=5.7,r=2.48,side='Swage')
        p.box((-230.25,s*133,349),(8.6,13.7,26),'Wing',3.32,axis=X,c=5.7,r=2.48,side='Swage')
    for y,z in _STUDS:
        x=-244.6 if z>368 else -234
        p.cyl((x+.13,y,z),X,8.3,1.15,'Swage',.39,24)
        p.screw((x+.81,y,z),X,4.6,'Swage',True)
        bx=-256.7 if z>368 else -246
        p.cyl((bx-.18,y,z),-X,6.7,1.44,'iron',.46,20)
        p.cyl((bx-1.75,y,z),-X,4.36,2.27,'zn',.79,12)

    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(.001*v for v in pt) for pt in p.v],[],p.f)
    for code in p.slots:
        mesh.materials.append(stock[code])
    mesh.polygons.foreach_set('material_index',p.m)
    mesh.polygons.foreach_set('use_smooth',p.sm)
    mesh.attributes.new('CORE_rub','FLOAT','POINT').data.foreach_set('value',p.w)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    owner=bpy.data.collections.get('CORE') or chest.users_collection[0]
    owner.objects.link(ob)
    ob.parent=chest
    ob[_MARK]=True


def _base(name):
    return re.sub(r'\.\d{3,}$','',name)


def _part(name,key):
    if name.startswith('ARMS_Drive_') and key=='ARMS_steel':
        return 'Bearing'
    if name.startswith('RED_Turret_') and key in ('RED_Parkerised','RED_Cast steel','RED_Dull zinc'):
        return 'Turret'
    if name.startswith('ARMS_Pauldron_') and key in ('ARMS_red','ARMS_ox','ARMS_transfer'):
        return 'Shoulder'
    if name.startswith('ARMS_Gauntlet_') and key in _RED:
        return 'Cuff'
    if name.startswith('ARMS_Grab_') and key=='ARMS_ox':
        return 'Bail'
    if name.startswith(('ARMS_Fist_Finger','ARMS_Fist_Thumb','ARMS_Claw_Finger',
                        'ARMS_Claw_Thumb')) and (key in _RED or key=='ARMS_ivory'):
        return 'Knuckles'
    if key=='RED_Kiln ivory':
        return 'Brow'
    if key=='RED_Folded ivory':
        return 'Ear'
    if name.startswith('ARMS_Bellows_'):
        return 'Boot'
    if key in _RED:
        for prefix,part in [('RED_Face_Housing','Head'),('CORE_Chest_Sump','Sump'),
                            ('CORE_Thigh_','Thigh'),('CORE_Shin_','Lower'),('CORE_Knee_','Knee'),
                            ('CORE_Pelvis_','Pelvis'),('CORE_Pack_','Pack'),
                            ('CORE_Boot_Casting_','Boot casting')]:
            if name.startswith(prefix):
                return part
    return ''


def apply():
    """Apply once per built machine. Only assign to the named exterior parts."""
    objects=[o for o in bpy.data.objects if o.name.startswith(('RED_','CORE_','ARMS_'))
             and o.type=='MESH' and not o.get(_MARK)]
    cache={}
    atlas={}

    def finish(source,key,part='',sign=0):
        token=(source,key,part,sign)
        if token in cache:
            return cache[token]
        # Slot-local copies spare the heat exchanger, soles and contact pads
        # even where one of their metal stocks is also used on the exterior.
        if source:
            m=source.copy()
            m.name=key+' • '+(part or 'patina')+(' R' if sign<0 else ' L' if sign>0 else '')
        else:
            m=bpy.data.materials.new(key)
            m.use_nodes=True
            bs=m.node_tree.nodes.get('Principled BSDF')
            c='A02A24' if key=='CORE_Red hem' else _STEEL[key][0]
            m.diffuse_color=bs.inputs['Base Color'].default_value=_rgb(c)
        if part in ('Shoulder','Cuff','Bearing','Brow','Guard'):
            if (part,sign) not in atlas:
                atlas[part,sign]={'Shoulder':lambda:_shoulder(sign),'Cuff':lambda:_forearm(sign),
                                  'Bearing':_bearing,'Brow':_brow,'Guard':_guard_stains}[part]()
        _Finish(m,key,part,sign,atlas.get((part,sign)))
        m[_MARK]=True
        cache[token]=m
        return m

    for o in objects:
        name=_base(o.name)
        if name.startswith(('CORE_Boot_Tread','ARMS_Fist_Pads','ARMS_Fist_ThumbLiner',
                            'ARMS_Fist_Return','CORE_Chest_Exchanger','CORE_Chest_Rotor',
                            'RED_Face_Grilles','RED_Face_Shutter')):
            continue
        folding=name.startswith('ARMS_Bellows_')
        if o.data.shape_keys and not folding:
            continue
        if name=='CORE_Chest_Leaf_L':
            _upper_lip(o)
        treated=False
        for slot in o.material_slots:
            src=slot.material
            if not src or src.get(_MARK) or not src.use_nodes:
                continue
            key=_base(src.name)
            if key=='RED_Dull zinc' and name!='RED_Turret_Yaw':
                continue
            if key in _STEEL and name.startswith(('CORE_Chest_','ARMS_Fist_','ARMS_Claw_', 'RED_Face_Brow')):
                continue
            if not src.node_tree.nodes.get('Principled BSDF'):
                continue
            if not (key in _RED or key in _IVORY or key in _STEEL
                    or (key in _PLATING and name.startswith('CORE_Chest_Leaf_'))
                    or key=='CORE_Salvaged lacquer'
                    or (key=='ARMS_transfer' and name.startswith('ARMS_Pauldron_'))
                    or (folding and key in ('ARMS_grip','ARMS_black'))):
                continue
            part=_part(name,key)
            side=(-1 if name.endswith('_R') else 1) if part in ('Shoulder','Cuff') else 0
            slot.material=finish(src,key,part,side)
            treated=True
        if treated:
            if folding:
                o.add_rest_position_attribute=True
            o[_MARK]=True

    for chest in [o for o in bpy.data.objects if _base(o.name)=='RIG_RED_CHEST']:
        if any(c.get(_MARK) and c.name.startswith('CORE_Neck shield') for c in chest.children):
            continue
        stock={}
        for code in ('oil','dark','iron','zn'):
            key='CORE_'+code
            stock[code]=(bpy.data.materials.get(key) or
                         next((m for m in bpy.data.materials if _base(m.name)==key),None))
        if not all(stock.values()):
            continue
        for code in ['iron','zn','dark']:
            if stock[code].use_nodes and stock[code].node_tree.nodes.get('Principled BSDF'):
                stock[code]=finish(stock[code],'CORE_'+code)
        for code in ['Shield','Return','Red hem','Wing','Swage']:
            stock[code]=finish(None,'CORE_'+code,'Guard' if code=='Shield' else '')
        _housing(chest,stock)
