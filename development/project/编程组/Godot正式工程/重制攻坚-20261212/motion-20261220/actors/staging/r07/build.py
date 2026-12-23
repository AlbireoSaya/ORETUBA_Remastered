"""Three-file preflight for #57. No product writes or release sealing."""
from pathlib import Path
import collections, difflib, json, re, sys, zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import assemble as m
from assemble import A,F,D,I,ROOT,S,U,digest,sub,plug
from stage05 import donor_controls
from verify_views05 import pin,geometry,requests

H=I.parent/'speech'
TRIAL=H/'renderer/eyes/blinkwide57-scope.json'
STAGE=D/'r07dev'
FACE='motion/faces/face.gd'
SHADER='motion/faces/portrait.gdshader'
GUIDES='motion/faces/joins.json'
CHANGED={FACE,SHADER,GUIDES}
PRIOR='4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803'
ISSUE='df72547ae45c3bc5be8ecd818d2ae8126666868d1d4d18bf3b18085e86212de3'


def content(path,sha):
    raw=path.read_bytes()
    assert digest(raw)==sha,path
    return raw


def frozen():
    current=A/'seals/r06.json'
    arch=D/'versions/r06.zip'
    content(arch,'58b00e52979737ddd1fcbde719030840a40eba8464c0192b02651eb5cc77d01e')
    stamp=content(current,PRIOR)
    with zipfile.ZipFile(arch) as z:
        assert z.read('seals/r06.json')==stamp and len(z.namelist())==122
        for p in ('assemble.py','stage05.py','verify_views05.py','parts/hold.gdpart','parts/remap.gdshaderpart'):
            assert z.read(p)==(A/p).read_bytes(),p
        assert z.read('production.txt')==(A/'production.txt').read_bytes()
        archived={k:z.read('project/'+k)for k in json.loads(stamp)['files']}
        inputs=z.read('inputs.json')
    assert digest(inputs)=='6a48b791f45f7f306c2e9dd556798cb0c6c35124267c0a33c71cc892c9f1e43e'
    assert len(archived)==42 and {k:digest(v)for k,v in archived.items()}==json.loads(inputs)['project']
    assert all(digest(archived[k])==rec['sha256'] for k,rec in json.loads(stamp)['files'].items())
    return archived,inputs


def transform_face(raw):
    # Apply the already issued story registration and protected donor flow
    # to both versions, checking byte-for-byte equivalence on the baseline.
    s=raw.decode().replace('res://actor/face/face.gd','res://motion/actors/asuka/face.gd')
    s=sub(s,'const Portrait :=','const IO := preload("res://motion/asset_io.gd")\nconst Portrait :=')
    s=sub(s,'\t_original.call("setup",0)','\tif not _original.call("setup",0):\n\t\t_original.free()\n\t\t_original = null\n\t\treturn false')
    s=sub(s,'if reg.x > 0.0 and _blink_eyes == 2 and texture_size == native and ResourceLoader.exists(SHUT) and ResourceLoader.exists(FRINGE):',
          'var use_asuka := reg.x > 0.0 and _blink_eyes == 2 and texture_size == native\n\tvar shut: Texture2D = IO.small(SHUT) if use_asuka else null\n\tvar fringe: Texture2D = IO.small(FRINGE) if use_asuka else null\n\tif shut and fringe:')
    s=s.replace('load(SHUT)','shut').replace('load(FRINGE)','fringe')
    return donor_controls(s.encode())


def transform_shader(raw,count):
    base=raw.decode()
    marker='#include "res://motion/faces/eyes.gdshaderinc"'
    header='#define WINGS_NATIVE_PORTRAIT\n'+plug('remap.gdshaderpart')
    s=sub(base,marker,header+marker)
    s=sub(s,'texture(TEXTURE,UV)','story_read(TEXTURE,UV)')
    s=sub(s,'texture(source,','story_read(source,',count)
    assert s.count('story_read(source,')==count and not re.search(r'\btexture\s*\(\s*(?:TEXTURE|source|src)\s*,',s)
    # Inverse check covers every donor coordinate, shader branch and profile.
    undo=sub(s,header,'').replace('story_read(TEXTURE,UV)','texture(TEXTURE,UV)').replace('story_read(source,','texture(source,')
    assert undo==base and 'motion_closed_map.yz' in s and 'motion_cover_map.yz' in s
    return s.encode()


def guide_stats(old,new,scope,roots):
    a,b=json.loads(old),json.loads(new)
    assert set(a)==set(b)==set(scope['projected']) and len(a)==942
    delta={}
    for key in a:
        if a[key]==b[key]:
            continue
        before,after=a[key],b[key]
        if isinstance(before,dict):
            assert set(before)==set(after)=={'guides','cover'} and before['cover']==after['cover']
            before,after=before['guides'],after['guides']
        dif=[]
        for side,(one,two) in enumerate(zip(before,after,strict=True)):
            assert len(one)==len(two)==7
            for track,(line,other) in enumerate(zip(one,two,strict=True)):
                assert len(line)==len(other)==49
                indices=[i for i,(x,y) in enumerate(zip(line,other)) if x!=y]
                if indices:
                    dif.append([side,track,indices])
        delta[key]=dif
    assert delta==scope['profile_indices'] and len(delta)==15 and set(delta)-roots=={'portrait:kur03g'}
    return {k:sum(len(i)for _,_,i in v)for k,v in delta.items()}


def stage():
    assert __debug__ and D.resolve().drive.upper()=='X:'
    base,inputs=frozen()
    scope=json.loads(content(TRIAL,ISSUE))
    prior=json.loads(content(H/'renderer/eyes/full02.json','0c8d071693eb677066753953e57d1ec454ceb033ef079738b67205bd6b1487a6'))
    assert set(scope['candidate'])==CHANGED and len(scope['preserved'])==8
    assert scope['formal']['inputs']==digest(inputs)
    for k,sha in scope['preserved'].items():
        path=(S if k=='motion/faces/voice.gd' else U)/'project'/k
        content(path,sha)
        assert scope['launch'][k]==sha
    old,new={},{}
    for k,v in scope['candidate'].items():
        old[k]=content(H/prior['candidate'][k]['source'],v['before'])
        new[k]=content(H/v['source'],v['after'])
        assert scope['launch'][k]==v['after'] and len(new[k])==v['bytes']
    assert transform_face(old[FACE])==base[FACE]
    assert transform_shader(old[SHADER],4)==base[SHADER]
    assert old[GUIDES]==base[GUIDES]
    delta={FACE:transform_face(new[FACE]),SHADER:transform_shader(new[SHADER],5),GUIDES:new[GUIDES]}
    files=base|delta
    assert len(files)==42 and {k for k in base if files[k]!=base[k]}==CHANGED
    # Check that the only face logic change is new selectors for the existing
    # socket and spectacles uniforms. A blink hold cannot affect the speech path.
    def edits(a,b):
        return [s for s in difflib.ndiff(a.decode().splitlines(),b.decode().splitlines()) if s[:2] in ('+ ','- ')]
    changes=edits(base[FACE],delta[FACE])
    assert changes==edits(old[FACE],new[FACE]) and all(s.startswith('+ ')for s in changes)
    assert all(x[2:].strip().startswith(('elif key ','elif _closed ','socket = ','_paint.set_shader_parameter(&"motion_spectacles"')) for x in changes),changes
    fixed=delta[FACE].decode()
    assert fixed.count('_hold_eyes()')==5 and 'Companion.requires_lid(story_id)' in fixed
    assert '_blink_eyes = 0' in fixed and 'if _blink_eyes else 0.0' in fixed
    assert '(_fringe_status == "held" or _joins.is_empty())' in fixed
    assert 'donor != required' in files['motion/faces/speech.gd'].decode()
    for tag in ('uniform ','#include '):
        assert [s for s in base[SHADER].splitlines()if s.startswith(tag.encode())]==[s for s in delta[SHADER].splitlines()if s.startswith(tag.encode())]
    assert base[SHADER].split(b'void fragment()')[1]==delta[SHADER].split(b'void fragment()')[1]
    assert b'!motion_glasses || box.z<=0.0' in delta[SHADER] and b'motion_blink <= 0.0 || motion_keep_open' in delta[SHADER]
    assert b'IO.region(' in files['motion/faces/companion.gd'] and b'IO.image(' not in fixed.encode()
    dep=json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))
    pack=json.loads(content(I/'resources/r02/pack.json',scope['formal']['pack']))
    assert pack['dependency_sha256']==scope['formal']['signature']
    windows=content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e')
    names=set(dep['roots'])
    assert len(names)==scope['formal']['roots']==1310
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert ip=='57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb'
    assert rp=='fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4'
    people={}
    for k,v in identity.items():
        if '/profile-' in k:
            people.update(json.loads(v))
    assert all(people[k]['eligible'] for k in names)
    assert set(scope['affected'])&names==set(scope['formal']['applicable'])
    groups={name:sorted(set(scope[name])&names)for name in ('projected','native_cut','registered_lens','negative','projected_roof_calibration')}
    assert [len(q)for q in groups.values()]==[729,9,10,22,3]
    assert len(set(scope['formal']['applicable']))==748
    assert set(groups['projected']+groups['native_cut']+groups['registered_lens'])==set(scope['formal']['applicable'])
    assert not set(groups['negative'])&set(scope['formal']['applicable'])
    stats=guide_stats(base[GUIDES],delta[GUIDES],scope,names)
    supplies=json.loads(resources['motion/resources/index.json'])
    assert digest(resources['motion/resources/index.json'])==pack['index_sha256']
    required=requests(files,people,supplies)
    usage=required.pop('binding_pairs')
    assert required['checks']=={'mouth':821,'lid':754,'cover':152,'crown':4} and required['requests']==1731 and required['suppliers']==242
    assert all('lid' in usage[k] for k in groups['projected']+groups['registered_lens'])
    assert 'portrait:kur03g' in json.loads(windows) and all(tag=='mouth' for _,tag,_ in json.loads(windows)['portrait:kur03g'])
    checks=geometry(identity,people,usage,files)
    m.parse_all(delta)
    counts=collections.Counter()
    keyed=set(scope['formal']['applicable'])
    for k,v in identity.items():
        if '/source-' in k:
            series=json.loads(v)
            for _,rows in series['scenes'].items():
                for item in rows:
                    view=series['views'][item[3]]
                    if view[0] in keyed and not view[11]:
                        counts[view[6]]+=1
    return base,delta,{'mode':'offline_candidate_only','r06':PRIOR,'scope':ISSUE,'identity':ip,'resources':rp,
                       'unchanged_count':len(files)-len(delta),'project_files':len(files),'root_count':len(names),
                       'applicable':len(keyed),'groups':{k:len(v)for k,v in groups.items()},'guides':stats,
                       'samplers':{'registered_canvas':5,'primary_texture':1,'untouched_reference_maps':True},
                       'intersecting_source_rows':dict(counts),'donor_checks':required,
                       'primary_views':checks['primary_views'],'source_requests':checks['source_requests'],
                       'members':{name:{'old':digest(base[name]),'candidate':digest(data)}for name,data in delta.items()},
                       'face_insertions':len(changes),'source_inputs':digest(inputs)}


def preserve(path,raw):
    assert path.resolve().is_relative_to(D.resolve())
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw


def main():
    base,delta,report=stage()
    assert (A/'inputs.json').read_bytes() and digest((A/'inputs.json').read_bytes())==report['source_inputs']
    assert all((A/'project'/name).read_bytes()==data for name,data in base.items())
    for name,payload in delta.items():
        preserve(STAGE/'project'/name,payload)
    assert {k.relative_to(STAGE/'project').as_posix() for k in (STAGE/'project').rglob('*')if k.is_file()}==CHANGED
    receipt=(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    preserve(STAGE/'report.json',receipt)
    print(digest(receipt),report['members'])


if __name__=='__main__':
    main()
