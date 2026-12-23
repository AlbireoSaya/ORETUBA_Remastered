"""Wingless optional voice manifest writer. Uses only the Python standard library."""
import argparse, csv, gzip, hashlib, json, re, struct, sys
from pathlib import Path

LIMIT = 16*1024*1024
ROLES = ('TAK','SYU','HAY','KAR','YOU','SIN')
CATALOG = Path(__file__).with_name('locations.tsv.gz')
SCHEMA = 'wingless-voice/1'

def fail(message):
    raise ValueError(message)

def inspect_wav(file):
    if not file.is_file() or not 46 <= file.stat().st_size <= LIMIT:
        fail('找不到音频或文件大小超出范围')
    b = file.read_bytes()
    if b[:4]!=b'RIFF' or b[8:12]!=b'WAVE' or struct.unpack_from('<I',b,4)[0]+8!=len(b):
        fail('WAV 头或文件长度有误')
    fmt = size = None
    offset = 12
    while offset + 8 <= len(b):
        code,n = struct.unpack_from('<4sI',b,offset)
        offset += 8
        if n > len(b)-offset:
            fail('音频数据截断')
        if code==b'fmt ':
            if fmt or n<16:
                fail('格式块不完整或重复')
            fmt = struct.unpack_from('<HHIIHH',b,offset)
        elif code==b'data':
            if size is not None:
                fail('重复的数据块')
            size=n
        offset += n + (n&1)
    if not fmt or not size or offset != len(b):
        fail('缺少有效的格式块或数据块')
    tag,ch,hz,rate,align,bits=fmt
    if tag!=1 or bits!=16 or ch not in (1,2) or not 16000 <= hz <= 48000 or rate != hz*ch*2 or align!=ch*2:
        fail('需要 16 位 PCM，单或双声道，采样率 16000 到 48000 Hz')
    if size%align or size>rate*90:
        fail('音频采样不完整或超过 90 秒')
    return hashlib.sha256(b).hexdigest()

def catalog(path=CATALOG):
    with gzip.open(path,'rt',encoding='utf-8',newline='') as file:
        return {key:(i,who,lit) for key,i,who,lit in csv.reader(file,delimiter='\t')}

def prepare(root,lookup):
    lines={}
    base = root.resolve(strict=True)
    with (root/'voices.tsv').open(encoding='utf-8-sig',newline='') as file:
        src=csv.reader(file,delimiter='\t')
        if next(src,[])!=['key','role','clip']:
            fail('表头必须是 key、role、clip 三列，以制表符分隔')
        for cells in src:
            if not cells or (cells[0].startswith('#')):continue
            try:
                if len(cells)!=3:fail('需要三列')
                key,role,clip=cells
                if key in lines:fail('句位重复')
                if key not in lookup:fail('找不到该句位，或已有原声标记')
                if role not in ROLES:fail('角色代码不正确')
                if not re.fullmatch('[A-Za-z0-9_-]{1,80}',clip):fail('文件编号不合法')
                source=root/role/('v_'+clip+'.wav')
                if source.resolve().parent.parent!=base:fail('目录越界')
                checksum=inspect_wav(source)
                i,who,lit=lookup[key]
                lines[key]={'id':i,'role':role,'clip':clip,'literal':lit,'sha256':checksum}
            except (OSError,ValueError) as e:
                fail('第 %d 行  %s'%(src.line_num,e))
    if not lines:fail('没有待接入的句位，未写入清单')
    buf=json.dumps({'schema':SCHEMA,'lines':lines},ensure_ascii=True,separators=(',',':'),sort_keys=True).encode('ascii')
    if len(buf)>24*1024*1024:fail('清单超过 24 MiB')
    return buf

def main():
    ap=argparse.ArgumentParser(description='按现有剧本句位检查本地配音包。不会生成或下载音频。')
    ap.add_argument('action',choices=['find','build','check'])
    ap.add_argument('target',help='查找时用句位或剧本编号，生成或校验时用 VoicePatch 目录')
    ap.add_argument('--replace',action='store_true',help='允许更新已有的 index.json')
    args=ap.parse_args()
    lookup=catalog()
    if args.action=='find':
        print('句位\t剧本编号\t说话人')
        matches=0
        for key,(i,who,_) in lookup.items():
            if args.target in key or i==args.target:
                print(key,i,who or '（无署名）',sep='\t')
                matches+=1
        if not matches:fail('没有命中。请核对编号及原声标记。')
        return
    folder=Path(args.target)
    data=prepare(folder,lookup)
    index=folder/'index.json'
    if args.action=='check':
        if not index.is_file() or data!=index.read_bytes():fail('本地清单与表格或音频不匹配')
    else:
        if index.exists() and not args.replace:fail('已有清单，确认后可加 --replace')
        tmp=index.with_name('index.json.writing')
        with tmp.open('xb') as out:out.write(data)
        tmp.replace(index)
    print('校验通过，共 %d 个句位。'%len(json.loads(data)['lines']))

if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as e:
        print('未通过  '+str(e),file=sys.stderr)
        sys.exit(1)
