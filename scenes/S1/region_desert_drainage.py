"""Episodic runoff on a dry, jointed shelf.

Integrate inertial streamlines down the local grade. Successive showers
follow the first rills. The only product is terrain vertex data. Coordinates
passed to rain() here are in grid cells, heights and cut depths in metres.
No simulation, cache, handler or grid is retained.
"""
import numpy as np

SEED=258312
RAINS=2
DROPS=14637
STEPS=109

def clamp(a):
    return np.clip(a,0.,1.)

def soften(img,passes=1):
    a=img.copy()
    for _ in range(passes):
        a[1:-1,:]=.25*(a[:-2,:]+a[2:,:])+.5*a[1:-1,:]
        a[:,1:-1]=.25*(a[:,:-2]+a[:,2:])+.5*a[:,1:-1]
    return a

def sample(a,x,y):
    i=x.astype(np.int32)
    j=y.astype(np.int32)
    dx,dy=x-i,y-j
    return ((a[j,i]*(1.-dx)+a[j,i+1]*dx)*(1.-dy)
           +(a[j+1,i]*(1.-dx)+a[j+1,i+1]*dx)*dy)

def rain(H,key,cut):
    """Trace a pulse of sheet wash over the height field, with one later
    generation of preferential flow over the scarred surface."""
    rng=np.random.default_rng(SEED+key)
    ny,nx=H.shape
    channel=np.zeros_like(H)
    for pulse in range(RAINS):
        x=rng.uniform(2,nx-3,DROPS)
        y=rng.uniform(2,ny-3,DROPS)
        vx,vy=np.zeros_like(x),np.zeros_like(y)
        gy,gx=np.gradient(soften(H-channel*cut,2))
        total=np.zeros(H.size)
        for j in range(STEPS):
            u=-sample(gx,x,y)
            v=-sample(gy,x,y)
            speed=np.sqrt(u*u+v*v+1e-10)
            vx=vx*.67+u/speed*.33
            vy=vy*.67+v/speed*.33
            m=np.sqrt(vx*vx+vy*vy+1e-10)
            # Once pooled or past the bank, the parcel does no more work.
            move=(m>.14)&(x>2)&(x<nx-3)&(y>2)&(y<ny-3)
            w=.942/m[move]
            vx=vx[move]*w
            vy=vy[move]*w
            x=x[move]+vx
            y=y[move]+vy
            k=x.astype('i')+nx*y.astype('i')
            np.add.at(total,k,1.)
        density=soften(total.reshape(H.shape),2)
        channel+=np.log1p(density*(H.size/(STEPS*DROPS)))**1.27*.35
    return channel

def erode(x,y,z,seed,spacing,box,cut,relief):
    """Resample for slope only, then return the flow, scour and fan solution
    at the original irregular stations. A separate scale for near and far."""
    left,low,right,high=box
    nx,ny=round((right-left)/spacing)+1,round((high-low)/spacing)+1
    X=(x-left)/spacing
    Y=(y-low)/spacing
    f=(X>0)&(X<nx-1)&(Y>0)&(Y<ny-1)
    X,Y=X[f],Y[f]
    i,j=X.astype(int),Y.astype(int)
    u,v=X-i,Y-j
    den=np.zeros(nx*ny)
    h=den.copy()
    for dy,cy in ((0,1-v),(1,v)):
        for dx,cx in ((0,1-u),(1,u)):
            k=(j+dy)*nx+i+dx
            den+=np.bincount(k,cx*cy,minlength=den.size)
            h+=np.bincount(k,cx*cy*z[f],minlength=h.size)
    # Interpolate the sparse survey stations by normalized convolution.
    H=h.reshape(ny,nx)
    W=den.reshape(ny,nx)
    for _ in range(5):
        H,W=soften(H),soften(W)
        H[0,:],H[-1,:]=H[1,:],H[-2,:]
        W[0,:],W[-1,:]=W[1,:],W[-2,:]
        H[:,0],H[:,-1]=H[:,1],H[:,-2]
        W[:,0],W[:,-1]=W[:,1],W[:,-2]
    H/=np.maximum(W,1.e-10)
    for j in range(20):
        missing=W<1.e-4
        H[missing]=soften(H)[missing]
    yy,xx=np.mgrid[:ny,:nx]
    # Weak regional fall towards the flood superposed only for the
    # streamline solve. This gives a drainage direction to the hard flats.
    H+=relief*(.22*yy-xx)
    channels=rain(H,seed,cut)
    mass=soften(channels,15)
    if seed==2:
        # A cut shifts sideways with each spate. Widen its banks in softer
        # sediment and deflect it around the more resistant lenses of stone.
        from region_desert_ground import field, s
        xf,yf=x[f],y[f]
        X=np.clip(X+.77*field(xf,yf,4.4,19),0.,nx-1.001)
        Y=np.clip(Y+1.65*field(xf,yf,6.8,11)+.44*field(xf,yf,2.63,78),0.,ny-1.001)
        sand=s(field(xx*spacing,yy*spacing,14.,48)+.45)
        channels=.48*channels+.52*soften(channels,4)
        channels+=(soften(channels,12)-channels)*sand*.91
    threads=sample(channels,X,Y)
    fan=sample(mass,X,Y)
    active=clamp((sample(W,X,Y)-.045)*11)
    fade=clamp(np.minimum.reduce([X,Y,nx-1-X,ny-1-Y])*.026)
    trace=np.zeros_like(x)
    volume=np.zeros_like(x)
    trace[f]=np.maximum(0.,threads-.46*fan-.12)*fade*active
    volume[f]=np.maximum(0.,fan-.25)*fade*active
    return trace,volume
