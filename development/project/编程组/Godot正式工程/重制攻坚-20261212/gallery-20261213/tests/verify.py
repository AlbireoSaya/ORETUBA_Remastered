"""Check the actual isolated E5 evidence. Use a unique report name for each frozen package."""
import argparse,hashlib,json,re
from pathlib import Path
root=Path.cwd()/'临时/翼重制攻坚-20261212/E5/tests'
p=argparse.ArgumentParser()
p.add_argument('rev')
p.add_argument('cases',nargs='+')
a=p.parse_args()
assert re.fullmatch('r[0-9]+',a.rev)
def read(f):
    return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb') as s:
        return hashlib.file_digest(s,'sha256').hexdigest()
def check(ok):
    if not ok:raise ValueError(case)
base='579822814241dbb279c0bbdf2e6f21e47c6a9d400c735dd6cd5c15cf9952f139'
catalog='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
new='recall:OT:s03_24.sob'
old='recall:OT:s04_03b.sob'
index=read(root/'seed01/legacy.json')
final=read(root.parent/'pack'/a.rev/'delta.json')
cases={}
for case in a.cases:
    check(re.fullmatch('[a-z0-9-]+',case) and case not in cases)
    folder=root/case
    r=read(folder/'receipt.json')
    repro=case=='r01-gate'
    record=r['report']
    mode=r['mode']
    rev=r['rev']
    check(record==read(folder/'result.json') and record['size']==[1280,960])
    check(Path(record['user'])==folder/'roaming/Wingless/Candidate-20261212-RC02')
    check(r['desktop_owned'] and r['desktop_name'].startswith('d77_private_') and r['windows'] and r['cleanup_ok'] and r['desktop_closed'])
    check(not r['timed_out'] and not r['observer_errors'] and not r['launch_error'] and r['ok']!=repro)
    check(r['returncode']==(7 if repro else 0) and r['catalog']==catalog)
    check(r['pck']==sha(folder/'host/Wingless.pck') and r['probe']==sha(folder/'host/observe.gd') and r['launcher']==sha(folder/'executed.py'))
    check(not re.search('(?:SCRIPT ERROR|ERROR):',(folder/'game.log').read_text('utf8')))
    check(not r['from_run'] or all(sha(root/r['from_run']/f)==x for f,x in r['prior'].items()))
    delta={} if rev=='hf2' else read(root.parent/'pack'/rev/'delta.json')
    check(r['pck']==(base if rev=='hf2' else delta['pck']))
    diff=sorted(k for k in final['after'] if delta.get('after',{}).get(k)!=final['after'][k])
    check({k for k,v in record['checks'].items() if v!=True}==({'unlocked','gallery_live'} if repro else set()))
    images={f.name:sha(f) for f in folder.glob('*.png')}
    check(not images or mode in ('pages','question','note'))
    facts=record['facts']
    entry={'receipt':sha(folder/'receipt.json'),'events':sha(folder/'events.jsonl'),'log':sha(folder/'game.log'),'package':r['pck'],'mode':mode,'checks':len(record['checks']),'ok':r['ok'],'images':images,'different_scripts':diff}
    if mode.startswith('gate'):
        transit=facts['transit']
        check(transit['reached_line'] and transit['saved']==transit['value']==(0 if repro else 1) and not facts['before'])
        entry.update(transit=transit)
        if mode=='gatechain':
            slots=facts['slots']
            check([e['key'] for e in slots]==['slot-01','slot-02'])
            check(all(e['write']=='saved' and e['same'] and e['restore'] and e['new_epoch'] for e in slots))
            check(308<int(slots[0]['step'].split('-')[-1])<int(slots[1]['step'].split('-')[-1])<453)
            entry.update(slots=slots)
    elif mode in ('fresh','migrate','reload','cleared','seed'):
        check(facts['all']==(index if rev=='hf2' else index+[new]))
        if mode=='fresh':check(facts['early']['rows']==facts['formal']['rows'])
        if mode=='migrate':
            check(facts['unlocked']==[old,new] and len(facts['natural_lines'])==24)
            check(facts['natural_lines'][0]=='s03_24.sob/line-16' and facts['natural_lines'][-1]=='s03_24.sob/line-108')
            entry['natural_lines']=len(facts['natural_lines'])
        if mode=='cleared':check(facts['unlocked']==facts['all'])
        entry['unlocked']=len(facts['unlocked'])
        entry['formal']=facts['formal']
    elif mode=='menu':
        check(facts['kyo']['pixels']==300 and facts['kyo']['stripe']==[0,0,5,60])
        check(facts['scaled_window']==[1024,768] and facts['duo']['width']<facts['duo']['available'])
        entry.update(tones=facts['tones'],kyo=facts['kyo'],duo=facts['duo'],pixels={})
        for key in ('asuka','asuka_80','kobato','background','cutin','recall','ending'):
            px=facts['pixels_'+key]
            check(px['red_x2']==px['blue_x6'] and px['red_x2'])
            if key!='asuka_80':check(px['red_count']==5*len(px['red_x2']))
            entry['pixels'][key]=[px['red_x2'][0],px['red_x2'][-1],px['red_count']]
        geometry=facts['edges']
        check(abs(geometry['measured'][0]-geometry['nominal'][0])<.02 and abs(geometry['measured'][1]-round(geometry['nominal'][1]))<.02)
        entry.update(edges={k:v for k,v in geometry.items() if k!='subpixels'})
        for key,title in {'asuka':'明日香-1','kobato':'小鸠-2','asuka_two':'明日香-2','kobato_one':'小鸠-1','background':'背景-1','cutin':'切入图-1'}.items():
            check(facts['label_'+key]['title']==facts['label_'+key]['a11y']==title)
        for tone in facts['tones']:
            check(tone['bus']=='FormalInterface' and len(tone['active'])<=1)
    elif mode=='note':
        frames=record['frames']
        check(any(t<260 and 0<alpha<1 for _,t,alpha,_ in frames) and any(t>2600 and 0<alpha<1 for _,t,alpha,_ in frames))
        entry.update(facts)
    cases[case]=entry
report={'candidate':final['pck'],'revision':a.rev,'checks_for_candidate':sum(v['checks'] for v in cases.values() if v['package']==final['pck']),'cases':cases}
out=root/('verified-'+a.rev+'.json')
if out.exists():check(read(out)==report)
else:
    with out.open('x',encoding='utf8') as s:json.dump(report,s,indent=2,ensure_ascii=False)
print(a.rev,report['checks_for_candidate'],sha(out))
