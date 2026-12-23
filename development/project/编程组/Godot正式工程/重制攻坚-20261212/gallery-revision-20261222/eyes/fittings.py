"""Follow the original directional brush on each named eye.

Each row defines the actual cross-section at the last intact root and a
converging tip, in this specific 100% sample. A bend shifts the medial
outline and adjusts the two edge curvatures independently.
"""
import numpy as np
from fringe import Edge,eye_shot,fade,blend

class Brush(Edge):
    def __init__(self,k):
        super().__init__(k)
        self.cache={}
    def fit(self,eye,guide,gear=1.):
        if eye not in self.cache:
            self.cache[eye]=eye_shot(self.which,eye)
        frame=self.cache[eye]
        x0,y0,thick,x1,y1,*more=guide
        assert y0<y1
        bend=more[0] if more else -.08*(x1-x0)
        shape=more[1] if len(more)>1 else 1.
        bx,by,w,h=self.boxes[eye-1]
        nx=self.sx-bx
        ny=self.sy-by
        pad=8.+abs(bend)
        cols=np.flatnonzero((nx>min(x0,x1)-thick*.5-pad)&(nx<max(x0,x1)+thick*.5+pad))
        rows=np.flatnonzero((ny>y0-1.3)&(ny<y1+7.6))
        if not len(cols) or not len(rows):
            raise ValueError((self.which,eye,guide))
        ylevel,xlevel=np.meshgrid(ny[rows],nx[cols],indexing='ij')
        indices=np.ix_(rows,cols)
        tile=self.raw[indices].copy()
        orig=tile[...,:3].astype(float)
        alpha=tile[...,3]
        u=np.clip((ylevel-y0)/(y1-y0),0.,1.)
        path=x0+(x1-x0)*u+4.*bend*u*(1.-u)
        dist=xlevel-path
        # Separate short near-side hooks from longer rear tufts.
        extent=thick*.5*np.maximum(0.,1.-u)**shape
        side=dist/np.maximum(1.,extent)
        aa=max(.76,.57*(nx[1]-nx[0]))
        amount=(1.-fade(-aa,aa,abs(dist)-extent))
        amount*=1.-fade(y1-.76,y1+.8,ylevel)
        corridor=.57*thick+2.4
        gate=fade(y0,y0+min(4.1,(y1-y0)*.39),ylevel)
        gate*=(1.-fade(y1+.8,y1+5.6,ylevel))
        gate*=1.-fade(corridor-2.,corridor+1.,abs(dist))
        gate*=alpha>0
        if not (gate>.02).any():
            raise ValueError(('out',self.which,eye,guide))
        # The still hair is most faithful in the original colour drawing,
        # before the open ink merged with it. Use two root rows with local
        # lateral registration, preserving their dark and lit banks.
        p=frame[0].astype(float)
        off=np.clip(side,-.86,.86)*max(.32,.5*thick-1.03)
        def sample(step):
            row=max(0,int(y0-step))
            axis=x0+(row-y0)*(x1-x0)/(y1-y0)
            q=np.clip(axis+off,0.,p.shape[1]-1.0001)
            start=np.floor(q).astype(int)
            return blend(p[row,start],p[row,start+1],q-start)
        hair=sample(0)*.62+sample(2)*.38
        # Reject skin samples entering a root where it is thinner than
        # a source pixel. Use a coloured point of the same strand nearby.
        ya,xa=np.mgrid[:h,:w]
        candidates=np.hypot((xa-x0)/max(.65,.5*thick),.39*(ya-y0))
        light=(self.slot in (991,992,996,997,986,987,988,1068,663) or (self.slot==662 and eye>2))
        cap=186. if light else 122.
        safe=candidates+np.maximum(p[...,1]-cap,0.)*.076
        anchor=p[np.unravel_index(np.argmin(safe),safe.shape)]
        ref=anchor.copy()
        if ref[1]>cap+21.:
            raise ValueError(('anchor',self.which,eye,guide,ref))
        hair=blend(hair,ref,fade(cap,cap+37.,hair[...,1]))
        line=fade(.63,.98,abs(side))
        hair=hair*(1.-(.07 if light else .128)*line[...,None])
        # Construct the underlying complexion from the same source patch.
        # Sample on the skin side of the old contour, in a small disk.
        ok=(alpha>87)&(orig[...,0]>211)&(orig[...,1]>151)
        if ok.any():
            bank=orig[ok]
            scores=bank[:,1]+.24*bank[:,0]
            skin=np.median(bank[scores>=np.percentile(scores,48)],axis=0)
        else:
            r2=(nx[None,:]-x1)**2+(ny[:,None]-y1)**2
            valid=(self.before[...,3]>180)&(self.before[...,0]>218)&(self.before[...,1]>151)
            sel=np.unravel_index(np.argmin(np.where(valid,r2,np.inf)),r2.shape)
            if r2[sel]>2025.:
                raise ValueError(('skin',self.which,eye,guide))
            skin=self.before[sel][:3].astype(float)
        naked=fade(skin[1]-37.,skin[1]-4.,orig[...,1])
        back=blend(skin,orig,naked)
        attenuation=(1.-amount)*(1.-fade(.5,2.7,abs(dist)-extent))
        attenuation*=1.-fade(y1,y1+2.4,ylevel)
        back-=np.array([1.,5.,4.])*attenuation[...,None]
        pigment=blend(back,hair,amount)
        tile[...,:3]=np.rint(np.clip(blend(orig,pigment,gate*gear),0.,255.)).astype(np.uint8)
        modified=(tile!=self.raw[indices]).any(-1)
        if not modified.any():
            raise ValueError(('empty',self.which,eye,guide))
        self.raw[indices]=tile
        self.notes.append(dict(eye=eye,fit=guide,texels=int(modified.sum()),shade=skin.tolist(),hair=ref.tolist()))

# Distinct long and short fringe lines. The 192 rear actor is visible in
# the story asset only. The 663 story card has a different rendering pass.
GUIDES={
 (192,8548):{5:[(41.5,16,14,48,33,.45)],6:[(36,17,14,42,37,1.75)],7:[(19,20,19,37,44,1.3),(50,13,12,67,32,1.8)]},
 (652,29833):{1:[(16,57,26,46,96,3.8,.83),(12,90,13,36,118,2.4),(104,12,10,117,35,.6)],
                 2:[(41,27,31,60,72,2.8,.83),(90,16,10,94,37,.8),(137,12,27,155,43,1.5,.87),(173,29,10,180,51,1.9)]},
 (662,37442):{1:[(38,17,14,38,44,1.1),(90,18,19,81,41,-1.3)],2:[(37,14,13,28,34,1.2),(59,14,12,50,34,-.8),(80,19,14,67,41,.8)],
               4:[(32,13,7,27,32,1.2),(58.5,18,17,52,35,1.),(84,22,21,73,41,.2)]},
 663:{1:[(33,16,9,36,42,1.1),(85,14,9,88,29,.8)],2:[(62,14,7,59,30,.15),(99,13,14,93,39,.4)]},
 664:{1:[(38,16,12,32,39,-.8),(55,19,17,51,45,-1.4)],2:[(59,18,24,43,40,-1.),(87,25,13,77,49,-1.)]},
 683:{1:[(64,12,13,73,31,.6),(13,35,15,42,61,3.1)],2:[(40,16,23,47,52,-.4),(63,12,10,71,36,.8),(97,16,16,104,42,-1.1)]},
 948:{1:[(52,10,13,44,33,.4),(88,17,10,77,39,-.4)],2:[(70,17,18,52,41,.8),(92,26,21,75,55,.4)]},
 964:{1:[(135,15,21,158,50,.9),(27,83,25,57,122,3.5,.8),(17,119,11,37,146,3.)],
      2:[(60,26,18,69,64,.4),(86,19,11,92,48,.7),(140,21,21,146,49,2.6),(178,21,23,185,54,1.7)]},
 965:{1:[(142,13,13,153,40,1.5),(24,54,18,55,82,2.1,.86),(19,84,13,42,104,2.)],
      2:[(70,21,12,73,54,1.2),(140,17,11,145,44,1.4),(180,20,18,179,50,.35)]},
 1068:{1:[(63,20,35,77,62,2.6,.79),(91,16,23,110,49,3.,.8),(116,16,8,123,40,-.9)],
       2:[(68,30,13,60,61,.6),(85,29,13,79,60,-.7),(202,34,18,209,68,.3,.78)]},
 1089:{1:[(31,21,17,48,57,1.2,.89),(46,20,5,60,37,1.4),(60,17,21,82,42,.8,.91),(83,14,14,98,36,.8,.82)],
       2:[(18,24,18,43,55,1.8,.8),(39,17,4,55,32,.8),(60,15,20,84,36,1.3,.79),(82,14,28,96,43,2,.9),
          (105,16,8,103,35,.55),(120,17,4,118,36,.35),(134,18,13,132,38,.6)]},
 776:{1:[(55,12,14,48,37,-.7),(125,23,19,108,50,.75),(146,22,12,136,54,.65),(161,28,10,151,59,.6)],
      2:[(88,14,13,91,34,.8),(137,17,13,124,56,.5),(160,36,34,124,85,1.6,.7)]},
 777:{1:[(55,19,16,48,47,-.7),(130,24,22,121,63,2.4,.9),(155,26,15,141,57,.5),(182,33,14,169,68,.85)],
      2:[(98,19,28,84,58,2.8,.85),(130,23,10,121,51,.25),(146,32,11,133,70,.8),(168,47,32,141,100,1.6,.85)]},
 779:{1:[(44,18,12,57,44,1.9)],2:[(53,24,20,53,60,.65),(96,16,20,107,52,.6,.79),(117,15,10,108,50,.8)]},
 797:{1:[(37,37,40,62,96,3.,.88),(71,29,20,85,65,-1.6),(154,17,16,161,53,1.1)],
      2:[(49,37,24,50,81,-2.2,.81),(73,38,28,58,78,.3),(139,19,20,144,54,.8),(174,30,25,173,66,-1.8)]},
 798:{1:[(65,18,28,68,51,2.9,.76),(103,17,12,112,53,-.86)],2:[(20,20,10,27,42,1.3),(40,17,11,48,34,.7)]},
 889:{1:[(39,19,13,55,44,1.3),(63,14,19,82,34,.9)],2:[(36,21,17,47,56,.9),(52,19,9,64,41,.6),(84,9,11,96,31,1.2)]},
 910:{1:[(19,33,14,45,58,3.)],2:[(34,24,23,48,56,2.7),(53,13,14,65,38,.8)]},
 911:{1:[(18,35,15,41,60,2.6)],2:[(32,21,23,46,54,2.7),(54,14,14,65,38,.8)]},
 1134:{1:[(27,20,23,53,49,2.6,.85)],2:[(33,19,15,46,32,1.4),(57,14,10,68,29,1.1)]},
}
GUIDES[(663,37548)]={e:[(x-2,y-2,w,a-2,b-2,*tail) for x,y,w,a,b,*tail in v] for e,v in GUIDES[663].items()}

GUIDES.update({
 977:{1:[(34,20,21,59,37,1.4,.9),(18,34,18,41,56,1.3),(16,58,12,29,73,.9)],
      2:[(34,19,28,53,46,.9,.81),(10,34,22,32,65,1.7)],
      3:[(12,34,17,27,53,1.4)],
      4:[(21,24,20,46,49,1.5),(42,19,14,55,39,.76),(14,49,15,32,76,.8)]},
 981:{1:[(20,27,26,45,60,1.7,.76),(49,20,18,63,45,.84,.86)],
      2:[(50,22,21,63,51,.9,.82),(82,19,12,88,42,.53)],
      3:[(38,18,21,56,44,1.9,.87),(20,36,15,32,57,.9)],
      4:[(45,17,16,60,51,1.2),(64,19,13,76,45,.7),(92,17,17,103,41,.9)]},
 986:{1:[(65,17,16,54,36,.8)],2:[(82,15,14,56,35,1.2),(91,23,22,64,50,-1.4,.88),(110,27,15,80,57,.83)]},
 991:{1:[(58,17,17,51,44,1.1),(86,15,8,81,38,.9)],
      2:[(79,18,17,63,33,1.25),(112,23,17,95,53,-.78),(132,27,19,108,56,-.55,.88)]},
 992:{1:[(60,20,18,53,44,.53),(87,18,8,81,37,.8)],
      2:[(92,19,16,72,44,1.34),(118,27,22,89,60,-1.2,.87),(135,30,14,116,58,-.4)]},
 996:{1:[(123,25,19,108,60,-.95,.84),(148,37,14,130,79,-.78)],
      2:[(76,18,10,61,35,-1.),(94,21,19,77,53,-.9,.86)]},
 997:{1:[(116,24,17,107,48,.4)],2:[(78,15,11,62,35,.6)]},
 1090:{1:[(29,18,16,49,39,1.6,.84),(17,30,14,35,50,2.)],
       2:[(19,31,17,47,56,1.4,.89),(39,24,19,55,50,.8),(60,19,14,71,43,.6,.89)],
       3:[(45,14,15,64,32,.8)],4:[(49,16,8,57,34,.2)]},
 1094:{1:[(60,19,11,59,38,.3),(81,17,8,80,37,.38)],
       2:[(74,19,22,52,45,.6,.9),(94,20,11,73,43,.9)],
       3:[(32,17,8,28,36,.58),(87,22,14,94,54,-2.1,.76)]}
})
for next_card in (987,988):
    GUIDES[next_card]={1:GUIDES[986][1],2:[(x,y-2,w,a,b-2,*tail) for x,y,w,a,b,*tail in GUIDES[986][2]]}

def calibrate(k,old=None):
    b=Brush(k)
    if old is not None:
        assert b.key==old.key
        b.raw=old.raw
        b.notes=old.notes
    for eye,tufts in GUIDES[k].items():
        for tuft in tufts:
            b.fit(eye,tuft)
    return b