"""Show newly rendered frames next to the exact incoming masters. Record separate visual decisions."""
from PIL import Image, ImageDraw, ImageOps
from framing import HERE, REVIEW, read_rows
from crop_stage import JOURNAL, WINDOWS, atomic_lines
import argparse
import json

def main():
    if not JOURNAL.exists():
        print("No rendered frames")
        return
    current = read_rows(JOURNAL)
    decisions = HERE / "实裁目视回执.jsonl"
    checked = {(r["job_id"],r["output_sha256"]) for r in read_rows(decisions)} if decisions.exists() else set()
    new = [r for r in current if (r["job_id"],r["output_sha256"]) not in checked]
    frames = {r["job_id"]:r for r in read_rows(WINDOWS)}
    for start in range(0,len(new),20):
        batch = new[start:start+20]
        cols=2
        sheet = Image.new("RGB",(cols*540,((len(batch)+cols-1)//cols)*145),(42,42,42))
        draw = ImageDraw.Draw(sheet)
        name = "实裁-" + batch[0]["output_sha256"][:8] + "-" + batch[-1]["output_sha256"][:8]
        for i,r in enumerate(batch):
            f=frames[r["job_id"]]
            bx,by=i%cols*540,(i//cols)*145
            for x,path in [(0,r["master_path"]),(250,r["output_path"])]:
                with Image.open(path) as im:
                    tile=ImageOps.contain(im,(238,113))
                    sheet.paste(tile,(bx+x,by))
            draw.text((bx+2,by+114),f"{f['group_id']}  {f['source_name']}  {r['job_id']}",fill="white")
        sheet.save(REVIEW/(name+".jpg"),quality=93)
        atomic_lines(REVIEW/(name+".jsonl"),[{"job_id":r["job_id"],"output_sha256":r["output_sha256"],"master_sha256":r["master_sha256"],"sheet":name+".jpg"} for r in batch])
        print(name,[(frames[r["job_id"]]["group_id"],r["job_id"]) for r in batch])
if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",nargs=2,metavar=("SHEET","NOTE"))
    args=parser.parse_args()
    if args.record:
        name,note=args.record
        index=REVIEW/(name+".jsonl")
        decisions=HERE/"实裁目视回执.jsonl"
        checked={(r["job_id"],r["output_sha256"]) for r in read_rows(decisions)} if decisions.exists() else set()
        with decisions.open("a",encoding="utf8") as out:
            for r in read_rows(index):
                if (r["job_id"],r["output_sha256"]) not in checked:
                    out.write(json.dumps(dict(r,note=note),ensure_ascii=False)+"\n")
    else:
        main()
