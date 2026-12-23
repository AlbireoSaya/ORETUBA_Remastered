"""Read the media closure paired with the adjacent portable or editable release."""

import argparse
from collections import Counter
from hashlib import file_digest
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys


SHA = re.compile(r"[0-9a-f]{64}")
SOURCES = ("OT", "OTA", "OTV", "OTR", "NP", "Prelude")
SCHEMA = "wingless-portable-media-query/1"
CONTRACT_NAME = "paired-query.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ordinary(path, directory=False):
    result = path.lstat()
    require(not getattr(result, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"Reparse point: {path.name}")
    require((stat.S_ISDIR if directory else stat.S_ISREG)(result.st_mode), f"Wrong file type: {path.name}")
    return result


def local(root, value, missing_parents=False):
    relative = PurePosixPath(value)
    require(relative.as_posix() == value and not relative.is_absolute() and relative.parts and
            all(p not in (".", "..") and ":" not in p and "\\" not in p and not p.endswith((" ", "."))
                and not getattr(os.path, "isreserved", lambda _: False)(p) for p in relative.parts),
            f"Invalid relative path: {value}")
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if not missing_parents or os.path.lexists(current):
            ordinary(current, directory=True)
    return current / relative.name


def fingerprint(path):
    ordinary(path)
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class ReleaseQuery:
    def __init__(self, root, contract, mode):
        self.root = root.absolute()
        ordinary(self.root, directory=True)
        require(self.root.resolve() == self.root, "Release root is redirected")
        ordinary(contract)
        self.contract = json.loads(contract.read_bytes())
        require(self.contract["schema"] == SCHEMA, "Unsupported release query contract")
        self.mode = mode
        for name, sha in self.contract["launch"][mode].items():
            require(fingerprint(local(self.root, name)) == sha, f"Wrong release or source revision: {name}")
        named = self.contract["indexes"]
        self.image_index = self.read(named["common_image"])
        self.prelude_index = self.read(named["prelude_image"])
        plan = self.read(named["portable_images"])
        self.objects = {obj["sha256"]: obj for obj in plan["objects"]}
        require(len(self.objects) == len(plan["objects"]), "Duplicate base image fingerprint")
        self.chapter_cards = {}
        if "prelude_chapter_images" in named:
            self._register_chapter_cards(named)
        require(len(self.objects) == self.contract["portable_png_count"], "Image count differs from release")

    def _register_chapter_cards(self, pins):
        extra = self.read(pins["prelude_chapter_images"])
        require(extra["schema"] == "wingless-prelude-chapter-card-objects/1" and
                extra["base_index_sha256"] == pins["common_image"]["sha256"] and
                extra["base_portable_plan_sha256"] == pins["portable_images"]["sha256"] and
                extra["base_objects"] == len(self.objects) and extra["physical_union"] == self.contract["portable_png_count"],
                "Chapter cards belong to a different image closure")
        contract = extra["chapter_card_contract"]
        require("formal_data/" + contract["path"] == pins["prelude_chapter_card_contract"]["path"] and
                contract["sha256"] == pins["prelude_chapter_card_contract"]["sha256"], "Different original chapter-card program")
        source = self.read(pins["prelude_chapter_card_contract"])
        for member in extra["objects"]:
            sha = member["sha256"]
            previous = self.objects.get(sha)
            sizes = {tuple(use["geometry"]["native_size"]) for use in member["uses"]}
            require(len(sizes) == 1, "Different original image sizes for the same chapter-card part")
            if member["also_in_base_objects_plan"]:
                require(previous and all(previous[k] == member[k] for k in ("path", "sha256", "bytes")),
                        "Shared chapter-card object differs from the base selection")
            else:
                require(previous is None, "Supplemental chart re-adds an existing object")
                self.objects[sha] = member | {"raster_size": list(next(iter(sizes)))}
            for use in member["uses"]:
                child, role = use["child"], use["role"]
                exact = source["children"][child]["slots"][role]
                require(exact["sha256"] == sha and exact["key"] == use["member"] and
                        all(exact[k] == use[k] for k in ("geometry", "rgba_sha256", "source_elg_sha256")) and
                        (child, role) not in self.chapter_cards, "The chapter-card source and object pins differ")
                self.chapter_cards[(child, role)] = use | {"sha256": sha}
        require(set(self.chapter_cards) == {(child, role) for child, content in source["children"].items() for role in content["slots"]},
                "Chapter-card request is not registered")

    def chapter_card_use(self, child, role):
        row = self.chapter_cards.get((child, role))
        return row | {"object": self.image_object(row["sha256"])} if row else None

    def leaf(self, pin):
        name = pin["path"]
        path = local(self.root, name)
        require(fingerprint(path) == pin["sha256"], f"Paired file fingerprint differs: {name}")
        return path

    def read(self, pin):
        return json.loads(self.leaf(pin).read_bytes())

    def image_object(self, sha, check_sha=True):
        require(bool(SHA.fullmatch(sha)), "Expected a complete lowercase SHA-256")
        if sha not in self.objects:
            return None
        row = self.objects[sha]
        name = "formal_data/image-library/objects/" + sha[:2] + "/" + sha + ".png"
        require("formal_data/image-library/" + row["path"] == name, f"Noncanonical object path: {sha}")
        obj = local(self.root, name)
        require(ordinary(obj).st_size == row["bytes"], f"Object size differs: {sha}")
        if check_sha:
            require(fingerprint(obj) == sha, f"Object SHA differs: {sha}")
        return {"sha256": sha, "bytes": row["bytes"], "raster_size": row.get("raster_size"),
                "rgba8_sha256": row.get("rgba8_sha256"), "path": name}

    def image_shard(self, source, scene):
        directory = "prelude-image-admission" if source == "Prelude" else "image-library"
        index = self.prelude_index if source == "Prelude" else self.image_index
        registered = [row for row in index["scenes"] if row["scene"] == scene and row.get("source", "Prelude") == source]
        if not registered:
            return None
        require(len(registered) == 1, f"Ambiguous scene: {source}/{scene}")
        first = registered[0]
        path = f"formal_data/{directory}/" + first["file"]
        result = self.read({"path": path, "sha256": first["sha256"]})
        require(result["scene"] == scene and result.get("source", "Prelude") == source, f"Shard identity differs: {path}")
        return result

    def image_use(self, source, scene, site, asset_key, use_id):
        shard = self.image_shard(source, scene)
        hits = []
        if shard is None:
            return hits
        if source == "Prelude":
            pairs = ((row, call) for call in shard.get("calls", {}).values() for row in call["rows"])
        else:
            pairs = ((row, None) for row in shard["selections"] + shard["diagnostics"])
        request = {"source": source, "scene": scene, "site": site, "asset_key": asset_key, "use_id": use_id}
        for row, call in pairs:
            if any(row["request"].get(name) != value for name, value in request.items()):
                continue
            if call is not None:
                parts = {role: self.image_object(part["sha256"]) for role, part in row["parts"].items()}
                require(all(parts.values()), "A queried Prelude image part is outside the portable closure")
                entry = {k: row.get(k) for k in ("request", "geometry", "operation", "patch_rect", "random_index", "scope")}
                hits.append(entry | {"parts": parts, "source_condition": call["source_condition"],
                                     "activation_from_catalog": shard["activation"]})
            else:
                selection = row.get("rendition")
                resolved = None
                if selection is not None:
                    parts = [(part["role"], self.image_object(part["sha256"])) for part in selection["parts"]]
                    require(all(obj is not None for _, obj in parts), "An exact image part is outside the portable closure")
                    resolved = {k: selection[k] for k in ("target_id", "operation", "composition")} | {
                        "parts": [{"role": role, **obj} for role, obj in parts]}
                entry = {k: row.get(k) for k in ("request", "status", "selection_grade", "gate_policy", "source_crop", "composition")}
                hits.append(entry | {"rendition": resolved})
        return hits

    def audio_alias(self, uri):
        for row in self.contract["dual_ogg_uri"]:
            if uri in row["logical_uris"]:
                filename = local(self.root, row["chosen_path"])
                require(ordinary(filename).st_size == row["bytes"] and fingerprint(filename) == row["sha256"],
                        "Chosen audio file no longer matches the release")
                omit = local(self.root, row["omitted_path"], missing_parents=True)
                return row | {"short_path_physically_present": os.path.lexists(omit)}
        return None

    def audit(self, hash_objects=False):
        for name, pin in self.contract["indexes"].items():
            self.leaf(pin)
        counts = Counter()
        for index in (self.image_index, self.prelude_index):
            for row in index["scenes"]:
                source = row.get("source", "Prelude")
                self.image_shard(source, row["scene"])
                counts[source] += 1
        for sha in self.objects:
            self.image_object(sha, check_sha=hash_objects)
        sounds = [self.audio_alias(r["logical_uris"][0]) for r in self.contract["dual_ogg_uri"]]
        if self.contract["normalised_audio"]:
            require(not any(row["short_path_physically_present"] for row in sounds),
                    "An omitted name is still physically present in the normalised release")
        return {"version": self.contract["version"], "mode": self.mode, "index_sha256_checked": True,
                "scene_shards": dict(counts), "portable_png_count": len(self.objects), "png_sha256_checked": hash_objects,
                "chapter_card_registered_uses": len(self.chapter_cards),
                "dual_ogg_pairs_verified": len(sounds),
                "short_ogg_names_present": sum(row["short_path_physically_present"] for row in sounds)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--contract", type=Path, default=Path(__file__).with_name(CONTRACT_NAME))
    parser.add_argument("--mode", choices=("windows", "editor"), default="windows")
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify", help="Check launch, indexes, all image shard pins and object availability")
    verify.add_argument("--hash-objects", action="store_true", help="Rehash every PNG, for a newly transferred copy")
    commands.add_parser("summary")
    obj = commands.add_parser("object")
    obj.add_argument("sha256")
    exact = commands.add_parser("image-use", help="Look up an original source instruction, including hold and gate")
    exact.add_argument("source", choices=SOURCES)
    exact.add_argument("scene")
    exact.add_argument("site_json", type=json.loads)
    exact.add_argument("asset_key")
    exact.add_argument("--use-id", type=int)
    audio = commands.add_parser("audio-uri")
    audio.add_argument("uri")
    card = commands.add_parser("chapter-card")
    card.add_argument("child")
    card.add_argument("role")
    args = parser.parse_args()
    try:
        query = ReleaseQuery(args.root, args.contract, args.mode)
        if args.command == "verify":
            result = query.audit(args.hash_objects)
        elif args.command == "summary":
            result = query.contract
        elif args.command == "object":
            result = query.image_object(args.sha256)
        elif args.command == "image-use":
            result = query.image_use(args.source, args.scene, args.site_json, args.asset_key, args.use_id)
        elif args.command == "chapter-card":
            result = query.chapter_card_use(args.child, args.role)
        else:
            result = query.audio_alias(args.uri)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0 if result else 1


if __name__ == "__main__":
    raise SystemExit(main())
