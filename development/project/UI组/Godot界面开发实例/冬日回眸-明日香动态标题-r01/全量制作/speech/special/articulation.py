"""Portrait-specific revisions after checking the angled and puckered shapes."""
from polish import polished, gate


def pucker():
    rows = polished()
    # TEN01E has two adjoining curves. Open the measured inside seam and retain
    # the outer curves. Shade the very small opening with TEN01G's own recess.
    r = rows["portrait:ten01e"]
    r.update(gap=13.5, lift=.46, depth=[375.5, 340.5],
             gate=gate(r, [(422, 0), (424, .68), (426, .96), (429, 1),
                           (432, 1), (435, .68), (437, .29), (439, 0)]))
    return rows
