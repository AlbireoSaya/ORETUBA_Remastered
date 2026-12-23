"""Replay established all-ages Win32 input tests directly in the sole optimized installation."""
from win_probe import *
import hashlib
ROOT_CASE=ROOT/'临时/Wingless-FullMotion-20261219/formal/regression'
CASE={
 'journey':('journey08b','c08abb83770efae6656e741bd66ff949f3bd4d34275b76f914cc27ebb44815a4'),
 'restores':('restores08','f46c566b262485b9c681c01e0c12da570011d2a681177a7272ad1342716bbc52'),
 'full':('cross08','c873cbcaecec1d0d0e4bd17543d971f959d01da0da9434f09f763cc55006502b'),
}
def script_for(scenario):
    block_name,expected=CASE[scenario]
    prior=ROOT_CASE/block_name
    run=load(prior/'run.json')
    assert run['case']==scenario and run['probe']==expected==digest(prior/'probe.gd')
    assert digest(prior/scenario/'seed.json')=='05be4ccf608e0734aba36d8881a61ba3ed91d3af5a74ba7daae1e4401a0993e1'
    t=(prior/'probe.gd').read_text('utf8')
    t=edit(t,'/Wingless-FullMotion-20261219/formal/regression/','/Wingless-FinalOpt-20261222/核验/windows/')
    t=edit(t,'folder.begins_with("X:/")','folder.begins_with("E:/")')
    t=edit(t,'folder.get_base_dir().path_join("host/Wingless.exe")','"'+(GAME/'Wingless.exe').as_posix()+'"')
    if scenario=='full':
        t=edit(t,'OS.get_executable_path().get_base_dir().path_join("actors_qa.gd")','folder.path_join("actors_qa.gd")')
        t=edit(t,'var script=load("res://actors_qa.gd")','''var script:=GDScript.new()
	script.source_code=FileAccess.get_file_as_string(script_path)
	if script.reload()!=OK:
		get_tree().quit(17)
		return''')
    if scenario=='journey':
        t=edit(t,'\tif not ui.favorites.has(favorite):await press(actions._buttons[1])','''	var fav:Button=actions._buttons[1]
		data.fav_before=[fav.visible,fav.is_visible_in_tree(),fav.disabled,str(fav.get_global_rect()),favorite.length(),ui.favorites.size()]
		if not ui.favorites.has(favorite):await press(fav)
		var hover:=get_window().gui_get_hovered_control()
		data.fav_after=[str(hover.get_path()) if hover else "-",favorite==ui._favorite_key(),ui.favorites.size(),fav.is_visible_in_tree()]'''.replace('\n\t\t','\n\t'))
    assert 'save_png' not in t and 'store_buffer' not in t
    return t

def versioned(t,baseline=False):
    from profile_motion import identity
    t=edit(t,'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    return identity(t,baseline)

def diagnose(code):
    return edit(code,'\tif not ok:data.errors.append(label)','''	if not ok:
		data.errors.append(label)
		if is_instance_valid(game):
			data.diag={"where":_location(),"kind":game._state.get("kind",""),"playing":game._playing,
				"overlay":str(game._overlay.name) if is_instance_valid(game._overlay) else "",
				"status":game._status_heading.text,"details":game._status_note.text.left(352),
				"title":game._title_status.text.left(250),"navigation":game._navigation.has_confirmation(),
				"title_art":game._ui.artwork.is_visible_in_tree(),"confirmation":game._confirm.visible}''')

ACTORS_PIN='148b1387755d2df750bced4f60f92c58c9119bae9f1be1203edd5a589a529b4e'
def actor_reader(path,base):
    """Keep the original hard-coded identity SHA and all pose checks.
    The indexed package must reassemble the exact bytes, including whitespace."""
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ACTORS_PIN
    if base:return raw
    text=edit(raw.decode('utf8').replace('\r\n','\n'),'''	var path := "res://motion/identity/source-OTV.json"
	var sha := FileAccess.get_sha256(path)''','''	var reader:=preload("res://fast/portraits.gd")
	var directory:=reader._table("source-OTV")
	var contents:=reader._span(directory,[0,int(directory.get("length",0))])
	_check(contents.size()==108179,"strict-view/source-bytes")
	var ctx:=HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	if not contents.is_empty():ctx.update(contents)
	var sha:=ctx.finish().hex_encode()''')
    text=edit(text,'var source: Variant=JSON.parse_string(FileAccess.get_file_as_string(path))','''var source: Variant=JSON.parse_string(contents.get_string_from_utf8())
	_check(var_to_bytes(source)==var_to_bytes(reader.full("source-OTV")),"strict-view/full")''')
    return text.encode()

def route(label,scenario,quality='live',source='final'):
    assert quality in ('live','off')
    assert source in ('final','base')
    p=ROOT_CASE/CASE[scenario][0]/scenario
    if scenario=='full':actors=actor_reader(p.parent/'host/actors_qa.gd',source=='base')
    seed=load(p/'seed.json')
    def init(out):
        cleared(out)
        assert all(digest(out/PROFILE/k)==v for k,v in seed.items())
        if scenario=='journey':
            slot='formal-saves-cleared/auto-02.a.save'
            path=ROOT_CASE/'journey08/journey'/PROFILE/slot
            assert digest(path)=='0b33bf0aced28acdfecb6705e3c5a10d8335dd8cad6b32aaa57abe4512fc7ca7'
            safe_write(out/PROFILE/slot,path.read_bytes())
        if scenario=='full':
            safe_write(out/'actors_qa.gd',actors)
        assert digest(p/'inputs.json')==load(p.parent/'run.json')['seed']
        assert all(digest(out/PROFILE/k)==v for k,v in load(p/'inputs.json').items())
    code=diagnose(script_for(scenario))
    if scenario=='full' and source!='base':
        code=edit(code,ACTORS_PIN,hashlib.sha256(actors).hexdigest())
    if source=='base':code=versioned(code,True)
    r=run_case(label,scenario,code.encode(),805,seed=init,extra={'STORY_MODE':quality,'STORY_ACTORS_QA':''},base=source=='base')
    reference=load(p/'result.json')
    assert r['all_ages'] and reference['ok'] and not r['errors']
    dest=QA/'windows'/label/scenario
    if scenario=='full':
        actor=load(dest/'actors-qa.json')
        assert actor['script']==digest(dest/'actors_qa.gd') and actor['prior']==digest(dest/'result.json')
        assert actor['test']['ok'] and actor['all_ages']
    if quality=='live':assert r['checks']==reference['checks'],set(r['checks'])^set(reference['checks'])
    details={}
    for sub,pin in r.get('frozen',{}).items():
        assert re.fullmatch('[A-Za-z_-]+',sub) and digest(dest/(sub+'.json'))==pin
        observed=load(dest/(sub+'.json'))
        old=load(p/(sub+'.json'))
        assert observed['ok'] and observed['all_ages'] and not observed['errors']
        if quality=='live':assert observed['checks']==old['checks'],(sub,set(observed['checks'])^set(old['checks']))
        details[sub]=len(observed['checks'])
    print(label,'bound',details,flush=True)
if __name__=='__main__':route(*sys.argv[1:])
