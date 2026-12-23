"""Native OTR page handoff and numeric OT slot identity. Compose on the archived actor layer; no in-place edits."""
import assemble as m
from assemble import A,F,B,I,ROOT,D,U,UA,files,digest,read,sub,span,plug,Path
import json,re,zipfile,collections

R05='34fe6af636f8a11105129005575fb7192d2608043e55d6c4806b766a319e72df'
ARCHIVE='f4762b384e95b9039e36a29a86b136f7a01005c6273db74026ef8d4499caf92b'
CHANGED={'formal/otr_aya06_runtime.gd','formal/presentation_stage.gd'}

def baseline():
    archive=D/'versions/r05.zip'
    assert digest(archive.read_bytes())==ARCHIVE
    files.clear()
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==109 and not z.testzip()
        sig=z.read('seals/r05.json')
        assert digest(sig)==R05
        expected=json.loads(sig)['files']
        data=json.loads(z.read('inputs.json'))
        m.sources.clear()
        m.sources.update(data['sources'])
        for name,record in expected.items():
            raw=z.read('project/'+name)
            assert digest(raw)==record['sha256']==data['project'][name]
            files[name]=raw
        assert m.manifest()==z.read('inputs.json')
    return files.copy()


def native():
    name='formal/otr_aya06_runtime.gd'
    s=files[name].decode()
    s=sub(s,'_begin_poses(host,before,after)','_begin_poses(host,before,after,site,render)')
    s=sub(s,'func _drop_overlay() -> void:', 'func _drop_overlay() -> void:\n\t_pose_targets.clear()')
    s=sub(s,'if _clock-float(_active.start) >= 150.0:', 'if _clock-float(_active.start) >= (float(_active.ms)*0.5 if int(_active.effect.type) == 2 else 150.0):')
    s=s[:s.index('func _begin_poses(')]+plug('aya06-r06.gdpart')
    files[name]=s.encode()


def slots():
    name='formal/presentation_stage.gd'
    s=files[name].decode()
    head='func apply(command: String, args: Dictionary, asset: Dictionary, catalog, wait_for_end: bool) -> Dictionary:'
    s=sub(s,head,head.replace('wait_for_end: bool)','wait_for_end: bool, source: String = "")')+"""
	# JSON numbers arrive as floats. Only the six numeric OT source slots
	# are the same keys as the physical stage's integer indices.
	if source == "OT" and command in ["stage.sprite_show","stage.layer_show","stage.cutin",
			"stage.sprite_place","stage.sprite_move","stage.sprite_z","stage.sprite_remove","stage.layer_remove"]:
		var index: Variant = args.get("slot")
		if index is float and index >= 0.0 and index <= 5.0 and index == floorf(index):
			args = args.duplicate()
			args["slot"] = int(index)""")
    s=sub(s,'value = catalog.restore_miy_stage(value, source_reference)','value = _verified_legacy_alias(value,source_reference)\n\tvalue = catalog.restore_miy_stage(value, source_reference)')
    s+='\n\n'+plug('legacy-r06.gdpart')
    files[name]=s.encode()


def staged():
    old=baseline()
    native()
    slots()
    assert {k for k,v in files.items() if old.get(k)!=v}==CHANGED
    m.parse_all(files)
    out=D/'r06dev'
    for name in sorted(CHANGED):
        p=out/'project'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists() or p.read_bytes()!=files[name]:p.write_bytes(files[name])
    (out/'inputs.json').write_bytes(m.manifest())
    delta={name:digest(files[name]) for name in sorted(CHANGED)}
    (out/'delta.json').write_text(json.dumps(delta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('stage06',len(old),digest(m.manifest()),delta)
    return out


if __name__=='__main__':
    staged()
