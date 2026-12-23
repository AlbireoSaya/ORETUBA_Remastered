"""Shared contract for the Wingless A1 bilingual master. Python 3.10+, stdlib."""
import csv
import hashlib
import io
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]
ROOT = WORK.parents[1]
BATCH = ROOT / '临时/翼重制攻坚-20261212'
OUT = BATCH / 'B2/script'
B2_MAIN = '7223e7b52c28ab7eb9e7054541dd89b061365068d3f8511f9827de8dd066d579'
B2_VARIANTS = '225775f9fa44eb5d4bea712eb8b44171dc97f5989aec082c75a7603009c5988e'
LEGACY = ROOT / '成品/我们没有翅膀_Godot试玩/formal_data'
RED = WORK / '资源组/修正/全剧情重译-20261212'
READING = RED / '校读/全篇候选-r01'
NOTES = RED / '说明'
EXTRA = RED / '总览'
BUNDLE = ROOT / '临时/全剧情重译资料-20261211-r01'
POS = BUNDLE / '02_工程双语与成品对照/项目原位与路线/正文对位'
BOOK = HERE / '母稿'
PRODUCT = OUT / 'sidecars/formal_data/manuscript-r01'
HEAD = ('稿件ID', '原位', '类别', '日文名框', '显示名', '声号提示', '日文', '中文', '批注', '交接', '对应R', '用途')
BASIC = {'ot': (367, 55680), 'ota': (172, 18213), 'otr': (55, 6911),
         'otv': (31, 4931), 'np': (28, 1961), 'otp': (59, 9059), 'ot_extra': (21, 2911)}
NP_PREFIX = 'np-v101-bgi1539:data01100.arc:'
SOURCE = dict(ot='OT', ot_extra='OT', ota='OTA', otr='OTR', otv='OTV', otp='Prelude', np='NP')


def ensure(ok, *why):
    if not ok:
        raise ValueError(' | '.join(str(s)[:350] for s in why))


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode('utf-8')).hexdigest()


def read(path):
    return path.read_bytes().decode('utf-8-sig')


def load(path):
    return json.loads(read(path))


def jsonl(path):
    return map(json.loads, read(path).splitlines())


def table(path, *, header=True):
    rows = list(csv.reader(io.StringIO(read(path), newline=''), delimiter='\t', strict=True))
    if not header:
        return rows
    ensure(rows and all(len(r) == len(rows[0]) for r in rows), 'TSV 列数', path)
    return rows[1:]


def dump_tsv(rows):
    buff = io.StringIO(newline='')
    csv.writer(buff, delimiter='\t', lineterminator='\n').writerows(rows)
    return buff.getvalue().encode('utf-8-sig')


def compact(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def put(path, data):
    """Never edit a hard link in place. An identical artifact keeps its mtime."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
    os.replace(out.name, path)
    return True


def flat(s):
    return (s or '').replace('\r', r'\r').replace('\n', r'\n')


def display(s):
    # Existing PC font prefixes may carry one or two literal backslashes.
    # They are NOT C escapes. Only decode the explicit authorial line breaks.
    return s.replace(r'\r\n', '\n').replace(r'\n', '\n')


def key(src, scene, seq):
    return f'{src}/{scene}#{seq}'


def runtime(src, scene):
    if src == 'np':
        return 'NP', NP_PREFIX + scene
    suffix = {'ot': '.sob', 'ot_extra': '.sob', 'otr': '.tob', 'otp': '.sob'}.get(src, '')
    return SOURCE[src], scene + suffix


def digits(site):
    return int(site.split(':')[1])


def json_scene(src, scene):
    return f"scenes/{src}/{scene}.json"


def bucket(ident):
    a, rest = ident.split('/', 1)
    b, c = rest.split('#', 1)
    return a, b, c


# The edition has two Lucifen forms. A marker with no slash is only recognized
# before a quote and only for the four sizes accepted by the runtime.
SIZE_PREFIX = re.compile(r'\A<(?:(?:-[456]|[4568]|10|12|15|16|20)>\\{1,2}|(?:-5|8|10|15)>(?=[“「]))')
ESCAPES = re.compile(r'\\r\\n|\\n|%s')
MISPLACED_SIZE = re.compile(r'<\s*[+-]?\d+\s*>')


def field_shape(text, name, ident):
    ensure(not any(c in text for c in ('\n','\r','\0','\t','\ufeff','\ufffd')), '异常控制字符',name,ident)
    size=SIZE_PREFIX.match(text)
    payload=text[size.end():] if size else text
    ensure(not size or (payload.strip() and payload[0] not in '\\<'), '字号后缺正文或分隔符异常',name,ident)
    ensure(not MISPLACED_SIZE.search(payload), '字号须按原格式置于列首',name,ident)
    ensure('\\' not in ESCAPES.sub('',payload), '未识别的反斜线转义',name,ident)
    # Do not merge an intentionally blank name (e.g. U+3000) with an absent
    # name. An ordinary, nonblank name remains editable without unlocking IDs.
    presence=True if text.strip() else (text or False)
    tokens=([size.group()] if size else []) + ESCAPES.findall(payload)
    return [presence,tokens]


def validate_structure(root):
    identity=load(root/'结构校验.json')
    for name,digest in identity.items():
        ensure(shape(name,(root/name).read_bytes())==digest,'稿件结构或控制码不符',name)
    return identity


def shape(name, data):
    """Hash immutable fields and the control token stream, leaving only editable Chinese open."""
    if name in ('场次.tsv','输入标识.tsv'):
        return sha(data)
    editable = {'场外显示.tsv':(5,), '提示名框.tsv':(2,), '旁读译文.tsv':(2,),
                '声轨另文.tsv':(3,), 'NP逐次名框.tsv':(3,)}
    cols = editable.get(Path(name).name,()) if name.startswith('附表/') else (4,7)
    if not cols:
        return sha(data)
    rows = list(csv.reader(io.StringIO(data.decode('utf-8-sig'),newline=''),delimiter='\t',strict=True))
    for r in rows[1:]:
        for i in cols:
            r[i] = field_shape(r[i],name,r[0])
    return sha(compact(rows))


def projections(rows):
    # Reverse to the original 12-column table for review/round-trip tests.
    for ident, site, kind, jp_name, name, voice, jp, cn, note, handoff, link, role in rows:
        yield [*bucket(ident), site, kind, jp_name, voice, jp, cn, note, handoff, link]
