from pathlib import Path
import json,sys
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import T,read,pk,PACK
label,candidate=sys.argv[1:]
meta=read(T/'release'/candidate/'delta.json')
links=json.loads(pk.parse((T/'release'/candidate/PACK).read_bytes())['motion/events/links.json'])
targets={v['row']['id']:v for v in read(Q.parent/'integration/allages-map.json') if v['title']in ['明日香-16','明日香-17','明日香-19','明日香-21']}
assert len(targets)==7
cards={k:[v['row']['label'],v['row']['image']['sha256']]for k,v in targets.items()}
tags={k:v[0]for k,v in cards.items()}
titles={k:v['title']for k,v in targets.items()}
still=[k for k in cards if titles[k]in ['明日香-16','明日香-21']]
assert len(still)==3 and set(cards)-set(links['gallery'])==set(still)
assert not {'9190','15233','15261'}&links['story'].keys()
obj=dict(pck=meta['pck'],cg_count=len(links['gallery']),cards=cards,tags=tags,titles=titles,still=still,eyes={k:[]for k in cards},full=[])
with (Q/(label+'.json')).open('x',encoding='utf8')as stream:json.dump(obj,stream,ensure_ascii=False,indent=1)
