"""Freeze the exact real-window observations for this branch only."""
from screens import *
from pin import verify

def verify_preserved(version):
    root=T.parent/'integration'/version/'project/motion/events'
    manifest=load(P/'integration'/version/'manifest.json')
    def checked(name):
        b=(root/name).read_bytes()
        assert sha(b)==manifest['files']['motion/events/'+name]
        return json.loads(b)
    old=json.loads(payload('links.json'))
    new=checked('links.json')
    updated=checked('index.json')['items']|checked('lids.json')
    retained=(778,934,1069)
    count=0
    for r in base['configs']:
        if r['slot'] not in selected+retained:continue
        if r['slot'] in retained:
            assert r['mode']=='breath' and cards[r['card']]==updated[r['card']]
            count+=len(r['positions'])
        for k in r['positions']:
            a=old[r['source']][str(k)]
            b=new[r['source']][str(k)]
            assert a==b and r['card']==b['id'] and r['mode']==b['mode']
    assert count==7
    print('stable gallery and plot links. Original expressions retained at',count,'entries')

def read_one(suite,version,delta):
    assert suite.isalnum()
    p=T.parent/'qa'/suite
    f=p/'lids'
    run=load(p/'run.json')
    done=load(p/'complete.json')
    obs=load(f/'result.json')
    assert done['run']==sha((p/'run.json').read_bytes()) and done['exit']==0
    assert done['receipt']['result.json']==sha((f/'result.json').read_bytes())
    assert obs['ok'] and not obs['errors'] and obs['pin']==run['pack']
    assert run['version']=='rev'+version[1:]
    ticket=T.parent/'release'/run['version']/'delta.json'
    release=load(ticket)
    assert sha(ticket.read_bytes())==run['delta']
    assert release['integration_delta']==delta and release['pck']==obs['pin']
    assert release['manifest']==sha((P/'integration'/version/'manifest.json').read_bytes())
    assert run['kind'] in ('gallery','story')
    kind=run['kind']
    evidence={}
    for n in selected:
        c=Card(n)
        link=c.gallery if kind=='gallery' else c.plot
        tags=[tag for tag,d in obs['samples'].items() if d['name']==c.key]
        if not tags:continue
        assert len(tags)==1
        tag=tags[0]
        meta,frames,pack=images(suite,c,link)
        old,original,org_pin=images(kind+'00a',c,link)
        assert org_pin==pin and old['pose_time']==meta['pose_time']
        assert len(frames)==len(c.eyes)
        assert meta['shader'].split('/')[-1].split('.')[0] in link['programs']
        assert meta['open']==old['open']==meta['return']
        photos=[]
        for i,(frame,before) in enumerate(zip(frames,original)):
            name=tag+f'-eye{i+1:02d}.png'
            digest=sha((f/name).read_bytes())
            assert digest==done['receipt'][name]
            assert np.array_equal(frame[0],before[0])
            assert np.array_equal(frame[10],frame[5]) and np.array_equal(frame[11],frame[2])
            assert not np.array_equal(frame[0],frame[9])
            photos.append(digest)
        evidence[n]=dict(config=link['config'],tag=tag,shader=meta['shader'].split('/')[-1],
                         kind=kind,source=link['sha'],eyes=photos)
    assert evidence
    return obs['pin'],done['receipt']['result.json'],evidence

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for k in ('version','details','eyes'):cli.add_argument(k)
    cli.add_argument('suites',nargs='+')
    cli.add_argument('--emit',action='store_true')
    options=cli.parse_args()
    result=verify(options.version,options.details,options.eyes)
    verify_preserved(options.version)
    m=load(P/'integration'/options.version/'manifest.json')
    delta=m['delta_sha256']
    rows=[]
    packs=set()
    covered=set()
    for name in options.suites:
        pack,digest,tests=read_one(name,options.version,delta)
        packs.add(pack)
        print(name,len(tests),sum(len(d['eyes']) for d in tests.values()))
        for slot,value in tests.items():
            covered.add((slot,value['kind'],value['shader'].split('.')[0]))
            for i,eye in enumerate(value['eyes']):
                rows.append([slot,value['kind'],value['config'],value['shader'],name,
                             value['tag']+f'-eye{i+1:02d}.png',eye,digest])
    needed={(item['slot'],kind,prog) for item in result['cards'] for kind in ['gallery','story']
            for prog in (Card(item['slot']).gallery if kind=='gallery' else Card(item['slot']).plot)['programs']}
    assert len(packs)==1
    print('pack',next(iter(packs)),'pairs',len(covered),'needed',len(needed),'absent',needed-covered)
    if options.emit:
        assert covered==needed
        headings=['槽','入口','配置','材质','实机批次','局部实拍','实拍摘要','采集回执摘要']
        target=HERE/('验收实拍-'+options.version+'.tsv')
        content=('\n'.join('\t'.join(map(str,row)) for row in [headings]+rows)+'\n').encode()
        if not target.exists():
            with target.open('xb') as f:f.write(content)
        assert target.read_bytes()==content
        print(len(rows),'eyes across entries',sha(content))
