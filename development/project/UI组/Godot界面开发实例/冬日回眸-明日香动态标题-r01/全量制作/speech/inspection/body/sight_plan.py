"""Build the five read-only sight lists and the additional screenshot selector."""
from collections import defaultdict,Counter
import json
from measure import HERE, ROOT, read, roster, sha


def key(r): return tuple(r[f] for f in ('actor_id','outfit','camera','pose_id'))


def layout():
    rows,profiles,saved=roster()
    poses=defaultdict(list)
    for k,r in rows.items():poses[key(r)].append(k)
    by_id=defaultdict(dict)
    for label in ('parts02','peaks01','edges01'):
        path=ROOT/label
        data=next(iter(read(path/'probe.json')['details'].values()))
        assert data['ok']
        for filename,h in sorted(data['saved'].items()):
            if not filename.startswith('body-'):continue
            assert sha(path/filename)==h
            code,ms=filename[5:-4].rsplit('-',1)
            if ms in ('850','3700'):
                by_id['portrait:'+code].setdefault(ms,label)
    changed={'men02','lr201d','lr201f','chi01d'}
    out=[]
    for i,(group,variants) in enumerate(sorted(poses.items()),1):
        k=min(variants,key=lambda x:(-len(by_id[x]),x!='portrait:'+group[3],x))
        intro=rows[k]
        frames=[]
        for ms in ('850','3700'):
            prior=by_id[k].get(ms)
            label=prior if prior and k[9:] not in changed else 'parts03'
            frames.append(label+'/body-'+k[9:]+'-'+ms+'.png')
        out.append(dict(n=i,id=k,actor=intro['actor'],outfit=intro['outfit'],camera=intro['camera'],
            pose=intro['pose'],pose_id=group[3],members=variants,frames=frames))
    assert len(out)==341 and sum(len(x['members'])for x in out)==1667
    assert all(p in poses for p in map(key, rows.values()))
    assert {r['id'][9:] for r in out if r['id'][9:]in changed}==changed
    return out


def write_new(f,s):
    content=(s.rstrip()+'\n').encode('utf8')
    if f.exists():assert f.read_bytes()==content
    else:f.write_bytes(content)
    print(f.name,sha(f))


def save():
    plan=layout()
    location=HERE/'sight'
    location.mkdir(exist_ok=True)
    for n in range(5):
        a=n*68+min(n,1)
        b=(n+1)*68+1
        data={'part':f'{n+1:02d}','root':'临时/Wingless-FullMotion-20261219/speech/release',
              'rows':plan[a:b]}
        write_new(location/(data['part']+'.json'),json.dumps(data,ensure_ascii=False,indent=1))
    wanted={r['id']:[int(f.rsplit('-',1)[1][:-4])for f in r['frames'] if f.startswith('parts03/')]for r in plan}
    wanted={k:v for k,v in wanted.items()if v}
    print('ids',len(wanted),'frames',sum(map(len,wanted.values())))
    assert sum(map(len,wanted.values()))==580
    code='extends RefCounted\n## Reuse the existing landmarks captures before requesting another frame.\nconst WANTED := '
    code+='{\n'+',\n'.join('\t'+json.dumps(k)+': '+json.dumps(v) for k,v in wanted.items())+'\n}'
    code+='\n\n\nfunc keep(id: String, t: float) -> bool:\n\treturn WANTED.has(id) and roundi(t*1000) in WANTED[id]\n'
    write_new(HERE/'coverage.gd',code)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    save()
