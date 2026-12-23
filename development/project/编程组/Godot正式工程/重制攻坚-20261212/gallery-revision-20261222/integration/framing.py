"""Local coverage for the eight new eye profiles.

Points are in the individual admitted gallery rasters, before rendering or
breathing. Cover the full original ink, including AA. A dark-pixel exclusion
near the roof is insufficient to distinguish a lash from hair.
"""
import math
import numpy as np
from profiles import FIT,step,mix,NEW
import source as b

# Ordered contour around the *open* ink. It is separate from the geometric
# lash chart, whose corners move and should never decide what ink is retired.
RIMS={
 673:[
  '530.6,162 535,159 540,155 551,154.7 555,157 558,161 558.3,170 557,182 553,188 538,188.6 531,177 529,169',
  '581,166 585.3,160.4 594,157.7 603,157.1 612,160.7 620,167 621,178 616,186 612,192.1 588,191 581,183 580,168'],
 716:[
  '448.3,204.2 457,199 467,193 477,189 488,188.5 499,189.2 509,192.1 517,196 524,203.1 526,213 521,222 513,232 500,251.5 489,252 465,243.6 457,229 448.2,215.5',
  '572,236.3 583,232 593,231.1 603,232.5 616,236 623,240 630,247 635,254 640,263.4 641,271.7 642.4,280.1 639.4,283.2 632.4,292 622,300.2 604,301 571,282 569.2,259.4'],
 949:[
  '226.5,120 235,115 246,114 254,115.4 259.4,118 264,126 258,135 251.5,145.5 231,140.3 225,129.5',
  '282.7,143 291.6,141.9 301,142.8 310.7,149.5 314,157.4 315.2,166.5 307.4,173.4 298,176.3 279,164.7 280,154'],
 950:[
  '228,116.2 236,113 246,113 258.1,116.9 264.1,121 265.8,128 255,140.7 246,142.8 230,136.6 227,125',
  '282,142.4 290,140.8 298,140.1 309.8,147.6 315,156.8 315.4,166.4 308,172.5 298,173.8 278.4,162.4 280.1,155.6'],
 951:[
  '225.3,118.4 236,115.2 245.3,116.1 254,119.3 262.3,124.3 263,133.6 253.5,142.3 236.6,138.9 227,131 224.2,123.7',
  '281.4,146.4 288.4,145.4 298.3,145.6 305.6,151.2 312.3,157.1 315,166.6 307,174.1 298,176.2 279,162.8'],
 1070:[
  '348.3,265 358.6,249.7 372,239.1 386.5,235.6 401,234.6 414.8,235.8 429,241.7 439.6,249.2 434.6,264.5 432,288.9 428,300.4 417.6,305.1 402.2,308.2 387.1,304.4 364.3,295.5 349,278.5',
  '532,242.4 542,231.2 556.9,222.9 574,219.1 599,218.7 611.8,221.2 623.3,228 631.3,237 638.1,247.9 640.8,255.3 634.1,262.4 625.4,272 609.6,279.4 598.2,288.6 555.1,290.8 543.9,270.8 531.7,248.3'],
 1111:[
  '482,173.4 493,166.5 502,161.6 514.3,159.4 529,160 541.7,165.8 550.4,173.5 555.5,180.9 559.2,194.7 547,205.8 525,225.7 507,220.4 491.1,208.9 488.1,193.8 484.1,184.5',
  '601.5,231.1 616,227.8 625.9,227.7 639.2,232.6 649.2,245 654.9,255.2 656.5,270.7 654.8,281.9 646.1,294.7 628.8,301.7 610,295 588.3,274.6 589,264.5 600,241.3'],
 1143:[
  '376,188.6 387,181.5 406.2,181 418.6,184.1 427,189 432.5,196.6 424.4,209.6 414,224 401.2,235.9 384.2,229.1 376.4,219.1 378.1,203.7',
  '463.2,243 472.8,241.1 483.1,241.9 492.4,245.8 499.6,253.7 503.6,264 504.7,275.9 504.1,283.7 497.1,297.4 470.2,299 450.2,280.6 449.6,271.9 463,255.9']
}

# Each hair tapers in the direction of the original strand. Pairs of shoulder
# positions may be diagonal or curved and stop at independent measured tips.
HAIR={
 673:[
  [(62,41,55,'530 160 533.6 160 534.3 169'),(62,45,55,'535.4 155 539.5 155 538.7 164.2'),(51,36,50,'557.1 156 562.8 156 556.1 171.4')],
  [(60,44,54,'585.3 157.9 589.6 157.9 584.1 168.2'),(58,42,52,'591.8 155.9 594.5 155.9 592 165.3'),(63,42,51,'598 155.1 601.3 155.1 597.2 164.6'),(64,44,56,'603.2 155.2 607.2 155.2 602.8 166.6'),(59,40,54,'611.3 157.2 615.4 157.2 609.4 167.2')]],
 716:[
  [(60,54,69,'455.5 193 461.8 193 460.3 205.3'),(56,51,68,'468.9 185.5 478.8 185.5 476.1 199.5'),(56,49,60,'513.2 185 517.6 185 507.6 202.4'),(60,53,69,'521.3 185 532.1 185 508.3 209.1'),(74,64,77,'532.7 195.3 541.4 195.3 516.7 215.8')],
  [(56,51,69,'593 227.6 601.2 227.6 586.4 244.6'),(57,54,70,'611 227.6 623.5 227.6 612.5 246.6'),(60,51,66,'627.6 228.3 635.3 228.3 614.1 246.3'),(67,55,66,'637.9 233.8 650 233.8 624.8 253.3'),(65,54,65,'646.3 237.9 653.5 237.9 631.3 263.1')]],
 1070:[
  [(114,64,47,'355.6 233.4 358.8 233.4 366 249.7'),(110,58,41,'359.6 226.6 368.8 226.6 373 244.5'),(124,73,60,'369.7 222.1 381 222.1 388.1 244.5'),(104,55,39,'392 225.2 397.1 225.2 405.2 243.9'),(119,64,43,'400.1 222.1 409.1 222.1 417.8 245.3'),(112,66,50,'420.6 222.1 422.5 222.1 430.7 246.4')],
  [(107,54,40,'555.2 214.8 561.1 214.8 550.4 229.9'),(117,65,48,'560.1 215.5 565.4 215.5 553.8 231.2'),(104,51,38,'593.2 212 600.4 212 593.5 226.4'),(108,49,35,'600.3 211.2 603 211.2 595.9 223.3'),(115,68,53,'628.4 219.3 633.3 219.3 628.3 238.3')]],
 1111:[
  [(109,47,47,'504.1 155 510.7 155 497.6 168.3'),(97,44,43,'516.2 154 529.6 154 509.7 169.1'),(93,39,37,'530.3 154.5 539.2 154.5 522.1 171.1'),(104,47,44,'565.4 170.1 570.6 170.1 548.1 185.1')],
  [(91,36,34,'609.5 224.3 616.1 224.3 604.6 235.8'),(94,37,35,'621.9 222.6 635.2 222.6 607.1 239.4'),(81,36,36,'632.2 223.7 644.1 223.7 621.8 239'),(94,40,45,'648.1 230.8 657.2 230.8 634.9 245.2'),(92,42,45,'658.4 236.5 673.3 236.5 639 254.9')]],
 1143:[
  [(130,94,149,'385.1 181.8 390 181.8 376.5 201.2'),(140,105,169,'395.5 180 405.9 180 370.3 217.3'),(111,84,148,'411.3 180.9 424.9 180.9 384.7 218.8'),(105,83,134,'414.7 181.2 421.3 181.2 374.8 239.1'),(124,92,154,'435.7 184 443.4 184 396.9 234.6'),(128,94,150,'435.1 185.1 444.4 185.1 408.1 213.5')],
  [(112,88,146,'482.5 236.6 489.3 236.6 469.8 251.4'),(100,79,133,'489.8 234 502.7 234 473.4 254.5')]]
}
for slot in (949,950,951):
    HAIR[slot]=[
        [(89,56,57,'234.8 112 238.3 112 230.5 121.3'),(91,61,62,'240.2 111 246.1 111 239.7 120'),(75,48,50,'259.9 113.2 262.4 113.2 253.1 123'),(84,56,62,'264.7 116 269.7 116 258.5 128.1')],
        [(92,57,56,'296.5 139.4 301.8 139.4 293.8 148.2'),(86,55,50,'302.2 139.5 307.3 139.5 295.8 150'),(88,56,54,'311.3 144 316.1 144 303.9 155.9'),(90,60,56,'315.4 146.1 321.9 146.1 309.6 157.3')]]

def edge(x,y,rim):
    poly=[tuple(map(float,p.split(','))) for p in rim.split()]
    inside=np.zeros(x.shape,bool)
    d=np.full(x.shape,1e6)
    for (xa,ya),(xb,yb) in zip(poly,poly[1:]+poly[:1]):
        dx,dy=xb-xa,yb-ya
        if dy:
            inside^=((y>ya)!=(y>yb))&(x<xa+dx*(y-ya)/dy)
        t=np.clip(((x-xa)*dx+(y-ya)*dy)/(dx*dx+dy*dy),0,1)
        d=np.minimum(d,(x-xa-dx*t)**2+(y-ya-dy*t)**2)
    return np.sqrt(d)*np.where(inside,1.,-1.)

def line(x,points):
    data=np.asarray(points).reshape(-1,2)
    return np.interp(x,data[:,0],data[:,1])

def strand(shade,x,y,code):
    r,g,b,shape=code
    left,y0,right,_,end,y1=map(float,shape.split())
    t=(y-y0)/(y1-y0)
    centre=.5*(left+right)
    axis=centre+t*(end-centre)
    half=.5*(right-left)*(1.-np.clip(t,0,1))**.91
    length=step(-.16,.04,t)*(1.-step(.92,1.05,t))
    distance=(half-abs(axis-x))/np.hypot(1.,(end-centre)/(y1-y0))
    alpha=step(-.72,.66,distance)*length
    shade-=np.array([18.,36.,27.])*(step(-2.,-.05,distance)*length-alpha)[...,None]
    colour=np.array([r,g,b],float)-np.array([20.,16.,20.])*(1.-step(-.15,1.17,distance))[...,None]
    return mix(shade,colour,alpha)

def plate(slot,i,src,boundary):
    g,roof,floor,tone,locks=boundary
    cx,cy,angle,span,pressure=g
    extent=math.ceil(1.96*span+7)
    left,right=int(cx)-extent,int(cx)+extent
    top,bot=int(cy)-extent,int(cy)+extent
    raw=src[top:bot,left:right].astype(float)
    y,x=np.mgrid[top:bot,left:right]+.5
    dx,dy=x-cx,y-cy
    ca,sa=math.cos(angle),math.sin(angle)
    u=(ca*dx+sa*dy)/span
    v=(-sa*dx+ca*dy)/span
    dist=edge(x,y,RIMS[slot][i])
    guard=step(-1.34,.1,dist)
    # Stop exactly at the source hair next to each outer corner. Where
    # a stroke and the side lock meet, use the actual diagonal tangent.
    if slot==716:
        if i==0:
            temple=line(y,[190,449.4,205,447.4,215,447.1,225,446.2])
            tip=line(y,[195,526,209,525.1,222,518,241,499.8])
            guard*=step(temple-.58,temple+.46,x)*(1-step(tip-.18,tip+.96,x))
        else:
            side=line(y,[240,643,267,639.2,279,641.2,284,641.1,289,639.3,293,636,297,631.7,308,615])
            guard*=1.-step(side-1.3,side+.3,x)
    if slot==1070 and i==0:
        ear=line(y,[241,351,258,351.7,265,347.3,269,345.9,290,355.6])
        guard*=step(ear-.47,ear+.72,x)
    if slot==1070 and i==1:
        ear=line(y,[229,638.7,244,639.9,255,640.3,263,637.5,278,633.6])
        guard*=1.-step(ear-.68,ear+.48,x)
    if slot==1143 and i==1:
        cutoff=line(y,[262,516,278,504.6,285,502.7,290,499.6,294,496.2,298,491.5])
        guard*=1.-step(cutoff-.5,cutoff+.81,x)
    if slot in (949,950,951) and i:
        guard*=1.-step(1.-.81,2.18,x-312.8+.92*(y-166.8))
    if slot==673 and i==0:
        guard*=step(529.1,530.3,x)
    if slot==673 and i==1:
        guard*=1-step(620.,621.45,x+.15*(y-179.))
    shade,safe=FIT(np.array(tone,float),raw,u,v,(dist<-1.2)&(dist>-span*.35),pressure/span)
    t=np.linspace(-1.,1.,17)
    ink=np.interp(u,t,roof)/(2*span)
    low=np.interp(u,t,floor)/(2*span)
    fade=step(.0,.71,(v-ink)/np.maximum(.11,low-ink))
    shade-=(1-fade)[...,None]*np.array([1.,7.,6.])
    rr,gg,bb=raw.transpose(2,0,1)
    warm=safe&(np.linalg.norm(raw-shade,axis=2)<41)
    if slot==1070:
        warm&=(gg>212)&(bb<227)
    if slot==1143:
        warm|=(rr>244)&(gg>185)&(gg<243)&(bb<229)
    margin=1-step(.6,4.+span*.065,dist)
    shade=mix(shade,raw,warm*margin)
    for code in HAIR[slot][i]:
        shade=strand(shade,x,y,code)
    if slot==1070:
        # Keep only the light on the water in front of the eye. The reddish
        # pixels at the underside of each drop are reflections of the open
        # iris and cannot be kept as an opaque fleck in the closed pose.
        if not i:
            ridge=line(x,[341,298,361,298,371,296,383,294,388,299,396,305,402,308,409,307])
            shelf=step(384,379,x)*step(ridge-1,ridge+.71,y)
            arc=line(x,[365,299,373,298,382,296.8,389,301,399,306.7,404,307.2])
            keep=step(368.,378.,x)*(1.-step(394.,406.,x))*step(arc-2.,arc-.61,y)
            shine=step(379.,386.,x)*(1-step(390,395,x))*step(289.,293.,y)
        else:
            arc=line(x,[595,287,600,284,607,279,611,275,618,272.7,622,274,629,278])
            shelf=step(611.,619.,x)*step(arc-.82,arc+.64,y)
            keep=step(594.,601.,x)*(1-step(620.,626.,x))*step(arc-2.,arc-.26,y)
            shine=step(598.,605.,x)*(1.-step(609,615,x))*step(264.,269.,y)
        highlight=step(202.,247.,np.minimum(gg,bb))*np.maximum(shine,keep)
        wet=mix(np.array([255.,202.,179.]),raw,step(156.,222.,gg))
        shade=mix(shade,wet,keep)
        shade=mix(shade,raw,highlight)
        guard*=1.-shelf
    tile=np.dstack([np.rint(np.clip(shade,0,255)).astype('uint8'),np.rint(guard*255).astype('uint8')])
    return tile,(left,top,right,bot)

def bind(profiles,out,sources):
    profiles.plate=plate
    sources['integration/framing.py']=b.sha((b.HERE/'framing.py').read_bytes())
    for family in ['live','soft_lids']:
        file=b.PREFIX+family+'.gdshader'
        old=out[file]
        shader=old.decode()
        marker=' result=mix(result,fill.rgb,fringe);'
        assert shader.count(marker)==1
        special=''' if(iris_slot==1143) {
  float purple=smoothstep(.026,.112,fill.b-fill.g);
  purple*=1.-smoothstep(.519,.82,fill.r);
  fringe=max(fringe,purple);
 }
'''
        if family=='soft_lids':
            special+=''' if(iris_slot==673||iris_slot==716||iris_slot==949||iris_slot==950||iris_slot==951||iris_slot==1070||iris_slot==1111) {
  fringe*=1.-smoothstep(-1.02,-.38,(y-center)/w);
  float paint=1.-smoothstep(.403,.752,max(fill.r,fill.g));
  float coverage=1.-smoothstep(-.95,-.37,(y-center)/w);
  fringe=max(fringe,paint*coverage);
 }
'''
        shader=shader.replace(marker,special+marker)
        marker=' vec3 skin=fill.rgb;'
        assert shader.count(marker)==1
        condition='||'.join(f'iris_slot=={n}' for n in sorted(NEW if family=='soft_lids' else {1143}))
        shader=shader.replace(marker,' if('+condition+') {bristle*=.168;}\n'+marker)
        out[file]=shader.encode()
        if family=='live':
            key=b.PREFIX+'surface.gd'
            assert out[key].count(b.sha(old).encode())==1
            out[key]=out[key].replace(b.sha(old).encode(),b.sha(out[file]).encode())
