"""Prepare the existing graph's tables. Epochs, visibility, choices and
per-session tokens remain the sole responsibility of their original owners."""
from paths import *
from overlay import edit,read
from compression import zstd

ROOT='formal_data/流程图/'
REG='prelude-source/resource-review/full-flow-shell-next/registry.json'
ROWS={ROOT+k+'.jsonl':field for k,field in [('节点','node_id'),('连接证据','edge_id'),('OT原收口控制','scene'),('亚衣流程补充','edge_id')]}
TABLES=[ROOT+k+'.json'for k in ('视图','route-atlas-r01','flow-guide-context-r01','chapter-directory-r01')]+[
        'formal_data/otr-cursor-receipts.json','formal_data/影片合同-r01.json',REG]+list(ROWS)
BOX=QA/'flow'
def setup(out):
    _,_,src=pck()
    safe_write(out/'old_graph.gd',src['formal/vendor/flow_navigation.gd'])
    save_json(out/'flow.json',{k:ROWS.get(k,'')for k in TABLES})
def bake(label):
    folder=QA/'runs'/label
    r=json.loads((folder/'result.json').read_bytes())
    assert r['ok'] and r['mode']=='flow' and r['flow']['count']==len(TABLES)
    buf=bytearray()
    pins={}
    for k in TABLES:
        name=r['flow']['rows'][k]
        assert Path(name).name==name and name.startswith("text_")
        raw=(folder/name).read_bytes()
        assert len(raw)<64*2**20 and digest(SRC/k)==r['flow']['checks'][k]
        frame=zstd.compress(raw,level=17)
        assert zstd.decompress(frame)==raw
        pins[k]=[digest(SRC/k),len(buf),len(frame),len(raw),sha(frame)]
        buf.extend(frame)
    safe_write(BOX/'rows.bin',buf)
    save_json(BOX/'rows.json',{'base':PIN,'rows':pins,'sha':sha(buf)})
    print('Ready',len(pins),len(buf))
def extend(rows,blob):
    raw=(BOX/'rows.bin').read_bytes()
    pins=json.loads((BOX/'rows.json').read_bytes())
    assert pins['base']==PIN and sha(raw)==pins['sha'] and set(pins['rows'])==set(TABLES)
    for k in TABLES:
        assert k not in rows
        row=pins['rows'][k]
        row[1]+=len(blob)
        rows[k]=row
    return blob+raw

def install(src,new):
    load='preload("res://fast/ledger.gd").document'
    for name,expr,reader in [
            ('flow_route_atlas','path','FileAccess'),('navigation_chapter_directory','path','FileAccess'),
            ('flow_guide_recommendation','context_path','FileAccess'),('controls','path','FastArchive'),
            ('controls_ot','film_path','FastArchive'),('vendor/flow_navigation','view_path','FileAccess')]:
        k='formal/'+name+'.gd'
        t=new.get(k,src[k]).decode()
        t=edit(t,f'JSON.parse_string({reader}.get_file_as_string({expr}))',f'{load}({expr})')
        if name=='flow_guide_recommendation':
            t=edit(t,'JSON.parse_string(atlas.get_string_from_utf8())','preload("res://fast/ledger.gd").from_bytes(atlas_path,atlas)')
        new[k]=t.encode()
    k='formal/vendor/flow_navigation.gd'
    new[k]=edit(new[k].decode(),'func _read_jsonl(path: String, id_field: String) -> Dictionary:\n','''func _read_jsonl(path: String, id_field: String) -> Dictionary:
	var index:Variant=preload("res://fast/ledger.gd").by_field(path,id_field)
	if index is Dictionary:return index
''').encode()
    assert 'FastData.document_sha(base.path_join(f))' in new['prelude_full_flow_shell.gd'].decode()
if __name__=='__main__':bake(sys.argv[1])
