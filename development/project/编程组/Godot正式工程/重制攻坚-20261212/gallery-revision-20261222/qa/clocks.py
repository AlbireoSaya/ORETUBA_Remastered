"""Sampling instants supplied by the animation owner. Times are seconds."""
def phases(slot,uid=''):
    if slot in (624,625,626):return [0,1.1,2.4,3.6,4.5]
    if slot==1097:return [0,.15,.32,.46,.63,.87,1.14,1.39,1.64]
    if slot==984:return [0,.65,1.19,1.8,2.5,3.2,3.9,4.6,5.3]
    if slot in (652,1111,1134):return [0,.063,.15,.2718574011,.46]
    if slot==1143 and uid.startswith("p02_01e."):return [0,.1,.2,.3,.4,.5,.6,.7,1.2]
    if slot==1143:return [0,.08,.16,.24,.32,.4,.48,.56,.64,.72,.8,1.2,1.36]
    if slot in (613,614,615):return [0,.063,.15,.2718574011,.46]
    if slot in (616,617,769,770,771,772,912,913,914,915):return [0,.063,.15,.46]
    raise ValueError((slot,uid))
