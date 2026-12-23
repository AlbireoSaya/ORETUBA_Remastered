"""Lossless file blocks for original input proofs, byte windows and fallback readers."""
from paths import *
from compression import zstd
import re, struct
from concurrent.futures import ThreadPoolExecutor
from overlay import edit,add

BLOCK=131072
def chosen():
    files=json.loads((QA/'unchanged.json').read_bytes())
    src=json.loads((QA/'source.json').read_bytes())
    def select(k):
        if not k.startswith('formal_data/') or k not in files:return False
        if k.endswith('.jsonl'):
            return '/资源组/剧本/scene_' in k and src[k]>1024*1024
        if not k.endswith('.json'):return False
        if k.startswith('formal_data/执行稿/r07/scenes/'):return True
        if k.startswith(('formal_data/presentation-otr-aya-native-visual-r01/','formal_data/presentation-otr-live-visual-')):
            return src[k]>=48*1024
        if k=='formal_data/image-library/index.json':return True
        return k.count('/')==1 and src[k]>=900000
    return {k:files[k] for k in sorted(src) if select(k)}

def assemble(src):
    out={}
    def one(k):
        raw=(SRC/k).read_bytes()
        pin=src[k]
        assert sha(raw)==pin and len(raw)<64*2**20
        packed=encode(raw)
        assert len(packed)<len(raw)
        safe_write(GAME/(k+'.wfc'),packed)
        return k,[len(raw),pin,len(packed),sha(packed)]
    with ThreadPoolExecutor(4) as pool:
        for k,row in pool.map(one,src,buffersize=12):out[k]=row
    save_json(QA/'archive.json',out)
    print('Lossless',len(out),sum(r[0] for r in out.values()),sum(r[2] for r in out.values()))

def encode(raw):
    frames=[]
    for start in range(0,len(raw)+1,BLOCK):
        piece=raw[start:start+BLOCK]
        frame=zstd.compress(piece,level=15)
        assert zstd.decompress(frame)==piece
        frames.append(frame)
    return (struct.pack('<4sIII',b'GCPF',2,BLOCK,len(raw))+
        struct.pack('<%dI'%len(frames),*map(len,frames))+b''.join(frames)+b'GCPF')

DECLARE='const FastArchive := preload("res://fast/archive.gd")\n'
WITNESSES={'formal/main_opening_stage_witness.gd','formal/presentation_optional_inputs.gd'}
READERS=set('''
chapter_av_restore cleared_chapter_select controls controls_ot flow_guide_cg
ot_approx_program ot_cg_write_capabilities ot_g850 ot_inherited_tail
ot_lighting_write_capabilities ot_stage_capabilities ot_stage_carry ot_stage_cg_span
ot_stage_entry ot_stage_span ot_whole_owner_plan ota_compiled_program
otr_06a_haze_preview otr_actor_target_preview otr_audio_bookmark_resume otr_refusal
otr_audio_source_program otr_route_audio_residual otr_route_stock_audio
otr_stage_span otr_state_write_caps otr_target_background_preview otr_visual_live_session
otv_bgm_program otv_cg_capabilities otv_full_stage_host otv_route_owner otv_se_program
otv_character_action_model otv_character_stage otv_stage_m01 otv_stage_pilot presentation presentation_catalog
presentation_prepared_data r24_story session session_cue_packs session_cues
session_cues_pre_r17 side_ota_chapter_program trial_ota_store unified_picture_store
session_cue_catalog ot_approx_scene_catalog otr_visual_dispatcher
'''.split())

def install(source,updates):
    members=chosen()
    book=json.loads((QA/'archive.json').read_bytes())
    assert {k:r[1] for k,r in book.items()}==members
    merged=source|updates
    selected={'formal/'+name+'.gd' for name in READERS}
    # Include remaining direct readers of any fixed program named in the archive.
    leaves={Path(k).name for k in book if k.count('/')==1}
    for k,v in merged.items():
        if k.endswith('.gd') and not k.startswith("fast/") and any(leaf.encode() in v for leaf in leaves):
            selected.add(k)
    selected-=WITNESSES
    assert selected<=set(merged),selected-set(merged)
    for key in sorted(selected):
        t=merged[key].decode('utf8')
        t=re.sub(r'FileAccess\.(file_exists|get_file_as_string|get_file_as_bytes|get_size|get_sha256)\(',r'FastArchive.\1(',t)
        t=t.replace("FastIntegrity.file(","FastArchive.get_sha256(")
        if key in ('formal/ot_approx_program.gd','formal/session_cue_packs.gd','formal/controls.gd'):
            t,n=re.subn(r'FileAccess\.open\(path,\s*FileAccess.READ\)',r'FastArchive.open_read(path)',t)
            assert n==1,(key,n)
        if key=='formal/session.gd':
            t=edit(t,'var index: Variant = JSON.parse_string(FastArchive.get_file_as_string(manifest))',
                   'var index: Variant = FastArchive.Data.document(manifest)')
        if 'FastArchive.' in t:
            inherited=key in ('formal/controls.gd','formal/otv_full_stage_host.gd','formal/otv_stage_m01.gd')
            updates[key]=(t if inherited else add(t,DECLARE)).encode()
    for leaf in ('archive','manuscript'):
        key='fast/'+leaf+'.gd'
        updates[key]=(HERE/key).read_bytes()
    key='fast/art.gd'
    t=add(merged[key].decode(),DECLARE)
    t=edit(t,'return FileAccess.file_exists(path)','return FastArchive.file_exists(path)')
    t=edit(t,'return Data.Integrity.file(path)','return FastArchive.get_sha256(path)')
    updates[key]=t.encode()
    for key in ('formal/vendor/execution_store.gd','execution_store.gd'):
        t=merged[key].decode()
        t=edit(t,'var _cached_text: Dictionary = {}','var _cached_text: Dictionary = {}\nvar _reader := preload("res://fast/manuscript.gd").new()')
        t,n=re.subn(r'(?m)^(func open_manifest\(.*\n)',r'\1\t_reader.reset()\n',t)
        assert n==1
        t=edit(t,'FileAccess.open(_text_root.path_join(reference["file"]), FileAccess.READ)','_reader.at(_text_root.path_join(reference["file"]))')
        t=edit(t,'\tfile.close()\n','')
        updates[key]=t.encode()
    key='formal/side_ota.gd'
    t=add(merged[key].decode(),DECLARE)
    t=edit(t,'FileAccess.open(text_root.path_join(ref["file"]), FileAccess.READ)','FastArchive.open_read(text_root.path_join(ref["file"]))')
    updates[key]=t.encode()
    return book

if __name__=='__main__':
    check_root()
    selected=chosen()
    print('selected',len(selected),flush=True)
    if '--create' in sys.argv:
        from deploy import idle
        idle()
        lower_priority()
        assemble(selected)
