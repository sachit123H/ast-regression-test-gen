"""Programmatic verification for the Task 6 2-bug smoke test."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import ExperimentConfig
from src.evaluation.pipeline import _load_trial_for_condition


def verify_smoke(
    results_dir: Path = Path("data/results_smoke"),
    config_path: Path = Path("configs/smoke_2.yaml"),
) -> None:
    trials_dir = results_dir / "trials"
    expected_bugs = ["Lang-14", "Math-5"]
    expected_conds = ["raw_diff", "ast_edit"]
    expected_model = (
        ExperimentConfig.from_yaml(config_path).agent.model
        if config_path.exists()
        else None
    )

    files = sorted(trials_dir.glob("*.json"))
    assert len(files) == 4, f"Expected 4 trial files in {trials_dir}, found {len(files)}: {[f.name for f in files]}"

    total_tokens = 0
    total_wall = 0.0

    for bug_key in expected_bugs:
        prompts_by_cond = {}
        for cond in expected_conds:
            expected_file = trials_dir / f"{bug_key}__{cond}.json"
            assert expected_file.exists(), f"Missing expected file {expected_file}"
            loaded = _load_trial_for_condition(trials_dir, bug_key, cond)
            assert loaded is not None, f"pipeline._load_trial_for_condition failed for {bug_key}__{cond}"
            if expected_model is not None:
                actual_model = loaded.get("model_name") or loaded.get("model")
                assert actual_model == expected_model, (
                    f"Expected model {expected_model!r} in {expected_file.name}, found {actual_model!r}"
                )

            assert loaded.get("transcript"), f"Empty transcript in {expected_file.name}"
            assert "tool_call_log" in loaded, f"Missing tool_call_log in {expected_file.name}"

            opening_msgs = [
                m.get("content", "")
                for m in loaded["transcript"][:2]
                if m.get("role") in ("system", "user")
            ]
            combined = "\n".join(opening_msgs)
            assert bug_key not in combined, f"Real bug_id {bug_key} leaked in prompt of {expected_file.name}"
            assert "raw_diff" not in combined, f"raw_diff leaked in prompt of {expected_file.name}"
            assert "ast_edit" not in combined, f"ast_edit leaked in prompt of {expected_file.name}"

            prompts_by_cond[cond] = combined
            total_tokens += int(loaded.get("prompt_tokens", 0)) + int(loaded.get("completion_tokens", 0))
            total_wall += float(loaded.get("wall_time_sec", 0.0))

        # Check enclosing method parity
        def _extract_enclosing(text: str) -> str:
            marker = "## Enclosing Method Context"
            assert marker in text, "Missing Enclosing Method Context"
            after = text.split(marker, 1)[1]
            return after.split("## Bug-Fixing Change Representation", 1)[0]

        assert _extract_enclosing(prompts_by_cond["raw_diff"]) == _extract_enclosing(
            prompts_by_cond["ast_edit"]
        ), f"Enclosing method body mismatch for {bug_key}"

    print(f"SMOKE VERIFICATION PASSED (4 trials)")
    print(f"Average wall-clock seconds per trial: {total_wall / 4:.2f}s")
    print(f"Total tokens (4 trials): {total_tokens} (avg {total_tokens / 4:.1f}/trial)")


if __name__ == "__main__":
    verify_smoke()
