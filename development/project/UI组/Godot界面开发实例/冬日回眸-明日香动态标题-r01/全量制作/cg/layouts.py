"""Hand charting conventions for additional event CGs.

Use a 320 by 240 guide over the *entire* source, including any side
extensions. All marked ellipses have a solid core, then a smooth falloff.
The browser preserves the actual aspect ratio. A field with no head is an
independently visible back, shoulder, sleeve or partial figure.
"""
import copy
import math
from anchors import member

CARDS = {}
HOLD = {}


def _ellipse(z):
    return [round(float(v)*2.5,3) for v in z[:4]] + list(z[4:])


def a(head, body=None, *, arms=(), fixed=(), tips=(), brace=(), trunk=(),
      neck=None, axis=None, gain=None, bias=.34, roll=.66, tag=''):
    """Head, coat, independently delayed arms, and free hair/ribbon ends.
    A brace belongs to the rigid head core, e.g. a hand covering the mouth.
    """
    assert head or body or arms or tips
    center = head or body or (arms or tips)[0]
    joint = body or center
    if not axis:
        ax,ay=center[0]-joint[0],center[1]-joint[1]
        if math.hypot(ax,ay)<6:
            ax,ay=0,-1
        n=math.hypot(ax,ay)
        axis=(round(ax/n,5),round(ay/n,5))
    if not neck:
        neck=(.42*center[0]+.58*joint[0], .42*center[1]+.58*joint[1])
    if gain is None:
        gain=round(min(1.09,max(.36,(max(center[2:4])*.0125+.27))),3)
    return member([round(float(k)*2.5,3) for k in neck],
                  [_ellipse(z) for z in (([head] if head else [])+list(brace))],
                  [_ellipse(z) for z in (([body] if body else [])+list(trunk))],
                  arm=[_ellipse(z) for z in arms],pin=[_ellipse(z) for z in fixed],
                  lock=[_ellipse(z) for z in tips],axis=axis,gain=gain,bias=bias,roll=roll,tag=tag)


def c(keys,actor,reason,*members,fixed=(),label='marked'):
    """Share one silhouette only between individually inspected IDs."""
    members=copy.deepcopy(members)
    for i,body in enumerate(members):
        if not body['tag']:
            body['tag']='figure-'+str(i+1)
        if i%2:
            body['bias']*=-1
        body['pin'].extend([_ellipse(z) for z in fixed])
    for key in keys.split():
        assert key not in CARDS and key not in HOLD,key
        CARDS[key]=dict(people=list(members),actor=actor,reason=reason,origin=label+':'+keys.split()[0],
                        rect=[0,0,800,600])


def hold(keys,reason):
    for key in keys.split():
        assert key not in CARDS and key not in HOLD,key
        HOLD[key]=reason


def layout_for(row):
    visual=CARDS.get(row['variant'])
    return copy.deepcopy(visual) if visual else None


def register():
    # Each batch lists concrete approved names rather than guessing exposure
    # from a role, route or a neighbouring suffix.
    import ensemble, chapters, everyday, finale, reclassified
    for batch in (ensemble, chapters, everyday, finale, reclassified):
        batch.place(a,c,hold)
    assert not set(finale.VISUAL_EXCLUSIONS).intersection(CARDS)
    HOLD.update(finale.VISUAL_EXCLUSIONS)


register()

