"""SAK01I / SAK02I. Ground truth measured along the normal of the upper lip."""
from teeth import alignment

def rectangles():
    # Source edge follows the vector (80,-20). With the original rim fixed at
    # y=409.5 in local coordinates, no neck skin is pulled up under the mouth.
    return {'portrait:' + key: {
        'kind':'cavity', 'x':[419+dx,516+dx],
        'upper':[355.5]*33, 'lower':[409.5]*33, 'safe':[337,412.5],
        'turn':[468+dx,382,-.2449786631], 'lift':1.0, 'gap':54,
        'rest':.68, 'gate_width':.024
    } for key,dx in [('sak01i',0), ('sak02i',6)]}

def oriented():
    rows=alignment()
    rows.update(rectangles())
    return rows
