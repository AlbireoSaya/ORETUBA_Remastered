"""Read-only replay of candidate, witness, private desktop and collected files. No game launch."""
from pathlib import Path
from collections import Counter
import csv, json, sys, os, re, hashlib, statistics
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from observe import verify, base, read, need, checked, digest, sha, W, T, PACK, I, APP, ASSET, SEAT, SIDE, CAT, POLICY, P0
from register import MAPPING,STATIC,TARGET,release
from PIL import Image
def candidate(version):
    need(re.fullmatch(r'rev[0-9]{2}',version),'candidate id')
    root=T/'release'/version
    rel=Q.parent/'integration'/('r'+version[-2:])
    pin=digest(root/'delta.json')
    meta=read(root/'delta.json')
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
    need(spec['pck']==run['pack'] and spec['version']==version and run['kind']==spec['kind'] and spec['cg_count']==226,'registration')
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
    need(994 not in slots and slots<=(STATIC if spec['kind']=='catalog' else TARGET),'disallowed slot')
    for key,num in spec['slots'].items():
        row=MAPPING[num]['row']
        need(row['id']==spec['ids'][key] and spec['cards'][row['id']]==[row['label'],row['image']['sha256']],'art identity')
    item=dict(label=label,version=version,pack=meta['pack'],complete=digest(root/'complete.json'),kind=run['kind'],
              result=complete['receipt']['result.json'],guard=complete['receipt']['seat.json'],slots=sorted(slots),
              renders=len(spec['tags']),eyes=sum(map(len,spec['eyes'].values())),screens=len(shots))
    if run['kind'] in ('gallery','story'):
        audit=read(root/'audit.json')
        need(audit['complete']==item['complete'] and audit['pack']==item['pack'] and audit['counts']['eyes']==item['eyes'],'audit binding')
        item.update(audit=digest(root/'audit.json'),flags=audit['review'])
    if run['kind']=='natural':
        timeline=case.parent/'timeline.tsv'
        need(timeline.is_file(),'missing timeline')
        item.update(timeline=digest(timeline),blinks=sum(len(v['blinks']) for v in result['samples'].values()),
                    frames=sum(len(b['frames']) for v in result['samples'].values() for b in v['blinks']))
    if run['kind'] in ('action','plot','hair','hairplot','paired','cue'):
        for k,tag in spec['tags'].items():
            view=result['samples'][tag]
            seq=view['phases']
            need([i['t'] for i in seq[:-1]]==spec['phases'][k] and seq[0]['sha']==seq[-1]['sha'] and
                 len({i['sha'] for i in seq})==view['distinct']>=2 and view['returned'],'sample '+k)
            if 'story' not in spec:
                need(view['unbound'] and view['mode_off']=='original' and view['mode_again']=='playing','control '+k)
            if run['kind'] in ('action','plot'):
                expected={624:'stance',625:'stance',626:'stance',984:'aloft',1097:'rise',1143:'live'}[spec['slots'][k]]
                need(view['card']['performance']==expected and view['shader'].endswith('/'+expected+'.gdshader'),'program '+k)
        item.update(phases=sum(len(row['phases'])-1 for row in result['samples'].values()))
    if run['kind'] in ('cold','warm','prelude'):
        item['timing']={}
        for name,e in result['entries'].items():
            frames=e['trace']
            need(len(frames)==48 and all(f['program']=='live' and f['uses_player']==(name=='color') and
                 abs(f['uniform']-f['detail'])<.0001 for f in frames),'live')
            need(all(a['draw']+1==b['draw'] for a,b in zip(frames,frames[1:])),'discontinuous')
            item['timing'][name]=dict(first_draw_ms=frames[0]['draw_us']/1000,frames=len(frames),outliers=e['outliers'],
                later_max_ms=max(f['draw_us'] for f in frames[1:])/1000,later_median_ms=statistics.median(f['draw_us'] for f in frames[1:])/1000,
                after_pc=result['path'][-1][0],start=frames[0]['detail'],end=frames[-1]['detail'])
    if run['kind']=='trail':
        clips={}
        need(result['first'][0]==spec['trail']['start'] and result['last']==[spec['trail']['scene'],spec['trail']['exits'][-1]],'chapter boundaries')
        for key,sample in result['views'].items():
            trace=sample['frames']
            need(all(a['draw']+1==b['draw'] and a['t']<=b['t'] for a,b in zip(trace,trace[1:])) and
                 trace[-1]['t']>trace[0]['t'] and sample['actors']==0 and sample['count']==1 and
                 sample['background']==spec['targets'][key]['request']['asset_key'] and
                 sample['marker']==key and {f['file'] for f in trace if 'file' in f}<=set(shots),'chapter trace '+key)
            clips[key]=dict(pc=sample['pc'],geometry=sample['geometry'],stage=sample['stage'],shader=sample['shader'],
                            start=trace[0]['draw'],end=trace[-1]['draw'],source=sample['sha'])
        exits={pc:state['draw'] for pc,state in result['exits'].items() if not state['visible'] and int(pc)==state['at'][1]}
        need(len(exits)==len(spec['trail']['exits']),'exit still active')
        item.update(routes=clips,exits=exits,interval_ms=result['elapsed'],lines=result['lines'],masked=result['fade'],quake=result['quake'],spare=result['spare'])
    if run['kind'] not in ('gallery','story','natural'):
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
