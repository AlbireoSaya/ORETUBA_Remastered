"""Pack the verified full-size source images for the local handoff."""
from pathlib import Path
from collections import Counter
from io import BytesIO, StringIO
from hashlib import sha256
import argparse, csv, json, os, zipfile
from PIL import Image

base = Path(__file__).resolve().parent
def digest(b): return sha256(b).hexdigest()
def payloads():
    jobs = {}
    for path in sorted(base.glob("lanes/*/explicit-tool-refusals.jsonl")):
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            r = json.loads(line)
            if not r["attempted"] or r["received_generated_file"] or r["kind"] != "explicit_tool_refusal":
                continue
            if r["job_id"] in jobs and jobs[r["job_id"]]["native_png_sha256"] != r["native_png_sha256"]:
                raise ValueError("conflicting input "+r["job_id"])
            jobs[r["job_id"]] = r
    return list(jobs.values())
def pack(closure=None):
    records=payloads()
    if not records: raise ValueError("No verified source inputs")
    # A changed set of jobs gets its own snapshot, preserving files already handed off.
    stamp=digest("\n".join(sorted(r['job_id']+' '+r['native_png_sha256']+' '+r['tool_receipt_sha256'] for r in records)).encode())[:10]
    closure_text=closure.read_text(encoding='utf-8-sig') if closure else None
    folder=base/'本地超分交接'
    folder.mkdir(exist_ok=True)
    prefix='事件CG_本地超分交接_完整版_' if closure_text else '事件CG_本地超分交接_'
    out=folder/(prefix+str(len(records))+'项_'+stamp+'.zip')
    tmp=out.with_suffix('.partial')
    t=StringIO(newline='')
    writer=csv.writer(t,delimiter='\t',lineterminator='\n')
    writer.writerow(['固定工单编号','来源审阅编号','包内图片','来源','原图名','原图ID','宽','高','工具拒绝阶段','工具拒绝类别','H属性记录','原图RGBA_SHA256','包内PNG_SHA256','拒绝证据'])
    unique={}; counts=Counter()
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for r in sorted(records,key=lambda r:r['job_id']):
            jid=r['job_id']; src=r['source']; p=Path(r['native_png']); data=p.read_bytes()
            with Image.open(BytesIO(data)) as im:
                assert im.format=='PNG' and list(im.size)==r['native_canvas']
                assert digest(im.convert('RGBA').tobytes())==r['formal_source_rgba_sha256']
            assert digest(data)==r['native_png_sha256']
            evidence=Path(r['tool_receipt'])
            assert digest(evidence.read_bytes())==r['tool_receipt_sha256']
            categories=r['tool_moderation_categories']
            cat='性内容标签_待核' if 'sexual' in categories else '其他拒绝_单列'
            counts[cat]+=1
            key=(tuple(r['native_canvas']),r['formal_source_rgba_sha256'])
            if key not in unique:
                name=Path(src['name']).stem
                arc=f'图片/{cat}/{jid}__{name}.png'
                z.writestr(arc,data,compress_type=zipfile.ZIP_STORED)
                unique[key]=(arc,digest(data))
            arc,pnghash=unique[key]
            ev='回执/'+jid+'.json'
            z.writestr(ev,json.dumps({k:r[k] for k in ('job_id','screen_id','tool','tool_moderation_stage','tool_moderation_categories','tool_message','tool_error_verbatim','original_h_status','tool_receipt_sha256')},ensure_ascii=False,indent=2))
            writer.writerow([jid,r['screen_id'],arc,src['source'],src['name'],src['key'],*r['native_canvas'],r['tool_moderation_stage'],','.join(categories),r['original_h_status'],r['formal_source_rgba_sha256'],pnghash,ev])
        z.writestr('编号对照.tsv',t.getvalue().encode('utf-8-sig'))
        prompt=f"""# 给接手本批事件 CG 的 agent

你在处理《我们没有翅膀》五源工程的本地图片交接。解压后从“编号对照.tsv”开始，原尺寸 PNG 都在“图片”里。请用用户指定的本地工具做保真超分，以包内原件为输入，按固定工单编号交回 PNG。保留原图不动，把新图写进单独的“结果”目录。

## 先认清本包范围

本批有 {len(records)} 个实际请求被拒的工单、{len(unique)} 张独立原图。“性内容标签_待核”表示工具反馈包含 sexual。“其他拒绝_单列”表示工具只给出其他原因。拒绝标签不足以证明一张原图属于 H CG；用户可以按编号指定处理范围。回执原文已随包。未提交、网络失败、因共用另一张的素材而受阻的工单不计入本包。

## 交回要求

1. 保持原始宽高比、表情、构图、文字和原有可见范围。相同场景的差分共用同一套摆位；若局部处理无法保持原意，保留原件并按编号说明。
2. 目标舞台为 1920×1080。例如 800×600 原图等比放到 1440×1080，中央内容左右边界为 x=240、1680。若侧翼没有经确认的对应原画或成品，先交等比高清主体，并在回执注明“待补宽屏”；不得把拉伸或占位图算作宽屏定稿。
3. 文件沿用“工单编号__图名.png”，另附结果表，记录工单编号、输出路径、像素尺寸、实际用的本地工具以及是否仍需人工检查。质量反馈与“批量成果.html”的固定编号对应。
"""
        z.writestr('提示词.md',prompt.encode('utf8'))
        if closure_text:
            z.writestr('本批收尾范围.md',closure_text.encode('utf8'))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None
        for (size,rgba),(arc,h) in unique.items():
            data=z.read(arc)
            with Image.open(BytesIO(data)) as im:
                assert im.size==size and digest(im.convert('RGBA').tobytes())==rgba
            assert digest(data)==h
        assert len(list(csv.DictReader(StringIO(z.read('编号对照.tsv').decode('utf-8-sig')),delimiter='\t')))==len(records)
        assert z.read('提示词.md').decode('utf8').startswith('#')
    os.replace(tmp,out)
    print(json.dumps(dict(file=str(out),jobs=len(records),png=len(unique),groups=dict(counts),bytes=out.stat().st_size),ensure_ascii=False))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final',type=Path,metavar='收尾范围.md',help='以各线已确认的结算范围生成最终交接包')
    pack(parser.parse_args().final)

