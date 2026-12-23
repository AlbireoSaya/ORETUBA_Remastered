"""Local read-only measurements to register strand occlusion and corner coverage."""
from traces import *
def plot(slot,i,x0,y0,x1,y1,jump=1,n=9,owner=0):
    s=eye(slot,i,owner)
    print(s.tag,i,s.box)
    def symbols(a):
        r,g,b=np.moveaxis(a.astype(float),-1,0)
        return np.select([r<56,r<83,r<116,r<135,r<170,r<205,r<224,g<145,g<173,g<206,g<222,g<240],
                         ['#','X','@','+','o','x','*','!','/','-','.',','],default=' ')
    o=symbols(s.frames[0]); q=symbols(s.frames[n])
    print('    '+''.join(str(v//10%10) for v in range(x0,x1)))
    print('    '+''.join(str(v%10) for v in range(x0,x1)))
    for y in range(y0,y1,jump):
        print(f'{y:3d}',''.join(o[y,x0:x1]),'|',''.join(q[y,x0:x1]))
def line(s,y0,y1,step=1,x0=0,x1=None,cut=115,axis=0,n=9):
    def txt(v):
        a=np.where(np.diff(np.r_[False,v[x0:x1],False]))[0]+x0
        return ' '.join(f'{x}..{y-1}' for x,y in zip(a[::2],a[1::2]))
    for y in range(y0,y1,step):
        a=txt(s.frames[0,y,:,axis]<cut);b=txt(s.frames[n,y,:,axis]<cut)
        print(f'{y:03} {a:38} | {b}')
