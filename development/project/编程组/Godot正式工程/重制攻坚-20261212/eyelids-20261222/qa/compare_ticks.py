"""Replay frame clocks independently of any pixel change. Input is a real, isolated runtime log."""
from pathlib import Path
import sys, json, statistics, csv, io, re, math
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from timeline import read,sha,record,smooth,T
def clock(case):
    assert re.fullmatch('ticks[0-9]{2}[a-z]?',case)
    path=T/case
    out=path/'lids'
    meta=read(path/'run.json');receipt=read(path/'complete.json')
    assert meta['kind']=='timing-only' and sha(path/'run.json')==receipt['run'] and receipt['exit']==0
    assert sha(path/'probe.gd')==meta['probe'] and sha(Q/(case+'.json'))==meta['witness']
    assert not list(out.glob('*.png')) and not any(word in (path/'probe.gd').read_bytes() for word in [b'get_image(',b'get_texture(',b'save_png(',b'apply_frame(',b'set_process('])
    for rel,pin in receipt['receipt'].items():assert sha(out/rel)==pin
    z=read(out/'result.json')
    seat=read(out/'seat.json')
    assert z['ok'] and all(z['checks'].values()) and z['all_ages'] and z['profile']=='cleared' and not z['errors']
    assert seat['terminal']['desktop_mode']=='private' and seat['terminal']['cleanup_ok'] and not seat['faults']
    assert z['pin']==meta['pack'] and set(z['samples'])=={'MIS72','ASU68'}
    assert sha(T/'natural03/lids/result.json')=='fc54d3d8a1227db406990a093ee2de5abacc12ebc417b0a18e9a72686196e4eb'
    ref=read(T/'natural03/lids/result.json')['samples']
    improved=case[5:7]!='03'
    data={'case':case,'pck':z['pin'],'receipt':sha(path/'complete.json'),'comparison':sha(T/'natural03/lids/result.json'),'samples':{}}
    buf=io.StringIO(newline='')
    writer=csv.writer(buf,delimiter='\t',lineterminator='\n')
    writer.writerow('tag draw process ticks_us gap_ms elapsed_s clock_s body_applied_s actor closure closure_step_pp body_tick observer_us'.split())
    for tag,s in z['samples'].items():
        other=ref[tag]
        assert all(s[k]==other[k] for k in ('id','name','source','group','shader','owners','period'))
        frames=s['frames'];period=s['period']; assert abs(period-1/24)<1e-10 and s['scale']==1.0
        no_tick=0;changed=0;unchanged=0
        for ix,y in enumerate(frames):
            gap=tick=''
            if ix:
                x=frames[ix-1]
                assert x[1]+1==y[1] and x[2]+1==y[2] and x[0]<y[0]
                gap=(y[0]-x[0])/1e3
                dt=y[3]-x[3]
                assert 0<dt<=.10000001
                tick=x[5]+dt>=period
                assert abs((x[5]+dt)%period-y[5])<1e-7
                assert abs((y[3] if tick else x[4])-y[4])<1e-7
                if not tick:
                    no_tick+=1
                    if x[6]!=y[6]:changed+=1
                    else:unchanged+=1
                    if improved:
                        assert x[8]==y[8] and all(u[:3]==v[:3] for u,v in zip(x[9],y[9]))
            for i,a in enumerate(s['actors']):
                assert i==a['index']
                t=y[3] if improved else y[4]
                age=(t-a['start'])%(2*a['interval'])
                lid=lambda u:smooth(0,.126,u)*(1.-smooth(.182,.420,u))
                expected=max(lid(age),lid(age-a['interval']+.42))
                assert abs(y[6][i]-expected)<.0001,(tag,y[1],i,t,y[6][i],expected)
                if improved:assert y[6][i]==y[9][i][3]
                writer.writerow([tag,y[1],y[2],y[0],gap,y[5],y[3],y[4],i,y[6][i],'' if not ix else (y[6][i]-x[6][i])*100,tick,y[7]])
        summary=dict(frames=len(frames),period=period,max_fps=s['max_fps'],median_frame_ms=statistics.median((v[0]-u[0])/1e3 for u,v in zip(frames,frames[1:])),
                     median_observer_us=statistics.median(x[7] for x in frames),body_held=no_tick,eyes_updated_without_body=changed,unchanged=unchanged,matched=[])
        for num,seq in enumerate(other['blinks'],1):
            who=seq['actor'];at=seq['at'];interval=s['actors'][who]['interval']
            assert abs(at-(s['actors'][who]['start']+interval*seq['cycle']-(.42 if seq['cycle']%2 else 0)))<.00001
            q=[r for r in frames if at-.165<=r[3]<=at+.610]
            assert q[0][6][who]==q[-1][6][who]==0 and len(q)>5
            def peak(rows,closure):
                pairs=list(zip(rows,rows[1:]))
                u,v=max(pairs,key=lambda pair:abs(closure(pair[1])-closure(pair[0])))
                return dict(frames=len(rows),draw=[u[1],v[1]],closure=[closure(u),closure(v)],step_pp=abs(closure(v)-closure(u))*100,
                            elapsed_ms=(v[0]-u[0])/1e3,body_step_ms=(v[4]-u[4])*1000,peak=max(closure(w)for w in rows))
            summary['matched'].append(dict(blink=num,actor=who,cycle=seq['cycle'],readback03=peak(seq['frames'],lambda w:w[5]),memory=peak(q,lambda w:w[6][who])))
        print(tag,summary['frames'],'median_ms',summary['median_frame_ms'],'held',no_tick,'eyelid updates',changed,'steps_pp',[round(s['memory']['step_pp'],2)for s in summary['matched']])
        data['samples'][tag]=summary
    record(path/'clocks.tsv',buf.getvalue().encode('utf-8-sig'))
    data['table']=sha(path/'clocks.tsv')
    record(path/'clocks.json',(json.dumps(data,ensure_ascii=False,indent=1)+'\n').encode())
    print(case,sha(path/'clocks.json'))
if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):raise SystemExit('Run python -B -I -X utf8')
    for case in sys.argv[1:]:clock(case)

