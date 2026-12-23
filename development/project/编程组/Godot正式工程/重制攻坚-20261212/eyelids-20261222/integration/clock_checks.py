"""Clock arithmetic, full-cycle boundary coverage and read-only audit of runtime samples."""
import argparse
import json
import math
import statistics
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
import timing

QA = b.ROOT / '临时/Wingless-Eyelids-20261222/qa'
R05 = 'f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'
RECEIPT = '44fdd90a9fc81cdae4a8f0658cc49a04fe3bc7b49eb5a50d5e744fdd65c75150'
PACKS = {'07': b.PIN, '01':'c623f978827876b4b980f07f48172c8b4cc9c72f5fbc36cda636a3afbb99c7cb',
         '02':'8f8a959da288e07f965a46fee81c54a1f181ea1d66d9c5ffeb34c7b5a657ea9c',
         '03':'9f5953f1f5e46f6b7012e4285972f4b7fb681daf0f18a6772b3a13b5400d9751',
         '04':timing.PACK, '05':R05}
SCHEDULES = Counter(tuple((i, p['phase'], bool(p.get('eyes'))) for i,p in enumerate(b.cards[key]['people']))
                    for key in b.active)
ACTORS = {(i, ph, eyes) for schedule in SCHEDULES for i,ph,eyes in schedule}
ACTIVE = {(i, ph) for i,ph,eyes in ACTORS if eyes}
assert len(ACTIVE) == 7 and sum(SCHEDULES.values()) == 211
F32 = struct.Struct('<f')


def smooth(a, z, t):
    q = min(1., max(0., (t-a)/(z-a)))
    return q*q*(3.-2.*q)


def pulse(t):
    return smooth(0., .126, t) * (1. - smooth(.182, .420, t))


def when(index, phase):
    return 1.02 + 1.16*index + phase*.37, 4.83 + phase*.91 + .33*(index%3)


def reference(t, index, phase):
    # Locate the most recent even or odd start directly in absolute event time.
    # No modulo operation on the lid age and no idle fast path.
    start, interval = when(index, phase)
    even = start + math.floor((t-start)/(2*interval)) * (2*interval)
    odd = even + interval - .42
    return pulse(t - (odd if t >= odd else even))


def between(t, index, phase, old):
    interval = 4.83 + phase*.91 + .33*(index%3)
    age = (t-1.02-1.16*index-phase*.37) % (interval*2.)
    second = age-interval+.42
    if old == 0 and age > .420 and not 0. <= second <= .420:
        return 0.
    return F32.unpack(F32.pack(max(pulse(age), pulse(second))))[0]


def boundary_checks():
    tested = 0
    for i, ph in sorted(ACTIVE):
        start, interval = when(i, ph)
        for cycle in (0, 1, 2, 3, 4, 5, 1000, 1001):
            opening = start + interval*cycle - (.42 if cycle%2 else 0.)
            for border in (0., .126, .182, .42):
                for side in (0., -1e-7, 1e-7, -1/60, 1/60):
                    t = opening + border + side
                    for prior in (0., .0001, .5, 1.):
                        actual = between(t, i, ph, prior)
                        assert abs(actual-reference(t, i, ph)) < 4e-8, (i, ph, cycle, t, prior)
                        if border == .42 and side > 0:
                            assert actual == 0.
                        if border == .126 and 0 < side < .05:
                            assert actual == 1.
                        tested += 1
    return tested


def simulate(hz, fps):
    # Group identical actor schedules once. A layer uploads at most once per
    # intervening draw regardless of the number of simultaneously moving eyes.
    period = 1./hz
    acc = t = body = 0.
    frames = ticks = tail = 0
    on = hz in (24, 30)
    # _mount always calls apply_frame(t=0), including actors whose previous
    # odd blink crosses the start of the current event.
    pose = {key:between(0.,key[0],key[1],0.) for key in ACTORS}
    writes = Counter()
    while t < 32.:
        step = 1./fps if fps else (.016, .032, .042, .013, .081, .101, .007)[frames%7]
        dt = min(step, .1)
        frames += 1
        t += dt
        acc += dt
        tick = acc >= period
        if tick:
            ticks += 1
            acc %= period
            body = t
        changed = set()
        for key in ACTORS:
            i, ph, eyes = key
            old = pose[key]
            if tick or (on and eyes):
                pose[key] = between(t, i, ph, old)
            expected = reference(t if on and eyes else body, i, ph)
            assert abs(expected - pose[key]) < 4e-8, (key, t, body, pose[key], expected)
            if not tick and pose[key] != old:
                assert on and eyes
                changed.add(key)
                if old and not pose[key]:
                    tail += 1
        if changed:
            for actors in SCHEDULES:
                if not changed.isdisjoint(actors):
                    writes[actors] += 1
    eligible = sum(n for schedule,n in SCHEDULES.items() if writes[schedule])
    assert hz != 12 or not eligible
    return dict(ambient_hz=hz, fps=fps or 'variable_7_to_101ms', seconds=round(t, 6),
                draws=frames, body_updates=ticks, non_tick_tail_resets_across_distinct_actors=tail,
                extra_uploads_per_second_per_card_mean=round(sum(writes[k]*n for k,n in SCHEDULES.items())/211/t, 5),
                extra_uploads_per_second_per_card_max=round(max(writes.values(),default=0)/t, 5),
                extra_uploads_per_second_single_owner_max=round(
                    max((writes[k] for k in SCHEDULES if sum(v[2] for v in k)==1),default=0)/t, 5))


def offline():
    # Negative-offset odd pulse in the original expression is observable on
    # three story cards. Do not assume that every actor starts with open eyes.
    crossing = []
    for row in b.grows+b.srows:
        for i,p in enumerate(b.cards[row['card']]['people']):
            if p.get('eyes') and reference(0.,i,p['phase']) != 0.:
                crossing.append(dict(slot=row['slot'], use=row['use_id'], actor=i,
                                     initial=reference(0.,i,p['phase'])))
    assert {item['use'] for item in crossing}=={8548,73203,8557,56027}
    return dict(simulation_only=True, cards=sum(SCHEDULES.values()), distinct_schedules=len(SCHEDULES),
                eye_actors=sorted(ACTIVE), boundary_values_checked=boundary_checks(), inherited_start_phase=crossing,
                scenarios=[simulate(hz, fps) for hz in (12, 24, 30) for fps in (30, 60, 120, None)])


def verify_pck():
    timing.build()
    from pck40 import parse
    new = timing.PARENT.parent/'blink05'
    receipt = json.loads(timing.pinned(new/'delta.json', RECEIPT))
    assert receipt['manifest'] == b.sha((b.HERE/'r05/manifest.json').read_bytes())
    assert receipt['pck'] == R05
    old = parse(timing.pinned(timing.PARENT/'Wingless.pck', timing.PACK))
    signatures = {k:b.sha(v) for k,v in old.items()}
    del old
    new = parse(timing.pinned(new/'Wingless.pck', R05))
    assert signatures.keys() == new.keys() and len(new) == 887
    changes = {k:dict(before=signatures[k], after=b.sha(v)) for k,v in new.items() if signatures[k]!=b.sha(v)}
    manifest = b.load(b.HERE/'r05/delta.json')
    assert changes == manifest['timing']['files']
    assert len(changes) == 3
    return dict(pck=R05, previous=timing.PACK, release_delta=RECEIPT, manifest=receipt['manifest'],
                changes=changes, unchanged=887-len(changes))


def get_samples(name, version):
    folder = QA/name
    proof = b.load(folder/'complete.json')
    run = json.loads(timing.pinned(folder/'run.json', proof['run']))
    assert proof['exit'] == 0 and run['pack'] == PACKS[version]
    if version != '07':
        receipt = json.loads(timing.pinned(QA.parent/'release'/('blink'+version)/'delta.json', run['delta']))
        assert receipt['pck'] == run['pack']
    assert b.sha((folder/'probe.gd').read_bytes()) == run['probe']
    assert b.sha((b.HERE.parent/'qa'/(name+'.json')).read_bytes()) == run['witness']
    result = json.loads(timing.pinned(folder/run['case']/'result.json', proof['receipt']['result.json']))
    assert result['pin']==run['pack'] and result['ok'] and all(result['checks'].values()) and not result['errors']
    assert result['all_ages'] and result['profile']=='cleared'
    if name.startswith('ticks'):
        assert run['kind']=='timing-only' and not list((folder/run['case']).glob('*.png'))
    for sample in result['samples'].values():
        entry = b.gallery[sample['id']]
        assert entry['image']['sha256']==sample['source'] and entry['id']==sample['name']
        assert entry['mode']==sample['mode']=='motion'
        if run['kind'] != 'gallery':
            assert abs(sample['period']-1/24)<1e-12
        assert Path(sample['shader']).stem in b.programs(b.cards[sample['name']],entry)
    return result['samples'], dict(pack=run['pack'], complete=b.sha((folder/'complete.json').read_bytes()),
                                   result=proof['receipt']['result.json'])


def body_at(t, actor, i):
    phase, period = actor['phase'], actor['period']
    def lift(u):
        c = (u/period + phase + .018*math.sin(.73*u+5.47*phase))%1.
        h = smooth(0.,.363,c)*(1.-smooth(.412,.947,c))
        return (1.93*h-.91)*(.89+.075*math.sin(.411*u+3.88*phase))
    lead = lift(t)
    neck = lift(t-(.124+.017*(i%5)))
    lag = .240+.026*(i%5)
    arm = lift(t-lag)
    sway = .26*math.sin(t*.714+math.tau*phase) - .14*lift(t-lag-.12)
    turn = .17*math.cos(t*.88+phase*math.tau)+.054*neck-.105*sway
    breeze = .67*math.sin(t*1.85+phase*math.tau)+.22*math.sin(t*2.71+phase*4.)-.18*arm
    return [lead,neck,arm,sway,math.radians(actor['roll']*turn),breeze,actor['gain']]


def tick_run(name, version):
    new = version == '05'
    samples, proof = get_samples(name,version)
    count = idle = skips = updates = resets = observations = 0
    timing_error = lid_error = body_error = 0.
    gaps = []
    full = []
    for key,sample in samples.items():
        actors = b.cards[sample['name']]['people']
        frames = sample['frames']
        period = sample['period']
        assert all(f[6]==[0.]*len(actors) for f in (frames[0],frames[-1]))
        count += len(frames)
        for n, f in enumerate(frames):
            if n:
                prev = frames[n-1]
                assert f[1]==prev[1]+1 and f[2]==prev[2]+1
                gaps.append((f[0]-prev[0])/1000)
                dt = f[3]-prev[3]
                total = prev[5]+dt
                assert 0.<dt<=.1000001
                timing_error = max(timing_error,abs(f[5]-total%period))
                assert f[4]==(f[3] if total>=period else prev[4])
                if total<period:
                    idle += 1
                    updates += int(prev[6]!=f[6])
                    resets += sum(x!=0. and y==0. for x,y in zip(prev[6],f[6]))
                    skips += sum(x==y and 0.<x<1. for x,y in zip(prev[6],f[6]))
                    if new:
                        assert prev[8]==f[8] and all(x[:3]==y[:3] for x,y in zip(prev[9],f[9]))
            for i, actor in enumerate(actors):
                t = f[3] if new and actor.get('eyes') else f[4]
                lid_error = max(lid_error,abs(reference(t, i, actor['phase'])-f[6][i]))
                if new:
                    observed = f[8][i]+f[9][i][:3]
                    expected = body_at(f[4],actor,i)
                    observations += len(expected)
                    body_error = max(body_error, max(abs(a-c) for a,c in zip(observed,expected, strict=True)))
                    assert f[9][i][3] == f[6][i]
        for i,p in enumerate(actors):
            if not p.get('eyes'):
                continue
            start, interval = when(i,p['phase'])
            for cycle in range(8):
                at = start + cycle*interval - (.42 if cycle%2 else 0.)
                if at<frames[0][3] or at+.52>frames[-1][3]:
                    continue
                inside = [f for f in frames if at-.12<=f[3]<=at+.52]
                levels = [f[6][i] for f in inside]
                assert levels[0]==levels[-1]==0. and max(levels)==1.
                jump = max(abs(x-y) for x,y in zip(levels,levels[1:]))
                full.append(dict(tag=key,actor=i,cycle=cycle,at=at,peak_change=round(jump,7)))
    assert timing_error<1e-9 and lid_error<4e-8 and body_error<2e-7
    if new:
        assert updates>0 and skips==0 and observations>0
    else:
        assert updates==0 and skips>0
    return proof | dict(frames=count, median_interval_ms=statistics.median(gaps), non_tick_frames=idle,
                        non_tick_eye_updates=updates, non_tick_tail_resets=resets, holds_at_partial_closure=skips,
                        elapsed_max_error=timing_error, closure_max_error=lid_error,
                        body_components_checked=observations, body_max_error=body_error if new else None,
                        complete_blinks=full)


def fit_period(frames, period, body_index):
    offsets = [f[3]-frames[0][3] for f in frames]
    ticks = [x[body_index]!=y[body_index] for x,y in zip(frames,frames[1:])]
    points = sorted({0.,period,*[(-u)%period for u in offsets]})
    for a,z in zip(points,points[1:]):
        r = (a+z)*.5
        buckets = [int((r+d)/period) for d in offsets]
        if [y>x for x,y in zip(buckets,buckets[1:])]==ticks:
            return True
    return False


def captured(name, version):
    new = version == '05'
    data, proof = get_samples(name,version)
    count = holds = repeated = updates = segments = 0
    body_error = lid_error = 0.
    gaps = []
    reads = []
    targets = []
    body_index = 9 if new else 4
    for key, sample in data.items():
        people = b.cards[sample['name']]['people']
        for seq, span in enumerate(sample['blinks'],1):
            who = span['actor']
            frames = span['frames']
            assert fit_period(frames, sample['period'], body_index)
            assert frames[0][5]==frames[-1][5]==0. and max(f[5] for f in frames)==1.
            segments += 1
            count += len(frames)
            for j,f in enumerate(frames):
                reads.append(f[7]/1000.)
                assert f[8][who]==f[5]
                for i, actor in enumerate(people):
                    u = f[3] if new and actor.get('eyes') else f[body_index]
                    lid_error = max(lid_error, abs(reference(u,i,actor['phase'])-f[8][i]))
                x = body_at(f[body_index],people[who],who)[0]
                body_error = max(body_error, abs(f[6]-x))
                if not j:
                    continue
                prev = frames[j-1]
                assert f[1]==prev[1]+1 and f[2]==prev[2]+1
                gaps.append((f[0]-prev[0])/1000.)
                if f[body_index] == prev[body_index]:
                    holds += 1
                    repeated += int(0.<f[5]<1. and f[5]==prev[5])
                    updates += int(f[5]!=prev[5])
                else:
                    assert f[body_index] == f[3]
                if name=='natural03' and (key, f[1]) in [('ASU68',762),('MIS72',378)]:
                    targets.append(dict(tag=key,span=seq,draw=f[1],prior=prev[5],held=f[5],next=frames[j+1][5],
                                        expected_at_current_time=reference(f[3],who,people[who]['phase'])))
    assert lid_error<4e-8 and body_error<2e-7
    assert repeated==0 if new else updates==0
    return proof | dict(frames=count,accepted_segments=segments,non_tick_frames=holds,non_tick_eye_updates=updates,
                        holds_at_partial_closure=repeated,body_max_error=body_error,closure_max_error=lid_error,
                        median_interval_ms=statistics.median(gaps),median_read_ms=statistics.median(reads),targets=targets)


def fixed():
    import frames
    records, proof = get_samples('fixed05','05')
    authenticated = frames.candidates('r04','gallery')[1]
    result = {}
    for tag, sample in records.items():
        key = sample['id']
        frames.verify_frame('gallery',key,sample)
        slot = frames.RECORDS['gallery'][key]['slot']
        rev, job, image, label, previous = authenticated[(key,)][0]
        assert image == key and label == tag
        assert sample['mode_off']=='original' and sample['mode_again']=='playing'
        assert sample['unbound'] and sample['motion_changes']
        assert all(sample[x]==previous[x] for x in
                   [*frames.STEPS,'source','owners','name','shader','solo','phases','geometry','pose_time'])
        result[slot] = dict(tag=tag,reference_job=job,reference_version=rev,identical_full_frames=len(frames.STEPS))
    assert result.keys()==b.PILOT
    return proof | dict(compared=result, mode_switch='original/playing', identical_full_frames=52)


def run(emit, local):
    report = dict(offline=offline(), candidate=verify_pck())
    for name,vid in [('live07b','07'),('natural01','01'),('natural02','02'),('natural03','03')]:
        report[name]=captured(name,vid)
    report['ticks03b']=tick_run('ticks03b','03')
    if not local:
        report['ticks05']=tick_run('ticks05','05')
        report['natural05']=captured('natural05','05')
        report['fixed05']=fixed()
    for name, proof in report.items():
        print(name, proof)
    if not local:
        out=b.HERE/'coverage/r05-时序核对.json'
        b.save(out,b.pack(report),emit)
        print(out.name,b.sha(b.pack(report)))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    flags=parser.add_mutually_exclusive_group()
    flags.add_argument('--emit',action='store_true')
    flags.add_argument('--local',action='store_true')
    run(**vars(parser.parse_args()))
