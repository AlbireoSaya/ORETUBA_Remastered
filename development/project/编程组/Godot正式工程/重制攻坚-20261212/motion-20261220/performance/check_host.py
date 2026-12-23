"""Isolated logic check. Only the operator holding the desktop handoff runs it."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

from diagnose import F, HERE, I, ROOT
sys.path.insert(0, str(F.parent/'metrics'))
from seat import run, write, require, confined
from run import BIN, APP, seed_fingerprints, setup_seed, check

MASK = '4bc978c189cb5bea1f84b9cc3de56dfc6fb9fcad6ff96923384cb152f4805adb'
PACKAGE = HERE/'experiment02/diagnostic/Wingless.pck'
SCENE = ('[gd_scene load_steps=2 format=3]\n'
         '[ext_resource type="Script" path="res://qa_logic.gd" id="1"]\n'
         '[node name="Check" type="Node"]\nscript = ExtResource("1")\n')


def suite(slot_only=False):
    main=(F/'checks.gd').read_text('utf8')
    if slot_only:
        intro = main[:main.index('func _steps()')].replace('\t_steps()\n\t_file_integrity()\n\t_requests()\n\t_peek()\n','\t_scope_cases()\n')
        fixture = main[main.index('func _write_fixture('):main.index('func _file_integrity()')]
        return intro.replace('checks.size() == 46','checks.size() == 36') + fixture + main[main.index('func _slot()'):] + '\n\n' + (F/'slot_checks.gd').read_text('utf8')
    return main.replace('\t_slot()\n','\t_slot()\n\t_worker_cases()\n').replace('checks.size() == 46','checks.size() == 61') + '\n\n'+ (F/'worker_checks.gd').read_text('utf8')


def fixtures(out=None):
    folder=ROOT/'临时/翼重制后端-20261218/mod10/fixtures'
    a='3b44ab4bd9593cca3bed6ff87d74ca27dd81dedd6ab8d420ff79df5028a698bb'
    b='514cf363dc4e0f7f824f08548c88a2e3298a850e33c5ca282d1e41469815f7b7'
    c='accd4b84d20ea7903a505785d621cecd3af0e8f50cd638f17a7c873fb55a09bf'
    for sha, ext, digest in [(a,'',a),(b,'',b),(b,'.test',c)]:
        relative='objects/'+sha[:2]+'/'+sha+'.png'+ext
        src=folder/relative
        check(src,digest)
        if out:
            dest=out/'fixtures'/relative
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
            check(dest,digest)


def preflight(pack: Path, pin: str, slot_only=False):
    require(__debug__ and sys.dont_write_bytecode, 'use python -B')
    confined(HERE)
    for key in ('TEMP', 'TMP', 'TMPDIR'):
        confined(Path(os.environ[key]), HERE)
    check(pack, pin)
    root = json.loads((I/'base/root.json').read_bytes())
    bins = {}
    for name, record in root.items():
        if name.endswith(('.dll', '.exe')):
            bins[name] = check(BIN/name,record['sha256'])
    fixture = seed_fingerprints('pair')
    require(fixture == json.loads((F.parent/'metrics/fixtures.json').read_bytes())['pair'], 'old QA fixture drift')
    if not slot_only:
        fixtures()
    checks = suite(slot_only)
    labels = re.findall(r'(?m)^\s*checks\.([a-z_]+) = ', checks)
    require(len(set(labels)) == len(labels) == (36 if slot_only else 61), 'coverage drift')
    return bins, fixture, labels


def main(args):
    label, *ticket = args
    require(re.fullmatch('logic-[a-z0-9-]{1,20}',label), 'isolated label')
    slot_only = label.startswith('logic-c')
    pack, pin = PACKAGE, MASK
    if slot_only:
        pack = HERE/'experiment03/diagnostic/Wingless.pck'
        pin = '75a85959683006c22f157d6fcc7584aa8648b73d6ea9bfc1c8b9ce297a7fe600'
    bins, fixture, labels = preflight(pack, pin, slot_only)
    if not ticket:
        print('preflight only', len(labels), len(bins), hashlib.sha256(suite(slot_only).encode('utf8')).hexdigest(), check(Path(__file__)))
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
    if not slot_only:
        fixtures(out)
    (host/'qa_logic.gd').write_text(suite(slot_only),'utf8',newline='\n')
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
