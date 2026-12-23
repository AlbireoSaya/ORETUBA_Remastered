"""Bounded private, disposable pre-decode tickets for the chapter confirmation.
The offline vocabulary is a performance hint. It cannot supply a scene, title,
bookmark, picture, voice, snapshot, proof or any other story information.
"""
from paths import *
from overlay import edit,read
import re
PROOF=QA/'chapter-pictures.json'

def hints(items,art):
    selected={}
    for item in items:
        name=item['id']
        assert item.get('entered') and name not in selected
        reads,verified=item['images']
        assert set(reads)<=set(verified) and set(verified)<=art.keys()
        # Traces can hit live textures left by a previous visit. Include the
        # few verified parts of a normal snapshot but never preload the long
        # lists of a whole-program proof or unrelated visual spans.
        keys=reads+[v for v in verified if v not in reads and len(verified)<=6]
        keys=[v for v in keys if 65536<=int(art[v][1])*int(art[v][2])*4<=48*1048576]
        if keys:selected[name]=keys[:10]
    return selected

def publish(prefix='chartscan'):
    from entry_compare import report_batch,normalized,events
    from compression import zstd
    assert not PROOF.exists()
    catalog,actual,meta=report_batch(prefix,False)
    baseline,old,facts=report_batch('waitref',True)
    assert catalog==baseline and list(actual)==list(old) and len(old)==651
    pk,_,_=pck()
    assert digest(GAME/PCK)==next(iter(meta.values()))['pck']
    data=pk.parse((GAME/PCK).read_bytes())
    art=json.loads(zstd.decompress(data['fast/art.idx']))
    for key,r in actual.items():
        a,b=normalized(r),normalized(old[key])
        a.pop('images')
        assert a==b,(key,[k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)])
        for kind in ('procedures','completions'):
            assert events(r,kind)==events(old[key],kind),(key,kind)
    out=hints(actual.values(),art)
    assert len(out)>350
    save_json(PROOF,dict(origin=PIN,scripts=meta,baseline=facts,art=sha(data['fast/art.idx']),checked=len(actual),hints=out))
    print('checked',len(actual),'eligible',len(out),'keys',sum(map(len,out.values())),'distinct',len(set().union(*out.values())))

def index(art):
    d=json.loads(PROOF.read_bytes())
    assert d['origin']==PIN and d['checked']==651 and len(d['scripts'])==4
    for name,values in {**d['scripts'],**d['baseline']}.items():
        assert digest(QA/'windows'/name/'entries/result.json')==values['sha256']
    rows=d['hints']
    assert 350<=len(rows)<=651
    for key,parts in rows.items():
        assert 0<len(parts)<=10 and len(set(parts))==len(parts)
        assert all(k in art and re.fullmatch('[0-9a-f]{64}',k) for k in parts)
    return rows

def install(src,new):
    assert sha(new['fast/art.idx'])==json.loads(PROOF.read_bytes())['art']
    new['fast/arrival.gd']=read('fast/arrival.gd').encode()
    k='formal/navigation.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'var _pending_chapter := ""','''var _pending_chapter := ""
var _arrival:=preload("res://fast/arrival.gd").new()
var _arrival_root:=""''')
    t=edit(t,'func _ready() -> void:\n','func _ready() -> void:\n\tadd_child(_arrival)\n')
    t=edit(t,'\t_preview.configure(formal_data_root,','\t_arrival_root=formal_data_root\n\t_preview.configure(formal_data_root,')
    t=edit(t,'\t\t\t_pending_chapter = node_id\n','\t\t\t_pending_chapter = node_id\n\t\t\t_arrival.prepare(node_id,_arrival_root)\n')
    t=edit(t,'\t_history.cancel()\n\t_pending_entry = ""','\t_arrival.discard()\n\t_history.cancel()\n\t_pending_entry = ""')
    t=edit(t,'func _begin_restore() -> void:\n\t_restoring = true','''func _begin_restore() -> void:
	_restoring = true
	_arrival.admit(_pending_chapter)''')
    new[k]=t.encode()
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'if plan.paths.has(path) or plan.paths.size()>=128 or FastArt._resident.has(path):continue','if plan.paths.has(path) or plan.paths.size()>=128 or FastArt._resident.has(path) or preload("res://fast/arrival.gd").staged(path):continue')
    # A confirmation can finish during the first draw. Recheck at the
    # actual submission as well as when constructing the optional plan.
    assert t.count('FastArt.warm(')==4
    t=t.replace('FastArt.warm(','preload("res://fast/arrival.gd").warm(')
    new[k]=t.encode()
    # Only consumers actually reached by the trace. Keep the fast path of
    # gallery viewers, on-screen animation and inactive actors unchanged.
    targets=('formal/unified_picture_store.gd','formal/portrait_reuse.gd','formal/otv_stage_pilot.gd')
    changed=[]
    for path,value in (src|new).items():
        if not (path in targets or (path.startswith('prelude_stage') and path.endswith('.gd'))):continue
        if b'FastArt.decode(' not in value:continue
        new[path]=value.replace(b'FastArt.decode(',b'preload("res://fast/arrival.gd").decode(')
        changed.append(path)
    assert set(targets)<=set(changed)

if __name__=='__main__':publish(*sys.argv[1:])
