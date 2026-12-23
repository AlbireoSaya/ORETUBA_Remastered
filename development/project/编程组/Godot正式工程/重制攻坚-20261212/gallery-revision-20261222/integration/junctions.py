"""Subpixel corrections for traced contact between side hair and lashes."""
import numpy as np
import glaze
from framing import line
from profiles import step,mix
import source as b

SLOTS={912,914,915,949,950,951,1070,1143}
def plate(slot,i,src,boundary):
    tile,region=glaze.plate(slot,i,src,boundary)
    if not i or slot not in SLOTS:
        return tile,region
    left,top,right,bot=region
    y,x=np.mgrid[top:bot,left:right]+.5
    shade=tile[:,:,:3].astype(float)
    guard=tile[:,:,3].astype(float)/255.
    if slot in {949,950,951}:
        # The bridge of the nose is paler than the cheek and does not carry
        # its full blush. Follow the source gradient at the internal corner.
        weight=(1.-step(279.4,294.2,x))*step(142.,148.,y)*(1.-step(165.,174.,y))
        shoulder=line(y,[142,245.,157,245.,162,244.,166,234.,172,214.])
        tone=np.stack([np.full(x.shape,255.),shoulder,221.+.58*(shoulder-245.)],axis=-1)
        shade=mix(shade,tone,weight*step(171.,222.,shade[:,:,0]))
    elif slot==1070:
        # The small highlight floating above the drop belongs to the eye.
        # Only the connected crescent of moisture survives closure.
        line_y=line(x,[595,290,604,280,611,274.4,619,273])
        arc=step(592.,602.,x)*(1.-step(611.,618.,x))*step(256.,264.,y)*(1.-step(line_y-4.,line_y-.1,y))
        shade=mix(shade,np.array([255.,235.,210.]),arc)
        guard=np.maximum(guard,arc)
    elif slot==1143:
        outer=step(482.1,490.6,x)*step(270.,281.,y)*(1.-step(296.,300.4,y))
        raw=src[top:bot,left:right].astype(float)
        hair_x=line(y,[268,516,275,506.7,280,503.1,286,499.2,292,494.1,296,489.,298,488.5,302,485.4])
        seam=x-hair_x
        pen=mix(np.array([67,53,101.]),np.array([99,87,139.]),step(-.02,2.9,seam))
        pen=mix(pen,raw,step(2.1,5.27,seam))
        skin=mix(np.array([254.,239.,218.]),np.array([254.,215.,205.]),step(-4.,-.11,seam))
        band=step(-10.,-4.,seam)*(1.-step(4.2,6.7,seam))*outer
        shade=mix(shade,mix(skin,pen,step(-.69,.72,seam)),band)
        guard=np.maximum(guard,band)
        # Avoid carrying the former white antialias rim into the lid.
        low=step(274.,280.,y)*(1-step(488.,493.,x))*step(450.,455.,x)
        skin=mix(np.array([254.,239.,220.]),np.array([255.,227.,208.]),step(284.,299.,y)*.78)
        shade=mix(shade,skin,low)
    tile[:,:,:3]=np.rint(np.clip(shade,0,255)).astype('uint8')
    tile[:,:,3]=np.rint(guard*255.).astype('uint8')
    return tile,region

def bind(profiles,out,sources):
    profiles.plate=plate
    sources['integration/junctions.py']=b.sha((b.HERE/'junctions.py').read_bytes())
    file=b.PREFIX+'paired.gdshader'
    shader=out[file].decode()
    anchor=' detail*=max(center,deposit);'
    assert shader.count(anchor)==1
    shader=shader.replace(anchor,anchor+'''
 if((iris_slot==912 || iris_slot==914 || iris_slot==915) && i==0) {
  // Continue the native wing to a rounded, moving point at the temple.
  float near=1.-smoothstep(575.2,581.7,px.x);
  float phase=smoothstep(.025,.21,t)*(1.-smoothstep(.74,.932,t));
  float at=px.x-(570.66-.68*t);
  float curl_at=clamp(at/7.75,0.,1.);
  float pressure_at=.473*sqrt(curl_at);
  float wing_y=.347*(1.-curl_at)*(1.23-curl_at);
  float tip_ink=1.-smoothstep(pressure_at-.127,pressure_at+.16,abs(level-wing_y));
  tip_ink*=smoothstep(-.04,1.73,at)*closed.a;
  float slope=1.-smoothstep(.18,.94,curl_at);
  vec3 brown=mix(vec3(.247,.099,.079),vec3(.487,.244,.183),slope);
  float strength=near*phase;
  detail=mix(detail,tip_ink,strength);
  lash=mix(lash,brown,strength);
 }'''.replace('float near=','float near_side=').replace('strength=near*','strength=near_side*'))
    anchor='float strand=smoothstep(.039,.385,t)*side*cap;'
    assert shader.count(anchor)==1
    shader=shader.replace(anchor,'''float strand=smoothstep(.039,.385,t)*side*cap;
    float shape=1.-smoothstep(.06,.57,abs(level-.12));
    strand*=1.-shape*.49*(1.-smoothstep(.735,.922,t));''')
    out[file]=shader.encode()
