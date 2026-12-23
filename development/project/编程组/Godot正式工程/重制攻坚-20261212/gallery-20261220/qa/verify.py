"""Read only. Bind isolated Windows runs and their outcomes to a single installed-format PCK."""
from pathlib import Path
import argparse,json,math,re,statistics,sys
Q=Path(__file__).resolve().parent
G=Q.parent
sys.path[:0]=[str(Q),str(G/'release')]
import run
import gallery as g
from gallery import require as need, digest, sha, pk
T=run.T
W=run.W
def read(path,pin=None):
    raw=g.plain(path).read_bytes()
    if pin:need(sha(raw)==pin,path)
    return json.loads(raw)
def times(values):
    vals=sorted(values)
    return {key:round(v/1000,3) for key,v in [('median_ms',statistics.median(vals)),('p95_ms',vals[math.ceil(.95*len(vals))-1]),('max_ms',max(vals))]}
def case(label,candidate,links):
    folder=g.plain(W/run.base.leaf(label),directory=True)
    finish=read(folder/'complete.json')
    runlog=read(folder/'run.json',finish['run'])
    kind=runlog.get('case',runlog.get('entry'))
    job=folder/kind
    host=folder/'host'
    need(runlog['pack']==candidate['pck'] and finish['exit']==0 and runlog['label']==label,'wrong candidate')
    need(runlog['guard']==digest(run.base.SEAT) and runlog['side']==run.SIDE,'guard or motion drift')
    for key,pin in finish['receipt'].items():need(digest(job/g.relative(key))==pin,'changed '+key)
    for key,pin in runlog['files'].items():need(digest(host/g.relative(key))==pin,'changed host '+key)
    need(digest(folder/'probe.gd')==runlog['probe']==runlog['files']['story_regression.gd'],'probe mismatch')
    need(runlog['files'][g.PACK]==runlog['pack'] and runlog['files'][run.ASSET]==run.SIDE,'pack mismatch')
    for key,pin in runlog['files'].items():
        if key not in ('story_regression.gd','override.cfg',g.PACK):need(g.BASELINE[key]['sha256']==pin,'production file mismatch')
    need(digest(host/'override.cfg')=='eff98f332166c5daa8e94e11601bf106d3b515a557fc690e34809cc4805f6d6f','autoload drift')
    need(read(job/'seed.json',runlog['seed'])=={str(p.relative_to(run.base.DONOR)):v for p,v in run.base.PINS.items() if p.is_relative_to(run.base.DONOR)},'unexpected profile')
    if kind=='ordinary':
        legacy=g.h.Z/'qa/new01'
        src=g.pinned(legacy/'probe.gd','17bf426e31acfd24bf7975093e452ea8fc7f7f31360af4e8565534df74bd4711')
        need((folder/'probe.gd').read_bytes()==src.replace(b'/Wingless-Hotfix-20261220/qa/',b'/Wingless-Gallery-20261220/qa/'),'changed A/B case')
    else:
        need(runlog['runner']==digest(Q/'run.py') and runlog['catalog']==run.CAT and
             runlog['ticket']==run.ticket({k:v for k,v in runlog.items() if k not in ('seed','ticket','files')}),'ticket drift')
        need((folder/'probe.gd').read_bytes().endswith((Q/'common.gdpart').read_bytes()+b'\n'+(Q/(kind+'.gdpart')).read_bytes()),'probe changed')
        release=next((p for p in g.OUT.glob('*/delta.json') if digest(p)==runlog['delta']),None)
        need(release is not None and read(release)['controls']==candidate['controls'] and
             read(release)['overlay']==candidate['overlay'] and digest(release.parent/g.PACK)==candidate['pck'],'different integration batch')
    seat=read(job/'seat.json')
    run.base.terminal_ok(seat)
    result=read(job/'result.json')
    need(result['ok'] and result['all_ages'] and result['profile']=='cleared' and result['pin']==candidate['pck'] and
         not result['errors'] and all(result['checks'].values()) and result['case']==kind,'result identity')
    need(not re.search(r'SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error',(job/'game.log').read_text(encoding='utf8')),'engine errors')
    stats={'case':kind,'label':label,'complete':digest(folder/'complete.json'),'result':digest(job/'result.json'),'checks':len(result['checks']),
           'private_peak_mib':round(max(row[2] for row in seat['samples'])/1048576,1),
           'rss_peak_mib':round(max(row[4] for row in seat['samples'])/1048576,1),'preflight':seat['preflight']}
    for k,v in result.get('screens',{}).items():
        need(digest(job/(k+'.png'))==v['sha256'],'image drift')
    def verify(keys):need(set(keys.split())<=result['checks'].keys(),'missing checks '+kind)
    if kind=='gallery':
        verify('dynamic dynamic-back dynamic-badge all-locked locked-blocks modal-68 modal-71 modal-77 page-jump-invalid page-jump-valid favorite-card favorite-filter favorite-removed title-clean music-pause')
        need(result['groups']==688 and result['ages']==940 and len(result['dynamic_ids'])==229 and set(result['dynamic_ids'])==set(links)
             and result['music']==161 and result['jump']['page']==2 and result['jump']['value']=='3' and not result['jump']['modal'],'UI counts')
        need(sum(k.startswith('filter-') for k in result['checks'])==11 and sum(k.startswith('tab-') for k in result['checks'])==6,'tab/filters')
    elif kind=='controls':
        verify('old-moving added-moving local-still resume pick-variant pan anchor favorite unfavorite modal-paused modal-resume fit joy-prev joy-next window-1440 screen-1920 return-position title-clean')
        for k,v in result['pairs'].items():need((v['first']==v['second'])==(k=='still'),'pixels '+k)
        need(result['screens']['viewer-1440']['size']=='(1440, 1080)' and result['screens']['viewer-1920']['size']=='(1920, 1080)','frame size')
        stats['frames']={k:v['size'] for k,v in result['screens'].items()}
    elif kind=='rail':
        verify('count digits-only all-right footer-and-shot title-clean')
        counts=result['counts']
        need(len(counts)==12 and counts['DynamicOnly']['text']=='229' and counts['Filter_all']['text']=='688'
             and all(v['right'] and v['edge']==counts['Filter_all']['edge'] and v['font']==counts['Filter_all']['font'] and
                     v['size']==counts['Filter_all']['size'] for v in counts.values())
             and '138 组' in result['footer'] and '229 张' in result['footer'],'side count mismatch')
    elif kind=='edge':
        verify('missing-retry missing-cancel missing-withdraws missing-on-switch mixed-active mixed-still mixed-shortcut revoke other-withdrawn sibling-removed sibling-skipped global-off-blocks-local reduce-blocks idle')
        neighbor=result['neighbor']
        need(not neighbor['retained_cache'] and neighbor['sibling_cache'] and neighbor['count']==227 and neighbor['variants']==1,'stale cover')
    elif kind=='favorites':
        verify('eleven ninth-open ninth-removed tenth-page1-slot9 enter-reopens-tenth manual-advance fallback-neighbor one-left empty title-clean')
        need(len(set(result['picks']))==11 and [s['groups'] for s in result['steps']]==[10,9]
             and all(s['focus']=='Card8' and s['filter']['page']==0 and s['filter']['picked']==result['picks'][9] for s in result['steps']),'favorite focus')
    elif kind=='motion':
        verify('dynamic-list gallery-sweep last-retired title-clean')
        rows=result['measurements']
        need(len(rows)==229 and len(set(r['group'] for r in rows))==138 and {r['id'] for r in rows}==set(links),'not all groups')
        for r in rows:
            item=links[r['id']]
            need(item['id']==r['motion_id'] and item['image']['sha256']==r['sha256'] and item['rect']==r['rect'] and
                 item['mode']==r['mode'] and item['kind']==r['kind'] and r['first_visible'] and r['linked'] and r['retired'] and r['ok']
                 and r['active']==1 and r['state']=='playing' and (r['mode']!='breath' or r['closure']==0),'render binding '+r['id'])
        yy={r['motion_id']:r for r in rows if r['label']=='YY_01'}
        need(yy['cg:ota_yy_01']['rect']==[-4,-.5,800,600] and yy['cg:ota_yy_01']['people']==5 and yy['cg:yy_01']['people']==1,'wrong YY_01')
        stats.update(groups=result['dynamic_groups'],images=len(rows),elapsed_ms=result['elapsed_ms'],
                     first_frame=times([r['first_frame_us'] for r in rows[1:]]),dispatch=times([r['dispatch_us'] for r in rows[1:]]))
    elif kind=='ordinary':
        ref=read(legacy/'ordinary/result.json')
        need(result['pages']==ref['pages'] and result['folds']==ref['folds'],'flow changed')
        ctrl={}
        for k in ('fresh-entry','kur','kur-later','cg:ai_38','cg:mis79'):
            bands=result['frames'][k]['bands']
            need(len(bands)==3 and min(v['colors'] for v in bands)>100 and
                 sum(v['white'] for v in bands)<sum(v['n'] for v in bands)*.8,'unexpected scene sample '+k)
        for k in ('kur','kur-later'):
            need(result['frames'][k]['visible']>0 and result['frames'][k]['mesh']>0,'inactive portrait')
        need(result['frames']['kur']['hash']!=result['frames']['kur-later']['hash'],'static portrait')
        for k in ('fresh','flow','jump'):
            item=result['inputs'][k]
            b=item['before']
            prior=ref['inputs'][k]
            need(b['at']==prior['before']['at'] and item['lines']==prior['lines'] and b['read_only'] and not b['seen']
                 and not b['can_skip'] and not b['mode'] and b['keys']==0 and item['down']['keys']==1 and item['held']
                 and all(t['keys']==1 for t in item['held']) and item['released']['keys']==item['after']['keys']==0 and
                 not item['after']['mode'] and item['released']['at']==item['after']['at']==item['lines'][-1] and len(item['lines'])==2,k)
            ctrl[k]=[b['at'][-1]]+[row[-1] for row in item['lines']]
        stats['ctrl']=ctrl
        stats['folding']={k:sum(r['fold'] for r in v) for k,v in result['pages'].items()}
        need(stats['folding']=={'cleared':8,'personal':0} and all(s['texture'] and s['mesh'] for s in result['gallery']['selected']),'hotfix changed')
    else:raise ValueError(kind)
    return stats
def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('batch')
    parser.add_argument('labels',nargs='+')
    parser.add_argument('--record')
    args=parser.parse_args()
    folder=g.OUT/g.version(args.batch)
    candidate=read(folder/'delta.json')
    need(digest(folder/g.PACK)==candidate['pck'] and digest(folder/g.DOC)==candidate['controls'][g.DOC]['sha256'],'candidate')
    links=json.loads(pk.parse((folder/g.PACK).read_bytes())[g.LINKS])['gallery']
    results=[case(label,candidate,links) for label in args.labels]
    summary={'batch':args.batch,'pck':candidate['pck'],'delta':digest(folder/'delta.json'),'verifier':digest(Q/'verify.py'),
             'runs':results,'checks':sum(r['checks'] for r in results)}
    if args.record:
        need(len(results)==6 and {r['case'] for r in results}=={'ordinary','gallery','motion','controls','edge','favorites'},'not complete')
        g.emit(W/(g.version(args.record)+'.json'),g.canonical(summary))
    print('verified',candidate['pck'],summary['checks'],'checks',sha(g.canonical(summary)))
    for result in results:print(result['label'],result['case'],result['checks'],result.get('ctrl',result.get('first_frame','')))
if __name__=='__main__':main()
