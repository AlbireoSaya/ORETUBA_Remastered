
"""Measure visible coverage and comparable body edges without writing any of the source images."""
from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack, closing
from hashlib import sha256
import heapq
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE=Path(__file__).resolve().parent
INDEX=HERE.parents[2]/"编程组/统一素材索引"
sys.path.insert(0,str(INDEX))
from asset_index import DEFAULT_DB, read_db
from build_portrait_expressions import (OriginalReader, check_original, load_recipes, original_db_asset,
                                        read_assignment, DEFAULT_OUTPUT)

RESULT=HERE/"候选画幅与清晰度.jsonl"
EXACT={"exact_face_crop_smaller","exact_face_crop_no_storage_benefit","exact_canvas_transform"}
PINS={
    "pose-pair-evidence.jsonl":"a5560d2b419ca31c5a57a5675a2d1a59bf0c1af90fd888549ee59963c4b3e523",
    "face-extent-refinements.jsonl":"1e1f4e5337fb5acd38935908a775999aa37b60476b07ecd81023facebff1b50b",
    "geometry-only-pose-neighbours.jsonl":"bcb85816d8c46fcd1238e88c03f05e6dfcc9930020c75ed0364ba3e8e37151e7",
}

def inputs(path):
    for k,h in PINS.items():
        assert sha256((path/k).read_bytes()).hexdigest()==h, (path,k)

def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from map(json.loads,stream)

def inverse(g):
    z,x,y=g
    return 1/z,-x/z,-y/z

def compose(a,b):
    """Return b(a(source)) in a shared, tangible pixel coordinate grid."""
    return b[0]*a[0], b[0]*a[1]+b[1], b[0]*a[2]+b[2]

def bounds_to(rect,g):
    z,x,y=g
    l,t,r,b=rect
    return l*z+x,t*z+y,r*z+x,b*z+y

def collect_graph(source):
    graph=defaultdict(dict)
    def add(a,b,g,q,proof):
        prior=graph[a].get(b)
        if prior is None or q<prior[1]:
            graph[a][b]=(g,q,proof)
            graph[b][a]=(inverse(g),q,proof)
    refinements={(r["a"],r["b"]):r for r in rows(source/"face-extent-refinements.jsonl")}
    for trial in rows(source/"pose-pair-evidence.jsonl"):
        a,b=trial["a"],trial["b"]
        supplement=refinements.get((a,b),{})
        for name,x,y in (("a_to_b",a,b),("b_to_a",b,a)):
            evidence=supplement.get(name,trial[name])
            if evidence["status"] in EXACT or evidence.get("original_body_is_exact_outside_head"):
                shift=evidence["integer_shift_target"]
                add(x,y,(1,*shift),1,{"kind":"verified_original_integer_body_grid","pair":[x,y]})
    for relation in rows(source/"geometry-only-pose-neighbours.jsonl"):
        m=relation["same_pose_same_outfit"]
        a,b=m["direction"]
        add(a,b,(m["scale"],*m["translation"]),8,{"kind":"measured_pose_registration","pair":[a,b]})
    return graph

def frame_tree(graph,indices):
    first=min(indices)
    allowed=set(indices)
    paths={first:((1,0,0),[])}
    wave=[(0,first,(1,0,0),[])]
    distances={first:0}
    visited=set()
    while wave:
        cost,current,root_to_here,steps=heapq.heappop(wave)
        if current in visited:
            continue
        visited.add(current)
        paths[current]=(inverse(root_to_here),steps)
        for target,(direct,rank,proof) in graph[current].items():
            if target in allowed and cost+rank<distances.get(target,10**9):
                distances[target]=cost+rank
                heapq.heappush(wave,(cost+rank,target,compose(root_to_here,direct),steps+[proof]))
    return first,paths

def align_band(im,g,window,size):
    z,x,y=g
    l,t,r,b=window
    inv=((r-l)/(z*size[0]),0,(l-x)/z,0,(b-t)/(z*size[1]),(t-y)/z)
    reshaped=im.transform(size,Image.Transform.AFFINE,inv,Image.Resampling.BICUBIC)
    alpha=np.asarray(reshaped.getchannel("A"),dtype=np.uint8)
    gray=reshaped.convert("L")
    signals=[np.asarray(im,dtype=np.int16) for im in (gray,gray.filter(ImageFilter.GaussianBlur(.7)))]
    def gradients(a):
        return np.hypot(a[2:-2,3:-1]-a[2:-2,1:-3],a[3:-1,2:-2]-a[1:-3,2:-2])
    return alpha,gradients(signals[0]),gradients(signals[1])

def body_detail(bands):
    a,hard,soft=bands
    valid=(a[2:-2,2:-2]>=247)&(a[2:-2,3:-1]>=247)&(a[2:-2,1:-3]>=247)&(
           a[1:-3,2:-2]>=247)&(a[3:-1,2:-2]>=247)
    valid[:round(.48*a.shape[0])]=False
    return valid

def family_metrics(group,indices,graph,reader,product):
    base,tree=frame_tree(graph,indices)
    index_to_image={}
    # Hold one family at a time. The small shared analysis grid below
    # is used only for measurement.
    for i in indices:
        image,why=reader.get(i)
        channel=image.getchannel("A")
        box=channel.point(lambda value:255 if value>7 else 0).getbbox()
        if box is None:
            raise ValueError(f"原画布没有可见内容 {i}")
        index_to_image[i]=(image,why,box)
    if len(tree)!=len(indices):
        raise ValueError(f"分族没有完整可回查的配准或原位证据 {group}: {sorted(set(indices)-tree.keys())}")
    common=[]
    for i,(g,_) in tree.items():
        common.append(bounds_to(index_to_image[i][2],g))
    physical=(min(x[0] for x in common),min(x[1] for x in common),max(x[2] for x in common),max(x[3] for x in common))
    px=physical[2]-physical[0]
    py=physical[3]-physical[1]
    # The same displayed sampling density for every participant; this is an
    # analytical camera frame and never a whitelist for replacement.
    scale=min(1, min(index_to_image[i][2][3]-index_to_image[i][2][1] for i in indices)/py,420/max(px,py))
    fit=(max(8,round(px*scale)),max(8,round(py*scale)))
    projected={i:align_band(im,tree[i][0],physical,fit) for i,(im,_,_) in index_to_image.items()}
    union=np.maximum.reduce([band[0] for band in projected.values()])
    combined=float(union.sum())
    cores={i:body_detail(band) for i,band in projected.items()}
    eligible={}
    for i,(image,proof,box) in index_to_image.items():
        registered=tree[i][0]
        a,first,second=projected[i]
        overlap=[]
        for j,(a2,third,fourth) in projected.items():
            if i==j:
                continue
            common=cores[i]&cores[j]&(np.minimum(second,fourth)>=9)&(abs(second-fourth)<=14)
            if int(common.sum())>=130:
                numerator=float(first[common].mean()/max(1,second[common].mean()))
                denominator=float(third[common].mean()/max(1,fourth[common].mean()))
                overlap.append(numerator/max(.01,denominator))
        index={"index":i,"card":product[i]["card"],
               "size":list(image.size),"visible_bounds":list(box),
               "native_effective_alpha_pixels":round(float(np.asarray(image.getchannel("A"),dtype=np.float32).sum()/255),3),
               "coverage_on_common_registered_union":round(float(a.sum()/max(1.,combined)),7),
               "median_common_body_edge_ratio":round(float(np.median(overlap)),7) if overlap else None,
               "common_body_edge_comparisons":len(overlap),
               "source_readback":proof,
               "scale_and_offset_to_group":list(registered),"registration_path":tree[i][1]}
        eligible[i]=index
    transformed=sum(any(p["kind"]=="measured_pose_registration" for p in node["registration_path"]) for node in eligible.values())
    return {"pose_family":group,"grid_reference_index":base,"analysis_grid":fit,"geometric_paths_used_count":transformed,
            "candidate_count":len(indices),"candidates":list(eligible.values())}

def adjudicated_groups(official, research, review, graph):
    families={k:list(v["cards"]) for k,v in official["families"].items()}
    original_family={cid:gid for gid,cids in families.items() for cid in cids}
    if review is None:
        return [(g,[g],v,[]) for g,v in families.items()]
    cards=official["cards"]
    snapshot={r["card"]:r["source_members"] for r in rows(research/"source-members.jsonl")}
    source_master={}
    all_original={}
    for cid,r in cards.items():
        target=r["target"]
        for asset in snapshot[cid]:
            all_original[asset["source"],asset["key"]]=cid
            if (asset["rgba_sha256"],asset["original_canvas"])==(target["rgba_sha256"],target["size"]):
                source_master[asset["source"],asset["key"]]=cid
    def match(a):
        key=(a["source"],a["key"])
        if key not in source_master:
            raise ValueError(f"补审两端应是现行主图或整 RGBA 等价原版 {key}")
        return source_master[key]
    parent={gid:gid for gid in families}
    def find(g):
        while parent[g]!=g:
            g=parent[g]
        return g
    accepted=[]
    combined=[{"review_ledger":str(path),**proof} for path in review for proof in rows(path)]
    hard=[]
    for proof in combined:
        if proof["kind"]!="separate_pose":
            continue
        a,b=(all_original.get((proof[side]["source"],proof[side]["key"])) for side in ("left","right"))
        if a and b and original_family[a]!=original_family[b]:
            hard.append((original_family[a],original_family[b]))
    for proof in combined:
        if proof["kind"]!="merge_pose_groups":
            continue
        a,b=match(proof["left"]),match(proof["right"])
        x,y=cards[a]["index"],cards[b]["index"]
        if x==y:
            continue
        u,v=find(original_family[a]),find(original_family[b])
        if u==v:
            continue
        if any({find(x),find(y)}=={u,v} for x,y in hard):
            print(f"单列相冲姿势 {a} + {b}，保留原组和不同手势约束",flush=True)
            continue
        mapping=proof["left_to_right"]
        g=(float(mapping["scale"]),*(float(value) for value in mapping["translation"]))
        if len(g)!=3 or g[0]<=0:
            raise ValueError(f"补审的实际配准不完整 {proof}")
        row={"kind":"independent_pose_registration","pair":[x,y],"evidence":proof["evidence"]}
        graph[x][y]=(g,7,row)
        graph[y][x]=(inverse(g),7,row)
        parent[max(u,v)]=min(u,v)
        accepted.append({"left_card":a,"right_card":b,**proof})
    by=defaultdict(list)
    for gid in families:
        by[find(gid)].append(gid)
    proofs=defaultdict(list)
    for record in accepted:
        proofs[find(original_family[record["left_card"]])].append(record)
    return [(gid,merging,[c for h in merging for c in families[h]],proofs[gid]) for gid,merging in by.items()]


def perform(research,native,pose_review=None):
    inputs(research)
    frozen=load_recipes()
    official=read_assignment(DEFAULT_OUTPUT/"portrait-expressions.js","PortraitExpressions")
    product={r["index"]:r for r in official["cards"].values()}
    exclude={i for i,r in product.items() if (r["character_code"]=="cit" and r["target"]["size"]==[541,42])
             or r["card"]=="original-art:cin_blk2"}
    assert len(exclude)==30,(len(exclude),[product[i]["target"]["key"] for i in exclude])
    assert len(product)==1410
    graph=collect_graph(research)
    groups=adjudicated_groups(official,research,pose_review,graph)
    known=({r["pose_family"]:r for r in rows(RESULT) if len(r.get("published_pose_families",[None]))==1}
           if pose_review and RESULT.is_file() else {})
    output=[]
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(DEFAULT_DB)))
        assets={}
        for r in frozen["cards"]:
            i=r["index"]
            if i in exclude:
                continue
            key=r["master"]["source"],r["master"]["key"]
            asset=original_db_asset(db,key)
            check_original(asset,r)
            assets[i]=asset
        reader=OriginalReader(stack,assets,native)
        for n,(name,joined,cards,proofs) in enumerate(groups,1):
            indices=[official["cards"][k]["index"] for k in cards]
            active=[i for i in indices if i not in exclude]
            if not active:
                continue
            existing=known.get(name)
            if len(joined)==1 and existing and {v["index"] for v in existing["candidates"]}==set(active):
                r=existing
            else:
                r=family_metrics(name,active,graph,reader,product)
            r["published_pose_families"]=joined
            if proofs:
                r["independent_cross_family_evidence"]=proofs
            output.append(r)
            if n%40==0:
                print(f"{n} / {len(groups)} 个组检索完毕",flush=True)
    with RESULT.open("w",encoding="utf8",newline="\n") as stream:
        for row in output:
            stream.write(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")
    total=sum(r["candidate_count"] for r in output)
    assert total==1380,(len(output),total)
    print(len(output),"组，",total,"主图候选已回读，图像材料保持只读")
    print(sha256(RESULT.read_bytes()).hexdigest())

if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("research",type=Path)
    parser.add_argument("--np-native",type=Path)
    parser.add_argument("--pose-review",type=Path,action="append")
    a=parser.parse_args()
    perform(a.research,a.np_native,a.pose_review)

