"""Bind the fixed overlay to the two reviewed rendering comparisons."""
from screens import *
import csv
from collections import defaultdict,Counter

def entries(version):
    table=HERE/('验收实拍-'+version+'.tsv')
    entries=list(csv.DictReader(table.read_text('utf-8').splitlines(),delimiter='\t'))
    key=lambda r: (r['槽'],r['入口'],r['材质'],r['局部实拍'])
    index={key(r):r for r in entries}
    assert len(entries)==len(index)==54
    for row in entries:
        file=T.parent/'qa'/row['实机批次']/'lids'/row['局部实拍']
        assert sha(file.read_bytes())==row['实拍摘要']
    return index

def check(candidate):
    assert re.fullmatch('r[0-9]{2}',candidate)
    names=(candidate,'r38','r43')
    pins={v:load(T/'checks'/('pin-'+v+'.json')) for v in names}
    rows={v:entries(v) for v in names}
    compared=[]
    pairs=defaultdict(set)
    for key,row in rows[candidate].items():
        n,mode,program,name=key
        ref='r38' if program in ('paper.gdshader','custom.gdshader') else 'r43'
        before=rows[ref][key]
        same=before['实拍摘要']==row['实拍摘要']
        pairs[name].add(row['实拍摘要'])
        compared.append(dict(slot=int(n),kind=mode,program=program,photo=name,version=ref,
                             source=before['实拍摘要'],observed=row['实拍摘要'],same=same))
    for d in pins[candidate]['cards']:
        rows0=[next(o for o in v['cards'] if o['slot']==d['slot']) for v in pins.values()]
        assert all(x==d for x in rows0)
    assert len(pairs)==44 and all(len(v)==1 for v in pairs.values())
    print('unique eye panels',len(pairs))
    print('comparisons',Counter((p['version'],p['same']) for p in compared))
    print('different images',[p['photo'] for p in compared if not p['same']])
    return dict(version=candidate,manifest=pins[candidate]['manifest'],details=pins[candidate]['source'],
                table=sha((HERE/('验收实拍-'+candidate+'.tsv')).read_bytes()),panels=compared)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('version')
    cli.add_argument('--emit',action='store_true')
    args=cli.parse_args()
    data=check(args.version)
    if args.emit:
        dest=T/'checks'/('combine-'+args.version+'.json')
        blob=(json.dumps(data,indent=2)+'\n').encode()
        if not dest.exists():
            with dest.open('xb') as f:f.write(blob)
        assert dest.read_bytes()==blob
