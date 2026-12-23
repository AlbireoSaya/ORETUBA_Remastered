"""Small follow-up to the signed formal trial. X-only isolated overlay."""
import assemble as m
from assemble import A,B,D,files,read,sub,span,put,digest
from revision import edit
import json,zipfile
R03_SHA='508963997d5bcda8e6c9d264c44ad9a29b9b5d5ec5e0e0bc89a2e2f12b8db660'
R03_ARCHIVE='150906fc65cdd58e4db48acc322697270ce2c5d4de531b0bfa698a774744583f'

def vita(s):
    s=sub(s,'var _pose_elapsed_ms:=0','''var _pose_elapsed_ms:=0
var _native_handoff:=false
var _outgoing_actors:Dictionary={}''')
    s=sub(s,'func begin_pose_pages()->void:\n _pose_elapsed_ms=0','''func begin_pose_pages()->void:
 # Only the native InOut_Act two-part transition defers logical adoption.
 # It changes the backdrop and cast together, so use its actual handoff.
 _native_handoff=true
 _pose_elapsed_ms=0''')
    s=sub(s,'func adopt_staged_logical()->Dictionary:\n var old:=_actors','''func adopt_staged_logical()->Dictionary:
 var old:=_actors
 _outgoing_actors=old''')
    s=sub(s,'  clock[key]=_pose_elapsed_ms','''  clock[key]=_pose_elapsed_ms
  if _native_handoff and previous.has(key) and PortraitHooks.classify(self,previous[key],incoming[key].node,incoming[key].asset)=="pose":
   # The original pages already synchronized the handoff. Consume the cut
   # immediately without altering the driver's adoption or completion time.
   clock[key]=maxi(150,_pose_elapsed_ms)''')
    s=sub(s,' _pose_elapsed_ms=0\n PortraitHooks.mirror_rows(self,prior,incoming)',''' _pose_elapsed_ms=0
 _native_handoff=false
 PortraitHooks.mirror_rows(self,prior,incoming)''')
    s=sub(s,' for k:String in old.keys():_remove(old,k)\n _front_node=', ''' for k:String in old.keys():_remove(old,k)
 if is_same(old,_outgoing_actors):_outgoing_actors={}
 _front_node=''')
    s=sub(s,'func retire_display() -> void:\n _pose_elapsed_ms=0\n for table:Dictionary in [_actors,_staged]:\n  for k:String in table.keys():_remove(table,k)','''func retire_display() -> void:
 _pose_elapsed_ms=0
 _native_handoff=false
 # A gen change can interrupt the native host after adoption and before
 # finish_adoption(). Its separate "actors" subtree is not a picture row.
 for table:Dictionary in [_actors,_staged,_outgoing_actors]:
  for k:String in table.keys():
   var child:Variant=table[k].node
   if is_instance_valid(child):PortraitHooks.drop(child,false)
   _remove(table,k)
 _outgoing_actors={}''')
    return s

def seed():
    archive=D/'versions/r03.zip'
    assert digest(archive.read_bytes())==R03_ARCHIVE
    files.clear()
    with zipfile.ZipFile(archive) as z:
        sig=z.read('seals/r03.json')
        assert digest(sig)==R03_SHA
        expected=json.loads(sig)['files']
        data=json.loads(z.read('inputs.json'))
        m.sources.clear()
        m.sources.update(data['sources'])
        for name,record in expected.items():
            body=z.read('project/'+name)
            assert digest(body)==record['sha256']==data['project'][name]
            files[name]=body
        assert m.manifest()==z.read('inputs.json')
        return expected

def staged():
    before=seed()
    edit('formal/otv_character_stage.gd',vita)
    import composite04
    composite04.adapt()
    import resume04
    resume04.adapt()
    m.parse_all(files)
    out = D/'r04dev'
    for name,data in files.items():
        p=out/'project'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists() or p.read_bytes()!=data:p.write_bytes(data)
    (out/'inputs.json').write_bytes(m.manifest())
    (out/'production.txt').write_bytes(''.join(n+'\n' for n in sorted(files)).encode())
    print('staged',len(files),sum(map(len,files.values())),digest(m.manifest()))
    print('delta',[(n,digest(f)) for n,f in files.items() if digest(f)!=before.get(n,{}).get('sha256')])
    return out

if __name__=='__main__':
    staged()
