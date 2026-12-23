"""Rerun the original Windows proofs on both roots, account for all data reads."""
from paths import *
import re
from overlay import block, edit, read, add, HASH

CHECKS = (
    ('formal/main_opening_stage_witness.gd','SOURCE_VALIDATORS_SHA256','VALIDATORS','VALIDATOR_RESOURCES'),
    ('formal/presentation_optional_inputs.gd','SOURCE_CODE_SHA256','CODE_SCRIPTS','CODE_RESOURCES'),
)

def listed(text,key):
    field=text.split('const '+key+' := [',1)[1].split(']',1)[0]
    return re.findall('"res://([^"]+)"',field)

def closure(code, files):
    names=set(files)
    scan=list(names)
    while scan:
        for name in re.findall(r'preload\("res://([^"]+)"\)',code[scan.pop()].decode('utf8')):
            if name not in names:
                names.add(name)
                if name.endswith('.gd'):scan.append(name)
    return names

def trace(code):
    names=closure(code,['formal/presentation_prepared_data.gd'])
    diff={'fast/qa_access.gd':(HERE/'trace.gd').read_bytes()}
    for name in names:
        if not name.endswith('.gd'):continue
        t=code[name].decode('utf8')
        t2=re.sub(r'FileAccess\.(get_file_as_bytes|get_file_as_string|open|file_exists|get_sha256)\(',r'preload("res://fast/qa_access.gd").\1(',t)
        if t!=t2:diff[name]=t2.encode('utf8')
    return diff

def harness(out, mode):
    t=(ATTACK/'perf/qualify.gd').read_text(encoding='utf-8-sig')
    t=edit(t,'extends SceneTree','extends RefCounted')
    t=block(t,'func _initialize():','func check(','''
func execute(root: String, folder: String, inventory: bool) -> Dictionary:
    data_root = root
    output = folder
    if inventory:
        var access = load("res://fast/qa_access.gd")
        var full = Prepared.new()
        access.paths.clear()
        check(full.configure_stages(data_root), "traced stages")
        report.stage_paths = access.paths.duplicate()
        access.paths.clear()
        check(full.configure_optional(data_root), "traced optional")
        report.optional_paths = access.paths.duplicate()
    else:
        var t := Time.get_ticks_msec()
        test_owners()
        report.owner_ms = Time.get_ticks_msec()-t
        t = Time.get_ticks_msec()
        test_cues()
        report.cue_ms = Time.get_ticks_msec()-t
        t = Time.get_ticks_msec()
        test_visual()
        report.visual_ms = Time.get_ticks_msec()-t
        report.stage_identity = Witness._validators_match(true)
        report.optional_identity = Extras._code_matches(true)
    report.errors = errors
    var fp = FileAccess.open(output.path_join("qualified.json"), FileAccess.WRITE)
    fp.store_string(JSON.stringify(report, "  "))
    fp.close()
    return report
'''.replace('    ','\t').lstrip())
    t=block(t,'func run():','func field(','')
    safe_write(out/'qualification.gd',t.encode())

def qualify_catalogs(src,new):
    """Recheck the two Win32 source-script variants against their original
    directory validator lists, then bind the new code to the same data.
    Never accept a changed header, remapped code, or an unlisted dependency.
    """
    proof={}
    for model in ('ot_approx_scene_catalog','session_cue_catalog'):
        visual=model=='ot_approx_scene_catalog'
        key='formal/'+model+'.gd'
        original=src[key].decode()
        body=new[key].decode()
        def leaves(label):
            return re.findall(r'"([^"]+)"',original.split('const '+label+' := [',1)[1].split(']',1)[0])
        def name(leaf):
            return leaf[6:] if leaf.startswith('res://') else 'formal/'+leaf
        validators=leaves('VALIDATORS')
        before=list(map(name,validators+leaves('A1_EXTRA')))
        old=sha('\n'.join(sha(src[n])for n in before).encode())
        assert 'const A1_RAW_SHA256 := "'+old+'"' in original
        # The previous Windows variant already had a fixed, independently
        # admitted delta against the older catalog producer.
        prior={s:sha(src[name(s)])for s in validators}
        prior.update(dict(re.findall(r'original\["([^"]+)"\] = "([a-f0-9]{64})"',original)))
        assert len(prior)==len(validators)
        code=src|new
        additions=sorted(closure(code,before)-set(before)-{key})
        assert additions and all(x.startswith('fast/') and x.endswith('.gd') for x in additions)
        after=before+additions
        new_pin=sha('\n'.join(sha(code[n])for n in after).encode())
        body=edit(body,old,new_pin)
        line='const A1_EXTRA := ['
        at=body.index(']',body.index(line)+len(line))
        head=body[:at].rstrip().removesuffix(',')
        body=head+',\n'+''.join('\t"res://'+f+'",\n' for f in additions)+body[at:]
        if visual:
            body=edit(body,'\n\t\t\tvar path := "res://formal/".path_join(leaf)',
                      '\n\t\t\tvar path := leaf if leaf.begins_with("res://") else "res://formal/".path_join(leaf)')
        start=body.index('\t\tvar original := source.duplicate()')
        if visual:start=body.index('\t\t# Only the three differences')
        end=body.index('\t\tif expected != original:',start)
        body=body[:start]+'\t\t# Exact validator set from the pinned R01 input catalog.\n\t\tvar original := '+json.dumps(prior,separators=(',',':'))+'\n'+body[end:]
        new[key]=body.encode()
        proof[model]={'previous':old,'after':new_pin,'producer':prior,'files':{k:sha(code[k]) for k in after}}
    return proof

def refreshed(src, new):
    code=src|new
    result={}
    meta={}
    for name,key,scripts,resources in CHECKS:
        t=src[name].decode()
        originals=listed(t,scripts)
        assets=listed(t,resources)
        def chain(names, source):
            return sha('\n'.join(sha(source[n]) for n in names).encode())
        old=chain(originals+assets,src)
        assert ('const '+key+' := "'+old+'"') in t, (key,old)
        extra=sorted(closure(code,originals+['fast/archive.gd'])-set(originals+assets))
        added=[n for n in extra if n.endswith('.gd')]
        other=[n for n in extra if not n.endswith('.gd')]
        if 'fast/data.gd' in added:
            other.extend(['fast/art.idx','fast/voices.idx','fast/waves.idx','fast/documents.idx','fast/archive.idx'])
        if 'fast/arrival.gd' in added and 'fast/arrivals.idx' in code:
            other.append('fast/arrivals.idx')
        for field,names in ((scripts,added),(resources,other)):
            if not names:continue
            head='const '+field+' := [\n'
            t=edit(t,head,head+''.join('\t"res://'+n+'",\n' for n in names))
        files=listed(t,scripts)+listed(t,resources)
        sig=chain(files,code)
        t=edit(t,old,sig)
        from archive import DECLARE
        t=add(t,DECLARE)
        t=edit(t,'\t\t\tdigest = FileAccess.get_sha256(path)','\t\t\tdigest = FastArchive.get_sha256(path)')
        t=edit(t,'if not FileAccess.file_exists(path):','if not FastArchive.file_exists(path):')
        if name=='formal/main_opening_stage_witness.gd':
            import launch
            t=launch.stage(t)
        result[name]=t.encode()
        meta[name]={'before':old,'after':sig,'members':{n:sha(code[n]) for n in files}}
    return result,meta
