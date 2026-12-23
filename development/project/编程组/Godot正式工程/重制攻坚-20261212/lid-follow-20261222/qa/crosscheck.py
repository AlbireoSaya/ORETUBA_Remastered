"""Verify every declared configuration and all early/late shader variants. No screen capture or production writes."""
from pathlib import Path
import os,sys,io,csv,argparse,collections,json,re
from functools import lru_cache
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from track import read,checked,stamp,index,W,need,digest,report,base,INVENTORY
def put(p,data):
    if p.exists():need(p.read_bytes()==data,'existing output '+p.name)
    else:
        with p.open('xb')as stream:stream.write(data)
    return stamp(data)
@lru_cache(maxsize=None)
def case(label):
    folder=W/base.leaf(label)
    return read(W/'spec'/(label+'.json')),read(folder/'lids/result.json')['samples']
def check(tag,label,all_required):
    table,summary=index(tag,[],False)
    lines=list(csv.DictReader(table.decode('utf-8-sig').splitlines(),delimiter='\t'))
    need(len(lines)==374,'scope')
    versions={}
    batches=[report(name,versions)for name in summary['labels']]
    seen=collections.defaultdict(dict)
    configs={c['config']:c for c in INVENTORY['configs']if c['mode']=='motion' and c['slot']!=981}
    cards={};calls=set();gallery=set();prelude=set();all_use=set()
    for r in lines:
        if r['批次']=='':continue
        cid=r['配置'];key=r['实拍位置']
        cfg=configs[cid]
        spec,frames=case(r['批次'])
        entry=spec['targets'][key]
        need(spec['configs'][key]==cid and entry['id']==cfg['card'] and spec['slots'][key]==cfg['slot'],'card')
        need(cfg['source']==r['入口'] and key in list(map(str,cfg['positions'])),'source')
        count=cfg['eyes']
        cards[cfg['card']]=count
        f=frames[r['实拍标签']]
        need(len(f['eyes'])==count and f['return']==f['open'] and f['name']==cfg['card'] and f['source']==cfg['sha'],'anchors')
        if cfg['source']=='gallery':
            gallery.add(key)
        elif cfg['source']=='story':
            uses=[key]+spec['story'][key]['aliases']
            need(uses==list(map(str,cfg['positions'])),'call identity')
            calls.update(uses)
        else:
            prelude.add(key)
            need(entry['processing_word']==cfg['word'],'processing word')
        if r['程序']=='custom' and cfg['source']!='gallery':
            need(f['base_mode']=='original' and f['first_draw'],'paper was preloaded')
        if 'base_mode' in f:need(f['base_mode']=='original','first draw mode')
        seen[cid,key][r['程序']]=(r['批次'],f)
    comparisons=[];issues=[]
    for (cid,uid),programs in seen.items():
        if not {'paper','custom'}<=programs.keys():continue
        a,A=programs['paper'];b,B=programs['custom']
        item=dict(config=cid,position=uid,paper=a,custom=b,eyes=len(A['eyes']),differences=[])
        need(A['phases_expected']==B['phases_expected'] and A['owners']==B['owners'] and A['pose_time']==B['pose_time'],'not comparable')
        for i,(x,y)in enumerate(zip(A['eyes'],B['eyes'])):
            need(x['box']==y['box'] and len(x['sha'])==len(y['sha'])==12,'eye region')
            diff=[n for n,(p,q)in enumerate(zip(x['sha'],y['sha']))if p!=q]
            if diff:item['differences'].append([i+1,diff])
        if item['differences']:issues.append([cid,uid])
        comparisons.append(item)
    present=dict(gallery=len(gallery),story=len(calls),prelude=len(prelude),cards=len(cards),eyes=sum(cards.values()),
                 dual_programs=len(comparisons),compared_eyes=sum(i['eyes'] for i in comparisons))
    if all_required:
        need(not summary['missing'] and summary['captures']==374 and summary['configs']==343 and summary['slots']==174,'incomplete action')
        need((len(gallery),len(calls),len(prelude),len(cards),sum(cards.values()),len(comparisons))==(168,297,10,178,392,26),'incomplete references')
    summary.update(references=present,dual_program_differences=issues,comparison=comparisons,versions=versions,batches=batches)
    name=W/base.leaf(label)
    summary['table']=put(name.with_suffix('.tsv'),table)
    sha=put(name.with_suffix('.json'),(json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode())
    print(name,sha,'table',summary['table'])
    print(present,'renders',summary['captures'],'sheets',summary['eye_sheets'],'missing',len(summary['missing']),'differing',issues)
if __name__=='__main__':
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('tag');parser.add_argument('name');parser.add_argument('--complete',action='store_true')
    args=parser.parse_args()
    need(re.fullmatch('[0-9]{2}',args.tag),'version')
    check(args.tag,args.name,args.complete)
