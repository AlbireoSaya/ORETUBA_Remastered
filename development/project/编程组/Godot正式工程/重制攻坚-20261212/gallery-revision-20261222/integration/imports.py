"""Apply an eyes/rNN overlay in the coordinate space of sweep16."""
from collections import defaultdict
from pathlib import Path
import importlib.util
import source as b

def prior():
    path=b.D/'eyelids-20261222/integration/scope.py'
    assert b.sha(path.read_bytes())=='18878ee91e9b12d1ff35e88d9993fbff1d9a3e83ac10ea9d42b28cef5668d91c'
    spec=importlib.util.spec_from_file_location('iris_scope',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def eyes(revision,cards,links,out,sources):
    root=b.P/'eyes'/revision
    sub=root.relative_to(b.P).as_posix()+'/'
    binary=b.T/sub/'project'/b.PREFIX/'iris.bin'
    raw=binary.read_bytes()
    changes=b.load(root/'edits.json')
    tiles=b.load(root/'patch.json')
    proof=b.load(root/'checks.json')
    assert proof['revision']==revision and proof['baseline']=='sweep16'
    for t in ('checks','edits','patch'):
        sources[sub+t+'.json']=b.sha((root/(t+'.json')).read_bytes())
        if t!='checks':
            assert sources[sub+t+'.json']==proof[t]
    sources[sub+'project/'+b.PREFIX+'iris.bin']=b.sha(raw)
    assert b.sha(raw)==proof['atlas']
    b.verify_atlas(raw,{k:{'iris_patch':p} for k,p in tiles.items()})
    atlas=b.PREFIX+'iris.bin'
    buf=bytearray(out[atlas])
    state=defaultdict(dict)
    allowed={s for s,r in b.scope.items() if r['本轮工作'] in ('精修','移发')} | {652,662,674}
    for key,ref in tiles.items():
        assert key in b.cards
        card=cards[key]
        slot=card['iris_slot']
        assert slot in allowed
        old=card['iris_patch']
        assert old|dict(offset=ref['offset'],digest=ref['digest'])==ref
        assert old['digest']!=ref['digest']
        at=old['offset']
        buf[at:at+old['bytes']]=raw[ref['offset']:ref['offset']+ref['bytes']]
        old['digest']=ref['digest']
        state[slot][key]=ref['digest']
    out[atlas]=bytes(buf)
    b.verify_atlas(out[atlas],cards)
    edits=defaultdict(list)
    claims=defaultdict(set)
    for item in changes:
        slots=set(item['slots'])
        assert slots and slots<=allowed
        for name in item['files']:
            assert name in proof['shaders'] and name.endswith('.gdshader')
            file=b.PREFIX+name
            old,new=[item[t].encode() for t in ('before','after')]
            assert old!=new and old and b.F[file].count(old)==1
            at=b.F[file].index(old)
            edits[file].append((at,at+len(old),new))
            claims[file].update(slots)
    checker=prior()
    for file,parts in edits.items():
        assert b.F[file]==out[file]
        prior_data=out[file]
        cursor=0
        data=bytearray()
        for start,stop,body in sorted(parts):
            assert start>=cursor,(file,start,cursor)
            data.extend(prior_data[cursor:start])
            data.extend(body)
            cursor=stop
        data.extend(prior_data[cursor:])
        out[file]=bytes(data)
        assert b.sha(data)==proof['shaders'][Path(file).name]
        program=Path(file).stem
        if program=='plain':
            assert claims[file]=={614}
            name=links['gallery'][b.picture[614]]['id']
            assert b.eyes(cards[name])==0
            cards[name]['iris_slot']=614
            state[614][program]=b.sha(data)
        else:
            # The three foreground tucks are allowed on open frames. Verify
            # their fragment dispatch separately from the eyes-only scope.
            if revision>='r05':
                head,x,rest=checker.source_box(program,prior_data.decode())
                top,y,tail=checker.source_box(program,out[file].decode())
                assert 'if(shut>.0001)' in tail
                if program not in ('basic','paired'):
                    assert top==head
                else:
                    assert head.split('void vertex() {',1)[1].split('}',1)[0]==top.split('void vertex() {',1)[1].split('}',1)[0]
                signatures=checker.signatures(program,prior_data,(head+y+rest).encode(),{0,*b.mapping})
                a=rest.split('void fragment()',1)[1]
                t=tail.split('void fragment()',1)[1]
                for n in {0,*b.mapping}:
                    live=checker.simplify(t,n)
                    if live!=checker.simplify(a,n):
                        assert n in claims[file],(file,n)
                        if n in {613,615}:
                            assert 'if(iris_slot=='+str(n)+') {texel.rgb=tuck_side(' in tail
                            active=top+tail.split('void fragment()',1)[0]+live
                        else:
                            active=live
                        signatures[n]=b.sha((active+signatures.get(n,'')).encode())
            elif program=='paper' and revision>='r04':
                head,x,rest=checker.source_box(program,prior_data.decode())
                top,y,tail=checker.source_box(program,out[file].decode())
                assert head==top and 'if(iris_slot==999 && i==0)' in tail
                assert checker.simplify(rest,0)==checker.simplify(tail,0)
                signatures=checker.signatures(program,prior_data,(head+y+rest).encode(),{0,*b.mapping})
                assert signatures.keys()==claims[file] and 999 in signatures
                signatures[999]=b.sha((tail+signatures[999]).encode())
            elif claims[file]&{613,615}:
                head,x,rest=checker.source_box(program,prior_data.decode())
                top,y,tail=checker.source_box(program,out[file].decode())
                assert 'if(shut>.0001)' in tail
                assert head.split('void vertex() {',1)[1].split('}',1)[0]==top.split('void vertex() {',1)[1].split('}',1)[0]
                fixed=613 if program=='paired' else 615
                assert 'if(iris_slot=='+str(fixed)+') {texel.rgb=tuck_side(' in tail
                assert checker.simplify(rest.split('void fragment()',1)[1],0)==checker.simplify(tail.split('void fragment()',1)[1],0)
                signatures=checker.signatures(program,prior_data,(head+y+rest).encode(),{0,*b.mapping})
                assert signatures.keys()<=claims[file] and signatures.keys()>=(claims[file]-{fixed})
                signatures[fixed]=b.sha((top+tail+signatures.get(fixed,'')).encode())
            else:
                signatures=checker.signatures(program,prior_data,out[file],{0,*b.mapping})
            assert signatures.keys()==claims[file],(file,signatures.keys()^claims[file])
            for slot,digest in signatures.items():
                state[slot][program]=digest
    assert set(proof['shaders'])=={Path(k).name for k in edits}
    return {str(k):b.sha(b.pack(v)) for k,v in state.items()}
