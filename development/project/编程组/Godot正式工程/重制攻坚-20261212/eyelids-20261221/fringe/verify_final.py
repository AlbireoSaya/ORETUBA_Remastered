"""Bind each ordinary slot to its last tested eye frames and actual r07 material."""
from inspect_eyes import *
from copy import deepcopy
from collections import Counter
def comparable(card):
 v=deepcopy(card)
 if 'iris_patch' in v:v['iris_patch'].pop('offset')
 return v
def integrated(tag):
 base=W.parent/'integration'/tag/'project/motion/events'
 return read(base/'links.json')['gallery'],read(base/'index.json')['items']|read(base/'lids.json')
def verify():
 p=W.parent/'integration'
 final=p/'r07/project/motion/events'
 manifest=read(p/'r07/manifest.json')
 assert all(digest((final/f.split('/')[-1]).read_bytes())==sha for f,sha in manifest['files'].items())
 assert manifest['sources']['fringe\\r05']==digest((W/'r05/cards.json').read_bytes())
 atlas=(final/'iris.bin').read_bytes(); own=read(W/'r05/cards.json')
 variants={version:integrated(version) for version in ('r05','r06','r07')}
 gallery,cards=variants['r07']
 tests={};docs={}
 for which,version in [('delta05','r05'),('delta06','r06'),('delta07','r07')]:
  audit=read(T/(which+'-receipt.json'))
  assert audit['manifest']==digest((p/version/'manifest.json').read_bytes()) and audit['leaks']==0
  seen=set(v['slot']for v in audit['items'])
  assert seen==set(selected)-set(audit['skip'])
  for slot in seen:tests[slot]=(which,version,[v for v in audit['items'] if v['slot']==slot])
  docs[which]={k:v for k,v in audit.items() if k not in ('items','skip')}
 assert set(tests)==set(selected)-{194,206}
 static=read(T.parent/'qa/static04/lids/result.json');breath=read(T.parent/'qa/breath04/lids/result.json')
 assert static['all_ages'] and static['ok'] and breath['all_ages'] and breath['ok']
 catalog={r['slot']:r for r in read(p/'allages-map.json')}
 material=Counter(); details=[]; lines=['原册槽位\t全年龄题名\t底图\t原路径\t本轮状态\t鉴赏实拍批次\t眼数\t保护区暗像素样本\t差值超过2的样本\t鉴赏图ID']
 for s in sorted(set(selected)|{551,553}):
  item=catalog[s];pid=item['row']['id'];label=item['row']['label']
  r=item['detail'];kind='soft_lids' if r.get('soft') else 'paired' if r.get('paired') else 'breath' if not eyes(item) else 'legacy'
  material[kind]+=1;count=0;stable='';leaks='';proof=[]
  if s in (194,206):
   st=static['samples'][label]
   assert pid not in gallery and st['quiet'] and st['id']==pid and st['mode']=='still'
   assert len(set(v[1]for v in st['states']))==1
   mode='static';case='static04'
  elif s in (551,553):
   st=breath['samples'][label];mode='breath';case='breath04'
   assert gallery[pid]['mode']=='breath' and st['mode']=='breath' and st['fixed'] and st['changed'] and st['lock0']==st['lock1']
  else:
   case,revision,proof=tests[s]
   old_links,old_cards=variants[revision]
   assert old_links[pid]==gallery[pid] and gallery[pid]['id']==item['card']
   key=gallery[pid]['id'];card=cards[key]
   assert comparable(old_cards[key])==comparable(card) and card['iris_slot']==s
   assert card['mode']=='motion' and len(eyes(item))==len(proof)
   mode=proof[0]['shader'].split('/')[-1].split('.')[0];count=len(proof)
   if key in own:
    patch=card['iris_patch'];lo=patch['offset']
    assert patch['digest']==own[key]['iris_patch']['digest']==digest(atlas[lo:lo+patch['bytes']])
    stable=sum(z['hair']for z in proof);leaks=sum(z['leaks']for z in proof)
   else:assert mode=='paired' and card.get('paired')
   if revision=='r05':assert s not in (178,481,546,547,550,552,579,718,719,925,927,1071)
   if revision=='r06':assert s not in (546,547,550,552,1071)
  details.append(dict(slot=s,origin=kind,mode=mode,case=case,pid=pid,eyes=proof))
  lines.append('\t'.join(map(str,[s,item['title'],label,kind,mode,case,count,stable,leaks,pid])))
 assert material==Counter(soft_lids=41,paired=17,legacy=7,breath=2)
 assert sum(len(row['eyes'])for row in details)==136
 sums={k:sum(v[k] for row in details for v in row['eyes'])for k in ('hair','leaks')}
 print(material,Counter(row['case'] for row in details),sums)
 result=dict(manifest=digest((p/'r07/manifest.json').read_bytes()),docs=docs,deduplicated=sums,slots=details)
 (T/'fringe07-checked.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf8')
 path=W/'实拍与槽位-r07.tsv'
 tab=('\r\n'.join(lines)+'\r\n').encode('utf-8-sig')
 if path.exists():assert path.read_bytes()==tab
 else:
  with path.open('xb')as f:f.write(tab)
if __name__=='__main__':verify()
