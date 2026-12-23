"""After-home replay only. Not a route or a part of the game package."""
from assemble import *
import build_turns as base
import zipfile
from stage04 import R03_ARCHIVE
CHECK03 = '5aa12b55ae8a5bc006135e5af97975277e1f0c1b46d67df20c47da329ca0e063'


def entry():
    archive=D/'versions/r03.zip'
    assert digest(archive.read_bytes())==R03_ARCHIVE
    with zipfile.ZipFile(archive) as z:
        previous=z.read('tests/turns03.gd')
    assert digest(previous)==CHECK03
    s=previous.decode()
    s=sub(s,'\tfunc _stock_context() -> Dictionary:\n\t\treturn _row.duplicate() if _stock_clock() == 1 else {}',
        '''\tfunc _stock_context(cut := false, stage: Node = null) -> Dictionary:
\t\t# This isolated host cannot claim a production OT stage.
\t\treturn _row.duplicate() if not cut and stage == null and _stock_clock() == 1 else {}''')
    s=sub(s,'front: int, missing: bool) -> Dictionary:', 'front: int, missing: bool, recover := false) -> Dictionary:')
    s=sub(s,'\tstage._start_transition(300,"cross")\n\tArt._header_state = header',
        '''\tstage._start_transition(300,"cross")
\tif not missing or recover:
\t\tArt._header_state = header''')
    s=sub(s,'var label := ("unavailable" if missing else "static")+str(front)',
        'var label := ("recovered" if recover else ("unavailable" if missing else "static"))+str(front)')
    s=sub(s,'\tif delay==null or mirror==null:\n\t\tstage.free()', '''\tif delay==null or mirror==null:
\t\tArt._header_state=header
\t\tstage.free()''')
    s=sub(s,'\t_check(delay.is_inside_tree() and delay.remaining>0 and mirror.base==a.texture,label+"/149")',
        '''\t_check(delay.is_inside_tree() and delay.remaining>0 and mirror.base==a.texture and not current.has_node(Hooks.CHILD),label+"/149")
\treport["at_149"]=[delay.is_inside_tree(),roundi(delay.remaining*1000),current.has_node(Hooks.CHILD)]''')
    s=sub(s,'\t_check(not current.has_node(Pages.HOLD) and mirror.base==target and gate._stock_nodes.size()==1,label+"/first-frame")',
        '''\tvar live: Variant = current.get_node_or_null(Hooks.CHILD)
\tvar source_ok: bool = (live!=null and live.snapshot().id=="portrait:ten01b" and not live.pending()
\t\tand mirror.rig==live._rig and mirror.base==live._shown.base) if recover else (live==null and mirror.base==target)
\t_check(not current.has_node(Pages.HOLD) and source_ok and gate._stock_nodes.size()==1,label+"/first-frame")
\treport["recovered"]=recover
\treport["live_on_first_frame"]=live!=null
\treport["one_source"]=source_ok
\tArt._header_state=header''')
    s=sub(s,'\t\t\tresult.lifecycle.append(await _lifecycle(host,gate,a,b,front,missing))',
        '''\t\t\tresult.lifecycle.append(await _lifecycle(host,gate,a,b,front,missing))
\t\t\tif missing:
\t\t\t\tresult.lifecycle.append(await _lifecycle(host,gate,a,b,front,true,true))''')
    s=sub(s,'\t\tresult["otr"]=await _retail(host,gate,player._presentation._catalog)',
        '''\t\tresult["otr"]=await _retail(host,gate,player._presentation._catalog)
\t\tresult["native"]=await _native_scenes(host,board,gate,player._presentation._catalog)''')
    source=base.lib/'character-program.candidate.json'
    assert digest(source.read_bytes())=='58376714b5cc64b79456f21d4e8b3e0c8e2969874fb71e4bcafb3d1eb75d221f'
    prog=json.loads(source.read_bytes())
    points={'M03_01':[8277,10664],'M06_02':[8718,10325,11962],'M08_01':[43402,45069,47325,48005,49281]}
    rows={}
    for sc in prog['scenes']:
        if sc['scene'] not in points:continue
        for row in sc['rows']:
            p=row['source_site']['offset']
            if p not in points[sc['scene']]: continue
            item={k:row[k] for k in ('source_site','source_fields','id','kind','task')}
            item['children']=[{k:v for k,v in c.items() if k!='raw_fields'} for c in row['children']]
            rows[str(p)]=item
    assert len(rows)==10
    # Only the previously failing case and changed mechanisms run this time.
    # No duplicate catalog scan, 20-way replay or screenshot sweep.
    source_lines=s.splitlines()
    declarations='\n'.join(l for l in source_lines if l.startswith(('const Hooks :=','const Art :=','const Paths :=','const TEN :=','const People :=','const Pages :=','const Modes :=','const VitaActors :=')))
    s=('extends RefCounted\n'+declarations+'\nvar _errors := []\n\n'
        +s[s.index('func _check('):s.index('func _approved(')]
        +s[s.index('class Clock extends'):s.index('func _loaded_stages(')]
        +s[s.index('func _lifecycle('):s.index('func _prelude_test(')])
    fixture=A.parent/'streaming/mix05/fixture.gdpart'
    assert digest(fixture.read_bytes())=='6dc00ab223c2197e61bbef983dbe06704be3e33835fa4bd55ea2a5c1d3b8b744'
    s+='\n'+fixture.read_text('utf-8')+'\n'
    s+='\nconst VITA_SCENES := '+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+'\n'
    s+=plug('scenes04.gdpart')
    s+=plug('np04.gdpart')
    return s.encode('utf8')

if __name__=='__main__':
    data=entry()
    parse_all({'turns04.gd':data})
    path=D/'r04dev/turns04.gd'
    path.write_bytes(data)
    if '--publish' in __import__('sys').argv:
        sealed=A/'tests/turns04.gd'
        if not sealed.exists():
            with sealed.open('xb') as out:
                out.write(data)
        assert sealed.read_bytes()==data
    print(path,digest(data),len(data))
