"""Two specific changes after visual comparison with the set05 capture."""
from oriented import oriented
from polish import gate

def settled():
    rows=oriented()
    # The lower white band abuts purple lip paint. Hold both bands fixed and
    # use the existing upper contour, with a broad shoulder under the hair.
    r=rows['portrait:dai01b']
    r.update(lift=1.0, rest=.805, gate=gate(r,[
        (396,0),(400,.39),(405,.54),(412,.60),(425,.65),(434,.65),
        (442,.70),(448,.56),(452,.34),(456,0)]))
    # A nearly horizontal sawtooth row. Taper the much deeper middle so the
    # center and the shallower shoulders have approximately the same travel.
    r=rows['portrait:lr201h']
    r.update(lift=.62, rest=.67, gate=gate(r,[
        (585,0),(616,0),(621,.33),(625,.88),(630,1),(636,.93),(645,.75),
        (657,.66),(683,.645),(704,.69),(714,.85),(722,1),(727,.72),
        (730,0),(763.35,0)]))
    return rows
