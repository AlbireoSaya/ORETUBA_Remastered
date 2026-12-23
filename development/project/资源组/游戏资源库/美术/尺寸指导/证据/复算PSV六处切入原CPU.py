"""复算 PSV 六处原切入的 CPU 绘制请求。使用 python -B -X utf8 运行。

直接运行将回执写到标准输出。追加 --verify 可核对同目录的固定回执。
只读原 CPK 与原 ELF，沿用既有受控原 CPU 探针。
"""
from argparse import ArgumentParser
from contextlib import chdir
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
MEDIA = ROOT / "工程/我们没有翅膀PSV/解密/PCSG00299/media"
ELF_PATH = ("子代理工作区/ISSUE-20261011-02/dispatch-20261031-node5-otv-native-geometry"
            "/native-work/eboot.elf")
PROBE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114"
             "/otv-20261121/source-character-appearance-r01/probe_appearance.py")
PROBE_SHA256 = "c6bae36a0ec45a7edc9b790b5aa769af2ec8223c2882d520693e20d59915bbbb"
ELF_SHA256 = "8754708e1d54cce6cb4b154f0d6cd792e1797b942159d12e81841a82e7bbc319"
RECEIPT = HERE / "PSV六处切入原CPU回执-r01.json"
SAMPLES = (
    ("S01_02A", "Task1770", 1669, 1681, "ST_CIN027.png"),
    ("S01_02C", "Task2070", 2092, 2105, "ST_CIN058.png"),
    ("S03_02A", "Task2520", 2157, 2170, "ST_CIN004.png"),
    ("S03_02A", "Task4360", 4057, 4070, "ST_CIN150A.png"),
    ("S04_04A", "Task700", 700, 712, "ST_CIN108.png"),
    ("S02_04A", "Task2630", 2410, 2423, "ST_CIN309.png"),
)
CHILD = re.compile(r"\[(Chara\d+)\]")
NUMERIC_FIELD = re.compile(r":(\w+)\s+([+-]?\d+(?:,[+-]?\d+)*)")


def digest(data):
    return sha256(data).hexdigest()


def task_parameters(lines, task):
    if lines[0].strip() != f"[{task}]":
        raise ValueError(f"原任务行与预期不符：{task}")
    if not any(line.strip().split() == [":Tasktype", '"CharacterOpen"'] for line in lines):
        raise ValueError(f"原调用不是 CharacterOpen：{task}")

    params = {}
    children = []
    active = params
    for source_line in lines:
        line = source_line.partition("//")[0].strip()
        if match := CHILD.fullmatch(line):
            active = {"_node_name": match.group(1)}
            children.append(active)
        elif line == "}":
            active = params
        elif match := NUMERIC_FIELD.fullmatch(line):
            name, text = match.groups()
            active[name] = [int(value) for value in text.split(",")]
    if params.get("SpriteMax") != [1] or len(children) != 1:
        raise ValueError(f"回放只支持本包的一项 Chara：{task}")
    return params, children


def trace_cpu(probe, params, child, dimensions):
    record, _ = probe.n.factory("CharacterOpen", params, [child])
    guest = probe.RenderProbe(child["Number"], geometry=dimensions)
    probe.attach(guest, record)
    guest.run(probe.INIT)
    step = guest.run(probe.FRAME)
    if guest.boundary or guest.actor is None or step["result"]["unknown_boundary"]:
        raise RuntimeError("原任务未进入已知演员路径")
    for _ in range(40):
        if guest.word(guest.actor + 0x164) == 0:
            break
        guest.call(probe.UPDATE, [probe.n.MAN], count=50000)
    else:
        raise RuntimeError("原演员未在受控更新中稳定")
    if not step["result"]["advance"]:
        guest.run(probe.FRAME)
    drawing, _ = guest.isolated_gpu_inputs()
    if guest.boundary:
        raise RuntimeError(f"原绘制遇到未绑定边界：{guest.boundary}")
    return {
        "factory_record_sha256": digest(record),
        "factory_fields": probe.record_view(record),
        "draw": drawing,
        "unknown_boundaries": guest.boundary,
    }


def replay():
    elf = ROOT / ELF_PATH
    if digest(PROBE.read_bytes()) != PROBE_SHA256 or digest(elf.read_bytes()) != ELF_SHA256:
        raise ValueError("原 CPU 探针或本版原 ELF 的指纹变化")
    sys.path[:0] = [str(PROBE.parent), str(ROOT / "工具/pylibs")]
    import probe_appearance as probe
    from cricodecs import cpk

    results = []
    with chdir(MEDIA):
        script_archive = cpk.load("SCRIPT.cpk")
        character_archive = cpk.load("CHR.cpk")
        script_members = {item.full_path: item for item in script_archive.file_infos()}
        character_members = {item.full_path: item for item in character_archive.file_infos()}
        catalog_bytes = script_archive.file_bytes(script_members["chr300.txt"].toc_index)
        catalog = probe.n.nodes(catalog_bytes)[0]["children"]
        for scene, task, first, last, image_name in SAMPLES:
            scene_bytes = script_archive.file_bytes(script_members[scene].toc_index)
            lines = scene_bytes.decode("cp932").splitlines()[first - 1:last]
            params, [child] = task_parameters(lines, task)
            pose, = [node for node in catalog
                     if probe.n.numeric(node["props"].get("Character", "")) == child["Number"][1:]]
            texture_id, part = probe.n.numeric(pose["props"]["Texture"])
            image_member = character_members[image_name]
            if (texture_id, part) != (image_member.id, 0):
                raise ValueError(f"原角色表映射与选定材质不符：{scene} {task}")
            image_bytes = character_archive.file_bytes(image_member.toc_index)
            with Image.open(BytesIO(image_bytes)) as image:
                dimensions = image.size
                alpha_bounds = image.convert("RGBA").getchannel("A").getbbox()
            cpu = trace_cpu(probe, params, child, dimensions)
            drawing = cpu["draw"]
            if drawing["sampled_resource_key"] != (texture_id + 1) * 100000 + part:
                raise ValueError(f"原绘制选取其它材质：{scene} {task}")
            if tuple(drawing["dimensions"]) != dimensions or drawing["texture_body"] != 0:
                raise ValueError(f"受控尺寸与原 PNG 不符：{scene} {task}")
            results.append({
                "scene": scene,
                "task": task,
                "script_lines_inclusive": [first, last],
                "script_member_sha256": digest(scene_bytes),
                "original_task_fields": params,
                "original_chara_fields": child,
                "texture_member": image_name,
                "texture_member_id": texture_id,
                "texture_member_toc_index": image_member.toc_index,
                "texture_member_sha256": digest(image_bytes),
                "texture_size": dimensions,
                "alpha_gt_zero_bounds_half_open": alpha_bounds,
                "cpu": cpu,
            })
    return {
        "task": "2026112724",
        "version": "r01",
        "source_version": "PS Vita PCSG00299",
        "original_elf_path": ELF_PATH,
        "original_elf_sha256": ELF_SHA256,
        "original_chr300_member_sha256": digest(catalog_bytes),
        "reused_probe": str(PROBE.as_posix()),
        "reused_probe_sha256": PROBE_SHA256,
        "scope": [
            "六个同版 CharacterOpen 样本。按 SCRIPT.cpk 原属性驱动原工厂、原演员更新及 CPU 绘制路径。",
            "以原图的真实宽高作为受控纹理元数据，CPU 使用无图体缓存项。Alpha 框另从 CHR.cpk 的原 PNG 解码取得。",
            "原设备纹理上传、屏幕合成、对应后续移动的实际帧与观众所见像素未采集。",
        ],
        "cases": results,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="核对旁边的固定 JSON 回执")
    args = parser.parse_args()
    output = (json.dumps(replay(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.verify:
        if output != RECEIPT.read_bytes():
            raise SystemExit(f"回执不一致：本次重放 SHA-256 {digest(output)}")
        print(f"6/6 原 CPU 样本与固定回执逐字节一致。SHA-256 {digest(output)}")
    else:
        sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
