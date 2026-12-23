"""Audit the blue hair contour in 100% Godot captures, without rendering.

Probe x=675..736 of the 1920 x 1080 presentation, between ear and iris.
The darkest blue contour is observable here even where eyelash colour is
similar in luminance. It measures the *visible blue component* of a tip,
not the position of the entire fine outline. Inspect captures for shape.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import load_capture, frozen, G, re, np
from PIL import Image

def grab(filename):
    with Image.open(filename) as im:
        assert im.size==(1920,1080),filename
        return np.asarray(im.crop((675,519,737,592)).convert('RGB'),dtype=np.int16)

def tip(im):
    r,_,b=im.transpose(2,0,1)
    y,x=np.where((b-r>12)&(r<127))
    return float(np.mean(x[y==y.max()])+675),int(y.max()+519)

def records(labels):
    combinations={}
    for label in labels:
        f,items,rev=load_capture(label)
        for name,q in items.items():
            slot={'KOB27':613,'KOB27A':614,'KOB27B':615}[name.split('_')[0]]
            assert q['returned'] and q['zoom']=='100%'
            if not q['plot']:
                assert q['unbound'] and q['mode_off']=='original'
            states=[p['state'] for p in q['phases'][:5]]
            expected=[0]*5 if slot==614 else [0,.5,1,.68,0]
            assert [round(s['channels'][0]['closure'],2) for s in states]==expected
            assert all(s['eyes']==(0 if slot==614 else 2) for s in states)
            original=grab(f/(name+'-original.png'))
            captures=np.stack([grab(f/(name+f'-p{n:02}.png')) for n in range(5)])
            if name in combinations:
                assert q['original']==combinations[name][-1]
            tx,ty=zip(*map(tip,captures))
            ox,oy=tip(original)
            # The narrow strip crosses the rim of the ear previously painted
            # over by skin at half-close. Hold it still on the paired card.
            rim=captures[:,35:63,10:21]
            drift=int(np.max(abs(rim-rim[0])))
            assert max(ty)<oy and max(tx)<ox
            combinations[name]=(label,rev,name,slot,round(ox,2),oy,
                round(min(tx),2),round(max(tx),2),min(ty),max(ty),drift,q['original'])
    return combinations

if __name__=='__main__':
    argv=list(sys.argv[1:])
    save=argv.pop()[7:] if argv[-1].startswith('--save=') else ''
    evidence=records(argv)
    data=['capture\teyes_version\ttag\tslot\toriginal_blue_end_x\toriginal_blue_end_y\tmin_x\tmax_x\tmin_y\tmax_y\trim_delta\toriginal_sha']
    for k in sorted(evidence):
        print(evidence[k][:-1])
        data.append('\t'.join(map(str,evidence[k])))
    if save:
        assert re.fullmatch('[a-z0-9-]+',save)
        assert len(evidence)==7
        body=('\n'.join(data)+'\n').encode('utf-8')
        print(save,frozen(G/'verification'/(save+'.tsv'),body))
