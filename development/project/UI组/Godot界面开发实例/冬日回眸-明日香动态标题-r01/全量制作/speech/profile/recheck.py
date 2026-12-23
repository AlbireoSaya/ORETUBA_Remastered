"""Corrections from the first full-size voice and actual panel probes."""
from trace import *
from rounds import cit
def apply(data):
    done=set()
    def getrow(n):
        key=ORDER[n]
        done.add(key)
        return data[key]
    # Use the actual narrow enamel, drawn independently from the white shine.
    # Each row has an individual pair of corners in the full texture.
    def teeth(indices,ys,lower,gap,enamel=.76,lift=.33,split=None):
        for n in indices:
            v=getrow(n)
            assert v["kind"]=="teeth"
            grid=np.linspace(0.,1.,len(v["upper"]))
            def pts(a):return smooth(np.interp(grid,np.linspace(0,1,len(a)),a),2)
            a=pts(ys);b=np.maximum(a,pts(lower))
            s=pts(split) if split else .44*a+.56*b
            v.update(upper=pack(a),lower=pack(b),split=pack(np.clip(s,a,b)),
                gap=gap,lift=lift,enamel=enamel)
    teeth([830,840],[323.3,322,320.4,319.7,318.2,317.7,317],[323.5,324,325.1,324.6,323.8,322.1,317],23,.81)
    teeth([831,841],[321.5,321.4,320.8,320.3,320.2,321.5,323.2],[321.5,325.8,326,325.6,325.2,324.8,323.2],22,.81)
    teeth([1036],[331.4,333,333.6,333,331.9,330.5,330.4,332],
          [331.5,333.1,333.9,335.3,335.7,335.4,334.7,332.5],17,.75)
    teeth([1282],[311.5,310,309.2,309.1,309.3,310.1,311.6],
          [311.5,313.5,314.7,315,314.6,313.4,311.6],23,.74)
    teeth([1283],[309.7,310.4,310.7,310.7,310.2,309.7,309.1],
          [309.8,315.2,318.2,318.4,317.8,315.1,309.2],26,.85)
    teeth([1506],[373,369.1,367.3,366.9,366.9,367.4],[373,371,370.0,369.5,368.8,367.5],14,.65)
    teeth([1561,1576,1591],[405.6,403.1,402.1,401.7,401.3],[406,407.2,406.9,405.9,401.3],14,.77)
    teeth([1290],[349.6,347.8,347.3,347.7,349],[349.6,350,350,350,349.4],12.8,.69)
    teeth([1305,1365],[329.6,327.8,327.3,327.7,329],[329.6,330,330,330,329.4],12.8,.69)
    teeth([1297],[350.6,349.1,348.3,348.9,350.1],[350.6,351.3,351.3,351.1,350.3],12,.64)
    teeth([1313,1372],[330.6,329.1,328.3,328.9,330.1],[330.6,331.3,331.3,331.1,330.3],12,.64)
    teeth([1342],[319,317,316.3,316.5,318.9],[319,320.1,320.2,320,318.9],13,.67)
    teeth([1357],[531,529,528.3,528.5,530.9],[531,532.1,532.2,532,530.9],13,.67)
    teeth([1375],[448.4,446.3,446.1,446.3,448.1],[448.4,449.8,449.9,449.6,448.4],10.8,.72)
    teeth([1376],[449,447.5,447,447.6,449],[449.1,450.3,450.4,450.1,449.2],10.3,.68)
    teeth([1389],[262.3,261.5,260.9,261.1,261.8],[262.4,262.6,262.5,262.4,262],6.4,.65)
    teeth([1479],[191.7,190.2,189.9,190.1,191.9],[191.8,192.9,193.1,192.9,192.1],8.2,.67)
    teeth([1484],[191.6,190.2,189.9,190.1,191.4],[191.65,192.5,192.5,192.4,191.6],7.6,.66)
    teeth([1232,1247],[351.4,349.3,349.2,349.5,350.5],[351.5,352.1,352.1,351.9,350.6],14,.69)
    teeth([203],[357.9,357.1,356.4,356.1,357.6],[358.2,359,358.8,358.5,357.8],13,.71)
    teeth([1132],[164.6,164.2,164,163.8,163.5],[164.7,166.4,166.8,166.4,163.5],12.9,.77)
    # The factory drawings of this grin have a crease, rather than a fang.
    teeth([934],[323.5,320.5,319.3,319.2,319.8,321.3,323.7],
          [323.7,324.6,325.1,325.3,325.5,325.8,324],19,.72)
    teeth([882,892,902],[342,338.6,336.5,336.8,339.5,342.2,347.4],
          [342,345,346.5,347,347.7,348,347.7],25,.68)
    teeth([920],[325,321,318.5,318.2,318.8,321.1,326],[325,328,328.9,329,328.9,328.2,326.1],25,.69)
    teeth([921],[310,312.6,313,312,310,307.6,304,300.3,310.3],
          [310,318.2,317,315.6,314,313.6,313.2,314.4,311],34,.71,
          split=[310,315.8,315.1,314.2,312.1,310.9,309,308.5,310])
    teeth([893,903],[326,330.3,331.3,331,330.3,329,326,323,331],
          [326,335,334.5,334,333.6,334.9,337.4,339,337],34,.75,
          split=[326,333.1,333.1,332.9,332.4,332.1,332,332.2,334])
    teeth([883],[429,434.1,435.2,435,434.3,432.3,429,425,438],
          [429,441.4,440.5,440,439,441,444,446,444],40,.74,
          split=[429,438,438,437.8,437,436.5,436.2,436.4,440])
    for i,opening,coat in [(923,32,.47),(927,34,.53),(912,36,.59),(1538,46,.50),
                           (1542,36,.51),(1509,49,.71),(1517,49,.71),(1533,39,.68)]:
        getrow(i).update(gap=opening,enamel=coat)

    # Deliberately tiny mouth drawings keep an arced jaw. Share the inner
    # colour with a real mouth and leave their tooth shine at its actual angle.
    tested=[371,378,381,984,985,987,999,1000,1002,1014,1017,1032,1044,1047,
            1059,1060,1062,1072,1075,1084,1087,805,819,1209,1224,959,973,1350,
            641,660,638,389,463]
    for i in tested:
        r=getrow(i)
        assert r["kind"]=="teeth",(i,ORDER[i])
        s=ROWS[ORDER[i]]["registration"]["transform"][0]
        x0,x1=r["x"]
        gain=.88*s if x1-x0<=10*s else .52*s
        r.update(x=pack([x0-gain,x1+gain]),enamel=.50 if i not in (660,641) else .42,
                 lift=.32,gap=round(max(r["gap"],min((x1-x0)*.9+2.0*s,12*s)),2))
    for i,gap in [(660,10.1),(641,6.8),(638,6.8),(959,12.2),(973,12.2),(1350,13.3)]:
        getrow(i)["gap"]=gap
    # Detached lower lip markings are measured in their own source's pixels.
    for i,safe,carry in [(1287,389,14),(1332,352,9),(1347,564,9),(1387,479,7)]:
        r=getrow(i);r.update(carry=carry);r["safe"][1]=safe

    def round_edge(ns,rest,lift,carry,ext=1.6):
        for n in ns:
            v=getrow(n)
            assert v["kind"]=="cavity",(n,ORDER[n])
            v.update(rest=rest,lift=lift,carry=carry,gate_width=.022)
            if "safe" in v:
                top,bottom=v["safe"]
                v["safe"]=[min(top,round(min(v["upper"])-10,2)),max(bottom,round(max(v["lower"])+carry+4,2))]
            else:
                v["top"]=pack(np.minimum(np.array(v["top"]),np.array(v["upper"])-11))
                v["bottom"]=pack(np.maximum(np.array(v["bottom"]),np.array(v["lower"])+carry+3))
            a=np.array(v["upper"]);b=np.array(v["lower"]);lo,hi=v["x"]
            out=np.linspace(lo-ext,hi+ext,65)
            old=np.linspace(lo,hi,len(a))
            start,end=(a[0]+b[0])*.5,(a[-1]+b[-1])*.5
            for f,pts in [("upper",a),("lower",b)]:
                v[f]=pack(np.interp(out,np.r_[out[0],old,out[-1]],np.r_[start,pts,end]))
            for f in ("top","bottom","gate"):
                if f in v:v[f]=pack(np.interp(out,old,v[f]))
            v["x"]=pack(out[[0,-1]])
    round_edge([36,51,66,81],.57,.39,7)
    round_edge([315,330,802,806,816,820,1190,1241,1256,730,1023,1053,1091],.39,.4,8)
    round_edge([741,756,771,1530,1562,1577,1592,1147,1161],.46,.39,9)
    round_edge([877,887,897,916,881,891,901,919],.465,.42,9,2.0)
    round_edge([878,888,898,936],.49,.44,8,2.1)
    round_edge([907,910,924,925,926,928,929],.54,.42,11,1.6)
    round_edge([1529,1537,1541,1552],.47,.42,5,1.3)
    round_edge([1508,1516],.58,.41,10,2.2)
    # The right corner in Sakuya's upper arch is almost vertical, so fade the
    # jaw in the last columns and retain the long original canine and crease.
    for n in [1508,1516]:
        r=getrow(n)
        r["gate"]=pack(np.interp(np.linspace(0,1,len(r["upper"])),[0,.065,.6,.78,.91,.98,1],[0,.94,1,.87,.55,.075,0]))
    round_edge([1165,1171],.55,.39,9)
    round_edge([1504,1505],.44,.39,11)
    round_edge([1490,1494,1284],.49,.4,11)
    round_edge([773],.53,.39,4,1.0)
    round_edge([1106,1116,1126],.44,.41,14)
    # The male lead's chin shadow and the brush below KUR's mouth do not sit
    # inside the oral cavity. Stop the bottom of the sampling interval early.
    getrow(1529).update(lift=.49,rest=.51,carry=3)
    getrow(1530).update(lift=.42,rest=.53)
    getrow(1541).update(lift=.5,rest=.58,carry=1)
    # Ten close-ups contain a rigid blue training jacket starting at y=356.
    # The outer stroke must never sample a pixel of the outfit.
    for i in range(885,895):
        r=getrow(i)
        assert ORDER[i].startswith("kaz02")
        if "safe" in r:
            r["safe"][1]=355.2
        else:r["bottom"]=pack(np.minimum(r["bottom"],355.2))
        if r["kind"]=="cavity":
            r.update(rest=.48,lift=.57,carry=1)
        else:r.update(lift=.55)
    # Full illustrated tongue over the neckline. Preserve the jaw silhouette.
    data["cit01h"]=cit(data["cit01h"],1.0)
    data["cit01h"].pop("gate")
    data["cit01h"].update(gate_width=.016,rest=.67)
    done.add("cit01h")
    # Citrus companion has the lower corner very near the chin. Its original
    # contour is independent from the bright and dark edges on either side.
    p=getrow(1500)
    xx=[553,555,560,571,593,610,623,629,632,632.8]
    x=np.linspace(551.5,634.3,65)
    p.update(x=pack(x[[0,-1]]),upper=pack(smooth(np.interp(x,xx,[322,316,311,311,312,311,314,318,324,331]))),
             lower=pack(smooth(np.interp(x,xx,[322,330,333,333,335,338,340,339,336,331]))),
             safe=[298,343],carry=1,rest=.58,lift=1.,gate_width=.018)
    # Panel set05: the jaw silhouette comes within a few source pixels of
    # the open lip. Keep this edge stationary even during a voiced pause.
    for n,rest in [(925,.61),(928,.61),(929,.64),(881,.60),(891,.60),
                   (901,.60),(888,.57),(887,.60)]:
        v=getrow(n)
        assert v["kind"]=="cavity" and "bottom" in v
        v.update(lift=1.,rest=rest,carry=1.,gate_width=.018,
                 bottom=pack(np.minimum(v["bottom"],np.array(v["lower"])+2.7)))
    # This open vowel has an almost vertical right edge. The jaw line lies
    # just below it. Resolve the turn by hand, stopping well above that line.
    for n,offset in [(756,0),(771,-12)]:
        v=getrow(n)
        xx=[288.5,289.5,290.5,292,294,297,301,307,315,323,328,332,335,337,338.5,340,341]
        grid=np.linspace(287.8,342.,65)
        a=smooth(np.interp(grid,xx,[405,398,393,391,389.7,388.6,388.1,387.4,387.2,
                                     387.2,388.1,389,391,394,398,404,410]))
        b=smooth(np.interp(grid,xx,[405,413,417,420,422.4,424.7,427,429,429.6,428.5,
                                     426.4,424.9,422.5,420,417.5,414.5,410]))
        v.update(x=pack(grid[[0,-1]]+offset),upper=pack(a),lower=pack(b),
                 safe=[378,433.7],lift=.59,rest=.51,carry=1.,gate_width=.018)
    # The detached ochre shadow ends at y344. The skin beyond it, before
    # the chin, supplies a small elastic margin. Do not stretch the stroke.
    getrow(1284).update(safe=[291.2,353.8],carry=15.,lift=.58,rest=.52)
    # The dark corner of KAB's tooth band follows the original upturn.
    for n,shift in [(850,0),(859,-28)]:
        v=getrow(n)
        xx=[307.5,309.5,313,318,323,330,339,349,357,363,369,372,373.8,375.2]
        grid=np.linspace(306.8,375.9,65)
        a=smooth(np.interp(grid,xx,[357,356.8,355.5,354.7,353.6,352.7,352.4,
                                     352.1,352.3,352.6,352.5,352.9,353.4,354]))
        b=smooth(np.interp(grid,xx,[357,358.1,362,367.2,371,372,371.3,
                                     370.4,369,366,360.5,357.8,355,354]))
        v.update(x=pack(grid[[0,-1]]+shift),upper=pack(a),lower=pack(b),
                 safe=[346,389],rest=.31,lift=.34,gate_width=.019,carry=12)
    return done
