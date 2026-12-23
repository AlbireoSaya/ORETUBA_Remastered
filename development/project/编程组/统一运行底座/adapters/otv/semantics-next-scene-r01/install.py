"""Enable named entry on the existing normal OTV NextScene dispatcher."""
from pathlib import Path


def rewrite(source, anchor, result):
    if source.count(anchor) != 1:
        raise ValueError("Changed OTV NextScene hook: " + anchor)
    return source.replace(anchor,result)


def install(frontend):
    edits = (
        ('function otvSceneSwitch(t)\n{','function otvSceneSwitch(t, entryTag)\n{'),
        ('\t\tvar fromL = OTV_SCENE.id;',
         '\t\tif(!OtvNextSceneEntryAvailable(sc, entryTag)) { otvFail("next_scene_entry_tag"); return; }\n'
         '\t\tvar fromL = OTV_SCENE.id;'),
        ('\tvar from = OTV_SCENE.id;\n\totvEndTask(t);',
         '\tif(!OtvNextSceneEntryAvailable(OTV_SCENES[idx], entryTag)) { otvFail("next_scene_entry_tag"); return; }\n'
         '\tvar from = OTV_SCENE.id;\n\totvEndTask(t);'),
        ('\t\totvLoadScene(0, true);\n\t\tif(OTV_ENTRY_NATURAL',
         '\t\totvLoadScene(0, true);\n\t\tOtvNextSceneApplyEntry(entryTag, t);\n\t\tif(OTV_STATE == "blocked") return;\n'
         '\t\tif(OTV_ENTRY_NATURAL'),
        ('\totvLoadScene(idx, true);\n\tif(OTV_ENTRY_NATURAL',
         '\totvLoadScene(idx, true);\n\tOtvNextSceneApplyEntry(entryTag, t);\n\tif(OTV_STATE == "blocked") return;\n'
         '\tif(OTV_ENTRY_NATURAL'),
        ('\t\tvar ns = t.next_scene;\n\t\tif(OTV_ENTRY_READY == true)',
         '\t\tvar ns = t.next_scene;\n\t\tvar entryTag = "";\n'
         '\t\tvar named = OTV_ENTRY_READY == true ? OtvNextSceneNamedEntry(t) : null;\n'
         '\t\tif(named !== null)\n\t\t{\n'
         '\t\t\tif(named.valid != true) { otvFail("next_scene_vector"); return; }\n'
         '\t\t\tns = named.scene; entryTag = named.tag;\n'
         '\t\t}\n\t\telse if(OTV_ENTRY_READY == true)'),
        ('\t\totvSceneSwitch(t);\n\t\treturn;',
         '\t\totvSceneSwitch(t, entryTag);\n\t\treturn;'),
    )
    for old,new in edits:
        frontend = rewrite(frontend,old,new)
    return frontend + "\n" + Path(__file__).with_name("next_scene.tjs").read_text("utf-8-sig")
