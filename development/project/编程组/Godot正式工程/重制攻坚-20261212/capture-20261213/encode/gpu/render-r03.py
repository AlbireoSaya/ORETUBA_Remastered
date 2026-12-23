"""Isolated J1 AMF candidate. Preserve r02 checks. Never combine unlike QP regimes."""
from pathlib import Path
import hashlib
import runpy
import sys
import json
import re

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
BASE = HERE.with_name("render-r02.py")
if not BASE.is_file():
    BASE = HERE.parents[5] / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212/capture-20261213/encode/gpu/render-r02.py"
FROZEN = "1ce8cc79d804ffcfd1693f6ac53fc91bc3c6fb859dc0f45c058bb77af9c66df7"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


if sha(BASE) != FROZEN:
    raise RuntimeError("The reviewed r02 AMF entry has changed")
old = runpy.run_path(str(BASE))
once = old["once"]
source = old["single_pass"]
SELF = sha(HERE)


def previous_overshoot(job, folder, data, encoding):
    # Only the exact sealed segment, input, configuration and prior failed
    # receipt can justify skipping the known over-budget qmax pass.
    prev = folder.parent / "previous-failure.json"
    if not prev.is_file() or prev.resolve() != prev or prev.parent.parent != job:
        return None
    if folder.name != data["segment"]["id"]:
        return None
    prior = read(prev)
    if (prior.get("ok") is not False or prior.get("script_sha256") != FROZEN or
            prior.get("master_sha256") != data["capture_sha256"] or
            prior.get("capture_path") != data["master"] or
            prior.get("production_sha256") != sha(job/"production.json")):
        return None
    failed = [f for f in prior["failures"] if f["id"] == folder.name]
    if len(failed) != 1 or not re.fullmatch("encode-[a-f0-9]{12}/"+re.escape(folder.name),failed[0]["work"]):
        return None
    work = job/failed[0]["work"]
    spec,report=work/"input.json",work/"bitrate-review.json"
    if not all(p.is_file() and p.resolve()==p for p in (spec,report)) or read(spec) != data:
        return None
    history=read(report)
    samples=history["samples"]
    if (history.get("target") != encoding or history.get("tolerance") != .05 or len(samples) != 3 or
            samples[0][0] != encoding or samples[0][1] <= encoding*1.05 or
            any(abs(measured-encoding)<=encoding*.05 for _,measured in samples) or
            failed[0]["error"] != f"Actual video rate {samples[-1][1]} is outside the {encoding} bps delivery tolerance"):
        return None
    return dict(previous_sha256=sha(prev),input_sha256=sha(spec),review_sha256=sha(report),
                actual_bps=samples[0][1],prior_script_sha256=FROZEN,prior_work=failed[0]["work"])


def bind(data):
    code=source(data).decode("utf-8")
    code=once(code,'    samples=[]',
              '''    prior_overshoot=previous_overshoot(JOB,out,data,encoding)
    samples=[]
    modes=[]''')
    code=once(code,'qlimit=["-qmax","24"] if attempt==1 else []',
              '''qlimit=["-qmax","24"] if attempt==1 and not prior_overshoot else []
        modes.append(24 if qlimit else None)''')
    code=once(code,'corrected=next_rate(samples,encoding)',
              '''active=[pair for pair,mode in zip(samples,modes) if mode is None]
        corrected=next_rate(active,encoding) if active else encoding''')
    code=once(code,'corrected in {item[0] for item in samples}', 'corrected in {item[0] for item in active}')
    code=once(code,'"video_rate_measurements":samples',
              '"video_rate_measurements":samples,"amf_qmax_by_attempt":modes,"previous_qmax_overshoot":prior_overshoot')
    return code.encode("utf-8")


def setup():
    namespace=old["setup"].__globals__
    namespace.update(HERE=HERE,SELF=SELF,single_pass=bind)
    core=old["setup"]()
    engine=core.engine
    def adapter(job):
        if sha(BASE)!=FROZEN:
            raise RuntimeError("AMF baseline changed")
        lib=engine(job)
        lib.previous_overshoot=previous_overshoot
        return lib
    core.engine=adapter
    return core


if __name__=="__main__":
    setup().main()
