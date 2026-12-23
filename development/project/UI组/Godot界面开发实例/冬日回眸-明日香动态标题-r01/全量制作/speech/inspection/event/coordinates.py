"""Numerical eye coordinates on an approved original or forced-shoulder viewport.
No image I/O. local() and screen() both take and return (x,y), also Nx2 arrays.
The separate handoff rows store (y,x) pairs because x is a function of y.
"""
from __future__ import annotations
import argparse
from evidence import build,fit,prepare,np,math

class Eye:
    def __init__(self,card,actor,index,pose='high'):
        self.e=card['people'][actor]['eyes'][index]
        assert self.e['style'] in range(13) or self.e['style'] in (21,22)
        self.pos=np.array(self.e['origin'])
        self.metric=np.asarray(self.e.get('metric',[1,1]))
        self.scale=self.e['factor']
        a=self.e['angle']
        self.r=np.array([[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]])
        self.offset,self.wh=fit(card)
        self.zero=np.array(card['rect'][:2])
        self.span=np.array(card['rect'][2:])
        self.movement=np.zeros((121,161,2))
        if pose!='art':
            assert pose in ('high','half','shut','low')
            _,basis,_=prepare(card)
            self.movement=basis.reshape((-1,7,2,121,161))[:,:3].sum((0,1)).transpose(1,2,0)*(-1 if pose=='low' else 1)

    def displacement(self,p):
        cell=(p-self.zero)/self.span*[160,120]
        xy=np.floor(cell).astype(int).clip([0,0],[159,119])
        x,y=xy[...,0],xy[...,1]
        dx=(cell-xy)[...,0:1]
        dy=(cell-xy)[...,1:2]
        m=self.movement
        return m[y,x]*(1-np.maximum(dx,dy))+m[y+1,x+1]*np.minimum(dx,dy)+m[y,x+1]*np.maximum(0,dx-dy)+m[y+1,x]*np.maximum(0,dy-dx)

    def screen(self,xy):
        p=self.pos+(np.asarray(xy)@self.r)*self.scale/self.metric
        return self.offset+(p+self.displacement(p)-self.zero)/self.span*self.wh

    def local(self,xy):
        p0=self.zero+(np.asarray(xy)-self.offset)/self.wh*self.span
        p=p0
        for _ in range(22):
            new=p0-self.displacement(p)
            if np.max(abs(new-p))<.000001: break
            p=new
        return ((new-self.pos)*self.metric/self.scale)@self.r.T

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('n',type=int)
    cli.add_argument('actor',type=int)
    cli.add_argument('eye',type=int)
    cli.add_argument('--pose',default='high')
    cli.add_argument('--screen',action='store_true')
    cli.add_argument('points',nargs='*',help='Pairs of x,y separated by spaces')
    opt=cli.parse_intermixed_args()
    rows,cards=build()
    entry=rows[opt.n-1]
    assert entry['n']==opt.n
    win=Eye(cards[entry['id']],opt.actor,opt.eye,opt.pose)
    print(entry['id'],entry['sha256'],win.e['lo'],win.e['hi'],win.e['weight'])
    for pt in opt.points:
        x,y=[float(v) for v in pt.split(',')]
        print(pt, np.round(win.screen([x,y]) if opt.screen else win.local([x,y]),2).tolist())

