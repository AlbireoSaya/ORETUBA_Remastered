"""Try the bundled Godot exporter's token cache on startup scripts only.
No scenes, art, media, native libraries or executable are exported here.
"""
from paths import *
from host import private,environment,SDK,seat
from qualify import closure
import re,zipfile
from build import overwrite_scratch
PRESET='''[preset.0]
name="Windows Desktop"
platform="Windows Desktop"
runnable=false
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
script_export_mode=2

[preset.0.options]
custom_template/debug=""
custom_template/release=""
binary_format/embed_pck=false
binary_format/architecture="x86_64"
application/modify_resources=false
'''
PROJECT='''config_version=5
[application]
config/name="Wingless Script Lexing"
[rendering]
renderer/rendering_method="gl_compatibility"
'''
def select(src):
    # Keep audited scripts as raw, byte-identical text. The player performs
    # run-time source checks for these and their complete transitive preloads.
    meta=json.loads((QA/'assembly.json').read_bytes())
    stay=set(n for w in meta['witness'].values() for n in w['members'])
    stay.update(closure(src,['formal/session_cues.gd','formal/ot_approx_program.gd']))
    stay.update(['formal/main_opening_stage_witness.gd','formal/presentation_optional_inputs.gd',
                 'formal/age_intermission.gd','formal/ui/h12_reading_note.gd','formal/presentation.gd','formal/np_r10_audio.gd'])
    for name,data in src.items():
        if name.endswith('.gd'):
            stay.update(x.decode() for x in re.findall(rb'FileAccess\.(?:get_sha256|file_exists|get_file_as_bytes)\("res://([a-zA-Z0-9_/-]+\.gd)"',data))
    return {k:d for k,d in src.items() if k.endswith('.gd') and k not in stay and not k.startswith('fast/')}
def export(label,brief=False):
    pk,h,_=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    files=select(src)
    if brief:files={n:files[n] for n in ['formal/player.gd','formal/portrait_reuse.gd','formal/session.gd'] if n in files}
    out=QA/'tokens'/label
    env=environment(out)
    cache=out/'source'
    safe_write(cache/'project.godot',PROJECT.encode())
    safe_write(cache/'export_presets.cfg',PRESET.encode())
    # A content-addressed input makes it impossible to accidentally export the game.
    for name,payload in files.items():
        safe_write(cache/(sha(payload)+'.gd'),payload)
    target=out/'lexemes.zip'
    cmd=[str(SDK),'--headless','--path',cache.as_posix(),'--log-file',(out/'engine.log').as_posix(),
        '--export-pack','Windows Desktop',target.as_posix()]
    with seat():ok=private(cmd,out,env,timeout=300)
    print('tokenizer',ok,len(files),target.exists())
    if not target.exists():print((out/'engine.log').read_text(encoding='utf8',errors='replace')[-912:]);return
    rows={}
    result={}
    with zipfile.ZipFile(target) as z:
        tokens=[n for n in z.namelist() if n.endswith('.gdc')]
        print('tokens',len(tokens),'members',len(z.namelist()),'raw',sum(map(len,files.values())))
        if not tokens:print(z.namelist()[:5]);return
        for name,raw in files.items():
            leaf=sha(raw)+'.gd'
            payload=z.read(leaf+'c')
            assert payload[:4]==b'GDSC' and sha(raw).encode() in z.read(leaf+'.remap')
            r=z.read(leaf+'.remap').replace(leaf.encode(),name.encode())
            rows[name]=[sha(raw),sha(payload),len(payload)]
            result[name+'c']=payload
            result[name+'.remap']=r
    print('compressed',sum(len(x)for x in result.values()))
    save_json(out/'index.json',rows)
    safe_write(out/'lexemes.pck',pk.encode(h,result))
    return out
if __name__=='__main__':export(sys.argv[1],'--smoke' in sys.argv)
