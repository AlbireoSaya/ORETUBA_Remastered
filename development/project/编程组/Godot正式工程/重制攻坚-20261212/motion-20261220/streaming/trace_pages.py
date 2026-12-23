"""Additional in-memory counters for the isolated source-transition run."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as p

HOST = "ot_approx_stage_host"
ADAPTER = "ot_approx_transition_adapter"
CHAPTER = "chapter01_visual"
DEFNS = {
    HOST: "_adopt _actor _sync_pages _layer_dict _copy _transition_op _events _context _input _bind_transition_lighting _settle_transition _plain_present _bind_prepare_lighting _prepare restore",
    ADAPTER: "_verified_file _asset_texture _asset_image _paint _compose _prepare_page _make_effect_page _incoming _mask begin_source _apply_event _show_pages reset restore",
    CHAPTER: "_capture _install _frame_ready",
}
STEPS = {
    HOST: {
        663: ("host.operation", "var r:Dictionary=await _dispatch"),
    },
    ADAPTER: {
        162: ("pixel.read", "var img:=texture.get_image()"),
        164: ("pixel.copy", "img=img.duplicate()"),
        166: ("pixel.convert", "img.convert(Image.FORMAT_RGBA8)"),
        191: ("pixel.resize", "img.resize(rect.size.x"),
        196: ("pixel.blend", "dst.blend_rect(img,"),
        204: ("page.key", "var key:=JSON.stringify"),
        222: ("page.hit", "cache_order.erase(key)"),
        224: ("page.allocate", "var out:=Image.create_empty"),
        228: ("page.bg", "var im:=_asset_image(bg."),
        235: ("page.layer", "var im:=_asset_image(layer."),
        444: ("page.old", "var old_page:=_prepare_page"),
        445: ("page.new", "var new_page:=_prepare_page"),
        453: ("submit", "var receipt:=port.clock.submit"),
        519: ("upload.old", "old_texture=_make_effect_page"),
        520: ("upload.new", "new_texture=_make_effect_page"),
    },
}
EXTRA = {
    "_asset_image": "0 if sdiag_ret == null else sdiag_ret.get_width()*sdiag_ret.get_height()",
    "_compose": "0 if sdiag_ret == null else sdiag_ret.get_width()*sdiag_ret.get_height()",
    "_prepare_page": 'int(sdiag_ret.has("image"))',
    "_actor": 'int(sdiag_ret.get("ok",false))',
    "begin_source": 'int(sdiag_ret.get("ok",false))',
}
old_meter = p.meter_function
old_generate = p.generate


def meter(src, fn, prefix):
    out = old_meter(src, fn, prefix)
    if prefix == HOST:
        assert "\t" not in src
        out = out.replace("\t", " ")
    return out


def patch(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


def pages(raw):
    s = raw.decode("utf8")
    # Store only in-process object IDs, never textures, media paths or frames.
    s = patch(s, "var cache:Dictionary={}", """var cache:Dictionary={}
var sdiag_seen:Dictionary={}
var sdiag_current:int=0
var sdiag_repeat:=false""")
    s = patch(s, "\tvar sdiag_t444 :=", "\tsdiag_seen.clear()\n\tvar sdiag_t444 :=")
    s = patch(s, "\tvar sdiag_t162 :=", """\tsdiag_current = texture.get_instance_id()
\tsdiag_repeat = sdiag_seen.has(sdiag_current)
\tvar sdiag_t162 :=""")
    s = patch(s, 'StreamDiag.add("pixel.read", sdiag_t162)',
              'StreamDiag.add("pixel.read.repeat" if sdiag_repeat else "pixel.read.first", sdiag_t162, 0 if img==null else img.get_width()*img.get_height())')
    s = patch(s, "\tif img.get_size()!=rect.size:", """\tvar sdiag_same:bool = sdiag_repeat and sdiag_seen[sdiag_current] == [rect,opacity]
\tsdiag_seen[sdiag_current] = [rect,opacity]
\tStreamDiag.add("pixel.same" if sdiag_same else "pixel.other",Time.get_ticks_usec(),rect.size.x*rect.size.y)
\tif img.get_size()!=rect.size:""")
    for line, action in ((191, "resize"), (196, "blend")):
        s = patch(s, f'StreamDiag.add("pixel.{action}", sdiag_t{line})',
                  f'StreamDiag.add("pixel.{action}.same" if sdiag_same else "pixel.{action}.other", sdiag_t{line}, rect.size.x*rect.size.y)')
    s = patch(s, 'StreamDiag.add("submit", sdiag_t453)',
              'StreamDiag.add("submit."+str(recipe.kind)+"."+str(receipt.status),sdiag_t453,int(recipe.get("duration_ms",-1)))')
    return s.encode("utf8")


def generate():
    p.WRAP.update(DEFNS)
    p.LINES.update(STEPS)
    p.EXTRA.update(EXTRA)
    p.meter_function = meter
    data = old_generate()
    adapter = "formal/" + ADAPTER + ".gd"
    host = "formal/" + HOST + ".gd"
    data[adapter] = pages(data[adapter])
    data[host] = patch(data[host].decode("utf8"), 'StreamDiag.add("host.operation", sdiag_t663)',
                       'StreamDiag.add("host."+str(callee)+"."+str(operation.method),sdiag_t663,int(row.get("origin_site",{}).get("offset",-1)))').encode("utf8")
    for k in (host, adapter):
        assert p.parser.parse(data[k].decode("utf8")).data == "start"
    return data


if __name__ == "__main__":
    p.generate = generate
    p.main()
