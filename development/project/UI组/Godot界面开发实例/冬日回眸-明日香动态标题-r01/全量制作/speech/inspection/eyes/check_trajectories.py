"""对时序算法做数值对照；不替代实机数据和逐帧查看。"""
import numpy as np
from sequence import FRAMES, lid, wrong_inputs
from transitions import stats
from audit import need

def test():
    curve=np.array([lid(x/60) for x in FRAMES])
    need([f for f,z in zip(FRAMES,curve) if z==1.]==[56,57,58] and curve[0]==curve[-1]==0,"时窗")
    smooth=stats(curve,FRAMES)
    need(smooth["segments"]==1 and smooth["max_back_down"][1]==smooth["max_back_up"][1]==0,"一次开合")
    def altered(f,value):
        v=curve.copy()
        v[FRAMES.index(f)]=value
        return stats(v,FRAMES)
    twice=altered(57,0)
    need(twice["segments"]==2 and twice["closed_span"]==1 and twice["max_jump"]==[57,-1.],"中途复开")
    need(altered(52,.09)["max_back_down"][1]>.25,"闭眼回跳")
    need(altered(69,.62)["max_back_up"][1]>.36,"睁眼回跳")
    need(altered(75,.35)["end"]==.35,"尾端残留")
    need(stats(np.zeros(len(curve)),FRAMES)["segments"]==0,"静止")
    return {"time_and_state":wrong_inputs(),"formulas":7}

if __name__=="__main__":
    print(test())
