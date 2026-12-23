"""Measure entry, onscreen character changes and restore on real frames without screenshots."""
from win_probe import *
import statistics
OLD=ROOT/'临时/Wingless-Polish-20261221/qa'
PINS={'after01':'dd43b300e4cb4c53d9f2d312700f0a29746057462d4298cda6dac40bad6a852e',
      'story05':'e43511ee8912fec6a10abdb9d01f3bba637b399cbfe66b1a470e8d11fbd88a00',
      'dense13':'f616570156edb4264a29af761bba90511ded5e982e1b67beab289673b4e48aa8'}
def read_old(key):
    path=OLD/key/'probe.gd'
    assert digest(path)==PINS[key]
    t=path.read_text('utf8')
    t=edit(t,'/Wingless-Polish-20261221/qa/','/Wingless-FinalOpt-20261222/核验/windows/')
    t=edit(t,'folder.begins_with("X:/")','folder.begins_with("E:/")')
    return edit(t,'folder.get_base_dir().path_join("host/Wingless.exe")','"'+(GAME/'Wingless.exe').as_posix()+'"')

def identity(t,base,helper=None):
    patch=''
    if base:
        for name in [PCK,'wingless_display_1440.pck']:
            patch+='\tif not ProjectSettings.load_resource_pack("'+(SRC/name).as_posix()+'"):\n\t\tget_tree().quit(80)\n\t\treturn\n'
    if helper:patch+='\tif not ProjectSettings.load_resource_pack("'+helper.as_posix()+'"):\n\t\tget_tree().quit(81)\n\t\treturn\n'
    pins=load(QA/'assembly.json')['inputs']
    for k in ['formal/presentation.gd','formal/unified_picture_store.gd','formal/vendor/execution_store.gd','formal/portrait_reuse.gd']:
        sig=digest(TEMP/'base'/k) if base else pins[k]
        patch+='\tif FileAccess.get_sha256("res://'+k+'")!="'+sig+'":\n\t\tget_tree().quit(82)\n\t\treturn\n'
    patch+='\tdata.baseline='+('true' if base else 'false')+'\n'
    t=edit(t,'\tdeadline=Time.get_ticks_msec()+770000',patch+'\tdeadline=Time.get_ticks_msec()+770000')
    if not base:t=edit(t,'\tdata.ok=data.errors.is_empty()','\tdata.art=load("res://fast/art.gd")._stats.duplicate()\n\tdata.ok=data.errors.is_empty()')
    return t
def story_source(base=False,event=True):
    t=read_old('after01')
    t=edit(t,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()','\tdata.motion_cache=load("res://motion/asset_io.gd").stats()')
    t=edit(t,'\t\tawait visit(row[0],row[1])','''		await visit(row[0],row[1])
		if not check(current.get("hit",false) and current.has("settled"),"asset-"+row[0]):return
		if row[0]=="ot" and not check(current.get("loaded",false) and current.has("restored"),"restored"):return''')
    if event:
        event_test=read_old('story05').split('func event_case()',1)[1].split('func run_case()',1)[0]
        t+='\n\nfunc event_case()'+event_test
        t=edit(t,'\tcheck(not game._playing and game.all_ages_enabled(),"finished")','\tawait event_case()\n\tcheck(not game._playing and game.all_ages_enabled(),"finished")')
    return identity(t,base)
def summary(result):
    rep={}
    for key,visit in result['visits'].items():
        draws=visit['draws']
        elapsed=[r[2] for r in draws if r[2]>0]
        changes=[r[2] for r in draws if r[-1]]
        def ms(x):return round(x/1000,2)
        rep[key]={'lines':visit['count'],'entry':ms(visit['opened']['us']-visit['entry']),'duration':ms(visit['end']-visit['entry']),
                  'max':ms(max(elapsed)),'above33':sum(n>33333 for n in elapsed),'changes':len(changes),
                  'max_change':ms(max(changes,default=0)),'sum_changes':ms(sum(changes)),
                  'restore':ms(visit.get('restore_return',0)-visit.get('restore_start',0))}
    print(rep,result.get('art'),result.get('motion_cache'),flush=True)
    return rep
def run(label,base,event=True):
    data=run_case(label,'bench',story_source(base,event).encode(),710,base=base)
    assert data['baseline']==base and len(data['visits'])==4
    if event:assert len(data['motion'])==2
    save_json(QA/'windows'/label/'summary.json',summary(data))
if __name__=='__main__':run(sys.argv[1],'--base' in sys.argv,'--short' not in sys.argv)
