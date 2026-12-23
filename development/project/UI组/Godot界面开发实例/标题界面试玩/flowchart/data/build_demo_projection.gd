extends SceneTree
## Regenerates the compact demo payload from the pinned nine-page directory.
## Run with --headless --path <trial> --script res://flowchart/data/build_demo_projection.gd

const DIRECTORY := "../流程图UI参考/九页章节目录-r27.json"
const FORMAL_LAYOUT := "../游戏工程/formal/navigation_layout.gd"
const FORMAL_EDGES := "../Windows基线/formal_data/流程图/"
const TARGET := "res://flowchart/data/demo_projection-r27.json"
const CURRENT := "Prelude:03_03e.sob"
const NON_FORWARD := ["return", "parent_return", "terminal", "credits_call"]
const SAMPLE_CHOICE := {
	"origin": "OT:s01_02c.sob",
	"chosen": "OT:s01_02d1.sob",
	"not_chosen": "OT:s01_02d2.sob",
}

# These are separate illustrative visits. Every transition is checked against
# the frozen evidence before it can appear as a traveled link in the UI.
const EXAMPLE_PATHS := [
	["Prelude:03_01a.sob", "Prelude:03_02a.sob", "Prelude:03_02b.sob",
		"Prelude:03_03a.sob", "Prelude:03_03b.sob", "Prelude:03_03c1.sob",
		"Prelude:03_03d.sob", CURRENT],
	["Prelude:03_03b.sob", "Prelude:03_03c2.sob", "Prelude:03_03d.sob"],
	["OT:s00_00.sob", "OT:s01_01a.sob", "OT:s01_02a.sob", "OT:s01_02b.sob",
		"OT:s01_02c.sob", "OT:s01_02d1.sob", "OT:s01_02e.sob", "OT:s01_02f1.sob",
		"OT:s01_03a.sob", "OT:s01_03b.sob"],
]


func _initialize() -> void:
	quit(0 if _build() else 1)


func _build() -> bool:
	var project := ProjectSettings.globalize_path("res://")
	var input: Variant = JSON.parse_string(FileAccess.get_file_as_string(project.path_join(DIRECTORY)))
	if not input is Dictionary or input.get("schema") != "wingless-nine-page-chapter-directory/1":
		printerr("Pinned r27 chapter directory is missing or has another schema")
		return false

	var layout := GDScript.new()
	layout.source_code = FileAccess.get_file_as_string(project.path_join(FORMAL_LAYOUT))
	if layout.reload() != OK:
		printerr("Could not load the existing formal layout")
		return false

	var page_for_node := {}
	for view: Dictionary in input.views:
		for placement: Dictionary in view.nodes:
			page_for_node[placement.node_id] = view.id
	if input.views.size() != 9 or page_for_node.size() != 689:
		printerr("Expected the frozen nine views and 689 distinct placements")
		return false

	var candidate_edges: Array = input.layout_edges.duplicate()
	for name: String in ["连接证据.jsonl", "亚衣流程补充.jsonl"]:
		var path := project.path_join(FORMAL_EDGES).path_join(name)
		var file := FileAccess.open(path, FileAccess.READ)
		if not file:
			printerr("No original edges: ", path)
			return false
		while not file.eof_reached():
			var line := file.get_line().strip_edges()
			if not line.is_empty():
				var edge: Variant = JSON.parse_string(line)
				if not edge is Dictionary:
					printerr("Malformed edge in ", path)
					return false
				candidate_edges.append(edge)

	var by_page := {}
	var evidenced_pairs := {}
	var forward_pairs := {}
	for edge: Dictionary in candidate_edges:
		var from_id: String = edge["from"]
		var to_id: Variant = edge.get("to")
		if not page_for_node.has(from_id) or not page_for_node.has(to_id):
			continue
		var pair := JSON.stringify([from_id, to_id])
		evidenced_pairs[pair] = true
		if from_id != to_id and not edge.get("kind") in NON_FORWARD:
			forward_pairs[pair] = [from_id, to_id]
		var page: String = page_for_node[from_id]
		if page == page_for_node[to_id]:
			if not by_page.has(page):
				by_page[page] = []
			by_page[page].append(edge)

	var sample_paths: Array = []
	var sample_titles := {}
	var entries := {}
	for entry: Dictionary in input.prelude_entries:
		entries[entry.entry] = entry.caption
	if entries.size() != 6:
		printerr("Expected six independent Prelude entries")
		return false
	for example: Array in EXAMPLE_PATHS:
		for index in example.size():
			var node_id: String = example[index]
			if not page_for_node.has(node_id) or not input.chapters[node_id].title is String:
				printerr("No chapter or title for demo node ", node_id)
				return false
			sample_titles[node_id] = input.chapters[node_id].title
			if index > 0 and not evidenced_pairs.has(JSON.stringify([example[index - 1], node_id])):
				printerr("No evidence for demo edge ", example[index - 1], " -> ", node_id)
				return false
		sample_paths.append(example)

	var sample_choice_states := {}
	for state: String in ["chosen", "not_chosen"]:
		var target_node: String = SAMPLE_CHOICE[state]
		if not forward_pairs.has(JSON.stringify([SAMPLE_CHOICE.origin, target_node])):
			printerr("Demonstration choice lacks a chart edge: ", target_node)
			return false
		sample_choice_states[target_node] = state

	var pages: Array[Dictionary] = []
	var placements := 0
	for view: Dictionary in input.views:
		var arranged: Dictionary = layout.arrange(view.nodes, by_page.get(view.id, []))
		var cells: Array[Array] = []
		for cell: Dictionary in view.nodes:
			var position: Vector2i = arranged.cells[Vector2i(int(cell.column), int(cell.row))]
			cells.append([cell.node_id, position.x, position.y])
		placements += cells.size()
		pages.append({"id": view.id, "label": view.label, "primary_column": arranged.primary_column, "cells": cells})
		print(view.id, " ", cells.size(), " placements, ", by_page.get(view.id, []).size(), " candidate edge records")

	if placements != 689:
		printerr("Projection changed the placement count")
		return false
	var target := FileAccess.open(TARGET, FileAccess.WRITE)
	if target == null:
		printerr("Cannot write ", TARGET)
		return false
	target.store_string(JSON.stringify({
		"schema": "wingless-ui-demo-projection/1",
		"pages": pages,
		"entry_titles": entries,
		"sample_paths": sample_paths,
		"sample_titles": sample_titles,
		"sample_choice_states": sample_choice_states,
		"forward_pairs": forward_pairs.values(),
		"current_node": CURRENT,
	}) + "\n")
	target.close()
	return true
