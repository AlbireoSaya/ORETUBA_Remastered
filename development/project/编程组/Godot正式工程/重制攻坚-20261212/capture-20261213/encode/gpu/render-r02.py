"""J1 H.264 AMF entry. Same CLI, sealed inputs, frame clock and QA as CPU r04."""
from pathlib import Path
import hashlib
import sys
import types

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
R04 = HERE.parents[1] / "r04"
HASHES = {
    "render.py": "97200575eede3b697039f67fc3d34d10330300956ade7a3669c01ec88cf2a747",
    "chapter.py": "1037a8d686bf985b94e43cf2e61c69010b73c0528a1b21243002d320c17bc004",
    "film_boundary.py": "64578c8e5b9859218ba386ded47b087c10ad3b24ac4934f888fd705408d1753e",
}
SELF = hashlib.sha256(HERE.read_bytes()).hexdigest()


def source(name):
    data = (R04/name).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise RuntimeError("Unreviewed r04 code: " + name)
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def once(code, before, after):
    if code.count(before) != 1:
        raise RuntimeError("Unexpected binding: " + before[:60])
    return code.replace(before, after)


def single_pass(data):
    # The r04 loader has already validated the release hash and bound X/E paths.
    # Keep its native slots, fourcc, timeline, hold, audio, rate and output checks.
    code = data.decode("utf-8-sig").replace("\r\n", "\n")
    lo = code.index('    profile=["-c:v","libx264"')
    hi = code.index('    second_input=',lo)
    code = code[:lo] + '''    src=input_video(master,seek)
    skipped=start-round(float(seek or 0)*RATE)
    preconvert=segment["kind"]=="story" and held_frames>max(0,skipped)
    if preconvert:
        # Scale only changes colour space, never temporal order or dimensions.
        # Convert decoded pictures once. fps/tpad still reconstruct exact source slots.
        clock,body=frame_filter.split(",scale=iw:ih:",1)
        matrix,border=body.split(",pad=",1)
        frame_filter="scale=iw:ih:"+matrix+","+clock+",pad="+border
    profile=["-c:v","h264_amf","-usage","transcoding","-quality","quality","-rc","cbr",
             "-filler_data","0","-profile:v","high","-level:v","4.2","-pix_fmt","yuv420p","-g","120",
             "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-color_range","tv",
             "-fps_mode","passthrough"]
''' + code[hi:]
    code = once(code, 'log=out/("pass-2.log" if attempt==1 else f"pass-2-adjustment-{attempt-1}.log")',
                '''log=out/f"amf-{attempt}.log"
        qlimit=["-qmax","24"] if attempt==1 else []''')
    code = once(code, '"-b:v",str(rate_setting),"-pass","2","-af",af',
                '''*qlimit,"-b:v",str(rate_setting),"-maxrate",str(rate_setting),
                  "-bufsize",str(2*rate_setting),"-af",af''')
    code = once(code, '"second_pass_encoder_bps":rate_setting',
                '''"single_pass_encoder_bps":rate_setting,"amf_qmax":24 if qlimit else None,
                  "amf_quality":"quality","amf_rate_control":"cbr","amf_attempts":attempt,
                  "matrix_before_hold_reconstruction":preconvert''')
    # The CPU-only low-quantizer exception cannot be inferred from AMF logs.
    code = once(code, 'content_limit=static_quality(master,staged,frame_filter,frame_count,held_frames,log,samples,encoding)',
                'content_limit=None')
    return code.encode("utf-8")


def sparse_picture(code):
    # select is indexed from the retained 60 Hz sequence. Do it after trim and
    # setpts, before the expensive per-pixel colour conversion or crop.
    return once(code, 'vf = filters+","+selection+",scale=320:240:flags=area,format=gray"',
                '''if filters.startswith("crop="):
            selected = selection+","+filters
        else:
            clock, colour = filters.split(",scale=iw:",1)
            selected = clock+","+selection+",scale=iw:"+colour
        vf = selected+",scale=320:240:flags=area,format=gray"''')


def load(name, code):
    path = R04/(name+".py")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.AMF_HERE = HERE
    module.AMF_SELF = SELF
    module.AMF_HASHES = HASHES
    module.single_pass = single_pass
    sys.modules[name] = module
    exec(compile(code, str(path), "exec"), vars(module))
    return module


def setup():
    sys.path.insert(0,str(R04))
    text = source("render.py")
    text = once(text, 'ROOT = CODE.parents[6]', 'ROOT = CODE.parents[6]\nHERE = AMF_HERE')
    text = once(text, 'lib.SOURCE_SHA = sha(HERE)',
                'need(sha(HERE)==AMF_SELF, "AMF entry changed")\n    lib.SOURCE_SHA = AMF_SELF\n    code = single_pass(code)')
    text = once(text, 'encoder="libx264", passes=2', 'encoder="h264_amf", passes=1, r04_sha256=AMF_HASHES')
    core = load("render",text)
    chapter = sparse_picture(source("chapter.py"))
    chapter = once(chapter, 'picture=picture_check, mix=mix_check,',
                   'picture=picture_check, mix=mix_check, amf_script_sha256=AMF_SELF,')
    load("chapter",chapter)
    source("film_boundary.py")
    return core


if __name__ == "__main__":
    setup().main()
