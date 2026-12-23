"""Offline summary of verified evidence. Prints Markdown without copying profile data."""
import json
import statistics as st
import sys
from compare import read
from run import OUT,require,digest
from receipt import build

def show(v):
    if isinstance(v,float):
        return f'{v:.2f}'
    return "—" if v is None else str(v)

def row(*values):
    return "| "+" | ".join(map(show,values))+" |"

def summary(labels):
    groups={
        "进程与窗口":["轮次","包摘要","逻辑处理器数","窗口首见","菜单首绘","就绪","第一句","峰值工作集 MiB","峰值专用 MiB","回调占比 %"],
        "输入与对白":["轮次","有效推进","首帧 p50","新句 p50","新句 p95","新句 p99","新句最大","舞台键变化次数","换图首帧 p50","有声次数","未换句次数"],
        "留置与活动":["轮次","阶段","间隔数","帧率","p50","p95","p99","最大","超过 33⅓ ms","相邻差 p95","活动峰值"],
        "存读档和跳转":["轮次","方法","n","同步中位","同步最大","确认后绘制 p50","按键至完成 p50"],
        "过场与首跨":["轮次","开始到正文","继续到正文","回标题确认至复原","首跨绘制间总间距","首跨最长间隔","95 行 p95","95 行最大"],
        "引擎与环境":["轮次","主机 CPU %","游戏占整机 %","菜单尺寸","逻辑画布","正文同步","正文上限","时钟偏差","丢焦点数/采样数","全程最长帧"],
    }
    tables={k:[row(*v),row(*(['---']*len(v)))] for k,v in groups.items()}
    def append(i,*values):
        header=list(groups)[i]
        require(len(groups[header])==len(values),"Column mismatch")
        tables[header].append(row(*values))
    for label in labels:
        s,j,x=read(label)
        h=s["headline"]
        append(0,label,j["sha256"][:10],len(s["affinity"][0]["effective"]),h["window_ms"],h.get("menu_ms"),h.get("ready_ms"),
               h.get("line_ms"),h["max_rss_mib"],h["max_private_mib"],s.get("observer_frame_share_pct"))
        if not x:
            continue
        cfg=s["config"]["menu"]
        body=s["config"].get("body",{})
        env=s.get("host_cpu",{})
        fs=s["focus_samples"]
        append(5,label,env.get("all_pct"),env.get("game_pct"),cfg["window"],cfg["viewport"],body.get("vsync"),body.get("fps_cap"),
               s["clock_drift_ms"],f'{fs["unfocused"]}/{fs["n"]}',s["longest_gaps"][0][0])
        if j["case"]=="cap":
            from cadence_audit import inspect
            for key,v in inspect(label).items():
                a=v["post"]
                append(2,label,key,a["n"],a["fps"],a["p50"],a["p95"],a["p99"],a["max"],a["over_30hz"],a["abs_diff"]["p95"],None)
            continue
        c=s["input_ms"]
        e=c["advance_draw"]
        if e["n"]:
            append(1,label,e["n"],c["advance_post"]["p50"],e["p50"],e["p95"],e["p99"],e["max"],
                   c["new_stage_to_line"]["n"],c["new_stage_first_post"].get("p50"),c["playing_voice_draw"]["n"],c["same_post"]["n"])
        for phase in ("title","pair","pair_voice","event","intro","noise","manual","auto","skip"):
            a=s["frame_ms"].get(phase)
            if not a:
                continue
            act=s["motion_samples"].get(phase,{}).get("active",{})
            useful="、".join(k+" "+str(v) for k,v in act.items() if v and k!="resources")
            append(2,label,phase,a["n"],a["fps"],a["p50"],a["p95"],a["p99"],a["max"],a["over_30hz"],
                   a["abs_diff"].get("p95"),useful or ("0" if act else None))
        for op,d in s["operations_ms"].items():
            direct=[r["direct_us"]/1000 for r in x["runs"] if r["op"]==op]
            append(3,label,op,len(direct),st.median(direct),max(direct),d.get("post_us",{}).get("p50"),d.get("total_us",{}).get("p50"))
        a=s["elapsed_ms"]
        seq=(s.get("crossing") or [{}])[0]
        c95=s.get("cadence95") or {}
        if a:
            append(4,label,a.get("start_input→first_line"),a.get("continue_input→first_line"),a.get("return_confirm→returned"),
                   seq.get("draw_to_draw_ms"),seq.get("gaps_ms",{}).get("max"),c95.get("p95"),c95.get("max"))
    text=["# 正式游戏隔离测量明细","","以下时间均为毫秒。每一行保留原轮次。参数及完整签名见同版证据表和各轮 launch.json，只有同操作、同观测版本和对应控制量的轮次可直接比较。","",
          "首帧指推进输入后的第一个 frame_post_draw。新句指正文显示新对白的第一帧。换图按舞台资源变化，已有演出等待保留。小于 100 项的 p99 常为最大值，避免外推。留置只看连续同阶段绘制，最长帧另含阶段边界。活动值来自每秒一次的模块查询，负值表示模块未提供计数。","",
          "主机和游戏 CPU 按整机逻辑处理器总时间归一化。早期轮次没有主机统计，丢焦点 0/0 仅代表没有逐秒采样。回调占比只包含引擎内绘制回调自耗。Windows 私桌使用 Dummy，不表示物理屏幕和声音。"]
    for k,lines in tables.items():
        if len(lines)>2:
            text.extend(["","## "+k,"",*lines])
    return "\n".join(text)+"\n"

if __name__=="__main__":
    name=sys.argv[1]
    require(name.isalnum() and name.isascii(),"Simple version expected")
    path=OUT/("evidence-"+name+".json")
    ledger=json.loads(path.read_bytes())
    names=list(ledger["runs"])
    require(ledger==build(names,list(ledger["excluded"])),"Changed evidence")
    sys.stdout.write(summary(names))
    if ledger["excluded"]:
        print("\n## 异常轮次\n\n以下原始回执单独保留，均未进入成功分布。\n")
        print(row("轮次","所在阶段","守卫超时","错误数","探针原因","有效回调数"))
        print(row(*(["---"]*6)))
        for k,s in ledger["excluded"].items():
            print(row(k,s["phase"],"是" if s["timed_out"] else "否",s["errors"],s["reason"] or "见日志",s["frames"]))
