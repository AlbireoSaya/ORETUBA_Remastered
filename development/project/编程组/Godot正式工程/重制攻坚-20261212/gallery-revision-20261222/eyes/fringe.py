"""Re-fit the edge of each exposed lock on the existing per-card colour lookup.

Only the moving mask changes. Anchors and skin samples are selected in the
frozen QA crops. The exposed skin gradient and hair colours are never shared
between eyes. Coordinates in the tables below refer to the 100% viewport.
"""
import numpy as np
from reference import Card,eye_shot

def fade(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)

def blend(a,b,t):
    return a+(b-a)*t[...,None]

def curve(v,knots):
    return np.interp(v,*zip(*knots))

class Edge(Card):
    def edge(self,eye,box,skin,locks,*,feather=2.5,extend=False,opacity=1.,shift=(0.,0.),matte=None):
        """Fit the two sides separately. Preserve the gradients across a lock
        and the darker narrow edge. A smoothstep defines partial coverage at
        sub-texel width. Bright margins along a dark lock remain transparent.
        """
        bx,by,_,_=self.boxes[eye-1]
        bx-=shift[0]
        by-=shift[1]
        x0,y0,x1,y1=box
        sx=self.sx-bx
        sy=self.sy-by
        ix=np.flatnonzero((sx>=x0-3)&(sx<=x1+3))
        iy=np.flatnonzero((sy>=y0-3)&(sy<=y1+3))
        grid=np.ix_(iy,ix)
        dest=self.raw[grid].copy()
        present=dest[...,3]>0
        x,y=np.meshgrid(sx[ix],sy[iy])
        visible=eye_shot(self.which,eye)[0].astype(float)
        def sample(s,t):
            s=np.clip(s-shift[0],0,visible.shape[1]-1.001)
            t=np.clip(t-shift[1],0,visible.shape[0]-1.001)
            left=np.floor(s).astype(int)
            top=np.floor(t).astype(int)
            return blend(blend(visible[top,left],visible[top,left+1],s-left),
                         blend(visible[top+1,left],visible[top+1,left+1],s-left),t-top)
        # Local chart samples on clean cheek/lid to either side of the lift.
        colors=[]
        for px,py in skin:
            r2=(x-px)**2+(y-py)**2
            w=(r2<=6.8)&(dest[...,3]>128)&(dest[...,0]>=190)&(dest[...,1]>102)
            if not w.any():
                sub=(sx[None,:]-px)**2+(sy[:,None]-py)**2
                valid=(self.raw[...,3]>128)&(self.raw[...,0]>190)&(self.raw[...,1]>102)
                k=np.unravel_index(np.argmin(np.where(valid,sub,np.inf)),sub.shape)
                assert sub[k]<108.,(self.which,eye,box,px,py,sub[k])
                colors.append(self.raw[k][:3].astype(float))
            else:
                colors.append(np.median(dest[w,:3],axis=0))
        weights=np.stack([1./(58.+(x-px)**2+(y-py)**2) for px,py in skin],-1)
        surface=(weights@np.array(colors))/weights.sum(-1)[...,None]
        opacity_map=np.zeros_like(x)
        for lock in locks:
            # Each profile is (row, left contour, right contour).
            # A single termination row means a pointed end.
            p=lock
            yb,l,r=p[0]
            yt=p[-1][0]
            left=curve(y,[(v,a) for v,a,b in p])
            right=curve(y,[(v,b) for v,a,b in p])
            width=np.maximum(.1,right-left)
            v=np.clip((x-left)/width,0.,1.)
            aa=max(.73,.52*(sx[1]-sx[0]))
            m=fade(-aa,aa,x-left)*fade(-aa,aa,right-x)
            m*=fade(yb-2.,yb+.7,y)*(1.-fade(yt-.84,yt+1.12,y))
            centre=.5*(l+r)
            span=max(.08,.5*(r-l)-1.06)
            rgb=sample(centre+(2.*v-1.)*span,yb)
            mid=sample(centre,yb)
            # When two roots touch above the open brush, retain their
            # original variation but do not propagate a light gap downwards.
            rgb=blend(rgb,mid,fade(136.,203.,rgb[...,0]))
            side=1.-fade(.12,.38,np.minimum(v,1.-v))
            rgb=rgb*(1.-.107*side[...,None])
            if mid[0]>153 and self.slot not in (986,987,988,991,992,996,997):
                raise ValueError((self.which,eye,p[0],mid))
            # The slight cast shadow moves with the taper, not with the iris.
            shadow=(1.-m)*fade(-1.15,.6,x-left)*fade(-2.45,.6,right-x)
            shadow*=fade(yb,yt,y)*(1.-fade(yt-1.,yt+2.55,y))
            surface=surface-shadow[...,None]*np.array([2.,7.,6.])
            surface=blend(surface,rgb,m)
            opacity_map=np.maximum(opacity_map,m)
        amount=fade(x0,x0+feather,x)*fade(y0,y0+feather,y)
        amount*=(1.-fade(x1-feather,x1,x))*(1.-fade(y1-feather,y1,y))
        if matte is not None:
            amount*=matte(x,y)
        if not extend:
            amount*=present
        amount*=opacity
        # For soft charts a partly covered texel at the old wing has a
        # stored value below full coverage. Rebuild the guard from open art.
        orig=dest[...,:3].astype(float)
        if extend:
            orig=np.where(present[...,None],orig,sample(x,y))
            dest[...,3]=np.maximum(dest[...,3],np.rint(255.*amount).astype(np.uint8))
        filled=blend(orig,surface,amount)
        dst=np.uint8(np.clip(np.rint(filled),0,255))
        if extend:
            selected=amount>0.
            guard=np.zeros_like(selected)
            for a in (-1,0,1):
                for b in (-1,0,1):
                    guard|=np.roll(selected,(a,b),(0,1))
            dst=np.where((selected|guard)[...,None],dst,dest[...,:3])
        dest[...,:3]=dst
        diff=(dest!=self.raw[grid]).any(-1)
        self.notes.append(dict(eye=eye,box=box,pixels=int(diff.sum()),strands=len(locks),
                               underpaint=np.rint(colors).astype(int).tolist(),extended=extend))
        self.raw[grid]=dest
        assert diff.any(),(self.which,eye,box)

def anchors(k,v=1):
    c=Edge(k)
    if k in [192,(192,8548)]:
        df=(0,0) if k==192 else (3,3)
        c.edge(1,(29,31,53,57),[(34,53),(50,45)],
                [[(32,24.3,33.5),(40,32,37),(49.6,41.4,41.4)],
                 [(32,37,44.7),(42,40.3,46.1),(54,46.7,46.7)]],shift=df)
        c.edge(1,(52,18,82,43),[(57,36),(80,33)],
                [[(19,55,58),(28,58.4,60.2),(36.1,62.3,62.3)],
                 [(19,66.1,78),(28.1,70.2,78.6),(39,78.4,78.4)]],shift=df)
        df=(0,0) if k==192 else (3,2)
        c.edge(2,(29,24,47,56),[(45,46),(42,52)],
                [[(25,22,29.5),(39.6,26,30.9),(52.6,30.2,30.2)],
                 [(25,28.5,39.4),(40,33,41.4),(52,40,40)]],shift=df)
        c.edge(2,(46,17,69,41),[(48,36),(66,32)],
                [[(18,47.4,51.5),(28,50.3,53.5),(38.2,53.6,53.6)],
                 [(18,57.2,64.8),(27.3,60.4,65.1),(35.2,65.1,65.1)]],shift=df)
    if k in (195,196,197):
        df=(0,0) if k==195 else ((2,-7) if k==196 else (4,-7))
        # The old crescent goes above the moving mask at the nasal end.
        # Rebuild that small upper margin from both flanks of the clear skin.
        c.edge(1,(21,16,67,45),[(26,38),(43,30),(55,29),(53,42)],
               [[(17,19.,27.),(27,27.9,34.1),(37.2,38.,38.)],
                [(17,56.4,62.6),(28,61.8,65.7),(40,67.8,67.8)]],
               extend=True,shift=df,feather=3.6,
               matte=lambda x,y:fade(20.,26.,x-.11*(y-25.))*(1.-fade(60.,66.,x-.5*(y-24.))))
        c.edge(2,(22,18,78,47),[(30,43),(40,37),(55,38),(72,33)],
               [[(19,21,26.5),(33,27.5,32.),(44.8,34.4,34.4)],
                [(19,32.5,44.),(29,39.3,48.2),(40,47.9,47.9)],
                [(19,43,56.6),(31,49.4,57.9),(42,58.5,58.5)],
                [(19,65.7,71.1),(28,69.8,72.8),(32.7,73.7,73.7)]],
               shift=(df[0] if k!=197 else 0,0 if k==195 else -5),feather=3.3)
    if k==577:
        c.edge(1,(27,20,97,56),[(33,45),(52,37),(74,35),(91,49)],[
             [(21,31,44.5),(31,32,41.8),(43.5,30.1,30.1)],
             [(21,53.6,75.),(29,54.7,72),(40,58,62),(45.,59.,59.)],
             [(21,81.4,93.9),(33,82.8,93.3),(41.8,84.7,90.3),(52.3,86.,86.)]])
        c.edge(2,(35,19,106,59),[(45,42),(61,38),(81,50),(101,51)],[
             [(20,43,55.3),(31,44.6,52.2),(42.,42.7,42.7)],
             [(20,62,83.3),(31,65.7,83.4),(44.,72.3,79.),(53.,77.7,77.7)],
             [(20,89,101.2),(37,90.4,101.7),(56.,93.,93.)]])
        c.edge(2,(105,48,127,85),[(112,77),(106,62)],[
              [(49,110.9,127.7),(64,111.,123.2),(78.6,116.1,116.1)]],
              matte=lambda x,y:1.-fade(119.,126.,x+.28*(y-67.)))
        c.edge(3,(45,18,120,63),[(49,36),(68,37),(89,43),(102,51),(115,56)],[
              [(19,56.,64.5),(27.8,57.8,62.3),(35.7,59.3,59.3)],
              [(19,75.6,85.4),(30,77.2,83.4),(41,78.4,78.4)],
              [(19,92.6,100.4),(33.5,92.2,97.6),(46.7,93.1,93.1)],
              [(19,104.8,118.7),(37,105.3,113.1),(49.4,105.1,110.5),(61.5,106.8,106.8)]],
              matte=lambda x,y:1.-fade(114.,120.,x+.13*(y-39.)))
        c.edge(4,(76,26,121,78),[(79,51),(89,53),(89,65),(105,74)],[
             [(27,81.7,93.8),(37.,81.9,88.3),(49,78.8,78.8)],
             [(27,100.3,106.6),(37.,96.4,100.5),(49.8,88.9,88.9)],
             [(27,108.8,129.9),(43.,101.5,120.6),(59,94.,110.8),(73.,85.7,85.7)]],
             matte=lambda x,y:1.-fade(114.,120.,x+.49*(y-44.)))
    if k==578:
        c.edge(1,(15,38,49,84),[(43,59),(44,75)],[
             [(39,-1.6,24.),(53.,11.8,32.7),(67.4,24.4,39.4),(80.4,44.5,44.5)]],
             matte=lambda x,y:fade(16.,23.,x-.57*(y-54.)))
        c.edge(1,(28,18,99,62),[(46,47),(62,52),(76,49),(93,37)],[
             [(19,20.,58.),(31.2,32.5,65.3),(43.,46.,68.6),(55.,72.7,72.7)],
             [(19,65.,76.1),(31.6,74.8,85.6),(46.4,90.3,90.3)]],
             matte=lambda x,y:fade(29.,35.,x-.43*(y-31.))*(1.-fade(86.,94.,x-.78*(y-34.))))
        c.edge(2,(28,22,64,79),[(46,72),(57,67)],[
             [(23,17.,32.3),(43.,28.3,40.3),(58.,35.,44.8),(75.,45.5,45.5)],
             [(23,38.5,53.1),(41.,47.8,58.5),(61,61.2,61.2)]],
             matte=lambda x,y:fade(28.,34.,x-.52*(y-53.)))
        c.edge(2,(58,22,153,68),[(67,53),(90,48),(106,51),(132,51),(142,44)],[
             [(23,63.6,83.6),(38.,69.8,86.),(49.1,78.8,87.2),(60.,89.2,89.2)],
             [(23,88.6,95.3),(32.,92.1,97.7),(38.5,97.6,97.6)],
             [(23,97.9,123.5),(36.,104.4,125.6),(47.,113.6,127.),(61.,129.7,129.7)],
             [(23,128.8,149.),(35.,135.1,157.8),(51.,151.6,151.6)]],
             matte=lambda x,y:fade(58.,63.,x-.13*(y-35.))*(1.-fade(142.,153.,x-.59*(y-34.))))
    return c