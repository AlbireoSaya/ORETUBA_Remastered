"""Keep physical paths, candidates and owner-scoped playback rules independent."""
import hashlib
import mmap

from fingerprints import R, D, F, require, digest

REPLAY = D / "replay-prefix-plan.candidate.json"
OWNER_KEYS = ("source", "scene", "site", "role", "use_id", "asset_key")
CANDIDATE_FIELDS = ("candidate_r05_physical", "candidate_r05_alias_only",
                    "ota_film_separate_binding", "replay_prefix_command", "replay_prefix_retained")
POLICY_FIELDS = ("policy_original_reference", "policy_reference")


def check_code():
    from ota_binding import PACK
    base = R.parent / "编程组/Godot正式工程"
    a = base / "六源统合/project/formal"
    c = base / "重制攻坚-20261212"
    backend = c / "backend-20261218/project/formal"
    paths = [
        a / "audio_payload_store.gd", a / "presentation_audio_ot.gd", a / "ota_full_audio.gd",
        a / "ot_replay_prefix_plan.gd", a / "media_address.gd",
        c / "finale/project/formal/controls_ot.gd",
        c / "perf/project/formal/presentation_prepared_data.gd",
        c / "ui-r40/startup/project/formal/presentation.gd",
        backend / "presentation_catalog.gd", backend / "session.gd",
    ]
    pack = F / "Wingless.pck"
    require(digest(pack) == PACK, "changed release")
    checks = []
    with pack.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        for p in paths:
            code = p.read_bytes()
            pos = mm.find(code)
            require(pos >= 0 and mm.find(code, pos + 1) < 0, p)
            checks.append({"source": p.as_posix(), "sha256": hashlib.sha256(code).hexdigest(),
                           "matched_bytes": len(code), "offset": pos})
    require(digest(REPLAY).encode() in (a / "ot_replay_prefix_plan.gd").read_bytes(), REPLAY)
    require(digest(D / "audio-payload-r01.json").encode() in (a / "audio_payload_store.gd").read_bytes(),
            "payload pin")
    return {"pack_sha256": PACK, "source_checks": checks, "playback_tested": False}


def owner_matches(rule, owner):
    if not isinstance(owner, dict):
        return False
    return all(type(owner.get(k)) is type(rule["owner"][k]) and owner.get(k) == rule["owner"][k]
               for k in OWNER_KEYS)


def derive_owner(data, pointer, lookup):
    if pointer.endswith("/args/intro"):
        action = lookup(data, pointer.rsplit("/", 2)[0])
        scene = lookup(data, "/".join(pointer.split("/")[:3]))
        origin = action["origin"]
        require(action["command"] == "audio.ot_source_bgm" and scene["source"] == "OT"
                and origin["system"] in {"OT", "original_source"}
                and scene["scene"] == origin["locator"] and origin["site"]["coordinate"] == "SOB_CODE", pointer)
        return dict(source="OT", scene=scene["scene"], site=origin["site"]["offset"], role="bgm_intro",
                    use_id=-1, asset_key=action["args"]["intro_asset_key"])
    require(pointer.endswith("/files/main"), pointer)
    action = lookup(data, pointer.rsplit("/", 2)[0])
    ref = action["reference"]
    site = action["native_dependency"]["when"]["site"]
    require(ref["source"] == "OTA" and site["coordinate"] == "TOB_FILE" and
            ref["site"] == "tob:" + str(site["offset"]) and site["opcode"] == 24, pointer)
    return dict(source="OTA", scene=ref["scene"], site=site["offset"], role="voice_line",
                use_id=ref["use_id"], asset_key=ref["asset_key"])


def policy_context(data, doc, pointer, rule, lookup):
    owner = derive_owner(data, pointer, lookup)
    return {"index": rule["index"], "doc": doc, "pointer": pointer,
            "owner": owner, "identity_match": owner_matches(rule, owner),
            "runtime_admission": "not_tested"}


def candidate(data, doc, ptr, uri, field, sha):
    row = {"doc": doc, "pointer": ptr, "uri": uri, "kind": field, "sha256": sha,
           "activation": "not_tested"}
    if field.startswith("candidate_"):
        row.update(alternate=uri.replace("/r04/", "/r05/"), physical_alternate=field == "candidate_r05_physical",
                   context="host_candidate_rows")
    elif field == "ota_film_separate_binding":
        row.update(context="ota.op", movie_uri=uri.replace("/r05/objects/", "/"), physical_alternate=False)
    elif field.startswith("replay_prefix_"):
        scene = data["rows"][int(ptr.split("/")[2])]
        row.update(context="ot.gallery_replay_prefix", scene=scene["scene"],
                   declared_activation=data["activation"], physical_uri=True)
        if field == "replay_prefix_command":
            require(ptr.endswith(("/args/intro", "/args/loop")) and scene["commands"][0]["kind"] == "audio_bgm",
                    ptr)
            row.update(consumer="guarded_gallery_command", part=ptr.rsplit("/", 1)[1])
        else:
            require(ptr.endswith("/retained_first_line_g850/asset_path"), ptr)
            row.update(consumer="retained_fallback_metadata", status=scene["retained_first_line_g850"]["status"])
    else:
        raise ValueError(field)
    return row
