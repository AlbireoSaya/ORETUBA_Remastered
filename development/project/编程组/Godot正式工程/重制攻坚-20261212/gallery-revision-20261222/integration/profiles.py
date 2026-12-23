"""Profiles in the unmodified album raster. x runs -8..8, ordinate scale = half-width / 24."""
from copy import deepcopy
import ast
import math
import numpy as np
import source as b
from donors import gallery

def curve(raw):
    a=np.array(raw.split(),float)
    assert len(a) in (9,17)
    return np.interp(np.arange(17),np.linspace(0,16,len(a)),a)

# Centre, tilt in radians, half width, full lash width, top and lower silhouettes,
# local complexion, ink, then the tufts crossing the moving rim in eye coordinates.
# Each tuple is left root, right root, y at root, tip x, tip y, brush colour.
PROFILES={
 673:[
  ((544.1,171.1,.087,14.9,3.6),'-10 -9 -12 -16 -17 -20 -22 -23 -24 -24 -24 -23 -22 -20 -19 -16 -11',
   '2 5 9 13 16 21 24 25 25 25 24 24 24 23 20 11 3',(255,248,231),(14,6,11),
   [(-7.8,-6.4,-14,-6.,-2,(56,43,54)),(-4.6,-3.9,-19,-3.9,-8,(65,47,61)),(6.6,8,-18,7.5,-8,(55,39,54))]),
  ((600.4,174,.087,20,3.5),'-6 -9 -12 -15 -16 -17 -17 -17 -17 -16 -15 -14 -12 -10 -7 -3 1',
   '1 6 8 14 16 17 18 18 18 18 18 18 18 17 14 9 4',(253,237,224),(17,8,13),
   [(-7.2,-6.2,-13,-7.5,-5,(67,44,61)),(-5.3,-4.5,-19,-5.6,-6,(54,37,49)),(-1.5,-.6,-18,-1.6,-11,(51,36,47)),(.3,1.2,-19,.82,-8,(68,48,61)),(3.8,4.4,-17,3.6,-8,(62,44,57))])],
 716:[
  ((486,218,.386,39.0,7.4),'4 -1 -6 -10 -12 -14 -15 -16 -17 -17.5 -17.4 -17 -16 -15 -14 -12 -9',
   '5 6 8 10 12 14 16 16 16 15 15 15 15 15 13 8 3',(255,207,188),(15,15,26),
   [(-6.1,-4.6,-14,-4.4,-6,(66,58,68)),(-4.9,-4.2,-15,-3.5,-10,(72,63,78)),(2.85,4.5,-20,3.6,-12,(54,47,64)),(4.45,5.1,-20,4.7,-11,(60,54,65)),(6.9,7.6,-15,6.6,-8,(57,45,59))]),
  ((607,264,.386,38.8,7.6),'-8 -11 -13 -14.5 -15 -15.3 -16 -16.2 -16.1 -15 -14 -13 -11 -9 -6 -2 2',
   '0 10 14 17 17 18 18 19 19 20 20 20 19 17 15 12 8',(255,216,190),(20,16,27),
   [(-5.9,-4.7,-20,-5.1,-10,(68,59,74)),(-1.6,-.5,-20,-1.9,-10,(59,53,71)),(.5,1.4,-18,.68,-12,(65,56,72)),(2.8,3.4,-17,2.57,-9,(52,45,60)),(3.7,4.3,-16,3.79,-8,(72,61,75))])],
 1070:[
  ((393,271,-.1,45.4,8.2),'-4 -7 -10 -13 -15 -16 -17 -17.7 -18 -17.9 -17.6 -17.1 -16.4 -15.6 -14 -12 -9',
   '2 4 6 11 12 13 14 16 17 18 18.5 18.6 18.6 17.7 11 4 -2',(255,239,209),(74,11,7),
   [(-6.5,-6.24,-15,-5.9,-9.3,(121,66,47)),(-4.85,-4.2,-21,-3.72,-11,(106,58,38)),(-3.6,-2.2,-23,-1.75,-15.4,(125,76,58)),(-2.25,-1.33,-22,-.63,-15,(112,56,39)),(3.55,4.2,-20,4.9,-11.3,(120,61,41)),(5.65,6.1,-19,6.7,-10.4,(129,66,45))]),
  ((586,253,-.1,52.7,8.5),'-8 -10 -12 -13 -14 -14 -14.4 -14.6 -14.8 -14.5 -14 -13 -12 -11 -8 -5 -1',
   '0 4 7 12 13 14 15 15 15 15 14 13 10 8 7 6 4',(255,239,210),(76,10,7),
   [(-5.3,-4.4,-20,-4.77,-11.3,(108,54,38)),(-3.93,-3.64,-24,-4.45,-10.7,(98,55,37)),(2.55,2.9,-21,2.,-12.,(108,49,32)),(6.46,6.81,-17,6.2,-7,(89,46,33))])],
 1111:[
  ((520,190,.628,34.7,7.),'3 -4 -10 -13 -15 -17 -18 -19 -20 -20 -20 -20 -19 -18 -16 -14 -12',
   '7 10 11 13 15 17 19 19 19 18 18 18 18 18 14 6 -2',(254,236,211),(36,12,13),
   [(-5.75,-5.01,-19,-5.34,-12,(109,49,42)),(-4.6,-3.2,-21,-3.49,-11.5,(102,44,40)),(-1.8,-.69,-23,-1.4,-15,(103,39,37)),(6.2,7.42,-21,6.05,-13,(98,39,32))]),
  ((625,264,.628,33.,7.2),'-11 -14 -17 -19 -21 -21 -22 -22 -22 -21.4 -20.3 -18 -16 -14 -10 -5 1',
   '-3 8 13 19 20 21 21 21 22 22 22 22 21 19 16 14 9',(255,208,174),(35,12,10),
   [(-6.6,-5.75,-19,-6.86,-10.7,(98,37,34)),(-4.25,-2.7,-22,-3.97,-12.9,(84,34,36)),(-1.4,-.25,-24,-1.8,-16.2,(105,48,45)),(2.2,3.65,-24,2.62,-16,(85,34,31)),(4.35,5.5,-21,3.5,-11,(101,43,39)),(6.32,7.,-20,5.78,-9,(97,40,42))])],
 1143:[
  ((403,206,.65,20.1,4.5),'-3 -10 -17 -22 -24 -26 -27 -28 -29 -29 -28 -27 -26 -25 -23 -20 -16',
   '6 14 20 22 28 30 30 30 30 30 29 29 29 27 22 16 3',(255,237,225),(33,32,78),
   [(-6.8,-5.3,-23,-5.5,-1,(123,91,155)),(-4.4,-2.2,-28,-3.15,21,(126,88,146)),(-1.73,-.8,-29,-2.34,6,(119,91,143)),(3.5,5.7,-30,4.75,19,(121,88,140)),(5.72,6.55,-28,5.16,-7,(111,79,134))]),
  ((480,268,.65,25.1,5.6),'-8 -12 -15 -17 -18 -18.6 -19.1 -19.6 -19.9 -19.5 -18.7 -17.5 -16 -14 -11 -7 -3',
   '1 14 19 23 24 25 26 26 27 27 27 27 25 20 17 15 9',(255,240,222),(30,27,78),
   [(-5.4,-4.75,-21,-6.49,-6.7,(115,86,146)),(-3.2,-1.35,-24,-3.6,-11,(106,84,134))])],
}
# There is a different three-quarter expression in each of these frames.
# The male in the same composition has no moving eyes in the admitted 948.
SIBLINGS={949,950,951}
NEW=set(PROFILES)|SIBLINGS
def pose_949(slot,i):
    entry=b.links['gallery'][b.picture[slot]]
    e=b.cards[entry['id']]['people'][0]['eyes'][i]
    raw=np.array(e['line'])
    span=e['hi']*.5
    assert e['metric']==[2,2] and e['factor']==1 and e['lo']==-e['hi']
    skin=(255,224,204) if not i else (255,210,189)
    tufts=[(-6.,-4.7,-16,-4.46,-6.3,(100,66,66)),(-4.5,-3.27,-21,-3.7,-11,(93,61,63)),(3.7,4.43,-22,3.31,-9.8,(83,55,57)),(6.7,7.7,-17,6.7,-4,(91,63,65))] if not i else [
        (-3.62,-2.61,-22,-3.39,-11,(93,57,52)),(-1.5,-.31,-19,-2.18,-9.8,(96,59,53)),(3.79,4.46,-20,3.68,-7.6,(81,55,54)),(5.18,5.75,-19,4.98,-8,(83,57,53))]
    return ((*e['origin'],e['angle'],span,e['weight']*.5),raw[:,0]*12/span,raw[:,2]*12/span,skin,(20,7,8),tufts)

def card_geometry(slot,i,rect,size):
    g,high,low,tone,pigment,fringe=(pose_949(slot,i) if slot in SIBLINGS else PROFILES[slot][i])
    x,y,angle,width,pressure=g
    if isinstance(high,str):
        high,low=curve(high),curve(low)
    # The shader's chart is in half-pixel units. Keep the closure arc
    # independent from the extreme jagged points of the lower lash.
    roof=high*(width/12)
    floor=low*(width/12)
    w=2*pressure
    depth=np.quantile((floor-roof)[4:13],.68)
    tip=1 if i else -1
    center=(floor[8]*.64+roof[8]*.36)
    if slot==1070:
        center=floor[8]*.69+roof[8]*.31
    bend=min(depth*.18,2*width*.282)
    lead=(roof[-3]-roof[2])*.051
    t=np.linspace(-1,1,17)
    resting=np.polyfit(t[1:-1],(roof+.48*w)[1:-1],2)
    bottom=center+lead*t-bend*t*t
    profile=np.stack([roof,np.minimum(roof+w*(1-.28*t*t),floor),floor,bottom],axis=1)
    skin=[round(z/255,5) for z in tone]
    e=dict(origin=[rect[0]+x*rect[2]/size[0],rect[1]+y*rect[3]/size[1]],
           angle=angle,factor=1,style=0,lo=-2*width,hi=2*width,weight=w,skin=skin,side=tip,
           metric=[2*size[0]/rect[2],2*size[1]/rect[3]],shade=[0,0,0],fringe=[],
           knots=(t*2*width).round(5).tolist(),line=profile.round(5).tolist())
    d=dict(code=1,pad=[float(resting[2]),float(resting[1])],brow_width=float(depth),
           brush=[float(center),float(lead),float(bend),tip,0.,0.,float(resting[0]),.99],
           pen=[z for v in pigment for z in skin+[round(max(0,(v/255)-.012),6)]])
    return e,d,(g,roof,floor,tone,fringe)

def load_fit():
    folder=b.D/'eyelids-20261221/fringe'
    signatures={'build':'31bb760b27874d31f7056f3ef63f2eba6498235c64b3c21b002c5fb4e6c7d3d9',
                'lighting':'2d02701e177310c85609bb0d5b92a459927b1f61a9d473ae90492e7d6b081b82'}
    env={'np':np,'step':step,'blend':mix}
    for f,h in signatures.items():
        path=folder/(f+'.py')
        assert b.sha(path.read_bytes())==h
        root=ast.parse(path.read_bytes())
        root.body=[n for n in root.body if isinstance(n,ast.FunctionDef) and n.name in ('fit','restore','spread')]
        exec(compile(root,str(path),'exec'),env)
    return env['fit'],env['restore']

def step(a,z,x):
    t=np.clip((x-a)/(z-a),0,1)
    return t*t*(3-2*t)

def mix(a,b,t):
    return a+(b-a)*np.asarray(t)[...,None]

FIT,LIGHT=load_fit()

def plate(slot,i,src,boundary):
    g,roof,floor,tone,locks=boundary
    cx,cy,angle,span,pressure=g
    extent=math.ceil(1.96*span+4)
    a,c=int(cx)-extent,int(cx)+extent
    b0,d=int(cy)-extent,int(cy)+extent
    raw=src[b0:d,a:c].astype(float)
    py,px=np.mgrid[b0:d,a:c]+.5
    dx,dy=px-cx,py-cy
    ca,sa=math.cos(angle),math.sin(angle)
    u=(ca*dx+sa*dy)/span
    v=(-sa*dx+ca*dy)/span
    w=pressure/span
    pw=1/span
    t=np.linspace(-1,1,17)
    ink=np.interp(u,t,roof)/(2*span)
    lower=np.interp(u,t,floor)/(2*span)
    # Taper towards both corners, retaining enough room for the wing.
    roofpad=.44*w
    top=ink-roofpad
    bottom=lower+.47*w
    side=1.-step(.88,1.16,abs(u))
    bottom=mix1(bottom,ink+.94*w,1-side)
    dist=np.minimum.reduce([1.09-abs(u),v-top,bottom-v])
    base=np.array(tone,float)
    guard=step(-.86*pw,.66*pw,dist)
    shade,safe=FIT(base,raw,u,v,(dist<-.2*pw)&(dist>-.4),w)
    blend=step(.0,.73,(v-ink)/np.maximum(.13,lower-ink))
    shade-=(1-blend)[...,None]*np.array([1.,8.,6.])
    # Keep the warm skin outside the lid and the existing cheek highlights.
    warm=safe&(np.linalg.norm(raw-shade,axis=2)<48)
    margin=step(.49,.92,np.maximum(abs(u),(v-ink)/np.maximum(.24,lower-ink)))
    shade=mix(shade,raw,warm*margin)
    shade=LIGHT(slot,i,shade,guard,raw,base,u,v,ink,lower,w,pw)
    for x0,x1,y0,xt,yt,rgb in locks:
        h=(v-y0/24)/((yt-y0)/24)
        at=np.clip(h,0.,1.)
        axis=.0625*(x0+x1)*(1-h)+.125*xt*h
        width=(x1-x0)*.0625*(1-at)**.77
        tap=abs(u-axis)-width
        length=step(-1.,-.56,h)*(1-step(.82,1.04,h))
        alpha=(1-step(-.56*pw,.56*pw,tap))*length
        border=(1-step(-.56*pw,1.55*pw,tap))*length
        shade-=np.array([15,30,23])*(border-alpha)[...,None]
        tone_here=np.array(rgb,float)+(np.clip(-tap/.075,0,1)-.38)[...,None]*np.array([14,13,18])
        shade=mix(shade,tone_here,alpha)
    # At the roots, the opaque hair outside the painted contour stays in
    # front. This also avoids borrowing a sharp ink edge as a cheek colour.
    dark=raw[:,:,0]<163.
    guard*=1-(dark*(1-step(-.76*pw,.4*pw,v-ink))*(1-step(.0,1.,abs(u))*.16))
    edge=step(.88,1.08,abs(u))
    guard*=1-edge*step(.74*w,1.61*w,abs(v-ink))
    # Each bright tear sits on top of the lower lash, not inside the iris.
    if slot==1070:
        if i==0:
            border=np.interp(px,[344,355,367,381,391,398,405,420,432],[275,297,297,294,294,303,307,305,300])
            tear=(1-step(381.,401.,px))*step(border-1.,border+.77,py)
            tear=np.maximum(tear,1-step(.65,1.27,np.hypot((px-389.5)/4.4,(py-293.)/6.2)))
        else:
            border=np.interp(px,[551,587,599,608,625,639],[288,288,280,274,269,271])
            tear=step(589.,607.,px)*step(border-1.,border+.61,py)
            tear=np.maximum(tear,1-step(.73,1.11,np.hypot((px-605.)/4.6,(py-268.)/7.)))
        guard*=1-tear
    if slot==1143 and i==0:
        # The centre bang and temple ribbon are purple, unlike the blue iris.
        hue=(raw[:,:,0]-raw[:,:,1])*(raw[:,:,2]>raw[:,:,1]+14)
        separate=step(6.,26.,hue)*step(77.,120.,raw[:,:,0])
        guard*=1-separate*(1.-step(.27,.78,v))
    # Calibrated alpha controls the original upper stroke as well as the
    # exposed sclera. Preserve the original out-of-mask, subpixel edges.
    alpha=np.rint(np.clip(guard,0,1)*255).astype('uint8')
    tile=np.dstack((np.clip(np.rint(shade),0,255).astype('uint8'),alpha))
    return tile,(a,b0,c,d)

def mix1(a,b,t):
    return a+(b-a)*t

def apply(cards,links,out,slots):
    key=b.PREFIX+'iris.bin'
    atlas=bytearray(out[key])
    assert slots<=NEW
    for slot in sorted(slots):
        g=links['gallery'][b.picture[slot]]
        c=cards[g['id']]
        assert g['mode']=='motion' and not c.get('iris_patch')
        src=np.asarray(gallery(slot))
        assert list(src.shape[:2][::-1])==g['image']['size']
        old=c['people'][0].get('eyes',[])
        assert len(old)==(0 if slot in (1070,1111,1143) else 2)
        c.update(iris_slot=slot,soft=True,finish={})
        c['people'][0]['eyes']=[]
        if slot in SIBLINGS:
            assert len(c['people'][1]['eyes'])==2
            c['people'][1]['eyes']=[]
        cover=np.zeros((*src.shape[:2],4),dtype=np.uint8)
        for i in range(2):
            eye,finish,geometry=card_geometry(slot,i,g['rect'],g['image']['size'])
            c['people'][0]['eyes'].append(eye)
            c['finish'][str(i)]=finish
            tile,(a,t,z,d)=plate(slot,i,src,geometry)
            region=cover[t:d,a:z]
            active=tile[:,:,3]>0
            assert not np.any(active&(region[:,:,3]>0)),slot
            region[active]=tile[active]
        active=cover[:,:,3]>0
        yy,xx=np.nonzero(active)
        left,top,right,bottom=int(xx.min())-2,int(yy.min())-2,int(xx.max())+3,int(yy.max())+3
        area=cover[top:bottom,left:right]
        for i,j in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]:
            neighbor=np.roll(area,(i,j),axis=(0,1))
            seam=(area[:,:,3]==0)&(neighbor[:,:,3]>0)
            area[seam,:3]=neighbor[seam,:3]
        raw=area.tobytes()
        patch=dict(offset=len(atlas),region=[left,top,right-left,bottom-top],bytes=len(raw),
                   digest=b.sha(raw),size=g['image']['size'],rect=g['rect'])
        atlas.extend(raw)
        c['iris_patch']=patch
        assert b.eyes(c)==2
    out[key]=bytes(atlas)
    assert b.verify_atlas(out[key],cards)==184+len(slots)
