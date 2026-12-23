"""Guarded logic-e05. No ticket means only a local, engine-free input check."""
from __future__ import annotations
import hashlib,json,os,re,sys
from pathlib import Path
from diagnose import F,HERE,I,sha
from check_batch import BIN, APP, check, confined, fixtures, require, run, SCENE, seed_fingerprints, setup_seed, write
from check_rolling04 import labels, suite as prior_suite
_private_tmp={k:os.environ[k] for k in ('TEMP','TMP','TMPDIR')}
from rolling05c import PCK as PACKAGE, RESOURCE, RESOURCE_PIN, HERE05, inputs, verify_pack
os.environ.update(_private_tmp)

MASK='827425478a6a9b0a20c12ab0d2dbfebfa75407fd4c2047fc63b03928bf1dfa53'
INPUTS='f56c8aa1abbf51ef99b2ea29b23f44d9c2ae1e74b17415b9cde1cf1bcf8b08b9'
REMOVED={'no_proof','warm_hit','resource_call','wrong_root','wrong_size','wrong_sha','no_promote','expired'}
EXTRA={'catalog_lookup_absent','picture_lookup_absent','site_index_absent','one_cpu_direct','two_cpu_direct',
       'root_direct','limited_pool_direct','pool_restored','native_limit','cold_route','warm_route'}

# The two simulated reports exercise the unchanged production CPU policy
# through the actual Catalog branch. The limited pool check below uses no
# test subclass. ProjectSettings is restored in this private QA process.
SERIAL=r'''class ReportedCpu extends Pictures:
	var reported := 1
	func preflight_workers() -> int:
		return Pictures._preflight_worker_limit(reported,-1)


class ObserveDirect extends RefCounted:
	var visits := 0
	var serial := true
	func preflight_inherited(scene: String, pin: Dictionary, flags: Dictionary, catalog) -> Dictionary:
		visits += 1
		serial = serial and catalog._active_batch == null and scene == "demo" and pin == {"v":1} and flags == {"905":0}
		return {"ok":true,"n":visits}


func _direct_once(instance: RefCounted) -> bool:
	var observer := ObserveDirect.new()
	var result: Dictionary = instance.preflight_inherited(observer,"demo",{"v":1},{"905":0})
	return result == {"ok":true,"n":1} and observer.serial and observer.visits==1 and instance.get("_active_batch")==null


func _serial_checks() -> void:
	var instance := Catalog.new()
	var pictures = instance._pictures
	var script_ref := load("res://formal/presentation_catalog.gd") as Script
	checks.catalog_lookup_absent = script_ref!=null and not script_ref.has_method("cached_motion_texture") and not instance.has_method("cached_motion_texture")
	checks.picture_lookup_absent = not pictures.has_method("peek_motion_texture")
	var absent := true
	for desc: Dictionary in pictures.get_property_list():
		if desc.name == "_request_sites":
			absent = false
	checks.site_index_absent = absent
	var simulated := ReportedCpu.new()
	simulated._root = folder
	instance._pictures = simulated
	simulated.reported = 1
	checks.one_cpu_direct = simulated.preflight_workers()==0 and _direct_once(instance)
	simulated.reported = 2
	checks.two_cpu_direct = simulated.preflight_workers()==0 and _direct_once(instance)
	instance._pictures = pictures
	pictures._root = "res://"
	checks.root_direct = pictures.preflight_workers()==0 and _direct_once(instance)
	pictures._root = folder
	var setting := "threading/worker_pool/max_threads"
	var had := ProjectSettings.has_setting(setting)
	var previous: Variant = ProjectSettings.get_setting(setting, null)
	var native: int = pictures.preflight_workers()
	ProjectSettings.set_setting(setting,1)
	var direct: bool = pictures.preflight_workers()==0 and _direct_once(instance)
	if had:
		ProjectSettings.set_setting(setting, previous)
	else:
		ProjectSettings.clear(setting)
	checks.limited_pool_direct = direct
	checks.pool_restored = ProjectSettings.has_setting(setting)==had and ProjectSettings.get_setting(setting,null)==previous and pictures.preflight_workers()==native
	var visible := OS.get_processor_count()
	var configured := int(ProjectSettings.get_setting(setting,-1))
	checks.native_limit = native == Pictures._preflight_worker_limit(visible,configured)
	release_detail["hardware"] = {"reported":visible,"configured":configured,"workers":native,"pool_one_direct":direct}


'''
def suite():
    original=prior_suite()
    assert sha(original.encode())=='cbe86a5139f85c7b2ed948f29edccbe109507515b5ccdf1eb6a5767fccdd1194'
    src=original[:original.index('func _peek()')]+SERIAL+original[original.index('func _slot()'):]
    src=src.replace('\t_peek()\n','\t_serial_checks()\n')
    start=src.index('\tchecks.lru = ')
    end=src.index('\tchecks.request_source = ',start)
    src=src[:start]+'''	checks.lru = pictures._loaded_scenes.size()==Pictures.SCENES_LIMIT and not pictures._loaded_scenes.has(Pictures._scene_key("OT","site-0"))
	checks.reload = pictures.exact_requests_at("OT","site-0",2,"station").size()==2 and pictures._loaded_scenes.size()==Pictures.SCENES_LIMIT
'''+src[end:]
    marker='\tchecks.disallow = '
    assert src.count(marker)==1
    src=src.replace(marker,'''	var cold := Catalog.new()
	cold._pictures._root = p._root
	cold._pictures._configured = true
	cold._pictures._scene_pins = p._scene_pins.duplicate(true)
	var cold_result: Dictionary = cold.preflight_inherited(program,"demo",pin,flags)
	checks.cold_route = cold_result==admitted and cold._active_batch==null and cold._pictures._preflight_decoded.size()==1
	var warm_result: Dictionary = cold.preflight_inherited(program,"demo",pin,flags)
	checks.warm_route = warm_result==admitted and cold._active_batch==null and cold._pictures._preflight_decoded.size()==1
'''+marker)
    all_labels=labels(src)
    assert set(all_labels)==(set(labels(original))-REMOVED)|EXTRA and len(all_labels)==75
    return src.replace('checks.size() == 72','checks.size() == 75')

def verify_inputs():
    table,changes,evidence=inputs()
    record=verify_pack(table,changes,evidence)
    assert evidence['pck']==MASK and sha(record)==INPUTS and (HERE05/'inputs.json').read_bytes()==record
    assert all((HERE05/'project'/k).read_bytes()==v for k,v in changes.items())
    check(RESOURCE,RESOURCE_PIN)

def preflight(pack, pin):
    require(__debug__ and sys.dont_write_bytecode, 'use python -B')
    confined(HERE)
    for key in ('TEMP', 'TMP', 'TMPDIR'):
        confined(Path(os.environ[key]), HERE)
    verify_inputs()
    check(pack,pin)
    root=json.loads((I/'base/root.json').read_bytes())
    bins={name:check(BIN/name,record['sha256']) for name,record in root.items() if name.endswith(('.dll','.exe'))}
    seed=seed_fingerprints('pair')
    require(seed==json.loads((F.parent/'metrics/fixtures.json').read_bytes())['pair'],'old QA fixture drift')
    fixtures()
    return bins,seed,labels(suite())

def main(args):
    label, *ticket = args
    require(re.fullmatch('logic-e[a-z0-9-]{1,19}',label), 'isolated label')
    pack, pin = PACKAGE, MASK
    bins, fixture, labels = preflight(pack, pin)
    if not ticket:
        print('preflight only', len(labels), len(bins), hashlib.sha256(suite().encode('utf8')).hexdigest(), check(Path(__file__)))
        return
    require(ticket == ['--seat', label], 'handed-off label required')
    out = HERE / label
    out.mkdir()
    confined(out,HERE)
    host = out/'host'
    host.mkdir()
    env = {'QA_OUT':str(out)}
    for key, sub in {'APPDATA':'roaming','LOCALAPPDATA':'local','TEMP':'temp','TMP':'temp','TMPDIR':'temp','USERPROFILE':'home'}.items():
        d = out/sub
        d.mkdir(exist_ok=True)
        env[key] = str(d)
    profile = out/'roaming'/APP
    profile.mkdir(parents=True)
    require(setup_seed('pair', profile) == fixture, 'seed changed')
    for name in bins:
        os.link(BIN/name,host/name)
    os.link(pack, host/'Wingless.pck')
    os.link(RESOURCE,host/RESOURCE.name)
    fixtures(out)
    (host/'qa_logic.gd').write_text(suite(),'utf8',newline='\n')
    (host/'qa_logic.tscn').write_text(SCENE,'utf8',newline='\n')
    (host/'override.cfg').write_text('[application]\nrun/main_scene="res://qa_logic.tscn"\n','utf8',newline='\n')
    inventory = {file.name:check(file) for file in host.iterdir()}
    require(inventory[RESOURCE.name]==RESOURCE_PIN and inventory['Wingless.pck']==pin and all(inventory[n]==h for n,h in bins.items()), 'binary drift')
    write(out/'launch.json', {'expected':labels,'fixture':fixture,'inputs':inventory,'runner':check(Path(__file__)),
          'seat':check(F.parent/'metrics/seat.py'),'pack':pin,'desktop':'private','audio':'Dummy'})
    cmd = [str(host/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(out/'game.log')]
    result = run(cmd,host,env,out,45)
    log = (out/'game.log').read_text('utf8',errors='replace')
    require(inventory=={file.name:check(file) for file in host.iterdir()}, 'host drift')
    require(all(check(profile/key)==expected for key,expected in fixture.items()), 'read-only fixture changed')
    report = json.loads((out/'logical.json').read_bytes()) if (out/'logical.json').is_file() else {}
    failed = [name for name in labels if report.get('checks',{}).get(name) is not True]
    ok = bool(not failed and report.get('ok') and result.get('pid')==report.get('pid') and result['returncode']==0 and 'ERROR' not in log)
    verdict = {'ok':ok,'failed':failed,'total':len(labels),'returncode':result['returncode'],'errors':log.count('ERROR')}
    write(out/'verdict.json',verdict)
    print(json.dumps(verdict,ensure_ascii=False))
    require(ok,'Inspect isolated receipt')

if __name__=='__main__':
    main(sys.argv[1:])
