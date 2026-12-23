from pathlib import Path
import json, hashlib
from PIL import Image, ImageDraw, ImageChops, ImageOps

out = Path(__file__).resolve().parent
inputs = {r["id"]:Path(r["p"]) for r in json.loads((out/"requests.json").read_text(encoding="utf-8-sig"))}
base = Image.open(out/"model-base.png").convert("RGB")
ad = Image.open(out/"model-ad.png").convert("RGB")
ref = Image.open(inputs["base"]).convert("RGB")
ref_ad = Image.open(inputs["ad"]).convert("RGB")
stage = (1920,1080)
# Pin the bezel and road horizon with correspondences picked on a 768 x 432 proof.
def orig_x(x): return round(240+1.8*x)
def orig_y(y): return round(1.8*y)
x_pairs = [(0,0),(orig_x(22),110),(orig_x(225),249),(orig_x(355),339),(orig_x(473),419),(orig_x(500),437),(orig_x(652),538),(orig_x(765),622),(1920,768)]
y_pairs = [(0,0),(orig_y(28),21),(orig_y(250),168),(orig_y(332),225),(orig_y(451),309),(1080,432)]
mesh = []
for (x0,sx0),(x1,sx1) in zip(x_pairs,x_pairs[1:]):
    for (y0,sy0),(y1,sy1) in zip(y_pairs,y_pairs[1:]):
        ax,bx = sx0*base.width/768,sx1*base.width/768
        ay,by = sy0*base.height/432,sy1*base.height/432
        mesh.append(((x0,y0,x1,y1),(ax,ay,ax,by,bx,by,bx,ay)))
plate = base.transform(stage,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
plate.save(out/"BG06_0-1920x1080.png")
# Replace only the emissive screen. The bezel, shop and entire street remain on the base.
patch_box = (751,311,1229,710)
screen = (orig_x(356),orig_y(251),orig_x(472),orig_y(331))
def screen_art(im,box,span):
    box = tuple(v*(im.width/span[0] if i%2==0 else im.height/span[1]) for i,v in enumerate(box))
    return im.resize((screen[2]-screen[0],screen[3]-screen[1]),Image.Resampling.LANCZOS,box)
insert = screen_art(ad,(158,167,409,345),(576,480))
patch = Image.new("RGBA",(patch_box[2]-patch_box[0],patch_box[3]-patch_box[1]))
patch.paste(insert,(screen[0]-patch_box[0],screen[1]-patch_box[1]))
patch.save(out/"BG06_1-ad.png")
combined = plate.copy()
combined.paste(patch,patch_box[:2],patch.getchannel("A"))
combined.save(out/"BG06_1-1920x1080.png")
actual = ImageChops.difference(plate,combined).getbbox()
assert actual==screen and combined.size==stage
original = ref.copy()
original.paste(ref_ad,(284,173))
# A visual proof shows the native CG without distorting it, with a separate advertising detail.
sheet=Image.new("RGB",(1152,590),"#e9edf1")
draw=ImageDraw.Draw(sheet)
for im,label,box in [(original,"ORIGINAL / 800 x 600",(12,27,460,363)),(combined,"TRIAL / 1920 x 1080",(480,27,1140,398)),(screen_art(ref_ad,(72,78,188,158),ref_ad.size),"ORIGINAL AD",(12,430,220,574)),(insert,"GENERATED AD",(270,430,478,574))]:
    draw.text((box[0],box[1]-17),label,fill="#121b27")
    sheet.paste(ImageOps.contain(im,(box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS),box[:2])
draw.text((515,449),"BG06 daylight / compare face, lettering, road markings and side extensions.",fill="#263949")
sheet.save(out/"comparison.jpg",quality=91)
def record(p):
    return {"file":p.name,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"pixels":list(Image.open(p).size)}
manifest={"status":"trial_only_awaiting_art_review","requested_model":"image2.6-sunburst","tool":"Codex image_gen.imagegen, image edit","confirmed_model":None,"generated_calls":2,"production_started":False,"source_ids":["OT:PIC.LPK/bg06_0.elg","OT:PIC.LPK/bg06_1.elg"],"inputs":{k:{**record(p),"path":str(p)} for k,p in inputs.items()},"generated":[record(out/n) for n in ["model-base.png","model-ad.png"]],"finished_trial":[record(out/n) for n in ["BG06_0-1920x1080.png","BG06_1-ad.png","BG06_1-1920x1080.png"]],"reference_content_box":[240,0,1680,1080],"outpaint_left_right_px":[240,240],"patch_box":patch_box,"changed_box":actual,"checks":{"both_backgrounds_1920x1080":True,"outside_screen_identical":True,"native_references_preserved":True,"original_screen_geometry":"manual landmark alignment, approximate","visual_fidelity":"requires user review: newly drawn shopfronts, lane markings, ad face and type","asset_index_status":"trial only"}}
(out/"试制回执.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print(actual, screen)

