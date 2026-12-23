"""Read back the isolated or installed event override, including all closed-lash references."""
from __future__ import annotations
import argparse
from collections import Counter
import json
import math
import re
from agenda import U,P,BROWSER,read,sha
from evidence import pack
from recheck import sight
from roll import ART
from eyelashes import PAIRS

TOOLS=('paper.gdshader','surface.gd')


def audit(no=9,installed=False):
    expected=U/'revisions'/f'{no:02d}'
    source=P/'speech/project/motion/cg' if installed else expected
    hashes={k:sha(source/k) for k in TOOLS}
    assert hashes=={k:sha(expected/k) for k in TOOLS}
    if installed: assert set(p.name for p in source.iterdir())==set(TOOLS)
    rows,cards,_=pack()
    gallery=read(BROWSER)['cg']
    lookup=sight(rows)
    state=read(expected/'corrections.json')
    sampled=read(expected/'selection.json')
    assert sampled==list(range(1,243))
    keys={rows[n-1]['sha256']:n for n in state['eyes']}
    assert len(keys)==len(state['eyes'])
    assert sorted(keys.values())==[n for n,z in lookup.items() if z['verdict'] in ('issue','watch') and z['eyes']]
    runtime=(source/'surface.gd').read_text('utf8')
    shader=(source/'paper.gdshader').read_text('utf8')
    cfg=json.loads(runtime.split('const FINISH := ',1)[1].split('\n}',1)[0]+'\n}')
    diff=json.loads(runtime.split('const LASH_PAIR := ',1)[1].split('\n',1)[0])
    assert set(cfg)==set(keys)
    assert {int(k):v for k,v in state['closed_lash_pairs'].items()}==PAIRS
    assert len(diff)==len(PAIRS)
    for active,paired in PAIRS.items():
        first,second=rows[active-1],rows[paired-1]
        source_row=gallery[paired-1]
        assert first['size']==second['size'] and first['eyes'] and not second['eyes']
        assert cards[first['id']]['rect']==cards[second['id']]['rect']
        assert diff[first['sha256']]=={k:source_row[k] for k in ('id','file','sha256','eligible')}
    assert {q['sha256'] for q in rows}>=set(re.findall(r'[0-9a-f]{64}',runtime))
    assert 'cg_holds_paper' in shader and 'cg_has_lid' in shader
    assert 'card.get("sha256","")=="'+ART+'"' in runtime and rows[213]['sha256']==ART
    count=Counter()
    for checksum,recipe in cfg.items():
        n=keys[checksum]
        q=rows[n-1]
        eyes=[e for p in cards[q['id']]['people'] for e in p['eyes']]
        assert set(recipe)=={str(i) for i in range(q['eyes'])}
        for i,eye in enumerate(eyes):
            settings=recipe[str(i)]
            assert settings['code'] in (1,2,3,4,5)
            assert set(settings)<=set(('code','pad','top','floor','middle','left','right','keep','brow','brow_width','roots'))
            assert eye['style']!=8
            count['eyes']+=1
            count['title_pairs']+=int(n in PAIRS)
            count['title_manual']+=int(eye['style'] in (1,3,4,7,11,12))
            count['bounds']+=int('left' in settings or 'right' in settings)
            count['brow']+=int('brow' in settings)
            for j,(upper,ink,lower,line) in enumerate(eye['line']):
                top=settings.get('top',{}).get(str(j),upper)
                base=settings.get('floor',{}).get(str(j),lower)
                middle=settings.get('middle',{}).get(str(j),line)
                assert all(math.isfinite(v) for v in (top,ink,base,middle))
                assert top<=ink<=base and abs(middle-line)<=4,(n,i,j)
                count['coordinates']+=1
            for side in ('left','right','brow'):
                if side in settings:
                    points=settings[side]
                    assert len(points)==8 and all(math.isfinite(v) for v in points)
                    assert points[::2]==sorted(points[::2])
            assert len(settings.get('roots',[]))<=5
            assert all(0<=k<len(eye.get('fringe',[])) for k in settings.get('keep',[]))
    assert count['eyes']==415 and count['coordinates']==7055
    return {'revision':no,'files':hashes,'eligible':len(rows),'patches':len(keys),'paired_cards':len(diff),
            'paper':'cg:yy_02',**dict(count)}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--version',type=int,default=9)
    cli.add_argument('--installed',action='store_true')
    args=cli.parse_args()
    print(json.dumps(audit(args.version,args.installed),sort_keys=True))

