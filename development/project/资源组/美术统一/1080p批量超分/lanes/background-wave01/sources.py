from pathlib import Path
import sys,json,hashlib
from contextlib import ExitStack
from PIL import Image,ImageDraw
out=Path(__file__).resolve().parent
plan=out.parents[2]/'1080p超分试制_20261125'
root=next(p for p in out.parents if p.name=='Galgame')
sys.path.insert(0,str(next(root.glob('工程/*格雷塔*/编程组/统一素材索引'))))
from compare_originals import Sources
rows=[json.loads(l) for l in (plan/'原画排单.jsonl').read_text(encoding='utf-8-sig').splitlines()]
five=['bg06a_0','bg06b_0','bg07_0','bg07a_0','bg07b_0']
picks=sorted((r for r in rows if r['queue_kind']=='background' and Path(r['source']['name']).stem in five and r['source']['source']=='OT'),key=lambda r:five.index(Path(r['source']['name']).stem))
other=[r for r in rows if r['queue_kind']=='background' and r['source']['source']=='OT' and r['source']['name'].lower().startswith('bg') and not r['source']['name'].lower().startswith(('bg06','bg07')) and r['source']['native_canvas']==[800,600]]
picks+=other[:27]
sources=out/'sources'
sources.mkdir(exist_ok=True)
sheet=Image.new('RGB',(200*4,164*((len(picks)+3)//4)),'white')
draw=ImageDraw.Draw(sheet)
tasks=[]
with ExitStack() as stack:
 dec=Sources({'sources':{}},out,stack)
 for i,r in enumerate(picks):
    d=r['source'];name=Path(d['name']).stem; f=sources/(name+'.png')
    dec.spec['sources']['OT']={'label':'OT','path':d['original_locator']['path'],'kind':'lpk-elg','game':'Ore-tachi ni Tsubasa wa Nai'}
    im,meta=dec.picture({'source':'OT','member':d['name'],'expected_rgba_sha256':d['rgba_sha256']})
    im.save(f)
    tile=im.convert('RGB');tile.thumbnail((198,140));x,y=200*(i%4),164*(i//4);sheet.paste(tile,(x,y));draw.text((x,y+140),name,fill='black')
    tasks.append({'job_id':r['job_id'],'name':name,'input':str(f),'source':d['key'],'source_rgba_sha256':d['rgba_sha256'],'geometry':r['geometry']['provisional_content_rect']})
sheet.save(out/'source-contact.jpg')
(out/'work.json').write_text(json.dumps(tasks,ensure_ascii=False),encoding='utf-8')
print(len(tasks))
