"""Three natural intermediate samples for each animator, including signed reuse."""
from __future__ import annotations
import sys,hashlib,json
from pathlib import Path
from collections import Counter,defaultdict
V=Path(__file__).resolve().parent
EV=V.parent/'event'
sys.dont_write_bytecode=True
sys.path.insert(0,str(EV))
from agenda import sha,records,read,dump,RUNS,MASTER,ORDER,PINS,bounds
from recheck import pack,U,H,native,checked,signed,TAGS
from recapture import compile_probe
from eyelashes import runtime_probe,PAIRS
from series_report import compiled
from sequence import SERIES,smooth
from delta import block
from candidate_update import RUNTIME

assert __debug__ and EV==U and V.name=='eventcritical'
TICKS=(7,8,17)
CASE='event,filtered,critical-event,revision-20,range:1:242'
FROZEN='23917ad2b3963206e69b1fd5aedde9c83ea50412b81ca747619611941019a813'
CANDIDATE=V.parents[1]/'project/motion/cg'
TARGET=V/'revisions/20'
EXPECTED={f:val for f,val in zip(('surface.gd','paper.gdshader'),RUNTIME[18])}
TRIAL='eventtrial20'

def invariant():
    assert sha(EV/'freeze-r18.sha256')==FROZEN
    for line in (EV/'freeze-r18.sha256').read_text('utf8').splitlines():
        value,name=line.split('  ',1)
        path=EV.parents[1]/name
        assert path.resolve().is_relative_to(EV.parents[1]) and sha(path)==value,path
    assert {p.name:sha(p) for p in CANDIDATE.iterdir()}==EXPECTED
    assert sha(EV/'events-r18.jsonl')=='2775fc933d43615e473339600ebd19dacb75ce1c56f27c5141fe759d8749624e'

def existing():
    reuse={}
    for trial in (15,19):
        archive,summary=compiled(trial)
        src=EV/f'revisions/{trial:02d}'
        raw=json.loads(block((src/'surface.gd').read_text('utf8')))
        active=json.loads(block((CANDIDATE/'surface.gd').read_text('utf8')))
        assert sha(src/'paper.gdshader')==EXPECTED['paper.gdshader']
        assert (src/'surface.gd').read_text('utf8').replace(block((src/'surface.gd').read_text('utf8')),'')==(CANDIDATE/'surface.gd').read_text('utf8').replace(block((CANDIDATE/'surface.gd').read_text('utf8')),'')
        for key,item in archive.items():
            assert key not in reuse and raw.get(item['sha256'])==active.get(item['sha256'])
            reuse[key]=(trial,item)
    return reuse

def roster():
    invariant()
    rows,cards,_=pack()
    ledger=records(U/'events-r18.jsonl')
    reuse=existing()
    subjects=defaultdict(list)
    notes=[]
    for q,old in zip(rows,ledger,strict=True):
        n=q['n'];mid=q['id'];card=cards[mid]
        assert old['n']==n and old['id']==mid and old['asset_sha256']==q['sha256']
        for w in q['windows']:
            who=w['person'];person=card['people'][who]
            eye_bounds=[bounds(card,eye,0) for eye in person['eyes']]
            left,top,right,bottom=w['box']
            mar=min(min(x-left,y-top,right-X,bottom-Y) for x,y,X,Y in eye_bounds)
            assert mar>=20,(n,who,mar)
            assert len(eye_bounds)==len(w['eyes'])>0
            rect=[left,top,right-left,bottom-top]
            onset=1.02+1.16*who+.37*float(person['phase'])
            if (n,who) in reuse:
                trial,archive=reuse[n,who]
                assert archive['window']==rect and abs(archive['onset']-onset)<1e-6
                assert archive['id']==mid and archive['sha256']==q['sha256']
            else:
                trial=20;subjects[n].append(who)
            notes.append(dict(n=n,id=mid,sha256=q['sha256'],person=who,eyes=list(range(len(eye_bounds))),
                rect=rect,active_box=eye_bounds,margin=mar,source=trial,group=q['batch'],
                original_grade=old['final']['verdict'],onset=onset))
    numbers=set(subjects)
    paired={a:b for a,b in PAIRS.items() if a in numbers}
    assert paired=={78:79,133:134}
    assert len(notes)==221 and len({(r['n'],r['person']) for r in notes})==221
    assert sum(len(r['eyes']) for r in notes)==419
    assert Counter(r['source'] for r in notes)=={15:12,19:6,20:203}
    assert Counter(r['group'] for r in notes)==dict(A=64,B=54,C=49,D=54)
    assert len(subjects)==161 and set(subjects).isdisjoint(paired.values())
    assert Counter(r['source'] for r in notes for i in r['eyes'])=={15:23,19:11,20:385}
    return rows,notes,dict(subjects),paired

def setup(write=False):
    rows,notes,subjects,paired=roster()
    selection=sorted(set(subjects)|set(paired.values()))
    script=runtime_probe(compile_probe(selection),paired,rows).decode()
    before=script.split('func frame(',1)[0]
    after='func run(host:SceneTree)'+script.split('func run(host:SceneTree)',1)[1]
    part=SERIES.replace('@SUBJECTS@',json.dumps(subjects,sort_keys=True))
    assert part.count('for frame_index in 30:')==1
    part=part.replace('for frame_index in 30:','for frame_index:int in [7,8,17]:')
    guard='\tvar cards_sha:=FileAccess.get_sha256("res://motion/cg/index.json")'
    guards='\n'.join('\texpect(FileAccess.get_sha256("res://motion/cg/'+k+'")=="'+v+'","approved cg '+k+'")' for k,v in EXPECTED.items())
    assert guard in after
    after=after.replace(guard,guards+'\n'+guard)
    after=after.replace('total==REFERENCE.size(),','total==REFERENCE.size() and shots==609,')
    assert 'shots==609' in after and 'in [7,8,17]' in part
    files={TARGET/'candidate.gd':(before+part+'\n'+after).encode(),TARGET/'selection.json':dump([selection]),
           V/'roster.jsonl':dump(notes)}
    if write:TARGET.mkdir(parents=True,exist_ok=True)
    for p,data in files.items():
        if write:print(p.name,checked(p,data))
        else:assert p.read_bytes()==data
    return rows,notes,subjects,paired

if __name__=='__main__':
    setup(True)
