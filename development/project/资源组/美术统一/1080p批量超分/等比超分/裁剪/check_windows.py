"""Build audit contact sheets showing the retained window on every original preview."""
from PIL import Image, ImageDraw, ImageOps
from framing import HERE, CATALOG, REVIEW, read_rows, groups
from crop_stage import WINDOWS


def main():
    dest=REVIEW / "背景事件逐图选框"
    dest.mkdir(exist_ok=True)
    frames={r["job_id"]:r for r in read_rows(WINDOWS)}
    rows=sorted((r for bag in groups().values() for r in bag if r["job_id"] in frames),
        key=lambda r:(frames[r["job_id"]]["group_id"],r["source"]["name"],r["job_id"]))
    for off in range(0,len(rows),60):
        sheet=Image.new("RGB",(8*144,8*111),(40,40,40))
        draw=ImageDraw.Draw(sheet)
        for n,r in enumerate(rows[off:off+60]):
            x,y=n%8*144,n//8*111
            f=frames[r["job_id"]]
            with Image.open(CATALOG/r["preview"]) as orig:
                tile=ImageOps.contain(orig.convert("RGB"),(140,88))
            w,h=tile.size
            pos=(x+(144-w)//2,y+(88-h)//2)
            box=[round(v / f["source_size"][q%2] * (w,h)[q%2]) for q,v in enumerate(f["source_box"])]
            dark=tile.point(lambda c:c*.30)
            dark.paste(tile.crop(box),box[:2])
            sheet.paste(dark,pos)
            x0,y0,x1,y1=box
            draw.rectangle([pos[0]+x0,pos[1]+y0,pos[0]+x1-1,pos[1]+y1-1],
                           outline=(0,225,180) if f["mode"]=="contain" else (230,185,20))
            draw.text((x+1,y+91),f"{f['group_id']} {r['source']['name']}",fill='white')
        sheet.save(dest/f"{off//60+1:02}.jpg",quality=91)
    print(len(rows))
if __name__ == "__main__":
    main()
