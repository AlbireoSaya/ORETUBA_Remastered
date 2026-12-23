"""Rebuild the small OT source overlay; never modifies a historical source."""
from pathlib import Path
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent
G = HERE.parents[2]
ROOT = G.parents[2]
FORMAL = G / "原作忠实层"
R19 = ROOT / "子代理工作区/ISSUE-20261011-02/dispatch-20261113-two-layer/executor2702-ot-native/r19-story-frontend"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)

def main():
    # The exact frozen R19 preload, not its startup or candidate game.
    startup = (R19 / "candidate-r01/game/startup.tjs").read_text(encoding="utf-8-sig")
    core = re.search(r"var OTK10R18CoreFiles = \[(.*?)\];", startup, re.S).group(1)
    names = re.findall(r'"([^"]+)"', core)
    names += ["ot_scene_bridge.tjs", "ot_resource_presentation.tjs",
              "ot_text_voice_map_loader.tjs", "ot_bgm_catalog.tjs",
              "ot_source_character_native.tjs", "ot_source_character_adapter.tjs",
              "ot_character_native.tjs", "ot_source_scene_continuation_native.tjs",
              "ot_source_voice_resolver.tjs", "ot_source_audio_demand_native.tjs",
              "ot_source_host_native.tjs", "ot_se_catalog.tjs", "ot_scene_audio_native.tjs",
              "ot_se_source_adapter.tjs", "ot_se_source_native.tjs",
              "ot_source_audio_manager_native.tjs", "ot_family658_native.tjs",
              "ot_source_audio_manager_adapter.tjs", "ot_family658_adapter.tjs",
              "ot_resource_assets.tjs"]
    records = []
    for name in names:
        source = FORMAL / ("R" if name.startswith("r_") else "OT") / name
        data = source.read_bytes()
        text = data.decode("utf-8-sig")
        # Static/dynamic source loads all resolve against declared formal roots.
        text = text.replace("Scripts.execStorage(", "OTUExec(")
        # Source renderer and channel semantics stay intact; the common host owns
        # their lifecycle. Timers/audio created lazily are registered immediately.
        text = re.sub(r'new WaveSoundBuffer\(OTK10Win\)',
                      r'OTUOwn(new WaveSoundBuffer(OTK10Win), "audio")', text)
        text = re.sub(r'new Timer\(([^;]+?)\)', r'OTUOwn(new Timer(\1), "timer")', text)
        if name == "ot_scene_bridge.tjs":
            begin = text.index("class OTK10Window extends Window")
            end = text.index("function OTK10StatusSet(", begin)
            text = text[:begin] + "// U2803: one common Window; source layers attach to its stage.\nfunction OTK10EnsureWindow() { OTUAttach(); }\n\n" + text[end:]
            text = text.replace('try { System.exit(); } catch (exitError) { }',
                                'throw new Exception("OTU_LEGACY_AUTO_EXIT_FORBIDDEN");')
        if name in ("ot_resource_assets.tjs", "ot_bgm_catalog.tjs", "ot_se_catalog.tjs"):
            text = re.sub(r'"assets/([^"\n]+)"', r'OTUAsset("\1")', text)
        if name == "ot_resource_presentation.tjs":
            text = text.replace('"assets/asset_" + hash + ".png"', 'OTUAsset("asset_" + hash + ".png")')
            text = text.replace('"assets/bgm/asset_" + hash + ".ogg"', 'OTUAsset("bgm/asset_" + hash + ".ogg")')
        if name == "ot_source_host_native.tjs":
            begin = text.index('var OTK10SourceHostSharedRoot =')
            end = text.index('function OTK10SourceHostLog', begin)
            text = text[:begin] + '''var OTK10SourceHostSharedRoot = OTUResolve("ot.voice-cache", "");
var OTK10SourceHostReadOnlyRoot = OTUResolve("ot.voice-read", "");
var OTK10SourceHostLocalRoot = OTK10SourceHostSharedRoot;

''' + text[end:]
        if name == "ot_source_audio_demand_native.tjs":
            # Reuse the existing OTV demand wait strategy: KRKR caches the
            # initial negative placed-path result while the one-shot worker
            # creates the requested cache file. Clear that cache, not the
            # payload/cache directory, before each bounded delayed re-check.
            text = text.replace('var started = OTK10SourceAudioTick();\n    while (1)',
                                'var started = OTK10SourceAudioTick();\n    var lastClear = 0;\n    var clears = 0;\n    while (1)')
            text = text.replace('if (OTK10SourceAudioAnyPath(token, row) != "") return 1;',
                                '''if (OTK10SourceAudioAnyPath(token, row) != "")
        {
            OTK10SourceAudioLog("WAIT_READY", "clears=" + clears);
            return 1;
        }''')
            text = text.replace('if (now - started >= timeoutMs) return 0;\n        // Bounded host-side wait.',
                                '''if (now - started >= timeoutMs) return 0;
        if (lastClear == 0 || now - lastClear >= 200)
        {
            lastClear = now;
            try { System.doCompact(10); clears = clears + 1; }
            catch (eClear) { }
        }
        // Bounded host-side wait.''')
        if name == "ot_source_audio_demand_native.tjs":
            # Demand is not needed for the first-scene exported voices. Do not
            # accidentally launch a historical service/control-root from U.
            begin = text.index('var OTK10SourceAudioEnabled =')
            end = text.index('var OTK10SourceAudioWaitMs =', begin)
            text = text[:begin] + '''var OTK10SourceAudioEnabled = 0;
var OTK10SourceAudioPython = "";
var OTK10SourceAudioServicePath = "";
var OTK10SourceAudioCacheRoot = OTUResolve("ot.voice-cache", "");
var OTK10SourceAudioReadRoot = OTUResolve("ot.voice-read", "");
var OTK10SourceAudioReceiptRoot = OTUResolve("ot.voice-cache", "") + "/receipts";
var OTK10SourceAudioControlRoot = OTUResolve("ot.voice-cache", "") + "/.control";
''' + text[end:]
        output = text.encode("utf-8")
        target = HERE / "runtime" / name
        atomic(target, output)
        records.append(dict(source=str(source), source_sha256=sha(data),
                            target=str(target.relative_to(HERE)), sha256=sha(output)))
    # The R19 harness is candidate input, not an independently approved source.
    source = R19 / "candidate-r01/game/ot_story_frontend_r19.tjs"
    data = source.read_bytes()
    atomic(HERE / "runtime" / source.name, data)
    records.append(dict(source=str(source), source_sha256=sha(data),
                        target="runtime/" + source.name, sha256=sha(data), status="candidate_unreviewed"))
    # This tiny data-only table is the R19 audio family metadata.
    source = R19 / "candidate-r01/game/ot_audio_catalog.tjs"
    data = source.read_bytes()
    atomic(HERE / "runtime" / source.name, data)
    records.append(dict(source=str(source), source_sha256=sha(data),
                        target="runtime/" + source.name, sha256=sha(data)))
    atomic(HERE / "migration-map.json", (json.dumps(dict(schema="ot-unified-migration/1", files=records), ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(json.dumps(dict(files=len(records), bytes=sum((HERE / x["target"]).stat().st_size for x in records))))

if __name__ == "__main__":
    main()
