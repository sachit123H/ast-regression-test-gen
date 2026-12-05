"""Extract transcript-backed qualitative case studies for thesis analysis.

Reads `{results_dir}/evaluation_summary.json`, `{results_dir}/trials/`, and the
curated manifest, and writes `{results_dir}/case_studies.md` with up to 2
AST-only wins, 2 Raw-only wins, and 2 Shared failures.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.agent.prompts import make_opaque_case_id
from src.config import ExperimentConfig
from src.evaluation.pipeline import _load_trial_for_condition


def _get_context_files(trial: Dict[str, Any]) -> List[str]:
    files: List[str] = []
    for entry in trial.get("tool_call_log", []):
        if entry.get("tool") == "get_context":
            args = entry.get("args", {})
            p = args.get("rel_path") or args.get("file_path") or ""
            if p and p not in files:
                files.append(str(p))
    return files


def _format_arm_section(cond_label: str, trial: Dict[str, Any], verdict: Dict[str, Any]) -> str:
    retries = trial.get("num_run_test_attempts", 0)
    ctx_files = _get_context_files(trial)
    ctx_str = ", ".join(f"`{f}`" for f in ctx_files) if ctx_files else "None"
    java_src = str(trial.get("final_java_source") or "").strip() or "// No candidate test produced"
    cls_label = verdict.get("classification", "MISSING")
    prefix_ftype = verdict.get("harness_prefix_failure_type", "none")
    post_details = verdict.get("postfix_failure_details", "")
    oracle_reason = f"`{cls_label}` (harness_prefix_failure_type=`{prefix_ftype}`"
    if post_details:
        oracle_reason += f", details=`{post_details}`"
    oracle_reason += ")"

    return "\n".join(
        [
            f"#### {cond_label}",
            f"- **Retries (`run_test` attempts):** {retries}",
            f"- **`get_context` files requested:** {ctx_str}",
            f"- **Harness Oracle Outcome:** {oracle_reason}",
            "- **Final Candidate Test:**",
            "```java",
            java_src,
            "```",
        ]
    )


def extract_case_studies(cfg: ExperimentConfig) -> Path:
    eval_path = cfg.paths.results_dir / "evaluation_summary.json"
    trials_dir = cfg.paths.results_dir / "trials"
    records: List[Dict[str, Any]] = json.loads(eval_path.read_text(encoding="utf-8"))
    bugs_by_key: Dict[str, Dict[str, Any]] = {
        b["bug_key"]: b
        for b in json.loads(cfg.paths.curated_manifest.read_text(encoding="utf-8"))
    }

    ast_only_wins: List[Dict[str, Any]] = []
    raw_only_wins: List[Dict[str, Any]] = []
    shared_failures: List[Dict[str, Any]] = []

    for rec in records:
        verdicts = rec.get("verdicts", {})
        if "raw_diff" not in verdicts or "ast_edit" not in verdicts:
            continue
        raw_v = bool(
            verdicts["raw_diff"].get(
                "valid_strict" if cfg.evaluation.strict_assertion_only else "valid_differential",
                verdicts["raw_diff"].get("is_valid_strict_assertion", False),
            )
        )
        ast_v = bool(
            verdicts["ast_edit"].get(
                "valid_strict" if cfg.evaluation.strict_assertion_only else "valid_differential",
                verdicts["ast_edit"].get("is_valid_strict_assertion", False),
            )
        )
        if ast_v and not raw_v and len(ast_only_wins) < 2:
            ast_only_wins.append(rec)
        elif raw_v and not ast_v and len(raw_only_wins) < 2:
            raw_only_wins.append(rec)
        elif not ast_v and not raw_v and len(shared_failures) < 2:
            shared_failures.append(rec)

    sections: List[str] = ["# Qualitative Case Studies\n"]
    groups = [
        ("AST-Only Wins (`ast_valid and not raw_valid`)", ast_only_wins),
        ("Raw-Only Wins (`raw_valid and not ast_valid`)", raw_only_wins),
        ("Shared Failures (`not ast_valid and not raw_valid`)", shared_failures),
    ]

    for title, group in groups:
        sections.append(f"## {title}\n")
        if not group:
            sections.append("_No cases in this category._\n")
            continue
        for rec in group:
            bk = rec["bug_key"]
            bug_meta = bugs_by_key.get(bk, {})
            raw_trial = _load_trial_for_condition(trials_dir, bk, "raw_diff") or {}
            ast_trial = _load_trial_for_condition(trials_dir, bk, "ast_edit") or {}
            opaque_id = raw_trial.get("opaque_case_id") or ast_trial.get("opaque_case_id") or make_opaque_case_id(bk)

            sections.extend(
                [
                    f"### {bk} (`{opaque_id}`)",
                    "",
                    # Both arms received this pre-fix method in the prompt when
                    # `agent.inline_enclosing_method` is true; show it so readers see the full input.
                    f"**Pre-Fix Enclosing Method (`{bug_meta.get('enclosing_method', '')}`, "
                    f"lines {bug_meta.get('enclosing_method_start', '?')}-{bug_meta.get('enclosing_method_end', '?')}; "
                    f"inlined in both conditions: {bool(raw_trial.get('inline_enclosing_method', ast_trial.get('inline_enclosing_method', False)))}):**",
                    "```java",
                    str(bug_meta.get("enclosing_method_source", "")).strip("\n"),
                    "```",
                    "",
                    "**Raw Git Diff:**",
                    "```diff",
                    str(bug_meta.get("raw_diff", "")).strip(),
                    "```",
                    "",
                    "**Normalized GumTree Edit Script:**",
                    "```text",
                    str(bug_meta.get("ast_edit_script", "")).strip(),
                    "```",
                    "",
                    _format_arm_section("Control (`raw_diff`)", raw_trial, rec["verdicts"]["raw_diff"]),
                    "",
                    _format_arm_section("Treatment (`ast_edit`)", ast_trial, rec["verdicts"]["ast_edit"]),
                    "",
                ]
            )

    out_path = cfg.paths.results_dir / "case_studies.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(sections), encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract qualitative case studies from rerun results.")
    parser.add_argument("--config", default="configs/experiment.yaml")
    args = parser.parse_args()
    cfg = ExperimentConfig.from_yaml(args.config)
    out = extract_case_studies(cfg)
    print(f"Wrote qualitative case studies -> {out}")


if __name__ == "__main__":
    main()
