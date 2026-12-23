"""Interleave identical patch bursts on two readers; one installed media set."""
from paths import *
from collections import defaultdict
from statistics import median
from overlay import read
import offline
from build import indices
base=offline.code

def compare(label,stress=False):
    pk,h,src=pck()
    _,tables,files=indices(src)
    delta=pk.parse((QA/'runtime.delta.pck').read_bytes())
    donor=QA/'runs'/'images07'/'images.ndjson'
    receipts={x[0]:x[7] for x in map(json.loads,donor.read_bytes().splitlines())}
    proof=json.loads((QA/'paint-approval-mix.json').read_bytes())['evidence']
    assert proof['receipts']==digest(donor)
    archive=QA/'uploads/'/'original.gd'
    if not archive.is_file():
        before=pk.parse((GAME/PCK).read_bytes())['fast/art.gd']
        assert sha(before)==proof['art']
        safe_write(archive,before)
    assert digest(archive)==proof['art']
    after=delta['fast/art.gd']
    items=defaultdict(list)
    for key,row in tables['art'].items():
        if row[6]:items[row[6]].append(key)
    plans=[]
    for key,batch in sorted(items.items(),key=lambda x:(-len(x[1]),x[0])):
        if len(batch)<2:continue
        w,hgt=tables['art'][key][1:3]
        if not stress and 4*w*hgt*3>84*1048576:continue
        if stress and 4*w*hgt*3<=84*1048576 and int(key[:5],16)%3:continue
        variation=sorted(batch,key=lambda k:tables['art'][k][4])
        selected=variation[:2] if len(batch)<4 else [variation[-1],*variation[:min(3,len(batch)-1)]]
        if (len(selected)+1)*w*hgt*4>84*1048576:selected=selected[:2]
        plans.append([[files[k],receipts[k]]for k in [key,*selected]])
    source={'probe/legacy_art.gd':archive.read_bytes(),'probe/paired_art.gd':after}
    path=QA/'uploads'/(label+'.pck')
    safe_write(path,pk.encode(h,source))
    info=path.with_suffix('.json')
    save_json(info,plans)
    def code(mode):
        raw=base('writer').decode()
        raw=raw[:raw.index('\t_automatic()\n\t_end()')]
        return (raw+'\t_dual()\n\t_end()\n\n'+read('twins.gdpart').replace('@PACK@',path.as_posix()).replace('@PLAN@',info.as_posix()).replace('@LIMITED@','true' if stress else 'false')).encode()
    offline.code=code
    result=offline.evaluate('twins',label)
    r=result['paired']
    print('groups',r['groups'],'instances',r['decoded'],'avg us',r['elapsed'],'overlap',r['queue'])
    for index in range(3):
        records=[x for i,x in enumerate(r['runs']) if i%3==index]
        print(index,[(int(sum(c)/1000),round(median(c)/1000,1),round(sorted(c)[int(len(c)*.95)]/1000,1))for c in zip(*records)])
if __name__=='__main__':compare(sys.argv[1],'--limited' in sys.argv)
