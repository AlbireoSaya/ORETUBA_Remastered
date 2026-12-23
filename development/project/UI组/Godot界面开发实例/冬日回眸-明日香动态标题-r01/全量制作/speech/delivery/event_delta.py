"""Read the signed and candidate frame logs without copying or modifying any picture."""
from evidence import *
def check(label,whole=False):
    result=run(label,{'event','filtered'})
    d=U/label
    doc=read(d/'probe.json')
    track=doc['details']['event']
    phases=['art','first','half','high','low','repeat','second','shut']
    assert track['ok'] and not track['failures']
    assert track['cards']==sha(SRC/'motion/cg/index.json')==read(d/'result.json')['after']['motion/cg/index.json']
    assert track['manifest']==result['hashes']['event.jsonl']
    originals=[r for n in range(1,6)for r in lines(U/('events%02d'%n)/'event.jsonl')]
    assert len(originals)==242
    frames=lines(d/'event.jsonl')
    assert len(frames)==track['count']==len(set(track['accepted']))
    assert [s['n'] for s in frames]==track['accepted']
    if whole:assert track['accepted']==list(range(1,243))
    records=doc['records']
    snaps=set()
    for name,record in records.items():
        f=d/(name+'.png')
        assert f.resolve().parent==d and f.is_file() and sha(f)==record['png']
        assert record['id']==originals[record['n']-1]['id']
        snaps.add(f)
    assert snaps==set(d.glob('*.png')) and len(snaps)==track['shots']
    different={}
    kinds=Counter()
    counts=Counter()
    peaks=0
    modes=Counter()
    donors=Counter()
    for item in frames:
        before=originals[item['n']-1]
        for key in ['id','n','mode','eyes','people','size','sha256','exit_rgb']:
            assert before[key]==item[key],(key,item['id'])
        assert not item['failures'] and item['exit_rgb']==track['blank']
        assert sorted(item['frames'])==sorted(before['frames'])==phases
        changed=[key for key in phases if item['frames'][key]['rgb']!=before['frames'][key]['rgb']]
        assert 'art' not in changed
        if item['mode']=='static':assert not changed
        modes[item['mode']]+=1
        if changed:different[item['id']]=changed
        kinds[','.join(changed) or 'unchanged']+=1
        counts.update(changed)
        if item.get('lid_reference'):donors[item['lid_reference']]+=1
        for lane in item.get('natural',[]):
            for phase in lane['peaks']:
                assert phase['control_rgb']!=phase['peak_rgb']
                peaks+=1
    return dict(batch=result,count=len(frames),frames=len(frames)*len(phases),
            modes=dict(modes),image_count=len(snaps),sparse_eye_windows=sum('rect'in record for record in records.values()),
            changed=different,change_types=dict(kinds),phase_changes=dict(counts),art_unchanged=len(frames),
            source_count=len(donors),reference_uses=sum(donors.values()),peaks=peaks)
if __name__=='__main__':
    item=check(sys.argv[1],'--all' in sys.argv)
    print({k:v for k,v in item.items()if k not in ['batch','changed']})
    persist(sys.argv[1]+'-delta',item)
