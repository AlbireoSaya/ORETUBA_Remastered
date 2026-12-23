"""OT PC original gallery attribution. Read only code, declared metadata and 7 label digests."""
from __future__ import annotations
from collections import Counter, defaultdict
from pathlib import Path
from bisect import bisect_left
import hashlib, json, struct, re, sys

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
Q = OUT.parent
W = Q.parents[2]
ROOT = W.parents[1]
OT = ROOT / '工程/我们没有翅膀'
SOB = OT / '解包/SCRIPT/gallery.sob'
UI = OT / '素材提取/UI'
SCENE = W / '资源组/剧本/Godot正式剧本/逐场演出/OT/各场/gallery.json'
IR = W / '编程组/原作语义/source_ir.py'
ROLES = Q / 'links/calls.jsonl'
LINKS = Q / 'links/links.jsonl'
sys.path.insert(0,str(IR.parent))
import source_ir

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def rel(path):
    return path.relative_to(ROOT).as_posix()

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def readl(p):
    return [json.loads(line) for line in p.read_text(encoding='utf-8-sig').splitlines()]

def data(rows):
    return ''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n' for x in rows).encode()

def publish(outputs, verify):
    for p,b in outputs.items():
        if p.exists():
            require(p.read_bytes()==b,'Existing artifact differs: '+rel(p))
        elif verify:
            raise ValueError('Missing artifact: '+rel(p))
    for p,b in outputs.items():
        if not p.exists():
            with p.open('xb') as f: f.write(b)

LABELS = [
 ('gl_chr1','渡来 明日香','asuka','ece67047b618fb3147ef27f0a1ca418cfbed68cf5faef9bc676671251a37cc2d'),
 ('gl_chr2','山科 京','kyo','484209e0b8460cb03ae0ec446d93cf04ffc360c91040afab615f180173f067a6'),
 ('gl_chr3','玉泉 日和子','hiyoko','8a6ac02f6f1691885c18f6b6c89c33627122ddffb392a01fe771744ff45bf4f7'),
 ('gl_chr4','鳳 鳴','naru','62344cab7c733a68d6042594065b615be378db3e912848e3c86bcebaeb61aca6'),
 ('gl_chr5','羽田 小鳩','kobato','9b5adc6af8a419f716f069b84cf39bad8b46a830dc92078f354c34da83b9fb6f'),
 ('gl_chr6','その他','other','9eee312354fd397d9b79fb668b90cc46902de4ad9400949153ddb599fee4b04e'),
 ('gl_chrbg','背景',None,'f2b622b0a72c581a28ec0232eb0bba161e43a1e7c8840da70a3e1d8b426bf11e'),
]
def decode():
    require(sha(SOB)=='94e616ddf24c293a4cb9aa0bbb4ce2b5d4e693e258af4d11cf9d88ea20e169b8','unexpected OT code')
    require(sha(SCENE)=='8648a04716534946998350ff02c9435a13d3f8217f30f1494aba018396dd41d6','unexpected OT metadata')
    scene=read(SCENE)
    require(scene['source']=='OT' and scene['scene']=='gallery.sob' and scene['source_sha256']==sha(SOB),'wrong provenance')
    m=source_ir.parse_container(SOB.read_bytes(),'gallery.sob')
    items=source_ir.decode(m)
    def operand(v):
        h=v['relocations']
        return ('GHNLMX'[h[0]['table']],h[0]['value']) if h else v['raw']
    code={i['codeoffset']:(i['op'],*[operand(a) for a in i['operands']]) for i in items}
    return m,code,scene

def native_string(m,p):
    require(m['ss']<=p<m['se'],'string outside gallery.data')
    s=m['data'][m['header']+p:].split(b'\0',1)[0]
    require(re.fullmatch(rb'[A-Za-z0-9_/%\\.-]{2,36}',s) is not None,'unexpected resource token')
    return s.decode('ascii')

def tables(m,code,scene):
    def table(pc):
        x=code[pc]
        require(x[:2]==(7,0) and x[-1]==0xffffffff and all(z[0]=='M' for z in x[2:-1]),f'table {pc}')
        return [y[1] for y in x[2:-1]]
    tabs=table(25844)
    count=struct.unpack_from('<9I',m['data'],m['header']+292953)
    require(len(tabs)==9 and count==(3,2,3,3,3,8,6,2,1),'tab counts')
    layout={u['detail']['entry_index']:u for u in scene['asset_uses'] if u['role']=='layout_texture'}
    ui={x['name']:x for x in read(UI/'manifest.json')['entries']}
    labels=[]
    for tab,(name,label,route,h) in enumerate(LABELS):
        u=layout[tab]
        require(u['key']=='OT:SYS.LPK/'+name+'.elg' and u['detail']['layout_key']=='OT:SYS.LPK/gl_bg.gmp','wrong OT label')
        png=UI/(name+'.png')
        meta=ui[name+'.elg']
        require(meta['png']==png.name and (meta['w'],meta['h']) in [(414,28),(414,29)] and sha(png)==h,'label digest drift')
        labels.append(dict(tab=tab+1,button_index=tab,button=u['key'],label=label,route=route,layout=u['detail'],original_text_image=rel(png),sha256=h,
            size=[meta['w'],meta['h']],page_count=count[tab],page_switch=tabs[tab]+12,starts=table(tabs[tab]+12)))
    require([layout[i]['key'] for i in range(11,19)]==[f'OT:SYS.LPK/gl_page{i}.elg' for i in range(1,9)],'page buttons')
    require(code[25832]==(35,56,('M',25848)) and code[25820]==(34,0,12),'selector')
    thumbs={u['site']:u for u in scene['asset_uses'] if u['role']=='gallery_thumbnail'}
    pcs=sorted(code)
    slots=[]
    for tab,a in enumerate(tabs):
        b=tabs[tab+1] if tab<8 else 259676
        page=table(a+12) if tab<8 else [a]
        require(len(page)==count[tab] and (tab==8 or code[a]==(35,52,('M',a+16))),'page table')
        for pn,lo in enumerate(page):
            hi=page[pn+1] if pn+1<len(page) else b
            body=pcs[bisect_left(pcs,lo):bisect_left(pcs,hi)]
            cuts=[x for x in body if code[x]==(28,12)]
            starts=[lo]+[x+8 for x in cuts]
            require(len(starts)<=12,'slot overflow')
            for no,start in enumerate(starts):
                end=cuts[no] if no<len(cuts) else hi
                seg=pcs[bisect_left(pcs,start):bisect_left(pcs,end)]
                calls=[x for x in seg if x in thumbs]
                require(len(calls)==1,f'not one thumbnail in {start}')
                u=thumbs[calls[0]]
                bg=[pc for pc in seg if code[pc][:2]==(31,('M',293093))]
                require(len(bg)<=1 and all(code[x][0]!=30 or code[x][-1][1]<=end for x in seg),'slot boundary')
                slots.append(dict(tab=tab+1,page=pn+1,slot=no+1,button_index=tab,page_button_index=pn+11 if tab!=8 else None,
                    viewer_button_index=19+no,category_switch=25844,page_switch=a+12 if tab<8 else None,page_pc=lo,slot_pc=start,end_pc_exclusive=end,
                    thumbnail=u['key'],thumbnail_call=u['site'],background_base_pc=bg[0] if bg else None))
    require(len(slots)==len(thumbs)==319,'thumbnail coverage')
    return labels,slots

def resolve(m,code,scene,slots):
    hits=defaultdict(list)
    starts=[x['slot_pc'] for x in slots]
    require(starts==sorted(set(starts)),'slot ordering')
    for u in scene['asset_uses']:
        if u['role'] not in ('gallery_viewer_layer','gallery_composite_background') or not u['key'].startswith('OT:PIC.LPK/'):
            continue
        bg=u['role']=='gallery_composite_background'
        for a,b in u['detail']['source_producers']:
            slot=slots[bisect_left(starts,a+1)-1]
            require(slot['slot_pc']<=a<b<slot['end_pc_exclusive'] and slot['tab']<=7,'cross-slot assignment')
            require(code[a][:2]==(31,('M',293093 if bg else 293189)) and code[b][0]==31 and code[b][1][0]=='M','producer')
            require(u['key']=='OT:PIC.LPK/'+native_string(m,code[b][1][1]).lower()+'.elg','literal mismatch')
            if bg:
                require(slot['background_base_pc']==a,'missing background')
            src='PIC' if bg or slot['background_base_pc'] is None else 'CHR'
            hits[u['key']].append(dict(tab=slot['tab'],page=slot['page'],slot=slot['slot'],thumbnail=slot['thumbnail'],
                page_pc=slot['page_pc'],slot_pc=slot['slot_pc'],base_pc=a,store_pc=b,use_id=u['use_id'],viewer_pc=u['site'],
                role='composite_base' if bg else ('viewer' if src=='PIC' else 'same_name_chr_excluded')))
    return hits

def output():
    m,code,scene=decode()
    labels,slots=tables(m,code,scene)
    hits=resolve(m,code,scene,slots)
    keys=sorted({k for x in readl(LINKS) for k in x['source_keys'] if k.startswith('OT:')})
    role_rows={a['asset_key']:a['calls']['OT:gallery.sob'] for a in readl(ROLES) if 'OT:gallery.sob' in a['calls']}
    require(set(hits)==set(role_rows) and set(hits)<=set(keys),'key coverage')
    rows=[]
    for k in keys:
        all_hits=hits.get(k,[])
        r=dict(asset_key=k,source='OT',version='PC/SCRIPT/gallery.sob@94e616ddf24c',routes=[],tab=None,page=None,slot=None,
            label=None,via='no_direct_ot_gallery_picture',confidence='low',review=True,evidence=[rel(SCENE)+'#asset_uses',rel(ROLES)+'#'+k],
            reason='未在 OT 原版鉴赏中找到该完整原键的直接图片槽。此处不判画面内容或其他版本归属。',positions=all_hits)
        if all_hits:
            direct=[x for x in all_hits if x['role']=='viewer']
            require(len(direct)==1,'expected one direct position')
            x=direct[0]; lab=labels[x['tab']-1]
            require({(z['viewer_pc'],str(z['use_id'])) for z in all_hits}=={(a[0],a[2]) for a in role_rows[k]},'call/use mismatch')
            r.update(routes=[lab['route']] if lab['route'] else [],tab=x['tab'],page=x['page'],slot=x['slot'],label=lab['label'],
                via='ot_gallery_direct_picture',confidence='high',review=False,
                evidence=[rel(SOB)+f"#SOB_CODE=25844,{lab['page_switch']},{x['page_pc']},{x['store_pc']},278072",
                          rel(SCENE)+f"#asset_uses.use_id={x['use_id']}",rel(OUT/'buttons.jsonl')+f"#L{x['tab']}"],
                reason=f"OT 原版「{lab['label']}」第{x['page']}页第{x['slot']}格的 PIC 图层。仅表明原作归档位置。")
        rows.append(r)
    require(len(rows)==853 and len(hits)==560 and sum(x['tab'] is not None and x['tab']<6 for x in rows)==287,'coverage')
    return {OUT/'buttons.jsonl':data(labels),OUT/'slots.jsonl':data(slots),OUT/'pages.jsonl':data(rows)}

if __name__=='__main__':
    require(sys.argv[1:] in ([],['--verify']),'use --verify or no arguments')
    outputs=output()
    publish(outputs,'--verify' in sys.argv)
    print({p.name:(b.count(b'\n'),hashlib.sha256(b).hexdigest()) for p,b in outputs.items()})
