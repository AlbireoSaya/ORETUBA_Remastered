"""Recalculate the visible step at the right temple with the moving mesh."""
from __future__ import annotations
import argparse
from plan import V,U,EV,sha,read,records,pack,checked,dump,native,signed,json,block
from evidence import prepare,samples,np
from coordinates import Eye
from review import load

def pixel_proof(write=False):
    rows,cards,_=pack()
    subset,manifest=load('D')
    item=next(r for r in subset if r['n']==185 and r['person']==0)
    assert item['rect']==[734,262,502,356] and item['seen']==[7,8,17,18]
    c=cards[rows[184]['id']]
    e=Eye(c,0,1,'art')
    _,basis,coeffs=prepare(c)
    base=e.e
    assert base['weight']==24 and base['style']==5 and base['lo']==382 and base['hi']==582
    shaders=(U/'revisions/18/paper.gdshader').read_text('utf8').splitlines()
    cutoff='if(y>curve.z+border*.96)'
    line_number=next(j+1 for j,line in enumerate(shaders) if cutoff in line)
    threshold=.96*min(3.8,max(1.1,.23*base['weight']))
    result=[]
    for version in (17,19):
        folder,probe,doc,shots,state=signed(version)
        take=next(z for z in shots if z['n']==185)['film'][0]
        rule=json.loads(block((U/f'revisions/{version:02d}/surface.gd').read_text('utf8')))[item['sha256']]['1']
        assert 'floor' not in rule
        for k in (0,7,8,10,17,18):
            tick=take['samples'][k]
            raw=native(folder,probe,tick,tick['file'][:-4],(502,356))
            parameters=np.concatenate(list(samples(np.array([tick['t']]),coeffs)),axis=1)
            e.movement=(parameters@basis.reshape(len(basis),-1)).reshape(2,121,161).transpose(1,2,0)
            scan=[]
            for y in (277,278,279,280):
                band=raw[y,370:415]
                # Strictly local light-colour edge. Not a global semantic classifier.
                bright=np.where((band[:,0]>220)&(band[:,1]>180)&(band[:,2]>140))[0]
                last=370+int(bright.max()) if bright.size else None
                x0,y0=394+item['rect'][0],y+item['rect'][1]
                x,y_chart=e.local([x0+.5,y0+.5])
                u=(x-base['lo'])/(base['hi']-base['lo'])*16
                i=int(u)
                z=(1-(u-i))*base['line'][i][2]+(u-i)*base['line'][i+1][2]
                scan.append(dict(y=y,rightmost_rgb_edge=last,xy=[x0,y0],rgb=raw[y,394].tolist(),
                    eye_local=[round(float(x),4),round(float(y_chart),4)],
                    y_minus_lower=round(float(y_chart-z),4),beyond_gate=bool(y_chart-z>threshold)))
            if k in (7,17,18):
                start=2 if k==7 else 1
                assert scan[start]['rightmost_rgb_edge']-scan[start+1]['rightmost_rgb_edge']>=10
                assert not scan[start]['beyond_gate'] and scan[start+1]['beyond_gate']
            result.append(dict(version=version,tick=k,t=tick['t'],closure=tick['closure'],png=tick['png'],scan=scan))
    for a,b in zip(result[:6],result[6:],strict=True):
        assert a['scan']==b['scan'] and a['t']==b['t'] and a['tick']==b['tick']
    envelope=dict(inspection=manifest['label'],n=185,id=item['id'],person=0,eye=1,
        issue='右外睫尾下方局部肤色跨过侧发。07 的局部 279 至 280 行、17 和 18 的 278 至 279 行有显著水平阶差。',
        context='17 与 19 两组同位置重现。失败依据为原比例可见边缘及实际采样色差。逆算着色器阈值只定位原因，不作为唯一判据。',
        source='revisions/18/paper.gdshader',line=line_number,threshold=threshold,
        current_right=rule['right'],rect=item['rect'],samples=result)
    path=V/'spot185.json'
    if write:print(checked(path,dump([envelope])))
    else:assert path.read_bytes()==dump([envelope])
    print('n185',line_number,threshold,[(row['tick'],[z['rightmost_rgb_edge'] for z in row['scan']]) for row in result[6:]])
    return envelope

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    pixel_proof(p.parse_args().write)
