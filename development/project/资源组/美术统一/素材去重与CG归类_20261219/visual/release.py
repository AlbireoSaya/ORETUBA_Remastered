"""Pin or read a reviewable table with its own audit. No image assets are stored here."""
from pathlib import Path
from collections import Counter
from build import OUT, Q, read, rows, sha, require, validate
import argparse, hashlib, json

def verify(folder):
    report=read(folder/'audit.json')
    data=rows(folder/'visual.jsonl')
    by_key={r['key']:r for r in data}
    require(report['version'].split('-')[-1]==folder.name,'version')
    require(report['sha256']['visual/visual.jsonl']==sha(folder/'visual.jsonl'),'frozen data digest')
    require(len(data)==len(by_key)==report['recorded'],'count')
    require(sum(r.get('preview_ok') is True for r in data)==report['approved'],'permission count')
    for x in data:validate(x,False)
    require(Counter(x['kind'] for x in data if x.get('preview_ok'))==report['approved_by_kind'],'kind count')
    for filename in ['coverage.jsonl','supplement_coverage.jsonl']:
        require(sha(OUT/filename)==report['sha256']['visual/'+filename],filename)
        for x in rows(OUT/filename):
            y=by_key.get(x['key'],{})
            require(bool(y.get('preview_ok'))==x['preview_ok'],x['key'])
            if y:require(y['sha256']==x['sha256'] and y['path']==x['path'], x['key'])
    print(folder.name,len(data),report['approved'],sha(folder/'visual.jsonl'),sha(folder/'audit.json'))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('version',choices=['r01','r02','r03'])
    ap.add_argument('--pin',action='store_true')
    args=ap.parse_args()
    folder=OUT/args.version
    if args.pin:
        report=read(OUT/'audit.json')
        require(report['version'].split('-')[-1]==folder.name,'version')
        require(sha(OUT/'visual.jsonl')==report['sha256']['visual/visual.jsonl'],'audit mismatch')
        folder.mkdir(exist_ok=False)
        for filename in ['audit.json','visual.jsonl']:
            with (folder/filename).open('xb') as dest:dest.write((OUT/filename).read_bytes())
    verify(folder)
