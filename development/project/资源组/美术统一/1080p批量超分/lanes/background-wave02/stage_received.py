from pathlib import Path
import json,sys,shutil
from hashlib import sha256
path=Path(sys.argv[1]); sibling=path.parent/"background-wave01"
rows=json.loads(sys.stdin.read())
(path/"raw").mkdir(exist_ok=True)
for item in rows:
 source=Path(item["path"])
 assert source.is_file(),source
 dest=path/"raw"/f'{item["name"]}.png'
 if not dest.exists():
  shutil.copy2(source,dest)
 item["sha256"]=sha256(dest.read_bytes()).hexdigest()
(path/"imagegen-results.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
code=(sibling/"stage.py").read_text(encoding="utf-8-sig")
code=code.replace("cv2.setNumThreads(2)","cv2.setNumThreads(1)")
(path/"stage.py").write_text(code,encoding="utf8",newline="\n")
