"""OTA op78/op79 rank-and-cancel semantics, version S2909-r01.

Source: pinned OTA x86 440F40/440F60 -> 43B870/43BA50 and 44F3B0.
This module is an explicit semantic consumer, not an installed KRKR hook.
Rows have independent logical ranks, render identities and active task owners.
Physical lists retain exact equal-rank insertion and primary/fallback ownership.
No pixel/filter algorithm, renderer or clock is invented here.
"""
from dataclasses import dataclass, field
from typing import Callable

VERSION = "ota-story-rank-semantics-2911/1"
U32 = 0xFFFFFFFF


@dataclass
class Row:
    rank: int
    render: int | None
    task: int | None = None
    action_state: int = 0


@dataclass
class Family:
    count: int
    base_rank: int
    rows: list[Row]


@dataclass
class Render:
    enabled: int = 1


@dataclass
class World:
    families: dict[int, Family]
    renders: dict[int, Render]
    # Each bank host has two independently owning lists, selected in order.
    # A node is [render identity, unsigned DWORD sort key].
    lists: list[list[list[list[int]] | None]]
    events: list = field(default_factory=list)
    # +20 backreference of each task; clear on detach, never release render.
    task_backrefs: dict[int, int | None] = field(default_factory=dict)
    transition_pending: int = 0
    transition_state: int = 0
    transition_query: int = 0
    on_cancel: Callable | None = None

    def set_enabled(self, identity: int, value: int):
        self.events.append(["render_set", identity, value])
        self.renders[identity].enabled = value & 0xFF

    def rekey(self, bank: int, identity: int, rank: int):
        rank &= U32
        for which, nodes in enumerate(self.lists[bank]):
            if nodes is None:
                continue
            self.events.append(["rekey", bank, which, identity, rank, 1])
            for i, node in enumerate(nodes):
                if node[0] != identity:
                    continue
                if node[1] == rank:
                    return True
                nodes.pop(i)
                # Original 44F451 uses unsigned >=: before existing equal key.
                at = next((j for j, n in enumerate(nodes) if n[1] >= rank), len(nodes))
                nodes.insert(at, [identity, rank])
                self.set_enabled(identity, 1)
                return True
        return False


def execute(world: World, opcode: int, slot: int, bank_value: int,
            selector: int = 0, cancel: int = 1) -> int:
    """Return helper status 0/1/2; script handlers always return zero.

    on_cancel(task_identity) is the target scheduler removal seam, invoked
    before task +20 and row +94 are detached. Reordering never destroys a
    render identity or its resource. Generic families allow later adapters
    to supply selector1/2 without interpreting their resource producers.
    """
    if opcode not in (78, 79):
        raise ValueError("opcode must be 78 or 79")
    if world.transition_pending:
        world.events.append(["host_pending_query"])
        if world.transition_query & 0xFF:
            world.events.extend([["host_snapshot"], ["host_finish", 0x31415]])
        world.transition_pending = 0
        world.transition_state = 0
    family = world.families[selector if selector in (1, 2) else 0]
    slot &= U32
    if slot >= 0x80000000 or slot >= family.count:
        return 1
    bank = int((bank_value & 0xFF) != 0)
    selected = family.rows[bank * family.count + slot]
    if selected.render is None:
        return 2
    if cancel & 0xFF:
        if selected.task is not None:
            task = selected.task
            world.events.append(["task_remove", task])
            if world.on_cancel is not None:
                world.on_cancel(task)
            # Original 435B20 re-reads the slot after scheduler.remove.
            # A scheduler that clears the slot already removed the task;
            # the detached old object's backreference is then untouched.
            if selected.task is not None:
                world.task_backrefs[selected.task] = None
                selected.task = None
        selected.action_state = 0
    target = family.base_rank + (0 if opcode == 78 else (family.count - 1) * 100)
    target &= U32
    old = selected.rank & U32
    if old == target:
        return 0
    world.events.append(["host_owner", bank])
    for row in family.rows[bank * family.count:(bank + 1) * family.count]:
        before = row.rank & U32
        shift = (before < old) if opcode == 78 else (before > old)
        if not shift:
            continue
        row.rank = (before + (100 if opcode == 78 else -100)) & U32
        if row.render is not None:
            enabled = world.renders[row.render].enabled
            world.events.append(["render_query", row.render])
            world.rekey(bank, row.render, row.rank)
            if not enabled:
                world.set_enabled(row.render, 0)
    selected.rank = target
    if cancel & 0xFF:
        world.rekey(bank, selected.render, target)
    return 0


def consume_record(world: World, record: dict) -> dict:
    """Consume one S2901 lossless catalog record; reject unresolved arguments.

    Values are the already-resolved native frame payload. Missing encoded
    items resolve to their actual encoded value, not a guessed default.
    """
    values = []
    for p in record["parameters"]:
        if p["value_resolution"] == "literal":
            values.append(p["value"])
        elif p["value_resolution"] == "encoded_empty":
            values.append(p["encoded_value"])
        else:
            raise ValueError("unresolved source argument")
    if len(values) != 3:
        raise ValueError("rank action requires three native payload values")
    status = execute(world, record["opcode"], *values, cancel=1)
    return {"site_id": record["site_id"], "helper_status": status, "handler_return": 0}
