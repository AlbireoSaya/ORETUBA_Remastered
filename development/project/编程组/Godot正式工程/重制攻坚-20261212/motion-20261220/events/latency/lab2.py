"""Run another set of shaders through the byte-identical authorized lab01 host."""
import hashlib
from pathlib import Path
import lab
import programs2
from profile_event import exact, sha

HERE=Path(__file__).resolve().parent
lab.LOCK.update({
    HERE/"programs2.py":"fac7c4eedb8a9751768f704e087c2bcab38a64856e16aff061af14aa30b06094",
    HERE/"lab.py":"95ce76a8377e4808203e2a4d4f9b0b226b8918ff53a6d2f71123160803e2e16c",
    Path(__file__).resolve():sha(exact(Path(__file__).resolve()))
})
lab.programs.variants=programs2.variants

if __name__=="__main__":
    lab.main()
