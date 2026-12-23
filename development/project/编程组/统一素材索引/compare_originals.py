"""Build a local, provenance-labelled storyboard from independently decoded originals."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "Galgame.md").is_file())
PROJECT = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原"
LUCIFEN = ROOT / "工具/lucifen/Lucifen-Tools"
LABELS = {"preserve": "已判 · 原图各保留", "identical": "已判 · 像素与锚点一致",
          "historical": "已判 · 沿用既有裁决", "review": "待判断 · 选源"}
PAPER = "#f4f5f7"
INK = "#192536"
SECONDARY = "#43536a"
RULE = "#cbd3de"


def digest(data):
    return sha256(data).hexdigest()


def resolve(path, base):
    result = Path(path)
    return result if result.is_absolute() else (base / result).resolve()


def exact_write(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing output has different contents: {path}")
    else:
        with path.open("xb") as file:
            file.write(data)


class Sources:
    def __init__(self, spec, parent, closing):
        self.spec, self.parent, self.closing = spec, parent, closing
        self.media = None
        self.archives = {}
        self.decoded = {}

    def open_lpk(self, path, game):
        key = (path, game)
        if key not in self.archives:
            if self.media is None:
                sys.path[:0] = [str(LUCIFEN), str(PROJECT / "资源组/工具")]
                import lpk_media
                lpk_media.KEYS = str(LUCIFEN / "LPK-Keys.json")
                self.media = lpk_media
            archive = self.media.load(str(path), game=game)
            self.closing.callback(archive["f"].close)
            self.closing.callback(archive["mm"].close)
            prefix_length = len(archive["prefix"])
            if prefix_length:
                # Some directories count the shared prefix in each member's declared length.
                entries = sorted(archive["ents"].values(), key=lambda e: e["off"])
                for i, entry in enumerate(entries):
                    end = entries[i+1]["off"] if i+1 < len(entries) else len(archive["mm"])
                    physical = end - entry["off"]
                    if entry["sc"] == physical + prefix_length:
                        entry["sc"] = physical
                    elif entry["sc"] != physical:
                        raise ValueError(f"Unrecognized LPK member boundary: {path} {entry['name']}")
            self.archives[key] = archive
        return self.archives[key]

    def picture(self, asset):
        key = asset["source"], asset["member"]
        if key not in self.decoded:
            source = self.spec["sources"][key[0]]
            path = resolve(source["path"], self.parent)
            member_locator = {}
            if source["kind"] == "lpk-elg":
                archive = self.open_lpk(path, source.get("game"))
                from elg2png import Reader
                raw = self.media.read(archive, key[1])
                decoder = Reader(raw)
                image = decoder.decode().convert("RGBA")
                anchor = [decoder.offset_x, decoder.offset_y]
            elif source["kind"] == "cpk-image":
                sys.path.insert(0, str(ROOT / "工具/pylibs"))
                from cricodecs import cpk
                previous = Path.cwd()
                try:
                    os.chdir(path.parent)
                    if path not in self.archives:
                        self.archives[path] = cpk.load(path.name)
                    archive = self.archives[path]
                    matches = [(i, item) for i, item in enumerate(archive.files)
                               if item.filename.casefold() == key[1].casefold()]
                    if len(matches) != 1:
                        raise ValueError(f"CPK member is missing or ambiguous: {key}")
                    (index, member), = matches
                    raw = archive.file_bytes(index)
                finally:
                    os.chdir(previous)
                if len(raw) != member.extract_size:
                    raise ValueError(f"Truncated CPK image: {key}")
                with Image.open(BytesIO(raw)) as loaded:
                    image = loaded.convert("RGBA")
                anchor = None
                member_locator = {"member_index":index, "member_offset":member.file_offset,
                                  "toc_index":member.toc_index}
            elif source["kind"] == "bgi-cbg":
                sys.path.insert(0, str(ROOT / ".zcode/skills/bgi-unpack"))
                from bgi_arc import open_arc, dsc_decompress
                from cbg_decode import decode
                if path not in self.archives:
                    self.archives[path] = self.closing.enter_context(open_arc(path))
                archive = self.archives[path]
                matches = [item for item in archive.entries if item.name.casefold() == key[1].casefold()]
                if len(matches) != 1:
                    raise ValueError(f"Archive member is missing or ambiguous: {key}")
                member, = matches
                if member.offset + member.size > archive.filesize:
                    raise ValueError(f"Archive member extends past EOF: {key}")
                raw = archive.read(member)
                inner = dsc_decompress(raw) if raw.startswith(b"DSC FORMAT") else raw
                header, pixels = decode(inner)
                pixel_type, channel_order = {8:("L","L"),16:("RGB","BGR;16"),
                                             24:("RGB","BGR"),32:("RGBA","BGRA")}[header["bpp"]]
                image = Image.frombytes(pixel_type,(header["w"],header["h"]),pixels,"raw",channel_order).convert("RGBA")
                anchor = None
                member_locator = {"member_index":member.index,"member_offset":member.offset}
            elif source["kind"] == "decoded-image":
                member = (path / key[1]).resolve()
                if not member.is_relative_to(path.resolve()):
                    raise ValueError("Image member is outside its directory")
                raw = member.read_bytes()
                with Image.open(BytesIO(raw)) as loaded:
                    image = loaded.convert("RGBA")
                anchor = source.get("member_anchors", {}).get(key[1])
            else:
                raise ValueError(f"Unknown input kind {source['kind']}")
            pixels = image.tobytes()
            meta = dict(source=source.get("label",key[0]), member=key[1], container=str(path), size=list(image.size),
                        input_kind=source["kind"], anchor=anchor, input_sha256=digest(raw),
                        rgba_sha256=digest(pixels), visible_bbox=image.getchannel("A").getbbox(),**member_locator)
            self.decoded[key] = image, meta
        image, meta = self.decoded[key]
        if asset.get("expected_rgba_sha256", meta["rgba_sha256"]) != meta["rgba_sha256"]:
            raise ValueError(f"Decoded content has changed for {key}")
        if asset.get("expected_input_sha256", meta["input_sha256"]) != meta["input_sha256"]:
            raise ValueError(f"Original archive member has changed for {key}")
        return image, {**meta, "site":asset.get("site"), "note":asset.get("note")}


def visual_metrics(first, second):
    a, am = first
    b, bm = second
    same_image = a.size == b.size and am["rgba_sha256"] == bm["rgba_sha256"]
    result = dict(exact_decoded_rgba=same_image, byte_identical_inputs=am["input_sha256"]==bm["input_sha256"],
                  anchor_equal=None if None in (am["anchor"],bm["anchor"]) else am["anchor"]==bm["anchor"])
    if a.size != b.size:
        return {**result, "same_size":False, "visible_difference":None}
    visible = Image.new("L", a.size)
    for background in ("black","white"):
        matte = Image.new("RGBA", a.size, background)
        dif = ImageChops.difference(Image.alpha_composite(matte,a).convert("RGB"),
                                    Image.alpha_composite(matte,b).convert("RGB"))
        r,g,bands = dif.split()
        visible = ImageChops.lighter(visible,ImageChops.lighter(r,ImageChops.lighter(g,bands)))
    return {**result, "same_size":True,
            "visible_difference":{"pixels":sum(visible.histogram()[1:]),"bbox":visible.getbbox(),
                                  "alpha_pixels":sum(ImageChops.difference(a.getchannel("A"),
                                                         b.getchannel("A")).histogram()[1:])}}


def alpha_geometry_metrics(first, second):
    """Compare one explicit scale/crop hypothesis without assigning identity."""
    from PIL import ImageStat
    a, _ = first
    b, _ = second
    box_a, box_b = (im.getchannel("A").getbbox() for im in (a,b))
    if not box_a or not box_b:
        return None
    aa, bb = a.crop(box_a), b.crop(box_b)
    scale = [bb.width/aa.width, bb.height/aa.height]
    aa = aa.resize(bb.size,Image.Resampling.LANCZOS)
    alpha_a, alpha_b = (im.getchannel("A") for im in (aa,bb))
    alpha_diff = ImageChops.difference(alpha_a,alpha_b)
    opaque=ImageChops.darker(alpha_a,alpha_b).point(lambda n: 255 if n==255 else 0)
    rgb = ImageChops.difference(aa.convert("RGB"), bb.convert("RGB"))
    return dict(alpha_rects=[box_a,box_b], calculated_bbox_scale=scale,
                alpha_exact_pixels=alpha_diff.histogram()[0], test_pixels=bb.width*bb.height,
                both_opaque_pixels=opaque.histogram()[-1],
                absolute_rgb_mean_on_both_opaque=ImageStat.Stat(rgb,mask=opaque).mean,
                hypothesis="Align nonzero-alpha bounds and resize from first onto second. Geometry normalization is diagnostic only.")


class Page:
    def __init__(self, title, status, subtitle, footer, size):
        self.image = Image.new("RGB", size, PAPER)
        self.draw = ImageDraw.Draw(self.image)
        self.text((42,25), LABELS[status], 20, "#235378")
        self.text((40,62), title, 37)
        self.text((42,115), subtitle, 19, SECONDARY)
        self.text((42,size[1]-47), footer, 17, SECONDARY)

    def text(self, xy, text, size, color=INK):
        font = ImageFont.truetype(self.font_name,size)
        if self.draw.textlength(text,font) > self.image.width-xy[0]-34:
            raise ValueError(f"Text exceeds the panel width: {text}")
        self.draw.text(xy,text,font=font,fill=color,stroke_width=0)

    def tile(self, source, area, scale, sampling):
        x,y,w,h=area
        self.draw.rectangle((x,y,x+w-1,y+h-1),fill="white",outline=RULE,width=1)
        w2,h2=(round(s*scale) for s in source.size)
        if not 1<=w2<=w-8 or not 1<=h2<=h-8:
            raise ValueError("Image does not fit the intended panel")
        ax,ay=x+(w-w2)//2,y+(h-h2)//2
        scaled=source.resize((w2,h2),sampling)
        checker=Image.new("RGB", (w2,h2), "#e2e6eb")
        draw=ImageDraw.Draw(checker)
        for ry in range(0,h2,12):
            for rx in range((12 if ry//12%2==0 else 0),w2,24):
                draw.rectangle((rx,ry,min(rx+11,w2-1),min(ry+11,h2-1)),fill="#f5f7fa")
        checker.paste(scaled, (0,0), scaled.getchannel("A"))
        self.image.paste(checker,(ax,ay))

    def png(self):
        buf=BytesIO()
        self.image.save(buf,format="PNG",compress_level=8)
        return buf.getvalue()


def render(case, inputs):
    rects=case.get("crop")
    page=Page(case["title"],case["status"],case["subtitle"],
              case.get("footer","锚点来自原素材头。棋盘格显示透明处。"),(1328,1204))
    area_width,area_height=602,540
    full_scale=min(1.0,(area_width-24)/max(im.width for im,_ in inputs),
                   (area_height-24)/max(im.height for im,_ in inputs))
    photos=[]
    for n,(x,(im, meta)) in enumerate(zip((42,684),inputs)):
        page.text((x,163),f"{meta['source']}   {meta['member']}",25)
        point="未登记" if meta["anchor"] is None else f"({meta['anchor'][0]}, {meta['anchor'][1]})"
        page.text((x,202), f"{im.width} × {im.height}    原锚点 {point}",20,SECONDARY)
        if meta["site"]:
            page.text((x,233),meta["site"],19,SECONDARY)
        page.tile(im,(x,273,area_width,area_height),full_scale,Image.Resampling.LANCZOS)
        if rects:
            r=rects[n]
            if not (0<=r[0]<r[2]<=im.width and 0<=r[1]<r[3]<=im.height):
                raise ValueError(f"Out-of-range crop: {case['id']}, {r}")
            photos.append(im.crop(r))
    if rects:
        scale=min(3,(area_width-24)/max(im.width for im in photos),235/max(im.height for im in photos))
        for x,im in zip((42,684),photos):
            page.text((x,832),f"{case.get('detail','原图局部')}   {scale:.2f}×",18,SECONDARY)
            page.tile(im,(x,861,area_width,260),scale,Image.Resampling.NEAREST)
    else:
        page.text((42,865),f"整图统一倍率 {full_scale:.2f}×。",18,SECONDARY)
    return page.png(), full_scale


def run(spec_path, out, font):
    spec=json.loads(spec_path.read_bytes())
    out.mkdir(parents=True,exist_ok=True)
    Page.font_name=str(font)
    records=[]
    with ExitStack() as closing:
        store=Sources(spec,spec_path.parent,closing)
        taken=set()
        for case in spec["cases"]:
            tag=case["id"]
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]+",tag) or tag in taken:
                raise ValueError(f"Invalid or duplicate case id: {tag}")
            taken.add(tag)
            if len(case["assets"])!=2:
                raise ValueError(f"{tag} must contain two assets")
            inputs=[store.picture(asset) for asset in case["assets"]]
            metrics=visual_metrics(*inputs)
            if case.get("compare_alpha_geometry"):
                metrics["alpha_geometry_diagnostic"]=alpha_geometry_metrics(*inputs)
            if case["status"]=="identical" and not (
                metrics["exact_decoded_rgba"] and metrics["anchor_equal"] is True
            ):
                raise ValueError(f"Identical pixels and original display anchors required: {tag}")
            picture, scale=render(case,inputs)
            dest=out/f"{tag}.png"
            exact_write(dest,picture)
            records.append(dict(id=tag,title=case["title"],status=case["status"],
                                inputs=[m for _,m in inputs],metrics=metrics,
                                scene_evidence=case.get("scene_evidence"),
                                crop=case.get("crop"),scale=scale,panel=dest.name,
                                panel_sha256=digest(picture),question=case.get("question")))
    result=dict(schema="five-source-original-comparison/1",spec_sha256=digest(spec_path.read_bytes()),
                rendered_panels=records)
    exact_write(out/"visual-comparison.json",
                (json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode("utf-8"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--font",type=Path,default=Path(r"C:/Windows/Fonts/msyh.ttc"))
    opts=parser.parse_args()
    run(opts.spec,opts.out,opts.font)


if __name__=="__main__":
    main()

