"""Read-only recheck, including deliberate near misses. Run with python -B."""
import argparse
from package_check import portraits, inspect_pack, title_and_classroom, COMBO, packets
from screenings import *


def verify():
    args=argparse.ArgumentParser()
    args.add_argument("--archive",action="store_true")
    args.add_argument("--media",action="store_true")
    opts=args.parse_args()
    freeze=read(HERE/"freeze.json")
    for p,h in freeze["sha256"].items():
        check(sha(HERE/p)==h,p)
    rng=np.random.default_rng(12427)
    src=rng.standard_normal(22050)
    for n in [-735,0,735]:
        check(best_lag(src,np.roll(src,n))==n,"lag control")
    toy=b"OggS"+bytes([0,4])+bytes(20)+bytes([3,3,3,3])+b"abcDEFghi"
    packed=b"".join(struct.pack("<II",31,3)+p for p in [b"abc",b"DEF",b"ghi"])
    check(packets(toy,packed)["vorbis_packets_in_sequence"]==3,"ordered packet control")
    for case in [packed[:-1],packed[11:]+packed[:11]]:
        try:
            packets(toy,case)
        except ValueError:
            continue
        raise ValueError("missing or reordered packet not rejected")
    audio=read(HERE/"audio.json")
    notes=(HERE/"听取.md").read_text("utf-8")
    check(len(audio["actors"])==34 and all(("| "+v["voice"]+" |") in notes for v in audio["actors"].values()),"listening log")
    if opts.archive:
        result=assets()
        previous=read(HERE/"assets.json")
        for d in [result,previous]:
            d.pop("seconds")
        check(result==previous,"source archive")
    if opts.media:
        check(voices()==audio,"audio")
        pkg=read(HERE/"package.json")
        check(pkg["stage"]==title_and_classroom() and pkg["links"]==portraits(),"stage links")
        check(pkg["speech_sha256"]==sha(COMBO/"motion/faces/speech.json"),"speech")
        check(pkg["baseline"]==inspect_pack(W/"AsukaMotion.pck"),"PCK")
        films=read(HERE/"screenings.json")
        check(films["original39"]==check_program(E/"全量试演.mp4",T/"release/film02",S39,False),"39")
        check(films["speech18"]==check_program(SHOW/"preview.mp4",SHOW,S18,True),"18")
        check(films["pixels18"]==json.loads(json.dumps(pixel_check_18())),"pixel traces")
    print(freeze["version"],len(freeze["sha256"]),"verified, --archive",opts.archive,"--media",opts.media)


if __name__=="__main__":
    verify()
