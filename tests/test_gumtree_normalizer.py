"""Unit tests for GumTree JSON/text normalization and positional metadata stripping."""

from pathlib import Path

from src.ast_diff.gumtree_normalizer import (
    extract_raw_git_diff,
    format_normalized_script,
    parse_gumtree_json,
    parse_gumtree_text,
    strip_positional_metadata,
)


def test_strip_positional_metadata():
    raw = "InfixExpression: > [1240,1255] @(1240,15) #42"
    assert strip_positional_metadata(raw) == "InfixExpression: >"


def test_parse_gumtree_json_and_format():
    payload = {
        "actions": [
            {
                "action": "update-node",
                "tree": "INFIX_EXPRESSION_OPERATOR: > [412,413]",
                "label": ">=",
            },
            {
                "action": "insert-tree",
                "tree": "IfStatement [500,560]\n  InfixExpression: == [504,515]\n    SimpleName: x [504,505]\n    NullLiteral [509,513]",
                "parent": "Block [480,620]",
                "at": 0,
            },
            {
                "action": "delete-node",
                "tree": "SimpleName: oldVar [700,706]",
                "parent": "MethodInvocation: foo [690,710]",
            },
        ]
    }
    actions = parse_gumtree_json(payload)
    assert len(actions) == 3
    assert actions[0].action == "UPDATE"
    assert actions[0].label == ">"
    assert actions[0].new_label == ">="
    assert actions[1].action == "INSERT"
    assert actions[1].parent_type == "Block"
    assert "[500,560]" not in actions[1].subtree_summary

    text = format_normalized_script("src/main/java/Foo.java", "createNumber", actions)
    assert "UPDATE INFIX_EXPRESSION_OPERATOR: `>` -> `>=`" in text
    assert "INSERT IfStatement into Block" in text
    assert "[412,413]" not in text


def test_parse_gumtree_text_fallback():
    raw_text = """===
match
SimpleName: foo [10,13]
===
update-node
INFIX_EXPRESSION_OPERATOR: < [20,21]
replace < by <=
===
insert-node
ReturnStatement [30,45]
to Block [15,60] at 2
"""
    actions = parse_gumtree_text(raw_text)
    assert len(actions) == 2
    assert actions[0].action == "UPDATE"
    assert actions[0].new_label == "<="
    assert actions[1].action == "INSERT"
    assert actions[1].parent_type == "Block"


def test_filter_phantom_header_noise_preserves_genuine_edits():
    payload = {
        "actions": [
            {"action": "insert-node", "tree": "Modifier: public [0,6]", "parent": "TypeDeclaration [0,100]"},
            {"action": "insert-node", "tree": "TYPE_DECLARATION_KIND: class [7,12]", "parent": "TypeDeclaration [0,100]"},
            {"action": "insert-node", "tree": "SimpleName: NumberUtils [13,24]", "parent": "TypeDeclaration [0,100]"},
            {"action": "insert-tree", "tree": "MethodInvocation [50,70]", "parent": "InfixExpression [30,70]"},
            {"action": "delete-node", "tree": "SimpleName: oldHelper [40,49]"},
            {"action": "delete-node", "tree": "Modifier: public [0,6]"},
            {"action": "delete-node", "tree": "TYPE_DECLARATION_KIND: class [7,12]"},
            {"action": "delete-node", "tree": "SimpleName: NumberUtils [13,24]"},
        ]
    }
    dst_src = "0" * 50 + 'str.startsWith("0X")' + "0" * 40
    pre_src = "0" * 40 + "oldHelper" + "0" * 40
    actions = parse_gumtree_json(payload, src_text=pre_src, dst_text=dst_src)
    # Phantom TypeDeclaration header churn must be dropped; real method edit & method-body delete kept
    assert len(actions) == 2
    assert actions[0].action == "INSERT"
    assert actions[0].node_type == "MethodInvocation"
    assert '"0X"' in actions[0].subtree_summary
    assert actions[1].action == "DELETE"
    assert actions[1].label == "oldHelper"


def test_parse_gumtree_v3_text_with_dash_separators():
    raw_text = """===
insert-tree
---
IfStatement [100,160]
    InfixExpression: >= [104,135]
        SimpleName: lRow [104,108]
        SimpleName: Integer.MAX_VALUE [120,135]
---
to
Block [80,200]
at 1
"""
    actions = parse_gumtree_text(raw_text)
    assert len(actions) == 1
    assert actions[0].action == "INSERT"
    assert actions[0].parent_type == "Block"
    assert "Integer.MAX_VALUE" in actions[0].subtree_summary


def test_move_action_preserves_subtree_summary_and_method_header_noise_cancelled():
    payload = {
        "actions": [
            {"action": "insert-node", "tree": "Modifier: private [0,7]", "parent": "MethodDeclaration [0,80]"},
            {"action": "insert-node", "tree": "SimpleName: squareRoot [15,25]", "parent": "MethodDeclaration [0,80]"},
            {"action": "move-tree", "tree": "InfixExpression [30,44]", "parent": "InfixExpression [28,60]"},
            {"action": "delete-node", "tree": "Modifier: private [0,7]"},
            {"action": "delete-node", "tree": "SimpleName: squareRoot [15,25]"},
        ]
    }
    src = "0" * 30 + "hexDigits > 16" + "0" * 50
    actions = parse_gumtree_json(payload, src_text=src, dst_text=src)
    assert len(actions) == 1
    assert actions[0].action == "MOVE"
    line = actions[0].format_line()
    assert "`hexDigits > 16`" in line


def test_extract_raw_git_diff_uses_single_a_b_prefixes(tmp_path: Path):
    src_file = tmp_path / "pre" / "Foo.java"
    dst_file = tmp_path / "post" / "Foo.java"
    src_file.parent.mkdir(parents=True)
    dst_file.parent.mkdir(parents=True)
    src_file.write_text("public class Foo { int x = 1; }\n", encoding="utf-8")
    dst_file.write_text("public class Foo { int x = 2; }\n", encoding="utf-8")

    rel = "src/main/java/org/demo/Foo.java"
    diff_text = extract_raw_git_diff(src_file, dst_file, rel)
    assert diff_text.startswith(f"diff --git a/{rel} b/{rel}")
    assert f"--- a/{rel}" in diff_text
    assert f"+++ b/{rel}" in diff_text
    assert "aa/" not in diff_text
    assert "bb/" not in diff_text


def test_pre_fix_line_numbers_for_delete_update_and_insert():
    # Mirrors Lang-10: a deleted statement, an updated operator, and an inserted line.
    pre = "class A {\n  int f(int x) {\n    int w = 0;\n    if (x > 1) {\n      return 1;\n    }\n    return 0;\n  }\n}\n"
    # `log(x);` is a new line between unchanged lines 6 and 7, so it lands before pre-fix line 7.
    post = "class A {\n  int f(int x) {\n    if (x >= 1) {\n      return 1;\n    }\n    log(x);\n    return 0;\n  }\n}\n"
    d_start = pre.index("int w = 0;")
    u_start = pre.index(">")
    i_start = post.index("log(x);")
    payload = {
        "actions": [
            {"action": "delete-tree", "tree": f"VariableDeclarationStatement [{d_start},{d_start + 10}]"},
            {"action": "update-node", "tree": f"INFIX_EXPRESSION_OPERATOR: > [{u_start},{u_start + 1}]", "label": ">="},
            {"action": "insert-tree", "tree": f"ExpressionStatement [{i_start},{i_start + 7}]", "parent": "Block [0,1]"},
        ]
    }
    acts = parse_gumtree_json(payload, src_text=pre, dst_text=post)
    assert (acts[0].pre_line_start, acts[0].pre_line_end) == (3, 3)
    assert (acts[1].pre_line_start, acts[1].pre_line_end) == (4, 4)
    assert acts[2].pre_line_start == 0 and acts[2].pre_insert_before == 7
    text = format_normalized_script("A.java", "f", acts)
    assert "`int w = 0;` [pre-fix line 3]" in text
    assert "UPDATE INFIX_EXPRESSION_OPERATOR: `>` -> `>=` [pre-fix line 4]" in text
    assert "[pre-fix: inserted before line 7]" in text


def test_pre_fix_line_range_for_multi_line_delete_and_text_fallback():
    pre = "a\nif (c) {\n  x();\n}\nb\n"
    post = "a\nb\n"
    s = pre.index("if")
    e = pre.index("}") + 1
    acts = parse_gumtree_json({"actions": [{"action": "delete-tree", "tree": f"IfStatement [{s},{e}]"}]}, src_text=pre, dst_text=post)
    assert acts[0].format_line().endswith("[pre-fix lines 2-4]")
    raw_text = f"===\ndelete-tree\n---\nIfStatement [{s},{e}]\n"
    acts_t = parse_gumtree_text(raw_text, src_text=pre, dst_text=post)
    assert acts_t[0].format_line().endswith("[pre-fix lines 2-4]")


def test_no_source_text_means_no_location_tag():
    acts = parse_gumtree_json({"actions": [{"action": "delete-node", "tree": "SimpleName: x [5,6]"}]})
    assert "[pre-fix" not in acts[0].format_line()


def test_insert_inside_edited_block_maps_to_pre_fix_lines_of_that_block():
    pre = "a\nint w = 0;\nif (x > 1) {\n}\n"
    post = "a\nif (x >= 1) {\nlog(x);\n}\n"
    i = post.index("log(x);")
    acts = parse_gumtree_json({"actions": [{"action": "insert-tree", "tree": f"ExpressionStatement [{i},{i + 7}]"}]}, src_text=pre, dst_text=post)
    assert acts[0].format_line().endswith("[pre-fix lines 2-3]")


def test_line_map_from_u0_diff_insert_replace_delete():
    from src.ast_diff.gumtree_normalizer import line_map_from_u0_diff

    # pre: 10 lines; insert 2 after pre 3; replace pre 6-7 by 1 line; delete pre 9.
    diff = "@@ -3,0 +4,2 @@\n+n1\n+n2\n@@ -6,2 +8 @@\n-o6\n-o7\n+r\n@@ -9 +9,0 @@\n-o9\n"
    m = line_map_from_u0_diff(diff, 10)
    assert m[0:3] == [("equal", 1, 1), ("equal", 2, 2), ("equal", 3, 3)]
    assert m[3] == ("insert", 4, 0) and m[4] == ("insert", 4, 0)
    assert m[5:7] == [("equal", 4, 4), ("equal", 5, 5)]
    assert m[7] == ("replace", 6, 7)
    assert m[8] == ("equal", 8, 8)
    assert m[9] == ("equal", 10, 10)


def test_insert_after_closing_brace_uses_git_alignment(tmp_path):
    # Lang-9 shape: a new if-block after a loop's closing brace. difflib aligns the new
    # block's `}` with the loop's `}`; git (the raw diff) puts the insert after the loop.
    import shutil
    import pytest
    from src.ast_diff.gumtree_normalizer import git_line_map

    if shutil.which("git") is None:
        pytest.skip("git not available")
    pre = "void f() {\n    while (a) {\n        x();\n    }\n    y();\n}\n"
    post = "void f() {\n    while (a) {\n        x();\n    }\n    if (b) {\n        throw e;\n    }\n    y();\n}\n"
    (tmp_path / "pre.java").write_text(pre)
    (tmp_path / "post.java").write_text(post)
    lm = git_line_map(tmp_path / "pre.java", tmp_path / "post.java", len(post.splitlines()))
    s = post.index("if (b)")
    e = post.index("    y();") - 1
    acts = parse_gumtree_json({"actions": [{"action": "insert-tree", "tree": f"IfStatement [{s},{e}]"}]},
                              src_text=pre, dst_text=post, line_map=lm)
    assert acts[0].format_line().endswith("[pre-fix: inserted before line 5]")


def test_form_feed_does_not_shift_line_numbers():
    # str.splitlines() splits on "\f"; git and the tags count "\n" only.
    pre = "a\n\fb\nc\nd\n"
    post = "a\n\fb\nc\nNEW\nd\n"
    i = post.index("NEW")
    acts = parse_gumtree_json({"actions": [{"action": "insert-tree", "tree": f"ExpressionStatement [{i},{i + 3}]"}]},
                              src_text=pre, dst_text=post)
    assert acts[0].format_line().endswith("[pre-fix: inserted before line 4]")
