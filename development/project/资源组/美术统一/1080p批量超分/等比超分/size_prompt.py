"""Return the required first paragraph of each full-frame upscale request."""
from math import gcd
import sys

def target_size(width, height):
    """Smallest whole-pixel canvas with the exact source ratio and no downscale."""
    if min(width, height) < 1:
        raise ValueError("输入宽高必须为正整数")
    common = gcd(width, height)
    u, v = width // common, height // common
    k = max(1920 // u + 1, 1080 // v + 1, common)
    return u * k, v * k


def size_prompt(width, height, alpha=False):
    w, h = target_size(width, height)
    return (f"Return one full-frame PNG exactly {w} pixels wide by {h} pixels high "
            f"({w}×{h} px). Use these exact dimensions without oversizing. The image file itself must be wider than 1920 pixels "
            f"AND taller than 1080 pixels. The input is {width}×{height} px. "
            "Upscale the entire original at a uniform scale, keeping the same aspect "
            "ratio, all four original edges, composition and object positions. "
            "Do not outpaint, crop, stretch, add margins, or place the picture inside a larger canvas. "
            "The game viewport will be cropped separately."
            + (" Preserve the original alpha silhouette and transparent gaps." if alpha else ""))

if __name__=="__main__":
    print(size_prompt(int(sys.argv[1]),int(sys.argv[2]),"--alpha" in sys.argv[3:]))
