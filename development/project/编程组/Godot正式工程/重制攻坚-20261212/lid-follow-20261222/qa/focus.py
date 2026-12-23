"""Supplement the per-entry sheet register with the original switch, early handoff, natural eyelid clock and still-mode proof."""
from pathlib import Path
import sys,argparse,json,re
from collections import Counter
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from track import load,read,digest,need,report,checked,W,INVENTORY
from crosscheck import put
import early,face,timeline
def make(a):
    need(all(re.fullmatch('[0-9]{2}',v) and v<=a.target for v in (a.target,a.miy,a.nar,a.natural,a.still)),'version')
    target='rev'+a.target
    meta,sig,program,identity=load(target)
    versions={};proof=[]
    def batch(label,expected):
        receipt=report(label,versions)
        need(receipt['slots']==sorted(expected) and not receipt.get('flags'),'unexpected scope')
        version=receipt['version']
        pin,sign,shaders,cards=load(version)
        result=read(W/label/'lids/result.json')
        if expected!={981}:
            need(all(sign[str(i)]==sig[str(i)] for i in expected),'superseded eye response '+label)
            req=read(W/'spec'/(label+'.json'))
            for uid,tag in req['tags'].items():
                card=req['targets'][uid]['id']
                need(cards[card]==identity[card] and INVENTORY['active'][card]==req['slots'][uid],'different rendered cards '+label)
        else:
            need(result['index']['display']==225 and result['index']['groups']==127 and result['index']['removed']==2,'still inventory')
            still=result['samples']['XX_67']
            need(still['before']==still['after'] and still['status'].startswith('原画') and still['quiet'] and still['zoom']=='100%','still mode')
        receipt['matching']=('same package' if version==target else 'same static registry' if expected=={981} else 'same slot effects and rendered card')
        proof.append(receipt)
        return result['samples']
    miy={}
    for prefix in ['dense','plot']:
        label=prefix+a.miy
        early.audit(label)
        sample=next(iter(batch(label,{627}).values()))
        entry=read(W/label/'early.json')
        miy[label]=dict(early=digest(W/label/'early.json'),sheet=entry['image'],order=entry['order'],restored=sample.get('restored'),unbound=sample.get('unbound'),
                        original=sample.get('bare'),source=sample['source'],control=sample.get('mode_off'),rebound=sample.get('mode_again'))
    witness=read(W/('nar16-'+a.nar+'.json'))
    nar={}
    for prefix in ['face','plotface']:
        label=prefix+a.nar
        face.audit(label)
        s=next(iter(batch(label,{683}).values()))
        x=next(i for i in witness['records']if i['case']==label)
        need(x['source']==s['source'] and x['full']==digest(W/label/'full.json') and len(x['phases'])==30 and len(x['frames'])==11,'full reference')
        need(x['peak_in_11']==x['peak_in_30']==0,'review disputed pixels')
        nar[label]=dict(full=x['full'],source=s['source'],hair=0,restored=s.get('restored'),original=s.get('bare'))
    natural='natural'+a.natural
    timeline.check(natural)
    batch(natural,{627,683})
    info=read(W/natural/'timeline.json')
    need(Counter(i['tag'] for i in info['segments'])=={'NAR16':2,'MIY05':2} and not info['skipped'],'natural clock')
    still=batch('static'+a.still,{981})['XX_67']
    doc=dict(target=target,pck=meta['pack'],versions=versions,samples=proof,MIY05=miy,NAR16=nar,hair_evidence=digest(W/('nar16-'+a.nar+'.json')),
             static=still,timeline=digest(W/natural/'timeline.json'),natural=info,runner=digest(Q/'focus.py'))
    path=W/('focus'+a.target+'.json')
    print(path,put(path,(json.dumps(doc,ensure_ascii=False,indent=2)+'\n').encode()),'frames',info['frames'])
if __name__=='__main__':
    p=argparse.ArgumentParser(allow_abbrev=False)
    for key in ['target','miy','nar','natural','still']:p.add_argument(key)
    make(p.parse_args())
