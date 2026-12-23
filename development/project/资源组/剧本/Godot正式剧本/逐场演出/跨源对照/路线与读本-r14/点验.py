from __future__ import annotations

import hashlib
import html
import http.client
import importlib.util
import json
import time
from collections import Counter
from http.server import ThreadingHTTPServer
from html.parser import HTMLParser
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit


HERE = Path(__file__).resolve().parent
REPO_ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
SERVER_PATH = HERE / "reader_server.py"
RESULT_PATH = HERE / "点验结果.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_equal(actual, expected, label: str) -> None:
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


def import_server():
    spec = importlib.util.spec_from_file_location("r14_for_check", SERVER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot import r14 reader")
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def get_page(connection: http.client.HTTPConnection, path: str) -> tuple[int, str, str]:
    connection.request("GET", path)
    response = connection.getresponse()
    status, location = response.status, response.getheader("Location", "")
    body = response.read().decode("utf-8", errors="replace")
    return status, body, location


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))


class EvidenceCardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cards = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            values = dict(attrs)
            if values.get("class") == "original-evidence-summary":
                self.current = {
                    "record_id": values.get("data-record-id", ""),
                    "text": "",
                    "links": [],
                }
        elif tag == "a" and self.current is not None:
            self.current["links"].append(dict(attrs))

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"] += data

    def handle_endtag(self, tag):
        if tag == "article" and self.current is not None:
            self.cards.append(self.current)
            self.current = None


def evidence_cards(markup: str) -> list[dict]:
    parser = EvidenceCardParser()
    parser.feed(markup)
    return parser.cards


def query_values(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


def url_path(url: str) -> str:
    parsed = urlsplit(url)
    return parsed.path + (("?" + parsed.query) if parsed.query else "")


def main() -> None:
    r14 = import_server()
    seek, rows = r14.initialize_route_catalog(candidate=False, check_media=False)
    r14.install_runtime_hooks()
    by_source = Counter(row["source"] for row in rows.values())
    assert_equal(len(rows), 722, "route source rows")
    assert_equal(dict(by_source), {"OT": 413, "OTA": 187, "OTR": 62, "OTV": 28, "NP": 32},
                 "source distribution")

    nav_counts = Counter()
    for row in rows.values():
        index = r14.R11.r09.previous.target(row)
        markup = r14.nav_for_source(index, row, row["source"])
        nav_counts["r09"] += markup.count('data-nav="assets"')
        nav_counts["r05"] += markup.count('data-nav="legacy-r05-assets"')
        nav_counts["original_evidence"] += markup.count('data-nav="original-evidence"')
        if "version=r09" not in markup:
            raise AssertionError(f"r09 query version missing from {row['key']}")
    assert_equal(nav_counts["r09"], 722, "per-scene r09 links")
    assert_equal(nav_counts["r05"], 722, "per-scene r05 history links")
    assert_equal(nav_counts["original_evidence"], 722, "per-scene evidence links")

    server = ThreadingHTTPServer(("127.0.0.1", 0), r14.RouteHandler)
    server.index = r14.R11.r09.HERE / "索引.html"
    server.rows = rows
    server.scene_paths = {
        r14.R11.r09.previous.target(row): row for row in rows.values()
    }
    server.source_paths = {
        r14.R11.r09.previous.target(row, "source_entry"): row["source"]
        for row in rows.values()
    }
    server.history_paths = {}
    server.evidence_files = {}
    server.evidence = []
    server.index_markup = r14.R11.index_view()
    server.flow_markup = ""
    server.request_log = False
    server.timeout = 0.5
    server.last_read = time.monotonic()
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    pages = {}
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=20)

        status, book, _ = get_page(connection, "/readbook")
        pages["readbook_status"] = status
        if status != 200:
            raise AssertionError(f"readbook returned HTTP {status}")
        if 'id="r14-scene-assets"' in book:
            assert_equal(book.count('data-nav="assets"'), 722, "readbook active materials links")
            assert_equal(book.count('data-nav="legacy-r05-assets"'), 722, "readbook history links")
            assert_equal(book.count('data-nav="original-evidence"'), 722, "readbook evidence links")
            pages["readbook_scene_links"] = 722
        else:
            status, route_index, _ = get_page(connection, r14.R11.href("/routes"))
            if status != 200 or "五源原片路线" not in route_index:
                raise AssertionError("Neither the normal readbook nor route index returned its real page")
            pages["readbook_scene_links"] = 0
            pages["route_index_status"] = status

        status, route_page, _ = get_page(
            connection, r14.R11.href("/scene", id="OT-shared-opening::s01_01a.sob"))
        if status != 200 or "s01_01a.sob" not in route_page:
            raise AssertionError("Original route scene page did not resolve")
        pages["original_route_scene_status"] = status

        source_http = {}
        with r14.R09Library(r14.R09_DIR) as library:
            for source in ("OT", "OTA", "OTR", "OTV", "NP"):
                candidate = next(
                    row for row in rows.values()
                    if row["source"] == source and
                    r14.R11._r07_names_for_scene(
                        library, source, row["key"].partition(":")[2])
                )
                director_url = r14.R11.r09.base.to_url(
                    r14.R11.r09.previous.target(candidate))
                status, director, _ = get_page(connection, url_path(director_url))
                if status != 200:
                    raise AssertionError(f"{source} ordinary director page returned HTTP {status}")
                parser = LinkParser()
                parser.feed(director)
                active = [link for link in parser.links if link.get("data-nav") == "assets"]
                history = [link for link in parser.links if link.get("data-nav") == "legacy-r05-assets"]
                evidence = [link for link in parser.links if link.get("data-nav") == "original-evidence"]
                if len(active) != 1 or len(history) != 1 or len(evidence) != 1:
                    raise AssertionError(
                        f"{source} director page has wrong r09/r05/evidence links: "
                        f"{len(active)}/{len(history)}/{len(evidence)}"
                    )
                active_status, active_page, _ = get_page(connection, url_path(active[0]["href"]))
                history_status, history_page, _ = get_page(connection, url_path(history[0]["href"]))
                evidence_status, evidence_page, _ = get_page(connection, url_path(evidence[0]["href"]))
                if active_status != 200 or "r09" not in active_page:
                    raise AssertionError(f"{source} ordinary page r09 link did not resolve")
                if history_status != 200:
                    raise AssertionError(f"{source} historical r05 page failed HTTP")
                if evidence_status != 200 or "原作实录查询" not in evidence_page:
                    raise AssertionError(f"{source} original evidence link did not resolve")
                source_http[source] = {
                    "director_status": status,
                    "r09_status": active_status,
                    "r05_status": history_status,
                    "original_evidence_status": evidence_status,
                    "scene": candidate["key"],
                }
        pages["five_source_director_links"] = source_http

        status, flow, _ = get_page(connection, r14._FLOW_URL_PATH)
        if status != 200:
            raise AssertionError(f"Flowchart returned HTTP {status}")
        assert_equal(flow.count('data-nav="assets"'), 722, "flowchart r09 links")
        assert_equal(flow.count('data-nav="legacy-r05-assets"'), 722, "flowchart r05 links")
        assert_equal(flow.count('data-nav="original-evidence"'), 722, "flowchart evidence links")
        pages["flowchart_status"] = status
        pages["flowchart_scene_links"] = 722

        def asset_page(call_id: str) -> str:
            status, body, _ = get_page(
                connection, r14.R11.href("/assets", call=call_id, version="r09"))
            if status != 200 or "r09" not in body:
                raise AssertionError(f"r09 asset page failed for {call_id}: HTTP {status}")
            return html.unescape(body)

        asset_cases = {}
        with r14.R09Library(r14.R09_DIR) as library:
            for use_id in (61394, 62415, 69251, 70652, 83804):
                resolved = library.resolve(f"index:{use_id}")
                body = asset_page(f"index:{use_id}")
                if "原资源名是原调用别名证据" not in body:
                    raise AssertionError(f"Alias provenance note missing for UseID {use_id}")
                if use_id == 61394:
                    if resolved.get("status") != "selected_hd" or "[2365, 2705]" not in body:
                        raise AssertionError("HD UseID 61394 did not expose its r09 high-resolution entity")
                elif use_id == 62415 and "[248, 168]" not in body:
                    raise AssertionError("Positive OTA native origin was not shown")
                elif use_id == 69251 and "[178, -18]" not in body:
                    raise AssertionError("Negative-Y OTA native origin was not shown")
                elif use_id == 70652 and "[0, 0]" not in body:
                    raise AssertionError("Zero OTA native origin was not shown")
                elif use_id == 83804 and "[502, 336]" not in body:
                    raise AssertionError("LAG container geometry was not passed through")
                if resolved.get("parts"):
                    if not all(Path(part["path"]).resolve().is_relative_to(r14.R09_DIR.resolve())
                               for part in resolved["parts"]):
                        raise AssertionError(f"UseID {use_id} resolved outside r09")
                asset_cases[str(use_id)] = {
                    "status": resolved.get("status"),
                    "canonical_id": resolved.get("canonical_id"),
                    "geometry": resolved.get("geometry"),
                    "parts_under_r09": all(
                        Path(part["path"]).resolve().is_relative_to(r14.R09_DIR.resolve())
                        for part in resolved.get("parts", [])
                    ),
                }

            dynamic = library.resolve("index:83807")
            dynamic_body = asset_page("index:83807")
            if dynamic.get("canonical_id") is not None or dynamic.get("parts"):
                raise AssertionError("Dynamic UseID 83807 must remain unbound")
            if "original_conditional_history_lookup" not in dynamic_body:
                raise AssertionError("Dynamic UseID 83807 did not preserve its history state")
            asset_cases["83807"] = {
                "dynamic_unbound": True,
                "original_request_and_gate": dynamic.get("original_request_and_gate"),
            }

            movie_pages = {}
            for call_id in r14.INPUTS["movie_call_ids"]:
                resolved = library.resolve(call_id)
                body = asset_page(call_id)
                if resolved.get("status") != "selected_user_movie" or not resolved.get("parts"):
                    raise AssertionError(f"Movie call did not resolve via r09 Library: {call_id}")
                if "selected_user_movie" not in body or "objects/" not in body:
                    raise AssertionError(f"Movie call page did not show its r09 object: {call_id}")
                if not all(Path(part["path"]).resolve().is_relative_to(r14.R09_DIR.resolve())
                           for part in resolved["parts"]):
                    raise AssertionError(f"Movie call escaped the r09 tree: {call_id}")
                movie_pages[call_id] = {
                    "canonical_id": resolved["canonical_id"],
                    "parts": [part["relative_path"] for part in resolved["parts"]],
                }

        status, service_page, _ = get_page(
            connection, r14.R11.href("/services",
                binding="service:OTA:24_5b:10467:sr.dat:load",
                service="ota-story-credits",
                locator='["24_5b","original_program","groups",0,"file"]'))
        if status != 200 or "r09 Library" not in service_page or "r07 Library" in service_page:
            raise AssertionError("Service page did not use the r09 API labels")
        pages["services_status"] = status

        status, checks_page, _ = get_page(connection, r14.R11.href("/asset-checks"))
        if status != 200 or "统一取件-r09" not in checks_page or "r09" not in checks_page:
            raise AssertionError("Asset checks page did not identify the fixed r09 package")
        pages["asset_checks_status"] = status

        evidence_cases = []
        for case in r14.INPUTS["expected_original_evidence_cases"]:
            status, body, _ = get_page(
                connection, r14.R11.href("/original-evidence", source=case["source"],
                                         scene=case["scene"], anchor=case["anchor"]))
            if status != 200:
                raise AssertionError(f"Original evidence query failed: {case}")
            evidence_cases.append({
                "source": case["source"], "scene": case["scene"], "anchor": case["anchor"],
                "status": status, "body_bytes": len(body.encode("utf-8")),
            })
            if case["source"] == "OTV" and case["scene"] == "M01_01":
                if "no-story-scene-in-fixed-OTV-capture" not in body or "无录像 PTS" not in body:
                    raise AssertionError("OTV body scene did not preserve its explicit unrecorded status")
            if case["source"] == "OTR" and case["anchor"] == "TAK1004":
                if "reviewed_two_window_voice_anchor" not in body:
                    raise AssertionError("OTR voice sample lost its reviewed evidence status")
        status, np_samples, _ = get_page(
            connection, r14.R11.href("/original-evidence", source="NP", scene="a03_b0"))
        if status != 200 or "1352.000000 s" not in np_samples or "1355.000000 s" not in np_samples:
            raise AssertionError("NP CODE 5820/6420 settled-image samples were not shown")
        if "1352.000000 s" not in np_samples or "1355.000000 s" not in np_samples:
            raise AssertionError("NP frame sample PTS are absent")

        candidate_query = r14.R11.href(
            "/original-evidence", source="NP", scene="a04_a4", exact="1", jumpable="1")
        status, candidate_page, _ = get_page(connection, candidate_query)
        if status != 200 or "scene_id 精确关系 0 项" not in candidate_page:
            raise AssertionError("NP route candidates were counted as exact scene_id rows")
        if "scene_candidates 候选关系 9 项（不计精确原场）" not in candidate_page:
            raise AssertionError("NP scene_candidates were not shown in their own section")
        if "录像库存：21 个登记 ID / 21 个物理文件" not in candidate_page or \
                "索引跳点实际引用：13 个 ID / 13 个物理文件" not in candidate_page:
            raise AssertionError("Recording inventory and referenced-file counts are not distinguished")
        expected_candidates = r14.INPUTS["np_a04_a4"]["candidate_record_ids"]
        candidate_cards = evidence_cards(candidate_page)
        assert_equal([card["record_id"] for card in candidate_cards], expected_candidates,
                     "A04_A4 candidate cards in source-index order")
        pts_by_id = dict(zip(expected_candidates,
                             r14.INPUTS["np_a04_a4"]["candidate_pts_seconds"]))
        row_by_id = {row["record_id"]: row for row in r14.EVIDENCE_INDEX.rows}
        card_details = []
        for card in candidate_cards:
            record_id = card["record_id"]
            row = row_by_id[record_id]
            jump = r14.EVIDENCE_INDEX.jump_spec(row)
            pts_text = f'{float(jump["video_time_s"]):.6f} s'
            if float(jump["video_time_s"]) != pts_by_id[record_id]:
                raise AssertionError(f"Unexpected fixed PTS for {record_id}")
            if jump["recording_id"] != r14.INPUTS["np_a04_a4"]["candidate_recording_id"]:
                raise AssertionError(f"Unexpected recording ID for {record_id}")
            for expected_text in (record_id, pts_text, jump["recording_id"],
                                  str(jump["recording_path"]), row["evidence_status"],
                                  row["evidence_relation"], "scene_candidates 候选"):
                if expected_text not in card["text"]:
                    raise AssertionError(f"Candidate card {record_id} omitted {expected_text!r}")
            record_links = [link for link in card["links"]
                            if link.get("data-role") == "evidence-record"]
            args_links = [link for link in card["links"]
                          if link.get("data-role") == "evidence-args"]
            if not record_links or not args_links:
                raise AssertionError(f"Candidate card {record_id} lacks its record or args link")
            detail_url = record_links[0]["href"]
            detail_query = query_values(detail_url)
            assert_equal(detail_query.get("record"), [record_id], f"detail record for {record_id}")
            for key, value in (("back_source", "NP"), ("back_scene", "a04_a4"),
                               ("back_exact", "1"), ("back_jumpable", "1")):
                assert_equal(detail_query.get(key), [value], f"return context {key} for {record_id}")

            detail_status, detail_page, _ = get_page(connection, url_path(detail_url))
            if detail_status != 200 or record_id not in detail_page or pts_text not in detail_page or \
                    str(jump["recording_path"]) not in detail_page or row["evidence_status"] not in detail_page:
                raise AssertionError(f"Per-record detail omitted own evidence/PTS/recording: {record_id}")
            detail_links = LinkParser()
            detail_links.feed(detail_page)
            return_links = [link for link in detail_links.links
                            if link.get("data-role") == "evidence-return"]
            if len(return_links) != 1:
                raise AssertionError(f"Candidate detail {record_id} lacks one return link")
            return_query = query_values(return_links[0]["href"])
            for key, value in (("source", "NP"), ("scene", "a04_a4"),
                               ("exact", "1"), ("jumpable", "1")):
                assert_equal(return_query.get(key), [value],
                             f"return query {key} for {record_id}")

            args_url = args_links[0]["href"]
            args_status, args_body, _ = get_page(connection, url_path(args_url))
            args_data = json.loads(args_body)
            if args_status != 200 or args_data.get("launch") is not False or \
                    args_data.get("record", {}).get("record_id") != record_id:
                raise AssertionError(f"Candidate args endpoint was not record-specific/read-only: {record_id}")
            args_jump = args_data.get("jump") or {}
            if args_jump.get("video_time_s") != pts_by_id[record_id] or \
                    args_jump.get("recording_id") != jump["recording_id"] or \
                    args_jump.get("recording_path") != jump["recording_path"] or \
                    not args_data.get("argv"):
                raise AssertionError(f"Candidate args endpoint changed PTS/recording: {record_id}")
            card_details.append({
                "record_id": record_id,
                "pts_s": pts_by_id[record_id],
                "recording_id": jump["recording_id"],
                "recording_path": jump["recording_path"],
                "evidence_status": row["evidence_status"],
                "relation": "candidate_only; not exact scene/line pairing",
                "detail_status": detail_status,
                "args_status": args_status,
                "launch": args_data["launch"],
                "return_context_preserved": True,
            })

        if row_by_id["NP:001314"]["evidence_status"] != "route_map_visible_by_sample":
            raise AssertionError("The distinct NP:001314 sample status changed unexpectedly")
        mixed_query = r14.R11.href("/original-evidence", source="NP", scene="a04_a4")
        mixed_status, mixed_page, _ = get_page(connection, mixed_query)
        if mixed_status != 200 or "scene_id 精确关系 2 项" not in mixed_page or \
                "scene_candidates 候选关系 9 项（不计精确原场）" not in mixed_page:
            raise AssertionError("Mixed A04_A4 query did not keep exact and candidate counts separate")
        mixed_cards = evidence_cards(mixed_page)
        mixed_ids = [card["record_id"] for card in mixed_cards]
        if not set(expected_candidates).issubset(mixed_ids) or \
                not {"NP:001390", "NP:001391"}.issubset(mixed_ids):
            raise AssertionError("Mixed A04_A4 query omitted exact or candidate record cards")
        if "NP:001390" in expected_candidates or "NP:001391" in expected_candidates:
            raise AssertionError("Exact NP anchors were accidentally counted as route candidates")

        menu_status, menu_page, _ = get_page(
            connection, r14.R11.href("/original-evidence", source="NP"))
        if menu_status != 200 or "scene_id 精确结果" not in menu_page or \
                "scene_candidates 路线候选" not in menu_page:
            raise AssertionError("Unfiltered NP query did not expose distinct exact/candidate menu groups")
        menu_cards = evidence_cards(menu_page)
        if not menu_cards or not any("scene_candidates 候选字段" in card["text"] or
                                     "scene_candidates 候选" in card["text"]
                                     for card in menu_cards):
            raise AssertionError("Unfiltered NP menu did not render candidate cards")
        pages["original_evidence_cases"] = evidence_cases
        status, ot_detail, _ = get_page(
            connection, r14.R11.href("/original-evidence", record="OT:000002"))
        if status != 200 or "OT:000002" not in ot_detail or "388.600000 s" not in ot_detail:
            raise AssertionError("Original evidence detail page did not expose its per-file PTS")
        status, np_unpaired_detail, _ = get_page(
            connection, r14.R11.href("/original-evidence", record="NP:001390"))
        if status != 200 or "此索引行没有录像 PTS" not in np_unpaired_detail:
            raise AssertionError("Unpaired NP source anchor was given a video PTS")
        pages["original_evidence_detail"] = {
            "record": "OT:000002",
            "pts": 388.6,
            "unpaired_np_source_anchor_has_no_pts": True,
        }
        pages["np_settled_samples"] = {
            "scene_id": "a03_b0",
            "pts": [1352.0, 1355.0],
            "relation": "settled-image samples, not call-onset timestamps",
        }
        pages["candidate_scene_split"] = {
            "exact_scene_rows": 0,
            "scene_candidate_rows": 9,
            "candidate_cards": card_details,
            "candidate_card_count": len(card_details),
            "mixed_query_exact_rows": 2,
            "mixed_query_candidate_rows": 9,
            "menu_exact_and_candidate_groups": True,
            "source": "NP",
            "scene": "a04_a4",
        }

        status, args_body, _ = get_page(
            connection, r14.R11.href("/original-evidence-args", record="OT:000002"))
        args_data = json.loads(args_body)
        if status != 200 or args_data["launch"] is not False:
            raise AssertionError("Evidence args endpoint must remain read-only")
        if args_data["jump"]["video_time_s"] != 388.6 or args_data["argv"][1] != "-ss":
            raise AssertionError("Per-file PTS was not preserved in ffplay argv")
        pages["evidence_args"] = {
            "launch": args_data["launch"],
            "record_id": args_data["record"]["record_id"],
            "pts": args_data["jump"]["video_time_s"],
        }
        connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    with r14.R09Library(r14.R09_DIR) as library:
        assert_equal(library.base.resolve(), r14.R09_DIR.resolve(), "r09 catalog physical base")
        files = list(library.packaging_files())
        assert_equal(len(files), 39690, "r09 packaging file count")
        if not files or not Path(files[0]["source_path"]).is_file():
            raise AssertionError("r09 packaging API did not return an existing media path")
        if any(not Path(item["source_path"]).resolve().is_relative_to(r14.R09_DIR.resolve())
               for item in files):
            raise AssertionError("A packaging file path escaped the fixed r09 root")
        metadata = list(library.packaging_metadata())
        assert_equal(len(metadata), 4, "r09 packaging metadata count")
        if any(not Path(item["source_path"]).resolve().is_relative_to(r14.R09_DIR.resolve())
               for item in metadata):
            raise AssertionError("A packaging metadata path escaped the fixed r09 root")
        if not any(item["relative_path"] == "catalog.sqlite3" for item in metadata):
            raise AssertionError("r09 packaging metadata omitted its catalog")
        package_check = {
            "library_root": str(library.root),
            "base_catalog_root": str(library.base),
            "packaging_files": len(files),
            "sample_file": str(files[0]["source_path"]),
            "metadata": [item["relative_path"] for item in metadata],
            "all_paths_under_r09": True,
        }

    result = {
        "schema": "five-source-route-reader-r14-check/1",
        "status": "passed_offline",
        "revision": r14.INPUTS["revision"],
        "inputs": {
            "r12_receipt_sha256": sha(r14.R12_RECEIPT),
            "r09_catalog_sha256": sha(r14.R09_DIR / "catalog.sqlite3"),
            "r09_manifest_sha256": sha(r14.R09_MANIFEST_PATH),
            "original_evidence_api_sha256": sha(r14.EVIDENCE_DIR / "original_evidence_api.py"),
            "original_evidence_index_sha256": sha(r14.EVIDENCE_SOURCE_DIR / "原录证据-r01.jsonl"),
            "original_evidence_review_sha256": sha(r14._EVIDENCE_REVIEW_PATH),
        },
        "route_rows": {"total": len(rows), "by_source": dict(by_source)},
        "navigation_counts": dict(nav_counts),
        "http_pages": pages,
        "movies": movie_pages,
        "packaging": package_check,
        "original_evidence": {
            "rows": len(r14.EVIDENCE_INDEX.rows),
            "recording_inventory_ids": r14.EVIDENCE_INVENTORY_IDS,
            "recording_inventory_physical_paths": r14.EVIDENCE_INVENTORY_REFERENCES,
            "recording_ids_referenced_by_jump_rows": r14.EVIDENCE_USED_IDS,
            "recording_physical_paths_referenced_by_jump_rows": r14.EVIDENCE_USED_RECORDINGS,
            "upstream_manifest_status": r14.EVIDENCE_INDEX.manifest["status"],
            "upstream_review_result": r14.INPUTS["original_evidence_r02"]["review_result"],
            "launches_or_decodes": False,
        },
        "boundary": {
            "desktop_opened": False,
            "godot_or_original_game_started": False,
            "installed_or_stable_nav_changed": False,
            "media_copied": False,
            "player_or_game_save_touched": False,
        },
    }
    RESULT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

