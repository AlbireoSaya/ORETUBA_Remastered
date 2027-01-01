"""Selectively tokenize scripts with Godot, preserving the source-verified catalogs."""
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

import pack


GODOT = '4.7.2.stable.official.ed1daf0bf'
# These readers compare the actual source and reject unexpected remaps. Keep
# both the readers and the script paths in their manifests as plain text.
READERS = (
    'fast/paint.gd', 'fast/clock.gd', 'motion/events.gd',
    'formal/main_opening_stage_witness.gd', 'formal/ot_approx_scene_catalog.gd',
    'formal/session_cue_catalog.gd', 'formal/presentation_optional_inputs.gd',
    # The Prelude registry checks the ten adapter digests by source path
    # when a developer loads the release PCK in the editor.
    'prelude_full_flow_shell.gd',
)
TEXT_TREES = ('fast/', 'motion/', 'ports/')
PRESET = '''[preset.0]
name="Tokens"
platform="Linux"
runnable=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
script_export_mode=2

[preset.0.options]
binary_format/architecture="x86_64"
binary_format/embed_pck=false
'''


def protected(members):
    keep = {'portable.gd', *READERS}
    for name in READERS:
        if name not in members:
            raise ValueError('Missing source validator ' + name)
        # Manifest entries can be absolute resource paths, root-relative
        # names, or sibling filenames in the visual scene catalog.
        for ref in re.findall(r'"(?:res://)?([^ "\n]+\.gd)"', members[name].decode('utf-8')):
            keep.add(ref if '/' in ref else str(PurePosixPath(name).with_name(ref)))
    for name, content in members.items():
        if name.endswith('.gd') and any(x in content for x in (
                b'source_code', b'scripts_match(', b'get_sha256(DIR+')):
            keep.add(name)
    return keep


def targets(members):
    keep = protected(members)
    return sorted(name for name in members
                  if name.endswith('.gd') and not name.startswith(TEXT_TREES) and name not in keep)


def validate(members):
    """Reject redirected readers, unpaired token files and nonlocal mappings."""
    remaps = {path.removesuffix('.remap') for path in members if path.endswith('.gd.remap')}
    scripts = {path.removesuffix('c') for path in members if path.endswith('.gdc')}
    if remaps != scripts:
        raise ValueError('Unpaired compressed script or remap')
    if not scripts:
        return 0
    keep = protected(members)
    for name in sorted(scripts):
        if name in keep or name.startswith(TEXT_TREES) or name in members:
            raise ValueError('Unexpected script remap for ' + name)
        if members[name + '.remap'] != f'[remap]\n\npath="res://{name}c"\n'.encode():
            raise ValueError('Invalid script destination ' + name)
        payload = members[name + 'c']
        # GDScript token buffer version 101, nonempty size, Zstandard frame.
        if (payload[:4] != b'GDSC' or int.from_bytes(payload[4:8], 'little') != 101
                or not int.from_bytes(payload[8:12], 'little')
                or payload[12:16] != b'\x28\xb5\x2f\xfd'):
            raise ValueError('Invalid compressed script ' + name)
    return len(scripts)


def optimize(members, godot):
    """Use only the editor's token output. Never import or replace the real project."""
    if any(name.endswith(('.gdc', '.gd.remap')) for name in members):
        raise ValueError('Expected original script members')
    names = targets(members)
    if not names:
        raise ValueError('No portable scripts to optimize')
    version = subprocess.check_output([godot, '--version'], text=True).strip()
    if version != GODOT:
        raise ValueError('Expected Godot ' + GODOT + ', got ' + version)
    with tempfile.TemporaryDirectory(prefix='wingless-tokens-') as temp:
        root = Path(temp).resolve()
        source = root / 'source'
        source.mkdir()
        (source / 'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="Wingless Scripts"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n', encoding='utf-8')
        (source / 'export_presets.cfg').write_text(PRESET, encoding='utf-8')
        for name in names:
            path = source / pack.check(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(members[name])
        dest = root / 'tokens.pck'
        result = subprocess.run(
            [godot, '--headless', '--audio-driver', 'Dummy', '--path', source,
             '--export-pack', 'Tokens', dest],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode or b'ERROR:' in result.stdout:
            raise RuntimeError('Godot script export failed\n' + result.stdout[-3000:].decode('utf-8', 'replace'))
        generated = pack.read(dest.read_bytes())
    out = members.copy()
    for name in names:
        del out[name]
        for suffix in ('.remap', 'c'):
            key = name + suffix
            if key not in generated:
                raise ValueError('Missing exported script entry ' + key)
            out[key] = generated[key]
    if validate(out) != len(names):
        raise ValueError('Inconsistent script export')
    print('Godot compressed scripts', len(names), 'source scripts retained',
          sum(k.endswith('.gd') for k in out))
    return out
