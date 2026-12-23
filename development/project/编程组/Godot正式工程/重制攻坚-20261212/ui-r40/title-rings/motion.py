"""Measure the change in angle of the dark portion of each native ring."""
from PIL import Image
import numpy as np
from build import v
from math import atan2
import json,sys
revision,prefix=sys.argv[1:]
result={}
for case in ('empty','saved'):
    folder=v.RUNS/(v.name(prefix)+'-'+case)
    assert json.loads((folder/'launch.json').read_bytes())['pck']==v.candidate(revision)[1]
    im=[np.asarray(Image.open(folder/(k+'.png')).convert('RGB')).astype('int16') for k in ('dual','rotate','ready')]
    assert im[0].shape==(1080,1920,3)
    samples=[]
    for cx in (384,576):
        x,y=np.meshgrid(np.arange(1920)-cx,np.arange(1080)-866)
        mask=(x*x+y*y>12**2)&(x*x+y*y<19**2)
        vals=[]
        for i in (0,1):
            strength=np.clip(im[2][mask,0]-im[i][mask,0],0,255)**1.5
            m=np.array([sum(strength*x[mask]),sum(strength*y[mask])])/sum(strength)
            vals.append(float(np.degrees(atan2(m[1],m[0]))))
        change=(vals[1]-vals[0])%360
        samples.append(dict(degrees=vals,change=change,changed_pixels=int(np.sum((abs(im[1][mask]-im[0][mask])).max(axis=-1)>16))))
    assert all(m['changed_pixels']>45 and 5<m['change']<350 for m in samples)
    assert abs(samples[0]['change']-samples[1]['change'])>2
    result[case]=samples
print(result)
v.emit(v.RUNS/v.name(revision)/'motion.json',result)
