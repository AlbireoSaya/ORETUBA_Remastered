"""Stage support for small Android GPUs before GDScript tokenization."""
from pathlib import Path

TEXTURE = 'ports/android_portrait.gd'
LIMIT = 'ports/android_texture_limit.gd'
STORE = 'formal/unified_picture_store.gd'


def derived(cache, value, old, new, nl='\n'):
    return (
        (old, new),
        (f'\tif {cache}.has(key):{nl}\t\treturn {cache}[key]',
         f'\tvar cached_portrait := AndroidPortrait.lookup({cache}, key){nl}'
         f'\tif cached_portrait != null:{nl}\t\treturn cached_portrait'),
        (f'\t{cache}[key] = {value}', f'\t{cache}[key] = AndroidPortrait.entry({value})'),
    )


PATCHES = {
    'ports/android_bundle.gd': (
        ('func _startup() -> void:\n\t_content = BUNDLED_ROOT',
         f'func _startup() -> void:\n\tpreload("res://{LIMIT}").start()\n\t_content = BUNDLED_ROOT'),
    ),
    STORE: (
        ('\tvar texture := ImageTexture.create_from_image(image)\n\tFastArt.published(texture,image,part.get("path",""))',
         '''	var texture := AndroidPortrait.upload(image)
	if texture is ImageTexture:
		FastArt.published(texture,image,part.get("path",""))'''),
        ('\tvar texture := ImageTexture.create_from_image(target)\n\tFastArt.published(texture,target)',
         '''	var texture := AndroidPortrait.upload(target)
	if texture is ImageTexture:
		FastArt.published(texture,target)'''),
        ('\t_order.erase(key)\n\t_order.append(key)',
         '''	if AndroidPortrait.large(texture):
		_textures[key] = weakref(texture)
		return texture
	_order.erase(key)
	_order.append(key)'''),
        ('\t\t\t\tvar wrapped := OTVView.local_apply(texture, selection_row, _otv_local_texture)',
         '''				var wrapped := OTVView.local_apply(texture, selection_row, _otv_local_texture)
				if wrapped != null and texture is AndroidPortrait:
					wrapped.set_meta(AndroidPortrait.LARGE, true)'''),
    ),
    'fast/upcoming.gd': (
        ('\t\tvar texture:=ImageTexture.create_from_image(image)',
         '\t\tif AndroidPortrait.oversized(image):continue\n\t\tvar texture:=ImageTexture.create_from_image(image)'),
    ),
    'formal/presentation_catalog.gd': (
        ('''	if _textures.has(key):
		_texture_order.erase(key)
		_texture_order.append(key)
		return _textures[key]''',
         '''	if _textures.has(key):
		_texture_order.erase(key)
		var cached_portrait := AndroidPortrait.lookup(_textures, key)
		if cached_portrait != null:
			_texture_order.append(key)
			return cached_portrait'''),
        ('var filtered := ImageTexture.create_from_image(target)', 'var filtered := AndroidPortrait.upload(target)'),
        ('_textures[key] = filtered', '_textures[key] = AndroidPortrait.entry(filtered)'),
    ),
    'formal/ota_actor_ambient.gd': derived('_tone_textures', 'result',
        'ImageTexture.create_from_image(tint_rgba8(image, tone))', 'AndroidPortrait.upload(tint_rgba8(image, tone))', '\r\n'),
    'formal/ota_actor_style.gd': derived('_blur_textures', 'result',
        'ImageTexture.create_from_image(blur_rgba8(image, radius))', 'AndroidPortrait.upload(blur_rgba8(image, radius))'),
    'formal/otr_aya06_runtime.gd': derived('_tones', 'baked',
        'var baked := ImageTexture.create_from_image(im)', 'var baked := AndroidPortrait.upload(im)'),
    # The wrapper supports both normalized shader UVs and direct RID draws.
    # Preserve the ordinary registered portrait paths for that exact type.
    'motion/actors/drawing.gd': (
        ('or atlas_view.atlas.get_script() != null or not Rect2',
         'or (atlas_view.atlas.get_script() != null and not atlas_view.atlas is AndroidPortrait) or not Rect2'),
        ('elif source.get_script() == null:', 'elif source.get_script() == null or source is AndroidPortrait:'),
    ),
    'motion/actors/slot.gd': (
        ('or original.get_script() != null:', 'or (original.get_script() != null and not original is AndroidPortrait):'),
    ),
    'formal/portrait_reuse.gd': (
        ('elif original.get_script() != null:', 'elif original.get_script() != null and not original is AndroidPortrait:'),
    ),
    'formal/ot_approx_transition_adapter.gd': (
        ('if not b.texture is ImageTexture or not a.texture is ImageTexture or not b.args.get("clip_to_canvas",false):',
         'if not (b.texture is ImageTexture or b.texture is AndroidPortrait) or not (a.texture is ImageTexture or a.texture is AndroidPortrait) or not b.args.get("clip_to_canvas",false):'),
    ),
}


def apply(members: dict[str, bytes]) -> None:
    """Require unique anchors. Never alter the input on a staging mismatch."""
    if TEXTURE in members or LIMIT in members:
        raise ValueError('Android portrait support already staged')
    additions = {name: Path(__file__).with_name('ports').joinpath(Path(name).name).read_bytes()
                 for name in (TEXTURE, LIMIT)}
    for name, pairs in PATCHES.items():
        body = members.get(name, b'').decode('utf-8')
        for old, new in pairs:
            if body.count(old) != 1:
                raise ValueError('Unexpected Android portrait script ' + name + ' at ' + repr(old))
            body = body.replace(old, new, 1)
        if name != 'ports/android_bundle.gd':
            first, sep, rest = body.lstrip('\n').partition('\n')
            if first.strip() not in ('extends RefCounted', 'extends Node2D', 'extends SubViewport') or not sep:
                raise ValueError('Unexpected Android portrait base ' + name)
            body = body.replace(first + sep, first + sep + f'const AndroidPortrait := preload("res://{TEXTURE}")\n', 1)
        additions[name] = body.encode('utf-8')
    members.update(additions)
