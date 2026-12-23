"""Source-pinned SE Task usage and authoritative restore identity catalogue.

Uses existing lossless parser; never serializes dialogue. Does not execute
the game or change source scripts/shared converters.
"""
from pathlib import Path
import argparse,collections,csv,hashlib,json,re,sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[7]
G=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组'
U=G/'统一运行底座/adapters/otv'
sys.path.insert(0,str(G/'工具'))
import otv_scene_frontend_base as BASE
def pin(p):return {'path':str(p),'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()}

def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    raw=json.loads((U/'data/raw-source-index-r01.json').read_text('utf-8'))
    targets=json.loads((U/'data/misaki-target-batch-r01.json').read_text('utf-8'))
    route_path=Path(targets['source_tables']['route_delta']['path']);route=json.loads(route_path.read_text('utf-8'))
    connections={'S01_14J2'}
    for part in ['route_from_S02_03G_to_Type8','after_Task5780_to_M01_01']:
        for edge in route[part]['natural_edges']:connections.update([edge['from'],edge['to']])
    m=set(targets['scope']['target_scenes']);scope=m|connections
    parse=BASE.load_parser();sites=[];types=collections.Counter();patterns=collections.Counter()
    for row in raw['scenes']:
        src=Path(row['source']);data=src.read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
        blocks=parse(data)
        for node in blocks['nodes']:
            props={blocks['records'][line-1]['key']:BASE.split_raw_value(blocks['records'][line-1]['value_raw'])[0] for line in node['properties']}
            ty=props.get('Tasktype','');types[ty]+=bool(ty)
            if ty not in ['SePlay','SeStop']:continue
            pp={k:v for k,v in props.items() if k!='Tasktype'}
            sites.append({'scene':row['scene'],'product_scope':'M_unique' if row['scene'] in m else 'necessary_connection' if row['scene'] in connections else 'outside_product_subset',
              'source_sha256':row['sha256'],'source_path':row['source'],'source_task_name':node['name'],'runtime_node_id':node['id'],'source_line':node['header_line'],
              'type':ty,'parameters':pp,'native_mode':('play_fadein' if int(pp.get('Div','0'))>0 else 'play_immediate') if ty=='SePlay' else ('stop_selected' if int(pp.get('SE','-1'))>=0 else 'stop_both' if int(pp.get('Wait','0'))!=1 else 'no_stop'),
              'same_family_source_binding':True})
            patterns[(ty,pp.get('Wait','<absent>'),pp.get('Div','<absent>'),'selected' if 'SE' in pp else 'all')]+=1
    def summary(rows):
        return {'sites':len(rows),'scenes':len({r['scene'] for r in rows}),'task_types':dict(collections.Counter(r['type'] for r in rows)),
          'native_modes':dict(collections.Counter(r['native_mode'] for r in rows)),'Wait1':sum(r['parameters'].get('Wait')=='1' for r in rows)}
    inventory={'schema':'s2905-se-usage/1','source_scenes':463,'source_pins':pin(U/'data/raw-source-index-r01.json'),'route_map':pin(route_path),
      'scope_policy':'M27 plus source-indexed necessary route connections; route facts are not actual reachability/route pass',
      'M_unique_scenes':sorted(m),'necessary_connection_scenes':sorted(connections),'summaries':{'all':summary(sites),'product_subset':summary([r for r in sites if r['scene'] in scope]),'M_unique':summary([r for r in sites if r['scene'] in m])},
      'parameter_patterns':[{'type':k[0],'Wait':k[1],'Div':k[2],'selector':k[3],'count':n} for k,n in patterns.most_common()],
      'all_task_type_inventory':dict(types),'sites':sites,'limitations':['static branch use only','no original full PSV dynamic oracle located','targeted family behavior must be joined with original native probe and target runtime evidence']}
    (out/'se-usage-r01.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2)+'\n','utf-8')
    identities=collections.defaultdict(set);origins=[]
    for p in sorted((U/'data/otv_control_resource_map/shards').glob('*.tjs')):
        for match in re.finditer(r'key: "se:(\d+)", availability: %\[.*?consumer: "([^"]+)"',p.read_text('utf-8')):
            sid=int(match[1]);consumer=match[2]
            if '/se/' not in consumer.replace('\\','/'):raise ValueError('SE catalogue consumer type mismatch')
            identities[Path(consumer).name.lower()].add(sid)
        origins.append(pin(p))
    audio_table=Path(BASE.AUDIO_TABLE)
    for row in csv.reader(audio_table.open(encoding='utf-8-sig'),delimiter='\t'):
        if len(row)>=6 and row[0]=='se' and row[5]:identities[Path(row[5]).name.lower()].add(int(row[1]))
    unique={k:next(iter(v)) for k,v in identities.items() if len(v)==1};ambiguous={k:sorted(v) for k,v in identities.items() if len(v)>1}
    lines=['// Source catalogue identity only; never infer a SE id from a filename pattern.','var OTV_SE_RESOURCE_IDS = %[']
    rows=sorted(unique.items())
    for i,(name,sid) in enumerate(rows):lines.append(json.dumps(name)+' => '+str(sid)+(',' if i+1<len(rows) else ''))
    lines.append('];');(U/'data/otv_se_resource_ids.tjs').write_text('\n'.join(lines)+'\n','utf-8')
    identities_report={'schema':'s2905-se-resource-identities/1','unique_names':len(unique),'ambiguous':ambiguous,'table':unique,
      'control_map_shard_pins':origins,'legacy_audio_table':pin(audio_table),'policy':'authoritative consumer filename joins only; unknown active restored identities are blocked, never guessed'}
    (out/'se-resource-identities-r01.json').write_text(json.dumps(identities_report,ensure_ascii=False,indent=2)+'\n','utf-8')
    print(json.dumps({'all':inventory['summaries']['all'],'product':inventory['summaries']['product_subset'],'M':inventory['summaries']['M_unique'],'identity_names':len(unique),'ambiguous':len(ambiguous)}))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);build(ap.parse_args().out)
