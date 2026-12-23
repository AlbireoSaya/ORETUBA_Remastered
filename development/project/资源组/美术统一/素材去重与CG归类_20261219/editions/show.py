"""Inspect provenance and reasons for a single card. Does not load image files."""
from editions import *
def show(out,selector):
    summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
    check(file_hash(out/'groups.jsonl')==summary['groups_sha256'],'stale groups')
    entries_path,=[ROOT/p for p in summary['inputs'] if p.endswith('/entries.jsonl')]
    check(file_hash(entries_path)==summary['library_sha256'],'stale library')
    groups=[j for j in table(out/'groups.jsonl') if selector==j['group_id'] or selector in j['keys'] or selector in j['sha256s']]
    check(len(groups)==1,'please use an exact key, group ID or complete file SHA-256')
    g=groups[0]
    info=bykey(out/'members.jsonl')
    return dict(group=g,versions=[info[k] for k in g['preferred_keys']])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='按来源键、完整文件 SHA-256 或分组 ID 查询版本关系')
    parser.add_argument('selector')
    parser.add_argument('--trial')
    opts=parser.parse_args()
    check(not opts.trial or opts.trial.isalnum(),'trial')
    try:
        print(json.dumps(show(T/'editions'/opts.trial if opts.trial else HERE,opts.selector),ensure_ascii=False,indent=2))
    except (ValueError,OSError) as exc:parser.error(str(exc))
