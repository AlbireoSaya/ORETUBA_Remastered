"""Episode 02-04 first encodes. Reuse r05 storage and the unchanged r04 GPU checks."""
from pathlib import Path
from types import FunctionType
import hashlib, json, re, sys
sys.dont_write_bytecode=True

BASE=Path(__file__).resolve().with_name("render-r05.py")
BASE_PIN="e69aaf69dc4af694a476bd343add249071bda27e9761b02fabf7d8c498c043d3"
# Execute one verified copy in this module's namespace so HERE, SELF and every
# receipt/owner bind r06. Do not alter r05 on disk or any other module instance.
def _load():
    data=BASE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=BASE_PIN:raise ValueError("changed r05")
    code,marker,cli=data.decode().partition('if __name__=="__main__":')
    if not marker:raise ValueError("r05 CLI missing")
    exec(compile(code,str(BASE),"exec"),globals())
    return marker+cli
_cli=_load()
_native=admission
WORKER="603653c48175f31ce21be0c22716d6d50cb0db4bd1360d949137a3ae4d48e105"
REPAIR="af072c24ff88af9743b071558a290728989c606fdadbc3b6e309f0fcd22fca12"
ORIGINAL={
    "repair-common-024":"80c991d36c0f72e5bbdd9522f4f520acfe090dac38d13d8277700611faef57c8",
    "repair-common-026":"151415b81343df777a6cf767d3103675236f064bc535c2e4978b87d9c19058e9",
}
# The cleared route templates precede the real checkpoint and first observed step.
TEMPLATES={
    "common-038": "fc040b7140bc7441512fe814d310d3d0d8d0e0df39228700ad6afb9463142acd",
    "common-039": "96b400d184ab1880a86f0bbced7c44cf8b00f9d84ba56a40184852ad626c5755",
    "common-040": "86b2761cf8b980d3af8a28cf37e87cca03044adffa41360811be74da2b8fc3f4",
    "common-041": "e3fbb5f7a7be05fa7d1f210d9857ab913cd086199df4b978c70600251a5e8dc1",
    "common-042": "06dbb4901d5de293b3a1b741c9f141dc2d6c28ed448beea782cbb91931ed74bf",
    "common-043": "c7518039179ec76ba9c9593745c0b9d8991fd7a58d8959cec2b73f36b9ab7605",
    "common-044": "d30d13ad3c498675547373f545cc84283567d2cd8d6167f54cbe576710fa0100",
    "common-045": "548885b7578adf3c5f1f4217eff5e7ac47801396e99408ffc6afa3249ce80eed",
    "common-046": "38460bee298911a3088f963e97989abac8fd3c4b04e5cfbd421ab786afe75c27",
    "common-052": "e85d9c32156d7a38a8da48de656be617ffecd35a41e2cd5ab942521d7da54a65",
    "common-053": "111c407a3410211e823ee32b70a1170daae4dd1949becf9742f4fb72c15df4ae",
    "common-054": "16e553996c03540c1d621a56f4765ab9c257e5469e4e26407b43c97582f172a0",
    "common-055": "b3d08b4e2468e2846c2810eb03c164ed226b082434225113aef18623b2042bef",
    "common-056": "bccf23d1f720a6b8fb92bfe9fa85799ace880d09782036c52880726cc87c133c",
    "common-057": "556ad49e9af358515416d1baf2090e415ee559e18ed0feb5bc1852a2f687f06d",
    "common-058": "7844c0ef051d70a59a0dd588d8bd82cbf1771d9b10f3f84e11646bb67778581c",
    "common-059": "30ea8d3106092fcec3b7b77c00f46e5cd466152be74ec54d47ca9383652dfe98"
}
ALLOWED={
    "common-017":("6c8b2bf78a1482eab0d950bc268e32ae85a20279c210fe01333ee6ba7d2c2552","ee5df798a0b13b582415c4e81f042fea8c3478b245af851a189b8e1144727736"),
    "common-036":("ebbd2120517e67f0f5ae067fda115520a6752f6ec5fd73e3768b16cf53dfd037","67213d56a87adbae1e5203c21b8df3468dc9fbab1164a1e7772e40c4af21de18"),
    "common-037":("528150abee15dfc8285603a128024af330b7574df8e0af41aabcd2345af57159","6c2ac4ea5c22c18ea991d7bb349d266e8bf24e1558011c781e55de25dd4f88b7"),
    "repair-common-024":("2d097c178733ed498967be19d119de08afc19dc7c81221420002b40ee9c56b1a",None),
    "repair-common-026":("12abaa6f813b69ff7cad3308791c41025aba13b7eb13c72913ae2d9b16e8e878",None),
    **{key:(None,None) for key in TEMPLATES}
}

def template(key,job):
    """Check all route fields except the two values supplied by the real parent."""
    obj=dict(job,entry=dict(job["entry"]))
    seeds=obj["entry"].pop("seed_files")
    need(type(seeds) is list and seeds and all(isinstance(a,dict) and
         re.fullmatch("[0-9a-f]{64}",a["sha256"]) and Path(a["path"]).is_absolute() and
         a["relative"] and not Path(a["relative"]).is_absolute() and ".." not in Path(a["relative"]).parts
         for a in seeds),"missing checkpoint")
    if "expected_first_steps" in obj:
        steps=obj.pop("expected_first_steps")
        scene=":".join(obj["capture_start"])
        need(list(steps)==[scene] and isinstance(steps[scene],str) and steps[scene],"bad first step")
    raw=json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    need(hashlib.sha256(raw).hexdigest()==TEMPLATES[key],"different route assignment")

def admission(take):
    take=checked_take(take)
    key,_,suffix=take.name.rpartition("-")
    need(take.parent==JOBS/"production/takes" and re.fullmatch("[a-f0-9]{10}",suffix) and
         key in ALLOWED,"not an episode 02-04 first encode")
    repair=key in ORIGINAL
    state=read(JOBS/"production/state.json")
    row=state["r16_repairs" if repair else "jobs"][key]
    source,known=ALLOWED[key]
    if key in TEMPLATES:
        source=row["sha"]
    need(re.fullmatch("[0-9a-f]{64}",source) and not any(row.get(k) for k in
         ("seed_blocked","invalidated_by","error","failed_stage","review_error","release_error")),"blocked job")
    # Supply this exact plan to the original validator locally, never relax ALLOWED
    # for a second caller. r05 re-reads current state, plan, job, receipt and traces.
    validate=FunctionType(_native.__code__,dict(globals(),ALLOWED={key:(source,known)}))
    need(validate(take)==key,"wrong take")
    job=read(take/"assignment.json")
    receipt=read(take/"receipt.json")
    job_id=key.removeprefix("repair-")
    worker=REPAIR if repair else WORKER
    need(job["delivers"]==[job_id] and
         receipt["launcher_sha256"]==row["clock_worker"]==worker and
         receipt["capture_clock"]["id"]==("j1-frame60-visual-b03-r01" if repair else "j1-frame60-r01"),
         "wrong segment or recorder")
    if repair:
        need(row["original_sha256"]==ORIGINAL[key]==state["jobs"][job_id]["receipt_sha256"] and
             source==state["jobs"][job_id]["sha"],"wrong original recording")
    if key in TEMPLATES:template(key,job)
    return key

if __name__=="__main__":
    exec(compile(_cli,str(BASE),"exec"),globals())
