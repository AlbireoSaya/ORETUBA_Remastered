"""Side locks. Profiles run across the natural direction of the brush."""
import numpy as np
from fringe import blend,fade,curve,eye_shot

# Eye number, screen origin, sweep direction, cross-sections. A horizontal
# cross-section uses the same opening / taper logic as a vertical one.
ARCHES={
 (192,8548):[(7,(248,721),'y',[[(14,42.,57.),(19,47.,59.4),(24.,54.2,62.8),(30.6,66.4,66.4)]])],
 964:[(1,(674,345),'x',[
   [(25,60.,103.8),(34,77.7,110.8),(42,90.,115.2),(51.,109.1,120.2),(55.6,123.3,123.3)],
   [(25,111.6,124.1),(33,120.9,131.3),(40,128.8,134.3),(44,137.,137.)]])],
 965:[(1,(684,381),'x',[
   [(22,39.,73.1),(32,54.7,79.4),(42,68.,86.4),(53.,88.,92.5),(56.,95.,95.)],
   [(22,84.1,94.8),(31,92.3,102.5),(36,98.,105.3),(43.2,110.4,110.4)]])],
 911:[(1,(508,386),'x',[
   [(16,34.,58.9),(25,44.,62.9),(36,54.,66.3),(47.,68.4,68.4)],
   [(17,80.,85.),(27,86.,89.),(34.,92.,92.)]])],
 910:[(1,(501,388),'x',[
   [(21,30.1,55.4),(32,42.,60.),(41,52.,62.9),(50.,64.8,64.8)]])],
 981:[(2,(659,463),'x',[
   [(24,24.,71.),(32,39.,74.),(37,49.,77.),(42,68.,78.),(44.,80.6,80.6)]]),
      (3,(1027,240),'x',[
   [(21,29.,60.),(27,36.4,63.),(32,47.,66.2),(39.6,68.9,68.9)]])],
 652:[(1,(645,409),'x',[
   [(23,53.,89.5),(34,66.,97.),(43,76.,102.),(50.,86.,104.6),(56.4,107.5,107.5)],
   [(19,102.,113.8),(28,108.7,121.1),(39,118.5,125.3),(45.,128.,128.)]]),
      (1,(645,409),'y',[
   [(15,111.3,119.2),(26,116.2,122.3),(39,121.4,126.7),(51.1,127.9,127.9)],
   [(17,124.,130.8),(36,126.1,133.3),(47.3,128.9,134.3),(63.7,134.7,134.7)]]),
      (2,(832,289),'y',[
   [(19,123.5,153.6),(29,134.7,154.8),(37.,144.5,155.7),(47.1,157.9,157.9)]])],
 797:[(2,(992,251),'y',[
   [(24,27.,43.1),(37,29.,43.),(52.,34.,40.4),(67.,37.2,37.2)],
   [(24,39.1,63.),(43,40.4,59.7),(55.7,41.1,54.2),(68.7,42.,42.)],
   [(24,58.,83.2),(38.8,56.,78.8),(57.,53.3,66.4),(70.3,52.7,59.),(78.4,52.,52.)]])]
}

def refit(c):
    for eye,(x0,y0),direction,rows in ARCHES.get(c.which,ARCHES.get(c.slot,[])):
        bx,by,w,h=c.boxes[eye-1]
        visible=eye_shot(c.which,eye)[0].astype(float)
        source=visible.transpose(1,0,2) if direction=='x' else visible
        ua,va=((x0-bx,y0-by) if direction=='x' else (y0-by,x0-bx))
        lo=min(row[0][0] for row in rows)-7
        hi=max(row[-1][0] for row in rows)+8
        a=min(p[1] for row in rows for p in row)-9
        b=max(p[2] for row in rows for p in row)+11
        x1,y1,x2,y2=(lo,a,hi,b) if direction=='x' else (a,lo,b,hi)
        ii=np.flatnonzero((c.sx-x0>x1)&(c.sx-x0<x2))
        jj=np.flatnonzero((c.sy-y0>y1)&(c.sy-y0<y2))
        ix=np.ix_(jj,ii)
        x,y=np.meshgrid(c.sx[ii]-x0,c.sy[jj]-y0)
        u,v=(x,y) if direction=='x' else (y,x)
        tile=c.raw[ix].copy()
        active=tile[...,3]/255.
        dark=c.before[ix][...,:3].astype(float)
        q0=(c.before[ix][...,3]>123)&(dark[...,0]>210)&(dark[...,1]>143)
        assert q0.any(),(c.which,eye)
        values=dark[q0]
        pale=np.median(values[values[:,1]>=np.percentile(values[:,1],46)],axis=0)
        colour=blend(pale,dark,fade(pale[1]-31.,pale[1]-2.,dark[...,1]))
        gate=np.zeros_like(u)
        strand=np.zeros_like(u)
        for r in rows:
            base,p,q=r[0]
            end=r[-1][0]
            first=curve(u,[(k,l) for k,l,f in r])
            last=curve(u,[(k,f) for k,l,f in r])
            side=np.clip((v-first)/np.maximum(.58,last-first),0.,1.)
            track=p+1.47+(q-p-2.94)*side
            addr=np.clip(track+va,0.,source.shape[1]-1.01)
            xi=np.floor(addr).astype(int)
            line=source[int(round(base+ua))]
            hair=blend(line[xi],line[xi+1],addr-xi)
            keep=line[max(0,int(p+va+1)):int(q+va)]
            keep=keep[keep[:,0]<145.]
            assert len(keep),(c.slot,eye,r[0])
            ref=np.median(keep,axis=0)
            hair=blend(hair,ref,fade(109.,167.,hair[...,0]))
            hair*=1.-.115*(1.-fade(.08,.33,np.minimum(side,1.-side)))[...,None]
            m=fade(-.98,1.03,v-first)*(1.-fade(-1.02,1.04,v-last))*(1.-fade(end-.9,end+.59,u))
            w=fade(base-.7,base+3.9,u)*(1.-fade(end+.5,end+5.7,u))
            w*=fade(first-5.2,first-1.45,v)*(1.-fade(last+1.45,last+5.2,v))
            gate=np.maximum(gate,w)
            strand=np.maximum(strand,m*w)
            colour=blend(colour,hair,m)
        amount=gate*(active>.0)
        result=blend(tile[...,:3].astype(float),colour,amount)
        tile[...,:3]=np.rint(np.clip(result,0.,255.)).astype(np.uint8)
        diff=int(np.any(tile!=c.raw[ix],axis=-1).sum())
        assert diff,(c.slot,eye,direction)
        c.raw[ix]=tile
        c.notes.append(dict(eye=eye,side=direction,texels=diff,locks=len(rows)))
    return c
