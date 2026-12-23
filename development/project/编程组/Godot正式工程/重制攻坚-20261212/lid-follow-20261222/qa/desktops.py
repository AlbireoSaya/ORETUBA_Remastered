"""Count actual private desktops per historical label without reading any player profile."""
from pathlib import Path
import re,sys,json,argparse,collections
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from receipts import W,T,need,checked,read,digest,SEAT,POLICY,SIDE,CAT,base
from crosscheck import put
def main(a):
    need(re.fullmatch('[0-9]{2}',a.version),'target')
    last='rev'+a.version
    rows=[];failed=[];slot=collections.Counter()
    for file in sorted(W.glob('*/run.json')):
        root=file.parent;name=base.leaf(root.name)
        info=read(file)
        version=info['version']
        need(re.fullmatch('rev[0-9]{2}',version),'unknown version')
        if version>last:continue
        need(info['label']==name and info['guard']==SEAT and info['policy']==POLICY and info['side']==SIDE and info['catalog']==CAT,'identity')
        ks=read(checked(W/'spec'/(name+'.json'),info['witness']))
        need(ks['version']==version and info['pack']==ks['pck'],'candidate')
        seat=root/'lids/seat.json'
        state=read(seat)
        term=state['terminal']
        need(term['desktop_mode']=='private' and term['desktop_owned'] and term['desktop_handle_closed'] and term['desktop_closed']
             and term['cleanup_ok'] and not term['timed_out'] and not state['faults'],'desktop cleanup '+name)
        proof=root/'complete.json'
        row=dict(case=name,version=version,run=digest(file),seat=digest(seat),closed=True,status=term['returncode'])
        if proof.is_file():
            meta=read(proof)
            base.terminal_ok(state)
            need(meta['run']==row['run'] and meta['receipt']['seat.json']==row['seat'] and meta['exit']==0,'receipt '+name)
            row['complete']=digest(proof)
            slot[version]+=1
        else:
            row['failure']=read(root/'lids/result.json').get('errors')
            failed.append(name)
        rows.append(row)
    need(rows and failed==['cs09'],'unexpected incomplete runs')
    result=dict(target=last,started=len(rows),complete=sum(slot.values()),closed=len(rows),failed=failed,counts=dict(sorted(slot.items())),cases=rows)
    path=W/('desktops'+a.version+'.json')
    print(path,put(path,(json.dumps(result,indent=2,ensure_ascii=False)+'\n').encode()),{k:result[k]for k in ['started','complete','closed','failed']})
if __name__=='__main__':
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('version')
    main(parser.parse_args())
