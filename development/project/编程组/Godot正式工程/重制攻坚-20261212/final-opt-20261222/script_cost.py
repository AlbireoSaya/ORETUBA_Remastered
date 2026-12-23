"""Production parser only. Temporary script panels contain no game, scene or media."""
from paths import *
import graph,offline,sys
from overlay import edit
from landing import run_case,code_for
from cold import warm_from
from take_evidence import load
SEEDS=['formal/'+k+'.gd'for k in ('title_startup','ot_approx_program','session','main_opening_preparation','presentation_catalog','presentation','player')]
TEST=r'''
	var retained:=[]
	var samples:=[]
	var path:String=@PACK@
	if path!="" and not _check(ProjectSettings.load_resource_pack(path),"probe pack"):
		_end()
		return
	var launch:=Time.get_ticks_usec()
	var total:=0
	var no_text:=0
	var remapped:=[]
	for leaf:String in @SCRIPTS@:
		var key:="res://"+leaf
		var cached:=ResourceLoader.has_cached(key)
		var mark:=Time.get_ticks_usec()
		var script=load(key)
		var elapsed:=Time.get_ticks_usec()-mark
		total+=elapsed
		if not _check(script!=null and script is GDScript and script.can_instantiate() and script.resource_path==key,leaf):break
		retained.append(script)
		var length:int=script.source_code.length()
		if length==0:no_text+=1
		if FileAccess.file_exists(key+".remap"):remapped.append(leaf)
		samples.append([leaf,elapsed,cached,length])
	result.count=samples.size()
	result.tokens=no_text
	result.requested=remapped.size()
	result.elapsed=Time.get_ticks_usec()-launch
	result.total=total
	result.samples=samples
	_end()
'''
def order(src):
    g=graph.deps(src); keys=[];opened=set()
    def push(k):
        if k in opened:return
        opened.add(k)
        for t in sorted(g.get(k,[])):push(t)
        keys.append(k)
    for k in SEEDS:push(k)
    return keys
def resolve(tag):
    if tag=='raw':return ''
    path=QA/'tokens'/tag/'lexemes.pck'
    assert path.is_file()
    meta=load(path.with_name('index.json'))
    p,_,_=pck();table=p.parse((GAME/PCK).read_bytes())
    assert all(table.get(k) and sha(table[k])==v[0]for k,v in meta.items())
    return path.as_posix()
def measure(label,tag='raw',what='cascade'):
    p,_,_=pck()
    src=p.parse((GAME/PCK).read_bytes())
    ks=order(src) if what=='detail' else SEEDS
    raw=offline.code('look').decode()
    body=TEST.replace('@SCRIPTS@',json.dumps(ks)).replace('@PACK@',json.dumps(resolve(tag),ensure_ascii=False))
    raw=raw[:raw.index('\tdata=load("res://fast/data.gd")')]+body
    offline.code=lambda mode:raw.encode()
    r=offline.evaluate('scriptcost',label)
    # The boot autoload owns progress_domain before the probe is mounted.
    earlier={k for k,t,c,n in r['samples'] if n and c and tag!='raw' and k in load(QA/'tokens'/tag/'index.json')}
    assert earlier<= {'formal/progress_domain.gd'} and r['count']==len(ks) and r['tokens']+len(earlier)==r['requested']
    report(label)
def report(label):
    r=load(QA/'runs'/label/'result.json')
    print(label,r['count'],r['tokens'],r['total']/1000)
    print([(k.rsplit('/',1)[-1],round(t/1e3,2),b,n)for k,t,b,n in sorted(r['samples'],key=lambda q:-q[1])[:14]])
def live(label,tag='raw',prior=None):
    path=resolve(tag)
    t=code_for(False,Path(path) if path else None)
    t=edit(t,'\t\t\t\t\tdata.first=Time.get_ticks_usec()', '''					data.first=Time.get_ticks_usec()
					data.player_source=game.get_script().source_code.length()
					data.session_source=game._session.get_script().source_code.length()
					data.presentation_source=game._presentation.get_script().source_code.length()''')
    t=edit(t,'\tdata.title=Time.get_ticks_usec()','\tdata.title=Time.get_ticks_usec()\n\tdata.title_source=base_title.get_script().source_code.length()')
    def seed(out):
        if prior:warm_from(out,QA/'windows'/prior/'enter')
    r=run_case(label,'enter',t.encode(),128,seed=seed,extra={'STORY_MODE':'live','WFO_MOUNT':'1'})
    print(label,{k:round(v/1000)for k,v in r.items()if type(v)==int},[round(u/1e3)for a,u in r['stalls']if u>120000])
    assert r['all_ages'] and r['checks']['steady'] and r['checks']['home'] and r['first_media'] and r['cards'][0]['audio_keys'].get('voice') and r['cards'][0]['audio_keys'].get('bgm')
    if path:assert r['session_source']==r['player_source']==r['title_source']==0 and r['presentation_source']>0
if __name__=='__main__':{'live':live,'micro':measure,'show':report}[sys.argv[1]](*sys.argv[2:])
