"""Select obsolete UI families, follow remaps and check references in the integrated pre-clean PCK."""
import argparse, collections, json, re, struct
from pck40 import FIXED, HEROES, STICKER_DIR, RESERVED, UID, logical, original, overlay, parse, uid_entries
from r40paths import HERE, PIN, RUNS, candidate, emit, name, sha

DEMO = '''main.gd main.tscn.remap smoke.gd graph_window_smoke.gd release_smoke.gd
          mechanism_smoke.gd log_jump_smoke.gd story.gd node_preview.gd route_map.gd
          route_map.tscn.remap dialogue_log.gd dialogue_log.tscn.remap'''.split()
DEMO_ART = '''asuka.png asuka_alt.png background.png bg63.png click.wav down.wav hover_soft.wav
              logo.png sidebar_atlas.png voice_a.ogg voice_b.ogg'''.split()
FLOW = '''flow_choice_layer.gd flow_choice_badge.gd flow_choice_popup.gd flow_choice_facets.gdshader
          flow_story_guide_button.gd flow_guide_wheel.gd flow_minimap.gd flow_data.gd'''.split()

def reason(path):
    if path in DEMO:
        return '旧独立示范场景和专用脚本，正式入口为 formal/title_startup.tscn'
    if path.startswith('assets/') and path[7:] in DEMO_ART:
        return '示范场景、旧标题或边栏专用素材'
    if path.startswith('assets/h12_audio/'):
        return '旧界面音效，界面与试听已共用 r40/options'
    if path.startswith('gallery/samples/originals/'):
        return '旧画廊演示图，正式图片由鉴赏目录提供'
    if path in ('gallery/art/asu06.jpg','gallery/art/nar10a.jpg','formal/ui/ending/results.gdshader'):
        return '旧鉴赏与结局专用素材'
    if path=='formal/ui/ending/LXGWZhenKaiSlabGB-Regular.ttf':
        return '旧片尾备用字体，现用汇文明朝及系统字体，许可文件保留'
    if path.startswith('formal/ui/h12_art/') or path in {
            'formal/ui/h12_stamp.gdshader','title_button.gd','title_ink.gdshader','title_backing.gdshader','system/postmark.gd'}:
        return '旧标题、纸张、邮戳或照片'
    if path.startswith(('system/assets/modules/', 'system/assets/portraits/', 'system/help/art/')) or path in {
            'system/avatar.gdshader','system/smooth_scroll.gd'}:
        return '旧选项卡、头像与帮助页专用资源'
    if path in ('dialogue/annotation_badge.gdshader','dialogue/ink_glass.gdshader','dialogue/name_hint.gdshader',
                'dialogue/assets/demo-voice-0.wav','dialogue/assets/dialogue_icons_r02.png','dialogue/assets/star_selected.png'):
        return '旧对白、标记及演示语音'
    if path.startswith(STICKER_DIR) and path.endswith(('-74.png','/common.png')):
        return '旧章卡缩图和共通贴纸，现复用七人原尺寸与 r40/marks/common.png'
    if path.startswith(('flowchart/art/guide_duos/','flowchart/art/guide_faces/','flowchart/art/routes/',
                        'flowchart/art/source_logos/','flowchart/art/sounds/','flowchart/art/nodes/')):
        return '旧流程图图块、角色图、来源标记及交互声音'
    if path.startswith('flowchart/') and path[10:] in FLOW:
        return '旧流程图试选层、轮盘、示范投影或缩略图'
    return ''

def mapper(members):
    pairs={}
    for k,v in members.items():
        if k.endswith(('.import','.remap')):
            paths=re.findall(rb'(?m)^path(?:\.\w+)?\s*=\s*"res://([^"]+)"',v)
            assert paths and all(x.decode() in members for x in paths),k
            pairs[k]=[x.decode() for x in paths]
    return pairs

def check_refs(members, removed):
    names={logical(k):k for k in removed}
    mapping={path:struct.pack('<Q',uid) for uid,path,_ in uid_entries(members[UID]) if path in names}
    blocked=collections.defaultdict(set)
    for k,v in members.items():
        if k in removed or k==UID:
            continue
        binary=k.endswith(('.scn','.res','.binary'))
        text=k.endswith(('.gd','.gdshader','.remap','.import','.cfg','.gdextension','.json','.tres','.tscn'))
        if not (binary or text):
            continue
        if binary:
            assert v.startswith((b'RSRC',b'ECFG')),k
            for path,uid in mapping.items():
                if uid in v:
                    blocked[names[path]].add(k+' [UID]')
        for match in re.findall(rb'''res://([^"\x00'\s\\]+)''',v):
            path=match.decode('utf8',errors='replace')
            if path in names:
                blocked[names[path]].add(k+' [path]')
            elif path.endswith('/') and path not in {'gallery/art/','formal/','media/','res://'}:
                if path==STICKER_DIR and k=='formal/ui/h12.gd':
                    assert v.count(b'res://'+path.encode())==1
                    keys=json.dumps(HEROES,separators=(',',':')).encode()
                    assert (b'if key in '+keys+b':\n\t\tif not _textures.has(key):\n\t\t\t'
                            b'_textures[key] = load("res://'+path.encode()+b'"+key+".png")') in v.replace(b'\r\n',b'\n')
                    assert not any((path+key+'.png') in names for key in HEROES)
                    continue
                for ref,owner in names.items():
                    if ref.startswith(path):
                        blocked[owner].add(k+' [dynamic '+path+']')
    return {k:sorted(items) for k,items in sorted(blocked.items())}

def verify_dynamic(members):
    retained={logical(k) for k in members}
    dynamic={STICKER_DIR+x+'.png' for x in HEROES}
    dynamic|={'r40/marks/'+x+'.png' for x in 'ota otr prelude np common'.split()}
    dynamic|={'gallery/art/'+x+'.jpg' for x in 'bg13b bg41 bg47'.split()}
    dynamic|={'system/assets/samples/'+x+'.wav' for x in 'asuka hiyoko naru misaki kobato ai miyako'.split()}
    dynamic|={'system/sample/asu01.png','system/sample/bg13a.jpg','assets/huiwen.ttf','system/assets/street_corner.png'}
    dynamic|={'r40/options/'+x+'.pcm' for x in 'all back choice close finish gain guide hover issue ok page paper save stamp'.split()}
    assert dynamic<=retained,dynamic-retained
    assert not any(s in members['gallery/gallery.gd'] for s in (b'"asu06"',b'"nar10a"'))
    return sorted(dynamic)

def plan(label):
    source,pin=candidate(label)
    delta=json.loads((source.parent/'delta.json').read_bytes())
    assert delta['base']==PIN and not delta['removed'] and not delta['includes'] and not delta['excludes']
    pre=parse(source.read_bytes())
    old=original()[1]
    changes=delta['overlay']
    assert {k:sha(pre[k]) for k in changes}==changes and pre.keys()==old.keys()|changes.keys()
    assert all(v==pre[k] for k,v in old.items() if k not in changes)
    pairs=mapper(pre)
    requested={}
    for k in old:
        note=reason(k if k.endswith('.remap') else logical(k))
        if not note or k in FIXED or k in changes or k.startswith(RESERVED):
            continue
        requested[k]=note
        for dest in pairs.get(k,[]):
            requested[dest]=note
    blocked={}
    while True:
        bad=check_refs(pre,requested)
        if not bad:
            break
        blocked.update(bad)
        for k in bad:
            requested.pop(k,None)
    assert not check_refs(pre,requested)
    available={k:v for k,v in pre.items() if k not in requested}
    dynamic=verify_dynamic(available)
    groups=collections.defaultdict(list)
    items={}
    for k,note in sorted(requested.items()):
        groups[note].append(len(pre[k]))
        items[k]={'reason':note,'bytes':len(pre[k]),'sha256':sha(pre[k])}
    return {'source':PIN,'preclean':pin,'revision':label,'overlay':changes,'removed':items,
            'raw_bytes':sum(x['bytes'] for x in items.values()),
            'groups':{n:{'members':len(s),'bytes':sum(s)} for n,s in groups.items()},
            'retained_references':blocked,'retained_dynamic':dynamic,
            'exports_scanned':sum(k.endswith(('.scn','.res')) for k in pre),
            'mapping_count':len(pairs),'uid_count':len(uid_entries(pre[UID]))}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('revision')
    cli.add_argument('--freeze',help='write an immutable candidate manifest in the build source directory')
    args=cli.parse_args()
    data=plan(args.revision)
    target=(HERE/(name(args.freeze)+'.json')) if args.freeze else RUNS/args.revision/'retire.json'
    emit(target,data)
    print(json.dumps({k:v for k,v in data.items() if k in {'groups','raw_bytes','retained_references'}},ensure_ascii=False,indent=2))
