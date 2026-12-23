"""Identify main-thread costs for actual reads and actor changes in an isolated run.
Record nested synchronous work only. Omit coroutines spanning draws and count gaps.
"""
from meter import patch_script,run_case,spans,save_json,load,edit,QA
from profile_motion import read_old,summary
from collections import Counter
import sys

def play(tag):
    t=read_old('after01')
    t=edit(t,'\tRenderingServer.frame_post_draw.connect(trace)','''	var monitor=load("res://fast/qa_span.gd")
	monitor.arm()
	RenderingServer.frame_post_draw.connect(trace)''')
    t=edit(t,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()','''	monitor.flush(folder.path_join("story.spans"))
	data.persist=load("res://formal/progress_domain.gd").saves.duplicate()
	data.cache=load("res://motion/asset_io.gd").stats()''')
    t=patch_script(t,tag)
    r=run_case(tag,'bench',t.encode(),370)
    assert r['all_ages'] and r['ok'] and r['visits']['ot']['restored']
    save_json(QA/'windows'/tag/'summary.json',summary(r))

def details(items,start,end):
    costs=Counter()
    totals=Counter()
    stack=[]
    points=[]
    covered=0
    for t,u,path,fn,n in items:
        if t>=end:break
        if t<start or t+u>end:continue
        while stack and stack[-1][0]<=t:stack.pop()
        name=path+':'+fn
        costs[name]+=u
        totals[name]+=u
        if stack and stack[-1][0]>=t+u:costs[stack[-1][1]]-=u
        if not stack:covered+=u
        points.append((t-start,u,name,len(stack)))
        stack.append((t+u,name))
    return dict(covered=covered,own=costs.most_common(),inclusive=totals.most_common(),points=points)

def report(tag,visit='ot',n=8,top=4):
    root=QA/'windows'/tag/'bench'
    q=load(root/'result.json')
    items=spans(tag,root/'story.spans')
    res=[]
    for f,end,dt,step,changes,moved in sorted(q['visits'][visit]['draws'],key=lambda x:-x[2]):
        if dt<20000:break
        d=details(items,end-dt,end)
        res.append(dict(frame=f,us=dt,step=step,moved=moved,**d))
        if len(res)<=n:
            print(f,step[:20], '*' if moved else '.',round(dt/1000,1),round(d['covered']/1000,1),
                  ' '.join('%s=%.1f'%(k.split('/')[-1],u/1000) for k,u in d['own'][:top]))
    save_json(root/(visit+'-analysis.json'),res)
    return res
if __name__=='__main__':
    label=sys.argv[1]
    if not (QA/'windows'/label).exists():play(label)
    report(label,*sys.argv[2:3],*map(int,sys.argv[3:]))
