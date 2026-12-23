"""Check edit isolation on the effective generic shaders, without invoking Godot."""
from pathlib import Path
import re
import sys
import json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import source as b
from imports import prior
from profiles import NEW
from donors import PAIRS
import concert

def verify(revision):
    checker=prior()
    m=b.load(b.HERE/revision/'manifest.json')
    d=b.load(b.HERE/revision/'delta.json')
    assert d['version']==revision==m['version']
    root=b.OUT/revision/'project'
    current={k:(root/k).read_bytes() for k in m['files']}
    assert all(b.sha(current[k])==m['files'][k] for k in current)
    client=b.F|current
    M=b.PREFIX
    cards=json.loads(client[M+'index.json'])['items']|json.loads(client[M+'lids.json'])
    allslots={0,*b.mapping}|{int(x.get('iris_slot',0)) for x in cards.values()}
    assert 994 in allslots
    authorized={int(k) for k in d['eyes']}|set(PAIRS)|NEW
    assert 994 not in authorized and authorized.isdisjoint(b.static)
    old=b.F[M+'iris.bin']
    updated=client[M+'iris.bin']
    for key,entry in cards.items():
        if entry.get('iris_slot',0) in authorized:
            continue
        assert entry==b.cards[key],key
        if 'iris_patch' in entry:
            patch=entry['iris_patch']
            s=patch['offset'];e=s+patch['bytes']
            assert old[s:e]==updated[s:e]
    report={}
    for program in ['soft_lids','paper','basic','paired','custom','plain']:
        k=M+program+'.gdshader'
        base=b.F[k].decode()
        now=client[k].decode()
        assert 'void vertex()' in base and 'void vertex()' in now
        # The standing and body functions stop at the same first post-vertex declaration.
        start=base.index('void vertex()')
        end=checker.match_end(base,base.index('{',start),'{','}')
        assert now[:end]==base[:end],program
        if program=='plain':
            before=base.split('void fragment()',1)[1]
            assert checker.simplify(before,0)=='{ COLOR = texture(TEXTURE,UV); }'
            after=now.split('void fragment()',1)[1]
            generic='{ vec4 shown=texture(TEXTURE,UV); vec2 art=UV*vec2(800.,600.); COLOR=shown; }'
            changed={s for s in allslots if checker.simplify(after,s)!=generic}
            assert changed=={614}
        else:
            head,body,end=checker.source_box(program,base)
            top,edited,tail=checker.source_box(program,now)
            if program=='paired':
                # The new paired-wing predicate is the only change to generic
                # eye bounds. Inactive slots see the exact old X limit.
                cond='bool right_wing=(iris_slot==912 || iris_slot==914 || iris_slot==915) && i==1 && px.x>681.;'
                bound='x>bounds.y+(right_wing?7.3:0.)'
                assert edited.count(cond)==edited.count(bound)==1 and edited.count('right_wing')==2
                edited=edited.replace(cond,'').replace(bound,'x>bounds.y')
                assert top.split('vec3 tucked_rest(',1)[0].strip().replace('original_patch','from_patch')==head.split('vec3 paired_eye(',1)[0].strip()
                wrapper=top.split('vec4 from_patch(',1)[1].split('vec3 tuck_side(',1)[0]
                assert checker.simplify(wrapper,0)=='vec2 px) { vec4 value=original_patch(px); return value; }'
            else:
                assert head==top
            left=end.split('void fragment()',1)[1]
            right=tail.split('void fragment()',1)[1]
            changed={s for s in allslots if checker.simplify(left,s)!=checker.simplify(right,s) or checker.simplify(body,s)!=checker.simplify(edited,s)}
        report[program]=sorted(changed)
        assert changed<=authorized,(program,changed-authorized)
    assert {i for values in report.values() for i in values}<=authorized
    surface=client[M+'surface.gd'].decode()
    shaders=json.loads(re.search(r'^const PERF_CARD := (.*)$',surface,re.M)[1])
    gallery=json.loads(client[M+'links.json'])['gallery']
    assert len(shaders)==6
    aliases={s for s,key in b.picture.items() if key in gallery and cards[gallery[key]['id']]['sha256'] in shaders}
    assert aliases==concert.CLOCKS.keys()
    assert all(994 not in a for a in report.values())
    print(revision,'generic shader branch comparison',len(allslots),'slots, no changes outside request')
    print({family:len(slots) for family,slots in report.items()},'specials',sorted(aliases))
    print('sha256',b.sha(b.pack(report)))
if __name__=='__main__':
    assert re.fullmatch('r[0-9]{2}',sys.argv[1])
    verify(sys.argv[1])
