"""Same guarded host as logic-d01. New isolated rolling-window cases only."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys

from diagnose import F, HERE, I, sha
from check_batch import BIN, APP, check, confined, fixtures, require, run, SCENE, seed_fingerprints, setup_seed, write
from check_batch import suite as old_suite

PACKAGE=HERE/'experiment05/diagnostic/Wingless.pck'
MASK='147092b56d982ea760a6eaf4d44db73345db0d1392259e6d954ccc930f69f16c'
SOURCES={
    'check_batch.py':'27086107bc52a4519bbecdb832c6aaf6a07d3a9ec0ec293a2326b85d8761d27d',
    'checks.gd':'062e7ecd5a64d179191c67847320eb4d1f9b451e1d7437f501432ad5e999d995',
    'worker_checks.gd':'b4ab8e5d86cdf7d31b4fed6352287745d12856df22cb21cdff6718e891df782c',
    'batch_checks.gd':'39edc02b958379e193a507342d677f929937c25d6edc17426ae7e104cb77041c',
    'rolling_checks.gd':'e69f1b99f5588a7fa731890ebfb4d4d0f8b74094a1dc9a996edf1f6db5c46dfd',
}
COUNT=66
def labels(script):
    return re.findall(r'(?m)^\s*checks\.([a-z_]+) = ',script)

def suite():
    for n,pin in SOURCES.items():
        require(sha((F/n).read_bytes())==pin,n)
    old=old_suite()
    src=old.replace('checks.size() == 43','checks.size() == '+str(COUNT))
    src=src.replace('checks.join_small_group = Pictures.join_preflight_jobs(jobs) and jobs[main].image.get_size()==Vector2i(16,16) and jobs[patch].image.get_size()==Vector2i(8,8)',
        '''_rolling_limits(base_path,current,large,small)
	var window := Pictures.RasterWindow.new()
	window.workers = 2
	window.queue = [jobs[main],jobs[patch]]
	var enqueued := window.prepare(main)
	checks.bound_open = enqueued and window.ids.size()==2 and window.raster_bytes==1280 and window.file_bytes==191
	var accepted := enqueued and window.claim(main)!=null
	window.advance(accepted)
	var then_patch := window.prepare(patch)''')
    src=src.replace('checks.initial = p.preflight_ot_selection(row,{},jobs)',
        '''checks.initial = then_patch and p.preflight_ot_selection(row,{},window)
	window.advance(checks.initial)
	checks.join_small_group = accepted and checks.initial and window.ids.is_empty() and jobs[main].image.get_size()==Vector2i(16,16) and jobs[patch].image.get_size()==Vector2i(8,8)''')
    src=src.replace('var moved := DirAccess.rename_absolute(current,current+".good") == OK',
        '''var stale := Pictures.RasterWindow.new()
	stale.workers = 1
	stale.queue = [Pictures.OpeningBackgrounds.Job.new(current,small)]
	checks.stale_success = stale.prepare(patch) and stale.claim(patch)!=null
	var moved := DirAccess.rename_absolute(current,current+".good") == OK''')
    src=src.replace('checks.failed_worker = not Pictures.join_preflight_jobs(denied) and denied[patch].image==null',
        '''stale.advance(false)
	var rejection := Pictures.RasterWindow.new()
	rejection.workers = 2
	rejection.queue = [denied[main],denied[patch]]
	var good_first := rejection.prepare(main) and rejection.claim(main)!=null
	rejection.advance(good_first)
	checks.failed_worker = good_first and rejection.prepare(patch) and rejection.claim(patch)==null and denied[patch].image==null
	checks.failed_drain = stale.ids.is_empty() and rejection.ids.is_empty() and rejection.workers==0 and rejection.raster_bytes==0 and rejection.file_bytes==0''')
    for tag in ('no_file_warm','changed_same_path'):
        line=next(x for x in src.splitlines() if 'checks.'+tag+' =' in x)
        src=src.replace(line,line.replace(',{},jobs)',',{},stale)'))
    src=src.replace(',{},jobs)',',{})')
    src+='\n\n'+(F/'rolling_checks.gd').read_text('utf8')
    marker='checks.warm = p.preflight_ot_selection(row,{}) and p._preflight_decoded.size()==1'
    assert src.count(marker)==1
    src=src.replace(marker,'''var fresh := Catalog.new()
	var reference = fresh._pictures
	reference._root = p._root
	reference._configured = true
	var direct_left: Image = reference._image(base_path)
	var direct_right: Image = reference._image(current)
	checks.raw_quality = _same_raster(direct_left,jobs[main].image) and _same_raster(direct_right,jobs[patch].image)
	var serial: Texture2D = reference.texture_for(row)
	var parallel: Texture2D = p.texture_for(row)
	checks.texture_quality = serial!=null and parallel!=null and _same_raster(serial.get_image(),parallel.get_image()) and serial.get_meta(Pictures.VERIFIED_RASTER_ID)==parallel.get_meta(Pictures.VERIFIED_RASTER_ID) and parallel.get_meta(Pictures.VERIFIED_RASTER_ID)=="sha256:"+patch
	'''+marker)
    src+='''
func _same_raster(left: Image, right: Image) -> bool:
	return left!=null and right!=null and left.get_size()==right.get_size() and left.get_format()==right.get_format() and left.get_data()==right.get_data()

'''
    start=src.index('\tvar orphan := Pictures.RasterWindow.new()')
    finish=src.index('\tvar released := Pictures.RasterWindow.new()',start)
    raw=src[start:finish]
    old=raw[:raw.index('\torphan = null')]
    src=src[:start]+'''	var status := _release_probe(base_path,large,main)
	orphan_debug["after_frame_dead"] = status.owner.get_ref()==null
	orphan_debug["after_frame_joined"] = status.ids.is_empty() and status.pending.is_empty()
	orphan_debug["image"] = status.job.image!=null
	checks.early_release = status.active and status.owner.get_ref()==null and status.job.image!=null
	checks.queue_cleared = status.ids.is_empty() and status.pending.is_empty()
'''+src[finish:]
    src+='\n\nfunc _release_probe(base_path: String,large: Dictionary,main: String) -> Dictionary:\n'+old+'''	var state := {"active":active,"owner":owner,"job":abandoned,"ids":orphan.ids,"pending":orphan.queue}
	orphan_debug["active"] = active
	orphan_debug["before_refs"] = orphan.get_reference_count()
	orphan = null
	orphan_debug["same_frame_dead"] = owner.get_ref()==null
	orphan_debug["same_frame_img"] = abandoned.image!=null
	orphan_debug["same_frame_joined"] = state.ids.is_empty() and state.pending.is_empty()
	return state
'''
    src=src.replace('var checks := {}','var checks := {}\nvar orphan_debug := {}')
    src=src.replace('"checks":checks}', '"checks":checks,"release_detail":orphan_debug}')
    assert set(labels(old))<=set(labels(src)) and len(set(labels(src)))==len(labels(src))==COUNT
    assert 'Pictures.join_preflight_jobs' not in src
    return src

def preflight(pack, pin):
    require(__debug__ and sys.dont_write_bytecode, 'use python -B')
    confined(HERE)
    for key in ('TEMP', 'TMP', 'TMPDIR'):
        confined(Path(os.environ[key]), HERE)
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
    fixtures(out)
    (host/'qa_logic.gd').write_text(suite(),'utf8',newline='\n')
    (host/'qa_logic.tscn').write_text(SCENE,'utf8',newline='\n')
    (host/'override.cfg').write_text('[application]\nrun/main_scene="res://qa_logic.tscn"\n','utf8',newline='\n')
    inventory = {file.name:check(file) for file in host.iterdir()}
    require(inventory['Wingless.pck']==pin and all(inventory[n]==h for n,h in bins.items()), 'binary drift')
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
