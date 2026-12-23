"""仅检查本交接包的导航和JSON，不执行任何工程或游戏测试。"""
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import re
import hashlib

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / '附录' / '文档校验结果.json'
LINK = re.compile(r'(?<!!)\[[^\]\n]*\]\((?:<([^>]+)>|([^\s)]+))\)')

def validate():
    if not REPORT.exists():
        REPORT.write_text('{"status":"running"}\n', encoding='utf-8')
    missing = []
    placeholders = []
    link_count = 0
    targets = set()
    markdown = sorted(ROOT.rglob('*.md'))
    for p in markdown:
        text = p.read_text(encoding='utf-8-sig')
        if '(ref:' in text:
            placeholders.append(str(p))
        for m in LINK.finditer(text):
            target = m.group(1) or m.group(2)
            if target.startswith(('https://', 'http://', '#', 'mailto:')):
                continue
            target = target.split('#', 1)[0]
            if not target:
                continue
            q = Path(target)
            if not q.is_absolute():
                q = p.parent / q
            link_count += 1
            targets.add(str(q.resolve()))
            if not q.exists():
                missing.append({'document': str(p.relative_to(ROOT)), 'target': target})
    json_errors = []
    json_count = 0
    for p in ROOT.rglob('*.json'):
        if p == REPORT:
            continue
        json_count += 1
        try:
            json.loads(p.read_text(encoding='utf-8-sig'))
        except (ValueError, OSError) as exc:
            json_errors.append({'file': str(p.relative_to(ROOT)), 'error': str(exc)})
    core = sorted(ROOT.glob('[0-9][0-9]_*.md'))
    expected = list(range(15))
    numbers = [int(p.name[:2]) for p in core]
    index = (ROOT / '00_总索引.md').read_text(encoding='utf-8')
    unindexed = [p.name for p in core if p.name != '00_总索引.md' and p.name not in index]
    catalog = json.loads((ROOT/'附录'/'资料目录.json').read_text(encoding='utf-8'))
    report = {
        'timestamp_beijing': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'scope': 'documentation_only; links, navigation, JSON, no game or historical test rerun',
        'core_documents': len(core),
        'core_numbers_complete': numbers == expected,
        'core_bytes': sum(p.stat().st_size for p in core),
        'markdown_documents': len(markdown),
        'local_links_checked': link_count,
        'unique_local_targets': len(targets),
        'missing_links': missing,
        'unresolved_template_markers': placeholders,
        'unindexed_core_documents': unindexed,
        'json_files_checked': json_count,
        'json_errors': json_errors,
        'catalog_counts': {k: len(catalog[k]) for k in ('records','documents','code','task_directories')},
        'core_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in core},
        'limits': ['Existing links do not prove game behavior.', 'Historical plain-text and missing-artifact descriptions are not launch links.', 'No complete Git status or remote repository verification was performed.'],
    }
    report['pass'] = not (missing or placeholders or unindexed or json_errors) and numbers == expected
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'core_sha256'},ensure_ascii=False,indent=2))
    return report['pass']

if __name__ == '__main__':
    raise SystemExit(0 if validate() else 1)
