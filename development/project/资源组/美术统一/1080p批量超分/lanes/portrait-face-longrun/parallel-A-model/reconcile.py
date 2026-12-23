"""Verify and register exact tool returns for the locked parallel-A manifest."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys

from PIL import Image, ImageDraw


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import produce_portrait_modules as pipeline

WAVE = "parallel-A"
PAGE_SIZE = 12
work = pipeline.work
pipeline.configure(WAVE)


def planned():
    return {r["job_id"]: r for r in pipeline.read_jsonl(pipeline.manifest(WAVE))}


def latest():
    return {r["job_id"]: r for r in pipeline.optional_rows(pipeline.RECEIPTS)}


def failures():
    return {r["job_id"]: r for r in pipeline.optional_rows(pipeline.BLOCKED)}


def each_delivery(items):
    for path in sorted(HERE.glob("P-MODULE-*.json")):
        result = json.loads(path.read_bytes())
        job_id = result["job_id"]
        assert path.stem == job_id and job_id in items, path
        yield result


def verify_tool_return(result):
    match = work.MODEL_PATH.search(result.get("hint", ""))
    assert match, result.get("hint")
    path = Path(match[1])
    assert str(path).lower() == result["raw"].lower(), path
    assert 4 * ((path.stat().st_size + 2) // 3) == result["base64_chars"], path
    with Image.open(path) as raw:
        assert raw.format == "PNG", path
        raw.verify()


def apply():
    items = planned()
    existing = latest() | failures()
    for result in each_delivery(items):
        job_id = result["job_id"]
        if job_id in existing:
            continue
        try:
            if result["ok"]:
                verify_tool_return(result)
            with work.lane_write_lock(pipeline.LANE):
                if job_id not in latest() and job_id not in failures():
                    pipeline.apply([result])
        except (AssertionError, KeyError, OSError, ValueError) as error:
            print(job_id, "unregistered:", repr(error))


def recover_panels():
    items = planned()
    deliveries = {r["job_id"]: r for r in each_delivery(items)}
    panel_path = HERE / "verified-model-panels.json"
    if not panel_path.is_file():
        return
    regions = json.loads(panel_path.read_bytes())
    with work.lane_write_lock(pipeline.LANE):
        records = pipeline.optional_rows(pipeline.RECEIPTS)
        effective = {r["job_id"]: r for r in records}
        recovered = []
        for job_id, panel in regions.items():
            previous = effective[job_id]
            if previous["ai_adopted"]:
                continue
            assert previous["status"] == "review" and previous["wave_id"] == WAVE, job_id
            delivery = deliveries[job_id]
            verify_tool_return(delivery)
            crop = tuple(panel["crop"])
            with Image.open(delivery["raw"]) as raw:
                assert 0 <= crop[0] < crop[2] <= raw.width, job_id
                assert 0 <= crop[1] < crop[3] <= raw.height, job_id
            original = work.normalize_artificial_transparency
            original_lane = work.LANE
            try:
                work.LANE = HERE / "panel-recovery"
                work.normalize_artificial_transparency = (
                    lambda reference, source, donor, **options:
                    original(reference, source, donor.crop(crop), **options)
                )
                candidate = work.process_one(items[job_id], delivery)
            finally:
                work.LANE = original_lane
                work.normalize_artificial_transparency = original
            if candidate["ai_adopted"]:
                assert candidate["native_candidate_spec"] == previous["native_candidate_spec"], job_id
                recovered.append(dict(candidate, model_panel_recovery=panel))
                print(job_id, "reused selected model panel", crop, candidate["generated_texture_pixels"])
        if recovered:
            work.atomic_text(pipeline.RECEIPTS, [*records, *recovered])


def pages(items, receipts, refused):
    width, height = 456, 214
    entries = list(items.items())
    for offset in range(0, len(items), PAGE_SIZE):
        batch = entries[offset:offset + PAGE_SIZE]
        output = HERE / f"QA-{offset // PAGE_SIZE + 1:02d}.jpg"
        if output.is_file() and all(
            receipts.get(job_id, {}).get("visual_acceptance_path") == str(output) or job_id in refused
            for job_id, _ in batch
        ):
            continue
        canvas = Image.new("RGB", (width * 3, height * ((len(batch) + 2) // 3)), "#eceff3")
        pen = ImageDraw.Draw(canvas)
        for i, (job_id, item) in enumerate(batch):
            x, y = width * (i % 3), height * (i // 3)
            name = item["job"]["target"]["name"]
            r = receipts.get(job_id)
            status = refused.get(job_id, {}).get("classification", "outstanding")
            if r:
                if r.get("ai_adopted"):
                    status = f"{r['status']} (+{r['generated_texture_pixels']})"
                else:
                    status = r["status"]
            pen.text((x + 6, y + 4), f"{name} {job_id[-16:]} {status}", fill="#20242b")
            if not r or not r.get("output_sha256"):
                continue
            left, top, right, bottom = r["stage_rect"]
            with Image.open(r["composite_verification"]["path"]) as composition:
                crop = (max(0, left - 24), max(0, top - 24),
                        min(composition.width, right + 24), min(composition.height, bottom + 24))
            panels = (
                ("Original", item["patch"], None),
                ("Model", r["native_candidate"], None),
                ("Final patch", r["output"], None),
                ("In portrait", r["composite_verification"]["path"], crop),
            )
            for j, (label, path, view) in enumerate(panels):
                px = x + j * 113 + 4
                pen.text((px, y + 23), label, fill="#20242b")
                canvas.paste(work.view_panel(path, (109, 170), view), (px, y + 39))
        canvas.save(output, quality=92)
        print(output.name)


def verify():
    items = planned()
    receipts = latest()
    refused = failures()
    deliveries = {r["job_id"]: r for r in each_delivery(items)}
    counts = {}
    for job_id, item in items.items():
        r = receipts.get(job_id)
        if r and r.get("output_sha256"):
            assert r["wave_id"] == WAVE and r["stage_rect"] == item["stage_rect"], job_id
            if job_id in deliveries:
                verify_tool_return(deliveries[job_id])
            size = tuple(item["stage_rect"][i + 2] - item["stage_rect"][i] for i in range(2))
            output = Path(r["output"])
            with Image.open(output) as patch:
                assert patch.mode == "RGBA" and patch.size == size and patch.format == "PNG", job_id
                assert work.sha_pixels(patch.getchannel("A")) == r["output_spec"]["alpha_sha256"], job_id
            assert work.file_sha(output) == r["output_sha256"], job_id
            assert work.file_sha(Path(r["native_candidate"])) == r["native_candidate_spec"]["sha256"], job_id
            proof = r["composite_verification"]
            assert proof["pixels_outside_rect_unchanged"] and proof["full_target_resampled_alpha_matches"], job_id
            assert proof["patch_alpha_matches_source_target_rect"] and proof["original_target_pixel_exact_at_native_scale"], job_id
            assert work.file_sha(Path(proof["path"])) == proof["sha256"], job_id
            state = r["status"] + ("_model_used" if r["ai_adopted"] else "_source_only")
        elif job_id in refused:
            state = refused[job_id]["classification"]
        elif job_id in deliveries:
            state = "unregistered_delivery"
        elif (HERE / f"{job_id}.submitted").is_file():
            state = "model_in_flight"
        else:
            state = "unsubmitted"
        counts[state] = counts.get(state, 0) + 1
    print(json.dumps(counts, ensure_ascii=False, sort_keys=True))


def accept_pages(reviewed):
    jobs = list(planned())
    evidence = {}
    for page in reviewed:
        offset = (page - 1) * PAGE_SIZE
        assert 0 <= offset < len(jobs), page
        qa = HERE / f"QA-{page:02d}.jpg"
        assert qa.is_file(), qa
        evidence.update(dict.fromkeys(jobs[offset:offset + PAGE_SIZE], qa))
    with work.lane_write_lock(pipeline.LANE):
        records = pipeline.optional_rows(pipeline.RECEIPTS)
        effective = {r["job_id"]: r for r in records}
        refused = failures()
        accepted = []
        for job_id, qa in evidence.items():
            if job_id in refused:
                continue
            assert job_id in effective, job_id
            receipt = effective[job_id]
            assert receipt["wave_id"] == WAVE, job_id
            if receipt["status"] != "review" or not receipt["ai_adopted"]:
                continue
            proof = receipt["composite_verification"]
            assert work.file_sha(Path(receipt["output"])) == receipt["output_sha256"], job_id
            assert work.file_sha(Path(proof["path"])) == proof["sha256"], job_id
            accepted.append(dict(
                receipt, status="ready", visual_acceptance_path=str(qa),
                visual_conclusion="已查看原补块、内置编辑返图和贴回主图的结果。轮廓、表情、接缝和 Alpha 通过核对。",
            ))
        if accepted:
            work.atomic_text(pipeline.RECEIPTS, [*records, *accepted])
    print("newly accepted", len(accepted))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("apply", "recover", "pages", "verify", "accept"))
    cli.add_argument("--reviewed-pages", type=int, nargs="+")
    args = cli.parse_args()
    command = args.command
    if command == "apply":
        apply()
    elif command == "recover":
        recover_panels()
    elif command == "pages":
        pages(planned(), latest(), failures())
    elif command == "accept":
        accept_pages(args.reviewed_pages or [])
    else:
        verify()
