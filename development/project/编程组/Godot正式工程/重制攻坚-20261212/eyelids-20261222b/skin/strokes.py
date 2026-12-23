"""Slot-bound additions to the original materials. No changes to time or UV."""
from collections import defaultdict
import re
from textwrap import dedent

from atlas import EVENTS, ORIGINAL, MANIFEST, digest

EDITS = defaultdict(list)
AA = "    float travel=smoothstep(.0,.89,shut);"
ARC = "    float center=mix(a,meet,shut)-crown*width_swing;"
FLOOR = "    float floor_y=mix(native_floor,lower_path,transition);"
POINT = "    float ink_edge=abs(y-center)-radius;"
FIBRE = "    if(kob) {tip_fade*=.53;}"
KEEP = "    float uncover=smoothstep(.0,.086+.135*smoothstep(.70,.99,wing),shut);"
SOFT_AA = " float aa=clamp(.125*w,.57,1.34);"
SOFT_FLOOR = " float bottom=max(center,mouth);"
SOFT_EDGE = " float dist=abs(y-center);"


def add(files, anchor, text, before=False):
    for name in files.split():
        EDITS[name, anchor].append((before, dedent(text).strip()))


def blocks():
    answer = []
    for (name, anchor), parts in EDITS.items():
        path = (ORIGINAL if name == "paired" else EVENTS) / (name + ".gdshader")
        blob = path.read_bytes()
        if name != "paired":
            assert digest(blob) == MANIFEST["files"]["motion/events/"+path.name]
        assert blob.count(anchor.encode()) == 1, (name, anchor)
        indent = re.match(" *", anchor).group(0)
        def bind(side):
            return [indent + row for before, text in parts if before == side for row in text.splitlines()]
        new = "\n".join(bind(True)+[anchor]+bind(False))
        slots = sorted({int(q) for _, text in parts for q in re.findall(r"iris_slot==([0-9]+)", text)})
        assert slots and new != anchor
        answer.append(dict(files=[path.name], before=anchor, after=new, slots=slots))
    EDITS.clear()
    return answer


def pin(files, slots, eye, sx, sy, radius, anchor=KEEP, factor="uncover"):
    # An unoccluded highlight belongs to the source painting in every
    # configuration. Preserve the full-colour centre and feather the edge.
    cond = "||".join(f"iris_slot=={slot}" for slot in slots)
    add(files, anchor, f"""
        if(({cond}) && i=={eye-1}) {{
            float glint_dist=length(p-vec2({sx:.3f},{sy:.3f}));
            {factor}*=smoothstep({radius:.3f},{radius+1.2:.3f},glint_dist);
        }}
    """)


def second():
    # Static cheek glints. Convert the square 800x600 crops to painting space.
    pin("paper", [552], 1, 100+.75*514.3, 204.9, 2.3)
    pin("paper", [552], 2, 100+.75*613.2, 290.1, 2.15)
    pin("paper custom", [672], 2, 607.55, 265.96, 1.85)
    pin("basic", [575], 1, 393.60, 204.55, 2.04)
    pin("basic", [575], 2, 463.35, 129.47, 1.92)
    pin("basic", [576], 1, 393.23, 205.67, 2.04)
    pin("basic", [576], 2, 463.03, 130.85, 1.92)
    pin("basic", [195, 196, 197], 3, 500.25, 127.5, 1.45)
    pin("basic", [662], 1, 238.92, 159.7, 1.61)
    pin("basic", [193], 3, 656.52, 82.15, 1.3)
    pin("basic", [547], 1, 516.95, 224.60, 1.6)
    pin("soft_lids", [910], 2, 283.64, 200.61, 1.85, SOFT_AA, "soft")
    # The dark outer corner of HAR02 used to stand apart as the pupil
    # rolled inward. Bring the narrow outer gap to the brush earlier.
    add("basic", FLOOR, """
        if(iris_slot==465||iris_slot==466||iris_slot==467||iris_slot==468) {
            float pull=smoothstep(.36,.79,x)*smoothstep(.135,.312,shut);
            transition=mix(transition,1.,pull);
            float flank=smoothstep(.58,.885,x)*smoothstep(.125,.315,shut);
            lower_path=mix(lower_path,center+.58*radius,flank);
        }
    """, True)
    # The original drawing is softly focused. Widen only the antialias
    # band and keep its dense centre instead of darkening a whole lid.
    add("paper", AA, """
        if(iris_slot==485||iris_slot==486) {
            aa=mix(aa,i==1?1.88:1.59,smoothstep(.015,.24,shut));
        }
    """)
    add("paper", FIBRE, """
        if(iris_slot==485||iris_slot==486) {
            tip_fade*=.48;
        }
    """)
    add("basic", AA, """
        if(iris_slot==858||iris_slot==859||iris_slot==860) {
            aa=mix(aa,1.28,smoothstep(.034,.277,shut));
        }
        if(iris_slot==233||iris_slot==234) {
            aa=mix(aa,1.17,smoothstep(.045,.28,shut));
        }
    """)
    add("basic", FIBRE, """
        if(iris_slot==858||iris_slot==859||iris_slot==860) {
            tip_fade*=.42;
        }
        if(iris_slot==233||iris_slot==234) {
            tip_fade*=.54;
        }
    """)
    # The 17 calibrated upper samples have a short angular change where
    # the stroke meets a lock. Average adjacent rows only during travel.
    add("basic", ARC, """
        if((iris_slot==233||iris_slot==234) && i==1) {
            float stride=(b.y-b.x)*.083;
            vec4 left=contour_at(max(b.x,point.x-stride),i);
            vec4 right=contour_at(min(b.y,point.x+stride),i);
            float near_mid=.25*(left.x+left.y+right.x+right.y);
            float drive=smoothstep(.01,.275,shut)*(1.-smoothstep(.75,.985,wing));
            a=mix(a,near_mid,.59*drive);
            w0=mix(w0,.5*(left.y-left.x+right.y-right.x),.38*drive);
        }
    """, True)
    add("basic", POINT, """
        if((iris_slot==858||iris_slot==859) && i==1) {
            float edge=smoothstep(.66,.943,x)*smoothstep(.12,.64,shut);
            root*=1.-.5*edge;
        }
    """, True)
    add("paper custom", POINT, """
        if(iris_slot==490 && i==0) {
            float turn=smoothstep(.15,.86,shut);
            root*=1.-turn*(1.-smoothstep(-.97,-.798,x));
            radius*=1.-.21*turn*(1.-smoothstep(-.92,-.65,x));
        }
    """, True)


def third():
    # The paired plate owns the last pose. Ease the narrow triangular
    # corners in the moving gap only, leaving both source images intact.
    add("paired", " float across=curve.w/w;", """
        if(iris_slot==180||iris_slot==181||iris_slot==182||iris_slot==209||iris_slot==211||iris_slot==613||iris_slot==627||iris_slot==676||iris_slot==1073) {
         float settle=smoothstep(.638,.848,t)*(1.-smoothstep(.852,.977,t));
         float span=smoothstep(.08,3.85,across);
         float clearance=.205+.68*span;
         if(iris_slot==613 && i==1) {clearance=.16+.36*span;}
         if(iris_slot==613 && i==0) {settle=0.;}
         lower=mix(lower,min(lower,upper+clearance*w),settle);
        }
    """)
    add("paired", " vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));", """
        if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
         float chin=smoothstep(-56.,-46.,x)*(1.-smoothstep(-26.,-18.,x));
         chin*=smoothstep(.64,1.11,(y-curve.y)/w)*smoothstep(.48,.92,(y-curve.z)/w);
         chin*=smoothstep(.858,.951,base.g)*smoothstep(.744,.855,closed.g);
         result=mix(result,base,chin*(1.-smoothstep(.74,.97,t)));
        }
    """)
    # During the first third, an oblique lower nib remains on the cheek
    # after its moving counterpart has left. Start hiding the abandoned
    # part from the outside, keeping the live pupil at the original UV.
    for files, cond in (("paper", "iris_slot==552"),
                        ("basic", "iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==575||iris_slot==576||iris_slot==1071")):
        add(files, "    float bottom=smoothstep(.14,.31,shut)*smoothstep(floor_y-aa,floor_y+aa,y);", f"""
            if({cond}) {{
                float beyond=smoothstep(.0,.91,(y-floor_y)/weight);
                float brush=smoothstep(floor_y-1.21*aa,floor_y+1.21*aa,y);
                float advance=smoothstep(.112,.247,shut);
                bottom=mix(bottom,advance*brush,beyond*(1.-smoothstep(.297,.385,shut)));
            }}
        """)
        add(files, FLOOR, f"""
            if({cond}) {{
                float shoulder=exp(-30.*(x+.67)*(x+.67));
                float lead=smoothstep(.093,.275,shut)*(1.-smoothstep(.37,.635,shut));
                if(iris_slot==550||iris_slot==552) {{
                    lower_path+=weight*shoulder*lead*(i==0?.374:.289);
                }} else {{
                    lower_path+=weight*shoulder*lead*(i==0?.152:.208);
                }}
                aa*=1.+.289*lead*smoothstep(.52,.904,wing);
            }}
        """.replace("iris_slot==550||iris_slot==552", "iris_slot==552" if files=="paper" else "iris_slot==550"), True)


def fourth():
    # The tip sits above the usual high limit by less than a texel.
    # Use only the recorded alpha, including the gap up to the real lock.
    add("soft_lids", " bool high_tip=(iris_slot==481 && i==0);", """
        if((iris_slot==40||iris_slot==41||iris_slot==42) && i==1) {
         high_tip=high_tip || (p.x>230.31 && p.x<233.04 && p.y>85.64 && p.y<88.72);
        }
    """)
    add("soft_lids", " if(fill.a<=.0001) {return source;}", """
        if(iris_slot==718 && i==2) {
         float red=length((p-vec2(654.79,292.53))/vec2(1.69,3.49));
         if(red<1.53) {
          vec2 near_skin=vec2(658.65,clamp(p.y,290.6,294.62));
          vec3 tone=textureLod(iris_patch,(near_skin-iris_crop.xy)/iris_crop.zw,0.).rgb;
          float lift=(1.-smoothstep(.5,1.53,red))*smoothstep(.102,.38,shut);
          source=mix(source,tone,lift);
         }
        }
        if(iris_slot==187 && i==0) {
         float corner=smoothstep(230.15,232.36,p.y)*(1.-smoothstep(236.,238.15,p.y));
         float lock=181.88+.232*(p.y-232.1);
         fill.a*=mix(1.,smoothstep(lock-.25,lock+.85,p.x),corner);
        }
    """, True)
    pin("soft_lids", [1000], 1, 431.4, 235.43, 1.43, SOFT_AA, "soft")
    pin("soft_lids", [1000], 2, 486.02, 251.02, 1.23, SOFT_AA, "soft")
    add("soft_lids", SOFT_AA, """
        if(iris_slot==739||iris_slot==1076) {
         aa=mix(aa,iris_slot==739?1.32:1.09,smoothstep(.044,.245,t));
        }
    """)
    # Rounded bottom path through a short V in the sampled open outline.
    # Blend two nearby outline pairs on the way through, not at rest.
    add("soft_lids", " float height=max(.01,low-painted);", """
        if(iris_slot==663||iris_slot==998||iris_slot==1000||iris_slot==725||iris_slot==948||iris_slot==619||iris_slot==1134) {
         float bend=smoothstep(.093,.318,t)*(1.-smoothstep(.47,.68,t));
         bend*=smoothstep(.087,.29,abs(s))*(1.-smoothstep(.83,1.06,abs(s)));
         float limb=local_outline(clamp(u-.073,0.,1.),i).z+local_outline(clamp(u+.073,0.,1.),i).z;
         float end=local_outline(clamp(u-.149,0.,1.),i).z+local_outline(clamp(u+.149,0.,1.),i).z;
         float tidy=.18*low+.252*limb+.158*end;
         float press=iris_slot==998||iris_slot==1000||iris_slot==663?.96:.72;
         low=mix(low,tidy,bend*press);
         aa+=.266*bend;
        }
    """, True)
    add("soft_lids", " float eye=max(reveal,lower_keep);", """
        if(iris_slot==663||iris_slot==998||iris_slot==1000||iris_slot==725||iris_slot==948||iris_slot==619||iris_slot==1134) {
         float rise=smoothstep(.127,.362,t);
         float edge=smoothstep(.081,.45,abs(s));
         lower_keep*=1.-rise*(.53+.47*edge);
        }
        if(iris_slot==481 && i==0) {
         float outer_edge=smoothstep(.776,.992,s)*smoothstep(.046,.256,t);
         reveal*=1.-.83*outer_edge;
        }
    """, True)
    add("soft_lids", " bristle*=curl*(.72+.24*t);", """
        if(iris_slot==739||iris_slot==1076) {
         bristle*=.434;
        }
        if((iris_slot==192 && i==2)||(iris_slot==948 && i==1)) {
         float trim=smoothstep(.56,.896,t)*smoothstep(.653,.965,outer);
         bristle*=1.-.773*trim;
         band*=1.-.388*trim;
        }
    """)


def fifth():
    # The antialiased underside of the native HIY13B ink is matted on
    # light skin. Remove only that light contribution over a dark iris.
    for file, n in (("paper", 491), ("basic", 492)):
        add(file, "        result=mix(result,painted.rgb,painted.a*brush);", f"""
            if(iris_slot=={n}) {{
                float matte_loss=smoothstep(.091,.302,painted.g)*smoothstep(.185,.58,underneath);
                matte_loss*=(1.-gleam)*(1.-smoothstep(.15,.69,ground.g));
                matte_loss*=1.-smoothstep(.64,.766,shut);
                painted.rgb=mix(painted.rgb,min(painted.rgb,.79*ground+vec3(.108,.046,.046)),matte_loss);
            }}
        """, True)
    add("paper custom", "    float weight = b.z;", """
        if(iris_slot==496 && i==0) {
            vec2 p0=(p-vec2(171.26,188.72))/vec2(1.45,2.12);
            float stray=1.-smoothstep(.41,1.37,length(p0));
            if(stray>.0001) {
                vec3 beyond=textureLod(iris_patch,(p-iris_crop.xy)/iris_crop.zw,0.).rgb;
                source=mix(source,beyond,stray*smoothstep(.061,.34,shut));
            }
        }
    """)
    add("basic", FLOOR, """
        if(iris_slot==620 && i==0) {
            float tail=1.-smoothstep(-.94,-.677,x);
            float lift=tail*smoothstep(.157,.386,shut);
            transition=mix(transition,1.,lift);
            lower_path=mix(lower_path,center+.43*radius,lift);
        }
    """, True)
    add("basic", FIBRE, """
        if(iris_slot==620 && i==0) {
            tip_fade*=mix(1.,.33,(1.-smoothstep(-.93,-.72,x))*smoothstep(.16,.48,shut));
        }
    """)
    # Round a notch in the original lower contour at the handover to
    # a curved eyelid. The small pair in the background of MIS77 stays
    # entirely outside this branch.
    for files, cond in (("basic", "(iris_slot==1068 && i==0)||iris_slot==1083"),
                        ("paper custom", "(iris_slot==1090 && i<2)||(iris_slot==1094 && i==2)")):
        add(files, FLOOR, f"""
            if({cond}) {{
                float half_step=(b.y-b.x)*.083;
                float l=contour_at(max(b.x,point.x-half_step),i).z;
                float r=contour_at(min(b.y,point.x+half_step),i).z;
                float ease=smoothstep(.114,.298,shut)*(1.-smoothstep(.349,.64,shut));
                native_floor=mix(native_floor,.5*(l+r),.7*ease);
                transition=mix(transition,smoothstep(.117,.35,shut),.689*ease);
                lower_path-=weight*.365*smoothstep(.625,.985,wing)*ease;
            }}
        """, True)
    # These are separate, stationary ochre cheek highlights in the
    # foreground. Each expression has its own painting-space centre.
    for n, x1, y1, x2, y2 in ((195,155.4,186.1,211.88,142.01),
                              (196,155.37,183.06,213.68,144.72),
                              (197,157.04,184.44,214.05,147.87)):
        pin("basic", [n], 1, x1, y1, 1.68)
        pin("basic", [n], 2, x2, y2, 1.41)
    pin("basic", [662], 3, 589.02, 179.49, 1.54)
    pin("basic", [859], 2, 559.32, 261.24, 1.29)


def sixth():
    pin("basic", [670], 1, 478.31, 220.91, 2.56)
    pin("basic", [670], 2, 599.03, 266.33, 1.61)
    pin("soft_lids", [683], 2, 276.80, 192.93, 1.99, SOFT_AA, "soft")
    pin("soft_lids", [719], 2, 499.68, 174.58, .88, SOFT_AA, "soft")
    pin("basic", [587], 1, 149.82, 176.57, 1.28)
    pin("basic", [664], 2, 100+.75*339.85, 425.58, 1.22)
    pin("paper custom", [777], 1, 464.49, 238.99, 1.92)
    pin("paper custom", [777], 2, 605.20, 321.67, 1.75)
    pin("soft_lids", [978], 1, 106.23, 163.43, .91, SOFT_AA, "soft")
    pin("soft_lids", [857], 2, 562.16, 259.17, .97, SOFT_AA, "soft")
    pin("basic", [201], 1, 255.98, 129.12, 1.45)
    pin("basic", [201], 2, 545.15, 122.99, 1.25)
    # Same original eye in the third and the cropped first position.
    # Work from its measured width, not a common screen-space patch.
    for files, cond in (("basic", "(iris_slot==1020 && i==2)||(iris_slot==1021 && i==0)"),
                        ("paper", "(iris_slot==654 && i==1)||(iris_slot==656 && i==0)"),
                        ("paper custom", "iris_slot==653 && i==0")):
        add(files, FLOOR, f"""
            if({cond}) {{
                float stride_y=(b.y-b.x)*.098;
                float lo_a=contour_at(max(b.x,point.x-stride_y),i).z;
                float lo_b=contour_at(min(b.y,point.x+stride_y),i).z;
                float roll_lid=smoothstep(.103,.281,shut)*(1.-smoothstep(.353,.608,shut));
                native_floor=mix(native_floor,.5*(lo_a+lo_b),.69*roll_lid);
                transition=mix(transition,smoothstep(.115,.357,shut),.61*roll_lid);
                lower_path-=weight*.27*smoothstep(.528,.957,wing)*roll_lid;
            }}
        """, True)


def eighth():
    # Faint cheek lights outside the moving lower lid.
    pin("soft_lids", [663], 2, 100+.75*512.34, 129.5, .99, SOFT_AA, "soft")
    pin("soft_lids", [948], 1, 232.12, 140.83, 1.29, SOFT_AA, "soft")
    pin("soft_lids", [948], 2, 292.99, 174.5, .99, SOFT_AA, "soft")
    pin("soft_lids", [1096], 2, 562.44, 155.75, .91, SOFT_AA, "soft")
    add("basic", AA, """
        if(iris_slot==739) {
            aa=mix(aa,1.16,smoothstep(.024,.29,shut));
        }
    """)
    add("basic", FIBRE, """
        if(iris_slot==739) {
            tip_fade*=.45;
        }
    """)
    # Fine red pixels outside the contour's early return still lie inside
    # the true chart. Bring only those small regions under its matte.
    add("basic", "    float weight = b.z;", """
        if((iris_slot==677 && i==0)||(iris_slot==931 && i>0)||iris_slot==932) {
            float residual=0.;
            if(iris_slot==677) {
                residual=length((p-vec2(446.43,293.06))/vec2(1.39,2.43));
            } else if(iris_slot==931 && i==1) {
                residual=length((p-vec2(569.97,132.25))/vec2(1.66,2.65));
            } else if(i%2==1) {
                residual=length((p-vec2(336.34,200.34))/vec2(2.26,2.12));
            } else {
                residual=length((p-vec2(289.56,226.12))/vec2(1.63,1.67));
            }
            if(residual<1.49) {
                vec4 outside=textureLod(iris_patch,(p-iris_crop.xy)/iris_crop.zw,0.);
                float amount=smoothstep(.143,.318,shut)*(1.-smoothstep(.54,1.49,residual));
                source=mix(source,outside.rgb,amount*outside.a);
            }
        }
    """)
    add("basic", "    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));", """
        if(iris_slot==192||iris_slot==663||iris_slot==725) {
            float pale=smoothstep(.814,.94,pigment.r)*smoothstep(.756,.873,pigment.g);
            same*=1.-pale*(1.-smoothstep(.001,.009,distance(result,pigment.rgb)));
        }
    """)
    add("paper", "    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));", """
        if(iris_slot==935 && i==0) {
            float edge_y=225.8+.514*(p.x-431.);
            float feather=1.-smoothstep(.85,5.22,abs(p.y-edge_y));
            feather*=smoothstep(430.9,437.3,p.x)*(1.-smoothstep(463.,468.,p.x));
            same*=1.-feather;
        }
    """)
    # The real closed drawing has pink teeth. Do not let the stationary
    # ones show through while the mobile brush is still high above them.
    add("paired", " vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));", """
        if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
         float under=smoothstep(-48.,-42.,x)*(1.-smoothstep(-29.,-23.,x));
         under*=smoothstep(.76,1.18,(y-curve.y)/w)*smoothstep(.21,.66,(y-curve.z)/w);
         under*=smoothstep(.88,.955,base.g)*smoothstep(.48,.69,closed.g);
         result=mix(result,base,.87*under*(1.-smoothstep(.678,.96,t)));
        }
    """)


def ninth():
    # The pale antialias of the old eye extends inside the lower crop.
    # Suppress that contour only when the intermediate result is skin.
    same = "    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));"
    add("paper", same, """
        if(iris_slot==935 && i==0) {
            float m=219.3+.55*(p.x-431.);
            float skim=(1.-smoothstep(1.89,4.68,abs(p.y-m)));
            skim*=smoothstep(429.9,435.1,p.x)*(1.-smoothstep(469.,475.,p.x));
            same*=1.-skim;
        }
    """)
    add("basic", same, """
        if(iris_slot==1068) {
            float halo=smoothstep(.80,.89,pigment.g)*smoothstep(.95,.991,pigment.r);
            halo*=1.-smoothstep(.001,.008,distance(result,pigment.rgb));
            same*=1.-halo;
        }
    """)
    # The original closed lock continues under a feathered matte here.
    # It is fully visible in the other expression. Never sample outside
    # nonzero donor alpha, or project this colour onto the uncovered iris.
    add("paired", " if(closed.a<.004) {return base;}", """
        if(iris_slot==967 && i==1) {
         float rim=length((px-vec2(646.,265.03))/vec2(2.45,3.87));
         float lift=(1.-smoothstep(.68,1.28,rim))*smoothstep(.008,.17,closed.a);
         lift*=smoothstep(.035,.105,base.r-base.b);
         closed.a=mix(closed.a,1.,lift);
        }
    """)


def eleventh():
    # The outer dark nib ends at row 45. Its two rows above row 44
    # are still exposed through the early return. Keep the true hair
    # crossing at native x=373+ outside this extra window.
    add("soft_lids", " bool high_tip=(iris_slot==481 && i==0);", """
        if((iris_slot==40||iris_slot==41||iris_slot==42) && i==1) {
         high_tip=high_tip || (p.x>231.02 && p.x<232.83 && p.y>84.03 && p.y<=85.64);
        }
    """)
