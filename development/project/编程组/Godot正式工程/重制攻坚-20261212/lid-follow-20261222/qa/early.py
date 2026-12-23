"""MIY05 only. Keep the standard dense capture and add a 4 by 3 sheet around the handoff of the painted line."""
from pathlib import Path
import argparse,sys,json,re,hashlib
from PIL import Image
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
for fn,h in [('observe.py','41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523'),
             ('origins.py','55d395125ac332d32d614f0f1482df99f6d5eb1e233444a7564610f2d5671128')]:
    p=Q/fn
    if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise SystemExit('source changed')
import origins,observe as o
from phases import inv
LEVEL=[0,3,5,8,10,17,25,17,10,8,5,3,0]
NAMES=['open','p03','p05','p08','p10','p17','p25','r17','r10','r08','r05','r03','return']
def prepare(a,s):
    story='story' in s
    tag='MIY05_12807' if story else 'MIY05'
    o.need(a.kind==('scriptdense' if story else 'dense') and list(s['slots'].values())==[627] and list(s['tags'].values())==[tag],'reference only')
    text=(origins.original if story else origins.focus)(a,s).decode()
    start=text.index('func verify_frame(')
    end=text.index('func eye_owners(')
    old=text[start:end]
    frame=re.sub(r'var slot:int=\[.*?\.find\(where\)','var slot:int='+json.dumps(NAMES[:-1])+'.find(where)',old)
    for x,y in [('func verify_frame','func early_frame'),('r.size.x*6,r.size.y*5','r.size.x*4,r.size.y*3'),
                ('slot%6','slot%4'),('slot/6.','slot/4.'),('slot==29','slot==11'),('.sha[15]','.sha[6]'),
                ('if still.save_png(folder.path_join(', 'if still.save_png(folder.path_join("early").path_join(')]:
        o.need(frame.count(x)==1,x)
        frame=frame.replace(x,y)
    start=text.index('\tdetails.phases_expected=')
    end=text.index('\tif ok and not await solo(',start)
    part=text[start:end]
    # Use the standard closing clock for the outbound samples and the standard reopening clock for the return.
    clock=[[name,.126*inv(x/100) if i<=6 else .182+.238*inv(1-x/100) if i<12 else .46]
           for i,(x,name)in enumerate(zip(LEVEL,NAMES))]
    expect=[[name,x/100]for name,x in zip(NAMES,LEVEL)]
    part=re.sub(r'details\.phases_expected=.*','details.phases_expected='+json.dumps(expect),part)
    part=re.sub(r'for step:Array in .*:','for step:Array in '+json.dumps(clock)+':',part)
    part=part.replace('details.','early.').replace('verify_frame(step[0],row,details','early_frame(step[0],row,early')
    o.need(part.count('early_frame(')==1 and part.count('apply_frame(')==1 and 'details().' in part and 'details.' not in part,'clock')
    before='\tvar early:={"phases":[],"uid":details.get("uid","")}\n\tdetails.early=early\n'
    before+='\tif DirAccess.make_dir_recursive_absolute(folder.path_join("early"))!=OK:return false\n'
    after='\tearly.image=FileAccess.get_sha256(folder.path_join("early/'+tag+'-eye01.png"))\n'
    after+='\tif early.open!=details.open or early["return"]!=details.open:return false\n'
    text=text[:end]+before+part+after+text[end:]+'\n'+frame
    return (text+'\n# MIY05 handoff '+o.digest(Q/'early.py')+'\n').encode()
def audit(label):
    root=o.W/o.base.leaf(label)
    spec=o.read(o.W/'spec'/(label+'.json'))
    info=o.read(root/'complete.json')
    status=o.read(o.checked(root/'lids/result.json',info['receipt']['result.json']))
    tag=next(iter(spec['tags'].values()))
    o.need(list(spec['slots'].values())==[627] and tag in ('MIY05','MIY05_12807') and status['ok'] and info['exit']==0,'reference')
    s=status['samples'][tag]
    e=s['early']
    o.need(e['geometry']==s['geometry'] and len(e['eyes'])==len(s['eyes'])==len(s['owners'])==1 and e['eyes'][0]['box']==s['eyes'][0]['box'],'geometry')
    o.need(len(e['phases'])==13 and e['phases_expected']==[[n,k/100]for n,k in zip(NAMES,LEVEL)],'phases')
    for value,frame in zip(LEVEL,e['phases']):
        o.need(abs(frame[s['owners'][0]]['closure']-value/100)<.002,'actual closure')
    for field in ['open','p08','p17','p25','r08','r17','return']:
        o.need(s[field]==e[field],'dense agreement '+field)
    if tag=='MIY05':o.need(s['unbound'] and s['mode_off']=='original' and s['bare']==s['bare2'] and s['mode_again']=='playing' and s['restored'],'original')
    eye=e['eyes'][0]
    x,y,w,h=eye['box']
    folder=root/'lids/early'
    p=o.checked(folder/(tag+'-eye01.png'),e['image'])
    o.need(list(folder.iterdir())==[p] and len(eye['sha'])==12,'count')
    with Image.open(p)as im:
        o.need(im.size==(w*4,h*3),'layout')
        for j,d in enumerate(eye['sha']):
            col,row=j%4,j//4
            raw=im.crop((col*w,row*h,col*w+w,row*h+h)).tobytes()
            o.need(hashlib.sha256(raw).hexdigest()==d and d==eye['sha'][(12-j)%12],'early screen pixels')
    report=dict(label=label,pck=status['pin'],tag=tag,complete=o.digest(root/'complete.json'),order=LEVEL[:-1],image=e['image'],eye=eye)
    out=root/'early.json'
    if out.exists():o.need(o.read(out)==report,'record')
    else:o.emit(out,report)
    print('early',label,o.digest(out))
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    a=cli.parse_args()
    o.source=prepare
    o.main(a)
    if a.seat:audit(a.label)
