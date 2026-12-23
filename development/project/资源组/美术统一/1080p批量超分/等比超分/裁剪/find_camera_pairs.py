"""Suggest extra camera pairs with similar edge layout for contact-sheet review."""
import numpy as np
from PIL import Image, ImageOps, ImageDraw
from framing import CATALOG, REVIEW, groups


def main():
    variants = []
    for no, (key, rows) in enumerate(groups().items(), 1):
        row = min(rows, key=lambda r:len(r["source"]["name"]))
        with Image.open(CATALOG / row["preview"]) as im:
            gray = np.asarray(im.convert("L").resize((64,48)),dtype="float32")
            dx, dy = np.gradient(gray)
            vector = np.hypot(dx, dy).reshape(-1)
            vector -= vector.mean()
            vector /= max(1, np.linalg.norm(vector))
        variants.append((no, key, row, vector))
    bank = np.stack([v[3] for v in variants])
    sims = bank @ bank.T
    matches = []
    for i, (no,key,row,_) in enumerate(variants):
        for j,score in enumerate(sims[i,:i]):
            if score < .5 or key.split("-")[-1] != variants[j][1].split("-")[-1]:
                continue
            matches.append((round(float(score),3),j,i))
    matches.sort(reverse=True)
    out = []
    for off in range(0,len(matches),65):
        tiles = matches[off:off+65]
        sheet = Image.new("RGB",(5*210,13*85),(45,45,45))
        draw = ImageDraw.Draw(sheet)
        for n,(score,j,i) in enumerate(tiles):
            x,y = n%5*210,n//5*85
            for k,idx in enumerate((j,i)):
                with Image.open(CATALOG / variants[idx][2]["preview"]) as im:
                    thumb = ImageOps.contain(im,(100,65))
                    sheet.paste(thumb,(x+k*105,y))
            a,b = j+1,i+1
            draw.text((x,y+66),f"{a}  {b}    {score}",fill="white")
            out.append(f"{a}\t{b}\t{score}")
        sheet.save(REVIEW/f"跨组近似-{off//65+1:02}.jpg",quality=88)
    (REVIEW/"跨组近似.tsv").write_text("group_a\tgroup_b\tedge_correlation\n"+"\n".join(out)+"\n",encoding="utf-8")
    print(len(matches))
if __name__ == "__main__":
    main()
