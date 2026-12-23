"""R50: precompute contour positions, no primary or secondary texture lookups on CPU."""
from pathlib import Path
import lab
import programs3
from profile_event import exact, sha, replace

HERE=Path(__file__).resolve().parent
lab.LOCK.update({
    HERE/"programs2.py":"fac7c4eedb8a9751768f704e087c2bcab38a64856e16aff061af14aa30b06094",
    HERE/"lab.py":"95ce76a8377e4808203e2a4d4f9b0b226b8918ff53a6d2f71123160803e2e16c",
    HERE/"programs3.py":"fe9c7b45ecda08b1f1bec2b4cce553b35e8f50adedcfe3e787b11820af495cc4",
    HERE/"taps.gdpart":"b68c13a5e81f9a66e5f08dd67e99c21f5cc6c9fa70c05cbb7ecfc007ae45b8dc",
    Path(__file__).resolve():sha(exact(Path(__file__).resolve()))
})
original=lab.source


def source(styles):
    anchor=b'\t\trow.bound=Time.get_ticks_usec()'
    block=b'\t\tif key.begins_with("taps"):_lab_taps(paper)\n'
    return replace(original(styles),anchor,block+anchor)+b'\n'+(HERE/"taps.gdpart").read_bytes()


lab.source=source
lab.programs.variants=programs3.variants

if __name__=="__main__":
    lab.main()
