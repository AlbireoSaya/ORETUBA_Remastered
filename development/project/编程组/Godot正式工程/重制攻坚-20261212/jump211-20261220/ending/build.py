"""Generate or verify the two-story-ED scripts. Strict pins; refuse existing files on --emit."""
from pathlib import Path
from hashlib import sha256
import sys,json
if not(sys.dont_write_bytecode and sys.flags.isolated and __debug__):raise SystemExit('Use python -B -I -X utf8')
P=Path(__file__).resolve().parent
Y=P.parents[1]
R=next(p for p in P.parents if (p/'Galgame.md').is_file())
U=R/'临时/Wingless-Jump211-20261220/ending'
BASE=R/'临时/Wingless-Stage210-20261220/release/stage01/Wingless.pck'
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
def sha(b):return sha256(b).hexdigest()
base='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
raw=BASE.read_bytes()
assert sha(raw)==base
pack=parse(raw)
film='formal/ui/ending/film.gd'
story='formal/ui/story_completion.gd'
inputs={film:'1ddedc56908af14909683371e223f61d3ce0f6c1157da7eb1941350f235ae664',
        story:'374049c959a6c79ee590e04e7595d836f17a62b3df2fd21a0630687f75cf1bed'}
assert all(sha(pack[k])==v for k,v in inputs.items())
def bound(path,b):
    if '--emit' in sys.argv and __name__=='__main__':
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb')as h:h.write(b)
    assert path.read_bytes()==b,path
def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
new_story=change(pack[story].decode(),'await current.run(key,_host._ui.values,settings,decoder)',
                                         'await current.run_story_ending(key,_host._ui.values,settings,decoder)')
s=pack[film].decode()
s=change(s,'var _key: String','var _key: String\nvar _story_ending:=false')
signature='func run(key:String, options:Dictionary, args:Dictionary={}, external=null) -> Dictionary:'
s=change(s,signature,signature+'''
	return await _run(key,options,args,external,false)


# Only the verified story cue enters here. Both gallery views use run().
func run_story_ending(key:String, options:Dictionary, args:Dictionary, external) -> Dictionary:
	return await _run(key,options,args,external,true)


func _run(key:String, options:Dictionary, args:Dictionary, external, story:bool) -> Dictionary:
	_story_ending=story and external!=null and key in Library.PEOPLE''')
s=change(s,'\t\t_controls()\n','''		# No transport, timed label, focus target or pointer hot zone, even
		# before the first frame or during a paused or retried story film.
		if not _story_ending:_controls()
''')
s=change(s,'\tvar now:=Time.get_ticks_msec()','\tif _story_ending:return\n\tvar now:=Time.get_ticks_msec()')
for button in ['_mute_button','_play_button']:
    lines=s.splitlines(keepends=True)
    display=''.join(x for x in lines if x.startswith('\t'+button+'.'))
    assert len(display.splitlines())==2 and 'tooltip_text' in display
    s=change(s,display,'\tif not _story_ending:\n'+''.join('\t'+x for x in display.splitlines(keepends=True)))
s=change(s,'\tif _leaving:\n\t\t_bar.hide()', '\tif _leaving and not _story_ending:\n\t\t_bar.hide()')
s=change(s,'\tif event is InputEventMouseMotion:', '''	if _story_ending:
		# Consume both edges so presses and releases cannot drive the story
		# or a focused control underneath the film. The error UI above still
		# handles retry/skip. Keep the decoder as the sole skip authority.
		if not event.is_pressed() or event.is_echo() or event.is_canceled():return true
		if event is InputEventKey:
			if event.alt_pressed or event.ctrl_pressed or event.meta_pressed or event.shift_pressed:return true
			match event.keycode:
				KEY_S, KEY_ESCAPE:_skip()
				KEY_SPACE:_pause()
				KEY_M:_mute()
		elif event is InputEventJoypadButton and event.is_action_pressed("ui_cancel"):
			_skip()
		return true
	if event is InputEventMouseMotion:''')
outputs={film:s.encode(),story:new_story.encode()}
for k,b in outputs.items():bound(P/'project'/k,b)
unchanged=['formal/ui/ending/library.gd','formal/player.gd','formal/presentation.gd','formal/presentation_movie.gd','formal/cinema_gesture.gd','gallery/gallery.gd']
manifest={'base':base,'builder':sha(Path(__file__).read_bytes()),
 'files':{k:{'base':inputs[k],'sha256':sha(v),'bytes':len(v)}for k,v in outputs.items()},
 'references':{k:sha(pack[k])for k in unchanged}}
bound(P/'r01.json',(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode())
if __name__=='__main__':print(sha((P/'r01.json').read_bytes()),manifest['files'])
