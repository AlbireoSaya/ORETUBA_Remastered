"""Cross-check shipped atlas and authored marks, then run the real headless consumers."""
import json, hashlib, re, sys, os, subprocess
from pathlib import Path
from collections import Counter
W=Path(__file__).resolve().parent
P=W.parents[3]
ROOT=P.parents[1]
D=ROOT/'成品/我们没有翅膀_Godot试玩/formal_data/流程图'
T=ROOT/'临时/翼重制攻坚-20261212/flow/r02-qa'
U=P/'UI组/六套界面体验稿-r01'
T.mkdir(exist_ok=True,parents=True)
marks=U/'十二月来信-r06/marks.js'
src=marks.read_text('utf-8-sig')
a,c=(json.loads((D/(f+'-r01.json')).read_text('utf8')) for f in ['route-atlas','chapter-directory'])
mark=json.JSONDecoder().raw_decode(src.split('const chapterMarks=')[1])[0]
entries=json.JSONDecoder().raw_decode(src.split('entryIds=')[1])[0]
get_hash=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
raw={f'{p["id"]}|{s["id"]}|{n["slot_id"]}':n for p in a['views'] for s in p['sections'] for n in s['nodes']}
unq={n['node_id'] for n in raw.values()}
not_cards=set(c['chapters'])-unq
assert not_cards==set(c['ordinary_ota_children'])|set(c['prelude_native_frames'])
assert not set(mark)-unq
for p in a['views']:
 if p['id'] in entries:
  main=next(s for s in p['sections'] if s['kind']=='main')
  assert main['route_entry_node']==entries[p['id']] and mark[entries[p['id']]]==p['id']
exp={n:mark.get(n,'common') for n in sorted(unq)}
unknown=[n for n in unq if n not in mark and not n.startswith('OT:')]
assert not unknown,unknown
# Find a concrete state offering a unique route-winning row for each heroine.
# Carry the prefix from the actual root and score table, so mutually exclusive
# contexts are never collapsed into a fictitious unconditional recommendation.
def guide_samples():
    g=a['main_reachability'];ctx=json.loads((D/'flow-guide-context-r01.json').read_text('utf8'))
    samples={}
    for bit,hero in enumerate(g['routes']):
        winning=[];witness={}
        for i,(scene,goal,arcs) in enumerate(g['states']):
            winning.append(bool(goal & (1<<bit)) or any(winning[n] for n,_,_ in arcs))
            for m in {m for _,m,_ in arcs if m>=0}:
                winners={row for n,menu,row in arcs if menu==m and winning[n]}
                others={row for n,menu,row in arcs if menu==m and not winning[n]}
                menu_id=g['menus'][m]
                if (len(winners)==1 and others-winners and menu_id not in ctx['neutral_menus']
                    and not ctx['target_neutral_states'].get(menu_id,{}).get(str(i),0)&(1<<bit)
                    and ctx['scores'][i]):
                    witness[i]=(menu_id,'row-'+str(min(winners)))
        for profile,start in ctx['root_states'].items():
            if not winning[start]: continue
            states={start:{}}
            for i in range(start,-1,-1):
                if i not in states:continue
                scene,goal,arcs=g['states'][i]
                if i in witness:
                    menu,row=witness[i]
                    flags={k:int(v) for k,v in zip(ctx['flag_order'],profile)}
                    flags.update({str(791+k):int(char,16) for k,char in enumerate(ctx['scores'][i][0])})
                    samples[hero]=dict(flags=flags,scene=g['chapters'][scene],prefix=states[i],menu=menu,row=row)
                    break
                for n,m,row in arcs:
                    if winning[n] and n not in states:
                        states[n]=dict(states[i])
                        if m>=0: states[n][g['menus'][m]]='row-'+str(row)
            if hero in samples:break
    assert set(samples)==set(g['routes'])
    return samples
def ot_credits():
    folder=D.parent/'执行稿/r07'
    credits={}
    for scene in json.loads((folder/'manifest.json').read_text('utf8'))['scenes']:
        if scene['source']!='OT':continue
        raw=(folder/scene['file']).read_bytes()
        if b'child_seen_bank' not in raw:continue
        assert hashlib.sha256(raw).hexdigest()==scene['sha256']
        for step in json.loads(raw)['steps']:
            args=step.get('args',{})
            if 'child_seen_bank' not in args:continue
            seen=args['child_seen_bank'];resume=args['parent_resume']['completion']
            assert seen['when']=='normal_credits_completion_only' and seen['global']==7
            credits[step['id']]=dict(watched_only='7:'+str(seen['array_index']),completion=resume,sha256=scene['sha256'])
    assert len(credits)==5 and credits['ot-3195:s01_17a.sob:credits']['completion']['global']==480
    return credits
report={'credits':ot_credits(),'guide_samples':guide_samples(),'marks':exp,'entries':entries,'cards':len(raw),'unique':len(unq),'source':dict(Counter(n.split(':')[0] for n in unq)),
        'ordinary_ota_children':len(c['ordinary_ota_children']),'prelude_native_frames':len(c['prelude_native_frames']),
        'part_count':sum(len(p['sections']) for p in a['views']),
        'hashes':{p.name:get_hash(p) for p in (marks,D/'route-atlas-r01.json',D/'chapter-directory-r01.json',U/'十二月来信-r06/route.js',U/'十二月来信-r07/jump.js',U/'终版-r12/接线交接说明-r12.md')}}
print({k:v for k,v in report.items() if k not in ['hashes','marks','guide_samples','credits']},flush=True)
(T/'reference.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if '--source' in sys.argv:sys.exit(0)
env=os.environ.copy();env['A1_OUT']=str(T)
run=[sys.executable,'-B','-X','utf8',str(W.parent/'release/light.py'),'flow','--with','core','runtime','script','--script',str(W/'audit.gd'),'--timeout','180']
raise SystemExit(subprocess.run(run,cwd=ROOT,env=env).returncode)

