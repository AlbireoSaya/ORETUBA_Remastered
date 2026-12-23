"""Primary NAR16 registration. Coordinates in the original chart's normal."""
from measure import *
def first(s):
    assert s.slot==683
    x=np.arange(65,dtype=float)
    out=np.zeros((4,65,4))
    d=s.i==1
    if d:
        old=np.interp(x,[0,13,17,20,25,29,33,38,42,45,48,52,64],
                        [-6,-9.34,-12.,-13.45,-14.89,-15.31,-15.54,-15.30,-14.78,-14.05,-13.18,-11.59,-5.2])
        alpha=np.clip(np.minimum(x-13,51-x),0.,1.)
        warm=np.interp(x,[0,25,29,32,48,64],[1.,1.,.65,.2,0.,0.])
        top=np.array([1.,.955,.864])-warm[:,None]*np.array([.0,.18,.18])
        bot=np.array([.992,.917,.837])-warm[:,None]*np.array([.0,.145,.155])
        color=np.array([.131,.244,.224])
    else:
        old=-20.54+.0127*(x-34.)**2
        alpha=np.clip(np.minimum(x-12,50-x),0.,1.)
        top=np.tile([.999,.787,.704],(65,1))
        bot=np.tile([.994,.846,.754],(65,1))
        color=np.array([.121,.216,.186])
    out[0,:,0]=old
    out[0,:,1]=1.78
    out[0,:,2]=alpha
    out[0,:,3]=1.08
    out[1,:,:3]=top
    out[1,:,3]=s.weight*(1.205+.128*np.sin(x*np.pi/64.)**2)
    out[2,:,:3]=bot
    out[2,:,3]=.81
    out[3,:,:3]=color
    out[3,:,3]=np.clip((np.minimum(x-7,57-x))/8.,0,1)
    return out
