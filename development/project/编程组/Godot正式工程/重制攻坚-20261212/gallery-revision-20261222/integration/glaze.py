"""Match the lid to the outer cheek. Work in the raster of each admitted
portrait; alpha is never inferred from whether a pixel happens to be dark.
"""
import numpy as np
import source as b
import framing as face
from profiles import step,mix
from framing import line,edge

def mean_strip(a,loops):
    for unused in range(loops):
        a=(np.roll(a,1,axis=1)+np.roll(a,-1,axis=1)+2.*a)*.25
        a=(np.roll(a,1,axis=0)+np.roll(a,-1,axis=0)+2.*a)*.25
    return a

def lock(layer,x,y,rows,rgb,light,edge_tone,blur=1.0):
    pts=np.array(rows,dtype=float).reshape(-1,3)
    left=np.interp(y,pts[:,0],pts[:,1])
    right=np.interp(y,pts[:,0],pts[:,2])
    t=np.clip((x-left)/np.maximum(.02,right-left),0,1)
    border=np.minimum(x-left,right-x)
    taper=step(pts[0,0]-2.,pts[0,0]+.3,y)*(1.-step(pts[-1,0]-1.,pts[-1,0]+.65,y))
    weight=step(-blur,blur,border)*taper
    inner=np.exp(-((t-.31)/.26)**2)
    colour=mix(np.asarray(rgb,float),np.asarray(light,float),inner)
    contour=1-step(-.42,1.15,border)
    colour=mix(colour,np.asarray(edge_tone,float),contour)
    layer=mix(layer,layer-[16.,33.,26.],taper*(1.-step(.0,2.4,abs(border))))
    return mix(layer,colour,weight)

def fringe(i,raw,x,y,tone,guard,dist,shade):
    # The hair on the concert drawing is partly transparent. At the temple
    # it runs all the way through the open eye. Follow the same curved sweep
    # instead of replacing the front of the head with an opaque lid.
    if i==0:
        root=step(179.2,185.3,y)
        ridge=line(y,[180,391,188,383,195,380,208,378,214,376])
        preserve=step(ridge-.3,ridge+1.4,x)*root
        guard*=np.maximum(preserve,step(184.6,194.,y))
        blend=step(176.,184.,y)*(1.-step(190.,197.,y))
        shade=mix(shade,np.array([170.,113.,170.]),.67*blend)
        shapes=[
          ([177,376,399,182,375,393.3,188,372,384.2,195,369,380.6,201.6,376.6,376.65],
           [126,92,154],[152,109,174],[93,69,111]),
          ([176,400.6,412,183,391.2,404,190,385.7,394.5,199,378.1,385.8,207,374.7,378.3,217.,370,370.1],
           [137,97,167],[159,114,180],[99,73,122]),
          ([175,411.2,431.1,184,401.2,418,190,395.2,410.7,200,390.5,400.4,210,386.2,392.5,221,383.4,385.6,227,380.15,381.98,233,377.3,377.62],
           [119,87,148],[142,102,161],[91,66,118]),
          ([178,425.1,438.2,187,410.3,428.8,195,400.8,417.2,202,394.1,409.6,210,388.7,400,222,383.0,384.7,228,380.1,380.38],
           [111,82,141],[134,98,155],[82,60,110]),
          ([179,441,450,189,424.25,441.2,197,414.9,432,210,406.8,417.9,220,403.3,410,228,400.56,402.73,234.1,398.9,398.94],
           [124,94,149],[146,107,171],[87,70,119])]
        for path,mid,light,pen in shapes:
            shade=lock(shade,x,y,path,mid,light,pen,1.07)
        # Avoid eroding the actual continuation of each side lock.
        retain=step(224.8,227.4,y)*(1.-step(383.1,385.4,x))
        retain=np.maximum(retain,(1-step(381.,383.1,x))*(1-step(203.,209.,y)))
        guard*=1-retain
    else:
        shade=lock(shade,x,y,[236,489,510,241,483.3,503.2,245,477.64,497,249,475.7,492,253,472.7,482.6,257.1,470.3,470.45],
                   [90,76,133],[122,106,160],[78,64,120],1.26)
        projected=line(y,[264,515,277,504.1,282,501.7,288,497.6,296,491.4,300,483.2])
        guard*=1-step(projected-.57,projected+.8,x)
        shade=lock(shade,x,y,[269,512,519,280,503.1,511,287,499.7,506.4,293,495,502.6,299,488.5,488.72],
                   [89,77,123],[117,100,148],[81,65,114])
        guard*=step(240.7,244.7,y)
    # Tie both ends to the original cool purple shoulder colours.
    shade=mix(raw,shade,step(-.95,2.5,dist))
    return shade,guard

def plate(slot,i,src,boundary):
    tile,region=face.plate(slot,i,src,boundary)
    left,top,right,bot=region
    y,x=np.mgrid[top:bot,left:right]+.5
    data=src[top:bot,left:right].astype(float)
    r,g,bv=data.transpose(2,0,1)
    shade=tile[:,:,:3].astype(float)
    guard=tile[:,:,3].astype(float)/255.
    pose,roof,lower,tone,unused=boundary
    cx,cy,a,span,pressure=pose
    tx=np.cos(a)*(x-cx)+np.sin(a)*(y-cy)
    ty=-np.sin(a)*(x-cx)+np.cos(a)*(y-cy)
    dist=edge(x,y,face.RIMS[slot][i])
    if slot==716 and not i:
        extra=edge(x,y,'492,219 515.6,219 511.8,233 506.3,246.9 502.2,251.6 493,253 483,246')
        dist=np.maximum(dist,extra)
        guard=np.maximum(guard,step(-1.04,.63,extra))
    # The original lower stroke is rim-lit. Do not use that rim to estimate
    # skin just inside the mask. Regress using clean skin *beyond* the AA.
    skin=np.array(tone,float)
    warmth=(r>=237.)&(g>skin[1]-38.)&(g-bv>6.)&(bv<skin[2]+23.)
    if slot==673:
        warmth=(r>=239.)&(g>213.)&(g-bv>5.)&(bv<239.)
    if slot==1070:
        warmth&=(g<243)&(bv<224.)
    if slot==1143:
        warmth=(r>244.)&(g>184)&(g<243)&(bv<227)
    spill=step(-3.65,-.8,dist)
    valid=warmth*(1.-step(-4.8,-1.7,dist))
    samples=mean_strip(np.dstack([data*valid[...,None],valid]),27)
    weight=samples[:,:,3]
    colour=(samples[:,:,:3]+skin*.12)/(weight+.12)[...,None]
    body=step(-.275,.27,ty/span)*step(.07,.58,(shade[:,:,0]-82.)/160.)
    if slot==1070:
        if i==0:
            arc=line(x,[354,304,365,299,373,298,382,296.8,389,301,399,306.7,404,307.2,420,311])
            stop=step(389,409,x)
        else:
            arc=line(x,[566,296,592,287.8,600,284.1,607,279,613,274,618,272.7,622,274,629,278])
            stop=1.-step(591,604,x)
        surface=step(arc-2.3,arc+.1,y)
        reveal=surface*(1.-stop)
        preserve=mix(skin,shade,reveal)
        shade=mix(shade,preserve,step(.15,.67,ty/span))
        body*=1.-reveal
    inner=1.-step(1.3,.18*span+2.9,dist)
    shade=mix(shade,colour,body*(.18+.82*inner))
    # Feather away outside the rim only on bare skin. The upper part of the
    # mask still has the exact silhouette of each tuft and the original brow.
    guard=np.maximum(guard,body*spill*warmth)
    if slot==1070:
        if i:
            hairline=line(y,[234,638.2,244,637.9,251,637.58,256,637.1,262,636.27,269,635.2,276,633.1])
            at=x-hairline
            window=step(244.3,248.7,y)*(1.-step(261.,265.,y))
            taper=step(-3.6,-1.76,at)*(1-step(4.,5.82,at))*window
            lock_col=mix(np.array([48.,10.,8.]),np.array([111.,62.,53.]),step(.18,1.84,at))
            lock_col=mix(lock_col,np.array([74.,20.,19.]),step(2.01,2.94,at))
            lock_col=mix(lock_col,np.array([184.,137.,115.]),step(3.05,4.31,at))
            shade=mix(shade,mix(np.array([255.,237.,209.]),lock_col,step(-.55,.6,at)),taper)
            guard=np.maximum(guard,taper)
        else:
            keep=step(390.,403.,x)*(1-step(406.,411.,x))*step(306.,308.,y)
            guard*=1.-keep
    if slot==1143:
        shade,guard=fringe(i,data,x,y,skin,guard,dist,shade)
    output=np.dstack((np.clip(np.rint(shade),0,255).astype('uint8'),np.rint(np.clip(guard,0,1)*255).astype('uint8')))
    return output,region

def bind(profiles,out,sources):
    sources['integration/glaze.py']=b.sha((b.HERE/'glaze.py').read_bytes())
    profiles.plate=plate
    for name in ['live','soft_lids']:
        file=b.PREFIX+name+'.gdshader'
        old=out[file]
        text=old.decode()
        anchor='  fringe=max(fringe,purple);'
        assert text.count(anchor)==1
        # The native artist shows the eye through translucent hair. Preserve
        # the eye edge beneath the same translucent strands during closure.
        text=text.replace(anchor,'''  float veil=(i==0?.53:.78);
  float exposed=smoothstep(-1.25,-.03,(y-center)/w);
  fringe=purple*(1.-(1.-veil)*exposed);
  float ink_under=smoothstep(.12,.38,fill.b-fill.r+.14);
  float weight=ink_under*purple;
  result=mix(result,mix(pigment,fill.rgb,veil),weight*band*.48);''')
        out[file]=text.encode()
        if name=='live':
            surface=b.PREFIX+'surface.gd'
            assert out[surface].count(b.sha(old).encode())==1
            out[surface]=out[surface].replace(b.sha(old).encode(),b.sha(out[file]).encode())
