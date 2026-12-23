"""Pack verified optional lookups and the internal NP graph in Godot's native types.

The external documents are still authenticated from the selected directory. Only
the 35 embedded graphs read exclusively by np_r10_graph are replaced in the PCK.
Do not conflate legacy NP visuals, which have different readers.
"""
from overlay import add,edit,read
from paths import *
from compression import zstd
import re
ROOT_NP='formal/np_r10_data/'
INDEX=QA/'route-tables'
SCRIPTS=('session_cues','session_cues_pre_r17','otr_aya06_program','otr_aya_picture_projection',
    'ot_native_eyecatch_scope','ota_eyecatch_control','ota_service_presentation','otr_stage_span',
    'ot_whole_owner_plan','ot_lighting_write_capabilities','presentation_catalog')
def keys(src):
    n=sorted(k for k in src if k.startswith(ROOT_NP) and not k.startswith(ROOT_NP+'legacy_'))
    assert len(n)==35 and all(k.endswith('.json') for k in n)
    for k,v in src.items():
        if k.endswith('.gd') and ROOT_NP.encode() in v:
            assert b'legacy_' in v,k
    return n

def paths(src):
    names=set()
    for name in SCRIPTS:
        names.update(re.findall(r'"([\w.14_-]+\.json)"',src['formal/'+name+'.gd'].decode()))
    keys_on_disk=[]
    for relative in ('formal_data','formal_data/pre-ot-r17'):
        for name in sorted(names):
            k=relative+'/'+name
            f=SRC/k
            if f.is_file() and 40000<=f.stat().st_size<1800000 and (GAME/k).is_file():
                keys_on_disk.append(k)
    return sorted(keys_on_disk)+['res://'+k for k in keys(src)]

def setup(target):
    _,_,src=pck()
    save_json(target/'extra-list.json',paths(src))

def compile(label):
    from host import unit
    _,_,src=pck()
    out=QA/'runs'/label
    if not (out/'result.json').is_file():unit('extrabuild',label)
    meta=json.loads((out/'result.json').read_bytes())
    assert meta['mode']=='extrabuild' and meta['ok']
    items=json.loads((out/'extra-map.json').read_bytes())
    assert items.keys()==set(paths(src))
    raw=(out/'extra.bin').read_bytes()
    blob=bytearray(b'WFO-EXTRA-1'+bytes(5))
    by_id={}
    np={}
    lengths={}
    orig=0
    for k in sorted(items):
        pin,offset,size,digest_in,expanded=items[k]
        r=src[k[6:]] if k.startswith('res://') else (SRC/k).read_bytes()
        assert pin==sha(r) and not r.startswith(b'\xef\xbb\xbf')
        if k.startswith('res://'):np[k]=pin
        else:assert (GAME/k).read_bytes()==r
        packet=raw[offset:offset+size]
        assert sha(packet)==digest_in and len(packet)==expanded
        assert 0<len(packet)<=64*2**20
        if pin in by_id:
            o,n=by_id[pin][0:2]
            assert zstd.decompress(blob[o:o+n])==packet
        else:
            frame=zstd.compress(packet,level=15)
            assert zstd.decompress(frame)==packet
            by_id[pin]=[len(blob),len(frame),len(packet),sha(frame)]
            blob+=frame
        orig+=len(r)
        lengths[len(r)]=True
    save_json(INDEX/'entries.json',dict(source=PIN,digest=sha(blob),by_id=by_id,np=np,lengths=sorted(lengths),paths=paths(src)))
    safe_write(INDEX/'extra.bin',blob)
    print('Extra tables',len(items),len(np),orig,len(blob),sha(blob))

def embedded(src):
    data=json.loads((INDEX/'entries.json').read_bytes())
    assert data['source']==PIN and {'res://'+k:sha(src[k]) for k in keys(src)}==data['np']
    return keys(src)

DECL='const FastTables := preload("res://fast/extra.gd")\n'
def install(src,new):
    meta=json.loads((INDEX/'entries.json').read_bytes())
    blob=(INDEX/'extra.bin').read_bytes()
    assert meta['source']==PIN and sha(blob)==meta['digest']
    assert len(meta['paths'])==65 and len(embedded(src))==35
    s=read('fast/extra.gd')
    for key,spec in [('GRAPH',meta['np']),('LENGTHS',meta['lengths']),('ROWS',meta['by_id'])]:
        s=edit(s,'@'+key+'@',json.dumps(spec,separators=(',',':')))
    new['fast/extra.bin']=blob
    new['fast/extra.gd']=s.encode()
    k='formal/np_r10_graph.gd'
    s=add(new.get(k,src[k]).decode(),DECL)
    s=edit(s,'\tvar path := _root.path_join(file)','''	var path := _root.path_join(file)
	if _root==DEFAULT_ROOT and not FileAccess.file_exists(path) and FastTables.GRAPH.has(path):
		var graph:Variant=FastTables.graph(path,fingerprint)
		if graph is Dictionary:return graph
		last_error="NP 原位文件缺失或指纹不符 %s。"%path
		return {}''')
    s=edit(s,'var result: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))',
             'var result: Variant = FastTables.parse_bytes(FileAccess.get_file_as_bytes(path))')
    new[k]=s.encode()
    for name in SCRIPTS:
        k='formal/'+name+'.gd'
        s=add(new.get(k,src[k]).decode().replace('\r\n','\n'),DECL)
        if name in ('session_cues_pre_r17','session_cues'):
            s=edit(s,'JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\\ufeff"))',
                      'FastTables.parse_bytes(bytes,true)')
            part=r'(?m)^(\t+)var hash := HashingContext\.new\(\)\n\1hash\.start\(HashingContext\.HASH_SHA256\)\n\1hash\.update\(bytes\)\n\1((?:var )?digest :?= )hash\.finish\(\)\.hex_encode\(\)'
            s,n=re.subn(part,r'\1\2FastTables.Data.sha(bytes)',s)
            assert n==1
        elif name=='otr_aya_picture_projection':
            s=edit(s,'\tvar hash := HashingContext.new()\n\thash.start(HashingContext.HASH_SHA256)\n\thash.update(bytes)\n\tif hash.finish().hex_encode() != FILE_SHA:',
                  '\tif FastTables.Data.sha(bytes) != FILE_SHA:')
            s=edit(s,'JSON.parse_string(bytes.get_string_from_utf8())','FastTables.parse_bytes(bytes)')
        elif name=='ot_lighting_write_capabilities':
            s=edit(s,'JSON.parse_string(text)','FastTables.parse_text(text)')
        else:
            arg={'ota_eyecatch_control':'leaf','otr_stage_span':'p'}.get(name,'path')
            method='FastArchive' if name in ('ot_whole_owner_plan','otr_stage_span','presentation_catalog') else 'FileAccess'
            for token in ([arg,'chapter_path'] if name=='otr_aya06_program' else [arg]):
                s=edit(s,'JSON.parse_string('+method+'.get_file_as_string('+token+'))','FastTables.document('+token+')')
                if method=='FileAccess':
                    s=s.replace('FileAccess.get_sha256('+token+')','FastTables.Data.Integrity.file('+token+')')
        assert 'FastTables.' in s,k
        new[k]=s.encode()

if __name__=='__main__':compile(*sys.argv[1:])
