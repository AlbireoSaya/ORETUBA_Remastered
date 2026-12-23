"""Map current media to pinned, lossless source locations without duplicating scripts."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from fingerprints import S, B, F, D, PLAN, DB, BINDINGS, catalog, digest, read, require
from conditions import REPLAY, candidate, policy_context

EXACT = D / "audio-exact-byte-aliases.json"
POLICY = D / "audio-payload-r01.json"
AUDIO = D / "audio-program.jsonl"
MANUSCRIPT = D / "manuscript-r01/index.json"
STEPS = D / "执行稿/r07/manifest.json"
FILMS = D / "影片合同-r01.json"
MEDIA = D / "media-resources.json"
VIEWS = [D / "presentation-media-index.json", D / "presentation-media-index-visual-v2.json"]
BINDING_PATHS = [D / BINDINGS, D / "prelude-buru01-audio-bindings.json",
                 D / "prelude-chapter-finish/prelude-finish-audio-bindings.json"]
URI = re.compile(r'res://(?:formal_data/)?media/[^"\s]+\.(?:ogg|wav|mp4)$')


def escape(token):
    return str(token).replace("~", "~0").replace("/", "~1")


def lookup(value, ptr):
    for t in ptr.split("/")[1:]:
        key = t.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def walk(value, ptr=""):
    if isinstance(value, str):
        if URI.fullmatch(value):
            yield ptr, value
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from walk(child, f"{ptr}/{i}")
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from walk(child, f"{ptr}/{escape(key)}")


class Index:
    def __init__(self, by_sha):
        self.by_sha = by_sha
        self.docs = {}
        self.stats = Counter()
        self.records = defaultdict(lambda: defaultdict(list))
        self.missing = []
        self.redirects = []
        self.candidates = []
        self.contexts = []
        self.policy_rules = {}
        self.uris = {"res://" + Path(a["path"]).relative_to(D).as_posix(): sha
                     for sha, aliases in by_sha.items() for a in aliases if "release" in a["keys"]}
        self.exact = {}
        self.policy = {}
        self.views = defaultdict(list)

    def pin(self, path, raw=None):
        if path not in self.docs:
            self.docs[path] = {"id": len(self.docs), "path": path.as_posix(),
                               "sha256": digest(path) if raw is None else hashlib.sha256(raw).hexdigest()}
        return self.docs[path]["id"]

    def locator(self, sha, field, value):
        require(sha in self.by_sha, (sha, field))
        self.records[sha][field].append(value)
        self.stats[field] += 1

    def developer(self):
        for path in (S / "current.json", DB, PLAN, B / "formal_data" / BINDINGS,
                     MANUSCRIPT, STEPS, FILMS, D / "voice-roles.json"):
            self.pin(path)
        db = catalog()
        query = """
            SELECT u.id,u.source,u.status,p.slot,p.object_sha256
            FROM original_use AS u LEFT JOIN recipe_part AS p ON u.recipe_id=p.recipe_id
            WHERE u.kind IN ('audio','video') ORDER BY u.id,p.slot
        """
        for row_id, source, status, slot, sha in db.execute(query):
            if sha:
                self.locator(sha, "r05", [row_id, slot])
            else:
                self.missing.append({"kind": "r05_no_recipe", "id": row_id,
                                     "source": source, "status": status})
        self.stats["r05_rows"] = db.execute(
            "SELECT count(*) FROM original_use WHERE kind IN ('audio','video')").fetchone()[0]
        for source, key, sha in db.execute(
                "SELECT source,asset_key,raw_sha256 FROM original_asset "
                "WHERE kind IN ('audio','video') ORDER BY source,asset_key"):
            if sha in self.by_sha:
                self.locator(sha, "raw_asset", [source, key])
            else:
                self.stats["raw_asset_without_byte_match"] += 1
        db.close()
        for i, row in enumerate(read(PLAN)["objects"]):
            self.locator(row["sha256"], "permanent_plan", i)

    def aliases(self):
        for path in [EXACT, POLICY]:
            self.pin(path)
        for i, row in enumerate(read(EXACT)["aliases"]):
            old, new, sha = row["old_uri"], row["chosen_uri"], row["sha256"]
            require(old not in self.uris and old not in self.exact and self.uris.get(new) == sha
                    and row["bytes"] == self.by_sha[sha][0]["bytes"], old)
            self.exact[old] = sha
            self.redirects.append({"kind": "declared_exact", "index": i, **row})
            self.locator(sha, "old_uri_alias", i)
        for i, row in enumerate(read(POLICY)["entries"]):
            old, new, sha = row["old_uri"], row["read_uri"], row["read_sha256"]
            require(old not in self.exact and old not in self.policy and self.uris.get(new) == sha
                    and row["read_bytes"] == self.by_sha[sha][0]["bytes"]
                    and row["old_sha256"] != sha, old)
            if old in self.uris:
                require(self.uris[old] == row["old_sha256"], old)
            self.policy[old] = sha
            self.redirects.append({"kind": "different_bytes_policy", "index": i,
                                   "old_uri": old, "read_uri": new, "old_sha256": row["old_sha256"],
                                   "read_sha256": sha, "old_uri_also_present": old in self.uris,
                                   "owner": row["owner"], "old_bytes": row["old_bytes"],
                                   "read_bytes": row["read_bytes"], "requires_owner": True})
            self.policy_rules[old] = self.redirects[-1]
            self.locator(sha, "policy_target", i)
            if row["old_sha256"] in self.by_sha:
                self.locator(row["old_sha256"], "policy_original", i)

    def prelude(self):
        require(digest(AUDIO) == read(PLAN)["source_program_sha256"], AUDIO)
        require(digest(B / "formal_data" / BINDINGS) == digest(D / BINDINGS), "Prelude binding drift")
        self.pin(AUDIO)
        bindings = defaultdict(set)
        for path in BINDING_PATHS:
            file_id = self.pin(path)
            for i, row in enumerate(read(path)["bindings"]):
                self.locator(row["catalog_byte_sha256"], "prelude_binding", [file_id, i])
                for key in row.get("source_asset_keys", [row.get("source_asset_key")]):
                    bindings[key, row["source_original_sha256"]].add(row["catalog_byte_sha256"])
        with AUDIO.open(encoding="utf-8-sig") as fh:
            for i, line in enumerate(fh, 1):
                self.stats["prelude_program_rows"] += 1
                row = json.loads(line)
                for j, member in enumerate(row.get("media") or []):
                    sha = member.get("sha256")
                    choices = bindings[member["source_asset_key"], sha]
                    if len(choices) == 1:
                        dest = next(iter(choices))
                        field = "prelude_program" if dest == sha else "prelude_program_different_bytes"
                        self.locator(dest, field, [i, j])
                    else:
                        self.missing.append({"kind": "program_no_unique_binding", "line": i,
                                             "media": j, "sha256": sha, "choices": sorted(choices)})

    def pointer(self, path, file_id, ptr, uri, data):
        if path == REPLAY:
            field = "replay_prefix_retained" if "/retained_first_line_g850/" in ptr else "replay_prefix_command"
            self.locator(self.uris[uri], field, [file_id, ptr])
            self.candidates.append(candidate(data, file_id, ptr, uri, field, self.uris[uri]))
        elif uri in self.policy:
            self.contexts.append(policy_context(data, file_id, ptr, self.policy_rules[uri], lookup))
            if uri in self.uris:
                self.locator(self.uris[uri], "policy_original_reference", [file_id, ptr])
            else:
                self.locator(self.policy[uri], "policy_reference", [file_id, ptr])
        elif uri in self.uris:
            self.locator(self.uris[uri], "direct", [file_id, ptr])
        elif uri in self.exact:
            self.locator(self.exact[uri], "via_exact_alias", [file_id, ptr])
        elif uri.startswith("res://media/r04/objects/") and "/host_candidate_rows/" in ptr:
            alt = uri.replace("/r04/objects/", "/r05/objects/")
            sha = self.uris.get(alt) or self.exact.get(alt)
            require(sha and sha == Path(uri).stem, uri)
            # r04 may try a physically present r05. Do not chain a second rewrite implicitly.
            field = "candidate_r05_physical" if alt in self.uris else "candidate_r05_alias_only"
            self.locator(sha, field, [file_id, ptr])
            self.candidates.append(candidate(data, file_id, ptr, uri, field, sha))
            if alt not in self.uris:
                self.missing.append({"kind": "candidate_no_physical_alternate", "doc": file_id,
                                     "pointer": ptr, "uri": uri, "other_alias": alt, "sha256": sha})
        elif path == D / "presentation-media/ota-native-r01/50_1.json" and uri == (
                "res://media/r05/objects/30/300867ee1a1df4a9e2cdc307159115c0014d88a015aaf90ebe03df9bcc08e137.mp4"):
            sha = Path(uri).stem
            target = uri.replace("/r05/objects/", "/")
            require(self.uris.get(target) == sha, target)
            self.locator(sha, "ota_film_separate_binding", [file_id, ptr])
            self.candidates.append(candidate(data, file_id, ptr, uri, "ota_film_separate_binding", sha))
            self.missing.append({"kind": "movie_separate_binding", "doc": file_id,
                                 "pointer": ptr, "uri": uri, "movie_uri": target, "sha256": sha})
        else:
            self.missing.append({"kind": "uri_no_direct_binding", "doc": file_id,
                                 "pointer": ptr, "uri": uri})

    def release(self):
        for view in VIEWS:
            self.pin(view)
            for row in read(view)["scenes"]:
                p = D / row["file"]
                require(p.is_relative_to(D / "presentation-media") and ".." not in p.parts
                        and p.is_file() and p.suffix == ".json", p)
                self.views[p].append(view.name)
        # Only live release metadata. Exclude binary payloads, images, script bodies and packed data.
        skip = {"image-library", "gallery-catalog", "media", "执行稿", "text",
                "manuscript-r01", "ota-compiled-text-r01", "prelude-image-admission"}
        files = set(self.views)
        for folder in (D, F / "np-media"):
            for p in folder.iterdir():
                if p.is_dir() and p.name not in skip | {"presentation-media"}:
                    files.update(p.rglob("*.json"))
                elif p.suffix == ".json":
                    files.add(p)
        for path in sorted(files - {EXACT, POLICY}):
            raw = path.read_bytes()
            if path not in self.views and b"res://media/" not in raw and b"res://formal_data/media/" not in raw:
                continue
            if path not in self.views and not any(x in raw for x in (b".ogg", b".wav", b".mp4")):
                continue
            file_id = self.pin(path, raw)
            if path in self.views:
                self.docs[path]["views"] = self.views[path]
            data = json.loads(raw)
            for ptr, uri in walk(data):
                self.pointer(path, file_id, ptr, uri, data)
        self.stats["release_presentation_documents"] = len(self.views)

    def collect(self):
        self.developer()
        self.aliases()
        self.prelude()
        self.release()
        self.stats["linked_objects"] = len(self.records)
        self.stats["objects_without_reference"] = len(self.by_sha) - len(self.records)
        self.stats["pinned_files"] = len(self.docs)
        return self
