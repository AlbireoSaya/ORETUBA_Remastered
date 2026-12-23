"""Continue strand colours through a narrow stationary stroke.

Pick a transport direction per segment by matching two banks of the same
texture. The shader samples at the actual subpixel position of the strand,
not at the lower resolution of the 65-column displacement chart.
"""
from traces import *
from fit import fit,MASKED,WEAK

def channel(r,support):
    s=r.s
    x=s.X
    w=s.weight
    px=s.px
    j=np.arange(65)
    a=r.valid.copy()
    ratio=(r.lower-r.raw)/w
    a*=unit((ratio+.075)/.23)*unit((1.91-ratio)/.30)
    a*=unit(np.minimum(j-2.,62.-j)/2.)
    # Continue the arc behind narrow crossing strands, independent of
    # whether they are translucent or opaque at their leading edge.
    good=np.flatnonzero(a>.19)
    if len(good)<4:return None
    raw=np.interp(j,good,r.raw[good])
    predicted=blur(raw,1.43)
    raw=raw*.65+predicted*.35
    err=abs(r.raw-predicted)
    blend=unit((.60*w-err)/(.338*w))*unit(blur(a,2.1)*2.45)
    y=raw+blend*(r.raw-raw)*.71
    y=blur(y,.615)
    # Regularisation is soft at the ends so the last few columns can
    # keep the angle of the original brush.
    residual=unit((.67*w-abs(r.raw-y))/(.405*w))
    coverage=unit(blur(a,2.1)*4.17)*residual
    coverage=np.maximum(coverage,unit(blur(a,3.7)*3.05)*.94)
    coverage*=unit((j-good[0]+1.65)/1.37)*unit((good[-1]+1.62-j)/1.35)
    # The actual geometric support remains a thin swept strip even in a
    # face close-up. Both sides can fall on the same lock only in a narrow arc.
    width=max(.259*w,2.46*px)
    if s.slot in (652,653,654,656,658):
        width=max(.312*w,3.10*px)
    if s.slot in (485,486):
        # The spectacles span skin and a large reflective rim.
        coverage*=unit((j-12.)/4.)*unit((51.-j)/5.)
        coverage*=unit((ratio-.23)/.4)
    if (s.slot,s.i) in WEAK:
        coverage*=unit(a*1.6)
    if s.slot in (949,950,951):
        coverage*=unit(blur(a,1.48)*2.23)
    if s.slot in (491,492):
        width=max(.29*w,2.91*px)
    # A little more of the warm companion stroke on the outer half.
    if s.slot in (467,1090,176,999):width*=1.12
    if s.slot==683:
        y=support[0,:,0].copy()
        coverage=support[0,:,2].copy()
        width=2.17 if s.i==1 else 1.90
    slope=np.gradient(y,x)
    # k is tangent displacement per unit distance along the eye normal.
    # Sample the two sides after compensating for the angle of the fold.
    k=np.linspace(-1.75,1.75,21)[:,None]
    stretch=1.-slope[None,:]*k
    step=width/np.maximum(stretch,.45)
    tx=x[None,:]
    cy=y[None,:]
    def at(d):
        return s.rgb(tx+k*step*d,cy+step*d,0)
    lo=at(1.02);hi=at(-1.02)
    low=at(1.54);high=at(-1.54)
    def dist(a,b):return np.linalg.norm(a-b,axis=-1)
    error=dist(lo,hi)+.41*(dist(lo,low)+dist(hi,high))+.075*dist(low,high)
    error=np.where(stretch<.52,550.,np.nan_to_num(error,nan=550.))
    cross=np.sum([np.roll(error,q,axis=1) for q in (-1,1)],axis=0)
    cost=.51*error+.245*cross+np.abs(k)*6.
    index=np.argmin(cost,axis=0)
    best=k[index,0]
    along=blur(best,.775)
    d0=1.-along*slope
    along=np.where(d0>.57,along,best)
    denom=np.maximum(.55,1.-along*slope)
    # Reject an unverified projected path near a distant eyebrow.
    visible=unit((1.85-ratio)/.32)*unit((ratio+.12)/.18)
    coverage*=np.maximum(.65*unit(blur(visible,1.28)*1.25),visible)
    fallback=support[1,:,:3].copy()
    return y,width,coverage,along/denom,1./denom,fallback

def adjust(r):
    s=r.s
    guide=fit(r)
    if s.slot in base['owners']['g3']:
        guide[0,:,2]=0.
        return guide
    if not np.any(guide[3,:,3]) or (s.slot,s.i) in MASKED:
        return guide
    data=channel(r,guide)
    if data is None:return guide
    y,width,coverage,kx,ky,fallback=data
    guide[0,:,0]=y
    guide[0,:,1]=width
    guide[0,:,2]=coverage
    guide[1,:,:3]=fallback
    guide[2,:,0]=-1
    guide[2,:,1]=kx
    guide[2,:,2]=ky
    return guide

RESTORE="""        vec2 motion=lf_step_x*below.g+lf_step_y*below.b;
        vec2 upper_uv=lf_uv-motion*(y-path.x+path.y*1.045);
        vec2 lower_uv=lf_uv-motion*(y-path.x-path.y*1.045);
        vec3 high=textureLod(lf_art,upper_uv,0.).rgb;
        vec3 low=textureLod(lf_art,lower_uv,0.).rgb;
        vec3 original=textureLod(lf_art,lf_uv,0.).rgb;
        float t0=smoothstep(-1.19,1.19,dist);
        // A cast shadow that continues through the fold must retain its
        // edge. Select the side whose local colour matches that shadow.
        float mismatch=length(high-low);
        float split=smoothstep(.094,.28,mismatch);
        vec3 ref=original+vec3(.047,.071,.055);
        float favour=length(high-ref)-length(low-ref)+.105*dist;
        float bank=mix(t0,smoothstep(-.052,.052,favour),split);
        vec3 restored=mix(high,low,bank);
        float layer=1.-smoothstep(.085,.248,length(original-colour));
        float collision=length(restored-original);
        float fine=1.-smoothstep(.388,.669,collision);
        fine*=1.-smoothstep(.319,.548,original.g-restored.g);
        float shade=smoothstep(.17,.69,restored.r);
        float belongs=1.-smoothstep(.32,.52,restored.r-original.r);
        float light=smoothstep(.019,.092,original.g-restored.g);
        // Feather the transverse feathering at both ends. Keep a stationary
        // opaque foreground edge in front of the travelling ridge.
        float narrow=1.-smoothstep(.58,1.23,abs(dist));
        float old=path.z*start*narrow*layer*fine*belongs;
        float strength=mix(.938,1.,shade);
        old*=1.-light*split*.53;
        colour=mix(colour,restored,old*strength);"""
def expand(header):
    head='vec3 lf_follow(vec3 colour,'
    assert header.count(head)==1
    header=header.replace(head,'vec3 lf_follow(sampler2D lf_art, vec2 lf_uv, vec2 lf_step_x, vec2 lf_step_y, vec3 colour,')
    start=header.index('        // Respect local colour')
    end=header.index('\n    }\n    if(pen.a>',start)
    return header[:start]+'''        if(below.r<-.5) {
'''+RESTORE+'''
        } else {
'''+header[start:end]+'''
        }'''+header[end:]
def prefix(soft):
    axis='chart.zw'
    metric='metric.xy' if soft else 'metric'
    den='max(.00001,dot(chart.zw,chart.zw))*'+metric+'*cg_sheet.zw'
    return 'plate,(p-cg_sheet.xy)/cg_sheet.zw,'+axis+'/('+den+'),vec2(-chart.w,chart.z)/('+den+'),'
