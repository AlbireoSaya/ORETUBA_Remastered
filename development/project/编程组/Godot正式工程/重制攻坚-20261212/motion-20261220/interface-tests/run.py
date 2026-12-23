"""Private-seat entry for the title and settings. Offline commands never instantiate Godot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

if not sys.dont_write_bytecode or not __debug__:
    raise SystemExit("Use python -B without -O")
from matrix import CASES, RESUME, SETS, plan, selftest

HERE = Path(__file__).resolve().parent
F = HERE.parent
ROOT = next(p for p in F.parents if (p / "Galgame.md").is_file())
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
OUT = I / "interface-tests"
GAME = ROOT / "成品/我们没有翅膀 重制版"
LEGACY = ROOT / "临时/Wingless-Settings-20261220/qa/host"
DONOR = ROOT / "临时/r40native/release/last8-save"
PROFILE = Path("Wingless/Candidate-20261212-RC02")
PACK = "Wingless.pck"
BASE = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
PIN_ROOT = "bc971e010e0ae0ec8933e403cb8a5ba4c0586d627015e99db687ea7756e62fe5"
PIN_DONOR = "d379063c8faa1d8910e9bdf0f23428cccee67fdee02e1b1b1598676ab357a0f9"
PIN_ENDINGS = "bcea26db469f8be39089967f7de5a6854572407c639c45f22d6e9d2d1962a27b"
PIN_RULES = "47ba61fb14b8cca5d68e43721fec18dabb6ae1ed0ff8ab0835589cf7ad3b13a5"
UI01_PCK = "1c16d862a4d039c3b7ae99d09d3cb5ef099424ef0a5067230f9e9cb4c1124828"
UI01_DELTA = "847566ac2b2d191bbea69cbffc4299aeeea506477d70ab21075e787e0f699c14"
UI01_ASSETS = "3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493"
UI02_ASSETS = "be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57"
RESOURCE02 = "resources:r02:fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4"
UI01_MODULES = [
    "bridge:r01:6c7b182f872e1cf7498744704eea3f65c47d3aa7bedee5e7914334285443cbc4",
    "endings:r01:32be88eb10fe57988c53b246b66449b9391fd216dc851d4d4324370ace5c8902",
    "options:r02:198d61b1515615665fd01b1af92a1eff64c2cb65ec3c6d5ff76e240492d28ba5",
    "resources:r01:f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107",
    "title:r01:e81d59ba768b0c5547bc12cebcedc6106f988b445eb356a8f26f2fd9fb25e896",
]
RUNTIME = ("formal/player.gd", "motion/bridge.gd", "motion/resources.gd", "motion/resources/index.json",
           "motion/title.gd", "motion/endings.gd", "system/settings.gd")
ADDITIONAL = ("motion/actors.gd","motion/events.gd","motion/identity.gd","motion/voice.gd")
COMBINED_MODULES = sorted([*UI01_MODULES[1:],
    "actors:r01:b614e6da1f2e25e2e8da40ac7a3c765874ed6fac5fca946c6d8ddae893aab21c",
    "bridge:r02:33622d007e93d24df924938eec98929fc241f6c9cdcabd0bae7e400353aaf61b",
    "events:r01:09aa5568b444c45a5b629483245c7d1440ef47138ed681ab3a372e0eac46a227",
    "identity:r01:ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3",
    "voice:r01:263caeeaa923fb30a4dae25da4bbcd2952b87475544edd666f258e80bf7a4e0f",
])
COMBINED02_MODULES = sorted([x for x in COMBINED_MODULES if not x.startswith(("events:","bridge:"))]+[
    "bridge:r03:6f001278889d775e571915641551ebf47c5055de650ed49a758f065e2c469baa",
    "events:r02:a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de",
])
COMBINED07_MODULES = sorted([x for x in COMBINED02_MODULES if not x.startswith(("actors:","events:","bridge:"))]+[
    "actors:r04:4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667",
    "bridge:r07:ff00346e56561c854fb51b4f2bdc6175fe4baf8b5d07f501471d65940acc1978",
    "events:r03:2a65f146f7816bb40d7a80badf90b9f0d2bcce471759fc05fbeee142c7d1e334",
    "performance:mix05:8402d880a28790a1e21e26e1322b6f139d6874e35b23d9093bfe549bdf866277",
])
LOAD07 = "d44e4f542b22e24465bb664665eae8c1f9c54d085485a46454282e6a23e7b116"
COMBINED08_MODULES = sorted([x for x in COMBINED07_MODULES if x.startswith(("endings:","events:","voice:","options:"))]+[
    "actors:r06:4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803",
    "bridge:r09:0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca",
    "identity:r03:57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb",
    "performance:mix07:c23c1defb90d38eae15775660d418a9003c2dbbe03a9f46bf1fec47f27f35613",
    "title:r02:e0a876f2988ca88ed81360cdff2761bee8b09c75cf6dfa83b020521ece429c4d",
    RESOURCE02,
])
# join08c is the signed joint trial. The earlier join08 plan used a different bridge.
PINS08 = ("20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5",
          "ce018fa110ebfb05d1ed6aa8c096a777e2c7e90120b4d23b491f3b3ebabc14ce",
          "c0182e9e0493efcb4575d96dc42394d48cfe6ad8ae8cfcabd5710947f3474dd7")
SYNC08 = "events-sync:r01:c48baf116d270f751343377b4d587f4388960d22093c5376263dc927af06648c"
MARKER08 = "82dc3c905a6732b06db023cd2ad1452d09cf540a107b7a87164e4feca6cdff61"
ASSET_INPUTS = {
    UI01_MODULES[3]:(I/"resources/WinglessMotion.assets",79992215,UI01_ASSETS,
        "3671323204971a4d6b8dceb31d83a8b9ba59eefbfe6f7e69ab499adda3e5f959",
        "4cc7d50e75bbda78d20dc0978a35d45c49e05ea181603fb1dd7fd37407ec7735"),
    RESOURCE02:(I/"resources/r02/WinglessMotion.assets",80541297,UI02_ASSETS,
        "d99019d31f04ee5016678c7b5b78bd1667f8bdd7ae125456e886f2039261d0bb",
        "3b529f1fc862b0798f51c27ddfcb0d7888f0e2c474812b271d3508cea4262a00"),
}
MECHANISMS = ("gallery-help","misaki-old","misaki-denied")
DIAGNOSTICS = {
    "combined07":("be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2",
                  "d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341",
                  "wingless-motion-combined-diagnostic/1",COMBINED07_MODULES),
    "interface01":(UI01_PCK,UI01_DELTA,"wingless-motion-interface-diagnostic/1",UI01_MODULES),
    "combined01":("710a674a56c9b0ab6ee107bb7da185fc208010d670c2cd4d3c2017eebc9635b2",
                  "4309dbb16c5d175ef6638fc61bb2ae8d188981a5b121ed0c6b770b5b678557c6",
                  "wingless-motion-combined-diagnostic/1",COMBINED_MODULES),
    "combined02":("db386d00557d5171588968603c8d21cf2b1281a7db18f9db33c74b6512cee693",
                  "79805a56d17ee8c85d2d1101f27dae49fa4a41091346fcb7df79b0d08863075f",
                  "wingless-motion-combined-diagnostic/1",COMBINED02_MODULES),
}
RULES = F / "endings/tests/probe.gd"
PROBE = HERE / "tests/interface.gd"
FLOW = HERE / "tests/flow.gd"
HELP = HERE / "tests/help.gd"
COMPACT = HERE / "tests/combined.gd"
EXIT = HERE / "tests/exit.gd"
SOURCES = [Path(__file__).resolve(), HERE / "matrix.py", HERE / "help_model.py", PROBE, FLOW, HELP,
           COMPACT, EXIT, HERE / "mechanisms.py", RULES, F / "metrics/seat.py"]
CONTENT = "[content]\nall_ages=true\n"
MEDIA = ["formal_data", "np-media", "prelude-source"]
SAVES = {
    "formal-save-mode/active.a.dat": "720663c4fedc9d70c4ce5721077ba572d07d720108815c6c07b74056c109c523",
    "formal-saves-cleared/auto-01.a.save": "4b87527431d34bf245d94b984e9f618f3bf3056d68cbef0bfef8e385548fe623",
    "formal-saves-cleared/profile.a.save": "cc7c341cedf397a3ee205afaf1b1eca9c2a1762e92f3ec47be64f52eacdeb114",
    "formal-saves-cleared/profile.b.save": "e21f5b6736af59bfd3e0b0f1dedf3d468058d038be82e9e98e957e653833ed35",
    "formal-saves-cleared/slot-02.a.save": "df71408233e26c08c60497daf7369328839b5d1575e8cbf3ee203f843ab9643f",
}


def require(ok, message):
    if not ok:
        raise RuntimeError(str(message))


def plain(p, directory=False):
    require(p.drive.upper() == "X:" and p.is_absolute() and p.is_relative_to(ROOT)
            and p.resolve(strict=True) == p and (p.is_dir() if directory else p.is_file()), p)
    return p


def ident(s):
    require(re.fullmatch("[a-z][a-z0-9_-]{0,40}", s) and s not in {"aux", "nul", "prn", "con", "com1", "lpt1"}, s)
    return s


def digest(p):
    with plain(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fixed(p, sha):
    require(re.fullmatch("[a-f0-9]{64}", sha) and digest(p) == sha, "identity: " + str(p))
    return p


def read(p):
    return json.loads(plain(p).read_bytes())


def put(p, obj):
    plain(p.parent, True)
    require(p.is_relative_to(OUT), p)
    with p.open("x", encoding="utf8", newline="\n") as file:
        json.dump(obj, file, ensure_ascii=False, indent=2)
        file.write("\n")


def relative(p):
    return p.relative_to(ROOT).as_posix()


def mkdir(p):
    require(p.is_relative_to(OUT) and p.resolve() == p, p)
    plain(p.parent, True)
    p.mkdir()
    return plain(p, True)


def fingerprint():
    return {relative(p): digest(p) for p in SOURCES}


def side_inputs():
    root = read(fixed(I / "base/root.json", PIN_ROOT))
    src = {}
    for key, item in root.items():
        if key == PACK or not key.endswith((".exe", ".dll", ".pck", ".cfg", ".gd")):
            continue
        candidate = (I / "base/backup" if item["backup"] else LEGACY) / key
        src[key] = fixed(candidate, item["sha256"])
        require(candidate.stat().st_size == item["bytes"] and not candidate.samefile(GAME / key), key)
    require({"Wingless.exe", "override.cfg", "wingless_display_1440.gd", "wingless_display_1440.pck"} <= src.keys(), "host")
    for key in MEDIA:
        plain(GAME / key, True)
    fixed(RULES, PIN_RULES)
    return src


def resource_input(meta):
    seals=[s for s in meta["modules"] if s.startswith("resources:")]
    require(len(seals)==1 and seals[0] in ASSET_INPUTS,"unknown or mixed resource seals")
    path,size,sha,index,contract=ASSET_INPUTS[seals[0]]
    require(meta["sidecars"].get("WinglessMotion.assets")=={"source":relative(path),"bytes":size,"sha256":sha}
            and meta["overlay"]["motion/resources/index.json"]["sha256"]==index
            and meta["overlay"]["motion/resources/contract.gd"]["sha256"]==contract,
            "resource archive, index, contract or path is not from this version")
    return path,sha


def load08(pin,delta,preload):
    require(preload,"combined08 requires the external --preload-sha256")
    require((pin,delta,preload)==PINS08,"combined08 signed PCK, delta or preload identity")
    proof=read(fixed(I/"release/load-08/verdict.json",preload))
    require(proof["ok"] is True and proof["label"]=="combined08" and
            (proof["pck"],proof["delta"])==(pin,delta),"combined08 preload mismatch")
    return (pin,delta,"wingless-motion-combined-diagnostic/1",COMBINED08_MODULES)


def package(revision, pin, cases, delta=None, diagnostic=False,preload=None):
    require(not preload or (revision=="combined08" and diagnostic),"unexpected external preload")
    if revision == "base":
        require(cases == ["baseline"] and pin == BASE and not diagnostic and not delta, "Baseline only")
        return {PACK: fixed(I / "base/backup" / PACK, BASE)}, {}
    require("baseline" not in cases, "Do not combine packages")
    folder = plain(I / "release" / ident(revision), True)
    require(delta, "candidate requires --delta-sha256")
    meta = read(fixed(folder / "delta.json", delta))
    package = fixed(folder / PACK, pin)
    require(meta["pck"] == pin and meta["label"] == revision and meta["base"] == BASE
            and meta["bytes"] == package.stat().st_size, "release delta")
    from motion_pack import pk, MARKER
    members = pk.parse(package.read_bytes())
    asset,asset_sha=resource_input(meta)
    if diagnostic:
        spec=load08(pin,delta,preload) if revision=="combined08" else DIAGNOSTICS.get(revision)
        require((pin, delta, meta["format"], meta["modules"]) == spec and
                meta["diagnostic"] is True and meta["publishable"] is False and
                meta["diagnostic_marker"] == MARKER and MARKER in members and
                hashlib.sha256(members[MARKER]).hexdigest() == meta["qa_marker_sha256"] and
                asset_sha==(UI02_ASSETS if revision=="combined08" else UI01_ASSETS),
                "QA signature, scope or physical marker mismatch")
        marker = json.loads(members[MARKER])
        require(marker["diagnostic"] is True and marker["publishable"] is False and marker["label"]==revision
                and marker["modules"]==meta["modules"] and marker["base"]==BASE,"embedded QA identity")
        if revision=="combined08":
            require(set(cases)<=set(MECHANISMS) and meta["bindings_verified"] is True and
                    meta["parent_delta"]==DIAGNOSTICS["combined07"][1] and
                    marker["qa_patch"]==meta["qa_patch"]==SYNC08 and meta["qa_marker_sha256"]==MARKER08 and
                    marker["approved_diagnostic_inputs"]==meta["approved_diagnostic_inputs"] and
                    meta["approved_diagnostic_inputs"]=="eacada5942573f6f5ba3086d2c6f0653b1596a9f4b5b0bfde077fb50991bb755",
                    "combined08 scope")
            for key in [*COMBINED08_MODULES,meta["qa_patch"]]:
                owner,_,seal=key.split(":")
                fixed(folder/"seals"/(owner+".json"),seal)
        if revision=="interface01":
            require(set(cases)<={"cold","early","domain-empty"}, "retired five-module scope")
        if revision=="combined01":
            require(set(cases)<={"flow-direct","flow-return","prelude","misaki-old","misaki-denied","domain"},
                    "combined01 is scoped to the integration regressions")
        if revision=="combined02":
            require(set(cases)<={"flow-direct","flow-return","prelude","misaki-old","misaki-denied","domain","gallery-help"},
                    "combined02 is scoped to the integration regressions")
        if revision=="combined07":
            require(set(cases)<=set(MECHANISMS),"combined07 is restricted to merged UI checks")
            verdict=read(fixed(I/"release/load-07/verdict.json",LOAD07))
            require(verdict["ok"] is True and verdict["label"]==revision and
                    (verdict["pck"],verdict["delta"])==(pin,delta),"combined07 preload")
    else:
        require(meta["format"]=="wingless-motion-candidate/1" and not meta.get("diagnostic") and MARKER not in members
                and revision not in DIAGNOSTICS and revision!="combined08" and
                all(pin!=entry[0] for entry in DIAGNOSTICS.values()),
                "no diagnostics on production path")
    expected=RUNTIME if revision=="interface01" else RUNTIME+ADDITIONAL
    if revision in ("combined07","combined08"):
        expected=(*expected,"formal/ot_approx_transition_adapter.gd","formal/otv_full_stage_host.gd")
    if asset_sha==UI02_ASSETS:
        expected=(*expected,"motion/resources/contract.gd","motion/title/routes/eyes/lid.gdshader")
    if "gallery-help" in cases:
        from help_model import EVENT_PIN, authorized_candidate
        require(EVENT_PIN in meta["modules"] or (revision=="combined07" and meta["modules"]==COMBINED07_MODULES)
                or (revision=="combined08" and meta["modules"]==COMBINED08_MODULES)
                or (not diagnostic and any(
            re.fullmatch(r"events:r[0-9]+:[0-9a-f]{64}", s) and int(s.split(":")[1][1:])>=2 for s in meta["modules"])),
            "F1 needs events r02 or the later signed stable candidate")
        authorized_candidate(GAME)
        expected=(*expected,"gallery/viewer.gd","motion/events/surface.gd","motion/events/links.json")
    require(all(k in members for k in expected), "release members")
    runtime = {k: hashlib.sha256(members[k]).hexdigest() for k in expected}
    require(all(meta["overlay"][k]["sha256"] == v for k,v in runtime.items()), "unexpected runtime overlay")
    if diagnostic:
        runtime[MARKER] = meta["qa_marker_sha256"]
    require(hashlib.sha256(members["motion/endings.gd"]).hexdigest() == PIN_ENDINGS, "ending rules drift")
    records = {PACK: package}
    for name, item in meta["sidecars"].items():
        require(re.fullmatch(r"[a-zA-Z0-9_.-]+", name) and name not in (".", "..") and
                not name.lower().endswith((".dll", ".exe", ".pck", ".gd", ".cfg")), "sidecar name")
        p = ROOT / item["source"]
        require(p.is_relative_to(I/"resources") or p.is_relative_to(I/"voice"), "unexpected sidecar source")
        require(p.stat().st_size == item["bytes"], "sidecar size")
        records[name] = fixed(p, item["sha256"])
    require(records.get("WinglessMotion.assets")==asset,"missing or unexpected motion assets")
    return records, runtime


def donor():
    result = read(fixed(DONOR / "result.json", PIN_DONOR))
    require(result["frames"]["body"]["line"] == ["s01_01a.sob", "line-13"], "story donor")
    folder = plain(DONOR / "roaming" / PROFILE, True)
    require(plain(folder / "content-rating.cfg").read_text(encoding="utf8") == CONTENT, "rating")
    return {k: fixed(folder / k, sha) for k, sha in SAVES.items()}


def setup_profile(folder, scenario, batch):
    path = folder / "roaming" / PROFILE
    path.mkdir(parents=True)
    plain(path, True)
    (path / "content-rating.cfg").write_text(CONTENT, encoding="utf8", newline="\n")
    active = path
    if scenario["case"] in ("story","flow-return") or (scenario.get("probe_exit") and scenario["case"]=="baseline"):
        for key, src in donor().items():
            if scenario["case"]!="story" and key != "formal-save-mode/active.a.dat":
                continue
            dst = path / key
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, dst)
            fixed(dst, SAVES[key])
        active = path / "formal-saves-cleared"
        active.mkdir(exist_ok=True)
    if scenario["resume"]:
        old = batch / scenario["resume"]
        require(read(old / "verification.json")["ok"] is True, "restart requires its own successful prior launch")
        source = plain(old / "roaming" / PROFILE, True)
        require(plain(source / "content-rating.cfg").read_text(encoding="utf8") == CONTENT, "rating")
        # Only the produced settings file and personal profile slots cross a process boundary.
        for key in ["settings.cfg", "formal-saves/profile.a.save", "formal-saves/profile.b.save"]:
            if not (source / key).exists():
                continue
            dst = path / key
            dst.parent.mkdir(exist_ok=True)
            original = plain(source / key)
            require(original.stat().st_nlink == 1, "source profile link")
            shutil.copyfile(original, dst)
            fixed(dst, digest(original))
        require((path/"settings.cfg").exists() and (path/"formal-saves/profile.a.save").exists(), "restart inputs")
    if scenario["cfg"]:
        with (active/"settings.cfg").open("x", encoding="utf8", newline="\n") as file:
            file.write(scenario["cfg"])
    put(folder / "seed.json", {p.relative_to(path).as_posix(): digest(p) for p in path.rglob("*") if p.is_file()})
    put(folder / "scenario.json", {k:v for k,v in scenario.items() if k != "cfg"})


def create_host(batch, inputs, candidate):
    import _winapi
    host = mkdir(batch / "host")
    for k, src in (inputs | candidate).items():
        dest = host / k
        if k == "override.cfg":
            with dest.open("xb") as file:
                file.write(src.read_bytes() + b'\nR40Probe="*res://r40_probe.gd"\n')
            require(dest.stat().st_nlink == 1, "non-private override")
        elif k.endswith((".gd", ".cfg")):
            shutil.copyfile(src, dest)
        else:
            os.link(src, dest)
            require(plain(dest).samefile(src), "host link")
    for k in MEDIA:
        _winapi.CreateJunction(str(GAME / k), str(host / k))
        require((host / k).resolve(strict=True) == GAME / k, "media route")
    shutil.copyfile(PROBE, host/"r40_probe.gd")
    shutil.copyfile(FLOW, host/"flow_probe.gd")
    shutil.copyfile(HELP, host/"help_probe.gd")
    shutil.copyfile(COMPACT, host/"combined_probe.gd")
    shutil.copyfile(EXIT, host/"exit_probe.gd")
    shutil.copyfile(RULES, host/"endings_probe.gd")
    return host


def release_host(host, candidate):
    # Only revoke links this run just created, after the native process is gone.
    plain(host, True)
    for name, src in candidate.items():
        path = host / name
        require(plain(path).samefile(src), name)
        path.unlink()
    for key in MEDIA:
        junction = host/key
        require(junction.resolve(strict=True) == GAME/key, key)
        junction.rmdir()
    require(not any(os.path.lexists(host/k) for k in [*candidate, *MEDIA]), "host isolation")


def run_one(seat, batch, host, case, pins):
    dest = mkdir(batch / case)
    env = {}
    for key, part in (("APPDATA", "roaming"), ("LOCALAPPDATA", "local"), ("USERPROFILE", "home"),
                      ("TEMP", "temp"), ("TMP", "temp"), ("TMPDIR", "temp")):
        d = dest / part
        if not d.exists():
            mkdir(d)
        env[key] = str(plain(d, True))
    initial=plan(case)
    if pins.get("probe_exit") and case=="baseline":
        initial.update(cfg="",domain="cleared")
    setup_profile(dest, {**initial,"runtime":pins["runtime"],"diagnostic":pins["diagnostic"],
                         "probe_exit":pins.get("probe_exit",False),
                         "merged":pins["revision"] in ("combined07","combined08") or pins.get("merge_ui",False),
                         "asset_sha256":pins["package"].get("WinglessMotion.assets","")}, batch)
    env.update(BACKEND_OUTPUT=str(dest), BACKEND_CASE=case)
    cmd = [str(host/"Wingless.exe"), "--audio-driver", "Dummy", "--log-file", str(dest/"game.log")]
    require(digest(host/"r40_probe.gd") == pins["tools"][relative(PROBE)]
            and digest(host/"flow_probe.gd") == pins["tools"][relative(FLOW)]
            and digest(host/"help_probe.gd") == pins["tools"][relative(HELP)]
            and digest(host/"combined_probe.gd") == pins["tools"][relative(COMPACT)]
            and digest(host/"exit_probe.gd") == pins["tools"][relative(EXIT)]
            and digest(host/"endings_probe.gd") == PIN_RULES and fingerprint() == pins["tools"], "test drift")
    put(dest/"launch.json", {"case":case, "env":env, "command":cmd, "begin_ns":time.time_ns(), **pins})
    merged=pins["revision"] in ("combined07","combined08") or pins.get("merge_ui",False)
    terminal = seat.run(cmd, host, env, dest, timeout=195 if case == "gallery" or merged else 130)
    require(terminal["returncode"] == 0, f"native exit {case}")
    return verify(dest)


def verify(dest):
    log = plain(dest/"game.log").read_text(encoding="utf8", errors="replace")
    failures = [no for no,s in enumerate(log.splitlines(), 1) if "ERROR" in s or "Parse Error:" in s or "adaptation" in s]
    seat = read(dest/"seat.json")
    report = read(dest/"result.json")
    launched = read(dest/"launch.json")
    case = dest.name
    require(report["case"] == launched["case"] == case, "case")
    term = seat["terminal"]
    private = (term["desktop_mode"] == "private" and term["desktop_name"].startswith("d77_private_")
               and all(term[k] for k in ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok"))
               and not any(term[k] for k in ("observer_errors","launch_error","timed_out","returncode"))
               and not seat["faults"] and bool(seat["windows"]) and bool(seat["samples"]))
    failed = [k for k,v in report["checks"].items() if v is not True]
    scenarios = report["complete"] and all(report["checks"].get(k) for k in ("same_artwork","buttons","safe","ready","no_leak"))
    if case != "baseline":
        scenarios = (scenarios and report["checks"].get("first_list") and report["checks"].get("bridge")
                     and report.get("runtime") == launched["runtime"] and report.get("diagnostic") is launched["diagnostic"]
                     and report.get("asset_sha256") == launched["package"]["WinglessMotion.assets"])
    if case == "gallery":
        scenarios = scenarios and report.get("committed") == plan(case)["expected"] + ["auto"]
    if case == "story":
        scenarios = scenarios and report["checks"].get("return_2")
    if case == "cold":
        scenarios = scenarios and report.get("rules",{}).get("ok") is True and report["rules"]["checks"] >= 128
    if case == "gallery-help":
        scenarios = scenarios and all(report["checks"].get(s) for s in (
            "one_allowed","held_escape","held_click","advancing_escape","advancing_click","blink_after_escape",
            "blink_after_click","new_layer","detached_second","retired"))
    captures = {file: digest(dest/file) for file in report["screens"]}
    if launched.get("probe_exit"):
        from mechanisms import exit_pass
        require(not captures and not list(dest.glob("*.png")), "no diagnostic images")
        scenarios=scenarios and exit_pass(report,launched)
    elif launched["revision"] in ("combined07","combined08") or launched.get("merge_ui"):
        from mechanisms import pixels
        require(case in MECHANISMS and not captures and not list(dest.glob("*.png")), "unexpected image output")
        scenarios=scenarios and pixels(report)
    else:
        require(len(captures) == len(report["screens"]) and captures, "no approved presentation evidence")
    ok = bool(private and not failures and not failed and scenarios and report["ok"]
              and report["audio"] == "Dummy" and report["frames"] > 1 and report["elapsed_ms"] > 0)
    return {"ok":ok, "case":case, "failed":failed, "errors_at":failures, "checks":len(report["checks"]),
            "screens":captures, "private":private, "report":digest(dest/"result.json"), "seat":digest(dest/"seat.json"),
            "log":digest(dest/"game.log"), "launch":digest(dest/"launch.json")}


def validate_cases(cases):
    require(len(set(cases)) == len(cases) and all(c in CASES for c in cases), "invalid set")
    for i, name in enumerate(cases):
        if name in RESUME:
            require(RESUME[name] in cases[:i], "restart must follow its own source")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("offline", "preflight", "run", "verify"))
    ap.add_argument("--batch")
    ap.add_argument("--revision")
    ap.add_argument("--pck-sha256")
    ap.add_argument("--delta-sha256")
    ap.add_argument("--diagnostic", action="store_true")
    ap.add_argument("--probe-exit", action="store_true", help="only paired H12 cancel and admitted map return")
    ap.add_argument("--preload-sha256", help="external load-08 verdict for the eighth joint diagnostic")
    ap.add_argument("--merge-ui", action="store_true", help="run only the requested merged mechanisms on a signed candidate")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--set", choices=SETS)
    group.add_argument("--cases", nargs="+", choices=CASES)
    args = ap.parse_args()
    plain(I, True)
    if not OUT.exists():
        mkdir(OUT)
    plain(OUT, True)
    if not (OUT/"temp").exists():
        mkdir(OUT/"temp")
    os.environ.update({k: str(plain(OUT/"temp", True)) for k in ("TEMP","TMP","TMPDIR")})
    require("WINGLESS_FORMAL_TEST_PROFILE" not in os.environ, "inherited profile")
    if args.action == "verify":
        dest = plain(OUT / ident(args.batch), True)
        summary = read(dest / "summary.json")
        for item in summary["cases"]:
            case = plain(dest / item["case"], True)
            require(verify(case) == read(case / "verification.json") == item, "archive drift")
        require(summary["complete"] and summary["ok"] and summary["cleanup"], "failed/incomplete archive")
        print("verified", len(summary["cases"]), digest(dest/"summary.json"))
        return
    selftest()
    sys.path.insert(0, str(F/"release"))
    sys.path.insert(0, str(F/"metrics"))
    import seat
    require(Path(seat.__file__).resolve() == F/"metrics/seat.py" and seat.I == I, "private runner")
    inputs = side_inputs()
    if args.action == "offline":
        records = donor()
        package("base", BASE, ["baseline"])
        from motion_pack import snapshot
        _, members = snapshot()
        require(len(members) == 655 and fixed(F / "endings/project/motion/endings.gd", PIN_ENDINGS), "baseline")
        for s in SETS.values():
            validate_cases(s)
        checks = {"cases":CASES, "plans":list(SETS), "inputs":len(inputs), "donor":len(records),
                  "tools":fingerprint(), "game_started":False}
        if args.batch:
            dest = mkdir(OUT / ident(args.batch))
            put(dest/"offline.json", checks)
            put(dest/"plans.json", [plan(c) for c in CASES])
        print("offline", len(CASES), "cases", len(members), "base members", len(inputs), "host files", len(records), "isolated saves")
        return
    require(args.set or args.cases, "specify --set or --cases")
    cases = SETS[args.set] if args.set else args.cases
    validate_cases(cases)
    require(args.batch and args.revision and args.pck_sha256, "batch revision pck-sha256 required")
    if args.merge_ui:
        require(not args.diagnostic and not args.probe_exit and set(cases)<=set(MECHANISMS),"merged stable UI scope")
    candidate, runtime = package(args.revision,args.pck_sha256,cases,args.delta_sha256,args.diagnostic,args.preload_sha256)
    if args.probe_exit:
        require((args.revision,cases) in (("base",["baseline"]),("combined07",["misaki-denied"])),"exit test pair")
        donor()
    folder = mkdir(OUT / ident(args.batch))
    pins = {"pck":args.pck_sha256, "revision":args.revision, "tools":fingerprint(), "runtime":runtime,
            "diagnostic":args.diagnostic, "delta":args.delta_sha256,
            "host":{k:digest(p) for k,p in inputs.items()}, "package":{k:digest(p) for k,p in candidate.items()}}
    if args.revision=="combined07":
        pins["preload"]=LOAD07
    if args.revision=="combined08":
        pins["preload"]=args.preload_sha256
    if args.merge_ui:
        pins["merge_ui"]=True
    if args.probe_exit:
        pins["probe_exit"]=True
    put(folder/"inputs.json", {**pins, "cases":cases})
    if args.action == "preflight":
        print("preflight",args.revision,"diagnostic",args.diagnostic,len(runtime),"members",digest(folder/"inputs.json"))
        return
    scripts = mkdir(folder/"scripts")
    for source in SOURCES:
        destination=scripts/source.name
        with destination.open("xb") as receipt:
            receipt.write(fixed(source,pins["tools"][relative(source)]).read_bytes())
        fixed(destination,pins["tools"][relative(source)])
    host = create_host(folder, inputs, candidate)
    pins["override"] = digest(host/"override.cfg")
    items = []
    clean = False
    try:
        for case in cases:
            item = run_one(seat, folder, host, case, pins)
            put(folder/case/"verification.json", item)
            items.append(item)
            print(case, item["ok"], item["checks"], item["failed"][:5], flush=True)
            if not item["ok"] and (not item["private"] or item["errors_at"] or case in RESUME.values()):
                break
    finally:
        # Never remove a runnable host's mappings if seat cleanup was inconclusive.
        active = [p for p in folder.iterdir() if p.is_dir() and (p/"launch.json").exists()]
        if all((p/"seat.json").is_file() and read(p/"seat.json")["terminal"]["cleanup_ok"] for p in active):
            release_host(host, candidate)
            clean = True
        intact = all(digest(p) == pins["package"][k] for k,p in candidate.items())
        complete = [i["case"] for i in items] == cases
        ok = complete and clean and intact and all(i["ok"] for i in items)
        put(folder/"summary.json", {"cases":items, "complete":complete, "ok":ok, "cleanup":clean, "intact":intact})
    print(digest(folder/"summary.json"))
    require(ok, "See the isolated summary")


if __name__ == "__main__":
    main()
