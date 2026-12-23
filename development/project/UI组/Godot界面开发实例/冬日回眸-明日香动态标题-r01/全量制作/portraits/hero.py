"""CUT-v1 measurements, plus the additional original poses and their actual face variants."""
from portrait_basis import *
import ast

ASU_POSES = (
    # source suffixes, label, hands [x,y,rx,ry,binding], amplitude
    ("-eim", "背手", [], 1.0),
    ("adn", "食指抵脸", [(417,451,70,131,"head")], .78),
    ("b", "向前伸手", [(264,480,76,105,"body"), (716,544,186,192,"body")], .64),
    ("fhl", "叉腰", [(269,969,69,83,"waist"),(676,870,94,83,"waist")], .76),
    ("jcgk", "扶颌", [(492,440,78,116,"head")], .85),
)
AI_POSES = (
    ("", "叉腰", [(208,878,87,77,"waist")], .88),
    ("a", "举手靠近脸侧", [(246,508,91,127,"head"),(308,776,95,71,"body")], .68),
    ("b", "提手至肩侧", [(54,1115,71,73,"fixed"),(646,499,79,91,"body")], .73),
)
# Region in the undistorted 2x OT drawing. Mouth boxes enclose the original ink,
# excluding the separate lower-lip dot. Eye x positions are screen-left to screen-right.
# left, top, right, bottom, approximate iris, eye condition (normal, closed, narrow).
ASU_EYES = {
    "-": ((354,218,417,270,392,245,"open"), (469,206,548,258,513,232,"open")),
    "a": ((365,239,423,267,0,0,"closed"), (476,232,545,254,0,0,"closed")),
    "b": ((355,221,420,274,401,250,"open"), (472,209,552,264,514,239,"open")),
    "c": ((357,224,421,275,398,250,"open"), (472,213,550,264,515,239,"open")),
    "d": ((365,239,423,267,0,0,"closed"), (476,232,545,254,0,0,"closed")),
    "e": ((364,246,422,267,0,0,"closed"), (475,238,542,256,0,0,"closed")),
    "f": ((359,226,418,275,401,250,"open"), (473,213,550,268,516,240,"open")),
    "g": ((361,217,418,279,403,247,"open"), (471,207,549,273,514,238,"open")),
    "h": ((356,236,421,265,397,250,"narrow"),(473,229,549,258,515,244,"narrow")),
    "i": ((354,218,417,270,392,245,"open"), (469,206,548,258,513,232,"open")),
    "j": ((356,224,419,270,389,246,"open"), (473,217,545,264,503,238,"open")),
    "k": ((356,231,418,272,400,249,"narrow"),(471,221,548,267,512,243,"narrow")),
    "l": ((359,226,418,275,401,250,"open"), (473,213,550,268,516,240,"open")),
    "m": ((357,221,419,273,399,247,"open"), (472,211,549,264,508,235,"open")),
    "n": ((368,251,428,274,0,0,"closed"), (476,242,541,264,0,0,"closed")),
}
ASU_MOUTH = {
    "-": ("微笑",447,307,33,10,"smile",0,-.09),
    "a": ("笑眼",445,309,33,8,"smile",0,-.04),
    "b": ("开朗",443,307,37,30,"smile",.98,-.03),
    "c": ("惊讶",445,308,34,25,"surprised",.95,-.04),
    "d": ("含泪笑眼",445,309,33,8,"smile",0,-.04),
    "e": ("轻笑",446,311,27,13,"smile",.45,-.02),
    "f": ("生气",445,304,37,33,"surprised",1,-.10),
    "g": ("睁大双眼",453,317,12,7,"neutral",.18,.07),
    "h": ("半睁眼",448,316,23,10,"neutral",.43,.06),
    "i": ("含泪微笑",447,307,33,10,"smile",0,-.09),
    "j": ("思索",449,315,13,8,"neutral",.2,.18),
    "k": ("苦笑",445,316,33,10,"smile",.3,.03),
    "l": ("斥责",445,304,37,33,"surprised",1,-.10),
    "m": ("不满",450,312,14,7,"neutral",0,.05),
    "n": ("闭眼皱眉",449,314,32,10,"neutral",0,-.10),
}
AI_MOUTH = {
    "": ("微笑",376,372,31,9,"smile",0,-.05),
    "a": ("笑眼",318,374,31,8,"smile",0,-.04),
    "b": ("开怀",394,366,39,31,"smile",1,.015),
}

@lru_cache(None)
def traces():
    raw = (STUDY/"project/actor/face/contours.gd").read_text("utf8")
    return ast.literal_eval(raw.split("const ROWS := ",1)[1].split("static func",1)[0].strip())

def eye(data, side, trace=None):
    x,y,r,b,cx,cy,state = data
    w,h = r-x,b-y
    closed = state == "closed"
    iris = [cx,cy,min(22,w*.32),min(24,h*.45)] if not closed else []
    # The upper hair strands are preserved by the facial renderer's separate guard.
    e = dict(rect=[x,y,w,h], tilt=-.12 if side==0 else -.03, iris=iris,
             visible=True, closed=closed, blink=state=="open", gaze=state=="open",
             brow=[x-4,y-30,w+8,22], condition=state)
    if trace is not None and not closed:
        row = np.array([p for p in traces()[trace] if (p[0]<140)==(side==0)])
        for key,col in (("upper",2),("lower",3)):
            e[key] = (144+np.interp(np.linspace(x,r,13)-300,row[:,0],row[:,col])).round(2).tolist()
        xs = np.linspace(x,r,13)
        ys = 144+np.interp(xs-300,row[:,0],row[:,4])
        e["brow"] = [x,round(float(min(ys))-3,2),w,round(float(np.ptp(ys))+6,2)]
    return e

def mouth(info):
    _,x,y,w,h,shape,opening,tilt = info
    return dict(rect=[x,y,w,h],shape=shape,tilt=tilt,opening=opening,visible=True,speak=True)

def strands(values):
    return [dict(root=[x,y],tip=[a,b],width=w) for x,y,a,b,w in values]

def assemble(k):
    if k.startswith("asu02"):
        s = k[5:] or "-"
        pos,pose,hands,amp = next(p for p in ASU_POSES if s in p[0])
        face = ASU_MOUTH[s]
        eyes = [eye(data,j,{"-":0,"i":0,"j":1,"c":2}.get(s)) for j,data in enumerate(ASU_EYES[s])]
        body = dict(pivot=[456,1082],scale=.94,head=[451,225],neck=[483,390],
                    shoulders=[[307,459],[679,437]],waist=[439,853],amplitude=amp,
                    hair=strands([(251,167,96,1025,105),(648,127,851,1018,93),
                                  (620,304,534,773,36)]),
                    cloth=strands([(399,594,380,733,91),(702,456,707,563,50)]))
        pose_key = "asu02"+pos[0].replace("-","")
        actor = "asu"
        outfit = "校服"
    else:
        s = k[5:]
        pos,pose,hands,amp = next(p for p in AI_POSES if s==p[0])
        face = AI_MOUTH[s]
        dx = {"":0,"a":-58,"b":22}[s]
        boxes = [(281,285,348,335,325,310,"open"),(400,274,488,323,445,299,"open")] if not s else [
            (294+dx,306,351+dx,329,0,0,"closed"),(406+dx,291,482+dx,317,0,0,"closed")]
        eyes = [eye(data,j) for j,data in enumerate(boxes)]
        body = dict(pivot=[392+dx,1154],scale=.895,head=[388+dx,275],neck=[406+dx,461],
                    shoulders=[[250+dx,500],[554+dx,488]],waist=[399+dx,944],amplitude=amp,
                    hair=strands([(562+dx,151,630+dx,483,78),(224+dx,192,252+dx,477,36)]),
                    cloth=strands([(430+dx,519,474+dx,721,52)]))
        pose_key,actor,outfit = k,"ai","校服外套"
    body["hands"] = [dict(center=[x,y],radius=[rx,ry],bind=bind) for x,y,rx,ry,bind in hands]
    return dict(character_id=actor,actor={"asu":"渡来明日香","ai":"香田亚衣"}[actor],
                outfit=outfit,pose=pose,pose_id=pose_key,face=face[0],body=body,
                facial=dict(eyes=eyes,mouth=mouth(face)),quality="measured")

SPECIAL = ["asu02"+s for s in ("",*"abcdefghijklmn")] + ["ai_01","ai_01a","ai_01b"]

