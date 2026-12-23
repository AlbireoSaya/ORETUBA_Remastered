"""Opt-in M09 movie skip and successful scene progress hooks."""
from pathlib import Path


def replace_once(frontend, anchor, value):
    if frontend.count(anchor) != 1:
        raise ValueError("Changed OTV ending hook anchor: " + anchor)
    return frontend.replace(anchor, value)


def install(frontend):
    # Scope the hooks to state commits. The earlier otvEndTask also logs
    # attempted NextScene in the failed target load and boundary paths.
    anchors = (
        ('\t\tOTV_STATE = "running";\n\t\treturn;\n\t}\n\tvar idx = -1;',
         '\t\tOTV_STATE = "running";\n\t\tOtvMisakiEndingProgress(fromL, t, next);\n\t\treturn;\n\t}\n\tvar idx = -1;'),
        ('\tOTV_STATE = "running";\n}\n\nfunction otvBoundary(t, status, next)',
         '\tOTV_STATE = "running";\n\tOtvMisakiEndingProgress(from, t, next);\n}\n\nfunction otvBoundary(t, status, next)'),
        ('\tOTV_CLOSE_AT = OTV_TICK + 30;\n}\n\n// ------------------------------------------------------------\n// 资源/精灵/角色/效果具体任务',
         '\tOTV_CLOSE_AT = OTV_TICK + 30;\n\tif(status == "end") OtvMisakiEndingProgress(OTV_SCENE.id, t, next);\n}\n\n// ------------------------------------------------------------\n// 资源/精灵/角色/效果具体任务'),
    )
    for anchor, value in anchors:
        frontend = replace_once(frontend, anchor, value)
    source = Path(__file__).with_name("ending_movie.tjs").read_text("utf-8-sig")
    return frontend + "\n" + source
