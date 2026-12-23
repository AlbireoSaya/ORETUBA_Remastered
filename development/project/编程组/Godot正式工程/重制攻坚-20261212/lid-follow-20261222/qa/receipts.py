"""Read-only replay of candidate, witness, private desktop and collected files. No game launch."""
from pathlib import Path
from collections import Counter
import csv, json, sys, os, re, hashlib, statistics
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from observe import verify, base, read, need, checked, digest, sha, W, T, PACK, I, APP, ASSET, SEAT, SIDE, CAT, POLICY, P0
from register import MAPPING,STATIC,TARGET,release,BOOK,INVENTORY
from PIL import Image
def candidate(version):
    need(re.fullmatch(r'rev[0-9]{2}',version),'candidate id')
    root=T/'release'/version
    rel=Q.parent/'integration'/('r'+version[-2:])
    pin=digest(root/'delta.json')
    meta=read(root/'delta.json')
    if version=='rev00':
        need(meta['format']=='reference-only' and meta['base']==meta['pck']==P0 and meta['manifest']==INVENTORY['manifest'] and
             meta['integration_delta']==BOOK and meta['items']==896,'unknown reference')
        checked(root/PACK,P0)
        return dict(version=version,pack=P0,delta=pin,manifest=meta['manifest'],items=896)
    plan=read(checked(root.parent/(version+'.plan.json'),meta['plan_sha256']))
    manifest=read(checked(rel/'manifest.json',meta['manifest']))
    delta=read(checked(rel/'delta.json',meta['integration_delta']))
    need(plan['label']==meta['label']==version and plan['manifest']==meta['manifest'] and
         plan['base']==meta['base']==delta['base']==manifest['base']==P0 and
         plan['integration_delta']==manifest['delta_sha256']==meta['integration_delta'],'wrong identity')
    need(meta['overlay']==plan['overlay'] and {k:x['sha256'] for k,x in plan['overlay'].items()}==manifest['files'],'delivery map')
    checked(root/PACK,meta['pck'])
    return dict(version=version,pack=meta['pck'],delta=pin,manifest=meta['manifest'],plan=meta['plan_sha256'],modes=meta['modes'],
                items=meta['items'],unchanged=meta['unchanged'],prelude=meta.get('prelude',0))
def report(label,versions):
    base.leaf(label)
    root=W/label
    case=root/'lids'
    run=read(root/'run.json')
    complete=read(root/'complete.json')
    version=run['version']
    if version not in versions:versions[version]=candidate(version)
    meta=versions[version]
    need(run['case']=='lids' and run['label']==label and run['guard']==SEAT and run['policy']==POLICY and
         run['side']==SIDE and run['catalog']==CAT and run['pack']==meta['pack'] and run['delta']==meta['delta'],'binding')
    proof={k:v for k,v in run.items() if k not in ('ticket','files','seed')}
    need(run['ticket']==sha(json.dumps(proof,sort_keys=True,separators=(',',':')).encode()),'ticket')
    spec=read(checked(W/'spec'/(label+'.json'),run['witness']))
    need(spec['pck']==run['pack'] and spec['version']==version and run['kind']==spec['kind'] and spec['cg_count']==225+(version=='rev00') and spec['group_count']==127+(version=='rev00'),'registration')
    need(complete['exit']==0 and complete['run']==digest(root/'run.json') and run['seed']==digest(case/'seed.json'),'receipt')
    checked(root/'probe.gd',run['probe'])
    for name,fp in run['files'].items():
        need(Path(name).name==name,'host path')
        if name==PACK:
            need(fp==meta['pack'] and (root/'host'/name).samefile(T/'release'/version/PACK),'host pack')
        else:checked(root/'host'/name,fp)
    for rel in ('formal_data','np-media','prelude-source'):
        need((root/'host'/rel).resolve(strict=True)==APP/rel,'media junction '+rel)
    for name,fp in complete['receipt'].items():
        need(Path(name).name==name,'case path')
        checked(case/name,fp)
    seat=read(case/'seat.json')
    base.terminal_ok(seat)
    result=read(case/'result.json')
    shots=verify(spec,result,case)
    need(set(complete['receipt'])==set(shots)|{'game.log','seat.json','seed.json','result.json'},'shot receipts')
    slots=set(spec['slots'].values())
    need(slots<=(STATIC if spec['kind']=='catalog' else TARGET),'disallowed slot')
    for key,num in spec['slots'].items():
        if num==994:
            need(spec['kind'] in ('gallery','story','dense','scriptdense'),'outside allowed set')
            sample=result['samples'][spec['tags'][key]]
            for e in sample['eyes']:
                x,y,w,h=e['box']
                need(850<=x<x+w<=1210 and 8<=y<y+h<=330,'outside normal eye area')
        row=MAPPING[num]['row']
        need(row['id']==spec['ids'][key] and spec['cards'][row['id']]==[row['label'],row['image']['sha256']],'art identity')
    item=dict(label=label,version=version,pack=meta['pack'],complete=digest(root/'complete.json'),kind=run['kind'],
              result=complete['receipt']['result.json'],guard=complete['receipt']['seat.json'],slots=sorted(slots),
              renders=len(spec['tags']),eyes=sum(map(len,spec['eyes'].values())),screens=len(shots))
    if run['kind'] in ('gallery','story','cue','dense','scriptdense'):
        audit=read(root/'audit.json')
        need(audit['complete']==item['complete'] and audit['pack']==item['pack'] and audit['counts']['eyes']==item['eyes'],'audit binding')
        item.update(audit=digest(root/'audit.json'),flags=audit['review'])
    if run['kind']=='natural':
        timeline=case.parent/'timeline.tsv'
        need(timeline.is_file(),'missing timeline')
        item.update(timeline=digest(timeline),blinks=sum(len(v['blinks']) for v in result['samples'].values()),
                    frames=sum(len(b['frames']) for v in result['samples'].values() for b in v['blinks']))
    if run['kind']=='catalog':
        need(set(spec['slots'].values())=={981} and spec['removed']==['81463','81508'],'withdrawal')
        need(result['index']['caption']=='动态，已解锁 225 张' and len(result['dynamic'])==225,'gallery counter')
        item.update(registered=result['index'])
        for shot in shots:
            with Image.open(case/shot) as im:need(im.size==(1920,1080),'not a window image')
    return item
def main():
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('labels',nargs='+')
    cli.add_argument('--out')
    a=cli.parse_args()
    versions={}
    need(len(set(a.labels))==len(a.labels),'duplicate batch')
    rows=[report(label,versions) for label in a.labels]
    result=dict(scope='Executed private cases, not a sum of unique current slots or a visual approval.',versions=versions,batches=rows)
    if a.out:
        out=W/(base.leaf(a.out)+'.json')
        if out.exists():need(read(out)==result,'existing report differs')
        else:base.emit(out,result)
        print(out,digest(out))
    print('batches',len(rows),'versions',sorted(versions),'shots',sum(r['screens'] for r in rows),'flags',[(r['label'],r['flags']) for r in rows if r.get('flags')])
if __name__=='__main__':main()
