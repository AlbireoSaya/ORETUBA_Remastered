"""Adjustments made while comparing the fixed set02 and set04 samples."""
import profiles
from refinements import refine


def gate(row, points):
    first, last = row['x']
    n = len(row['upper'])
    return [round(profiles.interp(points, first + j * (last-first)/(n-1)), 3)
            for j in range(n)]


def polished():
    rows = refine()
    def adjust(names, ramp=None, **options):
        for k in names.split():
            r = rows['portrait:' + k]
            r.update(options)
            if ramp:
                r['gate'] = gate(r, ramp)
    # The shadow ends near y393 at x431..443, 13-15 px below the lower line.
    adjust('ban01d', carry=15.5, rest=.64, lift=.38)
    # The tooth rows no longer coalesce into a broken line on a speech pause.
    # Carry the light painted on the lower lip along with the lower outline.
    adjust('lr201a', rest=.63, lift=.42, carry=13)
    adjust('lr201c', rest=.63, lift=.42, carry=12)
    adjust('lr201h', rest=.705, lift=.46, carry=2,
           ramp=[(585,0),(617,0),(624,.79),(639,1),(660,.91),
                 (690,.91),(709,1),(723,.76),(731,0),(764,0)])
    # The goatee leaves little skin below the tooth. Raise the upper lip more.
    adjust('chi01', gap=14.6, lift=.63, enamel=.50)
    adjust('chi01b', gap=25.2, lift=.50, enamel=.53)
    adjust('chi01i', gap=19.0, lift=.66, enamel=.47)
    # Ease from the fixed cigarette into the moving lip over a broad crescent.
    adjust('chi01a', rest=.605, lift=.46, carry=5,
           ramp=[(434,0),(442,.14),(454,.49),(469,.87),(484,1),
                 (501,.97),(519,.67),(529,.34),(532,0)])
    adjust('chi01c', rest=.57, lift=.45, carry=5.5,
           ramp=[(427,0),(437,.19),(451,.62),(466,.93),(482,1),
                 (502,.97),(519,.63),(528,.23),(531,0)])
    adjust('chi01d', rest=.675, lift=.46, carry=2,
           ramp=[(434,0),(445,.26),(461,.66),(478,.94),(490,1),
                 (505,.98),(524,.74),(533,.32),(536,0)])
    adjust('chi01f', rest=.715, lift=.43, carry=2,
           ramp=[(408,0),(423,.46),(439,.84),(451,.98),(479,1),
                 (500,.90),(514,.52),(524,.17),(529,0)])
    # Preserve the purple lipstick and inner row of white below the tongue.
    adjust('dai01 dai01a', enamel=.67)
    adjust('dai01b', rest=.74, lift=.47, carry=5)
    adjust('mar01d', enamel=.65, gap=20.5)
    adjust('eri01h', rest=.32)
    adjust('mas01h', rest=.46, carry=6)
    adjust('sak01c sak02c', rest=.72, lift=.44, carry=2)
    return rows

