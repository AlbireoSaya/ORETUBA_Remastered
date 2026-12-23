"""Render the uncut R02 video and a pixel-aligned view of both performances."""
import argparse
import json
import re
import subprocess
from private import TEMP, check, digest, write

CAPTION = r"drawtext=fontfile='C\:/Windows/Fonts/msyh.ttc':fontsize=28:fontcolor=0xF4FBFF:y=663:x="
COLOR = "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p"


def prepare(directory, count):
    frames = directory / "frames"
    assert len(list(frames.glob("frame*.jpg"))) == count
    probe = json.loads((directory / "probe.json").read_bytes())["records"]
    seq = [probe[str(i)] for i in range(count)]
    assert all(abs(p["dt"] - 1/60) < 1e-6 and p["summer"] and not p["paused"] for p in seq)
    return ["-framerate", "60", "-i", str(frames / "frame%04d.jpg")], seq


def encode(path, flags, count, size):
    check(not path.exists(),path)
    cmd = ["ffmpeg", "-n", "-v", "error", *flags, "-an", "-frames:v", str(count),
           "-c:v", "libopenh264", "-b:v", "23000k", "-g", "120", "-threads", "4",
           "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-movflags", "+faststart", str(path)]
    subprocess.run(cmd, check=True)
    stream = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
          "stream=width,height,codec_name,r_frame_rate,nb_read_frames,duration", "-of", "json", str(path)]))["streams"]
    check(stream == [dict(width=size[0], height=size[1], codec_name="h264", r_frame_rate="60/1",
                          nb_read_frames=str(count), duration=f"{count/60:.6f}")], stream)
    receipt = dict(stream[0], bytes=path.stat().st_size, sha256=digest(path), args=cmd)
    write(path.with_suffix(".json"), receipt)
    print(path, receipt["bytes"], receipt["sha256"], flush=True)


def split_screen():
    return ("[0:v]crop=960:640:0:0[left];[1:v]crop=960:640:0:0[right];"
            "[left][right]hstack=inputs=2:shortest=1,pad=1920:720:0:0:color=0x102337,"
            "drawbox=x=0:y=640:w=960:h=4:color=0x8EB0C9:t=fill,"
            "drawbox=x=960:y=640:w=960:h=4:color=0x40DCC2:t=fill,"
            + CAPTION + "480-text_w/2:text='r01   调整前',"
            + CAPTION + "1440-text_w/2:text='r02   调整后',"
            + COLOR + "[out]")


def make(label):
    check(re.fullmatch("[a-z0-9-]+", label), "invalid label")
    run = TEMP / label
    args, current = prepare(run, 840)
    reference, original = prepare(TEMP / "baseline-film", 720)
    delta = max(abs(x["t"] - y["t"]) for x, y in zip(current, original))
    check(delta < 1e-7 and all(x["title"] == y["title"] for x,y in zip(current, original)), "timeline mismatch")
    encode(run / "summer.mp4", [*args, "-vf", COLOR], 840, (1440,1080))
    encode(run / "compare.mp4", [*reference, *args, "-filter_complex", split_screen(), "-map", "[out]"],
           720, (1920,720))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    make(parser.parse_args().label)
