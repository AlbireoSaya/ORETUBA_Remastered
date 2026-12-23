"""Recheck fixed landmarks and seven rapid-closing sequences in Godot crops."""
from pathlib import Path
from io import BytesIO
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas import digest, write
from evidence import receipt, sheet, tab, QA, COVER, TEMP, layers

REV = sys.argv[1]
assert __debug__ and sys.dont_write_bytecode
REL, SLOTS, DELTA = layers(REV)
BASE = {(int(r['slot']),r['uid']):r for r in tab(QA/'baseline.tsv')}
NOW = {(int(r['槽位']),r['剧情调用']):r for r in tab(COVER/(REV+'-定相变化.tsv'))}


def pair(n, eye, uid=''):
    key=(n,str(uid))
    a, b = BASE[key], NOW[key]
    path0, path1 = Path(a['folder']), QA/b['本轮批次']/'lids'
    x,sha1=sheet(path0,a['tag'],eye)
    y,sha2=sheet(path1,b['本轮标签'],eye)
    record=receipt(path1)[0][b['本轮标签']]
    assert np.array_equal(x[0],y[0])
    return x.astype(int),y.astype(int),record,dict(before=sha1,after=sha2,run=path1.parent.name,
                                                 tag=b['本轮标签'],eye=eye,uid=uid,slot=n)


def spots():
    q = []
    for n,e,u,v,uid in (
        (40,2,13,43,''),(41,2,13,43,''),(42,2,13,43,''),
        (180,1,127,178,''),(193,3,49,63,8557),(195,3,54,72,''),
        (196,1,59,88,9287),(196,2,95,75,9287),(201,1,74,69,11527),(201,2,85,71,11527),
        (547,1,32,136,''),(552,1,30,95,''),(552,2,65,149,''),(552,1,22,89,49093),(552,2,59,143,49093),
        (575,1,89,112,''),(575,2,119,88,''),(576,1,76,111,''),(576,2,119,79,''),
        (587,1,69,83,59301),(662,1,45,86,37442),(662,3,33,80,37442),(663,2,76,88,''),
        (664,2,49,101,37555),(670,1,46,124,''),(670,2,80,150,''),(672,2,99,126,''),
        (677,1,177,173,''),(683,2,108,91,''),(718,3,23,67,''),(719,2,44,90,''),
        (735,1,75,26,47613),(735,1,80,28,47613),
        (777,1,53,155,''),(777,2,72,178,''),(857,2,53,73,''),(859,2,45,69,63795),
        (892,1,42,87,''),(910,2,116,101,''),(931,4,53,91,''),(932,2,53,91,''),
        (948,1,31,76,''),(948,2,45,86,''),(964,2,33,118,''),(965,2,31,110,''),
        (967,2,160,82,''),(967,2,159,84,''),(978,1,38,56,''),(999,2,65,163,''),
        (1000,1,31,59,''),(1000,2,55,64,''),(1068,2,27,105,''),(1071,1,98,142,''),
        (1096,2,67,60,'')):
        a,b,_,info=pair(n,e,uid)
        info.update(x=u,y=v,old_rgb=a[:,v,u].tolist(),new_rgb=b[:,v,u].tolist())
        q.append(info)
        if n==735 and u==75:
            assert info['old_rgb']==info['new_rgb']
        if n in (193,195,196,201,547,552,575,576,587,662,663,664,670,672,683,
                 719,777,857,859,910,948,978,1000,1096):
            assert np.all(b[:,v,u]==a[0,v,u]) and a[9,v,u,2]<a[0,v,u,2]
            info['stable_glint']=True
        print(n,e,u,v,'B',a[[0,3,9],v,u,2],b[[0,3,9],v,u,2])
    return q


def slant(uid=''):
    # Distance from the former lower lash, measured in painting space.
    a,b,r,info=pair(935,1,uid)
    i,j,w,h=r['eyes'][0]['box']
    a0,b0,ww,hh,_,_=r['geometry']
    y,x=np.mgrid[:h,:w]+.5
    x,y=(x+i-a0)*800/ww,(y+j-b0)*600/hh
    t=np.where((x[0]>437)&(x[0]<467))[0]
    y0=np.argmin(abs(y[:,t]-(219.3+.55*(x[:,t]-431.))),axis=0)
    for phase in (3,4,9):
        values=[]
        for frame in (a[phase],b[phase]):
            jumps=[np.abs(np.diff(frame[v-2:v+4,u],axis=0)).max() for u,v in zip(t,y0)]
            values.append([float(np.median(jumps)),int(np.max(jumps))])
        info[str(phase)]=dict(old_median_max=values[0],new_median_max=values[1])
        if phase in (4,9):
            assert values[1][0] < values[0][0] and values[1][1]<=1
    return info


def dense():
    result=[]
    for slot in (546,547,550,552,575,576,1071):
        r=NOW[slot,'']
        key=r['本轮标签']
        for e in (1,2):
            tests=[]
            for run in ('dense00' if slot==552 else 'dense00x','dense08x' if slot==546 else 'dense04x'):
                path=QA/run/'lids'
                meta, manifest, cert=receipt(path)
                record=meta[key]
                assert [v[0] for v in record['phases_expected']]==['open','p14','p17','p20','p23','p26','p29','p32','p35','half','closed','r17','return']
                assert record['open']==record['return'] and record['r17']==record['p17']
                file=f'{key}-eye{e:02d}.png'
                _,_,w,h=record['eyes'][e-1]['box']
                raw=(path/file).read_bytes()
                assert digest(raw)==manifest[file]
                frames=np.asarray(Image.open(BytesIO(raw)).convert('RGB')).reshape(3,h,4,w,3)
                data=frames.transpose(0,2,1,3,4).reshape(12,h,w,3).astype('i')
                assert np.array_equal(data[2],data[-1])
                regular=pair(slot,e)[len(tests)]
                assert np.array_equal(data[[0,2,7,9,10,11]],regular[[0,2,3,4,9,11]])
                shift=np.abs(np.diff(data[1:9],axis=0)).sum(axis=(1,2,3)).tolist()
                tests.append(dict(run=run,certificate=cert,sheet=manifest[file],rgb_l1=shift,peak=max(shift)))
            print(slot,e,[v['peak'] for v in tests])
            assert tests[0]['peak']>tests[1]['peak']
            result.append(dict(slot=slot,eye=e,tag=key,baseline=tests[0],updated=tests[1]))
    return result


if __name__=='__main__':
    report=dict(base='blink05',revision=REV,skin=REL,spots=spots(),slant=[slant(),slant(74223)],dense=dense())
    if '--emit' in sys.argv:
        write(TEMP/REL/(REV+'-定点与密采.json'),report)
