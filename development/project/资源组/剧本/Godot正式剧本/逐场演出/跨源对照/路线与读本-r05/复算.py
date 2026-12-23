"""Verify the read-only navigation changes and the current same-scene media answers."""

import argparse
import html
import json
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import reader_server as reader


class Links(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.links = []
        self.feed(markup)

    def handle_starttag(self, name, attrs):
        if name == "a" and dict(attrs).get("href"):
            self.links.append(dict(attrs))


def verify():
    rows = reader.load_current()
    book = reader.index_view(rows)
    flow = reader.flow_view(rows)
    route = reader.route_view(rows)
    book_links, flow_links = Links(book).links, Links(flow).links
    current_flow = [tag["href"] for tag in flow_links if tag.get("data-nav") == "current-scene"]
    assert sorted(current_flow) == sorted(reader.base.to_url(reader.target(row)) for row in rows.values())
    library = [tag["href"] for tag in book_links if tag.get("data-nav") == "assets"]
    assert {parse_qs(urlsplit(uri).query)["scene"][0] for uri in library} == set(rows)
    assert len(library) == 722
    main_paths = [item["href"] for item in book_links]
    assert reader.base.to_url(reader.RESTORE) in main_paths
    assert reader.base.to_url(reader.OLD_RESTORE) not in main_paths
    assert "[打开 722 场](/readbook)" in route
    assert reader.base.to_url(reader.target(rows["OTA:main"])) in route
    assert "历史 OTA r05 主控" in route and "ota-source-r05" in route
    assert "r04 选择窗原证" in route and "?historical=1#tob-14534" in route
    assert reader.base.to_url(reader.CHOICE_ART) in route
    assert "历史 R01D r03 原页" in route

    matched = []
    for key, call in reader.LAG_CALLS.items():
        row = rows[key]
        asset, = [item for item in reader.media_rows(row) if item["call_id"] == call]
        assert asset["selection_status"] == "selected_native_animation_payload" and asset["canonical_id"]
        geometry = json.loads(asset["geometry_json"])
        assert geometry["frame_count"] == 61 and geometry["native_container_canvas"] == [502, 336]
        assert f'id="call-{html.escape(call)}"' in reader.media_view(row)
        matched.append({"scene": key, "call": call, "original_site": json.loads(asset["site_json"]),
                        "current_state": asset["selection_status"], "asset": asset["canonical_id"], "native_geometry": geometry})
    linked_files = [
        reader.PREVIOUS / "固定回执.json", reader.FLOW, reader.ROUTE, reader.RESTORE, reader.OLD_RESTORE,
        reader.RESTORE.with_name("回执.json"), reader.RESTORE_REVIEW, reader.CHOICE_ART,
        reader.HERE / "README.md", reader.HERE / "reader_server.py", reader.HERE / "打开五源读本.vbs",
        reader.HERE / "复算.py", reader.HERE / "Windows点验.js",
    ]
    return {
        "scene_scope": len(rows), "flow_to_current_scene_links": len(current_flow),
        "same_scene_catalog_r05_links": len(library), "catalog_r05_sha256": reader.ASSET_SHA,
        "current_lag_examples": matched,
        "fixed_files": {reader.base.to_url(path): reader.sha(path) for path in linked_files},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    result = (json.dumps(verify(), ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    path = reader.HERE / "固定回执.json"
    if parser.parse_args().generate:
        path.write_bytes(result)
    else:
        assert path.read_bytes() == result
    print(len(result), reader.sha(path))
