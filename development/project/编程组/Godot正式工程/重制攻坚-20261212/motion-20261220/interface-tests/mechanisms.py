"""Offline checks for the three independent logins. Only numerical pixel summaries persist."""
import re
from copy import deepcopy

PAIRS={"display":"boot","choices":"display","ai07_help":"ai07_open","ai07_after":"ai07_help",
       "all_progress":"choices","own_progress":"all_progress","native_view":"native_title","win1080_view":"win1080_title",
       "raw_static":"raw_active","raw_return":"raw_static","view_final":"fullscreen","products_final":"view_final"}
for width in (1080,960,800):
    PAIRS[f"win{width}_choices"]=f"win{width}_settings"
    PAIRS[f"win{width}_title"]=f"win{width}_choices"
NEED={
    "gallery-help":{"ai07_open","ai07_help","ai07_after"},
    "misaki-old":{"all_progress","own_progress","product_list"},
    "misaki-denied":{"native_title","native_view","native_settings","win1080_view","raw_active","raw_static",
        "raw_return","fullscreen","view_final","products_final",
        *(f"win{w}_{page}" for w in (1080,960,800) for page in ("settings","choices","title"))}}


def pixels(report):
    rows=report.get("pixels",{})
    if not (NEED[report["case"]]|{"boot","display","choices"})<=rows.keys() or report["screens"]:
        return False
    for label,item in rows.items():
        ref=PAIRS.get(label,"")
        if (item["reference"]!=ref or item["green_span"]<8 or item["grid"]!=[64,48] or
                not re.fullmatch("[0-9a-f]{64}",item["sha256"]) or
                not 0<item["frame"]<=report["frames"] or item["ms"]>report["elapsed_ms"]):
            return False
        if ref and (not 0<item["changed"]<=3072 or item["l1"]<13*item["changed"] or
                item["sha256"]==rows[ref]["sha256"] or item["frame"]<=rows[ref]["frame"] or
                item["size"]!=rows[ref]["size"]):
            return False
        if label.startswith("win"):
            w=int(label[3:].split("_")[0])
            if item["size"]!=[w,3*w//4]:return False
    if report["case"]=="misaki-denied":
        for k,v in {"raw_active":"hiy09","raw_static":"","raw_return":"mis74a","fullscreen":"asu21"}.items():
            if rows[k]["title"]!=v:return False
    return True


def mutation_test(report):
    if not pixels(report):raise RuntimeError("missing or invalid in-memory measurements")
    for field,value in (("changed",0),("l1",0),("frame",0),("sha256",report["pixels"]["boot"]["sha256"])):
        duplicate={"pixels":deepcopy(report["pixels"]),**{k:report[k] for k in
                    ("case","frames","elapsed_ms","screens")}}
        duplicate["pixels"]["display"][field]=value
        if pixels(duplicate):raise RuntimeError("undetected measurement change: "+field)


def exit_pass(r,launch):
    if r.get("exit_host")!={"class":"ColorRect","script":"res://formal/ui/h12_confirm.gd",
            "sha256":"73aa8a90f10cea7d4823acb04e92718fc8f853222fd4073b160296d39b11f9c1","same_window":True}:
        return False
    if r.get("exit_counts")!=[2,0] or r["screens"] or r["leaks"] or r["exit_trace"][-1][2]!="finished":
        return False
    labels=[e[2] for e in r["exit_trace"]]
    events=r["events"]
    if not any(e[1:3]==["key",4194305] and e[-1]=="quit_key" for e in events):return False
    if not any(e[1]=="control" and e[2].endswith("/Confirm/Card/Cancel") and e[-1]=="quit_click" for e in events):return False
    for i,kind in enumerate(("key","click"),1):
        a="quit_"+kind
        lo,mid,hi=(labels.index(t) for t in (a+"_input","canceled_"+str(i),a+"_sent"))
        if not lo<mid<hi:return False
        for tag in (a,a+"_back"):
            row=r["pixels"][tag]
            if not (row["changed"]>0 and row["l1"]>=row["changed"]*13 and
                    row["size"]==[1920,1080] and row["sha256"]!=r["pixels"][row["reference"]]["sha256"]):return False
    if launch["revision"]=="base":
        return (r["case"]=="baseline" and not r["title_changes"] and len(r["pixels"])==6)
    return (launch["revision"]=="combined07" and r["case"]=="misaki-denied" and len(r["pixels"])==8 and
            r["domain_observed"]["busy_signals"]==2 and r["domain_observed"]["busy_frames"]>0 and
            r["flow_reference"][:2]==["OT","s01_01a.sob"] and
            all(r["checks"].get(k) for k in ("quit_key_clock","quit_click_clock","revoked","revoked_covered",
                    "flow_reopen","stopped_delayed_flow","stopped_before_revoke","ui_denied_after")) and
            r["labels"][-1]["ids"]==["auto"])
